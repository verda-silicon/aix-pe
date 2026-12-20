#!/usr/bin/env python3
"""PE-2 Stage 4.8 E2 solver work (owner's decision docs/311; preregistration docs/312): RF-1b with M8-L and M8-A, the RF-2 componentwise decomposition, the separate XK-0
covers and the 64 x 64 XK-0 checks, the I-2 control I-2C2 and its two steps. Four SEPARATE allocations (docs/311 section 1: 745 s, no transfer):

    MA-7   200 s  RF-1b (M8-T with the two shape lines asserted jointly; docs/291 limits 72 s), then M8-L (94 s) and M8-A (34 s) with the shape lines assumed
    R48-O  240 s  RF-2 decomposition: per partition 2 controls (12 s) and 12 components (8 s), each component its own obligation
    R48-X  240 s  XK-0: three separate 16 x 16 covers (50 s), then 64 x 64 base, step, three separate covers and the NA-K control (190 s)
    R45-I   65 s  I-2C2 (the Stage 4.6 control model, induction depth 3), then the two named steps

    python3 tools/pe2_s48_formal.py plan | build <MODEL> | run <ALLOC>
Like the Stage 4.5 to 4.7 runners this runner PATCHES NOTHING: own execution loop, earlier runners' functions read only. No retry."""
import json, os, re, shutil, subprocess, sys, time
from collections import Counter
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import pe2_s42_formal as T  # noqa: E402
import pe2_s44_formal as S44  # noqa: E402
import pe2_s44_m8 as M8  # noqa: E402
import pe2_s44_m11 as M11  # noqa: E402
import pe2_s45_formal as S45  # noqa: E402
import pe2_s46_formal as S46  # noqa: E402
import pe2_s47_formal as S47  # noqa: E402
V, CP, X, F, S4, FR = T.V, T.CP, T.X, T.F, T.S4, T.FR

STAGE48 = "4.8"
CAPS = {"MA-7": 200, "R48-O": 240, "R48-X": 240, "R45-I": 65}
assert sum(CAPS.values()) == 745
USED_AT_PREREG = {"MA-7": 196.9 + 11.2, "R45-I": 41.6 + 20.0}            # ledger use of the two existing allocations before Stage 4.8 (1,352 lines; checked by the plan test)
PER_JOB = {"MA-7": 30, "R48-O": 20, "R48-X": 50, "R45-I": 30}
ALLOC48 = {a: dict(total=round(USED_AT_PREREG.get(a, 0.0) + CAPS[a], 1), per_job=PER_JOB[a]) for a in CAPS}
RESERVE = dict(before=1765.2, released=240 + 240, after=1285.2)
F48 = "formal/pe2_s48/"; PROPS48 = F48 + "s48_props.vh"
BUILD48 = os.path.join(ROOT, "build", T.STAGE, "formal48")
PLAN48 = os.path.join(T.RES, "plan_formal_s48.json"); PREREG = "docs/312_pe2_stage4_8_preregistration.md"
SRC48 = S47.SRC47 + ["tools/pe2_s48_formal.py", PROPS48]
M11D_SHA = {"m11d0_a0:4x4k4": "afe2168bb4243ea4edc67d76c34e8fee7b654c2ae2e974f5f08afc09a645ace6", "m11d0_a0_canary:4x4k4": "640bce5e19b52a839a0cc8ed3d65cf6143c539c91ca70db286611ce8a358a88b", "m11d0_a1:4x4k4": "80e7c4a6d2f13583c60a75fb13ae6bb965e10189cacbd124b61db8bc1ff7262d", "m11d0_b0:4x4k4": "8a0e1d328504926e5d167fcbc6eb4a68e59f300e2e7f943548623face18553ce", "m11d0_b1:4x4k4": "f62278bb597e0e1974d2a8962a18f6a6d3ed685ca58fdfa65a694d4e942af58b", "m11d0_b2:4x4k4": "3f639af90e43742891a6d33d701fe0fd3af48e77fceb54c45301cf41baa60d98", "m11d0_b3:4x4k4": "200319ef69201dee201885412f042b448100266a12244d5b3506797f599ba6a0", "m11d0_e0:4x4k4": "2d032885838fc34b7aef162e79b5ef21d7ce97f4431adba2a1c93cefa4aefca8", "m11d0_e1:4x4k4": "4719a312d5ab34d0a5667df6953f3d11b78d1159eb06f7b3b0af169f00140ce9", "m11d0_e2:4x4k4": "c2a670ae9bf41f8dfef76a1e27eb59919cddfe45f96bf84bd7d2d00a8133592e", "m11d0_e3:4x4k4": "f7f08eb0dc8886793061449654796f77f33dc6b2b9ddafe7dba96396db67ac76", "m11d0_en:4x4k4": "63459fda5299cb098a1ede80db934dec4043cff3e6674fc88a2107da9d15ff96", "m11d0_oif:4x4k4": "1a3e8ad7e57fb9dc19af0fd43518a88453bfecf2d999e2b2c74a29c2499dc291", "m11d0_oif_canary:4x4k4": "28bd22ca65d0df22e78e25236d8f5afbf510725cd9918e5c281f5050e2cb6ac5", "m11d1_a0:4x4k4": "be1012d62bffe9204009a881b26c41360dcde104b8741aa5016dc27e51fca20f", "m11d1_a0_canary:4x4k4": "02560584a02d43c70b41339a0829f03b70446ad3e72d74128f2bf6f16c681dd2", "m11d1_a1:4x4k4": "9b965f5274a99d4aa4e9fd2aa6ea87daf54c87976d0fb7bbcbb70578bacc3532", "m11d1_b0:4x4k4": "f67043343e08df7d47d21157c5cba3d7071420b64fb77969dc3e0d290a8e55f0", "m11d1_b1:4x4k4": "3a547278d5d0f3e3a67e0c7e6f81bfde5a99d3803a43352095f4da0845c729e4", "m11d1_b2:4x4k4": "551f3012d55a7e4e7b152dfda83bb1f13b5d591928eb56b36c440da6fc6401aa", "m11d1_b3:4x4k4": "55eb7b46fb9ab3a96b4c9773519c3ebd6c2576f2130d7ead57f282cf85dde1a3", "m11d1_e0:4x4k4": "45f2fc98954f894ecb8d21ea2a9bbf09afb47e40ce245c1e3725eaab7f0950b2", "m11d1_e1:4x4k4": "ed76d54386a51cf9da960e5765501f626bc768373d6cc9c099c15fdcdd1fca2d", "m11d1_e2:4x4k4": "636848acf6472d71dceb8aee8de37e47160cf2a52e35afed4a0e262b5a4bfb2d", "m11d1_e3:4x4k4": "7fcd872dda3b37900add25d34f485604bd9192a3b3a7351fcc3011d3c45f8d5e", "m11d1_en:4x4k4": "82f0b4b3a9748c867dbf1e8fe39e2656407f8a4ed06c3d489e293ddb8a140518", "m11d1_oif:4x4k4": "a12effd69fa5450663eae9f6a90e5008737055d66a4d97ea916b3b19d017d58c", "m11d1_oif_canary:4x4k4": "581244fc31bbd23da8c46f3ad187f30d4a46f202b67b5e27508f2682429edc2f"}      # the reviewed component models (review R-15 finding 8): the preflight refuses a rebuild that differs
LWN = S45.LWN; NL = 2 * T.NLIST; TOPLW6 = S46.TOPLW6; PROPS45 = S45.PROPS45


def _m8(g, canary, extra_a=0, extra_u=0):
    return lambda size: (lambda a, u, c: (a + extra_a, u + NL + 3 + extra_u, c))(*M8._cnt(g)(size, canary))


def _xkn(size): return S46._xkn(size)


GROUPS48 = {
    # RF-1b (MA-7): the RF-1 groups of Stage 4.6 with the shape lines S48_SHP asserted jointly (m8t) or assumed (m8l, m8a: after RF-1b)
    "m8t":   dict(defines=["S4_ANY", "S44_M8T", "S42_DR_A", "S45_ILK0_A", "S48_SHP"], top=None, named=[], cut=lambda s: [], counts=_m8("m8t", False, extra_a=4), ref="g44:m8t", shp="assert"),
    "m8t_c": dict(defines=["S4_ANY", "S44_M8T", "S42_DR_A", "S45_ILK0_A", "S48_SHP", "S44_CANARY"], top=None, named=[], cut=lambda s: [], counts=_m8("m8t", True, extra_a=4), ref="g44:m8t_canary", shp="assert",
                  ctrl=("m8_props.vh", {"p_canary44"}), plain="m8t"),
    "m8l":   dict(defines=["S4_ANY", "S44_M8L", "S44_M8T_A", "S42_DR_A", "S42_M5H_A", "S42_M5C", "S45_ILK0_A", "S48_SHP_A"], top=None, named=["dut.a_i42", "dut.a_j42"], cut=lambda s: [], counts=_m8("m8l", False, extra_u=4), ref="g44:m8l", shp="assume"),
    "m8l_c": dict(defines=["S4_ANY", "S44_M8L", "S44_M8T_A", "S42_DR_A", "S42_M5H_A", "S42_M5C", "S45_ILK0_A", "S48_SHP_A", "S44_CANARY"], top=None, named=["dut.a_i42", "dut.a_j42"], cut=lambda s: [], counts=_m8("m8l", True, extra_u=4),
                  ref="g44:m8l_canary", shp="assume", ctrl=("m8_props.vh", {"p_canary44"}), plain="m8l"),
    "m8a":   dict(defines=["S4_ANY", "S44_M8A", "S44_M8T_A", "S42_DR_A", "S45_ILK0_A", "S48_SHP_A"], top=None, named=[], cut=lambda s: [], counts=_m8("m8a", False, extra_u=4), ref="g44:m8a", shp="assume"),
    "m8a_c": dict(defines=["S4_ANY", "S44_M8A", "S44_M8T_A", "S42_DR_A", "S45_ILK0_A", "S48_SHP_A", "S44_CANARY"], top=None, named=[], cut=lambda s: [], counts=_m8("m8a", True, extra_u=4), ref="g44:m8a_canary", shp="assume",
                  ctrl=("m8_props.vh", {"p_canary44"}), plain="m8a"),
    # XK-0 (R48-X): the Stage 4.6 XK-0 groups (base, step, control) and three single-cover models with XK-0 ASSUMED (established at the size by its base and step)
    "xk0":   dict(defines=["S46_XK0"], top=TOPLW6, named=LWN, cut=lambda s: ["g"] + S4.CUTS[s], counts=lambda s: (_xkn(s), 0, 3)),
    "xk0_c": dict(defines=["S46_XK0", "S46_NOK"], top=TOPLW6, named=LWN, cut=lambda s: ["g"] + S4.CUTS[s], counts=lambda s: (_xkn(s), 0, 3), ctrl=("s46_props.vh", S46.XKT), plain="xk0"),
    "xkc0":  dict(defines=["S46_XK0_A", "S48_XKC0"], top=TOPLW6, named=LWN, cut=lambda s: ["g"] + S4.CUTS[s], counts=lambda s: (0, _xkn(s), 1)),
    "xkc1":  dict(defines=["S46_XK0_A", "S48_XKC1"], top=TOPLW6, named=LWN, cut=lambda s: ["g"] + S4.CUTS[s], counts=lambda s: (0, _xkn(s), 1)),
    "xkc2":  dict(defines=["S46_XK0_A", "S48_XKC2"], top=TOPLW6, named=LWN, cut=lambda s: ["g"] + S4.CUTS[s], counts=lambda s: (0, _xkn(s), 1)),
}
_LOC = re.compile(r"(\w+_props\.vh:\d+)")


def _locs(xs): return Counter(m.group(1) for x in xs for m in [_LOC.search(x)] if m)


def same_as44_shp(ident, el, ref, shp):
    """the Stage 4.4 model's property lines plus exactly the ILK-0 assumptions and the S48 shape lines (asserted or assumed); nothing else differs"""
    try: ref_el = json.load(open(os.path.join(S44.BUILD44, "models", ref.replace(":", "_"), "built.json")))["el"]
    except Exception as e: return [f"{ident}: Stage 4.4 reference model {ref} not available: {type(e).__name__}: {e}"[-300:]]
    lines = [i + 1 for i, l in enumerate(open(os.path.join(ROOT, PROPS48))) if "[shp_pn]" in l or "[shp_pk]" in l]
    s48 = Counter({f"s48_props.vh:{n}": 2 for n in lines})
    ilk = Counter({f"s45_props.vh:{n}": 1 for n in (47, 48, 49)})
    f = []
    for k, extra in (("asserts", s48 if shp == "assert" else Counter()), ("covers", Counter()), ("assumes", ilk + (s48 if shp == "assume" else Counter()))):
        have, want = _locs(el[k]), _locs(ref_el[k]) + extra
        if have != want: f.append(f"{ident}: {k} lines differ from {ref} + the declared additions: +{dict(have - want)} -{dict(want - have)}"[:400])
    return f


def inst48():
    src = open(os.path.join(ROOT, T.ENGP)).read(); assert src.count("endmodule") == 1; i = src.rindex("endmodule")
    out = src[:i] + "".join(f'`include "{p}"\n' for p in (T.PROPS, T.PROPS42, M8.PROPS44, PROPS45, S46.PROPS46, PROPS48)) + src[i:]
    p = os.path.join(BUILD48, "src", "props48", "mx_stream_p.v"); os.makedirs(os.path.dirname(p), exist_ok=True)
    if not os.path.exists(p) or open(p).read() != out: open(p, "w").write(out)
    return os.path.relpath(p, ROOT)


def build_g48(ident):
    _, g, size = ident.split(":"); G = GROUPS48[g]
    top = G["top"] or T.TOP; cuts = G["cut"](size)
    work = os.path.join(BUILD48, "models", ident.replace(":", "_")); memo = os.path.join(work, "built.json")
    defs = ["PD_RST_FREE"] + G["defines"]
    key = CP.cache_key(CP.sources_closure([top, T.ENGP, T.STUBS, "formal/pe2_pd/cell_ctl.vh", T.PROPS, T.PROPS42, M8.PROPS44, PROPS45, S46.PROPS46, PROPS48]), T.TOOLS + [os.path.abspath(__file__)], CP.H([F.params(size), defs, cuts, top]))
    if os.path.exists(memo) and json.load(open(memo))["key"] == key and CP.sha(os.path.join(work, "model.smt2")) == json.load(open(memo))["sha"]:
        d = json.load(open(memo))
    else:
        if os.path.exists(work): shutil.rmtree(work)
        os.makedirs(work); rb = os.path.join(work, "rb.json"); cl = os.path.join(work, "cut.log"); t0 = time.time()
        post = [f"write_json {rb}", "flatten"] + ([f"select -assert-count 1 w:dut.{c}" for c in cuts] + [f"tee -o {cl} cutpoint " + " ".join(f"w:dut.{c}" for c in cuts)] if cuts else []) + ["opt_clean -purge"]
        el, model = V.elaborate(dict(top="fc_top", sources=[top, inst48(), T.STUBS], params=F.params(size), defines=defs, post_prep=post), work)
        d = dict(key=key, sha=CP.sha(model), el=el, rb=CP.parse_yosys_json(rb), cut_made=re.findall(r"Making wire fc_top\.dut\.(\w+) a cutpoint", open(cl).read()) if cuts else [], build_seconds=round(time.time() - t0, 1)); os.remove(rb); json.dump(d, open(memo, "w"))
        S4.rec_build(ident, d["build_seconds"], d["sha"])
    a, u, c = G["counts"](size)
    named = sorted(x for x in d["el"]["assumes"] if "props.vh:" not in x); want_named = sorted(T.ENV + T.SYM + G["named"])
    exp = dict(asserts=a, assumes=len(want_named) + u, covers=c)
    f = [f"{ident}: PROPERTY COUNT {kk}: expected {exp[kk]}, elaborated {len(d['el'][kk])}" for kk in exp if len(d["el"][kk]) != exp[kk]]
    if named != want_named: f.append(f"{ident}: NAMED ASSUMPTIONS {named}, expected {want_named}")
    if sorted(d["cut_made"]) != sorted(cuts): f.append(f"{ident}: cut points made {d['cut_made']}, expected {cuts}")
    if "ref" in G: f += same_as44_shp(ident, d["el"], G["ref"] + ":" + size, G["shp"])
    if g.startswith("xkc"):                                           # exactly the one declared cover, statement of s46_props.vh line 49 / 50 / 51
        want = {"xkc0": "[c_xk_pk]", "xkc1": "[c_xk_row]", "xkc2": "[c_xk_col]"}[g]
        lines = [i + 1 for i, l in enumerate(open(os.path.join(ROOT, PROPS48))) if want in l]
        if [k for k in _locs(d["el"]["covers"])] != [f"s48_props.vh:{n}" for n in lines]: f.append(f"{ident}: covers {dict(_locs(d['el']['covers']))}, expected only {want}")
    label = h = "-"
    try: h, label = CP.combine(S4.records(d["rb"], size))
    except CP.Refused as e: f.append(f"{ident}: CONFIGURATION REFUSED: {str(e)[-300:]}")
    return dict(model=os.path.join(work, "model.smt2"), sha=d["sha"], el={kk: len(v) for kk, v in d["el"].items()}, label=label, hash=h, cuts=cuts, defines=defs, size=size, findings=f, kind="props", top=top)


# ---------------------------------------------------------------- RF-2 decomposition: m11d<P>_<comp>[_canary]:4x4k4
def comps(size):
    r, c, _ = T.SIZES[size]
    return ["oif"] + [f"e{j}" for j in range(c)] + [f"a{i}" for i in range(r // 2)] + [f"b{j}" for j in range(c)] + ["en"]


def partition_bits(P, size, po, pq, ia, ib, ea_, eb_, cin_rows, cin_cols):
    """the component -> (oa, ob, ia, ib, ea, eb) bit lists; the components partition the u_out comparison exactly (checked)"""
    r, c, _ = T.SIZES[size]; out = {}
    idx = lambda lst, names: [k for k, (n, _) in enumerate(lst) if n[3:] in names]
    for comp in comps(size):
        if comp == "oif": out[comp] = (po, pq, [], [], [], [])
        elif comp == "en": out[comp] = ([], [], [ia[-1]], [ib[-1]], [], [])
        elif comp[0] == "e":
            j = int(comp[1:]); sl = slice(11 * j, 11 * (j + 1)); out[comp] = ([], [], [], [], ea_[sl], eb_[sl])
        elif comp[0] == "a":
            ks = idx(ia, cin_rows[int(comp[1:])]); out[comp] = ([], [], [ia[k] for k in ks], [ib[k] for k in ks], [], [])
        elif comp[0] == "b":
            ks = idx(ia, [cin_cols[int(comp[1:])]]); out[comp] = ([], [], [ia[k] for k in ks], [ib[k] for k in ks], [], [])
        else: raise KeyError(comp)
    f = []
    for name, full, pos in (("oa", po, 0), ("ia", ia, 2), ("ea", ea_, 4)):
        got = [b for v in out.values() for b in v[pos]]
        if sorted(got) != sorted(full) or len(got) != len(set(got)): f.append(f"component bits of {name} do not partition the u_out vector: {len(got)} selected, {len(set(got))} distinct, {len(full)} in u_out")
    if any(len(v[4]) not in (0, 11) for v in out.values()) or len(ea_) != 11 * c: f.append(f"converter-scale bits are not 11 per column: {len(ea_)}")
    return out, f


def build_m11d(ident):
    """the Stage 4.6 RF-2 model (tools/pe2_s46_formal.py build_m11o, its construction step for step: two copies on the L-1a top, the grant cut, R_P, the equal grant
    schedule, the lifecycle list, S42_DR and XK-0 assumed in both copies) with the observer's comparison vectors restricted to ONE component; the observer and its
    assertion u_out are formal/pe2_s46/m11o_obs.sv unchanged"""
    v, size = ident.split(":"); canary = v.endswith("_canary"); v = v.replace("_canary", ""); P = int(v[4]); comp = v.split("_", 1)[1]; assert v == f"m11d{P}_{comp}" and comp in comps(size)
    work = os.path.join(BUILD48, "models", ident.replace(":", "_")); t0 = time.time()
    if os.path.exists(work): shutil.rmtree(work)
    os.makedirs(work)
    defs = ["S4_ANY", "S42_DR_A", "S46_XK0_A"] + (["S42_CANARY"] if canary else []); dd = " ".join("-D" + x for x in defs)
    q = dict(F.params(size), P=P); il = os.path.join(work, "base.il"); js = os.path.join(work, "base.json"); rb = os.path.join(work, "rb.json"); cl = os.path.join(work, "cut.log")
    FR.ys(f"read_verilog -formal -sv {dd} {S46.M11TOP} {S46.inst46('m11')} {T.STUBS}\nchparam {' '.join(f'-set {a} {b}' for a, b in q.items())} m11_top\nhierarchy -top m11_top\nproc\nwrite_json {rb}\nflatten\n"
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
    rows = list(range(0, h) if P == 0 else range(h, r_))
    cin_rows = [[f"a_h[{i * (c_ + 1)}]", f"v_h[{i * (c_ + 1)}]", f"f_h[{i * (c_ + 1)}]"] for i in rows]
    cin_cols = [(f"b_v[{j}]" if P == 0 else f"cut_w[{j}]") for j in range(c_)]
    cin = [x[0] for x in cin_rows] + [x[1] for x in cin_rows] + [x[2] for x in cin_rows] + cin_cols     # the Stage 4.6 order
    for x in cin:
        for e in ("u0.", "u1."):
            if e + x not in nets: f.append(f"{ident}: cell-input net {e + x} not found")
    cin = [x for x in cin if "u0." + x in nets and "u1." + x in nets]
    ia = [("u0." + x, i) for x in cin for i in range(len(nets["u0." + x]["bits"]))] + [("u0.en", P)]
    ib = [("u1." + x, i) for x in cin for i in range(len(nets["u1." + x]["bits"]))] + [("u1.en", P)]
    eb = [f"g_conv[{j}].ebase" for j in range(c_)]
    ea_ = [("u0." + x, i) for x in eb if "u0." + x in nets for i in range(len(nets["u0." + x]["bits"]))]
    eb_ = [("u1." + x, i) for x in eb if "u1." + x in nets for i in range(len(nets["u1." + x]["bits"]))]
    parts, pf = partition_bits(P, size, po, pq, ia, ib, ea_, eb_, cin_rows, cin_cols); f += [f"{ident}: {x}" for x in pf]
    so, sq_, si, sj, se, sf = parts[comp]
    par_ = dict(NC_=max(1, nbits["ctl"]), NM=max(1, nbits["mem"]), NB=max(1, nbits["buf"]), NA=max(1, nbits["arr"]), NO=max(1, len(so)), NI=max(1, len(si)), NE=max(1, len(se)))
    con = dict(clk="\\clk", ca_=T.vec(grp[0]["ctl"]), cb_=T.vec(grp[1]["ctl"]), ma=T.vec(grp[0]["mem"]), mb=T.vec(grp[1]["mem"]), ba=T.vec(grp[0]["buf"]), bb=T.vec(grp[1]["buf"]),
               aa=T.vec(grp[0]["arr"]), ab=T.vec(grp[1]["arr"]), oa=T.vec(so), ob=T.vec(sq_), ia=T.vec(si), ib=T.vec(sj), ea=T.vec(se), eb=T.vec(sf),
               va=f"\\u0.out_valid [{P}]", vb=f"\\u1.out_valid [{P}]", ga="\\u0.g", gb="\\u1.g")
    cell = T.cell_text("\\u_obs", "\\m11o_obs", par_, con)
    new, _ = FR.edit(open(il).read(), lambda it: "keep", cell); pil = os.path.join(work, "patched.il"); open(pil, "w").write(new)
    lst = {kk: os.path.join(work, kk + ".txt") for kk in ("assert", "assume", "cover")}; fj = os.path.join(work, "final.json")
    FR.ys(f"read_rtlil {pil}\nread_verilog -formal -sv {dd} {S46.M11OBS}\nhierarchy -top m11_top\nprep -top m11_top\nflatten\nopt_clean\nwrite_json {fj}\nasync2sync\nchformal -lower\ndffunmap\n" +
          "".join(f"tee -q -o {p_} select -list t:${kk}\n" for kk, p_ in lst.items()) + f"write_smt2 -wires {os.path.join(work, 'model.smt2')}\n", work, "model")
    os.remove(pil); os.remove(il); os.remove(js)
    live_tmp = S46.temps_alive46(fj); os.remove(fj)
    if live_tmp: f.append(f"{ident}: EXCLUDED PROCESS TEMPORARIES SURVIVE IN THE MODEL: {live_tmp[:6]}")
    names = lambda p_: sorted(l.strip().split("/", 1)[-1] for l in open(p_) if l.strip()) if os.path.exists(p_) else []
    el = dict(asserts=names(lst["assert"]), assumes=names(lst["assume"]), covers=names(lst["cover"])); model = os.path.join(work, "model.smt2"); S4.rec_build(ident, round(time.time() - t0, 1), CP.sha(model))
    named = sorted(a for a in el["assumes"] if "props.vh:" not in a)
    if named != S46.WANT_M11O: f.append(f"{ident}: NAMED ASSUMPTIONS {named}, expected {S46.WANT_M11O}")
    if sorted(el["asserts"]) != ["u_obs.u_out"]: f.append(f"{ident}: ASSERTIONS {el['asserts']}, expected ['u_obs.u_out']")
    exp = dict(assumes=len(S46.WANT_M11O) + 2 * (NL + 2 * 14 + _xkn(size)), covers=1)
    for kk in exp:
        if len(el[kk]) != exp[kk]: f.append(f"{ident}: PROPERTY COUNT {kk}: expected {exp[kk]}, elaborated {len(el[kk])}")
    ref = S46.REF_M11[P]
    if size == "4x4k4" and (len(pa) != ref[0] or {"comp_" + c: nbits[c] for c in nbits} != ref[1]): f.append(f"{ident}: P-state classification {len(pa)} {nbits} differs from Stage 4.4 {ref}")
    label = hh = "-"
    try:
        rbm = dict(par); rbm.pop("m11_top", None); hh, label = CP.combine(S4.records(rbm, size))
    except CP.Refused as e: f.append(f"{ident}: CONFIGURATION REFUSED: {str(e)[-300:]}")
    return dict(model=model, sha=CP.sha(model), el={kk: len(x) for kk, x in el.items()}, label=label, hash=hh, cuts=["u0.g", "u1.g"], defines=defs, size=size, findings=f, kind="props",
                component=comp, component_bits=dict(oa=len(so), ia=len(si), ea=len(se)), top=S46.M11TOP)


def build48(m):
    if m.startswith("g48:"): return build_g48(m)
    if m.startswith("m11d"): return build_m11d(m)
    return S46.build46(m)                                             # the I-2 models are the Stage 4.6 models, built by the Stage 4.6 builder (unpatched)


def ctrl_plain(m):
    if m.startswith("g48:"):
        _, g, s = m.split(":"); p = GROUPS48[g].get("plain")
        return f"g48:{p}:{s}" if p else None
    if m.startswith("m11d") and "_canary" in m: return m.replace("_canary", "")
    if m.startswith("g46:"): return S46.ctrl_plain(m)
    return None


def negative_ok48(model, failed):
    if not failed: return False
    if model.startswith("m11d"): return sorted(failed) == ["u_obs.u_out"]
    if model.startswith("g46:"): return S46.negative_ok46(model, failed)
    fname, ok = GROUPS48[model.split(":")[1]]["ctrl"]; cache = {}
    def tag(a):
        mm = re.search(r"(formal/[\w/]+\.vh):(\d+)", a)
        if not mm or not mm.group(1).endswith(fname): return None
        if mm.group(1) not in cache: cache[mm.group(1)] = S46._tags(mm.group(1))
        return cache[mm.group(1)].get(int(mm.group(2)))
    return all(tag(a) in ok for a in failed)


# ---------------------------------------------------------------- the plan (docs/312)
def plan48():
    P = []
    def j(name, alloc, model, mode, depth, limit, needs=(), **kw):
        P.append(dict(name=name, allocation=alloc, model=model, mode=mode, depth=depth, limit=limit, needs=list(needs), stage=STAGE48, release="docs/311", preregistration="docs/312", **kw))
    lc = lambda s: [f"e2_lc2_base_{s}", f"e2_lc2_ind_{s}"]
    dr4 = ["s42_dr_base_4x4k4", "s42_dr_ind_4x4k4"]; ilk4 = ["s45_ilk0_base_4x4k4", "s45_ilk0_ind_4x4k4"]; m5h4 = ["s42_m5h3_base_4x4k4", "s42_m5h3_ind_4x4k4"]; s = "4x4k4"
    # ---- MA-7: RF-1b, then M8-L and M8-A (each its own obligation, both after RF-1b's base and step); the docs/291 depths and limits
    base = lc(s) + dr4 + ilk4
    j("s48_m8t_base_4x4k4", "MA-7", f"g48:m8t:{s}", "bmc", 8, 25, base)
    j("s48_m8t_ind_4x4k4", "MA-7", f"g48:m8t:{s}", "induction", 2, 20, ["s48_m8t_base_4x4k4"] + base)
    j("s48_m8t_cover_4x4k4", "MA-7", f"g48:m8t:{s}", "cover", 16, 15, base)
    j("s48_m8t_canary_4x4k4", "MA-7", f"g48:m8t_c:{s}", "bmc", 16, 12, base, expect="NEGATIVE")
    t = ["s48_m8t_base_4x4k4", "s48_m8t_ind_4x4k4", "s48_m8t_canary_4x4k4"]; l = base + t + m5h4      # review R-15 finding 4: M8-L / M8-A also need RF-1b's control
    j("s48_m8l_base_4x4k4", "MA-7", f"g48:m8l:{s}", "bmc", 8, 30, l)
    j("s48_m8l_ind_4x4k4", "MA-7", f"g48:m8l:{s}", "induction", 2, 30, ["s48_m8l_base_4x4k4"] + l)
    j("s48_m8l_cover_4x4k4", "MA-7", f"g48:m8l:{s}", "cover", 16, 20, l)
    j("s48_m8l_canary_4x4k4", "MA-7", f"g48:m8l_c:{s}", "bmc", 16, 14, l, expect="NEGATIVE")
    j("s48_m8a_base_4x4k4", "MA-7", f"g48:m8a:{s}", "bmc", 6, 12, base + t)
    j("s48_m8a_ind_4x4k4", "MA-7", f"g48:m8a:{s}", "induction", 2, 12, ["s48_m8a_base_4x4k4"] + base + t)
    j("s48_m8a_canary_4x4k4", "MA-7", f"g48:m8a_c:{s}", "bmc", 16, 10, base + t, expect="NEGATIVE")
    # ---- R48-O: RF-2 decomposition (docs/306 section 2). The RF-2 prerequisites; per partition the two controls first; every component its own obligation
    o = ["s45_lcw_base_4x4k4", "s45_lcw_ind_4x4k4"] + lc(s) + dr4 + ["s46_drc_base_4x4k4", "s46_drc_ind_4x4k4", "s46_drc_cover_4x4k4", "s46_drc_canary_4x4k4"] + [f"s46_xk0_{x}_4x4k4" for x in ("base", "ind", "cover", "canary")]
    for p in (0, 1):
        ctl = [f"s48_m11d_ctloif{p}_4x4k4", f"s48_m11d_ctla0{p}_4x4k4"]
        rec = lambda m: dict(recorded_model_sha256=M11D_SHA[m])
        j(ctl[0], "R48-O", f"m11d{p}_oif_canary:{s}", "bmc", 3, 16, o, expect="NEGATIVE", reason="control: P's abort free per copy; the O-IF component must fail", **rec(f"m11d{p}_oif_canary:{s}"))
        j(ctl[1], "R48-O", f"m11d{p}_a0_canary:{s}", "bmc", 3, 20, o, expect="NEGATIVE", reason="control: P's abort free per copy; the O-A component of P's first row must fail (earliest difference in the last step: zero depth margin, review R-15 finding 1)", **rec(f"m11d{p}_a0_canary:{s}"))
        for c in comps(s):                                            # review R-15 finding 1: oif, e*, en are gated by the oif control only; a*, b* (the cell-input datapath) by the a0 control only
            j(f"s48_m11d_{c}{p}_4x4k4", "R48-O", f"m11d{p}_{c}:{s}", "bmc", 3, 7, o + ([ctl[1]] if c[0] in "ab" else [ctl[0]]), **rec(f"m11d{p}_{c}:{s}"))
    # ---- R48-X: XK-0 separate 16 x 16 covers, then 64 x 64 (every 64 x 64 check needs the three 16 x 16 covers and the 16 x 16 base, step and control)
    x16 = ["s46_xk0_base_16x16k128", "s46_xk0_ind_16x16k128", "s46_xk0_canary_16x16k128"]
    cov = []
    for g, d, lim in (("xkc0", 6, 10), ("xkc1", 10, 20), ("xkc2", 10, 20)):
        n = f"s48_{g}_cover_16x16k128"; j(n, "R48-X", f"g48:{g}:16x16k128", "cover", d, lim, x16); cov.append(n)
    s = "64x64k128"
    j(f"s48_xk0_base_{s}", "R48-X", f"g48:xk0:{s}", "bmc", 4, 30, x16 + cov)
    j(f"s48_xk0_ind_{s}", "R48-X", f"g48:xk0:{s}", "induction", 2, 50, [f"s48_xk0_base_{s}"] + x16 + cov)
    for g, d in (("xkc0", 6), ("xkc1", 10), ("xkc2", 10)):
        j(f"s48_{g}_cover_{s}", "R48-X", f"g48:{g}:{s}", "cover", d, 30, [f"s48_xk0_base_{s}", f"s48_xk0_ind_{s}"] + x16 + cov, reason="XK-0 assumed: established at 64 x 64 by its base and step first")
    j(f"s48_xk0_canary_{s}", "R48-X", f"g48:xk0_c:{s}", "bmc", 6, 20, x16 + cov, expect="NEGATIVE")
    # ---- R45-I: I-2C2 (the Stage 4.6 control model unchanged, in induction mode, depth 3: two steps of margin, docs/306 section 4), then the two steps
    j("s48_i2_canary_4x4k4", "R45-I", "g46:i2_c:4x4k4", "induction", 3, 20, expect="NEGATIVE", recorded_model_sha256="08a2bea95e3cafa98f7241c5da1c36aaec84ac2bd4cafeeadf9164006efe26e4", reason="I-2C2: s46_i2_canary_4x4k4's model (TIMEOUT in step 3 of bmc 4, zero margin) as an induction of depth 3: earliest counterexample in step 1")
    j("s48_i2_ind_16x16k128", "R45-I", "g46:i2:16x16k128", "induction", 2, 15, ["s48_i2_canary_4x4k4"])
    j("s48_i2_ind_64x64k128", "R45-I", "g46:i2:64x64k128", "induction", 2, 30, ["s48_i2_canary_4x4k4", "s48_i2_ind_16x16k128"])
    names = [p["name"] for p in P]; assert len(set(names)) == len(names)
    old = {p["name"] for p in T.plan42()} | {p["name"] for p in S44.plan44()} | {p["name"] for p in S45.plan45()} | {p["name"] for p in S46.plan46()} | {p["name"] for p in S47.plan47()}
    assert not (set(names) & old), set(names) & old
    for a in CAPS:
        Ls = [p["limit"] for p in P if p["allocation"] == a]; assert Ls and max(Ls) <= ALLOC48[a]["per_job"] and sum(Ls) == CAPS[a], (a, sum(Ls))
    assert not S4.check_plan_depths(P)
    return P


def pre_committed48():
    f = []
    def g(*a):
        r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True)
        if r.returncode: f.append(f"git {' '.join(a[:3])}: exit {r.returncode}: {r.stderr.strip()[:200]}")
        return r.stdout
    try:
        if json.loads(g("show", "HEAD:results/pe2_s4/plan_formal_s48.json"))["checks"] != json.loads(json.dumps(plan48())): f.append("results/pe2_s4/plan_formal_s48.json in HEAD is not the plan of this runner")
    except Exception:
        f.append("results/pe2_s4/plan_formal_s48.json is not committed")
    if not g("log", "--format=%H", "-1", "--", PREREG).strip(): f.append(f"the preregistration {PREREG} is not committed")
    dirty = g("status", "--porcelain", "--", "tools", "formal", "pe2", PREREG, "results/pe2_s4/plan_formal_s48.json").strip()
    if dirty: f.append(f"uncommitted runner, harness, engine or preregistration changes: {dirty[:300]}")
    try: V.snapshot()
    except Exception as e: f.append(f"pinned snapshot: {e}")
    return f + [f"source missing: {x}" for x in SRC48 if not os.path.exists(os.path.join(ROOT, x))]


def run48(alloc):
    P48 = plan48(); mine = [p for p in P48 if p["allocation"] == alloc]
    b = X.Batch(T.STAGE, T.LEDGER, ALLOC48); started = set(b.started()); res = b.results()
    P = S4.dep_order([p for p in mine if p["name"] not in started]); want = sum(p["limit"] for p in P)
    spent = round(sum(res[p["name"]]["cost"] for p in P48 if p["allocation"] == alloc and p["name"] in res), 1)
    left = round(ALLOC48[alloc]["total"] - b.used(alloc), 1)
    if not P: print(alloc, "nothing left to start"); return {}
    if spent + want > CAPS[alloc] or left < want:
        print(f"{alloc}: STOP before starting: Stage 4.8 recorded {spent} s + pending {want} s vs cap {CAPS[alloc]} s; ledger balance {left} s"); return {}
    print(f"{alloc}: Stage 4.8 recorded {spent} s + pending {want} s <= cap {CAPS[alloc]} s; ledger balance {left} s")
    built, early = {}, []
    def pre_static():
        early.extend(S4.C.pre_tools() + pre_committed48()); return list(early)
    def pre_build():
        if early: return []
        f = []
        for m in dict.fromkeys(p["model"] for p in P):
            try: built[m] = build48(m); f += built[m]["findings"]
            except Exception as e: f.append(f"model {m}: BUILD FAILED: {type(e).__name__}: {e}"[-700:])
        for p in P:                                                   # I-2C2 runs the IDENTICAL Stage 4.6 control model
            if p.get("recorded_model_sha256") and p["model"] in built and built[p["model"]]["sha"] != p["recorded_model_sha256"]:
                f.append(f"{p['name']}: model sha {built[p['model']]['sha'][:16]} differs from the recorded {p['recorded_model_sha256'][:16]}")
        for m in [m for m in built if ctrl_plain(m)]:
            plain = ctrl_plain(m)
            try:
                if plain not in built: built[plain] = build48(plain); f += built[plain]["findings"]
                if built[plain]["sha"] == built[m]["sha"]: f.append(f"{m}: NEGATIVE CONTROL INEFFECTIVE: its model is identical to {plain}")
            except Exception as e: f.append(f"model {plain} (control comparison): BUILD FAILED: {type(e).__name__}: {e}"[-700:])
        return f
    def job(p):
        def execute(ctx):
            m = built[p["model"]]
            man = V.manifest(T.STAGE, "formal__" + p["name"], [os.path.join(ROOT, x) for x in SRC48], dict({k: v for k, v in p.items() if k != "name"}, model_sha256=m["sha"], cuts=m["cuts"], defines=m["defines"]), f"python3 tools/pe2_s48_formal.py run {alloc}", out=os.path.join(T.RES, "manifests"))
            kept = os.path.join(T.RES, "solver_logs", p["name"] + ".log"); os.makedirs(os.path.dirname(kept), exist_ok=True)
            stt, cost, d = S4.smtbmc_kept(m["model"], p["mode"], p["depth"], p["limit"], kept, None)
            d["solver_log"] = os.path.relpath(kept, ROOT); d["solver_log_sha256"] = CP.sha(kept)
            if stt in ("PASS", "FAIL"):
                lg = open(kept).read()
                if S4.log_status(lg) != stt: stt = "ERROR"; d["tail"] = f"runner status disagrees with the solver log ({S4.log_status(lg)})"
                elif p["mode"] == "cover":
                    rc, uc, _ = S4.cover_cells(lg); d["covers_reached_cells"] = rc; d["covers_unreached"] = uc; d["covers_reached"] = rc
            if p.get("expect") == "NEGATIVE" and stt == "FAIL" and not negative_ok48(p["model"], d["asserts_failed"]):
                stt = "ERROR"; d["tail"] = f"negative control model: assertions other than the control's own failed: {d['asserts_failed'][:6]}"
            if p["mode"] == "cover" and (stt == "FAIL" or (stt == "PASS" and (d["covers_unreached"] or len(d["covers_reached"]) != m["el"]["covers"]))): stt = "VACUOUS"
            return stt, cost, dict(manifest=man["name"], model_sha256=m["sha"], config_label=m["label"], config_hash=m["hash"], elaborated=m["el"], cuts=m["cuts"], defines=m["defines"], size=m["size"], mode=p["mode"], depth=p["depth"],
                                   detail=str(d.get("asserts_failed") or d.get("covers_unreached") or d.get("tail") or ""), **{k: d[k] for k in ("command", "covers_reached", "covers_unreached", "asserts_failed", "cover_steps", "solver_log", "solver_log_sha256", "last_step") if k in d},
                                   **{k: m[k] for k in ("component", "component_bits", "top") if k in m})
        return dict(name=p["name"], allocation=p["allocation"], limit=p["limit"], kind="formal", expect=p.get("expect", "PASS"), essential=True, needs=p["needs"], execute=execute, info=dict(model=p["model"], mode=p["mode"], depth=p["depth"]))
    out = b.run([job(p) for p in P], checks=[pre_static, pre_build])
    print(json.dumps(b.accounting()[alloc]))
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["plan"]:
        os.makedirs(T.RES, exist_ok=True); P = plan48()
        json.dump(dict(stage=STAGE48, release="docs/311", preregistration="docs/312", policy=X.POLICY, caps=CAPS, allocations=ALLOC48, reserve=RESERVE, checks=P), open(PLAN48, "w"), indent=1)
        print(len(P), {x: sum(p["limit"] for p in P if p["allocation"] == x) for x in CAPS})
    elif len(a) == 2 and a[0] == "build":
        b = build48(a[1]); print(json.dumps({k: v for k, v in b.items()}, indent=1, default=str)[:4000])
    elif len(a) == 2 and a[0] == "run" and a[1] in CAPS:
        run48(a[1])
    else:
        sys.exit(__doc__)
