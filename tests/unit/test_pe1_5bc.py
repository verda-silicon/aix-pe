"""PE-1.5b and PE-1.5c (docs/57 to docs/59): the modelling framework, the new planner and the independent legality checker, on a workload made
here by hand (no generator, no RTL, no build directory).

VB6  the scheduling model runs with no RTL trace as input; model/cycle/l1cyc.py and trace.py are those of the tag pe1_4-closure
VB7  one configuration interface: the analytical, the cycle and the planner layers read the same definitions; no second copy of a width or a capacity
VC2  the checker rejects seeded illegal plans, one per rule      VC3  the planner: eviction, re-fetch, repeated use, the capacity limit, refusal with a reason
"""
import copy, os, subprocess, sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools"), ROOT]
from model.config import PEConfig, WorkloadView, schema  # noqa: E402
from model.cycle import sched as SC  # noqa: E402
from model.planner import plan as PL, legality as LG  # noqa: E402
from model.analytical import roofline as RF, memory_bounds as MB, traffic as TF  # noqa: E402

WB = 64
HW = dict(R=64, C=64, KMAX=128, F=4, NC=2, NP=1, L0NB=8, L0WB=WB, L0DEPTH=512, INGNI=4, DONO=4, DMA=1, DMAO=1, L1=1, L1NB=8, L1DEPTH=16, L1TP=1, L1RLAT=1, L1NP=2, L1NLR=4, L1NLW=4, L1RQ=4, L1WQ=4, L1RB=16, L1WF=16, L1POL=1, L1BND=16,
          L1CV=2, DMAC=1, DIDQ=4, DIOQ=2)


def tiny(visits=(0, 1, 2, 0, 1, 2), m=4, k=64, n=32, depth=16):
    """one tile per visit of a weight group: a new M x K block (A) and a K x N block (B) per tile; the B words of a later visit of a group are those of
    its first visit. Slots alternate (two per kind), as the imported planner's do. Unique L1 addresses, no plan."""
    aw, bw = -(-m * k * 2 // WB), -(-k * n * 2 // WB)
    tiles, xf, data, sched, eg, obj, first = [], [], [], [], [], {}, {}
    for i, g in enumerate(visits):
        tiles.append(dict(id=i, segment=0, partition=0, full=1, shared_b=0, m=m, k=k, n=n, a=i, b=i, arrival=0, result_base=1024 + (i % 2) * 8, result_stride=2, result_nbytes=n * 4, expected=""))
        for kind, words, slot in (("A", aw, i % 2), ("B", bw, 2 + i % 2)):
            off = len(data)
            if kind == "B" and g in first:
                data += data[first[g]:first[g] + words]
            else:
                data += [f"{kind}{i:03d}{j:04d}" for j in range(words)]
                if kind == "B":
                    first[g] = off
            xf.append(dict(id=len(xf), kind=kind, block=i, slot=slot, base=slot * 64, words=words, after_tile=i - 2, glg=3, g0=0, initial=0, payload_bytes=words * WB, data_offset=off))
            sched += [dict(kind=kind, block=i, beat=j, shift=0, nbytes=256, words=[0]) for j in range(-(-words // 4))]
        obj[str(i)] = g
        eg.append(dict(id=i, base=1024 + (i % 2) * 8, words=m * 2, last_bytes=0, glg=3, g0=0, l1_address=65536 + i * 512, after_tile=i, after_dma=-1, not_before_cycle=0, hold_tiles=[i + 2] if i + 2 < len(visits) else []))
    return dict(format="aix-pe-workload", version=1, id="tiny", description="", source={}, hardware=dict(HW, L1DEPTH=depth), sim=dict(seed=1, max_cycles=100000, options=dict(lkpw=4, l1iw=4, l1on=1)), operands=dict(A=[], B=[]), tiles=tiles,
                dependencies=dict(A=[], B=[]), memory_image=[], operand_schedule=sched, dma=dict(transfers=xf, data=data), egress=eg, objects=dict(B=obj))


def planned(policy=None, ext=None, **kw):
    w = tiny(**kw)
    p = PL.make_plan(w, policy)
    return PL.apply(w, p, ext), p


# ------------------------------------------------------------------ VB6, VB7
def test_the_scheduling_model_needs_no_trace_and_the_closure_models_are_unchanged():
    w, _ = planned()
    r = SC.run(w)
    assert r["finished"] and r["total_cycles"] > 0 and not r["scope"]
    src = open(os.path.join(ROOT, "model", "cycle", "sched.py")).read()
    assert "read_trace" not in src and "tr[" not in src and ".dtx" not in src                      # no timeline of a run is read
    # rtl/ was in this list until stage d (docs/65), which changes RTL; what changed there is pinned by tests/unit/test_pe1_5a.py
    d = subprocess.run(["git", "diff", "--quiet", "pe1_4-closure", "--", "model/cycle/l1cyc.py", "model/cycle/trace.py", "legacy", "provenance"], cwd=ROOT)
    assert d.returncode == 0, "l1cyc.py, trace.py or the imported files differ from the tag pe1_4-closure"


def test_one_configuration_interface():
    w, _ = planned(ext=dict(words_per_cycle=2, on=8, period=32))
    cfg = PEConfig.from_workload(w)
    assert (cfg.l1_words, cfg.l1_bytes, cfg.word_bytes) == (8 * 16, 8 * 16 * WB, WB) and cfg.capacity_mode and (cfg.ext_width, cfg.ext_on, cfg.ext_period) == (2, 8, 32)
    assert cfg.dma_in_outstanding == 2 and cfg.dma_in_width == 4 and cfg.peak_macs_per_cycle == 64 * 64
    assert cfg.l1_read_latency == schema()["rtl"]["L1RLAT"]["default"]                              # a default comes from the schema file, not from a copy
    # the three layers see the same numbers: the L1 model's parameters, the Roofline's bandwidths, the plan's capacity
    s = SC.Sched(w)
    assert s.hw["NB"] == cfg.l1_banks and s.hw["DEPTH"] == cfg.l1_depth and s.ports[0]["iw"] == cfg.dma_in_width and s.ports[1]["ew"] == 2
    bw = RF.bandwidths(cfg, plan=True)
    assert bw["l1_to_l0"] == cfg.dma_in_width * WB and bw["external_to_l1"] == 2 * WB * 0.25
    assert w["capacity_plan"]["l1_words"] == cfg.l1_words
    for f in ("model/cycle/sched.py", "model/analytical/roofline.py", "model/analytical/memory_bounds.py", "model/analytical/traffic.py", "model/planner/plan.py"):
        t = open(os.path.join(ROOT, f)).read()
        assert 'h["L1NB"] * h["L1DEPTH"]' in t or "L1DEPTH" not in t, f                           # a model does not compute a capacity or a width of its own
        assert "INGNI" not in t and "DONO" not in t, f


def test_attribution_is_exclusive_and_complete():
    for ext in (None, dict(words_per_cycle=1), dict(words_per_cycle=4, on=64, period=256)):
        w, _ = planned(ext=ext)
        r = SC.run(w)
        assert r["finished"] and sum(r["wait_by_class"].values()) == r["matrix_wait_cycles"] and r["wait_by_class"]["unattributed"] == 0
        assert set(r["wait_by_class"]) == set(SC.PRIMARY) and not set(SC.PRIMARY) & set(SC.SECONDARY)
    slow = SC.run(planned(ext=dict(words_per_cycle=1))[0]); fast = SC.run(planned(ext=dict(words_per_cycle=4))[0])
    assert slow["total_cycles"] > fast["total_cycles"] and slow["wait_by_class"]["external_bandwidth"] > fast["wait_by_class"]["external_bandwidth"]


def test_relaxing_a_dependency_class_never_slows_the_run():
    w, _ = planned(ext=dict(words_per_cycle=1))
    base = SC.run(w)["total_cycles"]
    for c in SC.RELAX:
        assert SC.run(w, relax=(c,))["total_cycles"] <= base, c


def test_bounds_enclose_the_model_and_the_roofline_orders_the_rates():
    for pol, ext in ((None, None), (dict(alloc="cache", reuse=True, evict="lru"), dict(words_per_cycle=1))):
        w, _ = planned(pol, ext)
        b, r = MB.bounds(w), SC.run(w)
        assert b["lower"] <= r["total_cycles"] <= b["upper"], (b["lower"], r["total_cycles"], b["upper"])
        rf = RF.roofline(w)
        assert rf["roofline_macs_per_cycle"] <= rf["roofs_macs_per_cycle"]["mapping_bound"] <= rf["roofs_macs_per_cycle"]["theoretical_peak"]
        assert r["useful_macs"] / r["total_cycles"] <= rf["roofline_macs_per_cycle"] * 1.0000001
        assert rf["mapping"]["small_m"]["row_fraction"] == 4 / 64
    t = TF.traffic(planned(dict(alloc="cache", reuse=True, evict="lru"), depth=64)[0])
    assert t["reuse"]["l1_reuse"] > 1 and t["bytes"]["external_to_l1"]["weight"] < t["bytes"]["l1_to_l0"]["weight"]      # the L1 as a cache: fewer bytes from outside than into the L0


# ------------------------------------------------------------------ VC3: the planner
def test_planner_reuse_eviction_refetch_and_the_capacity_limit():
    big, pb = planned(dict(alloc="cache", reuse=True, evict="lru", result_region="fit"), depth=64)       # every weight fits: each group fetched once
    assert pb["statistics"]["hits"] == 3 and pb["statistics"]["refetches"] == 0 and LG.check(big)["legal"]
    small, ps = planned(dict(alloc="cache", reuse=True, evict="lru", result_region="fit"), depth=16)     # 128 words: eviction and re-fetch
    assert ps["statistics"]["evictions"] > 0 and ps["statistics"]["refetches"] > 0 and LG.check(small)["legal"]
    _, pf = planned(dict(alloc="cache", reuse=True, evict="fifo", result_region="fit"), depth=16)
    _, po = planned(dict(alloc="cache", reuse=True, evict="belady", result_region="fit"), depth=16)
    assert po["statistics"]["refills"] <= min(ps["statistics"]["refills"], pf["statistics"]["refills"])     # the rule that knows the future fetches least
    ring, pr = planned(depth=16)
    assert pr["statistics"]["hits"] == 0 and pr["statistics"]["refills"] == 12 and LG.check(ring)["legal"]
    for pol in (dict(ahead=1), dict(ahead=2), dict(drain=("batch", 2), result_region="fit"), dict(drain=("lazy", 0.5)), dict(drain=("batch", 4))):
        w, _ = planned(pol, depth=16)
        assert LG.check(w)["legal"], pol
        assert SC.run(w)["finished"], pol
    with pytest.raises(PL.PlanError, match="does not fit"):
        planned(depth=4)                                                                               # 32 words: a 64-word weight block cannot be placed
    with pytest.raises(PL.PlanError, match="from the start"):
        w = tiny(); w["dma"]["transfers"][0]["initial"] = 1; PL.make_plan(w)
    exact, _ = planned(dict(alloc="cache", reuse=True, evict="lru", result_region="fit"), visits=(0, 1, 0, 1), depth=24)      # placement at the limit
    assert LG.check(exact)["legal"] and SC.run(exact)["finished"]


def test_the_imported_planner_is_not_used_or_changed_by_the_new_one():
    t = open(os.path.join(ROOT, "model", "planner", "plan.py")).read() + open(os.path.join(ROOT, "model", "planner", "legality.py")).read()
    assert "import p524e" not in t and "legacy" not in t.replace("through legacy/", "")
    assert "import plan" not in open(os.path.join(ROOT, "model", "planner", "legality.py")).read()       # the checker shares no code with the planner


# ------------------------------------------------------------------ VC2: seeded illegal plans, one per rule
def _first(w, kind):
    return next(i for i, o in enumerate(w["l1_system"]) if o["kind"] == kind)


def bug_c1(w):
    w["l1_system"][_first(w, "W")]["address"] = 10 ** 7


def bug_c2_wrong_refill(w):
    d = w["dma"]["transfers"][3]; d["after_sys"] = w["dma"]["transfers"][1]["after_sys"]; d["l1_phys"] = w["dma"]["transfers"][1]["l1_phys"]


def bug_c3_eviction_of_a_block_in_use(w):
    for o in w["l1_system"]:
        if o["kind"] == "W" and o["after_dma"]:
            o["after_dma"] = []


def bug_c4_result_never_drained(w):
    i = max(i for i, o in enumerate(w["l1_system"]) if o["kind"] == "R")
    del w["l1_system"][i]


def bug_c4_drain_before_its_result(w):
    i = max(i for i, o in enumerate(w["l1_system"]) if o["kind"] == "R")
    w["l1_system"][i]["after_egress"] = 0


def bug_c5_result_overwritten_before_its_drain(w):
    for e in w["egress"]:
        e["after_sys"] = []


def bug_c6_refetch_without_cause(w):
    ops = w["l1_system"]; i = _first(w, "W")
    ops.insert(i + 1, dict(ops[i], address=ops[i]["address"] + 64 * 64 * 4))
    for d in w["dma"]["transfers"]:
        d["after_sys"] += d["after_sys"] > i
    for e in w["egress"]:
        e["after_sys"] = [x + 1 for x in e["after_sys"]]


def bug_c7_circular_wait(w):
    ops = w["l1_system"]; i = _first(w, "R")
    ops[i]["after_egress"] = len(w["egress"]) - 1                    # the first drain waits for the last read-out, which waits (through the ring) for the first drain
    w["egress"][-1]["after_sys"] = [i]


def bug_c8_l0_block_overwritten_before_its_tile(w):
    w["dma"]["transfers"][4]["after_tile"] = -1


@pytest.mark.parametrize("bug,rule", [(bug_c1, "C1"), (bug_c2_wrong_refill, "C2"), (bug_c3_eviction_of_a_block_in_use, "C3"), (bug_c4_result_never_drained, "C4"), (bug_c4_drain_before_its_result, "C4"), (bug_c5_result_overwritten_before_its_drain, "C5"),
                                      (bug_c6_refetch_without_cause, "C6"), (bug_c7_circular_wait, "C7"), (bug_c8_l0_block_overwritten_before_its_tile, "C8")])
def test_the_checker_rejects_seeded_illegal_plans(bug, rule):
    w, _ = planned(dict(alloc="cache", reuse=True, evict="lru", result_region="fit") if rule in ("C2", "C3") else None, depth=16, visits=(0, 1, 2) * (4 if rule == "C5" else 2))      # twelve results wrap the result region
    assert LG.check(w)["legal"]
    x = copy.deepcopy(w); bug(x)
    r = LG.check(x)
    assert not r["legal"] and any(v.startswith(rule) for v in r["violations"]), (rule, r["violations"][:3])


def test_the_four_quantities_are_separate():
    w, _ = planned(dict(alloc="cache", reuse=True, evict="lru", result_region="fit"), depth=16)
    q = LG.check(w)["quantities"]
    assert q["address_footprint_planned"] <= q["l1_bytes"] < q["address_footprint_unique"]             # a footprint is not a working set
    assert q["cumulative_l1_to_l0"] > q["distinct_operand_bytes"] > q["live_working_set_peak"] > 0 and q["objects_used_more_than_once"] == 3
    assert q["live_at_peak"]["resident_weights"] + q["live_at_peak"]["resident_activations"] + q["live_at_peak"]["live_results"] == q["live_working_set_peak"]
    r = SC.run(w, record=True)
    a = LG.residency(w, r["times"])
    assert a["peak_occupied_bytes"] <= q["l1_bytes"] and a["mean_useful_bytes"] <= a["mean_occupied_bytes"] <= a["peak_occupied_bytes"] and a["mean_bytes"]["dead"] >= 0


# ------------------------------------------------------------------ PE-1.5d.0: arena-level planning (docs/64; exploratory, model only)
def test_arena_plans_are_safe_and_respect_whole_arena_sealing():
    from model.planner import arena as AR
    for cfg in (dict(operand_arenas=1, operand_tiles=1, result_arenas=1, result_readouts=1), dict(operand_arenas=2, operand_tiles=2, result_arenas=2, result_readouts=2),
                dict(operand_arenas=1, operand_tiles=1, result_arenas=1, result_readouts=2, cache_arenas=2)):
        w0 = tiny(depth=64)
        p = AR.make_plan(w0, cfg); w = PL.apply(w0, p)
        lg = LG.check(w)
        assert lg["safe"], (cfg, lg["violations"][:2])
        r = SC.run(w)
        assert r["finished"] and r["wait_by_class"]["unattributed"] == 0, cfg
        ops = w["l1_system"]
        for a in p["arenas"]:                                          # a transfer waits for the LAST refill of its arena generation
            if a["kind"] != "result":
                seal = max(i for i, o in enumerate(ops) if o["kind"] == "W" and o["dma"] in a["members"])
                assert all(d["after_sys"] == seal for d in w["dma"]["transfers"] if d["id"] in a["members"]), cfg
        assert p["statistics"]["control_operations"] == 3 * p["statistics"]["arena_generations"]
    one = SC.run(PL.apply(tiny(depth=64), AR.make_plan(tiny(depth=64), dict(operand_arenas=1, operand_tiles=1, result_arenas=1, result_readouts=1))))["total_cycles"]
    blk = SC.run(planned(depth=64)[0])["total_cycles"]
    assert one >= blk                                                  # one operand arena and one result arena cannot beat the block-level plan
    with pytest.raises(PL.PlanError):
        AR.make_plan(tiny(depth=16), dict(operand_arenas=8, operand_tiles=4, result_arenas=8, result_readouts=4))      # the arenas do not fit 128 words


def test_the_checker_accepts_a_later_seal_and_rejects_an_earlier_one():
    from model.planner import arena as AR
    w0 = tiny(depth=64)
    w = PL.apply(w0, AR.make_plan(w0, dict(operand_arenas=2, operand_tiles=2, result_arenas=2, result_readouts=2)))
    assert LG.check(w)["safe"]
    x = copy.deepcopy(w)
    d = next(d for d in x["dma"]["transfers"] if d["after_sys"] > 0 and x["l1_system"][d["after_sys"]]["dma"] != d["id"])
    d["after_sys"] = 0 if x["l1_system"][0]["dma"] != d["id"] else 1    # waits for a refill issued before its own: it could read before its block is in
    own = next(i for i, o in enumerate(x["l1_system"]) if o["kind"] == "W" and o["dma"] == d["id"])
    if d["after_sys"] < own:
        r = LG.check(x)
        assert not r["safe"] and any(v.startswith("C2") for v in r["violations"])
