"""Record checks of the contract-design submission (docs/180 to docs/186): text only; nothing is executed or elaborated."""
import os, re, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def rd(p):
    with open(os.path.join(ROOT, p)) as f: return f.read()
D = {n: rd(p) for n, p in {
    180: "docs/180_pe2_final_formal_disposition_and_contract_design_release.md", 181: "docs/181_pe2_independent_static_review.md",
    182: "docs/182_pe2_final_formal_dispositions.md", 183: "docs/183_pe2_unified_contract_amendment_proposed.md",
    184: "docs/184_pe2_memory_ownership_assessment.md", 185: "docs/185_pe2_stage3_entry_gates_and_dependency_matrix.md",
    186: "docs/186_pe2_contract_design_submission.md"}.items()}

def test_review_conclusions_are_recorded_verbatim_and_not_upgraded():
    assert "NO MATERIAL DEFECT FOUND; original Stage 1 acceptance scope covered" in D[181]
    assert "the 64x64 compositional statement is NOT fully supported" in D[181]
    assert "S1-F CLOSED" in D[182] and "remain TIMEOUT" in D[182]
    assert "NOT entered in the register" in D[182]          # the 4x4 / 16x16 / 64x64 statement is not recorded
    reg = rd("docs/101_pe2_inherited_obligations.md")
    assert "## 14." in reg and "is NOT recorded" in reg.split("## 14.")[1]

def test_tag_width_erratum_matches_the_sources():
    assert re.search(r"TW: '10'", rd("spec/pe1_5/candidate_configuration.yaml"))
    assert "TW=8" in rd("tools/pe2_fc.py") and "TW=8" in rd("tools/pe2_fr.py")
    assert "Erratum E-TW" in rd("docs/176_pe2_final_formal_residue.md").rstrip().splitlines()[-1]
    assert "Erratum E-TW" not in rd("docs/171_pe2_final_targeted_formal_activity.md")      # docs/171 is kept byte-identical to its original (test_pe2_final_residue_record); its erratum is in docs/182 section 1 and docs/188

def test_amendment_is_proposed_covers_the_owners_list_and_freezes_nothing():
    a = D[183]
    assert a.startswith("# 183.") and "PROPOSED; DOCUMENTATION ONLY" in a
    for head in ("K extents", "Product lifecycle", "Reference metadata", "Operand-context ownership", "Local admission, resource reservation, backpressure",
                 "refusal, fault, abort, reset, normal retirement", "Region authorization and generation-safe reuse",
                 "Partition-local independence and shared-resource accounting", "Full-range W = 56 converter"):
        assert head in a, head
    for word in ("Missing, invalid and stale", "Late invalidation", "Numerical-quality objectives", "Not frozen by this amendment"):
        assert word in a, word
    ids = re.findall(r"^\| (PA-[A-Z]+\d+)\b", a.split("## 10.")[0], flags=re.M)
    assert len(ids) == len(set(ids)) and len(ids) > 70
    # the contract documents themselves are unchanged by this submission
    out = subprocess.run(["git", "diff", "--name-only", "fe85565", "9daae88", "--", "docs/128_pe2_implementation_contract_proposed.md", "docs/115_pe2_command_and_descriptor_interface.md",
                          "docs/125_pe2_conditional_numerical_architecture.md", "docs/60_pe1_5d_ownership_contract_proposed.md", "rtl", "formal", "tools", "results", "model", "spec"],
                         cwd=ROOT, capture_output=True, text=True).stdout.strip()
    assert out == "", out

def test_memory_assessment_counts_are_the_stated_arithmetic():
    m = D[184]
    assert (8192 - 256 - 2) // 512 == 15 and "n <= 15 K-blocks, K <= 1,920" in m
    assert (16384 - 256 - 2) // 512 == 31 and "K <= 3,968" in m
    assert 4 * 512 + 256 + 2 == 2306 and "2,306 words" in m
    assert (8192 - 768 - 256) // 256 == 28 and "K <= 3,584" in m
    assert 32768 // 128 == 256 and 256 // 4 == 64
    assert "NOT FEASIBLE: no new RTL mechanism is authorized" in m and "No alternative is selected" in m

def test_stage3_is_not_enterable_and_no_gate_moves():
    g = D[185]
    assert "Stage 3 cannot be entered today" in g and "Stage 3 is NOT authorized" in g
    for ob in ("OB-2", "OB-3", "OB-8", "AC-70", "C1, C2, C3", "IO-G", "AE-1", "AC-76", "IO-K", "AR-1", "AC-38"):
        assert ob in g, ob
    assert "entry gate of Stage 7" in g and "NO RESULT — ACCOUNT BILLING REFUSAL" in D[186]
