"""PE-1.3 contract version 2 (docs/25): the descriptor record, the reference checker on tampered logs, and the protocol pair on the development point."""
import json, os, sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools"), ROOT]
import bidir as B  # noqa: E402
from model.reference import bidir_contract as BC, dma_descriptor_v2 as DV, memory_contract as MC  # noqa: E402

HW = dict(B.DEV)


def test_version_1_descriptors_mean_the_same_in_version_2():
    d1 = dict(version=1, region_glg=2, region_g0=0, transfer_length=37, destination_address=96, descriptor_id=5, dependency_id=255, completion_id=3, priority_or_criticality=2)
    v = MC.pack(d1)
    d2 = DV.unpack(v)
    assert d2["transfer_direction"] == 0 and d2["l0_address"] == 96 and d2["transfer_length"] == 37 and d2["region_glg"] == 2 and d2["descriptor_id"] == 5 and d2["last_word_bytes"] == 0
    p = DV.ports(d2)
    assert p["port"] == "dt" and (p["dt_base"], p["dt_words"], p["dt_glg"], p["dt_g0"]) == (96, 37, 2, 0) and p["l1_read_address"] is None
    assert {f["name"]: (f["lsb"], f["width"]) for f in DV.SPEC["fields"]} == {DV.V1.get(f["name"], f["name"]): (f["lsb"], f["width"]) for f in MC.DESCRIPTOR["fields"]}      # the same bits


def test_version_2_round_trip_and_ports():
    d = dict(transfer_direction=1, source_memory_space=0, destination_memory_space=1, l0_address=128, transfer_length=9, last_word_bytes=3, region_glg=1, region_g0=2, l1_address=4096, descriptor_id=200)
    u = DV.unpack(DV.pack(d))
    assert all(u[k] == v for k, v in d.items()) and u["version"] == 2
    assert DV.ports(u) == dict(port="ot", ot_base=128, ot_words=9, ot_last=3, ot_glg=1, ot_g0=2, ot_l1=4096, ot_id=200)
    with pytest.raises(DV.DescriptorError):
        DV.pack(dict(d, transfer_direction=2))
    with pytest.raises(DV.DescriptorError):
        DV.unpack(MC.pack(dict(version=1, transfer_length=1)) | (1 << 4))      # a version-1 record with direction 1


def test_legality_is_what_the_engine_refuses():
    ok = dict(transfer_direction=1, l0_address=96, transfer_length=4, region_glg=2, region_g0=0, l1_address=4096, last_word_bytes=0, source_memory_space=0)
    assert DV.check(ok, HW) == []
    for bad in (dict(transfer_length=0), dict(region_glg=3), dict(region_g0=4, region_glg=0), dict(l0_address=HW["L0NB"] * HW["L0DEPTH"] - 2, transfer_length=8), dict(last_word_bytes=HW["L0WB"] + 1), dict(l1_address=4097)):
        assert DV.check(dict(ok, **bad), HW), bad


def test_every_rule_of_the_specification_is_in_the_document():
    import yaml
    doc = open(os.path.join(ROOT, "docs", "25_bidirectional_dma.md")).read() + open(os.path.join(ROOT, "docs", "26_l0_read_arbitration.md")).read()
    spec = yaml.safe_load(open(os.path.join(ROOT, "spec", "memory_contract_v2.yaml")))
    assert spec["version"] == 2 and all(r["id"] in doc for r in spec["rules"]) and all(c["name"] in doc for c in spec["channels"])


@pytest.fixture(scope="module")
def runs():
    out = os.path.join(ROOT, "build", "test_bidir")
    return {r["scenario"]: r for r in B.run(points=["ordered_r3"], out=out)}, out


def test_every_scenario_passes_in_both_benches(runs):
    R, _ = runs
    assert len(R) == 20 and all(r["passed"] and r["cpp_equals_sv"] for r in R.values()), [k for k, r in R.items() if not r["passed"]]
    assert R["refused_descriptors"]["refused"] == 5 and R["refused_descriptors"]["completions_out"] == 3      # five illegal descriptors of eight
    assert R["reset_stale_acknowledgment"]["ignored_acknowledgments"] > 0 and R["reset_during_transfers"]["resets"] == 1
    assert all(r["stored_plus_reserved_max"] <= HW["DORW"] for r in R.values())


def test_the_logs_are_those_recorded(runs):
    R, _ = runs
    rec = {r["scenario"]: r for r in json.load(open(os.path.join(ROOT, "results", "pe1_3", "protocol", "protocol.json")))["rows"] if r["point"] == "ordered_r3"}
    assert all(R[k]["stimulus_sha256"] == rec[k]["stimulus_sha256"] for k in R)
    if "5.054" in os.popen("verilator --version").read():      # the record is of the development simulator; tools/pe1_3.py quick compares it under the CI version
        assert all(R[k]["log_sha256"] == rec[k]["log_sha256"] for k in R)


def _log(name):
    S = B.scenarios(HW)[name]
    return S, open(os.path.join(B.P.BUILD, "bidir", "ordered_r3", name + ".cpp.log")).read().splitlines()


def test_the_checker_sees_tampered_logs(runs):
    """the reference checker is not vacuous: each manipulation of a passing log is reported"""
    S, L = _log("dma_out_only")
    assert BC.check(S["text"], L, HW) == []
    done = next(i for i, l in enumerate(L) if l.startswith("odone "))
    first_ack = next(i for i, l in enumerate(L) if l.startswith("kack "))
    cases = dict(
        completion_removed=[l for i, l in enumerate(L) if i != done],
        completion_twice=L[:done + 1] + [L[done]] + L[done + 1:],
        completion_without_acknowledgment=[l for i, l in enumerate(L) if i != first_ack],
        completion_before_commit=[("odone 3 " + l.split()[2]) if i == done else l for i, l in enumerate(L)],
        word_lost=[l for i, l in enumerate(L) if i != next(j for j, x in enumerate(L) if x.startswith("ew "))],
        words_swapped=(lambda e: [L[e[1]] if i == e[0] else L[e[0]] if i == e[1] else l for i, l in enumerate(L)])([j for j, x in enumerate(L) if x.startswith("ew ")][:2]),
        wrong_l1_address=[(" ".join(["cm", l.split()[1], str(int(l.split()[2]) + 8), l.split()[3]]) if l.startswith("cm ") and i == next(j for j, x in enumerate(L) if x.startswith("cm ")) else l) for i, l in enumerate(L)],
        l1_byte_changed=[("L " + l.split()[1] + " " + f"{int(l.split()[2], 16) ^ 1:02x}") if l.startswith("L ") and i == next(j for j, x in enumerate(L) if x.startswith("L ")) else l for i, l in enumerate(L)],
        reservation_exceeded=[("RSV 17" if l.startswith("RSV ") else l) for l in L],
        monitor_violation=[("PROTO2 5 3 1" if l.startswith("PROTO2 5 ") else l) for l in L],
        response_dropped=L[:done] + ["drop 9"] + L[done:],
    )
    for name, log in cases.items():
        assert BC.check(S["text"], log, HW), name
