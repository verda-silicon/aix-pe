#!/usr/bin/env python3
"""Phase 5.2.4e.1 harness: critical-path arbitration and physical bandwidth audit (docs/59).

    python3 tb/p524e1.py baseline       the six phase-5.2.4e observations of the brief, in the cycle model and in RTL -> baseline_reproduction.csv
    python3 tb/p524e1.py plan           the experiment groups and their budgets                                       -> dse_config.yaml

Built on tb/p524e.py (one configuration = an architecture point and a scenario, all L0 clients active).
"""
from __future__ import annotations

import csv, gzip, hashlib, io, itertools, json, math, os, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(__file__))
import p51, p522, p523 as B3, p524a as B4, p524b as B5, p524c as B6, p524d as B7, p524e as E  # noqa: E402
from model.aixv2 import p522_model as M, l0c, l0s  # noqa: E402

OUT = os.path.join(ROOT, "results", "phase5_2_4e_1")
WORK = os.path.join(ROOT, "tb", "p524e1_work")
M2 = p522.M2
A, SCN = E.arch, E.scen


def rid_of(i):
    return "r_" + hashlib.sha256(i.encode()).hexdigest()[:10]


def rtl_runs(entries, stage, write=True, work=None):
    """entries: [(id, architecture, scenario, categories, held_out)] -> [(RTL result with its summary, prepared run)]; the raw profiling goes to results/phase5_2_4e_1/workloads/<stage>/"""
    work = work or WORK
    os.makedirs(work, exist_ok=True)
    runs = []
    for i, a, s, cats, held in entries:
        run = E._prep(a, s, files=True, work=work, rid=rid_of(i), held=held, stage=stage)
        run.update(config_id=i, categories=cats)
        runs.append(run)
    res, _ = p51.execute(runs, cfgs=[M2], workdir=work, quiet=True)
    versions = p51.tool_versions()
    keep = E.OUT
    E.OUT = OUT
    try:
        if write and os.path.isdir(os.path.join(OUT, "workloads", stage)):
            shutil.rmtree(os.path.join(OUT, "workloads", stage))
        for r in res:
            if r["cnt"].get("cycles") and os.path.exists(os.path.join(work, f"{r['run']['id']}.{M2}.dtx")):
                E.extend(r, work)
                if write:
                    E.write_run(r, versions)
            else:
                r["summary"]["consistent"] = False
    finally:
        E.OUT = keep
    return res


BASELINE = [  # the brief's table: (workload as the brief names it, scenario, architecture, cycles reported by phase 5.2.4e)
    ("FULL fresh + binary post-processing, 16x16", "fresh_post2", A(rate=128), 4385), ("FULL fresh + binary post-processing, 16x16", "fresh_post2", A(rate=256), 6227),
    ("Target FULL + binary post-processing, 64x64", "t_fresh_post2", A(rate=192), 9260), ("Target FULL + binary post-processing, 64x64", "t_fresh_post2", A(rate=256), 11999),
    ("Target SPLIT + unary post-processing, 64x64", "t_split_post", A(rate=192), 5459), ("Target SPLIT + unary post-processing, 64x64", "t_split_post", A(rate=256), 7134),
]


def baseline():
    """the phase-5.2.4e observations, with the exact configurations of results/phase5_2_4e (looked up by cycles, not by name), on the current model and RTL"""
    os.makedirs(OUT, exist_ok=True)
    old = {r["config_id"]: r for r in E.load_results()}
    ent, rows = [], []
    for what, sn, a, exp in BASELINE:
        i = E.cid(a, SCN(sn))
        assert old[i]["cycles"] == exp, (i, old[i]["cycles"], exp)
        ent.append((i, a, SCN(sn), ["baseline_reproduction"], False))
    mod = E.run_many([(a, s) for i, a, s, c, h in ent])
    res = rtl_runs(ent, "baseline")
    for (what, sn, a, exp), (i, _, s, _, _), m, r in zip(BASELINE, ent, mod, res):
        d = E.cmp_model(r, WORK)
        rows.append(dict(workload=what, scenario=sn, config_id=i, run_dir=r["run"]["id"], org=a["org"], dma_rate=a["rate"], ingress_buffer=a["buf"], vector_words=a["vl"], fifo_rows=a["F"], read_arbitration=E.NAMES["rarb"][a["rarb"]],
                         write_arbitration=E.NAMES["warb"][a["warb"]], schedule=a["sched"], phase_5_2_4e_cycles=exp, model_cycles=m["cycles"], rtl_cycles=r["cnt"].get("cycles"), rtl_passed=int(r["ok"]),
                         rtl_consistent=int(bool(r["summary"].get("consistent"))), model_equals_rtl_in_every_compared_event=int(not d), reproduced=int(m["cycles"] == exp == r["cnt"].get("cycles") and r["ok"] and not d),
                         wait_gvu_cycles=m["wait_gvu"], dma_words=m["dma_words"], gvu_write_wait_lane_cycles=m["gvu_write_wait"], dep_latency_mean=m.get("dep_latency_mean")))
    with open(os.path.join(OUT, "baseline_reproduction.csv"), "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n"); w.writerow(list(rows[0])); w.writerows([list(r.values()) for r in rows])
    for r in rows:
        print(f"{r['config_id']:62s} 5.2.4e {r['phase_5_2_4e_cycles']:6d} model {r['model_cycles']:6d} RTL {r['rtl_cycles']} reproduced {r['reproduced']}")
    return 0 if all(r["reproduced"] for r in rows) else 1


# ---------------------------------------------------------------- one configuration in the cycle model, with the quantities this phase reports
POL = ["W0", "W1", "W2", "W3", "RR", "FA"]
PNAME = {"W0": "W0 result > DMA > vector unit", "W1": "W1 result > vector unit > DMA", "W2": "W2 result > critical vector > DMA > independent vector", "W3": "W3 = W2 with a wait bound", "RR": "round robin", "FA": "FIFO-aware round robin"}
WEDGE = (0, 1, 2, 4, 8, 16, 32, 64, 255)      # upper edges of the wait histogram's buckets


def pol_of(a):
    if a["warb"] != 4:
        return {0: "W0", 1: "RR", 3: "FA"}[a["warb"]]
    w = a["wpri"]
    k = (w["rw"], w["dm"], w["gc"], w["gi"])
    return {(0, 2, 1, 1): "W1", (0, 2, 1, 3): "W3" if a.get("wbnd") else "W2", (0, 1, 2, 2): "W0L"}.get(k, "custom")


def _pct(h, q):
    n = sum(h)
    if not n:
        return 0
    acc = 0
    for i, v in enumerate(h):
        acc += v
        if acc >= q * n:
            return WEDGE[i]
    return WEDGE[-1]


def ev1(x):
    """-> a row: the phase-5.2.4e row of the configuration and steady interval, region lifetime, DMA and vector latency, wait percentiles per write client, the link's rates [CYCLE_SIMULATED]"""
    grp, a, s = x
    t0 = time.time()
    row = dict(group=grp, config_id=E.cid(a, s) + (f"+ph{s['phase']}" if s.get("phase") else ""), scenario=E.sname(s), scale="64x64" if s["name"].startswith("t_") else "16x16", policy=pol_of(a), wait_bound=a.get("wbnd", 0),
               crit_hint=s.get("crit", "auto"), **{k: a[k] for k in E.SPACE}, link_model=("L0" if not a.get("link") else f"L{a['link']['mode']}"))
    k = a.get("link")
    row.update(link_width=k["pw"] if k else None, link_on=k["on"] if k and k["mode"] != 1 else None, link_period=k["per"] if k and k["mode"] != 1 else None, link_burst=k["burst"] if k and k["mode"] == 3 else None,
               upstream_queue=k["uq"] if k and k["mode"] == 3 else None, credit_latency=k["cl"] if k and k["mode"] == 3 else None)
    try:
        run = E._prep(a, s)
    except AssertionError as ex:
        row.update(status="infeasible", reason=str(ex.args[0][1] if ex.args and isinstance(ex.args[0], tuple) and len(ex.args[0]) > 1 else ex)[:100], runtime_s=round(time.time() - t0, 3))
        return row
    try:
        m = E.model_run(run, max_cycles=E.MAXC[run["R"]])
    except RuntimeError:
        row.update(status="no progress", reason=f"not finished within {E.MAXC[run['R']]} cycles", runtime_s=round(time.time() - t0, 3))
        return row
    r = E.metrics(run, m)
    c, T = m["counters"], m["tiles"]
    cyc, WB, sc = m["cycles"], run["l0"]["WB"], 64 // run["R"]
    row.update(r)
    ii = []
    for p in sorted({t["partition_id"] for t in T}):
        cs = [t["compute_start_cycle"] for t in T if t["partition_id"] == p]
        d = sorted(b - a_ for a_, b in zip(cs[2:], cs[3:]))
        if d:
            ii.append(d[len(d) // 2])
    names = ["result_writer", "dma"] + (["vector_unit"] if run.get("gvu") else []) + ["background"]
    for i, nme in enumerate(names[:-1]):
        h = c["wwait_hist"][i]
        row.update({f"wait_{nme}_max": c["wwait_max"][i], f"wait_{nme}_p50": _pct(h, 0.5), f"wait_{nme}_p95": _pct(h, 0.95), f"wait_{nme}_p99": _pct(h, 0.99), f"wait_{nme}_grants": sum(h), f"wait_{nme}_sum": c["wwait_sum"][i]})
    ds, dd = c.get("dma_start", []), c["dma_done"]
    lat = [b - a_ for a_, b in zip(ds, dd)]
    row.update(steady_interval=max(ii) if ii else None, dma_latency_mean=round(sum(lat) / len(lat), 2) if lat else None, dma_latency_max=max(lat) if lat else None,
               read_utilization_max_bank=round(max(c["l0_bank_reads"]) / cyc, 4), write_utilization_max_bank=round(max(c["l0_bank_writes"]) / cyc, 4), write_utilization_mean=round(sum(c["l0_bank_writes"]) / cyc / len(c["l0_bank_writes"]), 4))
    G = run.get("gvu")
    if G and not G["loop"] and G["ops"][0]["pre"] >= 0 and G["ops"][0]["kind"] != "move":
        life = [d - T[o["tile"]]["drain_start_cycle"] for d, o in zip(c["gvu_done"], G["ops"])]
        row.update(region_lifetime_mean=round(sum(life) / len(life), 2), region_lifetime_max=max(life), region_occupancy=round(sum(life) / (3 * cyc), 4), critical_operations=sum(o["crit"] for o in G["ops"]))
    if k:
        lr = E.link_rates(a)
        acc = c["link_accepted"] * WB * sc / cyc
        row.update(offered_bytes_per_cycle_te=lr["average_offered"], physical_width_te=lr["physical_width"], dma_write_width_te=lr["dma_write"], accepted_bytes_per_cycle_te=round(acc, 2),
                   ingress_level_max_bytes_te=c["ing_lvl_max"] * 64, ingress_level_mean_bytes_te=round(c["ing_lvl_sum"] * 64 / cyc, 1), upstream_queue_max_bytes_te=c["up_uq_max"] * 64,
                   ingress_full_share=round(c["ing_full"] / cyc, 4), ingress_empty_share=round(c["ing_empty"] / cyc, 4), link_backpressure_share=round(c["link_bp"] / cyc, 4), credit_starved_share=round(c["link_cstarve"] / cyc, 4),
                   upstream_stalled_share=round(c["up_pstall"] / cyc, 4), dma_busy_ingress_empty_share=round(c["ing_starve"] / cyc, 4))
    row.update(E1cost(a), runtime_s=round(time.time() - t0, 3))
    return row


_SY1 = {}


def E1cost(a):
    """the phase-5.2.4e cost proxy with this phase's arbitration (synthesized arbiter per bank) and the ingress buffer's control [SYNTHESIZED where synth.json has it]"""
    c = E.cost(dict(a, warb=a["warb"] if a["warb"] != 4 else 0))
    if not _SY1:
        p = os.path.join(OUT, "synth.json")
        _SY1.update(json.load(open(p)) if os.path.exists(p) else {"none": 1})
    nb = int(a["org"][1])
    arb = 0
    if a["warb"] == 4 and _SY1.get("arbiter"):
        k = "c3_b16" if a.get("wbnd") else "c3"
        arb = nb * _SY1["arbiter"].get(k, {}).get("ge_high", 0)
    c.update(write_arbiter_ge=arb, total_ge=c["total_ge"] + arb, logic_ge=c["logic_ge"] + arb)
    return c


def run_rows(triples, procs=10):
    if not triples:
        return []
    with ProcessPoolExecutor(procs) as ex:
        return list(ex.map(ev1, triples, chunksize=max(1, len(triples) // (procs * 8))))


def write_csv(name, rows):
    cols = []
    for r in rows:
        for k in r:
            if k not in cols:
                cols.append(k)
    with open(os.path.join(OUT, name), "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n"); w.writerow(cols); w.writerows([[r.get(c, "") for c in cols] for r in rows])


S12 = list(E.SCEN)
DEP = ["resident_post", "fresh_post2", "split_post", "chain_mvm"]
IND = ["fresh_reads", "resident_stores", "asym_irregular", "mixed_bursty"]
W = E.wpol


def group_a():
    """arbitration isolation: a fixed link and buffer, four and eight banks, every candidate, every scenario; wrong hints; a wider vector unit"""
    L = []
    for o in ("b4x64", "b8x64"):
        for rate in (128, 256):
            for pn in POL:
                for sn in S12:
                    L.append(("A", W(pn, org=o, rate=rate), SCN(sn)))
        for pn in ("W2", "W3"):
            for sn in DEP + ["resident_stores", "fresh_reads"]:
                for hint in ("none", "all"):
                    L.append(("A_hint", W(pn, org=o, rate=256), SCN(sn, crit=hint)))
        for pn in POL:
            for sn in DEP:
                L.append(("A_wide", W(pn, org=o, rate=256, vl=4), SCN(sn)))
    for b in (2, 4, 8, 32, 64):                             # the wait bound
        for sn in DEP + IND:
            L.append(("A_bound", W("W3", wbnd=b, rate=256), SCN(sn)))
    return L


def group_b():
    """bandwidth sensitivity: the baseline and the dependency-aware policies over the link rate, four and eight banks; the 64x64 target"""
    L = []
    for o in ("b4x64", "b8x64"):
        for pn in ("W0", "W2", "W3"):
            for rate in (64, 128, 192, 256):
                for sn in S12:
                    L.append(("B", W(pn, org=o, rate=rate), SCN(sn)))
            for rate in ((192, 256) if pn != "W3" else (256,)):
                for tn in E.TSCEN:
                    L.append(("B_target", W(pn, org=o, rate=rate), SCN(tn)))
    return L


STRESS = [("fresh_post2", {}), ("split_post", {}), ("fresh_reads", dict(gkind="fill")), ("resident_stores", {}), ("asym_irregular", {}), ("mixed_bursty", dict(crit="all")), ("fresh_post2", dict(crit="none")), ("chain_mvm", {})]


def group_c():
    """forward progress under stress: sustained DMA, continuous stores, critical operations, mixed and asymmetric traffic, at the widest vector unit and the fastest link"""
    L = []
    for o in ("b4x64", "b8x64"):
        for pn, b in (("W0", None), ("W1", None), ("W2", None), ("W3", 4), ("W3", 8), ("W3", 16), ("W3", 32), ("RR", None), ("FA", None)):
            for sn, ov in STRESS:
                L.append(("C", W(pn, wbnd=b, org=o, rate=256, vl=4), SCN(sn, **ov)))
    return L


BUFS = (256, 1024, 4096, 8192, 12288, 16384)
DSC = ["full_fresh", "fresh_post2", "mixed_bursty"]


def links():
    """name -> (link dict or None for the abstract model, DMA write rate, scenario overrides): the physical interfaces of group D"""
    K = {"L0_abstract_burst_128": (None, 128, dict(burst=1)), "L0_abstract_burst_256": (None, 256, dict(burst=1))}
    for pw in (64, 128, 256):
        K[f"L1_steady_w{pw}"] = (E.link(1, pw), 256, dict(burst=0))
    K["L2_w256_quarter"] = (E.link(2, 256, on=16, per=64), 256, dict(burst=0))          # 64 B/cycle on average
    K["L2_w256_half"] = (E.link(2, 256, on=32, per=64), 256, dict(burst=0))             # 128
    K["L2_w256_three_quarters"] = (E.link(2, 256, on=48, per=64), 256, dict(burst=0))   # 192
    K["L2_w128_half"] = (E.link(2, 128, on=32, per=64), 256, dict(burst=0))             # 64
    K["L2_w512_quarter_diagnostic"] = (E.link(2, 512, on=16, per=64), 256, dict(burst=0))     # 128 on average through a 512 B/cycle interface
    K["L2_w1024_quarter_diagnostic"] = (E.link(2, 1024, on=16, per=64), 256, dict(burst=0))   # 256: the abstract model's arrival, made physical
    for uq in (1024, 16384):                                                            # 128 B/cycle produced in bursts of 512 B/cycle, sent through 256 B/cycle
        for cl in (0, 8):
            K[f"L3_r128_w256_u{uq}_c{cl}"] = (E.link(3, 256, on=16, per=64, burst=512, uq=uq, cl=cl), 256, dict(burst=0))
    K["L3_r128_w128_u16384_c2"] = (E.link(3, 128, on=16, per=64, burst=512, uq=16384, cl=2), 256, dict(burst=0))
    K["L3_r192_w256_u16384_c2"] = (E.link(3, 256, on=16, per=64, burst=768, uq=16384, cl=2), 256, dict(burst=0))
    K["L3_r256_w256_u16384_c2"] = (E.link(3, 256, on=16, per=64, burst=1024, uq=16384, cl=2), 256, dict(burst=0))
    return K


def group_d():
    """physical link and buffer sizing: every link of `links` with six ingress buffers, the dependency-aware policy, eight banks; the steady links and the abstract model also on four banks"""
    L = []
    for nme, (lk, rate, ov) in links().items():
        for o in (("b8x64", "b4x64") if nme.startswith(("L1", "L0")) else ("b8x64",)):
            for buf in BUFS:
                for sn in DSC:
                    a = W("W2", org=o, rate=rate, buf=buf, vl=4)
                    if lk:
                        a["link"] = dict(lk)
                    L.append(("D:" + nme, a, SCN(sn, **({"burst": ov["burst"]} if (lk is None or sn == "mixed_bursty") else {}))))
    return L


def candidates(buf=4096):
    """the final comparison: the phase-5.2.4e baseline and balanced point, and four and eight banks with the dependency-aware policies, on a 256 B/cycle steady physical interface unless it is the 5.2.4e point as it was"""
    lk = E.link(1, 256)
    C = {"E0_4e_baseline": A(), "E1_4e_balanced": A(org="b8x64", rate=256, buf=8192, vl=4, F=2)}
    for o in ("b4x64", "b8x64"):
        n = o[1]
        C[f"B{n}_W0"] = dict(W("W0", org=o, rate=256, buf=buf, vl=4), link=dict(lk))
        C[f"B{n}_W2"] = dict(W("W2", org=o, rate=256, buf=buf, vl=4), link=dict(lk))
        C[f"B{n}_W3"] = dict(W("W3", org=o, rate=256, buf=buf, vl=4), link=dict(lk))
        C[f"B{n}_FA16"] = dict(W("FA", org=o, rate=256, buf=buf, vl=4, F=16), link=dict(lk))
    C["B4_W2_w128"] = dict(W("W2", org="b4x64", rate=128, buf=buf, vl=4), link=E.link(1, 128))
    C["B8_W2_w128"] = dict(W("W2", org="b8x64", rate=128, buf=buf, vl=4), link=E.link(1, 128))
    return C


VARIANTS = [("fresh_reads", dict(garr="bursty")), ("fresh_reads", dict(garr="irregular")), ("resident_stores", dict(garr="bursty")), ("asym_irregular", dict(garr="bursty")), ("split_fresh", dict(phase=16)), ("split_post", dict(phase=8)),
            ("fresh_post2", dict(crit="none")), ("resident_post", dict(crit="none"))]


def group_e(buf=4096):
    L = []
    for nme, a in candidates(buf).items():
        for sn in S12:
            L.append(("E:" + nme, a, SCN(sn, **({"burst": 0} if a.get("link") and sn == "mixed_bursty" else {}))))
        for sn, ov in VARIANTS:
            L.append(("E_variant:" + nme, a, SCN(sn, **ov)))
        for tn in ("t_full_fresh", "t_split_fresh", "t_resident_post", "t_fresh_post2", "t_split_post", "t_chain_mvm"):
            L.append(("E_target:" + nme, a, SCN(tn)))
    return L


def explore():
    """the targeted cycle-model experiments (groups A to E) -> arbitration_results.csv, physical_link_results.csv, buffer_sizing_results.csv, pareto_frontier.csv, exploration_summary.json"""
    os.makedirs(OUT, exist_ok=True)
    T = {}
    rows = {}

    def go(name, L):
        t0 = time.time()
        new = [(g, a, s) for g, a, s in L if (g, E.cid(a, s) + (f"+ph{s['phase']}" if s.get("phase") else "")) not in rows]
        seen = {}
        todo = []
        for g, a, s in new:                          # a configuration asked by several groups is simulated once
            i = E.cid(a, s) + (f"+ph{s['phase']}" if s.get("phase") else "")
            if i not in seen:
                seen[i] = len(todo); todo.append((g, a, s))
        res = run_rows(todo)
        for g, a, s in new:
            i = E.cid(a, s) + (f"+ph{s['phase']}" if s.get("phase") else "")
            r = dict(res[seen[i]]); r["group"] = g
            rows[(g, i)] = r
        T[name] = round(time.time() - t0, 1)
        print(f"  group {name}: {len(L)} asked, {len(todo)} simulated, {T[name]} s", flush=True)
        return [rows[(g, E.cid(a, s) + (f"+ph{s['phase']}" if s.get("phase") else ""))] for g, a, s in L]

    RA, RB, RC = go("A", group_a()), go("B", group_b()), go("C", group_c())
    RD = go("D", group_d())
    # the buffer of the final candidates: the smallest of the sweep within 1 % of the largest's cycles on the 256 B/cycle steady interface, over the scenarios of group D and both organisations
    need = 256
    for o in ("b4x64", "b8x64"):
        for sn in DSC:
            rr = {r["buf"]: r["cycles"] for r in RD if r["group"] == "D:L1_steady_w256" and r["org"] == o and r["scenario"].split("+")[0] == sn and r["status"] == "ok"}
            need = max(need, min(b for b in BUFS if rr[b] <= rr[BUFS[-1]] * 1.01))
    RE = go("E", group_e(need))
    allr = list(rows.values())
    uniq = {}
    for r in allr:
        uniq.setdefault(r["config_id"], r)
    write_csv("arbitration_results.csv", RA + RB + RC + RE)
    write_csv("physical_link_results.csv", RD)
    # buffer sizing: per link, organisation and scenario, the cycles by buffer and the smallest buffer within 1 % of the best of the sweep
    bz = []
    for nme, (lk, rate, ov) in links().items():
        for o in ("b8x64", "b4x64"):
            for sn in DSC:
                rr = {r["buf"]: r for r in RD if r["group"] == "D:" + nme and r["org"] == o and r["scenario"].split("+")[0] == sn and r["status"] == "ok"}
                if len(rr) != len(BUFS):
                    continue
                best = min(r["cycles"] for r in rr.values())
                suff = min(b for b in BUFS if rr[b]["cycles"] <= best * 1.01)
                a = dict(W("W2", org=o, rate=rate, buf=256, vl=4), **({"link": dict(lk)} if lk else {}))
                lr = E.link_rates(a) if lk else dict(average_offered=rate, physical_width=4 * rate, dma_write=max(1, min(4, math.ceil(rate / 64))) * 64)
                if lk is None:
                    formula, basis = 48 * rate, "abstract burst: (4 r - r) x 16"
                elif lk["mode"] == 1:
                    formula, basis = 2 * lk["pw"], "steady interface: no burst to absorb; two cycles of the width, because a word accepted in a cycle is visible to the DMA in the next (no bypass)"
                elif lk["mode"] == 2:
                    formula, basis = max(2 * lk["pw"], (lk["pw"] - min(lk["pw"], lr["dma_write"])) * lk["on"]), "two cycles of the width; more only if the interface is wider than what the DMA can write: (width - DMA write width) x available cycles"
                else:
                    formula, basis = lk["pw"] * (lk["cl"] + 2), "physical width x (credit return latency + 2): the credits in flight; the burst itself is held in the upstream queue"
                bz.append(dict(link=nme, org=o, scenario=sn, average_offered_bytes_per_cycle=lr["average_offered"], physical_width=lr["physical_width"], dma_write_width=lr["dma_write"], **{f"cycles_buf_{b}": rr[b]["cycles"] for b in BUFS},
                               best_cycles=best, smallest_buffer_within_1pct=suff, analytic_requirement_bytes=formula, analytic_basis=basis, high_water_at_largest_buffer_bytes=rr[BUFS[-1]].get("ingress_level_max_bytes_te", rr[BUFS[-1]].get("dma_ingress_max_bytes_te")),
                               accepted_bytes_per_cycle_at_sufficient=rr[suff].get("accepted_bytes_per_cycle_te", rr[suff].get("dma_bytes_per_cycle_te")), upstream_queue_max_bytes=rr[suff].get("upstream_queue_max_bytes_te"),
                               wait_dma_at_smallest=rr[BUFS[0]]["wait_dma"], wait_dma_at_sufficient=rr[suff]["wait_dma"]))
    write_csv("buffer_sizing_results.csv", bz)
    # the final comparison: twelve scenarios per candidate, against the best cycles among the candidates and groups A and B per scenario
    C = candidates(need)
    best = {sn: min(r["cycles"] for r in allr if r["scenario"] == sn and r["status"] == "ok" and r["scale"] == "16x16") for sn in S12}
    pf = []
    for nme, a in C.items():
        rr = [rows[("E:" + nme, E.cid(a, SCN(sn, **({"burst": 0} if a.get("link") and sn == "mixed_bursty" else {}))))] for sn in S12]
        ok = all(r["status"] == "ok" for r in rr)
        ratio = [r["cycles"] / best[sn] if sn in best else None for r, sn in zip(rr, S12)]
        # mixed_bursty on a steady physical link is its own scenario: its best is among the candidates
        mb = [rows[("E:" + n2, E.cid(a2, SCN("mixed_bursty", burst=0)))]["cycles"] for n2, a2 in C.items() if a2.get("link")]
        if a.get("link"):
            ratio[S12.index("mixed_bursty")] = rr[S12.index("mixed_bursty")]["cycles"] / min(mb)
        var = [rows[("E_variant:" + nme, E.cid(a, SCN(sn, **ov)) + (f"+ph{ov['phase']}" if ov.get("phase") else ""))] for sn, ov in VARIANTS]
        tg = [rows[("E_target:" + nme, E.cid(a, SCN(tn)))] for tn in ("t_full_fresh", "t_split_fresh", "t_resident_post", "t_fresh_post2", "t_split_post", "t_chain_mvm")]
        gg = [r["gvu_words_per_cycle"] for r in rr if r.get("gvu_words_per_cycle")]
        pf.append(dict(candidate=nme, org=a["org"], policy=pol_of(a), wait_bound=a.get("wbnd", 0), rate=a["rate"], buf=a["buf"], vl=a["vl"], F=a["F"], link=("L0 abstract" if not a.get("link") else f"L1 steady {a['link']['pw']} B/cycle"),
                       finishes_all=int(ok), perf_geomean=round(math.exp(sum(math.log(x) for x in ratio) / len(ratio)), 5), perf_worst=round(max(ratio), 5), worst_scenario=S12[ratio.index(max(ratio))],
                       gvu_words_per_cycle_mean=round(sum(gg) / len(gg), 4), total_ge=rr[0]["total_ge"], logic_ge=rr[0]["logic_ge"], write_arbiter_ge=rr[0]["write_arbiter_ge"], storage_bits=rr[0]["storage_bits"],
                       wait_max_result_writer=max(r.get("wait_result_writer_max", 0) for r in rr + var), wait_max_dma=max(r.get("wait_dma_max", 0) for r in rr + var), wait_max_vector_unit=max(r.get("wait_vector_unit_max", 0) or 0 for r in rr + var),
                       variants_worst_against_own_nominal=round(max(v["cycles"] / rows[("E:" + nme, E.cid(a, SCN(sn, **({"burst": 0} if a.get("link") and sn == "mixed_bursty" else {}))))]["cycles"] for v, (sn, ov) in zip(var, VARIANTS)), 4),
                       **{f"cycles_{sn}": r["cycles"] for sn, r in zip(S12, rr)}, **{f"cycles_{tn}": r["cycles"] for tn, r in zip(("t_full_fresh", "t_split_fresh", "t_resident_post", "t_fresh_post2", "t_split_post", "t_chain_mvm"), tg)}))
    bg = min(p["perf_geomean"] for p in pf); bw = min(p["perf_worst"] for p in pf)
    for p in pf:
        p["within_2pct_geomean_and_5pct_worst_of_the_best"] = int(p["perf_geomean"] <= bg * 1.02 and p["perf_worst"] <= bw * 1.05)
        p["non_dominated"] = int(not any(q is not p and q["perf_geomean"] <= p["perf_geomean"] and q["perf_worst"] <= p["perf_worst"] and q["total_ge"] <= p["total_ge"] and
                                         (q["perf_geomean"] < p["perf_geomean"] or q["perf_worst"] < p["perf_worst"] or q["total_ge"] < p["total_ge"]) for q in pf))
    write_csv("pareto_frontier.csv", pf)
    nst = {}
    for r in uniq.values():
        nst[r["status"]] = nst.get(r["status"], 0) + 1
    json.dump(dict(stage="targeted cycle-model experiments", evidence="CYCLE_SIMULATED", configurations=len(uniq), rows=len(allr), status=nst, by_group={g: sum(1 for (gg_, i) in rows if gg_.split(":")[0] == g) for g in sorted({k[0].split(":")[0] for k in rows})},
                   runtime_s=T, model_cpu_seconds=round(sum(r["runtime_s"] for r in uniq.values()), 1), target_scale=sum(1 for r in uniq.values() if r["scale"] == "64x64"), candidate_buffer_bytes=need,
                   model_sha256_16=E.MODEL_SHA(), cost_note="the arbiter's gate count comes from synth.json when it exists at the time of the run"), open(os.path.join(OUT, "exploration_summary.json"), "w"), indent=1)
    print(f"{len(uniq)} configurations simulated ({sum(1 for r in uniq.values() if r['scale'] == '64x64')} at the target); status {nst}; candidate buffer {need} B")
    for p in sorted(pf, key=lambda p: p["perf_geomean"]):
        print(f"  {p['candidate']:16s} geomean {p['perf_geomean']:.4f} worst {p['perf_worst']:.4f} ({p['worst_scenario']}) GE {p['total_ge']:,} within {p['within_2pct_geomean_and_5pct_worst_of_the_best']} waits rw/dm/gv {p['wait_max_result_writer']}/{p['wait_max_dma']}/{p['wait_max_vector_unit']}")
    return 0


# ---------------------------------------------------------------- analytical bandwidth requirements at the 64x64 target (workstream B)
def load_rows(name="arbitration_results.csv"):
    R = list(csv.DictReader(open(os.path.join(OUT, name))))
    for r in R:
        for k, v in r.items():
            if v == "":
                r[k] = None
            else:
                try:
                    r[k] = int(v)
                except ValueError:
                    try:
                        r[k] = float(v)
                    except ValueError:
                        pass
    return R


def bounds():
    """first-order bandwidth per workload class at the target (BF16 operands, FP32 results, K = 128 unless said) [ANALYTICAL], beside the simulated cycles on four and eight banks -> analytical_bounds.csv"""
    R = load_rows()
    by = {(r["scenario"], r["org"], r["policy"], r["rate"]): r for r in R if r["group"] == "B_target"}
    M_, N_, K_ = 64, 64, 128
    A_, B_, C_ = M_ * K_ * 2, K_ * N_ * 2, M_ * N_ * 4
    ii = K_ + N_ - 1
    CL = [  # class, target scenario, DMA bytes per round, result bytes, vector read, vector write, interval, assumptions
        ("FULL fresh operands", "t_full_fresh", A_ + B_, C_, 0, 0, ii, "a new A (activations) and a new B (weights) block per tile; FP32 result written to L0"),
        ("independent SPLIT, fresh operands", "t_split_fresh", A_ + 2 * B_, C_, 0, 0, ii, "two partitions of 32 rows: A in aggregate one block, a B block per partition; the partitions' results in aggregate one block"),
        ("FULL resident weights", "t_full_resident", A_, C_, 0, 0, ii, "B stays in its operand context after the first tile: only A is refilled"),
        ("FULL resident activations", None, B_, C_, 0, 0, ii, "A stays in its operand context: only B is refilled (not simulated at the target)"),
        ("shared-weight SPLIT", "t_split_shared", A_ + B_, C_, 0, 0, ii, "both partitions use one B block per round"),
        ("FULL resident weights + unary post-processing", "t_resident_post", A_, C_, C_, C_, ii, "the vector unit reads the FP32 result from L0 and writes an FP32 vector of the same size; the result region lives until the operation is done"),
        ("FULL fresh + binary post-processing", "t_fresh_post2", A_ + B_, C_, 2 * C_, C_, ii, "as unary, with a second source read from a resident vector in L0"),
        ("independent SPLIT fresh + unary post-processing", "t_split_post", A_ + 2 * B_, C_, C_, C_, ii, "one operation per partition's tile"),
        ("matrix-vector-matrix chain (K = 64, resident weights)", "t_chain_mvm", 0, M_ * N_ * 2, M_ * N_ * 4, M_ * N_ * 4, 64 + N_ - 1, "A is the BF16 result of the tile before (no refill); the vector unit moves the result region in place, rows at the stride of FP32 rows (the padding is moved too); "
         "the operation is serial with the tiles, so the interval grows by its latency"),
    ]
    out = []
    for name, tn, dma, res, vrd, vwr, iv, why in CL:
        wr = dma + res + vwr
        rd = dma + vrd                                   # every refilled block is read once by the feeder; the vector unit's reads
        row = dict(workload_class=name, target_scenario=tn or "", A_bytes=A_ if "chain" not in name else 0, B_bytes=B_, C_bytes=res, dma_bytes_per_round=dma, result_bytes_per_round=res, vector_read_bytes_per_round=vrd,
                   vector_write_bytes_per_round=vwr, reference_interval_cycles=iv, dma_demand_bytes_per_cycle=round(dma / iv, 1), result_write_demand=round(res / iv, 1), vector_write_demand=round(vwr / iv, 1),
                   l0_write_demand=round(wr / iv, 1), l0_read_demand=round(rd / iv, 1), write_capacity_4_banks=256, write_capacity_8_banks=512, write_demand_over_4_banks=round(wr / iv / 256, 3), write_demand_over_8_banks=round(wr / iv / 512, 3),
                   read_demand_over_4_banks=round(rd / iv / 256, 3), interval_bound_4_banks_aggregate=round(max(iv, wr / 256), 1), interval_bound_8_banks_aggregate=round(max(iv, wr / 512), 1),
                   four_banks_sustain_the_reference_interval_in_aggregate=int(wr / iv <= 256), assumptions=why, evidence="ANALYTICAL")
        if tn:
            g = lambda o, p: by.get((tn, o, p, 256))
            for o in ("b4x64", "b8x64"):
                for p in ("W0", "W2"):
                    r = g(o, p)
                    row[f"cycles_{o[:2]}_{p}"] = r["cycles"] if r else None
                    row[f"interval_{o[:2]}_{p}"] = r["steady_interval"] if r else None
            c40, c42, c80, c82 = (row[k] for k in ("cycles_b4_W0", "cycles_b4_W2", "cycles_b8_W0", "cycles_b8_W2"))
            gap0, gap2 = c40 / c82 - 1, c42 / c82 - 1
            agg = max(iv, wr / 256) / iv - 1
            cause = []
            if gap0 - gap2 > 0.02:
                cause.append(f"arbitration: {100 * (gap0 - gap2):.0f} points removed by the dependency-aware policy")
            if gap2 > 0.02:
                if agg > 0.02:
                    cause.append(f"insufficient aggregate write bandwidth: the demand is {100 * wr / iv / 256:.0f} % of four banks (bound {100 * agg:.0f} %)")
                    if gap2 - agg > 0.03:
                        cause.append(f"beyond the aggregate bound {100 * (gap2 - agg):.0f} points: per-bank contention and the transient bursts of results and refill")
                else:
                    cause.append("per-bank contention and dependency serialization (the aggregate demand fits four banks)")
            row.update(four_bank_gap_existing_arbitration=round(gap0, 4), four_bank_gap_improved_arbitration=round(gap2, 4), remaining_gap_cause="; ".join(cause) or "none: within 2 % of eight banks", simulated_evidence="CYCLE_SIMULATED at 64x64, 256 B/cycle")
        out.append(row)
    write_csv("analytical_bounds.csv", out)
    for r in out:
        print(f"{r['workload_class'][:46]:46s} write {r['l0_write_demand']:6.1f} B/c ({100 * r['write_demand_over_4_banks']:.0f} % of 4 banks) gap W0 {r.get('four_bank_gap_existing_arbitration')} W2 {r.get('four_bank_gap_improved_arbitration')} {str(r.get('remaining_gap_cause'))[:90]}")
    return 0


# ---------------------------------------------------------------- RTL selection with predictions, validation
def predict1(x):
    a, s = x
    if a.get("stall"):
        return dict(finishes=True, rtl_only=True, why="injected stalls are random in the bench: the cycle model does not follow them")
    p = E.predict_one((a, s))
    run = E._prep(a, s)
    m = E.model_run(run, max_cycles=E.MAXC[run["R"]])
    c = m["counters"]
    p.update(wwait_max=c["wwait_max"], wwait_sum=c["wwait_sum"], wwait_hist=c["wwait_hist"], dma_start_cycles=c.get("dma_start", []))
    if a.get("link"):
        p.update(link={k: c[k] for k in ("link_offered", "link_accepted", "ing_full", "ing_empty", "link_bp", "link_cstarve", "up_pstall", "ing_lvl_sum", "ing_lvl_max", "up_uq_max", "ing_starve", "ing_hist")})
    return p


def select():
    import random
    t0 = time.time()
    sel = {}

    def add(a, s, cat, held=False):
        i = E.cid(a, s) + (f"+ph{s['phase']}" if s.get("phase") else "") + ("+stall" if a.get("stall") else "")
        e = sel.setdefault(i, dict(id=i, arch=dict(a), scen=dict(s), categories=[], held_out=held))
        if cat not in e["categories"]:
            e["categories"].append(cat)

    K = links()
    lk = lambda nme, buf, o="b8x64", pn="W2": dict(W(pn, org=o, rate=K[nme][1], buf=buf, vl=4), **({"link": dict(K[nme][0])} if K[nme][0] else {}))
    for pn in POL:
        add(W(pn, rate=256), SCN("fresh_post2"), "arbitration")
    for pn in ("W0", "W2", "W3"):
        add(W(pn, rate=256), SCN("split_post"), "arbitration")
    for pn in ("W0", "W1", "W2"):
        add(W(pn, rate=256), SCN("resident_stores"), "arbitration")
    for pn in ("W1", "W2"):
        add(W(pn, rate=256), SCN("fresh_reads"), "arbitration")
    for pn in ("W0", "W2"):
        add(W(pn, rate=256, org="b8x64"), SCN("fresh_post2"), "arbitration")
    add(W("W2", rate=256), SCN("fresh_post2", crit="none"), "criticality_hint"); add(W("W2", rate=256), SCN("fresh_post2", crit="all"), "criticality_hint"); add(W("W2", rate=256), SCN("resident_stores", crit="all"), "criticality_hint")
    for rate in (64, 128, 192):
        add(W("W2", rate=rate), SCN("fresh_post2"), "bandwidth")
    for pn in ("W0", "W2"):
        add(W(pn, rate=256), SCN("resident_post"), "bandwidth")
    st = dict(rate=256, vl=4)
    add(W("W3", wbnd=4, **st), SCN("fresh_post2"), "stress"); add(W("W3", wbnd=32, **st), SCN("fresh_post2"), "stress"); add(W("W1", **st), SCN("fresh_reads", gkind="fill"), "stress")
    add(W("W3", wbnd=8, **st), SCN("fresh_reads", gkind="fill"), "stress"); add(W("W3", wbnd=16, **st), SCN("asym_irregular"), "stress"); add(W("W2", org="b8x64", **st), SCN("mixed_bursty", crit="all"), "stress")
    add(W("W3", wbnd=8, **st), SCN("chain_mvm"), "stress")
    add(dict(W("W3", wbnd=8, **st), stall=1), SCN("fresh_post2"), "stress_injected_stalls"); add(dict(W("W3", wbnd=4, **st), stall=1), SCN("fresh_reads", gkind="fill"), "stress_injected_stalls")
    for nme, buf, sn in (("L1_steady_w256", 256, "full_fresh"), ("L1_steady_w256", 4096, "full_fresh"), ("L1_steady_w64", 1024, "full_fresh"), ("L2_w256_quarter", 256, "full_fresh"), ("L2_w256_quarter", 16384, "full_fresh"),
                         ("L2_w1024_quarter_diagnostic", 256, "full_fresh"), ("L2_w1024_quarter_diagnostic", 12288, "full_fresh"), ("L3_r128_w256_u1024_c8", 256, "full_fresh"), ("L3_r128_w256_u1024_c8", 4096, "full_fresh"),
                         ("L3_r128_w256_u16384_c0", 1024, "fresh_post2"), ("L3_r256_w256_u16384_c2", 8192, "mixed_bursty")):
        add(lk(nme, buf), SCN(sn, burst=0), "link_and_buffer")
    add(lk("L0_abstract_burst_128", 1024), SCN("mixed_bursty", burst=1), "link_and_buffer"); add(lk("L0_abstract_burst_128", 8192), SCN("mixed_bursty", burst=1), "link_and_buffer")
    X = json.load(open(os.path.join(OUT, "exploration_summary.json")))
    C = candidates(X["candidate_buffer_bytes"])
    for nme in ("B4_W2", "B4_W3", "B8_W2", "B8_W3"):
        for sn in ("fresh_post2", "split_post", "full_fresh", "chain_mvm"):
            add(C[nme], SCN(sn), "candidate")
    for pn in ("W2", "W3"):
        add(W(pn, rate=256), SCN("t_fresh_post2"), "target"); add(W(pn, rate=256), SCN("t_split_post"), "target")
    for pn in ("W0", "W2"):
        add(W(pn, rate=256, org="b8x64"), SCN("t_fresh_post2"), "target")
    add(W("W2", rate=256, org="b8x64"), SCN("t_split_post"), "target"); add(W("W2", rate=256), SCN("t_full_fresh"), "target"); add(W("W2", rate=256, org="b8x64"), SCN("t_full_fresh"), "target"); add(W("W2", rate=256), SCN("t_chain_mvm"), "target")
    for nme in ("B4_W2", "B8_W2"):
        for tn in ("t_fresh_post2", "t_split_post"):
            add(C[nme], SCN(tn), "target_candidate")
    done = {r["config_id"] for r in load_rows()} | {r["config_id"] for r in load_rows("physical_link_results.csv")}
    rng = random.Random(52461)
    n = 0
    while n < 12:
        pn = rng.choice(POL)
        a = W(pn, wbnd=rng.choice([4, 8, 16, 32]) if pn == "W3" else None, org=rng.choice(["b4x64", "b8x64"]), rate=rng.choice([64, 128, 192, 256]), buf=rng.choice(BUFS), vl=rng.choice([1, 2, 4]), F=rng.choice([2, 4, 8, 16]))
        nme = rng.choice([None, None] + list(K))
        tgt = n >= 10
        s = SCN(rng.choice(list(E.TSCEN) if tgt else S12))
        if nme and K[nme][0]:
            a["link"] = dict(K[nme][0]); a["rate"] = 256; s["burst"] = 0
        if not tgt and rng.random() < 0.3:
            s["crit"] = rng.choice(["none", "all"])
        i = E.cid(a, s)
        if i in done or i in sel:
            continue
        try:
            E._prep(a, s)
        except AssertionError:
            continue
        add(a, s, "held_out_target" if tgt else "held_out", held=True); n += 1
    L = list(sel.values())
    with ProcessPoolExecutor(10) as ex:
        preds = list(ex.map(predict1, [(e["arch"], e["scen"]) for e in L]))
    for e, p in zip(L, preds):
        e["prediction"] = p
    cats = {}
    for e in L:
        for c in e["categories"]:
            cats[c] = cats.get(c, 0) + 1
    json.dump(dict(what="the RTL validation set of phase 5.2.4e.1 with the cycle model's predictions, written by `python3 tb/p524e1.py select` and committed before the RTL runs", evidence="CYCLE_SIMULATED", entries=L, by_category=cats,
                   held_out=sum(e["held_out"] for e in L), target_scale=sum(1 for e in L if e["scen"]["name"].startswith("t_")), rtl_only=sum(1 for e in L if e["prediction"].get("rtl_only")), runtime_s=round(time.time() - t0, 1),
                   model_sha256_16=E.MODEL_SHA()), open(os.path.join(OUT, "rtl_selection.json"), "w"), indent=1)
    print(f"selected {len(L)} configurations for RTL ({sum(e['held_out'] for e in L)} held out, {sum(1 for e in L if e['scen']['name'].startswith('t_'))} at the target): {cats}")
    return 0


def validate():
    t0 = time.time()
    X = json.load(open(os.path.join(OUT, "rtl_selection.json")))
    L = X["entries"]
    res = rtl_runs([(e["id"], e["arch"], e["scen"], e["categories"], e["held_out"]) for e in L], "validate")
    rows = []
    for r, e in zip(res, L):
        p, c, run = e["prediction"], r["cnt"], r["run"]
        nwc = 2 + int(bool(run.get("gvu"))) + 1
        wm = [c.get(f"wwait_c{k}_max") for k in range(nwc)]
        if p.get("rtl_only"):
            a = e["arch"]
            row = dict(config_id=e["id"], run_dir=run["id"], categories="|".join(e["categories"]), held_out=int(e["held_out"]), scale=f"{run['R']}x{run['C']}", scenario=E.sname(e["scen"]), **{k: a[k] for k in E.AKEYS}, rtl_passed=int(r["ok"]),
                       rtl_consistent=int(bool(r["summary"].get("consistent"))), final_memory_mismatches=c.get("l0_image_mismatches"), rtl_cycles=c.get("cycles"), all_equal="", rtl_wall_s=r.get("wall"))
        else:
            row = E.compare(r, e)
            eqw = wm == p["wwait_max"] and [[c.get(f"wwait_c{k}_h{h}") for h in range(9)] for k in range(nwc)] == p["wwait_hist"] and [c.get(f"wwait_c{k}_sum") for k in range(nwc)] == p["wwait_sum"]
            eql = True
            if p.get("link"):
                K_ = (("link_words_offered", "link_offered"), ("link_words_accepted", "link_accepted"), ("ingress_full_cycles", "ing_full"), ("ingress_empty_cycles", "ing_empty"), ("link_backpressure_cycles", "link_bp"),
                      ("link_credit_starved_cycles", "link_cstarve"), ("upstream_production_stalled_cycles", "up_pstall"), ("ingress_level_sum", "ing_lvl_sum"), ("ingress_level_max", "ing_lvl_max"), ("upstream_queue_max", "up_uq_max"),
                      ("dma_busy_ingress_empty_cycles", "ing_starve"))
                eql = all(c.get(k) == p["link"][mk] for k, mk in K_) and [c.get(f"ingress_level_h{i}") for i in range(6)] == p["link"]["ing_hist"]
            row.update(arbitration_waits_equal=int(eqw), link_and_buffer_counters_equal=int(eql) if p.get("link") else "", all_equal=int(bool(row["all_equal"]) and eqw and eql))
        a = e["arch"]
        row.update(policy=pol_of(a), wait_bound=a.get("wbnd", 0), crit_hint=e["scen"].get("crit", "auto"), link_model=("L0" if not a.get("link") else f"L{a['link']['mode']}"), wait_max_result_writer=wm[0], wait_max_dma=wm[1],
                   wait_max_vector_unit=wm[2] if run.get("gvu") else "", wait_bound_plus_clients=(a.get("wbnd", 0) + nwc - 1) if a.get("wbnd") else "",
                   waits_within_the_bound=int(max(x or 0 for x in wm) <= a["wbnd"] + nwc - 1) if a.get("wbnd") else "", hazards=c.get("same_cycle_read_write_hazards", 0),
                   link_words_accepted=c.get("link_words_accepted") if a.get("link") else "", link_words_sent=c.get("link_words_sent") if a.get("link") else "", dma_words=c.get("dma_words"))
        rows.append(row)
        if not (row["rtl_passed"] and (row["all_equal"] in (1, ""))):
            print("DIFFERS", e["id"], {k: v for k, v in row.items() if k.endswith("_equal") and v == 0}, r["errors"][:2], [k for k, v in r["summary"].get("consistency", {}).items() if not v])
    write_csv("rtl_validation.csv", rows)
    dt = time.time() - t0
    cmp_ = [r for r in rows if r["all_equal"] != ""]
    json.dump(dict(stage="RTL validation", evidence="RTL_SIMULATED", runs=len(rows), passed=sum(r["rtl_passed"] for r in rows), consistent=sum(r["rtl_consistent"] for r in rows), compared_with_the_model=len(cmp_),
                   all_equal=sum(r["all_equal"] for r in cmp_), rtl_only=len(rows) - len(cmp_), held_out=sum(r["held_out"] for r in rows), held_out_all_equal=sum(r["all_equal"] for r in cmp_ if r["held_out"]),
                   target_scale=sum(1 for r in rows if r["scale"] == "64x64"), runtime_s=round(dt, 1), git_base_commit=p51._git("rev-parse", "HEAD"), tools=p51.tool_versions()), open(os.path.join(OUT, "validation_summary.json"), "w"), indent=1)
    print(f"{len(rows)} RTL runs in {dt:.0f} s: {sum(r['rtl_passed'] for r in rows)} pass; {sum(r['all_equal'] for r in cmp_)} of {len(cmp_)} equal to the prediction in every compared respect; {len(rows) - len(cmp_)} RTL only")
    return 0 if all(r["rtl_passed"] and r["all_equal"] in (1, "") for r in rows) else 1


# ---------------------------------------------------------------- correctness: regression at 8x8, seeded bugs, forward progress, earlier phases
def reg_entries():
    """8x8 engine runs with every client, the write policies of this phase and the physical links"""
    E5, W5 = B5.reg_entries()
    o = lambda nb, w8, **kw: B3.org("x", nb, w8, **kw)
    Wr = {wn: dict(w, R=8, C=8) for wn, w in W5.items()}
    P8 = lambda pn, wbnd=None, **kw: dict(W(pn, wbnd=wbnd, **{k: v for k, v in kw.items() if k in E.SPACE}), l0cap=8192, **{k: v for k, v in kw.items() if k not in E.SPACE})
    KN = {  # name -> (architecture, organisation, vector traffic, arrival, scenario overrides)
        "w1_post": (P8("W1", rate=256), o(4, 2), "post", "cont", {}), "w2_post2": (P8("W2", rate=256, vl=1), o(4, 2), "post2", "cont", {}), "w3b4_post": (P8("W3", 4, rate=256, vl=4), o(4, 2), "post", "cont", {}),
        "w3b2_fill": (P8("W3", 2, rate=192), o(4, 2), "fill", "cont", {}), "w2_all_map": (P8("W2", rate=128), o(4, 2), "map", "cont", dict(crit="all")), "w2_none_post": (P8("W2", rate=256), o(4, 2), "post", "cont", dict(crit="none")),
        "w2_b8_bin": (P8("W2", org="b8x64", rate=256), o(8, 2), "bin", "bursty", {}), "w3_chain": (P8("W3", 8, rate=128), o(4, 2), "chain", "cont", {}), "w3_stall_post": (P8("W3", 4, rate=256, stall=1), o(4, 2), "post", "cont", {}),
        "l1_w2_post": (dict(P8("W2", rate=256, buf=1024), link=E.link(1, 128)), o(4, 2), "post", "cont", {}), "l2_w3_red": (dict(P8("W3", 4, rate=256, buf=256), link=E.link(2, 256, on=8, per=32)), o(4, 2), "red", "irregular", {}),
        "l3_w2_post2": (dict(P8("W2", rate=256, buf=512), link=E.link(3, 128, on=8, per=32, burst=512, uq=1024, cl=3)), o(4, 2), "post2", "cont", {}),
        "l3_w0_fill": (dict(P8("W0", rate=256, buf=4096), link=E.link(3, 256, on=16, per=64, burst=1024, uq=2048, cl=0)), o(4, 2), "fill", "cont", {}),
        "l1_r2_w3_chain": (dict(P8("W3", 8, rate=256, buf=256), link=E.link(1, 64)), o(4, 2, RLAT=2), "chain", "cont", {}),
    }
    out = []
    for kn, (a, od, gk, ga, ov) in KN.items():
        for wn in Wr:
            if (gk == "chain") != wn.startswith("chain"):
                continue
            if gk in ("post", "post2") and wn in ("irregular", "special") and kn not in ("w1_post", "l1_w2_post"):
                continue
            out.append((dict(a, orgdef=od, org="b8x64" if od["NB"] == 8 else "b4x64"), dict(dict(name="reg", workload=wn, gkind=gk, garr=ga, burst=0), **ov), f"reg1_{wn}__{kn}"))
    return out, Wr


def _cmp_all(r, work):
    """events and this phase's counters against the cycle model -> differences"""
    d = E.cmp_model(r, work)
    run, c = r["run"], r["cnt"]
    mc = E.model_run(run)["counters"]
    nwc = len(mc["wwait_max"])
    if [c.get(f"wwait_c{k}_max") for k in range(nwc)] != mc["wwait_max"] or [[c.get(f"wwait_c{k}_h{h}") for h in range(9)] for k in range(nwc)] != mc["wwait_hist"]:
        d.append(("write waits", [c.get(f"wwait_c{k}_max") for k in range(nwc)], mc["wwait_max"]))
    if run["arch"].get("link") and (c.get("link_words_accepted") != mc["link_accepted"] or c.get("ingress_level_max") != mc["ing_lvl_max"] or c.get("ingress_full_cycles") != mc["ing_full"] or c.get("link_credit_starved_cycles") != mc["link_cstarve"]):
        d.append(("link", c.get("link_words_accepted"), mc["link_accepted"], c.get("ingress_level_max"), mc["ing_lvl_max"]))
    return d


def regress():
    t0 = time.time()
    tmp = tempfile.mkdtemp(prefix="p524e1_")
    En, Wr = reg_entries()
    runs = [E.prepare(a, s_, Wr, files=True, work=tmp, rid=rid) for a, s_, rid in En]
    res, _ = p51.execute(runs, cfgs=[M2], workdir=tmp, quiet=True)
    bad = mm = cmp_n = 0
    for r in res:
        if not r["ok"]:
            bad += 1; print("ENGINE FAIL", r["run"]["id"], r["errors"][:2])
        elif not any(x in r["run"]["id"] for x in ("irregular", "special", "stall")):
            d = _cmp_all(r, tmp)
            cmp_n += 1; mm += bool(d)
            if d:
                print("MODEL DIFFERS", r["run"]["id"], d[:3])
    c = lambda k: sum(r["cnt"].get(k, 0) for r in res if r["ok"])
    _record(regress=dict(bench="tb/mx/tb_mxs.sv, 8x8, KMAX 16: result writer, DMA, vector-unit client, the write policies W0 to W3 and the physical links L1 to L3", runs=len(res), failing=bad, model_compared=cmp_n, model_differs=mm, kinds=14,
                         tiles=c("tiles"), dma_words=c("dma_words"), gvu_operations=c("gvu_operations"), critical_operations=c("gvu_critical_operations"), link_words_accepted=c("link_words_accepted"),
                         ingress_full_cycles=c("ingress_full_cycles"), link_credit_starved_cycles=c("link_credit_starved_cycles"), same_cycle_read_write_hazards=c("same_cycle_read_write_hazards"),
                         longest_wait_of_a_write_client=max(max(r["cnt"].get(f"wwait_c{k}_max", 0) for k in range(4)) for r in res if r["ok"]),
                         list=[dict(run=r["run"]["id"], passed=r["ok"], cycles=r["cnt"].get("cycles"), tiles=r["cnt"].get("tiles")) for r in res]))
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"engine {len(res)} runs {bad} failing, model differs on {mm} of {cmp_n}; {time.time() - t0:.0f} s")
    return 1 if (bad or mm) else 0


def _record(**kw):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "rtl_tests.json")
    cur = json.load(open(path)) if os.path.exists(path) else {}
    cur.update(kw, tools=p51.tool_versions())
    json.dump(cur, open(path, "w"), indent=1)


MUTANTS = [  # (the fault of the brief, file, old, new, how it must show: function | timing | formal, bench option)
    ("criticality ignored by arbitration", "rtl/l0/l0_warb.v", "      end else if (!bp && {1'b0, pri[c*PW +: PW]} < bl) begin bx = c; bl = {1'b0, pri[c*PW +: PW]}; ba = age[c]; end", "      end", "timing", {}),
    ("criticality not signalled by the client", "rtl/l0/l0_vsyn.v", "  assign crit = act && crit_r;", "  assign crit = 1'b0;", "function", {}),
    ("criticality retained after the operation's completion", "rtl/l0/l0_vsyn.v", "  assign crit = act && crit_r;", "  assign crit = crit_r;", "function", {}),
    ("age counter never reset", "rtl/l0/l0_warb.v", "      if (!req[i] || (fire && sel[i])) age[i] <= {AGW{1'b0}};", "      if (!req[i]) age[i] <= {AGW{1'b0}};", "function", {}),
    ("age counter overflow (wraps)", "rtl/l0/l0_warb.v", "      else if (age[i] != {AGW{1'b1}}) age[i] <= age[i] + 1'b1;", "      else age[i] <= age[i] + 1'b1;", "formal", {}),
    ("DMA starvation under continuous critical traffic: a client that has waited the bound is not promoted", "rtl/l0/l0_warb.v", "      else if ((WBND != 0) && (age[c] >= WBND)) begin", "      else if (1'b0) begin", "timing", {}),
    ("independent vector-unit starvation: the lowest level is never promoted", "rtl/l0/l0_warb.v", "      else if ((WBND != 0) && (age[c] >= WBND)) begin", "      else if ((WBND != 0) && (age[c] >= WBND) && (pri[c*PW +: PW] != 2'd3)) begin", "timing", {}),
    ("acceptance exceeding the physical interface width", "rtl/l0/l0_ingress.v", "  wire [IW-1:0] lim = (i_count < cfg_pw) ? i_count : cfg_pw;", "  wire [IW-1:0] lim = i_count;", "function", dict(lkover=1)),
    ("data loss during ingress-buffer backpressure: a full buffer accepts", "rtl/l0/l0_ingress.v", "  assign i_take = ({{(CW){1'b0}}, lim} < {{(IW){1'b0}}, free}) ? lim : free[IW-1:0];", "  assign i_take = lim;", "function", {}),
]


def mutants():
    t0 = time.time()
    for what, fn, old, new, exp, opt in MUTANTS:
        assert open(os.path.join(ROOT, fn)).read().count(old) == 1, (fn, old[:60])
    tmp = tempfile.mkdtemp(prefix="p524e1m_")
    En, Wr = reg_entries()
    want = ("reg1_fresh__w3b4_post", "reg1_split__w2_post2", "reg1_weight__w3b2_fill", "reg1_fresh__w1_post", "reg1_fresh__l2_w3_red", "reg1_split__l3_w2_post2", "reg1_weight__l3_w0_fill", "reg1_fresh__w2_none_post")
    runs = [E.prepare(a, s_, Wr, files=True, work=tmp, rid=rid) for a, s_, rid in En if rid in want]
    assert len(runs) == len(want)
    formal = {r["tag"]: r for r in json.load(open(os.path.join(OUT, "forward_progress_formal.json")))["results"]}

    for i in range(len(MUTANTS)):         # a directory of its own per seeded bug: the runs of different bugs have the same ids, and their output files must not be shared between threads
        os.makedirs(os.path.join(tmp, f"w{i}"))
        for f in os.listdir(tmp):
            if os.path.isfile(os.path.join(tmp, f)):
                shutil.copy(os.path.join(tmp, f), os.path.join(tmp, f"w{i}", f))

    def one(i):
        wd = os.path.join(tmp, f"w{i}")
        what, fn, old, new, exp, opt = MUTANTS[i]
        if exp == "formal":
            hit = next((r for t, r in formal.items() if "wraps" in t), None)
            return i, [("formal", f"formal/warb.py: {hit['detail'][:110] if hit and hit['bmc'] == 'FAIL' else 'NOT FOUND'}")] if hit and hit["bmc"] == "FAIL" else []
        src = os.path.join(tmp, f"m{i}_" + os.path.basename(fn))
        open(src, "w").write(open(os.path.join(ROOT, fn)).read().replace(old, new))
        for run in runs:
            if opt and not run["arch"].get("link"):
                continue
            feed = run["feed"]
            mdir = os.path.join(tmp, f"me{i}_{run['id']}")
            F = run["F"]
            par = dict(R=8, C=8, KMAX=16, RW=4, CW=4, KW=5, OVL=2, F=F, FW=p51._log2(F + 1))
            par.update({k: feed[k] for k in p51.FEED_KEYS if k in feed and (feed[k] or k in ("L0TP", "L0MAP"))})
            srcs = ["tb/mx/tb_mxs.sv"] + [src if s_ == fn else s_ for s_ in p51.SRC[2] + p51.COMMON]
            rb = subprocess.run(["verilator"] + p51.VFLAGS + ["-DMXS"] + [f"-G{k}={v}" for k, v in par.items()] + ["--Mdir", mdir, "--top-module", "tb_mxs"] + srcs + ["-o", "sim"], cwd=ROOT, capture_output=True, text=True)
            if rb.returncode:
                return i, ["BUILD ERROR " + (rb.stdout + rb.stderr)[-300:]]
            r = p51.run_one(dict(run, opts=dict(run["opts"], maxcyc=60000, **opt)), M2, wd, exe=os.path.join(mdir, "sim"))
            if not r["ok"]:
                return i, [("function", f"engine {run['id']}: {r['errors'][0][:120] if r['errors'] else 'FAIL (no completion)'}")]
            if not opt:
                d = _cmp_all(r, wd)
                if d:
                    return i, [("timing", f"engine {run['id']} passes; against the cycle model: {str(d[0])[:90]}")]
        return i, []

    with ThreadPoolExecutor(5) as ex:
        R_ = sorted(ex.map(one, range(len(MUTANTS))))
    out, ok_all = [], True
    for i, hits in R_:
        what, fn, old, new, exp, opt = MUTANTS[i]
        got = hits[0][0] if hits and isinstance(hits[0], tuple) else ("silent" if not hits else "build")
        good = got == exp
        ok_all &= good
        line = f"{os.path.basename(fn)}: {what}: " + (f"{got}: {hits[0][1]}" if hits and isinstance(hits[0], tuple) else ("not detected" if not hits else hits[0])) + ("" if good else "   <-- UNEXPECTED")
        out.append(line); print(line[:270])
    # premature result-region release: the operation list without its release dependencies, on a run whose vector unit is slower than the tiles
    a, s_, rid = next(x for x in En if x[2] == "reg1_fresh__w2_post2")
    run = E.prepare(a, s_, Wr, files=True, work=tmp, rid="lm_release")
    G = run["gvu"]; G["need"] = {}
    B7.write_gvu(G, run["opts"]["gvufile"])
    r = p51.run_one(dict(run, opts=dict(run["opts"], maxcyc=60000)), M2, tmp)
    rel = (not r["ok"]) and bool(r["errors"])
    ok_all &= rel
    line = "operation list: premature result-region release (the release dependencies are dropped): " + (f"function: {r['errors'][0][:130]}" if rel else "not detected   <-- UNEXPECTED")
    out.append(line); print(line[:270])
    _record(mutants=dict(results=out, all_as_expected=ok_all, seeded=len(MUTANTS) + 1, found_by_a_bench_check=sum(": function:" in l for l in out), found_by_the_cycle_model_comparison=sum(": timing:" in l for l in out),
                         found_by_formal_only=sum(": formal:" in l for l in out), benches="eight 8x8 engine runs with every client; a run that passes is compared with the cycle model; the arbiter's faults are also in formal/warb.py"))
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"{len(MUTANTS) + 1} seeded faults, as expected: {ok_all}; {time.time() - t0:.0f} s")
    return 0 if ok_all else 1


def progress():
    """forward progress: what was proven, what was bounded by measurement, what was only not observed -> forward_progress_results.json"""
    R = load_rows(); V = load_rows("rtl_validation.csv")
    F = json.load(open(os.path.join(OUT, "forward_progress_formal.json")))
    by = {}
    for r in R:
        if r["group"] in ("A", "A_wide", "A_bound", "A_hint", "B", "C") and r["status"] == "ok" and r["scale"] == "16x16":
            k = (r["policy"], r["wait_bound"])
            x = by.setdefault(k, dict(policy=r["policy"], wait_bound=r["wait_bound"], configurations=0, result_writer_max=0, dma_max=0, vector_unit_max=0, result_writer_p99=0, dma_p99=0, vector_unit_p99=0))
            x["configurations"] += 1
            for c in ("result_writer", "dma", "vector_unit"):
                x[c + "_max"] = max(x[c + "_max"], r.get(f"wait_{c}_max") or 0); x[c + "_p99"] = max(x[c + "_p99"], r.get(f"wait_{c}_p99") or 0)
    for x in by.values():
        if x["policy"] == "W3":
            x["bound_wbnd_plus_clients_minus_1"] = x["wait_bound"] + 3
            x["within_the_bound"] = max(x["result_writer_max"], x["dma_max"], x["vector_unit_max"]) <= x["wait_bound"] + 3
    stress = [dict(config_id=r["config_id"], policy=r["policy"], wait_bound=r["wait_bound"], org=r["org"], cycles=r["cycles"], result_writer_max=r.get("wait_result_writer_max"), dma_max=r.get("wait_dma_max"), vector_unit_max=r.get("wait_vector_unit_max"),
                   dma_p99=r.get("wait_dma_p99"), vector_unit_p99=r.get("wait_vector_unit_p99"), wait_gvu=r.get("wait_gvu"), wait_dma=r.get("wait_dma")) for r in R if r["group"] == "C"]
    rtl = [dict(config_id=r["config_id"], categories=r["categories"], policy=r["policy"], wait_bound=r["wait_bound"], result_writer_max=r["wait_max_result_writer"], dma_max=r["wait_max_dma"], vector_unit_max=r["wait_max_vector_unit"],
                bound=r["wait_bound_plus_clients"], within=r["waits_within_the_bound"]) for r in V]
    w3 = [r for r in V if r["wait_bound"]]
    json.dump(dict(what="forward progress of the write clients of an L0 bank (result writer, DMA, vector unit) under the write policies of phase 5.2.4e.1",
                   formally_proven=dict(scope="rtl/l0/l0_warb.v, one bank's arbiter, for the parameter sets of forward_progress_formal.json (k-induction passes)", statement="with a wait bound WBND and a bank that writes in every cycle in which a client "
                                        "asks, no client's request waits longer than WBND + NWC - 1 cycles, whatever the priority levels are in any cycle", assumptions=F["assumptions"], all_as_expected=F["all_as_expected"],
                                        not_covered=["the memory system as a whole", "banks that do not write every cycle (single-port, ACC > 1)", "waiting for a region, a dependency or link data, which is not arbitration"]),
                   bounded_by_measurement=dict(scope="every cycle-model configuration of groups A, B and C at 16x16 and every RTL validation run: the longest wait of a write client at a bank, in cycles", by_policy=sorted(by.values(), key=lambda x: (x["policy"], x["wait_bound"])),
                                               w3_within_bound_in_all_model_configurations=all(x.get("within_the_bound", True) for x in by.values()), rtl_runs_with_a_bound=len(w3), rtl_runs_within_the_bound=sum(1 for r in w3 if r["waits_within_the_bound"] == 1)),
                   not_observed=dict(starvation="no client failed to finish in any run", deadlock="every run finished", runs=dict(cycle_model=len(R), rtl=len(V)),
                                     statement="for the policies without a bound (W0, W1, W2, round robin, FIFO-aware) no starvation was observed; that is not a bound: a higher level that asks a bank in every cycle would hold a lower one off for as long as it does. "
                                               "In these workloads no client asks for a bank without pause: result rows come in bursts of a tile's rows, refill and vector operations end."),
                   distinctions=["arbitration wait: a request for a bank that another client's request wins (counted here)", "waiting for an unavailable region: the DMA has no free slot (wait_dma, dma_no_region)", "waiting for an unresolved dependency: a tile waits "
                                 "for a commit or for a vector operation (wait_dependency, wait_gvu)", "waiting for link data: the ingress buffer is empty"],
                   stress=stress, rtl=rtl), open(os.path.join(OUT, "forward_progress_results.json"), "w"), indent=1)
    for x in sorted(by.values(), key=lambda x: (x["policy"], x["wait_bound"])):
        print(f"{x['policy']:3s} bound {x['wait_bound']:2d}: {x['configurations']:4d} configurations, longest wait result writer {x['result_writer_max']:3d} DMA {x['dma_max']:3d} vector unit {x['vector_unit_max']:3d}" + (f"  (bound {x['bound_wbnd_plus_clients_minus_1']}: {'within' if x['within_the_bound'] else 'EXCEEDED'})" if x["policy"] == "W3" else ""))
    return 0


def earlier():
    """phases 5.1 to 5.2.4e on the current bench, RTL and model; nothing of their results is rewritten"""
    Ed = ["results/phase5_1", "results/phase5_2_1", "results/phase5_2_2", "results/phase5_2_3", "results/phase5_2_4a", "results/phase5_2_4b", "results/phase5_2_4c", "results/phase5_2_4d", "results/phase5_2_4e", "results/p4_formal.json"]
    dirty = subprocess.run(["git", "status", "--porcelain"] + Ed, cwd=ROOT, capture_output=True, text=True).stdout.strip()
    cmds = [("phase 5.1: engine regression", ["tb/p51.py", "regress"]), ("phase 5.2.2: feeder regression", ["tb/p522.py", "regress"]), ("phase 5.2.3: L0 unit bench and the engine on every kind of L0", ["tb/p523.py", "regress"]),
            ("phase 5.2.3: seeded bugs in the banked L0", ["tb/p523.py", "mutants"]), ("phase 5.2.4a: unit benches and the engine with result writeback", ["tb/p524a.py", "regress"]),
            ("phase 5.2.4a: seeded bugs in the write path", ["tb/p524a.py", "mutants"]), ("phase 5.2.4b: DMA unit bench and the engine with DMA refill", ["tb/p524b.py", "regress"]),
            ("phase 5.2.4c: the engine with converter candidates and FIFO depths", ["tb/p524c.py", "regress"]), ("phase 5.2.4d: the vector-unit client, unit bench and engine", ["tb/p524d.py", "regress"]),
            ("phase 5.2.4d: seeded bugs in the client and the read arbitration", ["tb/p524d.py", "mutants"]), ("phase 5.2.4e: every client with the phase's arbitrations", ["tb/p524e.py", "regress"]),
            ("phase 5.2.4e: seeded bugs in the arbitrations", ["tb/p524e.py", "mutants"])]
    out = []
    for what, c in cmds:
        r = subprocess.run([sys.executable] + c, cwd=ROOT, capture_output=True, text=True)
        lines = [l for l in r.stdout.splitlines() if l.strip()]
        out.append(dict(what=what, command="python3 " + " ".join(c), exit_code=r.returncode, last_line=lines[-1] if lines else ""))
        print(f"{what}: rc {r.returncode}: {out[-1]['last_line'][:160]}", flush=True)
    rerun_e = json.load(open(os.path.join(E.OUT, "rtl_tests.json"))).get("mutants", {})      # as just rewritten by the command above; the committed record is restored below
    committed_e = json.loads(subprocess.run(["git", "show", "HEAD:results/phase5_2_4e/rtl_tests.json"], cwd=ROOT, capture_output=True, text=True).stdout).get("mutants", {})
    changed = [l[3:] for l in subprocess.run(["git", "status", "--porcelain"] + Ed, cwd=ROOT, capture_output=True, text=True).stdout.splitlines() if l.startswith(" M")]
    if not dirty and changed:
        subprocess.run(["git", "checkout", "--"] + changed, cwd=ROOT)
    tmp = tempfile.mkdtemp(prefix="p524e1e_")
    rep = []
    for ph, Bx, ids in (("5.2.4a", B4, ("resident_k32__b4x64__padded__wb",)), ("5.2.4b", B5, ("resident__b4x64__compiler__d64", "t64_fresh__b4x64__compiler__d172")), ("5.2.4c", B6, ("split_static_o1__b8x64__wb__f4__sticky",)),
                        ("5.2.4d", B7, ("fresh_k32__b4x64__wb__red_v4_ra2", "resident_k32__b4x64__wb__post_v2", "chain_full__b4x64_sp_wf__wbbf__chain_v2"))):
        P_ = [e for e in Bx.plan() if Bx.run_id(e) in ids]
        for r in Bx.execute([dict(e, _run=Bx.prepare(e, Bx.workloads(), work=tmp)) for e in P_], quiet=True, work=tmp):
            ref = json.load(open(os.path.join(Bx.run_dir(r["run"], M2), "summary.json")))["elapsed_cycles"]
            rep.append(dict(phase=ph, run=r["run"]["id"], cycles=r["summary"].get("elapsed_cycles"), committed_cycles=ref, equal=r["ok"] and r["summary"].get("elapsed_cycles") == ref))
    X = json.load(open(os.path.join(E.OUT, "rtl_selection.json")))["entries"]
    pick = [e for e in X if e["id"] in ("fresh_post2__b4x64_d128_q1024_v2_f4_ra0_wa0_i_sh_do", "mixed_bursty__b8x64_d256_q16384_v4_f6_ra1_wa1_i_sh_do", "t_split_post__b4x64_d256_q1024_v2_f4_ra0_wa0_i_sh_do",
                                        "split_post__b8x64_d256_q8192_v4_f2_ra0_wa0_i_sh_do", "resident_stores__b4x64_d128_q1024_v2_f4_ra0_wa0_i_sh_do")]
    res = rtl_runs([(e["id"], e["arch"], e["scen"], ["earlier"], False) for e in pick], "earlier", write=False, work=tmp)
    for r, e in zip(res, pick):
        rep.append(dict(phase="5.2.4e", run=e["id"], cycles=r["cnt"].get("cycles"), committed_cycles=e["prediction"]["cycles"], equal=bool(r["ok"] and r["cnt"].get("cycles") == e["prediction"]["cycles"] and not E.cmp_model(r, tmp))))
    shutil.rmtree(tmp, ignore_errors=True)
    okall = all(o_["exit_code"] == 0 for o_ in out) and all(x["equal"] for x in rep) and len(rep) == 12
    json.dump(dict(what="the regressions and seeded bugs of phases 5.1 to 5.2.4e re-run on the bench, RTL and model as changed by phase 5.2.4e.1 (a write arbiter per bank for the new policy, criticality in the vector-unit client, the ingress "
                        "buffer and the physical links, wait statistics), and samples of the phase-5.2.4a to 5.2.4e runs re-simulated. The earlier phases' result directories are not rewritten.", all_pass=okall, checks=out, resimulated=rep,
                   erratum_phase_5_2_4e_seeded_bugs=dict(
                       what="The seeded bugs of phases 5.2.4e and 5.2.4e.1 ran in threads that wrote their runs' output files to one directory under the same run ids, so the comparison of one bug's run with the cycle model could read the "
                            "files of another bug's run. Bench checks and total cycles come from the simulator's output and were not affected; comparisons of per-tile and per-operation cycles were. Each bug now has its own directory.",
                       consequence="Of the five phase-5.2.4e bugs, the third is found as before but in another run, and the fifth (the read wait counter also counts the feeder's own waits) is not found by any regression run without "
                                   "injected stalls: with aligned operands a feeder lane loses a bank only to a promoted vector unit, which clears the counter, so the bug is not observable there. Its expectation is now 'silent'. "
                                   "results/phase5_2_4e/rtl_tests.json and the phase-5.2.4e report are left as they were pushed and say five of five found; four of five is correct. The ten faults of phase 5.2.4e.1 were re-run and are unchanged.",
                       committed_record=committed_e.get("results"), rerun=rerun_e.get("results"), rerun_all_as_expected=rerun_e.get("all_as_expected")),
                   records_rewritten_by_the_commands_and_restored=changed if not dirty else [], command="python3 tb/p524e1.py earlier", tools=p51.tool_versions()), open(os.path.join(OUT, "earlier_phases.json"), "w"), indent=1)
    print(f"re-simulated samples: {sum(x['equal'] for x in rep)} of {len(rep)} equal")
    return 0 if okall else 1


def smoke():
    tmp = tempfile.mkdtemp(prefix="p524e1s_")
    En, Wr = reg_entries()
    pick = [x for x in En if x[2] in ("reg1_fresh__w3b4_post", "reg1_split__w2_post2", "reg1_weight__l3_w0_fill", "reg1_fresh__l2_w3_red", "reg1_chain__w3_chain")]
    runs = [E.prepare(a, s_, Wr, files=True, work=tmp, rid=rid) for a, s_, rid in pick]
    res, _ = p51.execute(runs, cfgs=[M2], workdir=tmp, quiet=True)
    bad = [r["run"]["id"] for r in res if not r["ok"] or _cmp_all(r, tmp)]
    print(f"write policies and physical links with every client: {len(res)} runs, {len(bad)} failing or different from the cycle model {bad}")
    shutil.rmtree(tmp, ignore_errors=True)
    return 1 if bad else 0


PLAN = """# Phase 5.2.4e.1: experiment plan (docs/59; the brief is docs/00k). Written by `python3 tb/p524e1.py plan` before any new mechanism was implemented.
# Budgets are engineering targets of the brief, not quotas: about 300 to 1,000 cycle-model configurations, 40 to 80 RTL runs, at least 12 at the 64x64 target, at least 10 held out.
baseline:
  reproduce: results/phase5_2_4e_1/baseline_reproduction.csv   # six phase-5.2.4e observations, exact configurations, cycle model and RTL
  architecture: {org: b4x64, rate: [128, 192, 256], buf: 1024, vl: 2, F: 4, rarb: alternating, warb: result first, place: inter, cv: shared, sched: double}
write_arbitration_candidates:
  W0: result writer > DMA > vector unit                     # the phase-5.2.4e baseline
  W1: result writer > vector unit > DMA                     # diagnostic
  W2: result writer > critical vector unit > DMA > independent vector unit
  W3: W2 with a bounded wait (a saturating age counter per bank and client; a client that has waited the bound goes first)
  W4: [round robin, FIFO-aware]                             # the existing policies, unchanged
criticality: a bit of the vector-unit operation descriptor, set by the operation list (the compiler); valid while the operation is in progress
link_models:
  L0: the abstract burst-credit model of phase 5.2.4e (credit accrues at the rate, four times the rate in a burst, up to the buffer; surplus is lost transmission opportunity, not data)
  L1: a ready / valid interface of a physical width, steady
  L2: the same, available only part of the time
  L3: bursty upstream production into a finite upstream queue, a physical width, credits for the ingress buffer with a return latency
  physical_width_bytes_per_cycle: [64, 128, 256]            # 512 and 1,024 as diagnostics only
  ingress_buffer_bytes: [256, 1024, 4096, 8192, 12288, 16384]   # 32,768 only if the smaller ones do not suffice
groups:
  A_arbitration_isolation: {link: fixed, buffer: fixed, org: [b4x64, b8x64], write: [W0, W1, W2, W3, round robin, FIFO-aware], traffic: [dependency-critical, independent, both]}
  B_bandwidth_sensitivity: {write: [W0, selected], org: [b4x64, b8x64], rate: [64, 128, 192, 256]}
  C_forward_progress_stress: {traffic: [sustained DMA, continuous independent stores, critical operations, mixed, asymmetric SPLIT, irregular arrivals, injected stalls]}
  D_link_and_buffer: {link: [L0, L1, L2, L3], width: [64, 128, 256], buffer: the list above, credit_return_latency: [0, 2, 8]}
  E_final_comparison: {candidates: a few, scenarios: the twelve of phase 5.2.4e and selected robustness variants}
order: [baseline reproduction, criticality and cycle-model candidates, RTL arbitration and verification, physical link and flow control, targeted DSE and buffer sizing, RTL validation and synthesis, compiler cost model, report]
not_repeated: the phase-5.2.4e design space exploration (results/phase5_2_4e is not rewritten)
"""


def plan():
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "dse_config.yaml"), "w").write(PLAN)
    print("wrote dse_config.yaml")
    return 0


def main():
    a = sys.argv[1:]
    r = globals()[a[0] if a else "baseline"](*a[1:])
    return r if isinstance(r, int) else 0


if __name__ == "__main__":
    sys.exit(main())
