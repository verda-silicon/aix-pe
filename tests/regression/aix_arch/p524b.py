#!/usr/bin/env python3
"""Phase 5.2.4b harness: DMA refill of L0, operand residency and compiler-generated schedules (docs/55).

    python3 tb/p524b.py plan                the run matrix
    python3 tb/p524b.py schedules           the schedules of every planned run (transfers, slots, analytic bounds) -> results/phase5_2_4b/schedules.json
    python3 tb/p524b.py predict             cycle model on every planned run -> results/phase5_2_4b/predictions.json
                                            (committed BEFORE the RTL runs; `held_out` marks configurations of a kind the
                                            model was never compared with when it was written)
    python3 tb/p524b.py bench <stage>|all   RTL simulation of a stage -> results/phase5_2_4b/workloads/<stage>/<run>/<configuration>/
    python3 tb/p524b.py regress             DMA unit bench and small engine runs with DMA refill -> results/phase5_2_4b/rtl_tests.json
    python3 tb/p524b.py mutants             seeded bugs in rtl/l0/l0_dma.v and in schedules (overwrite protection)
    python3 tb/p524b.py earlier             phases 5.1 to 5.2.4a on the current sources -> earlier_phases.json
    python3 tb/p524b.py smoke               a few small runs, nothing written: the CI step

A run = (workload, L0 organisation, schedule policy and slots, DMA link rate and lanes, cold or warm start). The operand
blocks of a workload are all distinct (no pools) and together several times the L0 capacity: nothing is in L0 at a cold
start, and every block a tile reads was brought there by the DMA during the run. Results are written back into L0
(phase 5.2.4a). Evidence class of the bench output: RTL_SIMULATED.
"""
from __future__ import annotations

import csv, hashlib, io, json, math, os, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(__file__))
import p51, p521, p522, p523 as B3, p524a as B4  # noqa: E402
from model.aixv2 import p522_model as M, l0c, l0s  # noqa: E402

OUT = os.path.join(ROOT, "results", "phase5_2_4b")
WORK = os.path.join(ROOT, "tb", "p524b_work")
M2 = p522.M2
CLS2 = B3.CLS2 + ["WAIT_DMA"]
FEEDER = "B1_pf2_w2"
RATES = (32, 64, 128, 172, 192, 256)        # DMA link, bytes per cycle at the target (64 = the plan's baseline)
STAGES = {
    "rate": "DMA link rate, 32 to 256 bytes per cycle (target-equivalent), on the three operand-source scenarios: fresh operands, resident weights (or activations), producer - consumer chains; cold start, compiler schedule",
    "schedule": "Schedules: naive against compiler-generated against hand-written reference, and the number of L0 slots (prefetch depth)",
    "start": "Cold against warm start, and what the link may have ready",
    "lanes": "Physical write width of the DMA: one, two and four words per cycle at one link rate",
    "orgs": "The four L0 organisations of the review's decision 1 under DMA refill and result writeback together",
    "scale": "32x32 and the 64x64 target",
}
ORGS = dict(B4.ORGS)
for _o in (B3.org("b8x64_wf", 8, 2, TP=1),):
    pass
DEFORG = "b4x64"
SQUARE = ["b4x64", "b4x64_sp_wf", "b8x64", "b8x64_sp_wf"]      # single-port banks arbitrate writes first (phase 5.2.4a)


def workloads():
    T = p51.tiles
    mk = lambda R, C, **kw: dict(R=R, C=C, KMAX=128, opts={}, seed=1, **kw)
    both = lambda g: {"0": [dict(g)], "1": [dict(g)]}
    ch = lambda cnt, m, k, res: {"0": [dict(count=cnt, m=m, k=k, n=k, chain=1, res=res)]}
    W = {
        "fresh": mk(16, 16, spec=T(48, 16, 32, 16, seed=51), why="FULL 16 x 32 x 16, every tile with a new A and a new B block", scenario="fresh operands"),
        "resident": mk(16, 16, spec=T(64, 16, 32, 16, res="weight", seed=52), why="FULL 16 x 32 x 16, one weight block for all tiles, a new activation block per tile (the primary case)", scenario="resident weights"),
        "actstat": mk(16, 16, spec=T(48, 16, 32, 16, res="act", seed=53), why="FULL 16 x 32 x 16, one activation block for all tiles, a new weight block per tile", scenario="resident activations"),
        "weights4": mk(16, 16, spec=dict(seed=54, segs=[dict(full=1, parts={"0": [dict(count=12, m=16, k=32, n=16, res="weight") for _ in range(4)]})]),
                       why="FULL: four weight blocks in turn, twelve tiles with new activations on each", scenario="resident weights"),
        "split_fresh": mk(16, 16, spec=dict(seed=55, segs=[dict(full=0, parts=both(dict(count=32, m=8, k=32, n=16)))]), why="SPLIT 8 x 32 x 16, independent weights, every tile with new operands", scenario="fresh operands"),
        "split_resident": mk(16, 16, spec=dict(seed=56, segs=[dict(full=0, parts=both(dict(count=40, m=8, k=32, n=16, res="weight")))]), why="SPLIT, a resident weight block per partition, new activations per tile",
                             scenario="resident weights"),
        "chain_res": mk(16, 16, spec=dict(seed=57, segs=[dict(full=1, parts=ch(24, 16, 16, "weight"))]), why="FULL 16 x 16 x 16 chain on one resident weight block: after the start nothing comes from the DMA", scenario="chain"),
        "chain_fresh": mk(16, 16, spec=dict(seed=58, segs=[dict(full=1, parts=ch(24, 16, 16, "fresh"))]), why="FULL 16 x 16 x 16 chain with a new weight block per tile from the DMA", scenario="chain"),
        "s32_fresh": mk(32, 32, spec=T(20, 32, 64, 32, seed=61), why="32x32: FULL 32 x 64 x 32, fresh", scenario="fresh operands"),
        "s32_resident": mk(32, 32, spec=T(40, 32, 64, 32, res="weight", seed=62), why="32x32: FULL 32 x 64 x 32, resident weights", scenario="resident weights"),
        "t64_fresh": mk(64, 64, spec=T(24, 64, 128, 64, seed=71), why="64x64 target: FULL 64 x 128 x 64, fresh", scenario="fresh operands"),
        "t64_resident": mk(64, 64, spec=T(44, 64, 128, 64, res="weight", seed=72), why="64x64 target: FULL 64 x 128 x 64, resident weights", scenario="resident weights"),
        "t64_split_fresh": mk(64, 64, spec=dict(seed=73, segs=[dict(full=0, parts=both(dict(count=16, m=32, k=128, n=64)))]), why="64x64 target: SPLIT 32 x 128 x 64, independent weights, fresh", scenario="fresh operands"),
        "t64_split_resident": mk(64, 64, spec=dict(seed=74, segs=[dict(full=0, parts=both(dict(count=40, m=32, k=128, n=64, res="weight")))]), why="64x64 target: SPLIT, resident weights per partition", scenario="resident weights"),
        "t64_chain_res": mk(64, 64, spec=dict(seed=75, segs=[dict(full=1, parts=ch(8, 64, 64, "weight"))]), why="64x64 target: FULL 64 x 64 x 64 chain on a resident weight block", scenario="chain"),
    }
    return W


PRIMARY = ["resident", "fresh", "split_resident", "split_fresh"]
# schedule policies: name -> (slots as a multiple of one round's operand blocks or an absolute number, release, order)
POLICIES = {
    "naive": dict(tiles=1, release="last", order="ab", what="one round's operands in L0 at a time; a slot is kept until its block's last use; A before B"),
    "compiler": dict(tiles=2, release="early", order="ab", what="double buffering (slots for two rounds), a slot is released when its block is in an operand context"),
}


def sch(policy="compiler", slots=None, order=None, release=None):
    """schedule options: a named policy, optionally with another number of slots, order or release rule (a hand-written reference)"""
    return dict(policy=policy, slots=slots, order=order, release=release)


def sname(s):
    return s["policy"] + (f"_s{s['slots']}" if s["slots"] else "") + (f"_{s['order']}" if s["order"] else "") + (f"_{s['release']}" if s["release"] else "")


def plan():
    P, seen = [], set()

    def add(stage, wl, rate=64, org=DEFORG, s=None, lanes=None, warm=False, cap=None, held=False):
        s = s or sch()
        key = (wl, org, sname(s), rate, lanes, warm, cap)
        if key not in seen:
            seen.add(key); P.append(dict(stage=stage, workload=wl, org=org, sched=s, rate=rate, lanes=lanes, warm=warm, cap=cap, cfg=M2, held=held))

    S16 = ["resident", "fresh", "actstat", "split_resident", "split_fresh", "chain_res", "chain_fresh", "weights4"]
    for wl in S16:
        for r in RATES:
            add("rate", wl, r)
    for wl in ("resident", "fresh", "split_fresh", "split_resident", "weights4"):
        for r in (64, 172, 256):
            add("schedule", wl, r, s=sch("naive"))
            add("schedule", wl, r, s=sch("compiler"))
            for ns in (3, 4, 6, 8):
                if ns >= (4 if wl.startswith("split") else 2):
                    add("schedule", wl, r, s=sch("compiler", slots=ns))
            add("schedule", wl, r, s=sch("compiler", order="ba"))
            add("schedule", wl, r, s=sch("compiler", release="last"))
    for wl in ("resident", "fresh", "split_fresh"):
        for r in (64, 172):
            add("start", wl, r, warm=True)
            add("start", wl, r, cap=1024)
            add("start", wl, r, warm=True, cap=1024, held=True)
    for wl in ("resident", "fresh", "split_fresh"):
        for r, L in ((128, (1, 2, 4)), (256, (1, 2, 4)), (64, (1, 2))):
            for ln in L:
                add("lanes", wl, r, lanes=ln)
    for wl in ("resident", "fresh", "split_fresh"):                           # headroom: lanes wider than the link rate, and a link that may have more ready (added after the first RTL runs, predictions first)
        for r in (64, 172):
            add("lanes", wl, r, lanes=4, cap=1024)
            add("lanes", wl, r, lanes=4)
        add("lanes", wl, 172, lanes=3, cap=1024)
    for wl in ("resident", "fresh", "split_fresh", "split_resident", "chain_fresh"):
        for o in SQUARE:
            for r in (64, 172, 256):
                add("orgs", wl, r, org=o, held=(o == "b8x64_sp_wf" and wl in ("split_fresh", "chain_fresh")))
    for wl in ("s32_fresh", "s32_resident"):
        for r in (64, 172):
            add("scale", wl, r, held=True)
    for wl in ("t64_fresh", "t64_resident", "t64_split_fresh", "t64_split_resident", "t64_chain_res"):
        for r in (64, 128, 172, 256):
            add("scale", wl, r, held=True)
        add("scale", wl, 172, org="b8x64_sp_wf", held=True)
        add("scale", wl, 64, s=sch("naive"), held=True)
        if wl != "t64_chain_res":                                             # headroom at the target (added after the first RTL runs, predictions first)
            add("scale", wl, 172, lanes=4, cap=4096)
            add("scale", wl, 64, lanes=2, cap=4096)
            add("scale", wl, 192, lanes=4, cap=4096)
    return P


def run_id(e):
    return (f"{e['workload']}__{e['org']}__{sname(e['sched'])}__d{e['rate']}" + (f"l{e['lanes']}" if e["lanes"] else "") + ("_warm" if e["warm"] else "") + (f"_cap{e['cap']}" if e["cap"] else ""))


def dma_of(e, l0, R, nwl):
    """link rate (1/1000 byte per cycle at this array's scale), lanes, and what the link may have ready"""
    sc = 64 // R
    rate = e["rate"] / sc
    lanes = e["lanes"] or max(1, min(nwl, math.ceil(rate / l0["WB"])))
    cap = (e["cap"] // sc) if e["cap"] else lanes * l0["WB"]
    return dict(mb=int(round(1000 * rate)), lanes=lanes, cap=cap, WB=l0["WB"], rate=rate)


def slots_of(e, jobs):
    s = e["sched"]
    pol = POLICIES[s["policy"]]
    return s["slots"] or pol["tiles"] * l0s.needs_per_tile(jobs), s["release"] or pol["release"], s["order"] or pol["order"]


def prepare(e, W=None, files=True, work=None):
    W = W or workloads()
    w = W[e["workload"]]
    R, C, KMAX = w["R"], w["C"], w["KMAX"]
    feed, fo = p522.feed_of(FEEDER, C, KMAX)
    rid = e.get("id") or run_id(e)
    opts = dict(w["opts"]); opts.update(fo); opts["prof"] = 5
    run = p51._run(rid, R, C, KMAX, w["spec"], opts=opts, seed=w["seed"], cyc=True)
    chain = "chain" in e["workload"]
    wo = B4.wb(fmt="bf16" if chain else "f32")
    run.update(feed=dict(feed), stage=e["stage"], workload_id=e["workload"], cand=FEEDER, feeder="B1", org=e["org"], layout="slots", wb=wo, writer=None, held=e["held"], why=w["why"], xo={},
               exp=e["stage"], role="primary" if e["workload"] in PRIMARY else "supporting", entry={k: v for k, v in e.items() if not k.startswith("_")})
    o = e.get("orgdef") or ORGS[e["org"]]
    l0 = B3.l0_of(o, R, C) if not e.get("l0cap") else l0c.l0_config(NB=o["NB"], WB=4 * C * o["wb8"] // 8, capacity=e["l0cap"], RLAT=o["RLAT"], TP=o["TP"], MAP=o["MAP"], ARB=o["ARB"], ACC=o["ACC"],
                                                                   FIXED=o["FIXED"], RB=o["RB"])
    l0["_bus"] = 2 * feed.get("BW", max(KMAX, C))
    arr, fd = dict(R=R, C=C, KMAX=KMAX), dict(BW=feed.get("BW", max(KMAX, C)), PF=feed.get("PF", 1), BWR=feed.get("BWR", 1), NP=feed.get("NP", 1))
    work = work or WORK
    vec = os.path.join(work, f"{rid}.vec")
    if files:
        os.makedirs(work, exist_ok=True)
        if not os.path.exists(vec + ".json"):
            json.dump(p51.build_workload(w["spec"], R, C, KMAX, vec), open(vec + ".json", "w"))
        jobs = json.load(open(vec + ".json"))["jobs"]
    else:
        jobs = M.jobs_of(w["spec"])
    ct = l0c.contract(l0, arr, fd, write=dict(clients=["result writeback", "DMA refill", "background writer"], WARB=0, WFIX=0, format=wo["fmt"], group=None))
    ns, rel, order = slots_of(e, jobs)
    pl = l0s.plan(jobs, ct, C, ns, release=rel, order=order, warm=e["warm"], fmt=wo["fmt"], explicit=e.get("explicit"))
    assert pl["stats"]["fits"], (rid, "slots and result regions do not fit the L0")
    assert not pl["sched"]["violations"], (rid, pl["sched"]["violations"][:2])
    nwl = l0c.write_lanes(l0, C)
    dm = dma_of(e, l0, R, nwl)
    run["feed"].update(L0NB=l0["NB"], L0WB=l0["WB"], L0DEPTH=l0["DEPTH"], L0RLAT=l0["RLAT"], L0TP=l0["TP"], L0MAP=l0["MAP"], L0RB=l0["RB"], L0ARB=l0["ARB"], L0ACC=l0["ACC"], L0FIX=l0["FIXED"], WBK=1, DMA=1)
    run["opts"].update(resglg=pl["resmap"]["glg"], resg0=pl["resmap"]["g0"], resbf=int(wo["fmt"] == "bf16"), dmamb=dm["mb"], dmalanes=dm["lanes"], dmacap=dm["cap"], maxcyc=600000)
    if e.get("stall"):
        run["opts"]["stall"] = e["stall"]
    kn = sorted({(j["k"], j["n"]) for j in jobs})
    tm = max(k + n - 1 for k, n in kn)
    run.update(l0=l0, contract=ct, lay=pl["lay"], sched=pl["sched"], wopts={}, results=pl["results"], resmap=pl["resmap"], jobs=jobs, nwl=nwl, plan=pl, dma=dm, estimate=l0c.estimate(pl["sched"], ct),
               bound=l0s.bound(pl, jobs, dm["rate"], tm), slots=ns, release=rel, order=order)
    if files:
        blocks = B3.blocks_of(vec)
        sp, ip, rp, dp = (os.path.join(work, rid + x) for x in (".sched", ".l0img", ".resmap", ".dma"))
        l0c.write_files(pl["sched"], l0s.start_image(pl, blocks), sp, ip, l0["WB"])
        l0c.write_resmap(pl["resmap"], rp)
        l0s.write_dma(pl, blocks, dp)
        run["opts"].update(sched=sp, l0img=ip, resmap=rp, dmafile=dp)
    return run


def model_run(run, cfg=M2):
    feed = {k: v for k, v in run["feed"].items() if k in ("NP", "BW", "PF", "BWR", "TOPO", "DENSE")}
    o = {k: v for k, v in run["opts"].items() if k in ("ldgap", "ldpol", "ldord", "ldskip")}
    l0 = run["l0"]
    wbk = dict(F=run.get("F", 4), NWL=run["nwl"], WARB=0, WFIX=0, rows={t: d["banks"] for t, d in run["resmap"]["tiles"].items()})
    return M.simulate(run["jobs"], run["R"], run["C"], KMAX=run["KMAX"], nc=2, feed=feed, opts=o, l0=dict(l0, NL=l0c.lanes(l0, l0["_bus"])), sched=run["sched"]["beats"], writer=dict(WB=l0["WB"]), wback=wbk,
                      dma=dict(run["dma"], ops=run["plan"]["ops"]))


# ---------------------------------------------------------------- schedules and predictions

def schedules():
    """the schedule of every planned run, without the word lists: transfers, slots, analytic bounds"""
    W = workloads()
    out = {}
    for e in plan():
        run = prepare(e, W, files=False)
        pl = run["plan"]
        out[run["id"]] = dict(workload=e["workload"], policy=e["sched"], slots=run["slots"], release=run["release"], order=run["order"], stats=pl["stats"], bound=run["bound"],
                              link=dict(bytes_per_cycle=run["dma"]["rate"], lanes=run["dma"]["lanes"], ready_bytes=run["dma"]["cap"]),
                              transfers=[dict(id=o["id"], operand=o["kind"], block=o["blk"], slot=o["slot"], words=o["words"], after_tile=o["pre"], first_reader=o["tile"], initial=o["init"]) for o in pl["ops"]])
    os.makedirs(OUT, exist_ok=True)
    json.dump(dict(what="the schedules the planned runs execute (model/aixv2/l0s.py plan): slots, release rule, transfers in order with the tile whose acceptance frees their slot, and the analytic link bound", evidence="ANALYTICAL",
                   policies=POLICIES, runs=out), open(os.path.join(OUT, "schedules.json"), "w"), indent=1, sort_keys=True)
    print(f"{len(out)} schedules -> results/phase5_2_4b/schedules.json")
    return 0


def pred_of(run, r, e):
    c = r["counters"]
    return dict(run_id=run["id"], stage=e["stage"], configuration=e["cfg"], held_out=e["held"], cycles=r["cycles"], compute_starts=[t["compute_start_cycle"] for t in r["tiles"]],
                completions=[t["completion_cycle"] for t in r["tiles"]], dma_done_cycles=c["dma_done"], dma_words=c["dma_words"], dma_lane_wait_cycles=c["dma_lane_wait"], dma_link_limited_cycles=c["dma_link_limited"],
                dma_no_region_cycles=c["dma_no_region"], wait_dma_cycles=[c["act"][p][M.A_DMA] for p in (0, 1)], l0_bank_reads=c["l0_bank_reads"], l0_bank_writes=c["l0_bank_writes"],
                l0_bank_conflict_cycles=c["l0_bank_conflicts"], wbk_words=c["wbk_words"], wbk_lane_wait_cycles=c["wbk_lane_wait"], fifo_full_cycles=c["fifo_full"],
                analytic_interval=run["bound"]["interval"])


def predict(stage=None):
    W = workloads()
    P = [e for e in plan() if not stage or e["stage"] == stage]
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "predictions.json")
    cur = json.load(open(path)) if os.path.exists(path) else dict(runs={})
    t0 = time.time()

    def one(e):
        run = prepare(e, W, files=False)
        return pred_of(run, model_run(run, e["cfg"]), e)

    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(one, P))
    for r in res:
        cur["runs"][f"{r['run_id']}/{r['configuration']}"] = r
    cur.update(what="predictions of the phase-5.2.4b RTL runs (python3 tb/p524b.py predict), committed before the RTL simulation of the stages",
               evidence="CYCLE_SIMULATED (model/aixv2/p522_model.py simulate with the DMA client, the link rate limiter, residency and the schedule's preconditions); analytic_interval is the link bound of the schedule (ANALYTICAL)",
               held_out="runs marked held_out use a kind of configuration the model had not been compared with in RTL when it was written: every 32x32 and 64x64 run, a warm start combined with a large link buffer, and "
                        "SPLIT with fresh operands or a chain with fresh weights on 8 x 64 single-port banks",
               development="while the model was written it was compared with RTL on the 8x8 regression and on 16x16 runs of this plan on 4 x 64 1R1W and 4 x 64 single-port: the rate and lanes stages of resident, fresh and split_fresh, "
                           "chain_res, chain_fresh, actstat, weights4 with the naive schedule, the start stage, split_resident; those are not held out",
               added="27 runs were added after the first 268 had been simulated, to measure how much physical write width and link buffer a link rate needs to be delivered: 15 in the lanes stage and 12 in the scale stage. "
                     "Their predictions were committed before they were simulated; none is held out",
               revised="the scale-stage workloads were lengthened after a first pass: four of them moved less than twice the L0 capacity through the DMA (the harness's own check). The first-pass predictions (in the git history) "
                       "all equalled the RTL. The predictions of the lengthened workloads were committed before those were simulated; the model was not changed in between",
               model_sha256_16=hashlib.sha256(open(os.path.join(ROOT, "model/aixv2/p522_model.py"), "rb").read()).hexdigest()[:16])
    json.dump(cur, open(path, "w"), indent=1, sort_keys=True)
    print(f"{len(res)} predictions in {time.time() - t0:.0f} s -> {os.path.relpath(path, ROOT)}")
    return 0


# ---------------------------------------------------------------- RTL runs

def phases(tiles, parts, cycles, R, C, skip=3):
    """startup (to the first compute start), steady state (per partition from its tile `skip` to its last tile) and final drain (after the last compute start)"""
    cs = {p: [(t["compute_start_cycle"], t["M"] * t["K"] * t["N"]) for t in tiles if t["partition_id"] == p and t.get("compute_start_cycle") not in (None, "")] for p in parts}
    first = min(v[0][0] for v in cs.values() if v)
    last = max(v[-1][0] for v in cs.values() if v)
    iv, macs, span = [], 0, 0
    for p in parts:
        v = cs[p][skip:]
        if len(v) > 1:
            iv.append((v[-1][0] - v[0][0]) / (len(v) - 1)); macs += sum(m for _, m in v[:-1]); span = max(span, v[-1][0] - v[0][0])
    return dict(startup_cycles=first, final_drain_cycles=cycles - last, steady_interval=(sum(iv) / len(iv)) if iv else None, steady_span_cycles=span, steady_tiles_skipped_per_partition=skip,
                steady_matrix_utilization=(macs / (R * C * span)) if span else None)


def extend(res, work=None):
    work = work or WORK
    B4.extend(res, work)
    s, cnt, run = res["summary"], res["cnt"], res["run"]
    s["stall_5_2_4"] = {str(p): {c: cnt.get(f"cls2_p{p}_{c}", 0) for c in CLS2} for p in (0, 1)}
    chk = s["consistency"]
    chk["cls2_sum_to_cycles"] = all(sum(s["stall_5_2_4"][str(p)].values()) == cnt["sim_cycles"] for p in (0, 1))
    chk.pop("bank_writes", None)
    pfx = os.path.join(work, f"{run['id']}.{res['cfg']}")
    res["dtx_text"] = open(pfx + ".dtx").read()
    dtx = list(csv.DictReader(io.StringIO(res["dtx_text"])))
    txn = list(csv.DictReader(io.StringIO(res["txn_text"])))
    l0, dm, pl, cyc = run["l0"], run["dma"], run["plan"], s["elapsed_cycles"]
    WB, nb = l0["WB"], l0["NB"]
    ops = [o for o in pl["ops"] if not o["init"]]
    tiles = res["tiles"]
    acc = {int(t["tile_id"]): int(t["accepted_cycle"]) for t in tiles}
    done = {(d["operand"], int(d["block_id"])): int(d["done_cycle"]) for d in dtx}
    first_rd, loads = {}, {"A": 0, "B": 0}
    for t in txn:
        k = (t["operand"], int(t["block_id"]), int(t["tile_id"]))
        if k not in first_rd:
            first_rd[k] = int(t["descriptor_cycle"]); loads[t["operand"]] += 1
    lead = [c - done[(k[0], k[1])] for k, c in first_rd.items() if (k[0], k[1]) in done]
    # blocks resident ahead of the tile that starts to load: transfers already done whose first reader is a later tile
    tstart = {}
    for (kd, blk, tile), c in first_rd.items():
        tstart[tile] = min(tstart.get(tile, 1 << 60), c)
    dn = sorted((int(d["done_cycle"]), next(o["tile"] for o in ops if o["id"] == int(d["id"]))) for d in dtx)
    ahead = [sum(1 for dc, ft in dn if dc <= c and ft > tile) for tile, c in sorted(tstart.items())]
    parts = sorted({int(t["partition_id"]) for t in tiles})
    ph = phases([dict(t, compute_start_cycle=int(t["compute_start_cycle"]), M=int(t["M"]), K=int(t["K"]), N=int(t["N"]), partition_id=int(t["partition_id"])) for t in tiles], parts, cyc, run["R"], run["C"])
    uses = 2 * len(tiles) - sum(1 for j in run["jobs"] if j.get("src") is not None)
    s["dma"] = dict(link_bytes_per_cycle=dm["rate"], lanes=dm["lanes"], physical_write_bytes_per_cycle_max=dm["lanes"] * WB, link_ready_bytes=dm["cap"], transfers=cnt["dma_transfers"], scheduled_transfers=cnt["dma_scheduled_transfers"],
                    initial_transfers=pl["stats"]["initial_transfers"], initial_resident_bytes=cnt["dma_initial_resident_bytes"], words=cnt["dma_words"], physical_bytes=cnt["dma_physical_bytes"],
                    payload_bytes=cnt["dma_payload_bytes"], bytes_per_cycle=cnt["dma_physical_bytes"] / cyc, share_of_link=cnt["dma_physical_bytes"] / cyc / dm["rate"], lane_wait_cycles=cnt["dma_lane_wait_cycles"],
                    link_limited_cycles=cnt["dma_link_limited_cycles"], no_region_cycles=cnt["dma_no_region_cycles"], busy_cycles=cnt["dma_busy_cycles"], wait_dma_cycles=[cnt["wait_dma_cycles_p0"], cnt["wait_dma_cycles_p1"]],
                    resident_bytes_mean=cnt["resident_bytes_sum"] / cnt["sim_cycles"], resident_bytes_max=cnt["resident_bytes_max"], operand_bytes_capacity=pl["stats"]["operand_bytes_allocated"],
                    transfer_cycles=p51._stats([int(d["done_cycle"]) - int(d["first_word_cycle"]) + 1 for d in dtx]), region_wait_cycles=p51._stats([max(0, int(d["eligible_cycle"])) for d in dtx][:0] or [0]),
                    cycles_in_l0_before_first_read=p51._stats(lead), blocks_resident_ahead_at_load_start=p51._stats(ahead), times_l0_capacity=pl["stats"]["times_l0_capacity"])
    s["residency"] = dict(operand_uses=uses, l0_loads=loads, l0_load_count=sum(loads.values()), context_reuses=uses - sum(loads.values()), reloads=pl["stats"]["reloads"], scheduled_l0_loads=pl["stats"]["l0_loads"],
                          scheduled_context_reuses=pl["stats"]["context_reuses"], operand_bytes_read_from_l0=sum(int(t["payload_bytes"]) for t in txn), slots=run["slots"], slot_bytes=pl["stats"]["slot_bytes"])
    s["phases"] = ph
    s["schedule"] = dict(policy=run["entry"]["sched"], slots=run["slots"], release=run["release"], order=run["order"], warm=run["entry"]["warm"], analytic=run["bound"])
    tr = s["traffic"]
    c = dict(client="DMA refill", direction="write", bank_words=cnt["dma_words"], physical_bytes=cnt["dma_physical_bytes"], payload_bytes=cnt["dma_payload_bytes"])
    c.update(bank_words_per_cycle=c["bank_words"] / cyc, physical_bytes_per_cycle=c["physical_bytes"] / cyc, payload_bytes_per_cycle=c["payload_bytes"] / cyc, fill=(c["payload_bytes"] / c["physical_bytes"]) if c["physical_bytes"] else None)
    tr["clients"].append(c)
    tot = sum(x["physical_bytes"] for x in tr["clients"])
    wrc = min(nb, run["nwl"] + dm["lanes"]) * WB / l0["ACC"]
    tr.update(total_physical_bytes_per_cycle=tot / cyc, total_payload_bytes_per_cycle=sum(x["payload_bytes"] for x in tr["clients"]) / cyc, write_capacity_bytes_per_cycle=wrc,
              write_utilization=sum(x["physical_bytes"] for x in tr["clients"][1:]) / cyc / wrc, port_time_utilization=(tot / cyc / tr["read_capacity_bytes_per_cycle"]) if not l0["TP"] else None)
    wr = [cnt[f"l0_bank{b}_writes"] for b in range(nb)]
    chk["bank_writes"] = sum(wr) == cnt["wbk_words"] + cnt["dma_words"]
    chk["dma_words"] = cnt["dma_words"] == sum(o["words"] for o in ops) == sum(int(d["words"]) for d in dtx) == cnt["dma_words_taken"]
    chk["dma_transfers"] = cnt["dma_transfers"] == len(ops) == len(dtx)
    chk["dma_order"] = [int(d["id"]) for d in dtx] == [o["id"] for o in ops]
    chk["overwrite_only_after_release"] = all(int(d["after_tile"]) < 0 or int(d["descriptor_cycle"]) > acc[int(d["after_tile"])] for d in dtx)
    chk["read_only_after_transfer"] = all(v >= 1 for v in lead)
    chained = {j["a"] for j in run["jobs"] if j.get("src") is not None}
    chk["l0_loads_as_scheduled"] = sum(1 for k in first_rd if not (k[0] == "A" and k[1] in chained)) <= pl["stats"]["l0_loads"]
    chk["capacity_exceeded_several_times"] = pl["stats"]["times_l0_capacity"] >= 2 or "chain" in run["workload_id"] or run["R"] == 8
    s["consistent"] = all(chk.values())
    return res


_B4_CONFIG_OF = B4.config_of


def config_of(res, versions):
    run = res["run"]
    c = _B4_CONFIG_OF(res, versions)
    c.update(reproduce=f"python3 tb/p524b.py bench {run['stage']}")
    for f in ("tb/p524b.py", "model/aixv2/l0s.py"):
        c["source_sha256_16"][f] = hashlib.sha256(open(os.path.join(ROOT, f), "rb").read()).hexdigest()[:16]
    pl = run["plan"]
    c["operand_source"] = "DMA refill of L0 (rtl/l0/l0_dma.v) executing the scheduler's transfer list; the feeder reads L0 through the operand-load schedule"
    c["dma"] = dict(link_bytes_per_cycle=run["dma"]["rate"], link_bytes_per_cycle_target_equivalent=run["entry"]["rate"], lanes=run["dma"]["lanes"], link_ready_bytes=run["dma"]["cap"],
                    write_clients_in_priority_order=["result writeback", "DMA refill", "background writer (idle)"], start="warm (the slots are full at cycle 0)" if run["entry"]["warm"] else "cold (L0 holds no operand)")
    c["schedule"] = dict(policy=run["entry"]["sched"], policy_description=POLICIES[run["entry"]["sched"]["policy"]]["what"], slots=run["slots"], release=run["release"], order=run["order"], stats=pl["stats"], analytic_bound=run["bound"])
    c["scenario"] = workloads()[run["workload_id"]]["scenario"] if run["workload_id"] in workloads() else "regression"
    c["memory_contract"] = None
    c["files"] = c["files"] + ["dma_transactions.csv.gz (one record per DMA transfer)", "dma_schedule.txt.gz (the transfer list the bench executed, without the data words)"]
    return c


def run_dir(run, cfg):
    return os.path.join(OUT, "workloads", run["stage"], run["id"], cfg)


def write_run(res, versions):
    run, cfg = res["run"], res["cfg"]
    d = run_dir(run, cfg)
    B4.OUT, keep = OUT, B4.OUT
    try:
        saved = B4.config_of
        B4.config_of = config_of
        B4.write_run(res, versions)
        B4.config_of = saved
    finally:
        B4.OUT = keep
    p51._gz(os.path.join(d, "dma_transactions.csv.gz"), res["dtx_text"])
    p51._gz(os.path.join(d, "dma_schedule.txt.gz"), "".join(l for l in open(run["opts"]["dmafile"]) if l.startswith("O")))
    s, cnt = res["summary"], res["cnt"]
    with open(os.path.join(d, "stall_breakdown.csv"), "a", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        sc = cnt["sim_cycles"]
        for p in (0, 1):
            w.writerow(["primary_5_2_4b", p, "WAIT_DMA", cnt[f"cls2_p{p}_WAIT_DMA"], round(cnt[f"cls2_p{p}_WAIT_DMA"] / sc, 6)])
        for k in ("dma_lane_wait_cycles", "dma_link_limited_cycles", "dma_no_region_cycles", "dma_busy_cycles"):
            w.writerow(["dma", "", k, cnt[k], round(cnt[k] / sc, 6)])
    return d


def execute(entries, quiet=False, jobs=6, work=None):
    work = work or WORK
    os.makedirs(work, exist_ok=True)
    W = workloads()
    out = []
    runs = [e["_run"] if "_run" in e else prepare(e, W, work=work) for e in entries]
    res, _ = p51.execute(runs, cfgs=[M2], workdir=work, quiet=True, jobs=jobs)
    for r in res:
        if os.path.exists(os.path.join(work, f"{r['run']['id']}.{M2}.dtx")) and r["cnt"].get("cycles"):
            extend(r, work)
        else:
            r["summary"]["consistent"] = False
        if not quiet:
            s = r["summary"]
            print(f"{r['run']['id']:52s} {'PASS' if r['ok'] else 'FAIL'}  cycles {s.get('elapsed_cycles', 0):6d}  util {s.get('matrix_utilization', 0):.3f}  consistent {s.get('consistent')}"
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
                       list=[dict(run_id=r["run"]["id"], workload=r["run"]["workload_id"], organisation=r["run"]["org"], entry=r["run"]["entry"], configuration=r["cfg"], held_out=r["run"]["held"], passed=r["ok"],
                                  cycles=r["summary"].get("elapsed_cycles")) for r in res]),
                  open(os.path.join(OUT, "stages", st + ".json"), "w"), indent=1)
        print(f"stage {st}: {len(res)} runs in {time.time() - t0:.0f} s, {len(bad)} failing or inconsistent")
        rc |= bool(bad)
    return rc


# ---------------------------------------------------------------- correctness

DMARTL = ["rtl/l0/l0_bank.v", "rtl/l0/l0_banked.v", "rtl/l0/l0_warb.v", "rtl/l0/l0_dma.v"]
UNIT_DMA = [dict(), dict(TP=0, ARB=1), dict(TP=0, ARB=2, RLAT=2), dict(NB=8, WB=4, NWL=4, WARB=2), dict(NB=8, WB=8, GLG=2, G0=0, TP=0), dict(NWL=1), dict(NWL=2, WARB=1, ACC=2),
            dict(NB=8, WB=8, GLG=1, G0=6, NWL=4, WARB=2, DEPTH=16384), dict(NB=2, WB=16, NWL=2, TP=0, ARB=1, DEPTH=16384)]
DMA_ARGS = [dict(seed=1), dict(seed=2, src=16, gap=0, wrp=0), dict(seed=3, wrp=14, rdp=14, src=6), dict(seed=4, src=3, gap=9), dict(seed=5, wrp=10, src=16)]


def reg_entries():
    """8x8 engine runs with DMA refill and result writeback: (workload, L0 kind, schedule, link)"""
    T = p51.tiles
    rnd = lambda full, **kw: dict(dict(count=12, m=[1, 8 if full else 4], k=[1, 16], n=[1, 8], res="fresh"), **kw)
    both = lambda g: {"0": [dict(g)], "1": [dict(g)]}
    WL = {"fresh": T(14, 8, 16, 8, seed=8), "weight": T(16, 8, 14, 8, res="weight", seed=5), "act": T(14, 8, 12, 8, res="act", seed=6), "n5": T(12, 8, 13, 5, seed=9),
          "split": dict(seed=3, segs=[dict(full=0, parts=both(dict(count=10, m=4, k=16, n=8)))]), "split_weight": dict(seed=4, segs=[dict(full=0, parts=both(dict(count=10, m=4, k=15, n=8, res="weight")))]),
          "irregular": dict(seed=3, kind="wide", segs=[dict(full=1, parts={"0": [rnd(1)]})]), "special": dict(seed=4, kind="special", segs=[dict(full=1, parts={"0": [rnd(1)]})]),
          "chain": dict(seed=11, segs=[dict(full=1, parts={"0": [dict(count=10, m=8, k=8, n=8, chain=1, res="weight")]})]),
          "chain_fresh": dict(seed=12, kind="special", segs=[dict(full=1, parts={"0": [dict(count=10, m=8, k=8, n=8, chain=1)]})])}
    o = lambda nb, w8, **kw: B3.org("x", nb, w8, **kw)
    KINDS = {  # name -> (organisation, schedule, rate (target-equivalent B/cycle), lanes, warm, extra)
        "b4x8_d64": (o(4, 2), sch(), 64, None, False, {}), "b4x8_d256": (o(4, 2), sch(), 256, None, False, {}), "b4x8_naive_d172": (o(4, 2), sch("naive"), 172, None, False, {}),
        "b4x8_sp_wf_d128_warm": (o(4, 2, TP=0, ARB=1), sch(), 128, None, True, {}), "b8x8_sp_d256l2": (o(8, 2, TP=0), sch(), 256, 2, False, {}), "b4x8_s6_ba_d192": (o(4, 2), sch("compiler", slots=6, order="ba"), 192, None, False, {}),
        "b4x8_r2_d32": (o(4, 2, RLAT=2), sch("compiler", release="last"), 32, None, False, {}), "b2x16_sp_alt_d256": (o(2, 4, TP=0, ARB=2), sch(), 256, None, True, {}),
        "b4x8_stall_d128": (o(4, 2), sch(), 128, None, False, dict(stall=1)), "b8x4_acc2_d256l4": (o(8, 1, ACC=2), sch(), 256, 4, False, {}),
    }
    E = []
    for kn, (od, s, rate, lanes, warm, ex) in KINDS.items():
        for wn in WL:
            ss = s
            if wn.startswith("split") and (s["slots"] or 0) and s["slots"] < 4:
                continue
            E.append(dict(dict(stage="regress", workload=wn, org=kn, orgdef=od, sched=ss, rate=rate, lanes=lanes, warm=warm, cap=None, cfg=M2, held=False, l0cap=4096 if wn not in ("irregular", "special") else 8192,
                               id=f"reg_{wn}__{kn}"), **ex))
    W = {wn: dict(R=8, C=8, KMAX=16, spec=sp, opts={}, seed=1, why="regression", scenario="regression") for wn, sp in WL.items()}
    return E, W


def _prep_all(E, W, work):
    out = []
    for e in E:
        try:
            out.append(prepare(e, W, work=work))
        except (ValueError, AssertionError) as ex:
            out.append(None)
    return out


def regress():
    t0 = time.time()
    tmp = tempfile.mkdtemp(prefix="p524b_")

    def unit(par):
        exe = B4.unit_build("tb_dma", par, tempfile.mkdtemp(prefix="u_", dir=tmp), DMARTL)
        return [(par, a) + B3.unit_run(exe, a) for a in DMA_ARGS]

    with ThreadPoolExecutor(6) as ex:
        U = [x for L in ex.map(unit, UNIT_DMA) for x in L]
    ub = [u for u in U if not u[2]]
    for u in ub[:5]:
        print("UNIT FAIL", u[0], u[1], u[4])
    E, W = reg_entries()
    runs = _prep_all(E, W, tmp)
    skipped = [e["id"] for e, r in zip(E, runs) if r is None]
    E = [e for e, r in zip(E, runs) if r is not None]; runs = [r for r in runs if r is not None]
    res, _ = p51.execute(runs, cfgs=[M2], workdir=tmp, quiet=True)
    bad = mm = 0
    for r, e in zip(res, E):
        if r["ok"] and r["cnt"].get("cycles"):
            extend(r, tmp)
        else:
            r["summary"]["consistent"] = False
        okc = r["ok"] and r["summary"]["consistent"]
        bad += not okc
        if not okc:
            print("ENGINE FAIL", r["run"]["id"], r["errors"][:2], [k for k, v in r["summary"].get("consistency", {}).items() if not v])
        elif e["workload"] not in ("irregular", "special") and not e.get("stall"):
            m = model_run(r["run"])
            same = m["cycles"] == r["cnt"]["cycles"] and [t["completion_cycle"] for t in m["tiles"]] == [int(t["completion_cycle"]) for t in r["tiles"]] and \
                m["counters"]["dma_done"] == [int(x["cycle"]) for x in r["events"] if x["event"] == "dma_end"]
            mm += not same
            if not same:
                print("MODEL DIFFERS", r["run"]["id"], m["cycles"], r["cnt"]["cycles"])
    agg = lambda k: sum(u[3].get(k, 0) for u in U)
    cmp_n = sum(1 for r, e in zip(res, E) if r["ok"] and r["summary"]["consistent"] and e["workload"] not in ("irregular", "special") and not e.get("stall"))
    sm = lambda f: sum(f(r) for r in res if r["summary"].get("consistent"))
    rec = dict(unit_dma=dict(bench="tb/l0/tb_dma.sv", parameter_sets=len(UNIT_DMA), runs=len(U), failing=len(ub),
                             **{k: agg(k) for k in ("transfers", "dma_words", "competitor_words", "reads", "write_write_conflict_cycles", "cycles_with_fewer_words_taken_than_offered", "cycles_with_all_lanes_filled", "source_idle_cycles")},
                             tests=[dict(parameters=u[0], arguments=u[1], passed=u[2], **u[3]) for u in U]),
               engine=dict(bench="tb/mx/tb_mxs.sv, 8x8, KMAX 16, DMA refill and result writeback, 4 KiB L0 (8 KiB for random shapes)", runs=len(res), failing=bad, not_schedulable=skipped, model_compared=cmp_n, model_differs=mm,
                           tiles=sm(lambda r: r["cnt"]["tiles"]), dma_transfers=sm(lambda r: r["cnt"]["dma_transfers"]), dma_words=sm(lambda r: r["cnt"]["dma_words"]),
                           operand_bytes_over_l0_capacity_max=max(r["summary"]["dma"]["times_l0_capacity"] for r in res if r["summary"].get("consistent")),
                           context_reuses=sm(lambda r: r["summary"]["residency"]["context_reuses"]), l0_loads=sm(lambda r: r["summary"]["residency"]["l0_load_count"]),
                           wait_dma_cycles=sm(lambda r: sum(r["summary"]["dma"]["wait_dma_cycles"])), chained_tiles=sm(lambda r: r["summary"]["wb"]["chained_tiles"]),
                           list=[dict(run=r["run"]["id"], passed=r["ok"], consistent=r["summary"].get("consistent"), cycles=r["cnt"].get("cycles"), tiles=r["cnt"].get("tiles")) for r in res]))
    _record(regress=rec)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"unit DMA {len(U)} runs {len(ub)} failing; engine {len(res)} runs {bad} failing ({len(skipped)} not schedulable: {skipped[:3]}), model differs on {mm} of {cmp_n}; {time.time() - t0:.0f} s")
    return 1 if (ub or bad or mm) else 0


def _record(**kw):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "rtl_tests.json")
    cur = json.load(open(path)) if os.path.exists(path) else {}
    cur.update(kw, tools=p51.tool_versions())
    json.dump(cur, open(path, "w"), indent=1)


MUTANTS = [  # (file, old, new, what, expected)
    ("rtl/l0/l0_dma.v", "if ({{(LW-CW){1'b0}}, s_take} > left) s_take = left[CW-1:0];", "", "the DMA takes words beyond the end of the transfer", "detected"),
    ("rtl/l0/l0_dma.v", "wire [NWL-1:0] free = ~lv | w_grant;", "wire [NWL-1:0] free = {NWL{1'b1}};", "a lane is refilled before its word was written: words are lost", "detected"),
    ("rtl/l0/l0_dma.v", "wire done_now = act && (left == 0) && ((lv & ~w_grant) == {NWL{1'b0}});", "wire done_now = act && (left == 0);", "the transfer is reported done when its last word is taken, not when it is written", "detected"),
    ("rtl/l0/l0_dma.v", "else if (w_grant[i]) lv[i] <= 1'b0;", "else if (w_grant[0]) lv[i] <= 1'b0;", "every lane is cleared by the grant of lane 0", "detected"),
    ("rtl/l0/l0_dma.v", "la[i] <= phys(cur + kof[i][AWD-1:0], glg, g0);", "la[i] <= phys(cur, glg, g0);", "the words taken in one cycle all get the address of the first", "detected"),
    ("rtl/l0/l0_dma.v", "ld[i] <= s_data[kof[i]*WB*8 +: WB*8];", "ld[i] <= s_data[WB*8-1:0];", "the words taken in one cycle all get the data of the first", "detected"),
    ("rtl/l0/l0_dma.v", "else if (act) begin cur <= cur + s_take; left <= left - s_take; end", "else if (act) begin cur <= cur + 1'b1; left <= left - s_take; end", "the address advances by one whatever was taken", "detected"),
    ("rtl/l0/l0_dma.v", "act <= 1'b1; cur <= qb[qr]; left <= qn[qr]; glg <= qg[qr]; g0 <= qo[qr];", "act <= 1'b1; cur <= qb[qw]; left <= qn[qr]; glg <= qg[qr]; g0 <= qo[qr];", "the next transfer starts at the address of a later descriptor", "detected"),
    ("rtl/l0/l0_dma.v", "wire start = (!act || done_now) && (qc != 0);", "wire start = (qc != 0);", "a queued transfer replaces the one in progress", "detected"),
]
# broken schedules: what the bench's residency checks and the bit-exact results must catch (the schedule is the overwrite protection)
SCHED_MUTANTS = [
    ("the precondition of every transfer is dropped: a slot is overwritten while its block is still needed", lambda ops: [dict(o, pre=-1) for o in ops]),
    ("every precondition names the tile before the right one", lambda ops: [dict(o, pre=o["pre"] - 1 if o["pre"] > 0 else o["pre"]) for o in ops]),
    ("the last transfer is missing: a tile's block never arrives", lambda ops: ops[:-1]),
    ("a transfer is sent to the slot of the block transferred just before it", lambda ops: ops[:3] + [dict(ops[3], slot=ops[2]["slot"], base=ops[2]["base"])] + ops[4:]),
]


def mutants():
    t0 = time.time()
    for fn, old, new, what, exp in MUTANTS:
        assert open(os.path.join(ROOT, fn)).read().count(old) == 1, (fn, old[:60])
    tmp = tempfile.mkdtemp(prefix="p524bm_")
    E, W = reg_entries()
    pick = [e for e in E if e["id"] in ("reg_fresh__b4x8_d256", "reg_split__b8x8_sp_d256l2", "reg_weight__b4x8_d64", "reg_chain_fresh__b8x4_acc2_d256l4")]
    assert len(pick) == 4
    runs = [prepare(e, W, work=tmp) for e in pick]

    def one(i):
        fn, old, new, what, exp = MUTANTS[i]
        src = os.path.join(tmp, f"m{i}_" + os.path.basename(fn))
        open(src, "w").write(open(os.path.join(ROOT, fn)).read().replace(old, new))
        hits = []
        try:
            for par in (UNIT_DMA[0], UNIT_DMA[3], UNIT_DMA[5], UNIT_DMA[1]):
                exe = B4.unit_build("tb_dma", par, tempfile.mkdtemp(prefix=f"mu{i}_", dir=tmp), [src if s_ == fn else s_ for s_ in DMARTL], dict(NT=120))
                for a in DMA_ARGS:
                    ok, cnt, errs = B3.unit_run(exe, a)
                    if not ok:
                        hits.append(f"tb_dma: {errs[0][:110] if errs else 'FAIL (no completion)'}")
                        break
                if hits:
                    break
            if not hits:
                for run in runs:
                    feed = run["feed"]
                    mdir = os.path.join(tmp, f"me{i}_{run['id']}")
                    par = dict(R=8, C=8, KMAX=16, RW=4, CW=4, KW=5, OVL=2, F=4, FW=3)
                    par.update({k: feed[k] for k in p51.FEED_KEYS if k in feed and (feed[k] or k in ("L0TP", "L0MAP"))})
                    srcs = ["tb/mx/tb_mxs.sv"] + [src if s_ == fn else s_ for s_ in p51.SRC[2]] + p51.COMMON
                    rb = subprocess.run(["verilator"] + p51.VFLAGS + ["-DMXS"] + [f"-G{k}={v}" for k, v in par.items()] + ["--Mdir", mdir, "--top-module", "tb_mxs"] + srcs + ["-o", "sim"], cwd=ROOT, capture_output=True, text=True)
                    if rb.returncode:
                        hits.append("BUILD ERROR " + (rb.stdout + rb.stderr)[-300:]); break
                    r = p51.run_one(dict(run, opts=dict(run["opts"], maxcyc=60000)), M2, tmp, exe=os.path.join(mdir, "sim"))
                    if not r["ok"]:
                        hits.append(f"engine {run['id']}: {r['errors'][0][:110] if r['errors'] else 'FAIL (no completion)'}")
                        break
        except Exception as ex_:
            hits.append("BUILD ERROR " + str(ex_)[-300:])
        return i, hits

    with ThreadPoolExecutor(6) as ex:
        R_ = sorted(ex.map(one, range(len(MUTANTS))))
    out, ok_all = [], True
    for i, hits in R_:
        fn, old, new, what, exp = MUTANTS[i]
        det = bool(hits) and not hits[0].startswith("BUILD ERROR")
        good = det == (exp == "detected") and not (hits and hits[0].startswith("BUILD ERROR"))
        ok_all &= good
        line = f"{os.path.basename(fn)}: {what}: " + (f"detected ({hits[0]})" if det else ("not detected" if not hits else hits[0])) + ("" if good else "   <-- UNEXPECTED")
        out.append(line); print(line[:250])
    # broken schedules on the unchanged RTL
    sm = []
    srun = [prepare(e, W, work=tmp) for e in E if e["id"] in ("reg_fresh__b4x8_d256", "reg_split__b4x8_d256", "reg_weight__b4x8_s6_ba_d192")]
    for what, fn in SCHED_MUTANTS:
        hit = None
        for run in srun:
            pl = dict(run["plan"], ops=fn(run["plan"]["ops"]))
            dp = os.path.join(tmp, f"sm_{len(sm)}_{run['id']}.dma")
            l0s.write_dma(pl, B3.blocks_of(os.path.join(tmp, run["id"] + ".vec")), dp)
            r = p51.run_one(dict(run, opts=dict(run["opts"], dmafile=dp, maxcyc=60000)), M2, tmp)
            if not r["ok"]:
                hit = f"engine {run['id']}: {r['errors'][0][:120] if r['errors'] else 'FAIL (no completion)'}"
                break
        ok_all &= hit is not None
        line = f"schedule: {what}: " + (f"detected ({hit})" if hit else "not detected   <-- UNEXPECTED")
        sm.append(line); print(line[:250])
    _record(mutants=dict(results=out, schedule_results=sm, all_as_expected=ok_all, seeded=len(MUTANTS), detected=sum("detected (" in l for l in out), broken_schedules=len(SCHED_MUTANTS),
                         broken_schedules_detected=sum("detected (" in l for l in sm), benches="tb/l0/tb_dma.sv, then four 8x8 engine runs with DMA refill; broken schedules on three engine runs"))
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"{len(MUTANTS)} seeded bugs and {len(SCHED_MUTANTS)} broken schedules, as expected: {ok_all}; {time.time() - t0:.0f} s")
    return 0 if ok_all else 1


def earlier():
    """phases 5.1 to 5.2.4a on the current bench, RTL and model: their own regressions, re-run"""
    E = ["results/phase5_1", "results/phase5_2_1", "results/phase5_2_2", "results/phase5_2_3", "results/phase5_2_4a"]
    dirty = subprocess.run(["git", "status", "--porcelain"] + E, cwd=ROOT, capture_output=True, text=True).stdout.strip()
    cmds = [("phase 5.1: engine regression", ["tb/p51.py", "regress"]), ("phase 5.2.2: the default feeder against the phase-5.2.1 runs", ["tb/p522.py", "verify"]), ("phase 5.2.2: feeder regression", ["tb/p522.py", "regress"]),
            ("phase 5.2.3: L0 unit bench and the engine on every kind of L0", ["tb/p523.py", "regress"]), ("phase 5.2.4a: unit benches and the engine with result writeback", ["tb/p524a.py", "regress"]),
            ("phase 5.2.4a: seeded bugs in the write path", ["tb/p524a.py", "mutants"])]
    out = []
    for what, c in cmds:
        r = subprocess.run([sys.executable] + c, cwd=ROOT, capture_output=True, text=True)
        lines = [l for l in r.stdout.splitlines() if l.strip()]
        out.append(dict(what=what, command="python3 " + " ".join(c), exit_code=r.returncode, last_line=lines[-1] if lines else ""))
        print(f"{what}: rc {r.returncode}: {out[-1]['last_line'][:160]}", flush=True)
    changed = [l[3:] for l in subprocess.run(["git", "status", "--porcelain"] + E, cwd=ROOT, capture_output=True, text=True).stdout.splitlines() if l.startswith(" M")]
    if not dirty and changed:
        subprocess.run(["git", "checkout", "--"] + changed, cwd=ROOT)
    # the phase-5.2.4a runs on the changed bench: a sample re-simulated and compared with the committed cycles
    P = [e for e in B4.plan() if B4.run_id(e) in ("resident_k32__b4x64__padded__wb", "split_k32_stag__b4x64_sp_wf__padded__wb", "chain_full__b8x64_sp__padded__wbbf", "resident_k32__b4x64__padded__wb_wa1_w128l4",
                                                  "fresh_n13__b4x128__padded__wb", "t64_split_k128__b8x64_sp__padded__wb")]
    tmp = tempfile.mkdtemp(prefix="p524be_")
    res = B4.execute([dict(e, _run=B4.prepare(e, B4.workloads(), work=tmp)) for e in P], quiet=True, work=tmp)
    rep = []
    for r in res:
        ref = json.load(open(os.path.join(B4.run_dir(r["run"], M2), "summary.json")))["elapsed_cycles"]
        rep.append(dict(run=r["run"]["id"], cycles=r["summary"].get("elapsed_cycles"), phase5_2_4a_cycles=ref, equal=r["ok"] and r["summary"].get("elapsed_cycles") == ref))
    shutil.rmtree(tmp, ignore_errors=True)
    okall = all(o["exit_code"] == 0 for o in out) and all(x["equal"] for x in rep)
    json.dump(dict(what="the regressions of phases 5.1 to 5.2.4a re-run on the bench, RTL and model as changed by phase 5.2.4b (the DMA client hook, residency gating, the third write client), and a sample of phase-5.2.4a runs re-simulated",
                   all_pass=okall, checks=out, phase5_2_4a_sample=rep, records_rewritten_by_the_commands_and_restored=changed if not dirty else [], command="python3 tb/p524b.py earlier", tools=p51.tool_versions()),
              open(os.path.join(OUT, "earlier_phases.json"), "w"), indent=1)
    print(f"phase 5.2.4a sample: {sum(x['equal'] for x in rep)} of {len(rep)} equal")
    return 0 if okall else 1


def smoke():
    tmp = tempfile.mkdtemp(prefix="p524bs_")
    exe = B4.unit_build("tb_dma", UNIT_DMA[3], os.path.join(tmp, "u"), DMARTL, dict(NT=80))
    ok, cnt, errs = B3.unit_run(exe, dict(seed=3, wrp=14, rdp=14, src=6))
    E, W = reg_entries()
    pick = [e for e in E if e["id"] in ("reg_fresh__b4x8_d256", "reg_split_weight__b8x8_sp_d256l2", "reg_chain_fresh__b4x8_d64", "reg_irregular__b4x8_sp_wf_d128_warm")]
    res = execute([dict(e, _run=prepare(e, W, work=tmp)) for e in pick], quiet=True, work=tmp)
    bad = [r["run"]["id"] for r in res if not r["ok"] or not r["summary"].get("consistent")]
    print(f"DMA unit bench {'PASS' if ok else 'FAIL'} ({cnt.get('dma_words')} words); engine with DMA refill: {len(res)} runs, {len(bad)} failing {bad}")
    shutil.rmtree(tmp, ignore_errors=True)
    return 1 if (bad or not ok) else 0


def dev(args):
    """development aid: RTL against the model on chosen plan entries that are not held out (python3 tb/p524b.py dev <substring> ...)"""
    P = [e for e in plan() if all(a in run_id(e) for a in args) and not e["held"]]
    W = workloads()
    runs = [prepare(e, W) for e in P]
    res, _ = p51.execute(runs, cfgs=[M2], workdir=WORK, quiet=True)
    for r in res:
        run = r["run"]
        m = model_run(run)
        rt = {int(e["tile"]): int(e["cycle"]) for e in r["events"] if e["event"] == "complete"}
        mt = {t["tile_id"]: t["completion_cycle"] for t in m["tiles"]}
        diff = [(t, rt.get(t), mt[t]) for t in sorted(mt) if rt.get(t) != mt[t]]
        c, mc = r["cnt"], m["counters"]
        dn = [int(e["cycle"]) for e in r["events"] if e["event"] == "dma_end"]
        print(f"{run['id']:46s} {'PASS' if r['ok'] else 'FAIL'} rtl {c.get('cycles')} model {m['cycles']} tiles-differ {len(diff)} {diff[:2]} dma {c.get('dma_words')}/{mc['dma_words']} "
              f"wait {c.get('dma_lane_wait_cycles')}/{mc['dma_lane_wait']} lim {c.get('dma_link_limited_cycles')}/{mc['dma_link_limited']} noreg {c.get('dma_no_region_cycles')}/{mc['dma_no_region']} "
              f"done-equal {dn == mc['dma_done']} util {r['summary'].get('matrix_utilization', 0):.3f} {r['errors'][:2]}")
    return 0


def main():
    a = sys.argv[1:]
    cmd = a[0] if a else "plan"
    if cmd == "plan":
        P = plan()
        for st in STAGES:
            L = [e for e in P if e["stage"] == st]
            print(f"{st}: {len(L)} runs ({sum(e['held'] for e in L)} held out)  {STAGES[st]}")
        print(f"total {len(P)} runs, {sum(e['held'] for e in P)} held out")
        return 0
    if cmd == "dev":
        return dev(a[1:])
    return globals()[cmd](*a[1:])


if __name__ == "__main__":
    sys.exit(main())
