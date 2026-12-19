"""Record of the Stage 4.4 submission (docs/294) at the fixed revision f24bc6b: preregistration (fc46b45) before execution, the five packages within their
ceilings with the recorded classes, E2 unchanged, nothing merged."""
import json, subprocess, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REV, PREREG = "f24bc6b", "fc46b45"
show = lambda p, r=REV: subprocess.run(["git", "show", f"{r}:{p}"], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def test_preregistration_before_execution():
    pre = [json.loads(l) for l in show("results/pe2_s4/formal_ledger.jsonl", PREREG).splitlines()]
    assert not any(e["event"] == "attempt" and e["name"].startswith(("s44_",)) for e in pre)
    assert subprocess.run(["git", "merge-base", "--is-ancestor", PREREG, REV], cwd=ROOT).returncode == 0


def test_accounting():
    plan = {p["name"]: p for p in json.loads(show("results/pe2_s4/plan_formal_s44.json"))["checks"]}
    L = [json.loads(l) for l in show("results/pe2_s4/formal_ledger.jsonl").splitlines()]
    res = {e["name"]: e for e in L if e["event"] == "result" and e["name"] in plan}
    caps = {"MA-8": 290, "MA-1": 150, "MA-6": 180, "MA-3": 130, "MA-7": 220}
    for a, cap in caps.items():
        assert sum(e["cost"] for n, e in res.items() if plan[n]["allocation"] == a) <= cap
    assert round(sum(e["cost"] for e in res.values()), 1) == 384.9 and len(res) == 49
    cls = {}
    for e in res.values(): cls[e["class"]] = cls.get(e["class"], 0) + 1
    assert cls == {"PASS": 21, "EXPECTED_NEGATIVE": 10, "TIMEOUT": 15, "DUT_FAILURE": 3}
    assert res["s44_m8t_ind_4x4k4"]["class"] == "DUT_FAILURE" and "s44_m8l_base_4x4k4" not in res
    assert res["s44_m11_out0_4x4k4"]["class"] == res["s44_m11_out1_4x4k4"]["class"] == "DUT_FAILURE"


def test_e2_unchanged_and_doc():
    assert subprocess.run(["git", "diff", "--quiet", "b1e0f11", REV, "--", "pe2/stage4/rtl/mx_stream_p.v"], cwd=ROOT).returncode == 0
    d = show("docs/294_pe2_stage4_4_submission.md")
    assert "Stage 4 is NOT fully accepted" in d and "Stopped for acceptance review" in d and "Undiagnosed" in d
