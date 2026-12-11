"""DMA descriptor, version 1 (spec/dma_descriptor.yaml; docs/16)."""
import pytest

from conftest import HW4, HW8
from model.reference import memory_contract as MC


def test_layout_is_the_specification():
    F = MC.DESCRIPTOR["fields"]
    pos = 0
    for f in F:                                   # contiguous, no overlap, 128 bits
        assert f["lsb"] == pos; pos += f["width"]
    assert pos == MC.DESCRIPTOR["bits"] == 128
    assert {f["name"] for f in F} >= {"descriptor_id", "source_address", "destination_address", "transfer_length", "transfer_direction", "source_memory_space", "destination_memory_space", "dependency_id", "completion_id", "priority_or_criticality"}
    assert {f["port"] for f in F if f["status"] == "rtl"} == {"t_base", "t_words", "t_glg", "t_g0"}      # exactly the ports of l0_dma


def test_round_trip_and_rtl_ports():
    d = dict(version=1, transfer_length=40, destination_address=64, region_glg=2, region_g0=0, descriptor_id=3, dependency_id=255, completion_id=3, priority_or_criticality=2)
    u = MC.unpack(MC.pack(d))
    assert all(u[k] == v for k, v in d.items()) and u["transfer_direction"] == 0 and u["reserved"] == 0
    assert MC.rtl_ports(d) == dict(t_glg=2, t_g0=0, t_words=40, t_base=64)


@pytest.mark.parametrize("hw", [HW4, HW8], ids=["4 banks", "8 banks"])
def test_validation(hw):
    lg = hw["L0NB"].bit_length() - 1
    ok = dict(transfer_length=16, destination_address=8, region_glg=lg, region_g0=0)
    assert MC.validate(ok, hw) == list(range(8, 24))
    for bad, why in ((dict(ok, transfer_length=0), "at least one word"), (dict(ok, destination_address=MC.l0_words(hw) - 4), "beyond L0"), (dict(ok, region_glg=lg + 1), "does not fit"),
                     (dict(ok, region_g0=1), "does not fit"), (dict(ok, transfer_direction=1), "only"), (dict(ok, source_memory_space=1), "only"), (dict(ok, transfer_length=1 << 16), "does not fit")):
        with pytest.raises(MC.ContractError, match=why):
            MC.validate(bad, hw)


def test_events_are_ordered_and_release_is_by_completion():
    ev = [e["name"] for e in MC.DESCRIPTOR["events"]]
    assert ev == ["descriptor_acceptance", "transaction_issuance", "beat_acceptance", "data_delivery", "destination_write_commit", "descriptor_completion", "architectural_visibility", "dependency_release"]
    assert "descriptor_completion" in MC.DESCRIPTOR["release_rule"] and "never by beat_acceptance" in MC.DESCRIPTOR["release_rule"]
    assert set(MC.DESCRIPTOR["not_in_version_1"]) >= {"multicast", "scatter / gather", "format conversion"}


def test_physical_link_model_never_exceeds_its_width():
    for w in (1, 2, 4):
        for L in (MC.PhysicalLink(w), MC.PhysicalLink(w, "gated", on=3, period=8), MC.PhysicalLink(w, "credit", on=2, period=16, burst=4 * w, queue=8 * w), MC.PhysicalLink(w, "random", draws=list(range(97)))):
            p = L.pattern(400)
            assert max(p) <= w and sum(p) > 0
    c = MC.PhysicalLink(4, "credit", on=1, period=8, burst=16, queue=64).pattern(64)      # a burst of 16 words is produced upstream; the link still carries 4 per cycle
    assert max(c) == 4 and sum(c) == 8 * 16
