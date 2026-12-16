"""PE-1.5d step D1: the reference checker of the ownership contract (model/reference/own_contract.py), clause by clause, and its consistency
with the machine-readable contract. No RTL."""
import os, random, sys

import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
from model.reference import own_contract as O  # noqa: E402

SPEC = yaml.safe_load(open(os.path.join(ROOT, "spec", "pe1_5", "ownership_contract_v1_proposed.yaml")))


def up(entries=4, ports=2, cap=64, manage=(0, 1)):
    m = O.Own(entries, ports, cap)
    m.step(cfg={p: (0, cap, p in manage) for p in range(ports)})
    m.step(opening=range(ports))
    return m


def ctl(m, p, *a):
    return m.step(ctl={p: a})["ctl"][p]


def test_the_checker_agrees_with_the_machine_readable_contract():
    assert SPEC["revision"] == 5 and SPEC["status"].startswith("approved")
    assert set(SPEC["states"]) == {O.FREE, O.WRITING, O.SEALED, O.RETIRING}
    codes = {v["name"]: k for k, v in SPEC["refusal_codes"].items()}
    assert codes == dict(OWNER=O.OWNER, STATE=O.STATE, TOKEN=O.TOKEN, BOUNDS=O.BOUNDS, OVERLAP=O.OVERLAP, BUSY=O.BUSY, INUSE=O.INUSE, CONFIG=O.CONFIG)
    assert SPEC["control_channel"]["operations"] == [O.ACQUIRE, O.SEAL, O.RELEASE, O.QUERY]
    assert "RELEASE" not in SPEC["refusal_codes"][13]["what"]                    # BUSY is a SEAL code only: no RELEASE is refused for outstanding work
    assert SPEC["parameters"]["OWNR"]["working_value"] == 8 and SPEC["descriptors"]["decided"].startswith("Option B")


def test_an_acquire_naming_a_writer_that_is_no_port_is_refused_and_changes_nothing():      # AQ-1, revision 4 (docs/69 section 3.1)
    m = O.Own(2, 3, 16)
    m.step(cfg={p: (0, 16, True) for p in range(3)}); m.step(opening=[0, 1, 2])
    before = [dict(x) for x in m.e]
    r = m.step(ctl={0: (O.ACQUIRE, 0, 0, 8, 3, [1], 0)})
    assert r["ctl"][0][0] == O.OWNER and [dict(x) for x in m.e] == before
    assert SPEC["revision_4"]["acquire_refusal_order"] == ["RANGE", "OWNER", "OVERLAP", "INUSE"]
    assert m.step(ctl={0: (O.ACQUIRE, 0, 0, 8, 2, [1], 0)})["ctl"][0][0] == 0


def test_configuration_validity_and_the_window_boundaries():            # CF-1 to CF-7, FD17
    cap = 16
    m = O.Own(2, 2, cap)
    assert not m.can_open(0)                                                    # CF-5: no opening without a valid configuration
    m.step(opening=[0]); assert not m.open[0]
    for lo, hi, ok in ((0, 0, 1), (cap, cap, 1), (0, cap, 1), (3, 3, 1), (cap, cap + 1, 0), (cap + 1, cap + 1, 0), (1, 0, 0), (1, cap + 2, 0)):
        assert m.step(cfg={0: (lo, hi, True)})["cfg"][0] == ("ok" if ok else "CONFIG"), (lo, hi)
    m.step(cfg={0: (2, 10, True)}); before = m.pending[0]
    assert m.step(cfg={0: (1, 6 + cap, True)})["cfg"][0] == "CONFIG" and m.pending[0] == before      # CF-3, CF-6: rejected, nothing changed (the F-1 counterexample)
    m.step(opening=[0]); assert m.open[0] and m.window[0] == (2, 10, True)
    m.step(cfg={0: (0, 4, True)}); assert m.window[0] == (2, 10, True)                                 # CF-4: an update does not touch the active window
    d = O.Own(2, 1, cap); d.step(cfg={0: (5, 5, True)}); d.step(opening=[0])
    assert d.open[0] and d.step(rd={0: (0, 0, 5, 1)})["rd"][0] == O.RANGE                               # an open disabled port accepts nothing


def test_acquire_overlap_and_one_writer():                              # RG-2, AQ-1, PM-2, PM-3
    m = up()
    assert ctl(m, 0, O.ACQUIRE, 0, 0, 16, 1, [0], 0)[0] == 0
    assert ctl(m, 0, O.ACQUIRE, 1, 8, 24, 1, [0], 0)[0] == O.OVERLAP                                    # distinct identifiers, overlapping ranges
    assert ctl(m, 0, O.ACQUIRE, 0, 32, 48, 1, [0], 0)[0] == O.INUSE
    assert ctl(m, 0, O.ACQUIRE, 1, 16, 16, 1, [0], 0)[0] == O.RANGE
    assert m.step(wr={1: (0, 0, 0, 4)})["wr"][1] == 0 and m.step(wr={0: (0, 0, 4, 4)})["wr"][0] == O.OWNER
    assert m.step(rd={0: (0, 0, 0, 4)})["rd"][0] == O.STATE                                             # the dependent consumer of an incomplete destination
    assert m.step(rd={1: (0, 0, 0, 4)})["rd"][1] == 0                                                   # visibility is not permission: the writer reads what it wrote
    assert m.step(wr={1: (0, 1, 4, 4)})["wr"][1] == O.TOKEN and m.step(wr={1: (0, 0, 12, 8)})["wr"][1] == O.BOUNDS
    m.invariants()


def test_seal_busy_then_sealed_then_no_write():                         # AQ-2, PM-4, CT-3
    m = up(); ctl(m, 0, O.ACQUIRE, 0, 0, 16, 1, [0], 0)
    m.step(wr={1: (0, 0, 0, 8)})
    assert ctl(m, 1, O.SEAL, 0, 0, 0, 0, [], 0)[0] == O.BUSY
    o = m.step(wr_end=[1], ctl={1: (O.SEAL, 0, 0, 0, 0, [], 0)})
    assert o["ctl"][1][0] == O.BUSY                                                                     # the final decrement of the same cycle does not make it succeed (CT-7)
    o = m.step(wr={1: (0, 0, 8, 8)}, ctl={1: (O.SEAL, 0, 0, 0, 0, [], 0)})
    assert o["wr"][1] == 0 and o["ctl"][1][0] == O.BUSY                                                 # a request never loses to a control operation of its cycle
    m.step(wr_end=[1])
    assert ctl(m, 1, O.SEAL, 0, 0, 0, 0, [], 0)[0] == 0 and m.e[0]["state"] == O.SEALED
    assert m.step(wr={1: (0, 0, 0, 4)})["wr"][1] == O.STATE and m.step(rd={0: (0, 0, 0, 16)})["rd"][0] == 0
    m.invariants()


def test_release_retires_and_the_range_is_reusable_only_when_nothing_is_outstanding():      # AQ-4, AQ-5, AQ-6, AQ-8, FD4, FD13, FD14
    m = up(); ctl(m, 0, O.ACQUIRE, 0, 0, 16, 1, [0], 0); ctl(m, 1, O.SEAL, 0, 0, 0, 0, [], 0)
    o = m.step(rd={0: (0, 0, 0, 16)}, ctl={0: (O.RELEASE, 0, 0, 0, 0, [], 0)})
    assert o["rd"][0] == 0 and o["ctl"][0][0] == 0 and m.e[0]["state"] == O.RETIRING                     # accepted in the cycle of the RELEASE: counted
    assert ctl(m, 0, O.QUERY, 0, 0, 0, 0, [], 0)[1] == O.RETIRING                                        # RELEASE accepted, retirement not complete
    assert m.step(rd={0: (0, 0, 0, 4)})["rd"][0] == O.STATE
    assert ctl(m, 0, O.ACQUIRE, 1, 8, 24, 1, [0], 0)[0] == O.OVERLAP and ctl(m, 0, O.ACQUIRE, 0, 32, 48, 1, [0], 0)[0] == O.INUSE
    assert ctl(m, 1, O.SEAL, 0, 0, 0, 0, [], 0)[0] == O.STATE and m.e[0]["state"] == O.RETIRING          # a seal never revives a retiring region
    for _ in range(5):
        m.step(); assert m.e[0]["state"] == O.RETIRING                                                   # as long as the old read is outstanding
    m.step(rd_end=[0]); assert m.e[0]["state"] == O.RETIRING
    m.step(); assert m.e[0]["state"] == O.FREE and m.e[0]["gen"] == 1
    assert ctl(m, 0, O.ACQUIRE, 0, 8, 24, 1, [0], 0) == (0, O.FREE, 1)
    assert m.step(wr={1: (0, 0, 8, 4)})["wr"][1] == O.TOKEN                                              # the old token, inside the generation's range
    m.invariants()


def test_manager_flush_retires_and_a_foreign_write_completes_into_the_retiring_range():     # RS-3, FD12, FD20
    m = up(); ctl(m, 0, O.ACQUIRE, 0, 0, 16, 1, [0], 0)
    m.step(wr={1: (0, 0, 0, 8)})
    o = m.step(flush_start=[0], wr={1: (0, 0, 8, 8)})
    assert o["wr"][1] == 0 and m.e[0]["state"] == O.RETIRING and m.e[0]["cw"][1] == 2                    # CT-6
    assert m.step(wr={1: (0, 0, 0, 4)})["wr"][1] == O.STATE
    m.step(flush_done=[0]); m.step(); assert m.e[0]["state"] == O.RETIRING                               # port 1's writes are still outstanding
    m.step(wr_end=[1]); m.step(wr_end=[1]); assert m.e[0]["state"] == O.RETIRING
    m.step(); assert m.e[0]["state"] == O.FREE and m.e[0]["gen"] == 1
    w = up(); ctl(w, 0, O.ACQUIRE, 0, 0, 16, 1, [0], 0); w.step(wr={1: (0, 0, 0, 8)})
    w.step(flush_start=[1]); assert w.e[0]["state"] == O.WRITING                                         # RS-2: the writer's flush leaves the region WRITING
    assert ctl(w, 0, O.RELEASE, 0, 0, 0, 0, [], 0)[0] == 0
    w.step(); assert w.e[0]["state"] == O.RETIRING                                                       # the writer is still flushing: its write may still commit
    w.step(flush_done=[1]); w.step(); w.step(); assert w.e[0]["state"] == O.FREE
    m.invariants(); w.invariants()


def test_one_control_operation_per_cycle_and_l1_reset():                # CT-2, RS-4, TK-3
    m = up()
    o = m.step(ctl={0: (O.ACQUIRE, 0, 0, 16, 1, [0], 0), 1: (O.ACQUIRE, 1, 8, 24, 0, [1], 0)})
    assert sorted(v is None for v in o["ctl"].values()) == [False, True]
    o = m.step(ctl={1: (O.ACQUIRE, 1, 8, 24, 0, [1], 0)}); assert o["ctl"][1][0] == O.OVERLAP
    for _ in range(3):                                                                                   # three generations of entry 2
        ctl(m, 0, O.ACQUIRE, 2, 32, 48, 0, [1], m.e[2]["gen"]); ctl(m, 0, O.RELEASE, 2, 0, 0, 0, [], m.e[2]["gen"]); m.step(); m.step()
    assert m.e[2]["gen"] == 3
    m.step(l1_reset=True)
    assert all(x["state"] == O.FREE and x["gen"] == 0 for x in m.e) and not any(m.open) and m.pending == [None, None]
    m.step(cfg={0: (0, 64, True), 1: (0, 64, True)}); m.step(opening=[0, 1])
    assert ctl(m, 0, O.ACQUIRE, 0, 0, 16, 1, [0], 0) == (0, O.FREE, 0)
    assert m.step(wr={1: (0, 0, 0, 4)})["wr"][1] == 0                                                    # a token kept across the L1 reset MATCHES: no detection is claimed (TK-3)


def test_wraparound_aliases_without_the_lifetime_assumption():          # TK-3, TK-4: the expected counterexample, at the reference level
    m = O.Own(1, 2, 64, gw=1); m.step(cfg={0: (0, 64, True), 1: (0, 64, True)}); m.step(opening=[0, 1])
    ctl(m, 0, O.ACQUIRE, 0, 0, 16, 1, [0], 0)
    for _ in range(2):
        ctl(m, 0, O.RELEASE, 0, 0, 0, 0, [], m.e[0]["gen"]); m.step(); m.step(); ctl(m, 0, O.ACQUIRE, 0, 0, 16, 1, [0], 0)
    assert m.e[0]["gen"] == 0 and m.step(wr={1: (0, 0, 0, 4)})["wr"][1] == 0                             # the stale token of generation 0 is accepted after two releases


def test_random_sequences_keep_the_invariants():
    rng = random.Random(15)
    for trial in range(60):
        m = up(entries=4, ports=3, cap=32, manage=(0, 1, 2))
        for cyc in range(300):
            kw = {}
            if rng.random() < 0.5:
                p = rng.randrange(3); kw["ctl"] = {p: (rng.choice([O.ACQUIRE, O.SEAL, O.RELEASE, O.QUERY]), rng.randrange(4), rng.randrange(32), rng.randrange(33), rng.randrange(3), [rng.randrange(3)], rng.randrange(16))}
            for k in ("rd", "wr"):
                if rng.random() < 0.5:
                    p = rng.randrange(3); e = rng.randrange(4); kw[k] = {p: (e, m.e[e]["gen"] if rng.random() < 0.8 else rng.randrange(16), rng.randrange(32), rng.randrange(1, 9))}
            kw["rd_end"] = [p for p in range(3) if m.rdq[p] and not m.flushing[p] and rng.random() < 0.3]
            kw["wr_end"] = [p for p in range(3) if m.wrq[p] and not m.flushing[p] and rng.random() < 0.3]
            if rng.random() < 0.03:
                p = rng.randrange(3)
                if m.open[p]:
                    kw["flush_start"] = [p]
            kw["flush_done"] = [p for p in range(3) if m.flushing[p] and rng.random() < 0.5]
            kw["opening"] = [p for p in range(3) if not m.open[p] and not m.flushing[p] and rng.random() < 0.3]
            for k in ("rd", "wr"):                                                # a flushing or closed port issues nothing
                kw[k] = {p: v for p, v in kw.get(k, {}).items() if m.open[p] and p not in kw.get("flush_start", [])}
            m.step(**kw); m.invariants()
