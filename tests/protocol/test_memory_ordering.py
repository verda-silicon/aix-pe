"""Memory ordering and visibility rules (spec rules MO1 to MO5; docs/17) as the reference model states them, independent of any simulation."""
from conftest import HW4
from model.reference import memory_contract as MC


def test_rules_are_in_the_specification():
    R = MC.CONTRACT["rules"]
    assert all(k in R for k in ("RV1", "RV2", "RV3", "CT1", "CT2", "CT3", "CT4", "CP1", "CP2", "CP3", "CP4", "MO1", "MO2", "MO3", "MO4", "MO5"))
    assert "not part of the contract" in R["MO1"]                    # a same-address read / write collision has no defined result
    ch = {c["name"]: c for c in MC.CONTRACT["channels"]}
    assert ch["dma_completion"]["rules"] == ["CP1", "CP2", "CP3", "CP4"] and ch["dma_link"]["rules"] == ["CT1", "CT2", "CT3", "CT4"]
    assert {c["status"] for c in ch.values()} == {"rtl", "spec"} and ch["l1_request"]["status"] == "spec" and ch["dma_egress"]["status"] == "spec"
    for c in ch.values():
        if c["class"] == "ready_valid" and c["status"] == "rtl":
            assert c["stability"] == ["RV2", "RV3"] and "reset" in c
    assert "NOT reset" in " ".join(MC.CONTRACT["reset"]["semantics"])
    assert [m["name"] for m in MC.CONTRACT["physical_link"]["models"] if not m["legal"]] == ["L2_gated_historical", "L0_abstract"]      # the historical gated sender and the historical credit model are not legal links


def _log(tmp, lines):
    p = tmp / "x.log"; p.write_text("\n".join(lines + [f"M {a} {'0' * 16}" for a in range(256) if a not in MEM] + [f"M {a} {MEM[a]}" for a in MEM] + ["end 20"]) + "\n"); return str(p)


MEM = {}


def test_visibility_and_write_order(tmp_path):
    """a read granted the cycle after a commit returns the new data (MO2); two writes to one address apply in grant order (MO3)"""
    stim = tmp_path / "s.stim"
    stim.write_text("C 4 0 2 1 3 1\nZ 100\nE\nP 1 4\nD 0 0 1 2 0\nW 1111111111111111\nX 6 0 2222222222222222\n")
    MEM.clear(); MEM[0] = "2222222222222222"
    ok = ["dacc 1 0", "ltake 1 1", "dtake 2 1", "wr 3 1 0 1111111111111111 ff", "ddone 3", "rd 4 0", "rdata 5 0 1111111111111111", "wr 6 3 0 2222222222222222 ff", "rd 7 0", "rdata 8 0 2222222222222222"]
    assert MC.check_log(str(stim), _log(tmp_path, ok), HW4)["passed"]
    stale = [l.replace("rdata 8 0 2222222222222222", "rdata 8 0 1111111111111111") for l in ok]
    assert any("MO2" in v for v in MC.check_log(str(stim), _log(tmp_path, stale), HW4)["violations"])
    same = [l.replace("rd 4 0", "rd 3 0").replace("rdata 5 0", "rdata 4 0") for l in ok]          # read granted in the cycle of the commit: a collision, data not defined
    r = MC.check_log(str(stim), _log(tmp_path, same), HW4)
    assert r["hazards"] == 1 and any("MO1" in v for v in r["violations"])
    assert MC.check_log(str(stim), _log(tmp_path, same), HW4, expect_hazards=True)["passed"]      # the data of a colliding read is not checked


def test_partial_write_masks():
    hw = dict(HW4, L0MASKG=1)
    assert MC.mask_for(3, hw) == 0b111 and MC.check_transfer(0, 11, hw) == (0, 2, 3)      # a row of 11 bytes: one full word and a last word of 3 bytes (MO4)
