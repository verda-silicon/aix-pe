"""Record of the Stage 4.12 submission (docs/336) at the fixed revision 9ff580b: preregistration (292bf38) before execution; the one executed check s412_csr_4x4k4
INFRA_FAILURE at 0 s with the batch stopped; no elaboration (analysis events only, counted 0); nothing earlier in either ledger rewritten; E2 and the intermediate
unchanged; formal/pe2_s4/engp_props.vh untouched; nothing merged."""
import json, subprocess, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REV, PREREG, BASE = "9ff580b", "292bf38", "f63bac4"
show = lambda p, r=REV: subprocess.run(["git", "show", f"{r}:{p}"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
LED = "results/pe2_s4/formal_ledger.jsonl"; ELAB = "results/pe2_s4/p1d_elaborations.jsonl"


def test_preregistration_before_execution():
    pre = [json.loads(l) for l in show(LED, PREREG).splitlines()]
    assert len(pre) == 1514 and not any(e.get("name", "").startswith("s412_") for e in pre)
    assert subprocess.run(["git", "merge-base", "--is-ancestor", PREREG, REV], cwd=ROOT).returncode == 0
    assert "R-21" in show("docs/333_pe2_stage4_12_s411r_preregistration.md", PREREG)
    assert len(show(ELAB, PREREG).splitlines()) == 2


def test_results_and_accounting():
    L = [json.loads(l) for l in show(LED).splitlines()]
    assert L[:1514] == [json.loads(l) for l in show(LED, PREREG).splitlines()]
    res = {e["name"]: e for e in L if e.get("event") == "result" and e["name"].startswith("s412_")}
    assert {n: (e["class"], e["cost"]) for n, e in res.items()} == {"s412_csr_4x4k4": ("INFRA_FAILURE", 0.0)}
    assert "not exactly the injected deltas" in res["s412_csr_4x4k4"]["data"]["detail"]
    nr = {e["name"] for e in L if e.get("event") == "not_run" and e["name"].startswith("s412_")}
    assert nr == {"s412_st_4x4k4", "s412_cb1_4x4k4", "s412_cb2_4x4k4", "s412_b1_4x4k4", "s412_b2_4x4k4"}
    assert not any(e.get("name", "").startswith("s412_") and e["name"].endswith(("16x16k128", "64x64k128")) for e in L)
    E = [json.loads(l) for l in show(ELAB).splitlines()]
    assert E[:2] == [json.loads(l) for l in show(ELAB, PREREG).splitlines()]
    assert [(e["event"], e.get("counted")) for e in E[2:]] == [("analysis", 0), ("analysis_end", 0)] and not [e for e in E if e["event"] == "begin" and e["ident"] != "st:e2mut:4x4k4"]


def test_engines_unchanged_nothing_protected_touched():
    for p in ("pe2/stage4/rtl/mx_stream_p.v", "pe2/stage4.7/dk/mx_stream_pk.v", "formal/pe2_s4/engp_props.vh", "formal/pe2_p1/kl_top.sv", "formal/pe2_p1/kl_bnd.sv", "tools/pe2_s411_formal.py"):
        assert show(p) == show(p, BASE)
    d = subprocess.run(["git", "diff", "--name-only", BASE, REV], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    assert not [x for x in d if x.startswith(("rtl/", "model/", "spec/", "legacy/", "provenance/", "pe2/", "formal/")) or x in ("tools/vinfra.py", "tools/cprov.py")]
