"""PE-2 Stage 2 entry (docs/137 to docs/142): the records of the Docker regression, the Stage 2 preregistration and the stop. Nothing is run here."""
import json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
R = lambda *p: os.path.join(ROOT, *p)
D = lambda n: " ".join(open(R("docs", n)).read().split())
J = lambda p: [json.loads(l) for l in open(p)]
git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout


def test_docker_regression_record_is_two_invocations_on_the_tag_and_is_reported_as_failed():
    L = J(R("results", "pe1_5_docker", "ledger.jsonl")); pl = [e for e in L if e["event"] == "planned"]; rs = [e for e in L if e["event"] == "result"]
    assert [e["env"] for e in pl] == ["established", "retry"] and len(rs) == 2                      # one invocation, one retry, no third
    for p, r in zip(pl, rs):
        assert p["snapshot"]["revision"].startswith("be36f63") and not p["snapshot"]["dirty"] and r["snapshot_unchanged"] and (r["id"], r["key"]) == (p["id"], p["key"])
        assert p["commands"][1].endswith("make lint unit") and p["commands"][2].endswith("make pe1_5d-reports")          # the established commands, unchanged
        for s in r["steps"]:
            assert os.path.exists(R(s["log"]))
    assert [r["outcome"] for r in rs] == ["FAIL", "FAIL"]
    d = D("138_pe1_5_docker_regression.md")
    assert "FAILED in both authorized invocations" in d and "NOT ESTABLISHED" in d and "no third invocation is authorized" in d
    old = git("show", "d00d692:docs/138_pe1_5_docker_regression.md")                               # the pre-execution record was only appended to
    assert open(R("docs", "138_pe1_5_docker_regression.md")).read().startswith(old.rstrip("\n"))
    for w in ("established", "retry"):
        log = open(R("results", "pe1_5_docker", "logs", f"{w}__lint_unit.log")).read()
        assert log.count(": clean") == 59 and ": FAIL" not in log.split("=====")[0]                   # every lint configuration clean under Verilator 5.020


def test_stage_2_is_preregistered_and_not_started():
    assert not os.path.exists(R("results", "pe2_s2", "ledger.jsonl")) and not os.path.exists(R("results", "pe2_s2", "manifests"))
    p = json.load(open(R("results", "pe2_s2", "plan.json")))
    assert p["budget"] == dict(sim=64, formal=14400, synth=12) and len(p["simulation"]) == 52 and len(p["synthesis"]) == 12
    assert sum(f["timeout"] for f in p["formal"]) <= 14400 and max(f["timeout"] for f in p["formal"]) <= 3600
    assert {j["params"]["W"] for j in p["synthesis"]} == {48, 56} and p["w56_engine_source_for_simulation"]["differing_lines"] == 1
    assert not os.path.exists(R("rtl", "pe2")) and git("status", "--short", "--", "rtl").strip() == ""
    for f in ("conv_eq.sv", "cell_eq.sv", "mxs_eq.sv"):                                              # harnesses instantiate the pinned modules; they hold no engine logic
        t = open(R("formal", "pe2_s2", f)).read(); assert "W(56)" in t.replace(" ", "") or "56 : 48" in t
    d = D("142_pe2_stage2_entry_blocker_report.md")
    for s in ("no Stage 2 run was started", "Stage 3 is not started", "Architecture A remains normative", "SIMULATION BASELINE ACCEPTED; FORMAL OBLIGATION OPEN", "NO RESULT — ACCOUNT BILLING REFUSAL", "NOT EVALUATED"):
        assert s in d, s
    assert "Not a PASS" in d


def test_real_tensor_phase_is_blocked_with_nothing_downloaded_and_the_handoff_changes_nothing():
    d = D("141_real_tensor_phase1_preregistration_and_blocker.md")
    assert "b968826d9c46dd6066d109eabc6255188de91218" in d and "Apache-2.0" in d and "No model file was downloaded" in d
    i = json.load(open(R("results", "pe2_rt", "inputs.json"))); assert len(i["sequences"]) == 8 and sorted(os.listdir(R("results", "pe2_rt"))) == ["inputs.json"]
    assert 16 * 32 * 488 == 249856 <= 250000 and 16 * 6 == 96
    h = D("140_architecture_handoff_final.md")
    assert "NOT delivered into `aix-arch`" in h and "Architecture A remains normative" in h and "No normative contract text is amended in `aix-pe`" in h
    assert git("diff", "--stat", "0df8b44", "--", "docs/125_pe2_conditional_numerical_architecture.md", "docs/126_architecture_decision_handoff_numerics_and_metadata.md").strip() == ""
