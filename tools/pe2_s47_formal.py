#!/usr/bin/env python3
"""PE-2 Stage 4.7 solver work (owner's decision docs/304; preregistration docs/305): the diagnostic trace and the M-5 Q-1 group, their preflight audit and execution.

    python3 tools/pe2_s47_formal.py plan                  -> results/pe2_s4/plan_formal_s47.json (builds and runs nothing)
    python3 tools/pe2_s47_formal.py build <MODEL>         builds one model and prints its audit (no solver)
    python3 tools/pe2_s47_formal.py run <ALLOC>           the Stage 4.7 checks of ONE allocation, each ONCE, through tools/pe2_exec.py policy 2

Allocations (docs/304 section 2: 220 s, no transfer, from the unreleased reserve):
    R47-T   30 s  exactly one diagnostic trace of s46_m8t_ind_4x4k4: the identical audited model (sha checked at preflight), mode and depth, the counterexample written
    R47-Q  190 s  docs/301 Q-1: CR-1 and its control at 4 x 4 and 16 x 16, Q-1 I-l at 4 x 4 (base, step, cover, control) and 16 x 16, then 64 x 64 base and step.
                  The checks form ONE chain (each needs every earlier one): the first failure or timeout stops the allocation (docs/304 section 2)
Like the Stage 4.5 and 4.6 runners this runner PATCHES NOTHING: it has its own execution loop and reads the earlier runners' functions only. No retry."""
import json, os, re, shutil, subprocess, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import pe2_s42_formal as T  # noqa: E402
import pe2_s44_formal as S44  # noqa: E402
import pe2_s45_formal as S45  # noqa: E402
import pe2_s46_formal as S46  # noqa: E402
V, CP, X, F, S4 = T.V, T.CP, T.X, T.F, T.S4

STAGE47 = "4.7"
CAPS = {"R47-T": 30, "R47-Q": 190}
assert sum(CAPS.values()) == 220
ALLOC47 = {"R47-T": dict(total=30, per_job=30), "R47-Q": dict(total=190, per_job=60)}           # NEW allocations: no earlier runner's table is modified
RESERVE = dict(before=1985.2, released=220, after=1765.2)
F47 = "formal/pe2_s47/"; PRE47 = F47 + "s47_pre.vh"; PROPS47 = F47 + "s47_props.vh"
PROPS45 = S45.PROPS45
BUILD47 = os.path.join(ROOT, "build", T.STAGE, "formal47")
PLAN47 = os.path.join(T.RES, "plan_formal_s47.json"); PREREG = "docs/305_pe2_stage4_7_preregistration.md"
SRC47 = S46.SRC46 + ["tools/pe2_s47_formal.py", PRE47, PROPS47]
NL = 2 * T.NLIST; M5H = 2 * 17
TRACE_OF = "s46_m8t_ind_4x4k4"; TRACE_MODEL = "g46:m8t:4x4k4"
TRACE_SHA = "a7661936f01d7b289e8b6f933dbd9f2f8ee135bce24fae68710362affb982e2f"                 # the model of s46_m8t_ind_4x4k4 (ledger line 1242)

# ---------------------------------------------------------------- the Stage 4.7 groups: g47:<group>:<size>
GROUPS47 = {
    # CR-1: the Q-1 selections against the original reads; nothing assumed but the environment and the one-hot ties
    "m5qx":   dict(defines=["S47_M5QX"], named=["dut.a_r45", "dut.a_l45"], counts=(4, 2, 0)),
    "m5qx_c": dict(defines=["S47_M5QX", "S47_CANARY"], named=["dut.a_r45", "dut.a_l45"], counts=(4, 2, 0), ctrl={"cr_l"}, plain="m5qx"),                      # review R-13 finding 7: the cell control touches s47_vl only
    "m5qx_r": dict(defines=["S47_M5QX", "S47_CANARYR"], named=["dut.a_r45", "dut.a_l45"], counts=(4, 2, 0), ctrl={"cr_l", "cr_l1", "cr_f0", "cr_av"}, plain="m5qx"),
    # Q-1 I-l: the lifecycle list (S4_ANY) and the head lemma (S42_M5H_A) assumed as in S45_M5L; I-r at r* assumed; the l* - 1 lines assumed (index induction)
    "m5q":    dict(defines=["S4_ANY", "S42_M5H_A", "S47_M5Q"], named=["dut.a_r45", "dut.a_l47"], counts=(8, NL + M5H + 6 + 6 + 2, 1)),
    "m5q_c":  dict(defines=["S4_ANY", "S42_M5H_A", "S47_M5Q", "S47_CANARY"], named=["dut.a_r45", "dut.a_l47"], counts=(9, NL + M5H + 6 + 6 + 2, 1), ctrl={"p_canary47"}, plain="m5q"),
}


def inst47():
    """a copy of E2 with the include lines before `endmodule`: the Stage 4, 4.2 property files, the Stage 4.7 prelude, the Stage 4.5 and the Stage 4.7 property files"""
    src = open(os.path.join(ROOT, T.ENGP)).read(); assert src.count("endmodule") == 1; i = src.rindex("endmodule")
    out = src[:i] + "".join(f'`include "{p}"\n' for p in (T.PROPS, T.PROPS42, PRE47, PROPS45, PROPS47)) + src[i:]
    p = os.path.join(BUILD47, "src", "props47", "mx_stream_p.v"); os.makedirs(os.path.dirname(p), exist_ok=True)
    if not os.path.exists(p) or open(p).read() != out: open(p, "w").write(out)
    return os.path.relpath(p, ROOT)


def build_g47(ident):
    """g47:<group>:<size>: E2 on the control abstraction (formal/pe2_s4/fc_top_p.sv, tied write ports, NA-K), route T-b cut at 64 x 64 as S45_M5L; audit of the
    property counts, the named assumptions, the cut points, the configuration read-back and the presence of the group's own assertions"""
    _, g, size = ident.split(":"); G = GROUPS47[g]
    top = T.TOP; cuts = S4.CUTS[size]
    work = os.path.join(BUILD47, "models", ident.replace(":", "_")); memo = os.path.join(work, "built.json")
    defs = ["PD_RST_FREE"] + G["defines"]
    key = CP.cache_key(CP.sources_closure([top, T.ENGP, T.STUBS, "formal/pe2_pd/cell_ctl.vh", T.PROPS, T.PROPS42, PRE47, PROPS45, PROPS47]), T.TOOLS + [os.path.abspath(__file__)], CP.H([F.params(size), defs, cuts, top]))
    if os.path.exists(memo) and json.load(open(memo))["key"] == key and CP.sha(os.path.join(work, "model.smt2")) == json.load(open(memo))["sha"]:
        d = json.load(open(memo))
    else:
        if os.path.exists(work): shutil.rmtree(work)
        os.makedirs(work); rb = os.path.join(work, "rb.json"); cl = os.path.join(work, "cut.log"); t0 = time.time()
        post = [f"write_json {rb}", "flatten"] + ([f"select -assert-count 1 w:dut.{c}" for c in cuts] + [f"tee -o {cl} cutpoint " + " ".join(f"w:dut.{c}" for c in cuts)] if cuts else []) + ["opt_clean -purge"]
        el, model = V.elaborate(dict(top="fc_top", sources=[top, inst47(), T.STUBS], params=F.params(size), defines=defs, post_prep=post), work)
        d = dict(key=key, sha=CP.sha(model), el=el, rb=CP.parse_yosys_json(rb), cut_made=re.findall(r"Making wire fc_top\.dut\.(\w+) a cutpoint", open(cl).read()) if cuts else [], build_seconds=round(time.time() - t0, 1)); os.remove(rb); json.dump(d, open(memo, "w"))
        S4.rec_build(ident, d["build_seconds"], d["sha"])
    a, u, c = G["counts"]
    named = sorted(x for x in d["el"]["assumes"] if "props.vh:" not in x); want_named = sorted(T.ENV + T.SYM + G["named"])
    exp = dict(asserts=a, assumes=len(want_named) + u, covers=c)
    f = [f"{ident}: PROPERTY COUNT {kk}: expected {exp[kk]}, elaborated {len(d['el'][kk])}" for kk in exp if len(d["el"][kk]) != exp[kk]]
    if named != want_named: f.append(f"{ident}: NAMED ASSUMPTIONS {named}, expected {want_named}")
    if sorted(d["cut_made"]) != sorted(cuts): f.append(f"{ident}: cut points made {d['cut_made']}, expected {cuts}")
    if not all("s47_props.vh:" in x for x in d["el"]["asserts"]): f.append(f"{ident}: an assertion outside s47_props.vh is elaborated: {[x for x in d['el']['asserts'] if 's47_props.vh:' not in x][:4]}")
    if g.startswith("m5q") and not g.startswith("m5qx"):            # Q-1 must not contain the original cell-position block (S45_Q_ON) nor any Stage 4.5 assertion
        if any("s45_props.vh:" in x for x in d["el"]["asserts"] + d["el"]["covers"]): f.append(f"{ident}: a Stage 4.5 assertion or cover is elaborated")
        s45a = [x for x in d["el"]["assumes"] if "s45_props.vh:" in x]
        if len(s45a) != 6: f.append(f"{ident}: {len(s45a)} Stage 4.5 assumptions elaborated, expected the 6 I-r lines")
    label = h = "-"
    try: h, label = CP.combine(S4.records(d["rb"], size))
    except CP.Refused as e: f.append(f"{ident}: CONFIGURATION REFUSED: {str(e)[-300:]}")
    return dict(model=os.path.join(work, "model.smt2"), sha=d["sha"], el={kk: len(v) for kk, v in d["el"].items()}, label=label, hash=h, cuts=cuts, defines=defs, size=size, findings=f, kind="props", top=top,
                asserts=d["el"]["asserts"], assumes=d["el"]["assumes"])


def build47(m):
    return build_g47(m) if m.startswith("g47:") else S46.build46(m)          # the trace model is the Stage 4.6 model, built by the Stage 4.6 builder (unpatched)


def ctrl_plain(m):
    if not m.startswith("g47:"): return None
    _, g, s = m.split(":"); p = GROUPS47[g].get("plain")
    return f"g47:{p}:{s}" if p else None


def tags47():
    return {i + 1: mm.group(1) for i, l in enumerate(open(os.path.join(ROOT, PROPS47))) for mm in [re.search(r"//.*\[(\w+)\]", l)] if mm}


def negative_ok47(model, failed):
    """a control is FOUND only if it failed and every failed assertion is one of the control's own lines"""
    ok = GROUPS47[model.split(":")[1]]["ctrl"]; t = tags47()
    def tag(a):
        mm = re.search(r"s47_props\.vh:(\d+)", a)
        return t.get(int(mm.group(1))) if mm else None
    return bool(failed) and all(tag(a) in ok for a in failed)


# ---------------------------------------------------------------- the plan (docs/305)
def plan47():
    P = []
    def j(name, alloc, model, mode, depth, limit, needs=(), **kw):
        P.append(dict(name=name, allocation=alloc, model=model, mode=mode, depth=depth, limit=limit, needs=list(needs), stage=STAGE47, release="docs/304", preregistration="docs/305", **kw))
    lc = lambda s: [f"e2_lc2_base_{s}", f"e2_lc2_ind_{s}"]
    m5h = lambda s: [f"s42_m5h3_base_{s}", f"s42_m5h3_ind_{s}"]
    m5r = lambda s: [f"s45_m5r_base_{s}", f"s45_m5r_ind_{s}"]
    # ---- R47-T: exactly one diagnostic (docs/304 S46-2): the identical model, mode and depth of s46_m8t_ind_4x4k4, with the counterexample written; never evidence
    j(TRACE_OF + "__trace", "R47-T", TRACE_MODEL, "induction", 2, 30, ["s46_m8t_base_4x4k4", "e2_lc2_base_4x4k4", "e2_lc2_ind_4x4k4", "s42_dr_base_4x4k4", "s42_dr_ind_4x4k4", "s45_ilk0_base_4x4k4", "s45_ilk0_ind_4x4k4"],
      trace=True, expect="NEGATIVE", recorded_model_sha256=TRACE_SHA,
      reason="docs/304 S46-2: DIAGNOSTIC of s46_m8t_ind_4x4k4 (DUT_FAILURE on m8t_fs_d in Stage 4.6, preserved): the identical model (sha checked at preflight), mode and depth with the counterexample written; never evidence")
    # ---- R47-Q: docs/301 Q-1 (docs/304 section 2). ONE chain: every check needs every earlier check of the allocation (the first failure or timeout stops it)
    chain = []
    def q(name, model, mode, depth, limit, pre, **kw):
        j(name, "R47-Q", model, mode, depth, limit, list(dict.fromkeys(pre + chain)), **kw); chain.append(name)
    q("s47_m5qx_base_4x4k4", "g47:m5qx:4x4k4", "bmc", 2, 3, [])
    q("s47_m5qx_ind_4x4k4", "g47:m5qx:4x4k4", "induction", 2, 3, [])
    q("s47_m5qx_canary_4x4k4", "g47:m5qx_c:4x4k4", "induction", 2, 4, [], expect="NEGATIVE", reason="CR-1 cell control: the cell bit selected at l* - 1; CR-1 must fail on cr_l only. Induction (a free state): review R-13 finding 1 (a bmc of depth 2 sees only reset states, where v_h is zero)")
    q("s47_m5qx_canaryr_4x4k4", "g47:m5qx_r:4x4k4", "induction", 2, 3, [], expect="NEGATIVE", reason="CR-1 row control (review R-13 finding 7): ro tied to the row after r*; CR-1 must fail, on CR-1 lines only")
    q("s47_m5qx_base_16x16k128", "g47:m5qx:16x16k128", "bmc", 2, 5, [])
    q("s47_m5qx_ind_16x16k128", "g47:m5qx:16x16k128", "induction", 2, 7, [])
    s = "4x4k4"
    q(f"s47_m5q_base_{s}", f"g47:m5q:{s}", "bmc", 4, 5, m5r(s) + lc(s) + m5h(s))
    q(f"s47_m5q_ind_{s}", f"g47:m5q:{s}", "induction", 2, 5, m5r(s) + lc(s) + m5h(s))
    q(f"s47_m5q_cover_{s}", f"g47:m5q:{s}", "cover", 26, 30, m5r(s) + lc(s) + m5h(s))
    q(f"s47_m5q_canary_{s}", f"g47:m5q_c:{s}", "bmc", 14, 10, m5r(s) + lc(s) + m5h(s), expect="NEGATIVE", reason="Q-1 control: the off-by-one index line [p_canary47] (as [p_canary45] of S45_M5L)")
    s = "16x16k128"
    q(f"s47_m5q_base_{s}", f"g47:m5q:{s}", "bmc", 4, 10, m5r(s) + lc(s) + m5h(s))
    q(f"s47_m5q_ind_{s}", f"g47:m5q:{s}", "induction", 2, 15, m5r(s) + lc(s) + m5h(s))
    s = "64x64k128"
    q(f"s47_m5q_base_{s}", f"g47:m5q:{s}", "bmc", 4, 30, m5r(s) + lc(s) + m5h(s))
    q(f"s47_m5q_ind_{s}", f"g47:m5q:{s}", "induction", 2, 60, m5r(s) + lc(s) + m5h(s))
    names = [p["name"] for p in P]; assert len(set(names)) == len(names)
    old = {p["name"] for p in T.plan42()} | {p["name"] for p in S44.plan44()} | {p["name"] for p in S45.plan45()} | {p["name"] for p in S46.plan46()}; assert not (set(names) & old), set(names) & old
    for a in CAPS:
        Ls = [p["limit"] for p in P if p["allocation"] == a]; assert Ls and max(Ls) <= ALLOC47[a]["per_job"] and sum(Ls) == CAPS[a], (a, sum(Ls))
    assert not S4.check_plan_depths(P)
    return P


def pre_committed47():
    f = []
    def g(*a):
        r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True)
        if r.returncode: f.append(f"git {' '.join(a[:3])}: exit {r.returncode}: {r.stderr.strip()[:200]}")
        return r.stdout
    try:
        if json.loads(g("show", "HEAD:results/pe2_s4/plan_formal_s47.json"))["checks"] != json.loads(json.dumps(plan47())): f.append("results/pe2_s4/plan_formal_s47.json in HEAD is not the plan of this runner")
    except Exception:
        f.append("results/pe2_s4/plan_formal_s47.json is not committed")
    if not g("log", "--format=%H", "-1", "--", PREREG).strip(): f.append(f"the preregistration {PREREG} is not committed")
    dirty = g("status", "--porcelain", "--", "tools", "formal", "pe2", PREREG, "results/pe2_s4/plan_formal_s47.json").strip()
    if dirty: f.append(f"uncommitted runner, harness, engine or preregistration changes: {dirty[:300]}")
    try: V.snapshot()
    except Exception as e: f.append(f"pinned snapshot: {e}")
    return f + [f"source missing: {x}" for x in SRC47 if not os.path.exists(os.path.join(ROOT, x))]


def run47(alloc):
    P47 = plan47(); mine = [p for p in P47 if p["allocation"] == alloc]
    b = X.Batch(T.STAGE, T.LEDGER, ALLOC47); started = set(b.started()); res = b.results()
    P = S4.dep_order([p for p in mine if p["name"] not in started]); want = sum(p["limit"] for p in P)
    spent = round(sum(res[p["name"]]["cost"] for p in P47 if p["allocation"] == alloc and p["name"] in res), 1)
    left = round(ALLOC47[alloc]["total"] - b.used(alloc), 1)
    if not P: print(alloc, "nothing left to start"); return {}
    if spent + want > CAPS[alloc] or left < want:
        print(f"{alloc}: STOP before starting: Stage 4.7 recorded {spent} s + pending {want} s vs cap {CAPS[alloc]} s; ledger balance {left} s"); return {}
    print(f"{alloc}: Stage 4.7 recorded {spent} s + pending {want} s <= cap {CAPS[alloc]} s; ledger balance {left} s")
    built, early = {}, []
    def pre_static():
        early.extend(S4.C.pre_tools() + pre_committed47()); return list(early)
    def pre_build():
        if early: return []
        f = []
        for m in dict.fromkeys(p["model"] for p in P):
            try: built[m] = build47(m); f += built[m]["findings"]
            except Exception as e: f.append(f"model {m}: BUILD FAILED: {type(e).__name__}: {e}"[-700:])
        for p in P:                                                   # the diagnostic runs the IDENTICAL recorded model
            if p.get("recorded_model_sha256") and p["model"] in built and built[p["model"]]["sha"] != p["recorded_model_sha256"]:
                f.append(f"{p['name']}: model sha {built[p['model']]['sha'][:16]} differs from the recorded {p['recorded_model_sha256'][:16]}")
        for m in [m for m in built if ctrl_plain(m)]:                  # a control's model must differ from its plain model (erratum E-5)
            plain = ctrl_plain(m)
            try:
                if plain not in built: built[plain] = build47(plain); f += built[plain]["findings"]
                if built[plain]["sha"] == built[m]["sha"]: f.append(f"{m}: NEGATIVE CONTROL INEFFECTIVE: its model is identical to {plain}")
            except Exception as e: f.append(f"model {plain} (control comparison): BUILD FAILED: {type(e).__name__}: {e}"[-700:])
        return f
    def job(p):
        def execute(ctx):
            m = built[p["model"]]
            man = V.manifest(T.STAGE, "formal__" + p["name"], [os.path.join(ROOT, x) for x in SRC47], dict({k: v for k, v in p.items() if k != "name"}, model_sha256=m["sha"], cuts=m["cuts"], defines=m["defines"]), f"python3 tools/pe2_s47_formal.py run {alloc}", out=os.path.join(T.RES, "manifests"))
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
            if p.get("expect") == "NEGATIVE" and not p.get("trace") and stt == "FAIL" and not negative_ok47(p["model"], d["asserts_failed"]):
                stt = "ERROR"; d["tail"] = f"negative control model: assertions other than the control's own failed: {d['asserts_failed'][:6]}"
            if p["mode"] == "cover" and (stt == "FAIL" or (stt == "PASS" and (d["covers_unreached"] or len(d["covers_reached"]) != m["el"]["covers"]))): stt = "VACUOUS"
            return stt, cost, dict(manifest=man["name"], model_sha256=m["sha"], config_label=m["label"], config_hash=m["hash"], elaborated=m["el"], cuts=m["cuts"], defines=m["defines"], size=m["size"], mode=p["mode"], depth=p["depth"],
                                   detail=str(d.get("asserts_failed") or d.get("covers_unreached") or d.get("tail") or ""), **{k: d[k] for k in ("command", "covers_reached", "covers_unreached", "asserts_failed", "cover_steps", "solver_log", "solver_log_sha256", "last_step", "trace") if k in d},
                                   top=m.get("top"))
        return dict(name=p["name"], allocation=p["allocation"], limit=p["limit"], kind="formal", expect=p.get("expect", "PASS"), essential=True, needs=p["needs"], execute=execute, info=dict(model=p["model"], mode=p["mode"], depth=p["depth"]))
    out = b.run([job(p) for p in P], checks=[pre_static, pre_build])
    print(json.dumps(b.accounting()[alloc]))
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["plan"]:
        os.makedirs(T.RES, exist_ok=True); P = plan47()
        json.dump(dict(stage=STAGE47, release="docs/304", preregistration="docs/305", policy=X.POLICY, caps=CAPS, allocations=ALLOC47, reserve=RESERVE, checks=P), open(PLAN47, "w"), indent=1)
        print(len(P), {x: sum(p["limit"] for p in P if p["allocation"] == x) for x in CAPS})
    elif len(a) == 2 and a[0] == "build":
        b = build47(a[1]); print(json.dumps({k: v for k, v in b.items() if k not in ("asserts", "assumes")}, indent=1, default=str)[:4000])
    elif len(a) == 2 and a[0] == "run" and a[1] in CAPS:
        run47(a[1])
    else:
        sys.exit(__doc__)
