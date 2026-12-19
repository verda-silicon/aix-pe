"""Record of the Stage 4.5 submission (docs/298) at the fixed revision da5b861: preregistration (cca0bac) before execution, the four allocations within their
ceilings with the recorded classes, the traces' models identical to the recorded ones, E2 unchanged, nothing merged."""
import json, subprocess, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REV, PREREG = "da5b861", "cca0bac"
show = lambda p, r=REV: subprocess.run(["git", "show", f"{r}:{p}"], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def test_preregistration_before_execution():
    pre = [json.loads(l) for l in show("results/pe2_s4/formal_ledger.jsonl", PREREG).splitlines()]
    assert len(pre) == 1140 and not any(e["event"] == "attempt" and (e["name"].startswith("s45_") or e["name"].endswith("__trace") and e["name"].startswith("s44_")) for e in pre)
    assert subprocess.run(["git", "merge-base", "--is-ancestor", PREREG, REV], cwd=ROOT).returncode == 0


def test_accounting():
    plan = {p["name"]: p for p in json.loads(show("results/pe2_s4/plan_formal_s45.json"))["checks"]}
    L = [json.loads(l) for l in show("results/pe2_s4/formal_ledger.jsonl").splitlines()]
    res = {e["name"]: e for e in L if e["event"] == "result" and e["name"] in plan}
    caps = {"R45-T": 90, "R45-L": 120, "MA-4": 515, "R45-I": 280}
    use = {a: round(sum(e["cost"] for n, e in res.items() if plan[n]["allocation"] == a), 1) for a in caps}
    assert use == {"R45-T": 19.0, "R45-L": 37.5, "MA-4": 99.0, "R45-I": 41.6} and all(use[a] <= caps[a] for a in caps)
    assert round(sum(use.values()), 1) == 197.1 and len(res) == 43 and len(plan) == 47
    cls = {}
    for e in res.values(): cls[e["class"]] = cls.get(e["class"], 0) + 1
    assert cls == {"PASS": 31, "EXPECTED_NEGATIVE": 8, "TIMEOUT": 4}
    for s in ("4x4k4", "16x16k128", "64x64k128"):
        for n in (f"s45_ilk0_base_{s}", f"s45_ilk0_ind_{s}", f"s45_i1_base_{s}", f"s45_i1_ind_{s}", f"s45_m5r_base_{s}", f"s45_m5r_ind_{s}"): assert res[n]["class"] == "PASS", n
    assert res["s45_m5l_base_64x64k128"]["class"] == "TIMEOUT" and "s45_m5l_ind_64x64k128" not in res
    assert res["s45_lcw_base_4x4k4"]["class"] == res["s45_lcw_ind_4x4k4"]["class"] == "PASS" and res["s45_lcw_cover_4x4k4"]["class"] == "TIMEOUT"
    for o in ("s44_m8t_ind_4x4k4", "s44_m11_out0_4x4k4", "s44_m11_out1_4x4k4"):
        t = res[o + "__trace"]; assert t["class"] == "EXPECTED_NEGATIVE" and t["data"]["model_sha256"] == plan[o + "__trace"]["recorded_model_sha256"] and t["data"]["trace"]


def test_e2_unchanged_and_doc():
    assert subprocess.run(["git", "diff", "--quiet", "b1e0f11", REV, "--", "pe2/stage4/rtl/mx_stream_p.v"], cwd=ROOT).returncode == 0
    d = show("docs/298_pe2_stage4_5_submission.md")
    assert "Stage 4 is NOT fully accepted" in d and "Stopped for acceptance review" in d and "NOT executed" in d and "S45-8" in d
