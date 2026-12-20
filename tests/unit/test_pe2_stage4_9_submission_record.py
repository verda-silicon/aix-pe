"""Record of the Stage 4.9 submission (docs/321) at the fixed revision 4daef99: preregistration (85f49cd) before execution, the two allocations within their
ceilings with the recorded classes, the elaboration count within AM-P1, E2 unchanged, nothing merged."""
import json, subprocess, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REV, PREREG, BASE = "4daef99", "85f49cd", "2a1f069"
show = lambda p, r=REV: subprocess.run(["git", "show", f"{r}:{p}"], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def test_preregistration_before_execution():
    pre = [json.loads(l) for l in show("results/pe2_s4/formal_ledger.jsonl", PREREG).splitlines()]
    assert len(pre) == 1470 and not any(e.get("name", "").startswith(("s49_", "s48_m8t_ind_4x4k4__trace")) for e in pre)
    assert subprocess.run(["git", "merge-base", "--is-ancestor", PREREG, REV], cwd=ROOT).returncode == 0
    assert "R-17" in show("docs/318_pe2_stage4_9_preregistration.md", PREREG)
    assert subprocess.run(["git", "cat-file", "-e", f"{PREREG}:results/pe2_s4/p1_elaborations.jsonl"], cwd=ROOT, capture_output=True).returncode != 0      # no elaboration before the preregistration


def test_accounting_and_elaborations():
    plan = {p["name"]: p for p in json.loads(show("results/pe2_s4/plan_formal_s49.json"))["checks"]}
    L = [json.loads(l) for l in show("results/pe2_s4/formal_ledger.jsonl").splitlines()]
    assert len(L) == 1486 and len(plan) == 11
    res = {e["name"]: e for e in L if e.get("event") == "result" and e["name"] in plan}
    nr = {e["name"] for e in L if e.get("event") == "not_run" and e["name"] in plan}
    assert {n: (e["class"], e["cost"]) for n, e in res.items()} == {"s48_m8t_ind_4x4k4__trace": ("EXPECTED_NEGATIVE", 0.5), "s49_kl2c_4x4k4": ("INFRA_FAILURE", 0.9)}
    assert len(nr) == 9 and res["s49_kl2c_4x4k4"]["data"]["asserts_failed"] == ["u_obs.u_out"]
    assert res["s48_m8t_ind_4x4k4__trace"]["data"]["asserts_failed"] == ["formal/pe2_s44/m8_props.vh:86.9-86.85"]
    E = [json.loads(l) for l in show("results/pe2_s4/p1_elaborations.jsonl").splitlines()]
    begins = [e for e in E if e["event"] == "begin"]
    assert sum(e["kind"] == "lint" for e in begins) == 3 and sum(e["kind"] == "model" for e in begins) == 1
    assert all(e["outcome"] == "OK" for e in E if e["event"] == "end") and len([e for e in E if e["event"] == "end"]) == 4


def test_engine_unchanged_nothing_protected_touched():
    assert show("pe2/stage4/rtl/mx_stream_p.v") == show("pe2/stage4/rtl/mx_stream_p.v", BASE)
    assert show("pe2/stage4.7/dk/mx_stream_pk.v") == show("pe2/stage4.7/dk/mx_stream_pk.v", BASE)
    d = subprocess.run(["git", "diff", "--name-only", BASE, REV], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    assert not [x for x in d if x.startswith(("rtl/", "model/", "spec/", "legacy/", "provenance/", "pe2/stage3/", "pe2/stage4/")) or x in ("tools/vinfra.py", "tools/cprov.py")]
