"""PE-2 P4 (docs/111 to docs/117): a specification on paper. Nothing may have been run, implemented or changed for it."""
import os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
R = lambda *p: os.path.join(ROOT, *p)
D = lambda n: " ".join(open(R("docs", n)).read().replace("\n> ", " ").split())
RAW = lambda n: open(R("docs", n)).read()
git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout


def test_p4_ran_nothing_and_changed_no_design_or_record():
    assert not os.path.exists(R("rtl", "pe2"))
    # nothing that existed at Gate B is modified or deleted (P4.1 ADDS its own model files and results, separately versioned)
    assert git("diff", "--stat", "--diff-filter=MD", "c2b9d05", "--", "rtl", "model", "sim", "formal", "synth", "config", "results", "spec").strip() == ""
    assert git("diff", "--stat", "pe1_5-conditional-closure", "--", "rtl").strip() == ""                                              # the engine and PE-1.5 RTL are the pin's
    assert git("rev-parse", "--short", "pe1_5-conditional-closure^{commit}").strip() == "be36f63"


def test_tables_of_the_numerics_document_are_the_closed_forms():
    sys.path.insert(0, R("tools"))
    import pe2_p4_tables as T
    d = RAW("113_pe2_accumulator_numerics_and_metadata.md")
    assert T.numerics() in d and T.occupancy() in d


def test_status_and_conditions_are_stated():
    assert "CONDITIONAL" in D("113_pe2_accumulator_numerics_and_metadata.md") and "NOT FROZEN" in D("113_pe2_accumulator_numerics_and_metadata.md")
    assert "No engine RTL was modified" in D("114_pe2_engine_interface_refinements.md")
    assert "not RTL validated" in D("112_pe2_microarchitecture_specification.md") and "NOT VALIDATED" in D("112_pe2_microarchitecture_specification.md")
    a = D("116_adr_kblock_numerical_contract.md")
    assert "Nothing is decided and nothing is changed" in a and "Blocks are combined in binary32" in a
    assert "REVISION 2" in a and "A REMAINS the normative baseline" in a
    s = D("117_pe2_p4_submission.md")
    assert "Stopped at the P4 review" in s and "P5 is not started and not authorized" in s
    reg = D("101_pe2_inherited_obligations.md")
    assert "## 6. Update at the P4 review" in reg and "NOT ESTABLISHED" in reg.split("## 6.")[1] and "PARTIALLY SATISFIED" in reg.split("## 6.")[1]
