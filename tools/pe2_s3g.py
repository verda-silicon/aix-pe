#!/usr/bin/env python3
"""PE-2 Stage 3 RESIDUAL formal completion (owner's decision docs/243 sections 4 to 7; preregistration docs/245). Exactly seven formal checks; no simulation, no synthesis.

    python3 tools/pe2_s3g.py plan      -> results/pe2_s3g/plan.json (builds and runs nothing)
    python3 tools/pe2_s3g.py run       the seven checks, each ONCE: ONE BATCH PER ALLOCATION, in the order W48, FL, SS, through tools/pe2_exec.py policy 2 (dependency-aware
                                       stopping). Separate batches: a batch-wide stop in one obligation (infrastructure, failed control, unreached cover) cannot reach another

Allocations (solver-seconds; separate, non-transferable): SS 1,200 (300 per check; four checks), FL 600 (300; one reformulated step and one matching base case), W48 120 (one
check). There is no retry entry. Preflight: tools; plan, preregistration, harness and tools committed unchanged; recorded prerequisites; EVERY model built or found, audited,
and compared with what the preregistration recorded for it, before the first solver process."""
import json, os, shutil, subprocess, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import vinfra as V, cprov as CP, pe2_exec as X, pe2_s3_formal as F, pe2_s3c as C, pe2_s3f as Fn  # noqa: E402

STAGE = "pe2_s3g"; RES = os.path.join(ROOT, "results", STAGE)
ALLOC = {"SS": dict(total=1200, per_job=300), "FL": dict(total=600, per_job=300), "W48": dict(total=120, per_job=120)}
# the reformulated failed-launch model: the SAME property text and defines as the model of fl_base / fl_ind (formal/pe2_s3f/engr_props_f.vh, S3F_FL), with the launch comparison also a free input
Fn.MODELS["fl2"] = (["S3F_FL", "PD_RST_FREE"], C.CUT2, dict(asserts=19, assumes=5, covers=2), 0)
PREPARED = {"ss": "caed8db98a84cdb9839b645ca1189acc31056188caca2d99e8d2285e99297cfc", "ss_canary": "5b2152bc5c922955e607a4a3cbd696652359e3e356cc0ae3ab0ce9309d941336"}      # model files built and audited in the preflight of docs/241 (never solved)
W48_STEP = dict(name="f6_cell_ind_w48", model_sha256="661e4f90fa390568461bebb120247e2c7b3de51cd39a3b8c4ab6a85668efb367", config_hash="d2e4b24232e8e13f", config_label="CANDIDATE")


def plan():
    P = []
    def j(name, alloc, model, mode, depth, limit, needs=(), **kw):
        P.append(dict(name=name, allocation=alloc, model=model, mode=mode, depth=depth, limit=limit, needs=list(needs), **kw))
    j("f6_cell_base_w48", "W48", "f6:48", "bmc", 6, 120)                                                   # independent of everything else
    j("fl2_base_64x64k128", "FL", "fl2", "bmc", 4, 100); j("fl2_ind_64x64k128", "FL", "fl2", "induction", 2, 300, needs=["fl2_base_64x64k128"])
    j("ss_base_64x64k128", "SS", "ss", "bmc", 4, 100); j("ss_ind_64x64k128", "SS", "ss", "induction", 2, 300, needs=["ss_base_64x64k128"])
    j("ss_cover_64x64k128", "SS", "ss", "cover", 16, 300); j("ss_canary_64x64k128", "SS", "ss_canary", "bmc", 16, 300, expect="NEGATIVE")
    for a, v in ALLOC.items():
        L = [p["limit"] for p in P if p["allocation"] == a]; assert max(L) <= v["per_job"] and sum(L) <= v["total"], a
    assert len(P) == 7 == len({p["name"] for p in P}) and sum(v["total"] for v in ALLOC.values()) == 1920
    return P


def build_f6():
    """the model of the recorded W 48 cell-bound step (tools/pe2_s3_formal.py b_f6, formal/pe2_s3/cell_bound.sv, the pinned mx_cell), unchanged"""
    old = os.path.join(F.BUILD, "models", "f6_w48")
    if os.path.isdir(old) and not os.path.exists(old + ".stage3_recorded"): shutil.copytree(old, old + ".stage3_recorded")      # the recorded step's model directory with its solver log is kept
    recs, mi, exp, prov = F.b_f6(dict(w=48)); f = ["f6:48: " + x for x in V.audit(dict(expect=exp, provenance={k: F.PROV[k] for k in prov}), mi["el"])]; h, label = CP.combine(recs)
    for k, got in (("model_sha256", mi["model_sha256"]), ("config_hash", h), ("config_label", label)):
        if got != W48_STEP[k]: f.append(f"f6:48: {k} {got} is not that of the recorded step {W48_STEP['name']} ({W48_STEP[k]}): exact correspondence is required")
    return dict(model=os.path.join(mi["work"], "model.smt2"), sha=mi["model_sha256"], el={k: len(v) for k, v in mi["el"].items()}, label=label, hash=h, cuts=[], defines=[], size="cell", findings=f, recorded_step=W48_STEP["name"])


def build(m):
    if m == "f6:48": return build_f6()
    b = Fn.build_props(m)
    if m in PREPARED and b["sha"] != PREPARED[m]: b["findings"].append(f"{m}: model {b['sha']} is not the prepared, audited model {PREPARED[m]}")
    return b


def pre_committed():
    f = []
    def g(*a):                                                      # fail closed: a git command that does not succeed is a finding, never an empty answer
        r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True)
        if r.returncode: f.append(f"git {' '.join(a[:3])}: exit {r.returncode}: {r.stderr.strip()[:200]}")
        return r.stdout
    try:
        if json.loads(g("show", "HEAD:results/pe2_s3g/plan.json"))["checks"] != plan(): f.append("results/pe2_s3g/plan.json in HEAD is not the plan of this runner")
    except Exception:
        f.append("results/pe2_s3g/plan.json is not committed")
    if not g("log", "--format=%H", "-1", "--", "docs/245_pe2_stage3_residual_completion_preregistration.md").strip(): f.append("the preregistration docs/245 is not committed")
    dirty = g("status", "--short", "--", "tools", "formal", "pe2", "tb", "docs/245_pe2_stage3_residual_completion_preregistration.md").strip()
    if dirty: f.append("uncommitted changes in the tools, the harness or the preregistration: " + dirty[:300])
    if g("diff", "--name-only", "438ab5d", "HEAD", "--", "formal", "pe2", "rtl", "tools/pe2_s3f.py", "tools/pe2_s3c.py", "tools/pe2_s3_formal.py", "tools/vinfra.py", "tools/cprov.py").strip():
        f.append("the engine, a harness file or a model-building tool differs from the reviewed submission 438ab5d")
    return f


SOURCES = ["tools/pe2_s3g.py", "tools/pe2_s3f.py", "tools/pe2_s3c.py", "tools/pe2_exec.py", "tools/pe2_s3_formal.py", "tools/vinfra.py", "tools/cprov.py", CP.MAP_FILE_S3, CP.CAND_FILE,
           Fn.ENGR, Fn.TOP, Fn.STUBS, "formal/pe2_pd/cell_ctl.vh", Fn.PROPS, C.FC + "life_list.vh", F.F3 + "cell_bound.sv", F.SNAPR + "mx_cell.v"]


def pre_prior(alloc):
    def check():
        f = []; H = Fn.s3_ledger(); rd = lambda *p: [json.loads(l) for l in open(os.path.join(ROOT, "results", *p))]
        if alloc == "SS":                                           # group L (assumed by SS only) established, on today's bytes of engine, environment, abstraction and property list
            got = {e["name"]: e["class"] for e in rd("pe2_s3c", "ledger.jsonl") if e["event"] == "result"}
            f += [f"recorded prerequisite {n}: {got.get(n)}" for n in ("rc_life_base_64x64k128", "rc_life_ind_64x64k128") if got.get(n) != "PASS"]
            man = json.load(open(os.path.join(ROOT, "results", "pe2_s3c", "manifests", "formal__rc_life_ind_64x64k128.json")))["sources"]
            f += [f"group L was established on another {s}" for s in (Fn.ENGR, Fn.TOP, Fn.STUBS, "formal/pe2_pd/cell_ctl.vh", C.FC + "life_list.vh") if man.get(s) != CP.sha(os.path.join(ROOT, s))]
        if alloc == "W48" and H.get(W48_STEP["name"], (0, {}))[1].get("outcome") != "ESTABLISHED": f.append(f"recorded step {W48_STEP['name']} is not ESTABLISHED")
        old = {e["name"] for e in rd("pe2_s3", "formal_attempts.jsonl")} | set(H) | {e["name"] for e in rd("pe2_s3c", "ledger.jsonl") if e["event"] == "attempt"} | {e["name"] for e in rd("pe2_s3f", "ledger.jsonl") if e["event"] == "attempt"}
        f += [f"{p['name']}: a name already started in an earlier campaign" for p in plan() if p["allocation"] == alloc and p["name"] in old]
        try:                                                        # what a job needs besides its model, checked BEFORE the first attempt: the pinned snapshot and every manifest source
            V.snapshot()
        except Exception as e:
            f.append(f"pinned snapshot: {e}")
        return f + [f"manifest source missing: {s}" for s in SOURCES if not os.path.exists(os.path.join(ROOT, s))]
    return check


def run(alloc):
    P = [p for p in plan() if p["allocation"] == alloc]; b = X.Batch(STAGE, os.path.join(RES, "ledger.jsonl"), ALLOC); built = {}; early = []
    def pre_static():
        early.extend(C.pre_tools() + pre_committed() + pre_prior(alloc)()); return list(early)
    def pre_build():
        if early: return []                                         # nothing is built (and no recorded model directory is replaced) when the batch is refused anyway
        f = []
        for m in dict.fromkeys(p["model"] for p in P):
            try:
                built[m] = build(m); f += built[m]["findings"]
            except Exception as e:
                f.append(f"model {m}: BUILD FAILED: {type(e).__name__}: {e}"[-700:])
        return f
    def job(p):
        def execute(ctx):
            m = built[p["model"]]
            man = V.manifest(STAGE, "formal__" + p["name"], [os.path.join(ROOT, x) for x in SOURCES],
                             dict({k: v for k, v in p.items() if k != "name"}, model_sha256=m["sha"], cuts=m["cuts"], defines=m["defines"]), "python3 tools/pe2_s3g.py run", out=os.path.join(RES, "manifests"))
            stt, cost, d = V.smtbmc(m["model"], p["mode"], p["depth"], p["limit"])
            if p.get("expect") == "NEGATIVE" and stt == "FAIL" and [a for a in d["asserts_failed"] if not a.endswith("p_canary")]:
                stt = "ERROR"; d["tail"] = f"negative control model: assertions other than the false one failed: {d['asserts_failed'][:6]}"      # not a control found for its own reason: the batch stops; the solver seconds stay charged and the assertions are named
            if p["mode"] == "cover" and (stt == "FAIL" or (stt == "PASS" and (d["covers_unreached"] or len(d["covers_reached"]) != m["el"]["covers"]))): stt = "VACUOUS"
            return stt, cost, dict(manifest=man["name"], model_sha256=m["sha"], config_label=m["label"], config_hash=m["hash"], elaborated=m["el"], cuts=m["cuts"], defines=m["defines"], size=m["size"], mode=p["mode"], depth=p["depth"],
                                   detail=str(d.get("asserts_failed") or d.get("covers_unreached") or d.get("tail") or ""), **({"recorded_step": m["recorded_step"], "same_model_as_the_recorded_step": True} if "recorded_step" in m else {}),
                                   **{k: d[k] for k in ("command", "covers_reached", "covers_unreached", "asserts_failed", "cover_steps") if k in d})
        return dict(name=p["name"], allocation=p["allocation"], limit=p["limit"], kind="formal", expect=p.get("expect", "PASS"), essential=True, needs=p["needs"], execute=execute, info=dict(model=p["model"], mode=p["mode"], depth=p["depth"]))
    out = b.run([job(p) for p in P], checks=[pre_static, pre_build])
    print(json.dumps(b.accounting()[alloc]))
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["plan"]:
        os.makedirs(RES, exist_ok=True); json.dump(dict(stage=STAGE, policy=X.POLICY, allocations=ALLOC, prepared_models=PREPARED, recorded_w48_step=W48_STEP,
                                                    models={k: dict(defines=Fn.MODELS[k][0], cuts=Fn.MODELS[k][1], expect=Fn.MODELS[k][2], converted_group_L=Fn.MODELS[k][3]) for k in ("ss", "ss_canary", "fl2")}, checks=plan()), open(os.path.join(RES, "plan.json"), "w"), indent=1)
        print(len(plan()), {a_: sum(p["limit"] for p in plan() if p["allocation"] == a_) for a_ in ALLOC})
    elif a == ["run"]:
        for x in ("W48", "FL", "SS"): run(x)
    else:
        sys.exit(__doc__)
