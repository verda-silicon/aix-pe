#!/usr/bin/env python3
"""PE-2 Stage 4.6 evidence campaign (owner's decision docs/299; preregistration docs/300): the new models, their preflight audit and their execution.

    python3 tools/pe2_s46_formal.py plan                  -> results/pe2_s4/plan_formal_s46.json (builds and runs nothing)
    python3 tools/pe2_s46_formal.py build <MODEL>         builds one model and prints its audit (no solver)
    python3 tools/pe2_s46_formal.py run <ALLOC> [PREFIX]  the Stage 4.6 checks of ONE allocation, each ONCE, through tools/pe2_exec.py policy 2

Allocations (docs/299 section 7: 838 s, no transfer):  MA-7   200 s  RF-1: M8-T with ILK-0, then M8-L, M8-A (docs/291 limits 72 / 94 / 34; charged to MA-7)
                                                       R46-L  165 s  LC-W: 16 x 16 and 64 x 64 base and step, the two 4 x 4 cover reformulations (unreleased reserve)
                                                       R46-D   80 s  the live-write drain prerequisite S42_DR at 4 x 4 under the grant cut (unreleased reserve)
                                                       R46-X4  50 s, R46-X16 70 s, R46-X64 120 s  XK-0 (unreleased reserve)
                                                       R46-O   88 s  RF-2: the two 4 x 4 output-component checks and their controls (unreleased reserve)
                                                       R45-I   65 s  of its Stage 4.5 balance: the new I-2 control, then the two unlaunched steps
Like tools/pe2_s45_formal.py this runner PATCHES NOTHING: it has its own execution loop and reads the earlier runners' functions only. No retry: a reformulation is a NEW
name in a plan a human committed before it is started."""
import json, os, re, shutil, subprocess, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import pe2_s42_formal as T  # noqa: E402
import pe2_s44_formal as S44  # noqa: E402
import pe2_s44_m8 as M8  # noqa: E402
import pe2_s44_m11 as M11  # noqa: E402
import pe2_s45_formal as S45  # noqa: E402
V, CP, X, F, S4, FR = T.V, T.CP, T.X, T.F, T.S4, T.FR

STAGE46 = "4.6"
CAPS = {"MA-7": 200, "R46-L": 165, "R46-D": 80, "R46-X4": 50, "R46-X16": 70, "R46-X64": 120, "R46-O": 88, "R45-I": 65}
assert sum(CAPS.values()) == 838
USED_AT_PREREG = {"MA-7": 196.9, "R45-I": 41.6}                                     # ledger use of the two existing allocations before Stage 4.6 (1,238 lines; checked by the plan test)
PER_JOB = {"MA-7": 30, "R46-L": 60, "R46-D": 28, "R46-X4": 15, "R46-X16": 20, "R46-X64": 50, "R46-O": 24, "R45-I": 30}
ALLOC46 = {a: dict(total=round(USED_AT_PREREG.get(a, 0.0) + CAPS[a], 1), per_job=PER_JOB[a]) for a in CAPS}      # a NEW dictionary: no earlier runner's table is modified
RESERVE = dict(before=2558.2, released=165 + 80 + 50 + 70 + 120 + 88, after=round(2558.2 - (165 + 80 + 50 + 70 + 120 + 88), 1))
F46 = "formal/pe2_s46/"; PROPS46 = F46 + "s46_props.vh"; TOPLW6 = F46 + "fc_top_lw6.sv"; M11TOP = F46 + "m11_top_lw.sv"; M11OBS = F46 + "m11o_obs.sv"
M8PROPS = M8.PROPS44; PROPS45 = S45.PROPS45; TOPLW = S45.TOPLW
BUILD46 = os.path.join(ROOT, "build", T.STAGE, "formal46")
PLAN46 = os.path.join(T.RES, "plan_formal_s46.json"); PREREG = "docs/300_pe2_stage4_6_preregistration.md"
SRC46 = S45.SRC45 + ["tools/pe2_s46_formal.py", PROPS46, TOPLW6, M11TOP, M11OBS]
LWN = S45.LWN
NL = 2 * T.NLIST


# ---------------------------------------------------------------- single-engine property groups: g46:<group>:<size>
def _xkn(size):
    r, c, _ = T.SIZES[size]
    return 2 * 5 + 1 + r + 2 * c                                                   # + [xk_sh] (review R-12 finding 1)


def _m8(g, canary):
    return lambda size: (lambda a, u, c: (a, u + NL + 3, c))(*M8._cnt(g)(size, canary))       # the Stage 4.4 counts + the lifecycle list + the three ILK-0 lines (assumed)


XKT = {"xk_pv", "xk_pk", "xk_hkl", "xk_hk", "xk_hv", "xk_row", "xk_sh", "xk_y0", "xk_y1"}
GROUPS46 = {
    # RF-1 (MA-7): the docs/291 groups with ILK-0 (established in Stage 4.5, nothing assumed) as an assumed premise; the tied top formal/pe2_s4/fc_top_p.sv
    "m8t":    dict(defines=["S4_ANY", "S44_M8T", "S42_DR_A", "S45_ILK0_A"], top=None, named=[], cut=lambda s: [], counts=_m8("m8t", False)),
    "m8t_c":  dict(defines=["S4_ANY", "S44_M8T", "S42_DR_A", "S45_ILK0_A", "S44_CANARY"], top=None, named=[], cut=lambda s: [], counts=_m8("m8t", True), ctrl=("m8_props.vh", {"p_canary44"}), plain="m8t"),
    "m8l":    dict(defines=["S4_ANY", "S44_M8L", "S44_M8T_A", "S42_DR_A", "S42_M5H_A", "S42_M5C", "S45_ILK0_A"], top=None, named=["dut.a_i42", "dut.a_j42"], cut=lambda s: [], counts=_m8("m8l", False)),
    "m8l_c":  dict(defines=["S4_ANY", "S44_M8L", "S44_M8T_A", "S42_DR_A", "S42_M5H_A", "S42_M5C", "S45_ILK0_A", "S44_CANARY"], top=None, named=["dut.a_i42", "dut.a_j42"], cut=lambda s: [], counts=_m8("m8l", True),
                   ctrl=("m8_props.vh", {"p_canary44"}), plain="m8l"),
    "m8a":    dict(defines=["S4_ANY", "S44_M8A", "S44_M8T_A", "S42_DR_A", "S45_ILK0_A"], top=None, named=[], cut=lambda s: [], counts=_m8("m8a", False)),
    "m8a_c":  dict(defines=["S4_ANY", "S44_M8A", "S44_M8T_A", "S42_DR_A", "S45_ILK0_A", "S44_CANARY"], top=None, named=[], cut=lambda s: [], counts=_m8("m8a", True), ctrl=("m8_props.vh", {"p_canary44"}), plain="m8a"),
    # LC-W (R46-L): the Stage 4.5 group S45_LW at 16 x 16 and 64 x 64 (route T-b at 64 x 64, as the tied analogue e2_lc2); the two 4 x 4 cover reformulations
    "lw":     dict(defines=["S4_LC", "S4_ANY", "S45_LW"], top=TOPLW, named=LWN, cut=lambda s: S4.CUTS[s], counts=lambda s: (NL + 2 * 8, 0, 2 * 3 + 2)),
    "lwcw":   dict(defines=["S4_ANY", "S45_LW"], top=TOPLW, named=LWN, cut=lambda s: [], counts=lambda s: (0, NL, 2)),                 # the two write covers alone; the list ASSUMED (established live at 4 x 4)
    "lwcl":   dict(defines=["S4_LC", "S4_ANY"], top=TOPLW, named=LWN, cut=lambda s: [], counts=lambda s: (NL + 2 * 8, 0, 2 * 3)),      # the six S4_LC covers alone
    # the drain prerequisite (R46-D): S42_DR jointly with the lifecycle list, live writes (L-1a), E2's converter grant `g` a FREE cut point (every grant schedule)
    "drc":    dict(defines=["S4_LC", "S4_ANY", "S42_DR"], top=TOPLW, named=LWN, cut=lambda s: ["g"], counts=lambda s: (NL + 2 * 8 + 2 * 14, 0, 2 * 3 + 2 * 2)),
    "drcv":   dict(defines=["S4_ANY", "S42_DR"], top=TOPLW, named=LWN, cut=lambda s: ["g"], counts=lambda s: (2 * 14, NL, 2 * 2)),        # cover model: the list assumed (established by drc)
    "drcv_c": dict(defines=["S4_ANY", "S42_DR", "S42_CANARY"], top=TOPLW, named=LWN, cut=lambda s: ["g"], counts=lambda s: (2 * 14 + 2, NL, 2 * 2), ctrl=("s42_props.vh", {"p_canary"}), plain="drcv"),
    # XK-0 (R46-X4 / X16 / X64): no lemma; live writes (L-1a); the grant cut; route T-b added at 64 x 64. Control: the same model with NA-K's block-length bounds dropped
    "xk0":    dict(defines=["S46_XK0"], top=TOPLW6, named=LWN, cut=lambda s: ["g"] + S4.CUTS[s], counts=lambda s: (_xkn(s), 0, 3)),
    "xk0_c":  dict(defines=["S46_XK0", "S46_NOK"], top=TOPLW6, named=LWN, cut=lambda s: ["g"] + S4.CUTS[s], counts=lambda s: (_xkn(s), 0, 3), ctrl=("s46_props.vh", XKT), plain="xk0"),
    # I-2 (R45-I): the Stage 4.5 group S45_I2 unchanged; the new control S46_I2C beside it
    "i2":     dict(defines=["S45_I2"], top=TOPLW, named=LWN + ["dut.a_i2r"], cut=lambda s: [], counts=lambda s: (6, 0, 0)),
    "i2_c":   dict(defines=["S45_I2", "S46_I2C"], top=TOPLW, named=LWN + ["dut.a_i2r"], cut=lambda s: [], counts=lambda s: (7, 0, 0), ctrl=("s46_props.vh", {"p_canary46"}), plain="i2"),
}
NEW_ASSERT_FILE = {"xk0": "s46_props.vh", "xk0_c": "s46_props.vh", "i2_c": "s46_props.vh", "i2": "s45_props.vh", "m8t": "m8_props.vh", "m8t_c": "m8_props.vh", "m8l": "m8_props.vh",
                   "m8l_c": "m8_props.vh", "m8a": "m8_props.vh", "m8a_c": "m8_props.vh", "drc": "s42_props.vh", "drcv": "s42_props.vh", "drcv_c": "s42_props.vh", "lw": "engp_props.vh", "lwcl": "engp_props.vh"}


REF44 = {"m8t": "g44:m8t", "m8t_c": "g44:m8t_canary", "m8l": "g44:m8l", "m8l_c": "g44:m8l_canary", "m8a": "g44:m8a", "m8a_c": "g44:m8a_canary"}
_LOC = re.compile(r"(\w+_props\.vh:\d+)")


def same_as44(ident, el, ref):
    """the asserted and covered property lines (file:line multisets) equal those of the Stage 4.4 model ref; the assumed ones differ only by the three ILK-0 lines"""
    try: ref_el = json.load(open(os.path.join(S44.BUILD44, "models", ref.replace(":", "_"), "built.json")))["el"]          # the Stage 4.4 build record (read only; not rebuilt)
    except Exception as e: return [f"{ident}: Stage 4.4 reference model {ref} not available: {type(e).__name__}: {e}"[-300:]]
    loc = lambda xs: sorted(m.group(1) for x in xs for m in [_LOC.search(x)] if m)
    if not loc(el["asserts"]) or len(loc(el["asserts"])) != len(el["asserts"]): return [f"{ident}: assertion locations not readable"]
    f = [f"{ident}: {k} lines differ from {ref}" for k in ("asserts", "covers") if loc(el[k]) != loc(ref_el[k])]
    extra = list(loc(el["assumes"])); [extra.remove(x) for x in loc(ref_el["assumes"]) if x in extra]
    if sorted(extra) != [f"s45_props.vh:{n}" for n in (47, 48, 49)] or len(loc(el["assumes"])) != len(loc(ref_el["assumes"])) + 3: f.append(f"{ident}: assumed lines are not {ref}'s plus ILK-0: extra {extra[:6]}")
    return f


def inst46(kind):
    """a copy of E2 with include lines before `endmodule`. single: the Stage 4, 4.2, 4.4 (M-8) and 4.5 property files and this stage's; m11: the Stage 4, 4.2 property
    files and this stage's (the Stage 4.5 file is left out because its unconditional ghost register s45_lv2 would be an unclassified flip-flop of the relation)"""
    inc = [T.PROPS, T.PROPS42, M8PROPS, PROPS45, PROPS46] if kind == "single" else [T.PROPS, T.PROPS42, PROPS46]
    src = open(os.path.join(ROOT, T.ENGP)).read(); assert src.count("endmodule") == 1; i = src.rindex("endmodule")
    out = src[:i] + "".join(f'`include "{p}"\n' for p in inc) + src[i:]
    p = os.path.join(BUILD46, "src", "props46_" + kind, "mx_stream_p.v"); os.makedirs(os.path.dirname(p), exist_ok=True)
    if not os.path.exists(p) or open(p).read() != out: open(p, "w").write(out)
    return os.path.relpath(p, ROOT)


def build_g46(ident):
    """g46:<group>:<size>: E2 on the control abstraction, the group's defines and top, its cut points; audit of the property counts, the named assumptions, the cut
    points, the configuration read-back and the presence of the group's own assertions"""
    _, g, size = ident.split(":"); G = GROUPS46[g]
    top = G["top"] or T.TOP; cuts = G["cut"](size)
    work = os.path.join(BUILD46, "models", ident.replace(":", "_")); memo = os.path.join(work, "built.json")
    defs = ["PD_RST_FREE"] + G["defines"]
    key = CP.cache_key(CP.sources_closure([top, T.ENGP, T.STUBS, "formal/pe2_pd/cell_ctl.vh", T.PROPS, T.PROPS42, M8PROPS, PROPS45, PROPS46]), T.TOOLS + [os.path.abspath(__file__)], CP.H([F.params(size), defs, cuts, top]))
    if os.path.exists(memo) and json.load(open(memo))["key"] == key and CP.sha(os.path.join(work, "model.smt2")) == json.load(open(memo))["sha"]:
        d = json.load(open(memo))
    else:
        if os.path.exists(work): shutil.rmtree(work)
        os.makedirs(work); rb = os.path.join(work, "rb.json"); cl = os.path.join(work, "cut.log"); t0 = time.time()
        post = [f"write_json {rb}", "flatten"] + ([f"select -assert-count 1 w:dut.{c}" for c in cuts] + [f"tee -o {cl} cutpoint " + " ".join(f"w:dut.{c}" for c in cuts)] if cuts else []) + ["opt_clean -purge"]
        el, model = V.elaborate(dict(top="fc_top", sources=[top, inst46("single"), T.STUBS], params=F.params(size), defines=defs, post_prep=post), work)
        d = dict(key=key, sha=CP.sha(model), el=el, rb=CP.parse_yosys_json(rb), cut_made=re.findall(r"Making wire fc_top\.dut\.(\w+) a cutpoint", open(cl).read()) if cuts else [], build_seconds=round(time.time() - t0, 1)); os.remove(rb); json.dump(d, open(memo, "w"))
        S4.rec_build(ident, d["build_seconds"], d["sha"])
    a, u, c = G["counts"](size)
    named = sorted(x for x in d["el"]["assumes"] if "props.vh:" not in x); want_named = sorted(T.ENV + T.SYM + G["named"])
    exp = dict(asserts=a, assumes=len(want_named) + u, covers=c)
    f = [f"{ident}: PROPERTY COUNT {kk}: expected {exp[kk]}, elaborated {len(d['el'][kk])}" for kk in exp if len(d["el"][kk]) != exp[kk]]
    if named != want_named: f.append(f"{ident}: NAMED ASSUMPTIONS {named}, expected {want_named}")
    if sorted(d["cut_made"]) != sorted(cuts): f.append(f"{ident}: cut points made {d['cut_made']}, expected {cuts}")
    if g in REF44:                                                    # review R-12 finding 2: the M-8 lines are the Stage 4.4 model's, the ILK-0 lines the only addition
        f += same_as44(ident, d["el"], REF44[g] + ":" + size)
    nf = NEW_ASSERT_FILE.get(g)
    if nf and not any(nf + ":" in x for x in d["el"]["asserts"]): f.append(f"{ident}: no assertion of {nf} elaborated")
    label = h = "-"
    try: h, label = CP.combine(S4.records(d["rb"], size))
    except CP.Refused as e: f.append(f"{ident}: CONFIGURATION REFUSED: {str(e)[-300:]}")
    return dict(model=os.path.join(work, "model.smt2"), sha=d["sha"], el={kk: len(v) for kk, v in d["el"].items()}, label=label, hash=h, cuts=cuts, defines=defs, size=size, findings=f, kind="props", top=top,
                asserts=d["el"]["asserts"])


# ---------------------------------------------------------------- RF-2: m11o<P>_out[_canary]:<size> (two copies; formal/pe2_s46/m11_top_lw.sv + m11o_obs.sv)
def temps_alive46(final_json):
    """as tools/pe2_s44_m11.py temps_alive, for this stage's observer module: flip-flops without a public name that are not property-file or observer ghosts: must be none"""
    mod = list(json.load(open(final_json))["modules"].values())[0]; q = {}
    for cn, c in mod["cells"].items():
        if T.S.is_ff(c["type"]):
            for b in c["connections"]["Q"]:
                if isinstance(b, int): q[b] = (cn, c.get("attributes", {}).get("src", ""))
    pub = {b for n, wv in mod["netnames"].items() if not wv.get("hide_name", 0) and "$" not in n and not (n[:3] in ("u0.", "u1.") and n[3:] in T.LOOPVARS) for b in wv["bits"] if isinstance(b, int)}
    return sorted({q[b][0][-80:] for b in q if b not in pub and "props.vh" not in q[b][1] and "m11o_obs" not in q[b][1]})


REF_M11 = {0: (1440, {"comp_ctl": 223, "comp_mem": 256, "comp_buf": 912, "comp_arr": 49}), 1: (2117, {"comp_ctl": 225, "comp_mem": 320, "comp_buf": 1520, "comp_arr": 52})}
WANT_M11O = sorted(["a_shape0", "a_shape0b", "a_shape1", "a_shape1b", "a_split", "a_pin", "a_pcf", "a_pwa", "a_pwb", "a_wrow", "a_lw_seg", "a_lw_cnt", "a_lw_bk",
                    "u_obs.a_peq", "u_obs.a_gsched", "u0.a_ixr", "u0.a_ixc", "u1.a_ixr", "u1.a_ixc"])


def build_m11o(ident):
    """m11o<P>_out[_canary]:<size>: the Stage 4.4 out component (tools/pe2_s44_m11.py build_m11c, its construction step for step) on the L-1a top, with XK-0 ASSUMED in
    both copies beside the lifecycle list and S42_DR; the control (S42_CANARY: P's abort free per copy) asserts the same out line"""
    v, size = ident.split(":"); canary = v.endswith("_canary"); v = v.replace("_canary", ""); P = int(v[4]); assert v == f"m11o{P}_out"
    work = os.path.join(BUILD46, "models", ident.replace(":", "_")); t0 = time.time()
    if os.path.exists(work): shutil.rmtree(work)
    os.makedirs(work)
    defs = ["S4_ANY", "S42_DR_A", "S46_XK0_A"] + (["S42_CANARY"] if canary else []); dd = " ".join("-D" + x for x in defs)
    q = dict(F.params(size), P=P); il = os.path.join(work, "base.il"); js = os.path.join(work, "base.json"); rb = os.path.join(work, "rb.json"); cl = os.path.join(work, "cut.log")
    FR.ys(f"read_verilog -formal -sv {dd} {M11TOP} {inst46('m11')} {T.STUBS}\nchparam {' '.join(f'-set {a} {b}' for a, b in q.items())} m11_top\nhierarchy -top m11_top\nproc\nwrite_json {rb}\nflatten\n"
          f"select -assert-count 1 w:u0.g\nselect -assert-count 1 w:u1.g\ntee -o {cl} cutpoint w:u0.g w:u1.g\n"
          f"rename -top m11_top\nmemory_collect\nmemory_map\nwrite_rtlil -readable {il}\nwrite_json {js}\n", work, "base")
    par = CP.parse_yosys_json(rb); os.remove(rb); mod = json.load(open(js))["modules"]["m11_top"]; f = []
    cut = re.findall(r"Making wire \S*m11_top\.(u[01]\.g) a cutpoint", open(cl).read())
    if sorted(cut) != ["u0.g", "u1.g"]: f.append(f"{ident}: grant cut points made {cut}, expected u0.g, u1.g")
    cls, unknown, counts = T.classify_ff(mod, size, lambda pv_: pv_ == P or pv_ == "both")
    if unknown: f.append(f"{ident}: UNCLASSIFIED FLIP-FLOP BITS: {unknown[:8]}")
    pa, pb = cls[0], cls[1]
    if [x[0][3:] + str(x[1]) for x in pa] != [x[0][3:] + str(x[1]) for x in pb]: f.append(f"{ident}: the two copies' P-state lists differ")
    grp = {e: {c: [x for x in (pa if e == 0 else pb) if M11.comp_of(x[0]) == c] for c in ("ctl", "mem", "buf", "arr")} for e in (0, 1)}
    nbits = {c: len(grp[0][c]) for c in ("ctl", "mem", "buf", "arr")}
    nets = mod["netnames"]; po = [("pout_a", i) for i in range(len(nets["pout_a"]["bits"]))]; pq = [("pout_b", i) for i in range(len(nets["pout_b"]["bits"]))]
    r_, c_, _ = T.SIZES[size]; h = r_ // 2
    rows = range(0, h) if P == 0 else range(h, r_)
    cin = [f"a_h[{i * (c_ + 1)}]" for i in rows] + [f"v_h[{i * (c_ + 1)}]" for i in rows] + [f"f_h[{i * (c_ + 1)}]" for i in rows] + [(f"b_v[{j}]" if P == 0 else f"cut_w[{j}]") for j in range(c_)]
    for x in cin:
        for e in ("u0.", "u1."):
            if e + x not in nets: f.append(f"{ident}: cell-input net {e + x} not found")
    cin = [x for x in cin if "u0." + x in nets and "u1." + x in nets]
    ia = [("u0." + x, i) for x in cin for i in range(len(nets["u0." + x]["bits"]))] + [("u0.en", P)]
    ib = [("u1." + x, i) for x in cin for i in range(len(nets["u1." + x]["bits"]))] + [("u1.en", P)]
    eb = [f"g_conv[{j}].ebase" for j in range(c_)]
    for x in eb:
        for e in ("u0.", "u1."):
            if e + x not in nets: f.append(f"{ident}: converter-scale net {e + x} not found")
    ea_ = [("u0." + x, i) for x in eb if "u0." + x in nets for i in range(len(nets["u0." + x]["bits"]))]
    eb_ = [("u1." + x, i) for x in eb if "u1." + x in nets for i in range(len(nets["u1." + x]["bits"]))]
    par_ = dict(NC_=max(1, nbits["ctl"]), NM=max(1, nbits["mem"]), NB=max(1, nbits["buf"]), NA=max(1, nbits["arr"]), NO=len(po), NI=len(ia), NE=len(ea_))
    con = dict(clk="\\clk", ca_=T.vec(grp[0]["ctl"]), cb_=T.vec(grp[1]["ctl"]), ma=T.vec(grp[0]["mem"]), mb=T.vec(grp[1]["mem"]), ba=T.vec(grp[0]["buf"]), bb=T.vec(grp[1]["buf"]),
               aa=T.vec(grp[0]["arr"]), ab=T.vec(grp[1]["arr"]), oa=T.vec(po), ob=T.vec(pq), ia=T.vec(ia), ib=T.vec(ib), ea=T.vec(ea_), eb=T.vec(eb_),
               va=f"\\u0.out_valid [{P}]", vb=f"\\u1.out_valid [{P}]", ga="\\u0.g", gb="\\u1.g")
    cell = T.cell_text("\\u_obs", "\\m11o_obs", par_, con)
    new, _ = FR.edit(open(il).read(), lambda it: "keep", cell); pil = os.path.join(work, "patched.il"); open(pil, "w").write(new)
    lst = {kk: os.path.join(work, kk + ".txt") for kk in ("assert", "assume", "cover")}; fj = os.path.join(work, "final.json")
    FR.ys(f"read_rtlil {pil}\nread_verilog -formal -sv {dd} {M11OBS}\nhierarchy -top m11_top\nprep -top m11_top\nflatten\nopt_clean\nwrite_json {fj}\nasync2sync\nchformal -lower\ndffunmap\n" +
          "".join(f"tee -q -o {p_} select -list t:${kk}\n" for kk, p_ in lst.items()) + f"write_smt2 -wires {os.path.join(work, 'model.smt2')}\n", work, "model")
    os.remove(pil); os.remove(il); os.remove(js)
    live_tmp = temps_alive46(fj); os.remove(fj)
    if live_tmp: f.append(f"{ident}: EXCLUDED PROCESS TEMPORARIES SURVIVE IN THE MODEL: {live_tmp[:6]}")
    names = lambda p_: sorted(l.strip().split("/", 1)[-1] for l in open(p_) if l.strip()) if os.path.exists(p_) else []
    el = dict(asserts=names(lst["assert"]), assumes=names(lst["assume"]), covers=names(lst["cover"])); model = os.path.join(work, "model.smt2"); S4.rec_build(ident, round(time.time() - t0, 1), CP.sha(model))
    named = sorted(a for a in el["assumes"] if "props.vh:" not in a)
    if named != WANT_M11O: f.append(f"{ident}: NAMED ASSUMPTIONS {named}, expected {WANT_M11O}")
    if sorted(el["asserts"]) != ["u_obs.u_out"]: f.append(f"{ident}: ASSERTIONS {el['asserts']}, expected ['u_obs.u_out']")
    exp = dict(assumes=len(WANT_M11O) + 2 * (NL + 2 * 14 + _xkn(size)), covers=1)
    for kk in exp:
        if len(el[kk]) != exp[kk]: f.append(f"{ident}: PROPERTY COUNT {kk}: expected {exp[kk]}, elaborated {len(el[kk])}")
    if sum(1 for a in el["assumes"] if "s46_props.vh:" in a) != 2 * _xkn(size): f.append(f"{ident}: XK-0 is not assumed in both copies")
    for c in ("ctl", "mem", "buf", "arr"):
        if nbits[c] == 0: f.append(f"{ident}: component {c} is empty")
    ref = REF_M11[P]                                                  # review R-12 finding 3: P's state classification equals Stage 4.4's (s44_m11_out<P>_4x4k4, ledger)
    if size == "4x4k4" and (len(pa) != ref[0] or {"comp_" + c: nbits[c] for c in nbits} != ref[1]): f.append(f"{ident}: P-state classification {len(pa)} {nbits} differs from Stage 4.4 {ref}")
    label = hh = "-"
    try:
        rbm = dict(par); rbm.pop("m11_top", None); hh, label = CP.combine(S4.records(rbm, size))
    except CP.Refused as e: f.append(f"{ident}: CONFIGURATION REFUSED: {str(e)[-300:]}")
    return dict(model=model, sha=CP.sha(model), el={kk: len(x) for kk, x in el.items()}, label=label, hash=hh, cuts=["u0.g", "u1.g"], defines=defs, size=size, findings=f, kind="props",
                p_state_bits=len(pa), p_out_bits=len(po) + len(ia) + len(ea_), classified_bits=dict(counts, **{"comp_" + c: nbits[c] for c in nbits}), top=M11TOP)


def build46(m):
    return build_g46(m) if m.startswith("g46:") else build_m11o(m)


def ctrl_plain(m):
    """the plain model of a control model (None for a plain model)"""
    if m.startswith("g46:"):
        _, g, s = m.split(":"); p = GROUPS46[g].get("plain")
        return f"g46:{p}:{s}" if p else None
    return m.replace("_canary", "") if m.endswith(":4x4k4") and "_canary" in m else None


def _tags(path):
    return {i + 1: mm.group(1) for i, l in enumerate(open(os.path.join(ROOT, path))) for mm in [re.search(r"//.*\[(\w+)\]", l)] if mm}


def negative_ok46(model, failed):
    """a control is FOUND only if it failed and every failed assertion is one of the control's own lines"""
    if not failed: return False
    if model.startswith("m11o"): return sorted(failed) == ["u_obs.u_out"]
    fname, ok = GROUPS46[model.split(":")[1]]["ctrl"]
    cache = {}
    def tag(a):
        mm = re.search(r"(formal/[\w/]+\.vh):(\d+)", a)
        if not mm or not mm.group(1).endswith(fname): return None
        if mm.group(1) not in cache: cache[mm.group(1)] = _tags(mm.group(1))
        return cache[mm.group(1)].get(int(mm.group(2)))
    return all(tag(a) in ok for a in failed)


# ---------------------------------------------------------------- the plan (docs/300)
def plan46():
    P = []
    def j(name, alloc, model, mode, depth, limit, needs=(), **kw):
        P.append(dict(name=name, allocation=alloc, model=model, mode=mode, depth=depth, limit=limit, needs=list(needs), stage=STAGE46, release="docs/299", preregistration="docs/300", **kw))
    lc = lambda s: [f"e2_lc2_base_{s}", f"e2_lc2_ind_{s}"]
    dr4 = ["s42_dr_base_4x4k4", "s42_dr_ind_4x4k4"]; ilk4 = ["s45_ilk0_base_4x4k4", "s45_ilk0_ind_4x4k4"]; m5h4 = ["s42_m5h3_base_4x4k4", "s42_m5h3_ind_4x4k4"]
    lcw4 = ["s45_lcw_base_4x4k4", "s45_lcw_ind_4x4k4"]; s = "4x4k4"
    # ---- MA-7: RF-1 (docs/299 section 2): M8-T with ILK-0 assumed; then M8-L and M8-A. The docs/291 depths and limits (72 / 94 / 34 s), new names
    base = lc(s) + dr4 + ilk4
    j("s46_m8t_base_4x4k4", "MA-7", f"g46:m8t:{s}", "bmc", 8, 25, base)
    j("s46_m8t_ind_4x4k4", "MA-7", f"g46:m8t:{s}", "induction", 2, 20, ["s46_m8t_base_4x4k4"] + base)
    j("s46_m8t_cover_4x4k4", "MA-7", f"g46:m8t:{s}", "cover", 16, 15, base)
    j("s46_m8t_canary_4x4k4", "MA-7", f"g46:m8t_c:{s}", "bmc", 16, 12, base, expect="NEGATIVE")
    t = ["s46_m8t_base_4x4k4", "s46_m8t_ind_4x4k4"]; l = base + t + m5h4
    j("s46_m8l_base_4x4k4", "MA-7", f"g46:m8l:{s}", "bmc", 8, 30, l)
    j("s46_m8l_ind_4x4k4", "MA-7", f"g46:m8l:{s}", "induction", 2, 30, ["s46_m8l_base_4x4k4"] + l)
    j("s46_m8l_cover_4x4k4", "MA-7", f"g46:m8l:{s}", "cover", 16, 20, l)
    j("s46_m8l_canary_4x4k4", "MA-7", f"g46:m8l_c:{s}", "bmc", 16, 14, l, expect="NEGATIVE")
    j("s46_m8a_base_4x4k4", "MA-7", f"g46:m8a:{s}", "bmc", 6, 12, base + t)
    j("s46_m8a_ind_4x4k4", "MA-7", f"g46:m8a:{s}", "induction", 2, 12, ["s46_m8a_base_4x4k4"] + base + t)
    j("s46_m8a_canary_4x4k4", "MA-7", f"g46:m8a_c:{s}", "bmc", 16, 10, base + t, expect="NEGATIVE")
    # ---- R46-L: LC-W (docs/298 section 3 plan, approved by docs/299 section 3): the 4 x 4 cover reformulations, then 16 x 16, then 64 x 64
    j("s46_lcw_covw_4x4k4", "R46-L", f"g46:lwcw:{s}", "cover", 26, 20, lcw4, reason="docs/298 LW-COV: the two write covers alone, the list assumed (established live at 4 x 4); a new formulation, not a rerun of s45_lcw_cover_4x4k4 (TIMEOUT, preserved)")
    j("s46_lcw_covl_4x4k4", "R46-L", f"g46:lwcl:{s}", "cover", 26, 20, lcw4, reason="docs/298 LW-COV: the six S4_LC covers alone (the list asserted, as S4_LC requires); a new formulation")
    j("s46_lcw_base_16x16k128", "R46-L", "g46:lw:16x16k128", "bmc", 4, 15, lcw4)
    j("s46_lcw_ind_16x16k128", "R46-L", "g46:lw:16x16k128", "induction", 2, 20, ["s46_lcw_base_16x16k128"] + lcw4)
    j("s46_lcw_base_64x64k128", "R46-L", "g46:lw:64x64k128", "bmc", 4, 30, ["s46_lcw_ind_16x16k128"])
    j("s46_lcw_ind_64x64k128", "R46-L", "g46:lw:64x64k128", "induction", 2, 60, ["s46_lcw_base_64x64k128", "s46_lcw_ind_16x16k128"])
    # ---- R46-D: S42_DR at 4 x 4, live writes, every grant schedule (the grant cut): jointly with the list; then the cover and the control with the list assumed
    j("s46_drc_base_4x4k4", "R46-D", f"g46:drc:{s}", "bmc", 10, 28)
    j("s46_drc_ind_4x4k4", "R46-D", f"g46:drc:{s}", "induction", 2, 20, ["s46_drc_base_4x4k4"])
    drc = ["s46_drc_base_4x4k4", "s46_drc_ind_4x4k4"]
    j("s46_drc_cover_4x4k4", "R46-D", f"g46:drcv:{s}", "cover", 16, 15, drc)
    j("s46_drc_canary_4x4k4", "R46-D", f"g46:drcv_c:{s}", "bmc", 16, 15, drc, expect="NEGATIVE")
    # ---- R46-X4 / X16 / X64: XK-0, nothing assumed but the environment; each size after every check of the smaller one
    prev = []
    for sz, al, (lb, db, li, lv, lk) in (("4x4k4", "R46-X4", (10, 10, 15, 10, 10)), ("16x16k128", "R46-X16", (15, 4, 20, 15, 15)), ("64x64k128", "R46-X64", (30, 4, 50, 20, 20))):
        j(f"s46_xk0_base_{sz}", al, f"g46:xk0:{sz}", "bmc", db, lb, prev)
        j(f"s46_xk0_ind_{sz}", al, f"g46:xk0:{sz}", "induction", 2, li, [f"s46_xk0_base_{sz}"] + prev)
        j(f"s46_xk0_cover_{sz}", al, f"g46:xk0:{sz}", "cover", 12, lv, prev)
        j(f"s46_xk0_canary_{sz}", al, f"g46:xk0_c:{sz}", "bmc", 6, lk, prev, expect="NEGATIVE", reason="discriminating control: the block-length bounds of NA-K dropped; must fail on XK-0 lines only (the dependence S45-8)")
        prev = [f"s46_xk0_{x}_{sz}" for x in ("base", "ind", "cover", "canary")]
    # ---- R46-O: RF-2, after the applicable LC-W (live, 4 x 4), drain (grant cut) and XK-0 (4 x 4) checks; controls first; original limits 24 / 20 s per partition
    o = lcw4 + lc(s) + dr4 + drc + ["s46_drc_cover_4x4k4", "s46_drc_canary_4x4k4"] + [f"s46_xk0_{x}_4x4k4" for x in ("base", "ind", "cover", "canary")]
    for p in (0, 1):
        j(f"s46_m11_outctl{p}_4x4k4", "R46-O", f"m11o{p}_out_canary:{s}", "bmc", 3, 20, o, expect="NEGATIVE", reason="control: P's abort free per copy; the out comparison must fail")
        j(f"s46_m11_out{p}_4x4k4", "R46-O", f"m11o{p}_out:{s}", "bmc", 3, 24, o + [f"s46_m11_outctl{p}_4x4k4"])
    # ---- R45-I: I-2 (docs/299 section 4): the new control, then the two steps that were not launched in Stage 4.5 (s45_i2_ind_16x16k128, _64x64k128: NOT_RUN), new names
    j("s46_i2_canary_4x4k4", "R45-I", f"g46:i2_c:{s}", "bmc", 4, 20, expect="NEGATIVE", reason="new I-2 control: the neighbouring element selected by ^ 1 (no remainder); s45_i2_canary_4x4k4 (TIMEOUT) preserved")
    j("s46_i2_ind_16x16k128", "R45-I", "g46:i2:16x16k128", "induction", 2, 15, ["s46_i2_canary_4x4k4"])
    j("s46_i2_ind_64x64k128", "R45-I", "g46:i2:64x64k128", "induction", 2, 30, ["s46_i2_ind_16x16k128"])
    names = [p["name"] for p in P]; assert len(set(names)) == len(names)
    old = {p["name"] for p in T.plan42()} | {p["name"] for p in S44.plan44()} | {p["name"] for p in S45.plan45()}; assert not (set(names) & old), set(names) & old
    for a in CAPS:
        Ls = [p["limit"] for p in P if p["allocation"] == a]; assert Ls and max(Ls) <= ALLOC46[a]["per_job"] and sum(Ls) <= CAPS[a], (a, sum(Ls))
    assert not S4.check_plan_depths(P)
    return P


def pre_committed46():
    f = []
    def g(*a):
        r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True)
        if r.returncode: f.append(f"git {' '.join(a[:3])}: exit {r.returncode}: {r.stderr.strip()[:200]}")
        return r.stdout
    try:
        if json.loads(g("show", "HEAD:results/pe2_s4/plan_formal_s46.json"))["checks"] != json.loads(json.dumps(plan46())): f.append("results/pe2_s4/plan_formal_s46.json in HEAD is not the plan of this runner")
    except Exception:
        f.append("results/pe2_s4/plan_formal_s46.json is not committed")
    if not g("log", "--format=%H", "-1", "--", PREREG).strip(): f.append(f"the preregistration {PREREG} is not committed")
    dirty = g("status", "--porcelain", "--", "tools", "formal", "pe2", PREREG, "results/pe2_s4/plan_formal_s46.json").strip()
    if dirty: f.append(f"uncommitted runner, harness, engine or preregistration changes: {dirty[:300]}")
    try: V.snapshot()
    except Exception as e: f.append(f"pinned snapshot: {e}")
    return f + [f"source missing: {x}" for x in SRC46 if not os.path.exists(os.path.join(ROOT, x))]


def run46(alloc, prefix=None):
    P46 = plan46(); mine = [p for p in P46 if p["allocation"] == alloc and (prefix is None or p["name"].startswith(prefix))]
    if not mine: print(alloc, "has no Stage 4.6 checks"); return {}
    b = X.Batch(T.STAGE, T.LEDGER, ALLOC46); started = set(b.started()); res = b.results()
    P = S4.dep_order([p for p in mine if p["name"] not in started]); want = sum(p["limit"] for p in P)
    spent = round(sum(res[p["name"]]["cost"] for p in P46 if p["allocation"] == alloc and p["name"] in res), 1)
    left = round(ALLOC46[alloc]["total"] - b.used(alloc), 1)
    if not P: print(alloc, "nothing left to start"); return {}
    if spent + want > CAPS[alloc] or left < want:
        print(f"{alloc}: STOP before starting: Stage 4.6 recorded {spent} s + pending {want} s vs cap {CAPS[alloc]} s; ledger balance {left} s"); return {}
    print(f"{alloc}: Stage 4.6 recorded {spent} s + pending {want} s <= cap {CAPS[alloc]} s; ledger balance {left} s")
    built, early = {}, []
    def pre_static():
        early.extend(S4.C.pre_tools() + pre_committed46()); return list(early)
    def pre_build():
        if early: return []
        f = []
        for m in dict.fromkeys(p["model"] for p in P):
            try: built[m] = build46(m); f += built[m]["findings"]
            except Exception as e: f.append(f"model {m}: BUILD FAILED: {type(e).__name__}: {e}"[-700:])
        for m in [m for m in built if ctrl_plain(m)]:                  # a control's model must differ from its plain model (erratum E-5)
            plain = ctrl_plain(m)
            try:
                if plain not in built: built[plain] = build46(plain); f += built[plain]["findings"]
                if built[plain]["sha"] == built[m]["sha"]: f.append(f"{m}: NEGATIVE CONTROL INEFFECTIVE: its model is identical to {plain}")
            except Exception as e: f.append(f"model {plain} (control comparison): BUILD FAILED: {type(e).__name__}: {e}"[-700:])
        return f
    def job(p):
        def execute(ctx):
            m = built[p["model"]]
            man = V.manifest(T.STAGE, "formal__" + p["name"], [os.path.join(ROOT, x) for x in SRC46], dict({k: v for k, v in p.items() if k != "name"}, model_sha256=m["sha"], cuts=m["cuts"], defines=m["defines"]), f"python3 tools/pe2_s46_formal.py run {alloc}", out=os.path.join(T.RES, "manifests"))
            kept = os.path.join(T.RES, "solver_logs", p["name"] + ".log"); os.makedirs(os.path.dirname(kept), exist_ok=True)
            stt, cost, d = S4.smtbmc_kept(m["model"], p["mode"], p["depth"], p["limit"], kept, None)
            d["solver_log"] = os.path.relpath(kept, ROOT); d["solver_log_sha256"] = CP.sha(kept)
            if stt in ("PASS", "FAIL"):
                lg = open(kept).read()
                if S4.log_status(lg) != stt: stt = "ERROR"; d["tail"] = f"runner status disagrees with the solver log ({S4.log_status(lg)})"
                elif p["mode"] == "cover":
                    rc, uc, _ = S4.cover_cells(lg); d["covers_reached_cells"] = rc; d["covers_unreached"] = uc; d["covers_reached"] = rc
            if p.get("expect") == "NEGATIVE" and stt == "FAIL" and not negative_ok46(p["model"], d["asserts_failed"]):
                stt = "ERROR"; d["tail"] = f"negative control model: assertions other than the control's own failed: {d['asserts_failed'][:6]}"
            if p["mode"] == "cover" and (stt == "FAIL" or (stt == "PASS" and (d["covers_unreached"] or len(d["covers_reached"]) != m["el"]["covers"]))): stt = "VACUOUS"
            return stt, cost, dict(manifest=man["name"], model_sha256=m["sha"], config_label=m["label"], config_hash=m["hash"], elaborated=m["el"], cuts=m["cuts"], defines=m["defines"], size=m["size"], mode=p["mode"], depth=p["depth"],
                                   detail=str(d.get("asserts_failed") or d.get("covers_unreached") or d.get("tail") or ""), **{k: d[k] for k in ("command", "covers_reached", "covers_unreached", "asserts_failed", "cover_steps", "solver_log", "solver_log_sha256", "last_step") if k in d},
                                   **{k: m[k] for k in ("p_state_bits", "p_out_bits", "classified_bits", "top") if k in m})
        return dict(name=p["name"], allocation=p["allocation"], limit=p["limit"], kind="formal", expect=p.get("expect", "PASS"), essential=True, needs=p["needs"], execute=execute, info=dict(model=p["model"], mode=p["mode"], depth=p["depth"]))
    out = b.run([job(p) for p in P], checks=[pre_static, pre_build])
    print(json.dumps(b.accounting()[alloc]))
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["plan"]:
        os.makedirs(T.RES, exist_ok=True); P = plan46()
        json.dump(dict(stage=STAGE46, release="docs/299", preregistration="docs/300", policy=X.POLICY, caps=CAPS, allocations=ALLOC46, reserve=RESERVE, checks=P), open(PLAN46, "w"), indent=1)
        print(len(P), {x: sum(p["limit"] for p in P if p["allocation"] == x) for x in CAPS})
    elif len(a) == 2 and a[0] == "build":
        b = build46(a[1]); print(json.dumps({k: v for k, v in b.items() if k not in ("mods", "asserts")}, indent=1, default=str)[:4000])
    elif len(a) in (2, 3) and a[0] == "run" and a[1] in CAPS:
        run46(a[1], a[2] if len(a) == 3 else None)
    else:
        sys.exit(__doc__)
