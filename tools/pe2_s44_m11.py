"""PE-2 Stage 4.4 package M-11 (allocation MA-8, cap 290 s; owner's decision docs/290 section 2; preregistration docs/291).

Models
  m11c<P>_<comp>[_canary]:4x4k4   component-split one-step unwinding of SPLIT partition P (formal/pe2_s44/m11_top.sv + m11_obs.sv): R_P assumed in cycle 0, ONE
                                  component asserted (comp in ctl, mem, buf, arr, out); E2's converter grant `g` cut in both copies and the cut values assumed equal
                                  (the externally controlled grant schedule); P's out_valid is compared, never assumed
  g44:a1[_canary]:4x4k4           stutter lemma A-1 (formal/pe2_s44/m11_a1.vh, single engine)
Plugin of tools/pe2_s44_formal.py. Verification harness only."""
import json, os, re, shutil, time
import pe2_s42_formal as T
V, CP, F, S4, FR, S = T.V, T.CP, T.F, T.S4, T.FR, T.S

ROOT = T.ROOT; F44 = "formal/pe2_s44/"; BUILD = os.path.join(ROOT, "build", T.STAGE, "formal44", "models")
ALLOC = "MA-8"; CAP = 290
PROPS44 = F44 + "m11_a1.vh"
SRC = [F44 + "m11_top.sv", F44 + "m11_obs.sv", PROPS44]
COMPS = ("ctl", "mem", "buf", "arr", "out")
MEM = re.compile(r"(ea_max|eb_max0|eb_max1|sea|seb|rra|rrb)\[\d+\]$"); BUF = re.compile(r"(bufA|bufB0|bufB1)\[\d+\]$"); ARR = re.compile(r"(g_row|g_bfeed)\[")


def comp_of(name):
    n = name[3:]                                                     # strip u0. / u1.
    return "mem" if MEM.match(n) else "buf" if BUF.match(n) else "arr" if ARR.match(n) else "ctl"


def temps_alive(final_json):
    """as tools/pe2_s42_formal.py temps_alive, with this package's observer: flip-flops without a public name that are not property-file or observer ghosts: must be none"""
    mod = list(json.load(open(final_json))["modules"].values())[0]; q = {}
    for cn, c in mod["cells"].items():
        if S.is_ff(c["type"]):
            for b in c["connections"]["Q"]:
                if isinstance(b, int): q[b] = (cn, c.get("attributes", {}).get("src", ""))
    pub = {b for n, wv in mod["netnames"].items() if not wv.get("hide_name", 0) and "$" not in n and not (n[:3] in ("u0.", "u1.") and n[3:] in T.LOOPVARS) for b in wv["bits"] if isinstance(b, int)}
    return sorted({q[b][0][-80:] for b in q if b not in pub and "props.vh" not in q[b][1] and "m11_obs" not in q[b][1]})


def build_m11c(ident):
    """m11c<P>_<comp>[_canary]:<size>"""
    v, size = ident.split(":"); canary = v.endswith("_canary"); v = v.replace("_canary", ""); P = int(v[4]); comp = v.split("_")[1]; assert comp in COMPS
    work = os.path.join(BUILD, ident.replace(":", "_")); t0 = time.time()
    if os.path.exists(work): shutil.rmtree(work)
    os.makedirs(work)
    defs = ["S4_ANY", "S42_DR_A"] + (["S42_CANARY"] if canary else ["S44_M11_" + comp.upper()]); d = " ".join("-D" + x for x in defs)
    q = dict(F.params(size), P=P); il = os.path.join(work, "base.il"); js = os.path.join(work, "base.json"); rb = os.path.join(work, "rb.json"); cl = os.path.join(work, "cut.log")
    FR.ys(f"read_verilog -formal -sv {d} {F44}m11_top.sv {T.inst42()} {T.STUBS}\nchparam {' '.join(f'-set {a} {b}' for a, b in q.items())} m11_top\nhierarchy -top m11_top\nproc\nwrite_json {rb}\nflatten\n"
          f"select -assert-count 1 w:u0.g\nselect -assert-count 1 w:u1.g\ntee -o {cl} cutpoint w:u0.g w:u1.g\n"
          f"rename -top m11_top\nmemory_collect\nmemory_map\nwrite_rtlil -readable {il}\nwrite_json {js}\n", work, "base")
    par = CP.parse_yosys_json(rb); os.remove(rb); mod = json.load(open(js))["modules"]["m11_top"]; f = []
    cut = re.findall(r"Making wire \S*m11_top\.(u[01]\.g) a cutpoint", open(cl).read())
    if sorted(cut) != ["u0.g", "u1.g"]: f.append(f"{ident}: grant cut points made {cut}, expected u0.g, u1.g")
    cls, unknown, counts = T.classify_ff(mod, size, lambda pv_: pv_ == P or pv_ == "both")
    if unknown: f.append(f"{ident}: UNCLASSIFIED FLIP-FLOP BITS: {unknown[:8]}")
    pa, pb = cls[0], cls[1]
    if [x[0][3:] + str(x[1]) for x in pa] != [x[0][3:] + str(x[1]) for x in pb]: f.append(f"{ident}: the two copies' P-state lists differ")
    grp = {e: {c: [x for x in (pa if e == 0 else pb) if comp_of(x[0]) == c] for c in ("ctl", "mem", "buf", "arr")} for e in (0, 1)}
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
    cell = T.cell_text("\\u_obs", "\\m11_obs", par_, con)
    new, _ = FR.edit(open(il).read(), lambda it: "keep", cell); pil = os.path.join(work, "patched.il"); open(pil, "w").write(new)
    lst = {kk: os.path.join(work, kk + ".txt") for kk in ("assert", "assume", "cover")}; fj = os.path.join(work, "final.json")
    FR.ys(f"read_rtlil {pil}\nread_verilog -formal -sv {d} {F44}m11_obs.sv\nhierarchy -top m11_top\nprep -top m11_top\nflatten\nopt_clean\nwrite_json {fj}\nasync2sync\nchformal -lower\ndffunmap\n" +
          "".join(f"tee -q -o {p_} select -list t:${kk}\n" for kk, p_ in lst.items()) + f"write_smt2 -wires {os.path.join(work, 'model.smt2')}\n", work, "model")
    os.remove(pil); os.remove(il); os.remove(js)
    live_tmp = temps_alive(fj); os.remove(fj)
    if live_tmp: f.append(f"{ident}: EXCLUDED PROCESS TEMPORARIES SURVIVE IN THE MODEL: {live_tmp[:6]}")
    names = lambda p_: sorted(l.strip().split("/", 1)[-1] for l in open(p_) if l.strip()) if os.path.exists(p_) else []
    el = dict(asserts=names(lst["assert"]), assumes=names(lst["assume"]), covers=names(lst["cover"])); model = os.path.join(work, "model.smt2"); S4.rec_build(ident, round(time.time() - t0, 1), CP.sha(model))
    named = sorted(a for a in el["assumes"] if "props.vh:" not in a)
    want = sorted(["a_shape0", "a_shape0b", "a_shape1", "a_shape1b", "a_split", "a_pin", "a_pcf", "a_pwa", "a_pwb", "a_wrow", "u_obs.a_peq", "u_obs.a_gsched", "u0.a_ixr", "u0.a_ixc", "u1.a_ixr", "u1.a_ixc"])
    if named != want: f.append(f"{ident}: NAMED ASSUMPTIONS {named}, expected {want}")
    wa = ["u_obs.u_ctl", "u_obs.u_mem"] if canary else ["u_obs.u_" + comp]
    if sorted(el["asserts"]) != sorted(wa): f.append(f"{ident}: ASSERTIONS {el['asserts']}, expected {wa}")
    exp = dict(assumes=len(want) + 2 * (2 * T.NLIST + 2 * 14), covers=1)
    for kk in exp:
        if len(el[kk]) != exp[kk]: f.append(f"{ident}: PROPERTY COUNT {kk}: expected {exp[kk]}, elaborated {len(el[kk])}")
    for c in ("ctl", "mem", "buf", "arr"):
        if nbits[c] == 0: f.append(f"{ident}: component {c} is empty")
    label = hh = "-"
    try:
        rbm = dict(par); rbm.pop("m11_top", None); hh, label = CP.combine(S4.records(rbm, size))
    except CP.Refused as e: f.append(f"{ident}: CONFIGURATION REFUSED: {str(e)[-300:]}")
    return dict(model=model, sha=CP.sha(model), el={kk: len(x) for kk, x in el.items()}, label=label, hash=hh, cuts=["u0.g", "u1.g"], defines=defs, size=size, findings=f, kind="props",
                p_state_bits=len(pa), p_out_bits=len(po) + len(ia) + len(ea_), classified_bits=dict(counts, **{"comp_" + c: nbits[c] for c in nbits}))


BUILDERS = {f"m11c{p}_{c}": build_m11c for p in (0, 1) for c in COMPS}
NEG_OK = {f"m11c{p}_ctl": {"u_obs.u_ctl", "u_obs.u_mem"} for p in (0, 1)}          # the control model m11c<P>_ctl_canary asserts ctl and mem only
NEG_MUST = {}                                                                     # any failure of a STATE assertion (both are state): the rule is NEG_OK itself


def _a1_counts(size, canary):
    return (2 * 9 + (1 if canary else 0), 0, 2)


GROUPS = {"a1": dict(define="S44_A1", counts=_a1_counts, assumes=[], named=[], cut=True)}


def plan(j, lc, est):
    s = "4x4k4"; dr = est("s42_dr")(s)
    for p in (0, 1):
        for c, L in (("ctl", 24), ("mem", 20), ("buf", 20), ("arr", 20), ("out", 24)):
            j(f"s44_m11_{c}{p}_{s}", ALLOC, f"m11c{p}_{c}:{s}", "bmc", 3, L, lc(s) + dr)                              # depth 3: erratum E-7 (cycle 1 read in solver step 2)
        j(f"s44_m11_canary{p}_{s}", ALLOC, f"m11c{p}_ctl_canary:{s}", "bmc", 3, 20, lc(s) + dr, expect="NEGATIVE")
    # A-1: a next-state frame property, true in every state: base (depth 4) and one induction step from a free state; reachability cover; control
    j(f"s44_a1_base_{s}", ALLOC, f"g44:a1:{s}", "bmc", 4, 6, lc(s)); j(f"s44_a1_ind_{s}", ALLOC, f"g44:a1:{s}", "induction", 2, 6, [f"s44_a1_base_{s}"] + lc(s))
    j(f"s44_a1_cover_{s}", ALLOC, f"g44:a1:{s}", "cover", 16, 10, lc(s))
    j(f"s44_a1_canary_{s}", ALLOC, f"g44:a1_canary:{s}", "bmc", 16, 10, lc(s), expect="NEGATIVE")
