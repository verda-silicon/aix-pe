"""Record checks of the joint contract review submission (docs/194 to docs/202): text, arithmetic and read-only git only; nothing is executed or elaborated."""
import os, re, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def rd(p):
    with open(os.path.join(ROOT, p)) as f: return f.read()
def git(*a): return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout
REG = "docs/101_pe2_inherited_obligations.md"
D = {n: rd(p) for n, p in {195: "docs/195_pe2_manager_authority_reconciliation.md", 196: "docs/196_pe2_revised_contract_clauses.md", 197: "docs/197_pe2_shared_authorization_interface_amendment.md",
                           198: "docs/198_pe2_analytical_arena_schedule.md", 199: "docs/199_pe2_aliasing_responsibility_matrix.md", 200: "docs/200_pe2_stage3_stage_contract_and_budget_proposal.md",
                           201: "docs/201_pe2_configuration_provenance_tooling_and_work_package.md", 202: "docs/202_pe2_joint_contract_review_submission.md"}.items()}

def test_register_is_append_only_and_nothing_protected_changed():
    now = rd(REG); old = git("show", "d71bea0:" + REG).rstrip("\n")
    assert now.startswith(old) and "\n## 16." in now[len(old):]
    s16 = now.split("\n## 16.")[1]
    assert "TW=10 candidate equivalence: NOT ESTABLISHED" in s16 and "NOT STARTED" in s16 and "265 of 265" in s16 and "NOT IMPLEMENTED" in s16
    out = git("diff", "--name-only", "d71bea0", "4fdbbae", "--", "rtl", "formal", "tools", "results", "model", "spec", "config").strip()
    assert out == "", out
    changed = [f for f in git("diff", "--name-only", "d71bea0", "4fdbbae").split() if f.startswith("docs/") or f.startswith("tests/")]
    assert all(re.match(r"docs/(19[4-9]|20[0-2])_|docs/101_|tests/unit/test_pe2_joint_review_record\.py$", f) for f in changed), changed      # no earlier document or test touched
    assert git("diff", "--stat", "fe81ec6", "--", "docs/171_pe2_final_targeted_formal_activity.md").strip() == ""

def test_authority_direction_is_reconciled_without_changing_ports():
    a = D[195]
    assert "**this is the selected direction.**" in a and "No management port is added, no RTL is modified" in a
    for k in ("K-1", "K-2", "K-3"): assert "**" + k + "**" in a, k
    assert "It releases no L1 region" in D[196] and "never on the ground of a PE reset alone" in D[196]
    assert "OP_SEAL = 2'd1" in rd("rtl/l1/l1_own.v") and "a_rc_op[1:0] = 2'd1" in rd("rtl/matrix_subsystem_top.sv")
    for k in ("PA-U3 r1", "PA-U4 r1", "PA-U11", "PA-U12", "PA-U13", "PA-C4 r1", "PA-C8", "PA-R14 r1", "PA-A10", "PA-A11", "PA-A12"): assert "**" + k + "**" in D[196], k
    i = D[197]
    assert "no descriptor encoding" in i and all(("| SH-%d |" % n) in i for n in range(1, 11)) and "is selected" in i

def test_schedule_and_accounting_are_the_stated_arithmetic():
    s = D[198]
    assert 512 // 4 == 128 and 2 * 512 // 4 + 512 // 4 == 384 and "**384 cycles**" in s
    assert (4 - 2) * 2 * 128 == 512 and "**512 cycles**" in s and (3 - 2) * 256 == 256 and (6 - 2) * 256 == 1024 and "1,024" in s
    assert 512 * 2 * 5 + 258 == 5378 and "5,378" in s and 512 * 2 * 6 + 258 == 6402
    assert round(54728 / 32768, 1) == 1.7 and round(120607 / 32768, 1) == 3.7
    assert "is not resolved by a deeper ring" in s and "No simulation, model run or DSE was made" in s
    assert 4 * 1024 + 256 + 2 == 4354 and "4,354 words" in D[196] and "5 to 6 authorization entries" in D[196] and "NOT a production parameter decision" in D[196]

def test_eleven_paths_each_have_the_seven_aspects():
    m = D[199]
    heads = re.findall(r"^### (AL-\d+) ", m, flags=re.M)
    assert heads == ["AL-%d" % i for i in range(1, 12)]
    for blk in re.split(r"^### AL-\d+ ", m, flags=re.M)[1:]:
        blk = blk.split("\n## ")[0]
        for aspect in ("producer guarantee", "consumer enforcement", "authorization and logical lifetimes", "transaction retirement condition", "reset and fault implications", "responsible owner", "verification obligation and deadline"):
            assert blk.count("\n| " + aspect + " |") == 1, aspect
    assert "**NOT ESTABLISHED.**" in m and "No generation width is fixed" in m

def test_stage3_contract_is_a_proposal_with_exact_budgets_and_the_work_package_is_not_implemented():
    c = D[200]
    assert "Stage 3 is NOT STARTED and remains NOT AUTHORIZED" in c and "| **D-1** | **ENG-R tied off**" in c and "**NA-K (IO-K)**" in c
    assert 44 + 44 + 44 + 24 + 20 + 4 == 180 and "| **planned** | | **180** |" in c and 180 + 45 == 225 and "**225 runs**" in c
    assert 0 + 300 + 900 + 2400 + 1800 + 600 + 900 + 300 == 7200 and "**7,200 s**" in c and 7200 + 3600 == 10800 and "**10,800 solver-seconds; maximum individual timeout 900 s**" in c
    assert "**6 runs**" in c and "AE-1" in c and "NO pass criterion" in c
    for ob in ("OB-2", "OB-8", "IO-G", "AC-76", "AC-38"): assert ob in c, ob
    assert not os.path.exists(os.path.join(ROOT, "spec", "pe2", "parameter_map.yaml"))                    # specified, not implemented
    w = D[201]
    assert "Nothing is implemented and nothing was executed" in w and all(("| ST-%d |" % n) in w for n in range(1, 10)) and all(("| WP-%d |" % n) in w for n in range(1, 7))
    assert "NO RESULT — ACCOUNT BILLING REFUSAL" in D[202]
