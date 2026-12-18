"""PE-2 targeted closure (docs/170 to docs/174): the records. Nothing is run here."""
import json, os, re, subprocess

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
R = lambda *p: os.path.join(ROOT, *p)
D = lambda n: " ".join(open(R("docs", n)).read().split())
J = lambda p: [json.loads(l) for l in open(p)]
git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout


def test_earlier_records_models_and_sources_are_unchanged():
    keep = ["docs/163_pe2_proof_decomposition.md", "docs/165_ae14_reference_model_agreement.md", "docs/166_pe2_t1a_mapped_timing_study.md", "docs/167_pe_working_set_and_region_granularity_handoff.md", "docs/169_pe2_final_feasibility_evidence_submission.md",
            "results/pe2_pd", "results/pe2_ae14", "results/pe2_t1a", "results/pe2_rt", "results/pe2_s2", "model/pe2/numerics_p41.py", "rtl", "formal/pe2_pd", "formal/pe2_s1", "formal/pe2_s2", "tools/pe2_pd_struct.py", "tools/pe2_t1a.py"]
    assert git("diff", "--stat", "65e5e26", "--", *keep).strip() == ""
    old = git("show", "65e5e26:docs/101_pe2_inherited_obligations.md"); now = open(R("docs", "101_pe2_inherited_obligations.md")).read()
    assert now.startswith(old.rstrip("\n")) and "## 12." in now[len(old.rstrip("\n")):] and "PROXY-LEVEL STRUCTURAL AND TIMING FEASIBILITY SUPPORTED — TARGET-TECHNOLOGY FEASIBILITY OPEN" in now
    assert "7'd24" in open(R("rtl", "matrix", "mx_cell.v")).read()                                   # the cell was not parameterized


def test_final_formal_activity_budget_results_and_preserved_failures():
    L = J(R("results", "pe2_fc", "ledger.jsonl")); res = {(e["id"], e["key"]): e for e in L if e["event"] == "result"}; pl = [e for e in L if e["event"] == "planned"]
    assert all((e["id"], e["key"]) in res for e in pl) and len({e["name"] for e in pl}) == len(pl) == 42
    o = {e["name"]: res[(e["id"], e["key"])] for e in pl}
    assert sum(r["cost"] for r in o.values()) <= 3600 and max(r["cost"] for r in o.values()) <= 900.5
    assert o["xc_4x4k4"]["outcome"] == "NOT ESTABLISHED" and o["ghost_4x4k4"]["outcome"] == "NOT ESTABLISHED" and o["jlc_ind_64x64k128"]["outcome"] == "TIMEOUT"
    assert o["ghost_4x4k4"]["ghost_register_bits_compared"] == 87 and not o["ghost_4x4k4"]["ghost_registers_that_differ"] and sum(1 for v in o["ghost_4x4k4"]["assertion_conditions_identical"].values() if v) == 12
    for t in ("4x4k4", "8x8k128", "16x16k128", "64x64k128"):
        for k in ("ref", "idnc", "xc2", "s1c_base", "s1c_ind", "s1c_ind_rst"):
            assert o[f"{k}_{t}"]["outcome"] == "ESTABLISHED", (k, t)
        assert o[f"xc2_{t}"]["interconnect_identical"] and o[f"xc2_{t}"]["readout_per_bit_function_identical_at_both_widths"] and o[f"ref_{t}"]["concrete_equals_abstraction"]
    assert o["xc2_64x64k128"]["cells"] == 4096 and o["xc2_64x64k128"]["converters"] == 64
    for n in ("cellrst_ind", "b56rst_ind", "jlc_ind_4x4k4", "jlc_ind_16x16k128", "jlc_ind_rst_16x16k128", "jlc_base_64x64k128"):
        assert o[n]["outcome"] == "ESTABLISHED", n
    assert not any("miter" in n or "d20" in n for n in o)
    p = json.load(open(R("results", "pe2_fc", "plan.json"))); assert p["candidate_engine_parameters"] == dict(NC=2, NCB=1, CARB=1, NBW=2, TW=8)
    y = open(R("spec", "pe1_5", "candidate_configuration.yaml")).read(); assert re.search(r"^\s+CARB: 1\b", y, re.M) and re.search(r"^\s+NCB: 1\b", y, re.M) and re.search(r"^\s+BWR: 2\b", y, re.M)
    now = open(R("docs", "171_pe2_final_targeted_formal_activity.md")).read(); assert now.startswith(git("show", "b6ebd56:docs/171_pe2_final_targeted_formal_activity.md").rstrip("\n"))
    d = D("171_pe2_final_targeted_formal_activity.md")
    for s in ("Whole-engine equivalence W = 48 / W = 56 remains NOT ESTABLISHED as a disposition", "This document does not close the Stage 1 formal obligation", "NOT established at the candidate's size", "Assuming them does not discharge IO-K"):
        assert s in d, s
    a = open(R("formal", "pe2_s2", "cell_eq.sv")).read().splitlines(); b = open(R("formal", "pe2_fc", "cell_eq_rst.sv")).read().splitlines()
    assert len([l for l in b if l not in a]) == 3 and len([l for l in a if l not in b]) == 2       # the harness with the reset assumption changed (one added header line; module name and assumption replaced)


def test_ae14_corrections_keep_the_old_model_and_agree_everywhere():
    L = J(R("results", "pe2_ae14b", "ledger.jsonl")); res = [e for e in L if e["event"] == "result"]
    assert len(res) == 20 <= 24 and all(e["outcome"] == "AGREES" for e in res) and sum(1 for e in res if e["kind"] == "compat") == 2 and sum(1 for e in res if e["kind"] == "reg") == 17
    reg = [e for e in res if e["kind"] == "reg" and "products" in e["counts"]]
    assert sum(e["counts"]["products"] for e in reg) == sum(e["counts"]["outcomes_equal"] for e in reg) == 1350 and sum(e["counts"]["n2_gives_a_result_where_reference_has_none"] for e in reg) == 0
    assert sum(e["counts"]["elements"] for e in reg) == sum(e["counts"]["eq32"] for e in reg) == sum(e["counts"]["eq16"] for e in reg) == 6265 and sum(e["counts"]["invalid_products"] for e in reg) == 79
    r17 = [e for e in res if e["name"].startswith("R17")][0]["counts"]; assert r17["n2_equals_oracle"] == r17["zero_results"] == 60 and r17["n1_equals_oracle"] == 27
    src = open(R("model", "pe2", "numerics_n2.py")).read(); assert 'VERSION = "pe2-n2.0"' in src and "aixv2" not in src and "numerics_ref" not in src        # the PE's own model: it does not call the reference
    d = D("173_ae14_model_corrections.md"); assert "AE-14 is not closed by this document" in d and "Semantic outcomes, not hardware encodings" in d
    assert open(R("docs", "173_ae14_model_corrections.md")).read().startswith(git("show", "90eb288:docs/173_ae14_model_corrections.md").rstrip("\n"))


def test_io_k_proposal_and_submission_say_what_they_must():
    d = D("172_io_k_contract_proposal.md")
    for s in ("IO-K stays OPEN", "an assumption is not evidence", "K-1 no successful result from an illegal K extent", "It does not compare `k` with KMAX", "KPRODUCT_MAX", "no status encoding"):
        assert s in d, s
    d = D("174_pe2_targeted_closure_submission.md")
    for s in ("not PASS", "Stage 3 is not started", "Whole-engine equivalence remains NOT ESTABLISHED", "The Stage 1 formal obligation is not closed by this submission", "NO RESULT — ACCOUNT BILLING REFUSAL",
              "PROXY-LEVEL STRUCTURAL AND TIMING FEASIBILITY SUPPORTED — TARGET-TECHNOLOGY FEASIBILITY OPEN", "IO-K stays OPEN", "neither authorized"):
        assert s in d, s
    assert len(J(R("results", "pe2_t1a", "ledger.jsonl"))) == 40 and len([e for e in J(R("results", "pe1_5_docker", "ledger.jsonl")) if e["event"] == "planned"]) == 3      # no further mapped run, no Docker invocation
