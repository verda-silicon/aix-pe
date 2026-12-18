"""PE-2 final formal residue (docs/175 to 179): the record is what the ledger says, the budget was respected, earlier records and protected files are untouched."""
import json, os, subprocess
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
rd = lambda p: open(os.path.join(ROOT, p)).read()
L = [json.loads(l) for l in open(os.path.join(ROOT, "results/pe2_fr/ledger.jsonl"))]
P = {e["id"]: e for e in L if e["event"] == "planned"}; R = [e for e in L if e["event"] == "result"]


def test_ledger_totals_are_those_reported():
    assert len(P) == len(R) == 193 and len({e["name"] for e in R}) == 193
    assert round(sum(e["cost"] for e in R), 1) == 1053.8 <= 3600 and max(e["cost"] for e in R) == 19.0 <= 900
    out = [e["outcome"] for e in R]; assert out.count("ESTABLISHED") == 189 and out.count("CANARY FOUND (non-vacuous)") == 4
    d = rd("docs/176_pe2_final_formal_residue.md"); assert "1,053.8 of 3,600" in d and "189 ESTABLISHED, 4 canaries found" in d


def test_every_row_group_and_g0_at_64_are_in_the_ledger():
    ok = {e["name"] for e in R if e["outcome"] == "ESTABLISHED"}
    assert {"jd_part_64x64k128", "jd_g0_base_64x64k128", "jd_g0_ind_64x64k128"} <= ok
    assert all(f"jd_row{i}_{m}_64x64k128" in ok for i in range(64) for m in ("base", "ind"))
    for cfg in ("d4x4k4", "c4x4k4", "c8x8k128", "c16x16k128", "c64x64k128"):
        assert {f"{k}_{cfg}" for k in ("env", "samp", "eq_base", "eq_ind", "fwd_base", "fwd_ind", "fwd_base_rst", "fwd_ind_rst")} <= ok


def test_amendments_were_planned_after_their_record_and_the_plan_has_no_excluded_check():
    names = [P[i]["name"] for i in sorted(P)]
    assert names.index("envneg_4x4k4") == 10 and names[-1] == "refd_4x4k4"                       # FR-A1 after the ten structural checks, before any solver check; FR-A2 last
    assert not [n for n in names if "d20" in n or n.startswith(("jlc_", "s1c_", "s1inv", "f1_", "f4_", "f6_"))]
    d = rd("docs/176_pe2_final_formal_residue.md"); assert d.index("## 7a. Amendment FR-A1") < d.index("## 7b. Amendment FR-A2") < d.index("## 8. RESULTS")


def test_dispositions_are_recorded_without_overclaiming():
    reg = rd("docs/101_pe2_inherited_obligations.md"); sec = reg[reg.index("## 13."):]
    assert "CONDITIONAL COMPOSITIONAL EQUIVALENCE ESTABLISHED AT 4x4 AND 16x16 UNDER STATED ASSUMPTIONS" in sec and "Whole-engine equivalence at 64x64: NOT ESTABLISHED" in sec
    assert "SOFTWARE REFERENCE AGREEMENT ACCEPTED — WITHIN THE VALIDATED CONFIGURATIONS AND DIRECTED SEMANTIC COVERAGE" in sec and "NOT closed in its original wording" in sec
    assert "OPEN; CLOSURE PROPOSED" in sec and "NO CI RESULT — ACCOUNT BILLING REFUSAL" in sec
    assert "IO-K implementation and verification remain OPEN" in rd("docs/177_io_k_contract_requirement.md")
    sub = rd("docs/179_pe2_final_formal_residue_submission.md"); assert "NOT triggered" in sub and "Stage 3 is not started" in sub


def test_earlier_records_engine_and_contract_are_untouched():
    diff = subprocess.run(["git", "diff", "--name-only", "fe81ec6", "HEAD", "--", "rtl", "legacy", "provenance", "model", "formal/pe2_s1", "formal/pe2_s2", "formal/pe2_pd", "formal/pe2_fc", "results/pe2_s1", "results/pe2_pd", "results/pe2_fc",
                           "results/pe2_ae14", "results/pe2_ae14b", "docs/171_pe2_final_targeted_formal_activity.md", "docs/163_pe2_proof_decomposition.md", "spec"],
                          cwd=ROOT, capture_output=True, text=True).stdout.split()
    assert diff == []
    for doc in ("docs/128_pe2_implementation_contract_proposed.md", "docs/115_pe2_command_and_descriptor_interface.md"):      # the owner ordered these two PROPOSED texts revised (docs/203 item 1): the original text stays an unmodified prefix; the amendment is appended
        old = subprocess.run(["git", "show", "fe81ec6:" + doc], cwd=ROOT, capture_output=True, text=True).stdout.rstrip("\n"); now = open(os.path.join(ROOT, doc)).read()
        assert now.startswith(old) and (now.rstrip("\n") == old or now[len(old):].lstrip("\n").startswith("## AMENDMENT by the owner's decision"))
    tag = subprocess.run(["git", "rev-parse", "--short", "pe1_5-conditional-closure^{commit}"], cwd=ROOT, capture_output=True, text=True).stdout.strip(); assert tag == "be36f63"
