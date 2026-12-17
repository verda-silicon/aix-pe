"""PE-2 Stage 2 review follow-up (docs/149 to docs/160): the records of the targeted follow-up. Nothing is run here except the generated-document checks."""
import json, os, re, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
R = lambda *p: os.path.join(ROOT, *p)
D = lambda n: " ".join(open(R("docs", n)).read().split())
J = lambda p: [json.loads(l) for l in open(p)]
git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout
S2 = "7bacf27"                                                                                     # the Stage 2 submission


def test_the_stage_2_record_is_preserved_unchanged():
    keep = ["docs/139_pe2_stage2_preregistration.md", "docs/145_pe2_stage2_partial_release_amendment.md", "docs/146_pe2_stage2_results.md", "docs/148_pe2_stage2_review_submission.md", "results/pe2_s2/ledger.jsonl", "results/pe2_s2/plan.json",
            "results/pe2_s2/manifests", "results/pe2_s2/paths.json", "docs/138_pe1_5_docker_regression.md", "docs/144_pe1_5_docker_regression_repaired.md", "results/pe1_5_docker", "docs/87_pe1_5f3_results.md", "formal/pe2_s2", "tools/pe2_s2.py"]
    assert git("diff", "--stat", S2, "--", *keep).strip() == ""
    L = J(R("results", "pe2_s2", "ledger.jsonl")); o = {e["name"]: e["outcome"] for e in L if e["event"] == "result"}
    assert o["control_cone"] == "NOT ESTABLISHED" and o["cell_induction"] == "NOT ESTABLISHED" and o["bound56_induction"] == "NOT ESTABLISHED" and o["miter_bmc_d12"] == "TIMEOUT"
    assert len([e for e in J(R("results", "pe1_5_docker", "ledger.jsonl")) if e["event"] == "planned"]) == 3                               # no fourth Docker invocation
    d = D("149_pe2_stage2_review_decision.md")
    assert "DIFFERENTIAL BASELINE ACCEPTED; STRUCTURAL FEASIBILITY CONDITIONALLY ACCEPTED; FORMAL AND PHYSICAL OBLIGATIONS OPEN" in d and "Stage 3 is not authorized" in d


def test_stage_2_1_control_cone_was_preregistered_then_run_once():
    pre = git("show", "dc58fb1:docs/153_pe2_stage2_1_control_cone.md"); now = open(R("docs", "153_pe2_stage2_1_control_cone.md")).read()
    assert now.startswith(pre.rstrip("\n")) and "## 6. RESULT" in now and "## 6. RESULT" not in pre                                      # the result was appended to the preregistration
    assert git("diff", "--stat", "dc58fb1", "--", "tools/pe2_s21_cone.py", "tests/unit/test_pe2_s21_cone.py").strip() == ""           # the method and its tests are those preregistered
    c = json.load(open(R("results", "pe2_s21", "control_cone.json")))
    assert c["outcome"].startswith("ESTABLISHED") and c["part_S_selection_4x4"]["pass"] and all(n["pass"] and all(n["criteria"].values()) for n in c["part_N_netlists"].values()) and sorted(c["part_N_netlists"]) == ["eng16", "eng8"]
    for n in c["part_N_netlists"].values():
        assert n["w48"]["accumulator_flipflops_in_cone"] == 0 == n["w56"]["accumulator_flipflops_in_cone"] and n["w56"]["accumulator_flipflops_total"] * 6 == n["w48"]["accumulator_flipflops_total"] * 7
    d = D("153_pe2_stage2_1_control_cone.md")
    assert "remains NOT ESTABLISHED" in d and "Whole-engine functional equivalence stays NOT ESTABLISHED" in d and "0 solver runs; 0 synthesis runs" in d


def test_audit_converter_domain_plans_and_erratum_say_what_they_must():
    d = D("150_pe2_stage2_h23_induction_audit.md")
    assert "The original H2-3 criterion and its disposition (NOT MET) are not rewritten" in d and "AM-1 (proposal)" in d and "not proved against `mx_stream`" in d
    d = D("151_pe2_stage2_converter_proof_domain.md")
    assert "DIFFERENTIAL ONLY" in d and "2^48 of its 2^56" in d and "AE-1 (full legal-range W = 56 converter correctness) is NOT discharged" in d
    d = D("152_pe2_proof_decomposition_and_closure_plan.md"); assert "Nothing in it is authorized to run" in d and "none is rerun" in d
    d = D("154_pe2_t1_timing_feasibility_proposal.md")
    assert "No synthesis, static timing analysis, placement, routing or RTL optimization was run" in d and "No N4P timing or area statement" in d and "T-1 stays OPEN" in d
    p = json.load(open(R("results", "pe2_s2", "t1_cell_depth_profile.json")))
    assert p["48"][-1][:2] == [47, 103] and p["56"][-1][:2] == [55, 117]                                                               # the figures of docs/146, bit by bit
    d = D("159_docs87_erratum_1.md"); assert "docs/87 is NOT edited" in d and "271.5" in d and "**272**" in d
    assert "| `own` | regression |" in open(R("docs", "87_pe1_5f3_results.md")).read() and " 271 | yes |" in open(R("docs", "87_pe1_5f3_results.md")).read()   # the historical value stands
    from decimal import Decimal, ROUND_HALF_EVEN
    assert sum(Decimal(x) for x in "19.3 86.6 5.5 38.5 91.0 21.9 7.3 1.4".split()) == Decimal("271.5") and Decimal("271.5").quantize(Decimal(1), rounding=ROUND_HALF_EVEN) == 272


def test_architecture_obligations_are_all_carried_open_and_the_register_was_only_appended_to():
    old = git("show", S2 + ":docs/101_pe2_inherited_obligations.md"); now = open(R("docs", "101_pe2_inherited_obligations.md")).read()
    assert now.startswith(old.rstrip("\n")) and "## 10. Update at the Stage 2 review" in now[len(old.rstrip("\n")):]
    sec = now[len(old.rstrip("\n")):]
    for i in range(1, 16):
        assert f"| AE-{i} |" in sec, i
    for i in range(1, 12):
        assert f"| CF-{i} |" in sec, i
    for i in range(1, 9):
        assert f"| PR-{i} |" in sec, i
    assert "| IO-G |" in sec and "| IO-S |" in sec and "512 KiB" in sec and "1 MiB architecture target" in sec and "d6361702ab1766390dd0b243578808e42f2d5e1a" in sec
    assert not re.search(r"\| AE-\d+ \|[^\n]*\bCLOSED\b", sec)                                                                            # no obligation is closed
    d = D("158_architecture_handoff_reply_v1.md")
    assert "nothing was written to `aix-arch`" in d and "Architecture A remains normative" in d and "does NOT fire" in d and "TIMEOUT" in d


def test_cleanup_manifest_covers_the_five_entries_and_nothing_protected_was_touched():
    M = J(R("results", "storage_cleanup", "manifest.jsonl")); assert [m["entry"] for m in M] == ["A1", "A2", "A3", "A4", "A5"] and sum(m["directories"] for m in M) == 1096
    pat = re.compile(r"build/(auto_[0-9a-f]{10}|l1_unit/[^/]+|dmao_unit/[^/]+|l1_sv/[^/]+|(own|ing|agent)_unit/[^/]+)$")
    for m in M:
        for d in m["deleted"]:
            assert pat.match(d["path"]) and d["path"] not in ("build/l1_unit/stim", "build/l1_unit/stim_v2", "build/l1_unit/mut", "build/l1_sv/work"), d["path"]
    assert round(sum(m["free_after"] - m["free_before"] for m in M) / 2**30, 2) == 36.72
    c = json.load(open(R("results", "storage_cleanup", "check.json"))); assert all(e["verdict"] == "PASS" and e["links"] == 0 and e["evidence_count"] == 0 for e in c["entries"].values())
    d = D("155_storage_cleanup_manifest.md"); assert "A0" in d and "not approved for deletion and not touched" in d


def test_real_tensor_amendment_precedes_the_run_and_the_matrix_is_inside_its_limits():
    assert "binary32 AND BF16" in D("156_real_tensor_r1_preregistration_amendment.md") or "BF16 comparison (new)" in D("156_real_tensor_r1_preregistration_amendment.md")
    assert git("diff", "--stat", "818ad72", "--", "docs/156_real_tensor_r1_preregistration_amendment.md", "model/pe2/numerics_p41.py").strip() == ""
    s = R("results", "pe2_rt", "summary.json")
    if os.path.exists(s):
        s = json.load(open(s)); assert s["dot_products"] == 249856 <= 250000 and s["configurations"] == 96 and len(s["sites"]) == 16
        cap = json.load(open(R("results", "pe2_rt", "capture.json"))); assert cap["revision"] == "b968826d9c46dd6066d109eabc6255188de91218" and len(cap["sequences"]) == 8 and max(q["tokens"] for q in cap["sequences"]) <= 512
        r = subprocess.run([sys.executable, R("tools", "pe2_rt_report.py"), "--check"], capture_output=True, text=True); assert r.returncode == 0, r.stdout
