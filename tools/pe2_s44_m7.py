"""PE-2 Stage 4.4 package M-7 (owner's decision docs/290 section 2: MA-3, 130 s; docs/287 section 4): the masked-input one-step relation of lemma M7-L1 at 16 x 16, split into
component checks (formal/pe2_s44/m7_top.sv + m7_obs.sv). Loaded by tools/pe2_s44_formal.py; builds models, runs nothing by itself.

    m7:<comp>:<size>          comp in ctl, mem, arr, out (buf: buildable, withdrawn from the plan; review R-9 F1, the write ports are tied): the full state (ctl, mem, arr) equal in cycle 0, ONE component asserted in cycle 1 (out: in cycle 0)
    m7_canary:ctlmem:<size>   negative control: copy B also loses ACCEPTED configuration actions; only the STATE components ctl and mem are asserted, so it can fail only on state
"""
import json, os, re, shutil, time
import pe2_s42_formal as T

V, CP, F, S4, FR = T.V, T.CP, T.F, T.S4, T.FR
ALLOC = "MA-3"; CAP = 130
F44 = "formal/pe2_s44/"; TOP = F44 + "m7_top.sv"; OBS = F44 + "m7_obs.sv"
SRC = [TOP, OBS]
BUILD = os.path.join(T.ROOT, "build", T.STAGE, "formal44", "models")
COMPS = ("ctl", "mem", "arr", "buf", "out")
MEM_RE = r"^(ea_max|eb_max0|eb_max1|sea|seb|rra|rrb)\[\d+\]$"     # the small memories, flattened (eb_max0 / eb_max1 are registers after Yosys' memory inference)
ARR_RE = r"^g_(row|bfeed)\["                                    # row-chain stages, column feeders, cell control
SMALL = ("ea_max", "rra", "rrb", "sea", "seb")                   # mapped to flip-flops here; bufA, bufB0, bufB1 stay memories (read at a symbolic entry)
NEG_OK = {"m7": {"u_obs.m7_ctl", "u_obs.m7_mem"}}               # the control asserts ONLY state components: any failure it shows is a STATE failure
NEG_MUST = {}


def comp_of(name):
    return "mem" if re.match(MEM_RE, name) else "arr" if re.match(ARR_RE, name) else "ctl"


def build_m7(ident):
    v, comp, size = ident.split(":"); canary = v.endswith("_canary"); work = os.path.join(BUILD, ident.replace(":", "_")); t0 = time.time()
    assert comp in COMPS or comp == "ctlmem", ident               # ctlmem: the control's state components (its plain counterpart is built for the erratum E-5 comparison)
    if os.path.exists(work): shutil.rmtree(work)
    os.makedirs(work)
    defs = ["S4_ANY"] + (["S44_M7_CTL", "S44_M7_MEM"] if comp == "ctlmem" else ["S44_M7_" + comp.upper()]) + (["S44_M7_CANARY"] if canary else []); d = " ".join("-D" + x for x in defs)
    il = os.path.join(work, "base.il"); js = os.path.join(work, "base.json"); rb = os.path.join(work, "rb.json"); r_, c_, k_ = T.SIZES[size]; nc = 2
    mm = " ".join(f"m7_top/u{i}.{x}" for x in SMALL for i in (0, 1))
    FR.ys(f"read_verilog -formal -sv {d} {TOP} {T.inst42()} {T.STUBS}\nchparam {' '.join(f'-set {a} {b}' for a, b in F.params(size).items())} m7_top\nhierarchy -top m7_top\nproc\nwrite_json {rb}\n"
          f"flatten\nrename -top m7_top\nmemory_collect\nmemory_map {mm}\nwrite_json {js}\nmemory_unpack\nwrite_rtlil -readable {il}\n", work, "base")
    par = CP.parse_yosys_json(rb); os.remove(rb); mod = json.load(open(js))["modules"]["m7_top"]; os.remove(js); f = []
    cls, unknown, counts = T.classify_ff(mod, size, lambda pv_: pv_ not in ("loopvar",))
    if unknown: f.append(f"{ident}: UNCLASSIFIED FLIP-FLOP BITS: {unknown[:8]}")
    sa, sb = cls[0], cls[1]
    if [x[0][3:] + str(x[1]) for x in sa] != [x[0][3:] + str(x[1]) for x in sb]: f.append(f"{ident}: the two copies' state lists differ")
    left_mem = sorted(c["parameters"].get("MEMID", "").lstrip("\\") for c in mod["cells"].values() if c["type"].startswith("$mem"))
    if left_mem != sorted(f"u{i}.{x}" for x in ("bufA", "bufB0", "bufB1") for i in (0, 1)): f.append(f"{ident}: memories left unmapped: {left_mem}")
    part = {k: ([x for x in sa if comp_of(x[0][3:]) == k], [x for x in sb if comp_of(x[0][3:]) == k]) for k in ("ctl", "mem", "arr")}
    for k, (a, b) in part.items():
        if not a: f.append(f"{ident}: component {k} is empty")
    if sum(len(a) for a, _ in part.values()) != len(sa): f.append(f"{ident}: the components do not partition the state")
    nets = mod["netnames"]; oa = [("out_a", i) for i in range(len(nets["out_a"]["bits"]))]; ob = [("out_b", i) for i in range(len(nets["out_b"]["bits"]))]
    DA, DB = nc * r_ * k_, nc * k_ * c_
    extra = [f"  wire width 32 \\obs_a_{x}" for x in ("ba", "b0", "b1")]; rd = []
    for port, mem, addr in (("ba_a", "u0.bufA", "ba"), ("ba_b", "u1.bufA", "ba"), ("b0_a", "u0.bufB0", "b0"), ("b0_b", "u1.bufB0", "b0"), ("b1_a", "u0.bufB1", "b1"), ("b1_b", "u1.bufB1", "b1")):
        extra.append(f"  wire width 19 \\obs_{port}")
        rd.append(T.cell_text(f"\\obs_rd_{port}", "$memrd", {"MEMID": f'"\\\\{mem}"', "ABITS": 32, "WIDTH": 19, "CLK_ENABLE": "1'0", "CLK_POLARITY": "1'1", "TRANSPARENT": "1'0"},
                              {"CLK": "1'x", "EN": "1'1", "ADDR": f"\\obs_a_{addr}", "DATA": f"\\obs_{port}"}))
    con = dict(clk="\\clk", ca=T.vec(part["ctl"][0]), cb=T.vec(part["ctl"][1]), ma=T.vec(part["mem"][0]), mb=T.vec(part["mem"][1]), ra=T.vec(part["arr"][0]), rb=T.vec(part["arr"][1]),
               oa=T.vec(oa), ob=T.vec(ob), a_ba="\\obs_a_ba", a_b0="\\obs_a_b0", a_b1="\\obs_a_b1",
               **{p: f"\\obs_{p}" for p in ("ba_a", "ba_b", "b0_a", "b0_b", "b1_a", "b1_b")})
    cell = "\n".join(extra + rd + [T.cell_text("\\u_obs", "\\m7_obs", dict(NCT=len(part["ctl"][0]), NM=len(part["mem"][0]), NR=len(part["arr"][0]), NO=len(oa), DA=DA, DB=DB), con)])
    el, model = T.two_copy_finish(ident, work, il, d, OBS, "m7_top", cell, f, t0)
    named = sorted(a for a in el["assumes"] if "props.vh:" not in a)
    want = sorted(["a_shape0", "a_shape1", "u_obs.a_seq", "u_obs.a_xa", "u_obs.a_x0", "u_obs.a_x1", "u0.a_ixr", "u0.a_ixc", "u1.a_ixr", "u1.a_ixc"] + (["u_obs.a_beq"] if comp == "buf" else []))
    if named != want: f.append(f"{ident}: NAMED ASSUMPTIONS {named}, expected {want}")
    wa = sorted(["u_obs.m7_ctl", "u_obs.m7_mem"] if comp == "ctlmem" else [f"u_obs.m7_{comp}"])
    if sorted(el["asserts"]) != wa: f.append(f"{ident}: ASSERTIONS {el['asserts']}, expected {wa}")
    exp = dict(assumes=len(want) + 2 * 2 * T.NLIST, covers=0)
    for kk in exp:
        if len(el[kk]) != exp[kk]: f.append(f"{ident}: PROPERTY COUNT {kk}: expected {exp[kk]}, elaborated {len(el[kk])}")
    label = h = "-"
    try:
        rbm = dict(par); rbm.pop("m7_top", None); h, label = CP.combine(S4.records(rbm, size))
    except CP.Refused as e: f.append(f"{ident}: CONFIGURATION REFUSED: {str(e)[-300:]}")
    return dict(model=model, sha=CP.sha(model), el={kk: len(x) for kk, x in el.items()}, label=label, hash=h, cuts=[], defines=defs, size=size, findings=f, kind="props",
                state_bits=len(sa), out_bits=len(oa), classified_bits=counts, compared_bits={k: len(a) for k, (a, _) in part.items()} | {"buf_entry_bits": 3 * 19, "buf_depths": [DA, DB, DB]})


BUILDERS = {"m7": build_m7}


def plan(j, lc, est):
    s = "16x16k128"
    for comp, lim in (("ctl", 25), ("mem", 20), ("arr", 20), ("out", 20)):     # buf withdrawn (review F1): with the writes tied the buffers are never written
        j(f"s44_m7_{comp}_{s}", ALLOC, f"m7:{comp}:{s}", "bmc", 3, lim, lc(s))           # depth 3: erratum E-7 (the cycle-1 assertion is read in solver step 2)
    j("s44_m7_canary_4x4k4", ALLOC, "m7_canary:ctlmem:4x4k4", "bmc", 3, 20, lc("4x4k4"), expect="NEGATIVE")
