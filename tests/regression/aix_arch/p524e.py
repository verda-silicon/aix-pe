#!/usr/bin/env python3
"""Phase 5.2.4e harness: hierarchical design space exploration of the concurrent L0 memory traffic (docs/58).

    python3 tb/p524e.py space               the parameter space and its size                         -> dse_config.yaml
    python3 tb/p524e.py screen              stage 1: analytical screening                            -> analytical_screening.csv.gz
    python3 tb/p524e.py explore             stage 2: cycle-model exploration (sensitivity, pairwise
                                            interactions, reduced factorial, refinement, robustness) -> cycle_dse_results.csv.gz, pareto_frontier.csv
    python3 tb/p524e.py select              the RTL validation set with its predictions              -> rtl_selection.json (committed BEFORE the RTL runs)
    python3 tb/p524e.py validate            stage 3: RTL simulation of the selection                 -> workloads/, rtl_validation.csv
    python3 tb/p524e.py regress | mutants | earlier | smoke
    python3 tb/p524e.py dev <filter>        RTL against the model on configurations by id substring

A configuration = an architecture point (L0 organisation, DMA rate and ingress buffer, vector width, result FIFO depth,
read and write arbitration, placement of the vector regions, converter arbitration, DMA schedule policy) and a scenario
(workload, vector traffic and its arrival pattern, DMA link pattern). All clients are active together: the operand
feeder, the result writer, the DMA (phase 5.2.4b schedules) and the synthetic vector-unit client (phase 5.2.4d).
Evidence classes: ANALYTICAL (screen), CYCLE_SIMULATED (explore), RTL_SIMULATED (validate).
"""
from __future__ import annotations

import csv, gzip, hashlib, io, itertools, json, math, os, shutil, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(__file__))
import p51, p521, p522, p523 as B3, p524a as B4, p524b as B5, p524c as B6, p524d as B7  # noqa: E402
from model.aixv2 import p522_model as M, l0c, l0s  # noqa: E402

OUT = os.path.join(ROOT, "results", "phase5_2_4e")
WORK = os.path.join(ROOT, "tb", "p524e_work")
M2 = p522.M2
ORGS = dict(B5.ORGS)
# ---------------------------------------------------------------- the parameter space (the review's P0 and P1)
SPACE = dict(
    org=["b4x64", "b8x64"],                                  # L0 organisation, 1R1W, 256 KiB at the target
    rate=[64, 128, 192, 256],                                # DMA ingress, bytes per cycle at the target
    vl=[1, 2, 4],                                            # synthetic vector width in L0 words per step = 16, 32, 64 FP32 lane-equivalents
    F=[2, 4, 8, 16, 32],                                     # result FIFO rows
    buf=[256, 512, 1024, 2048, 4096, 8192, 16384],           # DMA ingress buffer, bytes at the target
    rarb=[1, 0, 3],                                          # read arbitration: feeder first, alternating, bounded priority
    warb=[0, 1, 3],                                          # write arbitration: result first, round robin, FIFO-aware
    place=["inter", "group"],                                # vector regions interleaved over all banks / in the upper half of the banks
    cv=["shared", "sticky"],                                 # converter arbitration: alternating (baseline), staying
    sched=["double", "reactive", "prefetch"],                # DMA schedule: double-buffered, reactive, prefetch three rounds deep
)
NAMES = dict(rarb={1: "feeder first", 0: "alternating", 3: "bounded priority", 2: "vector unit first"}, warb={0: "result first", 1: "round robin", 3: "FIFO-aware", 4: "priority levels"},
             place={"inter": "interleaved over all banks", "group": "upper half of the banks"}, cv={"shared": "alternating", "sticky": "staying"},
             sched={"double": "double-buffered (two rounds of slots, early release)", "reactive": "reactive (one round of slots, released at last use)", "prefetch": "prefetch (three rounds of slots, early release)"})
BASE = dict(org="b4x64", rate=128, vl=2, F=4, buf=1024, rarb=0, warb=0, place="inter", cv="shared", sched="double")      # the validated defaults of phases 5.2.3 to 5.2.4d
SCHED = {"double": B5.sch("compiler"), "reactive": B5.sch("naive"), "prefetch": None}
GARR = ["cont", "periodic", "bursty", "irregular"]


def arch(**kw):
    a = dict(BASE); a.update(kw)
    return a


WPOL = {  # phase 5.2.4e.1 (docs/59): named write policies -> (WARB, priority levels of result writer / DMA / critical vector operation / independent vector operation)
    "W0": (0, None), "W1": (4, dict(rw=0, dm=2, gc=1, gi=1)), "W2": (4, dict(rw=0, dm=2, gc=1, gi=3)), "W3": (4, dict(rw=0, dm=2, gc=1, gi=3)), "RR": (1, None), "FA": (3, None),
    "W0L": (4, dict(rw=0, dm=1, gc=2, gi=2)),      # W0 expressed with priority levels (must equal W0)
}


def aname(a):
    x = (f"{a['org']}_d{a['rate']}_q{a['buf']}_v{a['vl']}_f{a['F']}_ra{a['rarb']}_wa{a['warb']}_{a['place'][0]}_{a['cv'][:2]}_{a['sched'][:2]}")
    if a["warb"] == 4:
        w = a["wpri"]
        x += f"_p{w['rw']}{w['dm']}{w['gc']}{w['gi']}" + (f"n{a['wbnd']}" if a.get("wbnd") else "")
    if a.get("link"):
        k = a["link"]
        x += f"_L{k['mode']}w{k['pw']}" + (f"o{k['on']}p{k['per']}" if k["mode"] == 2 else f"b{k['burst']}o{k['on']}p{k['per']}u{k['uq']}c{k['cl']}" if k["mode"] == 3 else "")
    return x


def link(mode, pw, on=16, per=64, burst=None, uq=4096, cl=0):
    """a physical refill interface (phase 5.2.4e.1), bytes at the target: mode 1 steady ready / valid of width pw; 2 the same, available `on` of every `per` cycles;
    3 an upstream that produces `burst` bytes per cycle during `on` of every `per` cycles into a queue of `uq` bytes and sends on credits returned after `cl` cycles.
    The ingress buffer is the architecture's `buf`."""
    return dict(mode=mode, pw=pw, on=on, per=per, burst=burst if burst is not None else pw, uq=uq, cl=cl)


def link_rates(a):
    """bytes per cycle at the target: what the upstream produces on average, the physical width, what the DMA lanes can write"""
    k = a["link"]
    off = k["pw"] if k["mode"] == 1 else k["pw"] * k["on"] / k["per"] if k["mode"] == 2 else k["burst"] * k["on"] / k["per"]
    return dict(average_offered=off, physical_width=k["pw"], dma_write=max(1, min(4, math.ceil(a["rate"] / 64))) * 64)


def wpol(name, wbnd=None, **kw):
    """an architecture with a named write policy; W3 has a wait bound (16 cycles unless given)"""
    wa, pr = WPOL[name]
    a = arch(**kw)
    a["warb"] = wa
    if wa == 4:
        a["wpri"] = dict(pr); a["wbnd"] = (16 if wbnd is None else wbnd) if name == "W3" else (wbnd or 0)
    return a


# ---------------------------------------------------------------- scenarios: workload x vector traffic x arrival patterns
def workloads():
    W = B5.workloads()
    T = p51.tiles
    mk = lambda R, C, **kw: dict(R=R, C=C, KMAX=128, opts={}, seed=1, **kw)
    both = lambda g: {"0": [dict(g)], "1": [dict(g)]}
    W["split_shared"] = mk(16, 16, spec=T(32, 8, 32, 16, full=0, split_both=True, shared=1, seed=81), why="SPLIT 8 x 32 x 16, both partitions on one weight block per round, new activations per tile", scenario="shared weights")
    W["mixed"] = mk(16, 16, spec=dict(seed=82, segs=[dict(full=1, parts={"0": [dict(count=10, m=16, k=32, n=16, res="weight"), dict(count=8, m=16, k=32, n=16), dict(count=10, m=16, k=32, n=16, res="act"),
                                                                           dict(count=8, m=16, k=24, n=16), dict(count=10, m=16, k=32, n=16, res="weight")]})]),
                     why="FULL: resident weights, fresh operands, resident activations, fresh operands with a shorter K, resident weights, in turn", scenario="mixed residency")
    W["asym"] = mk(16, 16, spec=dict(seed=83, segs=[dict(full=0, parts={"0": [dict(count=14, m=8, k=32, n=16), dict(count=12, m=5, k=24, n=12, res="weight")],
                                                                         "1": [dict(count=18, m=7, k=20, n=16, res="weight"), dict(count=10, m=8, k=32, n=9)]})]),
                    why="SPLIT with different and changing tile shapes and residency per partition", scenario="irregular, asymmetric partitions")
    W["t64_split_shared"] = mk(64, 64, spec=T(12, 32, 128, 64, full=0, split_both=True, shared=1, seed=84), why="64x64 target: SPLIT 32 x 128 x 64 on shared weight blocks", scenario="shared weights")
    return W


# name -> (workload, vector traffic kind, arrival, DMA link bursty, what the review asks to be covered)
SCEN = {
    "full_fresh": ("fresh", "none", "cont", 0, "FULL fresh operands; concurrent DMA refill and result writeback"),
    "full_resident": ("resident", "none", "cont", 0, "FULL resident weights"),
    "split_fresh": ("split_fresh", "none", "cont", 0, "independent SPLIT, fresh operands"),
    "split_shared": ("split_shared", "none", "cont", 0, "shared-weight SPLIT"),
    "fresh_reads": ("fresh", "map", "cont", 0, "matrix feeder and independent vector reads (and writes), sustained multi-client contention"),
    "resident_stores": ("resident", "fill", "cont", 0, "continuous vector stores"),
    "resident_post": ("resident", "post", "cont", 0, "unary post-processing of every result"),
    "fresh_post2": ("fresh", "post2", "cont", 0, "binary post-processing of every result"),
    "split_post": ("split_fresh", "post", "cont", 0, "unary post-processing, SPLIT"),
    "chain_mvm": ("chain_fresh", "chain", "cont", 0, "matrix, vector, matrix dependency chains with weights from the DMA"),
    "asym_irregular": ("asym", "red", "irregular", 0, "irregular and asymmetric partitions, irregular vector reductions"),
    "mixed_bursty": ("mixed", "bin", "bursty", 1, "mixed residency, bursty binary vector operations, bursty DMA link"),
}
TSCEN = {  # the same at the 64x64 target (fewer: target-scale runs are for the selected points)
    "t_full_fresh": ("t64_fresh", "none", "cont", 0), "t_full_resident": ("t64_resident", "none", "cont", 0), "t_split_fresh": ("t64_split_fresh", "none", "cont", 0), "t_split_shared": ("t64_split_shared", "none", "cont", 0),
    "t_fresh_reads": ("t64_fresh", "map", "cont", 0), "t_resident_post": ("t64_resident", "post", "cont", 0), "t_fresh_post2": ("t64_fresh", "post2", "cont", 0), "t_split_post": ("t64_split_fresh", "post", "cont", 0),
    "t_chain_mvm": ("t64_chain_res", "chain", "cont", 0), "t_resident_stores": ("t64_resident", "fill", "cont", 0),
}


def scen(name, **over):
    wl, gk, ga, burst = (SCEN.get(name) or TSCEN[name])[:4]
    s = dict(name=name, workload=wl, gkind=gk, garr=ga, burst=burst)
    s.update(over)
    return s


def sname(s):
    d = SCEN.get(s["name"]) or TSCEN[s["name"]]
    x = s["name"]
    if s["gkind"] != d[1]:
        x += "+" + s["gkind"]
    if s["garr"] != d[2]:
        x += "+" + s["garr"]
    if s["burst"] != d[3]:
        x += "+lb" + str(s["burst"])
    if s.get("crit", "auto") != "auto":
        x += "+crit_" + s["crit"]
    return x


def cid(a, s):
    return sname(s) + "__" + aname(a)


# ---------------------------------------------------------------- the operation list (as phase 5.2.4d, with placement and arrival patterns)
def _lcg(x):
    return (x * 1103515245 + 12345) & 0x7FFFFFFF


def gvu_ops(run, a, s, order=None, tref=None):
    l0, rm, jobs = run["l0"], run["resmap"], run["jobs"]
    NB, WB = l0["NB"], l0["WB"]
    lo, hi = B7.free_words(run)
    idg = int(math.log2(NB))
    row0, rows = lo // NB, (hi - lo) // NB
    if a["place"] == "group":                      # the vector regions in the upper half of the banks only: logical word u -> row u / (NB/2), bank NB/2 + u mod (NB/2)
        vg = (idg - 1, NB // 2)
    else:
        vg = (idg, 0)
    vper = 1 << vg[0]
    vlo, vhi = row0 * vper, (row0 + rows) * vper     # logical words of the vector space
    al = lambda x: -(-x // vper) * vper
    bank = lambda u, g: B7._phys(u, g[0], g[1], NB) % NB
    tw = max(math.ceil(j["m"] * j["n"] * 4 / WB) for j in jobs)
    ops, need = [], {}

    def op(kind, words, s0=0, s1=0, d=0, gs=None, g1=None, gd=None, pre=-1, tile=-1, at=0):
        gs, g1, gd = gs or vg, g1 or vg, gd or vg
        code = B7.OPS[kind][0]
        hint = s.get("crit", "auto")                 # the criticality hint: an operation somebody waits for (a result region's release, a chained consumer) is critical; "none" / "all" are wrong hints on purpose
        o = dict(kind=kind, op=code, rd0=bool(code & 1), rd1=bool(code & 2), wr=bool(code & 4), words=words, s0=s0, s1=s1, d=d, glg=[gs[0], g1[0], gd[0]], g0=[gs[1], g1[1], gd[1]], pre=pre, at=at, tile=tile,
                 crit=int(hint == "all" or (hint == "auto" and pre >= 0)))
        o["sb"] = [[bank(s0 + i, gs) for i in range(words)], [bank(s1 + i, g1) for i in range(words)]]
        o["db"] = [bank(d + i, gd) for i in range(words)]
        ops.append(o)
        return len(ops) - 1

    k = s["gkind"]
    if k in ("map", "bin", "red", "fill", "mix"):
        gw = min(al(tw), ((vhi - vlo) // 3 // vper) * vper)
        assert gw >= 2 * vper, (run["id"], "no room for the vector regions", lo, hi)
        s0, s1, d = vlo, vlo + gw, vlo + 2 * gw
        kinds = ("map", "bin", "red", "fill") if k == "mix" else (k,)
        if s["garr"] == "cont":
            for kk in kinds:
                op(kk, gw, s0, s1, d)
            return dict(ops=ops, loop=1, need=need, regions=dict(source0=[s0, gw], source1=[s1, gw], destination=[d, gw], space=vg), words_per_operation=gw)
        # arrivals: operations that may start not before a cycle; the same mean rate (half the unobstructed rate) for the three patterns
        code, nr, nw, _ = B7.OPS[kinds[0]]
        t_op = math.ceil(gw / a["vl"]) * max(nr, 1) + 8
        per = 2 * t_op
        n = max(2, int(0.8 * tref / per))
        x = 12345 + 7 * len(jobs)
        at = 0
        for i in range(n):
            if s["garr"] == "periodic":
                at = i * per
            elif s["garr"] == "bursty":            # four operations at once, then nothing for four periods
                at = (i // 4) * 4 * per
            else:                                    # irregular: gaps between 0 and two periods
                x = _lcg(x); at = at + (x >> 8) % (2 * per + 1) if i else 0
            op(kinds[i % len(kinds)], gw, s0, s1, d, at=at)
        return dict(ops=ops, loop=0, need=need, regions=dict(source0=[s0, gw], source1=[s1, gw], destination=[d, gw], space=vg), words_per_operation=gw, period=per)
    T = rm["tiles"]
    gr = (rm["glg"], rm["g0"])
    span = lambda t: (T[t]["stride"] * (len(T[t]["banks"]) - 1) + T[t]["words"])
    order = order if order is not None else sorted(T)
    if k in ("post", "post2"):
        mx = al(max(span(t) for t in T))
        vec = vlo if k == "post2" else None
        d0 = vlo + (mx if k == "post2" else 0)
        nsl = min(2, (vhi - d0) // mx)
        assert nsl >= 1, (run["id"], "no room for the vector regions", lo, hi, mx)
        last = {}
        for i, t in enumerate(order):
            last[t] = op("bin" if k == "post2" else "map", span(t), T[t]["base"], vec or 0, d0 + (i % nsl) * mx, gs=gr, pre=t, tile=t)
        users = {}
        for j in jobs:
            reg = T[j["tile"]]["region"]
            if reg in users:
                need[j["tile"]] = last[users[reg]]
            users[reg] = j["tile"]
        return dict(ops=ops, loop=0, need=need, regions=dict(destination_slots=[[d0 + i * mx, mx] for i in range(nsl)], space=vg, **({"resident_vector": [vec, mx]} if vec is not None else {})), words_per_operation=mx)
    if k == "chain":
        cons = {j["src"]: j["tile"] for j in jobs if j.get("src") is not None}
        for t in order:
            if t in cons:
                need[cons[t]] = op("move", span(t), T[t]["base"], 0, T[t]["base"], gs=gr, gd=gr, pre=t, tile=t)
        assert ops, (run["id"], "no chained tile")
        return dict(ops=ops, loop=0, need=need, regions=dict(in_place="the result regions of the chained tiles"), words_per_operation=max(o["words"] for o in ops))
    raise ValueError(k)


# ---------------------------------------------------------------- one configuration -> a run for the bench and the model
_REF, _REF_LOCK = {}, threading.Lock()


def prepare(a, s, W=None, files=True, work=None, rid=None, held=False, stage="dse"):
    W = W or workloads()
    work = work or WORK
    pol = SCHED[a["sched"]]
    if pol is None:                          # three rounds of slots: only the number of partitions is needed, not the shapes
        nparts = max(len(sg["parts"]) for sg in W[s["workload"]]["spec"]["segs"])
        pol = B5.sch("compiler", slots=3 * 2 * nparts)
    e5 = dict(stage=stage, workload=s["workload"], org=a["org"], orgdef=a.get("orgdef") or ORGS[a["org"]], sched=pol, rate=a["rate"], lanes=None, warm=False, cap=a["buf"], cfg=M2, held=held, id=rid or cid(a, s))
    if a.get("l0cap"):
        e5["l0cap"] = a["l0cap"]
    if a.get("stall"):
        e5["stall"] = a["stall"]
    run = B5.prepare(e5, W, files=files, work=work)
    ncb, carb = B6.CV[a["cv"]][:2]
    run.update(F=a["F"], cv=a["cv"], arch=dict(a), scen=dict(s), wb=dict(run["wb"], warb=a["warb"]), gv=dict(kind=s["gkind"], vl=a["vl"], gap=0, rarb=a["rarb"]), gvu=None, held=held)
    if a["warb"]:
        run["feed"]["L0WARB"] = a["warb"]
    if a["warb"] == 4:
        w = a["wpri"]
        run["opts"].update(prw=w["rw"], pdm=w["dm"], pgc=w["gc"], pgi=w["gi"])
        if a.get("wbnd"):
            run["feed"]["L0WBND"] = a["wbnd"]
    if carb:
        run["feed"]["CARB"] = carb
    if s["burst"]:
        run["dma"].update(per=64, on=16)            # the link delivers in the first 16 of every 64 cycles, at four times the rate
        run["opts"].update(dmaper=64, dmaon=16)
    run["opts"]["maxcyc"] = 300000
    if a.get("link"):                        # the ingress buffer RTL and a physical interface instead of the abstract link
        k = a["link"]
        w = lambda b: b // 64                # bytes at the target -> L0 words (a word is 64 bytes at the target at every scale)
        assert w(a["buf"]) >= run["nwl"] and w(k["pw"]) >= 1 and w(k["pw"]) <= 16, (run["id"], "ingress buffer or physical width out of range")
        run["feed"].update(INGQ=w(a["buf"]))
        lk = dict(mode=k["mode"], pw=w(k["pw"]), per=k["per"], on=k["on"], burst=w(k["burst"]), uq=w(k["uq"]), cl=k["cl"])
        run["dma"].update(ingq=w(a["buf"]), link=lk)
        run["opts"].update(lkmode=lk["mode"], lkpw=lk["pw"], lkper=lk["per"], lkon=lk["on"], lkburst=lk["burst"], lkuq=lk["uq"], lkcl=lk["cl"])
    if s["gkind"] == "none":
        return run
    order = tref = None
    if s["gkind"] in ("post", "post2", "chain") or s["garr"] != "cont":       # the nominal commit order and run length: the same architecture without the client
        key = (s["workload"], a["org"], a["rate"], a["buf"], a["sched"], a["F"], a["cv"], a["warb"], s["burst"], json.dumps(a.get("wpri"), sort_keys=True), a.get("wbnd", 0), json.dumps(a.get("link"), sort_keys=True))
        with _REF_LOCK:
            ref = _REF.get(key)
        if ref is None:
            m = model_run(run)
            ref = ([t["tile_id"] for t in sorted(m["tiles"], key=lambda t: (t["completion_cycle"], t["tile_id"]))], m["cycles"])
            with _REF_LOCK:
                _REF[key] = ref
        order, tref = ref
    G = gvu_ops(run, a, s, order, tref)
    bad = B7.check_ops(run, G)
    assert not bad, (run["id"], bad)
    assert a["vl"] <= min(l0c.lanes(run["l0"], run["l0"]["_bus"]), run["nwl"])
    run["gvu"] = G
    run["feed"]["GVU"] = 1
    if a["rarb"]:
        run["feed"]["L0RARB"] = a["rarb"]
    if a["rarb"] == 3 and a.get("rbnd", 8) != 8:
        run["feed"]["L0RBND"] = a["rbnd"]
    run["opts"].update(prof=6, gvuvl=a["vl"], gvugap=0)
    if files:
        gp = os.path.join(work, run["id"] + ".gvu")
        B7.write_gvu(G, gp)
        run["opts"]["gvufile"] = gp
    return run


def model_run(run, max_cycles=400000):
    feed = {k: v for k, v in run["feed"].items() if k in ("NP", "BW", "PF", "BWR", "TOPO", "DENSE")}
    o = {k: v for k, v in run["opts"].items() if k in ("ldgap", "ldpol", "ldord", "ldskip")}
    l0, a = run["l0"], run["arch"]
    ncb, carb = B6.CV[run["cv"]][:2]
    wbk = dict(F=run["F"], NWL=run["nwl"], WARB=a["warb"], WFIX=0, rows={t: d["banks"] for t, d in run["resmap"]["tiles"].items()}, NCB=ncb, CARB=carb, WPRI=a.get("wpri"), WBND=a.get("wbnd", 0))
    G = run.get("gvu")
    gvu = dict(ops=G["ops"], vl=a["vl"], gap=0, loop=G["loop"], need=G["need"], RARB=a["rarb"], RBND=a.get("rbnd", 8)) if G else None
    return M.simulate(run["jobs"], run["R"], run["C"], KMAX=run["KMAX"], nc=2, feed=feed, opts=o, l0=dict(l0, NL=l0c.lanes(l0, l0["_bus"])), sched=run["sched"]["beats"], writer=dict(WB=l0["WB"]), wback=wbk,
                      dma=dict(run["dma"], ops=run["plan"]["ops"]), gvu=gvu, max_cycles=max_cycles)


def cmp_model(r, work=None):
    run, c = r["run"], r["cnt"]
    m = model_run(run)
    mc = m["counters"]
    d = []
    if m["cycles"] != c.get("cycles"):
        d.append(("cycles", c.get("cycles"), m["cycles"]))
    if "tiles" in r:
        rt = [int(t["completion_cycle"]) for t in r["tiles"]]
    else:
        ce = {int(e["tile"]): int(e["cycle"]) for e in r["events"] if e["event"] == "complete"}
        rt = [ce.get(t["tile_id"]) for t in m["tiles"]]
    if rt != [t["completion_cycle"] for t in m["tiles"]]:
        d.append(("completions", next(((i, x, y["completion_cycle"]) for i, (x, y) in enumerate(zip(rt, m["tiles"])) if x != y["completion_cycle"]), None)))
    if c.get("dma_words") != mc["dma_words"] or c.get("dma_lane_wait_cycles") != mc["dma_lane_wait"]:
        d.append(("dma", c.get("dma_words"), mc["dma_words"], c.get("dma_lane_wait_cycles"), mc["dma_lane_wait"]))
    if run.get("gvu"):
        gd = [int(t["done_cycle"]) for t in csv.DictReader(open(os.path.join(work or WORK, f"{run['id']}.{r['cfg']}.gtx")))]
        if gd != mc["gvu_done"]:
            d.append(("gvu_done", len(gd), len(mc["gvu_done"]), next(((i, x, y) for i, (x, y) in enumerate(zip(gd, mc["gvu_done"])) if x != y), None)))
        for k, mk_ in (("gvu_words_read", "gvu_words_read"), ("gvu_words_written", "gvu_words_written"), ("gvu_read_lane_wait_cycles", "gvu_read_wait"), ("gvu_write_lane_wait_cycles", "gvu_write_wait")):
            if c.get(k) != mc[mk_]:
                d.append((k, c.get(k), mc[mk_]))
    return d


# ---------------------------------------------------------------- hardware cost proxies (SYNTHESIZED generic-gate counts of earlier phases, storage bits)
_SY = {}


def _syn():
    if not _SY:
        rd = lambda ph: json.load(open(os.path.join(ROOT, "results", ph, "synth.json")))
        _SY.update(banked=rd("phase5_2_4a")["banked"], dma=rd("phase5_2_4b")["dma"], fifo=rd("phase5_2_4c")["fifo"], gvu=rd("phase5_2_4d")["client"])
    return _SY


INGRESS_MEMORY_GE_PER_BIT = 1.0      # ASSUMPTION: an ingress buffer above 512 bytes is a small memory, counted at one gate equivalent per bit; up to 512 bytes it is registers (the FIFO's synthesized cost per bit)


def _interp(tab, x):
    """linear between the two synthesized points around x (a value that was not synthesized)"""
    ks = sorted(tab)
    if x in tab:
        return tab[x]
    lo = max([k for k in ks if k < x], default=ks[0]); hi = min([k for k in ks if k > x], default=ks[-1])
    return tab[lo] if lo == hi else tab[lo] + (tab[hi] - tab[lo]) * (x - lo) / (hi - lo)


def cost(a):
    """generic-gate proxies at the 64x64 target, GE (high estimate); storage in bits. Not area, not power."""
    S = _syn()
    lanes = max(1, min(4, math.ceil(a["rate"] / 64)))
    dl = {1: S["dma"]["wb64_l1"]["ge_high"], 2: S["dma"]["wb64_l2"]["ge_high"], 4: S["dma"]["wb64_l4"]["ge_high"]}      # three lanes were not synthesized: between two and four
    ff = {int(k[1:]): v["ge_high"] for k, v in S["fifo"].items() if "_" not in k}
    fb = {int(k[1:]): v["storage_bits"] for k, v in S["fifo"].items() if "_" not in k}
    gg = {1: S["gvu"]["l1"]["ge_high"], 2: S["gvu"]["l2"]["ge_high"], 4: S["gvu"]["l4"]["ge_high"]}
    per_bit = (ff[32] - ff[16]) / (fb[32] - fb[16])                             # a register bit with its write and read selection
    c = dict(l0_banks=int(a["org"][1]), l0_array_ge=S["banked"]["b8x64_2c" if a["org"] == "b8x64" else "b4x64_2c"]["ge_high"], fifo_ge=round(_interp(ff, a["F"])), fifo_bits=round(_interp(fb, a["F"])),
             dma_lanes=lanes, dma_ge=round(_interp(dl, lanes)), ingress_bits=a["buf"] * 8, ingress_ge=round(min(a["buf"], 512) * 8 * per_bit + max(0, a["buf"] - 512) * 8 * INGRESS_MEMORY_GE_PER_BIT),
             ingress_ge_all_registers=round(a["buf"] * 8 * per_bit), gvu_lanes=a["vl"], gvu_ge=round(_interp(gg, a["vl"])),
             arbitration_ge=(100 * int(a["org"][1]) if a["rarb"] == 3 else 0) + (50 if a["warb"] == 3 else 0))
    c["total_ge"] = round(c["l0_array_ge"] + c["fifo_ge"] + c["dma_ge"] + c["ingress_ge"] + c["gvu_ge"] + c["arbitration_ge"])
    c["total_ge_all_registers"] = c["total_ge"] - c["ingress_ge"] + c["ingress_ge_all_registers"]
    c["logic_ge"] = c["total_ge"] - c["ingress_ge"]
    c["storage_bits"] = c["fifo_bits"] + c["ingress_bits"]
    return c


# ---------------------------------------------------------------- one evaluation of the cycle model
_W = None


def _w():
    global _W
    if _W is None:
        _W = workloads()
    return _W


def _prep(a, s, files=False, work=None, rid=None, held=False, stage="dse"):
    W = _w()
    if s.get("phase"):                       # a launch offset: the second tile of partition 0 is delayed
        wn = f"{s['workload']}_ph{s['phase']}"
        if wn not in W:
            w0 = W[s["workload"]]
            sp = json.loads(json.dumps(w0["spec"]))
            g0 = sp["segs"][0]["parts"]["0"][0]
            g0["arr_at"] = {"1": s["phase"]}
            W[wn] = dict(w0, spec=sp)
        s = dict(s, workload=wn)
    return prepare(a, s, W, files=files, work=work, rid=rid, held=held, stage=stage)


MAXC = {16: 60000, 32: 120000, 64: 400000}


def metrics(run, m):
    """what one model run says about a configuration: per-client throughput, waits, buffer high-water marks, dependency latency"""
    c, a = m["counters"], run["arch"]
    cyc, WB, sc = m["cycles"], run["l0"]["WB"], 64 // run["R"]
    act = lambda st: sum(c["act"][p][st] for p in (0, 1))
    G = run.get("gvu")
    row = dict(status="ok", cycles=cyc, matrix_utilization=round(m["utilization"], 5), useful_macs=m["useful_macs"], tiles=len(m["tiles"]),
               feeder_read_words=sum(c["l0_bank_reads"]) - (c["gvu_words_read"] if G else 0), result_write_words=c["wbk_words"], dma_words=c["dma_words"],
               dma_bytes_per_cycle_te=round(c["dma_words"] * WB * sc / cyc, 3), dma_link_limited_cycles=c["dma_link_limited"], dma_no_region_cycles=c["dma_no_region"], dma_lane_wait=c["dma_lane_wait"],
               dma_ingress_max_bytes_te=round(c.get("dma_buf_max", 0) / 1000 * sc), dma_ingress_mean_bytes_te=round(c.get("dma_buf_sum", 0) / 1000 * sc / max(1, c.get("dma_busy_n", cyc)), 1),
               wait_l0=act(M.A_L0), wait_dma=act(M.A_DMA), wait_dependency=act(M.A_DEP), wait_gvu=sum(c["gvu_wait"]) if G else 0, frozen=sum(c["frozen"]), converter_contention=c["conv_contention"],
               fifo_full=c["fifo_full"], fifo_max=c.get("fifo_max", 0), wbk_lane_wait=c["wbk_lane_wait"], wbk_hold=c["wbk_hold"],
               bank_reads=" ".join(map(str, c["l0_bank_reads"])), bank_writes=" ".join(map(str, c["l0_bank_writes"])), bank_conflicts=sum(c["l0_bank_conflicts"]),
               link_words_offered=c.get("link_offered"), link_words_accepted=c.get("link_accepted"), ingress_full=c.get("ing_full"), ingress_empty=c.get("ing_empty"), link_backpressure=c.get("link_bp"),
               link_credit_starved=c.get("link_cstarve"), upstream_stalled=c.get("up_pstall"), ingress_level_max=c.get("ing_lvl_max"), ingress_level_sum=c.get("ing_lvl_sum"), upstream_queue_max=c.get("up_uq_max"),
               dma_busy_ingress_empty=c.get("ing_starve"), ingress_hist=" ".join(map(str, c["ing_hist"])) if c.get("ing_hist") else None,
               wwait_max=" ".join(map(str, c["wwait_max"])), wwait_sum=" ".join(map(str, c["wwait_sum"])), wwait_hist="|".join(" ".join(map(str, h)) for h in c["wwait_hist"]))
    if G:
        done = c["gvu_done"]
        rin = None
        row.update(gvu_ops=len(done), gvu_words_read=c["gvu_words_read"], gvu_words_written=c["gvu_words_written"], gvu_words_per_cycle=round((c["gvu_words_read"] + c["gvu_words_written"]) / max(cyc, done[-1] if done else 0), 4),
                   gvu_read_wait=c["gvu_read_wait"], gvu_write_wait=c["gvu_write_wait"], gvu_busy=c["gvu_busy"], gvu_last_done=done[-1] if done else 0)
        if not G["loop"] and G["ops"][0]["pre"] >= 0:
            com = {t["tile_id"]: t["completion_cycle"] for t in m["tiles"]}
            lat = [d - com[o["tile"]] for d, o in zip(done, G["ops"])]
            row.update(dep_latency_mean=round(sum(lat) / len(lat), 2), dep_latency_max=max(lat))
        elif not G["loop"]:
            lat = [d - o["at"] for d, o in zip(done, G["ops"])]
            row.update(dep_latency_mean=round(sum(lat) / len(lat), 2), dep_latency_max=max(lat))
    return row


def evaluate(a, s):
    """-> one row of cycle_dse_results: configuration, status, metrics, cost. CYCLE_SIMULATED."""
    t0 = time.time()
    row = dict(config_id=cid(a, s), scenario=sname(s), workload=s["workload"], gvu_kind=s["gkind"], gvu_arrival=s["garr"], dma_link_bursty=s["burst"], phase_offset=s.get("phase", 0), **{k: a[k] for k in SPACE}, rbnd=a.get("rbnd", 8))
    try:
        run = _prep(a, s)
    except AssertionError as ex:
        row.update(status="infeasible", reason=str(ex.args[0][1] if ex.args and isinstance(ex.args[0], tuple) and len(ex.args[0]) > 1 else ex)[:120])
        row.update(cost(a), runtime_s=round(time.time() - t0, 3))
        return row
    try:
        m = model_run(run, max_cycles=MAXC[run["R"]])
        row.update(metrics(run, m))
    except RuntimeError:
        row.update(status="no progress", reason=f"not finished within {MAXC[run['R']]} cycles (starvation or deadlock)")
    row.update(cost(a), runtime_s=round(time.time() - t0, 3))
    return row


def _ev(x):
    return evaluate(*x)


def run_many(pairs, procs=10):
    """evaluate many (architecture, scenario) pairs in worker processes, keeping the order"""
    if not pairs:
        return []
    with ProcessPoolExecutor(procs) as ex:
        return list(ex.map(_ev, pairs, chunksize=max(1, len(pairs) // (procs * 8))))


# ---------------------------------------------------------------- stage 1: analytical screening
def space_size():
    p0 = math.prod(len(SPACE[k]) for k in ("org", "rate", "vl", "F", "buf", "sched", "place"))
    p1 = math.prod(len(SPACE[k]) for k in ("rarb", "warb", "cv"))
    var = len(GARR) * 2 * 4                         # vector arrival patterns, DMA link steady / bursty, four partition launch offsets
    return dict(architecture_points_screened=p0, policy_combinations=p1, scenarios=len(SCEN), scenario_variants=var, screened_configurations=p0 * len(SCEN), considered_configurations=p0 * p1 * len(SCEN) * var)


def space():
    os.makedirs(OUT, exist_ok=True)
    z = space_size()
    L = ["# Phase 5.2.4e design space (docs/58). Written by `python3 tb/p524e.py space`; the code is the definition (tb/p524e.py SPACE, SCEN).", "primary_architecture_parameters:"]
    doc = dict(org="L0 organisation, 1R1W, 256 KiB at the target", rate="DMA ingress, bytes per cycle at the target", vl="synthetic vector width, L0 words per step (16 FP32 lane-equivalents each)", F="result FIFO depth, rows",
               buf="DMA ingress buffer, bytes at the target", rarb="read arbitration (1 feeder first, 0 alternating, 3 bounded priority)", warb="write arbitration (0 result first, 1 round robin, 3 FIFO-aware)",
               place="placement of the vector regions (inter: all banks; group: upper half of the banks)", cv="converter arbitration (shared: alternating; sticky: staying)",
               sched="DMA schedule (double: two rounds of slots, early release; reactive: one round, release at last use; prefetch: three rounds)")
    for k in ("org", "rate", "vl", "F", "buf", "sched", "place"):
        L.append(f"  {k}: {json.dumps(SPACE[k])}   # {doc[k]}")
    L.append("arbitration_and_scheduling_parameters:")
    for k in ("rarb", "warb", "cv"):
        L.append(f"  {k}: {json.dumps(SPACE[k])}   # {doc[k]}")
    L += [f"  vector_arrival: {json.dumps(GARR)}   # continuous (a repeating list), periodic, bursty (four operations at once), irregular (seeded gaps); the last three at half the unobstructed rate",
          "  dma_link: [steady, bursty]   # bursty: four times the rate in the first 16 of every 64 cycles", "  partition_launch_offset_cycles: [0, 8, 16, 24]   # SPLIT scenarios: delay of partition 0's second tile",
          "  bounded_priority_wait_cycles: [8]   # RBND of rtl/l0/l0_banked.v; 3 and 16 in the refinement", "baseline:"]
    L += [f"  {k}: {json.dumps(v)}" for k, v in BASE.items()]
    L.append("scenarios:")
    for k, v in SCEN.items():
        L.append(f"  {k}: {{workload: {v[0]}, vector_traffic: {v[1]}, arrival: {v[2]}, dma_link_bursty: {v[3]}}}   # {v[4]}")
    L.append("target_scale_scenarios:")
    for k, v in TSCEN.items():
        L.append(f"  {k}: {{workload: {v[0]}, vector_traffic: {v[1]}}}")
    L += ["search:", "  stage1: analytical screening of every primary architecture point on every scenario (bounds, requirements, classes)",
          "  stage2: [baselines, one factor at a time, nine pairwise interactions, reduced factorial over the sensitive parameters, refinement around the frontier, robustness variants, a sample of the screened-out points, target scale]",
          "  stage3: RTL on a selection by category (baselines, frontier, minimum cost, maximum throughput, balanced, saturation boundaries, buffer thresholds, non-monotonic, worst contention, held out, target scale)",
          "  factorial_budget_model_runs: 30000", "  sensitivity_threshold: {cycles: 0.01, vector_words_per_cycle: 0.05}", "  cannot_sustain_threshold: 1.05   # analytical lower bound on cycles against the workload's reference",
          "size:"] + [f"  {k}: {v}" for k, v in z.items()]
    open(os.path.join(OUT, "dse_config.yaml"), "w").write("\n".join(L) + "\n")
    for k, v in z.items():
        print(f"{k}: {v:,}")
    return 0


REFA = dict(org="b8x64", rate=256, vl=4, F=32, buf=16384, rarb=1, warb=0, place="inter", cv="shared", sched="double")      # every resource at its largest: the workload's reference run (no vector traffic)


def static_terms(a, s):
    """what the layout and the schedule fix for (scenario, organisation, schedule policy, placement): feasibility and the word counts the bounds need [ANALYTICAL]"""
    try:
        run = _prep(dict(a, vl=1), s)
    except AssertionError as ex:
        return dict(feasible=False, reason=str(ex.args[0][1] if ex.args and isinstance(ex.args[0], tuple) and len(ex.args[0]) > 1 else ex)[:100])
    l0, pl, jobs, G = run["l0"], run["plan"], run["jobs"], run.get("gvu")
    NB, WB = l0["NB"], l0["WB"]
    sc = 64 // run["R"]
    rd = [0] * NB; wr = [0] * NB
    for o in pl["ops"]:
        for b in o["banks"]:
            if not o["init"]:
                wr[b] += 1
            rd[b] += 1                                # every block that is brought into L0 (or is there at the start) is read at least once
    for t, d in run["resmap"]["tiles"].items():
        for row in d["banks"]:
            for b in row:
                wr[b] += 1
    gops = []
    if G and not G["loop"]:
        for o in G["ops"]:
            gops.append((o["words"], int(o["rd0"]) + int(o["rd1"]), int(o["wr"])))
            for i in range(o["words"]):
                if o["rd0"]:
                    rd[o["sb"][0][i]] += 1
                if o["rd1"]:
                    rd[o["sb"][1][i]] += 1
                if o["wr"]:
                    wr[o["db"][i]] += 1
    return dict(feasible=True, NB=NB, WB=WB, sc=sc, bank_reads=rd, bank_writes=wr, dma_bytes=pl["stats"]["dma_bytes"], gops=gops, loop=bool(G and G["loop"]), streams=(B7.OPS[G["ops"][0]["kind"]][1] if G else 0),
                kind=s["gkind"], rows=max(j["m"] for j in jobs), drain_rows=sum(max(j["m"] for j in jobs if j["part"] == p_) for p_ in {j["part"] for j in jobs}), chain_compute=sum(j["k"] + j["n"] - 1 for j in jobs) if s["gkind"] == "chain" else 0, feeder_beat_words=l0["_bus"] // WB,
                write_clients=2 + int(bool(G and any(o["wr"] for o in G["ops"]))), l0_share=pl["stats"]["share_of_capacity"], burst=s["burst"])


def analytic(st, a, tref):
    """bounds on the cycles of a configuration and the buffer sizes its traffic asks for [ANALYTICAL]; -> row"""
    NB, WB, sc = st["NB"], st["WB"], st["sc"]
    r = a["rate"] / sc                                # bytes per cycle at this scale
    lw = max(1, min(4, math.ceil(r / WB))) * WB       # what the DMA lanes can write per cycle
    buf = max(a["buf"] / sc, lw)
    if st["burst"]:                                   # 16 cycles at 4 r, 48 without: what a period can deliver through a buffer of `buf`
        direct = 16 * min(4 * r, lw)
        eff = min(r, (direct + min(buf, 48 * lw, 64 * r - direct)) / 64)
        need_buf = max(lw, (4 * r - lw) * 16) * sc
    else:
        eff, need_buf = min(r, lw), lw * sc
    B = dict(dma_link=st["dma_bytes"] / eff if st["dma_bytes"] else 0, bank_reads=max(st["bank_reads"]), bank_writes=max(st["bank_writes"]))
    steps = [math.ceil(w / a["vl"]) * max(nr, 1) for w, nr, nw in st["gops"]]
    if st["kind"] in ("post", "post2"):
        B["vector_unit_rate"] = sum(steps[:-3]) if len(steps) > 3 else 0            # the operations are serial and all but the last pool's must be done before the last tiles are issued
    if st["kind"] == "chain":
        B["chain_latency"] = st["chain_compute"] + sum(steps)
    bound = max(B.values())
    binding = max(B, key=B.get)
    rdw, wrw = sum(st["bank_reads"]), sum(st["bank_writes"])
    worst_backlog = max(2, math.ceil(st["rows"] * (1 - 1 / st["write_clients"])))     # a tile's rows drain one per cycle; under round robin the result writer gets every k-th cycle at worst
    peak_rd = st["feeder_beat_words"] + (a["vl"] if st["streams"] else 0)
    row = dict(bound_cycles=round(bound), binding_constraint=binding, reference_cycles=tref, bound_over_reference=round(bound / tref, 4), mean_read_utilization=round(rdw / (NB * tref), 4), mean_write_utilization=round(wrw / (NB * tref), 4),
               busiest_bank_read_share=round(max(st["bank_reads"]) / tref, 4), busiest_bank_write_share=round(max(st["bank_writes"]) / tref, 4), peak_read_words=peak_rd, peak_read_over_banks=peak_rd > NB,
               effective_dma_rate_te=round(eff * sc, 2), ingress_buffer_required_te=round(need_buf), fifo_worst_case_backlog_rows=worst_backlog, l0_share_of_capacity=st["l0_share"])
    slack = []                                        # rules that hold whatever the policies are (the first version's rate and buffer rules were refuted by cycle simulation: screening_rule_test_v1.json)
    cap_rows = st["drain_rows"]
    if a["F"] > cap_rows and any(cap_rows <= f < a["F"] for f in SPACE["F"]):
        slack.append(f"FIFO deeper than the {cap_rows} rows that can drain together")
    unc = []
    if row["peak_read_over_banks"]:
        unc.append("two readers can ask for more words than there are banks")
    if st["kind"] in ("post", "post2", "chain"):
        unc.append("dependencies couple the vector unit and the matrix")
    if st["burst"] or st["loop"] is False and st["kind"] in ("map", "bin", "red", "fill"):
        unc.append("bursty or irregular arrivals")
    if bound > 1.05 * tref:
        cls, why = 2, f"lower bound {round(bound)} cycles ({binding}) is above the reference {tref}"
    elif slack:
        cls, why = 3, "; ".join(slack)
    elif unc:
        cls, why = 5, "; ".join(unc)
    else:
        cls, why = 4, "bounds at or below the reference, no resource above its requirement"
    row.update(screen_class=cls, reason=why, action={2: "kept on the sensitivity axes; left out of the factorial when the bound is above 1.25 x the reference" if bound > 1.25 * tref else "explore", 3: "deprioritized (a sample is simulated to test the dominance)",
                                                     4: "explore", 5: "explore (cycle simulation required)"}[cls])
    return row


CLASSES = {1: "structurally infeasible", 2: "feasible, cannot sustain the reference throughput", 3: "potentially dominated", 4: "promising", 5: "uncertain: cycle simulation required"}


def _screen_one(x):
    sn, org, sc_, pl_ = x
    s = scen(sn)
    a0 = arch(org=org, sched=sc_, place=pl_)
    st = static_terms(a0, s)
    return x, st


def screen(write=True):
    t0 = time.time()
    os.makedirs(OUT, exist_ok=True)
    refs = run_many([(dict(REFA), scen(sn, gkind="none", garr="cont", burst=0)) for sn in SCEN])
    tref = {sn: r["cycles"] for sn, r in zip(SCEN, refs)}
    keys = [(sn, o, sc_, pl_) for sn in SCEN for o in SPACE["org"] for sc_ in SPACE["sched"] for pl_ in SPACE["place"]]
    with ProcessPoolExecutor(10) as ex:
        ST = dict(ex.map(_screen_one, keys))
    rows = []
    for (sn, o, sc_, pl_), st in ST.items():
        for rate in SPACE["rate"]:
            for buf in SPACE["buf"]:
                for vl in SPACE["vl"]:
                    for F in SPACE["F"]:
                        a = arch(org=o, sched=sc_, place=pl_, rate=rate, buf=buf, vl=vl, F=F)
                        row = dict(scenario=sn, org=o, sched=sc_, place=pl_, rate=rate, buf=buf, vl=vl, F=F)
                        if not st["feasible"]:
                            row.update(screen_class=1, reason=st["reason"], action="rejected")
                        else:
                            row.update(analytic(st, a, tref[sn]))
                        row.update(total_ge=cost(a)["total_ge"])
                        rows.append(row)
    dt = time.time() - t0
    if write:
        cols = ["scenario", "org", "sched", "place", "rate", "buf", "vl", "F", "screen_class", "action", "reason", "bound_cycles", "binding_constraint", "reference_cycles", "bound_over_reference", "mean_read_utilization",
                "mean_write_utilization", "busiest_bank_read_share", "busiest_bank_write_share", "peak_read_words", "peak_read_over_banks", "effective_dma_rate_te", "ingress_buffer_required_te", "fifo_worst_case_backlog_rows",
                "l0_share_of_capacity", "total_ge"]
        buf_ = io.StringIO()
        w = csv.writer(buf_, lineterminator="\n"); w.writerow(cols); w.writerows([[r.get(c, "") for c in cols] for r in rows])
        p51._gz(os.path.join(OUT, "analytical_screening.csv.gz"), buf_.getvalue())
        cnt = {c: sum(1 for r in rows if r["screen_class"] == c) for c in CLASSES}
        rej = sum(1 for r in rows if r["action"].startswith("rejected") or "left out of the factorial" in r["action"])
        json.dump(dict(stage="1 analytical screening", evidence="ANALYTICAL (bounds and requirements); the reference cycles per scenario are CYCLE_SIMULATED runs of the workload with every resource at its largest and no vector traffic",
                       configurations=len(rows), classes={CLASSES[c]: n for c, n in cnt.items()}, rejected_or_left_out=rej, deprioritized=cnt[3], reference_cycles=tref, reference_architecture=REFA, runtime_s=round(dt, 1)),
                  open(os.path.join(OUT, "screening_summary.json"), "w"), indent=1)
        print(f"screened {len(rows):,} configurations in {dt:.0f} s: " + ", ".join(f"{CLASSES[c]}: {n:,}" for c, n in cnt.items()))
    return rows, tref


# ---------------------------------------------------------------- stage 2: cycle-model exploration
def MODEL_SHA():
    return hashlib.sha256(open(os.path.join(ROOT, "model/aixv2/p522_model.py"), "rb").read()).hexdigest()[:16]


RCOLS = ["config_id", "tags", "scenario", "workload", "gvu_kind", "gvu_arrival", "dma_link_bursty", "phase_offset", "org", "rate", "vl", "F", "buf", "rarb", "warb", "place", "cv", "sched", "rbnd", "status", "reason", "cycles",
         "matrix_utilization", "useful_macs", "tiles", "feeder_read_words", "result_write_words", "dma_words", "dma_bytes_per_cycle_te", "dma_link_limited_cycles", "dma_no_region_cycles", "dma_lane_wait", "dma_ingress_max_bytes_te",
         "wait_l0", "wait_dma", "wait_dependency", "wait_gvu", "frozen", "converter_contention", "fifo_full", "fifo_max", "wbk_lane_wait", "wbk_hold", "gvu_ops", "gvu_words_read", "gvu_words_written", "gvu_words_per_cycle",
         "gvu_read_wait", "gvu_write_wait", "gvu_busy", "gvu_last_done", "dep_latency_mean", "dep_latency_max", "bank_reads", "bank_writes", "bank_conflicts", "l0_banks", "l0_array_ge", "fifo_ge", "fifo_bits", "dma_lanes", "dma_ge",
         "ingress_bits", "ingress_ge", "gvu_lanes", "gvu_ge", "arbitration_ge", "total_ge", "logic_ge", "total_ge_all_registers", "storage_bits", "evidence", "runtime_s"]
AKEYS = list(SPACE)


def akey(a):
    return tuple(a[k] for k in AKEYS) + (a.get("rbnd", 8),)


class Pool:
    """the evaluated configurations of stage 2, by id; every request names why it was made (tags)"""

    def __init__(self):
        self.rows, self.t = {}, {}

    def load(self):
        """the rows of an earlier run of this stage (same model): they are not simulated again; their cost columns are recomputed"""
        path, sp = os.path.join(OUT, "cycle_dse_results.csv.gz"), os.path.join(OUT, "exploration_summary.json")
        if not (os.path.exists(path) and os.path.exists(sp)):
            return 0
        X = json.load(open(sp))
        if X.get("model_sha256_16") not in (None, MODEL_SHA()):
            return 0
        num = lambda v: (int(v) if v.lstrip("-").isdigit() else float(v)) if v not in ("", None) and v.replace(".", "", 1).replace("-", "", 1).replace("e", "", 1).isdigit() else (None if v == "" else v)
        for r in csv.DictReader(gzip.open(path, "rt")):
            r = {k: (num(v) if k not in ("config_id", "tags", "scenario", "workload", "gvu_kind", "gvu_arrival", "org", "place", "cv", "sched", "status", "reason", "bank_reads", "bank_writes", "evidence") else v) for k, v in r.items()}
            a = {k: r[k] for k in SPACE}
            r.update(cost(a))
            self.rows[r["config_id"]] = r
        self.t = dict(X.get("runtime_by_step", {}))
        return len(self.rows)

    def ask(self, pairs, tag):
        new, seen = [], set()
        for a, s in pairs:
            i = cid(a, s) + (f"_b{a['rbnd']}" if a.get("rbnd", 8) != 8 else "") + (f"+ph{s['phase']}" if s.get("phase") else "")
            if i in self.rows:
                if tag not in self.rows[i]["tags"].split("|"):
                    self.rows[i]["tags"] += "|" + tag
            elif i not in seen:
                seen.add(i); new.append((i, a, s))
        t0 = time.time()
        res = run_many([(a, s) for i, a, s in new])
        for (i, a, s), r in zip(new, res):
            r.update(config_id=i, tags=tag, evidence="CYCLE_SIMULATED")
            self.rows[i] = r
        self.t[tag] = self.t.get(tag, 0) + time.time() - t0
        print(f"  {tag}: {len(pairs)} asked, {len(new)} new, {time.time() - t0:.0f} s", flush=True)
        return [self.rows[cid(a, s) + (f"_b{a['rbnd']}" if a.get("rbnd", 8) != 8 else "") + (f"+ph{s['phase']}" if s.get("phase") else "")] for a, s in pairs]


def aggregate(P, archs, scens):
    """cross-workload figures of every architecture that finished all `scens`: cycles against the best of the set per scenario (geometric mean, worst), vector words per cycle likewise, cost"""
    best, bestg = {}, {}
    tab = {}
    for a in archs:
        k = akey(a)
        rr = [P.rows.get(cid(a, scen(sn)) + (f"_b{a['rbnd']}" if a.get("rbnd", 8) != 8 else "")) for sn in scens]
        if any(r is None or r["status"] != "ok" for r in rr):
            continue
        tab[k] = (a, rr)
        for sn, r in zip(scens, rr):
            best[sn] = min(best.get(sn, 1 << 60), r["cycles"])
            if r.get("gvu_words_per_cycle"):
                bestg[sn] = max(bestg.get(sn, 0), r["gvu_words_per_cycle"])
    out = []
    for k, (a, rr) in tab.items():
        ratios = [r["cycles"] / best[sn] for sn, r in zip(scens, rr)]
        gr = [r["gvu_words_per_cycle"] / bestg[sn] for sn, r in zip(scens, rr) if sn in bestg and r.get("gvu_words_per_cycle")]
        lat = [r["dep_latency_mean"] for r in rr if r.get("dep_latency_mean") is not None]
        out.append(dict(arch=a, key=k, perf_geomean=math.exp(sum(math.log(x) for x in ratios) / len(ratios)), perf_worst=max(ratios), worst_scenario=scens[ratios.index(max(ratios))],
                        gvu_geomean=math.exp(sum(math.log(x) for x in gr) / len(gr)) if gr else None, dep_latency_mean=sum(lat) / len(lat) if lat else None, total_ge=rr[0]["total_ge"], logic_ge=rr[0]["logic_ge"], total_ge_all=rr[0]["total_ge_all_registers"], storage_bits=rr[0]["storage_bits"],
                        cycles={sn: r["cycles"] for sn, r in zip(scens, rr)}, util_mean=sum(r["matrix_utilization"] for r in rr) / len(rr),
                        max_wait_share=max((r["wait_l0"] + r["wait_dma"] + r["wait_dependency"]) / (2 * r["cycles"]) for r in rr)))
    return out


def pareto(items, objs):
    """non-dominated items; objs: [(key, +1 minimize | -1 maximize)]"""
    val = lambda it: [sg * (it[k] if it[k] is not None else 0) for k, sg in objs]
    V = [val(it) for it in items]
    keep = []
    for i, v in enumerate(V):
        if not any(all(w[j] <= v[j] + 1e-12 for j in range(len(v))) and any(w[j] < v[j] - 1e-12 for j in range(len(v))) for k2, w in enumerate(V) if k2 != i):
            keep.append(items[i])
    return keep


OBJ = [("perf_geomean", 1), ("perf_worst", 1), ("total_ge", 1), ("gvu_geomean", -1)]
INTER = {  # the review's prioritized interactions: name -> (parameters, scenarios)
    "banks_x_vector_width": (("org", "vl"), ["fresh_reads", "resident_stores", "resident_post", "fresh_post2", "split_post", "chain_mvm", "asym_irregular", "mixed_bursty"]),
    "banks_x_dma_rate": (("org", "rate"), list(SCEN)),
    "fifo_x_write_arbitration": (("F", "warb"), ["full_fresh", "split_fresh", "resident_stores", "fresh_post2", "mixed_bursty", "fresh_reads"]),
    "fifo_x_ingress_buffer": (("F", "buf"), ["full_fresh", "split_fresh", "fresh_post2", "mixed_bursty"]),
    "dma_rate_x_schedule": (("rate", "sched"), ["full_fresh", "full_resident", "split_fresh", "split_shared", "chain_mvm", "mixed_bursty"]),
    "placement_x_read_arbitration_x_banks": (("place", "rarb", "org"), ["fresh_reads", "resident_post", "fresh_post2", "split_post", "asym_irregular"]),
    "vector_traffic_x_dependencies": (("rarb", "vl"), ["fresh_reads", "resident_post", "fresh_post2", "split_post", "chain_mvm"]),
}


def explore():
    t00 = time.time()
    os.makedirs(OUT, exist_ok=True)
    scr, tref = screen(write=False)
    SC = {(r["scenario"], r["org"], r["sched"], r["place"], r["rate"], r["buf"], r["vl"], r["F"]): r for r in scr}
    sclass = lambda a, sn: SC[(sn, a["org"], a["sched"], a["place"], a["rate"], a["buf"], a["vl"], a["F"])]
    P = Pool()
    nload = P.load()
    print(f"  {nload} configurations of an earlier run of this stage reused", flush=True)
    S = list(SCEN)
    allS = lambda a: [(a, scen(sn)) for sn in S]
    # ---- 1. the validated baseline, and the reference of the screening
    P.ask(allS(arch()), "baseline")
    P.ask([(dict(REFA), scen(sn, gkind="none", garr="cont", burst=0)) for sn in S], "reference")
    # ---- 2. one factor at a time around the baseline
    ofat = [(k, v) for k in AKEYS for v in SPACE[k] if v != BASE[k]]
    P.ask([(arch(**{k: v}), scen(sn)) for k, v in ofat for sn in S], "ofat")
    sens = {}
    for k in AKEYS:
        ec = eg = 0.0; bad = 0
        for sn in S:
            rr = [P.rows[cid(arch(**{k: v}), scen(sn))] for v in SPACE[k]]
            ok = [r for r in rr if r["status"] == "ok"]
            bad += len(rr) - len(ok)
            if len(ok) > 1:
                c = [r["cycles"] for r in ok]; ec = max(ec, max(c) / min(c) - 1)
                gg = [r["gvu_words_per_cycle"] for r in ok if r.get("gvu_words_per_cycle")]
                if len(gg) > 1:
                    eg = max(eg, max(gg) / min(gg) - 1)
        sens[k] = dict(cycles=round(ec, 4), vector_words_per_cycle=round(eg, 4), not_finished_or_infeasible=bad, sensitive=bool(ec >= 0.01 or eg >= 0.05 or bad))
    # ---- 3. pairwise (and one three-way) interaction grids
    for name, (ks, sns) in INTER.items():
        grid = [dict(zip(ks, vs)) for vs in itertools.product(*[SPACE[k] for k in ks])]
        P.ask([(arch(**g), scen(sn)) for g in grid for sn in sns], "pair:" + name)
    # converter arbitration x partition phase offset (SPLIT scenarios; launch offsets in cycles)
    P.ask([(arch(cv=cv, F=F), scen(sn, phase=ph)) for cv in SPACE["cv"] for F in (4, 16) for ph in (0, 8, 16, 24) for sn in ("split_fresh", "split_shared", "split_post")], "pair:converter_x_phase_offset")
    # operand residency x concurrent vector traffic
    P.ask([(arch(vl=vl), scen(sn, gkind=gk)) for vl in SPACE["vl"] for gk in ("map", "bin", "red", "fill") for sn in ("fresh_reads", "resident_stores", "mixed_bursty", "split_post")], "pair:residency_x_vector_traffic")
    # ---- 4. reduced factorial over the sensitive parameters
    live = [k for k in AKEYS if sens[k]["sensitive"]]

    def distinct(k):                               # values whose outcome differs from the value kept before them on some scenario
        keep = [SPACE[k][0]] if k not in ("rarb", "warb", "place", "cv", "sched", "org") else list(SPACE[k])
        if len(keep) == len(SPACE[k]):
            return keep
        for v in SPACE[k][1:]:
            for sn in S:
                r0, r1 = P.rows[cid(arch(**{k: keep[-1]}), scen(sn))], P.rows[cid(arch(**{k: v}), scen(sn))]
                if r0["status"] != r1["status"] or (r0["status"] == "ok" and (abs(r1["cycles"] / r0["cycles"] - 1) > 0.005 or ((r0.get("gvu_words_per_cycle") or 0) and abs((r1.get("gvu_words_per_cycle") or 0) / r0["gvu_words_per_cycle"] - 1) > 0.02))):
                    keep.append(v); break
        return keep

    vals = {k: distinct(k) for k in live}
    order = sorted(live, key=lambda k: -max(sens[k]["cycles"], sens[k]["vector_words_per_cycle"] / 5))
    dropped = []
    while math.prod(len(vals[k]) for k in order) * len(S) > 30000 and len(order) > 3:
        dropped.append(order.pop())
    fixed = {k: BASE[k] for k in AKEYS if k not in order}
    grid = [dict(fixed, **dict(zip(order, vs))) for vs in itertools.product(*[vals[k] for k in order])]
    fac, skipped = [], 0
    for gdict in grid:
        a = arch(**gdict)
        for sn in S:
            c = sclass(a, sn)
            if c["screen_class"] == 1:
                skipped += 1
            else:
                fac.append((a, scen(sn)))
    P.ask(fac, "factorial")
    archs = {akey(arch(**gd)): arch(**gd) for gd in grid}
    # ---- 5. refinement: neighbours of the frontier, on and off the grid, until the frontier stops moving
    FINE = dict(rate=[64, 96, 128, 160, 192, 224, 256], vl=[1, 2, 3, 4], F=[2, 3, 4, 6, 8, 12, 16, 32], buf=[256, 512, 768, 1024, 1536, 2048, 3072, 4096, 8192, 16384])
    rounds = []
    for rnd in range(3):
        ag = aggregate(P, list(archs.values()), S)
        front = pareto(ag, OBJ)
        nb = {}
        for it in sorted(front, key=lambda x: x["perf_geomean"])[:40]:
            a = it["arch"]
            for k in AKEYS:
                L = FINE.get(k, SPACE[k])
                if a[k] not in L:
                    continue
                j = L.index(a[k])
                for j2 in (j - 1, j + 1):
                    if 0 <= j2 < len(L):
                        b = dict(a, **{k: L[j2]})
                        if akey(b) not in archs:
                            nb[akey(b)] = b
        if not nb:
            break
        P.ask([(b, scen(sn)) for b in nb.values() for sn in S], f"refine:{rnd + 1}")
        archs.update(nb)
        rounds.append(dict(round=rnd + 1, frontier_before=len(front), neighbours_evaluated=len(nb)))
    # bounded-priority wait bound around the frontier points that use it
    ag = aggregate(P, list(archs.values()), S)
    front = pareto(ag, OBJ)
    bp = [it["arch"] for it in front if it["arch"]["rarb"] == 3][:6]
    for b in bp:
        for rb in (3, 16):
            x = dict(b, rbnd=rb); archs[akey(x)] = x
    P.ask([(a, scen(sn)) for a in archs.values() if a.get("rbnd", 8) != 8 for sn in S], "refine:bound")
    ag = aggregate(P, list(archs.values()), S)
    front = pareto(ag, OBJ)
    # ---- 6. representative points
    ok = [it for it in ag]
    nd = lambda x: sum(1 for k in AKEYS if x["arch"][k] != BASE[k])          # ties go to the architecture closest to the baseline
    best = min(ok, key=lambda x: (round(x["perf_geomean"], 3), x["total_ge"], nd(x)))
    mincost = min(ok, key=lambda x: (x["total_ge"], x["perf_geomean"]))
    near = [it for it in ok if it["perf_geomean"] <= best["perf_geomean"] * 1.02 and it["perf_worst"] <= best["perf_worst"] * 1.05]
    balanced = min(near, key=lambda x: (x["total_ge"], nd(x), x["perf_geomean"]))
    economy = min([it for it in ok if it["perf_geomean"] <= best["perf_geomean"] * 1.15], key=lambda x: (x["total_ge"], nd(x), x["perf_geomean"]))
    # ---- 7. robustness of the frontier and the representative points: arrival patterns, a bursty link, launch offsets
    cand = {it["key"]: it["arch"] for it in sorted(front, key=lambda x: x["perf_geomean"])[:24]}
    for it in (best, mincost, balanced, economy):
        cand[it["key"]] = it["arch"]
    cand[akey(arch())] = arch()
    VAR = [scen("fresh_reads", garr=ga) for ga in ("periodic", "bursty", "irregular")] + [scen("resident_stores", garr=ga) for ga in ("bursty", "irregular")] + [scen("asym_irregular", garr="bursty"), scen("mixed_bursty", garr="irregular")] + \
          [scen(sn, burst=1) for sn in ("full_fresh", "split_fresh", "resident_post", "fresh_post2")] + [scen(sn, phase=ph) for sn in ("split_fresh", "split_post", "split_shared") for ph in (8, 24)]
    rob = P.ask([(a, v) for a in cand.values() for v in VAR], "robustness")
    vb = {}
    for (a, v), r in zip([(a, v) for a in cand.values() for v in VAR], rob):
        if r["status"] == "ok":
            vk = sname(v) + (f"+ph{v['phase']}" if v.get("phase") else "")
            vb[vk] = min(vb.get(vk, 1 << 60), r["cycles"])
    robust = {}
    for a in cand.values():
        rr = [P.rows[cid(a, v) + (f"_b{a['rbnd']}" if a.get("rbnd", 8) != 8 else "") + (f"+ph{v['phase']}" if v.get("phase") else "")] for v in VAR]
        if all(r["status"] == "ok" for r in rr):
            ra = [r["cycles"] / vb[sname(v) + (f"+ph{v['phase']}" if v.get("phase") else "")] for r, v in zip(rr, VAR)]
            robust[akey(a)] = dict(robust_geomean=math.exp(sum(math.log(x) for x in ra) / len(ra)), robust_worst=max(ra), robust_worst_variant=sname(VAR[ra.index(max(ra))]))
        else:
            robust[akey(a)] = dict(robust_geomean=None, robust_worst=None, robust_worst_variant="not finished: " + ", ".join(sname(v) for r, v in zip(rr, VAR) if r["status"] != "ok")[:80])
    rb_ok = [k for k, v in robust.items() if v["robust_worst"] is not None]
    agk = {it["key"]: it for it in ag}
    robust_pt = agk[min(rb_ok, key=lambda k: (round(max(robust[k]["robust_worst"], agk[k]["perf_worst"]), 2), agk[k]["total_ge"], nd(agk[k])))]
    # ---- 8. a sample of the configurations the screening deprioritized: is the cheaper counterpart really as good?
    import random
    rng = random.Random(5245)
    dom = [r for r in scr if r["screen_class"] == 3]
    samp = rng.sample(dom, min(240, len(dom)))
    pairs, meta = [], []
    for r in samp:
        a = arch(org=r["org"], sched=r["sched"], place=r["place"], rate=r["rate"], buf=r["buf"], vl=r["vl"], F=r["F"])
        b = dict(a)
        ok_f = [v for v in SPACE["F"] if v < a["F"] and SC[(r["scenario"], a["org"], a["sched"], a["place"], a["rate"], a["buf"], a["vl"], v)]["screen_class"] != 3]
        b["F"] = max(ok_f)                               # the counterpart: the deepest FIFO the screening does not call surplus
        pairs += [(a, scen(r["scenario"])), (b, scen(r["scenario"]))]; meta.append((a, b, r["scenario"]))
    dres = P.ask(pairs, "dominance_sample")
    dchk = []
    for i, (a, b, sn) in enumerate(meta):
        ra, rb_ = dres[2 * i], dres[2 * i + 1]
        if ra["status"] == "ok" and rb_["status"] == "ok":
            dchk.append(dict(scenario=sn, dominated=aname(a), counterpart=aname(b), cycles_dominated=ra["cycles"], cycles_counterpart=rb_["cycles"], counterpart_slower_by=round(rb_["cycles"] / ra["cycles"] - 1, 4)))
        else:
            dchk.append(dict(scenario=sn, dominated=aname(a), counterpart=aname(b), cycles_dominated=ra.get("cycles"), cycles_counterpart=rb_.get("cycles"), counterpart_slower_by=None, status=f"{ra['status']} / {rb_['status']}"))
    # ---- 9. the 64x64 target: baseline, representative points, and their one-parameter neighbours in the first-order parameters
    reps = dict(baseline=arch(), minimum_cost=mincost["arch"], economy=economy["arch"], balanced=balanced["arch"], maximum_performance=best["arch"], robust=robust_pt["arch"])
    # the bounds of the screening against the cycle model: a valid lower bound is never above the simulated cycles
    viol, nb_ = [], 0
    for r in P.rows.values():
        k = (r["scenario"], r["org"], r["sched"], r["place"], r["rate"], r["buf"], r["vl"], r["F"])
        if r["status"] == "ok" and k in SC and not r["phase_offset"] and SC[k]["screen_class"] != 1:
            nb_ += 1
            if SC[k]["bound_cycles"] > r["cycles"]:
                viol.append(dict(config_id=r["config_id"], bound=SC[k]["bound_cycles"], cycles=r["cycles"], binding=SC[k]["binding_constraint"]))
    # the same test for the sensitivity ranking: parameters called insensitive, checked on the factorial's corner architectures
    cs = {}
    for k in [k for k in AKEYS if not sens[k]["sensitive"]]:
        corner = [best["arch"], balanced["arch"], economy["arch"], arch()]
        rr = P.ask([(dict(a, **{k: v}), scen(sn)) for a in corner for v in SPACE[k] for sn in S], "insensitive_check:" + k)
        eff = 0.0
        for a in corner:
            for sn in S:
                c = [P.rows[cid(dict(a, **{k: v}), scen(sn))]["cycles"] for v in SPACE[k] if P.rows[cid(dict(a, **{k: v}), scen(sn))]["status"] == "ok"]
                if len(c) > 1:
                    eff = max(eff, max(c) / min(c) - 1)
        cs[k] = round(eff, 4)
    tar = {akey(a): a for a in reps.values()}
    for a in list(tar.values()):
        for k in ("org", "vl", "rate", "rarb"):
            for v in SPACE[k]:
                b = dict(a, **{k: v}); tar[akey(b)] = b
    TS = list(TSCEN)
    P.ask([(a, scen(tn)) for a in tar.values() for tn in TS], "target")
    # ---- outputs
    dt = time.time() - t00
    buf_ = io.StringIO()
    w = csv.writer(buf_, lineterminator="\n"); w.writerow(RCOLS)
    for i in sorted(P.rows):
        w.writerow([P.rows[i].get(c, "") for c in RCOLS])
    p51._gz(os.path.join(OUT, "cycle_dse_results.csv.gz"), buf_.getvalue())
    fk = {it["key"] for it in front}
    with open(os.path.join(OUT, "pareto_frontier.csv"), "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["frontier", "representative"] + AKEYS + ["rbnd", "perf_geomean", "perf_worst", "worst_scenario", "gvu_geomean", "dep_latency_mean", "total_ge", "logic_ge", "total_ge_all_registers", "storage_bits", "matrix_utilization_mean", "robust_geomean", "robust_worst",
                                                             "robust_worst_variant"] + [f"cycles_{sn}" for sn in S])
        rn = {akey(a): n for n, a in reps.items()}
        for it in sorted(ag, key=lambda x: (x["key"] not in fk, x["perf_geomean"], x["total_ge"])):
            if it["key"] in fk or it["key"] in rn or it["key"] in robust:
                rr_ = robust.get(it["key"], {})
                w.writerow([int(it["key"] in fk), rn.get(it["key"], "")] + [it["arch"][k] for k in AKEYS] + [it["arch"].get("rbnd", 8), round(it["perf_geomean"], 5), round(it["perf_worst"], 5), it["worst_scenario"],
                            None if it["gvu_geomean"] is None else round(it["gvu_geomean"], 5), None if it["dep_latency_mean"] is None else round(it["dep_latency_mean"], 2), it["total_ge"], it["logic_ge"], it["total_ge_all"], it["storage_bits"], round(it["util_mean"], 5),
                            None if rr_.get("robust_geomean") is None else round(rr_["robust_geomean"], 5), None if rr_.get("robust_worst") is None else round(rr_["robust_worst"], 5), rr_.get("robust_worst_variant", "")] +
                           [it["cycles"][sn] for sn in S])
    nst = {}
    for r in P.rows.values():
        nst[r["status"]] = nst.get(r["status"], 0) + 1
    json.dump(dict(stage="2 cycle-model exploration", evidence="CYCLE_SIMULATED (model/aixv2/p522_model.py simulate, cycle-exact against RTL wherever it has been compared)", evaluated=len(P.rows), status=nst, model_sha256_16=MODEL_SHA(),
                   bound_check=dict(configurations_with_a_screening_bound=nb_, bound_above_simulated_cycles=len(viol), list=viol[:20]), insensitive_parameters_rechecked_at_other_architectures=cs,
                   cost_assumption=dict(ingress_memory_ge_per_bit=INGRESS_MEMORY_GE_PER_BIT, registers_up_to_bytes=512),
                   by_step={k: sum(1 for r in P.rows.values() if k in r["tags"].split("|")) for k in sorted({t for r in P.rows.values() for t in r["tags"].split("|")})}, runtime_s=round(sum(P.t.values()), 1), runtime_by_step={k: round(v, 1) for k, v in P.t.items()},
                   model_cpu_seconds=round(sum(r["runtime_s"] for r in P.rows.values()), 1), sensitivity=sens, factorial=dict(parameters=order, values={k: vals[k] for k in order}, fixed=fixed, dropped_for_budget=dropped,
                   architectures=len(grid), skipped_as_infeasible=skipped), refinement=rounds, architectures_compared_on_all_scenarios=len(ag), frontier=len(front),
                   representative={n: dict(arch=a, **{k: (round(v, 5) if isinstance(v, float) else v) for k, v in agk[akey(a)].items() if k in ("perf_geomean", "perf_worst", "worst_scenario", "gvu_geomean", "total_ge", "storage_bits")},
                                           **robust.get(akey(a), {})) for n, a in reps.items()},
                   selection_rules=dict(maximum_performance="smallest geometric-mean cycle ratio over the twelve scenarios, then cost", minimum_cost="smallest cost proxy among the architectures that finish all twelve scenarios, then performance",
                                        balanced="cheapest architecture within 2 % of the best geometric mean and 5 % of its worst case", economy="cheapest architecture within 15 % of the best geometric mean", robust="smallest worst-case ratio over the twelve scenarios and the fifteen robustness variants, then cost"),
                   objectives=[k for k, _ in OBJ], dominance_sample=dict(pairs=len(dchk), counterpart_slower_by_more_than_half_percent=sum(1 for x in dchk if x["counterpart_slower_by"] is not None and x["counterpart_slower_by"] > 0.005),
                                                                         counterpart_faster_by_more_than_half_percent=sum(1 for x in dchk if x["counterpart_slower_by"] is not None and x["counterpart_slower_by"] < -0.005),
                                                                         not_comparable=sum(1 for x in dchk if x["counterpart_slower_by"] is None), list=dchk),
                   target_architectures=[a for a in tar.values()], robustness_variants=[sname(v) + (f"+ph{v['phase']}" if v.get("phase") else "") for v in VAR]),
              open(os.path.join(OUT, "exploration_summary.json"), "w"), indent=1)
    print(f"stage 2: {len(P.rows):,} configurations in {dt:.0f} s; {len(ag)} architectures on all scenarios, frontier {len(front)}; status {nst}")
    for n, a in reps.items():
        it = agk[akey(a)]
        print(f"  {n:20s} {aname(a)} rbnd {a.get('rbnd', 8)}: geomean {it['perf_geomean']:.4f} worst {it['perf_worst']:.4f} ({it['worst_scenario']}) gvu {it['gvu_geomean']:.3f} GE {it['total_ge']:,} robust {robust.get(akey(a), {}).get('robust_worst')}")
    return 0


# ---------------------------------------------------------------- stage 3: selection for RTL, predictions, validation
def load_results():
    STR = ("config_id", "tags", "scenario", "workload", "gvu_kind", "gvu_arrival", "org", "place", "cv", "sched", "status", "reason", "bank_reads", "bank_writes", "evidence")
    R = list(csv.DictReader(gzip.open(os.path.join(OUT, "cycle_dse_results.csv.gz"), "rt")))
    for r in R:
        for k, v in r.items():
            if k in STR:
                continue
            if v in ("", None):
                r[k] = None
            else:
                try:
                    r[k] = int(v)
                except ValueError:
                    r[k] = float(v)
    return R


def row_arch(r):
    a = {k: r[k] for k in AKEYS}
    if r["rbnd"] != 8:
        a["rbnd"] = r["rbnd"]
    return a


def row_scen(r):
    base = r["scenario"].split("+")[0]
    s = scen(base, gkind=r["gvu_kind"], garr=r["gvu_arrival"], burst=r["dma_link_bursty"])
    if r["phase_offset"]:
        s["phase"] = r["phase_offset"]
    return s


def predict_one(x):
    a, s = x
    run = _prep(a, s)
    try:
        m = model_run(run, max_cycles=MAXC[run["R"]])
    except RuntimeError:
        return dict(finishes=False)
    c = m["counters"]
    p = dict(finishes=True, cycles=m["cycles"], compute_starts=[t["compute_start_cycle"] for t in m["tiles"]], completions=[t["completion_cycle"] for t in m["tiles"]], drain_starts=[t["drain_start_cycle"] for t in m["tiles"]],
             drain_ends=[t["drain_end_cycle"] for t in m["tiles"]], dma_done_cycles=c["dma_done"], l0_bank_reads=c["l0_bank_reads"], l0_bank_writes=c["l0_bank_writes"], fifo_full_cycles=c["fifo_full"], fifo_max_rows=c.get("fifo_max", 0),
             dma_ingress_millibytes_max=c.get("dma_buf_max", 0), dma_words=c["dma_words"], dma_lane_wait_cycles=c["dma_lane_wait"], dma_link_limited_cycles=c["dma_link_limited"], wbk_lane_wait_cycles=c["wbk_lane_wait"],
             wait_l0_cycles=[c["act"][p_][M.A_L0] for p_ in (0, 1)], wait_dma_cycles=[c["act"][p_][M.A_DMA] for p_ in (0, 1)], wait_dependency_cycles=[c["act"][p_][M.A_DEP] for p_ in (0, 1)], frozen_cycles=c["frozen"],
             converter_contention_cycles=c["conv_contention"])
    if run.get("gvu"):
        p.update(gvu_done_cycles=c["gvu_done"], gvu_words_read=c["gvu_words_read"], gvu_words_written=c["gvu_words_written"], gvu_read_lane_wait_cycles=c["gvu_read_wait"], gvu_write_lane_wait_cycles=c["gvu_write_wait"],
                 wait_gvu_cycles=c["gvu_wait"], gvu_bank_reads=c["gvu_bank_reads"], gvu_bank_writes=c["gvu_bank_writes"])
    return p


def select():
    import random
    t0 = time.time()
    R = load_results()
    X = json.load(open(os.path.join(OUT, "exploration_summary.json")))
    byid = {r["config_id"]: r for r in R}
    S = list(SCEN)
    sel = {}

    def add(a, s, cat, held=False):
        a = dict(a)
        i = cid(a, s) + (f"_b{a['rbnd']}" if a.get("rbnd", 8) != 8 else "") + (f"+ph{s['phase']}" if s.get("phase") else "")
        e = sel.setdefault(i, dict(id=i, arch=a, scen=dict(s), categories=[], held_out=held))
        if cat not in e["categories"]:
            e["categories"].append(cat)

    reps = {n: v["arch"] for n, v in X["representative"].items()}
    for sn in S:
        add(arch(), scen(sn), "baseline")
        for n, a in reps.items():
            if n != "baseline":
                add(a, scen(sn), n)
    # frontier points other than the representative ones, spread over the cost axis
    F = [r for r in csv.DictReader(open(os.path.join(OUT, "pareto_frontier.csv"))) if r["frontier"] == "1" and not r["representative"]]
    F.sort(key=lambda r: int(r["total_ge"]))
    pick = [F[round(i * (len(F) - 1) / 7)] for i in range(8)] if len(F) >= 8 else F
    for j, r in enumerate(pick):
        a = {k: (int(r[k]) if k in ("rate", "vl", "F", "buf", "rarb", "warb") else r[k]) for k in AKEYS}
        if int(r["rbnd"]) != 8:
            a["rbnd"] = int(r["rbnd"])
        for sn in [S[(3 * j + q * 5) % len(S)] for q in range(3)]:
            add(a, scen(sn), "pareto")
    # saturation boundaries and buffer thresholds: per numeric parameter, the three scenarios it moves most; the smallest value within 0.5 % of the best and the value below it
    for k in ("rate", "vl", "F", "buf"):
        eff = []
        for sn in S:
            rr = [(v, byid[cid(arch(**{k: v}), scen(sn))]) for v in SPACE[k]]
            ok = [(v, r) for v, r in rr if r["status"] == "ok"]
            if len(ok) > 1:
                c = [r["cycles"] for v, r in ok]
                eff.append((max(c) / min(c) - 1, sn, ok))
        for e_, sn, ok in sorted(eff, key=lambda t: -t[0])[:3]:
            best = min(r["cycles"] for v, r in ok)
            knee = next(i for i, (v, r) in enumerate(ok) if r["cycles"] <= best * 1.005)
            for i in {max(0, knee - 1), knee}:
                add(arch(**{k: ok[i][0]}), scen(sn), "saturation_boundary" if k in ("rate", "vl") else "buffer_threshold")
    for F_, b_ in ((2, 256), (32, 16384), (2, 16384), (32, 256)):
        add(arch(F=F_, buf=b_), scen("mixed_bursty"), "buffer_threshold")
    # non-monotonic: more of a resource, everything else equal, and more cycles
    nm = []
    idx = {}
    for r in R:
        if r["status"] == "ok" and r["rbnd"] == 8 and not r["phase_offset"]:
            idx[(r["scenario"],) + tuple(r[k] for k in AKEYS)] = r
    for key, r in idx.items():
        for k in ("rate", "vl", "F", "buf"):
            j = 1 + AKEYS.index(k)
            L = SPACE[k]
            if key[j] in L and L.index(key[j]) + 1 < len(L):
                k2 = key[:j] + (L[L.index(key[j]) + 1],) + key[j + 1:]
                r2 = idx.get(k2)
                if r2 and r2["cycles"] > r["cycles"] * 1.01:
                    nm.append((r2["cycles"] / r["cycles"] - 1, k, r, r2))
    nm.sort(key=lambda t: -t[0])
    seen_k = {}
    for e_, k, r, r2 in nm:
        if seen_k.get((k, r["scenario"]), 0) < 1 and sum(seen_k.values()) < 8:
            seen_k[(k, r["scenario"])] = 1
            add(row_arch(r), row_scen(r), "non_monotonic"); add(row_arch(r2), row_scen(r2), "non_monotonic")
    # worst contention: the largest slowdown against the baseline of the same scenario; and every configuration that did not finish (up to three)
    bc = {sn: byid[cid(arch(), scen(sn))]["cycles"] for sn in S}
    wc = sorted([r for r in R if r["status"] == "ok" and r["scenario"] in bc and r["rbnd"] == 8], key=lambda r: -r["cycles"] / bc[r["scenario"]])
    got = set()
    for r in wc:
        if r["scenario"] not in got and len(got) < 8:
            got.add(r["scenario"]); add(row_arch(r), row_scen(r), "worst_contention")
    for r in [r for r in R if r["status"] == "no progress"][:3]:
        add(row_arch(r), row_scen(r), "starvation")
    # held out: configurations drawn from the whole space that stage 2 never evaluated
    rng = random.Random(52455)
    n = 0
    while n < 28:
        a = {k: rng.choice(SPACE[k]) for k in AKEYS}
        sn = rng.choice(S)
        s = scen(sn)
        d = SCEN[sn]
        if d[1] in ("map", "bin", "red", "fill") and rng.random() < 0.5:
            s["garr"] = rng.choice(GARR)
        if rng.random() < 0.3:
            s["burst"] = 1 - s["burst"]
        if "split" in sn and rng.random() < 0.4:
            s["phase"] = rng.choice([8, 16, 24])
        i = cid(a, s) + (f"+ph{s['phase']}" if s.get("phase") else "")
        if i in byid or i in sel:
            continue
        try:
            _prep(a, s)
        except AssertionError:
            continue
        add(a, s, "held_out", held=True); n += 1
    # the 64x64 target: the baseline on every target scenario, the representative points on five, and four held-out neighbours
    for tn in TSCEN:
        add(arch(), scen(tn), "target_baseline")
    for nme, a in reps.items():
        if nme != "baseline":
            for tn in ("t_full_fresh", "t_fresh_reads", "t_resident_post", "t_split_post", "t_chain_mvm"):
                add(a, scen(tn), "target_" + nme)
    n = 0
    while n < 4:
        a = {k: rng.choice(SPACE[k]) for k in AKEYS}
        tn = rng.choice(list(TSCEN))
        i = cid(a, scen(tn))
        if i in byid or i in sel:
            continue
        try:
            _prep(a, scen(tn))
        except AssertionError:
            continue
        add(a, scen(tn), "target_held_out", held=True); n += 1
    E = list(sel.values())
    with ProcessPoolExecutor(10) as ex:
        preds = list(ex.map(predict_one, [(e["arch"], e["scen"]) for e in E]))
    for e, p in zip(E, preds):
        e["prediction"] = p
        r = byid.get(e["id"])
        e["in_stage2"] = r is not None
        assert r is None or (r["status"] == "ok") == p["finishes"] and (not p["finishes"] or r["cycles"] == p["cycles"]), e["id"]
    cats = {}
    for e in E:
        for c in e["categories"]:
            cats[c] = cats.get(c, 0) + 1
    json.dump(dict(what="the RTL validation set of phase 5.2.4e with the cycle model's predictions, written by `python3 tb/p524e.py select` and committed before the RTL runs", evidence="CYCLE_SIMULATED",
                   entries=E, by_category=cats, held_out=sum(e["held_out"] for e in E), target_scale=sum(1 for e in E if e["scen"]["name"].startswith("t_")), runtime_s=round(time.time() - t0, 1),
                   model_sha256_16=hashlib.sha256(open(os.path.join(ROOT, "model/aixv2/p522_model.py"), "rb").read()).hexdigest()[:16]),
              open(os.path.join(OUT, "rtl_selection.json"), "w"), indent=1)
    print(f"selected {len(E)} configurations for RTL ({sum(e['held_out'] for e in E)} held out, {sum(1 for e in E if e['scen']['name'].startswith('t_'))} at the target): {cats}")
    return 0


def rid_of(i):
    return "v_" + hashlib.sha256(i.encode()).hexdigest()[:10]


def extend(res, work=None):
    """the phase-5.2.4b record of a DMA run, the vector-unit client's figures, the FIFO and ingress-buffer occupancy, and the consistency checks with all clients"""
    work = work or WORK
    B5.extend(res, work)
    s, cnt, run = res["summary"], res["cnt"], res["run"]
    chk, G, a = s["consistency"], run.get("gvu"), run["arch"]
    l0 = run["l0"]
    nb, WB, sc = l0["NB"], l0["WB"], 64 // run["R"]
    cyc = s["elapsed_cycles"]
    cx = list(csv.DictReader(io.StringIO(res["cx_text"])))
    bits = lambda v: bin(int(v)).count("1")
    rd = [cnt[f"l0_bank{b}_reads"] for b in range(nb)]; wr = [cnt[f"l0_bank{b}_writes"] for b in range(nb)]
    txn = list(csv.DictReader(io.StringIO(res["txn_text"])))
    lv = [int(c["fifo"]) for c in cx]
    hist = [0] * (run["F"] + 1)
    for v in lv:
        hist[v] += 1
    chk.pop("capacity_exceeded_several_times", None)
    s["fifo"] = dict(depth_rows=run["F"], level_histogram_cycles=hist, level_max=max(lv), level_mean=sum(lv) / len(lv), full_cycles=cnt["fifo_full_cycles"])
    s["dma"].update(ingress_buffer_bytes=run["dma"]["cap"], ingress_buffer_bytes_target_equivalent=a["buf"], ingress_occupancy_max_bytes=cnt["dma_ingress_millibytes_max"] / 1000,
                    ingress_occupancy_mean_bytes=cnt["dma_ingress_millibytes_sum"] / 1000 / cnt["sim_cycles"], link_pattern="bursty (16 of 64 cycles at four times the rate)" if run["scen"]["burst"] else "steady")

    def streak(flags):
        best = cur = 0
        for f in flags:
            cur = cur + 1 if f else 0
            best = max(best, cur)
        return best

    waits = dict(feeder=dict(lane_cycles=sum(bits(c["l0_lane_request"]) - bits(c["l0_lane_grant"]) for c in cx), longest_run_cycles=streak(bits(c["l0_lane_request"]) > bits(c["l0_lane_grant"]) for c in cx)),
                 result_writer=dict(lane_cycles=cnt["wbk_lane_wait_cycles"], longest_run_cycles=streak(bits(c["wb_lane_valid"]) > bits(c["wb_lane_grant"]) for c in cx)),
                 dma=dict(lane_cycles=cnt["dma_lane_wait_cycles"], longest_run_cycles=streak(bits(c["dma_lane_valid"]) > bits(c["dma_lane_grant"]) for c in cx)))
    grd = [0] * nb; gwr = [0] * nb
    s["gvu"] = dict(kind=run["scen"]["gkind"], active=bool(G))
    if G:
        pfx = os.path.join(work, f"{run['id']}.{res['cfg']}")
        res["gtx_text"] = open(pfx + ".gtx").read()
        gtx = list(csv.DictReader(io.StringIO(res["gtx_text"])))
        grd = [cnt[f"gvu_bank{b}_reads"] for b in range(nb)]; gwr = [cnt[f"gvu_bank{b}_writes"] for b in range(nb)]
        rin = sum(bits(c["gvu_read_grant"]) for c in cx if int(c["cycle"]) <= cyc); win = sum(bits(c["gvu_write_grant"]) for c in cx if int(c["cycle"]) <= cyc)
        lat = [int(t["done_cycle"]) - int(t["eligible_cycle"]) for t in gtx]
        waits["vector_unit_read"] = dict(lane_cycles=cnt["gvu_read_lane_wait_cycles"], longest_run_cycles=streak(bits(c["gvu_read_valid"]) > bits(c["gvu_read_grant"]) for c in cx))
        waits["vector_unit_write"] = dict(lane_cycles=cnt["gvu_write_lane_wait_cycles"], longest_run_cycles=streak(bits(c["gvu_write_valid"]) > bits(c["gvu_write_grant"]) for c in cx))
        s["gvu"].update(vector_length_words=a["vl"], lane_equivalents=16 * a["vl"], arrival=run["scen"]["garr"], repeating=bool(G["loop"]), placement=a["place"], operations_done=cnt["gvu_operations"], words_read=cnt["gvu_words_read"],
                        words_written=cnt["gvu_words_written"], read_words_per_cycle=rin / cyc, write_words_per_cycle=win / cyc, read_lane_wait_cycles=cnt["gvu_read_lane_wait_cycles"], write_lane_wait_cycles=cnt["gvu_write_lane_wait_cycles"],
                        busy_cycles=cnt["gvu_busy_cycles"], last_done_cycle=cnt["gvu_last_done_cycle"], operation_cycles_eligible_to_done=p51._stats(lat), matrix_wait_cycles=[cnt["wait_gvu_cycles_p0"], cnt["wait_gvu_cycles_p1"]],
                        tiles_that_wait_for_an_operation=len(G["need"]), bank_reads=grd, bank_writes=gwr, same_cycle_read_write_hazards=cnt["same_cycle_read_write_hazards"], regions=G["regions"])
        tr = s["traffic"]
        for name, dr_, words in (("vector unit (synthetic), reads", "read", rin), ("vector unit (synthetic), writes", "write", win)):
            tr["clients"].append(dict(client=name, direction=dr_, bank_words=words, physical_bytes=words * WB, payload_bytes=words * WB, bank_words_per_cycle=words / cyc, physical_bytes_per_cycle=words * WB / cyc,
                                      payload_bytes_per_cycle=words * WB / cyc, fill=1.0 if words else None))
        tr["clients"][0].update(bank_words=sum(rd) - sum(grd), physical_bytes=(sum(rd) - sum(grd)) * WB, bank_words_per_cycle=(sum(rd) - sum(grd)) / cyc, physical_bytes_per_cycle=(sum(rd) - sum(grd)) * WB / cyc)
        chk["gvu_words"] = cnt["gvu_words_read"] == sum(int(t["words_read"]) for t in gtx) == sum(grd) and cnt["gvu_words_written"] == sum(int(t["words_written"]) for t in gtx) == sum(gwr)
        chk["gvu_operations"] = cnt["gvu_operations"] == len(gtx) and (G["loop"] or len(gtx) == len(G["ops"]))
        chk["gvu_after_commit"] = all(int(t["after_tile"]) < 0 or int(t["first_grant_cycle"]) > int(res["tiles"][int(t["after_tile"])]["completion_cycle"]) for t in gtx)
    tr = s["traffic"]
    rdb = sum(c["physical_bytes"] for c in tr["clients"] if c["direction"] == "read"); wrb = sum(c["physical_bytes"] for c in tr["clients"] if c["direction"] == "write")
    tr.update(total_physical_bytes_per_cycle=(rdb + wrb) / cyc, total_payload_bytes_per_cycle=sum(c["payload_bytes"] for c in tr["clients"]) / cyc, read_capacity_bytes_per_cycle=nb * WB, write_capacity_bytes_per_cycle=nb * WB,
              read_utilization=rdb / cyc / (nb * WB), write_utilization=wrb / cyc / (nb * WB))
    s["l0"].update(feeder_bank_reads=[rd[b] - grd[b] for b in range(nb)], gvu_bank_reads=grd, gvu_bank_writes=gwr)
    s["waits"] = waits
    s["dse"] = dict(architecture=a, scenario=run["scen"], categories=run.get("categories", []), cost=cost(a))
    chk["l0_reads_equal_scheduled_words"] = sum(rd) - sum(grd) == sum(int(t["l0_words"]) for t in txn)
    chk["bank_writes"] = sum(wr) == cnt["wbk_words"] + cnt["dma_words"] + sum(gwr)
    chk["no_read_write_hazard"] = cnt.get("same_cycle_read_write_hazards", 0) == 0 if G else True
    chk["fifo_histogram"] = sum(hist) == len(cx) and hist[run["F"]] == cnt["fifo_full_cycles"]
    s["consistent"] = all(chk.values())
    return res


_B5_CONFIG_OF = B5.config_of


def config_of(res, versions):
    run = res["run"]
    wb0 = run["wb"]
    run["wb"] = dict(wb0, warb=min(wb0["warb"], 1))      # the phase-5.2.4a description knows two write arbitrations; the one used is in `arbitration` below
    try:
        c = _B5_CONFIG_OF(res, versions)
    finally:
        run["wb"] = wb0
    a, sc_ = run["arch"], run["scen"]
    c.update(reproduce="python3 tb/p524e.py validate", configuration_id=run["config_id"], evidence="RTL_SIMULATED", random_seed=run.get("seed", 1), scenario=sname(sc_))
    for f in ("tb/p524e.py", "rtl/l0/l0_vsyn.v", "rtl/l0/l0_banked.v"):
        c["source_sha256_16"][f] = hashlib.sha256(open(os.path.join(ROOT, f), "rb").read()).hexdigest()[:16]
    c["dse"] = dict(architecture=a, architecture_description={k: NAMES[k][a[k]] for k in NAMES}, scenario=sc_, categories=run.get("categories", []), held_out=run["held"], cost_proxy=cost(a))
    c["dma"]["write_clients_in_priority_order"] = ["result writeback", "DMA refill", "vector unit (synthetic)", "background writer (idle)"]
    c["dma"].update(ingress_buffer_bytes_target_equivalent=a["buf"], link_pattern="bursty" if sc_["burst"] else "steady")
    c["result_fifo"] = dict(rows=run["F"]); c["converter"] = dict(arbitration=NAMES["cv"][a["cv"]])
    c["arbitration"] = dict(read=NAMES["rarb"][a["rarb"]], read_wait_bound_cycles=a.get("rbnd", 8) if a["rarb"] == 3 else None, write=NAMES["warb"][a["warb"]],
                            write_priority_levels=(dict(result_writer=a["wpri"]["rw"], dma=a["wpri"]["dm"], critical_vector_operation=a["wpri"]["gc"], independent_vector_operation=a["wpri"]["gi"]) if a["warb"] == 4 else None),
                            write_wait_bound_cycles=a.get("wbnd", 0) if a["warb"] == 4 else None, criticality_hint=sc_.get("crit", "auto"))
    if a.get("link"):
        c["dma"].update(link_model={1: "L1 steady ready / valid", 2: "L2 ready / valid, available part of the time", 3: "L3 upstream queue with credits"}[a["link"]["mode"]], link=a["link"], link_rates_bytes_per_cycle_target=link_rates(a),
                        ingress_buffer="rtl/l0/l0_ingress.v")
    c["vector_unit_traffic"] = dict(kind=sc_["gkind"], arrival=sc_["garr"], vector_length_words=a["vl"], placement=NAMES["place"][a["place"]], client="rtl/l0/l0_vsyn.v (synthetic; not the vector unit)" if run.get("gvu") else None)
    c["build_parameters"]["F"] = run["F"]
    return c


def run_dir(run, cfg):
    return os.path.join(OUT, "workloads", run["stage"], run["id"], cfg)


def write_run(res, versions):
    run = res["run"]
    k1, k2, k3, k4 = B5.OUT, B5.config_of, B4.OUT, B5.run_dir
    B5.OUT, B5.config_of, B5.run_dir = OUT, config_of, run_dir
    try:
        d = B5.write_run(res, versions)
    finally:
        B5.OUT, B5.config_of, B4.OUT, B5.run_dir = k1, k2, k3, k4
    if run.get("gvu"):
        p51._gz(os.path.join(d, "gvu_transactions.csv.gz"), res["gtx_text"])
        shutil.copyfile(run["opts"]["gvufile"], os.path.join(d, "gvu_operations.txt"))
    return d


VCOLS = ["config_id", "run_dir", "categories", "held_out", "scale", "scenario", "org", "rate", "vl", "F", "buf", "rarb", "warb", "place", "cv", "sched", "rbnd", "rtl_passed", "rtl_consistent", "final_memory_mismatches", "rtl_cycles",
         "model_cycles", "cycle_error", "tiles", "compute_starts_equal", "completions_equal", "drain_starts_equal", "drain_ends_equal", "dma_done_equal", "gvu_done_equal", "bank_reads_equal", "bank_writes_equal", "fifo_max_rtl",
         "fifo_max_model", "fifo_full_equal", "ingress_max_equal", "wait_counters_equal", "client_wait_counters_equal", "all_equal", "matrix_utilization", "gvu_words_per_cycle", "longest_client_wait_cycles", "rtl_wall_s"]


def compare(r, e):
    """RTL result against the prediction committed in rtl_selection.json -> a row of rtl_validation.csv"""
    run, c, s, p = r["run"], r["cnt"], r["summary"], e["prediction"]
    a = e["arch"]
    T = r["tiles"]
    col = lambda k: [int(t[k]) for t in T]
    row = dict(config_id=e["id"], run_dir=run["id"], categories="|".join(e["categories"]), held_out=int(e["held_out"]), scale=f"{run['R']}x{run['C']}", scenario=sname(e["scen"]) + (f"+ph{e['scen']['phase']}" if e["scen"].get("phase") else ""),
               **{k: a[k] for k in AKEYS}, rbnd=a.get("rbnd", 8), rtl_passed=int(r["ok"]), rtl_consistent=int(bool(s.get("consistent"))), final_memory_mismatches=c.get("l0_image_mismatches"), rtl_cycles=c.get("cycles"),
               model_cycles=p.get("cycles"), rtl_wall_s=r.get("wall"))
    if not p["finishes"]:
        row.update(all_equal=int(not r["ok"] and c.get("tiles", 0) < len(run["jobs"])), cycle_error=None)
        return row
    nb = run["l0"]["NB"]
    eq = dict(compute_starts_equal=col("compute_start_cycle") == p["compute_starts"], completions_equal=col("completion_cycle") == p["completions"], drain_starts_equal=col("drain_start_cycle") == p["drain_starts"],
              drain_ends_equal=col("drain_end_cycle") == p["drain_ends"], dma_done_equal=[int(d["done_cycle"]) for d in csv.DictReader(io.StringIO(r["dtx_text"]))] == p["dma_done_cycles"],
              bank_reads_equal=[c[f"l0_bank{b}_reads"] for b in range(nb)] == p["l0_bank_reads"], bank_writes_equal=[c[f"l0_bank{b}_writes"] for b in range(nb)] == p["l0_bank_writes"],
              fifo_full_equal=c["fifo_full_cycles"] == p["fifo_full_cycles"] and s["fifo"]["level_max"] == p["fifo_max_rows"], ingress_max_equal=c["dma_ingress_millibytes_max"] == p["dma_ingress_millibytes_max"],
              wait_counters_equal=[c["wait_l0_cycles_p0"], c["wait_l0_cycles_p1"]] == p["wait_l0_cycles"] and [c["wait_dma_cycles_p0"], c["wait_dma_cycles_p1"]] == p["wait_dma_cycles"] and
              [c["frozen_cycles_p0"], c["frozen_cycles_p1"]] == p["frozen_cycles"] and c["dma_link_limited_cycles"] == p["dma_link_limited_cycles"],
              client_wait_counters_equal=c["wbk_lane_wait_cycles"] == p["wbk_lane_wait_cycles"] and c["dma_lane_wait_cycles"] == p["dma_lane_wait_cycles"] and c["dma_words"] == p["dma_words"])
    if run.get("gvu"):
        eq["gvu_done_equal"] = [int(t["done_cycle"]) for t in csv.DictReader(io.StringIO(r["gtx_text"]))] == p["gvu_done_cycles"]
        eq["client_wait_counters_equal"] = eq["client_wait_counters_equal"] and c["gvu_read_lane_wait_cycles"] == p["gvu_read_lane_wait_cycles"] and c["gvu_write_lane_wait_cycles"] == p["gvu_write_lane_wait_cycles"] and \
            [c["wait_gvu_cycles_p0"], c["wait_gvu_cycles_p1"]] == p["wait_gvu_cycles"] and c["gvu_words_read"] == p["gvu_words_read"] and c["gvu_words_written"] == p["gvu_words_written"]
        eq["bank_reads_equal"] = eq["bank_reads_equal"] and s["gvu"]["bank_reads"] == p["gvu_bank_reads"] and s["gvu"]["bank_writes"] == p["gvu_bank_writes"]
    row.update({k: int(v) for k, v in eq.items()})
    row.update(cycle_error=c["cycles"] - p["cycles"], tiles=c["tiles"], fifo_max_rtl=s["fifo"]["level_max"], fifo_max_model=p["fifo_max_rows"], matrix_utilization=round(s["matrix_utilization"], 5),
               gvu_words_per_cycle=round(s["gvu"]["read_words_per_cycle"] + s["gvu"]["write_words_per_cycle"], 4) if run.get("gvu") else None, longest_client_wait_cycles=max(v["longest_run_cycles"] for v in s["waits"].values()),
               all_equal=int(r["ok"] and c["cycles"] == p["cycles"] and all(eq.values())))
    return row


def validate(filt=None):
    t0 = time.time()
    X = json.load(open(os.path.join(OUT, "rtl_selection.json")))
    E = [e for e in X["entries"] if not filt or filt in e["id"]]
    os.makedirs(WORK, exist_ok=True)
    W = _w()
    runs = []
    for e in E:
        run = _prep(e["arch"], e["scen"], files=True, work=WORK, rid=rid_of(e["id"]), held=e["held_out"], stage="validate")
        run.update(config_id=e["id"], categories=e["categories"])
        if not e["prediction"]["finishes"]:
            run["opts"]["maxcyc"] = MAXC[run["R"]]
        runs.append(run)
    res, _ = p51.execute(runs, cfgs=[M2], workdir=WORK, quiet=True)
    versions = p51.tool_versions()
    rows = []
    if not filt and os.path.isdir(os.path.join(OUT, "workloads")):
        shutil.rmtree(os.path.join(OUT, "workloads"))
    for r, e in zip(res, E):
        fin = e["prediction"]["finishes"]
        if fin and r["cnt"].get("cycles") and os.path.exists(os.path.join(WORK, f"{r['run']['id']}.{M2}.dtx")):
            extend(r, WORK)
            if not filt:
                write_run(r, versions)
        else:
            r["summary"]["consistent"] = False
        row = compare(r, e)
        rows.append(row)
        if not row.get("all_equal"):
            print("DIFFERS" if fin else "EXPECTED TO STARVE AND DID NOT", e["id"], {k: v for k, v in row.items() if k.endswith("_equal") and not v}, r["errors"][:2], [k for k, v in r["summary"].get("consistency", {}).items() if not v])
    dt = time.time() - t0
    if not filt:
        with open(os.path.join(OUT, "rtl_validation.csv"), "w", newline="") as fh:
            w = csv.writer(fh, lineterminator="\n"); w.writerow(VCOLS); w.writerows([[r.get(c, "") for c in VCOLS] for r in rows])
        json.dump(dict(stage="3 selective RTL validation", evidence="RTL_SIMULATED", runs=len(rows), passed=sum(r["rtl_passed"] for r in rows), consistent=sum(r["rtl_consistent"] for r in rows), all_equal=sum(r["all_equal"] or 0 for r in rows),
                       expected_not_to_finish=sum(1 for e in E if not e["prediction"]["finishes"]), held_out=sum(e["held_out"] for e in E), held_out_all_equal=sum((r["all_equal"] or 0) for r, e in zip(rows, E) if e["held_out"]),
                       runtime_s=round(dt, 1), rtl_wall_seconds_sum=round(sum(r["rtl_wall_s"] or 0 for r in rows), 1), rtl_wall_seconds_mean_16x16=round(sum(r["rtl_wall_s"] or 0 for r in rows if r["scale"] == "16x16") / max(1, sum(1 for r in rows if r["scale"] == "16x16")), 3),
                       rtl_wall_seconds_mean_64x64=round(sum(r["rtl_wall_s"] or 0 for r in rows if r["scale"] == "64x64") / max(1, sum(1 for r in rows if r["scale"] == "64x64")), 3), git_base_commit=p51._git("rev-parse", "HEAD"), tools=versions),
                  open(os.path.join(OUT, "validation_summary.json"), "w"), indent=1)
    print(f"stage 3: {len(rows)} RTL runs in {dt:.0f} s: {sum(r['rtl_passed'] for r in rows)} pass, {sum(r['all_equal'] or 0 for r in rows)} equal to the prediction in every compared respect")
    return 0 if all(r.get("all_equal") for r in rows) else 1




# ---------------------------------------------------------------- correctness of the new mechanisms and of the combination
def reg_entries():
    """8x8 engine runs with every client and the mechanisms of this phase: (workload, architecture, vector traffic)"""
    E5, W5 = B5.reg_entries()
    o = lambda nb, w8, **kw: B3.org("x", nb, w8, **kw)
    A = lambda **kw: dict(arch(**{k: v for k, v in kw.items() if k in SPACE or k == "rbnd"}), l0cap=8192, **{k: v for k, v in kw.items() if k not in SPACE and k != "rbnd"})
    KN = {  # name -> (architecture, organisation, vector traffic, arrival, bursty link)
        "base_map": (A(), o(4, 2), "map", "cont", 0), "bounded3_bin": (A(rarb=3, rbnd=3, vl=1), o(4, 2), "bin", "cont", 0), "fifoaware_post": (A(warb=3, F=2), o(4, 2), "post", "cont", 0),
        "rr_fill": (A(warb=1, F=8, rate=192), o(4, 2), "fill", "cont", 0), "burst_q256": (A(rate=256, buf=256, vl=1), o(4, 2), "red", "irregular", 1), "b8_group_post2": (A(org="b8x64", place="group", vl=2), o(8, 2), "post2", "cont", 0),
        "sticky_f2_post": (A(cv="sticky", F=2, vl=4, rarb=1), o(4, 2), "post", "cont", 0), "prefetch_periodic": (A(sched="prefetch", rate=64, buf=4096), o(4, 2), "map", "periodic", 0),
        "reactive_bursty": (A(sched="reactive", warb=3, rarb=3), o(4, 2), "bin", "bursty", 1), "r2_bounded_stall": (A(rarb=3, warb=3, stall=1), o(4, 2, RLAT=2), "post", "cont", 0),
        "chain_fifoaware": (A(warb=3, rarb=3, vl=2), o(4, 2), "chain", "cont", 0),
    }
    W = {wn: dict(w, R=8, C=8) for wn, w in W5.items()}
    out = []
    for kn, (a, od, gk, ga, lb) in KN.items():
        for wn in W:
            if (gk == "chain") != wn.startswith("chain") or (wn.startswith("chain") and gk != "chain"):
                continue
            if gk in ("post", "post2") and wn in ("irregular", "special") and kn != "fifoaware_post":
                continue
            out.append((dict(a, orgdef=od, org="b8x64" if od["NB"] == 8 else "b4x64"), dict(name="reg", workload=wn, gkind=gk, garr=ga, burst=lb), f"reg_{wn}__{kn}"))
    return out, W


def regress():
    t0 = time.time()
    tmp = tempfile.mkdtemp(prefix="p524e_")
    U = []
    for i, par in enumerate((dict(RARB=3), dict(RARB=3, TP=0, ARB=2, RBND=2), dict(RARB=3, WARB=3, NB=8, WB=4))):      # the unit bench of the vector-unit client on bounded-priority banks
        exe = B4.unit_build("tb_vs", par, os.path.join(tmp, f"u{i}"), B7.VSRTL)
        for a_ in B7.VS_ARGS:
            ok, cnt, errs = B3.unit_run(exe, a_)
            U.append(dict(parameters=par, args=a_, passed=ok, errors=errs, cycles=cnt.get("cycles"), words_read=cnt.get("words_read"), read_lane_wait_cycles=cnt.get("read_lane_wait_cycles")))
    E, W = reg_entries()
    runs, skipped = [], []
    for a, s_, rid in E:
        try:
            runs.append(prepare(a, s_, W, files=True, work=tmp, rid=rid))
        except (AssertionError, ValueError) as ex:
            skipped.append(rid)
    res, _ = p51.execute(runs, cfgs=[M2], workdir=tmp, quiet=True)
    bad = mm = cmp_n = 0
    for r in res:
        if not r["ok"]:
            bad += 1; print("ENGINE FAIL", r["run"]["id"], r["errors"][:2])
        elif not any(x in r["run"]["id"] for x in ("irregular", "special", "stall")):
            d = cmp_model(r, tmp)
            cmp_n += 1; mm += bool(d)
            if d:
                print("MODEL DIFFERS", r["run"]["id"], d[:3])
    c = lambda k: sum(r["cnt"].get(k, 0) for r in res if r["ok"])
    ub = [u for u in U if not u["passed"]]
    rec = dict(unit=dict(bench="tb/l0/tb_vs.sv on banks with bounded-priority read arbitration", runs=len(U), failing=len(ub), list=U),
               engine=dict(bench="tb/mx/tb_mxs.sv, 8x8, KMAX 16: result writeback, DMA refill and the vector-unit client together", runs=len(res), failing=bad, not_schedulable=skipped, model_compared=cmp_n, model_differs=mm, kinds=11,
                           tiles=c("tiles"), dma_words=c("dma_words"), gvu_operations=c("gvu_operations"), gvu_words_read=c("gvu_words_read"), gvu_words_written=c("gvu_words_written"), result_rows=c("wbk_rows"),
                           same_cycle_read_write_hazards=c("same_cycle_read_write_hazards"), matrix_wait_for_gvu_cycles=c("wait_gvu_cycles_p0") + c("wait_gvu_cycles_p1"), wait_dma_cycles=c("wait_dma_cycles_p0") + c("wait_dma_cycles_p1"),
                           list=[dict(run=r["run"]["id"], passed=r["ok"], cycles=r["cnt"].get("cycles"), tiles=r["cnt"].get("tiles"), gvu_operations=r["cnt"].get("gvu_operations")) for r in res]))
    _record(regress=rec)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"unit {len(U)} runs {len(ub)} failing; engine {len(res)} runs ({len(skipped)} not schedulable) {bad} failing, model differs on {mm} of {cmp_n}; {time.time() - t0:.0f} s")
    return 1 if (bad or mm or ub) else 0


def _record(**kw):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "rtl_tests.json")
    cur = json.load(open(path)) if os.path.exists(path) else {}
    cur.update(kw, tools=p51.tool_versions())
    json.dump(cur, open(path, "w"), indent=1)


MUTANTS = [  # (file, old, new, what, how it must show: "function" (a bench check fails) | "timing" (the run passes and differs from the cycle model) | "silent")
    ("rtl/l0/l0_banked.v", "(RARB == 3 && rwt[b] >= RBND))) ? (NRC - 1 - cc) : cc;", "(RARB == 3 && rwt[b] >= 2 * RBND))) ? (NRC - 1 - cc) : cc;", "the bounded priority waits twice the bound", "timing"),
    ("rtl/l0/l0_banked.v", "rwt_n[b] = (b_rd[b] && (gx / NL) != 0) ? 8'd0 : (hiw && rwt[b] != 8'hFF) ? rwt[b] + 8'd1 : rwt[b];", "rwt_n[b] = (hiw && rwt[b] != 8'hFF) ? rwt[b] + 8'd1 : rwt[b];",
     "the wait counter of a bank is never cleared: after the first bound the client stays first", "timing"),
    ("rtl/l0/l0_banked.v", "c = (WARB == 1 || (WARB == 3 && !wr_urg)) ? ((wrr[b] + cc) % NWC) : (WARB == 2) ? (NWC - 1 - cc) : cc;", "c = (WARB == 1 || (WARB == 3 && wr_urg)) ? ((wrr[b] + cc) % NWC) : (WARB == 2) ? (NWC - 1 - cc) : cc;",
     "FIFO-aware write arbitration with the urgency inverted", "timing"),
    ("rtl/l0/l0_banked.v", "      if (b_wr[b]) begin b_wx[b] = wx; wrr_n[b] = (wx / NWL + 1) % NWC; b_wwc[b] = wother; end", "      if (b_wr[b]) begin b_wx[b] = 0; wrr_n[b] = (wx / NWL + 1) % NWC; b_wwc[b] = wother; end",
     "a bank writes the first lane's word whichever lane was granted", "function"),
    ("rtl/l0/l0_banked.v", "      hiw = 1'b0;\n      for (x = NL; x < NRC*NL; x = x + 1)", "      hiw = 1'b0;\n      for (x = 0; x < NRC*NL; x = x + 1)",
     "the wait counter also counts the feeder's own waits", "silent"),      # not observable with aligned operands: a feeder lane loses a bank only to a promoted vector unit, which clears the counter.
    # Phase 5.2.4e recorded it as found (and the third as found in another run): the bugs ran in threads that shared their output files, so one bug's comparison could read another's run. Each now has its own directory (phase 5.2.4e.1, docs/59).
]


def mutants():
    t0 = time.time()
    for fn, old, new, what, exp in MUTANTS:
        assert open(os.path.join(ROOT, fn)).read().count(old) == 1, (fn, old[:60])
    tmp = tempfile.mkdtemp(prefix="p524em_")
    E, W = reg_entries()
    want = ("reg_fresh__bounded3_bin", "reg_split__fifoaware_post", "reg_weight__rr_fill", "reg_split__reactive_bursty", "reg_chain__chain_fifoaware", "reg_fresh__fifoaware_post")
    runs = [prepare(a, s_, W, files=True, work=tmp, rid=rid) for a, s_, rid in E if rid in want]
    assert len(runs) == len(want)

    for i in range(len(MUTANTS)):         # a directory of its own per seeded bug: the runs of different bugs have the same ids, and their output files must not be shared between threads
        os.makedirs(os.path.join(tmp, f"w{i}"))
        for f in os.listdir(tmp):
            if os.path.isfile(os.path.join(tmp, f)):
                shutil.copy(os.path.join(tmp, f), os.path.join(tmp, f"w{i}", f))

    def one(i):
        wd = os.path.join(tmp, f"w{i}")
        fn, old, new, what, exp = MUTANTS[i]
        src = os.path.join(tmp, f"m{i}_" + os.path.basename(fn))
        open(src, "w").write(open(os.path.join(ROOT, fn)).read().replace(old, new))
        hits = []
        for run in runs:
            feed = run["feed"]
            mdir = os.path.join(tmp, f"me{i}_{run['id']}")
            F = run["F"]
            par = dict(R=8, C=8, KMAX=16, RW=4, CW=4, KW=5, OVL=2, F=F, FW=p51._log2(F + 1))
            par.update({k: feed[k] for k in p51.FEED_KEYS if k in feed and (feed[k] or k in ("L0TP", "L0MAP"))})
            srcs = ["tb/mx/tb_mxs.sv"] + [src if s_ == fn else s_ for s_ in p51.SRC[2] + p51.COMMON]
            rb = subprocess.run(["verilator"] + p51.VFLAGS + ["-DMXS"] + [f"-G{k}={v}" for k, v in par.items()] + ["--Mdir", mdir, "--top-module", "tb_mxs"] + srcs + ["-o", "sim"], cwd=ROOT, capture_output=True, text=True)
            if rb.returncode:
                return i, ["BUILD ERROR " + (rb.stdout + rb.stderr)[-300:]]
            r = p51.run_one(dict(run, opts=dict(run["opts"], maxcyc=60000)), M2, wd, exe=os.path.join(mdir, "sim"))
            if not r["ok"]:
                hits.append(("function", f"engine {run['id']}: {r['errors'][0][:110] if r['errors'] else 'FAIL (no completion)'}")); break
            d = cmp_model(r, wd)
            if d:
                hits.append(("timing", f"engine {run['id']} passes; against the cycle model: {str(d[0])[:90]}")); break
        return i, hits

    with ThreadPoolExecutor(5) as ex:
        R_ = sorted(ex.map(one, range(len(MUTANTS))))
    out, ok_all = [], True
    for i, hits in R_:
        fn, old, new, what, exp = MUTANTS[i]
        got = hits[0][0] if hits and isinstance(hits[0], tuple) else ("silent" if not hits else "build")
        good = got == exp
        ok_all &= good
        line = f"{os.path.basename(fn)}: {what}: " + (f"{got}: {hits[0][1]}" if hits and isinstance(hits[0], tuple) else ("not detected" if not hits else hits[0])) + ("" if good else "   <-- UNEXPECTED")
        out.append(line); print(line[:260])
    _record(mutants=dict(results=out, all_as_expected=ok_all, seeded=len(MUTANTS), found_by_a_bench_check=sum(": function:" in l for l in out), found_by_the_cycle_model_comparison=sum(": timing:" in l for l in out),
                         benches="six 8x8 engine runs with every client; a run that passes is compared with the cycle model, which is how a bug that changes timing only is found"))
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"{len(MUTANTS)} seeded bugs, as expected: {ok_all}; {time.time() - t0:.0f} s")
    return 0 if ok_all else 1


def earlier():
    """phases 5.1 to 5.2.4d on the current bench, RTL and model"""
    Ed = ["results/phase5_1", "results/phase5_2_1", "results/phase5_2_2", "results/phase5_2_3", "results/phase5_2_4a", "results/phase5_2_4b", "results/phase5_2_4c", "results/phase5_2_4d"]
    dirty = subprocess.run(["git", "status", "--porcelain"] + Ed, cwd=ROOT, capture_output=True, text=True).stdout.strip()
    cmds = [("phase 5.1: engine regression", ["tb/p51.py", "regress"]), ("phase 5.2.2: feeder regression", ["tb/p522.py", "regress"]), ("phase 5.2.3: L0 unit bench and the engine on every kind of L0", ["tb/p523.py", "regress"]),
            ("phase 5.2.3: seeded bugs in the banked L0", ["tb/p523.py", "mutants"]), ("phase 5.2.4a: unit benches and the engine with result writeback", ["tb/p524a.py", "regress"]),
            ("phase 5.2.4b: DMA unit bench and the engine with DMA refill", ["tb/p524b.py", "regress"]), ("phase 5.2.4c: the engine with converter candidates and FIFO depths", ["tb/p524c.py", "regress"]),
            ("phase 5.2.4d: the vector-unit client, unit bench and engine", ["tb/p524d.py", "regress"]), ("phase 5.2.4d: seeded bugs in the client and the read arbitration", ["tb/p524d.py", "mutants"])]
    out = []
    for what, c in cmds:
        r = subprocess.run([sys.executable] + c, cwd=ROOT, capture_output=True, text=True)
        lines = [l for l in r.stdout.splitlines() if l.strip()]
        out.append(dict(what=what, command="python3 " + " ".join(c), exit_code=r.returncode, last_line=lines[-1] if lines else ""))
        print(f"{what}: rc {r.returncode}: {out[-1]['last_line'][:160]}", flush=True)
    changed = [l[3:] for l in subprocess.run(["git", "status", "--porcelain"] + Ed, cwd=ROOT, capture_output=True, text=True).stdout.splitlines() if l.startswith(" M")]
    if not dirty and changed:
        subprocess.run(["git", "checkout", "--"] + changed, cwd=ROOT)
    tmp = tempfile.mkdtemp(prefix="p524ee_")
    rep = []
    for ph, Bx, ids in (("5.2.4a", B4, ("resident_k32__b4x64__padded__wb", "chain_full__b8x64_sp__padded__wbbf")), ("5.2.4b", B5, ("resident__b4x64__compiler__d64", "t64_fresh__b4x64__compiler__d172", "split_fresh__b8x64_sp_wf__compiler__d256")),
                        ("5.2.4c", B6, ("split_static_o1__b8x64__wb__f4__sticky", "resident_k32__b8x64_sp__wb_ap__f8__shared")),
                        ("5.2.4d", B7, ("fresh_k32__b4x64__wb__red_v4_ra2", "resident_k32__b4x64__wb__post_v2", "t64_fresh_k128__b8x64__wb__post_v4", "chain_full__b4x64_sp_wf__wbbf__chain_v2"))):
        P_ = [e for e in Bx.plan() if Bx.run_id(e) in ids]
        for r in Bx.execute([dict(e, _run=Bx.prepare(e, Bx.workloads(), work=tmp)) for e in P_], quiet=True, work=tmp):
            ref = json.load(open(os.path.join(Bx.run_dir(r["run"], M2), "summary.json")))["elapsed_cycles"]
            rep.append(dict(phase=ph, run=r["run"]["id"], cycles=r["summary"].get("elapsed_cycles"), committed_cycles=ref, equal=r["ok"] and r["summary"].get("elapsed_cycles") == ref))
    shutil.rmtree(tmp, ignore_errors=True)
    okall = all(o_["exit_code"] == 0 for o_ in out) and all(x["equal"] for x in rep) and len(rep) == 11
    json.dump(dict(what="the regressions of phases 5.1 to 5.2.4d re-run on the bench, RTL and model as changed by phase 5.2.4e (two arbitration modes in the banked L0, a bursty DMA link and occupancy counters in the bench), and samples of the "
                        "phase-5.2.4a to 5.2.4d runs re-simulated", all_pass=okall, checks=out, resimulated=rep, records_rewritten_by_the_commands_and_restored=changed if not dirty else [], command="python3 tb/p524e.py earlier",
                   tools=p51.tool_versions()), open(os.path.join(OUT, "earlier_phases.json"), "w"), indent=1)
    print(f"re-simulated samples: {sum(x['equal'] for x in rep)} of {len(rep)} equal")
    return 0 if okall else 1


def smoke():
    tmp = tempfile.mkdtemp(prefix="p524es_")
    E, W = reg_entries()
    pick = [x for x in E if x[2] in ("reg_fresh__bounded3_bin", "reg_split__fifoaware_post", "reg_weight__burst_q256", "reg_chain__chain_fifoaware")]
    runs = [prepare(a, s_, W, files=True, work=tmp, rid=rid) for a, s_, rid in pick]
    res, _ = p51.execute(runs, cfgs=[M2], workdir=tmp, quiet=True)
    bad = [r["run"]["id"] for r in res if not r["ok"] or cmp_model(r, tmp)]
    print(f"all clients with the phase-5.2.4e mechanisms: {len(res)} runs, {len(bad)} failing or different from the cycle model {bad}")
    shutil.rmtree(tmp, ignore_errors=True)
    return 1 if bad else 0


def dev(args):
    A = [(arch(), scen(n)) for n in SCEN]
    A += [(arch(rarb=3), scen("fresh_reads")), (arch(rarb=3, rbnd=3), scen("split_post")), (arch(warb=3), scen("resident_stores")), (arch(warb=1, F=8), scen("fresh_post2")), (arch(buf=256, rate=256), scen("full_fresh", burst=1)),
          (arch(buf=16384, rate=64), scen("mixed_bursty")), (arch(place="group", org="b8x64", vl=4), scen("fresh_reads")), (arch(place="group", vl=4), scen("resident_post")), (arch(cv="sticky", F=2), scen("split_post")),
          (arch(sched="reactive", rate=192), scen("split_fresh")), (arch(sched="prefetch", rate=64), scen("full_resident")), (arch(org="b8x64", warb=3, rarb=1, vl=1), scen("chain_mvm")), (arch(F=32, vl=4), scen("fresh_reads", garr="periodic")),
          (arch(F=16, rate=256), scen("asym_irregular", garr="bursty"))]
    A = [(a, s) for a, s in A if all(x in cid(a, s) for x in args)]
    W = workloads()
    os.makedirs(WORK, exist_ok=True)
    runs = []
    for a, s in A:
        try:
            runs.append(prepare(a, s, W))
        except AssertionError as ex:
            print("NOT PREPARED", cid(a, s), str(ex)[:200])
    res, _ = p51.execute(runs, cfgs=[M2], workdir=WORK, quiet=True)
    for r in res:
        t0 = time.time()
        d = cmp_model(r) if r["cnt"].get("cycles") else ["no result"]
        print(f"{r['run']['id']:78s} {'PASS' if r['ok'] else 'FAIL'} cycles {r['cnt'].get('cycles')} gvu {r['cnt'].get('gvu_operations')} model {'EQUAL' if not d else d[:3]} ({time.time() - t0:.1f} s) {r['errors'][:2]}")
    return 0


def main():
    a = sys.argv[1:]
    cmd = a[0] if a else "space"
    if cmd == "dev":
        return dev(a[1:])
    r = globals()[cmd](*a[1:])
    return r if isinstance(r, int) else 0


if __name__ == "__main__":
    sys.exit(main())
