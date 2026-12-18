"""Record checks of the final Stage 3 readiness package (docs/220 to docs/223): text, arithmetic and read-only git; no tool is run here."""
import os, re, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def rd(p):
    with open(os.path.join(ROOT, p)) as f: return f.read()
def git(*a): return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout
REG = "docs/101_pe2_inherited_obligations.md"; BASE = "85e63ed"

def test_documentation_only_round_changed_no_design_tool_result_or_earlier_document():
    assert git("diff", "--name-only", BASE, "d315f5d", "--", "rtl", "formal", "model", "spec", "config", "legacy", "provenance", "tools", "results").strip() == ""
    for f in git("diff", "--name-only", BASE, "d315f5d", "--", "docs", "tests", "README.md").split():                # new documents are numbered 220 and up; the register is append-only; one new test file
        assert re.match(r"docs/(2[2-9]\d|[3-9]\d\d|101)_", f) or f in ("README.md", "tests/unit/test_pe2_stage3_readiness_record.py") or re.match(r"tests/unit/test_pe2_\w+_record\.py$", f), f
    assert git("diff", "--name-only", BASE, "d315f5d", "--", "tests/unit/test_cprov.py", "tests/unit/test_pe2_provenance_completion_record.py", "tests/unit/test_pe2_infra_release_record.py").strip() == ""
    old = git("show", BASE + ":" + REG).rstrip("\n"); assert rd(REG).startswith(old) and "\n## 19." in rd(REG)[len(old):]
    assert git("rev-parse", "pe1_5-conditional-closure^{commit}").strip().startswith("be36f63")

def test_clarification_cc1_agrees_with_the_sources_and_the_recorded_read_back():
    import json, math
    d = rd("docs/221_pe2_configuration_clarification_cc1_and_campaign_records.md"); f = lambda x: max(1, math.ceil(math.log2(x))) + 1
    assert (f(64), f(64), f(128)) == (7, 7, 8) and "| **actual resolved build value, candidate size** (R = 64, C = 64, KMAX = 128) | **7** | **7** | **8** |" in d and "| **literal default** | 4 | 4 | 5 |" in d
    top = rd("rtl/matrix_subsystem_top.sv"); eng = rd("rtl/matrix/mx_stream.v"); gen = rd("tools/gen_params.py"); cand = rd("spec/pe1_5/candidate_configuration.yaml")
    assert "parameter RW = 4, parameter CW = 4, parameter KW = 5" in top and "parameter RW = 4, parameter CW = 4, parameter KW = 5" in eng
    assert 'RW=_log2(g["R"]) + 1, CW=_log2(g["C"]) + 1, KW=_log2(g["KMAX"]) + 1' in gen and "return max(1, math.ceil(math.log2(x)))" in gen and "RW: '4'" in cand and "KW: '5'" in cand
    p = json.load(open(os.path.join(ROOT, "results/pe2_cprov/dryrun_r2.json")))["runs"]["r2_cand_64x64k128"]["modules"]["mx_stream"]["record"]["parameters"]; assert (p["RW"]["value"], p["CW"]["value"], p["KW"]["value"]) == (7, 7, 8)
    for s in ("version CC-1", "It is hereby declared", "The cause is NOT determined", "It does not witness a FULL-mode job of more than 32 rows", "essential acceptance checks are ordered before supporting checks", "UNDER THE RESOLVED CANDIDATE ISOLATED-ENGINE PARAMETERS", "7,158.7"): assert s in d, s
    assert round(7200 - 41.3, 1) == 7158.7

def test_direction_delta_and_readiness_package():
    d = rd("docs/222_pe2_contract_direction_delta_after_docs220.md")
    for k in ("AV-3 r1", "AV-13", "AV-14", "AV-15", "AV-4 r1", "AV-9 r1", "SR-0", "SR-1 safe-release invariant", "SR-2 safe-identity-reuse invariant"): assert "| **" + k + "** |" in d, k
    for s in ("no synchronous QUERY per command is required", "AL-1 to AL-11 OPEN", "architectural tensor identity", "content version", "operand-view identity", "physical authorization identity", "No full global tensor identifier is required in every PE command", "ATOMIC REFUSAL", "N-R1", "N-R2", "N-R3", "no bench execution or modification"): assert s in d, s
    sel = re.search(r"\| the reconciled selection \| (.*) \|", d).group(1).replace("`", "").split(", "); old = re.search(r"\| proposed \| (.*) \|", rd("docs/218_pe2_stage3_dual_baseline_matrix_reference_configuration_r2_and_budget.md")).group(1).replace("`", "").split(", ")
    assert len(sel) == 14 == len(set(sel)) and set(old) - set(sel) == {"s16_split_shared"} and set(sel) - set(old) == {"reset_mid_run"}
    import json
    ids = {w["id"] for w in json.load(open(os.path.join(ROOT, "results/pe2_s1/plan.json")))["simulation"]} | {"s64_stream_full", "s64_split_shared"}; assert set(sel) <= ids | set(old)
    r = rd("docs/223_pe2_stage3_final_readiness_package.md")
    for k in ["U-N%d" % i for i in range(1, 7)] + ["U-C%d" % i for i in range(1, 8)] + ["U-S%d" % i for i in range(1, 5)]: assert "| **" + k + "** |" in r, k
    for s in ("NOT STARTED and NOT AUTHORIZED", "NO RESULT — ACCOUNT BILLING REFUSAL", "300 passed", "it was therefore NOT run in this round".replace("it", "It", 1), "P-1, P-2 (with P-3), P-5 NOT MET", "@@"): assert (s in r) == (s != "@@"), s
    reg = rd(REG).split("\n## 19.")[1]; assert "COMPLETE (owner)" in reg and "CONFIRMED BY THE OWNER" in reg and "NOT STARTED; NOT AUTHORIZED" in reg and "every path open" in reg
