"""PE-2 final feasibility evidence (docs/161 to docs/169): the records. Nothing is run here."""
import json, os, re, subprocess

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
R = lambda *p: os.path.join(ROOT, *p)
D = lambda n: " ".join(open(R("docs", n)).read().split())
J = lambda p: [json.loads(l) for l in open(p)]
git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout


def test_earlier_records_and_protected_sources_are_unchanged():
    keep = ["docs/139_pe2_stage2_preregistration.md", "docs/146_pe2_stage2_results.md", "docs/150_pe2_stage2_h23_induction_audit.md", "docs/153_pe2_stage2_1_control_cone.md", "docs/156_real_tensor_r1_preregistration_amendment.md",
            "docs/157_real_tensor_r1_results.md", "docs/160_pe2_stage2_followup_submission.md", "results/pe2_s2", "results/pe2_s21", "results/pe2_rt", "results/pe1_5_docker", "model/pe2/numerics_p41.py", "rtl", "formal/pe2_s1", "formal/pe2_s2", "docs/87_pe1_5f3_results.md"]
    assert git("diff", "--stat", "a207b9a", "--", *keep).strip() == ""
    old = git("show", "a207b9a:docs/101_pe2_inherited_obligations.md"); now = open(R("docs", "101_pe2_inherited_obligations.md")).read()
    assert now.startswith(old.rstrip("\n")) and "## 11." in now[len(old.rstrip("\n")):] and "| **new: IO-K** |" in now and "CLOSED" not in now[len(old.rstrip("\n")):].split("\n## 14.")[0].replace("NOT CLOSED", "")      # sections 11 to 13 close nothing; section 14 records the closures the owner authorized in docs/180 (S1-F; the AE-14 software component)


def test_proof_decomposition_is_inside_its_budget_and_every_attempt_is_kept():
    L = J(R("results", "pe2_pd", "ledger.jsonl")); res = {(e["id"], e["key"]): e for e in L if e["event"] == "result"}; pl = [e for e in L if e["event"] == "planned"]
    assert all((e["id"], e["key"]) in res for e in pl) and len({e["name"] for e in pl}) == len(pl) == 38
    o = {e["name"]: res[(e["id"], e["key"])] for e in pl}
    assert sum(r["cost"] for r in o.values()) <= 7200 and max(r["cost"] for r in o.values()) <= 1800.5
    for n in ("jl_ind_4x4k4", "abs_exact_4x4k4", "idn_4x4k4", "inst_noninterference_4x4k4", "abs2_4x4k4", "inst2_4x4k4"):
        assert o[n]["outcome"] == "NOT ESTABLISHED", n                                              # the failed first attempts are preserved
    assert o["s1abs_bmc_d20"]["outcome"] == "TIMEOUT"
    for n in ("jl2_ind_4x4k4", "jl2_ind_rst_4x4k4", "jl2_ind_4x4k128", "jl2_ind_8x8k128", "jl2_ind_rst_8x8k128", "s1inv_ind_a1", "s1inv_ind_rst_a1", "s1inv_base_a1", "s1abs_rst_bmc_d16", "cellctl_ind",
              "idn2_4x4k4", "idn2_8x8k128", "idn2_16x16k128", "idn2_64x64k128", "abs3_4x4k4", "abs3_8x8k128", "inst3_4x4k4"):
        assert o[n]["outcome"] == "ESTABLISHED", n
    for n in ("idn2_4x4k4", "idn2_64x64k128"):
        assert o[n]["identical"] and o[n]["w48"]["signature"] == o[n]["w56"]["signature"] and o[n]["w48"]["free_cells"] == 0
    assert not any(n.startswith("miter") for n in o)                                                # the monolithic miters were not rerun
    pre = git("show", "a0e91f5:docs/163_pe2_proof_decomposition.md"); now = open(R("docs", "163_pe2_proof_decomposition.md")).read(); assert now.startswith(pre.rstrip("\n"))
    src = open(R("build", "pin_pe1_5", "rtl", "matrix", "mx_stream.v")).read() if os.path.exists(R("build", "pin_pe1_5")) else None
    if src and os.path.exists(R("build", "pe2_pd", "src", "mx_stream.v")):
        cp = open(R("build", "pe2_pd", "src", "mx_stream.v")).read().splitlines(); assert [l for l in cp if l not in src.splitlines()] == ['`include "formal/pe2_pd/mx_stream_inst.vh"']
    inst = open(R("formal", "pe2_pd", "mx_stream_inst.vh")).read(); assert not re.search(r"^\s*assign\s", inst, re.M) and not re.search(r"\bassume\s*\(", inst)      # the instrumentation drives nothing and assumes nothing
    d = D("163_pe2_proof_decomposition.md")
    for s in ("The engine does NOT enforce this", "Whole-engine equivalence is therefore still NOT ESTABLISHED", "Control preservation is not arithmetic or functional equivalence", "NO MACHINE-CHECKED EVIDENCE"):
        assert s in d, s


def test_ae14_matrix_results_and_disposition():
    L = J(R("results", "pe2_ae14", "ledger.jsonl")); res = [e for e in L if e["event"] == "result"]; pl = [e for e in L if e["event"] == "planned"]
    assert len(pl) == len(res) == 113 <= 120 and sum(1 for e in pl if e["kind"] == "r1") == 96 and sum(1 for e in pl if e["kind"] == "edge") == 16 and sum(1 for e in pl if e["kind"] == "dev") <= 8
    r1 = [e for e in res if e["kind"] == "r1"]; assert all(e["outcome"] == "AGREES" and e["n"] == e["eq32"] == e["eq16"] == 15616 and e["invalid"] == 0 for e in r1) and sum(e["n"] for e in r1) == 6 * 249856
    e = {x["name"]: x for x in res if x["kind"] == "edge"}
    assert e["E04_binary32_underflow"]["numerical_discrepancies"] == 36 and e["E03_subnormal_operands"]["numerical_discrepancies"] == 9 and e["E08_b_partition_and_order"]["outcome"] == "AGREES"
    assert all(d["variant"] == "A" and d["reference"] == "80000000" and d["pe2"] == "00000000" for n in ("E03_subnormal_operands", "E04_binary32_underflow") for d in e[n]["discrepancies"])
    assert e["E13_invalid_underestimate"]["counts"]["pe2_signals_same_condition"] == 24 and e["E14_invalid_reference_format"]["counts"]["pe2_signals_same_condition"] == 0
    ref = json.load(open(R("results", "pe2_ae14", "reference.json"))); assert ref["commit"] == "7c0ae46a54de9aa15359826a5c056bc6af00823c" and ref["files"]["model/aixv2/numerics_ref.py"]["blob"] == "05ce671f3cb435f461378dc0507c4878572a723f"
    d = D("165_ae14_reference_model_agreement.md"); assert "AE-14 is NOT closed" in d and "No sample was substituted" in d
    assert open(R("docs", "165_ae14_reference_model_agreement.md")).read().startswith(git("show", "badaf02:docs/165_ae14_reference_model_agreement.md").rstrip("\n"))


def test_t1a_counts_every_attempt_and_claims_nothing_about_the_target_technology():
    L = J(R("results", "pe2_t1a", "ledger.jsonl")); res = {e["name"]: e for e in L if e["event"] == "result"}; pl = [e for e in L if e["event"] == "planned"]
    assert len(pl) == len(res) == 20 <= 24 and sum(1 for r in res.values() if r["outcome"] == "ERROR") == 8 and sum(1 for r in res.values() if r["outcome"] == "DONE") == 12
    assert not any("w64" in n for n in res)                                                         # W = 64 / S = 32 was not executed
    for n, r in res.items():
        if r["outcome"] == "DONE":
            w = int(re.search(r"_w(\d+)_", n).group(1)); k = {"cell": 1, "eng8": 64, "eng16": 256}[n.split("_")[0]]; assert r["acc_registers"] == k * w, n
    P = json.load(open(R("results", "pe2_t1a", "paths.json"))); f = lambda n: P[n]["acc_to_acc"]["arrival_ps"]
    assert f("cell_w56_T") > f("cell_w48_T") and f("eng8_w56_T_r") > f("eng8_w48_T_r") and P["cell_w48_T"]["worst"]["start_kind"] == "input port" and P["eng16_w48_T_r"]["worst"]["endpoint"].startswith("out")
    d = D("166_pe2_t1a_mapped_timing_study.md")
    for s in ("No N4P timing or area statement follows", "T-1 stays OPEN", "W = 64 / S = 32: NOT EXECUTED", "That part of the study is STOPPED", "20 of the 24 authorized"):
        assert s in d, s
    assert open(R("docs", "166_pe2_t1a_mapped_timing_study.md")).read().startswith(git("show", "35f5a27:docs/166_pe2_t1a_mapped_timing_study.md").rstrip("\n"))
    assert "parameter S = 24" in open(R("rtl", "matrix", "mx_cell.v")).read() and "7'd24" in open(R("rtl", "matrix", "mx_cell.v")).read()


def test_dispositions_handoff_and_submission_say_what_they_must():
    d = D("162_am1_disposition_and_accepted_formal_evidence.md"); assert "H2-3 stays NOT MET" in d and "RETAINED AS AN OPEN ENGINE-LEVEL OBLIGATION" in d
    d = D("164_r1_disposition_and_candidate_comparison.md"); assert "FAILED at four sites" in d and "same observed BF16 mismatch count" in d and "optional_packages_masked" in d and "not a PASS in any reading" in d
    d = D("167_pe_working_set_and_region_granularity_handoff.md"); assert "32 to 64 KiB" in d and "is not adopted here" in d and "generation wraparound" in d.lower() and "7c0ae46a54de9aa15359826a5c056bc6af00823c" in d
    d = D("169_pe2_final_feasibility_evidence_submission.md")
    for s in ("not PASS", "Stage 3 is not started", "AE-14 is NOT closed", "NO RESULT — ACCOUNT BILLING REFUSAL", "T-1 and AC-76 stay OPEN", "Whole-engine equivalence stays NOT ESTABLISHED", "Q-b failed at four sites"):
        assert s in d, s
    assert len([e for e in J(R("results", "pe1_5_docker", "ledger.jsonl")) if e["event"] == "planned"]) == 3 and len(J(R("results", "storage_cleanup", "manifest.jsonl"))) == 5
