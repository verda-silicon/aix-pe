"""Record checks of the provenance completion and contract review submission (docs/210 to docs/219): text, arithmetic, recorded evidence and read-only git; no tool is run here.
Scope checks against earlier states use FIXED revisions or open-ended patterns, so that later submissions do not break this file."""
import json, os, re, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def rd(p):
    with open(os.path.join(ROOT, p)) as f: return f.read()
def git(*a): return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout
def jl(p): return [json.loads(l) for l in open(os.path.join(ROOT, p))]
REG = "docs/101_pe2_inherited_obligations.md"; BASE = "eec92aa"

def test_nothing_protected_changed_since_the_previous_submission():
    out = git("diff", "--name-only", BASE, "85e63ed", "--", "rtl", "formal", "model", "spec", "config", "legacy", "provenance", "tools/vinfra.py", "tools/pe2_fc.py", "tools/pe2_fr.py", "tools/pe2_pd.py", "tools/pe2_fc_struct.py", "tools/pe2_pd_struct.py",
              "tools/pe2_s1.py", "tools/pe2_s2.py", "results/pe2_s1", "results/pe2_s2", "results/pe2_pd", "results/pe2_fc", "results/pe2_fr", "results/pe2_cprov/attempts.jsonl", "results/pe2_cprov/dryrun.json",
              "results/pe2_cprov/pass_sim_8x8k16.json", "results/pe2_cprov/pass_sim_64x64k128.json", "docs/60_pe1_5d_ownership_contract_proposed.md", "docs/39_l1_dma_contract_v3.md").strip()
    assert out == "", out
    for doc in git("diff", "--name-only", BASE, "85e63ed", "--", "docs").split():                                      # earlier documents: only the register (append-only) may differ; new documents are numbered 210 and up
        assert re.match(r"docs/(2[1-9]\d|[3-9]\d\d|101)_", doc), doc
    old = git("show", BASE + ":" + REG).rstrip("\n"); assert rd(REG).startswith(old) and "\n## 18." in rd(REG)[len(old):]
    assert git("rev-parse", "pe1_5-conditional-closure^{commit}").strip().startswith("be36f63")

def test_the_ten_passes_and_the_acceptance_of_the_work_package():
    a1 = jl("results/pe2_cprov/attempts.jsonl"); a2 = jl("results/pe2_cprov/attempts_r2.jsonl")
    assert [a["ok"] for a in a1] == [False] * 4 + [True] * 2 and [a["ok"] for a in a2] == [True] * 4 and [a["number"] for a in a2] == [7, 8, 9, 10] and all(a["kind"] == "project-elaboration-yosys" for a in a2)
    exp = json.load(open(os.path.join(ROOT, "results/pe2_cprov/expect_r2.json"))); dry = json.load(open(os.path.join(ROOT, "results/pe2_cprov/dryrun_r2.json")))["runs"]
    assert git("log", "--format=%h", "--diff-filter=A", "--", "results/pe2_cprov/expect_r2.json").strip() != git("log", "--format=%h", "--diff-filter=A", "--", "results/pe2_cprov/attempts_r2.jsonl").strip()      # expectations committed BEFORE the passes
    neg = dry["r2_tw8_4x4k4"]["modules"]["mx_stream"]; assert neg["outcome"] == "REFUSED" and len(neg["reasons"]) == 1 and "mx_stream.TW: elaborated 8" in neg["reasons"][0] and "candidate 10" in neg["reasons"][0] and neg["label"] != "CANDIDATE"
    full = dry["r2_cand_64x64k128"]["modules"]["mx_stream"]; p = full["record"]["parameters"]
    assert full["outcome"] == "ACCEPTED" and full["label"] == "CANDIDATE" and len(p) == 17 and all(v["status"] == "EQUAL" for v in p.values()) and (p["TW"]["value"], p["CARB"]["value"], p["NBW"]["value"]) == (10, 1, 2)
    for n, e in exp["expect"].items():
        assert dry[n]["as_expected"] and dry[n]["modules"]["mx_stream"]["outcome"] == e["outcome"] and dry[n]["modules"]["mx_cell"]["label"] == dry[n]["modules"]["win2f32"]["label"] == "CANDIDATE", n
    d = rd("docs/211_pe2_provenance_completion_results_and_accounting.md")
    assert "ACCEPTANCE CRITERIA MET" in d and "10 of 10" in d and "they were NOT run again: no toy solver budget is released" in d and "The candidate file's own description of these three entries is inaccurate" in d
    for n in exp["passes"]:
        m = dry[n]["modules"]["mx_stream"]; assert f"`{n}`" in d and m["config_hash"] in d and m["label"] in d, n

def test_evidence_scope_matrix_and_contract_documents():
    m = rd("docs/213_pe2_corrected_evidence_scope_matrix.md")
    for s in ("**historical simulation (H)** | 10 | **0** | **1**", "**historical formal (F8)** | **8** | 1 | 2", "**candidate (C)** | 10 | 1 | 2", "**NONE EXISTS.**", "CLOSED within that scope; not reopened", "WITH TW=8", "@@" ):
        assert (s in m) == (s != "@@"), s
    a = rd("docs/215_pe2_admission_enforcement_and_pe_reports.md")
    for k in ["AV-%d" % i for i in range(1, 13)] + ["PR-1", "PR-2", "PR-3", "PR-3a", "PR-3b", "PR-3c", "PR-3d", "PR-3e"]: assert "**" + k + "**" in a, k
    for r in ("DEMAND", "READINESS", "CONSUMPTION COMPLETION", "OUTPUT READINESS", "LOCAL-CONTEXT RETIREMENT", "SCOPED PORT-FLUSH COMPLETION", "FAULT", "ABORT"): assert "| **" + r + "** |" in a, r
    assert "an issuer attestation alone does not establish a locally checkable condition" in a and "No port is added by this document" in a and "global region quiescence" in a
    q = rd("docs/216_pe2_safe_release_enforcement_alternatives.md")
    for s in ("**Q1**", "**Q2**", "**Q3**", "S-STORE: safe storage release", "S-ID: safe finite-generation identity reuse", "V-Q2-1", "V-Q2-6", "remains the minimum candidate", "Every aliasing path of docs/206 (AL-1 to AL-11) remains OPEN", "Nothing is selected"): assert s in q, s
    b = rd("docs/217_pe2_reference_operand_binding_consumer_requirements.md")
    for k in ("RC-M1", "RC-M2", "RC-A1", "RC-A2", "RC-A3", "RC-S1", "RC-L1", "RC-L2", "RC-L3", "RC-L4", "RC-L5", "RC-X1", "RC-X2"): assert "| **" + k + "** |" in b, k
    for s in ("**mathematical validity**", "**association validity**", "**lifetime validity**", "**operand identity**", "**version**", "**shape**", "**reference coverage**", "**captured state**", "**arena reuse**", "**late invalidation**", "`b8954259`", "does not rescan operands", "No universal exact-reference policy"): assert s in b, s

def test_stage3_matrix_and_budget_arithmetic():
    c = rd("docs/218_pe2_stage3_dual_baseline_matrix_reference_configuration_r2_and_budget.md")
    assert "NOT STARTED and NOT AUTHORIZED" in c and "**Baseline H** (historical)" in c and "**Baseline C** (candidate)" in c and "no timing comparison at all" in c
    runs = [int(x) for x in re.findall(r"^\| S-[A-Z0-9]+ \|.*\| (\d+) \|$", c, flags=re.M)]; assert runs == [44, 16, 28, 14, 30, 24, 28, 4] and sum(runs) == 188 and 188 + 47 == 235 and "| **planned** | | | | | | **188** |" in c and "**235 runs**" in c
    assert len(re.search(r"\| proposed \| (.*) \|", c).group(1).split(", ")) == 14
    planned = [int(x.replace(",", "")) for x in re.findall(r"^\| F-[1-6] \|.*\| \*\*([\d,]+) s\*\*.*\|.*\|$", c, flags=re.M)]; cont = [int(x.replace(",", "")) for x in re.findall(r"^\| F-[1-6] \|.*\| \*\*([\d,]+) s:?\*\*[^|]*\|$", c, flags=re.M)]
    assert sum(planned) == 6000 and sum(cont) == 3900 and 6000 + 3900 == 9900 and "**9,900 solver-seconds; maximum individual timeout 900 s**" in c and "Neither is transferred" in c and "| released | **nothing** | | | |" in c
    for s in ("an invalid write must not establish a valid entry", "| **abort** |", "| RC-8 |", "| RC-9 |", "complete, legal and COMMITTED"): assert s in c, s

def test_the_campaign_was_preregistered_executed_once_and_is_reported_as_recorded():
    import sys; sys.path[:0] = [os.path.join(ROOT, "tools")]
    import cprov as CP
    L = jl("results/pe2_cc/ledger.jsonl"); pl = {e["id"]: e for e in L if e["event"] == "planned"}; rs = [e for e in L if e["event"] == "result"]; plan = json.load(open(os.path.join(ROOT, "results/pe2_cc/plan.json")))
    names = [e["name"] for e in rs]; assert len(names) == 21 == len(set(names)) and sorted(names) == sorted(plan["order"]) and [a["name"] for a in jl("results/pe2_cc/attempts.jsonl")] == names
    st = [e for e in rs if pl[e["id"]]["mode"] == "structural"]; so = [e for e in rs if pl[e["id"]]["mode"] != "structural"]; assert len(st) == 13 and len(so) == 8
    want = lambda n: "CANARY FOUND (non-vacuous)" if n in ("idnc10neg_4x4k4", "fwd10_canary") else "ESTABLISHED"
    assert all(e["outcome"] == want(e["name"]) for e in rs) and all(e["cost"] == 0 for e in st)
    tot = round(sum(e["cost"] for e in so), 1); assert tot == 41.3 and max(e["cost"] for e in so) <= 900 and tot <= 7200
    for e in rs:                                                                                           # provenance in every planned line; the 64 x 64 engine models are the candidate configuration
        p = pl[e["id"]]; assert re.fullmatch(r"[0-9a-f]{16}", p["config_hash"]) and p["tool_version"] == "cprov-1.2" and p["configurations"], e["name"]
        for c in p["configurations"]:
            if c["module"] == "mx_stream" and not c["not_equal"]:
                v = c["values"]; assert (v["TW"], v["CARB"], v["NBW"], v["R"], v["C"], v["KMAX"], v["NC"], v["NCB"], v["AW"], v["NAW"], v["SW"], v["S"], v["PART"]) == (10, 1, 2, 64, 64, 128, 2, 1, 128, 1, 1, 24, 1)
            assert all(s == "DIFFERENT BY DECLARATION" for s in c["not_equal"].values())
        if p["mode"] != "structural": assert p["config_label"] == "CANDIDATE" and re.fullmatch(r"[0-9a-f]{64}", p["model_sha256"])
    neg = [e for e in rs if e["name"] == "idnc10neg_4x4k4"][0]; assert len(neg["provenance_refusal_of_the_undeclared_side"]["reasons"]) == 1 and not neg["structurally_identical"]
    for e in rs:
        if e["name"].startswith("twi_"): assert e["identical"] and e["tag_path_in_the_cone_new"] == [] and e["properties"][0] == e["properties_expected"]
    pre = git("log", "--format=%H", "--diff-filter=A", "--", "docs/212_pe2_full_candidate_formal_campaign_preregistration.md").strip(); led = git("log", "--format=%H", "--diff-filter=A", "--", "results/pe2_cc/ledger.jsonl").strip()
    assert pre and led and pre != led and git("merge-base", "--is-ancestor", pre, led) == "" and subprocess.run(["git", "merge-base", "--is-ancestor", pre, led], cwd=ROOT).returncode == 0      # preregistration committed before any result
    d = rd("docs/214_pe2_full_candidate_formal_campaign_results.md"); assert CP.doc_check(d, L) == [] and len(re.findall(r"^\| `[a-z0-9_]+` \|", d, flags=re.M)) == 21
    for s in ("41.3 of 7,200 seconds", "for the owner's confirmation", "**IO-K: OPEN, assumed, not discharged**", "candidate SIMULATION coverage: none exists", "Architecture B persistent-accumulation correctness", "The cause was not determined", "it does not witness a FULL-mode job of more than 32 rows"): assert s in d, s
    reg = rd(REG).split("\n## 18.")[1]; assert "ACCEPTANCE CRITERIA MET" in reg and "21 of 21" in reg and "NONE EXISTS" in reg and "9,900" in reg and "NOT STARTED; NOT AUTHORIZED" in reg
    s = rd("docs/219_pe2_provenance_completion_submission.md"); assert "NO RESULT — ACCOUNT BILLING REFUSAL" in s and "the ordering was a poor choice of mine" in s and "284 passed and one skipped" in s
