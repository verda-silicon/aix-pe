"""Record of the Stage 4.7 submission (docs/310) at the fixed revision 402e419: preregistration (7eb6468) before execution, the two allocations within their
ceilings with the recorded classes, the diagnostic on the identical model, E2 unchanged, the D-K' candidate present and not instantiated, nothing merged."""
import json, subprocess, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REV, PREREG, BASE = "402e419", "7eb6468", "6b11be3"
show = lambda p, r=REV: subprocess.run(["git", "show", f"{r}:{p}"], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def test_preregistration_before_execution():
    pre = [json.loads(l) for l in show("results/pe2_s4/formal_ledger.jsonl", PREREG).splitlines()]
    assert len(pre) == 1319 and not any(e.get("name", "").startswith("s47_") or e.get("name", "").endswith("__trace") and "s46_" in e.get("name", "") for e in pre)
    assert subprocess.run(["git", "merge-base", "--is-ancestor", PREREG, REV], cwd=ROOT).returncode == 0
    assert "R-13" in show("docs/305_pe2_stage4_7_preregistration.md", PREREG)


def test_accounting():
    plan = {p["name"]: p for p in json.loads(show("results/pe2_s4/plan_formal_s47.json"))["checks"]}
    L = [json.loads(l) for l in show("results/pe2_s4/formal_ledger.jsonl").splitlines()]
    assert len(L) == 1352
    res = {e["name"]: e for e in L if e.get("event") == "result" and e["name"] in plan}
    use = {a: round(sum(e["cost"] for n, e in res.items() if plan[n]["allocation"] == a), 1) for a in ("R47-T", "R47-Q")}
    assert use == {"R47-T": 0.4, "R47-Q": 102.7} and len(res) == 15 == len(plan)
    cls = {}
    for e in res.values(): cls[e["class"]] = cls.get(e["class"], 0) + 1
    assert cls == {"PASS": 10, "EXPECTED_NEGATIVE": 4, "TIMEOUT": 1}
    t = res["s46_m8t_ind_4x4k4__trace"]
    assert t["data"]["model_sha256"] == "a7661936f01d7b289e8b6f933dbd9f2f8ee135bce24fae68710362affb982e2f" and t["data"]["asserts_failed"] == ["formal/pe2_s44/m8_props.vh:80.9-80.68"]
    assert res["s47_m5q_ind_64x64k128"]["class"] == "TIMEOUT" and res["s47_m5q_base_64x64k128"]["class"] == "PASS"
    assert sum(1 for e in L if e.get("event") == "attempt" and e["name"] in plan) == 15          # each check once: no retry


def test_engine_unchanged_and_candidate_unbuilt():
    assert show("pe2/stage4/rtl/mx_stream_p.v") == show("pe2/stage4/rtl/mx_stream_p.v", BASE)
    d = subprocess.run(["git", "diff", "--name-only", BASE, REV], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    assert not [x for x in d if x.startswith(("rtl/", "model/", "spec/", "legacy/", "provenance/", "pe2/stage3/", "pe2/stage4/")) or x in ("tools/vinfra.py", "tools/cprov.py")]
    assert "pe2/stage4.7/dk/mx_stream_pk.v" in d and "NOT BUILT" in show("pe2/stage4.7/dk/mx_stream_pk.v")
    assert not any("formal47" in x and "mx_stream_pk" in x for x in d)
