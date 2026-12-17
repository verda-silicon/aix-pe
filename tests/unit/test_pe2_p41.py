"""PE-2 P4.1 (docs/118 to docs/123): consistency of the records of the three preregistered studies. Nothing is run here."""
import csv, json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
R = lambda *p: os.path.join(ROOT, *p)
RES = lambda n: R("results", "pe2_p41", n)
J = lambda n: json.load(open(RES(n)))
L = lambda n: [json.loads(l) for l in open(RES(n))]
git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout


def test_budgets_are_kept_and_every_run_is_ledgered():
    num, dev, cyc = L("ledger_num.jsonl"), L("ledger_num_dev.jsonl"), L("ledger_cyc.jsonl")
    failed_fid = sum(1 for e in dev if e.get("kind") == "FAILED RUN" and "fidelity" in e["what"])
    assert len(num) + 6 + failed_fid + sum(1 for e in dev if "config" in e) <= 512
    assert sum(1 for e in cyc if e["study"] == "B") <= 96 and sum(1 for e in cyc if e["study"] == "C") <= 64
    rows = list(csv.DictReader(open(RES("num.csv"))))
    assert {r["key"] for r in rows} == {p["key"] for p in J("num_plan.json")["plan"]} and len(rows) == 444          # the preregistered matrix, each configuration once
    for s in "BC":
        got = {r["key"] for r in csv.DictReader(open(RES(f"cyc_{s}.csv")))}
        assert got == {p["key"] for p in J("cyc_plan.json")["plan"] if p["study"] == s}
        assert all(r["finished"] == "True" and r["model"] == "pe2-m1.0" for r in csv.DictReader(open(RES(f"cyc_{s}.csv"))))


def test_the_plans_are_the_preregistered_ones_and_nothing_older_was_touched():
    for f in ("results/pe2_p41/num_plan.json", "results/pe2_p41/cyc_plan.json", "docs/119_pe2_p41_preregistration.md", "docs/118_pe2_p4_review_decision.md"):
        assert git("diff", "--stat", "dc7d762", "--", f).strip() == "", f                                             # unchanged since the preregistration commit
    assert git("diff", "--stat", "--diff-filter=MD", "c2b9d05", "--", "rtl", "model", "sim", "formal", "synth", "config", "results/pe2", "results/pe1_5f3", "spec").strip() == ""
    assert not os.path.exists(R("rtl", "pe2")) and git("rev-parse", "--short", "pe1_5-conditional-closure^{commit}").strip() == "be36f63"


def test_fidelity_precedes_the_study_and_the_report_is_generated_from_the_records():
    assert J("num_fidelity.json")["all_passed"] and len(J("num_fidelity.json")["checks"]) == 6
    assert subprocess.run([sys.executable, R("tools", "pe2_p41_report.py"), "--check"], cwd=ROOT, capture_output=True).returncode == 0


def test_statuses_and_unfavourable_results_are_stated():
    d = lambda n: " ".join(open(R("docs", n)).read().replace("\n> ", " ").split())
    p = d("123_pe2_p41_review_package.md")
    assert "Stopped for review" in p and "Architecture A remains the normative baseline; B is not approved" in p and "Nothing proposed for PE-2 is RTL validated" in p
    assert "B is worse than A" in p and "My P4 statement of a zero-margin link was wrong" in p and "Three failed runs" in p
    assert "SYNTHETIC" in d("120_pe2_p41_results.md") and "no real workload trace" in d("120_pe2_p41_results.md")
    assert "C1, C2, C3 remain OPEN" in d("122_pe2_p41_residency_issuer_service_and_gates.md")
    assert "## 7. Update at the P4.1 review" in open(R("docs", "101_pe2_inherited_obligations.md")).read()
