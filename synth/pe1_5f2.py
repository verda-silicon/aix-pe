#!/usr/bin/env python3
"""PE-1.5 stage f.2, AC-76 (docs/81 section 4): generic logic cost and STRUCTURAL path attribution at the scale of the L1 at 64-byte words and of the integrated
subsystem, with start and end flip-flops and fan-out. -> results/pe1_5f2/paths_<job>.json, paths.json

    python3 synth/pe1_5f2.py [--only NAME] [--timeout SECONDS]

Method. The design is flattened and mapped by the generic flow into two-input functions with a depth-oriented mapper (yosys `synth; abc -lut 2`): a STRUCTURAL
PROXY, levels of two-input functions. The mapped netlist is walked bit by bit (longest path by dynamic programming, with predecessors), so the walk is linear in
the netlist and scales where the word-level walk of synth/critpath.py did not (PE-1.4 closure, package E5). Every flip-flop keeps its hierarchical name through
the flow; a path is attributed to the module of its START flip-flop (or the input port) and of its END flip-flop (or the output port). The cells in between have
lost their origin in the mapper: the modules a path crosses BETWEEN its ends are not known, and this is stated, not guessed. Fan-out: the number of cell inputs a
net drives in the mapped netlist; reported for the start flip-flop's output and as the largest on the path. Memories are reduced to a few words per bank (the
macro boundary is the bank module); their flip-flops stand for the macro's pins.
NOTHING here is timing: no cell library, no wires, no placement, no clock tree (AC-77).
"""
import json, os, re, subprocess, sys, tempfile, time
from collections import defaultdict, deque

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), os.path.join(ROOT, "tools")]
import run as SR, gen_params as GP  # noqa: E402
import pe1_4 as S4  # noqa: E402
RES = os.path.join(ROOT, "results", "pe1_5f2")
CAND = dict(L1CFGV=1, L1OWN=1, L1OWNR=8, L1OWNGW=4, L1OWNRC=1, SYSA=1, SARSRR=1, SACRM=1, SACR=4, L1POL=1)
L1P = dict(NB=8, DEPTH=4, WB=64, MASKG=1, TP=1, RLAT=1, NP=2, NI=4, NO=4, NLR=4, NLW=4, RQ=4, WQ=4, RB=16, WF=16, POL=1, BND=16, CV=2, ORG=0)


def top_params(cfg, **over):
    g = GP.generics(GP.load(os.path.join(ROOT, "config", cfg)))
    g.update(L0DEPTH=8, L1DEPTH=4, L1=1, L1NP=2, **CAND); g.update(over)      # memories reduced to a few words per bank: the macro boundary stays, the storage does not
    return g


def jobs():
    J = []
    for name, par, what in (("l1_wb64", {}, "the L1 at 64-byte words, two ports, eight 1R1W banks, read latency 1, the reference organisation (the candidate's L1)"), ("l1_wb64_rlat4", dict(RLAT=4), "the same at read latency 4"),
                            ("l1_wb64_1rw", dict(TP=0), "the same with single-port banks"), ("l1_wb64_org1", dict(ORG=1), "the same with L1ORG = 1 (lane-banked read store)"), ("l1_wb64_org1_rlat4", dict(ORG=1, RLAT=4), "L1ORG = 1 at read latency 4")):
        J.append(dict(name=name, top="l1_top", sources=S4.TOP, params=dict(L1P, **par), what=what, scope="L1"))
    J.append(dict(name="subsystem_8x8", top="matrix_subsystem_top", files="rtl/files.f", params_in_top_only=True, params=top_params("pe14c_dev.yaml"), scope="subsystem",
                  what="the integrated subsystem in the candidate configuration at the reduced scale (8 x 8, 8-byte words): matrix engine, L0, DMA both ways, L1 front with the region table, L1, the system-side agent"))
    J.append(dict(name="subsystem_8x8_org1_rlat4", top="matrix_subsystem_top", files="rtl/files.f", params_in_top_only=True, params=top_params("pe14c_dev.yaml", L1ORG=1, L1RLAT=4), scope="subsystem",
                  what="the same with L1ORG = 1 and read latency 4"))
    J.append(dict(name="subsystem_64x64", top="matrix_subsystem_top", files="rtl/files.f", params_in_top_only=True, params=top_params("pe14c_candidate.yaml"), scope="subsystem",
                  what="the integrated subsystem in the candidate configuration at 64 x 64 with 64-byte words (ATTEMPT: the generic flow may not complete at this size)"))
    return J


LABELS = [(r"g_sysa\.|(^|\.)u_sa\.", "system-side agent"), (r"u_own\.", "L1 front: region table"), (r"g_front\.|(^|\.)u_f\.", "L1 front: configuration and read-end tracker"),
          (r"(^|u_l1\.)u_x\.g_bank\[\d+\]\.u\.", "L1 bank (macro boundary)"), (r"(^|u_l1\.)u_x\.", "L1 interconnect and arbiters"), (r"(^|u_l1\.)g_port\[\d+\]\.g_guard", "L1 port guard"),
          (r"(^|u_l1\.)g_port\[\d+\]\.g_rd", "L1 read channel"), (r"(^|u_l1\.)g_port\[\d+\]\.g_wr", "L1 write channel"), (r"(^|u_l1\.)ill_", "L1 sticky flags"), (r"^g_l1\.", "L1 wiring and observation in the top"),
          (r"^g_dmao\.g_b\.u_og|u_og\.", "DMA-OUT guard (L0 to L1)"), (r"^g_dmao\.", "DMA-OUT engine (L0 to L1)"), (r"^g_dma\.g_v3\.", "DMA-IN controller (L1 to L0)"),
          (r"^dut\.", "matrix engine"), (r"^u_fwd\.", "result forwarding"), (r"^g_gv\.", "vector unit"), (r"^g_l0\.", "L0 banks and interconnect"), (r"^g_rd\[", "L0 readers"), (r"^g_ing\.", "L0 ingress buffer"),
          (r"^g_dma\.", "L0 DMA write engine"), (r"^dm_|^o_part|^g_wb\.|^u_wb", "L0 write-back and top registers")]


def label(name):
    for rx, lab in LABELS:
        if re.search(rx, name):
            return lab
    return "other: " + ".".join(re.sub(r"\[\d+\]", "[]", name).split(".")[:2])


def one(job, timeout):
    tmp = tempfile.mkdtemp(); t0 = time.time()
    paths = SR._prepared(job, tmp); reads = "\n".join(f"read_verilog -sv {q}" for q in paths); js = os.path.join(tmp, "g.json")
    try:
        r = subprocess.run(["yosys", "-p", f"{reads}\nhierarchy -top {job['top']}\nproc\nflatten\nsynth -top {job['top']}\nabc -lut 2\nopt_clean\nltp -noff\nstat\nwrite_json {js}"], capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return dict(completed=False, reason=f"the generic flow did not complete within {timeout} s", seconds=round(time.time() - t0, 1))
    if r.returncode:
        return dict(completed=False, reason=([l for l in (r.stdout + r.stderr).splitlines() if "ERROR" in l] or ["yosys failed"])[-1][:300], seconds=round(time.time() - t0, 1))
    tail = r.stdout[r.stdout.rfind("Printing statistics"):]
    cells = {m.group(2): int(m.group(1)) for m in re.finditer(r"^\s+(\d+)\s+(\$\w+)\s*$", tail, re.M)}
    ff = sum(v for k, v in cells.items() if "DFF" in k); luts = cells.get("$lut", 0)
    m = re.search(r"Longest topological path in .* \(length=(\d+)\)", r.stdout)
    mod = json.load(open(js))["modules"][job["top"]]
    name = {}
    for n, nn in mod["netnames"].items():
        for i, b in enumerate(nn["bits"]):
            if isinstance(b, int) and (b not in name or (name[b].startswith("$") and not n.startswith("$"))):
                name[b] = n if len(nn["bits"]) == 1 else f"{n}[{i}]"
    drv, sinks, cmb, ffq, ffd = {}, defaultdict(list), {}, {}, {}
    for n, c in mod["cells"].items():
        pd = c["port_directions"]
        if "DFF" in c["type"] or "DLATCH" in c["type"]:
            q = [b for pn, bits in c["connections"].items() if pd[pn] == "output" for b in bits if isinstance(b, int)]
            for pn, bits in c["connections"].items():
                if pd[pn] == "input" and pn not in ("C", "CLK"):
                    for b in bits:
                        if isinstance(b, int):
                            ffd.setdefault(b, []).append(q[0] if q else None); sinks[b].append(n)
            for b in q:
                ffq[b] = n
        else:
            ins = [b for pn, bits in c["connections"].items() if pd[pn] == "input" for b in bits if isinstance(b, int)]
            outs = [b for pn, bits in c["connections"].items() if pd[pn] == "output" for b in bits if isinstance(b, int)]
            cmb[n] = (ins, outs)
            for b in outs:
                drv[b] = n
            for b in ins:
                sinks[b].append(n)
    pin, pout = {}, {}
    for pn, p in mod["ports"].items():
        for i, b in enumerate(p["bits"]):
            if isinstance(b, int):
                (pin if p["direction"] == "input" else pout)[b] = f"port {pn}"
    indeg = {n: sum(1 for b in ins if b in drv) for n, (ins, _) in cmb.items()}
    order, q = [], deque(n for n, d in indeg.items() if d == 0)
    while q:
        n = q.popleft(); order.append(n)
        for b in cmb[n][1]:
            for s_ in sinks[b]:
                if s_ in indeg:
                    indeg[s_] -= 1
                    if indeg[s_] == 0:
                        q.append(s_)
    lvl, src, mfo = {}, {}, {}      # per bit: depth, the start bit of its longest path, the largest fan-out on that path
    for b in list(ffq) + list(pin):
        lvl[b] = 0; src[b] = b; mfo[b] = len(sinks[b])
    for n in order:
        ins, outs = cmb[n]
        best = max((b for b in ins if b in lvl), key=lambda b: lvl[b], default=None)
        if best is not None:
            for b in outs:
                lvl[b] = lvl[best] + 1; src[b] = src[best]; mfo[b] = max(mfo[best], len(sinks[b]))
    sname = lambda b: ("port" if b in pin else "ff") + ": " + (pin.get(b) or name.get(b, "?"))
    slab = lambda b: "input port" if b in pin else label(name.get(b, "?"))
    ends = []      # (depth, end description, end label, start bit, max fan-out)
    for b, qs in ffd.items():
        if b in lvl:
            for qb in qs:
                ends.append((lvl[b], "ff: " + name.get(qb, "?"), label(name.get(qb, "?")), src[b], mfo[b]))
    for b, pn in pout.items():
        if b in lvl:
            ends.append((lvl[b], "port: " + pn, "output port", src[b], mfo[b]))
    groups = {}
    for d, en, el, sb, fo in ends:
        k = (slab(sb), el)
        if k not in groups or d > groups[k]["depth"]:
            groups[k] = dict(start_module=k[0], end_module=k[1], depth=d, start=sname(sb), end=en, fan_out_of_the_start=len(sinks[sb]), largest_fan_out_on_the_path=fo, paths=0)
    for d, en, el, sb, fo in ends:
        groups[(slab(sb), el)]["paths"] += 1
    G = sorted(groups.values(), key=lambda g: -g["depth"])
    top = sorted(ends, key=lambda e: -e[0])[:10]
    fo_all = sorted(((len(v), name.get(b, "?")) for b, v in sinks.items()), reverse=True)[:8]
    return dict(completed=True, flip_flops=ff, two_input_functions=luts, longest_path_levels=int(m.group(1)) if m else None, crossing_groups=G,
                longest_paths=[dict(depth=d, start=sname(sb), start_module=slab(sb), end=en, end_module=el, fan_out_of_the_start=len(sinks[sb]), largest_fan_out_on_the_path=fo) for d, en, el, sb, fo in top],
                largest_fan_outs=[dict(net=n, fan_out=f, module=label(n)) for f, n in fo_all], seconds=round(time.time() - t0, 1))


def main():
    a = sys.argv[1:]
    only = a[a.index("--only") + 1] if "--only" in a else None
    timeout = int(a[a.index("--timeout") + 1]) if "--timeout" in a else 2700
    os.makedirs(RES, exist_ok=True)
    ver = subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip()
    for j in jobs():
        if only and not j["name"].startswith(only):
            continue
        r = one(j, timeout)
        json.dump(dict(evidence="SYNTHESIZED, STRUCTURAL PROXY: levels of two-input functions after a depth-oriented generic mapping (yosys synth; abc -lut 2) of the flattened design; attribution by the hierarchical names of the start and end flip-flops; NOT timing",
                       tool=ver, name=j["name"], scope=j["scope"], what=j["what"], top=j["top"], parameters=j["params"], **r), open(os.path.join(RES, f"paths_{j['name']}.json"), "w"), indent=1)
        print(j["name"], "completed" if r["completed"] else "NOT COMPLETED: " + r["reason"], r.get("flip_flops"), r.get("two_input_functions"), r.get("longest_path_levels"), f"{r['seconds']} s")
        for g in (r.get("crossing_groups") or [])[:8]:
            print("   ", g["depth"], g["start_module"], "->", g["end_module"], "|", g["start"][:60], "->", g["end"][:60], "| fan-out", g["fan_out_of_the_start"], g["largest_fan_out_on_the_path"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
