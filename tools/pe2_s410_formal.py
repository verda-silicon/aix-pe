#!/usr/bin/env python3
"""PE-2 Stage 4.10 P1a-R (owner's decision docs/322 S49-2; preregistration docs/323): the KL-2 control under a NEW name with the corrected acceptance, and the nine
KL-0, KL-1 and KL-2 checks of docs/318 UNCHANGED (model, mode, depth, limit, dependencies) under new names.

    python3 tools/pe2_s410_formal.py plan        -> results/pe2_s4/plan_formal_s410.json (builds and runs nothing)
    python3 tools/pe2_s410_formal.py run P1A     the ten checks, each ONCE, through tools/pe2_exec.py policy 2

Allocation (docs/322 S49-2; no transfer, no expansion): P1A's remaining 574.1 solver-seconds (ledger total 575, 0.9 used by s49_kl2c_4x4k4) and its 9 remaining
formal-model elaborations. The models are built by tools/pe2_s49_formal.py's builders, UNMODIFIED and imported read-only, so every elaboration is counted in the same
ledger results/pe2_s4/p1_elaborations.jsonl against the same cap (10 models; 1 used). The control's model is NOT rebuilt: it is the stored Stage 4.9 model, used only
if its file is byte-identical to the recorded one (sha b30d55b7...; elaboration-ledger record 4 and ledger line 1,476); otherwise the check is refused (INFRA).
The historical s49_kl2c_4x4k4 INFRA_FAILURE and its ledger lines are not touched. Like the Stage 4.5 to 4.9 runners this runner PATCHES NOTHING. No retry."""
import json, os, subprocess, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import pe2_s42_formal as T  # noqa: E402
import pe2_s44_formal as S44  # noqa: E402
import pe2_s45_formal as S45  # noqa: E402
import pe2_s46_formal as S46  # noqa: E402
import pe2_s47_formal as S47  # noqa: E402
import pe2_s48_formal as S48  # noqa: E402
import pe2_s49_formal as S49  # noqa: E402
V, CP, X, F, S4, FR = T.V, T.CP, T.X, T.F, T.S4, T.FR

STAGE410 = "4.10"
CAPS = {"P1A": 575}                                                                 # the P1A ceiling of docs/317; the ledger balance (574.1) is checked at the start
USED_AT_PREREG = {"P1A": 0.9}                                                       # s49_kl2c_4x4k4 (ledger line 1,476)
ALLOC410 = {"P1A": dict(total=575, per_job=180)}
MODEL_ELAB_LEFT = 9                                                                 # docs/322 S49-2: 10 - 1 (kl2c:4x4k4)
CTRL = "s410_kl2c_4x4k4"; CTRL_MODEL = "kl2c:4x4k4"; OLD_CTRL = "s49_kl2c_4x4k4"
CTRL_SHA = "b30d55b746bcfae68a2f51fff98b233c0cb395981b4a196a72bcc4cc6944d849"       # the recorded control model (elaboration ledger, ledger line 1,476)
CTRL_ALLOWED = {"u_obs.u_out", "u_obs.u_state"}                                     # docs/322 S49-2: the control fails on u_out or u_state, and on no other assertion
PLAN410 = os.path.join(T.RES, "plan_formal_s410.json"); PREREG = "docs/323_pe2_stage4_10_preregistration.md"
SRC410 = S49.SRC49 + ["tools/pe2_s410_formal.py"]


# ---------------------------------------------------------------- the control: the stored model only, and the attribution of its failure
def control_model():
    """the stored Stage 4.9 control model, refused unless byte-identical to the recorded one; never an elaboration"""
    work = os.path.join(S49.BUILD49, "models", CTRL_MODEL.replace(":", "_"))
    d = S49._memo(work, CTRL_MODEL)
    if not d: raise V.InfraError(f"{CTRL_MODEL}: the stored model is missing or its memo key no longer matches; it is not rebuilt (docs/322 S49-2)")
    if d["sha"] != CTRL_SHA or CP.sha(d["model"]) != CTRL_SHA: raise V.InfraError(f"{CTRL_MODEL}: stored model sha {CP.sha(d['model'])[:16]} differs from the recorded {CTRL_SHA[:16]}")
    ends = [e for e in S49.elaborations() if e["event"] == "end" and e["kind"] == "model" and e["ident"] == CTRL_MODEL]
    if len(ends) != 1 or ends[0].get("sha") != CTRL_SHA: raise V.InfraError(f"{CTRL_MODEL}: the elaboration ledger does not hold exactly one record of the recorded model")
    old = [e for e in open(T.LEDGER) if f'"name": "{OLD_CTRL}"' in e and '"event": "result"' in e]
    if len(old) != 1 or json.loads(old[0])["data"]["model_sha256"] != CTRL_SHA: raise V.InfraError(f"{OLD_CTRL}: the ledger result does not name the recorded model")
    return d


def vcd_steps(path):
    """a minimal VCD reader: -> list over solver steps of {full dotted name: value string (MSB first)}. yosys-smtbmc writes step s at time 10 s (and the clock's
    falling edge at 10 s + 5) and the integer smt_step; the values of a step are the values after the last time stamp whose smt_step is s"""
    ids, scope, cur, by = {}, [], {}, {}
    with open(path) as f:
        toks = f.read().split()
    i = 0; n = len(toks); started = False
    def snap():
        sv = [v for k, v in cur.items() if k.endswith("smt_step")]
        if sv and all(c in "01" for c in sv[0]): by[int(sv[0], 2)] = dict(cur)
    while i < n:
        t = toks[i]
        if t == "$scope": scope.append(toks[i + 2]); i += 4; continue
        if t == "$upscope": scope.pop(); i += 2; continue
        if t == "$var":
            ident, name = toks[i + 3], toks[i + 4]; ids.setdefault(ident, []).append(".".join(scope + [name])); i = toks.index("$end", i) + 1; continue
        if t.startswith("#"):
            if started: snap()
            started = True; i += 1; continue
        if t[0] in "bB": val, ident = t[1:], toks[i + 1]; i += 2
        elif t[0] in "01xXzZ" and len(t) > 1: val, ident = t[0], t[1:]; i += 1
        else: i += 1; continue
        for nm in ids.get(ident, []): cur[nm] = val
    if started: snap()
    if sorted(by) != list(range(len(by))): return []                   # review R-18 finding 1: the steps must be contiguous from 0
    return [by[k] for k in sorted(by)]


def _bit(v, p):
    if v is None: return None
    v = v.lower(); return None if p >= len(v) or v[-1 - p] not in "01" else int(v[-1 - p])


def attribution(vcd):
    """docs/322 S49-2: the control's failure is caused by the injected illegal acceptance: in some step s of the counterexample, for some partition p, a start of
    an ILLEGAL shape (start[p] = 1, lg[p] = 0) is presented to a ready partition of u0 and ACCEPTED by u0 (u0.acc[p] = 1), while u1, which sees start & lg, does not
    accept on p (u1.acc[p] = 0), in a step BEFORE the last one of the trace (the last step is the one in which the solver reports the failure; under erratum E-7 its
    assertions read the step before, so its inputs are unconstrained; review R-18 finding 1). Every other input is shared by construction (kl_top.sv); the only other
    per-copy free values are the stubs' $anyseq win2f32 outputs, which drive only out_data / out1_data, not compared (review R-18 finding 2). -> (ok, detail)"""
    if not vcd or not os.path.exists(vcd): return False, "no counterexample trace"
    st = vcd_steps(vcd)
    if not st: return False, "empty trace"
    def get(s, nm):
        for k, v in s.items():
            if k == "kl_top." + nm or k.endswith("." + nm) and k.count(".") == nm.count(".") + 1: return v
        return None
    need = ("start", "lg", "ready_a", "u0.acc", "u1.acc")
    miss = [nm for nm in need if get(st[0], nm) is None]
    if miss: return False, f"trace lacks {miss}"
    hits = []
    for s_i, s in enumerate(st[:-1]):                                   # review R-18 finding 1: never the last step (its inputs are unconstrained by the failure, erratum E-7)
        for p in (0, 1):
            b = {nm: _bit(get(s, nm), p) for nm in need}
            if b == {"start": 1, "lg": 0, "ready_a": 1, "u0.acc": 1, "u1.acc": 0}: hits.append((s_i, p))
    return (bool(hits), f"illegal acceptance in u0 only at (step, partition) {hits}" if hits else f"no step before the last of the {len(st)}-step trace has an illegal start accepted by u0 and not by u1")


def control_ok(failed):
    return bool(failed) and set(failed) <= CTRL_ALLOWED


# ---------------------------------------------------------------- the plan (docs/323)
def plan410():
    P = []
    def j(name, alloc, model, mode, depth, limit, needs=(), **kw):
        P.append(dict(name=name, allocation=alloc, model=model, mode=mode, depth=depth, limit=limit, needs=list(needs), stage=STAGE410, release="docs/322", preregistration="docs/323", **kw))
    old = {p["name"]: p for p in S49.plan49() if p["allocation"] == "P1A"}
    ren = lambda n: n.replace("s49_", "s410_", 1)
    for n, p in old.items():
        kw = dict(same_as=n)
        if n == OLD_CTRL:
            kw.update(expect="NEGATIVE", trace=True, recorded_model_sha256=CTRL_SHA,
                      reason="P1a-R control (docs/322 S49-2): the stored s49_kl2c_4x4k4 model (byte-identical, not rebuilt); E2 in both copies, u1 sees start & lg. ACCEPTED only if it "
                             "fails, on u_out or u_state and no other assertion, and its trace shows u0 accepting an illegal start that u1 does not")
        j(ren(n), p["allocation"], p["model"], p["mode"], p["depth"], p["limit"], [ren(d) for d in p["needs"]], **kw)
    names = [p["name"] for p in P]; assert len(set(names)) == len(names) == 10
    prev = {p["name"] for f in (T.plan42, S44.plan44, S45.plan45, S46.plan46, S47.plan47, S48.plan48, S49.plan49) for p in f()}
    assert not (set(names) & prev), set(names) & prev
    for a in CAPS:
        Ls = [p["limit"] for p in P if p["allocation"] == a]; assert Ls and max(Ls) <= ALLOC410[a]["per_job"] and sum(Ls) <= CAPS[a] - USED_AT_PREREG[a], (a, sum(Ls))
    assert len({p["model"] for p in P} - {CTRL_MODEL}) == MODEL_ELAB_LEFT
    assert not S4.check_plan_depths(P)
    return P


def pre_committed410():
    f = []
    def g(*a):
        r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True)
        if r.returncode: f.append(f"git {' '.join(a[:3])}: exit {r.returncode}: {r.stderr.strip()[:200]}")
        return r.stdout
    try:
        if json.loads(g("show", "HEAD:results/pe2_s4/plan_formal_s410.json"))["checks"] != json.loads(json.dumps(plan410())): f.append("results/pe2_s4/plan_formal_s410.json in HEAD is not the plan of this runner")
    except Exception:
        f.append("results/pe2_s4/plan_formal_s410.json is not committed")
    if not g("log", "--format=%H", "-1", "--", PREREG).strip(): f.append(f"the preregistration {PREREG} is not committed")
    dirty = g("status", "--porcelain", "--", "tools", "formal", "pe2", PREREG, "results/pe2_s4/plan_formal_s410.json").strip()
    if dirty: f.append(f"uncommitted runner, harness, engine or preregistration changes: {dirty[:300]}")
    used = [e for e in S49.elaborations() if e["event"] == "begin" and e["kind"] == "model"]
    if len(used) != S49.ELAB_CAPS["model"] - MODEL_ELAB_LEFT: f.append(f"elaboration ledger: {len(used)} model elaborations recorded, {S49.ELAB_CAPS['model'] - MODEL_ELAB_LEFT} expected at the start of P1a-R")
    try: V.snapshot()
    except Exception as e: f.append(f"pinned snapshot: {e}")
    return f + [f"source missing: {x}" for x in SRC410 if not os.path.exists(os.path.join(ROOT, x))]


def run410(alloc):
    P410 = plan410(); mine = [p for p in P410 if p["allocation"] == alloc]
    b = X.Batch(T.STAGE, T.LEDGER, ALLOC410); started = set(b.started())
    P = S4.dep_order([p for p in mine if p["name"] not in started]); want = sum(p["limit"] for p in P)
    left = round(ALLOC410[alloc]["total"] - b.used(alloc), 1)
    if not P: print(alloc, "nothing left to start"); return {}
    if left < want or round(b.used(alloc), 1) != USED_AT_PREREG[alloc]:
        print(f"{alloc}: STOP before starting: pending {want} s vs ledger balance {left} s (used {b.used(alloc)} s, {USED_AT_PREREG[alloc]} s expected)"); return {}
    print(f"{alloc}: pending {want} s <= ledger balance {left} s")
    built = {}
    def pre_static():
        return S4.C.pre_tools() + pre_committed410()
    def pre_build():                                                   # no model is built here; each check builds (or, the control, loads) its own model
        return []
    def job(p):
        def execute(ctx):
            try:
                if p["name"] == CTRL: m = control_model()
                else: m = built[p["model"]] = built.get(p["model"]) or S49.build49(p["model"])
            except Exception as e:
                return "ERROR", 0.0, dict(detail=f"model {p['model']}: {'LOAD' if p['name'] == CTRL else 'BUILD'} FAILED: {type(e).__name__}: {e}"[-700:])
            if m["findings"]: return "ERROR", 0.0, dict(detail=f"model {p['model']}: BUILD FINDINGS: {m['findings'][:4]}"[-700:])
            man = V.manifest(T.STAGE, "formal__" + p["name"], [os.path.join(ROOT, x) for x in SRC410], dict({k: v for k, v in p.items() if k != "name"}, model_sha256=m["sha"], cuts=m["cuts"], defines=m["defines"]), f"python3 tools/pe2_s410_formal.py run {alloc}", out=os.path.join(T.RES, "manifests"))
            kept = os.path.join(T.RES, "solver_logs", p["name"] + ".log"); os.makedirs(os.path.dirname(kept), exist_ok=True)
            vcd = os.path.join(T.RES, "traces", p["name"] + ".vcd") if p.get("trace") else None
            if vcd:
                os.makedirs(os.path.dirname(vcd), exist_ok=True)
                if os.path.exists(vcd): os.remove(vcd)
            stt, cost, d = S4.smtbmc_kept(m["model"], p["mode"], p["depth"], p["limit"], kept, vcd)
            if vcd: d["trace"] = os.path.relpath(vcd, ROOT) if os.path.exists(vcd) else None
            d["solver_log"] = os.path.relpath(kept, ROOT); d["solver_log_sha256"] = CP.sha(kept)
            if stt in ("PASS", "FAIL"):
                lg = open(kept).read()
                if S4.log_status(lg) != stt: stt = "ERROR"; d["tail"] = f"runner status disagrees with the solver log ({S4.log_status(lg)})"
            if p["name"] == CTRL and stt == "FAIL":
                if not control_ok(d["asserts_failed"]): stt = "ERROR"; d["tail"] = f"control: assertions outside {sorted(CTRL_ALLOWED)} failed: {d['asserts_failed'][:6]}"
                else:
                    ok, why = attribution(vcd); d["attribution"] = why
                    if not ok: stt = "ERROR"; d["tail"] = f"control: failure not attributed to the injected illegal acceptance: {why}"
            return stt, cost, dict(manifest=man["name"], model_sha256=m["sha"], config_label=m["label"], config_hash=m["hash"], elaborated=m["el"], cuts=m["cuts"], defines=m["defines"], size=m["size"], mode=p["mode"], depth=p["depth"],
                                   detail=str(d.get("tail") or d.get("asserts_failed") or ""), **{k: d[k] for k in ("command", "asserts_failed", "solver_log", "solver_log_sha256", "last_step", "trace", "attribution") if k in d},
                                   **{k: m[k] for k in ("paired_bits", "compared_outputs", "top") if k in m})
        return dict(name=p["name"], allocation=p["allocation"], limit=p["limit"], kind="formal", expect=p.get("expect", "PASS"), essential=True, needs=p["needs"], execute=execute, info=dict(model=p["model"], mode=p["mode"], depth=p["depth"]))
    out = b.run([job(p) for p in P], checks=[pre_static, pre_build])
    print(json.dumps(b.accounting()[alloc]))
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["plan"]:
        os.makedirs(T.RES, exist_ok=True); P = plan410()
        json.dump(dict(stage=STAGE410, release="docs/322", preregistration="docs/323", policy=X.POLICY, caps=CAPS, used_at_preregistration=USED_AT_PREREG, allocations=ALLOC410,
                       model_elaborations_left=MODEL_ELAB_LEFT, control_model_sha256=CTRL_SHA, checks=P), open(PLAN410, "w"), indent=1)
        print(len(P), {x: sum(p["limit"] for p in P if p["allocation"] == x) for x in CAPS})
    elif len(a) == 2 and a[0] == "run" and a[1] in CAPS:
        run410(a[1])
    else:
        sys.exit(__doc__)
