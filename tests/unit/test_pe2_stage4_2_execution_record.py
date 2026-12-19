"""Record of the Stage 4.2 execution submission (docs/284) at the fixed revision 7d9f8bc: the ledger's Stage 4.2 accounting and classes, E2 unchanged, nothing merged."""
import json, subprocess, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REV = "7d9f8bc"
show = lambda p: subprocess.run(["git", "show", f"{REV}:{p}"], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def test_stage42_accounting():
    L = [json.loads(l) for l in show("results/pe2_s4/formal_ledger.jsonl").splitlines()]
    res = {e["name"]: e for e in L if e["event"] == "result"}; att = [e["name"] for e in L if e["event"] == "attempt" and e["name"].startswith("s42_")]
    cls = {}
    for n in att: cls[res[n]["class"]] = cls.get(res[n]["class"], 0) + 1
    assert len(att) == 62 and cls == {"PASS": 32, "EXPECTED_NEGATIVE": 12, "VACUOUS": 1, "DUT_FAILURE": 4, "TIMEOUT": 12, "INFRA_FAILURE": 1}
    assert round(sum(res[n]["cost"] for n in att), 1) == 993.9
    assert all(res[n]["cost"] <= 300 for n in att)
    assert not any(n.startswith("s42_m5h3") for n in att)          # amendment 13 was not run


def test_established_lines():
    L = [json.loads(l) for l in show("results/pe2_s4/formal_ledger.jsonl").splitlines()]
    res = {e["name"]: e["class"] for e in L if e["event"] == "result"}
    for s in ("4x4k4", "16x16k128", "64x64k128"):
        assert res[f"s42_dr_base_{s}"] == res[f"s42_dr_ind_{s}"] == "PASS"
    assert res["s42_m6a_ind_64x64k128"] == "PASS" and res["s42_m6a_canary_4x4k4"] == "EXPECTED_NEGATIVE"
    assert res["s42_cell_bmc__r2"] == res["s42_cell_cover__r2"] == "PASS"


def test_e2_unchanged_and_doc():
    assert subprocess.run(["git", "diff", "--quiet", "b1e0f11", REV, "--", "pe2/stage4/rtl/mx_stream_p.v"], cwd=ROOT).returncode == 0
    d = show("docs/284_pe2_stage4_2_execution_results_and_acceptance_submission.md")
    assert "Stopped for acceptance review" in d and "No functional counterexample on E2 was found" in d and "M-5: MANDATORY OPEN" in d and "M-11: MANDATORY OPEN" in d
