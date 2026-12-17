"""PE-2 Stage 1 (docs/131 to docs/136): consistency of the records of the existing-engine baseline. Nothing is run here."""
import json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
R = lambda *p: os.path.join(ROOT, *p)
git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout
L = [json.loads(l) for l in open(R("results", "pe2_s1", "ledger.jsonl"))]
PLAN = json.load(open(R("results", "pe2_s1", "plan.json")))
RES = {(e["id"], e["key"]): e for e in L if e["event"] == "result"}


def used(kind):
    return sum((RES[(e["id"], e["key"])]["cost"] if (e["id"], e["key"]) in RES else e["reserve"]) for e in L if e["event"] == "planned" and e["kind"] == kind)


def test_budgets_and_ledger_discipline():
    assert used("sim") <= 64 and used("formal") <= 8 * 3600 and PLAN["timeout_seconds"] == 3600
    assert all(e["reserve"] <= 3600 for e in L if e["event"] == "planned" and e["kind"] == "formal")
    timeouts = [e["key"] for e in L if e["event"] == "result" and e["outcome"] == "TIMEOUT"]
    for k in timeouts:                                                    # a timed-out check was not run again
        assert sum(1 for e in L if e["event"] == "planned" and e["key"] == k) == 1
    for e in L:                                                           # every planned run has its manifest, with the snapshot at the tag and clean
        if e["event"] == "planned" and e.get("manifest"):
            m = json.load(open(R("results", "pe2_s1", "manifests", e["manifest"] + ".json")))
            assert m["snapshot"]["revision"].startswith("be36f63") and m["snapshot"]["clean"] and m["key"] == e["key"]


def test_every_preregistered_simulation_run_was_made_once_on_the_pinned_engine():
    study = [e for e in L if e["event"] == "planned" and e["kind"] == "sim" and e.get("run_kind") == "study"]
    assert sorted(e["name"] for e in study) == sorted(s["id"] for s in PLAN["simulation"]) and len(study) == 44
    assert git("diff", "--stat", "eac2124", "--", "results/pe2_s1/plan.json", "formal/pe2_s1/mxs_fv.sv").strip() == ""                    # unchanged since the preregistration
    old = git("show", "eac2124:docs/132_pe2_infrastructure_and_stage1_preregistration.md")
    assert open(R("docs", "132_pe2_infrastructure_and_stage1_preregistration.md")).read().startswith(old.rstrip("\n"))                   # the preregistration was only APPENDED to (additions)
    cont = {c["name"] for c in json.load(open(R("results", "pe2_s1", "plan_contingency.json")))["checks"]}
    extra = {e["name"] for e in L if e["event"] == "planned" and e["kind"] == "formal" and "__dev" not in e["name"]} - {f["name"] for f in PLAN["formal"]}
    assert extra <= cont                                                                                                                 # every other formal check is a recorded contingency check
    assert git("diff", "--stat", "pe1_5-conditional-closure", "--", "rtl").strip() == "" and not os.path.exists(R("rtl", "pe2"))            # no functional RTL changed or added
    assert git("rev-parse", "--short", "pe1_5-conditional-closure^{commit}").strip() == "be36f63"


def test_the_report_is_generated_from_the_records_and_states_its_limits():
    assert subprocess.run([sys.executable, R("tools", "pe2_s1_report.py"), "--check"], cwd=ROOT, capture_output=True).returncode == 0
    d = " ".join(open(R("docs", "133_pe2_stage1_baseline_report.md")).read().split())
    assert "NO CI RESULT" in d and "UNMODIFIED" in d
    s = " ".join(open(R("docs", "136_pe2_stage1_review_submission.md")).read().replace("\n> ", " ").split())
    assert "Stopped at the Stage 1 review" in s and "Stage 2 is not started" in s and "Architecture A remains normative" in s
