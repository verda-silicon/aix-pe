"""Stage 4.4 (docs/290 section 2, docs/291): the plan stays inside the five package ceilings (970 s in all), charged only to the named allocations, 300 s per check,
names new, prerequisites resolvable, and the committed plan file is the runner's plan. Pure Python: builds and runs nothing."""
import json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import pe2_s44_formal as U  # noqa: E402


def test_ceilings():
    P = U.plan44(); assert U.CAPS == {"MA-8": 290, "MA-1": 150, "MA-6": 180, "MA-3": 130, "MA-7": 220} and sum(U.CAPS.values()) == 970
    for a, cap in U.CAPS.items():
        L = [p["limit"] for p in P if p["allocation"] == a]; assert L and sum(L) <= cap - U.MARGIN and max(L) <= 300
    assert {p["allocation"] for p in P} == set(U.CAPS) and all(p["stage"] == "4.4" for p in P)


def test_prerequisites_and_names():
    P = U.plan44(); names = {p["name"] for p in P}
    good = {e["name"] for e in map(json.loads, open(U.T.LEDGER)) if e["event"] == "result" and e["class"] in ("PASS", "EXPECTED_NEGATIVE")}
    import subprocess                                                   # no Stage 4.4 name was attempted before the preregistration (the ledger at fc46b45)
    pre = subprocess.check_output(["git", "-C", ROOT, "show", "fc46b45:results/pe2_s4/formal_ledger.jsonl"], text=True).splitlines()
    assert not (names & {e["name"] for e in map(json.loads, pre) if e["event"] == "attempt"})
    for p in P:
        for d in p["needs"]: assert d in names or d in good, (p["name"], d)
    assert not any(p["name"].startswith("s44_m6ds") for p in P)          # withdrawn: repeat of a timed-out formulation (review R-9)
    assert not any(p["name"] == "s44_m7_buf_16x16k128" for p in P)        # withdrawn: write ports tied (review R-9 F1)


def test_committed_plan():
    assert json.load(open(U.PLAN44))["checks"] == json.loads(json.dumps(U.plan44()))
