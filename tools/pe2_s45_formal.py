#!/usr/bin/env python3
"""PE-2 Stage 4.5 evidence campaign (owner's decision docs/295; preregistration docs/296): the new models, their preflight audit and their execution.

    python3 tools/pe2_s45_formal.py plan                  -> results/pe2_s4/plan_formal_s45.json (builds and runs nothing)
    python3 tools/pe2_s45_formal.py build <MODEL>         builds one model and prints its audit (no solver)
    python3 tools/pe2_s45_formal.py run <ALLOC> [PREFIX]  the Stage 4.5 checks of ONE allocation, each ONCE, through tools/pe2_exec.py policy 2

Allocations (docs/295 section 8: 1,005 s, no transfer):  R45-T 90 s  the three diagnostic traces (unreleased reserve)
                                                         R45-L 120 s the LC-W campaign (unreleased reserve)
                                                         MA-4 515 s  M-5 at 64 x 64, index induction (charged to the existing MA-4)
                                                         R45-I 280 s ILK-0, I-1, I-2 (unreleased reserve)
Unlike tools/pe2_s44_formal.py this runner PATCHES NOTHING (errata E-8, E-9 of docs/291): it has its own execution loop and reads the earlier runners' functions only.
No retry: a reformulation is a NEW name in a plan a human committed before it is started."""
import json, os, re, shutil, subprocess, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import pe2_s42_formal as T  # noqa: E402
import pe2_s44_formal as S44  # noqa: E402
V, CP, X, F, S4 = T.V, T.CP, T.X, T.F, T.S4

STAGE45 = "4.5"
CAPS = {"R45-T": 90, "R45-L": 120, "MA-4": 515, "R45-I": 280}
assert sum(CAPS.values()) == 1005
NEW = {"R45-T": dict(total=90, per_job=30), "R45-L": dict(total=120, per_job=40), "R45-I": dict(total=280, per_job=60)}      # released from the unreleased reserve (3,048.2 s -> 2,558.2 s)
ALLOC45 = dict({a: dict(v) for a, v in T.ALLOC.items()}, **NEW)                    # a NEW dictionary: the Stage 4.2 module's ALLOC is not modified
F45 = "formal/pe2_s45/"; PROPS45 = F45 + "s45_props.vh"; TOPLW = F45 + "fc_top_lw.sv"
BUILD45 = os.path.join(ROOT, "build", T.STAGE, "formal45")
PLAN45 = os.path.join(T.RES, "plan_formal_s45.json"); PREREG = "docs/296_pe2_stage4_5_preregistration.md"
SRC45 = T.SRC + ["tools/pe2_s44_formal.py"] + [f"tools/{n}.py" for n in S44.PKG_NAMES] + sorted({s for m in S44.PKGS for s in getattr(m, "SRC", [])}) + ["tools/pe2_s45_formal.py", PROPS45, TOPLW]
LWN = ["a_lw_row", "a_lw_seg", "a_lw_cnt", "a_lw_bk"]
NL = 2 * T.NLIST; M5H = 2 * 17


# ---------------------------------------------------------------- property groups of formal/pe2_s45/s45_props.vh: (asserts, unnamed assumes, covers) per model
def _c(g, size, canary):
    r, c, _ = T.SIZES[size]
    k = 1 if canary else 0
    return {"lw":   (NL + 2 * 8 + k, 0, 2 * 3 + 2),                 # the lifecycle list ASSERTED (S4_LC) with its own lines and covers; two write covers; control
            "ilk0": (3 + k, 0, 1),
            "i1":   (r + 3 * c + 5, 3, 1),                          # the S42_ILK lines asserted, ILK-0 assumed, nothing else (review R-10: no lifecycle list)
            "i2":   (6, 0, 0),                                      # the control is a mutation of i2_ea (same count)
            "m5r":  (6 + k, NL + M5H + 6, 2),
            "m5rnp": (6, NL + M5H, 2),                                   # control: the predecessor assumption dropped
            "m5l":  (8 + k, NL + M5H + 6 + 6, 1),
            "m5x":  (6, NL + M5H + 2, 0)}[g]


GROUPS45 = {
    "lw":   dict(defines=["S4_LC", "S4_ANY", "S45_LW"], top=TOPLW, named=LWN, cut=False),
    "ilk0": dict(defines=["S45_ILK0"], top=None, named=[], cut=True),                       # no lifecycle list, no other lemma
    "i1":   dict(defines=["S42_ILK", "S45_ILK0_A"], top=None, named=[], cut=True),
    "i2":   dict(defines=["S45_I2"], top=TOPLW, named=LWN + ["dut.a_i2r"], cut=False),       # no lifecycle list (a structural fact)
    "m5r":  dict(defines=["S4_ANY", "S42_M5H_A", "S45_M5R"], top=None, named=["dut.a_r45"], cut=True),
    "m5rnp": dict(defines=["S4_ANY", "S42_M5H_A", "S45_M5R", "S45_NOPRED"], top=None, named=["dut.a_r45"], cut=True),
    "m5l":  dict(defines=["S4_ANY", "S42_M5H_A", "S45_M5L"], top=None, named=["dut.a_r45", "dut.a_l45"], cut=True),
    "m5x":  dict(defines=["S4_ANY", "S42_M5H_A", "S45_M5X"], top=None, named=["dut.a_r45", "dut.a_l45"], cut=True),
}
CTRL_TAGS = {"i2": {"i2_ea"}, "m5rnp": {"m5r_vf", "m5r_vm", "m5r_cb", "m5r_chv", "m5r_chb", "m5r_hs"}}                                       # a control is FOUND only if every failed assertion carries one of these tags (default [p_canary45])


def inst45():
    """a copy of E2 with the include lines before `endmodule`: the Stage 4 property file, the Stage 4.2 property file and the Stage 4.5 property file"""
    src = open(os.path.join(ROOT, T.ENGP)).read(); assert src.count("endmodule") == 1; i = src.rindex("endmodule")
    out = src[:i] + "".join(f'`include "{p}"\n' for p in (T.PROPS, T.PROPS42, PROPS45)) + src[i:]
    p = os.path.join(BUILD45, "src", "props45", "mx_stream_p.v"); os.makedirs(os.path.dirname(p), exist_ok=True)
    if not os.path.exists(p) or open(p).read() != out: open(p, "w").write(out)
    return os.path.relpath(p, ROOT)


def build_g45(ident):
    """g45:<group>[_canary]:<size>: E2 on the control abstraction, the group's defines, its top (fc_top_p.sv, or the live-write top), route T-b cut at 64 x 64 where the
    group allows it; audit of the property counts, the named assumptions, the cut points and the configuration read-back"""
    _, g, size = ident.split(":"); canary = g.endswith("_canary"); g = g.replace("_canary", ""); G = GROUPS45[g]
    top = G["top"] or T.TOP; cuts = S4.CUTS[size] if G["cut"] else []
    work = os.path.join(BUILD45, "models", ident.replace(":", "_")); memo = os.path.join(work, "built.json")
    defs = ["PD_RST_FREE"] + G["defines"] + (["S45_CANARY"] if canary else [])
    key = CP.cache_key(CP.sources_closure([top, T.ENGP, T.STUBS, "formal/pe2_pd/cell_ctl.vh", T.PROPS, T.PROPS42, PROPS45]), T.TOOLS + [os.path.abspath(__file__)], CP.H([F.params(size), defs, cuts, top]))
    if os.path.exists(memo) and json.load(open(memo))["key"] == key and CP.sha(os.path.join(work, "model.smt2")) == json.load(open(memo))["sha"]:
        d = json.load(open(memo))
    else:
        if os.path.exists(work): shutil.rmtree(work)
        os.makedirs(work); rb = os.path.join(work, "rb.json"); cl = os.path.join(work, "cut.log"); t0 = time.time()
        post = [f"write_json {rb}", "flatten"] + ([f"select -assert-count 1 w:dut.{c}" for c in cuts] + [f"tee -o {cl} cutpoint " + " ".join(f"w:dut.{c}" for c in cuts)] if cuts else []) + ["opt_clean -purge"]
        el, model = V.elaborate(dict(top="fc_top", sources=[top, inst45(), T.STUBS], params=F.params(size), defines=defs, post_prep=post), work)
        d = dict(key=key, sha=CP.sha(model), el=el, rb=CP.parse_yosys_json(rb), cut_made=re.findall(r"Making wire fc_top\.dut\.(\w+) a cutpoint", open(cl).read()) if cuts else [], build_seconds=round(time.time() - t0, 1)); os.remove(rb); json.dump(d, open(memo, "w"))
        S4.rec_build(ident, d["build_seconds"], d["sha"])
    a, u, c = _c(g, size, canary)
    named = sorted(x for x in d["el"]["assumes"] if "props.vh:" not in x); want_named = sorted(T.ENV + T.SYM + G["named"])
    exp = dict(asserts=a, assumes=len(want_named) + u, covers=c)
    f = [f"{ident}: PROPERTY COUNT {kk}: expected {exp[kk]}, elaborated {len(d['el'][kk])}" for kk in exp if len(d["el"][kk]) != exp[kk]]
    if named != want_named: f.append(f"{ident}: NAMED ASSUMPTIONS {named}, expected {want_named}")
    if sorted(d["cut_made"]) != sorted(cuts): f.append(f"{ident}: cut points made {d['cut_made']}, expected {cuts}")
    if g not in ("i1", "lw") and not any("s45_props.vh:" in x for x in d["el"]["asserts"]): f.append(f"{ident}: no Stage 4.5 assertion elaborated")
    label = h = "-"
    try: h, label = CP.combine(S4.records(d["rb"], size))
    except CP.Refused as e: f.append(f"{ident}: CONFIGURATION REFUSED: {str(e)[-300:]}")
    return dict(model=os.path.join(work, "model.smt2"), sha=d["sha"], el={kk: len(v) for kk, v in d["el"].items()}, label=label, hash=h, cuts=cuts, defines=defs, size=size, findings=f, kind="props", top=top)


def build45(m):
    return build_g45(m) if m.startswith("g45:") else S44.build44(m)          # the trace models are the Stage 4.4 models, built by the Stage 4.4 builders (unpatched)


def tags45():
    return {i + 1: mm.group(1) for i, l in enumerate(open(os.path.join(ROOT, PROPS45))) for mm in [re.search(r"//.*\[(\w+)\]", l)] if mm}


def negative_ok45(model, failed):
    g = model.split(":")[1].replace("_canary", ""); ok = CTRL_TAGS.get(g, {"p_canary45"}); t = tags45()
    def tag(a):
        mm = re.search(r"s45_props\.vh:(\d+)", a)
        return t.get(int(mm.group(1))) if mm else None
    return bool(failed) and all(tag(a) in ok for a in failed)


# ---------------------------------------------------------------- the plan (docs/296)
def plan45():
    P = []
    def j(name, alloc, model, mode, depth, limit, needs=(), **kw):
        P.append(dict(name=name, allocation=alloc, model=model, mode=mode, depth=depth, limit=limit, needs=list(needs), stage=STAGE45, release="docs/295", preregistration="docs/296", **kw))
    lc = lambda s: [f"e2_lc2_base_{s}", f"e2_lc2_ind_{s}"]
    m5h = lambda s: [f"s42_m5h3_base_{s}", f"s42_m5h3_ind_{s}"]
    dr4 = ["s42_dr_base_4x4k4", "s42_dr_ind_4x4k4"]
    # ---- R45-T: exactly three diagnostic traces (docs/295 section 2): the identical model, mode and depth of the failed check, the counterexample written; never evidence
    for orig, model, mode, depth, sha in (("s44_m8t_ind_4x4k4", "g44:m8t:4x4k4", "induction", 2, "50bb842abfad1c15a945ffd4205eb97f7d0562a428b8de8fa0d1fbdfb91d21f7"),
                                          ("s44_m11_out0_4x4k4", "m11c0_out:4x4k4", "bmc", 3, "9c7d40d840ad36ba1cdbe4cbcf34ed2e1048686259b556346f80042c4001d8d0"),
                                          ("s44_m11_out1_4x4k4", "m11c1_out:4x4k4", "bmc", 3, "7660e0d559271b8df051e566f71faa90c867829f09e4e010033553716a4e6a6e")):
        j(orig + "__trace", "R45-T", model, mode, depth, 30, lc("4x4k4") + dr4, trace=True, expect="NEGATIVE", recorded_model_sha256=sha,
          reason=f"docs/295 section 2: DIAGNOSTIC of {orig} (DUT_FAILURE in Stage 4.4, preserved): the identical model (sha checked at preflight), mode and depth with the counterexample written; never evidence")
    # ---- R45-L: LC-W, the lifecycle list with legal live loader writes, 4 x 4 (docs/295 section 3: 30 / 40 / 25 / 25 s)
    s = "4x4k4"
    j("s45_lcw_base_4x4k4", "R45-L", f"g45:lw:{s}", "bmc", 10, 30)
    j("s45_lcw_ind_4x4k4", "R45-L", f"g45:lw:{s}", "induction", 2, 40, ["s45_lcw_base_4x4k4"])
    j("s45_lcw_cover_4x4k4", "R45-L", f"g45:lw:{s}", "cover", 26, 25)
    j("s45_lcw_canary_4x4k4", "R45-L", f"g45:lw_canary:{s}", "bmc", 10, 25, expect="NEGATIVE")
    # ---- MA-4: M-5 index induction (docs/295 section 4); reduced sizes first, every 64 x 64 check needs every reduced-size check and control
    red = []
    for s, (lb, li) in (("4x4k4", (10, 10)), ("16x16k128", (15, 15))):
        j(f"s45_m5x_base_{s}", "MA-4", f"g45:m5x:{s}", "bmc", 4, lb, lc(s) + m5h(s)); j(f"s45_m5x_ind_{s}", "MA-4", f"g45:m5x:{s}", "induction", 2, li, [f"s45_m5x_base_{s}"] + lc(s) + m5h(s))
        red += [f"s45_m5x_base_{s}", f"s45_m5x_ind_{s}"]
    L = {"4x4k4": (15, 10), "16x16k128": (15, 20), "64x64k128": (30, 60)}
    for s in ("4x4k4", "16x16k128", "64x64k128"):
        pre = red + ["s45_m5r_base_4x4k4", "s45_m5r_ind_4x4k4", "s45_m5l_base_4x4k4", "s45_m5l_ind_4x4k4", "s45_m5r_nopred_ind_4x4k4", f"s45_m5r_cover_4x4k4", f"s45_m5r_canary_4x4k4", f"s45_m5l_cover_4x4k4", f"s45_m5l_canary_4x4k4", "s45_m5r_base_16x16k128", "s45_m5r_ind_16x16k128",
                     "s45_m5l_base_16x16k128", "s45_m5l_ind_16x16k128"] if s == "64x64k128" else []
        r = [f"s45_m5r_base_{s}", f"s45_m5r_ind_{s}"]
        j(f"s45_m5r_base_{s}", "MA-4", f"g45:m5r:{s}", "bmc", 4, L[s][0], lc(s) + m5h(s) + pre)
        j(f"s45_m5r_ind_{s}", "MA-4", f"g45:m5r:{s}", "induction", 2, L[s][1], [f"s45_m5r_base_{s}"] + lc(s) + m5h(s) + pre)
        j(f"s45_m5l_base_{s}", "MA-4", f"g45:m5l:{s}", "bmc", 4, L[s][0], r + lc(s) + m5h(s) + pre)
        j(f"s45_m5l_ind_{s}", "MA-4", f"g45:m5l:{s}", "induction", 2, L[s][1], [f"s45_m5l_base_{s}"] + r + lc(s) + m5h(s) + pre)
        if s == "4x4k4":
            j("s45_m5r_cover_4x4k4", "MA-4", "g45:m5r:4x4k4", "cover", 26, 25, lc(s) + m5h(s))
            j("s45_m5r_canary_4x4k4", "MA-4", "g45:m5r_canary:4x4k4", "bmc", 14, 10, lc(s) + m5h(s), expect="NEGATIVE")
            j("s45_m5l_cover_4x4k4", "MA-4", "g45:m5l:4x4k4", "cover", 26, 30, r + lc(s) + m5h(s))
            j("s45_m5r_nopred_ind_4x4k4", "MA-4", "g45:m5rnp:4x4k4", "induction", 2, 10, lc(s) + m5h(s), expect="NEGATIVE",
              reason="review R-10 control: the I-r step with the predecessor assumption dropped must fail (on an I-r line only): the assumption is necessary, not decorative")
            j("s45_m5l_canary_4x4k4", "MA-4", "g45:m5l_canary:4x4k4", "bmc", 14, 10, r + lc(s) + m5h(s), expect="NEGATIVE")
    for s in ("64x64k128",):                                         # review R-10: the correspondence also at 64 x 64 (equalities only); informative, nothing depends on it
        j(f"s45_m5x_base_{s}", "MA-4", f"g45:m5x:{s}", "bmc", 4, 20, lc(s) + m5h(s) + red); j(f"s45_m5x_ind_{s}", "MA-4", f"g45:m5x:{s}", "induction", 2, 30, [f"s45_m5x_base_{s}"] + lc(s) + m5h(s) + red)
    # ---- R45-I: ILK-0 (reachability lemma, nothing assumed), I-1 (S42_ILK with ILK-0 assumed), I-2 (write decode); docs/292 section 2.3 limits, 280 s
    j("s45_ilk0_base_4x4k4", "R45-I", "g45:ilk0:4x4k4", "bmc", 10, 10); j("s45_ilk0_ind_4x4k4", "R45-I", "g45:ilk0:4x4k4", "induction", 2, 10, ["s45_ilk0_base_4x4k4"])
    j("s45_ilk0_cover_4x4k4", "R45-I", "g45:ilk0:4x4k4", "cover", 20, 10); j("s45_ilk0_canary_4x4k4", "R45-I", "g45:ilk0_canary:4x4k4", "bmc", 20, 10, expect="NEGATIVE")
    j("s45_ilk0_base_16x16k128", "R45-I", "g45:ilk0:16x16k128", "bmc", 4, 10, ["s45_ilk0_ind_4x4k4"]); j("s45_ilk0_ind_16x16k128", "R45-I", "g45:ilk0:16x16k128", "induction", 2, 15, ["s45_ilk0_base_16x16k128"])
    j("s45_ilk0_base_64x64k128", "R45-I", "g45:ilk0:64x64k128", "bmc", 4, 20, ["s45_ilk0_ind_16x16k128"]); j("s45_ilk0_ind_64x64k128", "R45-I", "g45:ilk0:64x64k128", "induction", 2, 40, ["s45_ilk0_base_64x64k128"])
    k0 = lambda s: [f"s45_ilk0_base_{s}", f"s45_ilk0_ind_{s}"]
    prev = []
    for s, (lb, li) in (("4x4k4", (5, 10)), ("16x16k128", (10, 15)), ("64x64k128", (20, 40))):
        j(f"s45_i1_base_{s}", "R45-I", f"g45:i1:{s}", "bmc", 4, lb, k0(s) + prev)
        j(f"s45_i1_ind_{s}", "R45-I", f"g45:i1:{s}", "induction", 2, li, [f"s45_i1_base_{s}"] + k0(s) + prev); prev = [f"s45_i1_ind_{s}"]
    j("s45_i2_canary_4x4k4", "R45-I", "g45:i2_canary:4x4k4", "bmc", 4, 10, expect="NEGATIVE")
    j("s45_i2_ind_16x16k128", "R45-I", "g45:i2:16x16k128", "induction", 2, 15, ["s45_i2_canary_4x4k4"])
    j("s45_i2_ind_64x64k128", "R45-I", "g45:i2:64x64k128", "induction", 2, 30, ["s45_i2_ind_16x16k128"])
    names = [p["name"] for p in P]; assert len(set(names)) == len(names)
    old = {p["name"] for p in T.plan42()} | {p["name"] for p in S44.plan44()}; assert not (set(names) & old), set(names) & old
    for a in CAPS:
        Ls = [p["limit"] for p in P if p["allocation"] == a]; assert Ls and max(Ls) <= ALLOC45[a]["per_job"] and sum(Ls) <= CAPS[a], (a, sum(Ls))
    assert not S4.check_plan_depths(P)
    return P


def pre_committed45():
    f = []
    def g(*a):
        r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True)
        if r.returncode: f.append(f"git {' '.join(a[:3])}: exit {r.returncode}: {r.stderr.strip()[:200]}")
        return r.stdout
    try:
        if json.loads(g("show", "HEAD:results/pe2_s4/plan_formal_s45.json"))["checks"] != json.loads(json.dumps(plan45())): f.append("results/pe2_s4/plan_formal_s45.json in HEAD is not the plan of this runner")
    except Exception:
        f.append("results/pe2_s4/plan_formal_s45.json is not committed")
    if not g("log", "--format=%H", "-1", "--", PREREG).strip(): f.append(f"the preregistration {PREREG} is not committed")
    dirty = g("status", "--porcelain", "--", "tools", "formal", "pe2", PREREG, "results/pe2_s4/plan_formal_s45.json").strip()
    if dirty: f.append(f"uncommitted runner, harness, engine or preregistration changes: {dirty[:300]}")
    try: V.snapshot()
    except Exception as e: f.append(f"pinned snapshot: {e}")
    return f + [f"source missing: {x}" for x in SRC45 if not os.path.exists(os.path.join(ROOT, x))]


def run45(alloc, prefix=None):
    P45 = plan45(); mine = [p for p in P45 if p["allocation"] == alloc and (prefix is None or p["name"].startswith(prefix))]
    if not mine: print(alloc, "has no Stage 4.5 checks"); return {}
    b = X.Batch(T.STAGE, T.LEDGER, ALLOC45); started = set(b.started()); res = b.results()
    P = S4.dep_order([p for p in mine if p["name"] not in started]); want = sum(p["limit"] for p in P)
    spent = round(sum(res[p["name"]]["cost"] for p in P45 if p["allocation"] == alloc and p["name"] in res), 1)
    left = round(ALLOC45[alloc]["total"] - b.used(alloc), 1)
    if not P: print(alloc, "nothing left to start"); return {}
    if spent + want > CAPS[alloc] or left < want:
        print(f"{alloc}: STOP before starting: Stage 4.5 recorded {spent} s + pending {want} s vs cap {CAPS[alloc]} s; ledger balance {left} s"); return {}
    print(f"{alloc}: Stage 4.5 recorded {spent} s + pending {want} s <= cap {CAPS[alloc]} s; ledger balance {left} s")
    built, early = {}, []
    def pre_static():
        early.extend(S4.C.pre_tools() + pre_committed45()); return list(early)
    def pre_build():
        if early: return []
        f = []
        for m in dict.fromkeys(p["model"] for p in P):
            try: built[m] = build45(m); f += built[m]["findings"]
            except Exception as e: f.append(f"model {m}: BUILD FAILED: {type(e).__name__}: {e}"[-700:])
        for p in P:                                                   # a diagnostic trace runs the IDENTICAL recorded model
            if p.get("recorded_model_sha256") and p["model"] in built and built[p["model"]]["sha"] != p["recorded_model_sha256"]:
                f.append(f"{p['name']}: model sha {built[p['model']]['sha'][:16]} differs from the recorded {p['recorded_model_sha256'][:16]}")
        for m in [m for m in built if "_canary" in m]:                # a control's model must differ from its plain model (erratum E-5)
            plain = m.replace("_canary", "")
            try:
                if plain not in built: built[plain] = build45(plain); f += built[plain]["findings"]
                if built[plain]["sha"] == built[m]["sha"]: f.append(f"{m}: NEGATIVE CONTROL INEFFECTIVE: its model is identical to {plain}")
            except Exception as e: f.append(f"model {plain} (control comparison): BUILD FAILED: {type(e).__name__}: {e}"[-700:])
        return f
    def job(p):
        def execute(ctx):
            m = built[p["model"]]
            man = V.manifest(T.STAGE, "formal__" + p["name"], [os.path.join(ROOT, x) for x in SRC45], dict({k: v for k, v in p.items() if k != "name"}, model_sha256=m["sha"], cuts=m["cuts"], defines=m["defines"]), f"python3 tools/pe2_s45_formal.py run {alloc}", out=os.path.join(T.RES, "manifests"))
            kept = os.path.join(T.RES, "solver_logs", p["name"] + ".log"); os.makedirs(os.path.dirname(kept), exist_ok=True)
            vcd = os.path.join(T.RES, "traces", p["name"] + ".vcd") if p.get("trace") else None
            if vcd: os.makedirs(os.path.dirname(vcd), exist_ok=True)
            stt, cost, d = S4.smtbmc_kept(m["model"], p["mode"], p["depth"], p["limit"], kept, vcd)
            if vcd: d["trace"] = os.path.relpath(vcd, ROOT) if os.path.exists(vcd) else None
            d["solver_log"] = os.path.relpath(kept, ROOT); d["solver_log_sha256"] = CP.sha(kept)
            if stt in ("PASS", "FAIL"):
                lg = open(kept).read()
                if S4.log_status(lg) != stt: stt = "ERROR"; d["tail"] = f"runner status disagrees with the solver log ({S4.log_status(lg)})"
                elif p["mode"] == "cover":
                    rc, uc, _ = S4.cover_cells(lg); d["covers_reached_cells"] = rc; d["covers_unreached"] = uc; d["covers_reached"] = rc
            if p.get("expect") == "NEGATIVE" and not p.get("trace") and stt == "FAIL" and not negative_ok45(p["model"], d["asserts_failed"]):
                stt = "ERROR"; d["tail"] = f"negative control model: assertions other than the control's own failed: {d['asserts_failed'][:6]}"
            if p["mode"] == "cover" and (stt == "FAIL" or (stt == "PASS" and (d["covers_unreached"] or len(d["covers_reached"]) != m["el"]["covers"]))): stt = "VACUOUS"
            return stt, cost, dict(manifest=man["name"], model_sha256=m["sha"], config_label=m["label"], config_hash=m["hash"], elaborated=m["el"], cuts=m["cuts"], defines=m["defines"], size=m["size"], mode=p["mode"], depth=p["depth"],
                                   detail=str(d.get("asserts_failed") or d.get("covers_unreached") or d.get("tail") or ""), **{k: d[k] for k in ("command", "covers_reached", "covers_unreached", "asserts_failed", "cover_steps", "solver_log", "solver_log_sha256", "last_step", "trace") if k in d},
                                   **{k: m[k] for k in ("p_state_bits", "p_out_bits", "classified_bits", "top") if k in m})
        return dict(name=p["name"], allocation=p["allocation"], limit=p["limit"], kind="formal", expect=p.get("expect", "PASS"), essential=True, needs=p["needs"], execute=execute, info=dict(model=p["model"], mode=p["mode"], depth=p["depth"]))
    out = b.run([job(p) for p in P], checks=[pre_static, pre_build])
    print(json.dumps(b.accounting()[alloc]))
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["plan"]:
        os.makedirs(T.RES, exist_ok=True); P = plan45()
        json.dump(dict(stage=STAGE45, release="docs/295", preregistration="docs/296", policy=X.POLICY, caps=CAPS, new_allocations=NEW, checks=P), open(PLAN45, "w"), indent=1)
        print(len(P), {x: sum(p["limit"] for p in P if p["allocation"] == x) for x in CAPS})
    elif len(a) == 2 and a[0] == "build":
        b = build45(a[1]); print(json.dumps({k: v for k, v in b.items() if k not in ("mods", "asserts")}, indent=1, default=str)[:4000])
    elif len(a) in (2, 3) and a[0] == "run" and a[1] in CAPS:
        run45(a[1], a[2] if len(a) == 3 else None)
    else:
        sys.exit(__doc__)
