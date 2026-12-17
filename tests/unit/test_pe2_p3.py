"""PE-2 P2 and P3 (docs/105 to docs/110): consistency of the records. No simulation here."""
import csv, json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
R = lambda *p: os.path.join(ROOT, *p)
J = lambda n: json.load(open(R("results", "pe2", n)))


def test_budgets_and_ledgers():
    led = [json.loads(l) for l in open(R("results", "pe2", "ledger_rtl.jsonl"))]
    n = {k: sum(1 for e in led if e["line"] == k) for k in ("baseline", "development", "holdout", "contingency")}
    assert n["baseline"] <= 16 and n["development"] <= 36 and n["holdout"] <= 32 and n["contingency"] <= 12 and len(led) <= 96
    assert len({json.loads(l)["key"] for l in open(R("results", "pe2", "ledger_dse.jsonl"))}) <= 512
    assert J("baseline.json")["identical"] == 16 and J("baseline.json")["snapshot"]["revision"] == "be36f63"


def test_holdout_is_evaluated_with_the_frozen_model_and_meets_the_thresholds_per_scale():
    sys.path.insert(0, ROOT)
    from model.pe2 import cycle as P2
    v, man = J("val_H.json"), J("manifest_H.json")
    assert v["model_version"] == man["model_version_to_be_evaluated"] == P2.VERSION      # the version named BEFORE the holdout runs is the one evaluated and the one in the tree
    for s, x in v["by_scale"].items():      # reported per scale; no pooling
        assert x["per_run_threshold_met"] and x["per_scale_threshold_met"] and x["traffic_equal_runs"] == x["runs"] and not x["rtl_checks_failed"], s
    assert "32" not in v["by_scale"]        # 32 x 32 has no holdout run: not validated, and the documents say so
    assert "32 x 32 has no holdout run" in open(R("docs", "107_pe2_p2_p3_results.md")).read()


def test_bounds_hold_and_reports_are_generated_from_the_records():
    assert all(r["bound_holds"] == "True" for r in csv.DictReader(open(R("results", "pe2", "analytical_bounds.csv"))))
    assert subprocess.run([sys.executable, R("tools", "pe2_report.py"), "--check"], cwd=ROOT, capture_output=True).returncode == 0


def test_the_reference_mode_without_its_constant_is_model_v2_and_v2_is_untouched():
    out = subprocess.run(["git", "diff", "--stat", "pe1_5-conditional-closure", "--", "model/cycle", "model/analytical", "rtl"], cwd=ROOT, capture_output=True, text=True).stdout
    assert out.strip() == ""
    src = open(R("model", "pe2", "cycle.py")).read()
    assert "class PE2Sched(V2.SchedV2)" in src and "SYS_START = 30" in src
    rows = list(csv.DictReader(open(R("results", "pe2", "dse.csv"))))
    assert all(r["prediction_class"] in ("MODEL-ONLY", "COMPONENT-CORRELATED") for r in rows) and not any("RTL" in r["prediction_class"] for r in rows)
