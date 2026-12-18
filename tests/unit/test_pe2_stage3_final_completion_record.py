"""Record checks of the Stage 3 final completion (docs/237 to docs/242): committed text, the committed ledger and read-only git at fixed revisions; no tool is run here."""
import collections, json, os, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def rd(p):
    with open(os.path.join(ROOT, p)) as f: return f.read()
def git(*a): return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout
BASE, DEC, PRE, LED = "8b49eb8", "ca06c20", "c2f02d0", "028359d"
L = [json.loads(l) for l in git("show", LED + ":results/pe2_s3f/ledger.jsonl").splitlines()]
PLAN = json.loads(git("show", PRE + ":results/pe2_s3f/plan.json"))

def test_order_and_nothing_functional_changed():
    anc = lambda a, b: subprocess.run(["git", "merge-base", "--is-ancestor", a, b], cwd=ROOT).returncode == 0
    assert anc(BASE, DEC) and anc(DEC, PRE) and anc(PRE, LED) and git("diff", "--name-only", BASE, DEC).split() == ["docs/237_pe2_stage3_final_acceptance_completion_decision.md"]
    assert git("ls-tree", "-r", "--name-only", PRE, "--", "results/pe2_s3f").split() == ["results/pe2_s3f/plan.json"]
    assert all(f.startswith("results/pe2_s3f/") for f in git("diff", "--name-only", PRE, LED).split())                                       # after the preregistration only results were committed: no harness, tool or document change
    for f in ("rtl", "pe2", "spec", "legacy", "model", "provenance", "sim", "synth", "config", "tb", "formal/pe2_s3", "formal/pe2_s3c", "formal/pe2_pd", "formal/pe2_fc", "results/pe2_s3", "results/pe2_s3c", "tools/vinfra.py", "tools/cprov.py", "tools/pe2_fr.py",
              "tools/pe2_cc.py", "tools/pe2_fc_struct.py", "tools/pe2_exec.py", "tools/pe2_s3c.py", "tools/pe2_s3.py", "tools/pe2_s3_formal.py", "tools/pe2_s3_synth.py", "tools/pe2_s3_directed.py") + tuple(n for n in git("ls-tree", "--name-only", BASE, "docs/").split() if "/101_" not in n):
        assert git("diff", "--name-only", BASE, LED, "--", f) == "", f
    assert git("rev-parse", "pe1_5-conditional-closure^{commit}").startswith("be36f63") and git("diff", "--name-only", "pe1_5-conditional-closure", LED, "--", "rtl") == ""

def test_ledger_against_the_plan_and_the_limits():
    att = [e["name"] for e in L if e["event"] == "attempt"]; res = {e["name"]: e for e in L if e["event"] == "result"}; nr = {e["name"]: e["reason"] for e in L if e["event"] == "not_run"}
    assert collections.Counter(e["event"] for e in L) == {"preflight": 7, "attempt": 22, "result": 22, "not_run": 6, "allocation_stopped": 1} and all(e["findings"] == [] for e in L if e["event"] == "preflight")
    assert sorted(att + list(nr)) == sorted(p["name"] for p in PLAN["checks"]) and len(att) == len(set(att)) == 22 and not set(att) & set(nr)
    used = collections.Counter(); cls = collections.Counter()
    for p in PLAN["checks"]:
        if p["name"] in res:
            r = res[p["name"]]; used[p["allocation"]] += r["cost"]; cls[r["class"]] += 1; assert r["cost"] <= p["limit"] <= PLAN["allocations"][p["allocation"]]["per_job"]
            if p["name"] != "fl_ind_64x64k128": assert r["class"] == ("EXPECTED_NEGATIVE" if p.get("expect") == "NEGATIVE" else "PASS"), p["name"]
            if p["model"] in PLAN["models"]: assert r["data"]["elaborated"] == PLAN["models"][p["model"]]["expect"] and r["data"]["cuts"] == PLAN["models"][p["model"]]["cuts"] and r["data"]["config_label"] == "CANDIDATE-REDUCED(W)"
            if p["allocation"] == "A": assert r["data"]["same_model_as_the_recorded_step"] and r["data"]["same_configuration_as_the_recorded_step"]
            if p["allocation"].startswith("RP"): assert all(r["data"]["equal"].values()) and r["data"]["engine_source_path_now"] == "pe2/stage3/rtl/mx_stream_r.v"
    assert res["fl_ind_64x64k128"]["class"] == "TIMEOUT" and res["fl_ind_64x64k128"]["cost"] == 240.0 and att.count("fl_ind_64x64k128") == 1
    assert sorted(nr) == ["fl_canary_64x64k128", "fl_cover_64x64k128", "ss_base_64x64k128", "ss_canary_64x64k128", "ss_cover_64x64k128", "ss_ind_64x64k128"] and not any(n.startswith("ss_") for n in res)
    assert cls == {"PASS": 19, "EXPECTED_NEGATIVE": 2, "TIMEOUT": 1}
    assert {a: round(v, 1) for a, v in used.items()} == dict(C=0, A=7.0, B=260.2, D=3.9, RP1=1, RP2=1, RP3=1) and round(sum(used[a] for a in "ABCD"), 1) == 271.1 <= 3600
    assert res["rp_c1r_s64_split_shared"]["data"]["config_label"] == "CANDIDATE" and res["rp_c1r_s64_split_shared"]["data"]["declared_difference_monitor_sha256_then_now"][0].startswith("ceb10b52")
    old = set(json.loads(l)["name"] for l in git("show", BASE + ":results/pe2_s3/formal_attempts.jsonl").splitlines()) | {e["name"] for e in map(json.loads, git("show", BASE + ":results/pe2_s3c/ledger.jsonl").splitlines()) if e["event"] == "attempt"}
    assert not old & set(att)                                                                                                                # nothing of an earlier campaign was run again

def test_documents_say_what_the_ledger_says():
    r = rd("docs/241_pe2_stage3_final_completion_results.md"); s = rd("docs/242_pe2_stage3_final_acceptance_matrix_and_submission.md"); v = rd("docs/240_pe2_stage3_nonauthor_static_review.md"); a = rd("docs/238_pe2_stage3_final_completion_dispositions_and_static_reviews.md")
    for e in L:
        if e["event"] in ("result", "not_run"): assert f"`{e['name']}`" in r or e["name"].rsplit("_", 1)[0] in r, e["name"]
    for x in ("ONE TIMEOUT (`fl_ind_64x64k128`, 240 s)", "SIX CHECKS NOT RUN", "271.1 of 3,600", "**7.0 s**", "**260.2 s**", "**3.9 s**", "The scale-snapshot obligation is NOT met", "No acceptance is proposed here", "**none in this round.**", "A timeout is not evidence about the design"): assert x in r, x
    for x in ("No unconditional acceptance is declared or proposed", "FINAL PROOF-SCOPE AND CONTRACT CLOSURE PENDING", "| **NOT MET** |", "IO-K OPEN", "The binding chain is not established".lower(), "No independent toolchain; no human sign-off", "The excluded tests were not re-established", "Stage 4 is not started",
              "NO RESULT — ACCOUNT BILLING REFUSAL"): assert x in s or x in s.lower(), x
    assert "This is not independent toolchain verification and not human sign-off" in v and "same model family as the author" in v and "**BLOCKING**" in v
    assert "AUTHORIZATION DEVIATION, recorded" in a and "complete fault reporting is NOT implemented at the isolated interface" in a
    reg = rd("docs/101_pe2_inherited_obligations.md").split("\n## 22.")[1]; assert "one TIMEOUT, six checks NOT RUN" in reg and "Stage 4 | NOT STARTED; NOT AUTHORIZED" in reg and "NOT MET" in reg
    assert rd("docs/239_pe2_stage3_final_completion_preregistration.md").rstrip().endswith("| id | date | amendment | why | what was already run |\n|---|---|---|---|---|")
