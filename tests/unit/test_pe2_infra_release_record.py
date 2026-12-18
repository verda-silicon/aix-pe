"""Record checks of the infrastructure release submission (docs/203 to docs/209): text, arithmetic, recorded evidence and read-only git; no tool is run here."""
import json, os, re, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def rd(p):
    with open(os.path.join(ROOT, p)) as f: return f.read()
def git(*a): return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout
REG = "docs/101_pe2_inherited_obligations.md"; BASE = "4fdbbae"

def test_nothing_protected_changed_and_amendments_are_append_only():
    out = git("diff", "--name-only", BASE, "eec92aa", "--", "rtl", "formal", "model", "spec", "config", "legacy", "provenance", "tools/vinfra.py", "tools/pe2_fc.py", "tools/pe2_fr.py", "tools/pe2_pd.py", "tools/pe2_fc_struct.py", "tools/pe2_s1.py", "tools/pe2_s2.py",
              "results/pe2_s1", "results/pe2_s2", "results/pe2_pd", "results/pe2_fc", "results/pe2_fr", "docs/60_pe1_5d_ownership_contract_proposed.md", "docs/39_l1_dma_contract_v3.md").strip()
    assert out == "", out
    for doc in ("docs/115_pe2_command_and_descriptor_interface.md", "docs/128_pe2_implementation_contract_proposed.md", "docs/112_pe2_microarchitecture_specification.md", "docs/129_pe2_staged_implementation_plan.md", REG):
        old = git("show", BASE + ":" + doc).rstrip("\n"); now = rd(doc); assert now.startswith(old) and len(now) > len(old) + 200, doc
        if doc != REG:
            assert now[len(old):].lstrip("\n").startswith("## AMENDMENT by the owner's decision docs/203 item 1"), doc
    for doc in git("diff", "--name-only", BASE, "eec92aa", "--", "docs").split():                      # the fixed range of that submission (docs/219 section 6): later documents are not this test's subject
        assert re.match(r"docs/(20[3-9]|101|112|115|128|129)_", doc), doc                                   # no other earlier document was touched
    assert git("diff", "--stat", "fe81ec6", "--", "docs/171_pe2_final_targeted_formal_activity.md").strip() == ""

def test_the_work_package_outcome_is_recorded_as_it_happened():
    att = [json.loads(l) for l in open(os.path.join(ROOT, "results", "pe2_cprov", "attempts.jsonl"))]
    passes = [a for a in att if a["kind"].startswith("project-elaboration")]
    assert len(passes) == 6 and [a["ok"] for a in passes] == [False, False, False, False, True, True] and all("proc" in a["error"] for a in passes[:4])
    dry = json.load(open(os.path.join(ROOT, "results", "pe2_cprov", "dryrun.json")))
    assert all(dry[k]["outcome"].startswith("NO READ-BACK") for k in ("tw8_4x4k4", "tw10_4x4k4", "tw10_16x16k128", "tw10_64x64k128"))
    s = dry["sim_64x64k128"]; p = s["record"]["parameters"]
    assert s["outcome"] == "REFUSED AS CANDIDATE" and (p["TW"]["value"], p["CARB"]["value"], p["NBW"]["value"]) == (10, 0, 1) and p["TW"]["status"] == "EQUAL" and p["CARB"]["status"] == p["NBW"]["status"] == "DIFFERENT UNDECLARED"
    d = rd("docs/208_pe2_provenance_work_package_evidence_and_accounting.md")
    assert "ACCEPTANCE CRITERIA NOT MET" in d and "NOT RELEASED, NOT RUN" in d and "A test design error of the implementer" in d and "A second error of the implementer" in d
    assert not os.path.exists(os.path.join(ROOT, "results", "pe2_tw10")) and "0 of the 7,200 solver-seconds" in d      # the campaign did not run
    reg = rd(REG).split("\n## 17.")[1]
    assert "ACCEPTANCE NOT MET" in reg and "TW = 10 candidate equivalence: NOT ESTABLISHED" in reg and "NOT RUN" in reg and "270 unit tests" in reg

def test_clauses_requirements_and_matrix():
    a = rd("docs/204_pe2_authority_and_shared_authorization_clauses_r2.md"); q = rd("docs/205_pe2_region_quiescence_and_reference_operand_binding.md"); m = rd("docs/206_pe2_aliasing_responsibility_matrix_r1.md")
    for k in ("PA-U3 r2", "PA-U14", "PA-U15", "PA-U16", "PA-U17", "PA-U18"): assert "**" + k + "**" in a, k
    assert "The PE owns no independent system-operation issuer" in a and "enforcement point OPEN" in a
    for k in ["RQ-%d" % i for i in range(1, 11)] + ["ROB-%d" % i for i in range(1, 9)]: assert "| **" + k + "** |" in q, k
    for t in ("**command completion**", "**local-context retirement**", "**transaction retirement**", "**region quiescence**"): assert t in q, t
    assert "the existing L1 does not enforce the complete safe-RELEASE condition" in q and "Generation checks alone therefore do not prevent stale aliasing" in q and "No universal exact-reference policy is required" in q
    rows = re.findall(r"^\| \*\*(AL-\d+)\*\* ", m, flags=re.M); assert rows == ["AL-%d" % i for i in range(1, 12)]
    for line in [l for l in m.splitlines() if l.startswith("| **AL-")]:
        assert len(line.split("|")) == 10 and "**OPEN" in line.split("|")[8], line[:40]                  # eight columns; every path open
    assert "NOT ESTABLISHED" in m

def test_stage3_revision_and_budget_arithmetic():
    c = rd("docs/207_pe2_stage3_contract_r1_reference_configuration_and_budget.md")
    assert "NOT STARTED and NOT AUTHORIZED" in c and all(("| RC-%d |" % i) in c for i in range(1, 8)) and "never counted" in c
    for case in ("**missing references**", "**duplicate writes**", "**invalid indices**", "**invalid values**", "**reset**", "**partial configuration**", "**mode changes**", "**reconfiguration**"): assert case in c, case
    assert 88 + 44 + 24 + 28 + 4 == 188 and "| **planned** | | **188** |" in c and 188 + 47 == 235 and "**235 runs**" in c
    assert 0 + 900 + 2400 + 1800 + 900 + 900 + 300 == 7200 and 7200 + 3600 == 10800 and "**10,800 solver-seconds; maximum individual timeout 900 s**" in c and "REMOVED from the Stage 3 budget" in c
    assert "| released | **nothing** |" in c and "NO RESULT — ACCOUNT BILLING REFUSAL" in rd("docs/209_pe2_infrastructure_release_submission.md")
