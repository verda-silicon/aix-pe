"""Record of the Stage 4.11 submission (docs/331) at the fixed revision 42345c2: preregistration (df46da7) before execution; the one executed check s411_cs_4x4k4
INFRA_FAILURE at 0 s with the batch stopped; 1 of 6 4x4 elaborations; nothing earlier in the ledger rewritten; E2 and the intermediate unchanged; nothing merged."""
import json, subprocess, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REV, PREREG, BASE = "42345c2", "df46da7", "e6758d1"
show = lambda p, r=REV: subprocess.run(["git", "show", f"{r}:{p}"], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def test_preregistration_before_execution():
    pre = [json.loads(l) for l in show("results/pe2_s4/formal_ledger.jsonl", PREREG).splitlines()]
    assert len(pre) == 1505 and not any(e.get("name", "").startswith("s411_") for e in pre)
    assert subprocess.run(["git", "merge-base", "--is-ancestor", PREREG, REV], cwd=ROOT).returncode == 0
    assert "R-20" in show("docs/328_pe2_stage4_11_preregistration.md", PREREG)
    assert subprocess.run(["git", "cat-file", "-e", f"{PREREG}:results/pe2_s4/p1d_elaborations.jsonl"], cwd=ROOT, capture_output=True).returncode != 0


def test_results_and_accounting():
    L = [json.loads(l) for l in show("results/pe2_s4/formal_ledger.jsonl").splitlines()]
    assert L[:1505] == [json.loads(l) for l in show("results/pe2_s4/formal_ledger.jsonl", PREREG).splitlines()]
    res = {e["name"]: e for e in L if e.get("event") == "result" and e["name"].startswith("s411_")}
    assert {n: (e["class"], e["cost"]) for n, e in res.items()} == {"s411_cs_4x4k4": ("INFRA_FAILURE", 0.0)}
    assert "KeyError: 'mx_stream_p'" in res["s411_cs_4x4k4"]["data"]["detail"]
    nr = {e["name"] for e in L if e.get("event") == "not_run" and e["name"].startswith("s411_")}
    assert nr == {"s411_st_4x4k4", "s411_cb1_4x4k4", "s411_cb2_4x4k4", "s411_b1_4x4k4", "s411_b2_4x4k4"}
    assert not any(e.get("name", "").endswith(("16x16k128", "64x64k128")) and e["name"].startswith("s411_") for e in L)
    E = [json.loads(l) for l in show("results/pe2_s4/p1d_elaborations.jsonl").splitlines()]
    assert [(e["event"], e["ident"], e.get("outcome")) for e in E] == [("begin", "st:e2mut:4x4k4", None), ("end", "st:e2mut:4x4k4", "FAILED")]


def test_engines_unchanged_nothing_protected_touched():
    for p in ("pe2/stage4/rtl/mx_stream_p.v", "pe2/stage4.7/dk/mx_stream_pk.v"): assert show(p) == show(p, BASE)
    d = subprocess.run(["git", "diff", "--name-only", BASE, REV], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    assert not [x for x in d if x.startswith(("rtl/", "model/", "spec/", "legacy/", "provenance/", "pe2/")) or x in ("tools/vinfra.py", "tools/cprov.py")]
