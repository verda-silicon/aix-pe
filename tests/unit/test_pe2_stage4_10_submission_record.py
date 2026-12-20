"""Record of the Stage 4.10 submission (docs/326) at the fixed revision 60b5ac6: preregistration (b5fb5fd) before execution, the P1a-R checks with their recorded
classes within 574.1 s and 9 model elaborations, the control on the stored model, the historical Stage 4.9 entry preserved, P1b never run, E2 and the intermediate
unchanged, nothing merged."""
import json, subprocess, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REV, PREREG, BASE = "60b5ac6", "b5fb5fd", "1cf044d"
show = lambda p, r=REV: subprocess.run(["git", "show", f"{r}:{p}"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
CTRL_SHA = "b30d55b746bcfae68a2f51fff98b233c0cb395981b4a196a72bcc4cc6944d849"


def test_preregistration_before_execution():
    pre = [json.loads(l) for l in show("results/pe2_s4/formal_ledger.jsonl", PREREG).splitlines()]
    assert len(pre) == 1486 and not any(e.get("name", "").startswith("s410_") for e in pre)
    assert subprocess.run(["git", "merge-base", "--is-ancestor", PREREG, REV], cwd=ROOT).returncode == 0
    assert "R-18" in show("docs/323_pe2_stage4_10_preregistration.md", PREREG)
    assert len(show("results/pe2_s4/p1_elaborations.jsonl", PREREG).splitlines()) == 8


def test_results_and_accounting():
    L = [json.loads(l) for l in show("results/pe2_s4/formal_ledger.jsonl").splitlines()]
    assert len(L) == 1505 and L[:1486] == [json.loads(l) for l in show("results/pe2_s4/formal_ledger.jsonl", PREREG).splitlines()]      # nothing earlier rewritten
    res = {e["name"]: e for e in L if e.get("event") == "result" and e["name"].startswith("s410_")}
    assert {n: (e["class"], e["cost"]) for n, e in res.items()} == {"s410_kl2c_4x4k4": ("EXPECTED_NEGATIVE", 1.0), "s410_kl0_4x4k4": ("PASS", 0.1), "s410_kl0_16x16k128": ("PASS", 0.1),
                                                                    "s410_kl0_64x64k128": ("PASS", 0.1), "s410_kl1_4x4k4": ("TIMEOUT", 20.0), "s410_kl2_4x4k4": ("TIMEOUT", 20.0)}
    c = res["s410_kl2c_4x4k4"]["data"]; assert c["asserts_failed"] == ["u_obs.u_out"] and c["model_sha256"] == CTRL_SHA and "(0, 0)" in c["attribution"]
    nr = {e["name"] for e in L if e.get("event") == "not_run" and e["name"].startswith("s410_")}
    assert nr == {"s410_kl1_16x16k128", "s410_kl1_64x64k128", "s410_kl2_16x16k128", "s410_kl2_64x64k128"}
    assert round(sum(e["cost"] for e in res.values()), 1) == 41.3 <= 574.1
    old = [e for e in L if e.get("event") == "result" and e["name"] == "s49_kl2c_4x4k4"]; assert len(old) == 1 and old[0]["class"] == "INFRA_FAILURE"
    E = [json.loads(l) for l in show("results/pe2_s4/p1_elaborations.jsonl").splitlines()]
    new = [e for e in E[8:] if e["event"] == "begin"]
    assert [e["ident"] for e in new] == ["kl0:4x4k4", "kl0:16x16k128", "kl0:64x64k128", "kl1:4x4k4", "kl2:4x4k4"] and all(e["kind"] == "model" for e in new)
    assert not any(e["ident"] == "kl2c:4x4k4" for e in E[8:])                                # the control was not rebuilt
    assert not any(e.get("name", "").startswith(("s410_kl3", "s410_kl4")) for e in L)          # P1b never run


def test_engines_unchanged_nothing_protected_touched():
    for p in ("pe2/stage4/rtl/mx_stream_p.v", "pe2/stage4.7/dk/mx_stream_pk.v"): assert show(p) == show(p, BASE)
    d = subprocess.run(["git", "diff", "--name-only", BASE, REV], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    assert not [x for x in d if x.startswith(("rtl/", "model/", "spec/", "legacy/", "provenance/", "pe2/", "formal/")) or x in ("tools/vinfra.py", "tools/cprov.py")]
