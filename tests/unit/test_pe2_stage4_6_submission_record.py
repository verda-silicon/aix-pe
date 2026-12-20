"""Record of the Stage 4.6 submission (docs/303) at the fixed revision a68821b: preregistration (6cb1154) before execution, the eight allocations within their
ceilings with the recorded classes, E2 unchanged, nothing merged."""
import json, subprocess, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REV, PREREG = "a68821b", "6cb1154"
show = lambda p, r=REV: subprocess.run(["git", "show", f"{r}:{p}"], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def test_preregistration_before_execution():
    pre = [json.loads(l) for l in show("results/pe2_s4/formal_ledger.jsonl", PREREG).splitlines()]
    assert len(pre) == 1238 and not any(e["name"].startswith("s46_") for e in pre if "name" in e)
    assert subprocess.run(["git", "merge-base", "--is-ancestor", PREREG, REV], cwd=ROOT).returncode == 0
    assert "R-12" in show("docs/300_pe2_stage4_6_preregistration.md", PREREG) and "[xk_sh]" in show("formal/pe2_s46/s46_props.vh", PREREG)


def test_accounting():
    plan = {p["name"]: p for p in json.loads(show("results/pe2_s4/plan_formal_s46.json"))["checks"]}
    L = [json.loads(l) for l in show("results/pe2_s4/formal_ledger.jsonl").splitlines()]
    res = {e["name"]: e for e in L if e["event"] == "result" and e["name"] in plan}
    nr = {e["name"] for e in L if e["event"] == "not_run" and e["name"] in plan}
    caps = {"MA-7": 200, "R46-L": 165, "R46-D": 80, "R46-X4": 50, "R46-X16": 70, "R46-X64": 120, "R46-O": 88, "R45-I": 65}
    use = {a: round(sum(e["cost"] for n, e in res.items() if plan[n]["allocation"] == a), 1) for a in caps}
    assert use == {"MA-7": 11.2, "R46-L": 39.9, "R46-D": 31.3, "R46-X4": 2.9, "R46-X16": 22.1, "R46-X64": 0, "R46-O": 68.9, "R45-I": 20.0} and all(use[a] <= caps[a] for a in caps)
    assert round(sum(use.values()), 1) == 196.3 and len(res) == 27 and len(nr) == 13 and len(plan) == 40 and not (set(res) & nr)
    cls = {}
    for e in res.values(): cls[e["class"]] = cls.get(e["class"], 0) + 1
    assert cls == {"PASS": 15, "EXPECTED_NEGATIVE": 6, "TIMEOUT": 5, "DUT_FAILURE": 1}
    assert res["s46_m8t_ind_4x4k4"]["class"] == "DUT_FAILURE" and "m8_props.vh:80" in str(res["s46_m8t_ind_4x4k4"]["data"]["asserts_failed"])
    for n in ("s46_lcw_base_16x16k128", "s46_lcw_ind_16x16k128", "s46_lcw_base_64x64k128", "s46_lcw_ind_64x64k128", "s46_drc_base_4x4k4", "s46_drc_ind_4x4k4", "s46_drc_cover_4x4k4",
              "s46_xk0_base_4x4k4", "s46_xk0_ind_4x4k4", "s46_xk0_cover_4x4k4", "s46_xk0_base_16x16k128", "s46_xk0_ind_16x16k128"): assert res[n]["class"] == "PASS", n
    for n in ("s46_lcw_covl_4x4k4", "s46_xk0_cover_16x16k128", "s46_m11_out0_4x4k4", "s46_m11_out1_4x4k4", "s46_i2_canary_4x4k4"): assert res[n]["class"] == "TIMEOUT", n
    assert {f"s46_xk0_{x}_64x64k128" for x in ("base", "ind", "cover", "canary")} <= nr


def test_e2_unchanged_and_doc():
    assert subprocess.run(["git", "diff", "--quiet", "b1e0f11", REV, "--", "pe2/stage4/rtl/mx_stream_p.v"], cwd=ROOT).returncode == 0
    d = show("docs/303_pe2_stage4_6_submission.md")
    assert "Stage 4 is NOT fully accepted" in d and "Stopped for acceptance review" in d and "S46-7" in d and "not diagnosed" in d.lower()
