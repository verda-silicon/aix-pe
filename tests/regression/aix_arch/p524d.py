#!/usr/bin/env python3
"""Phase 5.2.4d harness: synthetic vector-unit (GVU) memory traffic on the banked L0 (docs/57).

    python3 tb/p524d.py plan                the run matrix
    python3 tb/p524d.py predict             cycle model on every planned run -> results/phase5_2_4d/predictions.json
                                            (committed BEFORE the RTL runs; `held_out` marks configurations of a kind the
                                            model was never compared with when it was written)
    python3 tb/p524d.py bench <stage>|all   RTL simulation of a stage -> results/phase5_2_4d/workloads/<stage>/<run>/<configuration>/
    python3 tb/p524d.py regress             unit bench of the client, small engine runs with it -> results/phase5_2_4d/rtl_tests.json
    python3 tb/p524d.py mutants             seeded bugs in the client, in the read arbitration and in the operation lists
    python3 tb/p524d.py earlier             phases 5.1 to 5.2.4c on the current sources -> earlier_phases.json
    python3 tb/p524d.py smoke               a few small runs, nothing written: the CI step

A run = (workload, L0 organisation, result writeback options, vector-unit traffic). The traffic is produced by
rtl/l0/l0_vsyn.v (a read client and a write client of the banked L0) executing an operation list that this harness
generates: independent traffic in a region of its own (a list that repeats while tiles are outstanding), or operations
that consume the tiles' results (after the tile's commit; the result region is released when the operation is done), or
operations between the tiles of a chain (the consumer waits for the operation). Operands are preloaded pools as in
phase 5.2.4a; the DMA is not active. Evidence class of the bench output: RTL_SIMULATED.
"""
from __future__ import annotations

import csv, hashlib, io, json, math, os, shutil, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(__file__))
import p51, p521, p522, p523 as B3, p524a as B4, p524b as B5, p524c as B6  # noqa: E402
from model.aixv2 import p522_model as M, l0c  # noqa: E402

OUT = os.path.join(ROOT, "results", "phase5_2_4d")
WORK = os.path.join(ROOT, "tb", "p524d_work")
M2 = p522.M2
wb = B4.wb
ORGS = dict(B5.ORGS)
STAGES = {
    "traffic": "Independent vector-unit traffic beside the matrix engine on 4 x 64 1R1W: four kinds of operation, three vector lengths, three rates",
    "arbitration": "Read / read arbitration (alternate, feeder first, vector unit first) and write arbitration on four organisations",
    "post": "Operations that consume the tiles' results (one and two source streams) and operations between the tiles of a chain",
    "scale": "32x32 and the 64x64 target",
}
# what an operation does: name -> (t_op of rtl/l0/l0_vsyn.v {fn, wr, rd1, rd0}, read streams, write streams, description)
OPS = {
    "map": (0b1101, 1, 1, "unary elementwise: one stream read, one written"),
    "bin": (0b0111, 2, 1, "binary elementwise: two streams read, one written"),
    "red": (0b0001, 1, 0, "reduction: one stream read, nothing written"),
    "fill": (0b0100, 0, 1, "store: one stream written, nothing read"),
    "move": (0b0101, 1, 1, "move: one stream read, one written"),
}
KINDS = {
    "none": "no vector-unit traffic (the reference)",
    "map": "independent, repeating: unary elementwise operations on a region of the client's own",
    "bin": "independent, repeating: binary elementwise operations",
    "red": "independent, repeating: reductions (reads only)",
    "fill": "independent, repeating: stores (writes only)",
    "mix": "independent, repeating: unary, binary, reduction, store in turn",
    "post": "a unary operation on every tile's result, after its commit, into a vector region; the result region is released when the operation is done",
    "post2": "a binary operation on every tile's result and a resident vector, after its commit, into a vector region",
    "chain": "a move in place on every chained result: the consumer tile waits for the operation instead of the commit",
}
RARB = {0: "alternate", 1: "feeder first", 2: "vector unit first"}


def gv(kind="none", vl=1, gap=0, rarb=0):
    """vector-unit traffic: kind, vector length in L0 words per step, idle cycles after a step, read / read arbitration of the banks"""
    return dict(kind=kind, vl=vl, gap=gap, rarb=rarb)


def gname(g):
    if g["kind"] == "none":
        return "none"
    return f"{g['kind']}_v{g['vl']}" + (f"g{g['gap']}" if g["gap"] else "") + (f"_ra{g['rarb']}" if g["rarb"] else "")


def workloads():
    return B6.workloads()


def ent(stage, wl, g, org="b4x64", w=None, held=False):
    w = w or (wb(fmt="bf16") if "chain" in wl else wb())
    return dict(stage=stage, workload=wl, org=org, wb=w, gv=g, F=4, cv="shared", bp="free", cfg=M2, held=held)


def run_id(e):
    return f"{e['workload']}__{e['org']}__{B4.wbname(e['wb'])}__{gname(e['gv'])}"


PRIMARY = ["fresh_k32", "resident_k32", "split_k32_stag", "split_resident_k32"]
SQ = ["b4x64", "b8x64", "b4x64_sp_wf", "b8x64_sp_wf"]


def plan():
    P, seen = [], set()

    def add(*a, **k):
        e = ent(*a, **k)
        if run_id(e) not in seen:
            seen.add(run_id(e)); P.append(e)

    for wl in PRIMARY:
        add("traffic", wl, gv())
        for kind in ("map", "bin", "red", "fill"):
            for vl in (1, 2, 4):
                add("traffic", wl, gv(kind, vl))
        for vl in (1, 2, 4):
            for gap in (1, 3):
                add("traffic", wl, gv("map", vl, gap), held=(gap == 3))
        add("traffic", wl, gv("mix", 2), held=True)
    for wl in ("fresh_k32", "split_k32_stag"):
        for o in SQ:
            h = o == "b8x64_sp_wf"
            add("arbitration", wl, gv(), org=o, held=h)
            for kind, vl in (("map", 2), ("bin", 2), ("red", 4)):
                for ra in (0, 1, 2):
                    add("arbitration", wl, gv(kind, vl, 0, ra), org=o, held=h)
            add("arbitration", wl, gv("fill", 4), org=o, held=h)
        for kind, vl in (("bin", 2), ("fill", 4)):
            add("arbitration", wl, gv(kind, vl), w=wb(warb=1))
            add("arbitration", wl, gv(), w=wb(warb=1))
    for wl in PRIMARY:
        for o in ("b4x64", "b8x64", "b4x64_sp_wf"):
            add("post", wl, gv(), org=o)
            for kind in ("post", "post2"):
                for vl in (1, 2, 4):
                    add("post", wl, gv(kind, vl), org=o, held=(kind == "post2" and o == "b4x64_sp_wf"))
        for vl in (1, 4):
            for ra in (1, 2):
                add("post", wl, gv("post", vl, 0, ra))
    for wl in ("chain_full", "chain_split", "chain_k32"):
        for o in ("b4x64", "b8x64", "b4x64_sp_wf"):
            add("post", wl, gv(), org=o)
            for vl in (1, 2, 4):
                add("post", wl, gv("chain", vl), org=o, held=(o == "b8x64"))
    for wl in ("s32_resident_k64", "t64_fresh_k128", "t64_resident_k128", "t64_split_k128_stag"):
        add("scale", wl, gv(), held=True)
        for g in (gv("map", 1), gv("map", 4), gv("bin", 2), gv("post", 1), gv("post", 2), gv("post", 4), gv("post2", 2)):
            add("scale", wl, g, held=True)
    for wl in ("t64_fresh_k128", "t64_split_k128_stag"):
        add("scale", wl, gv(), org="b8x64", held=True)
        for g in (gv("map", 4), gv("post", 1), gv("post", 4)):
            add("scale", wl, g, org="b8x64", held=True)
    add("scale", "t64_chain", gv(), held=True)
    for vl in (1, 4):
        add("scale", "t64_chain", gv("chain", vl), held=True)
    return P


# ---------------------------------------------------------------- the operation list

_BASE, _BASE_LOCK = {}, threading.Lock()


def _phys(u, glg, g0, NB):
    return (u >> glg) * NB + g0 + (u & ((1 << glg) - 1))


def free_words(run):
    """the part of L0 neither the operands nor the results use: [first word, end), whole rows of banks"""
    l0, lay = run["l0"], run["lay"]
    NB, res = l0["NB"], lay["results"]
    used = math.ceil(lay["words_used"] / (len(lay["group"]) if lay["group"] else NB)) + 1
    if res["separate_space"]:
        used = max(used, math.ceil(res["words_used"] / len(res["group"])) + 1)
    return used * NB, l0["DEPTH"] * NB


def gvu_ops(run, g, order=None):
    """-> {ops, loop, need, regions}: the operation list of a run. Addresses are logical words of an address space (first
    word, log2 of its banks, its first bank) as the client takes them; `sb` / `db` are the banks of every word, for the model."""
    l0, rm, jobs = run["l0"], run["resmap"], run["jobs"]
    NB, WB, R, C = l0["NB"], l0["WB"], run["R"], run["C"]
    assert l0["MAP"] == 0 and not l0["FIXED"] and not run["wb"]["wfix"] and not run["wb"]["bg"], "the vector-unit regions assume an interleaved map, free lane wiring and no background writer"
    lo, hi = free_words(run)
    idg, al = int(math.log2(NB)), lambda x: -(-x // NB) * NB
    bank = lambda u, glg, g0: _phys(u, glg, g0, NB) % NB
    tw = max(math.ceil(j["m"] * j["n"] * 4 / WB) for j in jobs)               # words of the largest FP32 result tile
    ops, need, regions = [], {}, {}

    def op(kind, words, s0=0, s1=0, d=0, gs=(idg, 0), gd=(idg, 0), pre=-1, tile=-1):
        code, nr, nw, _ = OPS[kind]
        o = dict(kind=kind, op=code, rd0=bool(code & 1), rd1=bool(code & 2), wr=bool(code & 4), words=words, s0=s0, s1=s1, d=d, glg=[gs[0], idg, gd[0]], g0=[gs[1], 0, gd[1]], pre=pre, at=0, tile=tile)
        o["sb"] = [[bank(s0 + i, gs[0], gs[1]) for i in range(words)], [bank(s1 + i, idg, 0) for i in range(words)]]
        o["db"] = [bank(d + i, gd[0], gd[1]) for i in range(words)]
        ops.append(o)
        return len(ops) - 1

    k = g["kind"]
    if k in ("map", "bin", "red", "fill", "mix"):
        gw = min(al(tw), ((hi - lo) // 3 // NB) * NB)
        assert gw >= 2 * NB, (run["id"], "no room for the vector-unit regions", lo, hi)
        s0, s1, d = lo, lo + gw, lo + 2 * gw
        regions = dict(source0=[s0, gw], source1=[s1, gw], destination=[d, gw])
        for kk in (("map", "bin", "red", "fill") if k == "mix" else (k,)):
            op(kk, gw, s0, s1, d)
        return dict(ops=ops, loop=1, need=need, regions=regions, words_per_operation=gw)
    T = rm["tiles"]
    gr = (rm["glg"], rm["g0"])
    span = lambda t: (T[t]["stride"] * (len(T[t]["banks"]) - 1) + T[t]["words"])
    order = order if order is not None else sorted(T)
    if k in ("post", "post2"):
        mx = al(max(span(t) for t in T))
        vec = lo if k == "post2" else None
        d0 = lo + (mx if k == "post2" else 0)
        nsl = min(2, (hi - d0) // mx)
        assert nsl >= 1, (run["id"], "no room for the vector regions", lo, hi, mx)
        regions = dict(destination_slots=[[d0 + i * mx, mx] for i in range(nsl)], **({"resident_vector": [vec, mx]} if vec is not None else {}))
        last = {}
        for i, t in enumerate(order):
            x = op("bin" if k == "post2" else "map", span(t), T[t]["base"], vec or 0, d0 + (i % nsl) * mx, gs=gr, pre=t, tile=t)
            last[t] = x
        users = {}
        for j in jobs:                                   # the next tile that writes the same result region waits until the region's operation is done
            reg = T[j["tile"]]["region"]
            if reg in users:
                need[j["tile"]] = last[users[reg]]
            users[reg] = j["tile"]
        return dict(ops=ops, loop=0, need=need, regions=regions, words_per_operation=mx)
    if k == "chain":
        cons = {j["src"]: j["tile"] for j in jobs if j.get("src") is not None}
        for t in order:
            if t in cons:
                need[cons[t]] = op("move", span(t), T[t]["base"], 0, T[t]["base"], gs=gr, gd=gr, pre=t, tile=t)
        assert ops, (run["id"], "no chained tile")
        return dict(ops=ops, loop=0, need=need, regions=dict(in_place="the result regions of the chained tiles"), words_per_operation=max(o["words"] for o in ops))
    raise ValueError(k)


def write_gvu(G, path):
    with open(path, "w") as fh:
        fh.write(f"L {G['loop']}\n")
        for i, o in enumerate(G["ops"]):
            fh.write(f"G {i} {o['op']} {o['s0']} {o['s1']} {o['d']} {o['words']} {o['glg'][0]} {o['glg'][1]} {o['glg'][2]} {o['g0'][0]} {o['g0'][1]} {o['g0'][2]} {o['pre']} {o['at']} {int(o.get('crit', 0))}\n")
        for t, x in sorted(G["need"].items()):
            fh.write(f"D {t} {x}\n")


def check_ops(run, G):
    """the list's obligations: the client writes only words nobody else reads or writes (its own regions, or a result region between its commit and its release)"""
    l0, lay, rm = run["l0"], run["lay"], run["resmap"]
    NB = l0["NB"]
    lo, hi = free_words(run)
    bad = []
    res_words = {}
    for t, d in rm["tiles"].items():
        for r in range(len(d["banks"])):
            for i in range(d["stride"] if r + 1 < len(d["banks"]) else d["words"]):      # a row's words and the padding up to the next row belong to the region
                res_words[_phys(d["base"] + r * d["stride"] + i, rm["glg"], rm["g0"], NB)] = t
    for x, o in enumerate(G["ops"]):
        if o["wr"]:
            for i in range(o["words"]):
                a = _phys(o["d"] + i, o["glg"][2], o["g0"][2], NB)
                if not (lo <= a < hi) and not (o["kind"] == "move" and a in res_words):
                    bad.append(f"operation {x} writes word {a}, outside the vector regions")
        for s, key in ((0, "s0"), (1, "s1")):
            if o["rd0" if s == 0 else "rd1"]:
                for i in range(o["words"]):
                    a = _phys(o[key] + i, o["glg"][s], o["g0"][s], NB)
                    if not (lo <= a < hi) and (o["pre"] < 0 or a not in res_words):
                        bad.append(f"operation {x} reads word {a}, which is neither a vector region nor a committed result")
        if o["pre"] >= 0 and o["tile"] != o["pre"]:
            bad.append(f"operation {x} reads tile {o['tile']} after tile {o['pre']}")
    return bad[:8]


def prepare(e, W=None, files=True, work=None):
    W = W or workloads()
    work = work or WORK
    g = e["gv"]
    be = dict(e, id=e.get("id") or run_id(e))
    if "orgdef" not in be:
        be["orgdef"] = ORGS[e["org"]]
    run = B6.prepare(be, W, files=files, work=work)
    return attach(run, g, files, work, key=None if e.get("id") else (e["workload"], e["org"], B4.wbname(e["wb"])))


def prepare_dma(e, g, W, files=True, work=None):
    """a phase-5.2.4b run (DMA refill, compiler-generated schedule) with the client beside it"""
    run = B5.prepare(e, W, files=files, work=work or WORK)
    run.update(F=4, cv="shared")
    return attach(run, g, files, work or WORK)


def attach(run, g, files, work, key=None):
    run.update(gv=g, gvu=None)
    if g["kind"] == "none":
        return run
    order = None
    if g["kind"] in ("post", "post2", "chain"):          # the operations in the order in which the tiles commit without the client (the schedule's nominal order)
        with _BASE_LOCK:
            order = _BASE.get(key) if key else None
        if order is None:
            m = model_run(run)
            order = [t["tile_id"] for t in sorted(m["tiles"], key=lambda t: (t["completion_cycle"], t["tile_id"]))]
            if key:
                with _BASE_LOCK:
                    _BASE[key] = order
    G = gvu_ops(run, g, order)
    bad = check_ops(run, G)
    assert not bad, (run["id"], bad)
    nl = l0c.lanes(run["l0"], run["l0"]["_bus"])
    assert g["vl"] <= min(nl, run["nwl"]), (run["id"], "vector length above the lanes")
    run["gvu"] = G
    run["feed"]["GVU"] = 1
    if g["rarb"]:
        run["feed"]["L0RARB"] = g["rarb"]
    run["opts"].update(prof=6, gvuvl=g["vl"], gvugap=g["gap"])
    if files:
        gp = os.path.join(work, run["id"] + ".gvu")
        write_gvu(G, gp)
        run["opts"]["gvufile"] = gp
    return run


def model_run(run, cfg=M2):
    feed = {k: v for k, v in run["feed"].items() if k in ("NP", "BW", "PF", "BWR", "TOPO", "DENSE")}
    o = {k: v for k, v in run["opts"].items() if k in ("ldgap", "ldpol", "ldord", "ldskip", "cvpol", "cvgap")}
    l0 = run["l0"]
    ncb, carb = B6.CV[run["cv"]][:2]
    wbk = dict(F=run["F"], NWL=run["nwl"], WARB=run["wb"]["warb"], WFIX=run["wb"]["wfix"], rows={t: d["banks"] for t, d in run["resmap"]["tiles"].items()}, NCB=ncb, CARB=carb)
    G = run.get("gvu")
    dma = dict(run["dma"], ops=run["plan"]["ops"]) if run.get("dma") else None
    gvu = dict(ops=G["ops"], vl=run["gv"]["vl"], gap=run["gv"]["gap"], loop=G["loop"], need=G["need"], RARB=run["gv"]["rarb"]) if G else None
    return M.simulate(run["jobs"], run["R"], run["C"], KMAX=run["KMAX"], nc=2, feed=feed, opts=o, l0=dict(l0, NL=l0c.lanes(l0, l0["_bus"])), sched=run["sched"]["beats"],
                      writer=dict(run["wopts"], WB=l0["WB"]), wback=wbk, gvu=gvu, dma=dma)


# ---------------------------------------------------------------- predictions

def pred_of(run, r, e):
    c = r["counters"]
    p = dict(run_id=run["id"], stage=e["stage"], configuration=e["cfg"], held_out=e["held"], cycles=r["cycles"], compute_starts=[t["compute_start_cycle"] for t in r["tiles"]],
             completions=[t["completion_cycle"] for t in r["tiles"]], drain_starts=[t["drain_start_cycle"] for t in r["tiles"]], fifo_full_cycles=c["fifo_full"], wbk_lane_wait_cycles=c["wbk_lane_wait"],
             l0_bank_reads=c["l0_bank_reads"], l0_bank_writes=c["l0_bank_writes"], l0_bank_conflict_cycles=c["l0_bank_conflicts"])
    if run.get("gvu"):
        p.update(gvu_done_cycles=c["gvu_done"], gvu_words_read=c["gvu_words_read"], gvu_words_written=c["gvu_words_written"], gvu_read_lane_wait_cycles=c["gvu_read_wait"],
                 gvu_write_lane_wait_cycles=c["gvu_write_wait"], gvu_busy_cycles=c["gvu_busy"], wait_gvu_cycles=c["gvu_wait"])
    return p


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
    cur.update(what="predictions of the phase-5.2.4d RTL runs (python3 tb/p524d.py predict), committed before the RTL simulation of the stages",
               evidence="CYCLE_SIMULATED (model/aixv2/p522_model.py simulate with the synthetic vector-unit client, its reader and write lanes, the bench's operation sequencer and the banks' read / read arbitration)",
               held_out=HELD_TEXT, development=DEV_TEXT,
               model_sha256_16=hashlib.sha256(open(os.path.join(ROOT, "model/aixv2/p522_model.py"), "rb").read()).hexdigest()[:16])
    json.dump(cur, open(path, "w"), indent=1, sort_keys=True)
    print(f"{len(res)} predictions in {time.time() - t0:.0f} s -> {os.path.relpath(path, ROOT)}")
    return 0


HELD_TEXT = ("runs marked held_out use a kind of configuration the model had not been compared with in RTL when it was written: every 32x32 and 64x64 run, every run on 8 x 64 single-port banks, the mixed operation list, "
             "rate-limited traffic with three idle cycles per step, binary result operations on single-port banks, and chains through the vector unit on 8 x 64 banks")
DEV_TEXT = ("while the model was written it was compared with RTL on the 8x8 regression and on 16x16 runs of this plan that are not held out (see docs/57, section 5)")


# ---------------------------------------------------------------- RTL runs

def demand(g, G, WB):
    """what the list asks for, in bytes per cycle, if nothing makes the client wait (ANALYTICAL): per step one descriptor cycle per source stream (at least one cycle), then the idle cycles"""
    if not G:
        return dict(read=0.0, write=0.0, cycles_per_step=None)
    rd = wr = cyc = 0
    for o in G["ops"]:
        nr, nw = int(o["rd0"]) + int(o["rd1"]), int(o["wr"])
        steps = math.ceil(o["words"] / g["vl"])
        cyc += steps * (max(nr, 1) + g["gap"]); rd += nr * o["words"]; wr += nw * o["words"]
    return dict(read=rd * WB / cyc, write=wr * WB / cyc, cycles_per_step=cyc / sum(math.ceil(o["words"] / g["vl"]) for o in G["ops"]))


def extend(res, work=None):
    work = work or WORK
    B6.extend(res, work)
    s, cnt, run = res["summary"], res["cnt"], res["run"]
    chk, g, G = s["consistency"], run["gv"], run.get("gvu")
    l0 = run["l0"]
    nb, WB = l0["NB"], l0["WB"]
    cyc = s["elapsed_cycles"]
    s["gvu"] = dict(kind=g["kind"], description=KINDS[g["kind"]], active=bool(G))
    if not G:
        s["consistent"] = all(chk.values())
        return res
    pfx = os.path.join(work, f"{run['id']}.{res['cfg']}")
    res["gtx_text"] = open(pfx + ".gtx").read()
    gtx = list(csv.DictReader(io.StringIO(res["gtx_text"])))
    cx = list(csv.DictReader(io.StringIO(res["cx_text"])))
    rd = [cnt[f"l0_bank{b}_reads"] for b in range(nb)]; wr = [cnt[f"l0_bank{b}_writes"] for b in range(nb)]
    grd = [cnt[f"gvu_bank{b}_reads"] for b in range(nb)]; gwr = [cnt[f"gvu_bank{b}_writes"] for b in range(nb)]
    txn = list(csv.DictReader(io.StringIO(res["txn_text"])))
    lat = [int(t["done_cycle"]) - int(t["eligible_cycle"]) for t in gtx]
    run_c = [int(t["done_cycle"]) - int(t["descriptor_cycle"]) for t in gtx]
    dm = demand(g, G, WB)
    in_run = [t for t in gtx if int(t["done_cycle"]) <= cyc]
    bits = lambda v: bin(int(v)).count("1")
    rin = sum(bits(c["gvu_read_grant"]) for c in cx if int(c["cycle"]) <= cyc); win = sum(bits(c["gvu_write_grant"]) for c in cx if int(c["cycle"]) <= cyc)      # within the matrix run
    s["gvu"].update(vector_length_words=g["vl"], vector_length_bytes=g["vl"] * WB, idle_cycles_per_step=g["gap"], read_arbitration=RARB[g["rarb"]], repeating=bool(G["loop"]), listed_operations=len(G["ops"]),
                    words_per_operation=G["words_per_operation"], regions=G["regions"], operations_done=cnt["gvu_operations"], operations_done_within_the_matrix_run=len(in_run), last_done_cycle=cnt["gvu_last_done_cycle"],
                    words_read=cnt["gvu_words_read"], words_written=cnt["gvu_words_written"], read_bytes=cnt["gvu_read_bytes"], write_bytes=cnt["gvu_write_bytes"],
                    words_read_within_the_matrix_run=rin, words_written_within_the_matrix_run=win, read_words_per_cycle=rin / cyc, write_words_per_cycle=win / cyc,
                    read_bytes_per_cycle=rin * WB / cyc, write_bytes_per_cycle=win * WB / cyc,
                    demanded_read_bytes_per_cycle=dm["read"], demanded_write_bytes_per_cycle=dm["write"], unobstructed_cycles_per_step=dm["cycles_per_step"],
                    read_lane_wait_cycles=cnt["gvu_read_lane_wait_cycles"], write_lane_wait_cycles=cnt["gvu_write_lane_wait_cycles"], busy_cycles=cnt["gvu_busy_cycles"], busy_share=cnt["gvu_busy_cycles"] / cnt["sim_cycles"],
                    descriptors=cnt["gvu_descriptors"], steps=cnt["gvu_steps"], reader_stall_cycles=cnt["gvu_reader_stall_cycles"], reader_slots_mean=cnt["gvu_reader_slots_sum"] / cnt["sim_cycles"],
                    bank_reads=grd, bank_writes=gwr, operation_cycles_eligible_to_done=p51._stats(lat), operation_cycles_descriptor_to_done=p51._stats(run_c),
                    outstanding_max=max(int(c["gvu_outstanding"]) for c in cx), matrix_wait_cycles=[cnt["wait_gvu_cycles_p0"], cnt["wait_gvu_cycles_p1"]], tiles_that_wait_for_an_operation=len(G["need"]),
                    same_cycle_read_write_hazards=cnt["same_cycle_read_write_hazards"], finishes_after_the_matrix_by_cycles=max(0, cnt["gvu_last_done_cycle"] - cyc))
    s["l0"].update(feeder_bank_reads=[rd[b] - grd[b] for b in range(nb)], gvu_bank_reads=grd, gvu_bank_writes=gwr)
    tr = s["traffic"]
    tot_c = max(cyc, cnt["gvu_last_done_cycle"])
    for name, dr_, words in (("vector unit (synthetic), reads", "read", rin), ("vector unit (synthetic), writes", "write", win)):      # as every client: what falls into the matrix run
        tr["clients"].append(dict(client=name, direction=dr_, bank_words=words, physical_bytes=words * WB, payload_bytes=words * WB, bank_words_per_cycle=words / cyc, physical_bytes_per_cycle=words * WB / cyc,
                                  payload_bytes_per_cycle=words * WB / cyc, fill=1.0 if words else None))
    tr["clients"][0].update(bank_words=sum(rd) - sum(grd), physical_bytes=(sum(rd) - sum(grd)) * WB, bank_words_per_cycle=(sum(rd) - sum(grd)) / cyc, physical_bytes_per_cycle=(sum(rd) - sum(grd)) * WB / cyc)
    tr["vector_unit_words_after_the_matrix_run"] = dict(read=cnt["gvu_words_read"] - rin, written=cnt["gvu_words_written"] - win)
    tr["clients"][0]["fill"] = tr["clients"][0]["payload_bytes"] / tr["clients"][0]["physical_bytes"] if tr["clients"][0]["physical_bytes"] else None
    rdb = sum(c["physical_bytes"] for c in tr["clients"] if c["direction"] == "read"); wrb = sum(c["physical_bytes"] for c in tr["clients"] if c["direction"] == "write")
    tr.update(total_physical_bytes_per_cycle=(rdb + wrb) / cyc, total_payload_bytes_per_cycle=sum(c["payload_bytes"] for c in tr["clients"]) / cyc, read_utilization=rdb / cyc / tr["read_capacity_bytes_per_cycle"],
              write_capacity_bytes_per_cycle=min(nb, 3 * run["nwl"]) * WB / l0["ACC"], port_time_utilization=((rdb + wrb) / cyc / tr["read_capacity_bytes_per_cycle"]) if not l0["TP"] else None)
    tr["write_utilization"] = wrb / cyc / tr["write_capacity_bytes_per_cycle"]
    exp_r = sum(int(t["words_read"]) for t in gtx); exp_w = sum(int(t["words_written"]) for t in gtx)
    chk["l0_reads_equal_scheduled_words"] = sum(rd) - sum(grd) == sum(int(t["l0_words"]) for t in txn)
    chk["bank_writes"] = sum(wr) == cnt["wbk_words"] + cnt["l0_write_words"] + cnt["gvu_words_written"]
    chk["gvu_words"] = cnt["gvu_words_read"] == exp_r == sum(grd) and cnt["gvu_words_written"] == exp_w == sum(gwr) and rin <= exp_r and win <= exp_w
    chk["gvu_operations"] = cnt["gvu_operations"] == len(gtx) and (G["loop"] or len(gtx) == len(G["ops"]))
    chk["gvu_cycle_counters"] = sum(bits(c["gvu_read_grant"]) for c in cx) == cnt["gvu_words_read"] and sum(bits(c["gvu_write_grant"]) for c in cx) == cnt["gvu_words_written"] and sum(int(c["gvu_done"]) for c in cx) == len(gtx)
    chk["gvu_lane_waits"] = sum(bits(c["gvu_read_valid"]) - bits(c["gvu_read_grant"]) for c in cx) == cnt["gvu_read_lane_wait_cycles"] == sum(int(t["read_wait_lane_cycles"]) for t in gtx)
    chk["gvu_after_commit"] = all(int(t["after_tile"]) < 0 or int(t["first_grant_cycle"]) > int(res["tiles"][int(t["after_tile"])]["completion_cycle"]) for t in gtx)
    chk["no_read_write_hazard"] = cnt["same_cycle_read_write_hazards"] == 0
    s["consistent"] = all(chk.values())
    return res


_B6_CONFIG_OF = B6.config_of


def config_of(res, versions):
    run = res["run"]
    c = _B6_CONFIG_OF(res, versions)
    g, G = run["gv"], run.get("gvu")
    c.update(reproduce=f"python3 tb/p524d.py bench {run['stage']}")
    c["source_sha256_16"]["tb/p524d.py"] = hashlib.sha256(open(os.path.join(ROOT, "tb/p524d.py"), "rb").read()).hexdigest()[:16]
    c["source_sha256_16"]["rtl/l0/l0_vsyn.v"] = hashlib.sha256(open(os.path.join(ROOT, "rtl/l0/l0_vsyn.v"), "rb").read()).hexdigest()[:16]
    c["vector_unit_traffic"] = dict(kind=g["kind"], description=KINDS[g["kind"]], client="rtl/l0/l0_vsyn.v (synthetic; not the vector unit)" if G else None, vector_length_words=g["vl"] if G else None, idle_cycles_per_step=g["gap"] if G else None,
                                    read_arbitration=RARB[g["rarb"]], repeating=bool(G and G["loop"]), operations=len(G["ops"]) if G else 0, regions=G["regions"] if G else None,
                                    tiles_that_wait_for_an_operation=len(G["need"]) if G else 0, write_priority="result writer, vector unit, background writer" if run["wb"]["warb"] == 0 else "round robin")
    return c


def run_dir(run, cfg):
    return os.path.join(OUT, "workloads", run["stage"], run["id"], cfg)


def write_run(res, versions):
    run = res["run"]
    keep, saved = B4.OUT, B4.config_of
    B4.OUT, B4.config_of = OUT, config_of
    try:
        d = B4.write_run(res, versions)
    finally:
        B4.OUT, B4.config_of = keep, saved
    if run.get("gvu"):
        p51._gz(os.path.join(d, "gvu_transactions.csv.gz"), res["gtx_text"])
        shutil.copyfile(run["opts"]["gvufile"], os.path.join(d, "gvu_operations.txt"))
        s, cnt = res["summary"], res["cnt"]
        with open(os.path.join(d, "stall_breakdown.csv"), "a", newline="") as fh:
            w = csv.writer(fh, lineterminator="\n")
            sc = cnt["sim_cycles"]
            for p in (0, 1):
                w.writerow(["overlapping_condition", p, "wait_gvu_cycles", cnt[f"wait_gvu_cycles_p{p}"], round(cnt[f"wait_gvu_cycles_p{p}"] / sc, 6)])
            for k in ("gvu_read_lane_wait_cycles", "gvu_write_lane_wait_cycles", "gvu_busy_cycles", "gvu_reader_stall_cycles"):
                w.writerow(["vector_unit", "", k, cnt[k], round(cnt[k] / sc, 6)])
            for b in range(run["l0"]["NB"]):
                for k in ("reads", "writes"):
                    w.writerow(["vector_unit_l0_bank", b, k, cnt[f"gvu_bank{b}_{k}"], round(cnt[f"gvu_bank{b}_{k}"] / sc, 6)])
    return d


def execute(entries, quiet=False, jobs=6, work=None):
    work = work or WORK
    os.makedirs(work, exist_ok=True)
    W = workloads()
    out = []
    runs = [e["_run"] if "_run" in e else prepare(e, W, work=work) for e in entries]
    res, _ = p51.execute(runs, cfgs=[M2], workdir=work, quiet=True, jobs=jobs)
    for r in res:
        if os.path.exists(os.path.join(work, f"{r['run']['id']}.{M2}.wtx")) and r["cnt"].get("cycles"):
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
                       list=[dict(run_id=r["run"]["id"], workload=r["run"]["workload_id"], organisation=r["run"]["org"], entry=r["run"]["entry"], configuration=r["cfg"], held_out=r["run"]["held"], passed=r["ok"],
                                  cycles=r["summary"].get("elapsed_cycles")) for r in res]),
                  open(os.path.join(OUT, "stages", st + ".json"), "w"), indent=1)
        print(f"stage {st}: {len(res)} runs in {time.time() - t0:.0f} s, {len(bad)} failing or inconsistent")
        rc |= bool(bad)
    return rc


def cmp_model(r):
    """RTL result against the cycle model: -> list of differences"""
    run, c = r["run"], r["cnt"]
    m = model_run(run)
    mc = m["counters"]
    d = []
    if m["cycles"] != c.get("cycles"):
        d.append(("cycles", c.get("cycles"), m["cycles"]))
    rt = [int(t["completion_cycle"]) for t in r["tiles"]]
    if rt != [t["completion_cycle"] for t in m["tiles"]]:
        d.append(("completions", next(((i, a, b["completion_cycle"]) for i, (a, b) in enumerate(zip(rt, m["tiles"])) if a != b["completion_cycle"]), None)))
    if run.get("gvu"):
        gd = [int(t["done_cycle"]) for t in csv.DictReader(io.StringIO(r.get("gtx_text") or open(os.path.join(r.get("_work", WORK), f"{run['id']}.{r['cfg']}.gtx")).read()))]
        if gd != mc["gvu_done"]:
            d.append(("gvu_done", len(gd), len(mc["gvu_done"]), next(((i, a, b) for i, (a, b) in enumerate(zip(gd, mc["gvu_done"])) if a != b), None)))
        for k, mk in (("gvu_words_read", "gvu_words_read"), ("gvu_words_written", "gvu_words_written"), ("gvu_read_lane_wait_cycles", "gvu_read_wait"), ("gvu_write_lane_wait_cycles", "gvu_write_wait"), ("gvu_busy_cycles", "gvu_busy")):
            if c.get(k) != mc[mk]:
                d.append((k, c.get(k), mc[mk]))
        if [c.get("wait_gvu_cycles_p0"), c.get("wait_gvu_cycles_p1")] != mc["gvu_wait"]:
            d.append(("wait_gvu", c.get("wait_gvu_cycles_p0"), c.get("wait_gvu_cycles_p1"), mc["gvu_wait"]))
    return d


# ---------------------------------------------------------------- correctness

VSRTL = ["rtl/l0/l0_bank.v", "rtl/l0/l0_banked.v", "rtl/l0/l0_warb.v", "rtl/l0/l0_reader.v", "rtl/l0/l0_vsyn.v"]
UNIT_VS = [dict(), dict(TP=0, ARB=1), dict(TP=0, ARB=2, RLAT=2), dict(NB=8, WB=4, RARB=2, WARB=2), dict(NB=8, GLG=2, G0=4, TP=0, ARB=2), dict(NL=5, NWL=2, RARB=1, WARB=1), dict(ACC=2), dict(FIXED=1, WFIX=1),
           dict(NB=8, NL=4, NWL=4, FIXED=1, WFIX=1, RB=3)]      # parameter sets of tb/l0/tb_vs.sv
VS_ARGS = [dict(seed=1), dict(seed=2, vl=1, wrp=0, rdp=0, gap=0), dict(seed=3, wrp=14, rdp=14, vl=2), dict(seed=4, vgap=3, gap=9), dict(seed=5, wrp=10, rdp=15, vl=3)]


def reg_entries():
    """8x8 engine runs with result writeback and the vector-unit client: (workload, L0 kind, writeback options, traffic)"""
    T = p51.tiles
    rnd = lambda full, **kw: dict(dict(count=12, m=[1, 8 if full else 4], k=[1, 16], n=[1, 8], res="fresh"), **kw)
    st = dict(count=12, m=4, k=16, n=8, res="resident")
    WL = {"full": T(10, 8, 16, 8, seed=8, pool=3), "split": T(10, 4, 16, 8, full=0, split_both=True, seed=3, pool=3), "shared": T(10, 4, 15, 8, full=0, split_both=True, shared=1, seed=3, pool=3),
          "static": dict(seed=5, segs=[dict(full=0, parts={"0": [dict(st)], "1": [dict(st)]})]),
          "irregular": dict(seed=3, kind="wide", segs=[dict(full=1, parts={"0": [rnd(1)]}), dict(full=0, parts={"0": [rnd(0)], "1": [rnd(0, arr=[0, 20])]})]),
          "special": dict(seed=4, kind="special", segs=[dict(full=0, parts={"0": [rnd(0)], "1": [rnd(0)]})]),
          "chain_split": dict(seed=12, segs=[dict(full=0, parts={"0": [dict(count=8, m=4, k=8, n=8, chain=1, pool=3)], "1": [dict(count=8, m=4, k=8, n=8, chain=1, pool=3)]})]),
          "chain_full": dict(seed=13, segs=[dict(full=1, parts={"0": [dict(count=10, m=8, k=8, n=8, chain=1, pool=3)]})])}
    o = lambda nb, w8, **kw: B3.org("x", nb, w8, **kw)
    KN = {  # name -> (organisation, writeback options, traffic, extra)
        "b4x8_map_v2": (o(4, 2), wb(), gv("map", 2), {}), "b4x8_bin_v1_ra2": (o(4, 2), wb(), gv("bin", 1, 0, 2), {}), "b8x8_red_v4_ra1": (o(8, 2), wb(), gv("red", 4, 0, 1), {}),
        "b4x8_sp_wf_fill_v2g2": (o(4, 2, TP=0, ARB=1), wb(), gv("fill", 2, 2), {}), "b4x8_mix_v3g1": (o(4, 2), wb(), gv("mix", 3, 1), {}), "b4x8_post_v1": (o(4, 2), wb(), gv("post", 1), {}),
        "b8x8_ap_post2_v2": (o(8, 2), wb(rpl="apart"), gv("post2", 2), {}), "b4x8_sp_alt_post_v4": (o(4, 2, TP=0, ARB=2), wb(), gv("post", 4), {}), "b4x8_acc2_map_v1g2": (o(4, 2, ACC=2), wb(), gv("map", 1, 2), {}),
        "b4x8_r2_bin_v2": (o(4, 2, RLAT=2), wb(), gv("bin", 2), {}), "b4x8_stall_post_v2": (o(4, 2), wb(), gv("post", 2), dict(stall=1)), "b4x8_rr_map_v4": (o(4, 2), wb(warb=1), gv("map", 4), {}),
        "b4x8_chain_v1": (o(4, 2), wb(), gv("chain", 1), {}), "b8x8_sp_wf_chain_v4": (o(8, 2, TP=0, ARB=1), wb(), gv("chain", 4), {}),
    }
    E = []
    for kn, (od, w, g, ex) in KN.items():
        for wn in WL:
            if (g["kind"] == "chain") != wn.startswith("chain"):
                continue
            ww = dict(w, fmt="bf16") if wn.startswith("chain") or wn == "special" else w
            E.append(dict(dict(stage="regress", workload=wn, org=kn, orgdef=od, wb=ww, gv=g, F=4, cv="shared", bp="free", cfg=M2, held=False, cap=65536, id=f"reg_{wn}__{kn}"), **ex))
    W = {wn: dict(R=8, C=8, KMAX=16, spec=sp, opts={}, seed=1, why="regression") for wn, sp in WL.items()}
    return E, W


def reg_dma():
    """8x8 engine runs with DMA refill (phase 5.2.4b), result writeback and the client: the three write clients and the two read clients together"""
    E5, W5 = B5.reg_entries()
    want = {"reg_fresh__b4x8_d256": gv("map", 2), "reg_weight__b4x8_d64": gv("post", 2), "reg_split__b4x8_d256": gv("bin", 1, 0, 1), "reg_split_weight__b4x8_sp_wf_d128_warm": gv("post", 4), "reg_act__b8x8_sp_d256l2": gv("red", 2, 1),
            "reg_chain__b4x8_d256": gv("chain", 2), "reg_n5__b4x8_naive_d172": gv("post2", 1), "reg_fresh__b4x8_r2_d32": gv("fill", 2, 1)}
    return [(dict(e, id=e["id"] + "__" + gname(want[e["id"]]), l0cap=8192), want[e["id"]]) for e in E5 if e["id"] in want], W5


def unit_run():
    tmp = tempfile.mkdtemp(prefix="p524du_")
    out = []

    def one(i):
        exe = B4.unit_build("tb_vs", UNIT_VS[i], os.path.join(tmp, f"u{i}"), VSRTL)
        rows = []
        for a in VS_ARGS:
            ok, cnt, errs = B3.unit_run(exe, a)
            rows.append(dict(parameters=UNIT_VS[i], args=a, passed=ok, errors=errs, **{k: cnt.get(k) for k in ("cycles", "operations", "words_read", "words_written", "competitor_words_written", "competitor_words_read",
                                                                                                        "read_lane_wait_cycles", "write_lane_wait_cycles", "in_place_operations", "write_write_conflict_cycles")}))
        return rows

    with ThreadPoolExecutor(6) as ex:
        for rows in ex.map(one, range(len(UNIT_VS))):
            out += rows
    shutil.rmtree(tmp, ignore_errors=True)
    return out


def regress():
    t0 = time.time()
    U = unit_run()
    ubad = [u for u in U if not u["passed"]]
    for u in ubad:
        print("UNIT FAIL", u["parameters"], u["args"], u["errors"])
    tmp = tempfile.mkdtemp(prefix="p524d_")
    E, W = reg_entries()
    runs = [prepare(e, W, work=tmp) for e in E]
    D, W5 = reg_dma()
    druns = [prepare_dma(e, g, W5, work=tmp) for e, g in D]
    res, _ = p51.execute(runs + druns, cfgs=[M2], workdir=tmp, quiet=True)
    bad = mm = cmp_n = 0
    for r in res:
        isd = bool(r["run"].get("dma"))
        r["_work"] = tmp
        if r["ok"] and r["cnt"].get("cycles") and not isd:
            extend(r, tmp)
        elif not isd:
            r["summary"]["consistent"] = False
        okc = r["ok"] and (isd or r["summary"]["consistent"])
        bad += not okc
        if not okc:
            print("ENGINE FAIL", r["run"]["id"], r["errors"][:2], [k for k, v in r["summary"].get("consistency", {}).items() if not v])
        elif not any(x in r["run"]["id"] for x in ("irregular", "special", "stall")):
            d = cmp_model(r)
            cmp_n += 1; mm += bool(d)
            if d:
                print("MODEL DIFFERS", r["run"]["id"], d[:3])
    good = [r for r in res if r["ok"]]
    sm = lambda f: sum(f(r) for r in good)
    c = lambda k: sm(lambda r: r["cnt"].get(k, 0))
    rec = dict(unit=dict(bench="tb/l0/tb_vs.sv", runs=len(U), failing=len(ubad), parameter_sets=len(UNIT_VS), operations=sum(u["operations"] or 0 for u in U), words_read=sum(u["words_read"] or 0 for u in U),
                         words_written=sum(u["words_written"] or 0 for u in U), in_place_operations=sum(u["in_place_operations"] or 0 for u in U), read_lane_wait_cycles=sum(u["read_lane_wait_cycles"] or 0 for u in U),
                         write_lane_wait_cycles=sum(u["write_lane_wait_cycles"] or 0 for u in U), competitor_words_written=sum(u["competitor_words_written"] or 0 for u in U), list=U),
               engine=dict(bench="tb/mx/tb_mxs.sv, 8x8, KMAX 16, result writeback, the vector-unit client", runs=len(res), failing=bad, model_compared=cmp_n, model_differs=mm, kinds=len({r["run"]["org"] for r in res if not r["run"].get("dma")}),
                           runs_with_dma=len(druns), tiles=c("tiles"), result_rows=c("wbk_rows"), gvu_operations=c("gvu_operations"), gvu_words_read=c("gvu_words_read"), gvu_words_written=c("gvu_words_written"),
                           gvu_read_lane_wait_cycles=c("gvu_read_lane_wait_cycles"), gvu_write_lane_wait_cycles=c("gvu_write_lane_wait_cycles"), matrix_wait_for_gvu_cycles=c("wait_gvu_cycles_p0") + c("wait_gvu_cycles_p1"),
                           dma_words=c("dma_words"), same_cycle_read_write_hazards=c("same_cycle_read_write_hazards"),
                           list=[dict(run=r["run"]["id"], passed=r["ok"], consistent=r["summary"].get("consistent") if not r["run"].get("dma") else None, cycles=r["cnt"].get("cycles"), tiles=r["cnt"].get("tiles"),
                                      gvu_operations=r["cnt"].get("gvu_operations")) for r in res]))
    _record(regress=rec)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"unit {len(U)} runs {len(ubad)} failing; engine {len(res)} runs ({len(druns)} with DMA) {bad} failing, model differs on {mm} of {cmp_n}; {time.time() - t0:.0f} s")
    return 1 if (bad or mm or ubad) else 0


def _record(**kw):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "rtl_tests.json")
    cur = json.load(open(path)) if os.path.exists(path) else {}
    cur.update(kw, tools=p51.tool_versions())
    json.dump(cur, open(path, "w"), indent=1)


MUTANTS = [  # (file, old, new, what, expected)
    ("rtl/l0/l0_vsyn.v", "wire [BUSB*8-1:0] val = two ? (hold ^ o_data) : (fn ? ~o_data : o_data);", "wire [BUSB*8-1:0] val = two ? o_data : (fn ? ~o_data : o_data);", "a binary operation forgets its first source", "detected"),
    ("rtl/l0/l0_vsyn.v", "assign o_ready = !o_last || !wr || wfree;", "assign o_ready = 1'b1;", "a step is taken while words of the step before are still waiting for their banks", "detected"),
    ("rtl/l0/l0_vsyn.v", "wire done_now = act && (!rd || cleft == 0) && (!wr || wleft == 0) && wfree;", "wire done_now = act && (!rd || cleft == 0) && (!wr || wleft == 0);", "an operation is reported done before its last words are granted", "detected"),
    ("rtl/l0/l0_vsyn.v", "a0 <= a0 + nwr[AWD-1:0]; a1 <= a1 + nwr[AWD-1:0];", "a0 <= a0 + nwr[AWD-1:0];", "the second source stream does not advance", "detected"),
    ("rtl/l0/l0_vsyn.v", "      if ((step_rw || step_f) && i < nws) lv[i] <= 1'b1;", "      if ((step_rw || step_f) && i <= nws) lv[i] <= 1'b1;", "a step requests one write lane too many", "detected"),
    ("rtl/l0/l0_vsyn.v", "  wire dsc_last = !two || ph;", "  wire dsc_last = 1'b1;", "the first beat of a binary operation's step is taken for the whole step", "detected"),
    ("rtl/l0/l0_vsyn.v", "      la[i2] <= phys(ad + i2[AWD-1:0], glg[11:8], g0[23:16]);", "      la[i2] <= phys(ad + i2[AWD-1:0], glg[3:0], g0[7:0]);", "the destination is addressed in the first source's address space", "detected"),
    ("rtl/l0/l0_vsyn.v", "    if (take) chk <= {chk[30:0], chk[31]} ^ fold;", "    if (take && o_last) chk <= {chk[30:0], chk[31]} ^ fold;", "the checksum leaves out the first source of a binary operation", "detected"),
    ("rtl/l0/l0_vsyn.v", "else begin ph <= 1'b0; a0 <= a0 + nwr[AWD-1:0]; a1 <= a1 + nwr[AWD-1:0]; rleft <= rleft - nwr; gapc <= cfg_gap; end", "else begin ph <= 1'b0; a0 <= a0 + nwr[AWD-1:0]; a1 <= a1 + nwr[AWD-1:0]; rleft <= rleft - nwr; gapc <= 8'd0; end",
     "the idle cycles after a step are not kept (timing only: must NOT fail a functional check)", "silent"),
    ("rtl/l0/l0_banked.v", "c = (NRC > 1 && (RARB == 2 || (RARB == 0 && rrc[b]) || (RARB == 3 && rwt[b] >= RBND))) ? (NRC - 1 - cc) : cc;", "c = (NRC > 1 && (RARB == 1 || (RARB == 0 && rrc[b]) || (RARB == 3 && rwt[b] >= RBND))) ? (NRC - 1 - cc) : cc;",
     "the two fixed read priorities are exchanged (both are correct: must NOT fail a functional check)", "silent"),
    ("rtl/l0/l0_banked.v", "            if (!hit) begin hit = 1'b1; gx = x; end\n            else if ((x / NL) != (gx / NL)) other = 1'b1;", "            if (!hit) begin hit = 1'b1; gx = x; end\n            else if ((x / NL) != (gx / NL)) begin other = 1'b1; rq_grant[x] = 1'b1; end",
     "a bank grants a read to two clients in one cycle", "detected"),
]
LIST_MUTANTS = [  # (what, function on the operation list, where it must be found)
    ("the result regions are released without waiting for their operations (the list's D lines are dropped)", lambda G: G.update(need={}), "bench"),
    ("an operation's destination is another tile's result region", lambda G: G["ops"][1].update(d=G["ops"][3]["s0"], glg=[G["ops"][1]["glg"][0], G["ops"][1]["glg"][1], G["ops"][3]["glg"][0]],
                                                                                              g0=[G["ops"][1]["g0"][0], G["ops"][1]["g0"][1], G["ops"][3]["g0"][0]]), "list check"),
    ("an operation is listed for a tile other than the one whose commit it waits for", lambda G: G["ops"][2].update(pre=G["ops"][4]["pre"]), "list check"),
]


def mutants():
    t0 = time.time()
    for fn, old, new, what, exp in MUTANTS:
        assert open(os.path.join(ROOT, fn)).read().count(old) == 1, (fn, old[:60])
    tmp = tempfile.mkdtemp(prefix="p524dm_")
    E, W = reg_entries()
    want = ("reg_split__b4x8_map_v2", "reg_full__b4x8_bin_v1_ra2", "reg_static__b8x8_ap_post2_v2", "reg_shared__b4x8_mix_v3g1", "reg_chain_split__b4x8_chain_v1", "reg_split__b8x8_red_v4_ra1", "reg_full__b4x8_r2_bin_v2")
    pick = [e for e in E if e["id"] in want]
    assert len(pick) == len(want)
    runs = [prepare(e, W, work=tmp) for e in pick]
    UP = (UNIT_VS[0], UNIT_VS[4], UNIT_VS[5])

    def one(i):
        fn, old, new, what, exp = MUTANTS[i]
        src = os.path.join(tmp, f"m{i}_" + os.path.basename(fn))
        open(src, "w").write(open(os.path.join(ROOT, fn)).read().replace(old, new))
        hits = []
        for ui, par in enumerate(UP):
            try:
                exe = B4.unit_build("tb_vs", par, os.path.join(tmp, f"mu{i}_{ui}"), [src if s_ == fn else s_ for s_ in VSRTL])
            except RuntimeError as ex:
                return i, ["BUILD ERROR " + str(ex)[-300:]]
            for a in VS_ARGS[:3]:
                ok, cnt, errs = B3.unit_run(exe, a)
                if not ok:
                    hits.append(f"unit bench: {errs[0][:110] if errs else 'FAIL (no completion)'}")
                    return i, hits
        for run in runs:
            feed = run["feed"]
            mdir = os.path.join(tmp, f"me{i}_{run['id']}")
            par = dict(R=8, C=8, KMAX=16, RW=4, CW=4, KW=5, OVL=2, F=4, FW=3)
            par.update({k: feed[k] for k in p51.FEED_KEYS if k in feed and (feed[k] or k in ("L0TP", "L0MAP"))})
            srcs = ["tb/mx/tb_mxs.sv"] + [src if s_ == fn else s_ for s_ in p51.SRC[2] + p51.COMMON]
            rb = subprocess.run(["verilator"] + p51.VFLAGS + ["-DMXS"] + [f"-G{k}={v}" for k, v in par.items()] + ["--Mdir", mdir, "--top-module", "tb_mxs"] + srcs + ["-o", "sim"], cwd=ROOT, capture_output=True, text=True)
            if rb.returncode:
                hits.append("BUILD ERROR " + (rb.stdout + rb.stderr)[-300:]); break
            r = p51.run_one(dict(run, opts=dict(run["opts"], maxcyc=60000)), M2, tmp, exe=os.path.join(mdir, "sim"))
            if not r["ok"]:
                hits.append(f"engine {run['id']}: {r['errors'][0][:110] if r['errors'] else 'FAIL (no completion)'}")
                break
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
    # operation lists with a seeded error: on a run whose vector unit is slower than the tiles
    le = next(e for e in E if e["id"] == "reg_full__b4x8_post_v1")
    lout = []
    for k, (what, fn_, where) in enumerate(LIST_MUTANTS):
        run = prepare(dict(le, id=f"lm{k}"), W, work=tmp)
        G = run["gvu"]
        fn_(G)
        for o_ in G["ops"]:                         # the banks follow the changed addresses
            nb_ = run["l0"]["NB"]
            o_["db"] = [_phys(o_["d"] + i, o_["glg"][2], o_["g0"][2], nb_) % nb_ for i in range(o_["words"])]
        static = check_ops(run, G)
        write_gvu(G, run["opts"]["gvufile"])
        r = p51.run_one(dict(run, opts=dict(run["opts"], maxcyc=60000)), M2, tmp)
        found = ("list check: " + static[0]) if static else None
        benchf = (r["errors"][0][:120] if r["errors"] else "FAIL") if not r["ok"] else None
        good = bool(static) if where == "list check" else bool(benchf)
        ok_all &= good
        line = f"operation list: {what}: " + ("; ".join(x for x in (found, "bench: " + benchf if benchf else None) if x) or "not detected") + ("" if good else "   <-- UNEXPECTED")
        lout.append(line); print(line[:260])
    _record(mutants=dict(results=out, list_results=lout, all_as_expected=ok_all, seeded=len(MUTANTS), detected=sum("detected (" in l for l in out), seeded_lists=len(LIST_MUTANTS),
                         benches="tb/l0/tb_vs.sv on three parameter sets, then seven 8x8 engine runs with the client; operation lists on one 8x8 run with a slow vector unit"))
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"{len(MUTANTS)} seeded bugs and {len(LIST_MUTANTS)} seeded list errors, as expected: {ok_all}; {time.time() - t0:.0f} s")
    return 0 if ok_all else 1


def earlier():
    """phases 5.1 to 5.2.4c on the current bench, RTL and model (the banked L0 has a read-arbitration parameter, the bench a read / write hazard check and a third write client)"""
    E = ["results/phase5_1", "results/phase5_2_1", "results/phase5_2_2", "results/phase5_2_3", "results/phase5_2_4a", "results/phase5_2_4b", "results/phase5_2_4c"]
    dirty = subprocess.run(["git", "status", "--porcelain"] + E, cwd=ROOT, capture_output=True, text=True).stdout.strip()
    cmds = [("phase 5.1: engine regression", ["tb/p51.py", "regress"]), ("phase 5.2.2: the default feeder against the phase-5.2.1 runs", ["tb/p522.py", "verify"]),
            ("phase 5.2.2: feeder regression", ["tb/p522.py", "regress"]), ("phase 5.2.3: L0 unit bench and the engine on every kind of L0", ["tb/p523.py", "regress"]),
            ("phase 5.2.3: seeded bugs in the banked L0", ["tb/p523.py", "mutants"]),
            ("phase 5.2.4a: unit benches and the engine with result writeback", ["tb/p524a.py", "regress"]), ("phase 5.2.4b: DMA unit bench and the engine with DMA refill", ["tb/p524b.py", "regress"]),
            ("phase 5.2.4c: the engine with converter candidates and FIFO depths", ["tb/p524c.py", "regress"])]
    out = []
    for what, c in cmds:
        r = subprocess.run([sys.executable] + c, cwd=ROOT, capture_output=True, text=True)
        lines = [l for l in r.stdout.splitlines() if l.strip()]
        out.append(dict(what=what, command="python3 " + " ".join(c), exit_code=r.returncode, last_line=lines[-1] if lines else ""))
        print(f"{what}: rc {r.returncode}: {out[-1]['last_line'][:160]}", flush=True)
    changed = [l[3:] for l in subprocess.run(["git", "status", "--porcelain"] + E, cwd=ROOT, capture_output=True, text=True).stdout.splitlines() if l.startswith(" M")]
    if not dirty and changed:
        subprocess.run(["git", "checkout", "--"] + changed, cwd=ROOT)
    tmp = tempfile.mkdtemp(prefix="p524de_")
    rep = []
    P4 = [e for e in B4.plan() if B4.run_id(e) in ("resident_k32__b4x64__padded__wb", "split_k32_stag__b4x64_sp_wf__padded__wb", "chain_full__b8x64_sp__padded__wbbf", "t64_split_k128__b8x64_sp__padded__wb")]
    for r in B4.execute([dict(e, _run=B4.prepare(e, B4.workloads(), work=tmp)) for e in P4], quiet=True, work=tmp):
        ref = json.load(open(os.path.join(B4.run_dir(r["run"], M2), "summary.json")))["elapsed_cycles"]
        rep.append(dict(phase="5.2.4a", run=r["run"]["id"], cycles=r["summary"].get("elapsed_cycles"), committed_cycles=ref, equal=r["ok"] and r["summary"].get("elapsed_cycles") == ref))
    P5 = [e for e in B5.plan() if B5.run_id(e) in ("resident__b4x64__compiler__d64", "split_fresh__b8x64_sp_wf__compiler__d256", "fresh__b4x64__naive__d172", "t64_fresh__b4x64__compiler__d172")]
    for r in B5.execute([dict(e, _run=B5.prepare(e, B5.workloads(), work=tmp)) for e in P5], quiet=True, work=tmp):
        ref = json.load(open(os.path.join(B5.run_dir(r["run"], M2), "summary.json")))["elapsed_cycles"]
        rep.append(dict(phase="5.2.4b", run=r["run"]["id"], cycles=r["summary"].get("elapsed_cycles"), committed_cycles=ref, equal=r["ok"] and r["summary"].get("elapsed_cycles") == ref))
    P6 = [e for e in B6.plan() if B6.run_id(e) in ("resident_k32__b8x64_sp__wb_ap__f8__shared", "split_static_o1__b8x64__wb__f4__sticky", "split_static_o1__b8x64__wb__f16__two", "t64_split_static_o1__b8x64__wb__f4__feedback")]
    for r in B6.execute([dict(e, _run=B6.prepare(e, B6.workloads(), work=tmp)) for e in P6], quiet=True, work=tmp):
        ref = json.load(open(os.path.join(B6.run_dir(r["run"], M2), "summary.json")))["elapsed_cycles"]
        rep.append(dict(phase="5.2.4c", run=r["run"]["id"], cycles=r["summary"].get("elapsed_cycles"), committed_cycles=ref, equal=r["ok"] and r["summary"].get("elapsed_cycles") == ref))
    shutil.rmtree(tmp, ignore_errors=True)
    okall = all(o["exit_code"] == 0 for o in out) and all(x["equal"] for x in rep) and len(rep) == 12
    json.dump(dict(what="the regressions of phases 5.1 to 5.2.4c re-run on the bench, RTL and model as changed by phase 5.2.4d (a read-arbitration parameter in the banked L0, a third write client and a second read client in the "
                        "bench, a check that no word is read and written in the same cycle), and samples of the phase-5.2.4a, 5.2.4b and 5.2.4c runs re-simulated",
                   all_pass=okall, checks=out, resimulated=rep, records_rewritten_by_the_commands_and_restored=changed if not dirty else [], command="python3 tb/p524d.py earlier", tools=p51.tool_versions()),
              open(os.path.join(OUT, "earlier_phases.json"), "w"), indent=1)
    print(f"re-simulated samples: {sum(x['equal'] for x in rep)} of {len(rep)} equal")
    return 0 if okall else 1


def smoke():
    tmp = tempfile.mkdtemp(prefix="p524ds_")
    exe = B4.unit_build("tb_vs", UNIT_VS[2], os.path.join(tmp, "u"), VSRTL)
    ub = [a for a in VS_ARGS[:2] if not B3.unit_run(exe, a)[0]]
    E, W = reg_entries()
    pick = [e for e in E if e["id"] in ("reg_split__b4x8_map_v2", "reg_full__b4x8_post_v1", "reg_irregular__b8x8_ap_post2_v2", "reg_chain_split__b4x8_chain_v1", "reg_shared__b8x8_red_v4_ra1")]
    res = execute([dict(e, _run=prepare(e, W, work=tmp)) for e in pick], quiet=True, work=tmp)
    bad = [r["run"]["id"] for r in res if not r["ok"] or not r["summary"].get("consistent")]
    print(f"vector-unit client: unit bench {len(ub)} failing; engine with the client: {len(res)} runs, {len(bad)} failing {bad}")
    shutil.rmtree(tmp, ignore_errors=True)
    return 1 if (bad or ub) else 0


def dev(args):
    """development aid: RTL against the model on chosen plan entries that are not held out"""
    P = [e for e in plan() if all(a in run_id(e) for a in args) and not e["held"]]
    res = execute(P, quiet=True)
    for r in res:
        d = cmp_model(r) if r["cnt"].get("cycles") else ["no result"]
        s = r["summary"]
        print(f"{r['run']['id']:52s} {'PASS' if r['ok'] else 'FAIL'} cons {s.get('consistent')} cycles {r['cnt'].get('cycles')} gvu ops {r['cnt'].get('gvu_operations')} rd {r['cnt'].get('gvu_words_read')} "
              f"model {'EQUAL' if not d else d[:3]} {r['errors'][:2]} {[k for k, v in s.get('consistency', {}).items() if not v]}")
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
