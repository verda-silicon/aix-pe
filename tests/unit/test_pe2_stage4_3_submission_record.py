"""Record of the Stage 4.3 submission (docs/289) at the fixed revision 9225cdb: the preregistration (692fc6f) preceded the execution,
the Amendment 13 release stayed within 870 s of MA-4 with the recorded classes, E2 unchanged, nothing merged."""
import json, subprocess, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REV, PREREG = "9225cdb", "692fc6f"
show = lambda p, r=REV: subprocess.run(["git", "show", f"{r}:{p}"], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def test_preregistration_preceded_execution():
    pre = [json.loads(l) for l in show("results/pe2_s4/formal_ledger.jsonl", PREREG).splitlines()]
    assert not any(e.get("name", "").startswith(("s42_m5h3", "s42_m5c")) and e["event"] == "attempt" for e in pre)
    assert "m5_first_k" in show("formal/pe2_s42/s42_props.vh", PREREG) and "R-8b" in show("docs/286_pe2_stage4_3_amendment13_preregistration.md", PREREG)
    assert subprocess.run(["git", "merge-base", "--is-ancestor", PREREG, REV], cwd=ROOT).returncode == 0


def test_release_accounting():
    L = [json.loads(l) for l in show("results/pe2_s4/formal_ledger.jsonl").splitlines()]
    res = {e["name"]: e for e in L if e["event"] == "result"}
    att = [e["name"] for e in L if e["event"] == "attempt" and e["name"].startswith(("s42_m5h3", "s42_m5c"))]
    assert len(att) == 15 and round(sum(res[n]["cost"] for n in att), 1) == 275.6 <= 870
    cls = {}
    for n in att: cls[res[n]["class"]] = cls.get(res[n]["class"], 0) + 1
    assert cls == {"PASS": 12, "EXPECTED_NEGATIVE": 1, "TIMEOUT": 2}
    for s in ("4x4k4", "16x16k128", "64x64k128"):
        assert res[f"s42_m5h3_base_{s}"]["class"] == res[f"s42_m5h3_ind_{s}"]["class"] == "PASS"
    for s in ("4x4k4", "16x16k128"):
        assert res[f"s42_m5c_base_{s}"]["class"] == res[f"s42_m5c_ind_{s}"]["class"] == "PASS"
    assert res["s42_m5c_canary_4x4k4"]["class"] == "TIMEOUT" and res["s42_m5c_base_64x64k128"]["class"] == "TIMEOUT"
    assert "s42_m5c_ind_64x64k128" not in att and not any(n.startswith("s42_m5h4") for n in att)


def test_e2_unchanged_main_untouched_and_doc():
    assert subprocess.run(["git", "diff", "--quiet", "b1e0f11", REV, "--", "pe2/stage4/rtl/mx_stream_p.v"], cwd=ROOT).returncode == 0
    d = show("docs/289_pe2_stage4_3_targeted_evidence_closure_submission.md")
    assert "Stage 4 is NOT fully accepted" in d and "M-5 is therefore not met at the mandatory 64x64 size" in d and "Stopped for acceptance review" in d
