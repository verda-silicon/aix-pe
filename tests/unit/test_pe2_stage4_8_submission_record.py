"""Record of the Stage 4.8 submission (docs/316) at the fixed revision e87c727: preregistration (b25dec4) before execution, the four allocations within their
ceilings with the recorded classes, P1 not started, E2 unchanged, nothing merged."""
import json, subprocess, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REV, PREREG, BASE = "e87c727", "b25dec4", "7ec0ced"
show = lambda p, r=REV: subprocess.run(["git", "show", f"{r}:{p}"], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def test_preregistration_before_execution():
    pre = [json.loads(l) for l in show("results/pe2_s4/formal_ledger.jsonl", PREREG).splitlines()]
    assert len(pre) == 1352 and not any(e.get("name", "").startswith("s48_") for e in pre)
    assert subprocess.run(["git", "merge-base", "--is-ancestor", PREREG, REV], cwd=ROOT).returncode == 0
    assert "R-15" in show("docs/312_pe2_stage4_8_preregistration.md", PREREG) and "R-16" in show("docs/313_pe2_m2_amendment_m2a1_r2.md", PREREG)


def test_accounting():
    plan = {p["name"]: p for p in json.loads(show("results/pe2_s4/plan_formal_s48.json"))["checks"]}
    L = [json.loads(l) for l in show("results/pe2_s4/formal_ledger.jsonl").splitlines()]
    assert len(L) == 1470 and len(plan) == 51
    res = {e["name"]: e for e in L if e.get("event") == "result" and e["name"] in plan}
    nr = {e["name"] for e in L if e.get("event") == "not_run" and e["name"] in plan}
    caps = {"MA-7": 200, "R48-O": 240, "R48-X": 240, "R45-I": 65}
    use = {a: round(sum(e["cost"] for n, e in res.items() if plan[n]["allocation"] == a), 1) for a in caps}
    assert use == {"MA-7": 11.7, "R48-O": 205.5, "R48-X": 45.8, "R45-I": 20.0} and all(use[a] <= caps[a] for a in caps) and round(sum(use.values()), 1) == 283.0
    assert len(res) == 36 and len(nr) == 15 and not (set(res) & nr)
    cls = {}
    for e in res.values(): cls[e["class"]] = cls.get(e["class"], 0) + 1
    assert cls == {"PASS": 4, "EXPECTED_NEGATIVE": 5, "TIMEOUT": 26, "DUT_FAILURE": 1}
    assert res["s48_m8t_ind_4x4k4"]["data"]["asserts_failed"] == ["formal/pe2_s44/m8_props.vh:86.9-86.85"]
    assert sum(1 for e in L if e.get("event") == "attempt" and e["name"] in plan) == 36          # each once: no retry
    assert not any(e.get("name", "").startswith(("kl", "s48_kl", "p1_")) for e in L)             # P1 not started


def test_engine_unchanged_nothing_protected_touched():
    assert show("pe2/stage4/rtl/mx_stream_p.v") == show("pe2/stage4/rtl/mx_stream_p.v", BASE)
    d = subprocess.run(["git", "diff", "--name-only", BASE, REV], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    assert not [x for x in d if x.startswith(("rtl/", "model/", "spec/", "legacy/", "provenance/", "pe2/stage3/", "pe2/stage4/")) or x in ("tools/vinfra.py", "tools/cprov.py")]
    assert "pe2/stage4.7/dk/mx_stream_pk.v" in d and "(m1 <= (R - H))" in show("pe2/stage4.7/dk/mx_stream_pk.v")
