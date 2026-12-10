"""Workload format: the committed set, the round trip through the SV bench's files, the reference model on every tile."""
import os, tempfile

import pytest

from conftest import INDEX, ROOT, WLDIR
import workload as WL
from model.reference import pe_ref as REF

IDS = [w["file"][:-8] for w in INDEX]


@pytest.mark.parametrize("ent", INDEX, ids=IDS)
def test_committed_workload_is_what_the_index_says(ent):
    w = WL.load(os.path.join(WLDIR, ent["file"]))
    assert WL.digest(w) == ent["sha256"] and len(w["tiles"]) == ent["tiles"] and w["source"]["expected_cycles"] == ent["expected_cycles"]
    assert w["source"]["commit"] == "7d3cf502a5919f8ba50bd1537a9d93cef6b45113"


@pytest.mark.parametrize("ent", INDEX, ids=IDS)
def test_round_trip_through_the_bench_files(ent):
    """workload -> run files of the SV bench -> workload: nothing is lost or changed"""
    w = WL.load(os.path.join(WLDIR, ent["file"]))
    d = tempfile.mkdtemp()
    WL.to_legacy(w, d, "x")
    hw = w["hardware"]
    run = dict(id="x", R=hw["R"], C=hw["C"], KMAX=hw["KMAX"], F=hw["F"], seed=w["sim"]["seed"], cyc=w["sim"]["options"].get("cyc"), opts=dict({k: v for k, v in w["sim"]["options"].items() if k != "cyc"}, maxcyc=w["sim"]["max_cycles"]),
               feed=dict({k: hw[k] for k in WL.HW_DEFAULT}, WBK=1))
    b = WL.from_legacy(run, d, description=w["description"], source=w["source"])
    b["id"] = w["id"]
    assert b == w


@pytest.mark.parametrize("ent", INDEX, ids=IDS)
def test_expected_rows_are_the_reference_model(ent):
    """FUNCTIONAL-SIMULATED: every tile's expected rows recomputed from its operand blocks"""
    w = WL.load(os.path.join(WLDIR, ent["file"]))
    assert REF.check_expected(w) == []


def test_the_set_covers_what_the_brief_lists():
    cov = " | ".join(c for w in INDEX for c in w["covers"])
    for need in ("FULL", "independent SPLIT", "shared-operand SPLIT", "resident operands", "fresh operands", "dependency chain", "DMA refill", "unary vector traffic", "binary vector traffic", "four banks", "eight banks",
                 "W0", "W2", "W3", "width-limited DMA ingress", "randomized backpressure"):
        assert need in cov, need
