#!/usr/bin/env python3
"""PE-1.4 closure, package E3: the cycle model of the L1 (model/cycle/l1cyc.py) against the RTL (sections 8 and 15 of the plan).

    python3 tools/pe1_4c_model.py s1 [--refit]                 -> results/pe1_4_closure/model_s1.json, model_s1.csv
    python3 tools/pe1_4c_model.py wl [STAGE ...] [--refit]     -> results/pe1_4_closure/model_workloads.json, model_workloads.csv
    python3 tools/pe1_4c_model.py analytic [STAGE ...]          -> results/pe1_4_closure/model_analytic.json, model_analytic.csv, model_analytic_capacity.csv

s1   The 910 runs of the screening stage of PE-1.4 (results/pe1_4/screening.csv: the L1 as RTL in the unit bench, 65 points of the L1 design space,
     14 traffic families). The model is given the SAME requests, limits and link behaviour (tools/pe1_4_dse.py) and predicts the cycles port 0
     needs, its words per cycle and its latencies. The pipeline constants of the model are fitted on the CALIBRATION part only; the HELD-OUT part
     (four traffic families and two factor groups, named in this file before the model was first compared) is predicted once with the fitted
     constants and reported apart. Nothing of the held-out part is used to fit.
wl   The closed path (model/cycle/trace.py): for every run of the Group E stages (tools/pe1_4c_dse.py) the total cycles are predicted from the
     timeline of the REFERENCE run of the same workload (reference L1, 256 / 256) and the configuration of the run; the RTL result of the run is
     not an input. Constants fitted on half of stage e1r; e1t, e4c and e4h (the held-out workloads) are predicted and reported apart.
Evidence: MODEL against RTL-SIMULATED records. The model is a screening tool: an error reported here is the error of the model, not of the RTL.
"""
import csv, json, math, os, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import pe1_4_dse as S, l1_unit as U  # noqa: E402
from model.cycle import l1cyc as M  # noqa: E402

RES = os.path.join(ROOT, "results", "pe1_4_closure")
HELD_FAMILIES = ["small_m16_resident", "proxy_grouped_expert", "short_descriptors", "small_m4_resident@140"]      # traffic the constants never see
HELD_FACTORS = ["lanes x banks", "port organisation x system traffic", "receive FIFO x link behaviour"]             # points of the design space the constants never see
RANGES = dict(rd_load=(1, 2, 3), rd_store=(0, 1, 2), wr_first=(0, 1, 2), wr_lane=(0, 1), wr_ack=(1, 2, 3), phase=(0, 1, 2, 3, 4, 5, 6))


def cases():
    R = list(csv.DictReader(open(os.path.join(ROOT, "results", "pe1_4", "screening.csv"))))
    L = S.screen_list()
    assert len(R) == len(L) and all((r["factor"], r["point"], r["traffic"]) == (a[0], a[1], a[6]) for r, a in zip(R, L)), "the record is not the list of tools/pe1_4_dse.py"
    out = []
    for r, a in zip(R, L):
        factor, label, hwx, cfgx, lk, sy, fam = a
        hw = dict(S.S1_HW, **hwx)
        ops, _ = S.family(fam)
        ops = [dict(o) for o in ops]
        if sy and hw["NP"] > 1:
            ops += S.system_ops(len(ops), one_bank=(sy == "one_bank")); U.order(ops)
        ports = {0: dict(cfgx)}
        if hw["NP"] > 1:
            ports[1] = dict(pr=2, pw=2)
        held = fam in HELD_FAMILIES or factor in HELD_FACTORS
        out.append(dict(factor=factor, point=label, traffic=fam, link=lk, system=sy or "none", hw=hw, ops=ops, ports=ports, links={0: dict(S.CONSUMER[lk])}, rtl=r, held_out=held, random_link="random" in lk))
    return out


def predict(c, k):
    m = M.L1(c["hw"], c["ports"], {p: dict(v) for p, v in c["links"].items()}, k=k, cv=1)
    r = m.run([dict(o) for o in c["ops"]])
    O = [o for o in r["ops"].values() if o["port"] == 0]
    rd, wr = [o for o in O if o["kind"] == "R"], [o for o in O if o["kind"] == "W"]
    n = r["stats"]["last_done"][0] + 1
    mean = lambda v: round(sum(v) / len(v), 2) if v else None
    return dict(finished=r["finished"], cycles=n, words_per_cycle=round((r["stats"]["read_words"][0] + r["stats"]["write_words"][0]) / n, 4) if n else None, read_complete_latency_mean=mean([o["done"] - o["acc"] for o in rd]),
                write_ack_latency_mean=mean([o["done"] - o["acc"] for o in wr]), read_outstanding_max=r["stats"]["rout_max"][0], write_outstanding_max=r["stats"]["wout_max"][0])


def err(C, k):
    e = []
    for c in C:
        p = predict(c, k)
        e.append(abs(p["cycles"] / int(c["rtl"]["cycles"]) - 1) if p["finished"] else 1.0)
    return sum(e) / len(e)


def fit(C):
    """coordinate search over the small integer ranges, from the defaults, on every third calibration run; -> constants, the trace of the search"""
    sub = [c for i, c in enumerate(C) if i % 3 == 0]
    k = dict(M.K); best = err(sub, k); trace = [dict(constants=dict(k), mean_abs_error=round(best, 5))]
    improved = True
    while improved:
        improved = False
        for name, vals in RANGES.items():
            for v in vals:
                if v == k[name]:
                    continue
                e = err(sub, dict(k, **{name: v}))
                if e < best - 1e-9:
                    best, k, improved = e, dict(k, **{name: v}), True
                    trace.append(dict(constants=dict(k), mean_abs_error=round(best, 5)))
    return k, trace


def stats(rows):
    e = [r["error"] for r in rows]
    a = [abs(x) for x in e]
    return dict(runs=len(rows), exact=sum(1 for x in e if x == 0), within_1_percent=sum(1 for x in a if x <= 0.01), within_5_percent=sum(1 for x in a if x <= 0.05), mean_abs_percentage_error=round(100 * sum(a) / len(a), 3),
                max_abs_percentage_error=round(100 * max(a), 2), mean_signed_percentage_error=round(100 * sum(e) / len(e), 3), max_abs_cycles=max(abs(r["model_cycles"] - r["rtl_cycles"]) for r in rows)) if rows else dict(runs=0)


def s1(refit):
    C = cases()
    cal, held = [c for c in C if not c["held_out"]], [c for c in C if c["held_out"]]
    p = os.path.join(RES, "model_s1.json")
    old = json.load(open(p)) if os.path.exists(p) else None
    t0 = time.time()
    if old and not refit:
        k, trace = old["constants"], old["fit_trace"]
    else:
        k, trace = fit(cal)
    rows = []
    for c in C:
        pr = predict(c, k); rt = c["rtl"]
        f = lambda x: float(x) if x not in ("", None) else None
        rows.append(dict(factor=c["factor"], point=c["point"], traffic=c["traffic"], link_behaviour=c["link"], system_traffic=c["system"], part="held out" if c["held_out"] else "calibration", rtl_cycles=int(rt["cycles"]), model_cycles=pr["cycles"],
                         error=round(pr["cycles"] / int(rt["cycles"]) - 1, 5), rtl_words_per_cycle=f(rt["words_per_cycle"]), model_words_per_cycle=pr["words_per_cycle"], rtl_read_complete_latency_mean=f(rt["read_complete_latency_mean"]),
                         model_read_complete_latency_mean=pr["read_complete_latency_mean"], rtl_write_ack_latency_mean=f(rt["write_ack_latency_mean"]), model_write_ack_latency_mean=pr["write_ack_latency_mean"], model_finished=pr["finished"]))
    with open(os.path.join(RES, "model_s1.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows(rows)
    by = lambda key, part: {v: stats([r for r in rows if r["part"] == part and r[key] == v]) for v in sorted({r[key] for r in rows if r["part"] == part})}
    worst = sorted(rows, key=lambda r: -abs(r["error"]))[:12]
    lat = lambda a, b, part: [abs(r[b] / r[a] - 1) for r in rows if r["part"] == part and r[a] and r[b]]
    doc = dict(evidence="MODEL (model/cycle/l1cyc.py) against RTL-SIMULATED records (results/pe1_4/screening.csv: 910 runs of the unit bench)", constants=k, constant_ranges=RANGES, fit_trace=trace,
               fitted_on="every third run of the calibration part; objective: mean absolute relative error of the cycles of port 0", held_out_families=HELD_FAMILIES, held_out_factors=HELD_FACTORS,
               calibration=stats([r for r in rows if r["part"] == "calibration"]), held_out=stats([r for r in rows if r["part"] == "held out"]),
               calibration_by_link_behaviour=by("link_behaviour", "calibration"), held_out_by_link_behaviour=by("link_behaviour", "held out"), held_out_by_traffic=by("traffic", "held out"), held_out_by_factor=by("factor", "held out"),
               calibration_by_factor=by("factor", "calibration"),
               latency_errors=dict(read_complete_mean=dict(calibration=round(100 * sum(lat("rtl_read_complete_latency_mean", "model_read_complete_latency_mean", "calibration")) / max(1, len(lat("rtl_read_complete_latency_mean", "model_read_complete_latency_mean", "calibration"))), 3),
                                                           held_out=round(100 * sum(lat("rtl_read_complete_latency_mean", "model_read_complete_latency_mean", "held out")) / max(1, len(lat("rtl_read_complete_latency_mean", "model_read_complete_latency_mean", "held out"))), 3)),
                                   write_ack_mean=dict(calibration=round(100 * sum(lat("rtl_write_ack_latency_mean", "model_write_ack_latency_mean", "calibration")) / max(1, len(lat("rtl_write_ack_latency_mean", "model_write_ack_latency_mean", "calibration"))), 3),
                                                       held_out=round(100 * sum(lat("rtl_write_ack_latency_mean", "model_write_ack_latency_mean", "held out")) / max(1, len(lat("rtl_write_ack_latency_mean", "model_write_ack_latency_mean", "held out"))), 3)),
                                   unit="mean absolute percentage error of the per-run mean latency"),
               largest_errors=[{a: r[a] for a in ("part", "factor", "point", "traffic", "link_behaviour", "system_traffic", "rtl_cycles", "model_cycles", "error")} for r in worst], seconds=round(time.time() - t0, 1))
    json.dump(doc, open(p, "w"), indent=1)
    print("constants", k)
    print("calibration", doc["calibration"]); print("held out   ", doc["held_out"])
    print("held out by link behaviour", {a: (b["mean_abs_percentage_error"], b["max_abs_percentage_error"]) for a, b in doc["held_out_by_link_behaviour"].items()})
    return 0


# ---------------------------------------------------------------- the closed path: workloads (model/cycle/trace.py)
WK = dict(in_gap=(0, 1, 2), in_issue=(1, 2, 3, 4), in_done=(0, 1, 2, 3), out_req=(0, 1, 2), out_first=(3, 4, 5, 6, 7), out_done=(0, 1, 2))
REFHW = "reference: 8 banks 1R1W"


def _trace(wid):
    """the reference run's timeline (pe_sim --profile), cached under build/"""
    import pe_run as P, workload as WL
    from model.cycle import trace as TR
    wp = os.path.join(P.BUILD, "pe1_4c", "workloads", wid + ".json")
    d = os.path.join(P.BUILD, "pe1_4c", "traces", wid)
    if not os.path.exists(os.path.join(d, "total")):
        r = P.run_cpp(wp, d, profile=6)
        tot = [int(l.split()[2]) for l in r["stdout"].splitlines() if l.startswith("BD total_cycles ")]
        assert r["ok"] and tot, f"the reference run of {wid} did not pass"
        open(os.path.join(d, "total"), "w").write(str(tot[0]))
        for ext in (".cx", ".cyc", ".bcy", ".l0final", ".l1final", ".gtx"):      # only the transaction and event timelines are kept
            if os.path.exists(os.path.join(d, "cpp" + ext)):
                os.remove(os.path.join(d, "cpp" + ext))
    tr = TR.read_trace(os.path.join(d, "cpp")); tr["total"] = int(open(os.path.join(d, "total")).read())
    return WL.load(wp), tr


def wl_cases(stage):
    """[(run row of the RTL, its experiment, the id of its reference run)]: the reference of a run is the run of the same workload and second-port traffic on the reference hardware at 256 / 256"""
    import pe1_4c_dse as E
    rows = {r["id"]: r for r in csv.DictReader(open(os.path.join(RES, f"e_{stage}.csv")))}
    L = E.experiments(stage)
    key = lambda x: (x["base"], json.dumps({a: b for a, b in x["kw"].get("opts", {}).items() if a.startswith("l1s")}, sort_keys=True), x["kw"].get("export", "tiles"), x["kw"].get("partial", 0))
    ref = {}
    for x in L:
        hwx, ox = x["kw"].get("hw", {}), {a: b for a, b in x["kw"].get("opts", {}).items() if not a.startswith("l1s")}
        if x["hardware"] == REFHW and not hwx and not ox and rows[x["id"]]["passed"] == "True":
            ref.setdefault(key(x), x["id"])
    return [(rows[x["id"]], x, ref.get(key(x))) for x in L if rows[x["id"]]["passed"] == "True"]


def wl_predict(C, k):
    import pe_run as P, workload as WL
    from model.cycle import trace as TR
    s1k = json.load(open(os.path.join(RES, "model_s1.json")))["constants"]
    out = []
    for r, x, rid in C:
        if rid is None:
            continue
        w_ref, tr = _trace(rid)
        w_new = WL.load(os.path.join(P.BUILD, "pe1_4c", "workloads", x["id"] + ".json"))
        p = TR.predict(w_ref, tr, w_new, k=k, kl=s1k)
        rc = int(r["total_cycles"])
        out.append(dict(id=x["id"], stage=x["stage"], experiment=x["experiment"], base=x["base"], hardware=x["hardware"], width=x.get("width", ""), kind=x.get("kind", ""), is_reference=(x["id"] == rid), reference_run=rid,
                        rtl_cycles=rc, reference_cycles=tr["total"], model_cycles=p["total_cycles"], model_finished=p["finished"], error=round(p["total_cycles"] / rc - 1, 5),
                        rtl_over_reference=round(rc / tr["total"], 4), model_over_reference=round(p["total_cycles"] / tr["total"], 4)))
    return out


def boundary(refs, k):
    """the reference runs predicting themselves: the error of the completion cycle of every descriptor, in cycles"""
    from model.cycle import trace as TR
    s1k = json.load(open(os.path.join(RES, "model_s1.json")))["constants"]
    d, e, n = [], [], 0
    for rid in refs:
        w, tr = _trace(rid)
        p = TR.predict(w, tr, w, k=k, kl=s1k)
        for name, t in p["reference_times"].items():
            if name.endswith(".done") and name in p["times"]:
                (d if name[0] == "D" else e).append(abs(p["times"][name] - t))
        n += 1
    a = d + e
    return dict(reference_runs=n, descriptors=len(a), mean_abs_cycles=round(sum(a) / max(1, len(a)), 3), max_abs_cycles=max(a) if a else None, dma_in_mean_abs_cycles=round(sum(d) / max(1, len(d)), 3), dma_in_max_abs_cycles=max(d) if d else None,
                read_out_mean_abs_cycles=round(sum(e) / max(1, len(e)), 3), read_out_max_abs_cycles=max(e) if e else None, exact=sum(1 for v in a if v == 0))


def wl(stages, refit):
    p = os.path.join(RES, "model_workloads.json")
    old = json.load(open(p)) if os.path.exists(p) else None
    from model.cycle import trace as TR
    C = {st: wl_cases(st) for st in stages if os.path.exists(os.path.join(RES, f"e_{st}.csv"))}
    t0 = time.time()
    if old and not refit:
        k, trace = old["constants"], old["fit_trace"]
    else:      # fitted at the descriptor boundary: the reference runs of stage e1r predicting THEMSELVES (completion cycle of every DMA-IN and read-out descriptor)
        sub = sorted({c[2] for c in C.get("e1r", []) if c[2]})
        obj = lambda kk: boundary(sub, kk)["mean_abs_cycles"]
        k = dict(TR.K); best = obj(k); trace = [dict(constants=dict(k), mean_abs_error=round(best, 5))]
        improved = True
        while improved:
            improved = False
            for name, vals in WK.items():
                for v in vals:
                    if v != k[name]:
                        e = obj(dict(k, **{name: v}))
                        if e < best - 1e-9:
                            best, k, improved = e, dict(k, **{name: v}), True; trace.append(dict(constants=dict(k), mean_abs_error=round(best, 5)))
    rows = []
    for st in C:
        rows += wl_predict(C[st], k)
    with open(os.path.join(RES, "model_workloads.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows(rows)

    def stt(R):
        a = [abs(r["error"]) for r in R]
        d = [abs(r["model_over_reference"] - r["rtl_over_reference"]) for r in R]
        return dict(runs=len(R), within_1_percent=sum(1 for v in a if v <= 0.01), within_5_percent=sum(1 for v in a if v <= 0.05), mean_abs_percentage_error=round(100 * sum(a) / len(a), 3), max_abs_percentage_error=round(100 * max(a), 2),
                    mean_signed_percentage_error=round(100 * sum(r["error"] for r in R) / len(R), 3), not_finished=sum(1 for r in R if not r["model_finished"]),
                    max_error_of_the_ratio_to_the_reference=round(max(d), 4)) if R else dict(runs=0)
    not_ref = [r for r in rows if not r["is_reference"]]
    doc = dict(evidence="MODEL (model/cycle/trace.py with model/cycle/l1cyc.py) against RTL-SIMULATED runs of the closed path (results/pe1_4_closure/e_*.csv)", constants=k, constant_ranges=WK, fit_trace=trace,
               fitted_on="the reference runs of stage e1r (16 x 16) predicting themselves: mean absolute error of the completion cycle of every DMA-IN and read-out descriptor. No run of another configuration and no run of e1t, e4c or e4h is used to fit",
               descriptor_boundary={st: boundary(sorted({c[2] for c in C[st] if c[2]}), k) for st in C},
               l1_constants="those of model_s1.json", self_prediction_of_the_reference_runs=stt([r for r in rows if r["is_reference"]]),
               by_stage={st: stt([r for r in not_ref if r["stage"] == st]) for st in C}, by_stage_and_hardware={st: {hp: stt([r for r in not_ref if r["stage"] == st and r["hardware"] == hp]) for hp in sorted({r["hardware"] for r in not_ref if r["stage"] == st})} for st in C},
               e1_by_width={st: {f"{wd} ({kd})": stt([r for r in not_ref if r["stage"] == st and r["width"] == wd and r["kind"] == kd]) for wd, kd in sorted({(r["width"], r["kind"]) for r in not_ref if r["stage"] == st})} for st in C if st.startswith("e1")},
               largest_errors=[{a: r[a] for a in ("id", "hardware", "width", "kind", "rtl_cycles", "model_cycles", "error", "rtl_over_reference", "model_over_reference")} for r in sorted(not_ref, key=lambda r: -abs(r["error"]))[:15]],
               runs_without_a_reference=sum(1 for st in C for c in C[st] if c[2] is None), seconds=round(time.time() - t0, 1))
    json.dump(doc, open(p, "w"), indent=1)
    print("constants", k)
    print("reference runs predicting themselves", doc["self_prediction_of_the_reference_runs"])
    for st in C:
        print(st, doc["by_stage"][st])
    return 0


# ---------------------------------------------------------------- stage A: analytical bounds (no simulation of the configuration)
def analytic(stages):
    """per run of the bandwidth stages: a lower and an upper bound of its total cycles from the reference run's total and the transfer sizes alone.
    lower: the reference total, and the time the link needs for all words at its width (nothing overlaps less than everything);
    upper: the reference total plus, for every descriptor, the extra cycles its words need on the narrower link (nothing of the extra time is hidden behind computation).
    Capacity stages: the cycles the matrix must wait in every period of a gated external interface, from the ring size and the mean consumption alone."""
    import pe_run as P, workload as WL
    rows = []
    for st in stages:
        f = os.path.join(RES, f"e_{st}.csv")
        if not os.path.exists(f) or not st.startswith("e1"):
            continue
        for r, x, rid in wl_cases(st):
            if rid is None or x["id"] == rid:
                continue
            w = WL.load(os.path.join(P.BUILD, "pe1_4c", "workloads", x["id"] + ".json")); h, o = w["hardware"], w["sim"]["options"]
            ref = int({q["id"]: q for q in csv.DictReader(open(f))}[rid]["total_cycles"])
            wi = min(o.get("l1iw", 4), o.get("lkpw", 4), h["INGNI"]); wo = min(o.get("l1ew", h["DONO"]), h["DONO"])
            din = [d["words"] for d in w["dma"]["transfers"] if not d["initial"]]; dout = [e["words"] for e in w.get("egress", [])]
            extra = sum(-(-n // wi) - -(-n // 4) for n in din) + sum(-(-n // wo) - -(-n // 4) for n in dout)
            lo = max(ref, -(-sum(din) // wi), -(-sum(dout) // wo)); hi = ref + extra
            rc = int(r["total_cycles"])
            rows.append(dict(id=x["id"], stage=st, base=x["base"], hardware=x["hardware"], width=x.get("width", ""), kind=x.get("kind", ""), reference_cycles=ref, lower_bound=lo, upper_bound=hi, rtl_cycles=rc, inside=(lo <= rc <= hi),
                             below_by=max(0, lo - rc), above_by=max(0, rc - hi), position=round((rc - lo) / (hi - lo), 3) if hi > lo else None))
    if rows:
        with open(os.path.join(RES, "model_analytic.csv"), "w", newline="") as fh:
            w_ = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n"); w_.writeheader(); w_.writerows(rows)
    # the capacity stages: stall per period of a gated external interface
    crow = []
    for st in stages:
        f = os.path.join(RES, f"e_{st}.csv")
        if not os.path.exists(f) or not st.startswith("e2"):
            continue
        R = [q for q in csv.DictReader(open(f)) if q["passed"] == "True"]
        import pe1_4c_dse as E
        ext = {e[0]: e for e in E.EXT[st]}
        steady = {(q["base"], q["capacity"], q["hardware"]): int(q["total_cycles"]) for q in R if q["external"] == "256 steady"}
        for q in R:
            e = ext[q["external"]]; s0 = steady.get((q["base"], q["capacity"], q["hardware"]))
            if not s0 or e[3] == 0:
                continue
            words = int(q["operand_words"]); rate = words / s0                       # mean operand words the matrix consumes per cycle when the interface is not the limit
            off = e[3] - e[2]; staged = int(q["operand_ring_words"])
            stall = max(0.0, off - staged / rate) if rate else 0.0                    # cycles of an off period the staged words do not cover
            fill = e[1] * e[2]                                                        # words the interface can deliver in one on period
            per_period = max(stall, e[3] - fill / rate if fill < rate * e[3] else 0.0)
            est = s0 * (1 + per_period / e[3]) if per_period else s0
            rc = int(q["total_cycles"])
            crow.append(dict(id=q["id"], stage=st, base=q["base"], capacity=q["capacity"], hardware=q["hardware"], external=q["external"], steady_cycles=s0, mean_operand_words_per_cycle=round(rate, 3), operand_ring_words=staged,
                             predicted_stall_per_period=round(per_period, 1), predicted_cycles=round(est), rtl_cycles=rc, error=round(est / rc - 1, 4)))
    if crow:
        with open(os.path.join(RES, "model_analytic_capacity.csv"), "w", newline="") as fh:
            w_ = csv.DictWriter(fh, fieldnames=list(crow[0]), lineterminator="\n"); w_.writeheader(); w_.writerows(crow)
    ins = [r for r in rows if r["inside"]]
    ae = [abs(r["error"]) for r in crow]
    doc = dict(evidence="ANALYTICAL bounds against RTL-SIMULATED runs", bandwidth=dict(runs=len(rows), inside_the_bounds=len(ins), below_the_lower_bound=sum(1 for r in rows if r["below_by"]), above_the_upper_bound=sum(1 for r in rows if r["above_by"]),
               largest_excess_cycles=max([r["above_by"] for r in rows] or [0]), mean_position_between_the_bounds=round(sum(r["position"] for r in rows if r["position"] is not None) / max(1, sum(1 for r in rows if r["position"] is not None)), 3),
               note="position 0: the run costs what the reference costs (the extra transfer time is hidden); 1: every extra cycle of every transfer is added"),
               capacity=dict(runs=len(crow), mean_abs_percentage_error=round(100 * sum(ae) / len(ae), 2) if ae else None, max_abs_percentage_error=round(100 * max(ae), 2) if ae else None, within_10_percent=sum(1 for v in ae if v <= 0.10)))
    json.dump(doc, open(os.path.join(RES, "model_analytic.json"), "w"), indent=1)
    print(doc)
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["analytic"]:
        sys.exit(analytic([x for x in a[1:] if not x.startswith("--")] or ["e1r", "e1t", "e2r", "e2t"]))
    if a[:1] == ["s1"]:
        sys.exit(s1("--refit" in a))
    if a[:1] == ["wl"]:
        sys.exit(wl([x for x in a[1:] if not x.startswith("--")] or ["e1r", "e1t", "e4c", "e4h"], "--refit" in a))
    print(__doc__); sys.exit(2)
