#!/usr/bin/env python3
"""Phase 5.2.4c harness: result FIFO depth and converter contention (docs/56).

    python3 tb/p524c.py plan                the run matrix
    python3 tb/p524c.py predict             cycle model on every planned run -> results/phase5_2_4c/predictions.json
                                            (committed BEFORE the RTL runs; `held_out` marks configurations of a kind the
                                            model was never compared with when it was written)
    python3 tb/p524c.py bench <stage>|all   RTL simulation of a stage -> results/phase5_2_4c/workloads/<stage>/<run>/<configuration>/
    python3 tb/p524c.py regress             small engine runs on every converter candidate and FIFO depth -> results/phase5_2_4c/rtl_tests.json
    python3 tb/p524c.py mutants             seeded bugs in the converter candidates and the FIFO's dual push
    python3 tb/p524c.py earlier             phases 5.1 to 5.2.4b on the current sources -> earlier_phases.json
    python3 tb/p524c.py smoke               a few small runs, nothing written: the CI step

A run = (workload, L0 organisation and result writeback options of phase 5.2.4a, result FIFO depth, converter candidate).
The backpressure on the result path is what the L0 write path produces (result rows that share banks, single-port banks
that read first, a second writer with round-robin arbitration, banks that accept every second cycle): no random sink.
Operands are preloaded pools as in phase 5.2.4a, so that the result path and the converter are the only variables.
Evidence class of the bench output: RTL_SIMULATED.
"""
from __future__ import annotations

import csv, hashlib, io, json, math, os, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(__file__))
import p51, p521, p522, p523 as B3, p524a as B4  # noqa: E402
from model.aixv2 import p522_model as M, l0c  # noqa: E402

OUT = os.path.join(ROOT, "results", "phase5_2_4c")
WORK = os.path.join(ROOT, "tb", "p524c_work")
M2 = p522.M2
wb = B4.wb
STAGES = {
    "fifo": "Result FIFO depth, 1 to 16 rows (24 and 32 where 16 is not enough), under five kinds of L0 write backpressure",
    "converter": "Converter contention in SPLIT mode: the shared bank (alternating or staying), static staggered starts, contention-aware issue by the sequencer, a converter bank per partition",
    "scale": "32x32 and the 64x64 target",
}
DEPTHS = (1, 2, 3, 4, 6, 8, 12, 16)
# backpressure scenarios: name -> (organisation, writeback options, what makes result rows wait)
BP = {
    "free": ("b4x64", wb(), "4 x 64 1R1W, results among the operands: nothing makes a result row wait"),
    "apart2": ("b8x64_sp", wb(rpl="apart"), "8 x 64 single-port, results in two banks of their own: a row takes two cycles"),
    "rdfirst": ("b4x64_sp", wb(), "4 x 64 single-port, reads first: rows wait while operand beats hold the banks"),
    "rr4": ("b4x64", wb(bg=4, lanes=4, warb=1), "4 x 64 1R1W with a four-lane writer and round-robin write arbitration: rows lose banks to the writer"),
    "acc2": ("b4x64_acc2", wb(), "4 x 64 1R1W banks that accept an access every second cycle: a row every two cycles"),
}
# converter candidates: name -> (NCB, CARB, cvpol, cvgap, what)
CV = {
    "shared": (1, 0, 0, 0, "one converter bank, alternating between the partitions row by row (the phase-5.1 engine)"),
    "sticky": (1, 1, 0, 0, "one converter bank, staying with the partition served last while it has final rows"),
    "predict": (1, 0, 1, 2, "one converter bank; the sequencer holds a tile of partition 1 back while its predicted drain window (from the launches it observes) overlaps one of partition 0's, with two cycles of margin"),
    "feedback": (1, 0, 2, 0, "one converter bank; the sequencer starts partition 1's next tile later by the number of cycles in which both partitions wanted the converter"),
    "two": (2, 0, 0, 0, "a converter bank per partition and a result FIFO that takes two rows per cycle"),
}


# phase offset between the partitions of a SPLIT workload whose operands are resident (nothing is loaded after the first tile): the delay of
# partition 0's second tile that produces it (found with the cycle model; the offset is measured again in every run)
OFFS16 = {1: 70, 2: 68, 4: 66, 6: 64, 10: 60}
OFFS64 = {1: 287, 2: 284, 6: 280, 14: 272, 30: 256}


def workloads():
    W = B4.workloads()
    mk = lambda R, C, **kw: dict(R=R, C=C, KMAX=128, opts={}, seed=1, **kw)
    ph = lambda g, a: {"0": [dict(g, arr_at={"1": a}) if a else dict(g)], "1": [dict(g)]}
    st = dict(count=32, m=8, k=32, n=16, res="resident")
    W["split_static"] = mk(16, 16, spec=dict(seed=81, segs=[dict(full=0, parts=ph(st, 0))]), why="SPLIT 8 x 32 x 16, both operands resident in both partitions; the partitions are a load time apart (24 cycles), as the one feeder port leaves them", ref=None)
    for d, a in OFFS16.items():
        W[f"split_static_o{d}"] = mk(16, 16, spec=dict(seed=81, segs=[dict(full=0, parts=ph(st, a))]), why=f"the same tiles with the partitions {d} cycle(s) apart (a tile drains 8 rows)", ref=None)
    t = dict(count=16, m=32, k=128, n=64, res="resident")
    W["t64_split_static"] = mk(64, 64, spec=dict(seed=82, segs=[dict(full=0, parts=ph(t, 0))]), why="64x64 target: SPLIT 32 x 128 x 64, both operands resident, the partitions a load time apart (96 cycles)", ref=None)
    for d, a in OFFS64.items():
        W[f"t64_split_static_o{d}"] = mk(64, 64, spec=dict(seed=82, segs=[dict(full=0, parts=ph(t, a))]), why=f"the same tiles with the partitions {d} cycle(s) apart (a tile drains 32 rows)", ref=None)
    s3 = dict(count=12, m=16, k=64, n=32, res="resident")
    W["s32_split_static_o1"] = mk(32, 32, spec=dict(seed=84, segs=[dict(full=0, parts=ph(s3, 142))]), why="32x32: SPLIT 16 x 64 x 32, both operands resident, the partitions about in phase", ref=None)
    return W


def ent(stage, wl, bp="free", F=4, cv="shared", org=None, w=None, held=False):
    o, ww, _ = BP[bp]
    return dict(stage=stage, workload=wl, bp=bp, org=org or o, wb=w or ww, F=F, cv=cv, cfg=M2, held=held)


def plan():
    P, seen = [], set()

    def add(*a, **k):
        e = ent(*a, **k)
        if run_id(e) not in seen:
            seen.add(run_id(e)); P.append(e)

    for wl in ("resident_k32", "fresh_k32", "split_resident_k32", "split_k32_stag", "split_static_o1"):
        for bp in BP:
            for F in DEPTHS + ((24, 32) if bp in ("apart2", "rr4", "acc2") else ()):
                add("fifo", wl, bp, F, held=(F in (3, 12) and bp == "acc2"))
    for d in (1, 2, 4, 6, 10):                                                # the partitions d cycles apart: every candidate, two FIFO depths, four and eight banks
        for cv in CV:
            for F in (4, 16):
                for o in ("b4x64", "b8x64"):
                    add("converter", f"split_static_o{d}", "free", F, cv, org=o)
    for wl in ("split_static", "split_resident_k32", "split_shared_k32", "split_k32"):      # workloads as the one feeder port leaves them: a load time apart
        for cv in CV:
            add("converter", wl, "free", 4, cv)
            add("converter", wl, "free", 4, cv, org="b8x64")
    for F in (1, 2, 8, 32):
        add("converter", "split_static_o1", "free", F, "two", org="b8x64")
        add("converter", "split_static_o1", "free", F, "shared", org="b8x64")
    add("converter", "split_static_o1", "apart2", 16, "two", held=True)
    add("converter", "split_static_o1", "rdfirst", 4, "feedback", held=True)
    add("converter", "split_static_o2", "rr4", 8, "sticky", held=True)
    for cv in ("shared", "feedback", "two"):
        add("scale", "s32_split_static_o1", "free", 4, cv, org="b8x64", held=True)
    for wl in ("t64_fresh_k128", "t64_resident_k128"):
        for F in (1, 2, 4, 16):
            add("scale", wl, "free", F, held=True)
        for F in (4, 16, 32, 64):
            add("scale", wl, "apart2", F, held=True)
    for d in (1, 6, 14, 30):
        for cv in CV:
            for o in ("b4x64", "b8x64"):
                add("scale", f"t64_split_static_o{d}", "free", 4, cv, org=o, held=True)
    for cv in ("shared", "two"):
        for F in (16, 32):
            add("scale", "t64_split_static_o1", "free", F, cv, org="b8x64", held=True)
    for wl in ("t64_split_static", "t64_split_k128"):
        for cv in ("shared", "feedback", "two"):
            add("scale", wl, "free", 4, cv, held=True)
    return P


def run_id(e):
    return f"{e['workload']}__{e['org']}__{B4.wbname(e['wb'])}__f{e['F']}__{e['cv']}"


def prepare(e, W=None, files=True, work=None):
    W = W or workloads()
    lay = "bank_aware" if e["wb"]["rpl"] == "apart" else "bank_half" if e["wb"]["rpl"] == "half" else "padded"
    be = dict(stage=e["stage"], workload=e["workload"], org=e["org"], layout=lay, wb=e["wb"], cfg=M2, held=e["held"], id=e.get("id") or run_id(e))
    for k in ("orgdef", "cap", "stall"):
        if k in e:
            be[k] = e[k]
    run = B4.prepare(be, W, files=files, work=work or WORK)
    ncb, carb, cvpol, cvgap, _ = CV[e["cv"]]
    run["F"] = e["F"]
    if ncb != 1:
        run["feed"]["NCB"] = ncb
    if carb:
        run["feed"]["CARB"] = carb
    if cvpol:
        run["opts"].update(cvpol=cvpol, cvgap=cvgap)
    run.update(cv=e["cv"], bp=e["bp"], entry={k: v for k, v in e.items() if not k.startswith("_") and k != "orgdef"}, role="primary")
    return run


def model_run(run, cfg=M2):
    feed = {k: v for k, v in run["feed"].items() if k in ("NP", "BW", "PF", "BWR", "TOPO", "DENSE")}
    o = {k: v for k, v in run["opts"].items() if k in ("ldgap", "ldpol", "ldord", "ldskip", "cvpol", "cvgap")}
    l0 = run["l0"]
    ncb, carb = CV[run["cv"]][:2]
    wbk = dict(F=run["F"], NWL=run["nwl"], WARB=run["wb"]["warb"], WFIX=run["wb"]["wfix"], rows={t: d["banks"] for t, d in run["resmap"]["tiles"].items()}, NCB=ncb, CARB=carb)
    return M.simulate(run["jobs"], run["R"], run["C"], KMAX=run["KMAX"], nc=2, feed=feed, opts=o, l0=dict(l0, NL=l0c.lanes(l0, l0["_bus"])), sched=run["sched"]["beats"],
                      writer=dict(run["wopts"], WB=l0["WB"]), wback=wbk)


# ---------------------------------------------------------------- predictions

def pred_of(run, r, e):
    c = r["counters"]
    return dict(run_id=run["id"], stage=e["stage"], configuration=e["cfg"], held_out=e["held"], cycles=r["cycles"], compute_starts=[t["compute_start_cycle"] for t in r["tiles"]],
                completions=[t["completion_cycle"] for t in r["tiles"]], drain_starts=[t["drain_start_cycle"] for t in r["tiles"]], fifo_full_cycles=c["fifo_full"], wbk_lane_wait_cycles=c["wbk_lane_wait"],
                wbk_result_path_hold_cycles=c["wbk_hold"], converter_contention_cycles=c["conv_contention"], wait_converter_slot_cycles=[c["act"][p][M.A_CVW] for p in (0, 1)], frozen_cycles=c["frozen"],
                l0_bank_writes=c["l0_bank_writes"], l0_bank_conflict_cycles=c["l0_bank_conflicts"])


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
    cur.update(what="predictions of the phase-5.2.4c RTL runs (python3 tb/p524c.py predict), committed before the RTL simulation of the stages",
               evidence="CYCLE_SIMULATED (model/aixv2/p522_model.py simulate with the result FIFO depth and dual push, the converter banks and arbitration, and the sequencer's contention-aware issue)",
               held_out="runs marked held_out use a kind of configuration the model had not been compared with in RTL when it was written: every 32x32 and 64x64 run, FIFO depths 3 and 12 on banks that accept every second "
                        "cycle, two converter banks with results in banks of their own, the feedback policy on single-port banks that read first, and staying arbitration beside a four-lane writer",
               development="while the model was written it was compared with RTL on the 8x8 regression and on about forty 16x16 runs of this plan (split_static with and without phase offsets on 4 x 64 and 8 x 64 with every candidate at "
                           "depths 4 and 16, split_resident_k32 and resident_k32 with results apart at every depth, fresh_k32 with the round-robin writer); those are not held out",
               model_sha256_16=hashlib.sha256(open(os.path.join(ROOT, "model/aixv2/p522_model.py"), "rb").read()).hexdigest()[:16])
    json.dump(cur, open(path, "w"), indent=1, sort_keys=True)
    print(f"{len(res)} predictions in {time.time() - t0:.0f} s -> {os.path.relpath(path, ROOT)}")
    return 0


# ---------------------------------------------------------------- RTL runs

def _streak(flags):
    best = cur = 0
    for f in flags:
        cur = cur + 1 if f else 0
        best = max(best, cur)
    return best


def extend(res, work=None):
    work = work or WORK
    B4.extend(res, work)
    s, cnt, run = res["summary"], res["cnt"], res["run"]
    chk = s["consistency"]
    F = run["F"]
    cx = list(csv.DictReader(io.StringIO(res["cx_text"])))
    cyc = len(cx)
    lv = [int(c["fifo"]) for c in cx]
    hist = [0] * (F + 1)
    for v in lv:
        hist[v] += 1
    want = [[(int(c["drain_want"]) >> p) & 1 for c in cx] for p in (0, 1)]
    fire = [[((int(c["drain_valid"]) & int(c["drain_ready"])) >> p) & 1 for c in cx] for p in (0, 1)]
    ncb, carb, cvpol, cvgap, what = CV[run["cv"]]
    both = sum(1 for a, b in zip(want[0], want[1]) if a and b)
    tiles = res["tiles"]
    parts = sorted({int(t["partition_id"]) for t in tiles})
    cs = {p: [int(t["compute_start_cycle"]) for t in tiles if int(t["partition_id"]) == p] for p in parts}
    off = (cs[1][3] - cs[0][3]) if len(parts) == 2 and len(cs[0]) > 3 and len(cs[1]) > 3 else None
    dr, wbr = {}, {}
    for e in res["events"]:
        if e["event"] == "drain_row":
            dr[(int(e["tile"]), int(e["res"]))] = int(e["cycle"])
        elif e["event"] == "wb_row":
            wbr[(int(e["tile"]), int(e["res"]))] = int(e["cycle"])
    wtx = [t for t in csv.DictReader(io.StringIO(res["wtx_text"])) if t["client"] == "result"]
    com = {(int(t["tile_id"]), int(t["row"])): int(t["commit_cycle"]) for t in wtx}
    infifo = [wbr[k] - dr[k] for k in dr if k in wbr]
    d2c = [com[k] - dr[k] for k in dr if k in com]
    s["fifo"] = dict(depth_rows=F, row_bits=run["C"] * 32, level_histogram_cycles=hist, level_mean=sum(lv) / cyc, level_max=max(lv), full_cycles=hist[F], full_share=hist[F] / cyc, empty_cycles=hist[0],
                     dual_push=ncb == 2, row_cycles_drain_to_writer=p51._stats(infifo), row_cycles_drain_to_commit=p51._stats(d2c))
    s["converter"] = dict(candidate=run["cv"], description=what, banks=ncb, arbitration={0: "alternate", 1: "stay"}[carb] if ncb == 1 else "none needed", issue_policy={0: "none", 1: "predicted windows", 2: "feedback"}[cvpol],
                          margin_cycles=cvgap, rows_drained=[sum(fire[p]) for p in (0, 1)], want_cycles=[sum(want[p]) for p in (0, 1)], both_want_cycles=both,
                          wait_cycles=[sum(1 for a, b in zip(want[p], fire[p]) if a and not b) for p in (0, 1)], longest_wait_cycles=[_streak(a and not b for a, b in zip(want[p], fire[p])) for p in (0, 1)],
                          final_rows_waiting_max=[max(int(c[f"ready_rows{p}"]) for c in cx) for p in (0, 1)], bank_utilization=[sum(fire[0]) / cyc, sum(fire[1]) / cyc] if ncb == 2 else [(sum(fire[0]) + sum(fire[1])) / cyc],
                          wait_converter_slot_cycles=[cnt.get("wait_converter_slot_cycles_p0", 0), cnt.get("wait_converter_slot_cycles_p1", 0)], frozen_cycles=[cnt["frozen_cycles_p0"], cnt["frozen_cycles_p1"]],
                          phase_offset_cycles=off)
    s["backpressure"] = dict(scenario=run["bp"], description=BP[run["bp"]][2])
    chk["fifo_histogram"] = sum(hist) == cyc and hist[F] == cnt["fifo_full_cycles"]
    chk["rows_through_converter"] = sum(fire[0]) + sum(fire[1]) == cnt["wbk_rows"] == len(dr)
    chk["one_row_per_bank_and_cycle"] = ncb == 2 or all(not (a and b) for a, b in zip(fire[0], fire[1]))
    chk["row_order"] = all(v >= 1 for v in infifo) and len(infifo) == len(dr)
    s["consistent"] = all(chk.values())
    return res


_B4_CONFIG_OF = B4.config_of


def config_of(res, versions):
    run = res["run"]
    c = _B4_CONFIG_OF(res, versions)
    ncb, carb, cvpol, cvgap, what = CV[run["cv"]]
    c.update(reproduce=f"python3 tb/p524c.py bench {run['stage']}")
    c["source_sha256_16"]["tb/p524c.py"] = hashlib.sha256(open(os.path.join(ROOT, "tb/p524c.py"), "rb").read()).hexdigest()[:16]
    c["result_fifo"] = dict(rows=run["F"], row_bits=run["C"] * 32, dual_push=ncb == 2)
    c["converter"] = dict(candidate=run["cv"], description=what, banks=ncb, shared_bank_arbitration={0: "alternate row by row", 1: "stay with the partition served last"}[carb], issue_policy=cvpol, margin_cycles=cvgap)
    c["backpressure"] = dict(scenario=run["bp"], description=BP[run["bp"]][2])
    c["build_parameters"]["F"] = run["F"]
    return c


def run_dir(run, cfg):
    return os.path.join(OUT, "workloads", run["stage"], run["id"], cfg)


def write_run(res, versions):
    keep, saved = B4.OUT, B4.config_of
    B4.OUT, B4.config_of = OUT, config_of
    try:
        return B4.write_run(res, versions)
    finally:
        B4.OUT, B4.config_of = keep, saved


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


# ---------------------------------------------------------------- correctness

def reg_entries():
    """8x8 engine runs with result writeback on every converter candidate and several FIFO depths"""
    T = p51.tiles
    rnd = lambda full, **kw: dict(dict(count=12, m=[1, 8 if full else 4], k=[1, 16], n=[1, 8], res="fresh"), **kw)
    st = dict(count=12, m=4, k=16, n=8, res="resident")
    ph = lambda a: {"0": [dict(st, arr_at={"1": a}) if a else dict(st)], "1": [dict(st)]}
    WL = {"full": T(10, 8, 16, 8, seed=8, pool=3), "split": T(10, 4, 16, 8, full=0, split_both=True, seed=3, pool=3), "shared": T(10, 4, 15, 8, full=0, split_both=True, shared=1, seed=3, pool=3),
          "static": dict(seed=5, segs=[dict(full=0, parts=ph(0))]), "static_a30": dict(seed=5, segs=[dict(full=0, parts=ph(30))]), "static_a34": dict(seed=5, segs=[dict(full=0, parts=ph(34))]),
          "static_a36": dict(seed=5, segs=[dict(full=0, parts=ph(36))]),
          "irregular": dict(seed=3, kind="wide", segs=[dict(full=1, parts={"0": [rnd(1)]}), dict(full=0, parts={"0": [rnd(0)], "1": [rnd(0, arr=[0, 20])]})]),
          "special": dict(seed=4, kind="special", segs=[dict(full=0, parts={"0": [rnd(0)], "1": [rnd(0)]})]),
          "chain_split": dict(seed=12, segs=[dict(full=0, parts={"0": [dict(count=8, m=4, k=8, n=8, chain=1, pool=3)], "1": [dict(count=8, m=4, k=8, n=8, chain=1, pool=3)]})])}
    o = lambda nb, w8, **kw: B3.org("x", nb, w8, **kw)
    KINDS = {  # name -> (organisation, writeback options, FIFO depth, converter candidate, extra)
        "b4x8_f1_shared": (o(4, 2), wb(), 1, "shared", {}), "b4x8_f4_sticky": (o(4, 2), wb(), 4, "sticky", {}), "b4x8_f4_predict": (o(4, 2), wb(), 4, "predict", {}), "b4x8_f4_feedback": (o(4, 2), wb(), 4, "feedback", {}),
        "b8x8_f4_two": (o(8, 2), wb(), 4, "two", {}), "b8x8_f2_two": (o(8, 2), wb(), 2, "two", {}), "b8x8_f1_two": (o(8, 2), wb(), 1, "two", {}), "b4x8_f16_two": (o(4, 2), wb(), 16, "two", {}),
        "b8x8_sp_ap_f7_two": (o(8, 2, TP=0), wb(rpl="apart"), 7, "two", {}), "b4x8_sp_f3_sticky": (o(4, 2, TP=0), wb(), 3, "sticky", {}), "b4x8_rr_f2_feedback": (o(4, 2), wb(bg=4, lanes=4, warb=1), 2, "feedback", {}),
        "b4x8_acc2_f6_shared": (o(4, 2, ACC=2), wb(), 6, "shared", {}), "b8x8_stall_f3_two": (o(8, 2), wb(), 3, "two", dict(stall=1)), "b4x8_sp_wf_f32_predict": (o(4, 2, TP=0, ARB=1), wb(), 32, "predict", {}),
    }
    E = []
    for kn, (od, w, F, cv, ex) in KINDS.items():
        for wn in WL:
            ww = dict(w, fmt="bf16") if wn.startswith("chain") or wn == "special" else w
            E.append(dict(dict(stage="regress", workload=wn, bp="free", org=kn, orgdef=od, wb=ww, F=F, cv=cv, cfg=M2, held=False, cap=65536, id=f"reg_{wn}__{kn}"), **ex))
    W = {wn: dict(R=8, C=8, KMAX=16, spec=sp, opts={}, seed=1, why="regression") for wn, sp in WL.items()}
    return E, W


def regress():
    t0 = time.time()
    tmp = tempfile.mkdtemp(prefix="p524c_")
    E, W = reg_entries()
    runs = [prepare(e, W, work=tmp) for e in E]
    res, _ = p51.execute(runs, cfgs=[M2], workdir=tmp, quiet=True)
    bad = mm = cmp_n = 0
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
            cmp_n += 1
            same = m["cycles"] == r["cnt"]["cycles"] and [t["completion_cycle"] for t in m["tiles"]] == [int(t["completion_cycle"]) for t in r["tiles"]] and m["counters"]["fifo_full"] == r["cnt"]["fifo_full_cycles"]
            mm += not same
            if not same:
                print("MODEL DIFFERS", r["run"]["id"], m["cycles"], r["cnt"]["cycles"])
    good = [r for r in res if r["summary"].get("consistent")]
    sm = lambda f: sum(f(r) for r in good)
    rec = dict(engine=dict(bench="tb/mx/tb_mxs.sv, 8x8, KMAX 16, result writeback, 64 KiB L0", runs=len(res), failing=bad, model_compared=cmp_n, model_differs=mm, kinds=14, tiles=sm(lambda r: r["cnt"]["tiles"]),
                           result_rows=sm(lambda r: r["cnt"]["wbk_rows"]), runs_with_two_banks=sum(1 for r in good if r["run"]["cv"] == "two"),
                           cycles_with_two_rows_drained=sm(lambda r: sum(1 for c in csv.DictReader(io.StringIO(r["cx_text"])) if (int(c["drain_valid"]) & int(c["drain_ready"])) == 3)),
                           both_want_cycles=sm(lambda r: r["summary"]["converter"]["both_want_cycles"]), fifo_full_cycles=sm(lambda r: r["summary"]["fifo"]["full_cycles"]),
                           wait_converter_slot_cycles=sm(lambda r: sum(r["summary"]["converter"]["wait_converter_slot_cycles"])), fifo_depths=sorted({r["run"]["F"] for r in good}),
                           list=[dict(run=r["run"]["id"], passed=r["ok"], consistent=r["summary"].get("consistent"), cycles=r["cnt"].get("cycles"), tiles=r["cnt"].get("tiles")) for r in res]))
    _record(regress=rec)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"engine {len(res)} runs {bad} failing, model differs on {mm} of {cmp_n}; {time.time() - t0:.0f} s")
    return 1 if (bad or mm) else 0


def _record(**kw):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "rtl_tests.json")
    cur = json.load(open(path)) if os.path.exists(path) else {}
    cur.update(kw, tools=p51.tool_versions())
    json.dump(cur, open(path, "w"), indent=1)


MUTANTS = [  # (file, old, new, what, expected)
    ("rtl/fwd/drain_fwd.v", "wire push2 = (DP != 0) && (in_valid == 2'b11) && (cnt + 2 <= F);", "wire push2 = (DP != 0) && (in_valid == 2'b11) && (cnt + 1 <= F);", "two rows are pushed when the FIFO has room for one", "detected"),
    ("rtl/fwd/drain_fwd.v", "      mem[wp1] <= g ? {1'b0, in_last[0], in0_row, in0_data} : {1'b1, in_last[1], in1_row, in1_data};", "      mem[wp1] <= g ? {1'b1, in_last[1], in1_row, in1_data} : {1'b0, in_last[0], in0_row, in0_data};",
     "the second row of a dual push is a copy of the first", "detected"),
    ("rtl/fwd/drain_fwd.v", "cnt <= cnt + (push2 ? 2'd2 : push ? 2'd1 : 2'd0) - (pop ? 1'b1 : 1'b0);", "cnt <= cnt + ((push2 || push) ? 2'd1 : 2'd0) - (pop ? 1'b1 : 1'b0);", "a dual push counts as one row", "detected"),
    ("rtl/fwd/drain_fwd.v", "      wp <= (wp1 == F-1) ? {FW{1'b0}} : wp1 + 1'b1;", "      wp <= wp1;", "the write pointer advances by one after a dual push", "detected"),
    ("rtl/fwd/drain_fwd.v", "assign in_ready = push2 ? 2'b11 : {push && g, push && !g};", "assign in_ready = (DP != 0 && in_valid == 2'b11) ? 2'b11 : {push && g, push && !g};", "both streams are told ready whatever the room", "detected"),
    ("rtl/mx/mx_stream.v", "for (r = H; r < R; r = r + 1) if (prow1 == r) begin a_sel = acc_w[r][gj]; f_sel = flg_w[r][gj]; ea_sel = sea[slot_d1*R + r]; end",
     "for (r = H; r < R; r = r + 1) if (prow1 == r) begin a_sel = acc_w[r][gj]; f_sel = flg_w[r][gj]; ea_sel = sea[slot_d0*R + r]; end", "the second converter bank takes the row exponent of partition 0's tile", "detected"),
    ("rtl/mx/mx_stream.v", "      assign out1_last = dr[1] + 1'b1 == sm[slot_d1];", "      assign out1_last = dr[0] + 1'b1 == sm[slot_d0];", "the last flag of partition 1's row comes from partition 0", "detected"),
    ("rtl/mx/mx_stream.v", "      else if ((row_fire[0] && prow0 == r_) || (row_fire[1] && prow1 == r_)) own[r_] <= 1'b0;", "      else if (row_fire[0] && prow0 == r_) own[r_] <= 1'b0;",
     "a row of partition 1 stays owned after it was drained", "detected"),
    ("rtl/mx/mx_stream.v", "assign rowconf[gi] = tokfirst[gi] && own[gi] && !((row_fire[0] && prow0 == gi) || (row_fire[1] && prow1 == gi));", "assign rowconf[gi] = tokfirst[gi] && own[gi] && !(row_fire[0] && prow0 == gi);",
     "a row of partition 1 that is drained in the cycle its next first product arrives still stalls (timing only: must NOT fail a functional check)", "silent"),
    ("rtl/mx/mx_stream.v", "assign out_valid = (NCB == 2) ? want : {want[1] && g, want[0] && !g};", "assign out_valid = (NCB == 2) ? want : {want[1], want[0]};", "the shared bank offers both partitions' rows at once", "detected"),
    ("rtl/mx/mx_stream.v", "else if (|row_fire) rr <= (CARB != 0) ? g : ~g;", "else if (|row_fire) rr <= (CARB != 0) ? ~g : g;", "the two arbitration policies are exchanged (both are correct: must NOT fail a functional check)", "silent"),
]


def mutants():
    t0 = time.time()
    for fn, old, new, what, exp in MUTANTS:
        assert open(os.path.join(ROOT, fn)).read().count(old) == 1, (fn, old[:60])
    tmp = tempfile.mkdtemp(prefix="p524cm_")
    E, W = reg_entries()
    want = ("reg_static_a34__b8x8_f4_two", "reg_static_a36__b8x8_f2_two", "reg_irregular__b8x8_f1_two", "reg_split__b4x8_f16_two", "reg_static_a34__b4x8_f1_shared", "reg_static_a36__b4x8_f4_sticky", "reg_special__b8x8_sp_ap_f7_two",
            "reg_chain_split__b8x8_f4_two")
    pick = [e for e in E if e["id"] in want]
    assert len(pick) == len(want)
    runs = [prepare(e, W, work=tmp) for e in pick]

    def one(i):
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
    _record(mutants=dict(results=out, all_as_expected=ok_all, seeded=len(MUTANTS), detected=sum("detected (" in l for l in out), benches="eight 8x8 engine runs with result writeback (two converter banks at four FIFO depths, shared bank)"))
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"{len(MUTANTS)} seeded bugs, as expected: {ok_all}; {time.time() - t0:.0f} s")
    return 0 if ok_all else 1


def earlier():
    """phases 5.1 to 5.2.4b on the current bench, RTL and model (the engine's drain and the result FIFO changed)"""
    import p524b as B5
    E = ["results/phase5_1", "results/phase5_2_1", "results/phase5_2_2", "results/phase5_2_3", "results/phase5_2_4a", "results/phase5_2_4b"]
    dirty = subprocess.run(["git", "status", "--porcelain"] + E, cwd=ROOT, capture_output=True, text=True).stdout.strip()
    cmds = [("phase 5.1: engine regression", ["tb/p51.py", "regress"]), ("phase 5.1: seeded bugs in the engine", ["tb/p51.py", "mutants"]), ("phase 5.2.2: the default feeder against the phase-5.2.1 runs", ["tb/p522.py", "verify"]),
            ("phase 5.2.2: feeder regression", ["tb/p522.py", "regress"]), ("phase 5.2.3: L0 unit bench and the engine on every kind of L0", ["tb/p523.py", "regress"]),
            ("phase 5.2.4a: unit benches and the engine with result writeback", ["tb/p524a.py", "regress"]), ("phase 5.2.4b: DMA unit bench and the engine with DMA refill", ["tb/p524b.py", "regress"])]
    out = []
    for what, c in cmds:
        r = subprocess.run([sys.executable] + c, cwd=ROOT, capture_output=True, text=True)
        lines = [l for l in r.stdout.splitlines() if l.strip()]
        out.append(dict(what=what, command="python3 " + " ".join(c), exit_code=r.returncode, last_line=lines[-1] if lines else ""))
        print(f"{what}: rc {r.returncode}: {out[-1]['last_line'][:160]}", flush=True)
    changed = [l[3:] for l in subprocess.run(["git", "status", "--porcelain"] + E, cwd=ROOT, capture_output=True, text=True).stdout.splitlines() if l.startswith(" M")]
    if not dirty and changed:
        subprocess.run(["git", "checkout", "--"] + changed, cwd=ROOT)
    tmp = tempfile.mkdtemp(prefix="p524ce_")
    rep = []
    P4 = [e for e in B4.plan() if B4.run_id(e) in ("resident_k32__b4x64__padded__wb", "split_k32_stag__b4x64_sp_wf__padded__wb", "chain_full__b8x64_sp__padded__wbbf", "t64_split_k128__b8x64_sp__padded__wb")]
    for r in B4.execute([dict(e, _run=B4.prepare(e, B4.workloads(), work=tmp)) for e in P4], quiet=True, work=tmp):
        ref = json.load(open(os.path.join(B4.run_dir(r["run"], M2), "summary.json")))["elapsed_cycles"]
        rep.append(dict(phase="5.2.4a", run=r["run"]["id"], cycles=r["summary"].get("elapsed_cycles"), committed_cycles=ref, equal=r["ok"] and r["summary"].get("elapsed_cycles") == ref))
    P5 = [e for e in B5.plan() if B5.run_id(e) in ("resident__b4x64__compiler__d64", "split_fresh__b8x64_sp_wf__compiler__d256", "fresh__b4x64__naive__d172", "t64_fresh__b4x64__compiler__d172")]
    for r in B5.execute([dict(e, _run=B5.prepare(e, B5.workloads(), work=tmp)) for e in P5], quiet=True, work=tmp):
        ref = json.load(open(os.path.join(B5.run_dir(r["run"], M2), "summary.json")))["elapsed_cycles"]
        rep.append(dict(phase="5.2.4b", run=r["run"]["id"], cycles=r["summary"].get("elapsed_cycles"), committed_cycles=ref, equal=r["ok"] and r["summary"].get("elapsed_cycles") == ref))
    shutil.rmtree(tmp, ignore_errors=True)
    okall = all(o["exit_code"] == 0 for o in out) and all(x["equal"] for x in rep)
    json.dump(dict(what="the regressions of phases 5.1 to 5.2.4b re-run on the bench, RTL and model as changed by phase 5.2.4c (the engine's drain with its experimental converter candidates, the result FIFO's dual push, "
                        "the sequencer's contention-aware issue), and samples of the phase-5.2.4a and 5.2.4b runs re-simulated",
                   all_pass=okall, checks=out, resimulated=rep, records_rewritten_by_the_commands_and_restored=changed if not dirty else [], command="python3 tb/p524c.py earlier", tools=p51.tool_versions()),
              open(os.path.join(OUT, "earlier_phases.json"), "w"), indent=1)
    print(f"re-simulated samples: {sum(x['equal'] for x in rep)} of {len(rep)} equal")
    return 0 if okall else 1


def smoke():
    tmp = tempfile.mkdtemp(prefix="p524cs_")
    E, W = reg_entries()
    pick = [e for e in E if e["id"] in ("reg_static_a34__b8x8_f2_two", "reg_static_a36__b4x8_f4_sticky", "reg_irregular__b8x8_f1_two", "reg_static_a34__b4x8_f4_feedback", "reg_chain_split__b4x8_f4_predict")]
    res = execute([dict(e, _run=prepare(e, W, work=tmp)) for e in pick], quiet=True, work=tmp)
    bad = [r["run"]["id"] for r in res if not r["ok"] or not r["summary"].get("consistent")]
    print(f"engine with converter candidates and FIFO depths: {len(res)} runs, {len(bad)} failing {bad}")
    shutil.rmtree(tmp, ignore_errors=True)
    return 1 if bad else 0


def dev(args):
    """development aid: RTL against the model on chosen plan entries that are not held out"""
    P = [e for e in plan() if all(a in run_id(e) for a in args) and not e["held"]]
    W = workloads()
    runs = [prepare(e, W) for e in P]
    res, _ = p51.execute(runs, cfgs=[M2], workdir=WORK, quiet=True)
    for r in res:
        run = r["run"]
        m = model_run(run)
        rt = {int(e["tile"]): int(e["cycle"]) for e in r["events"] if e["event"] == "complete"}
        diff = [(t["tile_id"], rt.get(t["tile_id"]), t["completion_cycle"]) for t in m["tiles"] if rt.get(t["tile_id"]) != t["completion_cycle"]]
        c, mc = r["cnt"], m["counters"]
        print(f"{run['id']:58s} {'PASS' if r['ok'] else 'FAIL'} rtl {c.get('cycles')} model {m['cycles']} tiles-differ {len(diff)} {diff[:2]} ffull {c.get('fifo_full_cycles')}/{mc['fifo_full']} "
              f"wbwait {c.get('wbk_lane_wait_cycles')}/{mc['wbk_lane_wait']} conv {c.get('flag_converter_contention')}/{mc['conv_contention']} cvw {c.get('wait_converter_slot_cycles_p0')}/{mc['act'][0][M.A_CVW]} {r['errors'][:2]}")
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
