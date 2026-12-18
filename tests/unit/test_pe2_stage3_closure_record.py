"""Record checks of the Stage 3 targeted closure (docs/230 to docs/236): committed text, the committed ledger and read-only git at fixed revisions; no tool is run here."""
import collections, json, os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "tools")]
def rd(p):
    with open(os.path.join(ROOT, p)) as f: return f.read()
def git(*a): return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout
BASE, DEC, PRE, LED = "cb2eeb2", "a8d413a", "c30ace3", "7c04300"
L = [json.loads(l) for l in git("show", LED + ":results/pe2_s3c/ledger.jsonl").splitlines()]
PLAN = json.loads(git("show", PRE + ":results/pe2_s3c/plan.json"))

def test_order_decision_then_preregistration_then_results():
    anc = lambda a, b: subprocess.run(["git", "merge-base", "--is-ancestor", a, b], cwd=ROOT).returncode == 0
    assert anc(BASE, DEC) and anc(DEC, PRE) and anc(PRE, LED)
    assert git("diff", "--name-only", BASE, DEC).split() == ["docs/230_pe2_stage3_acceptance_review_and_targeted_closure_authorization.md"]
    assert git("ls-tree", "-r", "--name-only", PRE, "--", "results/pe2_s3c").split() == ["results/pe2_s3c/plan.json"]                      # at the preregistration no ledger and no manifest existed
    assert set(git("diff", "--name-only", PRE, LED).split()) == {"results/pe2_s3c/ledger.jsonl"} | {f"results/pe2_s3c/manifests/formal__{p['name']}.json" for p in PLAN["checks"]}
    for f in ("formal/pe2_s3c", "tools/pe2_s3c.py", "tools/pe2_exec.py", "docs/234_pe2_stage3_targeted_closure_preregistration.md", "results/pe2_s3c/plan.json"): assert git("diff", "--name-only", PRE, LED, "--", f) == "", f

def test_nothing_functional_and_no_stage_3_record_changed():
    for f in ("rtl", "pe2", "spec", "legacy", "model", "provenance", "sim", "synth", "config", "tb", "formal/pe2_s3", "formal/pe2_pd", "results/pe2_s3", "results/pe2_cc", "results/pe2_cprov", "tools/vinfra.py", "tools/cprov.py", "tools/pe2_fr.py",
              "tools/pe2_s3_plan.py", "tools/pe2_s3_directed.py", "tools/cprov_parameter_map.yaml", "tools/cprov_parameter_map_s3.yaml") + tuple(f"docs/{n}" for n in git("ls-tree", "--name-only", BASE, "docs/").split() if "/101_" not in n and n.startswith("docs/")):
        assert git("diff", "--name-only", BASE, LED, "--", f.replace("docs/docs/", "docs/")) == "", f
    assert git("rev-parse", "pe1_5-conditional-closure^{commit}").startswith("be36f63") and git("diff", "--name-only", "pe1_5-conditional-closure", LED, "--", "rtl") == ""
    d = [l for l in git("diff", "-U0", BASE, LED, "--", "tools/pe2_s3.py", "tools/pe2_s3_formal.py", "tools/pe2_s3_synth.py").splitlines() if l[:1] in "+-" and l[:3] not in ("+++", "---")]
    assert len(d) == 7 and sum("pe2_exec.closed(" in l for l in d) == 3 and sum(l.startswith("-") for l in d) == 2                           # three guard lines; two definition lines restored

def test_ledger_every_check_once_within_its_allocation():
    att = [e for e in L if e["event"] == "attempt"]; res = {e["name"]: e for e in L if e["event"] == "result"}
    assert [e["name"] for e in att] == [p["name"] for p in PLAN["checks"]] and len(att) == len(res) == 21 and collections.Counter(e["event"] for e in L) == {"preflight": 3, "attempt": 21, "result": 21}
    assert all(e["findings"] == [] for e in L if e["event"] == "preflight") and [e["n"] for e in L] == list(range(45))
    used = collections.Counter()
    for p in PLAN["checks"]:
        r = res[p["name"]]; used[p["allocation"]] += r["cost"]; assert r["cost"] <= p["limit"] <= PLAN["allocations"][p["allocation"]]["per_job"]
        assert r["class"] == ("EXPECTED_NEGATIVE" if p.get("expect") == "NEGATIVE" else "PASS"), p["name"]
        assert r["data"]["elaborated"] == (PLAN["models"][p["model"]]["expect"] if not p["model"].startswith("jd:") else dict(asserts=192, assumes=135, covers=0))
        assert r["data"]["cuts"] == (PLAN["models"][p["model"]]["cuts"] if not p["model"].startswith("jd:") else []) and len(r["data"]["config_hash"]) == 16
        if p["mode"] == "cover": assert len(r["data"]["covers_reached"]) == r["data"]["elaborated"]["covers"] and not r["data"]["covers_unreached"]
        if "64x64" in p["name"]: assert r["data"]["config_label"] == "CANDIDATE-REDUCED(W)" and r["data"]["config_hash"] == "506e7deaab1d0b3a"
    assert {a: round(v, 1) for a, v in used.items()} == dict(A8=76.5, RC=172.2, IF=30.5) and round(sum(used.values()), 1) == 279.2
    assert used["A8"] <= 300 and used["RC"] <= 1800 and used["IF"] <= 600 and sum(v["total"] for v in PLAN["allocations"].values()) == 2700
    old = {json.loads(l)["name"] for l in git("show", BASE + ":results/pe2_s3/formal_attempts.jsonl").splitlines()}; assert not old & set(res)       # no name of Stage 3 was started again

def test_documents_say_what_the_ledger_says():
    r = rd("docs/235_pe2_stage3_targeted_closure_results.md"); s = rd("docs/236_pe2_stage3_closure_dispositions_and_submission.md"); d = rd("docs/230_pe2_stage3_acceptance_review_and_targeted_closure_authorization.md")
    for e in L:
        if e["event"] == "result": assert f"| `{e['name']}` |" in r and f"| {e['cost']} |" in r, e["name"]
    for x in ("279.2 of 2,700", "**76.5 s**", "**172.2 s**", "**30.5 s**", "stay **TIMEOUT**", "IO-K OPEN", "This document proposes no unconditional acceptance", "No defect of ENG-R was found"): assert x in r, x
    for x in ("No unconditional Stage 3 acceptance is declared or proposed here", "FORMAL CLOSURE INCOMPLETE", "Q-FL", "The binding chain is not established", "Full-range W 56 converter correctness OPEN", "No independent review", "Stage 4 is not started",
              "NO RESULT — ACCOUNT BILLING REFUSAL"): assert x in s, x
    assert "STAGE 3 IMPLEMENTATION ACCEPTED WITHIN DEMONSTRATED SCOPE — FUNCTIONAL SIMULATION ACCEPTED; FORMAL CLOSURE INCOMPLETE" in d and "Do not yet treat the return-to-empty behavior as approved" in d
    q = rd("docs/233_pe2_stage3_failed_launch_semantic_question.md"); assert "NOTHING APPROVED" in q and "**Q-FL.**" in q and "it is not treated as approved" in q
    rel = rd("docs/232_pe2_stage3_source_relocation_record.md"); assert "2cd7c9f35f988603b56e39b691d8c198fa64bcf8e6f542c9c30700fdef51456c" in rel and "NOT ESTABLISHED" in rel
    assert git("rev-parse", "e7e330d:rtl/matrix/mx_stream_r.v") == git("rev-parse", LED + ":pe2/stage3/rtl/mx_stream_r.v")
    reg = rd("docs/101_pe2_inherited_obligations.md").split("\n## 21.")[1]; assert "FORMAL CLOSURE INCOMPLETE" in reg and "Stage 4 | NOT STARTED; NOT AUTHORIZED" in reg and "**OPEN, for joint resolution.**" in reg
    assert rd("docs/234_pe2_stage3_targeted_closure_preregistration.md").rstrip().endswith("| id | date | amendment | why | what was already run |\n|---|---|---|---|---|")      # no amendment
