#!/usr/bin/env python3
"""Phase 5.2.3 harness: a banked L0 behind the operand feeder (docs/53).

    python3 tb/p523.py plan                 the run matrix (stages, workloads, L0 organisations, layouts, writers)
    python3 tb/p523.py contracts            the memory contracts and the layout / conflict tables of the compiler track
                                            -> results/phase5_2_3/contracts/*.json, compiler_track.json
    python3 tb/p523.py predict              cycle model on every planned run -> results/phase5_2_3/predictions.json
                                            (committed BEFORE the RTL runs; `held_out` marks configurations of a kind the
                                            model was never compared with when it was written)
    python3 tb/p523.py bench <stage>|all    RTL simulation of a stage -> results/phase5_2_3/workloads/<stage>/<run>/<configuration>/
    python3 tb/p523.py regress              L0 unit bench (randomized, word-level reference) and small engine runs on every
                                            kind of L0 -> results/phase5_2_3/rtl_tests.json
    python3 tb/p523.py mutants              seeded bugs in rtl/l0/*.v
    python3 tb/p523.py verify               the ideal-source runs of this phase against results/phase5_2_2 (same cycles)
    python3 tb/p523.py smoke                a few small runs, nothing written: the CI step

A run = (workload, feeder, L0 organisation, layout policy, background writer, engine configuration). Operand blocks of a
workload live in L0: "fresh" operands cycle through a pool of three blocks per partition and operand, so that the workload
fits the L0 capacity while every tile still loads new operands into the engine. Evidence class of the bench output:
RTL_SIMULATED.
"""
from __future__ import annotations

import csv, hashlib, io, json, math, os, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(__file__))
import p51, p521, p522  # noqa: E402
from model.aixv2 import p522_model as M, l0c  # noqa: E402

OUT = os.path.join(ROOT, "results", "phase5_2_3")
WORK = os.path.join(ROOT, "tb", "p523_work")
MODE = p521.MODE
M2, M1 = p522.M2, p522.M1
CLS2 = p522.CLS2 + ["WAIT_L0_RESPONSE"]
STAGES = {
    "ideal": "The ideal operand source of phase 5.2.2 on this phase's workloads (operand pools): the baseline every L0 is compared with",
    "organisation": "Equal-resource bank organisations, read only: one bus of read bandwidth (256 bytes per cycle at the target) and two",
    "access": "SRAM access semantics: read latency, acceptance rate of a bank, assembly slots of the reader, fixed lane wiring",
    "layout": "Compiler track: row-major, padded, bank-aware and swizzled layouts on interleaved and blocked address maps",
    "writes": "A rate-limited background writer: single-port against 1R1W banks, conflicting and non-conflicting banks, sequential / irregular, periodic / bursty",
    "feeder": "The original feeder (one B row per beat) and partition-local feeders on the banked L0; held-out configurations",
    "scale": "32x32 and the 64x64 target shape with a 256 KiB L0",
}
FEEDERS = {  # name -> (phase-5.2.2 candidate, description)
    "B1": ("B1_pf2_w2", "default: one shared port, 2 B rows per beat, B buffers written 2 rows per cycle"),
    "A": ("A_2c", "original: one shared port, 1 B row per beat"),
    "D": ("D_2c_pf2_par", "one port per partition, 2 B rows per beat (two L0 readers)"),
}


def cap_of(R):
    """L0 capacity, proportional to the operand blocks: 256 KiB at 64x64"""
    return 256 * 1024 * R * R // (64 * 64)


def org(name, nbx, wbx, **kw):
    """nbx banks of (wbx / 8) bus per word: the word is given in eighths of the bus so that an organisation exists at every array size"""
    return dict(dict(name=name, NB=nbx, wb8=wbx, RLAT=1, TP=1, MAP=0, ARB=0, ACC=1, FIXED=0, RB=6), **kw)


# organisation: banks x word, word in eighths of the bus (bus = 64 bytes at 16x16, 256 bytes at 64x64)
ORGS = {o["name"]: o for o in [
    # one bus of aggregate read bandwidth (256 B/cycle at the target)
    org("b2x128", 2, 4), org("b4x64", 4, 2), org("b8x32", 8, 1), org("b4x64_sp", 4, 2, TP=0), org("b8x32_sp", 8, 1, TP=0), org("b2x128_sp", 2, 4, TP=0),
    # two buses (512 B/cycle at the target)
    org("b4x128", 4, 4), org("b8x64", 8, 2), org("b16x32", 16, 1), org("b8x64_sp", 8, 2, TP=0), org("b4x128_sp", 4, 4, TP=0), org("b16x32_sp", 16, 1, TP=0),
    # access semantics on b4x64 and b8x64
    org("b4x64_r2", 4, 2, RLAT=2), org("b8x64_r2", 8, 2, RLAT=2), org("b4x64_acc2", 4, 2, ACC=2), org("b8x64_acc2", 8, 2, ACC=2),
    org("b4x64_rb2", 4, 2, RB=2), org("b4x64_rb3", 4, 2, RB=3), org("b4x64_rb4", 4, 2, RB=4), org("b4x64_rb8", 4, 2, RB=8), org("b4x64_r2_rb3", 4, 2, RLAT=2, RB=3),
    org("b4x64_fix", 4, 2, FIXED=1), org("b8x64_fix", 8, 2, FIXED=1),
    # blocked address map
    org("b4x64_blk", 4, 2, MAP=1), org("b8x64_blk", 8, 2, MAP=1),
    # single-port arbitration
    org("b4x64_sp_wf", 4, 2, TP=0, ARB=1), org("b4x64_sp_alt", 4, 2, TP=0, ARB=2), org("b8x64_sp_wf", 8, 2, TP=0, ARB=1), org("b8x64_sp_alt", 8, 2, TP=0, ARB=2),
    org("b8x64_sp_r2", 8, 2, TP=0, RLAT=2), org("b4x64_sp_acc2", 4, 2, TP=0, ACC=2),
]}


def l0_of(o, R, C):
    bus = 2 * 2 * C                           # bytes of the reference bus (2C elements)
    return l0c.l0_config(NB=o["NB"], WB=bus * o["wb8"] // 8, capacity=cap_of(R), RLAT=o["RLAT"], TP=o["TP"], MAP=o["MAP"], ARB=o["ARB"], ACC=o["ACC"], FIXED=o["FIXED"], RB=o["RB"])


def org_desc(o, R=64, C=64):
    l0 = l0_of(o, R, C)
    return dict(banks=l0["NB"], word_bytes=l0["WB"], depth_words=l0["DEPTH"], capacity_bytes=l0["capacity"], aggregate_bytes_per_cycle=l0["NB"] * l0["WB"] // l0["ACC"], port="1R1W" if l0["TP"] else "single port",
                read_latency=l0["RLAT"], accesses_per_cycle=1 / l0["ACC"], address_map="interleaved" if l0["MAP"] == 0 else "blocked", reader_slots=l0["RB"], lane_wiring="fixed" if l0["FIXED"] else "any lane to any bank",
                arbitration={0: "read first", 1: "write first", 2: "alternate"}[l0["ARB"]])


# background writer: rate in eighths of a bus per cycle (8 = 256 B/cycle at the target), address mode, burst, bank relation
def writer(rate8, mode="seq", burst=1, rel="any"):
    return dict(rate8=rate8, mode=mode, burst=burst, rel=rel)


def wname(w):
    if not w or not w["rate8"]:
        return ""
    return f"w{w['rate8'] * 32}{'i' if w['mode'] == 'irr' else ''}{'b' + str(w['burst']) if w['burst'] > 1 else ''}{'x' if w['rel'] == 'apart' else ''}"


def workloads():
    T = p51.tiles
    pre = lambda m, k, n, cnt, groups: [dict(count=cnt, m=m, k=k, n=n, res="weight", pool=3) for _ in range(groups)]
    stag = lambda cnt, m, k, n, d: dict(seed=3, segs=[dict(full=0, parts={"0": [dict(count=cnt, m=m, k=k, n=n, pool=3)], "1": [dict(count=1, m=m, k=k, n=n, arr=d), dict(count=cnt - 1, m=m, k=k, n=n, pool=3)]})])
    W = {
        "fresh_k32": dict(spec=T(16, 16, 32, 16, seed=32, pool=3), why="FULL 16 x 32 x 16, fresh (the target's proportion: K = bus)", ref="fresh_k32"),
        "fresh_k64": dict(spec=T(8, 16, 64, 16, seed=8, pool=3), why="FULL 16 x 64 x 16, fresh (K = two buses: two beats per A row)", ref="fresh_k64"),
        "split_k32": dict(spec=T(32, 8, 32, 16, full=0, split_both=True, seed=3, pool=3), why="SPLIT, independent weights, 8 x 32 x 16, fresh, in phase", ref="split_k32"),
        "split_k32_stag": dict(spec=stag(32, 8, 32, 16, 24), why="the same, partition 1 arriving 24 cycles later", ref=None),
        "split_shared_k32": dict(spec=T(32, 8, 32, 16, full=0, split_both=True, shared=1, seed=3, pool=3), why="SPLIT, shared weights, fresh", ref="split_shared_k32"),
        "prefill": dict(spec=dict(seed=41, segs=[dict(full=1, parts={"0": pre(16, 32, 16, 8, 4)})]), why="FULL prefill: 4 weight blocks x 8 token tiles 16 x 32 x 16", ref="prefill"),
        "fresh_k30": dict(spec=T(16, 16, 30, 16, seed=30, pool=3), why="FULL 16 x 30 x 16: A rows of 60 bytes, not a multiple of any word", ref=None),
        "fresh_n12": dict(spec=T(16, 16, 32, 12, seed=12, pool=3), why="FULL 16 x 32 x 12: B rows narrower than their slot (N < C)", ref=None),
    }
    for w in W.values():
        w.update(R=16, C=16, KMAX=128, opts={}, seed=1)
    W["s32_split_k64_stag"] = dict(spec=stag(12, 16, 64, 32, 48), why="32x32: SPLIT 16 x 64 x 32, independent weights, staggered", ref=None, R=32, C=32, KMAX=128, opts={}, seed=1)
    W["s32_fresh_k64"] = dict(spec=T(8, 32, 64, 32, seed=8, pool=3), why="32x32: FULL 32 x 64 x 32 fresh", ref=None, R=32, C=32, KMAX=128, opts={}, seed=1)
    W["t64_fresh_k128"] = dict(spec=T(8, 64, 128, 64, seed=8, pool=3), why="64x64 target: FULL 64 x 128 x 64 fresh", ref=None, R=64, C=64, KMAX=128, opts={}, seed=1)
    W["t64_split_k128_stag"] = dict(spec=stag(8, 32, 128, 64, 96), why="64x64 target: SPLIT 32 x 128 x 64, independent weights, staggered", ref=None, R=64, C=64, KMAX=128, opts={}, seed=1)
    W["t64_split_k100_stag"] = dict(spec=stag(8, 32, 100, 64, 80), why="64x64 target: SPLIT 32 x 100 x 64: A rows of 200 bytes", ref=None, R=64, C=64, KMAX=128, opts={}, seed=1)
    W["t64_split_k120_stag"] = dict(spec=stag(8, 32, 120, 64, 92), why="64x64 target: SPLIT 32 x 120 x 64: A rows of 240 bytes, which straddle five 64-byte words when packed row-major", ref=None, R=64, C=64, KMAX=128,
                                    opts={}, seed=1)
    return W


PRIMARY = ["fresh_k32", "fresh_k64", "split_k32", "split_k32_stag", "split_shared_k32", "prefill"]


def plan():
    P, seen = [], set()

    def add(stage, wl, feeder="B1", org=None, layout="padded", w=None, cfg=M2, held=False):
        key = (wl, feeder, org, layout, wname(w), cfg)
        if key not in seen:
            seen.add(key); P.append(dict(stage=stage, workload=wl, feeder=feeder, org=org, layout=layout if org else None, writer=w if (w and w["rate8"]) else None, cfg=cfg, held=held))

    W = workloads()
    for wl in W:
        add("ideal", wl); add("ideal", wl, "A")
    for wl in PRIMARY:
        add("ideal", wl, cfg=M1)
    for wl in PRIMARY + ["fresh_k30"]:
        for o in ("b2x128", "b4x64", "b8x32", "b4x128", "b8x64", "b16x32"):
            add("organisation", wl, org=o)
            if wl in ("fresh_k30", "fresh_k32"):          # with K = bus a row is a beat and row-major is already aligned; K = 30 is the unaligned case
                add("organisation", wl, org=o, layout="row_major")
    for wl in ("fresh_k32", "split_k32_stag", "prefill"):
        add("organisation", wl, org="b4x64", cfg=M1)
    for wl in ("fresh_k32", "fresh_k64", "split_k32_stag", "prefill"):
        for o in ("b4x64_r2", "b8x64_r2", "b4x64_acc2", "b8x64_acc2", "b4x64_rb2", "b4x64_rb3", "b4x64_rb4", "b4x64_rb8", "b4x64_r2_rb3", "b4x64_fix", "b8x64_fix"):
            add("access", wl, org=o)
    for wl in ("fresh_k32", "split_k32_stag", "fresh_k30", "fresh_n12"):
        for o, lays in (("b4x64", ("row_major", "padded")), ("b8x64", ("row_major", "padded", "bank_aware")), ("b4x64_blk", ("row_major", "padded", "swizzle")), ("b8x64_blk", ("padded", "swizzle")),
                        ("b2x128", ("row_major", "padded")), ("b4x64_fix", ("padded",))):
            for lay in lays:
                add("layout", wl, org=o, layout=lay)
    for wl in ("fresh_k32", "split_k32_stag"):
        for o in ("b4x64_sp", "b4x64", "b8x64_sp", "b8x64"):
            for r8 in (1, 2, 4, 8):
                add("writes", wl, org=o, w=writer(r8))
        for o in ("b4x64_sp", "b8x64_sp"):
            add("writes", wl, org=o, w=writer(2, "irr")); add("writes", wl, org=o, w=writer(2, burst=8)); add("writes", wl, org=o, w=writer(4, "irr", burst=8))
        for o in ("b8x64_sp", "b8x64"):
            for r8 in (2, 4, 8):
                add("writes", wl, org=o, layout="bank_aware", w=writer(r8, rel="apart"))
        for o in ("b4x64_sp_wf", "b4x64_sp_alt", "b8x64_sp_wf", "b8x64_sp_alt"):
            add("writes", wl, org=o, w=writer(2)); add("writes", wl, org=o, w=writer(4))
        for o in ("b4x128_sp", "b4x128"):                  # 128-byte words: the one-word-per-cycle writer reaches 128 bytes per cycle
            add("writes", wl, org=o, w=writer(4)); add("writes", wl, org=o, w=writer(8))
    for wl in ("fresh_k32", "split_k32_stag", "prefill"):
        for o in ("b4x64", "b8x64"):
            add("feeder", wl, "A", org=o)
    # held out: two readers (partition-local feeders), and combinations of latency, acceptance rate, single port and writer the model never saw
    for wl in ("split_k32", "split_k32_stag"):
        add("ideal", wl, "D")
        for o, lay in (("b8x64", "padded"), ("b4x64", "padded"), ("b8x64_sp", "bank_aware"), ("b8x64_blk", "swizzle")):
            add("feeder", wl, "D", org=o, layout=lay, held=True)
    for wl in ("fresh_k32", "split_k32_stag"):
        add("feeder", wl, org="b8x64_sp_r2", w=writer(4, "irr", burst=8), held=True)
        add("feeder", wl, org="b4x64_sp_acc2", w=writer(1), held=True)
        add("feeder", wl, org="b4x64_blk", layout="swizzle", w=writer(2), held=True)
    for wl in ("s32_split_k64_stag", "s32_fresh_k64"):
        for o in ("b4x64", "b8x64_sp"):
            add("scale", wl, org=o, held=True)
        add("scale", wl, org="b4x64_sp", w=writer(2), held=True)
    for wl in ("t64_fresh_k128", "t64_split_k128_stag", "t64_split_k100_stag"):
        for o in ("b4x64", "b8x64", "b4x64_sp", "b8x64_sp"):
            add("scale", wl, org=o)
        add("scale", wl, org="b4x64", layout="row_major")
        add("scale", wl, org="b4x64_sp", w=writer(2)); add("scale", wl, org="b8x64_sp", w=writer(2)); add("scale", wl, org="b8x64_sp", layout="bank_aware", w=writer(4, rel="apart"))
        add("scale", wl, org="b4x64", w=writer(8))
    for o, lay in (("b4x64", "padded"), ("b4x64", "row_major"), ("b8x64", "row_major"), ("b2x128", "row_major")):
        add("scale", "t64_split_k120_stag", org=o, layout=lay)
    return P


def run_id(e):
    s = f"{e['workload']}__{e['feeder']}"
    if e["org"]:
        s += f"__{e['org']}__{e['layout']}" + ("_" + wname(e["writer"]) if e["writer"] else "")
    return s


def blocks_of(vec):
    """the operand blocks of a workload file: {(kind, block): rows of uint16}"""
    Bk, cur, left = {}, None, 0
    for line in open(vec):
        f = line.split()
        if left:
            Bk[cur].append([int(x, 16) for x in f]); left -= 1
        elif f[0] in ("A", "B"):
            cur = (f[0], int(f[1])); Bk[cur] = []; left = int(f[2])
    return Bk


def writer_opts(w, l0, lay):
    """bench plusargs of a background writer; its region is the part of L0 the operands do not use"""
    if not w:
        return {}
    bus = l0["_bus"]
    o = dict(wrmb=1000 * bus * w["rate8"] // 8, wrmode=1 if w["mode"] == "irr" else 0, wrburst=w["burst"])
    if w["rel"] == "apart":                  # the operands are in the first banks (bank-aware layout), the writer in the banks they leave free
        assert lay["group"] is not None
        o.update(wrboff=len(lay["group"]), wrgroup=l0["NB"] - len(lay["group"]), wrbase=0, wrspan=l0["DEPTH"])
    else:
        used = math.ceil(lay["words_used"] / (len(lay["group"]) if lay["group"] else l0["NB"])) + 1
        assert used < l0["DEPTH"], "no room for the writer's region"
        o.update(wrboff=0, wrgroup=0, wrbase=used, wrspan=l0["DEPTH"] - used)
    return o


def prepare(e, W=None, files=True):
    """-> the run dict for tb/p51.py (workload file, schedule and L0 image written if `files`), plus everything the model and the report need"""
    W = W or workloads()
    w = W[e["workload"]]
    R, C, KMAX = w["R"], w["C"], w["KMAX"]
    cand = FEEDERS[e["feeder"]][0]
    feed, fo = p522.feed_of(cand, C, KMAX)
    rid = run_id(e)
    opts = dict(w["opts"]); opts.update(fo); opts["prof"] = 3 if e["org"] else 2
    run = p51._run(rid, R, C, KMAX, w["spec"], opts=opts, seed=w["seed"], cyc=True)
    run.update(feed=dict(feed), stage=e["stage"], workload_id=e["workload"], cand=cand, feeder=e["feeder"], org=e["org"], layout=e["layout"], writer=e["writer"], held=e["held"], why=w["why"], xo={},
               exp=e["stage"], role="primary" if e["workload"] in PRIMARY else "supporting")
    if not e["org"]:
        return run
    l0 = l0_of(ORGS[e["org"]], R, C)
    l0["_bus"] = 2 * feed.get("BW", max(KMAX, C))
    ct = l0c.contract(l0, dict(R=R, C=C, KMAX=KMAX), dict(BW=feed.get("BW", max(KMAX, C)), PF=feed.get("PF", 1), BWR=feed.get("BWR", 1), NP=feed.get("NP", 1)))
    jobs = M.jobs_of(w["spec"])
    T = l0c.tensors_of(jobs, C)
    lay = l0c.layout(T, ct, e["layout"])
    sch = l0c.schedule(lay, ct)
    assert lay["fits"], (rid, "the operands do not fit the L0 under this layout")
    assert not sch["violations"], (rid, sch["violations"][:2])
    wo = writer_opts(e["writer"], l0, lay)
    run["opts"].update(wo)
    run["feed"].update(L0NB=l0["NB"], L0WB=l0["WB"], L0DEPTH=l0["DEPTH"], L0RLAT=l0["RLAT"], L0TP=l0["TP"], L0MAP=l0["MAP"], L0RB=l0["RB"], L0ARB=l0["ARB"], L0ACC=l0["ACC"], L0FIX=l0["FIXED"])
    run.update(l0=l0, contract=ct, lay=lay, sched=sch, wopts=wo, estimate=l0c.estimate(sch, ct, (wo.get("wrmb", 0) / 1000) / l0["WB"], list(range(len(lay["group"]), l0["NB"])) if (e["writer"] and e["writer"]["rel"] == "apart") else None))
    if files:
        os.makedirs(WORK, exist_ok=True)
        vec = os.path.join(WORK, f"{rid}.vec")
        if not os.path.exists(vec + ".json"):
            json.dump(p51.build_workload(w["spec"], R, C, KMAX, vec), open(vec + ".json", "w"))
        sp, ip = os.path.join(WORK, rid + ".sched"), os.path.join(WORK, rid + ".l0img")
        l0c.write_files(sch, l0c.image(lay, blocks_of(vec)), sp, ip, l0["WB"])
        run["opts"].update(sched=sp, l0img=ip)
    return run


def model_run(run, cfg):
    w = run
    nc = 2 if cfg == M2 else 1
    feed = {k: v for k, v in run["feed"].items() if k in ("NP", "BW", "PF", "BWR", "TOPO", "DENSE")}
    o = {k: v for k, v in run["opts"].items() if k in ("ldgap", "ldpol", "ldord", "ldskip")}
    jobs = M.jobs_of(run["workload"])
    if not run["org"]:
        return M.simulate(jobs, run["R"], run["C"], KMAX=run["KMAX"], nc=nc, feed=feed, opts=o)
    l0 = run["l0"]
    return M.simulate(jobs, run["R"], run["C"], KMAX=run["KMAX"], nc=nc, feed=feed, opts=o, l0=dict(l0, NL=l0c.lanes(l0, l0["_bus"])), sched=run["sched"]["beats"], writer=dict(run["wopts"], WB=l0["WB"]))


# ---------------------------------------------------------------- predictions

def predict(stage=None):
    W = workloads()
    P = [e for e in plan() if not stage or e["stage"] == stage]
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "predictions.json")
    cur = json.load(open(path)) if os.path.exists(path) else dict(runs={})
    t0 = time.time()

    def one(e):
        run = prepare(e, W, files=False)
        r = model_run(run, e["cfg"])
        ii = [(sum(v) / len(v)) if v else None for v in (r["intervals"][0], r["intervals"][1])]
        d = dict(run_id=run["id"], stage=e["stage"], configuration=e["cfg"], held_out=e["held"], cycles=r["cycles"], interval=ii, compute_starts=[t["compute_start_cycle"] for t in r["tiles"]])
        if run["org"]:
            c = r["counters"]
            d.update(l0_bank_reads=c["l0_bank_reads"], l0_bank_conflict_cycles=c["l0_bank_conflicts"], l0_reader_stall_cycles=c["l0_stall"], l0_write_words=c["l0_write_words"], l0_write_wait_cycles=c["l0_write_wait"],
                     estimate=dict(cycles_per_beat=run["estimate"]["cycles_per_beat"], extra_cycles_same_bank=run["estimate"]["extra_cycles_same_bank"], words_per_beat=run["estimate"]["words_per_beat"]))
        return d

    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(one, P))
    for r in res:
        cur["runs"][f"{r['run_id']}/{r['configuration']}"] = r
    cur.update(what="predictions of the phase-5.2.3 RTL runs (python3 tb/p523.py predict), committed before the RTL simulation of the stage",
               evidence="CYCLE_SIMULATED (model/aixv2/p522_model.py simulate with the banked L0); `estimate` is the compiler track's conflict estimate (ANALYTICAL, model/aixv2/l0c.py)",
               held_out="runs marked held_out use a kind of configuration the model had not been compared with in RTL when it was written: two readers (partition-local feeders), an array other than 8x8 or 16x16 with L0, "
                        "and combinations of read latency 2, acceptance rate 1/2, single-port banks and an irregular bursty writer",
               model_sha256_16=hashlib.sha256(open(os.path.join(ROOT, "model/aixv2/p522_model.py"), "rb").read()).hexdigest()[:16])
    json.dump(cur, open(path, "w"), indent=1, sort_keys=True)
    print(f"{len(res)} predictions in {time.time() - t0:.0f} s -> {os.path.relpath(path, ROOT)}")
    return 0


# ---------------------------------------------------------------- RTL runs

def extend(res):
    p522.extend(res)                          # the phase-5.2.2 summary (feeder ports, bytes, waits) from this phase's work directory
    s, cnt, run = res["summary"], res["cnt"], res["run"]
    s["stall_5_2_3"] = {str(p): {c: cnt.get(f"cls2_p{p}_{c}", 0) for c in CLS2} for p in (0, 1)}
    s["feeder_name"] = run["feeder"]; s["organisation"] = run["org"]; s["layout"] = run["layout"]; s["writer"] = run["writer"]
    chk = s["consistency"]
    chk["cls2_sum_to_cycles"] = all(sum(s["stall_5_2_3"][str(p)].values()) == cnt["sim_cycles"] for p in (0, 1))
    if run["org"]:
        l0 = run["l0"]
        nb = l0["NB"]
        rd = [cnt[f"l0_bank{b}_reads"] for b in range(nb)]; wr = [cnt[f"l0_bank{b}_writes"] for b in range(nb)]; cf = [cnt[f"l0_bank{b}_conflict_cycles"] for b in range(nb)]
        cyc = s["elapsed_cycles"]
        words = sum(len(b["words"]) for L in run["sched"]["beats"].values() for b in L)
        txn = list(csv.DictReader(io.StringIO(res["txn_text"])))
        s["l0"] = dict(bank_reads=rd, bank_writes=wr, bank_conflict_cycles=cf, read_words=sum(rd), write_words=cnt["l0_write_words"], write_bytes=cnt["l0_write_bytes"], write_wait_cycles=cnt["l0_write_wait_cycles"],
                       write_bytes_per_cycle=cnt["l0_write_bytes"] / cyc, read_bytes_per_cycle=sum(rd) * l0["WB"] / cyc, bank_port_utilization=[(rd[b] + (wr[b] if not l0["TP"] else 0)) * l0["ACC"] / cyc for b in range(nb)],
                       conflict_cycles=sum(cf), reader_stall_cycles=[cnt["l0_reader0_stall_cycles"], cnt["l0_reader1_stall_cycles"]], reader_slots_mean=[cnt["l0_reader0_slots_sum"] / cnt["sim_cycles"], cnt["l0_reader1_slots_sum"] / cnt["sim_cycles"]],
                       reader_slots_max=[cnt["l0_reader0_slots_max"], cnt["l0_reader1_slots_max"]], wait_l0_cycles=[cnt["wait_l0_cycles_p0"], cnt["wait_l0_cycles_p1"]],
                       descriptors=cnt["l0_reader0_descriptors"] + cnt["l0_reader1_descriptors"], image_mismatches=cnt["l0_image_mismatches"],
                       beat_l0_cycles=p51._stats([int(t["l0_cycles"]) for t in txn]), words_per_beat=p51._stats([int(t["l0_words"]) for t in txn]),
                       requested_write_bytes_per_cycle=run["wopts"].get("wrmb", 0) / 1000)
        chk["l0_reads_equal_scheduled_words"] = sum(rd) == sum(int(t["l0_words"]) for t in txn)
        chk["l0_descriptors_equal_beats"] = s["l0"]["descriptors"] == len(txn)
        chk["l0_image"] = cnt["l0_image_mismatches"] == 0
        chk["l0_writes"] = sum(wr) == cnt["l0_write_words"]
    s["consistent"] = all(chk.values())
    return res


def config_of(res, versions):
    run = res["run"]
    c = p522.config_of(res, versions)
    c.update(reproduce=f"python3 tb/p523.py bench {run['stage']}", feeder_name=run["feeder"], feeder_description=FEEDERS[run["feeder"]][1], held_out=run["held"])
    c["source_sha256_16"]["tb/p523.py"] = hashlib.sha256(open(os.path.join(ROOT, "tb/p523.py"), "rb").read()).hexdigest()[:16]
    c["source_sha256_16"]["model/aixv2/l0c.py"] = hashlib.sha256(open(os.path.join(ROOT, "model/aixv2/l0c.py"), "rb").read()).hexdigest()[:16]
    c["operand_source"] = "ideal (the sequencer always has the next beat; phase 5.2.2)" if not run["org"] else "banked L0 (rtl/l0), executing the compiler track's operand-load schedule"
    if run["org"]:
        l0, lay = run["l0"], run["lay"]
        c["l0"] = dict(organisation=run["org"], **{k: v for k, v in l0.items() if not k.startswith("_")}, aggregate_read_bytes_per_cycle=l0["NB"] * l0["WB"] / l0["ACC"], reader_lanes=l0c.lanes(l0, l0["_bus"]))
        c["layout"] = dict(policy=run["layout"], bytes_allocated=lay["bytes_allocated"], payload_bytes=lay["payload_bytes"], utilization=lay["utilization"], words_used=lay["words_used"], share_of_capacity=lay["share_of_capacity"],
                           bank_group=lay["group"], tensors=len(lay["placements"]), estimate=run["estimate"])
        c["background_writer"] = dict(spec=run["writer"], plusargs=run["wopts"], bytes_per_cycle_requested=run["wopts"].get("wrmb", 0) / 1000) if run["writer"] else None
        c["memory_contract"] = f"contracts/{run['org']}__{run['feeder']}__{run['R']}x{run['C']}.json"
        c["simulation_command"] = c["simulation_command"].replace(WORK, "<workdir>")
        c["files"] = c["files"] + ["operand_schedule.txt.gz (the schedule the bench executed)"]
    return c


def run_dir(run, cfg):
    return os.path.join(OUT, "workloads", run["stage"], run["id"], cfg)


def write_run(res, versions):
    run, cfg = res["run"], res["cfg"]
    d = run_dir(run, cfg)
    os.makedirs(d, exist_ok=True)
    json.dump(config_of(res, versions), open(os.path.join(d, "config.json"), "w"), indent=1)
    json.dump(res["summary"], open(os.path.join(d, "summary.json"), "w"), indent=1)
    ev = io.StringIO()
    for e in res["events"]:
        ev.write(json.dumps(dict(run_id=run["id"], configuration=cfg, cycle=int(e["cycle"]), event_type=e["event"], tile_id=int(e["tile"]), partition_id=int(e["part"]),
                                 execution_mode=e["mode"], buffer_id=e["buf"], resource_id=int(e["res"]), stall_reason=e["reason"], arg=int(e["arg"])), separators=(",", ":")) + "\n")
    p51._gz(os.path.join(d, "events.jsonl.gz"), ev.getvalue())
    cols = p51.TILE_COLS + p521.XT
    with open(os.path.join(d, "tile_metrics.csv"), "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n"); w.writerow(cols); w.writerows([[run["id"]] + [t.get(c, "") for c in cols[1:]] for t in res["tiles"]])
    p51._gz(os.path.join(d, "operand_transactions.csv.gz"), res["txn_text"])
    p51._gz(os.path.join(d, "cycle_counters.csv.gz"), res["cx_text"])
    if run["org"]:
        p51._gz(os.path.join(d, "operand_schedule.txt.gz"), open(run["opts"]["sched"]).read())
    s, cnt = res["summary"], res["cnt"]
    with open(os.path.join(d, "stall_breakdown.csv"), "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["kind", "partition_id", "name", "cycles", "share_of_simulated_cycles"])
        for p in (0, 1):
            for c in CLS2:
                w.writerow(["primary", p, c, s["stall_5_2_3"][str(p)][c], round(s["stall_5_2_3"][str(p)][c] / cnt["sim_cycles"], 6)])
        for f in p521.FLAGS:
            w.writerow(["overlapping_condition", "", f, cnt[f"flag_{f}"], round(cnt[f"flag_{f}"] / cnt["sim_cycles"], 6)])
        for p in (0, 1):
            for k in ("wait_port_cycles", "wait_source_cycles", "wait_feeder_cycles", "operand_starved_cycles", "frozen_cycles") + (("wait_l0_cycles",) if run["org"] else ()):
                w.writerow(["overlapping_condition", p, k, cnt[f"{k}_p{p}"], round(cnt[f"{k}_p{p}"] / cnt["sim_cycles"], 6)])
        if run["org"]:
            for b in range(run["l0"]["NB"]):
                for k in ("reads", "writes", "conflict_cycles"):
                    w.writerow(["l0_bank", b, k, cnt[f"l0_bank{b}_{k}"], round(cnt[f"l0_bank{b}_{k}"] / cnt["sim_cycles"], 6)])
            for q in (0, 1):
                w.writerow(["l0_reader", q, "beat_assembly_stall_cycles", cnt[f"l0_reader{q}_stall_cycles"], round(cnt[f"l0_reader{q}_stall_cycles"] / cnt["sim_cycles"], 6)])
            w.writerow(["l0_writer", "", "write_wait_cycles", cnt["l0_write_wait_cycles"], round(cnt["l0_write_wait_cycles"] / cnt["sim_cycles"], 6)])
    return d


def execute(entries, quiet=False, jobs=6):
    os.makedirs(WORK, exist_ok=True)
    W = workloads()
    out = []
    p522.WORK = WORK
    for cfg in sorted({e["cfg"] for e in entries}):
        runs = [prepare(e, W) for e in entries if e["cfg"] == cfg]
        res, _ = p51.execute(runs, cfgs=[cfg], workdir=WORK, quiet=True, jobs=jobs)
        for r in res:
            if os.path.exists(os.path.join(WORK, f"{r['run']['id']}.{cfg}.txn")) and r["cnt"].get("cycles"):
                extend(r)
            else:
                r["summary"]["consistent"] = False
            if not quiet:
                s = r["summary"]
                print(f"{r['run']['id']:58s} {MODE[cfg]}  {'PASS' if r['ok'] else 'FAIL'}  cycles {s.get('elapsed_cycles', 0):6d}  util {s.get('matrix_utilization', 0):.3f}  consistent {s.get('consistent')}"
                      + ("  " + "; ".join(r["errors"][:2]) if r["errors"] else "") + ("" if s.get("consistent") else "  " + str([k for k, v in s.get("consistency", {}).items() if not v])), flush=True)
            out.append(r)
    return out


def bench(stage):
    rc = 0
    for st in (list(STAGES) if stage == "all" else [stage]):
        P = [e for e in plan() if e["stage"] == st]
        t0 = time.time()
        res = execute(P)
        bad = [r for r in res if not r["ok"] or not r["summary"].get("consistent")]
        versions = p51.tool_versions()
        d = os.path.join(OUT, "workloads", st)
        if os.path.isdir(d):
            shutil.rmtree(d)
        for r in res:
            write_run(r, versions)
        os.makedirs(os.path.join(OUT, "stages"), exist_ok=True)
        json.dump(dict(stage=st, description=STAGES[st], git_base_commit=p51._git("rev-parse", "HEAD"), tools=versions, runs=len(res), passed=sum(r["ok"] for r in res),
                       consistent=sum(bool(r["summary"].get("consistent")) for r in res),
                       list=[dict(run_id=r["run"]["id"], workload=r["run"]["workload_id"], feeder=r["run"]["feeder"], organisation=r["run"]["org"], layout=r["run"]["layout"], writer=r["run"]["writer"],
                                  configuration=r["cfg"], held_out=r["run"]["held"], passed=r["ok"], cycles=r["summary"].get("elapsed_cycles")) for r in res]),
                  open(os.path.join(OUT, "stages", st + ".json"), "w"), indent=1)
        print(f"stage {st}: {len(res)} runs in {time.time() - t0:.0f} s, {len(bad)} failing or inconsistent")
        rc |= bool(bad)
    return rc


# ---------------------------------------------------------------- compiler track artefacts

def contracts():
    """The memory contract of every (organisation, feeder, array) that is run, and the layout comparison of the compiler track."""
    W = workloads()
    cd = os.path.join(OUT, "contracts"); os.makedirs(cd, exist_ok=True)
    for f in os.listdir(cd):
        os.remove(os.path.join(cd, f))
    seen, table = set(), []
    for e in plan():
        if not e["org"]:
            continue
        run = prepare(e, W, files=False)
        key = f"{e['org']}__{e['feeder']}__{run['R']}x{run['C']}"
        if key not in seen:
            seen.add(key)
            json.dump(run["contract"], open(os.path.join(cd, key + ".json"), "w"), indent=1)
    # layout comparison: every policy that is legal for an organisation, on the tensors of four workloads at 16x16 and of the target shapes
    for wl in ("fresh_k32", "split_k32_stag", "fresh_k30", "fresh_n12", "t64_fresh_k128", "t64_split_k128_stag", "t64_split_k100_stag"):
        w = W[wl]
        feed, _ = p522.feed_of("B1_pf2_w2", w["C"], w["KMAX"])
        for on in ("b2x128", "b4x64", "b8x32", "b8x64", "b16x32", "b4x64_fix", "b4x64_blk", "b8x64_blk"):
            l0 = l0_of(ORGS[on], w["R"], w["C"])
            ct = l0c.contract(l0, dict(R=w["R"], C=w["C"], KMAX=w["KMAX"]), dict(BW=feed["BW"], PF=2, BWR=2, NP=1))
            T = l0c.tensors_of(M.jobs_of(w["spec"]), w["C"])
            for pol in ("row_major", "padded", "bank_aware", "swizzle"):
                lay = l0c.layout(T, ct, pol)
                sch = l0c.schedule(lay, ct)
                est = l0c.estimate(sch, ct)
                table.append(dict(workload=wl, array=f"{w['R']}x{w['C']}", organisation=on, policy=pol, fits=lay["fits"], legal=not sch["violations"], violations=sch["violations"][:2],
                                  payload_bytes=lay["payload_bytes"], bytes_allocated=lay["bytes_allocated"], storage_utilization=lay["utilization"], share_of_capacity=lay["share_of_capacity"],
                                  beats=est["beats"], words_per_beat=est["words_per_beat"], beats_not_word_aligned=est["beats_not_word_aligned"], extra_cycles_same_bank=est["extra_cycles_same_bank"],
                                  worst_words_in_one_bank=est["worst_words_in_one_bank"], estimated_cycles_per_beat=est["cycles_per_beat"]))
    json.dump(dict(what="compiler track: layout policies on the operand tensors of several workloads, per L0 organisation (python3 tb/p523.py contracts); estimates are ANALYTICAL (model/aixv2/l0c.py estimate)",
                   contracts=sorted(seen), layouts=table), open(os.path.join(OUT, "compiler_track.json"), "w"), indent=1)
    print(f"{len(seen)} contracts, {len(table)} layout rows")
    return 0


# ---------------------------------------------------------------- correctness

UNIT = [  # parameter sets of tb/l0/tb_l0.sv
    dict(), dict(TP=0, ARB=2, RLAT=2), dict(TP=0, ARB=0), dict(TP=0, ARB=1, ACC=2), dict(NB=8, WB=4, FIXED=1, RDW=1), dict(NB=8, WB=4, FIXED=1, TP=0, ARB=2, RLAT=2),
    dict(MAP=1, NRC=2, ACC=2, RB=3, TP=0, ARB=1), dict(NB=2, WB=16, NRC=2, RDW=1, MASKG=4, RLAT=2), dict(NB=16, WB=2, BUSB=16, RB=2), dict(NB=8, WB=8, BUSB=32, NRC=2, RB=8, RLAT=2, MASKG=2),
    dict(NB=4, WB=8, MAP=1, RDW=1, RB=4), dict(NB=2, WB=32, BUSB=32, TP=0, ARB=2, MASKG=8),
]
UNIT_ARGS = [dict(seed=1), dict(seed=2, hot=24), dict(seed=3, wrp=15, bpp=5), dict(seed=4, wrp=0, bpp=16), dict(seed=5, hot=6, wrp=12)]
VF = p51.VFLAGS + ["-Wno-LATCH"]
L0RTL = ["rtl/l0/l0_bank.v", "rtl/l0/l0_banked.v", "rtl/l0/l0_warb.v", "rtl/l0/l0_reader.v"]


def unit_build(par, mdir, srcs=None, nd=1500):
    cmd = ["verilator"] + VF + [f"-G{k}={v}" for k, v in dict(par, ND=nd).items()] + ["--Mdir", mdir, "--top-module", "tb_l0", "tb/l0/tb_l0.sv"] + (srcs or L0RTL) + ["-o", "sim"]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stdout[-2000:] + r.stderr[-2000:])
    return os.path.join(mdir, "sim")


def unit_run(exe, args):
    r = subprocess.run([exe] + [f"+{k}={v}" for k, v in args.items()], cwd=ROOT, capture_output=True, text=True)
    cnt = {l.split()[1]: int(l.split()[2]) for l in r.stdout.splitlines() if l.startswith("CNT ")}
    return "RESULT: PASS" in r.stdout, cnt, [l for l in r.stdout.splitlines() if l.startswith("ERROR")][:3]


def reg_entries():
    """small engine runs (8x8) on every kind of L0"""
    T = p51.tiles
    rnd = lambda full, **kw: dict(dict(count=14, m=[1, 8 if full else 4], k=[1, 16], n=[1, 8], res="fresh"), **kw)
    WL = {"full": T(10, 8, 16, 8, seed=8, pool=3), "k13": T(10, 8, 13, 8, seed=9, pool=3), "split": T(10, 4, 16, 8, full=0, split_both=True, seed=3, pool=3),
          "shared": T(10, 4, 15, 8, full=0, split_both=True, shared=1, seed=3, pool=3), "weight": T(10, 8, 14, 8, res="weight", seed=5, pool=3),
          "irregular": dict(seed=3, kind="wide", segs=[dict(full=1, parts={"0": [rnd(1)]}), dict(full=0, parts={"0": [rnd(0)], "1": [rnd(0, arr=[0, 20])]})]),
          "special": dict(seed=4, kind="special", segs=[dict(full=1, parts={"0": [rnd(1)]})])}
    L0S = {"b4x8": (dict(NB=4, WB=8), "padded", None, {}), "b4x8_rm": (dict(NB=4, WB=8), "row_major", None, {}), "b2x16_sp_r2": (dict(NB=2, WB=16, TP=0, RLAT=2), "row_major", None, {}),
           "b8x4_fix": (dict(NB=8, WB=4, FIXED=1), "padded", None, {}), "b4x8_blk": (dict(NB=4, WB=8, MAP=1), "padded", None, {}), "b4x8_blk_swz": (dict(NB=4, WB=8, MAP=1), "swizzle", None, {}),
           "b4x8_acc2_rb3": (dict(NB=4, WB=8, ACC=2, RB=3), "padded", None, {}), "b4x8_sp_w": (dict(NB=4, WB=8, TP=0, ARB=2), "padded", dict(wrmb=8000, wrmask=1), {}),
           "b4x8_sp_wf_irr": (dict(NB=4, WB=8, TP=0, ARB=1), "row_major", dict(wrmb=12000, wrmode=1, wrburst=4, wrmask=1), {}), "b8x4_sp_apart": (dict(NB=8, WB=4, TP=0), "bank_aware", dict(wrmb=6000, apart=1), {}),
           "b4x8_w_bp": (dict(NB=4, WB=8, RLAT=2), "padded", dict(wrmb=30000, wrmask=1), dict(sinkmode=1, sinkp=7)), "b8x8_d": (dict(NB=8, WB=8), "padded", None, dict(feeder="D")),
           "b4x8_sp_d": (dict(NB=4, WB=8, TP=0, ARB=2), "padded", dict(wrmb=6000), dict(feeder="D")), "b4x8_a": (dict(NB=4, WB=8), "row_major", None, dict(feeder="A"))}
    return WL, L0S


def reg_run(wn, spec, ln, l0kw, policy, wr, extra, wd, cap=65536):
    R, C, KMAX = 8, 8, 16
    extra = dict(extra)
    feeder = extra.pop("feeder", "B1")
    feed, fo = p522.feed_of(FEEDERS[feeder][0], C, KMAX)
    l0 = l0c.l0_config(capacity=cap, **l0kw)
    ct = l0c.contract(l0, dict(R=R, C=C, KMAX=KMAX), dict(BW=feed.get("BW", 16), PF=feed.get("PF", 1), BWR=feed.get("BWR", 1), NP=feed.get("NP", 1)))
    rid = f"{ln}.{wn}"
    vec = os.path.join(wd, rid + ".vec")
    wl = p51.build_workload(spec, R, C, KMAX, vec); json.dump(wl, open(vec + ".json", "w"))
    lay = l0c.layout(l0c.tensors_of(wl["jobs"], C), ct, policy)
    sch = l0c.schedule(lay, ct)
    assert lay["fits"] and not sch["violations"], (rid, sch["violations"][:1])
    l0c.write_files(sch, l0c.image(lay, blocks_of(vec)), os.path.join(wd, rid + ".s"), os.path.join(wd, rid + ".i"), l0["WB"])
    opts = dict(fo, maxcyc=200000, sched=os.path.join(wd, rid + ".s"), l0img=os.path.join(wd, rid + ".i"), **extra)
    if wr:
        wr = dict(wr)
        if wr.pop("apart", 0):
            wr.update(wrboff=len(lay["group"]), wrgroup=l0["NB"] - len(lay["group"]), wrbase=0, wrspan=l0["DEPTH"])
        else:
            used = math.ceil(lay["words_used"] / l0["NB"]) + 1
            wr.update(wrbase=used, wrspan=l0["DEPTH"] - used)
        opts.update(wr)
    run = dict(p51._run(rid, R, C, KMAX, spec, opts=opts, seed=7), feed=dict(feed, L0NB=l0["NB"], L0WB=l0["WB"], L0DEPTH=l0["DEPTH"], L0RLAT=l0["RLAT"], L0TP=l0["TP"], L0MAP=l0["MAP"], L0RB=l0["RB"], L0ARB=l0["ARB"],
                                                                         L0ACC=l0["ACC"], L0FIX=l0["FIXED"], L0MASKG=1))
    return run


def regress():
    t0 = time.time()
    tmp = tempfile.mkdtemp(prefix="p523r_")
    # 1. the L0 unit bench
    with ThreadPoolExecutor(4) as ex:
        exes = list(ex.map(lambda ip: unit_build(ip[1], os.path.join(tmp, f"u{ip[0]}")), enumerate(UNIT)))
    unit = []
    for par, exe in zip(UNIT, exes):
        for a in UNIT_ARGS:
            ok, cnt, errs = unit_run(exe, a)
            unit.append(dict(parameters=par, arguments=a, result="PASS" if ok else "FAIL", **cnt))
            if not ok:
                print("FAIL unit", par, a, errs)
    ubad = sum(u["result"] != "PASS" for u in unit)
    print(f"L0 unit bench: {len(unit)} runs ({len(UNIT)} parameter sets x {len(UNIT_ARGS)} stimulus settings), {ubad} failing; "
          f"{sum(u['beats'] for u in unit):,} beats, {sum(u['words_returned'] for u in unit):,} words, {sum(u['writes'] for u in unit):,} writes, {sum(u['same_word_read_write_cycles'] for u in unit):,} same-word read/write cycles")
    # 2. the engine on every kind of L0
    WL, L0S = reg_entries()
    runs = [reg_run(wn, spec, ln, *L0S[ln], tmp) for ln in L0S for wn, spec in WL.items() if not (L0S[ln][3].get("feeder") == "D" and wn in ("full", "k13", "weight", "special"))]
    res, _ = p51.execute(runs, cfgs=[M1, M2], workdir=tmp, quiet=True)
    bad = [r for r in res if not r["ok"]]
    for r in bad[:12]:
        print("FAIL", r["run"]["id"], r["cfg"], "; ".join(r["errors"][:2]))
    print(f"engine on the banked L0: {len(res)} runs ({len(L0S)} L0 configurations, {len(WL)} workloads, M1 and M2), {len(bad)} failing; {time.time() - t0:.0f} s")
    _record(regress=dict(unit=dict(runs=len(unit), failing=ubad, parameter_sets=UNIT, stimulus=UNIT_ARGS, tests=unit,
                                   checks="word responses (lane, tag, data, latency), beat order / header / bytes, same-word read during write, masks, single-port exclusivity, conservation, final bank contents"),
                         engine=dict(runs=len(res), failing=len(bad), array="8x8, KMAX 16, L0 64 KiB", l0={k: dict(l0=v[0], layout=v[1], writer=v[2], options=v[3]) for k, v in L0S.items()}, workloads=sorted(WL),
                                     tests=[dict(test=r["run"]["id"], configuration=r["cfg"], cycles=r["cnt"].get("cycles"), result="PASS" if r["ok"] else "FAIL") for r in res])))
    shutil.rmtree(tmp, ignore_errors=True)
    return 1 if (bad or ubad) else 0


def _record(**kw):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "rtl_tests.json")
    cur = json.load(open(path)) if os.path.exists(path) else {}
    cur.update(tool=p51.tool_versions()["simulator"], **kw)
    json.dump(cur, open(path, "w"), indent=1)


MUTANTS = [  # (file, old, new, what)
    ("rtl/l0/l0_bank.v", "if (we) mem[waddr] <= merged;", "if (we) mem[waddr] <= wdata;", "write mask ignored"),
    ("rtl/l0/l0_bank.v", "wm[i*8 +: 8] = {8{wmask[i / MASKG]}};", "wm[i*8 +: 8] = {8{wmask[0]}};", "every byte follows mask bit 0"),
    ("rtl/l0/l0_bank.v", "(RDW != 0 && TP != 0 && we && waddr == raddr) ? merged : mem[a]", "mem[a]", "same-word read during write returns the old word although RDW = 1"),
    ("rtl/l0/l0_bank.v", "assign rdata = (RLAT <= 1) ? q1 : q2;", "assign rdata = q1;", "read latency 2 answered after one cycle"),
    ("rtl/l0/l0_banked.v", "if (ARB == 1 || (ARB == 2 && rrw[b])) begin wr_ready[wx] = 1'b1; b_wr[b] = 1'b1; b_wsel[b] = 1'b1; hit = 1'b0; end\n          else begin rq_grant[gx] = 1'b1;",
     "if (ARB == 1 || (ARB == 2 && rrw[b])) begin wr_ready[wx] = 1'b1; b_wr[b] = 1'b1; b_wsel[b] = 1'b1; hit = 1'b0; rq_grant[gx] = 1'b1; b_rd[b] = 1'b1; end\n          else begin rq_grant[gx] = 1'b1;",
     "a single-port bank grants a read and a write together"),
    ("rtl/l0/l0_banked.v", "function [DW_-1:0] idx_of;  input [AWD-1:0] w; begin idx_of  = (MAP == 0) ? (w / NB) : (w % DEPTH); end endfunction",
     "function [DW_-1:0] idx_of;  input [AWD-1:0] w; begin idx_of  = (MAP == 0) ? (w / NB) : (w % (DEPTH / 2)); end endfunction", "blocked map: the upper half of a bank aliases the lower half"),
    ("rtl/l0/l0_banked.v", "assign rs_data[gx_*WB*8 +: WB*8] = b_q[kb];", "assign rs_data[gx_*WB*8 +: WB*8] = b_q[k1];", "response taken from the bank of a later request (latency 2)"),
    ("rtl/l0/l0_banked.v", "else if (b_rd[bb] || b_wr[bb]) acc[bb] <= ACC - 1;", "else if (b_wr[bb]) acc[bb] <= ACC - 1;", "acceptance rate not applied to reads (must NOT fail a functional check: timing only)"),
    ("rtl/l0/l0_banked.v", "(FIXED == 0 || (b % NL) == l)", "1'b1", "fixed lane wiring not enforced (the benches only send requests the wiring allows: must NOT fail)"),
    ("rtl/l0/l0_reader.v", "if (!f && sv[si] && need[si][j] && !sent[si][j])", "if (!f && sv[si] && need[si][j])", "a word is requested again after it was granted"),
    ("rtl/l0/l0_reader.v", "wire done = sv[head] && ((need[head] & ~got[head]) == {NL{1'b0}});", "wire done = sv[head] && ((need[head] & ~sent[head]) == {NL{1'b0}});", "a beat leaves when its words are requested, not when they have arrived"),
    ("rtl/l0/l0_reader.v", "sh = cat >> (shf[head] * 8);", "sh = cat;", "byte shift of a beat that starts inside a word is dropped"),
    ("rtl/l0/l0_reader.v", "od[m*8 +: 8] = (m < nby[head] && m < NL*WB) ? sh[m*8 +: 8] : 8'h00;", "od[m*8 +: 8] = (m < NL*WB) ? sh[m*8 +: 8] : 8'h00;", "bytes above the beat's length are not zeroed"),
    ("rtl/l0/l0_reader.v", "if (rs_valid[t]) data[rs_tag[t*TGW +: TGW]*NL + t] <= rs_data[t*WB*8 +: WB*8];", "if (rs_valid[t]) data[head*NL + t] <= rs_data[t*WB*8 +: WB*8];", "a returning word is stored in the oldest slot instead of its own"),
    ("rtl/l0/l0_reader.v", "assign d_ready_nxt = (cnt + (push ? 1 : 0) - (pop ? 1 : 0)) < RB;", "assign d_ready_nxt = 1'b1;", "the reader announces room when every slot is taken"),
    ("rtl/l0/l0_reader.v", "for (k = 0; k < NL; k = k + 1) need[tail][k] <= (k < d_nw);", "for (k = 0; k < NL; k = k + 1) need[tail][k] <= (k + 1 < d_nw);", "the last word of a beat is not read"),
]


def mutants():
    tmp = tempfile.mkdtemp(prefix="p523m_")
    pars = [UNIT[i] for i in (0, 1, 3, 4, 5, 6, 7, 10)]
    WL, L0S = reg_entries()
    eng = [("b4x8_rm", "k13"), ("b2x16_sp_r2", "split"), ("b4x8_blk", "full"), ("b4x8_sp_w", "split"), ("b4x8_acc2_rb3", "full")]
    wd = os.path.join(tmp, "w"); os.makedirs(wd)
    eruns = [reg_run(wn, WL[wn], ln, *L0S[ln], wd) for ln, wn in eng]
    good, lines = True, []
    for i, (fn, old, new, what) in enumerate(MUTANTS):
        text = open(os.path.join(ROOT, fn)).read()
        assert text.count(old) == 1, (fn, old[:60])
        md = os.path.join(tmp, f"m{i}"); os.makedirs(md)
        src = os.path.join(md, os.path.basename(fn))
        open(src, "w").write(text.replace(old, new))
        srcs = [src if s == fn else s for s in L0RTL]
        failed, built = [], True
        try:
            with ThreadPoolExecutor(4) as ex:
                exes = list(ex.map(lambda ip: unit_build(ip[1], os.path.join(md, f"u{ip[0]}"), srcs, nd=800), enumerate(pars)))
            for par, exe in zip(pars, exes):
                for a in UNIT_ARGS[:3]:
                    ok, _, _ = unit_run(exe, a)
                    if not ok:
                        failed.append("unit")
            # the engine runs see the mutated L0 through a patched source list
            old_src = dict(p51.SRC)
            try:
                for k in (1, 2):
                    p51.SRC[k] = [src if s == fn else s for s in old_src[k]]
                for r in eruns:
                    exe = p51.build(8, 8, 16, 2, 4, mdir=os.path.join(md, "e_" + r["id"].replace(".", "_")), feed=r["feed"])
                    if not p51.run_one(r, M2, wd, None, exe)["ok"]:
                        failed.append("engine:" + r["id"])
            finally:
                p51.SRC.update(old_src)
        except RuntimeError:
            built = False
        expect_fail = "must NOT fail" not in what
        verdict = "detected" if (built and failed and expect_fail) else ("passes (as it should)" if built and not failed and not expect_fail else "MISSED")
        good &= verdict != "MISSED"
        lines.append(f"mutant [{what}]: {verdict}" + (f"  ({sum(f == 'unit' for f in failed)} unit runs and {sum(f != 'unit' for f in failed)} engine runs fail)" if failed else ""))
        print(lines[-1], flush=True)
        shutil.rmtree(md, ignore_errors=True)
    _record(mutants=dict(all_as_expected=good, unit_runs_per_mutant=len(pars) * 3, engine_runs_per_mutant=len(eruns), results=lines))
    shutil.rmtree(tmp, ignore_errors=True)
    return 0 if good else 1


def verify():
    """The ideal-source runs of this phase use operand pools; where phase 5.2.2 ran the same tiles with distinct blocks the cycles must be equal."""
    W = workloads()
    P = [e for e in plan() if e["stage"] == "ideal" and W[e["workload"]]["ref"] and e["feeder"] in ("B1", "A")]
    res = execute(P, quiet=True)
    D2 = {}
    for st in p522.STAGES:
        for r in json.load(open(os.path.join(ROOT, "results", "phase5_2_2", "stages", st + ".json")))["list"]:
            if not r["options"]:
                D2[(r["workload"], r["candidate"], r["configuration"])] = r["cycles"]
    rows, bad = [], 0
    for r in res:
        run = r["run"]
        ref = D2.get((W[run["workload_id"]]["ref"], run["cand"], r["cfg"]))
        if ref is None:                         # phase 5.2.2 did not run this candidate in this engine configuration
            continue
        same = ref == r["summary"].get("elapsed_cycles") and r["ok"]
        bad += not same
        rows.append(dict(run=run["id"], configuration=r["cfg"], cycles=r["summary"].get("elapsed_cycles"), phase5_2_2_cycles=ref, equal=same))
    print(f"{len(rows)} ideal-source runs compared with phase 5.2.2, {bad} differ")
    os.makedirs(OUT, exist_ok=True)
    json.dump(dict(what="ideal-source runs of phase 5.2.3 (operands from a pool of three blocks) against the phase-5.2.2 runs of the same tiles with distinct blocks, default feeder (B1_pf2_w2) and original feeder (A_2c)",
                   runs=len(rows), equal=len(rows) - bad, rows=rows, command="python3 tb/p523.py verify", tool=p51.tool_versions()["simulator"]), open(os.path.join(OUT, "baseline_reproduction.json"), "w"), indent=1)
    return 1 if bad else 0


def smoke():
    tmp = tempfile.mkdtemp(prefix="p523s_")
    exe = unit_build(UNIT[1], os.path.join(tmp, "u"), nd=400)
    ok, cnt, errs = unit_run(exe, dict(seed=2, hot=24))
    WL, L0S = reg_entries()
    runs = [reg_run(wn, WL[wn], ln, *L0S[ln], tmp) for ln, wn in (("b4x8_rm", "k13"), ("b2x16_sp_r2", "split"), ("b4x8_blk_swz", "shared"), ("b4x8_sp_w", "irregular"), ("b8x8_d", "split"))]
    res, _ = p51.execute(runs, cfgs=[M2], workdir=tmp, quiet=True)
    bad = [r["run"]["id"] for r in res if not r["ok"]]
    print(f"L0 unit bench {'PASS' if ok else 'FAIL'} ({cnt.get('beats')} beats); engine on L0: {len(res)} runs, {len(bad)} failing {bad}")
    shutil.rmtree(tmp, ignore_errors=True)
    return 1 if (bad or not ok) else 0


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__); return 2
    if a[0] == "plan":
        P = plan()
        for st in STAGES:
            n = [e for e in P if e["stage"] == st]
            print(f"{st:13s} {len(n):4d} runs  {STAGES[st]}")
        print(f"{'total':13s} {len(P):4d}  ({sum(e['held'] for e in P)} held out)")
        return 0
    fn = dict(contracts=contracts, regress=regress, mutants=mutants, verify=verify, smoke=smoke).get(a[0])
    if fn:
        return fn()
    if a[0] == "predict":
        return predict(a[1] if len(a) > 1 else None)
    if a[0] == "bench":
        return bench(a[1])
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main())
