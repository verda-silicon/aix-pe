"""PE-2 P5 / Gate C (docs/124 to docs/130): documents only. Nothing may have been run, implemented or changed for it."""
import os, re, subprocess

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
R = lambda *p: os.path.join(ROOT, *p)
D = lambda n: " ".join(open(R("docs", n)).read().replace("\n> ", " ").split())
git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout


def test_p5_ran_nothing_and_changed_no_design_model_or_record():
    # nothing that existed at the P4.1 commit is modified or deleted (later stages ADD their own tools, harnesses and results)
    assert git("diff", "--stat", "--diff-filter=MD", "0b79a79", "--", "rtl", "model", "sim", "formal", "synth", "config", "results", "spec", "tools").strip() == ""
    assert not os.path.exists(R("rtl", "pe2")) and git("rev-parse", "--short", "pe1_5-conditional-closure^{commit}").strip() == "be36f63"


def test_statuses():
    s = D("130_pe2_gate_c_submission.md")
    assert "Stopped at Gate C" in s and "No implementation stage is authorized" in s and "Architecture A remains normative" in s
    n = D("125_pe2_conditional_numerical_architecture.md")
    assert "CONDITIONAL" in n and "An invalid product never completes successfully" in n and "does not remove the metadata-availability dependency" in n
    assert "not validated on real LLM tensors and not on RTL" in n
    assert "Nothing is decided" in D("126_architecture_decision_handoff_numerics_and_metadata.md") and "NOT EXECUTED" in D("127_real_tensor_numerical_evaluation_plan.md")
    assert "REVISION 3" in D("116_adr_kblock_numerical_contract.md")


def test_the_plan_has_nine_stages_with_budgets_that_add_up_and_gates_at_their_milestones():
    raw = open(R("docs", "129_pe2_staged_implementation_plan.md")).read()
    assert [int(x) for x in re.findall(r"^\*\*Stage (\d):", raw, re.M)] == list(range(1, 10))
    b = re.findall(r"\| proposed budgets \| simulation (\d+) runs; formal (\d+) solver-hours[^;]*; synthesis (\d+)", raw)
    assert len(b) == 9 and [sum(int(x[i]) for x in b) for i in range(3)] == [1184, 148, 34]
    assert "simulation 1,184 runs; formal 148 solver-hours; synthesis 34 runs" in raw
    p = " ".join(raw.split())
    assert "gate of stage 7" in p and "No stage is authorized" in p and "A stage is isolated only if its instantiated-module list proves it" in p
    reg = open(R("docs", "101_pe2_inherited_obligations.md")).read().split("## 8.")[1]
    assert "NOT ESTABLISHED" in reg and "No obligation is waived" in reg
