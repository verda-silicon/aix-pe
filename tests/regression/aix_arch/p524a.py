#!/usr/bin/env python3
"""Phase 5.2.4a harness: the multi-client write path of the banked L0 and result writeback (docs/54).

    python3 tb/p524a.py plan                the run matrix
    python3 tb/p524a.py contracts           memory contracts with the write side -> results/phase5_2_4a/contracts/*.json
    python3 tb/p524a.py predict             cycle model on every planned run -> results/phase5_2_4a/predictions.json
                                            (committed BEFORE the RTL runs; `held_out` marks configurations of a kind the
                                            model was never compared with when it was written)
    python3 tb/p524a.py bench <stage>|all   RTL simulation of a stage -> results/phase5_2_4a/workloads/<stage>/<run>/<configuration>/
    python3 tb/p524a.py regress             L0 unit bench with several write clients, the result-writer unit bench, and small
                                            engine runs with result writeback on every kind of L0 -> results/phase5_2_4a/rtl_tests.json
    python3 tb/p524a.py mutants             seeded bugs in the write path (rtl/l0/l0_banked.v, rtl/l0/l0_wback.v)
    python3 tb/p524a.py verify              the ideal-sink runs of this phase against results/phase5_2_3 (same cycles)
    python3 tb/p524a.py smoke               a few small runs, nothing written: the CI step

A run = (workload, L0 organisation, operand layout, result writeback options, engine configuration). Without writeback
options the result rows go to the ideal sink of the earlier phases (the baseline). With them, rtl/l0/l0_wback.v writes
every result row into L0 and a tile is complete when its last word is written. Evidence class of the bench output:
RTL_SIMULATED.
"""
from __future__ import annotations

import csv, hashlib, io, json, math, os, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(__file__))
import p51, p521, p522, p523 as B3  # noqa: E402
from model.aixv2 import p522_model as M, l0c  # noqa: E402

OUT = os.path.join(ROOT, "results", "phase5_2_4a")
WORK = os.path.join(ROOT, "tb", "p524a_work")
MODE = p521.MODE
M2 = p522.M2
CLS2 = B3.CLS2
FEEDER = "B1_pf2_w2"
STAGES = {
    "baseline": "The ideal sink of the earlier phases on this phase's bench and workloads: what every writeback run is compared with (and the phase-5.2.3 reproduction)",
    "writeback": "Result writeback into L0: port type x bank count x aggregate bandwidth at one capacity, single-port arbitration policies, result regions in the operands' banks or in their own",
    "clients": "Two write clients: result writeback and a rate-limited background writer of one or several words per cycle; write / write arbitration",
    "semantics": "Partial rows and byte masks (N < C), mask granularity, BF16 results, fixed write-lane wiring, read latency 2, acceptance rate 1/2",
    "chain": "Producer - consumer chains: a tile reads the result another tile wrote",
    "scale": "32x32 and the 64x64 target: FULL and independent SPLIT at K = 128 with binary32 result writeback",
}
ORGS = dict(B3.ORGS)
for _o in (B3.org("b8x32_sp_wf", 8, 1, TP=0, ARB=1), B3.org("b4x128_sp_wf", 4, 4, TP=0, ARB=1), B3.org("b8x32_sp_alt", 8, 1, TP=0, ARB=2), B3.org("b4x64_sp_r2", 4, 2, TP=0, RLAT=2),
           B3.org("b4x64_sp_wf_acc2", 4, 2, TP=0, ARB=1, ACC=2), B3.org("b8x64_sp_wf_r2", 8, 2, TP=0, ARB=1, RLAT=2)):
    ORGS[_o["name"]] = _o
# the four organisations of the review's decision 1 and the two that complete the port type x bank count x bandwidth square
SQUARE = ["b4x64", "b4x64_sp", "b8x32", "b8x32_sp", "b8x64", "b8x64_sp", "b4x128", "b4x128_sp"]


def wb(fmt="f32", rpl="shared", warb=0, wfix=0, maskg=1, bg=0, lanes=1, mode="seq", burst=1, rel="any"):
    """result writeback options: format, result placement (shared: after the operands in all banks; apart: in the last
    quarter of the banks, operands in the first three quarters; half: in the upper half of the banks, operands in the
    lower half), write / write arbitration, fixed write wiring, mask
    granularity, and the background writer (bg: rate in eighths of a bus per cycle, words per cycle, addresses, burst, banks)"""
    return dict(fmt=fmt, rpl=rpl, warb=warb, wfix=wfix, maskg=maskg, bg=bg, lanes=lanes, mode=mode, burst=burst, rel=rel)


def wbname(w):
    if w is None:
        return "sink"
    s = "wb" + ("bf" if w["fmt"] == "bf16" else "") + ("_ap" if w["rpl"] == "apart" else "_hf" if w["rpl"] == "half" else "") + (f"_wa{w['warb']}" if w["warb"] else "") + ("_wfix" if w["wfix"] else "") + (f"_mg{w['maskg']}" if w["maskg"] != 1 else "")
    if w["bg"]:
        s += f"_w{w['bg'] * 32}" + (f"l{w['lanes']}" if w["lanes"] > 1 else "") + ("i" if w["mode"] == "irr" else "") + (f"b{w['burst']}" if w["burst"] > 1 else "") + ("x" if w["rel"] == "apart" else "")
    return s


def workloads():
    W = B3.workloads()
    T = p51.tiles
    mk = lambda R, C, **kw: dict(R=R, C=C, KMAX=128, opts={}, seed=1, **kw)
    ch = lambda cnt, m, k, both: {"0": [dict(count=cnt, m=m, k=k, n=k, chain=1, pool=3)], **({"1": [dict(count=cnt, m=m, k=k, n=k, chain=1, pool=3)]} if both else {})}
    W["resident_k32"] = mk(16, 16, spec=T(32, 16, 32, 16, res="weight", seed=7, pool=3), why="FULL 16 x 32 x 16, one resident weight block, fresh activations (the primary case of the review)", ref=None)
    W["split_resident_k32"] = mk(16, 16, spec=dict(seed=9, segs=[dict(full=0, parts={"0": [dict(count=32, m=8, k=32, n=16, res="weight", pool=3)], "1": [dict(count=32, m=8, k=32, n=16, res="weight", pool=3)]})]),
                                 why="SPLIT, each partition with its own resident weight block, fresh activations", ref=None)
    W["chain_full"] = mk(16, 16, spec=dict(seed=21, segs=[dict(full=1, parts=ch(16, 16, 16, False))]), why="FULL 16 x 16 x 16 chain: every tile's A block is the BF16 result of the tile before it", ref=None)
    W["chain_split"] = mk(16, 16, spec=dict(seed=22, segs=[dict(full=0, parts=ch(16, 8, 16, True))]), why="SPLIT, one chain per partition, 8 x 16 x 16", ref=None)
    W["chain_k32"] = mk(16, 16, spec=dict(seed=23, segs=[dict(full=1, parts={"0": [dict(count=6, m=16, k=32, n=16, pool=3), dict(count=10, m=16, k=16, n=16, chain=1, pool=3)]})]),
                        why="FULL: six fresh tiles 16 x 32 x 16, then a chain of ten 16 x 16 x 16", ref=None)
    W["fresh_n13"] = mk(16, 16, spec=T(16, 16, 32, 13, seed=13, pool=3), why="FULL 16 x 32 x 13: result rows of 52 bytes, which end inside a word (byte mask on the last word)", ref=None)
    W["fresh_k16"] = mk(16, 16, spec=T(16, 16, 16, 16, seed=21, pool=3), why="FULL 16 x 16 x 16, fresh: the tiles of `chain_full` without the dependency", ref=None)
    W["split_k16"] = mk(16, 16, spec=T(16, 8, 16, 16, full=0, split_both=True, seed=22, pool=3), why="SPLIT 8 x 16 x 16, fresh: the tiles of `chain_split` without the dependency", ref=None)
    W["t64_fresh_k64"] = mk(64, 64, spec=T(6, 64, 64, 64, seed=24, pool=3), why="64x64: FULL 64 x 64 x 64, fresh: the tiles of `t64_chain` without the dependency", ref=None)
    W["s32_resident_k64"] = mk(32, 32, spec=T(8, 32, 64, 32, res="weight", seed=8, pool=3), why="32x32: FULL 32 x 64 x 32, resident weights", ref=None)
    W["t64_resident_k128"] = mk(64, 64, spec=T(8, 64, 128, 64, res="weight", seed=8, pool=3), why="64x64 target: FULL 64 x 128 x 64, resident weights, fresh activations", ref=None)
    W["t64_split_k128"] = mk(64, 64, spec=T(8, 32, 128, 64, full=0, split_both=True, seed=3, pool=3), why="64x64 target: SPLIT 32 x 128 x 64, independent weights, in phase", ref=None)
    W["t64_chain"] = mk(64, 64, spec=dict(seed=24, segs=[dict(full=1, parts=ch(6, 64, 64, False))]), why="64x64 target: FULL 64 x 64 x 64 chain", ref=None)
    return W


PRIMARY = ["resident_k32", "fresh_k32", "split_k32_stag", "split_resident_k32"]
# a configuration that does not terminate (cycle model and RTL agree): kept out of the plan, reported as a starvation case
STARVE = dict(workload="split_k32_stag", org="b4x64_sp_wf", layout="padded", wb=dict(bg=8, lanes=4), why="single-port banks, writes first, a background writer of four words per cycle on four banks")


def plan():
    P, seen = [], set()

    def add(stage, wl, org, w=None, layout=None, held=False):
        lay = layout or ("bank_aware" if (w and w["rpl"] == "apart") else "bank_half" if (w and w["rpl"] == "half") else "padded")
        key = (wl, org, lay, wbname(w))
        if key not in seen:
            seen.add(key); P.append(dict(stage=stage, workload=wl, org=org, layout=lay, wb=w, cfg=M2, held=held))

    S16 = ["resident_k32", "fresh_k32", "split_k32_stag", "split_resident_k32", "split_k32", "split_shared_k32"]      # (phase 5.2.3's `prefill` fills the 16 KiB L0 with operands alone: no room for result regions)
    # baseline: the ideal sink on every organisation and layout a writeback run uses
    for wl in S16 + ["fresh_n12", "fresh_k64"]:
        for o in SQUARE:
            add("baseline", wl, o)
    for wl in PRIMARY:
        for o in ("b8x64", "b8x64_sp", "b4x64_sp", "b8x32_sp"):
            add("baseline", wl, o, layout="bank_aware")
    # writeback: the square of organisations; single-port arbitration; result regions apart
    for wl in S16:
        for o in SQUARE:
            add("writeback", wl, o, wb())
    for wl in PRIMARY:
        for o in ("b4x64_sp_wf", "b4x64_sp_alt", "b8x64_sp_wf", "b8x64_sp_alt", "b8x32_sp_wf", "b8x32_sp_alt", "b4x128_sp_wf"):
            add("writeback", wl, o, wb())
        for o in ("b8x64_sp", "b8x64", "b8x32_sp", "b4x64_sp", "b8x64_sp_wf"):
            add("writeback", wl, o, wb(rpl="apart"))
    for wl in ("resident_k32", "fresh_k32", "split_resident_k32"):           # results in half of the banks (a row in one cycle); the workloads whose operands fit the other half
        for o in ("b8x64_sp", "b8x64", "b8x64_sp_wf"):
            add("writeback", wl, o, wb(rpl="half"))
        for o in ("b8x64_sp", "b8x64"):
            add("baseline", wl, o, layout="bank_half")
    # two write clients
    for wl in ("resident_k32", "split_k32_stag"):
        for o in ("b4x64", "b8x64_sp", "b4x64_sp_wf", "b8x64"):
            for r8 in (1, 2, 4, 8):
                for ln in ((1,) if r8 <= 2 else (1, 2, 4)):
                    if not (o == "b4x64_sp_wf" and r8 == 8 and ln == 4):      # writes first and a writer that takes every bank in every cycle: the feeder never reads (STARVE below)
                        add("clients", wl, o, wb(bg=r8, lanes=ln))
        for o in ("b4x64", "b8x64"):
            for wa in (1, 2):
                add("clients", wl, o, wb(bg=4, lanes=4, warb=wa))
            add("clients", wl, o, wb(bg=4, lanes=4, mode="irr", burst=8))
        add("clients", wl, "b8x64_sp", wb(rpl="apart", bg=2, rel="apart"))
        if wl == "resident_k32":
            add("clients", wl, "b8x64_sp", wb(rpl="half", bg=2, rel="apart"))
            add("clients", wl, "b8x64_sp", wb(rpl="half", bg=4, lanes=4, rel="apart"), held=True)
        add("clients", wl, "b8x64_sp", wb(rpl="apart", bg=4, lanes=2, rel="apart"), held=True)
        add("clients", wl, "b8x64_sp_wf", wb(bg=8, lanes=4, warb=1, mode="irr", burst=8), held=True)
    # semantics
    for o in ("b4x64", "b8x64_sp_wf", "b8x32"):
        add("semantics", "fresh_n12", o, wb())
        add("semantics", "fresh_n12", o, wb(maskg=4))
        add("semantics", "resident_k32", o, wb(fmt="bf16"))
        add("semantics", "split_k32_stag", o, wb(fmt="bf16"))
    for wl in ("resident_k32", "split_k32_stag"):
        for o in ("b4x64", "b8x64"):
            add("semantics", wl, o, wb(wfix=1))
            add("semantics", wl, o, wb(wfix=1, bg=4, lanes=4))
        for o in ("b4x64_r2", "b4x64_acc2", "b8x64_acc2", "b4x64_sp_r2", "b4x64_rb4"):
            add("semantics", wl, o, wb())
        add("semantics", wl, "b4x64_sp_wf_acc2", wb(), held=True)
        add("semantics", wl, "b8x64_sp_wf_r2", wb(bg=4, lanes=2, warb=1), held=True)
    for wl in ("resident_k32", "split_k32_stag"):                             # the ideal sink on the access variants (added after the first RTL runs, predictions first)
        for o in ("b4x64_r2", "b4x64_acc2", "b8x64_acc2", "b4x64_sp_r2", "b4x64_rb4", "b4x64_sp_acc2", "b8x64_sp_r2"):
            add("semantics", wl, o)
    for o in ("b4x64", "b8x64_sp", "b4x128"):                                 # rows that end inside a word (added after the first RTL runs, predictions first)
        add("semantics", "fresh_n13", o)
    for o, w in (("b4x64", wb()), ("b4x64", wb(maskg=4)), ("b8x64_sp_wf", wb()), ("b4x128", wb()), ("b4x128", wb(maskg=4))):
        add("semantics", "fresh_n13", o, w)
    # chains
    for wl in ("chain_full", "chain_split", "chain_k32"):
        for o in ("b4x64", "b4x64_sp_wf", "b8x64_sp", "b8x64", "b4x64_r2"):
            add("chain", wl, o, wb(fmt="bf16"), held=(wl == "chain_split" and o != "b4x64"))
        add("chain", wl, "b4x64", wb(fmt="bf16", bg=2))
    add("chain", "chain_full", "b8x64_sp", wb(fmt="bf16", rpl="apart"), held=True)
    for wl in ("fresh_k16", "split_k16"):                                     # the same tiles without the dependency (added after the first RTL runs, predictions first)
        for o in ("b4x64", "b4x64_sp_wf", "b8x64_sp", "b8x64", "b4x64_r2"):
            add("chain", wl, o, wb(fmt="bf16"))
        add("chain", wl, "b4x64", wb(fmt="bf16", bg=2))
    add("chain", "fresh_k16", "b8x64_sp", wb(fmt="bf16", rpl="apart"))
    # scale
    for wl in ("s32_fresh_k64", "s32_resident_k64", "s32_split_k64_stag"):
        for o in ("b4x64", "b8x64_sp"):
            add("baseline", wl, o)
            add("scale", wl, o, wb(), held=True)
    for wl in ("t64_fresh_k128", "t64_resident_k128", "t64_split_k128_stag", "t64_split_k128"):
        for o in ("b4x64", "b4x64_sp_wf", "b8x64_sp", "b8x64"):
            if o in ("b4x64", "b8x64_sp", "b8x64"):
                add("baseline", wl, o)
            add("scale", wl, o, wb(), held=True)
        add("baseline", wl, "b8x64_sp", layout="bank_aware")
        add("scale", wl, "b8x64_sp", wb(rpl="apart"), held=True)
        if wl in ("t64_fresh_k128", "t64_resident_k128"):
            add("baseline", wl, "b8x64_sp", layout="bank_half")
            add("scale", wl, "b8x64_sp", wb(rpl="half"), held=True)
        add("scale", wl, "b4x64", wb(bg=2), held=True)
    add("scale", "t64_chain", "b4x64", wb(fmt="bf16"), held=True)
    add("scale", "t64_fresh_k64", "b4x64", wb(fmt="bf16"))                    # (added after the first RTL runs, predictions first)
    return P


def run_id(e):
    return f"{e['workload']}__{e['org']}__{e['layout']}__{wbname(e['wb'])}"


def bg_opts(w, l0, lay):
    """bench plusargs of the background writer; its region is the part of L0 neither the operands nor the results use"""
    if not w or not w["bg"]:
        return {}
    bus, NB = l0["_bus"], l0["NB"]
    o = dict(wrmb=1000 * bus * w["bg"] // 8, wrmode=1 if w["mode"] == "irr" else 0, wrburst=max(w["burst"], w["lanes"]), wrlanes=w["lanes"])      # a writer of n lanes issues n words together
    res = lay["results"]
    if w["rel"] == "apart":                  # the banks of the result regions (the operands are not there), above the results
        g = res["group"]
        used = math.ceil(res["words_used"] / len(g))
        o.update(wrboff=g[0], wrgroup=len(g), wrbase=used, wrspan=l0["DEPTH"] - used)
    else:
        used = math.ceil(lay["words_used"] / (len(lay["group"]) if lay["group"] else NB)) + 1
        if res["separate_space"]:
            used = max(used, math.ceil(res["words_used"] / len(res["group"])) + 1)
        o.update(wrboff=0, wrgroup=0, wrbase=used, wrspan=l0["DEPTH"] - used)
    assert o["wrspan"] > 0, "no room for the background writer's region"
    return o


def prepare(e, W=None, files=True, work=None):
    """-> the run dict for tb/p51.py (workload file, schedule, L0 image and result map written if `files`), plus everything the model and the report need"""
    W = W or workloads()
    w = W[e["workload"]]
    R, C, KMAX = w["R"], w["C"], w["KMAX"]
    feed, fo = p522.feed_of(FEEDER, C, KMAX)
    rid = e.get("id") or run_id(e)
    wo = e["wb"]
    opts = dict(w["opts"]); opts.update(fo); opts["prof"] = 4 if wo else 3
    run = p51._run(rid, R, C, KMAX, w["spec"], opts=opts, seed=w["seed"], cyc=True)
    run.update(feed=dict(feed), stage=e["stage"], workload_id=e["workload"], cand=FEEDER, feeder="B1", org=e["org"], layout=e["layout"], wb=wo, writer=None, held=e["held"], why=w["why"], xo={},
               exp=e["stage"], role="primary" if e["workload"] in PRIMARY else "supporting")
    o = e.get("orgdef") or ORGS[e["org"]]
    l0 = B3.l0_of(o, R, C) if not e.get("cap") else l0c.l0_config(NB=o["NB"], WB=4 * C * o["wb8"] // 8, capacity=e["cap"], RLAT=o["RLAT"], TP=o["TP"], MAP=o["MAP"], ARB=o["ARB"], ACC=o["ACC"],
                                                                 FIXED=o["FIXED"], RB=o["RB"])
    if wo:
        l0["MASKG"] = wo["maskg"]
    l0["_bus"] = 2 * feed.get("BW", max(KMAX, C))
    arr, fd = dict(R=R, C=C, KMAX=KMAX), dict(BW=feed.get("BW", max(KMAX, C)), PF=feed.get("PF", 1), BWR=feed.get("BWR", 1), NP=feed.get("NP", 1))
    work = work or WORK
    vec = os.path.join(work, f"{rid}.vec")
    if files:                                  # the tiles as the workload builder drew them (shapes may be random); otherwise from the spec
        os.makedirs(work, exist_ok=True)
        if not os.path.exists(vec + ".json"):
            json.dump(p51.build_workload(w["spec"], R, C, KMAX, vec), open(vec + ".json", "w"))
        jobs = json.load(open(vec + ".json"))["jobs"]
    else:
        jobs = M.jobs_of(w["spec"])
    T = l0c.tensors_of(jobs, C)
    NB = l0["NB"]
    group = list(range(NB * 3 // 4)) if e["layout"] == "bank_aware" else list(range(NB // 2)) if e["layout"] == "bank_half" else None
    policy = "bank_aware" if e["layout"] == "bank_half" else e["layout"]
    if wo:
        rgroup = list(range(NB * 3 // 4, NB)) if wo["rpl"] == "apart" else list(range(NB // 2, NB)) if wo["rpl"] == "half" else None
        ct = l0c.contract(l0, arr, fd, write=dict(clients=["result writeback", "background writer"], WARB=wo["warb"], WFIX=wo["wfix"], format=wo["fmt"], group=rgroup))
        res = l0c.results_of(jobs, wo["fmt"])
        lay = l0c.layout(T, ct, policy, group=group, results=res, rgroup=rgroup)
        rm = l0c.resmap(lay, res, jobs)
    else:
        assert not any(j.get("src") is not None for j in jobs), "a chained workload needs result writeback"
        ct = l0c.contract(l0, arr, fd)
        lay = l0c.layout(T, ct, policy, group=group)
        res = rm = None
    sch = l0c.schedule(lay, ct)
    assert lay["fits"], (rid, "the operands and results do not fit the L0 under this layout")
    assert not sch["violations"], (rid, sch["violations"][:2])
    bo = bg_opts(wo, l0, lay) if wo else {}
    run["opts"].update(bo)
    run["feed"].update(L0NB=l0["NB"], L0WB=l0["WB"], L0DEPTH=l0["DEPTH"], L0RLAT=l0["RLAT"], L0TP=l0["TP"], L0MAP=l0["MAP"], L0RB=l0["RB"], L0ARB=l0["ARB"], L0ACC=l0["ACC"], L0FIX=l0["FIXED"])
    if wo:
        run["feed"].update(WBK=1, L0WARB=wo["warb"], L0WFIX=wo["wfix"], L0MASKG=wo["maskg"])
        run["opts"].update(resglg=rm["glg"], resg0=rm["g0"], resbf=int(wo["fmt"] == "bf16"))
    run.update(l0=l0, contract=ct, lay=lay, sched=sch, wopts=bo, results=res, resmap=rm, jobs=jobs, nwl=l0c.write_lanes(l0, C) if wo else 0,
               estimate=l0c.estimate(sch, ct))
    run["opts"]["maxcyc"] = 400000
    for k in ("stall",):
        if e.get(k):
            run["opts"][k] = e[k]
    if files:
        sp, ip = os.path.join(work, rid + ".sched"), os.path.join(work, rid + ".l0img")
        l0c.write_files(sch, l0c.image(lay, B3.blocks_of(vec)), sp, ip, l0["WB"])
        run["opts"].update(sched=sp, l0img=ip)
        if wo:
            rp = os.path.join(work, rid + ".resmap")
            l0c.write_resmap(rm, rp)
            run["opts"]["resmap"] = rp
    return run


def model_run(run, cfg=M2):
    feed = {k: v for k, v in run["feed"].items() if k in ("NP", "BW", "PF", "BWR", "TOPO", "DENSE")}
    o = {k: v for k, v in run["opts"].items() if k in ("ldgap", "ldpol", "ldord", "ldskip")}
    l0 = run["l0"]
    wbk = None
    if run["wb"]:
        wbk = dict(F=run.get("F", 4), NWL=run["nwl"], WARB=run["wb"]["warb"], WFIX=run["wb"]["wfix"], rows={t: d["banks"] for t, d in run["resmap"]["tiles"].items()})
    return M.simulate(run["jobs"], run["R"], run["C"], KMAX=run["KMAX"], nc=2 if cfg == M2 else 1, feed=feed, opts=o, l0=dict(l0, NL=l0c.lanes(l0, l0["_bus"])), sched=run["sched"]["beats"],
                      writer=dict(run["wopts"], WB=l0["WB"]), wback=wbk)


# ---------------------------------------------------------------- predictions

def pred_of(run, r, e):
    ii = [(sum(v) / len(v)) if v else None for v in (r["intervals"][0], r["intervals"][1])]
    c = r["counters"]
    d = dict(run_id=run["id"], stage=e["stage"], configuration=e["cfg"], held_out=e["held"], cycles=r["cycles"], interval=ii, compute_starts=[t["compute_start_cycle"] for t in r["tiles"]],
             completions=[t["completion_cycle"] for t in r["tiles"]], l0_bank_reads=c["l0_bank_reads"], l0_bank_conflict_cycles=c["l0_bank_conflicts"], l0_reader_stall_cycles=c["l0_stall"],
             bg_words=c["l0_write_words"], bg_wait_lane_cycles=c["l0_write_wait"], l0_bank_writes=c["l0_bank_writes"], l0_bank_write_write_conflict_cycles=c["l0_bank_ww"])
    if run["wb"]:
        d.update(wbk_words=c["wbk_words"], wbk_lane_wait_cycles=c["wbk_lane_wait"], wbk_rows=c["wbk_rows"], wbk_blocked_cycles=c["wbk_blocked"], wbk_result_path_hold_cycles=c["wbk_hold"], fifo_full_cycles=c["fifo_full"])
    return d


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
    cur.update(what="predictions of the phase-5.2.4a RTL runs (python3 tb/p524a.py predict), committed before the RTL simulation of the stages",
               evidence="CYCLE_SIMULATED (model/aixv2/p522_model.py simulate with the banked L0, the result path, the result writer and the write arbitration)",
               held_out="runs marked held_out use a kind of configuration the model had not been compared with in RTL when it was written: every 32x32 and 64x64 run with writeback, a background writer in the result banks of a "
                        "bank-aware layout with two lanes, a wide irregular bursty writer with round-robin write arbitration on writes-first single-port banks, writes-first single-port banks with acceptance rate 1/2 or "
                        "read latency 2, SPLIT chains on any organisation but the default, a chain with its result regions in their own banks, and a four-lane writer in the result banks of a half / half layout; "
                        "no run with the result regions in half of the banks had been simulated in RTL when its prediction was made",
               development="while the model was written it was compared with RTL on 68 of the 16x16 runs of this plan (resident_k32 and split_k32_stag on b4x64 / b4x64_sp / b8x64_sp variants, split_resident_k32 on b8x32, "
                           "fresh_n12, chain_full, chain_k32); those are not held out",
               added="36 runs were added to the plan after the first 383 had been simulated: the ideal sink on the access variants of the semantics stage (14), the tiles of the chained workloads without the dependency (14), "
                     "and a workload whose result rows end inside a word, N = 13 (8). "
                     "Their predictions were committed before they were simulated; none is held out (their kinds had been compared by then)",
               starvation=dict(STARVE, result="the cycle model makes no progress in 2,000,000 cycles and the RTL bench did not complete a tile in 10 minutes of simulation; not part of the plan"),
               model_sha256_16=hashlib.sha256(open(os.path.join(ROOT, "model/aixv2/p522_model.py"), "rb").read()).hexdigest()[:16])
    json.dump(cur, open(path, "w"), indent=1, sort_keys=True)
    print(f"{len(res)} predictions in {time.time() - t0:.0f} s -> {os.path.relpath(path, ROOT)}")
    return 0


# ---------------------------------------------------------------- RTL runs

def extend(res, work=None):
    work = work or WORK
    p522.WORK = work
    p522.extend(res)
    s, cnt, run = res["summary"], res["cnt"], res["run"]
    s["stall_5_2_3"] = {str(p): {c: cnt.get(f"cls2_p{p}_{c}", 0) for c in CLS2} for p in (0, 1)}
    s["feeder_name"] = "B1"; s["organisation"] = run["org"]; s["layout"] = run["layout"]; s["writeback"] = run["wb"]
    chk = s["consistency"]
    chk["cls2_sum_to_cycles"] = all(sum(s["stall_5_2_3"][str(p)].values()) == cnt["sim_cycles"] for p in (0, 1))
    l0, wo = run["l0"], run["wb"]
    nb, WB = l0["NB"], l0["WB"]
    rd = [cnt[f"l0_bank{b}_reads"] for b in range(nb)]; wr = [cnt[f"l0_bank{b}_writes"] for b in range(nb)]; cf = [cnt[f"l0_bank{b}_conflict_cycles"] for b in range(nb)]
    cyc, sim = s["elapsed_cycles"], cnt["sim_cycles"]
    txn = list(csv.DictReader(io.StringIO(res["txn_text"])))
    s["l0"] = dict(bank_reads=rd, bank_writes=wr, bank_conflict_cycles=cf, read_words=sum(rd), conflict_cycles=sum(cf), read_bytes_per_cycle=sum(rd) * WB / cyc,
                   bank_port_utilization=[(rd[b] + (wr[b] if not l0["TP"] else 0)) * l0["ACC"] / cyc for b in range(nb)], bank_write_port_utilization=[wr[b] * l0["ACC"] / cyc for b in range(nb)],
                   reader_stall_cycles=[cnt["l0_reader0_stall_cycles"], cnt["l0_reader1_stall_cycles"]], reader_slots_mean=[cnt["l0_reader0_slots_sum"] / sim, cnt["l0_reader1_slots_sum"] / sim],
                   reader_slots_max=[cnt["l0_reader0_slots_max"], cnt["l0_reader1_slots_max"]], wait_l0_cycles=[cnt["wait_l0_cycles_p0"], cnt["wait_l0_cycles_p1"]],
                   descriptors=cnt["l0_reader0_descriptors"] + cnt["l0_reader1_descriptors"], image_mismatches=cnt["l0_image_mismatches"],
                   beat_l0_cycles=p51._stats([int(t["l0_cycles"]) for t in txn]), words_per_beat=p51._stats([int(t["l0_words"]) for t in txn]))
    chk["l0_reads_equal_scheduled_words"] = sum(rd) == sum(int(t["l0_words"]) for t in txn)
    chk["l0_descriptors_equal_beats"] = s["l0"]["descriptors"] == len(txn)
    chk["l0_image"] = cnt["l0_image_mismatches"] == 0
    pay_rd = sum(int(t["payload_bytes"]) for t in txn)
    clients = [dict(client="operand reads (feeder)", direction="read", bank_words=sum(rd), physical_bytes=sum(rd) * WB, payload_bytes=pay_rd)]
    if wo:
        pfx = os.path.join(work, f"{run['id']}.{res['cfg']}")
        res["wtx_text"] = open(pfx + ".wtx").read()
        wtx = list(csv.DictReader(io.StringIO(res["wtx_text"])))
        rr = [t for t in wtx if t["client"] == "result"]; bgr = [t for t in wtx if t["client"] == "background"]
        rm = run["resmap"]["tiles"]
        exp_words = sum(d["words"] * len(d["banks"]) for d in rm.values()); exp_pay = sum(d["nbytes"] * len(d["banks"]) for d in rm.values()); exp_rows = sum(len(d["banks"]) for d in rm.values())
        ww = [cnt[f"l0_bank{b}_ww_conflict_cycles"] for b in range(nb)]
        tl = [int(t["completion_cycle"]) - int(t["drain_end_cycle"]) for t in res["tiles"]]
        s["l0"].update(bank_write_write_conflict_cycles=ww)
        s["wb"] = dict(format=wo["fmt"], result_placement=wo["rpl"], result_banks=run["lay"]["results"]["group"], lanes=run["nwl"], physical_write_bytes_per_cycle_max=run["nwl"] * WB,
                       rows=cnt["wbk_rows"], words=cnt["wbk_words"], payload_bytes=cnt["wbk_payload_bytes"], physical_bytes=cnt["wbk_physical_bytes"], lane_wait_cycles=cnt["wbk_lane_wait_cycles"],
                       row_register_busy_cycles=cnt["wbk_busy_cycles"], row_blocked_cycles=cnt["wbk_blocked_cycles"], result_path_hold_cycles=cnt["wbk_result_path_hold_cycles"],
                       fifo_full_cycles=cnt["fifo_full_cycles"], row_wait_lane_cycles_max=cnt["wbk_row_wait_max"],
                       row_cycles_in_writer=p51._stats([int(t["commit_cycle"]) - int(t["first_request_cycle"]) for t in rr]), row_wait_lane_cycles=p51._stats([int(t["wait_lane_cycles"]) for t in rr]),
                       rows_written_in_several_cycles=sum(1 for t in rr if int(t["wait_lane_cycles"]) > 0),
                       payload_bytes_per_cycle=cnt["wbk_payload_bytes"] / cyc, physical_bytes_per_cycle=cnt["wbk_physical_bytes"] / cyc, tile_commit_after_last_drain_cycles=p51._stats(tl),
                       dependency_wait_cycles=[cnt["wait_dependency_cycles_p0"], cnt["wait_dependency_cycles_p1"]], chained_tiles=len(run["resmap"]["deps"]))
        clients.append(dict(client="result writeback", direction="write", bank_words=cnt["wbk_words"], physical_bytes=cnt["wbk_physical_bytes"], payload_bytes=cnt["wbk_payload_bytes"]))
        if wo["bg"]:
            s["bg"] = dict(requested_bytes_per_cycle=run["wopts"]["wrmb"] / 1000, lanes=wo["lanes"], words=cnt["l0_write_words"], physical_bytes=cnt["l0_write_bytes"], payload_bytes=cnt["bg_payload_bytes"],
                           wait_lane_cycles=cnt["l0_write_wait_cycles"], bytes_per_cycle=cnt["l0_write_bytes"] / cyc, word_wait_cycles=p51._stats([int(t["wait_lane_cycles"]) for t in bgr]),
                           banks=("the result banks" if wo["rel"] == "apart" else "all banks"), addresses=wo["mode"], burst=run["wopts"]["wrburst"])
            clients.append(dict(client="background writer", direction="write", bank_words=cnt["l0_write_words"], physical_bytes=cnt["l0_write_bytes"], payload_bytes=cnt["bg_payload_bytes"]))
        chk["wb_words"] = cnt["wbk_words"] == exp_words == sum(int(t["words"]) for t in rr)
        chk["wb_payload"] = cnt["wbk_payload_bytes"] == exp_pay == sum(int(t["payload_bytes"]) for t in rr)
        chk["wb_rows"] = cnt["wbk_rows"] == exp_rows == len(rr)
        chk["bank_writes"] = sum(wr) == cnt["wbk_words"] + cnt["l0_write_words"]
        chk["write_transactions"] = len(wtx) == cnt["write_transactions"] and len(bgr) == cnt["l0_write_words"]
        chk["commit_after_drain"] = all(x >= 3 for x in tl)
    for c in clients:
        c.update(bank_words_per_cycle=c["bank_words"] / cyc, physical_bytes_per_cycle=c["physical_bytes"] / cyc, payload_bytes_per_cycle=c["payload_bytes"] / cyc,
                 fill=(c["payload_bytes"] / c["physical_bytes"]) if c["physical_bytes"] else None)
    rdc = nb * WB / l0["ACC"]
    wrc = (min(nb, 2 * run["nwl"]) * WB / l0["ACC"]) if wo else 0
    tot = sum(c["physical_bytes"] for c in clients)
    s["traffic"] = dict(clients=clients, total_physical_bytes_per_cycle=tot / cyc, total_payload_bytes_per_cycle=sum(c["payload_bytes"] for c in clients) / cyc,
                        read_capacity_bytes_per_cycle=rdc, write_capacity_bytes_per_cycle=wrc, shared_port=not l0["TP"],
                        read_utilization=clients[0]["physical_bytes"] / cyc / rdc, write_utilization=(sum(c["physical_bytes"] for c in clients[1:]) / cyc / wrc) if wrc else 0.0,
                        port_time_utilization=(tot / cyc / rdc) if not l0["TP"] else None)
    s["consistent"] = all(chk.values())
    return res


def config_of(res, versions):
    run = res["run"]
    c = p522.config_of(res, versions)
    l0, lay, wo = run["l0"], run["lay"], run["wb"]
    c.update(reproduce=f"python3 tb/p524a.py bench {run['stage']}", feeder_name="B1", feeder_description=B3.FEEDERS["B1"][1], held_out=run["held"])
    for f in ("tb/p524a.py", "model/aixv2/l0c.py"):
        c["source_sha256_16"][f] = hashlib.sha256(open(os.path.join(ROOT, f), "rb").read()).hexdigest()[:16]
    c["operand_source"] = "banked L0 (rtl/l0), executing the compiler track's operand-load schedule"
    c["l0"] = dict(organisation=run["org"], **{k: v for k, v in l0.items() if not k.startswith("_")}, aggregate_read_bytes_per_cycle=l0["NB"] * l0["WB"] / l0["ACC"], reader_lanes=l0c.lanes(l0, l0["_bus"]))
    c["layout"] = dict(policy=run["layout"], bytes_allocated=lay["bytes_allocated"], payload_bytes=lay["payload_bytes"], utilization=lay["utilization"], words_used=lay["words_used"], share_of_capacity=lay["share_of_capacity"],
                       bank_group=lay["group"], tensors=len([k for k in lay["placements"] if k[0] != "R"]), results=lay["results"])
    c["result_sink"] = "ideal sink (every result row is taken in the cycle it is offered; a tile is complete when its last row is taken)" if not wo else \
                       "result writeback into L0 (rtl/l0/l0_wback.v); a tile is complete when the last word of its last row is written"
    if wo:
        c["writeback"] = dict(options=wo, write_clients=["result writeback (client 0)", "background writer (client 1)"], lanes_per_client=run["nwl"], physical_write_bytes_per_cycle_per_client=run["nwl"] * l0["WB"],
                              write_write_arbitration={0: "result writeback first", 1: "round robin", 2: "background writer first"}[wo["warb"]], fixed_write_lane_wiring=bool(wo["wfix"]),
                              result_format=wo["fmt"], result_space=dict(log2_banks=run["resmap"]["glg"], first_bank=run["resmap"]["g0"]), result_regions=len(run["results"]["regions"]),
                              chained_operand_blocks=len(run["resmap"]["deps"]), result_fifo_rows=run.get("F", 4))
        c["background_writer"] = dict(plusargs=run["wopts"], bytes_per_cycle_requested=run["wopts"].get("wrmb", 0) / 1000) if wo["bg"] else None
        c["files"] = c["files"] + ["write_transactions.csv.gz (one record per result row and per background word)", "result_map.txt (the destinations the result writer was given)"]
    c["memory_contract"] = f"contracts/{contract_name(run)}.json"
    c["simulation_command"] = c["simulation_command"].replace(WORK, "<workdir>")
    c["files"] = c["files"] + ["operand_schedule.txt.gz (the schedule the bench executed)"]
    return c


def contract_name(run):
    wo = run["wb"]
    return f"{run['org']}__{run['R']}x{run['C']}__" + ("sink" if not wo else f"wb{'bf' if wo['fmt'] == 'bf16' else ''}{'_ap' if wo['rpl'] == 'apart' else '_hf' if wo['rpl'] == 'half' else ''}{'_wa' + str(wo['warb']) if wo['warb'] else ''}{'_wfix' if wo['wfix'] else ''}"
                                               f"{'_mg' + str(wo['maskg']) if wo['maskg'] != 1 else ''}")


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
    p51._gz(os.path.join(d, "operand_schedule.txt.gz"), open(run["opts"]["sched"]).read())
    if run["wb"]:
        p51._gz(os.path.join(d, "write_transactions.csv.gz"), res["wtx_text"])
        shutil.copyfile(run["opts"]["resmap"], os.path.join(d, "result_map.txt"))
    s, cnt = res["summary"], res["cnt"]
    with open(os.path.join(d, "stall_breakdown.csv"), "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["kind", "partition_id", "name", "cycles", "share_of_simulated_cycles"])
        sc = cnt["sim_cycles"]
        for p in (0, 1):
            for c in CLS2:
                w.writerow(["primary", p, c, s["stall_5_2_3"][str(p)][c], round(s["stall_5_2_3"][str(p)][c] / sc, 6)])
        for f in p521.FLAGS:
            w.writerow(["overlapping_condition", "", f, cnt[f"flag_{f}"], round(cnt[f"flag_{f}"] / sc, 6)])
        for p in (0, 1):
            for k in ("wait_port_cycles", "wait_source_cycles", "wait_feeder_cycles", "operand_starved_cycles", "frozen_cycles", "wait_l0_cycles") + (("wait_dependency_cycles",) if run["wb"] else ()):
                w.writerow(["overlapping_condition", p, k, cnt[f"{k}_p{p}"], round(cnt[f"{k}_p{p}"] / sc, 6)])
        for b in range(run["l0"]["NB"]):
            for k in ("reads", "writes", "conflict_cycles") + (("ww_conflict_cycles",) if run["wb"] else ()):
                w.writerow(["l0_bank", b, k, cnt[f"l0_bank{b}_{k}"], round(cnt[f"l0_bank{b}_{k}"] / sc, 6)])
        for q in (0, 1):
            w.writerow(["l0_reader", q, "beat_assembly_stall_cycles", cnt[f"l0_reader{q}_stall_cycles"], round(cnt[f"l0_reader{q}_stall_cycles"] / sc, 6)])
        if run["wb"]:
            for k in ("wbk_lane_wait_cycles", "wbk_busy_cycles", "wbk_blocked_cycles", "wbk_result_path_hold_cycles", "fifo_full_cycles"):
                w.writerow(["result_writer", "", k, cnt[k], round(cnt[k] / sc, 6)])
            w.writerow(["background_writer", "", "write_wait_lane_cycles", cnt["l0_write_wait_cycles"], round(cnt["l0_write_wait_cycles"] / sc, 6)])
    return d


def execute(entries, quiet=False, jobs=6, work=None):
    work = work or WORK
    os.makedirs(work, exist_ok=True)
    W = workloads()
    out = []
    runs = [e["_run"] if "_run" in e else prepare(e, W, work=work) for e in entries]
    res, _ = p51.execute(runs, cfgs=[M2], workdir=work, quiet=True, jobs=jobs)
    for r in res:
        if os.path.exists(os.path.join(work, f"{r['run']['id']}.{M2}.txn")) and r["cnt"].get("cycles"):
            extend(r, work)
        else:
            r["summary"]["consistent"] = False
        if not quiet:
            s = r["summary"]
            print(f"{r['run']['id']:60s} {'PASS' if r['ok'] else 'FAIL'}  cycles {s.get('elapsed_cycles', 0):6d}  util {s.get('matrix_utilization', 0):.3f}  consistent {s.get('consistent')}"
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
                       list=[dict(run_id=r["run"]["id"], workload=r["run"]["workload_id"], organisation=r["run"]["org"], layout=r["run"]["layout"], writeback=r["run"]["wb"],
                                  configuration=r["cfg"], held_out=r["run"]["held"], passed=r["ok"], cycles=r["summary"].get("elapsed_cycles")) for r in res]),
                  open(os.path.join(OUT, "stages", st + ".json"), "w"), indent=1)
        print(f"stage {st}: {len(res)} runs in {time.time() - t0:.0f} s, {len(bad)} failing or inconsistent")
        rc |= bool(bad)
    return rc


def contracts():
    """the memory contract of every configuration that is run (with the write side where there is writeback)"""
    W = workloads()
    d = os.path.join(OUT, "contracts")
    if os.path.isdir(d):
        shutil.rmtree(d)
    os.makedirs(d)
    seen = {}
    for e in plan():
        run = prepare(e, W, files=False)
        n = contract_name(run)
        if n not in seen:
            seen[n] = run["contract"]
            json.dump(run["contract"], open(os.path.join(d, n + ".json"), "w"), indent=1, sort_keys=True)
        else:
            assert seen[n] == run["contract"], n
    print(f"{len(seen)} memory contracts -> {os.path.relpath(d, ROOT)}")
    return 0


# ---------------------------------------------------------------- correctness: unit benches, the engine with writeback on every kind of L0, seeded bugs

L0RTL = ["rtl/l0/l0_bank.v", "rtl/l0/l0_banked.v", "rtl/l0/l0_warb.v", "rtl/l0/l0_reader.v"]
WBRTL = ["rtl/l0/l0_bank.v", "rtl/l0/l0_banked.v", "rtl/l0/l0_warb.v", "rtl/l0/l0_wback.v"]
UNIT_L0 = [  # tb/l0/tb_l0.sv with several write clients and lanes
    dict(NWC=2, NWL=4), dict(NWC=2, NWL=4, WARB=1, TP=0, ARB=2), dict(NWC=3, NWL=2, WARB=1, RDW=1, NRC=2), dict(NWC=2, NWL=4, WARB=2, WFIX=1, NB=8, WB=4, TP=0, ARB=1),
    dict(NWC=2, NWL=2, WARB=1, MAP=1, ACC=2, MASKG=4), dict(NWC=1, NWL=4, WFIX=1, TP=0), dict(NWC=4, NWL=1, WARB=1, NB=2, WB=16, MASKG=2, RLAT=2), dict(NWC=2, NWL=8, NB=8, WB=4, FIXED=1, WARB=1),
]
UNIT_WB = [  # tb/l0/tb_wb.sv
    dict(), dict(TP=0, ARB=0), dict(TP=0, ARB=1), dict(TP=0, ARB=2, RLAT=2), dict(NB=8, WB=4, WARB=1), dict(NB=8, WB=8, GLG=1, G0=6, TP=0), dict(NB=8, WB=8, WFIX=1, RDW=1), dict(NB=4, WB=16, MASKG=4, WARB=2, ACC=2),
    dict(NB=4, WB=8, GLG=0, G0=3, TP=0, ARB=2, DEPTH=32768), dict(C=16, NB=4, WB=16, WARB=1, RDW=1), dict(NB=2, WB=16, TP=0, ARB=1, MASKG=2), dict(C=16, NB=8, WB=8, GLG=2, G0=4, WARB=1),
]
WB_ARGS = [dict(seed=1), dict(seed=2, hot=3), dict(seed=3, wrp=14, rdp=14), dict(seed=4, wrp=0, gap=0, rdp=0), dict(seed=5, gap=12, hot=2, wrp=10)]


def unit_build(top, par, mdir, srcs, extra=None):
    cmd = ["verilator"] + B3.VF + [f"-G{k}={v}" for k, v in dict(par, **(extra or {})).items()] + ["--Mdir", mdir, "--top-module", top, f"tb/l0/{top}.sv"] + srcs + ["-o", "sim"]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stdout[-2000:] + r.stderr[-2000:])
    return os.path.join(mdir, "sim")


def reg_entries():
    """8x8 engine runs with result writeback: (workload, L0 kind) -> plan-like entries with their own organisation and a 64 KiB L0"""
    T = p51.tiles
    rnd = lambda full, **kw: dict(dict(count=14, m=[1, 8 if full else 4], k=[1, 16], n=[1, 8], res="fresh"), **kw)
    ch = lambda cnt, m, both, **kw: {"0": [dict(count=cnt, m=m, k=8, n=8, chain=1, pool=3)], **({"1": [dict(count=cnt, m=m, k=8, n=8, chain=1, pool=3)]} if both else {})}
    WL = {"full": T(10, 8, 16, 8, seed=8, pool=3), "n5": T(10, 8, 13, 5, seed=9, pool=3), "split": T(10, 4, 16, 8, full=0, split_both=True, seed=3, pool=3),
          "shared": T(10, 4, 15, 8, full=0, split_both=True, shared=1, seed=3, pool=3), "weight": T(12, 8, 14, 8, res="weight", seed=5, pool=3),
          "irregular": dict(seed=3, kind="wide", segs=[dict(full=1, parts={"0": [rnd(1)]}), dict(full=0, parts={"0": [rnd(0)], "1": [rnd(0, arr=[0, 20])]})]),
          "special": dict(seed=4, kind="special", segs=[dict(full=1, parts={"0": [rnd(1)]})]),
          "chain": dict(seed=11, segs=[dict(full=1, parts=ch(10, 8, False))]), "chain_split": dict(seed=12, segs=[dict(full=0, parts=ch(8, 4, True))]),
          "chain_special": dict(seed=13, kind="special", segs=[dict(full=1, parts=ch(8, 8, False))])}
    o = lambda nb, w8, **kw: B3.org("x", nb, w8, **kw)
    L0S = {  # name -> (organisation, layout, writeback options, extra entry fields)
        "b4x8": (o(4, 2), "padded", wb(), {}), "b4x8_sp": (o(4, 2, TP=0), "padded", wb(), {}), "b4x8_sp_wf": (o(4, 2, TP=0, ARB=1), "padded", wb(), {}),
        "b4x8_sp_alt_r2": (o(4, 2, TP=0, ARB=2, RLAT=2), "padded", wb(), {}), "b8x4": (o(8, 1), "padded", wb(), {}), "b2x16_sp_wf": (o(2, 4, TP=0, ARB=1), "padded", wb(), {}),
        "b8x8_sp_ap": (o(8, 2, TP=0), "bank_aware", wb(rpl="apart"), {}), "b8x8_sp_ap_bg": (o(8, 2, TP=0), "bank_aware", wb(rpl="apart", bg=2, lanes=2, rel="apart"), {}),
        "b4x8_wfix_bg": (o(4, 2), "padded", wb(wfix=1, bg=4, lanes=4), {}), "b4x8_acc2_mg4": (o(4, 2, ACC=2), "padded", wb(maskg=4), {}),
        "b4x8_bg_wa1": (o(4, 2), "padded", wb(bg=8, lanes=4, warb=1, mode="irr", burst=4), {}), "b4x8_sp_alt_bg_wa2": (o(4, 2, TP=0, ARB=2), "padded", wb(bg=2, lanes=2, warb=2), {}),
        "b4x8_blk": (o(4, 2, MAP=1), "padded", wb(), {}), "b4x8_stall": (o(4, 2), "padded", wb(bg=2), dict(stall=1)), "b4x8_rm": (o(4, 2), "row_major", wb(), {}),
    }
    E = []
    for ln, (od, lay, w, ex) in L0S.items():
        for wn in WL:
            chain = wn.startswith("chain")
            if chain and (lay != "padded" and ln != "b8x8_sp_ap") or (chain and ln in ("b4x8_rm",)):
                continue
            if ln == "b4x8_blk" and wn != "full" and not chain and wn not in ("split", "n5"):
                continue
            ww = dict(w, fmt="bf16") if (chain or wn in ("weight", "special")) else w
            E.append(dict(dict(stage="regress", workload=wn, org=ln, orgdef=od, layout=lay, wb=ww, cfg=M2, held=False, cap=65536, id=f"reg_{wn}__{ln}"), **ex))
    W = {wn: dict(R=8, C=8, KMAX=16, spec=sp, opts={}, seed=1, why="regression") for wn, sp in WL.items()}
    return E, W


def regress():
    t0 = time.time()
    tmp = tempfile.mkdtemp(prefix="p524a_")
    rows, bad = [], 0

    def unit(args):
        top, par, srcs, A, extra = args
        exe = unit_build(top, par, tempfile.mkdtemp(prefix="u_", dir=tmp), srcs, extra)
        return [(top, par, a) + B3.unit_run(exe, a) for a in A]

    jobs = [("tb_l0", p, L0RTL, B3.UNIT_ARGS, dict(ND=1500)) for p in UNIT_L0] + [("tb_wb", p, WBRTL, WB_ARGS, dict(NT=300)) for p in UNIT_WB]
    with ThreadPoolExecutor(6) as ex:
        U = [x for L in ex.map(unit, jobs) for x in L]
    ub = [u for u in U if not u[3]]
    for u in ub[:5]:
        print("UNIT FAIL", u[0], u[1], u[2], u[5])
    E, W = reg_entries()
    runs = [prepare(e, W, work=tmp) for e in E]
    res, _ = p51.execute(runs, cfgs=[M2], workdir=tmp, quiet=True)
    for r in res:
        if r["ok"] and r["cnt"].get("cycles"):
            extend(r, tmp)
        else:
            r["summary"]["consistent"] = False
        okc = r["ok"] and r["summary"]["consistent"]
        bad += not okc
        if not okc:
            print("ENGINE FAIL", r["run"]["id"], r["errors"][:2], [k for k, v in r["summary"].get("consistency", {}).items() if not v])
    # the cycle model on the fixed-shape runs of the regression (development comparison, not a prediction)
    mm = 0
    for r, e in zip(res, E):
        if r["ok"] and e["workload"] not in ("irregular", "special") and not e.get("stall"):
            m = model_run(r["run"])
            same = m["cycles"] == r["cnt"]["cycles"] and [t["completion_cycle"] for t in m["tiles"]] == [int(t["completion_cycle"]) for t in r["tiles"]]
            mm += not same
            if not same:
                print("MODEL DIFFERS", r["run"]["id"], m["cycles"], r["cnt"]["cycles"])
    agg = lambda top, k: sum(u[4].get(k, 0) for u in U if u[0] == top)
    rec = dict(unit_l0=dict(bench="tb/l0/tb_l0.sv", parameter_sets=len(UNIT_L0), runs=sum(1 for u in U if u[0] == "tb_l0"), failing=sum(1 for u in ub if u[0] == "tb_l0"), writes=agg("tb_l0", "writes"),
                            write_write_conflict_cycles=agg("tb_l0", "write_write_conflict_cycles"), cycles_with_several_banks_written=agg("tb_l0", "cycles_with_several_banks_written"),
                            max_losses_in_a_row_to_other_write_clients_round_robin=max([u[4].get("max_losses_in_a_row_to_other_write_clients", 0) for u in U if u[0] == "tb_l0" and u[1].get("WARB") == 1] or [0]),
                            max_losses_in_a_row_to_other_write_clients_fixed_priority=max([u[4].get("max_losses_in_a_row_to_other_write_clients", 0) for u in U if u[0] == "tb_l0" and u[1].get("WARB", 0) != 1] or [0]),
                            tests=[dict(parameters=u[1], arguments=u[2], passed=u[3], **u[4]) for u in U if u[0] == "tb_l0"]),
               unit_writer=dict(bench="tb/l0/tb_wb.sv", parameter_sets=len(UNIT_WB), runs=sum(1 for u in U if u[0] == "tb_wb"), failing=sum(1 for u in ub if u[0] == "tb_wb"),
                                **{k: agg("tb_wb", k) for k in ("tiles", "rows", "result_words", "competitor_words", "reads", "same_word_read_write_cycles", "rows_written_in_several_cycles", "row_hold_cycles",
                                                                "rows_presented_before_their_descriptor", "competitor_writes_into_the_row_being_written", "write_write_conflict_cycles", "reads_of_committed_tiles")},
                                tests=[dict(parameters=u[1], arguments=u[2], passed=u[3], **u[4]) for u in U if u[0] == "tb_wb"]),
               engine=dict(bench="tb/mx/tb_mxs.sv, 8x8, KMAX 16, result writeback, 64 KiB L0", runs=len(res), failing=bad, model_compared=sum(1 for r, e in zip(res, E) if r["ok"] and e["workload"] not in ("irregular", "special") and not e.get("stall")),
                           model_differs=mm, tiles=sum(r["cnt"].get("tiles", 0) for r in res), result_rows=sum(r["cnt"].get("wbk_rows", 0) for r in res), result_words=sum(r["cnt"].get("wbk_words", 0) for r in res),
                           rows_written_in_several_cycles=sum(r["summary"].get("wb", {}).get("rows_written_in_several_cycles", 0) for r in res),
                           chained_tiles=sum(r["summary"].get("wb", {}).get("chained_tiles", 0) for r in res), dependency_wait_cycles=sum(sum(r["summary"].get("wb", {}).get("dependency_wait_cycles", [0])) for r in res),
                           background_words=sum(r["cnt"].get("l0_write_words", 0) for r in res), write_write_conflict_cycles=sum(sum(r["summary"]["l0"].get("bank_write_write_conflict_cycles", [0])) for r in res if "l0" in r["summary"]),
                           list=[dict(run=r["run"]["id"], passed=r["ok"], consistent=r["summary"].get("consistent"), cycles=r["cnt"].get("cycles"), tiles=r["cnt"].get("tiles")) for r in res]))
    _record(regress=rec)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"unit L0 {rec['unit_l0']['runs']} runs {rec['unit_l0']['failing']} failing; unit writer {rec['unit_writer']['runs']} runs {rec['unit_writer']['failing']} failing; engine {len(res)} runs {bad} failing, "
          f"model differs on {mm} of {rec['engine']['model_compared']}; {time.time() - t0:.0f} s")
    return 1 if (ub or bad or mm) else 0


def _record(**kw):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "rtl_tests.json")
    cur = json.load(open(path)) if os.path.exists(path) else {}
    cur.update(kw, tools=p51.tool_versions())
    json.dump(cur, open(path, "w"), indent=1)


MUTANTS = [  # (file, old, new, what, expected: "detected" | "silent")
    ("rtl/l0/l0_banked.v", "if (!wwant) begin wwant = 1'b1; wx = x; end else wother = 1'b1;", "begin wwant = 1'b1; wx = x; end", "the last write lane that asks wins, and the lane granted is not the one whose data is written", "detected"),
    ("rtl/l0/l0_banked.v", "          if (wwant) begin wr_ready[wx] = 1'b1; b_wr[b] = 1'b1; b_wsel[b] = 1'b1; end\n        end else if (hit && wwant) begin",
     "          if (wwant) begin wr_ready[wx] = 1'b1; wr_ready[x] = 1'b1; b_wr[b] = 1'b1; b_wsel[b] = 1'b1; end\n        end else if (hit && wwant) begin", "a second write lane is granted without being written", "detected"),
    ("rtl/l0/l0_banked.v", ".waddr(idx_of(wr_addr[b_wx[gb]*AWD +: AWD])),", ".waddr(idx_of(wr_addr[AWD-1:0])),", "every bank writes at the address of write lane 0", "detected"),
    ("rtl/l0/l0_banked.v", ".wmask(wr_mask[b_wx[gb]*MKW +: MKW]));", ".wmask(wr_mask[MKW-1:0]));", "every bank writes with the mask of write lane 0", "detected"),
    ("rtl/l0/l0_banked.v", "if (b_wr[b]) begin b_wx[b] = wx; wrr_n[b] = (wx / NWL + 1) % NWC; b_wwc[b] = wother; end", "if (b_wr[b]) begin b_wx[b] = wx; wrr_n[b] = wrr[b]; b_wwc[b] = wother; end",
     "the round-robin pointer of the write clients never moves (fairness)", "detected"),
    ("rtl/l0/l0_banked.v", "(WFIX == 0 || (b % NWL) == l)", "1'b1", "fixed write-lane wiring not enforced (the benches only send requests the wiring allows: must NOT fail)", "silent"),
    ("rtl/l0/l0_wback.v", "assign r_ready = (qc[r_part] != 0) && (!v || all_done);", "assign r_ready = (!v || all_done);", "a row is taken before its destination descriptor exists", "detected"),
    ("rtl/l0/l0_wback.v", "assign r_ready = (qc[r_part] != 0) && (!v || all_done);", "assign r_ready = (qc[r_part] != 0) && (!v || (pend & w_grant) != {NWL{1'b0}});", "the next row is taken when any word of the row is granted: words are lost", "detected"),
    ("rtl/l0/l0_wback.v", "pend <= pend & ~w_grant;", "pend <= pend;", "a granted word stays pending and is written again", "detected"),
    ("rtl/l0/l0_wback.v", "assign c_valid = v && last && all_done;", "assign c_valid = v && last && (pend & w_grant) != {NWL{1'b0}};", "the tile is reported committed when the first word of its last row is granted", "detected"),
    ("rtl/l0/l0_wback.v", "run[r_part] <= a + hs; first[r_part] <= r_last;", "run[r_part] <= a + hs; first[r_part] <= 1'b0;", "the next tile's rows continue at the previous tile's addresses", "detected"),
    ("rtl/l0/l0_wback.v", "run[r_part] <= a + hs;", "run[0] <= a + hs;", "the row address of partition 1 is kept in partition 0's register", "detected"),
    ("rtl/l0/l0_wback.v", "assign w_mask[gl*MKW + gm] = ((gl*WB + gm*MASKG) < nby);", "assign w_mask[gl*MKW + gm] = 1'b1;", "bytes above the row are written (no byte mask)", "detected"),
    ("rtl/l0/l0_wback.v", "for (j = 0; j < NWL; j = j + 1) lanes[j] = (j * WB < hn);", "for (j = 0; j < NWL; j = j + 1) lanes[j] = 1'b1;", "every lane is written whatever the row's length", "detected"),
    ("rtl/l0/l0_wback.v", "if (cfg_bf16[r_part]) begin for (j = 0; j < C; j = j + 1) packed_[j*16 +: 16] = r_data[j*32 +: 16]; end", "if (cfg_bf16[0]) begin for (j = 0; j < C; j = j + 1) packed_[j*16 +: 16] = r_data[j*32 +: 16]; end",
     "the result format of partition 0 is used for both partitions (the benches set both alike in the engine runs; the unit bench sets them independently)", "detected"),
    ("rtl/l0/l0_wback.v", "((u >> cfg_glg) * NB) + cfg_g0 + (u & ~({AWD{1'b1}} << cfg_glg));", "((u >> cfg_glg) * NB) + (u & ~({AWD{1'b1}} << cfg_glg));", "the first bank of the result group is ignored", "detected"),
    ("rtl/l0/l0_wback.v", "if (take && r_last && r_part == p) qr[p]", "if (take && r_part == p) qr[p]", "the destination descriptor is dropped after the first row of a tile", "detected"),
]


def mutants():
    t0 = time.time()
    for fn, old, new, what, exp in MUTANTS:
        assert open(os.path.join(ROOT, fn)).read().count(old) == 1, (fn, old[:60])
    tmp = tempfile.mkdtemp(prefix="p524am_")
    E, W = reg_entries()
    pick = [e for e in E if e["id"] in ("reg_split__b4x8_bg_wa1", "reg_n5__b8x8_sp_ap_bg", "reg_chain_split__b4x8_sp_wf", "reg_irregular__b4x8_wfix_bg", "reg_shared__b4x8_sp_alt_bg_wa2", "reg_chain__b8x8_sp_ap")]
    assert len(pick) == 6
    runs = [prepare(e, W, work=tmp) for e in pick]

    def one(i):
        fn, old, new, what, exp = MUTANTS[i]
        src = os.path.join(tmp, f"m{i}_" + os.path.basename(fn))
        open(src, "w").write(open(os.path.join(ROOT, fn)).read().replace(old, new))
        hits = []
        try:
            for top, PS, base, A, extra in (("tb_l0", [UNIT_L0[1], UNIT_L0[2], UNIT_L0[3]], L0RTL, B3.UNIT_ARGS[:3], dict(ND=600)), ("tb_wb", [UNIT_WB[0], UNIT_WB[5], UNIT_WB[7], UNIT_WB[3]], WBRTL, WB_ARGS, dict(NT=200))):
                srcs = [src if s_ == fn else s_ for s_ in base]
                if src not in srcs:
                    continue
                for par in PS:
                    exe = unit_build(top, par, tempfile.mkdtemp(prefix=f"mu{i}_", dir=tmp), srcs, extra)
                    for a in A:
                        ok, cnt, errs = B3.unit_run(exe, a)
                        if not ok:
                            hits.append(f"{top}: {errs[0][:110] if errs else 'FAIL'}")
                            break
                    if hits:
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
                    cmd = ["verilator"] + p51.VFLAGS + ["-DMXS"] + [f"-G{k}={v}" for k, v in par.items()] + ["--Mdir", mdir, "--top-module", "tb_mxs"] + srcs + ["-o", "sim"]
                    rb = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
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
        good = (det == (exp == "detected")) and not (hits and hits[0].startswith("BUILD ERROR"))
        ok_all &= good
        line = f"{os.path.basename(fn)}: {what}: " + (f"detected ({hits[0]})" if det else ("not detected" if not hits else hits[0])) + ("" if good else "   <-- UNEXPECTED")
        out.append(line); print(line[:260])
    _record(mutants=dict(results=out, all_as_expected=ok_all, seeded=len(MUTANTS), detected=sum("detected (" in l for l in out),
                         benches="tb/l0/tb_l0.sv, tb/l0/tb_wb.sv, then six 8x8 engine runs with result writeback"))
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"{len(MUTANTS)} seeded bugs, as expected: {ok_all}; {time.time() - t0:.0f} s")
    return 0 if ok_all else 1


def verify():
    """the ideal-sink runs of this phase that phase 5.2.3 also ran: same cycles and same compute starts"""
    ref = {}
    d3 = os.path.join(ROOT, "results", "phase5_2_3", "workloads")
    for st in os.listdir(d3):
        for rid in os.listdir(os.path.join(d3, st)):
            p = os.path.join(d3, st, rid, M2, "summary.json")
            if os.path.exists(p):
                ref[rid] = (json.load(open(p))["elapsed_cycles"], [r["compute_start_cycle"] for r in csv.DictReader(open(os.path.join(d3, st, rid, M2, "tile_metrics.csv")))])
    rows, bad = [], 0
    for e in plan():
        if e["wb"] is None:
            old = f"{e['workload']}__B1__{e['org']}__{e['layout']}"
            p = os.path.join(run_dir(dict(stage=e["stage"], id=run_id(e)), M2))
            if old in ref and os.path.exists(os.path.join(p, "summary.json")):
                cyc = json.load(open(os.path.join(p, "summary.json")))["elapsed_cycles"]
                cs = [r["compute_start_cycle"] for r in csv.DictReader(open(os.path.join(p, "tile_metrics.csv")))]
                same = (cyc, cs) == ref[old]
                bad += not same
                rows.append(dict(run=run_id(e), phase5_2_3_run=old, cycles=cyc, phase5_2_3_cycles=ref[old][0], equal=same))
    print(f"{len(rows)} ideal-sink runs compared with phase 5.2.3, {bad} differ")
    json.dump(dict(what="ideal-sink runs of phase 5.2.4a against the phase-5.2.3 runs of the same workload, organisation and layout (the bench, the L0 write side and the workload builder changed in between): "
                        "total cycles and every tile's compute start", runs=len(rows), equal=len(rows) - bad, rows=rows, command="python3 tb/p524a.py verify", tool=p51.tool_versions()["simulator"]),
              open(os.path.join(OUT, "baseline_reproduction.json"), "w"), indent=1)
    return 1 if bad or not rows else 0


def earlier():
    """phases 5.1 to 5.2.3 on the current bench, RTL and model: their own regressions and reproductions, re-run"""
    E = ["results/phase5_1", "results/phase5_2_1", "results/phase5_2_2", "results/phase5_2_3"]
    dirty = subprocess.run(["git", "status", "--porcelain"] + E, cwd=ROOT, capture_output=True, text=True).stdout.strip()
    cmds = [("phase 5.1: engine regression (baseline, overlap and streaming engines)", ["tb/p51.py", "regress"]), ("phase 5.2.2: the default feeder against the phase-5.2.1 runs", ["tb/p522.py", "verify"]),
            ("phase 5.2.2: feeder regression", ["tb/p522.py", "regress"]), ("phase 5.2.3: L0 unit bench and the engine on every kind of L0", ["tb/p523.py", "regress"]), ("phase 5.2.3: seeded bugs in rtl/l0", ["tb/p523.py", "mutants"])]
    out = []
    for what, c in cmds:
        r = subprocess.run([sys.executable] + c, cwd=ROOT, capture_output=True, text=True)
        lines = [l for l in r.stdout.splitlines() if l.strip()]
        out.append(dict(what=what, command="python3 " + " ".join(c), exit_code=r.returncode, last_line=lines[-1] if lines else ""))
        print(f"{what}: rc {r.returncode}: {out[-1]['last_line'][:160]}", flush=True)
    changed = [l[3:] for l in subprocess.run(["git", "status", "--porcelain"] + E, cwd=ROOT, capture_output=True, text=True).stdout.splitlines() if l.startswith(" M")]
    if not dirty and changed:                  # the earlier phases' records stay as committed with their phases
        subprocess.run(["git", "checkout", "--"] + changed, cwd=ROOT)
    json.dump(dict(what="the regressions and reproductions of phases 5.1 to 5.2.3, re-run on the bench, RTL and model as changed by phase 5.2.4a (the L0 write side, the result writer hook, the workload builder)",
                   all_pass=all(o["exit_code"] == 0 for o in out), checks=out, records_rewritten_by_the_commands_and_restored=changed if not dirty else [], command="python3 tb/p524a.py earlier",
                   tools=p51.tool_versions()), open(os.path.join(OUT, "earlier_phases.json"), "w"), indent=1)
    return 0 if all(o["exit_code"] == 0 for o in out) else 1


def smoke():
    tmp = tempfile.mkdtemp(prefix="p524as_")
    exe = unit_build("tb_wb", UNIT_WB[5], os.path.join(tmp, "u"), WBRTL, dict(NT=120))
    ok, cnt, errs = B3.unit_run(exe, dict(seed=2, hot=3))
    exe = unit_build("tb_l0", UNIT_L0[1], os.path.join(tmp, "v"), L0RTL, dict(ND=400))
    ok2, cnt2, errs2 = B3.unit_run(exe, dict(seed=3, wrp=15, bpp=5))
    E, W = reg_entries()
    pick = [e for e in E if e["id"] in ("reg_split__b4x8_bg_wa1", "reg_chain_split__b4x8_sp_wf", "reg_irregular__b8x8_sp_ap_bg", "reg_special__b4x8_sp")]
    res = execute([dict(e, _run=prepare(e, W, work=tmp)) for e in pick], quiet=True, work=tmp)
    bad = [r["run"]["id"] for r in res if not r["ok"] or not r["summary"].get("consistent")]
    print(f"result-writer unit bench {'PASS' if ok else 'FAIL'} ({cnt.get('rows')} rows), L0 unit bench with two write clients {'PASS' if ok2 else 'FAIL'} ({cnt2.get('writes')} writes); "
          f"engine with result writeback: {len(res)} runs, {len(bad)} failing {bad}")
    shutil.rmtree(tmp, ignore_errors=True)
    return 1 if (bad or not ok or not ok2) else 0


def dev(args):
    """development aid: RTL against the model on chosen plan entries (python3 tb/p524a.py dev <substring> ...)"""
    P = [e for e in plan() if all(a in run_id(e) for a in args) and not e["held"]]
    W = workloads()
    runs = [prepare(e, W) for e in P]
    res, _ = p51.execute(runs, cfgs=[M2], workdir=WORK, quiet=True)
    for r in res:
        run = r["run"]
        m = model_run(run)
        ev = [e for e in r["events"] if e["event"] == "complete"]
        rt = {int(e["tile"]): int(e["cycle"]) for e in ev}
        mt = {t["tile_id"]: t["completion_cycle"] for t in m["tiles"]}
        diff = [(t, rt.get(t), mt[t]) for t in sorted(mt) if rt.get(t) != mt[t]]
        c = r["cnt"]
        print(f"{run['id']:60s} {'PASS' if r['ok'] else 'FAIL'} rtl {c.get('cycles')} model {m['cycles']} tiles-differ {len(diff)} {diff[:3]} wbk_words {c.get('wbk_words')}/{m['counters'].get('wbk_words')} "
              f"wait {c.get('wbk_lane_wait_cycles')}/{m['counters'].get('wbk_lane_wait')} bg {c.get('l0_write_words')}/{m['counters'].get('l0_write_words')} {r['errors'][:2]}")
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
