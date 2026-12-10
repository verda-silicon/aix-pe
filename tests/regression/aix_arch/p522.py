#!/usr/bin/env python3
"""Phase 5.2.2 harness: operand feeder design space exploration (docs/52).

    python3 tb/p522.py plan                 the run matrix (stages, workloads, candidates)
    python3 tb/p522.py predict              the cycle model and the closed forms on every planned run
                                            -> results/phase5_2_2/predictions.json  (committed BEFORE the RTL runs of a stage)
    python3 tb/p522.py bench <stage>|all    RTL simulation of a stage -> results/phase5_2_2/workloads/<stage>/<workload>/<candidate>/<configuration>/
    python3 tb/p522.py regress              correctness of every feeder configuration (8x8, randomized) -> results/phase5_2_2/rtl_tests.json
    python3 tb/p522.py mutants              seeded bugs in rtl/mx/mx_feed.v and the buffer write side of rtl/mx/mx_stream.v
    python3 tb/p522.py verify               the default feeder reproduces every phase-5.2.1 run (raw files compared)
    python3 tb/p522.py verify51             every phase-5.1 benchmark run on the current RTL, differing summary fields listed
    python3 tb/p522.py synth                Yosys cell counts of the feeder configurations -> results/phase5_2_2/synth.json
    python3 tb/p522.py smoke                a few small runs of several feeders, nothing written: the CI step

A run = (workload, candidate feeder, engine configuration). Candidates are named in CANDS; widths are given in units of
C (the B row) so that the same candidate exists at every array size. Evidence class of the bench output: RTL_SIMULATED.
"""
from __future__ import annotations

import csv, hashlib, io, json, os, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(__file__))
import p51, p521  # noqa: E402
from model.aixv2 import p522_model as M  # noqa: E402

OUT = os.path.join(ROOT, "results", "phase5_2_2")
WORK = os.path.join(ROOT, "tb", "p522_work")
MODE = p521.MODE
CLS2 = p521.CLS2 + ["WAIT_OPERAND_SOURCE", "WAIT_FEEDER_WRITE"]
STAGES = {
    "baseline": "Step 1. The existing shared feeder with one beat per row (bus as wide as the longest row): the phase-5.2.1 baseline at KMAX = 128",
    "bus": "Step 2. Candidate A at a physical bus width: an A row takes ceil(K / bus) beats",
    "b1_packing": "Step 3. B1: several B rows per beat, existing scheduler",
    "b2_scheduling": "Step 4. B2: scheduling changes on the unpacked shared port",
    "b1b2": "Step 5. B1 + B2: packing and scheduling together",
    "topology": "Step 6. C (separate A / B feeders), D (partition-local feeders) and the unconstrained reference U",
    "source": "Operand source limits: payload bytes per cycle and start-up latency",
    "scale": "Array size: 32x32 and the 64x64 target shape",
}

# ---------------------------------------------------------------- candidates

def _c(group, desc, topo=0, bwc=2, pf=1, bwr=1, dense=0, ord=0, skip=0, pol=2, uncon=0, kmaxbus=0):
    return dict(group=group, desc=desc, topo=topo, bwc=bwc, pf=pf, bwr=bwr, dense=dense, ord=ord, skip=skip, pol=pol, uncon=uncon, kmaxbus=kmaxbus)


CANDS = {
    # A: the existing shared feeder. A_row: the bus holds the longest row (what phase 5.1 / 5.2.1 simulated)
    "A_row": _c("A", "existing shared feeder, bus = KMAX elements: every A row is one beat (the phase-5.2.1 baseline)", kmaxbus=1),
    "A_1c": _c("A", "existing shared feeder, bus = 1 B row (C elements)", bwc=1),
    "A_2c": _c("A", "existing shared feeder, bus = 2 B rows (the target's proportion: bus = KMAX = 2C)", bwc=2),
    "A_4c": _c("A", "existing shared feeder, bus = 4 B rows", bwc=4),
    "A_8c": _c("A", "existing shared feeder, bus = 8 B rows", bwc=8),
    # B1: B packing, the scheduler unchanged. _wN: B rows written into the buffer per cycle (banks)
    "B1_pf2_w2": _c("B1", "2 B rows per beat inside the 2C bus; buffer takes 2 rows per cycle (2 banks)", bwc=2, pf=2, bwr=2),
    "B1_pf2_w1": _c("B1", "2 B rows per beat inside the 2C bus; buffer takes 1 row per cycle (1 row staged)", bwc=2, pf=2, bwr=1),
    "B1_pf4_w4": _c("B1", "4 B rows per beat, needs a 4C bus; 4 banks", bwc=4, pf=4, bwr=4),
    "B1_pf4_w2": _c("B1", "4 B rows per beat, 4C bus; 2 banks, 2 rows staged", bwc=4, pf=4, bwr=2),
    "B1_pf4_w1": _c("B1", "4 B rows per beat, 4C bus; 1 row per cycle, 3 rows staged", bwc=4, pf=4, bwr=1),
    "B1_pf8_w8": _c("B1", "8 B rows per beat, needs an 8C bus; 8 banks", bwc=8, pf=8, bwr=8),
    "B1_pf8_w1": _c("B1", "8 B rows per beat, 8C bus; 1 row per cycle, 7 rows staged", bwc=8, pf=8, bwr=1),
    "B1_dense_w1": _c("B1", "B rows packed without padding (N elements each) into the 2C bus, up to 8 per beat; 1 row per cycle", bwc=2, pf=8, bwr=1, dense=1),
    # B2: scheduling on the unpacked shared port
    "B2_ba": _c("B2", "load B before A", ord=1),
    "B2_par": _c("B2", "A and B requested as soon as their own context is free (B first on the port)", ord=2),
    "B2_rrs": _c("B2", "partitions alternate per beat instead of per tile", pol=0),
    "B2_old": _c("B2", "the partition whose beat has waited longest goes first", pol=3),
    "B2_par_old": _c("B2", "A and B in parallel + longest-waiting partition first", ord=2, pol=3),
    # B1 + B2
    "B12_pf2_w2": _c("B1+B2", "2 rows per beat, 2 banks, parallel A / B requests", pf=2, bwr=2, ord=2, skip=1),
    "B12_pf2_w1": _c("B1+B2", "2 rows per beat, 1 row per cycle: A beats use the port while a B row is staged", pf=2, bwr=1, ord=2, skip=1),
    "B12_pf2_w1_old": _c("B1+B2", "the same + longest-waiting partition first", pf=2, bwr=1, ord=2, skip=1, pol=3),
    "B12_pf4_w4": _c("B1+B2", "4 rows per beat on a 4C bus, 4 banks, parallel requests", bwc=4, pf=4, bwr=4, ord=2, skip=1),
    "B12_pf4_w1": _c("B1+B2", "4 rows per beat on a 4C bus, 1 row per cycle, A beats under the staged rows", bwc=4, pf=4, bwr=1, ord=2, skip=1),
    "B12_pf8_w1": _c("B1+B2", "8 rows per beat on an 8C bus, 1 row per cycle", bwc=8, pf=8, bwr=1, ord=2, skip=1),
    # C: separate A and B feeders, shared by the partitions
    "C_1c": _c("C", "A port + B port, 1C each (aggregate 2C), existing order (A, then B)", topo=1, bwc=1),
    "C_1c_par": _c("C", "A port + B port, 1C each, A and B at the same time", topo=1, bwc=1, ord=2),
    "C_2c_par": _c("C", "A port + B port, 2C each (aggregate 4C), parallel", topo=1, bwc=2, ord=2),
    "C_2c_pf2_par": _c("C+B1", "A port + B port, 2C each, 2 B rows per beat, 2 banks", topo=1, bwc=2, pf=2, bwr=2, ord=2),
    # D: one feeder per partition
    "D_1c": _c("D", "one port per partition, 1C each (aggregate 2C), existing order", topo=2, bwc=1),
    "D_1c_par": _c("D", "one port per partition, 1C each, parallel requests", topo=2, bwc=1, ord=2),
    "D_2c_par": _c("D", "one port per partition, 2C each (aggregate 4C)", topo=2, bwc=2, ord=2),
    "D_2c_pf2_par": _c("D+B1", "one port per partition, 2C each, 2 B rows per beat, 2 banks", topo=2, bwc=2, pf=2, bwr=2, ord=2, skip=1),
    "D_2c_pf2_w1_par": _c("D+B1", "one port per partition, 2C each, 2 B rows per beat, 1 row per cycle", topo=2, bwc=2, pf=2, bwr=1, ord=2, skip=1),
    # U: no feeder
    "U": _c("U", "unconstrained delivery: a whole block appears in its buffer in one cycle (bench backdoor, not implementable)", uncon=1, ord=2),
}


def feed_of(cand: str, C: int, KMAX: int):
    """-> (feed parameters for the build, sequencer plusargs)"""
    c = CANDS[cand]
    if c["uncon"]:
        return dict(UNCON=1), dict(uncon=1, ldord=c["ord"])
    bw = KMAX if c["kmaxbus"] else c["bwc"] * C
    feed = dict(BW=bw, PF=c["pf"], BWR=c["bwr"], TOPO=c["topo"], DENSE=c["dense"], NP=(1 if c["topo"] == 0 else 2))
    if c["kmaxbus"] and bw == max(KMAX, C):
        feed = {}                                # the default build
    opts = {k: v for k, v in (("ldord", c["ord"]), ("ldskip", c["skip"])) if v}
    if c["pol"] != 2:
        opts["ldpol"] = c["pol"]
    return {k: v for k, v in feed.items() if v and not (k in ("PF", "BWR", "NP") and v == 1)}, opts


def aggregate_bus_elements(cand, C, KMAX):
    c = CANDS[cand]
    if c["uncon"]:
        return None
    return (KMAX if c["kmaxbus"] else c["bwc"] * C) * (1 if c["topo"] == 0 else 2)


# ---------------------------------------------------------------- workloads (16x16 unless named otherwise)

def workloads():
    T = p51.tiles
    pre = lambda m, cnt, groups: [dict(count=cnt, m=m, k=32, n=16, res="weight") for _ in range(groups)]
    W = {
        # the four phase-5.2.1 workloads, same specifications and seeds
        "fresh_k64": dict(spec=T(8, 16, 64, 16, seed=8), why="FULL 16 x 64 x 16, 8 tiles, fresh operands (5.2.1: tiles_16x16_k64_n8_fresh)", primary=1),
        "split_k32": dict(spec=T(32, 8, 32, 16, full=0, split_both=True, seed=3), why="SPLIT, independent weights, 8 x 32 x 16, fresh, both partitions start together (5.2.1: mode_split_indep_k32_fresh)", primary=1),
        "prefill": dict(spec=dict(seed=41, segs=[dict(full=1, parts={"0": pre(16, 8, 4)})]), why="FULL prefill: 4 weight blocks x 8 token tiles 16 x 32 x 16 (5.2.1: llm_prefill_16x16)", primary=1),
        "backpressure": dict(spec=T(32, 16, 64, 16, res="resident", seed=33), opts=dict(sinkmode=1, sinkp=8), seed=8, why="operands resident, sink ready 8/16 (5.2.1: bw_backpressure_p8): no operand traffic after the first tile, a control"),
        # SPLIT phase and weight sharing
        "split_k32_stag": dict(spec=dict(seed=3, segs=[dict(full=0, parts={"0": [dict(count=32, m=8, k=32, n=16)], "1": [dict(count=1, m=8, k=32, n=16, arr=24), dict(count=31, m=8, k=32, n=16)]})]),
                               why="the same with partition 1 arriving 24 cycles later (staggered)", primary=1),
        "split_shared_k32": dict(spec=T(32, 8, 32, 16, full=0, split_both=True, shared=1, seed=3), why="SPLIT, shared weights, fresh", primary=1),
        "split_weight_k32": dict(spec=T(32, 8, 32, 16, res="weight", full=0, split_both=True, seed=3), why="SPLIT, independent weights resident: only A beats"),
        "split_k128": dict(spec=T(16, 8, 128, 16, full=0, split_both=True, seed=3), why="SPLIT, independent weights, K = 128 = KMAX"),
        "prefill_split": dict(spec=dict(seed=41, segs=[dict(full=0, parts={str(p): pre(8, 8, 4) for p in (0, 1)})]), why="prefill in both partitions, independent weight blocks reused by 8 tiles"),
        "split_unequal": dict(spec=dict(seed=44, segs=[dict(full=0, parts={"0": [dict(count=24, m=8, k=32, n=16)], "1": [dict(count=24, m=4, k=64, n=8)]})]),
                              why="unequal partitions: 8 x 32 x 16 against 4 x 64 x 8 (fairness)"),
        "split_late": dict(spec=dict(seed=45, segs=[dict(full=0, parts={"0": [dict(count=24, m=8, k=32, n=16)], "1": [dict(count=12, m=8, k=32, n=16, arr=60)]})]),
                           why="partition 1's tiles arrive 60 cycles apart: a lightly loaded partition next to a saturated one"),
        # FULL shapes
        "fresh_bp": dict(spec=T(16, 16, 64, 16, seed=36), opts=dict(sinkmode=1, sinkp=8), seed=8, why="FULL 16 x 64 x 16 fresh with the sink ready 8/16: operand delivery and backpressure together", primary=1),
        "fresh_m16_n8": dict(spec=T(8, 16, 64, 8, seed=62), why="M > N (8 columns)"),
        "fresh_m8_n16": dict(spec=T(8, 8, 64, 16, seed=61), why="M < N (8 rows)"),
        "fresh_k16": dict(spec=T(16, 16, 16, 16, seed=16), why="K = 16"),
        "fresh_k32": dict(spec=T(16, 16, 32, 16, seed=32), why="K = 32"),
        "fresh_k128": dict(spec=T(8, 16, 128, 16, seed=128), why="K = 128 = KMAX"),
        "fresh_k61": dict(spec=T(8, 16, 61, 16, seed=61), why="K = 61: not a multiple of any packing factor, last beat partial"),
    }
    for k, w in W.items():
        w.setdefault("opts", {}); w.setdefault("seed", 1); w.setdefault("primary", 0); w["R"] = w["C"] = 16; w["KMAX"] = 128
    # other array sizes
    W["s32_fresh_k64"] = dict(spec=T(8, 32, 64, 32, seed=8), why="32x32 array: FULL 32 x 64 x 32 fresh", R=32, C=32, KMAX=128, opts={}, seed=1, primary=0)
    W["s32_split_k64"] = dict(spec=T(12, 16, 64, 32, full=0, split_both=True, seed=3), why="32x32 array: SPLIT 16 x 64 x 32, independent weights, fresh", R=32, C=32, KMAX=128, opts={}, seed=1, primary=0)
    W["s32_prefill"] = dict(spec=dict(seed=41, segs=[dict(full=1, parts={"0": [dict(count=4, m=32, k=64, n=32, res="weight") for _ in range(3)]})]), why="32x32 array: prefill, 3 weight blocks x 4 tiles",
                            R=32, C=32, KMAX=128, opts={}, seed=1, primary=0)
    W["s32_split_k64_stag"] = dict(spec=dict(seed=3, segs=[dict(full=0, parts={"0": [dict(count=12, m=16, k=64, n=32)], "1": [dict(count=1, m=16, k=64, n=32, arr=48), dict(count=11, m=16, k=64, n=32)]})]),
                                   why="32x32 array: the same SPLIT workload with partition 1 arriving 48 cycles later", R=32, C=32, KMAX=128, opts={}, seed=1, primary=0)
    W["t64_fresh_k128"] = dict(spec=T(8, 64, 128, 64, seed=8), why="64x64 target array: FULL 64 x 128 x 64 fresh", R=64, C=64, KMAX=128, opts={}, seed=1, primary=0)
    W["t64_split_k128"] = dict(spec=T(8, 32, 128, 64, full=0, split_both=True, seed=3), why="64x64 target array: SPLIT 32 x 128 x 64, independent weights, fresh", R=64, C=64, KMAX=128, opts={}, seed=1, primary=0)
    W["t64_split_k128_stag"] = dict(spec=dict(seed=3, segs=[dict(full=0, parts={"0": [dict(count=8, m=32, k=128, n=64)], "1": [dict(count=1, m=32, k=128, n=64, arr=96), dict(count=7, m=32, k=128, n=64)]})]),
                                    why="64x64 target array: the same SPLIT workload with partition 1 arriving 96 cycles later", R=64, C=64, KMAX=128, opts={}, seed=1, primary=0)
    return W


PRIMARY = ["fresh_k64", "split_k32", "split_k32_stag", "prefill", "split_shared_k32", "fresh_bp"]
SECOND = ["split_weight_k32", "split_k128", "prefill_split", "split_unequal", "split_late", "fresh_m16_n8", "fresh_m8_n16", "fresh_k16", "fresh_k32", "fresh_k128", "fresh_k61"]
KEY = ["A_2c", "B1_pf2_w2", "B12_pf2_w1", "D_2c_pf2_par", "U"]        # the candidates every secondary workload is run on
M2, M1 = "full_streaming", "compute_drain_overlap"


def plan():
    """[dict(stage, workload, cand, cfg, extra opts)]: every RTL run of the phase, each in exactly one stage."""
    P, seen = [], set()

    def add(stage, wl, cand, cfg=M2, **xo):
        key = (wl, cand, cfg, tuple(sorted(xo.items())))
        if key not in seen:
            seen.add(key); P.append(dict(stage=stage, workload=wl, cand=cand, cfg=cfg, xo=xo))

    for wl in PRIMARY + SECOND + ["backpressure"]:
        add("baseline", wl, "A_row"); add("baseline", wl, "A_row", M1)
    for wl in PRIMARY + SECOND:
        for cand in ("A_1c", "A_2c", "A_4c", "A_8c"):
            if wl in PRIMARY or cand == "A_2c":
                add("bus", wl, cand)
    for wl in PRIMARY:
        add("bus", wl, "A_2c", M1)
    for wl in PRIMARY + SECOND:
        for cand in [c for c in CANDS if CANDS[c]["group"] == "B1"]:
            if wl in PRIMARY or cand == "B1_pf2_w2" or (cand == "B1_dense_w1" and wl in ("fresh_m16_n8", "split_unequal")):
                add("b1_packing", wl, cand)
    for wl in PRIMARY + ["split_unequal", "split_late"]:
        for cand in [c for c in CANDS if CANDS[c]["group"] == "B2"]:
            add("b2_scheduling", wl, cand)
    for wl in PRIMARY + SECOND:
        for cand in [c for c in CANDS if CANDS[c]["group"] == "B1+B2"]:
            if wl in PRIMARY or cand == "B12_pf2_w1":
                add("b1b2", wl, cand)
    for wl in PRIMARY:
        add("b1b2", wl, "B12_pf2_w1", M1)
    for wl in PRIMARY + SECOND:
        for cand in [c for c in CANDS if CANDS[c]["group"] in ("C", "C+B1", "D", "D+B1", "U")]:
            if wl in PRIMARY or cand in ("D_2c_pf2_par", "U"):
                add("topology", wl, cand)
    for wl in PRIMARY:
        add("topology", wl, "U", M1)
    add("topology", "backpressure", "U"); add("topology", "backpressure", "B12_pf2_w1")
    for wl in ("fresh_k64", "split_k32"):
        for cand in ("A_2c", "B12_pf2_w1", "C_2c_pf2_par", "D_2c_pf2_par"):
            for mb in (24000, 48000):
                add("source", wl, cand, srcmb=mb)
            add("source", wl, cand, srclat=8)
    for wl in ("s32_fresh_k64", "s32_split_k64", "s32_split_k64_stag", "s32_prefill"):
        for cand in ("A_row", "A_2c", "B1_pf2_w2", "B12_pf2_w1", "C_2c_pf2_par", "D_2c_pf2_par", "U"):
            add("scale", wl, cand)
    for wl in ("t64_fresh_k128", "t64_split_k128", "t64_split_k128_stag"):
        for cand in ("A_2c", "B1_pf2_w2", "B12_pf2_w1", "D_2c_pf2_par", "U"):
            add("scale", wl, cand)
    return P


def run_id(e):
    x = "".join(f"_{k}{v}" for k, v in sorted(e["xo"].items()))
    return f"{e['workload']}__{e['cand']}{x}"


def run_of(e, W=None):
    W = W or workloads()
    w = W[e["workload"]]
    feed, fo = feed_of(e["cand"], w["C"], w["KMAX"])
    opts = dict(w["opts"]); opts.update(fo); opts.update(e["xo"]); opts["prof"] = 2
    r = p51._run(run_id(e), w["R"], w["C"], w["KMAX"], w["spec"], opts=opts, seed=w["seed"], cyc=True)
    r.update(feed=feed, stage=e["stage"], workload_id=e["workload"], cand=e["cand"], why=w["why"], xo=e["xo"], exp=e["stage"], role="primary" if w["primary"] else "supporting")
    return r


# ---------------------------------------------------------------- predictions (model first)

def model_opts(run):
    return {k: v for k, v in run["opts"].items() if k in ("ldgap", "ldpol", "ldord", "ldskip", "srcmb", "srclat", "uncon")}


def predict_one(e, W):
    w = W[e["workload"]]
    run = run_of(e, W)
    nc = 2 if e["cfg"] == M2 else 1
    feed = {k: v for k, v in run["feed"].items() if k != "UNCON"}
    jobs = M.jobs_of(w["spec"])
    out = dict(run_id=run["id"], stage=e["stage"], workload=e["workload"], candidate=e["cand"], configuration=e["cfg"], options=e["xo"])
    shapes = sorted({(j["part"], j["m"], j["k"], j["n"], j["full"], j["shared"]) for j in jobs})
    out["closed_form"] = M.terms_for_run(jobs, w["R"], w["C"], w["KMAX"], nc, feed, model_opts(run))
    if run["opts"].get("sinkmode"):
        out["cycle_model"] = None
        out["note"] = "the sink is not always ready: the cycle model covers an ideal sink only; the closed-form interval adds the mean-rate drain term of the phase-5.2.1 model"
    else:
        r = M.simulate(jobs, w["R"], w["C"], KMAX=w["KMAX"], nc=nc, feed=feed, opts=model_opts(run))
        out["cycle_model"] = dict(cycles=r["cycles"], utilization=r["utilization"], steady_interval=[M.steady(r["intervals"][p]) for p in (0, 1)],
                                  mean_interval=[(sum(r["intervals"][p]) / len(r["intervals"][p])) if r["intervals"][p] else None for p in (0, 1)],
                                  compute_starts=[t["compute_start_cycle"] for t in r["tiles"]], beats=len(r["beats"]), load_cycles=r["counters"]["load_cycles"],
                                  converter_contention_cycles=r["counters"]["conv_contention"])
    return out


def predict(stage=None):
    W = workloads()
    P = [e for e in plan() if not stage or e["stage"] == stage]
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "predictions.json")
    cur = json.load(open(path)) if os.path.exists(path) else dict(runs={})
    t0 = time.time()
    with ThreadPoolExecutor(1) as ex:
        res = list(ex.map(lambda e: predict_one(e, W), P))
    for r in res:
        cur["runs"][f"{r['run_id']}/{r['configuration']}"] = r
    cur.update(what="predictions of the phase-5.2.2 RTL runs, written by `python3 tb/p522.py predict` and committed before the RTL simulation of the stage (see the git history of this file)",
               evidence=dict(cycle_model="CYCLE_SIMULATED (model/aixv2/p522_model.py simulate: control only, ideal sink)", closed_form="ANALYTICAL (model/aixv2/p522_model.py terms)"),
               model_sha256_16=hashlib.sha256(open(os.path.join(ROOT, "model/aixv2/p522_model.py"), "rb").read()).hexdigest()[:16])
    json.dump(cur, open(path, "w"), indent=1, sort_keys=True)
    print(f"{len(res)} predictions in {time.time() - t0:.0f} s -> {os.path.relpath(path, ROOT)}")
    return 0


# ---------------------------------------------------------------- RTL runs and their raw data

def extend(res):
    """Phase-5.2.1 summary extensions + the feeder's own counters; consistency checks restated for several ports."""
    pfx = os.path.join(WORK, f"{res['run']['id']}.{res['cfg']}")
    res["txn_text"] = open(pfx + ".txn").read().replace(",A ,", ",A,").replace(",A\0,", ",A,")
    res["cx_text"] = p521.merge_cycles(open(pfx + ".cx").read(), res["cyc"])
    txn = list(csv.DictReader(io.StringIO(res["txn_text"]))); cx = list(csv.DictReader(io.StringIO(res["cx_text"])))
    res["tiles"] = p521.extend_tiles(res["tiles"], txn)
    s = p521.extend_summary(res["summary"], res, res["tiles"], txn, cx)
    cnt, run = res["cnt"], res["run"]
    cyc = cnt["sim_cycles"]
    s["stall_5_2_2"] = {str(p): {c: cnt.get(f"cls2_p{p}_{c}", 0) for c in CLS2} for p in (0, 1)}
    s["candidate"] = run["cand"]; s["stage"] = run["stage"]; s["workload_id"] = run["workload_id"]
    w, C, KMAX = run, run["C"], run["KMAX"]
    c = CANDS[run["cand"]]
    bus = None if c["uncon"] else (KMAX if c["kmaxbus"] else c["bwc"] * C)
    npo = 0 if c["uncon"] else (1 if c["topo"] == 0 else 2)
    ports = []
    for q in range(npo):
        ports.append(dict(port=q, beats=cnt[f"port{q}_beats"], physical_bytes=cnt[f"port{q}_physical_bytes"], payload_bytes=cnt[f"port{q}_payload_bytes"], hold_cycles=cnt[f"port{q}_hold_cycles"],
                          occupancy_of_elapsed=cnt[f"port{q}_beats"] / s["elapsed_cycles"], fill=(cnt[f"port{q}_payload_bytes"] / cnt[f"port{q}_physical_bytes"]) if cnt[f"port{q}_physical_bytes"] else None))
    pay = sum(int(t["payload_bytes"]) for t in txn)
    s["feeder"] = dict(ports=ports, bus_elements_per_port=bus, bus_bytes_per_port=None if bus is None else 2 * bus, aggregate_bus_bytes=None if bus is None else 2 * bus * npo,
                       beats=len(txn), payload_bytes=pay, physical_bytes=sum(p["physical_bytes"] for p in ports),
                       useful_bytes_per_cycle=pay / s["elapsed_cycles"], physical_bytes_per_cycle=sum(p["physical_bytes"] for p in ports) / s["elapsed_cycles"],
                       a_buffer_writes=cnt["a_buffer_writes"], b_buffer_rows_written=cnt["b_buffer_rows_written"], staging_busy_cycles=[cnt["staging0_busy_cycles"], cnt["staging1_busy_cycles"]],
                       wait_port_cycles=[cnt["wait_port_cycles_p0"], cnt["wait_port_cycles_p1"]], wait_source_cycles=[cnt["wait_source_cycles_p0"], cnt["wait_source_cycles_p1"]],
                       wait_feeder_cycles=[cnt["wait_feeder_cycles_p0"], cnt["wait_feeder_cycles_p1"]], wait_landing_cycles=[cnt["wait_landing_cycles_p0"], cnt["wait_landing_cycles_p1"]],
                       converter_contention_cycles=cnt["flag_converter_contention"])
    chk = s["consistency"]
    chk["cls2_sum_to_cycles"] = all(sum(s["stall_5_2_2"][str(p)].values()) == cyc for p in (0, 1))
    chk["transactions_equal_load_cycles"] = len(txn) == cnt["transactions"] and (c["uncon"] or len(txn) == sum(p["beats"] for p in ports))
    chk["port_payload"] = bool(c["uncon"]) or pay == sum(p["payload_bytes"] for p in ports)
    chk["cycle_payload"] = sum(int(r["payload_bytes"]) for r in cx) == pay
    chk["b_rows"] = bool(c["uncon"]) or cnt["b_buffer_rows_written"] == sum(int(t["rows"]) for t in txn if t["operand"] == "B")
    s["consistent"] = all(chk.values())
    res["summary"] = s
    return res


def config_of(res, versions):
    run, wl, cfg = res["run"], res["wl"], res["cfg"]
    ovl = p51.CONFIGS[cfg]
    R, C, KMAX, F = run["R"], run["C"], run["KMAX"], run.get("F", 4)
    c = CANDS[run["cand"]]
    o = {k: v for k, v in run["opts"].items() if k != "prof"}
    srcs = p51.SRC[ovl] + p51.COMMON + ["tb/mx/tb_mxs.sv", "tb/p51.py", "tb/p522.py"]
    bus = None if c["uncon"] else (KMAX if c["kmaxbus"] else c["bwc"] * C)
    return dict(
        run_id=run["id"], workload_id=run["workload_id"], candidate=run["cand"], candidate_group=c["group"], candidate_description=c["desc"], stage=run["stage"], purpose=run["why"],
        configuration=cfg, execution_mode=MODE[cfg], evidence="RTL_SIMULATED", git_base_commit=p51._git("rev-parse", "HEAD"),
        source_sha256_16={s: hashlib.sha256(open(os.path.join(ROOT, s), "rb").read()).hexdigest()[:16] for s in srcs}, tools=versions, simulation_command=res["sim_cmd"],
        build_parameters=dict(R=R, C=C, KMAX=KMAX, F=F, OVL=ovl, **run["feed"]), reproduce=f"python3 tb/p522.py bench {run['stage']}",
        random_seeds=dict(workload_data_and_shapes=run["workload"].get("seed", 1), bench_sink_and_stall_lfsr=run.get("seed", 1)),
        array=dict(R=R, C=C, cells=R * C, partition_rows=R // 2, KMAX=KMAX), rtl=dict(engine="mx_stream", feeder="mx_feed", NC=2 if ovl == 2 else 1, W=48, S=24, accumulator_banks=1, converter_banks=1),
        workload=dict(spec=run["workload"], sha256=wl["sha256"], tiles=len(wl["jobs"]), tile_shapes_m_k_n=sorted({(j["m"], j["k"], j["n"]) for j in wl["jobs"]})[:12], useful_macs=wl["macs"],
                      operand_blocks=dict(A=wl["blocks_a"], B=wl["blocks_b"])),
        feeder=dict(unconstrained=bool(c["uncon"]), topology={0: "one shared port", 1: "A port + B port, shared by the partitions", 2: "one port per partition"}[c["topo"]] if not c["uncon"] else None,
                    ports=None if c["uncon"] else (1 if c["topo"] == 0 else 2), bus_elements_per_port=bus, bus_bytes_per_port=None if bus is None else 2 * bus,
                    a_segment_elements=None if bus is None else min(bus, KMAX), b_rows_per_beat_max=c["pf"], b_rows_written_per_cycle=c["bwr"], b_rows_staged=max(0, c["pf"] - c["bwr"]),
                    b_packing="no padding between rows" if c["dense"] else "fixed slot of C elements per row",
                    order={0: "A, then B", 1: "B, then A", 2: "A and B as soon as their context is free"}[o.get("ldord", 0)],
                    arbitration={0: "round robin per beat", 1: "partition 0 first", 2: "round robin per tile", 3: "longest-waiting beat first"}[o.get("ldpol", 2)],
                    hold_port_while_staged=not o.get("ldskip", 0), source=dict(payload_millibytes_per_cycle=o.get("srcmb", 0) or None, startup_latency_cycles=o.get("srclat", 0),
                                                                                 valid_probability_16=o.get("srcp", 16), note="0 / None = ideal source (ASSUMPTION)")),
        operand_buffer_capacity=dict(contexts_per_buffer=2 if ovl == 2 else 1, a_rows=R, a_row_elements=KMAX, b_rows=KMAX, b_row_elements=C, b_buffers=2),
        result_path=dict(fifo_rows=F, epilogue_register_rows=1, converter="one bank shared by both partitions, one row per cycle"),
        backpressure=dict(sink={0: "always ready", 1: f"random, ready with probability {o.get('sinkp', 12)}/16"}.get(o.get("sinkmode", 0), "periodic")),
        time_base="cycle counts only; in the trace files 1 microsecond = 1 clock cycle",
        files=["config.json", "summary.json", "events.jsonl.gz", "tile_metrics.csv", "operand_transactions.csv.gz", "cycle_counters.csv.gz", "stall_breakdown.csv"])


def write_run(res, versions):
    run, cfg = res["run"], res["cfg"]
    d = os.path.join(OUT, "workloads", run["stage"], run["workload_id"], run["cand"] + "".join(f"_{k}{v}" for k, v in sorted(run["xo"].items())), cfg)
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
    s, cnt = res["summary"], res["cnt"]
    with open(os.path.join(d, "stall_breakdown.csv"), "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["kind", "partition_id", "name", "cycles", "share_of_simulated_cycles"])
        for p in (0, 1):
            for c in CLS2:
                w.writerow(["primary", p, c, s["stall_5_2_2"][str(p)][c], round(s["stall_5_2_2"][str(p)][c] / cnt["sim_cycles"], 6)])
        for f in p521.FLAGS:
            w.writerow(["overlapping_condition", "", f, cnt[f"flag_{f}"], round(cnt[f"flag_{f}"] / cnt["sim_cycles"], 6)])
        for p in (0, 1):
            for k in ("wait_port_cycles", "wait_gap_cycles", "wait_source_cycles", "wait_feeder_cycles", "wait_landing_cycles", "frozen_cycles", "frozen_row_conflict_cycles", "operand_starved_cycles"):
                w.writerow(["overlapping_condition", p, k, cnt[f"{k}_p{p}"], round(cnt[f"{k}_p{p}"] / cnt["sim_cycles"], 6)])
        for k in ("fifo_full_cycles", "fifo_empty_cycles", "drain_valid_cycles", "drain_fire_cycles", "writeback_valid_cycles", "sink_ready_cycles", "operand_ctx_wait_cycles",
                  "staging0_busy_cycles", "staging1_busy_cycles", "port0_hold_cycles", "port1_hold_cycles"):
            w.writerow(["overlapping_condition", "", k, cnt[k], round(cnt[k] / cnt["sim_cycles"], 6)])
    return d


def execute(entries, quiet=False, jobs=6):
    """entries: plan() rows. Builds, simulates, extends."""
    os.makedirs(WORK, exist_ok=True)
    W = workloads()
    out = []
    for cfg in sorted({e["cfg"] for e in entries}):
        runs = [run_of(e, W) for e in entries if e["cfg"] == cfg]
        res, _ = p51.execute(runs, cfgs=[cfg], workdir=WORK, quiet=True, jobs=jobs)
        for r in res:
            if os.path.exists(os.path.join(WORK, f"{r['run']['id']}.{cfg}.txn")) and r["cnt"].get("cycles"):
                extend(r)
            else:
                r["summary"]["consistent"] = False
            if not quiet:
                s = r["summary"]
                print(f"{r['run']['id']:44s} {MODE[cfg]}  {'PASS' if r['ok'] else 'FAIL'}  cycles {s.get('elapsed_cycles', 0):6d}  util {s.get('matrix_utilization', 0):.3f}  consistent {s.get('consistent')}"
                      + ("  " + "; ".join(r["errors"][:2]) if r["errors"] else "") + ("" if s.get("consistent") else "  " + str([k for k, v in s.get("consistency", {}).items() if not v])), flush=True)
            out.append(r)
    return out


def bench(stage):
    stages = list(STAGES) if stage == "all" else [stage]
    rc = 0
    for st in stages:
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
                       list=[dict(run_id=r["run"]["id"], workload=r["run"]["workload_id"], candidate=r["run"]["cand"], configuration=r["cfg"], options=r["run"]["xo"], passed=r["ok"],
                                  cycles=r["summary"].get("elapsed_cycles")) for r in res]),
                  open(os.path.join(OUT, "stages", st + ".json"), "w"), indent=1)
        print(f"stage {st}: {len(res)} runs in {time.time() - t0:.0f} s, {len(bad)} failing or inconsistent")
        rc |= bool(bad)
    return rc


# ---------------------------------------------------------------- correctness of the feeder configurations (8x8, short, randomized)

REG_FEEDS = {
    "default": (dict(), dict()),
    "bus8": (dict(BW=8), dict()),                                             # an A row of 16 elements in two beats
    "bus8_ba": (dict(BW=8), dict(ldord=1)),
    "pf2_w2": (dict(BW=16, PF=2, BWR=2), dict()),
    "pf2_w1": (dict(BW=16, PF=2, BWR=1), dict()),
    "pf4_w1": (dict(BW=32, PF=4, BWR=1), dict()),
    "pf4_w2": (dict(BW=32, PF=4, BWR=2), dict()),
    "pf8_w8": (dict(BW=64, PF=8, BWR=8), dict(ldord=2)),
    "pf4_w1_par": (dict(BW=32, PF=4, BWR=1), dict(ldord=2, ldskip=1, ldpol=3)),
    "pf2_w1_par_rrs": (dict(BW=16, PF=2, BWR=1), dict(ldord=2, ldskip=1, ldpol=0)),
    "dense_pf8_w1": (dict(BW=16, PF=8, BWR=1, DENSE=1), dict(ldord=2, ldskip=1)),
    "dense_pf8_w2": (dict(BW=16, PF=8, BWR=2, DENSE=1), dict()),
    "par": (dict(BW=16), dict(ldord=2, ldpol=3)),
    "ba": (dict(BW=16), dict(ldord=1)),
    "c_8": (dict(NP=2, TOPO=1, BW=8), dict()),
    "c_16_pf2_par": (dict(NP=2, TOPO=1, BW=16, PF=2, BWR=1), dict(ldord=2, ldskip=1)),
    "d_8": (dict(NP=2, TOPO=2, BW=8), dict()),
    "d_16_pf2_par": (dict(NP=2, TOPO=2, BW=16, PF=2, BWR=2), dict(ldord=2)),
    "d_16_pf2_w1_par": (dict(NP=2, TOPO=2, BW=16, PF=2, BWR=1), dict(ldord=2, ldskip=1, ldpol=3)),
    "uncon": (dict(UNCON=1), dict(uncon=1, ldord=2)),
    "source": (dict(BW=16, PF=2, BWR=1), dict(srcmb=9000, srclat=3, srcp=11, ldord=2, ldskip=1)),
    "source_c": (dict(NP=2, TOPO=1, BW=16, PF=2, BWR=2), dict(srcmb=14000, srcp=9, ldord=2)),
    "source_d_gap": (dict(NP=2, TOPO=2, BW=8), dict(srcp=12, ldgap=1)),
}


def reg_workloads():
    T = p51.tiles
    rnd = lambda full, **kw: dict(dict(count=20, m=[1, 8 if full else 4], k=[1, 16], n=[1, 8], res="fresh"), **kw)
    W = {
        "full_fresh": (T(12, 8, 16, 8, seed=8), {}, "simultaneous compute and operand refill, full tiles"),
        "k_not_divisible": (T(12, 8, 13, 8, seed=9), {}, "K = 13: partial final packed beat, partial last A segment"),
        "k_odd_small": (dict(seed=10, segs=[dict(full=1, parts={"0": [dict(count=16, m=[1, 8], k=[1, 7], n=[1, 8])]})]), {}, "K from 1 to 7: beats with fewer rows than the packing factor"),
        "irregular_full": (dict(seed=3, kind="wide", segs=[dict(full=1, parts={"0": [rnd(1)]})]), {}, "random shapes, wide exponent range"),
        "special_values": (dict(seed=4, kind="special", segs=[dict(full=1, parts={"0": [rnd(1)]})]), {}, "NaN, infinities, zeros, subnormals in the operands"),
        "weight_reuse": (T(16, 8, 14, 8, res="weight", seed=5), {}, "weights resident: only A is refilled"),
        "activation_reuse": (T(16, 8, 14, 8, res="act", seed=6), {}, "activations resident: only B is refilled"),
        "split_independent": (T(14, 4, 16, 8, full=0, split_both=True, seed=3), {}, "SPLIT, independent weights"),
        "split_shared": (T(14, 4, 15, 8, full=0, split_both=True, shared=1, seed=3), {}, "SPLIT, shared weights"),
        "split_shared_resident": (T(14, 4, 16, 8, res="weight", full=0, split_both=True, shared=1, seed=7), {}, "SPLIT, shared weights, resident"),
        "split_irregular": (dict(seed=5, segs=[dict(full=0, parts={"0": [rnd(0)], "1": [rnd(0, count=27)]})]), {}, "SPLIT, random shapes, unequal tile counts"),
        "split_arrivals": (dict(seed=11, segs=[dict(full=0, parts={"0": [rnd(0, arr=[0, 9])], "1": [rnd(0, arr=[0, 40])]})]), {}, "SPLIT, unequal partition arrival times"),
        "split_p1_only": (dict(seed=6, segs=[dict(full=0, parts={"1": [rnd(0)]})]), {}, "only partition 1 (context and partition boundary: rows R/2 .. R-1, buffer B1)"),
        "mode_transitions": (dict(seed=7, segs=[dict(full=1, parts={"0": [dict(count=5, m=[1, 8], k=[1, 16], n=[1, 8])]}),
                                                dict(full=0, parts={"0": [dict(count=6, m=[1, 4], k=[1, 16], n=[1, 8])], "1": [dict(count=4, m=[1, 4], k=[1, 16], n=[1, 8])]}),
                                                dict(full=1, parts={"0": [dict(count=3, m=8, k=16, n=8, res="weight")]}), dict(full=0, parts={"1": [dict(count=5, m=[1, 4], k=[1, 16], n=[1, 8])]}),
                                                dict(full=1, parts={"0": [dict(count=6, m=[1, 8], k=[1, 16], n=[1, 8], res="resident")]})]), {}, "FULL / SPLIT transitions"),
        "tiny_then_split": (dict(seed=12, segs=[dict(full=1, parts={"0": [dict(count=1, m=8, k=1, n=1)]}), dict(full=0, parts={"1": [dict(count=3, m=4, k=1, n=1)]}),
                                                dict(full=1, parts={"0": [dict(count=1, m=4, k=1, n=1)]}), dict(full=0, parts={"0": [dict(count=2, m=3, k=2, n=2)], "1": [dict(count=3, m=3, k=1, n=4)]}),
                                                dict(full=1, parts={"0": [dict(count=1, m=3, k=1, n=2)]}), dict(full=0, parts={"1": [dict(count=3, m=4, k=2, n=2)]})]), {},
                            "very small FULL tiles followed by SPLIT tiles (the mode-change corner found in this phase)"),
        "backpressure": (dict(seed=13, segs=[dict(full=1, parts={"0": [rnd(1)]}), dict(full=0, parts={"0": [rnd(0)], "1": [rnd(0)]})]), dict(sinkmode=1, sinkp=7), "random sink, FULL then SPLIT"),
        "stalls": (dict(seed=50, segs=[dict(full=1, parts={"0": [rnd(1)]}), dict(full=0, parts={"0": [rnd(0)], "1": [rnd(0)]})]), dict(stall=1, sinkmode=1, sinkp=10), "injected partition stalls and a random sink"),
        "reset_mid_run": (dict(seed=55, segs=[dict(full=1, parts={"0": [rnd(1)]}), dict(full=0, parts={"0": [rnd(0)], "1": [rnd(0)]})]), dict(rst=157), "reset while beats are in flight"),
    }
    return W


def reg_suite():
    S = []
    for fn, (feed, fo) in REG_FEEDS.items():
        for wn, (spec, wo, why) in reg_workloads().items():
            o = dict(wo); o.update(fo); o["maxcyc"] = 80000
            S.append(dict(p51._run(f"{fn}.{wn}", 8, 8, 16, spec, opts=o, seed=3 + len(S)), feed=feed, feed_name=fn, wl_name=wn, why=why))
    return S


def regress():
    S = reg_suite()
    wd = tempfile.mkdtemp(prefix="p522r_")
    t0 = time.time()
    res, _ = p51.execute(S, cfgs=[M1, M2], workdir=wd, quiet=True)
    bad = [r for r in res if not r["ok"]]
    for r in bad[:20]:
        print("FAIL", r["run"]["id"], r["cfg"], "; ".join(r["errors"][:2]))
    print(f"{len(res)} runs ({len(REG_FEEDS)} feeder configurations x {len(reg_workloads())} workloads x 2 engine configurations) in {time.time() - t0:.0f} s, {len(bad)} failing")
    _record(regress=dict(runs=len(res), failing=len(bad), array="8x8, KMAX 16", rows_checked_twice="engine output and sink, bit-exact against the model",
                         feeders={k: dict(build=v[0], options=v[1]) for k, v in REG_FEEDS.items()}, workloads={k: v[2] for k, v in reg_workloads().items()},
                         tests=[dict(test=r["run"]["id"], configuration=r["cfg"], tiles=r["cnt"].get("tiles"), cycles=r["cnt"].get("cycles"), transactions=r["cnt"].get("transactions"),
                                     result="PASS" if r["ok"] else "FAIL") for r in res]))
    shutil.rmtree(wd, ignore_errors=True)
    return 1 if bad else 0


def _record(**kw):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "rtl_tests.json")
    cur = json.load(open(path)) if os.path.exists(path) else {}
    cur.update(tool=p51.tool_versions()["simulator"], **kw)
    json.dump(cur, open(path, "w"), indent=1)


# seeded bugs: (file, old, new, what). Each must make at least one run of MUT_RUNS fail.
MUTANTS = [
    ("rtl/mx/mx_feed.v", "assign u_k[(gu*BWR + gq)*KW +: KW] = (busy ? st_k : k0) + gq;", "assign u_k[(gu*BWR + gq)*KW +: KW] = (busy ? st_k : k0);", "packed B: every row of a beat written to the first row's index"),
    ("rtl/mx/mx_feed.v", "else if (acc) begin st_k <= k0 + BWR;", "else if (acc) begin st_k <= k0 + BWR + 1;", "staged B rows written one index too high"),
    ("rtl/mx/mx_feed.v", "if (busy) begin st_k <= st_k + BWR; st_data <= st_data >> (BWR*C*16); end", "if (busy) begin st_k <= st_k + BWR; end", "staging register not shifted: the same rows written again"),
    ("rtl/mx/mx_feed.v", "assign b_ready[gu] = !busy;\n        assign b_pend[gu] = busy;", "assign b_ready[gu] = 1'b1;\n        assign b_pend[gu] = busy;", "feeder always ready: a beat accepted while rows are staged is lost"),
    ("rtl/mx/mx_feed.v", "assign b_rdy_nxt[gu] = busy ? (st_rem <= BWR) : !(acc && rows > BWR);", "assign b_rdy_nxt[gu] = 1'b1;", "feeder announces ready while rows are staged (handshake check)"),
    ("rtl/mx/mx_feed.v", "st_buf <= ld_buf[PB]; st_ctx <= ld_ctx[PB]; end", "st_buf <= ld_buf[PB]; st_ctx <= !ld_ctx[PB]; end", "staged rows written into the other operand context (a context that may be in use)"),
    ("rtl/mx/mx_feed.v", "assign wb_valid[gb*BWR + gq] = u_valid[SU*BWR + gq] && ((NU == 2) || (u_buf[SU] == gb));", "assign wb_valid[gb*BWR + gq] = u_valid[SU*BWR + gq] && ((NU == 2) || (u_buf[SU] != gb));",
     "B rows routed to the other partition's buffer"),
    ("rtl/mx/mx_feed.v", "      localparam PA = (TOPO == 2) ? gp : 0;", "      localparam PA = (TOPO == 2) ? (1 - gp) : 0;", "partition-local feeders: A beats of port h written into the other half"),
    ("rtl/mx/mx_feed.v", "if (j < ncol && (i * ncol + j) < BW) un[(i*C + j)*16 +: 16] = ld_data[(PB*BW + i * ncol + j)*16 +: 16];", "if (j < ncol && (i * ncol + j) < BW) un[(i*C + j)*16 +: 16] = ld_data[(PB*BW + i * C + j)*16 +: 16];",
     "dense packing unpacked with the fixed slot"),
    ("rtl/mx/mx_feed.v", "assign u_first[gu*BWR + gq] = !busy && ld_first[PB] && (gq == 0);", "assign u_first[gu*BWR + gq] = !busy && ld_first[PB];", "every row of the first beat restarts the block exponent maximum (equivalent: the rows of one cycle are combined after the restart; must NOT fail)"),
    ("rtl/mx/mx_stream.v", "mx = wa_first[wp] ? 8'd1 : ea_max[lc_*R + lrow];", "mx = 8'd1;", "A row exponent maximum restarted by every segment of a multi-beat row"),
    ("rtl/mx/mx_stream.v", "bufA[(lc_*R + lrow)*KMAX + wa_seg[wp*SW +: SW] * AW + lj] <= pv_;", "bufA[(lc_*R + lrow)*KMAX + lj] <= pv_;", "every A segment written at the start of the row"),
    ("rtl/mx/mx_stream.v", "lk = (NBW > 1) ? ((wb_k[wp*KW +: KW] / NBW) * NBW + (wp % NBW)) : wb_k[wp*KW +: KW];", "lk = (NBW > 1) ? ((wb_k[wp*KW +: KW] / NBW) * NBW) : wb_k[wp*KW +: KW];", "banked B write: every bank port writes bank 0"),
    ("rtl/mx/mx_stream.v", "for (wp = 0; wp < NBW; wp = wp + 1) if (wb_valid[wp] && (((NC > 1) && wb_ctx[wp]) == (lc_ != 0)) && wb_first[wp]) begin mx = 8'd1; rst_ = 1'b1; end",
     "for (wp = 0; wp < NBW; wp = wp + 1) if (1'b0) begin mx = 8'd1; rst_ = 1'b1; end", "B column exponent maxima never restarted at a new block"),
    ("rtl/mx/mx_stream.v", "          else if (mode_flush) sv_ <= 1'b0;\n", "", "the row chain is not emptied at a mode change (the phase-5.1 defect fixed in this phase)"),
    ("rtl/mx/mx_stream.v", "(mode ? st_a1 : (st_a0 | {|(rdeep & rc & lowmask), |(rdeep & ~rc & lowmask)}))", "(mode ? st_a1 : st_a0)", "lower-half A context reported free while a FULL job's stream is still above it (the second phase-5.1 defect)"),
]
# (run of reg_suite, engine configurations): few distinct feeder builds, every mutated line exercised by at least one of them
MUT_RUNS = [("pf4_w1.full_fresh", (M2,)), ("pf4_w1.k_not_divisible", (M2,)), ("pf4_w1.split_independent", (M2, M1)), ("pf4_w1.mode_transitions", (M2,)), ("pf4_w2.irregular_full", (M2,)),
            ("pf4_w2.split_shared", (M2,)), ("dense_pf8_w1.irregular_full", (M2,)), ("dense_pf8_w1.split_irregular", (M2,)), ("bus8.full_fresh", (M2, M1)), ("bus8.irregular_full", (M2,)),
            ("d_16_pf2_w1_par.split_irregular", (M2,)), ("d_16_pf2_w1_par.full_fresh", (M2,)), ("default.tiny_then_split", (M2, M1)), ("default.mode_transitions", (M2,))]


def mutants():
    by_id = {r["id"]: r for r in reg_suite()}
    todo = [(by_id[rid], cfg) for rid, cfgs in MUT_RUNS for cfg in cfgs]
    wd = tempfile.mkdtemp(prefix="p522m_")
    for r, _ in todo:
        if not os.path.exists(os.path.join(wd, f"{r['id']}.vec.json")):
            json.dump(p51.build_workload(r["workload"], r["R"], r["C"], r["KMAX"], os.path.join(wd, f"{r['id']}.vec")), open(os.path.join(wd, f"{r['id']}.vec.json"), "w"))
    keys = sorted({(cfg, tuple(sorted(r["feed"].items()))) for r, cfg in todo})
    good, lines = True, []
    for i, (fn, old, new, what) in enumerate(MUTANTS):
        text = open(os.path.join(ROOT, fn)).read()
        assert text.count(old) == 1, (fn, old)
        tmp = tempfile.mkdtemp(prefix="p522mut_")
        src = os.path.join(tmp, os.path.basename(fn))
        open(src, "w").write(text.replace(old, new))
        kw = dict(stream_src=src) if fn.endswith("mx_stream.v") else dict(feed_src=src)
        failed, built = [], True
        try:
            with ThreadPoolExecutor(4) as ex:
                exes = dict(zip(keys, ex.map(lambda kv: p51.build(8, 8, 16, p51.CONFIGS[kv[1][0]], 4, mdir=os.path.join(tmp, f"obj{kv[0]}"), feed=dict(kv[1][1]), **kw), enumerate(keys))))
            with ThreadPoolExecutor(6) as ex:
                futs = [(r["id"], cfg, ex.submit(p51.run_one, r, cfg, wd, None, exes[(cfg, tuple(sorted(r["feed"].items())))])) for r, cfg in todo]
                failed = [f"{rid}/{MODE[cfg]}" for rid, cfg, f in futs if not f.result()["ok"]]
        except RuntimeError:
            built = False
        expect_fail = "must NOT fail" not in what
        verdict = "detected" if (built and failed and expect_fail) else ("passes (as it should)" if built and not failed and not expect_fail else "MISSED")
        good &= verdict != "MISSED"
        lines.append(f"mutant [{what}]: {verdict}" + (f"  ({len(failed)} of {len(todo)} runs fail, first {failed[0]})" if failed else ""))
        print(lines[-1], flush=True)
        shutil.rmtree(tmp, ignore_errors=True)
    _record(mutants=dict(all_as_expected=good, runs_per_mutant=len(todo), results=lines))
    return 0 if good else 1


# ---------------------------------------------------------------- baseline reproduction

def verify():
    """Every phase-5.2.1 run on the new bench and feeder (default parameters): summary and raw files against results/phase5_2_1."""
    runs = p521.suite()
    res = p521.execute(runs, quiet=True)
    ref_root = os.path.join(ROOT, "results", "phase5_2_1", "workloads")
    diff, same = [], 0
    for r in res:
        d = os.path.join(ref_root, r["run"]["exp"], r["run"]["id"], r["cfg"])
        import gzip
        what = []
        if json.loads(json.dumps(r["summary"])) != json.load(open(os.path.join(d, "summary.json"))):
            what.append("summary")
        if gzip.open(os.path.join(d, "operand_transactions.csv.gz"), "rt").read() != r["txn_text"]:
            what.append("operand_transactions")
        if gzip.open(os.path.join(d, "cycle_counters.csv.gz"), "rt").read() != r["cx_text"]:
            what.append("cycle_counters")
        if not r["ok"]:
            what.append("FAIL")
        if what:
            diff.append(f"{r['run']['id']}/{r['cfg']}: " + ", ".join(what))
        else:
            same += 1
    print(f"{len(res)} phase-5.2.1 runs re-simulated with the default feeder, {same} identical (summary, transactions, cycle counters), {len(diff)} differ")
    for d in diff[:12]:
        print("  ", d)
    os.makedirs(OUT, exist_ok=True)
    cur = {}
    path = os.path.join(OUT, "baseline_reproduction.json")
    if os.path.exists(path):
        cur = json.load(open(path))
    cur["phase5_2_1"] = dict(what="all runs of results/phase5_2_1 re-simulated with rtl/mx/mx_feed.v at its default parameters and the phase-5.2.2 bench; summary.json, operand_transactions.csv.gz and "
                                  "cycle_counters.csv.gz compared with the committed files", runs=len(res), identical=same, different=diff, command="python3 tb/p522.py verify", tool=p51.tool_versions()["simulator"])
    json.dump(cur, open(path, "w"), indent=1)
    return 1 if diff else 0


def verify51():
    """Every phase-5.1 benchmark run on the current RTL: which summary fields differ from results/phase5_1 (the two engine
    corrections of this phase change the reported operand-context occupancy of FULL tiles with k < R / 2, nothing else)."""
    runs = p51.bench_suite()
    work = os.path.join(WORK, "v51"); os.makedirs(work, exist_ok=True)
    res, _ = p51.execute(runs, cfgs=p521.CFGS, workdir=work, quiet=True)
    ref = {c: json.load(open(os.path.join(ROOT, "results", "phase5_1", c, "summary.json"))) for c in p521.CFGS}
    diff = []

    def walk(a, b, path, out):
        if isinstance(a, dict) and isinstance(b, dict):
            for k in sorted(set(a) | set(b)):
                walk(a.get(k), b.get(k), path + "/" + k, out)
        elif a != b:
            out.append(dict(field=path, phase5_1=a, now=b))

    for r in res:
        out = []
        walk(ref[r["cfg"]][r["run"]["id"]], json.loads(json.dumps(r["summary"])), "", out)
        if out or not r["ok"]:
            diff.append(dict(run=r["run"]["id"], configuration=r["cfg"], passed=r["ok"], fields=out))
    print(f"{len(res)} phase-5.1 runs re-simulated, {len(res) - len(diff)} identical summaries, {len(diff)} differ")
    for d in diff:
        print("  ", d["run"], d["configuration"], [(f["field"], f["phase5_1"], f["now"]) for f in d["fields"]][:4])
    path = os.path.join(OUT, "baseline_reproduction.json")
    cur = json.load(open(path)) if os.path.exists(path) else {}
    cur["phase5_1"] = dict(what="every phase-5.1 benchmark run re-simulated on the phase-5.2.2 RTL and bench; the complete summary of each run compared with results/phase5_1/<configuration>/summary.json "
                                "(results/phase5_1 itself is left as it was generated in phase 5.1)", runs=len(res), identical=len(res) - len(diff), different=diff,
                           cycle_counts_changed=sum(1 for d in diff if any(f["field"] == "/elapsed_cycles" for f in d["fields"])), all_pass=all(r["ok"] for r in res),
                           command="python3 tb/p522.py verify51", tool=p51.tool_versions()["simulator"])
    json.dump(cur, open(path, "w"), indent=1)
    return 0 if all(r["ok"] for r in res) else 1


def smoke():
    S = [r for r in reg_suite() if r["feed_name"] in ("pf4_w1_par", "dense_pf8_w1", "c_16_pf2_par", "d_16_pf2_w1_par", "bus8") and r["wl_name"] in ("full_fresh", "split_shared", "tiny_then_split")]
    res, _ = p51.execute(S, cfgs=[M2], quiet=True)
    bad = [r for r in res if not r["ok"]]
    print(f"{len(res)} runs, {len(bad)} failing", [r["run"]["id"] for r in bad])
    return 1 if bad else 0


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__); return 2
    if a[0] == "plan":
        P = plan()
        for st in STAGES:
            n = [e for e in P if e["stage"] == st]
            print(f"{st:14s} {len(n):4d} runs  {STAGES[st]}")
        print(f"{'total':14s} {len(P):4d}")
        return 0
    if a[0] == "predict":
        return predict(a[1] if len(a) > 1 else None)
    if a[0] == "bench":
        return bench(a[1])
    if a[0] == "regress":
        return regress()
    if a[0] == "mutants":
        return mutants()
    if a[0] == "verify":
        return verify()
    if a[0] == "verify51":
        return verify51()
    if a[0] == "smoke":
        return smoke()
    if a[0] == "synth":
        import p522_synth
        return p522_synth.main()
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main())
