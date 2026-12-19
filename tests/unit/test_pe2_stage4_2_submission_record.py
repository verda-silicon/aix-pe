"""Record checks of the Stage 4.2 submission (docs/279, docs/281) against the ledger at the FIXED revision 0b804dc (the K reproof): pure Python, nothing is built or run."""
import json, os, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
show = lambda p, rev="0b804dc": subprocess.run(["git", "show", f"{rev}:{p}"], cwd=ROOT, capture_output=True, check=True).stdout

def test_k_reproof_on_e2():
    L = [json.loads(l) for l in show("results/pe2_s4/formal_ledger.jsonl").decode().splitlines() if l.strip()]
    res = {e["name"]: e for e in L if e["event"] == "result"}; att = [e["name"] for e in L if e["event"] == "attempt"]
    k = [n for n in att if n.startswith("e2_k_")]; assert len(k) == 8 and round(sum(res[n]["cost"] for n in k), 1) == 36.6
    for s in ("4x4k4", "16x16k128", "64x64k128"):
        for m in ("base", "ind"): assert res[f"e2_k_{m}_{s}"]["class"] == "PASS"
    assert res["e2_k_cover_4x4k4"]["class"] == "PASS" and len(res["e2_k_cover_4x4k4"]["data"]["covers_reached"]) == 6 and res["e2_k_canary_4x4k4"]["class"] == "EXPECTED_NEGATIVE"
    after = att[att.index("e2_k_base_4x4k4"):]; assert after == k                      # nothing else was executed in Stage 4.2
    assert 'REMAINDER = {"MA-1": 1959.3, "MA-2": 682.6, "MA-3": 719.5 + 320.0,' in show("tools/pe2_s4_formal.py").decode()

def test_engine_unchanged_and_plan_not_executed():
    assert subprocess.run(["git", "diff", "--quiet", "b1e0f11", "0b804dc", "--", "pe2/"], cwd=ROOT).returncode == 0
    d = open(os.path.join(ROOT, "docs/281_pe2_stage4_2_review_revised_plan_and_submission.md")).read()
    for x in ("Nothing else was run.", "Stopped for review of the revised execution plan", "**D-2. Cross-partition progress under CARB = 1.**", "| proposed | **4,895** |"): assert x in d, x
