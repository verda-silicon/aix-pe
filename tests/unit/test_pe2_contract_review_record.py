"""Record checks of the contract design review submission (docs/187 to docs/193): text and read-only git only; nothing is executed or elaborated."""
import os, re, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def rd(p):
    with open(os.path.join(ROOT, p)) as f: return f.read()
def git(*a): return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout
REG = "docs/101_pe2_inherited_obligations.md"

def test_register_is_append_only_and_only_the_authorized_closures_appear():
    now = rd(REG); old = git("show", "9daae88:" + REG).rstrip("\n")
    assert now.startswith(old) and "\n## 15." in now[len(old):]
    a207 = git("show", "a207b9a:" + REG).rstrip("\n")
    assert "CLOSED" not in now[len(a207):].split("\n## 14.")[0].replace("NOT CLOSED", "")          # sections 11 to 13 close nothing
    for line in ("\n## 14." + now.split("\n## 14.", 1)[1]).splitlines():
        if not line.startswith("|"): continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) > 1 and "CLOSED" in cells[1].replace("NOT CLOSED", ""):
            assert cells[0].startswith("**S1-F**") or cells[0].startswith("**AE-14**"), cells[0]     # the two closures the owner authorized (docs/180, docs/187)

def test_equivalence_is_recorded_with_tw8_and_tw10_is_not_established():
    d = rd("docs/188_pe2_corrected_formal_dispositions_and_tw10_plan.md"); reg = rd(REG).split("\n## 15.")[1]
    s = "CONDITIONAL COMPOSITIONAL EQUIVALENCE ESTABLISHED AT 4x4, 16x16 AND 64x64 WITH TW=8, UNDER STATED ASSUMPTIONS AND VALIDATED DOMAINS"
    assert s in d and s in reg
    assert "TW = 10 candidate equivalence" in d and "**NOT ESTABLISHED**" in d and "NOT authorized" in d
    assert re.search(r"TW: '10'", rd("spec/pe1_5/candidate_configuration.yaml")) and "parameter TW = 8" in rd("rtl/matrix/mx_stream.v")
    assert "13 structural" in d and "= 21, against 193" in d
    assert "no independent human review" in reg.lower() and "toolchain" in reg

def test_nothing_is_selected_and_nothing_protected_changed():
    a = rd("docs/190_pe2_contract_alternatives_and_consequences.md")
    assert "Nothing is selected: no manager port is chosen" in a
    for k in ("MP-1", "MP-2", "MP-3", "MP-4", "MC-1", "MC-3", "RS-1", "RS-3", "CI-1", "CI-4", "RL-1", "RL-4"): assert k in a, k
    for w in ("authority", "atomicity", "ordering", "arbitration", "progress dependencies", "verification impact"): assert "**" + w + "**" in a, w
    assert "OP_SEAL = 2'd1" in rd("rtl/l1/l1_own.v") and "a_rc_op[1:0] = 2'd1" in rd("rtl/matrix_subsystem_top.sv")     # the reading docs/190 section 0 rests on
    out = git("diff", "--name-only", "9daae88", "d71bea0", "--", "rtl", "formal", "tools", "results", "model", "spec", "config", "tests/unit/test_pe2_final_feasibility.py",
              "docs/128_pe2_implementation_contract_proposed.md", "docs/115_pe2_command_and_descriptor_interface.md", "docs/60_pe1_5d_ownership_contract_proposed.md").strip()
    assert out == "", out

def test_arena_arithmetic_is_the_stated_arithmetic():
    m = rd("docs/191_pe2_reusable_arena_contract_assessment.md")
    w = lambda n, r: 512 * n * r + 256 + 2
    assert w(2, 4) == 4354 and "4,354" in m and w(4, 3) == 6402 and "6,402" in m and w(1, 5) == 2818 and "2,818" in m and w(4, 4) > 8192
    assert (8192 - 258) // 512 == 15 and "n r <= 15" in m
    assert 2 * 512 * 2 * 3 + 2 * 258 == 6660 and "6,660" in m and (8192 - 516) // 1024 == 7
    assert 256 // (2 * 4) == 32 and "NOT ESTABLISHED" in m and "one path of eleven" in m and m.count("| AL-") == 11
    assert "are not increased" in m and "no manager port is selected" in m

def test_readiness_separates_prerequisites_from_deliverables():
    g = rd("docs/192_pe2_stage3_readiness_matrix_updated.md")
    assert "circular gate" in g and "| **D-1** |" in g and "No Stage 3 implementation is authorized" in g
    pre = g.split("## 2.")[1].split("## 3.")[0]
    assert "ENG-R" not in pre                                                           # no prerequisite requires the Stage 3 deliverable to exist
    assert pre.count("**NOT MET") == 3 and "NAMED legal-K harness assumption" in pre
    for ob in ("OB-2", "OB-8", "IO-G", "AE-1", "AC-76", "AR-1", "AC-38"): assert ob in g, ob
    p = rd("docs/189_pe2_configuration_provenance_requirement.md")
    for k in ("CP-1", "CP-2", "CP-3", "CP-4", "CP-5"): assert "**" + k in p, k
