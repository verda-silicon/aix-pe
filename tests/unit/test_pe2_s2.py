"""PE-2 Stage 2 (docs/137 to docs/148): the records of the Docker regression (two FAILED invocations and the third, repaired, one), the Stage 2 preregistration, its amendments and results, and the stop. Nothing is run here."""
import json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
R = lambda *p: os.path.join(ROOT, *p)
D = lambda n: " ".join(open(R("docs", n)).read().split())
J = lambda p: [json.loads(l) for l in open(p)]
git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout


def test_docker_regression_record_is_two_failed_invocations_and_one_repaired_pass_on_the_tag():
    L = J(R("results", "pe1_5_docker", "ledger.jsonl")); pl = [e for e in L if e["event"] == "planned"]; rs = [e for e in L if e["event"] == "result"]
    assert [e["env"] for e in pl] == ["established", "retry", "repaired"] and len(rs) == 3              # three invocations authorized (docs/137: 1 + 1; docs/143: 1), no fourth
    for p, r in zip(pl, rs):
        assert p["snapshot"]["revision"].startswith("be36f63") and not p["snapshot"]["dirty"] and r["snapshot_unchanged"] and (r["id"], r["key"]) == (p["id"], p["key"])
        assert p["commands"][1].endswith("make lint unit") and p["commands"][2].endswith("make pe1_5d-reports")          # the established commands, unchanged
        for s in r["steps"]:
            assert os.path.exists(R(s["log"]))
    assert [r["outcome"] for r in rs] == ["FAIL", "FAIL", "PASS"]                                      # the two FAILED records are preserved beside the PASS
    assert all(s["returncode"] == 0 for s in rs[2]["steps"]) and len(rs[2]["steps"]) == 3               # the all-commands-exit-zero criterion
    d = D("138_pe1_5_docker_regression.md")
    assert "FAILED in both authorized invocations" in d and "NOT ESTABLISHED" in d
    old = git("show", "d00d692:docs/138_pe1_5_docker_regression.md")                               # the pre-execution record was only appended to
    assert open(R("docs", "138_pe1_5_docker_regression.md")).read().startswith(old.rstrip("\n"))
    assert git("diff", "--stat", "5849034", "--", "docs/138_pe1_5_docker_regression.md", "results/pe1_5_docker/logs/established__lint_unit.log", "results/pe1_5_docker/logs/retry__lint_unit.log").strip() == ""
    for w in ("established", "retry", "repaired"):
        log = open(R("results", "pe1_5_docker", "logs", f"{w}__lint_unit.log")).read()
        assert log.count(": clean") == 59 and ": FAIL" not in log.split("=====")[0]                   # every lint configuration clean under Verilator 5.020
    d = D("144_pe1_5_docker_regression_repaired.md"); pre = git("show", "242192d:docs/144_pe1_5_docker_regression_repaired.md")
    assert open(R("docs", "144_pe1_5_docker_regression_repaired.md")).read().startswith(pre.rstrip("\n"))                # result appended to the pre-execution record
    assert "Third invocation, repaired environment: PASS" in d and "remains FAILED twice" in d
    a = json.load(open(R("results", "pe1_5_docker", "sum_audit.json"))); assert "naive" in json.dumps(a)             # the aggregation audit; no corrected report tool was used


def test_stage_2_ran_inside_its_budget_with_every_record_kept():
    p = json.load(open(R("results", "pe2_s2", "plan.json")))
    assert p["budget"] == dict(sim=64, formal=14400, synth=12) and len(p["simulation"]) == 52 and len(p["synthesis"]) == 12
    assert git("diff", "--stat", "5849034", "--", "results/pe2_s2/plan.json", "docs/139_pe2_stage2_preregistration.md").strip() == ""       # the preregistration is unchanged
    L = J(R("results", "pe2_s2", "ledger.jsonl")); res = {(e["id"], e["key"]): e for e in L if e["event"] == "result"}; pl = [e for e in L if e["event"] == "planned"]
    assert all((e["id"], e["key"]) in res for e in pl)                                                # no planned line without its result
    names = [(e["name"], e.get("run_kind")) for e in pl]; assert len(names) == len(set(names))      # no check or study run was made twice (three development simulations precede the study runs of the same name, counted)
    sim = [e for e in pl if e["kind"] == "sim"]; fo = [e for e in pl if e["kind"] == "formal"]; sy = [e for e in pl if e["kind"] == "synth"]
    out = lambda e: res[(e["id"], e["key"])]["outcome"]
    assert len(sim) <= 64 and len(sy) <= 12 and sum(res[(e["id"], e["key"])]["cost"] for e in fo) <= 14400 and max(res[(e["id"], e["key"])]["cost"] for e in fo) <= 3601
    st = [e for e in sim if e.get("run_kind") == "study"]; assert len(st) == 52 and all(out(e) == "PASS" for e in st)
    assert all(not res[(e["id"], e["key"])].get("differs_from_baseline") for e in st)
    o = {e["name"]: out(e) for e in fo}
    assert o["cell_induction"] == "NOT ESTABLISHED" and o["bound56_induction"] == "NOT ESTABLISHED" and o["cell_induction_k2"] == "ESTABLISHED" and o["bound56_induction_k2"] == "ESTABLISHED"
    assert o["miter_bmc_d12"] == "TIMEOUT" and o["miter_cover_d12"] == "TIMEOUT" and o["miter_rst_bmc_d10"] == "TIMEOUT" and o["control_cone"] == "NOT ESTABLISHED" and o["conv_equiv"] == "ESTABLISHED"
    so = {e["name"]: out(e) for e in sy}; assert so["eng64_w48"] == "ERROR" and "eng64k16_w48" not in so and so["cell_w56"] == "DONE"
    assert not os.path.exists(R("rtl", "pe2")) and git("status", "--short", "--", "rtl").strip() == ""                   # no RTL was written or changed
    assert "parameter W = 48, parameter S = 24" in open(R("rtl", "matrix", "mx_stream.v")).read()                    # the production default is unchanged
    for f in ("conv_eq.sv", "cell_eq.sv", "mxs_eq.sv"):                                              # harnesses instantiate the pinned modules; they hold no engine logic
        t = open(R("formal", "pe2_s2", f)).read(); assert "W(56)" in t.replace(" ", "") or "56 : 48" in t
    c = json.load(open(R("results", "pe2_s2", "cone_post.json"))); assert c["same_public_wires"] and len(c["48"]["public_wires"]) == 117 and not c["48"]["data_named_public_wires"] and not c["56"]["data_named_public_wires"]
    r = subprocess.run([sys.executable, R("tools", "pe2_s2_report.py"), "--check"], capture_output=True, text=True); assert r.returncode == 0, r.stdout
    d = D("146_pe2_stage2_results.md")
    for s in ("H2-3 is NOT met as preregistered", "Stage 1 formal obligation stays NOT ESTABLISHED", "NOT EVALUATED", "AC-76 is not closed", "does not establish the correctness of the historical baseline"):
        assert s in d, s
    d = D("148_pe2_stage2_review_submission.md")
    for s in ("Stage 3 is not started", "Architecture A remains normative", "NO RESULT — ACCOUNT BILLING REFUSAL", "NOT EVALUATED", "Nothing was deleted", "Not a PASS"):
        assert s in d, s
    b = D("142_pe2_stage2_entry_blocker_report.md"); assert "no Stage 2 run was started" in b      # the earlier blocker report is unchanged
    assert git("diff", "--stat", "5849034", "--", "docs/142_pe2_stage2_entry_blocker_report.md").strip() == ""


def test_real_tensor_phase_is_blocked_with_nothing_downloaded_and_the_handoff_changes_nothing():
    d = D("141_real_tensor_phase1_preregistration_and_blocker.md")
    assert "b968826d9c46dd6066d109eabc6255188de91218" in d and "Apache-2.0" in d and "No model file was downloaded" in d
    i = json.load(open(R("results", "pe2_rt", "inputs.json"))); assert len(i["sequences"]) == 8                  # the phase was blocked at that record; it ran later (docs/156, docs/157)
    assert git("diff", "--stat", "5849034", "--", "docs/141_real_tensor_phase1_preregistration_and_blocker.md", "results/pe2_rt/inputs.json").strip() == ""
    assert 16 * 32 * 488 == 249856 <= 250000 and 16 * 6 == 96
    h = D("140_architecture_handoff_final.md")
    assert "NOT delivered into `aix-arch`" in h and "Architecture A remains normative" in h and "No normative contract text is amended in `aix-pe`" in h
    assert git("diff", "--stat", "0df8b44", "--", "docs/125_pe2_conditional_numerical_architecture.md", "docs/126_architecture_decision_handoff_numerics_and_metadata.md").strip() == ""
