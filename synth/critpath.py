#!/usr/bin/env python3
"""Critical-path attribution (docs/19_critical_path_analysis.md).

    python3 synth/critpath.py <job> ... | --set pe1_1      jobs of synth/modules.yaml  -> results/pe1_1/critical_paths.json

What `ltp` of the generic flow reports is one number per module: NAND2 levels on the longest path of a flattened, bit-blasted netlist
in which no cell remembers where it came from. This tool keeps the design at WORD LEVEL (after `proc; flatten; opt -full; wreduce; opt -full`: adders, comparators,
multiplexers, shifts, reductions, flip-flops, with their hierarchical names and source lines), finds the longest register-to-register,
input-to-register, register-to-output and input-to-output paths there, and reports for each: startpoint, endpoint, the sequence of
operators with source line and instance, and what kinds of structure it runs through.

Depth of a word-level path: every operator is weighted by the NAND2 depth that the SAME generic flow gives for that operator alone, at
its widths (measured by synthesizing it; cached in results/pe1_1/operator_depths.json). The sum is an ESTIMATE of the path's depth: it
ignores what the mapper shares or simplifies across operators (it over-estimates) and constant propagation. It is reported beside the
depth `ltp` measured for the whole module, never instead of it.

Evidence classes: operator depths and module depth SYNTHESIZED (generic gates); the path composition ANALYTICAL. NAND2 levels are not
delays: nothing here is a timing of any technology. For a later STA, `--liberty` of synth/run.py gives the mapped netlist; this tool's
output names the start and end registers that an STA report should be compared with.
"""
import json, os, re, subprocess, sys, tempfile, time
from collections import Counter, defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import run as SR  # noqa: E402

OUT = os.path.join(ROOT, "results", "pe1_1")
CACHE = os.path.join(OUT, "operator_depths.json")
SET = ["mx_cell", "win2f32", "mx_feed_8x8_staged", "mx_feed_16x16", "l0_warb_c3_b16", "l0_ingress_q16_i4", "l0_reader", "l0_dma", "l0_wback_c16", "drain_fwd_c16", "l0_banked_b4x64_w3", "sem_engine", "mx_stream_8x8", "matrix_subsystem_8x8"]
SEQ = ("$dff", "$adff", "$sdff", "$aldff", "$dffsr", "$dlatch", "$ff", "$sr", "$adlatch")
BITWISE = {"$not": 1, "$and": 2, "$or": 2, "$xor": 2, "$xnor": 2, "$pos": 1, "$buf": 1}
ARITH = ("$add", "$sub", "$mul", "$neg", "$alu", "$macc", "$div", "$mod", "$lt", "$le", "$gt", "$ge")
SHIFT = ("$shl", "$shr", "$sshl", "$sshr", "$shift", "$shiftx")
REDUCE = ("$reduce_and", "$reduce_or", "$reduce_xor", "$reduce_xnor", "$reduce_bool", "$logic_not", "$eq", "$ne", "$eqx", "$nex", "$logic_and", "$logic_or")
_cache = None


def P(c, k, d=0):
    v = c["parameters"].get(k)
    return int(v, 2) if isinstance(v, str) and v and set(v) <= {"0", "1"} else (v if isinstance(v, int) else d)


def signature(c):
    """what determines the gate depth of a word-level cell: its type and widths (data width only where the depth depends on it)"""
    t = c["type"]
    if t in BITWISE:
        return t
    if t == "$mux":
        return "$mux"
    if t == "$pmux":
        return f"$pmux s{P(c, 'S_WIDTH')}"
    if t in ("$memrd", "$memrd_v2"):
        return f"$memrd a{P(c, 'ABITS')}"
    if t in SHIFT:
        return f"{t} a{P(c, 'A_WIDTH')} b{P(c, 'B_WIDTH')} y{P(c, 'Y_WIDTH')}"
    if "A_WIDTH" in c["parameters"]:
        return f"{t} a{P(c, 'A_WIDTH')}" + (f" b{P(c, 'B_WIDTH')}" if "B_WIDTH" in c["parameters"] else "") + f" y{P(c, 'Y_WIDTH')}"
    return t


def _template(sig):
    f = sig.split()
    t, w = f[0], {x[0]: int(x[1:]) for x in f[1:]}
    a, b, y = w.get("a", 1), w.get("b", 1), w.get("y", 1)
    op2 = {"$add": "+", "$sub": "-", "$mul": "*", "$lt": "<", "$le": "<=", "$gt": ">", "$ge": ">=", "$eq": "==", "$ne": "!=", "$eqx": "==", "$nex": "!=", "$logic_and": "&&", "$logic_or": "||", "$div": "/", "$mod": "%",
           "$shl": "<<", "$sshl": "<<", "$shr": ">>", "$sshr": ">>", "$shift": ">>", "$shiftx": ">>", "$and": "&", "$or": "|", "$xor": "^", "$xnor": "~^"}
    op1 = {"$not": "~", "$neg": "-", "$reduce_and": "&", "$reduce_or": "|", "$reduce_xor": "^", "$reduce_xnor": "~^", "$reduce_bool": "|", "$logic_not": "!", "$pos": "+", "$buf": "+"}
    if t == "$mux":
        return "module op(input a, input b, input s, output y); assign y = s ? b : a; endmodule"
    if t == "$pmux":
        n = w["s"]
        return f"module op(input a, input [{n - 1}:0] b, input [{n - 1}:0] s, output y); assign y = (|s) ? |(s & b) : a; endmodule"
    if t.startswith("$memrd"):
        n = 1 << w["a"]
        return f"module op(input [{n - 1}:0] d, input [{max(w['a'], 1) - 1}:0] a, output y); assign y = d[a]; endmodule"
    if t in op2:
        return f"module op(input [{a - 1}:0] a, input [{b - 1}:0] b, output [{y - 1}:0] y); assign y = a {op2[t]} b; endmodule"
    if t in op1:
        return f"module op(input [{a - 1}:0] a, output [{y - 1}:0] y); assign y = {op1[t]}a; endmodule"
    return None


def op_depth(sig):
    """NAND2 levels of one operator alone, by the generic flow (measured once, cached)"""
    global _cache
    if _cache is None:
        _cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    if sig in _cache:
        return _cache[sig]
    v = _template(sig)
    if v is None:
        d = None
    else:
        tmp = tempfile.mkdtemp(); p = os.path.join(tmp, "op.v"); open(p, "w").write(v)
        r = subprocess.run(["yosys", "-p", f"read_verilog -sv {p}\nhierarchy -top op\nproc\nflatten\nsynth -top op\nabc -g NAND\nopt_clean\nltp -noff\n"], capture_output=True, text=True, timeout=600)
        m = re.search(r"Longest topological path in .* \(length=(\d+)\)", r.stdout)
        d = int(m.group(1)) if m else (0 if r.returncode == 0 else None)
    _cache[sig] = d
    return d


def save_cache():
    if _cache is not None:
        os.makedirs(OUT, exist_ok=True)
        json.dump(dict(sorted(_cache.items())), open(CACHE, "w"), indent=0)


def word_netlist(job):
    tmp = tempfile.mkdtemp()
    reads = "\n".join(f"read_verilog -sv {q}" for q in SR._prepared(job, tmp))
    js = os.path.join(tmp, "w.json")
    r = subprocess.run(["yosys", "-q", "-p", f"{reads}\nhierarchy -top {job['top']}\nproc\nflatten\nopt -full\nwreduce\nopt -full\nopt_clean\nwrite_json {js}"], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout).strip().splitlines()[-1][:300])
    return json.load(open(js))["modules"][job["top"]]


def gate_path(job, timeout=7200):
    """the generic flow itself (the script of synth/aix_arch_synth.py run()), for what `ltp` says about its longest path: length, first net, last net / flip-flop"""
    tmp = tempfile.mkdtemp()
    reads = "\n".join(f"read_verilog -sv {q}" for q in SR._prepared(job, tmp))
    t0 = time.time()
    r = subprocess.run(["yosys", "-p", f"{reads}\nhierarchy -top {job['top']}\nproc\nflatten\nsynth -top {job['top']}\nabc -g NAND\nopt_clean\nltp -noff\n"], capture_output=True, text=True, timeout=timeout)
    m = re.search(r"Longest topological path in .* \(length=(\d+)\):\n(.*?)\n\n", r.stdout, re.S)
    if not m:
        return dict(error="no ltp report")
    lines = [l.strip() for l in m.group(2).splitlines()]
    clean = lambda x: re.sub(r"\s*\(via .*", "", x.split(":", 1)[1].strip()).replace("\\", "")
    ff = next((l for l in lines if l.startswith("ff:")), None)
    named = [clean(l) for l in lines if not l.startswith("ff:") and not clean(l).startswith("$")]
    return dict(depth_nand2=int(m.group(1)), startpoint=clean(lines[0]), startpoint_kind="register or input (first net of the path)", endpoint=clean(ff) if ff else clean(lines[-1]), endpoint_kind="register" if ff else "output or internal net",
                named_nets_on_path=named[:12], runtime_s=round(time.time() - t0, 1), source="yosys ltp -noff on the flattened NAND2 netlist")


def instance_of(name, c):
    """hierarchical instance of a cell of the flattened design: the part of its name before the cell's own (generated) name"""
    h = c.get("attributes", {}).get("hdlname")
    n = h.replace(" ", ".") if h else name
    i = n.find("$")
    n = n[:i] if i >= 0 else (n.rsplit(".", 1)[0] if "." in n else "")
    return n.rstrip(".") or "(top)"


def module_of(c):
    """source module of a cell, from the file of its src attribute (one module per file in this repository)"""
    f = c.get("attributes", {}).get("src", "").split("|")[0]
    return re.sub(r"\.s?v:.*$", "", os.path.basename(f)) if f else "?"


def analyse(job, top_k=5, want=None):
    t0 = time.time()
    m = word_netlist(job)
    cells, ports, nets = m["cells"], m["ports"], m["netnames"]
    name_of = {}
    for n, v in nets.items():
        for i, b in enumerate(v["bits"]):
            if isinstance(b, int) and (b not in name_of or (name_of[b][0].startswith("$") and not n.startswith("$")) or (not n.startswith("$") and len(n) < len(name_of[b][0]))):
                name_of[b] = (n, i, len(v["bits"]))
    bn = lambda b: (f"{name_of[b][0]}[{name_of[b][1]}]" if name_of[b][2] > 1 else name_of[b][0]) if b in name_of else f"bit{b}"
    sig_name = lambda b: name_of[b][0] if b in name_of else f"bit{b}"
    # nodes: (inputs, weight, cell name); drv: bit -> node; a bitwise cell is one node per output bit
    nodes, drv, src, fan = [], {}, {}, Counter()
    ends = []            # (bit, kind, name)
    for n, p in ports.items():
        for b in p["bits"]:
            if isinstance(b, int):
                if p["direction"] == "input":
                    src[b] = ("input", n)
                else:
                    ends.append((b, "output", n))
    unknown = Counter()
    for cn, c in cells.items():
        t, con, dirs = c["type"], c["connections"], c.get("port_directions", {})
        ins = {k: [b for b in v if isinstance(b, int)] for k, v in con.items() if dirs.get(k) == "input"}
        outs = {k: v for k, v in con.items() if dirs.get(k) == "output"}
        for v in ins.values():
            for b in v:
                fan[b] += 1
        if t.startswith(SEQ) or t.startswith("$mem") and t not in ("$memrd", "$memrd_v2"):
            for k, v in outs.items():
                for b in v:
                    if isinstance(b, int):
                        src[b] = ("register", cn)
            for k, v in ins.items():
                if k not in ("CLK", "ARST", "SRST", "ALOAD", "SET", "CLR"):
                    q = con.get("Q", [None])
                    nm = sig_name(q[0]) if q and isinstance(q[0], int) else cn
                    for b in v:
                        ends.append((b, "register", nm + (f" ({k})" if k != "D" else "")))
            continue
        if t in ("$memrd", "$memrd_v2") and P(c, "CLK_ENABLE"):
            for b in con.get("DATA", []):
                if isinstance(b, int):
                    src[b] = ("register", cn)
            for k in ("ADDR", "EN"):
                for b in ins.get(k, []):
                    ends.append((b, "register", f"{c['parameters'].get('MEMID', cn)} read {k}"))
            continue
        s = signature(c)
        w = op_depth(s)
        if w is None:
            unknown[t] += 1; w = 1
        if t in BITWISE or t == "$mux" or t == "$pmux":
            Y = con["Y"]; W = len(Y)
            for i, yb in enumerate(Y):
                if not isinstance(yb, int):
                    continue
                if t == "$mux":
                    inb = [con["A"][i], con["B"][i]] + con["S"]
                elif t == "$pmux":
                    inb = [con["A"][i]] + [con["B"][i + k * W] for k in range(len(con["S"]))] + con["S"]
                else:
                    inb = [con[k][i] for k in ("A", "B") if k in con and i < len(con[k])]
                drv[yb] = len(nodes); nodes.append(([b for b in inb if isinstance(b, int)], w, cn))
        else:
            allin = [b for v in ins.values() for b in v]
            k = len(nodes); nodes.append((allin, w, cn))
            for v in outs.values():
                for b in v:
                    if isinstance(b, int):
                        drv[b] = k
    # longest arrival per node (iterative depth-first; a combinational cycle at this granularity is cut and counted)
    arr, pred, state, cycles = [None] * len(nodes), [None] * len(nodes), [0] * len(nodes), 0
    for root in range(len(nodes)):
        if arr[root] is not None:
            continue
        stack = [(root, 0)]
        state[root] = 1
        while stack:
            k, i = stack[-1]
            inb = nodes[k][0]
            pushed = False
            while i < len(inb):
                d = drv.get(inb[i]); i += 1
                if d is not None and arr[d] is None:
                    if state[d] == 1:
                        cycles += 1; continue
                    stack[-1] = (k, i); state[d] = 1; stack.append((d, 0)); pushed = True; break
            if pushed:
                continue
            best, bp = 0, None
            for b in inb:
                d = drv.get(b)
                if d is not None and arr[d] is not None and arr[d] > best:
                    best, bp = arr[d], b
            if bp is None and inb:
                bp = next((b for b in inb if b in src), inb[0])
            arr[k], pred[k] = best + nodes[k][1], bp
            state[k] = 2; stack.pop()

    def trace(b):
        seq = []
        while b in drv:
            k = drv[b]; seq.append((k, b)); b = pred[k]
            if b is None:
                break
        return seq[::-1], b
    best = {}
    for b, kind, nm in ends:
        a = arr[drv[b]] if b in drv else 0
        if nm not in best or a > best[nm][0]:
            best[nm] = (a, b, kind)
    rank = sorted(best.items(), key=lambda x: -x[1][0])
    if want and want in best:      # the endpoint of the measured (gate-level) longest path first: its word-level structure is the attribution that matters
        rank = [(want, best[want])] + [x for x in rank if x[0] != want]
    paths, seen_cls = [], Counter()
    for nm, (a, b, kind) in rank:
        seq, sb = trace(b)
        skind, sname = src.get(sb, ("constant or undriven", "")) if sb is not None else ("constant", "")
        cls = f"{skind if skind in ('register', 'input') else 'constant'}-to-{kind}"
        if len(paths) >= top_k and seen_cls[cls] >= 1:
            continue
        if len(paths) >= top_k + 4:
            break
        seen_cls[cls] += 1
        steps, inst, mods, wsum = [], [], [], Counter()
        for k, ob in seq:
            c = cells[nodes[k][2]]; t = c["type"]
            ob_name = bn(ob)
            steps.append(dict(cell=t, signature=signature(c), depth=nodes[k][1], module=module_of(c), instance=instance_of(nodes[k][2], c), src=re.sub(r"^.*/", "", c.get("attributes", {}).get("src", "").split("|")[0]),
                              out=ob_name if not ob_name.startswith("$") else "(unnamed)", fanout=fan[ob]))
            inst.append(steps[-1]["instance"]); mods.append(steps[-1]["module"])
            g = "arithmetic" if t.startswith(ARITH) else "variable shift" if t in SHIFT else "multiplexer" if t in ("$mux", "$pmux") else "reduction / compare" if t in REDUCE else "memory read" if t.startswith("$memrd") else "bitwise logic"
            wsum[g] += nodes[k][1]
        chain = longest = 0
        for s_ in steps:
            chain = chain + 1 if s_["cell"] == "$mux" else 0
            longest = max(longest, chain)
        total = sum(wsum.values()) or 1
        paths.append(dict(is_measured_critical_endpoint=bool(want and nm == want), endpoint=nm, endpoint_kind=kind, startpoint=(sig_name(sb) if sb is not None and sb in name_of else sname) or "constant", startpoint_kind=skind, path_class=cls, estimated_depth_nand2=a, operators=len(steps),
                          kind="arithmetic datapath" if (wsum["arithmetic"] + wsum["variable shift"]) * 2 >= total else "control",
                          depth_by_structure=dict(wsum), modules=list(dict.fromkeys(mods)), instances=list(dict.fromkeys(inst)), cross_module=len(set(mods)) > 1,
                          depth_by_module={k_: sum(s_["depth"] for s_ in steps if s_["module"] == k_) for k_ in dict.fromkeys(mods)},
                          arithmetic_operators=[s_["signature"] for s_ in steps if s_["cell"].startswith(ARITH)], variable_shifts=[s_["signature"] for s_ in steps if s_["cell"] in SHIFT],
                          wide_multiplexers=[s_["signature"] for s_ in steps if s_["cell"] == "$pmux" and int(s_["signature"].split("s")[1]) >= 8], longest_mux_chain=longest,
                          reductions=[s_["signature"] for s_ in steps if s_["cell"] in REDUCE and int(re.search(r"a(\d+)", s_["signature"] + " a0").group(1)) >= 8],
                          highest_fanout_on_path=max(((s_["fanout"], s_["out"]) for s_ in steps), default=(0, "")), steps=steps))
    ops = Counter(c["type"] for c in cells.values())
    regs = sum(len(c["connections"].get("Q", [])) for c in cells.values() if c["type"].startswith(SEQ))
    hf = sorted(((n_, sig_name(b)) for b, n_ in fan.items()), reverse=True)
    hfan, seen = [], set()
    for n_, nm in hf:
        if nm not in seen and not nm.endswith(("clk", "rst_n")):
            seen.add(nm); hfan.append(dict(net=nm, fanout=n_))
        if len(hfan) == 8:
            break
    return dict(top=job["top"], what=job["what"], params=job.get("params", {}), _ports={n_: p_["direction"] for n_, p_ in ports.items()}, word_level=dict(cells=len(cells), register_bits=regs, operators=dict(ops.most_common(14)), unknown_operator_types=dict(unknown), combinational_cycles_cut=cycles,
                estimated_depth_nand2=paths[0]["estimated_depth_nand2"] if paths else 0), paths=paths, high_fanout_nets=hfan,
                widest_multiplexers=sorted({signature(c) for c in cells.values() if c["type"] == "$pmux"}, key=lambda s_: -int(s_.split("s")[1]))[:5],
                arithmetic_operators=dict(Counter(signature(c) for c in cells.values() if c["type"].startswith(ARITH[:4])).most_common(8)), analysis_seconds=round(time.time() - t0, 1))


def main():
    a = sys.argv[1:]
    out = a[a.index("--out") + 1] if "--out" in a else OUT
    names = SET if "--set" in a else [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] != "--out")]
    if not names:
        sys.exit(__doc__)
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, "critical_paths.json")
    doc = json.load(open(path)) if os.path.exists(path) else {}
    doc.update(method="word-level longest paths after `proc; flatten; opt -full; wreduce; opt -full`; every operator weighted by its own NAND2 depth in the generic flow (synth/critpath.py)", evidence="operator and module depths SYNTHESIZED (generic gates); path composition ANALYTICAL; no technology timing",
               tool=subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip())
    doc.setdefault("jobs", {})
    bad = False
    syn = os.path.join(OUT, "synthesis", "synth.json")
    syn = json.load(open(syn))["jobs"] if os.path.exists(syn) else {}
    for n in names:
        g = syn.get(n, {})
        old = doc["jobs"].get(n, {}).get("gate_level")
        try:
            gl = old if (old and "startpoint" in old and "--regate" not in a) else gate_path(SR.JOBS[n])
        except Exception as e:
            gl = dict(error=str(e)[:200])
        try:
            r = analyse(SR.JOBS[n], want=re.sub(r"\s*\[\d+\]$", "", gl["endpoint"]) if gl.get("endpoint") else None)
        except Exception as e:
            r = dict(error=str(e)[:300])
        r["gate_level"] = gl
        if g and r["gate_level"].get("depth_nand2") not in (None, g.get("depth_nand2")):
            r["gate_level"]["differs_from_synthesis_record"] = g.get("depth_nand2")
        if "error" not in r and r["gate_level"].get("startpoint"):
            gl, ports = r["gate_level"], r.pop("_ports")
            base = lambda x: re.sub(r"\s*\[\d+\]$", "", x)
            gl["startpoint_kind"] = "input" if ports.get(base(gl["startpoint"])) == "input" else "register"
            if gl["endpoint_kind"] != "register":
                gl["endpoint_kind"] = "output" if ports.get(base(gl["endpoint"])) == "output" else "internal net"
            gl["path_class"] = f"{gl['startpoint_kind']}-to-{gl['endpoint_kind']}"
        r.pop("_ports", None)
        if "error" not in r and r["gate_level"].get("depth_nand2"):
            r["estimate_over_measured"] = round(r["word_level"]["estimated_depth_nand2"] / r["gate_level"]["depth_nand2"], 2)
        doc["jobs"][n] = r
        save_cache(); json.dump(doc, open(path, "w"), indent=1)
        if "error" in r:
            print(n, "ERROR", r["error"]); bad = True; continue
        p = r["paths"][0] if r["paths"] else {}
        r["word_level"]["measured_endpoint_found"] = bool(p.get("is_measured_critical_endpoint"))
        json.dump(doc, open(path, "w"), indent=1)
        print(f"{n:22s} estimate {r['word_level']['estimated_depth_nand2']:4d}  ltp {r['gate_level'].get('depth_nand2')} ({str(r['gate_level'].get('startpoint'))[:18]} -> {str(r['gate_level'].get('endpoint'))[:18]})  {p.get('path_class', ''):22s} {p.get('kind', ''):20s} {'*' if p.get('is_measured_critical_endpoint') else ' '}{str(p.get('startpoint'))[:28]} -> {str(p.get('endpoint'))[:34]} ({p.get('estimated_depth_nand2')})  via {p.get('modules', [])[:4]}  ({r['analysis_seconds']} s)", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
