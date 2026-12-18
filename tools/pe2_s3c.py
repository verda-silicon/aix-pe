#!/usr/bin/env python3
"""PE-2 Stage 3 TARGETED CLOSURE (owner's decision docs/230 sections 4 to 7; preregistration docs/234). Formal only: no simulation, no synthesis, no functional RTL.

    python3 tools/pe2_s3c.py plan            -> results/pe2_s3c/plan.json (builds and runs nothing)
    python3 tools/pe2_s3c.py run A8|RC|IF    the checks of ONE allocation, each ONCE, in the preregistered order, through the shared fail-fast policy tools/pe2_exec.py

Allocations (solver-seconds; separate, non-transferable): A8 300 (100 per check), RC 1,800 (300 per check), IF 600 (300 per check). There is no retry entry.
PREFLIGHT, before the first solver process of a batch: tools present; the plan in the committed tree is this plan and the harness is committed unchanged; the recorded
prerequisites are established; EVERY model of the batch is built, its property counts and assumption provenance audited, its cut points confirmed, and its engine parameters
read back from its own elaboration and compared with the candidate. One finding: nothing is started. A model build is not a solver job and is not charged."""
import json, os, re, shutil, subprocess, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import vinfra as V, cprov as CP, pe2_fr as FR, pe2_exec as X, pe2_s3_formal as F  # noqa: E402

STAGE = "pe2_s3c"; RES = os.path.join(ROOT, "results", STAGE); BUILD = os.path.join(ROOT, "build", STAGE)
ALLOC = {"A8": dict(total=300, per_job=100), "RC": dict(total=1800, per_job=300), "IF": dict(total=600, per_job=300)}
FC = "formal/pe2_s3c/"; ENGR = F.ENGR; TOP = F.F3 + "fc_top_r.sv"; STUBS = F.STUBS
INC = {"props": FC + "engr_props_c.vh", "s1": FC + "engr_s1c_inst.vh"}
CUT1 = ["conflict"]                                                 # abstraction AB-1: the row-conflict stall is a free input
CUT2 = ["conflict", "chk_ok"]                                       # abstraction AB-2: also the result of the launch comparison
ENV = ["a_reset", "a_shape0", "a_shape1"]
SYM = ["dut.a_ixr", "dut.a_ixc"]
# model: (include kind, defines, size, cut points, expected counts, environment assumptions, number of group-L properties converted to assumptions)
MODELS = {
    "life":      ("props", ["S3C_LIFE", "PD_RST_FREE"], "64x64k128", CUT2, dict(asserts=28, assumes=3, covers=6), ENV, 0),
    "ix":        ("props", ["S3C_IX", "PD_RST_FREE"], "64x64k128", CUT2, dict(asserts=20, assumes=33, covers=4), ENV + SYM, 28),
    "ix_canary": ("props", ["S3C_IX", "S3C_CANARY", "PD_RST_FREE"], "64x64k128", CUT2, dict(asserts=21, assumes=33, covers=4), ENV + SYM, 28),
    "lg":        ("props", ["S3C_LG", "PD_RST_FREE"], "64x64k128", CUT1, dict(asserts=4, assumes=5, covers=4), ENV + SYM, 0),
    "lg_canary": ("props", ["S3C_LG", "S3C_CANARY", "PD_RST_FREE"], "64x64k128", CUT1, dict(asserts=5, assumes=5, covers=4), ENV + SYM, 0),
    "s1_4":        ("s1", ["S3_S1", "S3_NOABORT"], "4x4k4", [], dict(asserts=37, assumes=4, covers=3), ENV + ["a_noabort"], 0),
    "s1_4_rst":    ("s1", ["S3_S1", "S3_NOABORT", "PD_RST_FREE"], "4x4k4", [], dict(asserts=37, assumes=4, covers=3), ENV + ["a_noabort"], 0),
    "s1_4_canary": ("s1", ["S3_S1", "S3_NOABORT", "PD_CANARY"], "4x4k4", [], dict(asserts=38, assumes=4, covers=3), ENV + ["a_noabort"], 0),
    "s1_64":       ("s1", ["S3_S1", "S3_NOABORT", "PD_RST_FREE"], "64x64k128", CUT2, dict(asserts=37, assumes=4, covers=3), ENV + ["a_noabort"], 0),
}
S3_PRIOR = {"A8": ["f2_jd_part_64x64k128", "f2_jd_g0_base_64x64k128", "f2_jd_g0_ind_64x64k128", "f2_jd_row62_base_64x64k128", "f6_cell_base_w56", "f6_cell_ind_w56", "f6_cell_ind_w48"], "RC": [], "IF": []}


def plan():
    P = []
    def j(name, alloc, model, mode, depth, limit, essential=True, **kw):
        P.append(dict(name=name, allocation=alloc, model=model, mode=mode, depth=depth, limit=limit, essential=essential, **kw))
    # A8: exactly the three named checks that were NOT RUN in Stage 3 (docs/228 section 7); models of the recorded per-row decomposition, unchanged
    j("f2_jd_row62_ind_64x64k128", "A8", "jd:row62", "induction", 2, 100)
    j("f2_jd_row63_base_64x64k128", "A8", "jd:row63", "bmc", 3, 100)
    j("f2_jd_row63_ind_64x64k128", "A8", "jd:row63", "induction", 2, 100, needs=["f2_jd_row63_base_64x64k128"])
    # RC: reference configuration (F-4) and launch gate (F-3) at 64 x 64, reformulated. Proofs first, then non-vacuity
    j("rc_life_base_64x64k128", "RC", "life", "bmc", 4, 120); j("rc_life_ind_64x64k128", "RC", "life", "induction", 2, 300, needs=["rc_life_base_64x64k128"])
    j("rc_ix_base_64x64k128", "RC", "ix", "bmc", 4, 120, needs=["rc_life_base_64x64k128", "rc_life_ind_64x64k128"]); j("rc_ix_ind_64x64k128", "RC", "ix", "induction", 2, 300, needs=["rc_ix_base_64x64k128"])
    j("lg_ix_base_64x64k128", "RC", "lg", "bmc", 4, 120); j("lg_ix_ind_64x64k128", "RC", "lg", "induction", 2, 300, needs=["lg_ix_base_64x64k128"])
    j("rc_life_cover_64x64k128", "RC", "life", "cover", 16, 120); j("rc_ix_cover_64x64k128", "RC", "ix", "cover", 16, 100); j("rc_ix_canary_64x64k128", "RC", "ix_canary", "bmc", 8, 60, expect="NEGATIVE")
    j("lg_ix_cover_64x64k128", "RC", "lg", "cover", 14, 100); j("lg_ix_canary_64x64k128", "RC", "lg_canary", "bmc", 10, 100, expect="NEGATIVE")
    # IF: the sixteen interface assertions on ENG-R with references free (supporting, A-9). 4 x 4 on the unabstracted control model; 64 x 64 on abstraction AB-2
    j("if_s1_base_4x4k4", "IF", "s1_4", "bmc", 10, 30, False); j("if_s1_ind_4x4k4", "IF", "s1_4", "induction", 2, 60, False, needs=["if_s1_base_4x4k4"])
    j("if_s1_ind_rst_4x4k4", "IF", "s1_4_rst", "induction", 2, 60, False, needs=["if_s1_base_4x4k4"])
    j("if_s1_base_64x64k128", "IF", "s1_64", "bmc", 3, 90, False); j("if_s1_ind_rst_64x64k128", "IF", "s1_64", "induction", 2, 300, False, needs=["if_s1_base_64x64k128"])
    j("if_s1_cover_4x4k4", "IF", "s1_4", "cover", 14, 30, False); j("if_s1_canary_4x4k4", "IF", "s1_4_canary", "bmc", 14, 30, False, expect="NEGATIVE")
    for a, v in ALLOC.items():
        L = [p["limit"] for p in P if p["allocation"] == a]; assert max(L) <= v["per_job"] and sum(L) <= v["total"], a
    assert len({p["name"] for p in P}) == len(P)
    return P


def inst(kind):
    """a copy of ENG-R with ONE inserted include line before `endmodule` (properties only)"""
    src = open(os.path.join(ROOT, ENGR)).read(); assert src.count("endmodule") == 1; i = src.rindex("endmodule")
    out = src[:i] + f'`include "{INC[kind]}"\n' + src[i:]; p = os.path.join(BUILD, "src", kind, "mx_stream_r.v"); os.makedirs(os.path.dirname(p), exist_ok=True)
    if not os.path.exists(p) or open(p).read() != out:
        open(p, "w").write(out)
    return os.path.relpath(p, ROOT)


def sources(kind):
    return [TOP, ENGR, STUBS, "formal/pe2_pd/cell_ctl.vh", INC[kind]] + ([FC + "life_list.vh"] if kind == "props" else [F.F3 + "engr_s1_inst.vh"])


def build(ident):
    """-> dict(model, sha, el, label, hash, cuts, findings). The recorded elaboration (vinfra.elaborate) with: the parameter read-back written between `prep` and `flatten`; the cut
    points applied to the flattened model; then the clean-up. Cached by the hash of every source, tool and option."""
    if ident.startswith("jd:"):
        return build_jd(ident[3:])
    kind, defs, size, cuts, exp, env, nconv = MODELS[ident]; work = os.path.join(BUILD, "models", ident); memo = os.path.join(work, "built.json")
    key = CP.cache_key(CP.sources_closure(sources(kind)), [os.path.join(ROOT, "tools", x) for x in ("pe2_s3c.py", "pe2_s3_formal.py", "cprov.py", "vinfra.py")], CP.H([F.params(size), defs, cuts]))
    if os.path.exists(memo) and json.load(open(memo))["key"] == key and CP.sha(os.path.join(work, "model.smt2")) == json.load(open(memo))["sha"]:
        d = json.load(open(memo))
    else:
        if os.path.exists(work): shutil.rmtree(work)
        os.makedirs(work); rb = os.path.join(work, "rb.json"); cl = os.path.join(work, "cut.log"); t0 = time.time()
        post = [f"write_json {rb}", "flatten"] + [f"select -assert-count 1 w:dut.{c}" for c in cuts] + ([f"tee -o {cl} cutpoint " + " ".join(f"w:dut.{c}" for c in cuts)] if cuts else []) + ["opt_clean -purge"]
        el, model = V.elaborate(dict(top="fc_top", sources=[TOP, inst(kind), STUBS], params=F.params(size), defines=defs, post_prep=post), work)
        made = re.findall(r"Making wire fc_top\.dut\.(\w+) a cutpoint", open(cl).read()) if cuts else []
        d = dict(key=key, sha=CP.sha(model), el=el, rb=CP.parse_yosys_json(rb), cut_made=made, build_seconds=round(time.time() - t0, 1)); os.remove(rb); json.dump(d, open(memo, "w"))
    f = []; el = d["el"]
    for k in ("asserts", "assumes", "covers"):
        if len(el[k]) != exp[k]: f.append(f"{ident}: PROPERTY COUNT {k}: expected {exp[k]}, elaborated {len(el[k])}")
    conv = [a for a in el["assumes"] if "life_list.vh:" in a]; named = sorted(a for a in el["assumes"] if "life_list.vh:" not in a)
    if named != sorted(env): f.append(f"{ident}: ENVIRONMENT ASSUMPTIONS {named}, expected {sorted(env)}")
    if len(conv) != nconv: f.append(f"{ident}: {len(conv)} converted group-L assumptions, expected {nconv}")
    if sorted(d["cut_made"]) != sorted(cuts): f.append(f"{ident}: cut points made {d['cut_made']}, expected {cuts}")
    label = h = "-"
    try:
        h, label = CP.combine(F.records(d["rb"], size))
    except CP.Refused as e:
        f.append(f"{ident}: CONFIGURATION REFUSED: {str(e)[-300:]}")
    return dict(model=os.path.join(work, "model.smt2"), sha=d["sha"], el={k: len(v) for k, v in el.items()}, label=label, hash=h, cuts=cuts, defines=defs, size=size, findings=f, build_seconds=d["build_seconds"])


def build_jd(group):
    """the recorded per-row job-length model of Stage 3 (tools/pe2_s3_formal.py b_jd, tools/pe2_fr.py jd_model), unchanged: row <i>'s assertions, G0's as assumptions"""
    p = dict(size="64x64k128", group=group); recs, mi, exp, _ = F.b_jd(p); f = [f"jd:{group}: {x}" for x in FR.audit(dict(expect=exp), mi["el"], mi["info"])]; h, label = CP.combine(recs)
    return dict(model=os.path.join(mi["work"], "model.smt2"), sha=mi["model_sha256"], el={k: len(v) for k, v in mi["el"].items()}, label=label, hash=h, cuts=[], defines=["PD_JL", "PD_RST_FREE"], size="64x64k128", findings=f,
                converted_assumptions=len(mi["info"]["converted"]))


def pre_tools():
    v = V.tool_versions(); return [f"{t}: absent" for t in ("yosys", "z3") if v[t] == "absent"] + ([] if shutil.which("yosys-smtbmc") else ["yosys-smtbmc: absent"])


def pre_committed():
    """the preregistration precedes execution: the plan in HEAD is this plan; the harness, the runner and the policy are committed and unchanged"""
    f = []; g = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout
    try:
        if json.loads(g("show", "HEAD:results/pe2_s3c/plan.json"))["checks"] != plan(): f.append("results/pe2_s3c/plan.json in HEAD is not the plan of this runner")
    except Exception:
        f.append("results/pe2_s3c/plan.json is not committed")
    if not g("log", "--format=%H", "-1", "--", "docs/234_pe2_stage3_targeted_closure_preregistration.md").strip(): f.append("the preregistration docs/234 is not committed")
    dirty = g("status", "--short", "--", "tools/pe2_s3c.py", "tools/pe2_exec.py", "tools/pe2_s3_formal.py", "tools/pe2_fr.py", "tools/vinfra.py", "tools/cprov.py", "formal", "pe2", "docs/234_pe2_stage3_targeted_closure_preregistration.md").strip()
    if dirty: f.append("uncommitted changes in the runner, the harness or the preregistration: " + dirty[:300])
    return f


def pre_prior(alloc):
    def check():
        L = [json.loads(l) for l in open(os.path.join(ROOT, "results", "pe2_s3", "ledger.jsonl"))]; pl = {(e["id"], e["key"]): e for e in L if e["event"] == "planned"}
        by = {pl[(e["id"], e["key"])].get("name") or e.get("name"): e["outcome"] for e in L if e["event"] == "result" and (e["id"], e["key"]) in pl}
        f = [f"recorded prerequisite {n}: {by.get(n, 'no result')}" for n in S3_PRIOR[alloc] if by.get(n) != "ESTABLISHED"]
        old = {json.loads(l)["name"] for l in open(os.path.join(ROOT, "results", "pe2_s3", "formal_attempts.jsonl"))}
        return f + [f"{p['name']}: already started in Stage 3" for p in plan() if p["allocation"] == alloc and p["name"] in old]
    return check


def run(alloc):
    P = [p for p in plan() if p["allocation"] == alloc]; b = X.Batch(STAGE, os.path.join(RES, "ledger.jsonl"), ALLOC); built = {}
    def pre_build():
        f = []
        for m in dict.fromkeys(p["model"] for p in P):               # every model of the batch, before the first solver process
            try:
                built[m] = build(m); f += built[m]["findings"]
            except Exception as e:
                f.append(f"model {m}: BUILD FAILED: {type(e).__name__}: {e}"[-700:])
        return f
    def job(p):
        def execute(ctx):
            m = built[p["model"]]
            man = V.manifest(STAGE, "formal__" + p["name"], [os.path.join(ROOT, x) for x in ["tools/pe2_s3c.py", "tools/pe2_exec.py", "tools/pe2_s3_formal.py", "tools/pe2_fr.py", "tools/vinfra.py", "tools/cprov.py", CP.MAP_FILE_S3, CP.CAND_FILE,
                             ENGR, TOP, STUBS, "formal/pe2_pd/cell_ctl.vh", "formal/pe2_pd/mx_stream_inst.vh", FC + "engr_props_c.vh", FC + "life_list.vh", FC + "engr_s1c_inst.vh", F.F3 + "engr_s1_inst.vh"]],
                             dict({k: v for k, v in p.items() if k != "name"}, model_sha256=m["sha"], cuts=m["cuts"], defines=m["defines"]), f"python3 tools/pe2_s3c.py run {alloc}", out=os.path.join(RES, "manifests"))
            stt, cost, d = V.smtbmc(m["model"], p["mode"], p["depth"], p["limit"])
            if p["mode"] == "cover" and stt == "PASS" and (d["covers_unreached"] or len(d["covers_reached"]) != m["el"]["covers"]): stt = "VACUOUS"
            if p["mode"] == "cover" and stt == "FAIL": stt = "VACUOUS"
            return stt, cost, dict(manifest=man["name"], model_sha256=m["sha"], config_label=m["label"], config_hash=m["hash"], elaborated=m["el"], cuts=m["cuts"], defines=m["defines"], size=m["size"], mode=p["mode"], depth=p["depth"],
                                   detail=str(d.get("asserts_failed") or d.get("covers_unreached") or d.get("tail") or ""), **{k: d[k] for k in ("command", "covers_reached", "covers_unreached", "asserts_failed", "cover_steps") if k in d})
        return dict(name=p["name"], allocation=alloc, limit=p["limit"], kind="formal", expect=p.get("expect", "PASS"), essential=p["essential"], needs=p.get("needs", []), execute=execute, info=dict(model=p["model"], mode=p["mode"], depth=p["depth"]))
    out = b.run([job(p) for p in P], checks=[pre_tools, pre_committed, pre_prior(alloc), pre_build])
    print(json.dumps(b.accounting()[alloc]))
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "plan":
        os.makedirs(RES, exist_ok=True); json.dump(dict(stage=STAGE, allocations=ALLOC, models={k: dict(include=INC[v[0]], defines=v[1], size=v[2], cuts=v[3], expect=v[4], environment=v[5], converted_group_L=v[6]) for k, v in MODELS.items()},
                                                    recorded_prerequisites=S3_PRIOR, checks=plan()), open(os.path.join(RES, "plan.json"), "w"), indent=1)
        print(len(plan()), {a_: sum(p["limit"] for p in plan() if p["allocation"] == a_) for a_ in ALLOC})
    elif a[0] == "run" and a[1] in ALLOC and len(a) == 2:
        run(a[1])
    else:
        sys.exit(__doc__)
