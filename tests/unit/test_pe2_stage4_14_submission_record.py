"""Record of the Stage 4.14 submission (docs/345) at the fixed revision 1ff27ff: both preregistrations (d45bf66) before execution; A1 s414_cs_4x4k4 INFRA_FAILURE at
0 s with its batch stopped; Route C five checks with their classes and 22.2 s; elaboration counts; nothing earlier in either ledger rewritten; E2, the intermediate and
the shared harnesses unchanged; nothing merged."""
import json, subprocess, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REV, PREREG, BASE = "1ff27ff", "d45bf66", "e491cdc"
show = lambda p, r=REV: subprocess.run(["git", "show", f"{r}:{p}"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
LED = "results/pe2_s4/formal_ledger.jsonl"; ELAB = "results/pe2_s4/p1d_elaborations.jsonl"


def test_preregistration_before_execution():
    pre = show(LED, PREREG).splitlines(); post = show(LED).splitlines()
    assert post[:len(pre)] == pre and not any('"s414' in l for l in pre)
    assert subprocess.run(["git", "merge-base", "--is-ancestor", PREREG, REV], cwd=ROOT).returncode == 0
    for d, r in (("docs/341_pe2_stage4_14_a1_preregistration.md", "R-23"), ("docs/342_pe2_stage4_14_route_c_preregistration.md", "R-24"), ("docs/343_pe2_structural_evidence_audit.md", "R-24")):
        assert r in show(d, PREREG)
    e = show(ELAB, PREREG).splitlines(); assert show(ELAB).splitlines()[:len(e)] == e


def test_results_and_accounting():
    L = [json.loads(l) for l in show(LED).splitlines()]
    res = {e["name"]: (e["class"], e["cost"]) for e in L if e.get("event") == "result" and e["name"].startswith("s414")}
    assert res == {"s414_cs_4x4k4": ("INFRA_FAILURE", 0.0), "s414c_drc_base_4x4k4": ("PASS", 15.8), "s414c_drc_ind_4x4k4": ("PASS", 2.2), "s414c_drc_cover_4x4k4": ("PASS", 3.3),
                   "s414c_drc_canary_4x4k4": ("EXPECTED_NEGATIVE", 0.5), "s414c_lw_canary_4x4k4": ("EXPECTED_NEGATIVE", 0.4)}
    assert round(sum(c for n, (k, c) in res.items()), 1) == 22.2
    nr = {e["name"] for e in L if e.get("event") == "not_run" and e["name"].startswith("s414_")}
    assert nr == {"s414_cb1_4x4k4", "s414_cb2_4x4k4", "s414_s1_4x4k4", "s414_b1_4x4k4", "s414_s2_4x4k4", "s414_b2_4x4k4"}
    E = [json.loads(l) for l in show(ELAB).splitlines()]
    b = [(e["alloc"], e["ident"]) for e in E if e["event"] == "begin"]
    assert [x for x in b if x[0] == "S411-4"] == [("S411-4", "st:e2mut:4x4k4"), ("S411-4", "a1:cs:4x4k4")]
    assert [x[1] for x in b if x[0] == "S414-C"] == ["c:drc:4x4k4", "c:drcv:4x4k4", "c:drcv_c:4x4k4", "c:lwc:4x4k4"]


def test_engines_and_harnesses_unchanged():
    for p in ("pe2/stage4/rtl/mx_stream_p.v", "pe2/stage4.7/dk/mx_stream_pk.v", "formal/pe2_s4/engp_props.vh", "formal/pe2_p1/kl_top.sv", "formal/pe2_p1/kl_bnd.sv", "formal/pe2_s45/fc_top_lw.sv"):
        assert show(p) == show(p, BASE)
    assert show("formal/pe2_p1/fc_top_lwk.sv") == show("docs/fragments/325_p1b_draft/fc_top_lwk.sv.txt")
    d = subprocess.run(["git", "diff", "--name-only", BASE, REV], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    assert not [x for x in d if x.startswith(("rtl/", "model/", "spec/", "legacy/", "provenance/", "pe2/")) or x in ("tools/vinfra.py", "tools/cprov.py")]
    assert [x for x in d if x.startswith("formal/")] == ["formal/pe2_p1/fc_top_lwk.sv"]
