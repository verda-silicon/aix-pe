#!/usr/bin/env python3
"""Phase 5.1 harness: one workload, three engine configurations, raw profiling data (docs/50).

    python3 tb/p51.py smoke                 a few short runs of every configuration (used by tb/regress.py)
    python3 tb/p51.py regress               the directed and randomized correctness suite, all configurations
    python3 tb/p51.py bench [filter]        the benchmark matrix -> results/phase5_1/<configuration>/...
    python3 tb/p51.py wave <run_id> <cfg>   re-run one benchmark with a VCD waveform (not committed; path printed)

Configurations: baseline (OVL 0, rtl/mx/mx_engine.v), compute_drain_overlap (OVL 1), full_streaming (OVL 2), the last
two in rtl/mx/mx_stream.v. A run = (array, workload, options, seed); the same workload file and options go to all three.
Evidence class of everything written here: RTL_SIMULATED (Verilator), at the array size named in the run.
"""
from __future__ import annotations

import csv, gzip, hashlib, io, json, math, os, shutil, statistics, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
from model.aixv2.numerics import f32_to_bf16, gemm_fixwin_np  # noqa: E402

CONFIGS = {"baseline": 0, "compute_drain_overlap": 1, "full_streaming": 2}
OUT = os.path.join(ROOT, "results", "phase5_1")
VFLAGS = "--binary --timing -j 0 -Wno-fatal -Wno-WIDTH -Wno-UNOPTFLAT -Wno-UNUSED -Wno-CASEINCOMPLETE -Wno-MULTIDRIVEN -Wno-BLKSEQ -CFLAGS -std=gnu++20".split()
L0SRC = ["rtl/l0/l0_bank.v", "rtl/l0/l0_banked.v", "rtl/l0/l0_warb.v", "rtl/l0/l0_reader.v", "rtl/l0/l0_wback.v", "rtl/l0/l0_dma.v", "rtl/l0/l0_vsyn.v", "rtl/l0/l0_ingress.v"]
SRC = {0: ["rtl/mx/mx_engine.v"] + L0SRC, 1: ["rtl/mx/mx_stream.v", "rtl/mx/mx_feed.v"] + L0SRC, 2: ["rtl/mx/mx_stream.v", "rtl/mx/mx_feed.v"] + L0SRC}
FEED_KEYS = ("NP", "BW", "PF", "BWR", "TOPO", "DENSE", "L0NB", "L0WB", "L0DEPTH", "L0RLAT", "L0TP", "L0MAP", "L0RB", "L0ARB", "L0ACC", "L0FIX", "L0MASKG", "L0RDW", "WBK", "L0WL", "L0WARB", "L0WFIX", "DMA", "NCB", "CARB", "GVU", "L0RARB", "L0RBND", "L0WBND", "INGQ", "INGNI")      # parameters of the operand feeder (phase 5.2.2); absent = the phase-5.1 slice port
COMMON = ["rtl/mx/mx_cell.v", "rtl/mx/win2f32.v", "rtl/fwd/drain_fwd.v"]
CLASSES = ["COMPUTE", "IDLE", "DRAIN_TAIL", "UNUSED", "WAIT_OPERAND", "WAIT_ACC_CONTEXT", "WAIT_OUTPUT_BUFFER", "DOWNSTREAM_BACKPRESSURE",
           "PARTITION_CONFLICT", "MODE_SWITCH", "MEMORY_PORT", "DEPENDENCY", "INJECTED_STALL", "OTHER"]


# ---------------------------------------------------------------- workloads

def _dim(rng, v):
    return int(rng.integers(v[0], v[1] + 1)) if isinstance(v, (tuple, list)) else int(v)


def build_workload(spec: dict, R: int, C: int, KMAX: int, path: str) -> dict:
    """spec = {seed, kind, segs: [{full: 0|1, parts: {"0": [group, ...], "1": [...]}}]}; a group is
    {count, m, k, n, res, shared, arr}: m / k / n are numbers or [lo, hi] (drawn per tile), res is the operand residency
    (fresh | weight | act | resident: which of A / B is reused by every tile of the group), shared = 1 makes a partition-1
    group read partition 0's B blocks (same index, shared weights), arr is the arrival delay of each tile in cycles
    (number or [lo, hi]); arr_at = {"<tile index in the group>": cycles} delays single tiles (phase 5.2.4c: it sets the phase
    between the partitions). chain = 1 (phase 5.2.4a): the A block of every tile of the group after the first is the result of
    the tile before it, converted to BF16 (a producer - consumer chain; needs k = n and one m). Writes the bench's
    workload file; returns {jobs, macs, overflow, sha256}."""
    rng = np.random.default_rng(spec.get("seed", 1))
    kind = spec.get("kind", "gauss")
    A, B, jobs = [], [], []

    def block(rows, cols):
        x = rng.standard_normal((rows, cols)).astype(np.float32)
        if kind == "wide":
            x = (x * 2.0 ** rng.integers(-20, 21, (rows, cols))).astype(np.float32)
        b = f32_to_bf16(x).astype(np.uint16)
        if kind == "special":
            pool = np.array([0x0000, 0x8000, 0x0001, 0x007F, 0x7F80, 0xFF80, 0x7FC0, 0x7F7F, 0x0080], np.uint16)
            b = np.where(rng.random((rows, cols)) < 0.1, rng.choice(pool, (rows, cols)), b).astype(np.uint16)
        return b

    for si, seg in enumerate(spec["segs"]):
        full = int(seg.get("full", 1))
        per_part, b_ids0 = {}, []
        for p in (0, 1):
            lst = []
            for g in seg.get("parts", {}).get(str(p), []):
                res = g.get("res", "fresh")
                a_keep = b_keep = None
                pool, a_pool, b_pool = int(g.get("pool", 0)), [], []          # pool = n: fresh operands cycle through n blocks (they must fit in L0)
                for t in range(g["count"]):
                    m, k, n = _dim(rng, g["m"]), _dim(rng, g["k"]), _dim(rng, g["n"])
                    assert 1 <= m <= (R if full else R // 2) and 1 <= k <= KMAX and 1 <= n <= C, (m, k, n)
                    shared = int(g.get("shared", 0)) if p == 1 else 0
                    if shared:
                        b = b_ids0[len(lst)]
                        k, n = B[b].shape
                    elif res in ("weight", "resident") and b_keep is not None and B[b_keep].shape == (k, n):
                        b = b_keep
                    elif pool and len(b_pool) == pool and B[b_pool[t % pool]].shape == (k, n):
                        b = b_keep = b_pool[t % pool]
                    else:
                        B.append(block(k, n)); b = b_keep = len(B) - 1; b_pool.append(b)
                    src = None
                    if g.get("chain") and t > 0:
                        assert (lst[-1]["m"], lst[-1]["n"]) == (m, k), "a chained tile reads the result of the tile before it as its A block"
                        A.append(None); a = len(A) - 1; src = lst[-1]
                    elif res in ("act", "resident") and a_keep is not None and A[a_keep].shape == (m, k):
                        a = a_keep
                    elif pool and len(a_pool) == pool and A[a_pool[t % pool]].shape == (m, k):
                        a = a_keep = a_pool[t % pool]
                    else:
                        A.append(block(m, k)); a = a_keep = len(A) - 1; a_pool.append(a)
                    lst.append(dict(seg=si, part=p, full=full, shared=shared, m=m, k=k, n=n, a=a, b=b, arr=_dim(rng, g.get("arr", 0)) + int(g.get("arr_at", {}).get(str(t), 0))))
                    if src is not None:
                        lst[-1]["_src"] = src
                    if p == 0:
                        b_ids0.append(b)
            per_part[p] = lst
        for i in range(max(len(per_part[0]), len(per_part[1]))):       # interleave: the order inside a partition is what matters
            for p in (0, 1):
                if i < len(per_part[p]):
                    jobs.append(per_part[p][i])
    out, overflow, macs = io.StringIO(), 0, 0
    cache = {}
    for t, j in enumerate(jobs):
        j["tile"] = t
    for j in jobs:                                # a chained A block is the BF16 of its producer's result (the producer comes earlier in its partition)
        src = j.pop("_src", None)
        if src is not None:
            j["src"] = src["tile"]
            Y = np.ascontiguousarray(gemm_fixwin_np(A[src["a"]], B[src["b"]])[0])
            A[j["a"]] = f32_to_bf16(Y.view(np.float32) if Y.dtype != np.float32 else Y).astype(np.uint16).reshape(src["m"], src["n"])
    for i, a in enumerate(A):
        out.write(f"A {i} {a.shape[0]} {a.shape[1]}\n" + "\n".join(" ".join(f"{int(v):04x}" for v in r) for r in a) + "\n")
    for i, b in enumerate(B):
        out.write(f"B {i} {b.shape[0]} {b.shape[1]}\n" + "\n".join(" ".join(f"{int(v):04x}" for v in r) for r in b) + "\n")
    for t, j in enumerate(jobs):
        out.write(f"J {t} {j['seg']} {j['part']} {j['full']} {j['shared']} {j['m']} {j['k']} {j['n']} {j['a']} {j['b']} {j['arr']}\n")
    for t, j in enumerate(jobs):
        key = (j["a"], j["b"])
        if key not in cache:
            cache[key] = gemm_fixwin_np(A[j["a"]], B[j["b"]])
        Y, info = cache[key]
        overflow += info["overflow"]; macs += j["m"] * j["k"] * j["n"]
        for i in range(j["m"]):
            out.write(f"E {t} {i} " + " ".join(f"{int(v):08x}" for v in Y[i]) + "\n")
    text = out.getvalue()
    with open(path, "w") as fh:
        fh.write(text)
    assert len(A) <= 300 and len(B) <= 300 and len(jobs) <= 300
    return dict(jobs=jobs, macs=macs, overflow=overflow, sha256=hashlib.sha256(text.encode()).hexdigest(), blocks_a=len(A), blocks_b=len(B))


def tiles(count, m, k, n, res="fresh", full=1, split_both=False, shared=0, arr=0, seed=1, kind="gauss", pool=0):
    """The common workload: `count` tiles of one shape per partition."""
    g = dict(count=count, m=m, k=k, n=n, res=res, arr=arr)
    if pool:
        g["pool"] = pool
    parts = {"0": [g]}
    if not full and split_both:
        parts["1"] = [dict(g, shared=shared)]
    return dict(seed=seed, kind=kind, segs=[dict(full=full, parts=parts)])


# ---------------------------------------------------------------- build and run

def _log2(x):
    return max(1, math.ceil(math.log2(x)))


def _feed_tag(feed):
    return "".join(f"_{k.lower()}{feed[k]}" for k in FEED_KEYS if k in feed and (feed[k] or k in ("L0TP", "L0MAP"))) + ("_uncon" if feed.get("UNCON") else "")


_BUILD_GUARD, _BUILD_LOCKS = threading.Lock(), {}


def build(R, C, KMAX, ovl, F=4, waves=False, stream_src=None, mdir=None, feed=None, feed_src=None):
    """stream_src / feed_src: another mx_stream.v / mx_feed.v (a seeded bug); it is built in its own directory `mdir`.
    feed: operand feeder parameters {NP, BW, PF, BWR, TOPO, DENSE} and UNCON (the bench's block backdoor)."""
    feed = {k: v for k, v in (feed or {}).items() if v or k in ("L0TP", "L0MAP")}
    mdir = mdir or os.path.join(ROOT, "tb", f"obj_mxs_{R}x{C}x{KMAX}_o{ovl}_f{F}" + _feed_tag(feed) + ("_w" if waves else ""))
    with _BUILD_GUARD:                             # one build per directory at a time: two threads that need the same bench must not compile into it together
        lock = _BUILD_LOCKS.setdefault(mdir, threading.Lock())
    with lock:
        return _build(R, C, KMAX, ovl, F, waves, stream_src, mdir, feed, feed_src)


def _build(R, C, KMAX, ovl, F, waves, stream_src, mdir, feed, feed_src):
    exe = os.path.join(mdir, "sim")
    rtl = [(stream_src if (stream_src and s.endswith("mx_stream.v")) else feed_src if (feed_src and s.endswith("mx_feed.v")) else s) for s in SRC[ovl]]
    srcs = ["tb/mx/tb_mxs.sv"] + rtl + COMMON
    stamp = os.path.join(mdir, "stamp")
    newest = max(os.path.getmtime(os.path.join(ROOT, s)) for s in srcs)
    if os.path.exists(exe) and os.path.exists(stamp) and os.path.getmtime(stamp) >= newest:
        return exe
    par = dict(R=R, C=C, KMAX=KMAX, RW=_log2(R) + 1, CW=_log2(C) + 1, KW=_log2(KMAX) + 1, OVL=ovl, F=F, FW=_log2(F + 1))
    par.update({k: feed[k] for k in FEED_KEYS if k in feed})
    cmd = ["verilator"] + VFLAGS + (["-DMXS"] if ovl else []) + (["-DUNCON"] if feed.get("UNCON") else []) + (["--trace", "-DWAVES"] if waves else []) + \
          [f"-G{k}={v}" for k, v in par.items()] + ["--Mdir", mdir, "--top-module", "tb_mxs"] + srcs + ["-o", "sim"]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if r.returncode and os.path.isdir(mdir):       # objects left by an interrupted build do not link: build once more from an empty directory
        shutil.rmtree(mdir, ignore_errors=True)
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("verilator failed:\n" + r.stdout[-3000:] + r.stderr[-3000:])
    open(stamp, "w").write(" ".join(cmd))
    return exe


def run_one(run: dict, cfg: str, workdir: str, waves: str | None = None, exe: str | None = None) -> dict:
    """run = {id, R, C, KMAX, F, workload (spec), opts {ldgap, sinkmode, sinkn, sinkp, stall, rst}, seed, cyc}"""
    ovl = CONFIGS[cfg]
    R, C, KMAX, F = run["R"], run["C"], run["KMAX"], run.get("F", 4)
    exe = exe or build(R, C, KMAX, ovl, F, waves=bool(waves), feed=(run.get("feed") if ovl else None))
    vec = os.path.join(workdir, f"{run['id']}.vec")
    if not os.path.exists(vec + ".json"):
        wl = build_workload(run["workload"], R, C, KMAX, vec)
        json.dump(wl, open(vec + ".json", "w"))
    wl = json.load(open(vec + ".json"))
    pfx = os.path.join(workdir, f"{run['id']}.{cfg}")
    opts = dict(run.get("opts", {}))
    args = [f"+vec={vec}", f"+out={pfx}", f"+seed={run.get('seed', 1)}", f"+cyc={1 if run.get('cyc') else 0}"] + [f"+{k}={v}" for k, v in sorted(opts.items())]
    if waves:
        args.append(f"+wave={waves}")
    t0 = time.time()
    r = subprocess.run([exe] + args, cwd=ROOT, capture_output=True, text=True)
    cnt = {}
    for line in r.stdout.splitlines():
        if line.startswith("CNT "):
            _, k, v = line.split()
            cnt[k] = int(v)
    ok = "RESULT: PASS" in r.stdout
    errs = [l for l in r.stdout.splitlines() if l.startswith("ERROR")][:8]
    events = list(csv.DictReader(open(pfx + ".ev"))) if os.path.exists(pfx + ".ev") else []
    cyc = open(pfx + ".cyc").read() if run.get("cyc") and os.path.exists(pfx + ".cyc") else None
    cmd = "python3 tb/p51.py bench " + run["id"]
    return dict(run=run, cfg=cfg, ok=ok, errors=errs, cnt=cnt, events=events, cyc=cyc, wl=wl, wall=round(time.time() - t0, 2),
                sim_cmd=" ".join([os.path.relpath(exe, ROOT)] + [a.replace(workdir, "<workdir>") for a in args]), cmd=cmd)


# ---------------------------------------------------------------- analysis of one run (everything from the raw events and counters)

def tile_metrics(res: dict) -> list[dict]:
    jobs = {j["tile"]: j for j in res["wl"]["jobs"]}
    T = {t: dict(tile_id=t, partition_id=j["part"], mode="FULL" if j["full"] else "SPLIT", M=j["m"], N=j["n"], K=j["k"], shared=j["shared"],
                 a_block=j["a"], b_block=j["b"]) for t, j in jobs.items()}
    last_reset = max([int(e["cycle"]) for e in res["events"] if e["event"] == "reset"] + [-1])
    for e in res["events"]:
        t, c, ev = int(e["tile"]), int(e["cycle"]), e["event"]
        if t < 0:
            continue
        d = T[t]
        if d.get("completion_cycle") is None and ev in ("accept", "load_start") and d.get("_epoch", -1) < last_reset and c > last_reset and "accepted_cycle" in d:
            for k in [k for k in d if k.endswith("_cycle") or k in ("rows", "loaded_a", "loaded_b")]:      # the tile was restarted after a reset
                d.pop(k)
        if ev in ("accept", "load_start"):
            d["_epoch"] = c
        if ev == "accept":
            d["accepted_cycle"] = c
        elif ev == "load_start":
            d.setdefault("load_start_cycle", c); d["loaded_" + ("a" if e["buf"] == "A" else "b")] = 1
        elif ev == "load_end":
            d["load_end_cycle"] = c
        elif ev == "inject_first":
            d["first_inject_cycle"] = c
        elif ev == "inject_last":
            d["last_inject_cycle"] = c
        elif ev == "mac_first":
            d["compute_start_cycle"] = c
        elif ev == "mac_last":
            d["compute_end_cycle"] = c; d["valid_mac_operations"] = int(e["arg"])
        elif ev == "drain_row":
            d.setdefault("drain_start_cycle", c); d["drain_end_cycle"] = c; d["rows"] = d.get("rows", 0) + 1
        elif ev == "wb_row":
            d["writeback_end_cycle"] = c
        elif ev == "done":
            d["done_cycle"] = c
        elif ev == "complete":
            d["completion_cycle"] = c
    out = []
    for t in sorted(T):
        d = T[t]; d.pop("_epoch", None)
        if "compute_start_cycle" in d and "compute_end_cycle" in d and "accepted_cycle" in d:
            d["wait_launch_cycles"] = max(0, d["compute_start_cycle"] - d["accepted_cycle"] - 1)
            d["frozen_cycles"] = (d["compute_end_cycle"] - d["compute_start_cycle"] + 1) - (d["K"] + d["M"] + d["N"] - 2)
            d["drain_blocked_cycles"] = (d["drain_end_cycle"] - d["drain_start_cycle"] + 1) - d["M"]
            d["stall_cycles"] = d["wait_launch_cycles"] + d["frozen_cycles"] + d["drain_blocked_cycles"]
        out.append(d)
    return out


def _stats(v):
    if not v:
        return None
    s = sorted(v)
    return dict(mean=round(statistics.fmean(s), 3), median=statistics.median(s), p95=s[min(len(s) - 1, math.ceil(0.95 * len(s)) - 1)], max=s[-1], min=s[0], n=len(s))


def summarize(res: dict, tm: list[dict]) -> dict:
    run, cnt = res["run"], res["cnt"]
    R, C = run["R"], run["C"]
    cycles = cnt.get("cycles", 0)
    macs = cnt.get("macs_p0", 0) + cnt.get("macs_p1", 0)
    s = dict(run_id=run["id"], configuration=res["cfg"], passed=res["ok"], evidence="RTL_SIMULATED", array=f"{R}x{C}", cells=R * C,
             tiles=cnt.get("tiles", 0), elapsed_cycles=cycles, valid_mac_operations=macs)
    if not cycles:
        return s
    s["tile_throughput"] = cnt["tiles"] / cycles
    s["effective_macs_per_cycle"] = macs / cycles
    s["matrix_utilization"] = macs / (R * C * cycles)
    split = any(t["mode"] == "SPLIT" for t in tm)
    s["partition_utilization"] = [cnt.get(f"macs_p{p}", 0) / ((R * C / 2 if split else R * C) * cycles) for p in (0, 1)] if split else [s["matrix_utilization"], None]
    # initiation interval: distance between consecutive compute starts inside a partition
    ii, steady = {}, []
    for p in (0, 1):
        cs = [t["compute_start_cycle"] for t in tm if t["partition_id"] == p and "compute_start_cycle" in t]
        d = [b - a for a, b in zip(cs, cs[1:])]
        ii[str(p)] = _stats(d)
        if len(d) >= 5:
            steady += d[2:-1]                      # warm-up (first two intervals) and the last interval left out
        elif d:
            steady += d[-1:]
    s["initiation_interval"] = ii
    s["steady_state_interval"] = statistics.median(steady) if steady else None
    lat = [t["completion_cycle"] - t["accepted_cycle"] for t in tm if "completion_cycle" in t and "accepted_cycle" in t]
    s["tile_latency_accept_to_complete"] = _stats(lat)
    first = tm[0] if tm else {}
    if "completion_cycle" in first:
        s["first_tile_latency"] = first["completion_cycle"] - min(first.get("load_start_cycle", first["accepted_cycle"]), first["accepted_cycle"]) + 1
    # overlap (engine-wide and inside one partition); denominators named in the keys
    L, Cc, D = cnt["load_cycles"], cnt["compute_cycles"], cnt["drain_cycles"]
    s["overlap"] = dict(load_cycles=L, compute_cycles=Cc, drain_cycles=D, writeback_cycles=cnt["writeback_cycles"],
                        compute_and_drain=cnt["compute_drain_cycles"], load_and_drain=cnt["load_drain_cycles"], load_and_compute=cnt["load_compute_cycles"], load_compute_drain=cnt["load_compute_drain_cycles"],
                        same_partition_compute_and_drain=cnt["compute_drain_cycles_p0"] + cnt["compute_drain_cycles_p1"],
                        same_partition_load_and_compute=cnt["load_compute_cycles_p0"] + cnt["load_compute_cycles_p1"],
                        same_partition_load_compute_drain=cnt["load_compute_drain_cycles_p0"] + cnt["load_compute_drain_cycles_p1"],
                        next_tile_compute_and_drain=cnt["next_tile_compute_drain_cycles_p0"] + cnt["next_tile_compute_drain_cycles_p1"],
                        next_tile_load_compute_drain=cnt["next_tile_load_compute_drain_cycles_p0"] + cnt["next_tile_load_compute_drain_cycles_p1"],
                        drain_hidden_by_next_tile_compute=(cnt["next_tile_compute_drain_cycles_p0"] + cnt["next_tile_compute_drain_cycles_p1"]) / D if D else None,
                        drain_hidden_by_compute=(cnt["compute_drain_cycles_p0"] + cnt["compute_drain_cycles_p1"]) / D if D else None,
                        load_hidden_by_compute=(cnt["load_compute_cycles_p0"] + cnt["load_compute_cycles_p1"]) / L if L else None)
    # the next tile's compute against this tile's drain, per pair of consecutive tiles of a partition
    pairs = hidden = 0
    for p in (0, 1):
        ts = [t for t in tm if t["partition_id"] == p and "drain_end_cycle" in t and "compute_end_cycle" in t]
        for a, b in zip(ts, ts[1:]):
            pairs += 1
            hidden += max(0, min(a["drain_end_cycle"], b["compute_end_cycle"]) - max(a["drain_start_cycle"], b["compute_start_cycle"]) + 1) > 0
    s["overlap"]["tile_pairs"] = pairs
    s["overlap"]["tile_pairs_next_computes_while_previous_drains"] = hidden
    s["stall"] = {str(p): {c: cnt.get(f"cls_p{p}_{c}", 0) for c in CLASSES} for p in (0, 1)}
    s["blocking_conditions"] = {k[5:]: v for k, v in cnt.items() if k.startswith("flag_")}
    s["occupancy"] = dict(out_fifo_mean=cnt["fifo_level_sum"] / cnt["sim_cycles"], out_fifo_max=cnt["fifo_level_max"],
                          acc_rows_mean=[cnt[f"acc_rows_sum_p{p}"] / cnt["sim_cycles"] for p in (0, 1)], acc_rows_max=[cnt[f"acc_rows_max_p{p}"] for p in (0, 1)],
                          operand_ctx_mean=cnt["operand_ctx_sum"] / cnt["sim_cycles"], operand_ctx_max=cnt["operand_ctx_max"], mac_cells_max=cnt["mac_cells_max"])
    s["data"] = dict(operand_bytes_loaded=cnt["bytes_loaded"], operand_bytes_reused=cnt["bytes_reused"], accumulator_bytes_drained=cnt["bytes_acc_drained"],
                     result_bytes_written=cnt["bytes_result"], operand_bandwidth_peak=cnt["bytes_load_peak"], operand_bandwidth_mean=cnt["bytes_loaded"] / cycles,
                     drain_bandwidth_peak=cnt["bytes_result_peak"], drain_bandwidth_mean=cnt["bytes_result"] / cycles,
                     bytes_per_useful_mac=(cnt["bytes_loaded"] + cnt["bytes_result"]) / macs if macs else None)
    s["tile_stall_cycles"] = dict(wait_launch=sum(t.get("wait_launch_cycles", 0) for t in tm), frozen=sum(t.get("frozen_cycles", 0) for t in tm),
                                  drain_blocked=sum(t.get("drain_blocked_cycles", 0) for t in tm))
    # internal consistency of the raw data
    chk = {}
    chk["classes_sum_to_cycles"] = all(sum(s["stall"][str(p)].values()) == cnt["sim_cycles"] for p in (0, 1))
    chk["macs_equal_workload"] = macs == res["wl"]["macs"] or cnt.get("resets", 0) > 0
    chk["tile_macs"] = all(t.get("valid_mac_operations") == t["M"] * t["K"] * t["N"] for t in tm)
    chk["tile_order"] = all(t.get("accepted_cycle", 0) <= t.get("compute_start_cycle", 0) < t.get("drain_start_cycle", 1 << 60) <= t.get("drain_end_cycle", 0)
                            < t.get("completion_cycle", 0) and t.get("compute_end_cycle", 1 << 60) < t.get("drain_end_cycle", 0) for t in tm)
    chk["compute_class_equals_counter"] = all(s["stall"][str(p)]["COMPUTE"] == cnt[f"compute_cycles_p{p}"] for p in (0, 1))
    chk["rows_drained"] = sum(t.get("rows", 0) for t in tm) >= sum(t["M"] for t in tm)
    s["consistency"] = chk
    s["consistent"] = all(chk.values())
    return s


# ---------------------------------------------------------------- suites

def _run(id, R, C, KMAX, workload, opts=None, seed=1, cyc=False, F=4, group=""):
    return dict(id=id, R=R, C=C, KMAX=KMAX, F=F, workload=workload, opts=opts or {}, seed=seed, cyc=cyc, group=group)


def regress_suite():
    """Directed and randomized correctness runs (8x8 and 4x4, short): every one must PASS on all three configurations."""
    rnd = lambda full: dict(count=24, m=[1, 8 if full else 4], k=[1, 16], n=[1, 8], res="fresh")
    S = []
    S.append(_run("two_tiles", 8, 8, 16, tiles(2, 8, 16, 8), cyc=True))
    S.append(_run("long_sequence", 8, 8, 16, tiles(64, 8, 16, 8)))
    S.append(_run("resident_operands", 8, 8, 16, tiles(32, 8, 12, 8, res="resident")))
    S.append(_run("weight_reuse", 8, 8, 16, tiles(24, 8, 16, 8, res="weight")))
    S.append(_run("activation_reuse", 8, 8, 16, tiles(24, 8, 16, 8, res="act")))
    S.append(_run("short_k", 8, 8, 16, tiles(32, 8, 1, 8, res="resident")))
    S.append(_run("one_by_one", 8, 8, 16, tiles(32, 1, 1, 1)))
    S.append(_run("irregular_full", 8, 8, 16, dict(seed=3, kind="wide", segs=[dict(full=1, parts={"0": [rnd(1)]})])))
    S.append(_run("special_values", 8, 8, 16, dict(seed=4, kind="special", segs=[dict(full=1, parts={"0": [rnd(1)]})])))
    S.append(_run("split_independent", 8, 8, 16, tiles(24, 4, 16, 8, full=0, split_both=True)))
    S.append(_run("split_shared_weights", 8, 8, 16, tiles(24, 4, 16, 8, full=0, split_both=True, shared=1)))
    S.append(_run("split_shared_resident", 8, 8, 16, tiles(24, 4, 16, 8, res="weight", full=0, split_both=True, shared=1)))
    S.append(_run("split_irregular", 8, 8, 16, dict(seed=5, segs=[dict(full=0, parts={"0": [rnd(0)], "1": [dict(rnd(0), count=31)]})])))
    S.append(_run("split_shared_mix", 8, 8, 16, dict(seed=8, segs=[dict(full=0, parts={
        "0": [dict(count=18, m=[1, 4], k=[1, 16], n=[1, 8])],
        "1": [dict(count=5, m=[1, 4], k=1, n=1, shared=1), dict(count=4, m=[1, 4], k=[1, 16], n=[1, 8]), dict(count=5, m=[1, 4], k=1, n=1, shared=1), dict(count=4, m=[1, 4], k=[1, 6], n=[1, 8])]})])))
    S.append(_run("split_p1_only", 8, 8, 16, dict(seed=6, segs=[dict(full=0, parts={"1": [rnd(0)]})])))
    S.append(_run("mode_transitions", 8, 8, 16, dict(seed=7, segs=[
        dict(full=1, parts={"0": [dict(count=5, m=[1, 8], k=[1, 16], n=[1, 8])]}), dict(full=0, parts={"0": [dict(count=6, m=[1, 4], k=[1, 16], n=[1, 8])], "1": [dict(count=4, m=[1, 4], k=[1, 16], n=[1, 8])]}),
        dict(full=1, parts={"0": [dict(count=3, m=8, k=16, n=8, res="weight")]}), dict(full=0, parts={"1": [dict(count=5, m=[1, 4], k=[1, 16], n=[1, 8])]}),
        dict(full=1, parts={"0": [dict(count=6, m=[1, 8], k=[1, 16], n=[1, 8], res="resident")]})])))
    for i, (sm, sp) in enumerate(((1, 8), (1, 3), (2, 3))):
        S.append(_run(f"backpressure_{i}", 8, 8, 16, dict(seed=10 + i, segs=[dict(full=1, parts={"0": [rnd(1)]})]), opts=dict(sinkmode=sm, sinkp=sp, sinkn=sp), seed=20 + i))
        S.append(_run(f"backpressure_split_{i}", 8, 8, 16, dict(seed=30 + i, segs=[dict(full=0, parts={"0": [rnd(0)], "1": [rnd(0)]})]), opts=dict(sinkmode=sm, sinkp=sp, sinkn=sp), seed=40 + i))
    S.append(_run("random_stalls", 8, 8, 16, dict(seed=50, segs=[dict(full=1, parts={"0": [rnd(1)]}), dict(full=0, parts={"0": [rnd(0)], "1": [rnd(0)]})]), opts=dict(stall=1, sinkmode=1, sinkp=10), seed=51))
    S.append(_run("stalls_resident", 8, 8, 16, tiles(40, 8, 8, 8, res="resident"), opts=dict(stall=1, sinkmode=1, sinkp=6), seed=52))
    S.append(_run("input_stalls", 8, 8, 16, dict(seed=53, segs=[dict(full=1, parts={"0": [dict(rnd(1), arr=[0, 30])]})]), opts=dict(ldgap=2)))
    S.append(_run("fifo_1", 8, 8, 16, tiles(32, 8, 4, 8, res="resident"), opts=dict(sinkmode=1, sinkp=9), seed=54, F=1))
    S.append(_run("reset_mid_run", 8, 8, 16, dict(seed=55, segs=[dict(full=1, parts={"0": [rnd(1)]}), dict(full=0, parts={"0": [rnd(0)], "1": [rnd(0)]})]), opts=dict(rst=157)))
    S.append(_run("reset_split", 8, 8, 16, tiles(20, 4, 9, 8, res="weight", full=0, split_both=True), opts=dict(rst=101, sinkmode=1, sinkp=10), seed=56))
    S.append(_run("small_array", 4, 4, 8, dict(seed=57, kind="special", segs=[dict(full=1, parts={"0": [dict(count=30, m=[1, 4], k=[1, 8], n=[1, 4])]}),
                                                                             dict(full=0, parts={"0": [dict(count=30, m=[1, 2], k=[1, 8], n=[1, 4])], "1": [dict(count=30, m=[1, 2], k=[1, 8], n=[1, 4])]})]),
                  opts=dict(sinkmode=1, sinkp=11), seed=58))
    S.append(_run("rect_array", 8, 16, 32, dict(seed=59, segs=[dict(full=1, parts={"0": [dict(count=20, m=[1, 8], k=[1, 32], n=[1, 16])]}),
                                                              dict(full=0, parts={"0": [dict(count=20, m=[1, 4], k=[1, 32], n=[1, 16])], "1": [dict(count=20, m=[1, 4], k=[1, 32], n=[1, 16], shared=1)]})])))
    return S


MUTANTS = [  # (old, new, what); "must NOT fail" marks a change that keeps the function
    ("wire [1:0] enp = {!stall[1] && !conflict[1], !stall[0] && !conflict[0]};", "wire [1:0] enp = {!stall[1], !stall[0]};", "no ownership stall: a blocked drain no longer holds the next wavefront"),
    ("(!sv[slot_n0] || scd[slot_n0] <= 1)", "(!sv[slot_n0] || scd[slot_n0] <= 3)", "partition 0 launches two cycles early"),
    ("sv[slot_d0] && scd[slot_d0] == 0 && dr[0] <= sel[slot_d0]};", "sv[slot_d0] && scd[slot_d0] == 0};", "partition 0 drains rows before they are final"),
    ("ea_sel = sea[slot_g*R + r];", "ea_sel = ea_max[r];", "conversion reads the live exponent maxima instead of the job's snapshot"),
    ("assign a_use[1:0] = st_a0 | {|(rv & rc & lowmask), |(rv & ~rc & lowmask)};", "assign a_use[1:0] = st_a0;", "A context released while lower rows still read it"),
    ("assign b_use[1:0] = st_b0 | (psh ? st_b1 : 2'b00) | rd_s1;", "assign b_use[1:0] = st_b0 | (psh ? st_b1 : 2'b00);", "shared B context released while partition 1 still reads it"),
    ("assign out_tag = stag[slot_g];", "assign out_tag = stag[g ? slot_w1 : slot_w0];", "tile tag taken from the wrong job slot"),
    ("wire [18:0] cut  = y1s[gj] ? bundle(", "wire [18:0] cut  = hsh ? bundle(", "shared / independent B select follows the head instead of the wavefront (equivalent while launches are k + n - 1 apart: must NOT fail)"),
    ("      else if ((row_fire[0] && prow0 == r_) || (row_fire[1] && prow1 == r_)) own[r_] <= 1'b0;", "", "ownership never released (the engine must stop making progress)"),
    ("if (dr[p] + 1'b1 == sm[qs]) begin sv[qs] <= 1'b0; dsl[p] <= ~dsl[p]; dr[p] <= 0; done[p] <= 1'b1; end", "if (dr[p] + 1'b1 == sm[qs]) begin sv[qs] <= 1'b0; dsl[p] <= ~dsl[p]; dr[p] <= 0; done[p] <= !p; end", "partition 1 never reports done"),
    ("          else if (enp[1]) begin s1v <= y1v[gj-1];", "          else if (enp[0]) begin s1v <= y1v[gj-1];", "partition 1's B feed advances on partition 0's enable (isolation)"),
    ("wire g = (want == 2'b11) ? rr : want[1];", "wire g = want[1];", "drain arbiter always prefers partition 1 (still correct: must NOT fail)"),
]
MUTANT_TESTS = ["two_tiles", "long_sequence", "resident_operands", "weight_reuse", "split_shared_weights", "split_shared_mix", "split_irregular", "mode_transitions",
                "backpressure_0", "backpressure_split_1", "random_stalls", "stalls_resident"]


def mutants(cfgs=("compute_drain_overlap", "full_streaming"), quiet=False):
    """Every seeded bug in rtl/mx/mx_stream.v must make at least one run FAIL; returns (all as expected, lines)."""
    text = open(os.path.join(ROOT, "rtl/mx/mx_stream.v")).read()
    suite = [dict(r, opts=dict(r["opts"], maxcyc=60000)) for r in regress_suite() if r["id"] in MUTANT_TESTS]
    workdir = tempfile.mkdtemp(prefix="p51m_")
    for r in suite:
        json.dump(build_workload(r["workload"], r["R"], r["C"], r["KMAX"], os.path.join(workdir, f"{r['id']}.vec")), open(os.path.join(workdir, f"{r['id']}.vec.json"), "w"))
    good, lines = True, []
    for i, (old, new, what) in enumerate(MUTANTS):
        assert text.count(old) == 1, old
        tmp = tempfile.mkdtemp(prefix="p51mut_")
        src = os.path.join(tmp, "mx_stream.v")
        open(src, "w").write(text.replace(old, new))
        failed = []
        try:
            exes = {c: build(8, 8, 16, CONFIGS[c], 4, stream_src=src, mdir=os.path.join(tmp, f"obj{CONFIGS[c]}")) for c in cfgs}
            with ThreadPoolExecutor(6) as ex:
                futs = [(r["id"], c, ex.submit(run_one, r, c, workdir, None, exes[c])) for r in suite for c in cfgs]
                failed = [f"{rid}/{CONFIGS[c]}" for rid, c, f in futs if not f.result()["ok"]]
            built = True
        except RuntimeError:
            built = False
        expect_fail = "must NOT fail" not in what
        verdict = "detected" if (built and failed and expect_fail) else ("passes (as it should)" if built and not failed and not expect_fail else "MISSED")
        good &= verdict != "MISSED"
        lines.append(f"mutant [{what}]: {verdict}" + (f"  ({len(failed)} of {len(suite) * len(cfgs)} runs fail, first {failed[0]})" if failed else ""))
        if not quiet:
            print(lines[-1], flush=True)
    return good, lines


def bench_suite():
    """The benchmark matrix (brief section 12) as representative sweeps. Every run goes to all configurations."""
    S = []
    FULLT = lambda R, C, k, cnt, res, **kw: tiles(cnt, R, k, C, res=res, **kw)
    # 1. K sweep, full tiles, FULL mode; operands resident (ideal availability) and fresh
    for (R, C, KMAX, ks, cnt) in ((8, 8, 1024, (16, 32, 64, 128, 256, 512, 1024), 32), (16, 16, 1024, (16, 32, 64, 128, 256, 512, 1024), 32), (32, 32, 256, (16, 32, 64, 128, 256), 16)):
        for k in ks:
            for res in ("resident", "fresh"):
                S.append(_run(f"ksweep_{R}x{C}_k{k}_{res}", R, C, KMAX, FULLT(R, C, k, cnt, res, seed=k), group="k_sweep"))
    # 2. number of consecutive tiles
    for cnt in (1, 2, 4, 8, 16, 32, 64, 128):
        for res in ("resident", "fresh"):
            S.append(_run(f"tiles_16x16_k64_n{cnt}_{res}", 16, 16, 1024, FULLT(16, 16, 64, cnt, res, seed=cnt), group="tile_count", cyc=(cnt == 8)))
    # 3. execution modes: FULL, SPLIT with independent operands, SPLIT with shared weights, one partition only; partial and irregular tiles
    for k in (32, 128):
        for res in ("fresh", "weight"):
            S.append(_run(f"mode_full_k{k}_{res}", 16, 16, 1024, tiles(32, 16, k, 16, res=res, seed=3), group="modes"))
            S.append(_run(f"mode_split_indep_k{k}_{res}", 16, 16, 1024, tiles(32, 8, k, 16, res=res, full=0, split_both=True, seed=3), group="modes", cyc=(k == 32 and res == "fresh")))
            S.append(_run(f"mode_split_shared_k{k}_{res}", 16, 16, 1024, tiles(32, 8, k, 16, res=res, full=0, split_both=True, shared=1, seed=3), group="modes"))
            S.append(_run(f"mode_split_one_k{k}_{res}", 16, 16, 1024, tiles(32, 8, k, 16, res=res, full=0, seed=3), group="modes"))
    S.append(_run("mode_split_staggered_k32_resident", 16, 16, 1024, dict(seed=3, segs=[dict(full=0, parts={"0": [dict(count=32, m=8, k=32, n=16, res="resident")],
             "1": [dict(count=1, m=8, k=32, n=16, res="resident", arr=24), dict(count=31, m=8, k=32, n=16, res="resident")]})]), group="modes"))
    S.append(_run("mode_split_inphase_k32_resident", 16, 16, 1024, tiles(32, 8, 32, 16, res="resident", full=0, split_both=True, seed=3), opts=dict(ldpol=0), group="modes"))   # interleaved first loads: both partitions start together
    irr = lambda hi, cnt: dict(count=cnt, m=[1, hi], k=[4, 96], n=[1, 16], res="fresh")
    S.append(_run("shapes_full_irregular", 16, 16, 1024, dict(seed=11, segs=[dict(full=1, parts={"0": [irr(16, 48)]})]), group="shapes"))
    S.append(_run("shapes_split_irregular", 16, 16, 1024, dict(seed=12, segs=[dict(full=0, parts={"0": [irr(8, 48)], "1": [irr(8, 48)]})]), group="shapes"))
    S.append(_run("shapes_mode_transitions", 16, 16, 1024, dict(seed=13, segs=[dict(full=1, parts={"0": [irr(16, 8)]}), dict(full=0, parts={"0": [irr(8, 8)], "1": [irr(8, 8)]}),
             dict(full=1, parts={"0": [irr(16, 8)]}), dict(full=0, parts={"0": [irr(8, 8)], "1": [irr(8, 8)]}), dict(full=1, parts={"0": [irr(16, 8)]})]), group="shapes"))
    S.append(_run("shapes_partial_rows", 16, 16, 1024, tiles(32, 5, 64, 16, res="weight", seed=14), group="shapes"))
    S.append(_run("shapes_partial_cols", 16, 16, 1024, tiles(32, 16, 64, 5, res="weight", seed=15), group="shapes"))
    # 4. operand residency
    for res in ("fresh", "weight", "act", "resident"):
        S.append(_run(f"residency_full_{res}", 16, 16, 1024, tiles(32, 16, 64, 16, res=res, seed=21), group="residency"))
        S.append(_run(f"residency_split_{res}", 16, 16, 1024, tiles(32, 8, 64, 16, res=res, full=0, split_both=True, seed=21), group="residency"))
    # 5. bandwidth: operand delivery (one slice every 1 + gap cycles), drain bandwidth, random stalls
    for gap in (0, 1, 3, 7):
        for res in ("fresh", "weight"):
            S.append(_run(f"bw_load_gap{gap}_{res}", 16, 16, 1024, tiles(32, 16, 64, 16, res=res, seed=31), opts=dict(ldgap=gap) if gap else {}, group="bandwidth"))
    for n in (2, 4):
        S.append(_run(f"bw_drain_1of{n}", 16, 16, 1024, tiles(32, 16, 64, 16, res="resident", seed=32), opts=dict(sinkmode=2, sinkn=n), group="bandwidth"))
    for prob in (12, 8, 4):
        S.append(_run(f"bw_backpressure_p{prob}", 16, 16, 1024, tiles(32, 16, 64, 16, res="resident", seed=33), opts=dict(sinkmode=1, sinkp=prob), seed=prob, group="bandwidth", cyc=(prob == 8)))
    S.append(_run("bw_backpressure_split_p8", 16, 16, 1024, tiles(32, 8, 64, 16, res="resident", full=0, split_both=True, seed=33), opts=dict(sinkmode=1, sinkp=8), seed=8, group="bandwidth"))
    # load-port arbitration between the partitions: round robin per slice, partition 0 first (what rtl/pe/pe_top.v does), round robin per tile (the default here)
    for nm, wl in (("split_k32_fresh", tiles(32, 8, 32, 16, res="fresh", full=0, split_both=True, seed=3)), ("split_k128_fresh", tiles(32, 8, 128, 16, res="fresh", full=0, split_both=True, seed=3)),
                   ("moe_16x16", dict(seed=44, segs=[dict(full=0, parts={"0": [dict(count=12, m=[1, 8], k=32, n=16, res="fresh")], "1": [dict(count=12, m=[1, 8], k=32, n=16, res="fresh")]})]))):
        for pol, pn in ((0, "rr_slice"), (1, "p0_first"), (2, "rr_tile")):
            S.append(_run(f"sched_{pn}_{nm}", 16, 16, 1024, wl, opts=dict(ldpol=pol), group="scheduling"))
    S.append(_run("bw_input_stalls", 16, 16, 1024, tiles(32, 16, 64, 16, res="weight", arr=[0, 160], seed=34), group="bandwidth"))
    S.append(_run("bw_injected_stalls", 16, 16, 1024, tiles(32, 16, 64, 16, res="resident", seed=35), opts=dict(stall=1), seed=5, group="bandwidth"))
    for F in (1, 16):
        S.append(_run(f"bw_fifo{F}_backpressure_p8", 16, 16, 1024, tiles(32, 16, 64, 16, res="resident", seed=33), opts=dict(sinkmode=1, sinkp=8), seed=8, F=F, group="bandwidth"))
    # 6. LLM-shaped GEMMs. At the 64x64 target shape (L0 tile K = 128) and scaled to 16x16.
    for (R, C, KMAX, k, tag, cnt) in ((64, 64, 128, 128, "64x64", 4), (16, 16, 1024, 32, "16x16", 8)):
        H = R // 2
        # prefill: activations [M tokens, K] x weights [K, N]; a weight block is reused by `cnt` consecutive token tiles, activations are fresh
        S.append(_run(f"llm_prefill_{tag}", R, C, KMAX, dict(seed=41, segs=[dict(full=1, parts={"0": [dict(count=cnt, m=R, k=k, n=C, res="weight") for _ in range(4)]})]), group="llm", cyc=(R == 16)))
        # decode: one token (m = 1) against fresh weight blocks
        S.append(_run(f"llm_decode_m1_full_{tag}", R, C, KMAX, tiles(16, 1, k, C, res="act", seed=42), group="llm"))
        S.append(_run(f"llm_decode_m1_split_{tag}", R, C, KMAX, tiles(16, 1, k, C, res="act", full=0, split_both=True, seed=42), group="llm"))
        # decode batch of 4 requests
        S.append(_run(f"llm_decode_m4_split_{tag}", R, C, KMAX, tiles(16, 4, k, C, res="act", full=0, split_both=True, seed=43), group="llm"))
        # MoE: each partition runs its own experts, a few tokens per expert, fresh weights per expert
        S.append(_run(f"llm_moe_split_{tag}", R, C, KMAX, dict(seed=44, segs=[dict(full=0, parts={"0": [dict(count=12, m=[1, H], k=k, n=C, res="fresh")],
                                                                                              "1": [dict(count=12, m=[1, H], k=k, n=C, res="fresh")]})]), group="llm"))
        S.append(_run(f"llm_moe_full_{tag}", R, C, KMAX, dict(seed=44, segs=[dict(full=1, parts={"0": [dict(count=24, m=[1, H], k=k, n=C, res="fresh")]})]), group="llm"))
    # 7. array size, full tiles at K = 128 (64x64: the target configuration in RTL simulation)
    for (R, C, KMAX) in ((8, 8, 1024), (16, 16, 1024), (32, 32, 256), (64, 64, 128)):
        for res in ("resident", "fresh", "weight"):
            S.append(_run(f"scale_{R}x{C}_k128_{res}", R, C, KMAX, FULLT(R, C, 128, 8, res, seed=51), group="scale"))
    S.append(_run("scale_64x64_split_k128_weight", 64, 64, 128, tiles(8, 32, 128, 64, res="weight", full=0, split_both=True, seed=52), group="scale"))
    assert len({r["id"] for r in S}) == len(S)
    return S


def tool_versions():
    v = subprocess.run(["verilator", "--version"], capture_output=True, text=True).stdout.strip()
    return dict(simulator=v, python=sys.version.split()[0], numpy=np.__version__)


def _git(*a):
    return subprocess.run(["git"] + list(a), cwd=ROOT, capture_output=True, text=True).stdout.strip()


def _gz(path, text):
    with open(path, "wb") as fh:
        with gzip.GzipFile(fileobj=fh, mode="wb", mtime=0, filename="") as g:        # reproducible bytes
            g.write(text.encode())


TILE_COLS = ["run_id", "tile_id", "partition_id", "mode", "M", "N", "K", "accepted_cycle", "load_start_cycle", "load_end_cycle", "first_inject_cycle", "last_inject_cycle",
             "compute_start_cycle", "compute_end_cycle", "drain_start_cycle", "drain_end_cycle", "writeback_end_cycle", "done_cycle", "completion_cycle",
             "valid_mac_operations", "stall_cycles", "wait_launch_cycles", "frozen_cycles", "drain_blocked_cycles", "loaded_a", "loaded_b", "a_block", "b_block", "shared"]


def write_config(cfg: str, results: list, versions: dict):
    """results/phase5_1/<cfg>/: run_metadata.json, events.jsonl.gz, tile_metrics.csv, cycle_counters.csv, summary.json, cycles/<run>.csv.gz"""
    d = os.path.join(OUT, cfg)
    os.makedirs(os.path.join(d, "cycles"), exist_ok=True)
    for f in os.listdir(os.path.join(d, "cycles")):
        os.remove(os.path.join(d, "cycles", f))
    ovl = CONFIGS[cfg]
    srcs = SRC[ovl] + COMMON + ["tb/mx/tb_mxs.sv", "tb/p51.py"]
    sha = {s: hashlib.sha256(open(os.path.join(ROOT, s), "rb").read()).hexdigest()[:16] for s in srcs}
    meta, ev, tiles_rows, counters, summ = [], io.StringIO(), [], [], {}
    for res in results:
        run, wl = res["run"], res["wl"]
        R, C, KMAX, F = run["R"], run["C"], run["KMAX"], run.get("F", 4)
        o = run.get("opts", {})
        modes = sorted({("FULL" if j["full"] else ("SPLIT shared weights" if j["shared"] else "SPLIT")) for j in wl["jobs"]})
        meta.append(dict(
            run_id=run["id"], group=run.get("group", ""), configuration=cfg, evidence="RTL_SIMULATED", passed=res["ok"],
            git_base_commit=_git("rev-parse", "HEAD"), source_sha256_16=sha,
            rtl_configuration=dict(module="mx_engine" if ovl == 0 else "mx_stream", R=R, C=C, KMAX=KMAX, W=48, S=24, PART=1, operand_contexts=(2 if ovl == 2 else 1),
                                   job_slots_per_partition=(1 if ovl == 0 else 2), accumulator_banks=1, drain_fifo_rows=F, converter_banks=1),
            matrix_dimensions=dict(rows=R, cols=C, tile_shapes=sorted({(j["m"], j["k"], j["n"]) for j in wl["jobs"]})[:12], distinct_shapes=len({(j["m"], j["k"], j["n"]) for j in wl["jobs"]})),
            operand_format="BF16", accumulator_format="fixed window W=48 S=24, one RNE rounding to binary32 per element (docs/42)",
            execution_modes=modes, tiles=len(wl["jobs"]), workload=run["workload"], workload_sha256=wl["sha256"], workload_macs=wl["macs"],
            operand_blocks=dict(A=wl["blocks_a"], B=wl["blocks_b"]), window_overflows_in_model=wl["overflow"],
            buffer_capacities=dict(operand_contexts_per_buffer=(2 if ovl == 2 else 1), a_rows=R, a_row_elements=KMAX, b_rows=KMAX, b_row_elements=C, result_fifo_rows=F,
                                   epilogue_register_rows=1),
            modeled_memory_bandwidth=dict(load_port="one slice per cycle (an A row of up to KMAX elements or a B row of C elements), single port shared by both partitions",
                                          arbitration={0: "round robin per slice", 1: "partition 0 first (as rtl/pe/pe_top.v)", 2: "round robin per tile"}[o.get("ldpol", 2)],
                                          slice_gap_cycles=o.get("ldgap", 0), a_slice_bytes=2 * KMAX, b_slice_bytes=2 * C,
                                          note="the operand source is ideal (always has the slice): ASSUMPTION; the port and its bandwidth are modelled"),
            backpressure=dict(sink_mode={0: "always ready", 1: f"random, ready with probability {o.get('sinkp', 12)}/16", 2: f"ready one cycle in {o.get('sinkn', 2)}"}[o.get("sinkmode", 0)],
                              injected_partition_stalls=bool(o.get("stall", 0)), reset_at_cycle=o.get("rst", 0) or None, tile_arrival_delay="see workload.arr"),
            random_seed=dict(workload=run["workload"].get("seed", 1), bench=run.get("seed", 1)), simulator=versions["simulator"],
            simulation_command=res["sim_cmd"], reproduce=res["cmd"],
            clock="cycle counts only; one cycle = one rising clock edge; no clock period is assumed anywhere", per_cycle_trace=bool(run.get("cyc")),
        ))
        for e in res["events"]:
            ev.write(json.dumps(dict(run_id=run["id"], cycle=int(e["cycle"]), event_type=e["event"], tile_id=int(e["tile"]), partition_id=int(e["part"]),
                                     execution_mode=e["mode"], buffer_id=e["buf"], resource_id=int(e["res"]), stall_reason=e["reason"], arg=int(e["arg"])), separators=(",", ":")) + "\n")
        for t in res["tiles"]:
            tiles_rows.append([run["id"]] + [t.get(c, "") for c in TILE_COLS[1:]])
        for k in sorted(res["cnt"]):
            counters.append([run["id"], k, res["cnt"][k]])
        summ[run["id"]] = res["summary"]
        if res["cyc"]:
            _gz(os.path.join(d, "cycles", run["id"] + ".csv.gz"), res["cyc"])
    json.dump(meta, open(os.path.join(d, "run_metadata.json"), "w"), indent=1)
    _gz(os.path.join(d, "events.jsonl.gz"), ev.getvalue())
    with open(os.path.join(d, "tile_metrics.csv"), "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n"); w.writerow(TILE_COLS); w.writerows(tiles_rows)
    with open(os.path.join(d, "cycle_counters.csv"), "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n"); w.writerow(["run_id", "counter", "value"]); w.writerows(counters)
    json.dump(summ, open(os.path.join(d, "summary.json"), "w"), indent=1)


def bench(filt=None, cfgs=None):
    cfgs = cfgs or ENABLED
    runs = [r for r in bench_suite() if not filt or filt in r["id"]]
    workdir = os.path.join(ROOT, "tb", "p51_work")
    os.makedirs(workdir, exist_ok=True)
    t0 = time.time()
    res, _ = execute(runs, cfgs=cfgs, workdir=workdir)
    bad = [r for r in res if not r["ok"] or not r["summary"].get("consistent")]
    print(f"{len(res)} runs in {time.time() - t0:.0f} s, {len(bad)} failing or inconsistent")
    if filt:
        print("(filtered run: results/phase5_1 not rewritten)")
        return 1 if bad else 0
    versions = tool_versions()
    for cfg in cfgs:
        write_config(cfg, [r for r in res if r["cfg"] == cfg], versions)
    man_path = os.path.join(OUT, "manifest.json")
    man = json.load(open(man_path)) if os.path.exists(man_path) else {}
    man.update(phase="5.1 streaming matrix engine", reference_baseline_commit="1ced7cf", tools=versions,
               harness="tb/p51.py (workloads, runner, raw data), tb/mx/tb_mxs.sv (bench, checkers, profiler), tb/p51_report.py (comparisons, plots, traces)",
               reproduce=dict(correctness="python3 tb/p51.py regress && python3 tb/p51.py mutants", benchmark="python3 tb/p51.py bench", report="python3 tb/p51_report.py",
                              waveform="python3 tb/p51.py wave <run_id> <configuration>  (VCD written under tb/p51_work/, not committed)"),
               runs=[dict(run_id=r["id"], group=r.get("group", ""), array=f"{r['R']}x{r['C']}", KMAX=r["KMAX"], per_cycle_trace=bool(r.get("cyc"))) for r in runs])
    man.setdefault("configurations", {})
    for cfg in cfgs:
        ok = [r for r in res if r["cfg"] == cfg]
        man["configurations"][cfg] = dict(overlap=CONFIGS[cfg], rtl=SRC[CONFIGS[cfg]][0], runs=len(ok), passed=sum(r["ok"] for r in ok),
                                          consistent=sum(bool(r["summary"].get("consistent")) for r in ok),
                                          files=["run_metadata.json", "events.jsonl.gz", "tile_metrics.csv", "cycle_counters.csv", "summary.json", "cycles/<run_id>.csv.gz"])
    json.dump(man, open(man_path, "w"), indent=1)
    return 1 if bad else 0


def wave(run_id, cfg):
    run = next(r for r in bench_suite() + regress_suite() if r["id"] == run_id)
    workdir = os.path.join(ROOT, "tb", "p51_work")
    os.makedirs(workdir, exist_ok=True)
    vcd = os.path.join(workdir, f"{run_id}.{cfg}.vcd")
    res = run_one(run, cfg, workdir, waves=vcd)
    print(("PASS" if res["ok"] else "FAIL"), vcd, f"{os.path.getsize(vcd) / 1e6:.1f} MB")
    return 0


ENABLED = ["baseline", "compute_drain_overlap", "full_streaming"]


def execute(runs, cfgs=CONFIGS, workdir=None, jobs=6, quiet=False):
    workdir = workdir or tempfile.mkdtemp(prefix="p51_")
    for key in sorted({(r["R"], r["C"], r["KMAX"], o, r.get("F", 4), tuple(sorted((r.get("feed") or {}).items())) if o else ()) for r in runs for o in (CONFIGS[c] for c in cfgs)}):
        build(*key[:5], feed=dict(key[5]))
    for r in runs:                                # the workload file is shared by the configurations: write it once
        vec = os.path.join(workdir, f"{r['id']}.vec")
        if not os.path.exists(vec + ".json"):
            json.dump(build_workload(r["workload"], r["R"], r["C"], r["KMAX"], vec), open(vec + ".json", "w"))
    out = []
    with ThreadPoolExecutor(jobs) as ex:
        futs = [(r, c, ex.submit(run_one, r, c, workdir)) for r in runs for c in cfgs]
        for r, c, f in futs:
            res = f.result()
            res["tiles"] = tile_metrics(res)
            res["summary"] = summarize(res, res["tiles"])
            out.append(res)
            if not quiet:
                s = res["summary"]
                print(f"{r['id']:28s} {c:22s} {'PASS' if res['ok'] else 'FAIL'}  cycles {s.get('elapsed_cycles', 0):7d}  util {s.get('matrix_utilization', 0):.3f}"
                      f"  consistent {s.get('consistent')}" + ("  " + "; ".join(res["errors"][:2]) if res["errors"] else ""), flush=True)
    return out, workdir


def _record(**kw):
    """results/phase5_1/rtl_tests.json: the correctness suite and the seeded bugs (tool version inside; not diffed by CI)."""
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "rtl_tests.json")
    cur = json.load(open(path)) if os.path.exists(path) else {}
    cur.update(tool=tool_versions()["simulator"], **kw)
    json.dump(cur, open(path, "w"), indent=1)


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__); return 2
    if a[0] == "bench":
        return bench(a[1] if len(a) > 1 else None)
    if a[0] == "wave":
        return wave(a[1], a[2])
    if a[0] == "regress":
        res, _ = execute(regress_suite(), cfgs=ENABLED)
        bad = [r for r in res if not r["ok"] or not r["summary"].get("consistent")]
        print(f"{len(res)} runs, {len(bad)} failing")
        _record(regress=dict(configurations=ENABLED, runs=len(res), failing=len(bad), rows_checked_twice="engine output and sink",
                             tests=[dict(test=r["run"]["id"], configuration=r["cfg"], array=f"{r['run']['R']}x{r['run']['C']}", options=r["run"]["opts"], tiles=r["cnt"].get("tiles"),
                                         cycles=r["cnt"].get("cycles"), resets=r["cnt"].get("resets"), result="PASS" if r["ok"] else "FAIL") for r in res]))
        return 1 if bad else 0
    if a[0] == "mutants":
        good, lines = mutants()
        _record(mutants=dict(all_as_expected=good, results=lines))
        return 0 if good else 1
    if a[0] == "smoke":
        res, _ = execute(regress_suite()[:3], cfgs=ENABLED)
        return 1 if any(not r["ok"] for r in res) else 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main())
