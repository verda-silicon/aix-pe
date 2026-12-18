"""Record checks of the Stage 3 residual completion (docs/243 to docs/248): committed text, the committed ledger and read-only git at fixed revisions; no tool is run here."""
import collections, json, os, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def rd(p):
    with open(os.path.join(ROOT, p)) as f: return f.read()
def git(*a): return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout
BASE, DEC, POL, PRE, LED = "438ab5d", "054b0aa", "c6f6da5", "d6dcc3c", "902b133"
L = [json.loads(l) for l in git("show", LED + ":results/pe2_s3g/ledger.jsonl").splitlines()]
PLAN = json.loads(git("show", PRE + ":results/pe2_s3g/plan.json"))

def test_order_decision_policy_preregistration_results_and_nothing_functional_changed():
    anc = lambda a, b: subprocess.run(["git", "merge-base", "--is-ancestor", a, b], cwd=ROOT).returncode == 0
    assert anc(BASE, DEC) and anc(DEC, POL) and anc(POL, PRE) and anc(PRE, LED) and git("diff", "--name-only", BASE, DEC).split() == ["docs/243_pe2_stage3_residual_formal_completion_and_acceptance_decisions.md"]
    assert git("diff", "--name-only", POL, LED, "--", "tools/pe2_exec.py") == "" and git("ls-tree", "-r", "--name-only", PRE, "--", "results/pe2_s3g").split() == ["results/pe2_s3g/plan.json"]      # the policy and the plan precede every check
    assert all(f.startswith("results/pe2_s3g/") for f in git("diff", "--name-only", PRE, LED).split())
    for f in ("rtl", "pe2", "formal", "spec", "legacy", "model", "provenance", "sim", "synth", "config", "tb", "results/pe2_s3", "results/pe2_s3c", "results/pe2_s3f", "tools/vinfra.py", "tools/cprov.py", "tools/pe2_fr.py", "tools/pe2_cc.py", "tools/pe2_s3f.py", "tools/pe2_s3c.py",
              "tools/pe2_s3.py", "tools/pe2_s3_formal.py", "tools/pe2_s3_synth.py") + tuple(n for n in git("ls-tree", "--name-only", BASE, "docs/").split() if "/101_" not in n):
        assert git("diff", "--name-only", BASE, LED, "--", f) == "", f
    assert git("rev-parse", "pe1_5-conditional-closure^{commit}").startswith("be36f63") and git("diff", "--name-only", "pe1_5-conditional-closure", LED, "--", "rtl") == ""

def test_ledger_seven_checks_once_three_established_four_timeouts():
    att = [e["name"] for e in L if e["event"] == "attempt"]; res = {e["name"]: e for e in L if e["event"] == "result"}
    assert collections.Counter(e["event"] for e in L) == {"preflight": 3, "attempt": 7, "result": 7, "attempt_final": 4} and all(e["findings"] == [] for e in L if e["event"] == "preflight")
    assert att == [p["name"] for p in PLAN["checks"]] and len(set(att)) == 7 and [e["jobs"] for e in L if e["event"] == "preflight"] == [att[:1], att[1:3], att[3:]]
    cls = {n: r["class"] for n, r in res.items()}
    assert cls == {"f6_cell_base_w48": "PASS", "fl2_base_64x64k128": "PASS", "fl2_ind_64x64k128": "TIMEOUT", "ss_base_64x64k128": "PASS", "ss_ind_64x64k128": "TIMEOUT", "ss_cover_64x64k128": "TIMEOUT", "ss_canary_64x64k128": "TIMEOUT"}
    used = collections.Counter()
    for p in PLAN["checks"]:
        r = res[p["name"]]; used[p["allocation"]] += r["cost"]; assert r["cost"] <= p["limit"] <= PLAN["allocations"][p["allocation"]]["per_job"] <= 300
        if r["class"] == "TIMEOUT": assert r["cost"] == 300.0
    assert {a: round(v, 1) for a, v in used.items()} == dict(W48=0.3, FL=302.3, SS=902.1) and round(sum(used.values()), 1) == 1204.7 <= 1920
    assert res["f6_cell_base_w48"]["data"]["model_sha256"] == PLAN["recorded_w48_step"]["model_sha256"] and res["f6_cell_base_w48"]["data"]["config_label"] == "CANDIDATE"
    assert res["ss_base_64x64k128"]["data"]["model_sha256"] == PLAN["prepared_models"]["ss"] and res["ss_canary_64x64k128"]["data"]["model_sha256"] == PLAN["prepared_models"]["ss_canary"]
    assert res["fl2_ind_64x64k128"]["data"]["cuts"] == ["conflict", "chk_ok"] and res["fl2_ind_64x64k128"]["data"]["elaborated"] == dict(asserts=19, assumes=5, covers=2) and res["fl2_ind_64x64k128"]["data"]["config_label"] == "CANDIDATE-REDUCED(W)"
    old = {e["name"] for st in ("pe2_s3c", "pe2_s3f") for e in map(json.loads, git("show", BASE + f":results/{st}/ledger.jsonl").splitlines()) if e["event"] == "attempt"} | {json.loads(l)["name"] for l in git("show", BASE + ":results/pe2_s3/formal_attempts.jsonl").splitlines()}
    assert not old & set(att)                                                                                                               # nothing run again: fl_ind_64x64k128 in particular

def test_documents_say_what_the_ledger_says():
    r = rd("docs/247_pe2_stage3_residual_completion_results.md"); s = rd("docs/248_pe2_stage3_residual_acceptance_matrix_and_submission.md"); d = rd("docs/246_pe2_stage3_residual_dispositions_fault_reporting_and_abort_reconciliation.md")
    for e in L:
        if e["event"] == "result": assert f"`{e['name']}`" in r, e["name"]
    for x in ("FOUR TIMEOUT at the 300 s per-check maximum", "The scale-snapshot obligation is NOT met", "1,204.7 of 1,920", "**0.3 s**", "**302.3 s**", "**902.1 s**", "the cause of either timeout is NOT established", "was wrong", "No acceptance is proposed here", "A timeout is not evidence about the design"): assert x in r, x
    for x in ("No unconditional acceptance is declared or proposed", "RESIDUAL FORMAL OBLIGATIONS OPEN", "| **NOT MET.**", "**NOT ESTABLISHED BY PROOF**", "IO-K OPEN", "No independent toolchain; no human sign-off", "The excluded tests were not re-established", "Stage 4 is not started",
              "NO RESULT — ACCOUNT BILLING REFUSAL", "IO-F1 to IO-F5"): assert x in s, x
    for x in ("**A-8 CLOSED**", "**IO-K** | **OPEN.**", "This interface is not complete integrated fault reporting", "**IO-F1**", "**IO-F5**", "There is no blocker from abort coverage", "No claim of complete reference-enabled lifecycle correctness is made"): assert x in d, x
    reg = rd("docs/101_pe2_inherited_obligations.md").split("\n## 23.")[1]; assert "four TIMEOUT" in reg and "**IO-F3** (new)" in reg and "Stage 4 | NOT STARTED; NOT AUTHORIZED" in reg and "Closed within approved scope" in reg
    assert rd("docs/245_pe2_stage3_residual_completion_preregistration.md").rstrip().endswith("| id | date | amendment | why | what was already run |\n|---|---|---|---|---|")
