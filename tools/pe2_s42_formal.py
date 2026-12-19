#!/usr/bin/env python3
"""PE-2 Stage 4.2 execution release (owner's decision docs/282; preregistration docs/283): the new models, their preflight audit and their execution.

    python3 tools/pe2_s42_formal.py plan                 -> results/pe2_s4/plan_formal_s42.json (builds and runs nothing)
    python3 tools/pe2_s42_formal.py build <MODEL>        builds one model and prints its audit (no solver)
    python3 tools/pe2_s42_formal.py run <ALLOC> [RUNG] [PREFIX]   the checks of ONE allocation (optionally one size rung, one name prefix), each ONCE, through tools/pe2_exec.py policy 2

The ledger is the Stage 4 ledger (results/pe2_s4/formal_ledger.jsonl). Each allocation's total here is its use recorded at preregistration PLUS the seconds docs/282 section 2
approved for it (docs/281 section 3), so that tools/pe2_exec.py refuses anything beyond the approval; 300 s per check. No retry entry: a reformulation is a NEW name committed
before it is started. The unallocated reserve (3,048.2 s) is not represented: nothing can be started against it."""
import json, os, re, shutil, subprocess, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import vinfra as V, cprov as CP, pe2_exec as X, pe2_s3_formal as F, pe2_s4_formal as S4, pe2_cc as CC, pe2_fc_struct as S, pe2_fr as FR  # noqa: E402

STAGE = S4.STAGE; RES = S4.RES; LEDGER = S4.LEDGER; BUILD = os.path.join(ROOT, "build", STAGE, "formal42")
F42 = "formal/pe2_s42/"; PROPS42 = F42 + "s42_props.vh"; ENGP = S4.ENGP; PROPS = S4.PROPS; STUBS = S4.STUBS; TOP = S4.TOP; SIZES = F.SIZES
# use of each allocation recorded in the ledger when this plan was preregistered (tools/pe2_exec.py Batch.used), and the seconds docs/282 approved (docs/281 section 3)
USED_AT_PREREG = {"MA-1": 1504.7, "MA-2": 183.7, "MA-3": 481.1, "MA-4": 81.7, "MA-5": 419.3, "MA-6": 535.2, "MA-7": 141.4, "MA-8": 0.0, "MA-9": 0.0, "SA-1": 0.0}
APPROVED = {"MA-1": 1005, "MA-2": 350, "MA-3": 490, "MA-4": 940, "MA-5": 290, "MA-6": 510, "MA-7": 650, "MA-8": 420, "MA-9": 0, "SA-1": 240}
assert sum(APPROVED.values()) == 4895
ALLOC = {a: dict(total=round(USED_AT_PREREG[a] + APPROVED[a], 1), per_job=300 if a != "MA-9" else 0) for a in APPROVED}
S43_MA4_CAP = 870; S43_MARGIN = 5                                  # Stage 4.3 (docs/285 section 3): the only execution release, within MA-4; no expansion or transfer
SRC = S4.SRC + ["tools/pe2_s42_formal.py", PROPS42] + [F42 + x for x in ("cell_stall.sv", "rel1_top.sv", "obs1.sv", "m11u_top.sv", "m11u_obs.sv", "pm2s_obs.sv")]
ENV = S4.ENV; SYM = S4.SYM; NLIST = S4.NLIST


# ---------------------------------------------------------------- property groups of s42_props.vh: asserted / assumed / cover counts per model, as functions of the size
def gcount(g, size, role):
    """(asserts, unnamed assumes, covers, canary asserts) contributed by group g in role 'assert' or 'assume' at size"""
    r, c, _ = SIZES[size]
    if g == "dr":   return (2 * 14, 0, 2 * 2, 2) if role == "assert" else (0, 2 * 14, 0, 0)
    if g == "m5h":  return (2 * 17, 0, 2 * 2, 2) if role == "assert" else (0, 2 * 17, 0, 0)     # 17 lines per partition since amendment 13 (m5_first, m5_first_k)
    if g == "m5c":  return (3 * r + 2 * (r - 1) + 2 + c + 3 * (c - 1) + 4, 0, 1, 1)
    if g == "m8":   return (2 * 17 + 2 * r + 4, 0, 2 * 3, 2)
    if g == "m6a":  return (2 * 1, 2 * 2, 2 * 1, 0)
    if g == "m6d":  return (2 * c, 0, 2 * 1, 0)
    if g == "m6f":  return (2 * 4, 0, 0, 0)
    if g == "m6sf": return (2 * 1, 0, 2 * 1, 0)
    if g == "m11c": return (0, 0, 6, 0)
    if g == "ilk":  return (r + 3 * c + 5, 0, 1, 0)
    raise KeyError(g)


DEFS = {"dr": "S42_DR", "m5h": "S42_M5H", "m5c": "S42_M5C", "m8": "S42_M8", "m6a": "S42_M6A", "m6d": "S42_M6D", "m6f": "S42_M6F", "m6sf": "S42_M6SF", "m11c": "S42_M11C", "ilk": "S42_ILK"}
ASSUMED = {"m5c": ["m5h"], "m8": ["dr"], "m6d": ["dr"], "m11c": []}          # established lemmas a group's model assumes (each must be established at the size: `needs`)
NOCUT = {"m8"}                                                     # M-8 is about the row conflict itself: never with the route T-b cut (conflict free) at 64 x 64


def inst42():
    """a copy of ENG-P with TWO include lines before `endmodule`: the Stage 4 property file (its lifecycle list) and the Stage 4.2 property file"""
    src = open(os.path.join(ROOT, ENGP)).read(); assert src.count("endmodule") == 1; i = src.rindex("endmodule")
    out = src[:i] + f'`include "{PROPS}"\n`include "{PROPS42}"\n' + src[i:]; p = os.path.join(BUILD, "src", "props42", "mx_stream_p.v"); os.makedirs(os.path.dirname(p), exist_ok=True)
    if not os.path.exists(p) or open(p).read() != out: open(p, "w").write(out)
    return os.path.relpath(p, ROOT)


TOOLS = S4.TOOLS + [os.path.join(ROOT, "tools", "pe2_s42_formal.py")]


def build_g42(ident):
    """g42:<group>[_canary]:<size>: ENG-P on the control abstraction under the Stage 4 environment (fc_top_p.sv), the lifecycle list assumed, the group asserted, its
    established lemmas assumed"""
    _, g, size = ident.split(":"); canary = g.endswith("_canary"); g = g.replace("_canary", ""); cuts = [] if g in NOCUT else S4.CUTS[size]
    work = os.path.join(BUILD, "models", ident.replace(":", "_")); memo = os.path.join(work, "built.json")
    defs = ["S4_ANY", "PD_RST_FREE", DEFS[g]] + [DEFS[a] + "_A" for a in ASSUMED.get(g, [])] + (["S42_CANARY"] if canary else [])
    key = CP.cache_key(CP.sources_closure([TOP, ENGP, STUBS, "formal/pe2_pd/cell_ctl.vh", PROPS, PROPS42]), TOOLS, CP.H([F.params(size), defs, cuts]))
    if os.path.exists(memo) and json.load(open(memo))["key"] == key and CP.sha(os.path.join(work, "model.smt2")) == json.load(open(memo))["sha"]:
        d = json.load(open(memo))
    else:
        if os.path.exists(work): shutil.rmtree(work)
        os.makedirs(work); rb = os.path.join(work, "rb.json"); cl = os.path.join(work, "cut.log"); t0 = time.time()
        post = [f"write_json {rb}", "flatten"] + ([f"select -assert-count 1 w:dut.{c}" for c in cuts] + [f"tee -o {cl} cutpoint " + " ".join(f"w:dut.{c}" for c in cuts)] if cuts else []) + ["opt_clean -purge"]
        el, model = V.elaborate(dict(top="fc_top", sources=[TOP, inst42(), STUBS], params=F.params(size), defines=defs, post_prep=post), work)
        d = dict(key=key, sha=CP.sha(model), el=el, rb=CP.parse_yosys_json(rb), cut_made=re.findall(r"Making wire fc_top\.dut\.(\w+) a cutpoint", open(cl).read()) if cuts else [], build_seconds=round(time.time() - t0, 1)); os.remove(rb); json.dump(d, open(memo, "w"))
        S4.rec_build(ident, d["build_seconds"], d["sha"])
    a, u, c, k = gcount(g, size, "assert"); ua = sum(gcount(x, size, "assume")[1] for x in ASSUMED.get(g, []))
    named = sorted(x for x in d["el"]["assumes"] if "props.vh:" not in x); want_named = sorted(ENV + SYM + (["dut.a_i42", "dut.a_j42"] if g == "m5c" else []))
    exp = dict(asserts=a + (k if canary else 0), assumes=len(want_named) + 2 * NLIST + u + ua, covers=c)
    f = [f"{ident}: PROPERTY COUNT {kk}: expected {exp[kk]}, elaborated {len(d['el'][kk])}" for kk in exp if len(d["el"][kk]) != exp[kk]]
    if named != want_named: f.append(f"{ident}: NAMED ASSUMPTIONS {named}, expected {want_named}")
    if sorted(d["cut_made"]) != sorted(cuts): f.append(f"{ident}: cut points made {d['cut_made']}, expected {cuts}")
    if canary and not any("s42_props.vh:" in x for x in d["el"]["asserts"]): f.append(f"{ident}: no Stage 4.2 assertion elaborated")
    label = h = "-"
    try: h, label = CP.combine(S4.records(d["rb"], size))
    except CP.Refused as e: f.append(f"{ident}: CONFIGURATION REFUSED: {str(e)[-300:]}")
    return dict(model=os.path.join(work, "model.smt2"), sha=d["sha"], el={kk: len(v) for kk, v in d["el"].items()}, label=label, hash=h, cuts=cuts, defines=defs, size=size, findings=f, kind="props")


def build_st42(ident):
    """st42:<size>: the instrumented copy (both property files, every Stage 4.2 group defined) against the plain engine, both on the abstraction: the closures of every
    output must be identical (the properties only read)"""
    _, size = ident.split(":"); work = os.path.join(BUILD, "struct", "inst42_" + size); m = {}; recs = []; t0 = time.time(); absd = [ENGP, STUBS]
    m["plain"], rb = CC.js10(work, "plain", [S4.CTOP] + absd, "ctl_top_c", F.params(size, 56)); recs += S4.records(rb, size)
    d42 = "-DS4_ANY -DS4_SC -DS4_LC " + " ".join("-D" + DEFS[g] for g in ("dr", "m5h", "m5c", "m8", "m6a", "m6d", "m6f", "m6sf", "m11c", "ilk"))
    # the formal cells are removed before the comparison and the logic that only fed them is purged: what remains must be exactly the plain engine (a property line that
    # drove a signal of the engine would survive and differ). Keeping them would rename registers through the property files' alias wires (a naming artifact)
    m["inst"], rb = CC.js10(work, "inst", [S4.CTOP, inst42(), STUBS], "ctl_top_c", F.params(size, 56), defs=d42, pre="chformal -remove\nopt_clean -purge"); recs += S4.records(rb, size)
    h, label = CP.combine(recs); S4.rec_build(ident, round(time.time() - t0, 1), "-")
    return dict(mods=m, label=label, hash=h, size=size, kind="inst", findings=[], el={}, cuts=[], defines=d42.split(), sha="-", model=None)


def build_cell(ident):
    """cell42[_canary]: two pinned mx_cell at W = 56 (formal/pe2_s42/cell_stall.sv)"""
    canary = ident.endswith("_canary"); work = os.path.join(BUILD, "models", ident); t0 = time.time(); rb = os.path.join(work, "rb.json")
    if os.path.exists(work): shutil.rmtree(work)
    os.makedirs(work); defs = ["S42_CANARY"] if canary else []
    el, model = V.elaborate(dict(top="cell_stall", sources=[F42 + "cell_stall.sv", F.SNAPR + "mx_cell.v"], params=dict(W=56), defines=defs, post_prep=[f"write_json {rb}", "flatten", "opt_clean -purge"]), work)
    d = CP.parse_yosys_json(rb); os.remove(rb); f = []; exp = dict(asserts=3 + (1 if canary else 0), assumes=3, covers=1); S4.rec_build(ident, round(time.time() - t0, 1), CP.sha(model))
    for k in exp:
        if len(el[k]) != exp[k]: f.append(f"{ident}: PROPERTY COUNT {k}: expected {exp[k]}, elaborated {len(el[k])}")
    if sorted(el["assumes"]) != ["a_eq", "a_rst", "a_sched"]: f.append(f"{ident}: assumptions {el['assumes']}")
    label = h = "-"
    try: h, label = CP.combine(F.records({"mx_cell": d.get("mx_cell", [])}, "cell", mods=()))
    except CP.Refused as e: f.append(f"{ident}: CONFIGURATION REFUSED: {str(e)[-300:]}")
    return dict(model=model, sha=CP.sha(model), el={k: len(v) for k, v in el.items()}, label=label, hash=h, cuts=[], defines=defs, size="cell", findings=f, kind="props")


# ---------------------------------------------------------------- two-copy models (M-11 unwinding; M-7 one-step relation; M-2 shared-memory product machine)
def ff_registers(mod):
    """{public register name: width} of a flattened JSON module: nets whose every bit is the output of a flip-flop, and the set of FF bits; {bit: [names]}"""
    ffq = set()
    for c in mod["cells"].values():
        if S.is_ff(c["type"]): ffq |= {b for b in c["connections"]["Q"] if isinstance(b, int)}
    reg = {n: wv["bits"] for n, wv in mod["netnames"].items() if not wv.get("hide_name", 0) and not n.startswith("$") and wv["bits"] and all(isinstance(b, int) and b in ffq for b in wv["bits"])}
    pub = {}
    for n, wv in mod["netnames"].items():
        if not wv.get("hide_name", 0) and not n.startswith("$"):
            for b in wv["bits"]:
                if isinstance(b, int): pub.setdefault(b, []).append(n)
    return reg, ffq, pub


GHOST = r"^(s4_live|s4_ir|s4_ic|s42_\w+|s4_part\[\d\]\.\w+|s42_part\[\d\]\.\w+|s42_\w+\[\d+\]|g_\w+)(\[\d+\])?$"      # verification ghosts of the property files (they only read)


LOOPVARS = sorted({x.strip() for l in open(os.path.join(ROOT, ENGP)) if re.match(r"\s*integer ", l) for x in re.sub(r"\s*integer ", "", l.split(";")[0]).split(",")} | {"qs", "pv_", "mx", "rst_"})      # procedural loop variables of ENG-P (they hold the loop's end value; never read outside their loop)


def part_of(name, bit, size):
    """partition ownership of one register bit of ENG-P in SPLIT: 0, 1, 'both' (a buffer partition 1 may share), 'shared' (mode, arbiter), 'none' (the unused cut-row stage)
    or None (unknown: the build is refused)"""
    r, c, k = SIZES[size]; h = r // 2; nc = 2
    m = re.fullmatch(r"(\w+)", name)
    per_bit = {"pv": 1, "pac": 1, "pbc": 1, "pu": 1, "hv": 1, "hac": 1, "hbc": 1, "hu": 1, "hn": 1, "wsl": 1, "dsl": 1, "psl": 1, "pslv": 1, "cln": 1, "rpr": 1, "done": 1, "lc_fail": 1,
               "abt_done": 1, "slk_valid": 1, "ppos": 2, "pst": 2, "cst": 2, "sv": 2, "su": 2, "sq": 2, "snf": 2, "slk_row": 8, "slk_col": 8, "wra": r, "wrb": c}
    if m and name in per_bit: return bit // per_bit[name]
    if name == "own": return int(bit >= h)
    if name in ("psh", "hsh"): return 1
    if name in ("mode", "rr"): return "shared"
    if name in LOOPVARS: return "loopvar"
    m = re.fullmatch(r"(pm|pk|pn|ptag|hk|hkl|hm|dr|cm|cn|pkt|pka|prtag)\[(\d)\]", name)
    if m: return int(m.group(2))
    m = re.fullmatch(r"(sm|sn|stag|scd|sel)\[(\d)\]", name)
    if m: return int(m.group(2)) // 2
    m = re.fullmatch(r"(\w+)\[(\d+)\]", name)
    if m:
        x, i = m.group(1), int(m.group(2))
        if x == "rra": return i // r
        if x == "rrb": return i // c
        if x == "sea":                                                 # (review R-7 finding 1) a slot snapshot row outside its partition's half is never read in SPLIT: not state of either
            sl, row = i // r, i % r
            return "none" if (row >= h) != (sl // 2 == 1) else sl // 2
        if x == "seb": return (i // c) // 2
        if x == "ea_max": return int(i % r >= h)
        if x == "bufA": return int((i // k) % r >= h)
        if x in ("bufB0", "eb_max0"): return "both"
        if x in ("bufB1", "eb_max1"): return 1
    m = re.fullmatch(r"g_row\[(\d+)\]\.g_stage\.(sv_|sk_|sm_|sc_|su_|sn_)", name)
    if m: return "none" if int(m.group(1)) == h else int(int(m.group(1)) > h)
    m = re.fullmatch(r"g_bfeed\[\d+\]\.g_stage\.(s0\w|s1\w)", name)
    if m: return 0 if m.group(1).startswith("s0") else 1
    m = re.fullmatch(r"g_row\[(\d+)\]\.g_col\[\d+\]\.u_cell\.(v_r|f_r)", name)
    if m: return int(int(m.group(1)) >= h)
    return None


def temps_alive(final_json):
    """flip-flops of the final model that have no public name and are not ghosts of a property file (Yosys process temporaries excluded from the classification): must be none"""
    mod = list(json.load(open(final_json))["modules"].values())[0]; q = {}
    for cn, c in mod["cells"].items():
        if S.is_ff(c["type"]):
            for b in c["connections"]["Q"]:
                if isinstance(b, int): q[b] = (cn, c.get("attributes", {}).get("src", ""))
    pub = {b for n, wv in mod["netnames"].items() if not wv.get("hide_name", 0) and "$" not in n and not (n[:3] in ("u0.", "u1.") and n[3:] in LOOPVARS) for b in wv["bits"] if isinstance(b, int)}
    return sorted({q[b][0][-80:] for b in q if b not in pub and "props.vh" not in q[b][1] and "m11u_obs" not in q[b][1] and "obs1" not in q[b][1] and "pm2s_obs" not in q[b][1]})


def cell_text(name, typ, params, conns):
    return "\n".join([f"  cell {typ} {name}"] + [f"    parameter \\{a} {b}" for a, b in params.items()] + [f"    connect \\{a} {b}" for a, b in conns.items()] + ["  end"])


def vec(names_bits):
    """RTLIL concatenation (MSB first) of [(net, bit index)] given LSB first"""
    return "{ " + " ".join(f"\\{n} [{i}]" for n, i in reversed(names_bits)) + " }" if names_bits else "1'0"


def classify_ff(mod, size, select):
    """every FF bit of a flattened two-copy model: a register bit of u0 / u1 (classified by part_of through any of its names: aliases such as xk[0] = hk[0] are resolved by the
    name that classifies), a ghost of a property file, a Yosys process temporary (required dead in the final model: temps_alive), or the harness's init register.
    select(partition) -> the bit is compared. -> ({0: [(net, bit)], 1: [...]}, unknown, counts)"""
    reg, ffq, pub = ff_registers(mod); cls = {0: [], 1: []}; unknown = []; counts = {}; srcff = {}
    for cn, c in mod["cells"].items():
        if S.is_ff(c["type"]):
            for b in c["connections"]["Q"]:
                if isinstance(b, int): srcff[b] = c.get("attributes", {}).get("src", "")
    hidden = {}                                                    # Yosys process temporaries without a public name: $bitselwrite$pos and $memwr port registers (written before read), $lookahead\X (a copy of X)
    for n, wv in mod["netnames"].items():
        mm = re.match(r"\$flatten\\(u[01])\.\$lookahead\\(\w+)\$", n)
        for i, b in enumerate(wv["bits"]):
            if isinstance(b, int) and b in ffq:
                if "$bitselwrite$pos" in n or re.search(r"\$memwr\$\\\w+\$.*_(ADDR|DATA|EN)$", n): hidden.setdefault(b, ("temp",))
                elif mm: hidden[b] = ("alias", mm.group(1) + "." + mm.group(2), i)
    bitname = {}
    for n, wv in mod["netnames"].items():
        if wv.get("hide_name", 0) or n.startswith("$"): continue
        for i, b in enumerate(wv["bits"]):
            if isinstance(b, int) and b in ffq: bitname.setdefault(b, []).append((n, i))
    for b in sorted(ffq):
        nm = sorted(x for x in bitname.get(b, []) if "$" not in x[0])          # names with a `$` (function-result and process temporaries of Yosys) never classify a bit
        if any(n in ("init", "out_ready") for n, _ in nm): counts["harness"] = counts.get("harness", 0) + 1; continue
        if not any(n[:3] in ("u0.", "u1.") for n, _ in nm) and b in hidden:
            if hidden[b][0] == "temp": counts["temp"] = counts.get("temp", 0) + 1; continue
            nm = [(hidden[b][1], hidden[b][2])]
        eng = [(n, i) for n, i in nm if n[:3] in ("u0.", "u1.")]
        if not eng:
            if "props.vh" in srcff[b] or any(re.match(r"^u_obs\.", n) for n, _ in nm): counts["ghost"] = counts.get("ghost", 0) + 1; continue
            if nm: unknown.append(f"{nm[0][0]}[{nm[0][1]}]"); continue
            counts["temp"] = counts.get("temp", 0) + 1; continue          # no public name: a Yosys process temporary, required dead in the final model
        got = None
        for n, i in eng:
            pv_ = part_of(n[3:], i, size)
            if pv_ is not None: got = (int(n[1]), n, i, pv_); break
        if got is None:
            if all(re.match(GHOST, n[3:]) for n, _ in eng): counts["ghost"] = counts.get("ghost", 0) + 1; continue
            unknown.append(f"{eng[0][0]}[{eng[0][1]}]"); continue
        e, n, i, pv_ = got; counts[str(pv_)] = counts.get(str(pv_), 0) + 1
        if select(pv_): cls[e].append((n, i))
    return cls, unknown, counts


def build_m11u(ident):
    """m11u<P>[_canary]:<size>: the one-step unwinding of partition P (formal/pe2_s42/m11u_top.sv + m11u_obs.sv)"""
    v, size = ident.split(":"); canary = v.endswith("_canary"); P = int(v.replace("_canary", "")[-1]); work = os.path.join(BUILD, "models", ident.replace(":", "_")); t0 = time.time()
    if os.path.exists(work): shutil.rmtree(work)
    os.makedirs(work); defs = ["S4_ANY", "S42_DR_A"] + (["S42_CANARY"] if canary else []); d = " ".join("-D" + x for x in defs)
    q = dict(F.params(size), P=P); il = os.path.join(work, "base.il"); js = os.path.join(work, "base.json"); rb = os.path.join(work, "rb.json")
    FR.ys(f"read_verilog -formal -sv {d} {F42}m11u_top.sv {inst42()} {STUBS}\nchparam {' '.join(f'-set {a} {b}' for a, b in q.items())} m11u_top\nhierarchy -top m11u_top\nproc\nwrite_json {rb}\nflatten\n"
          f"rename -top m11u_top\nmemory_collect\nmemory_map\nwrite_rtlil -readable {il}\nwrite_json {js}\n", work, "base")
    par = CP.parse_yosys_json(rb); os.remove(rb); mod = json.load(open(js))["modules"]["m11u_top"]; f = []
    cls, unknown, counts = classify_ff(mod, size, lambda pv_: pv_ == P or pv_ == "both")
    if unknown: f.append(f"{ident}: UNCLASSIFIED FLIP-FLOP BITS: {unknown[:8]}")
    cls = {0: {P: cls[0]}, 1: {P: cls[1]}}
    pa, pb = cls[0][P], cls[1][P]
    if [x[0][3:] + str(x[1]) for x in pa] != [x[0][3:] + str(x[1]) for x in pb]: f.append(f"{ident}: the two copies' P-state lists differ")
    nets = mod["netnames"]; po = [("pout_a", i) for i in range(len(nets["pout_a"]["bits"]))]; pq = [("pout_b", i) for i in range(len(nets["pout_b"]["bits"]))]
    cell = cell_text("\\u_obs", "\\m11u_obs", dict(NP=len(pa), NO=len(po)), dict(clk="\\clk", pa=vec(pa), pb=vec(pb), oa=vec(po), ob=vec(pq), ga="\\gnt_a", gb="\\gnt_b"))
    new, _ = FR.edit(open(il).read(), lambda it: "keep", cell); pil = os.path.join(work, "patched.il"); open(pil, "w").write(new)
    lst = {kk: os.path.join(work, kk + ".txt") for kk in ("assert", "assume", "cover")}
    fj = os.path.join(work, "final.json")
    FR.ys(f"read_rtlil {pil}\nread_verilog -formal -sv {d} {F42}m11u_obs.sv\nhierarchy -top m11u_top\nprep -top m11u_top\nflatten\nopt_clean\nwrite_json {fj}\nasync2sync\nchformal -lower\ndffunmap\n" +
          "".join(f"tee -q -o {p_} select -list t:${kk}\n" for kk, p_ in lst.items()) + f"write_smt2 -wires {os.path.join(work, 'model.smt2')}\n", work, "model")
    os.remove(pil); os.remove(il); os.remove(js)
    live_tmp = temps_alive(fj); os.remove(fj)                       # a process temporary that was excluded must be dead (removed) in the final model
    if live_tmp: f.append(f"{ident}: EXCLUDED PROCESS TEMPORARIES SURVIVE IN THE MODEL: {live_tmp[:6]}")
    names = lambda p_: sorted(l.strip().split("/", 1)[-1] for l in open(p_) if l.strip()) if os.path.exists(p_) else []
    el = dict(asserts=names(lst["assert"]), assumes=names(lst["assume"]), covers=names(lst["cover"])); model = os.path.join(work, "model.smt2"); S4.rec_build(ident, round(time.time() - t0, 1), CP.sha(model))
    named = sorted(a for a in el["assumes"] if "props.vh:" not in a)
    want = sorted(["a_shape0", "a_shape0b", "a_shape1", "a_shape1b", "a_split", "a_pin", "a_pcf", "a_pwa", "a_pwb", "a_wrow", "u_obs.a_peq", "u_obs.a_grant", "u0.a_ixr", "u0.a_ixc", "u1.a_ixr", "u1.a_ixc"])
    if named != want: f.append(f"{ident}: NAMED ASSUMPTIONS {named}, expected {want}")
    exp = dict(asserts=2, assumes=len(want) + 2 * (2 * NLIST + 2 * 14), covers=1)
    for kk in exp:
        if len(el[kk]) != exp[kk]: f.append(f"{ident}: PROPERTY COUNT {kk}: expected {exp[kk]}, elaborated {len(el[kk])}")
    if len(pa) < 100: f.append(f"{ident}: implausibly small P state ({len(pa)} bits)")
    label = h = "-"
    try:
        rbm = dict(par); rbm.pop("m11u_top", None); h, label = CP.combine(S4.records(rbm, size))
    except CP.Refused as e: f.append(f"{ident}: CONFIGURATION REFUSED: {str(e)[-300:]}")
    return dict(model=model, sha=CP.sha(model), el={kk: len(x) for kk, x in el.items()}, label=label, hash=h, cuts=[], defines=defs, size=size, findings=f, kind="props",
                p_state_bits=len(pa), p_out_bits=len(po), classified_bits=counts)


def two_copy_finish(ident, work, il, d, obs_file, top, cell, f, t0):
    """insert the observer cell into the flattened model, build the SMT2 model, check that every excluded temporary is dead. -> (el, model path)"""
    new, _ = FR.edit(open(il).read(), lambda it: "keep", cell); pil = os.path.join(work, "patched.il"); open(pil, "w").write(new)
    lst = {kk: os.path.join(work, kk + ".txt") for kk in ("assert", "assume", "cover")}; fj = os.path.join(work, "final.json")
    FR.ys(f"read_rtlil {pil}\nread_verilog -formal -sv {d} {obs_file}\nhierarchy -top {top}\nprep -top {top}\nflatten\nopt_clean\nwrite_json {fj}\nasync2sync\nchformal -lower\ndffunmap\n" +
          "".join(f"tee -q -o {p_} select -list t:${kk}\n" for kk, p_ in lst.items()) + f"write_smt2 -wires {os.path.join(work, 'model.smt2')}\n", work, "model")
    os.remove(pil); os.remove(il)
    live_tmp = temps_alive(fj); os.remove(fj)
    if live_tmp: f.append(f"{ident}: EXCLUDED PROCESS TEMPORARIES SURVIVE IN THE MODEL: {live_tmp[:6]}")
    names = lambda p_: sorted(l.strip().split("/", 1)[-1] for l in open(p_) if l.strip()) if os.path.exists(p_) else []
    el = dict(asserts=names(lst["assert"]), assumes=names(lst["assume"]), covers=names(lst["cover"])); model = os.path.join(work, "model.smt2"); S4.rec_build(ident, round(time.time() - t0, 1), CP.sha(model))
    return el, model


def build_rel1(ident):
    """rel1[_canary]:<size>: lemma M7-L1 (formal/pe2_s42/rel1_top.sv + obs1.sv): every register of both copies compared"""
    v, size = ident.split(":"); canary = v.endswith("_canary"); work = os.path.join(BUILD, "models", ident.replace(":", "_")); t0 = time.time()
    if os.path.exists(work): shutil.rmtree(work)
    os.makedirs(work); defs = ["S4_ANY"] + (["S42_CANARY"] if canary else []); d = " ".join("-D" + x for x in defs)
    il = os.path.join(work, "base.il"); js = os.path.join(work, "base.json"); rb = os.path.join(work, "rb.json")
    mm = " ".join(f"rel1_top/u{i}.{x}" for x in ("ea_max", "rra", "rrb", "sea", "seb") for i in (0, 1))      # the operand buffers stay memories: they reach only the abstraction's free data (not compared, as in rel_top)
    FR.ys(f"read_verilog -formal -sv {d} {F42}rel1_top.sv {inst42()} {STUBS}\nchparam {' '.join(f'-set {a} {b}' for a, b in F.params(size).items())} rel1_top\nhierarchy -top rel1_top\nproc\nwrite_json {rb}\n"
          f"flatten\nrename -top rel1_top\nmemory_collect\nmemory_map {mm}\nwrite_rtlil -readable {il}\nwrite_json {js}\n", work, "base")
    par = CP.parse_yosys_json(rb); os.remove(rb); mod = json.load(open(js))["modules"]["rel1_top"]; os.remove(js); f = []
    cls, unknown, counts = classify_ff(mod, size, lambda pv_: pv_ not in ("loopvar",))
    if unknown: f.append(f"{ident}: UNCLASSIFIED FLIP-FLOP BITS: {unknown[:8]}")
    sa, sb = cls[0], cls[1]
    if [x[0][3:] + str(x[1]) for x in sa] != [x[0][3:] + str(x[1]) for x in sb]: f.append(f"{ident}: the two copies' state lists differ")
    left_mem = sorted(c["parameters"].get("MEMID", "").lstrip("\\") for c in mod["cells"].values() if c["type"].startswith("$mem"))
    if left_mem != sorted(f"u{i}.{x}" for x in ("bufA", "bufB0", "bufB1") for i in (0, 1)): f.append(f"{ident}: memories left unmapped: {left_mem}")
    nets = mod["netnames"]; oa = [("out_a", i) for i in range(len(nets["out_a"]["bits"]))]; ob = [("out_b", i) for i in range(len(nets["out_b"]["bits"]))]
    cell = cell_text("\\u_obs", "\\obs1", dict(NS=len(sa), NO=len(oa)), dict(clk="\\clk", sa=vec(sa), sb=vec(sb), oa=vec(oa), ob=vec(ob)))
    el, model = two_copy_finish(ident, work, il, d, F42 + "obs1.sv", "rel1_top", cell, f, t0)
    named = sorted(a for a in el["assumes"] if "props.vh:" not in a); want = sorted(["a_shape0", "a_shape1", "u_obs.a_seq", "u0.a_ixr", "u0.a_ixc", "u1.a_ixr", "u1.a_ixc"])
    if named != want: f.append(f"{ident}: NAMED ASSUMPTIONS {named}, expected {want}")
    exp = dict(asserts=2, assumes=len(want) + 2 * 2 * NLIST, covers=0)
    for kk in exp:
        if len(el[kk]) != exp[kk]: f.append(f"{ident}: PROPERTY COUNT {kk}: expected {exp[kk]}, elaborated {len(el[kk])}")
    label = h = "-"
    try:
        rbm = dict(par); rbm.pop("rel1_top", None); h, label = CP.combine(S4.records(rbm, size))
    except CP.Refused as e: f.append(f"{ident}: CONFIGURATION REFUSED: {str(e)[-300:]}")
    return dict(model=model, sha=CP.sha(model), el={kk: len(x) for kk, x in el.items()}, label=label, hash=h, cuts=[], defines=defs, size=size, findings=f, kind="props",
                state_bits=len(sa), out_bits=len(oa), classified_bits=counts)


SHARED_MEM = ("ea_max", "rra", "rrb", "bufA", "bufB0", "bufB1")      # memories both engines fill identically: u1 reads u0's copy (G-mem by construction)
NEVER_WRITTEN = ("ea_max", "bufA", "bufB0", "bufB1")                 # their write ports are tied off in pm2_top.sv: no write port may remain (audited)


def rtlil_cells(text):
    """[(start, end, type, name, {param: value}, {port: sigspec})] of the `cell` blocks of an RTLIL text (line indices)"""
    L = text.split("\n"); out = []; i = 0
    while i < len(L):
        m = re.match(r"  cell (\S+) (\S+)$", L[i])
        if m:
            j = i; par = {}; con = {}
            while L[j] != "  end":
                mp = re.match(r"    parameter \\(\S+) (.*)$", L[j]); mc = re.match(r"    connect \\(\S+) (.*)$", L[j])
                if mp: par[mp.group(1)] = mp.group(2)
                if mc: con[mc.group(1)] = mc.group(2)
                j += 1
            out.append((i, j, m.group(1), m.group(2), par, con)); i = j
        i += 1
    return out


def share_memories(text):
    """u1's reads of the SHARED_MEM memories read u0's copy; u1's write ports of rra / rrb are removed (their signals returned, to be compared with u0's). -> (text, ports)"""
    L = text.split("\n"); drop = set(); ports = {}; nrd = 0
    for (i, j, typ, name, par, con) in rtlil_cells(text):
        mid = par.get("MEMID", "")
        for x in SHARED_MEM:
            if typ.startswith("$memrd") and mid == f'"\\\\u1.{x}"':
                for k in range(i, j):
                    if L[k].startswith("    parameter \\MEMID"): L[k] = f'    parameter \\MEMID "\\\\u0.{x}"'; nrd += 1
            if typ.startswith("$memwr") and x in ("rra", "rrb") and mid in (f'"\\\\u0.{x}"', f'"\\\\u1.{x}"'):
                e = mid[4]; assert (e, x) not in ports, ("more than one write port", e, x); ports[(e, x)] = (con["EN"], con["ADDR"], con["DATA"])
                if e == "1": drop |= set(range(i, j + 1))
    assert sorted(ports) == [("0", "rra"), ("0", "rrb"), ("1", "rra"), ("1", "rrb")], sorted(ports)
    out = "\n".join(l for k, l in enumerate(L) if k not in drop)
    per = {x: len(re.findall(f'parameter \\\\MEMID "\\\\\\\\u0\\.{x}"', out)) for x in SHARED_MEM}
    return out, ports, nrd, per


def build_pm2x(ident):
    """m2s[_canary]:<size> (M2-L1) | m2d[_canary]:<size> (M2-L3): the product machine of formal/pe2_s4/pm2_top.sv with shared memories and formal/pe2_s42/pm2s_obs.sv"""
    v, size = ident.split(":"); canary = v.endswith("_canary"); v = v.replace("_canary", ""); work = os.path.join(BUILD, "models", ident.replace(":", "_")); t0 = time.time()
    if os.path.exists(work): shutil.rmtree(work)
    os.makedirs(work); defs = ["S4_ANY"] + (["S42_PM2D"] if v == "m2d" else []) + (["S42_CANARY"] if canary else []); d = " ".join("-D" + x for x in defs); r_, c_, k_ = SIZES[size]; q = F.params(size)
    il = os.path.join(work, "base.il"); js = os.path.join(work, "base.json"); rb = os.path.join(work, "rb.json"); f = []
    FR.ys(f"read_verilog -formal -sv {d} {S4.F4}pm2_top.sv {F.ENGR} {inst42()} {STUBS}\nchparam {' '.join(f'-set {a} {b}' for a, b in q.items())} pm_top\nhierarchy -top pm_top\nproc\nwrite_json {rb}\n"
          f"flatten\nrename -top pm_top\nwrite_rtlil -readable {il}\n", work, "base")
    par = CP.parse_yosys_json(rb); os.remove(rb)
    # write-port audit on the UNEDITED netlist: after constant propagation no write port of a NEVER_WRITTEN memory remains in either engine
    aj = os.path.join(work, "audit.json")
    FR.ys(f"read_rtlil {il}\nsetattr -set keep 1 t:$memrd*\nopt -full\nmemory_collect\nopt -full\nwrite_json {aj}\n", work, "audit")      # reads kept: every memory stays visible to the audit
    am = json.load(open(aj))["modules"]["pm_top"]; os.remove(aj)
    wr = {c["parameters"]["MEMID"].lstrip("\\"): c["connections"].get("WR_EN", []) for c in am["cells"].values() if c["type"].startswith("$mem_v2")}
    for x in NEVER_WRITTEN:
        for e in ("u0", "u1"):
            if any(b != "0" for b in wr.get(f"{e}.{x}", [])): f.append(f"{ident}: WRITE PORT AUDIT: a write enable of {e}.{x} is not the constant 0 after constant propagation (it must never be written to be shared)")
    text, ports, nrd, per = share_memories(open(il).read()); open(il, "w").write(text)
    # (review R-7 finding 10) every shared memory exists, was retargeted, and no read of u1's copy remains
    for x in SHARED_MEM:
        if f'"\\\\u1.{x}"' in "".join(l for l in text.split("\n") if "MEMID" in l and "$memwr" not in l) and any(("$memrd" in c[2]) and c[4].get("MEMID") == f'"\\\\u1.{x}"' for c in rtlil_cells(text)): f.append(f"{ident}: a read of u1.{x} remains after sharing")
    rd_rt = {x: sum(1 for c in rtlil_cells(text) if c[2].startswith("$memrd") and c[4].get("MEMID") == f'"\\\\u0.{x}"') for x in SHARED_MEM}
    if nrd == 0 or any(v == 0 for v in rd_rt.values()): f.append(f"{ident}: shared-memory reads missing: {rd_rt}")
    for x in NEVER_WRITTEN:
        for e in ("u0", "u1"):
            if f"{e}.{x}" not in wr: f.append(f"{ident}: WRITE PORT AUDIT: memory {e}.{x} absent")
    FR.ys(f"read_rtlil {il}\nwrite_json {js}\n", work, "json")
    mod = json.load(open(js))["modules"]["pm_top"]; os.remove(js)
    reg, ffq, pub = ff_registers(mod); reg = {n: len(b) for n, b in reg.items()}
    grp = {k: [] for k in ("s", "a", "r", "c", "l", "x", "d", "z")}; bad = []
    DATA = r"^(eb_max0|eb_max1)(\[\d+\])?$"                         # the B block maxima: registers (Yosys replaced these memories by registers), compared
    cls = lambda s: "s" if s in F.CTRL_SCALAR else "a" if re.match(F.CTRL_ARRAY, s) else "r" if re.match(F.CTRL_ROW, s) else "c" if re.match(F.CTRL_COL, s) else "l" if re.match(F.CTRL_CELL, s) else "x" if re.match(S4.REFR, s) else "d" if re.match(DATA, s) else None
    for n in sorted(reg):
        if n.startswith("u0.") and cls(n[3:]):
            if reg.get("u1." + n[3:]) != reg[n]: bad.append(f"{n}: no counterpart of the same width in u1")
            grp[cls(n[3:])].append((n[3:], reg[n]))
        elif n.startswith("u1.") and re.match(S4.PRODR, n[3:]): grp["z"].append((n[3:], reg[n]))
    miss = [s for s in F.CTRL_SCALAR if s not in [x[0] for x in grp["s"]]] + [s for s in ("cst", "pu", "hu", "su", "sq", "wra", "wrb") if s not in [x[0] for x in grp["x"]]]
    if bad or miss: f.append(f"{ident}: register selection: " + "; ".join((bad + [f"expected register not found: {m}" for m in miss])[:8]))
    nets = mod["netnames"]; outs = [(o, len(nets["u0." + o]["bits"])) for o in F.OUTS]
    ro = ("cf_ok", "cf_refused", "st_refused", "lc_fail", "abt_done", "cfg_state", "slk_valid", "slk_row", "slk_col"); outs += [(o, len(nets["u0." + o]["bits"])) for o in ro if "u0." + o in nets]
    if len(outs) != len(F.OUTS) + len(ro): f.append(f"{ident}: compared outputs missing")
    vg = lambda pre, L: "{ " + " ".join(f"\\{pre}{s}" for s, _ in reversed(L)) + " }" if L else "1'0"; wd = lambda L: max(1, sum(w for _, w in L))
    cin = [f"a_h[{i * (c_ + 1)}]" for i in range(r_)] + [f"v_h[{i * (c_ + 1)}]" for i in range(r_)] + [f"f_h[{i * (c_ + 1)}]" for i in range(r_)] + [f"b_v[{j}]" for j in range(c_)] + [f"cut_w[{j}]" for j in range(c_)] + ["en"]
    for x in cin:
        for e in ("u0.", "u1."):
            if e + x not in nets: f.append(f"{ident}: cell-input net {e + x} not found")
    cin = [x for x in cin if "u0." + x in nets and "u1." + x in nets]; ciw = [(x, len(nets["u0." + x]["bits"])) for x in cin]
    wp = lambda e: "{ " + " ".join(" ".join(ports[(e, x)]) for x in ("rra", "rrb")) + " }"
    P = dict(NO=wd(outs), NS=wd(grp["s"]), NA=wd(grp["a"]), NR=wd(grp["r"]), NC=wd(grp["c"]), NL=wd(grp["l"]), NX=wd(grp["x"]), ND=wd(grp["d"]), NZ=wd(grp["z"]), NW=2 * (8 + 32 + 8), NI=wd(ciw), R=r_, C=c_, RW=q["RW"], CW=q["CW"])
    con = dict(clk="\\clk", rst_n="\\rst_n", ao=vg("u0.", outs), bo=vg("u1.", outs), z=vg("u1.", grp["z"]), d0="\\u0.done [0]", d1="\\u0.done [1]", md="\\u0.mode", aw=wp("0"), bw=wp("1"), ai=vg("u0.", ciw), bi=vg("u1.", ciw))
    for g_, a_, b_ in (("s", "as", "bs"), ("a", "aa", "ba"), ("r", "ar", "br"), ("c", "ac", "bc"), ("l", "al", "bl"), ("x", "ax", "bx"), ("d", "ad", "bd")):
        con[a_] = vg("u0.", grp[g_]); con[b_] = vg("u1.", grp[g_])
    extra = []
    for nm, w in (("a_sea", 32), ("a_seb", 32), ("a_rra", 32), ("a_rrb", 32)): extra.append(f"  wire width {w} \\obs_{nm}"); con[nm] = f"\\obs_{nm}"
    rd = []
    for port, mem, addr, w, abits in (("sea_r", "u0.sea", "a_sea", 8, 32), ("sea_p", "u1.sea", "a_sea", 8, 32), ("seb_r", "u0.seb", "a_seb", 8, 32), ("seb_p", "u1.seb", "a_seb", 8, 32), ("rra_v", "u0.rra", "a_rra", 8, 32), ("rrb_v", "u0.rrb", "a_rrb", 8, 32)):
        extra.append(f"  wire width {w} \\obs_{port}"); con[port] = f"\\obs_{port}"
        rd.append(cell_text(f"\\obs_rd_{port}", "$memrd", {"MEMID": f'"\\\\{mem}"', "ABITS": abits, "WIDTH": w, "CLK_ENABLE": "1'0", "CLK_POLARITY": "1'1", "TRANSPARENT": "1'0"},
                            {"CLK": "1'x", "EN": "1'1", "ADDR": f"\\obs_{addr}", "DATA": f"\\obs_{port}"}))
    for p_, n_ in (("sv", "u1.sv"), ("su", "u1.su"), ("sq", "u1.sq"), ("slot_g", "u0.slot_g"), ("prow", "u0.prow")): con[p_] = f"\\{n_}"
    con["ov"] = "\\u0.out_valid"; con["eb_r"] = "{ " + " ".join(f"\\u0.g_conv[{j}].ebase" for j in reversed(range(c_))) + " }"; con["eb_p"] = "{ " + " ".join(f"\\u1.g_conv[{j}].ebase" for j in reversed(range(c_))) + " }"
    for n_ in ("u1.sv", "u1.su", "u1.sq", "u0.slot_g", "u0.prow", "u0.out_valid") + tuple(f"u{e}.g_conv[{j}].ebase" for e in (0, 1) for j in range(c_)):
        if n_ not in nets: f.append(f"{ident}: net {n_} not found")
    cell = "\n".join(extra + rd + [cell_text("\\u_obs", "\\pm2s_obs", P, con)])
    el, model = two_copy_finish(ident, work, il, d, F42 + "pm2s_obs.sv", "pm_top", cell, f, t0)
    named = sorted(a for a in el["assumes"] if "props.vh:" not in a)
    want = sorted(["a_reset", "a_shape0", "a_shape1", "u_obs.a_init_data", "u1.a_ixr", "u1.a_ixc"] + (["u_obs.a_r", "u_obs.a_c"] + [f"u_obs.{e}" for e in ("e_data", "e_out", "e_scalar", "e_job", "e_row", "e_col", "e_cell", "e_ref", "e_tied", "e_wport", "e_cin")] if v == "m2d" else []))
    if named != want: f.append(f"{ident}: NAMED ASSUMPTIONS {named}, expected {want}")
    exp = dict(asserts=(3 if v == "m2d" else 11) + (1 if canary else 0), assumes=len(want) + 2 * NLIST, covers=1 if v == "m2d" else 2)
    for kk in exp:
        if len(el[kk]) != exp[kk]: f.append(f"{ident}: PROPERTY COUNT {kk}: expected {exp[kk]}, elaborated {len(el[kk])}")
    label = h = "-"
    try:
        rbm = dict(par); rbm.pop("pm_top", None); eng = [("mx_stream_r", rbm.pop("mx_stream_r"))]
        recs = F.records(dict({k: x for k, x in rbm.items() if k != "mx_stream_p"}, **dict(eng)), size, mods=("mx_stream_r",)) + F.records({"mx_stream_r": rbm["mx_stream_p"]}, size); h, label = CP.combine(recs)
    except CP.Refused as e: f.append(f"{ident}: CONFIGURATION REFUSED: {str(e)[-300:]}")
    return dict(model=model, sha=CP.sha(model), el={kk: len(x) for kk, x in el.items()}, label=label, hash=h, cuts=[], defines=defs, size=size, findings=f, kind="props",
                compared_bits=P, shared_reads_retargeted=nrd)


# ---------------------------------------------------------------- the preregistered plan (docs/283 section 4)
NEG_OK = {"g42": {"default": {"p_canary"}, "m6a": {"m6_ghost"}}, "rel1": {"u_obs.r_state", "u_obs.r_out"}, "m11u": {"u_obs.u_state", "u_obs.u_out"}, "m2s": {"u_obs.p_canary"}, "m2d": {"u_obs.p_canary"}, "cell42": {"p_canary"}}
NEG_MUST = {"rel1": {"u_obs.r_state"}}                              # the relation's control must fail on STATE (the Stage 4.1 review rule)


def plan42():
    P = []
    def j(name, alloc, model, mode, depth, limit, needs=(), **kw):
        P.append(dict(name=name, allocation=alloc, model=model, mode=mode, depth=depth, limit=limit, needs=list(needs), stage="4.2", **kw))
    lc = lambda s: [f"e2_lc2_base_{s}", f"e2_lc2_ind_{s}"]
    def ladder(pre, g, alloc, L, extra=lambda s: [], cover_depth=26, canary_depth=26):     # L: 4x4 (base, ind, cover, canary), 16 (base, ind), 64 (base, ind)
        need = lambda s: lc(s) + extra(s)
        j(f"{pre}_base_4x4k4", alloc, f"g42:{g}:4x4k4", "bmc", 10, L[0], need("4x4k4")); j(f"{pre}_ind_4x4k4", alloc, f"g42:{g}:4x4k4", "induction", 2, L[1], [f"{pre}_base_4x4k4"] + need("4x4k4"))
        j(f"{pre}_cover_4x4k4", alloc, f"g42:{g}:4x4k4", "cover", cover_depth, L[2], need("4x4k4")); j(f"{pre}_canary_4x4k4", alloc, f"g42:{g}_canary:4x4k4", "bmc", canary_depth, L[3], need("4x4k4"), expect="NEGATIVE")
        j(f"{pre}_base_16x16k128", alloc, f"g42:{g}:16x16k128", "bmc", 4, L[4], [f"{pre}_ind_4x4k4"] + need("16x16k128")); j(f"{pre}_ind_16x16k128", alloc, f"g42:{g}:16x16k128", "induction", 2, L[5], [f"{pre}_base_16x16k128"] + need("16x16k128"))
        j(f"{pre}_base_64x64k128", alloc, f"g42:{g}:64x64k128", "bmc", 4, L[6], [f"{pre}_ind_16x16k128"] + need("64x64k128")); j(f"{pre}_ind_64x64k128", alloc, f"g42:{g}:64x64k128", "induction", 2, L[7], [f"{pre}_base_64x64k128"] + need("64x64k128"))
    est = lambda pre: (lambda s: [f"{pre}_base_{s}", f"{pre}_ind_{s}"])
    # MA-9 structural (0 s): the instrumented copy reads only; the 16 x 16 cell-instance correspondence (P11 of M-5)
    for s in SIZES: j(f"s42_st_inst42_{s}", "MA-9", f"st42:{s}", "structural", 0, 0)
    j("s42_m5_inst_16x16k128", "MA-9", "inst:16x16k128", "structural", 0, 0)
    # MA-2 (350): M6-L0, the drain lemma (assumed by M-8, M-6 derivation and the M-11 unwinding)
    ladder("s42_dr", "dr", "MA-2", (30, 30, 20, 20, 40, 40, 60, 110), cover_depth=20, canary_depth=14)
    # MA-4 (870 of 940): M-5 per-cell accounting: the head lemma, then the chain and cell lemma (which assumes it)
    ladder("s42_m5h", "m5h", "MA-4", (20, 20, 30, 20, 30, 30, 40, 80), cover_depth=26, canary_depth=20)
    # amendment 11 (docs/283 section 10): the four 4 x 4 checks of s42_m5h stay as records of the earlier model; its 16 x 16 / 64 x 64 checks never started and are withdrawn;
    # the head lemma with m5_idle_noslot is the new ladder s42_m5h2
    P[:] = [q for q in P if q["name"] not in {"s42_m5h_base_16x16k128", "s42_m5h_ind_16x16k128", "s42_m5h_base_64x64k128", "s42_m5h_ind_64x64k128"}]
    for q in P:
        if q["name"].startswith("s42_m5h_"): q["superseded_by"] = "s42_m5h2"
    ladder("s42_m5h2", "m5h", "MA-4", (20, 20, 30, 20, 30, 30, 40, 80), cover_depth=26, canary_depth=20)
    j("s42_m5h_ind_4x4k4__trace", "MA-4", "g42:m5h:4x4k4", "induction", 2, 30, [], trace=True, expect="NEGATIVE", reason="DIAGNOSTIC of s42_m5h_ind_4x4k4 (failed on m5_hgm_cm): the identical model and depth with the counterexample written; never evidence")
    j("s42_m5h2_ind_4x4k4__trace", "MA-4", "g42:m5h:4x4k4", "induction", 2, 30, [], trace=True, expect="NEGATIVE", reason="DIAGNOSTIC of s42_m5h2_ind_4x4k4 (failed on m5_acct): the identical model and depth with the counterexample written; never evidence")
    # amendment 13 (docs/286, Stage 4.3 release docs/285 section 3): the four 4 x 4 checks of s42_m5h2 stay as records of the amendment 11 model; its 16 x 16 / 64 x 64 checks
    # never started and are withdrawn; the head lemma with m5_first is the new ladder s42_m5h3; s42_m5c (never attempted) now needs s42_m5h3 at its size
    P[:] = [q for q in P if q["name"] not in {"s42_m5h2_base_16x16k128", "s42_m5h2_ind_16x16k128", "s42_m5h2_base_64x64k128", "s42_m5h2_ind_64x64k128"}]
    for q in P:
        if q["name"].startswith("s42_m5h2_") and "__trace" not in q["name"]: q["superseded_by"] = "s42_m5h3"
    n0 = len(P); ladder("s42_m5h3", "m5h", "MA-4", (20, 20, 30, 20, 30, 30, 40, 80), cover_depth=26, canary_depth=20)
    ladder("s42_m5c", "m5c", "MA-4", (30, 30, 40, 30, 60, 60, 100, 245), extra=est("s42_m5h3"))     # 245 (review R-8): 5 s margin under the 870 s cap for timeout overrun
    for q in P[n0:]: q["stage"] = "4.3"; q["release"] = "docs/285"; q["preregistration"] = "docs/286"
    assert sum(q["limit"] for q in P[n0:]) == S43_MA4_CAP - S43_MARGIN, sum(q["limit"] for q in P[n0:])
    # MA-7 (650): M-8 drain timing, ownership and the cleanup rank (assumes the drain lemma)
    ladder("s42_m8", "m8", "MA-7", (30, 30, 60, 30, 60, 60, 100, 280), extra=est("s42_dr"))
    # MA-5 (290): M6-L2 association at 64 x 64 (the s41_sca hold lines assumed where established)
    j("s42_m6a_canary_4x4k4", "MA-5", "g42:m6a_canary:4x4k4", "bmc", 14, 30, lc("4x4k4") + est("s41_sca")("4x4k4"), expect="NEGATIVE")
    j("s42_m6a_base_64x64k128", "MA-5", "g42:m6a:64x64k128", "bmc", 4, 60, lc("64x64k128") + est("s41_sca")("64x64k128"))
    j("s42_m6a_ind_64x64k128", "MA-5", "g42:m6a:64x64k128", "induction", 2, 200, ["s42_m6a_base_64x64k128"] + lc("64x64k128") + est("s41_sca")("64x64k128"))
    # MA-6 (510): M6-L1 derivation (free: induction steps of a combinational property), M6-L3 frame conditions and slot allocation
    j("s42_m6d_canary_4x4k4", "MA-6", "g42:m6d_canary:4x4k4", "bmc", 20, 30, lc("4x4k4") + est("s42_dr")("4x4k4"), expect="NEGATIVE")
    j("s42_m6d_ind_16x16k128", "MA-6", "g42:m6d:16x16k128", "induction", 2, 60, lc("16x16k128") + est("s42_dr")("16x16k128"))
    j("s42_m6d_ind_64x64k128", "MA-6", "g42:m6d:64x64k128", "induction", 2, 150, lc("64x64k128") + est("s42_dr")("64x64k128"))
    j("s42_m6f_ind_16x16k128", "MA-6", "g42:m6f:16x16k128", "induction", 2, 50, lc("16x16k128")); j("s42_m6f_ind_64x64k128", "MA-6", "g42:m6f:64x64k128", "induction", 2, 90, lc("64x64k128"))
    j("s42_m6sf_base_16x16k128", "MA-6", "g42:m6sf:16x16k128", "bmc", 4, 20, lc("16x16k128")); j("s42_m6sf_ind_16x16k128", "MA-6", "g42:m6sf:16x16k128", "induction", 2, 20, ["s42_m6sf_base_16x16k128"] + lc("16x16k128"))
    j("s42_m6sf_base_64x64k128", "MA-6", "g42:m6sf:64x64k128", "bmc", 4, 40, lc("64x64k128")); j("s42_m6sf_ind_64x64k128", "MA-6", "g42:m6sf:64x64k128", "induction", 2, 50, ["s42_m6sf_base_64x64k128"] + lc("64x64k128"))
    # MA-3 (490): M7-L1 one transition from the same arbitrary state (BMC over cycles 0 and 1), controls, refusal covers from reset at 16 x 16 (the Stage 4.1 relation model)
    # amendment E-7 (docs/283 section 6, before any of these started): a clocked immediate assertion is checked one solver step after the cycle whose values it reads, so the
    # cycle-1 equality needs BMC depth 3 (steps 0..2), not 2
    for s, lim in (("4x4k4", 30), ("16x16k128", 60), ("64x64k128", 250)): j(f"s42_m7_one_{s}", "MA-3", f"rel1:{s}", "bmc", 3, lim, lc(s))
    j("s42_m7_canary_4x4k4", "MA-3", "rel1_canary:4x4k4", "bmc", 3, 30, lc("4x4k4"), expect="NEGATIVE"); j("s42_m7_canary_64x64k128", "MA-3", "rel1_canary:64x64k128", "bmc", 3, 60, lc("64x64k128"), expect="NEGATIVE")
    j("s42_m7_cover_16x16k128", "MA-3", "rel:16x16k128", "cover", 8, 60)
    # MA-1 (1,005): M-2 output-data correspondence: M2-L1 (control, write ports, cell-array inputs; shared memories), M2-L3 (snapshot refinement and converter scale)
    for v, L in (("m2s", (30, 60, 30, 30, 40, 100, 60, 300)), ("m2d", (20, 30, None, 30, 30, 60, 40, 145))):
        pre = f"s42_{v}"; nd = (lambda s: [f"s42_m2s_base_{s}", f"s42_m2s_ind_{s}"]) if v == "m2d" else (lambda s: [])
        j(f"{pre}_base_4x4k4", "MA-1", f"{v}:4x4k4", "bmc", 6, L[0], nd("4x4k4")); j(f"{pre}_ind_4x4k4", "MA-1", f"{v}:4x4k4", "induction", 2, L[1], [f"{pre}_base_4x4k4"] + nd("4x4k4"))
        if L[2]: j(f"{pre}_cover_4x4k4", "MA-1", f"{v}:4x4k4", "cover", 14, L[2], nd("4x4k4"))
        j(f"{pre}_canary_4x4k4", "MA-1", f"{v}_canary:4x4k4", "bmc", 14, L[3], nd("4x4k4"), expect="NEGATIVE")
        j(f"{pre}_base_16x16k128", "MA-1", f"{v}:16x16k128", "bmc", 2, L[4], [f"{pre}_ind_4x4k4"] + nd("16x16k128")); j(f"{pre}_ind_16x16k128", "MA-1", f"{v}:16x16k128", "induction", 2, L[5], [f"{pre}_base_16x16k128"] + nd("16x16k128"))
        j(f"{pre}_base_64x64k128", "MA-1", f"{v}:64x64k128", "bmc", 2, L[6], [f"{pre}_ind_16x16k128"] + nd("64x64k128")); j(f"{pre}_ind_64x64k128", "MA-1", f"{v}:64x64k128", "induction", 2, L[7], [f"{pre}_base_64x64k128"] + nd("64x64k128"))
    # MA-8 (150 of 420): M-11 one-step unwinding per partition at 4 x 4 (free states, BMC over cycles 0 and 1), controls, reachability covers from reset
    for p in (0, 1):
        j(f"s42_m11u{p}_4x4k4", "MA-8", f"m11u{p}:4x4k4", "bmc", 3, 30, lc("4x4k4") + est("s42_dr")("4x4k4"))          # depth 3: amendment E-7
        j(f"s42_m11u{p}_canary_4x4k4", "MA-8", f"m11u{p}_canary:4x4k4", "bmc", 3, 30, lc("4x4k4") + est("s42_dr")("4x4k4"), expect="NEGATIVE")
    j("s42_m11c_cover_4x4k4", "MA-8", "g42:m11c:4x4k4", "cover", 26, 30, lc("4x4k4"))
    # MA-8 (130): D-3 interlock completeness (a combinational property: induction steps), control at 4 x 4 (the other context), reachability of a shared B0 read
    j("s42_ilk_canary_4x4k4", "MA-8", "g42:ilk_canary:4x4k4", "bmc", 10, 20, lc("4x4k4"), expect="NEGATIVE"); j("s42_ilk_cover_4x4k4", "MA-8", "g42:ilk:4x4k4", "cover", 20, 20, lc("4x4k4"))
    for s_, lb, li in (("4x4k4", 10, 20), ("16x16k128", 10, 30), ("64x64k128", 20, 40)):        # (review R-7 finding 12) two lines are inductive, not combinational: base cases added
        j(f"s42_ilk_base_{s_}", "MA-8", f"g42:ilk:{s_}", "bmc", 4, lb, lc(s_)); j(f"s42_ilk_ind_{s_}", "MA-8", f"g42:ilk:{s_}", "induction", 2, li, [f"s42_ilk_base_{s_}"] + lc(s_))
    # SA-1 (180 of 240): cell stall invariance
    j("s42_cell_bmc", "SA-1", "cell42", "bmc", 3, 60); j("s42_cell_canary", "SA-1", "cell42_canary", "bmc", 3, 60, expect="NEGATIVE"); j("s42_cell_cover", "SA-1", "cell42", "cover", 3, 60)
    # amendment E-7: s42_cell_bmc (depth 3) checked s_hold only; s_shift / s_acc (cycle 2) are read in solver step 3; s42_cell_cover was VACUOUS for the same reason.
    # Reformulated with depth 4, committed before they start; the depth-3 results stay recorded (s42_cell_bmc establishes s_hold only)
    j("s42_cell_bmc__r2", "SA-1", "cell42", "bmc", 4, 30, ["s42_cell_canary"], reason="erratum E-7: depth 3 did not reach the cycle-2 assertions"); j("s42_cell_cover__r2", "SA-1", "cell42", "cover", 4, 30, reason="erratum E-7: the cycle-2 cover is read in solver step 3")
    for a in APPROVED:                                              # checks already started count with their recorded cost, the others with their limit
        led = [json.loads(l) for l in open(LEDGER)] if os.path.exists(LEDGER) else []; cost = {e["name"]: e["cost"] for e in led if e["event"] == "result"}
        L = [cost.get(p["name"], p["limit"]) for p in P if p["allocation"] == a]
        assert not L or (max(L) <= ALLOC[a]["per_job"] and sum(L) <= APPROVED[a]), (a, sum(L))
    assert len({p["name"] for p in P}) == len(P) and not S4.check_plan_depths(P)
    return P


def build(m):
    k = m.split(":")[0]
    if k == "g42": return build_g42(m)
    if k == "st42": return build_st42(m)
    if k.startswith("cell42"): return build_cell(m)
    if k.startswith("rel1"): return build_rel1(m)
    if k.startswith("m11u"): return build_m11u(m)
    if k.startswith("m2s") or k.startswith("m2d"): return build_pm2x(m)
    return S4.build(m)                                              # the recorded Stage 4 / 4.1 builders (inst:16x16k128, rel:16x16k128)


def tags42():
    """line -> tag of the Stage 4.2 property file (the trailing `// [tag]`)"""
    out = {}
    for i, l in enumerate(open(os.path.join(ROOT, PROPS42))):
        m = re.search(r"// \[(\w+)\]", l)
        if m: out[i + 1] = m.group(1)
    return out


def negative_ok(model, failed):
    """a negative control is FOUND only if every failed assertion is one of the control's own (per model kind); the relation's control must fail on state"""
    k = model.split(":")[0].replace("_canary", ""); k = "m11u" if k.startswith("m11u") else k
    if k == "g42":
        g = model.split(":")[1].replace("_canary", ""); ok = NEG_OK["g42"].get(g, NEG_OK["g42"]["default"]); t = tags42()
        def tag(a):
            mm = re.search(r"s42_props\.vh:(\d+)", a)
            return t.get(int(mm.group(1))) if mm else None
        return bool(failed) and all(tag(a) in ok for a in failed)
    ok = NEG_OK[k]; must = NEG_MUST.get(k, set()); hit = lambda a, x: a == x or a.endswith("." + x.split(".")[-1]) or a == x.split(".")[-1]
    return bool(failed) and all(any(hit(a, x) for x in ok) for a in failed) and all(any(hit(a, x) for a in failed) for x in must)


def pre_committed():
    f = []
    def g(*a):
        r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True)
        if r.returncode: f.append(f"git {' '.join(a[:3])}: exit {r.returncode}: {r.stderr.strip()[:200]}")
        return r.stdout
    try:
        if json.loads(g("show", "HEAD:results/pe2_s4/plan_formal_s42.json"))["checks"] != json.loads(json.dumps(plan42())): f.append("results/pe2_s4/plan_formal_s42.json in HEAD is not the plan of this runner")
    except Exception:
        f.append("results/pe2_s4/plan_formal_s42.json is not committed")
    if not g("log", "--format=%H", "-1", "--", "docs/283_pe2_stage4_2_revised_contract_decisions_and_preregistration.md").strip(): f.append("the preregistration docs/283 is not committed")
    dirty = g("status", "--short", "--", "tools", "formal", "pe2", "docs/283_pe2_stage4_2_revised_contract_decisions_and_preregistration.md").strip()
    if dirty: f.append("uncommitted changes in the tools, the harness, the engine or the preregistration: " + dirty[:300])
    try: V.snapshot()
    except Exception as e: f.append(f"pinned snapshot: {e}")
    return f + [f"source missing: {s}" for s in SRC if not os.path.exists(os.path.join(ROOT, s))]


def run(alloc, rung=None, prefix=None):
    PL = plan42(); P = [p for p in PL if p["allocation"] == alloc and (rung is None or p["model"].endswith(rung) or (rung == "4x4k4" and p["model"].startswith("cell42"))) and (prefix is None or p["name"].startswith(prefix))]
    b = X.Batch(STAGE, LEDGER, ALLOC); done = set(b.started()); P = S4.dep_order([p for p in P if p["name"] not in done]); built = {}; early = []
    if not P: print(alloc, "nothing left to start"); return {}
    if alloc == "MA-4":                                             # Stage 4.3 (docs/285 section 3): verify the exact MA-4 balance first; below the release, stop and report
        left = round(ALLOC["MA-4"]["total"] - b.used("MA-4"), 1); want = sum(p["limit"] for p in P if p.get("stage") == "4.3")
        res = b.results(); spent43 = round(sum(res[q["name"]]["cost"] for q in PL if q.get("stage") == "4.3" and q["name"] in res), 1)   # review R-8b: exact aggregate
        if any(p.get("stage") != "4.3" for p in P) or want > S43_MA4_CAP - S43_MARGIN or left < want + S43_MARGIN or spent43 + want > S43_MA4_CAP:
            print(f"MA-4: STOP before starting: remaining balance {left} s, requested {want} s (cap {S43_MA4_CAP} s); checks {[p['name'] for p in P if p.get('stage') != '4.3']} are not of the Stage 4.3 release"); return {}
        print(f"MA-4: remaining balance {left} s >= requested {want} s; Stage 4.3 recorded {spent43} s + pending {want} s <= cap {S43_MA4_CAP} s")
    def pre_static():
        early.extend(S4.C.pre_tools() + pre_committed()); return list(early)
    def pre_build():
        if early: return []
        f = []
        for m in dict.fromkeys(p["model"] for p in P):
            try: built[m] = build(m); f += built[m]["findings"]
            except Exception as e: f.append(f"model {m}: BUILD FAILED: {type(e).__name__}: {e}"[-700:])
        for m in [m for m in built if "_canary" in m]:                  # a negative-control model must differ from its plain model (erratum E-5)
            plain = m.replace("_canary", "")
            try:
                if plain not in built: built[plain] = build(plain); f += built[plain]["findings"]
                if built[plain]["sha"] == built[m]["sha"]: f.append(f"{m}: NEGATIVE CONTROL INEFFECTIVE: its model is identical to {plain} (sha {built[m]['sha'][:12]})")
            except Exception as e: f.append(f"model {plain} (control comparison): BUILD FAILED: {type(e).__name__}: {e}"[-700:])
        return f
    def job(p):
        def execute(ctx):
            m = built[p["model"]]
            man = V.manifest(STAGE, "formal__" + p["name"], [os.path.join(ROOT, x) for x in SRC], dict({k: v for k, v in p.items() if k != "name"}, model_sha256=m["sha"], cuts=m["cuts"], defines=m["defines"]), f"python3 tools/pe2_s42_formal.py run {alloc}", out=os.path.join(RES, "manifests"))
            if p["mode"] == "structural":
                stt, cost, d = S4.ex_struct(m); return stt, cost, dict(d, manifest=man["name"], config_label=m["label"], config_hash=m["hash"], size=m["size"])
            kept = os.path.join(RES, "solver_logs", p["name"] + ".log"); os.makedirs(os.path.dirname(kept), exist_ok=True)
            vcd = os.path.join(RES, "traces", p["name"] + ".vcd") if p.get("trace") else None      # a diagnostic: the identical check with the counterexample written
            if vcd: os.makedirs(os.path.dirname(vcd), exist_ok=True)
            stt, cost, d = S4.smtbmc_kept(m["model"], p["mode"], p["depth"], p["limit"], kept, vcd)
            if vcd: d["trace"] = os.path.relpath(vcd, ROOT) if os.path.exists(vcd) else None
            d["solver_log"] = os.path.relpath(kept, ROOT); d["solver_log_sha256"] = CP.sha(kept)
            if stt in ("PASS", "FAIL"):
                lg = open(kept).read()
                if S4.log_status(lg) != stt: stt = "ERROR"; d["tail"] = f"runner status disagrees with the solver log ({S4.log_status(lg)})"
                elif p["mode"] == "cover":
                    rc, uc, _ = S4.cover_cells(lg); d["covers_reached_cells"] = rc; d["covers_unreached"] = uc; d["covers_reached"] = rc
            if p.get("expect") == "NEGATIVE" and not p.get("trace") and stt == "FAIL" and not negative_ok(p["model"], d["asserts_failed"]):
                stt = "ERROR"; d["tail"] = f"negative control model: assertions other than the control's own failed: {d['asserts_failed'][:6]}"
            if p["mode"] == "cover" and (stt == "FAIL" or (stt == "PASS" and (d["covers_unreached"] or len(d["covers_reached"]) != m["el"]["covers"]))): stt = "VACUOUS"
            return stt, cost, dict(manifest=man["name"], model_sha256=m["sha"], config_label=m["label"], config_hash=m["hash"], elaborated=m["el"], cuts=m["cuts"], defines=m["defines"], size=m["size"], mode=p["mode"], depth=p["depth"],
                                   detail=str(d.get("asserts_failed") or d.get("covers_unreached") or d.get("tail") or ""), **{k: d[k] for k in ("command", "covers_reached", "covers_unreached", "asserts_failed", "cover_steps", "solver_log", "solver_log_sha256", "last_step", "trace") if k in d},
                                   **{k: m[k] for k in ("p_state_bits", "p_out_bits", "state_bits", "out_bits", "classified_bits", "compared_bits", "shared_reads_retargeted") if k in m})
        return dict(name=p["name"], allocation=p["allocation"], limit=p["limit"], kind="formal", expect=p.get("expect", "PASS"), essential=True, needs=p["needs"], execute=execute, info=dict(model=p["model"], mode=p["mode"], depth=p["depth"]))
    out = b.run([job(p) for p in P], checks=[pre_static, pre_build])
    print(json.dumps(b.accounting()[alloc]))
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["plan"]:
        os.makedirs(RES, exist_ok=True); json.dump(dict(stage=STAGE, release="docs/282", preregistration="docs/283", stage43=dict(release="docs/285", preregistration="docs/286", ma4_cap=S43_MA4_CAP), policy=X.POLICY, allocations=ALLOC, approved=APPROVED, used_at_preregistration=USED_AT_PREREG, checks=plan42()), open(os.path.join(RES, "plan_formal_s42.json"), "w"), indent=1)
        print(len(plan42()), {a_: sum(p["limit"] for p in plan42() if p["allocation"] == a_) for a_ in APPROVED})
    elif len(a) == 2 and a[0] == "build":
        b = build(a[1]); print(json.dumps({k: v for k, v in b.items() if k not in ("mods",)}, indent=1, default=str)[:3000])
    elif len(a) in (2, 3, 4) and a[0] == "run" and a[1] in ALLOC:
        run(a[1], a[2] if len(a) >= 3 else None, a[3] if len(a) == 4 else None)
    else:
        sys.exit(__doc__)
