#!/usr/bin/env python3
"""PE-1.5 stage f (docs/77): workload runs on the RTL. Results in results/pe1_5f/. At most 60 runs (docs/76 section 8).

    python3 tools/pe1_5f.py manifest                 the run lists, written BEFORE their runs                         -> run_manifest.json
    python3 tools/pe1_5f.py run XF4|XF6|XF7|XF8 [--jobs N]                                                            -> <list>.csv
    python3 tools/pe1_5f.py model                    the scheduling model on XF8 and its diagnostic variants (MODEL)  -> model.csv

XF4 the registered request boundary against the recorded rows of the baseline (registered control) and of the reference; XF6 system-port saturation (AC-70);
XF7 DENIED and retry at workload level through the agent; XF8 long external latency (the model investigation). A run that executed is not run again.
"""
import csv, json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
RES = os.path.join(ROOT, "results", "pe1_5f")
import pe1_5e as E  # noqa: E402
STEADY, GATED = E.STEADY, E.GATED
AG = dict(L1CFGV=1, L1OWN=1, L1OWNRC=1, SYSA=1, SACR=4, SACRM=1)      # the provisional baseline behind the RTL agent; SHARED credits (the reference policy, docs/76)
SAT = dict(SACR=8, SAFW=4, SAFR=4, L1OWNR=16, L1TP=0)
POL = {"round_robin": (dict(L1POL=1), {}), "pe_first": (dict(L1POL=4), dict(l1pr=0, l1pw=0, l1spr=3, l1spw=3)), "system_first": (dict(L1POL=4), dict(l1pr=3, l1pw=3, l1spr=0, l1spw=0))}


def lists():
    import pe1_5d as D
    L = dict(XF4=[], XF6=[], XF6B=[], XF7=[], XF8=[], XF9=[])
    for x in D.perf1_list():
        if x["part"] in ("A", "H") and x["mode"] == "own_rc":
            L["XF4"].append(dict(id="XF4__" + x["id"].replace("__own_rc", "__own_rc_rb"), list="XF4", kind="ideal", base=x["base"], ext=x["external"], cfg=x["cfg"], mode="own_rc_rb", part=x["part"],
                                 reference_rc=x["id"], what="registered control + the registered request boundary; the harness's ideal agent, as XR4"))
    for b in ("kx64_stream", "rv_iii_layered_g72_m4"):
        L["XF6"].append(dict(id=f"XF6__{b}__plan_only__round_robin", list="XF6", kind="agent", base=b, ext=STEADY, config="plan only, round robin", hw=dict(AG, **SAT, L1POL=1), opt={}, scratch=True, sat=0,
                             what="reference: the plan's system traffic only (the scratch region exists and is idle); round robin"))
        for pol, (hw, opt) in POL.items():
            L["XF6"].append(dict(id=f"XF6__{b}__saturating__{pol}", list="XF6", kind="agent", base=b, ext=STEADY, config=f"saturating, {pol}", hw=dict(AG, **SAT, **hw), opt=opt, scratch=True, sat=1,
                                 what=f"the plan's traffic and scratch refills and drains without gaps (3 in flight per direction, 16 words each); bank policy {pol}"))
    # XF6B: ADDITIONAL, recorded after XF6 ran and before its own runs. Why: threshold T6b was written for a LANE request, and XF6 measured 4 cycles for a write lane of
    # port 1 under round robin. The arbiters' bound (NC - 1) is stated for a CHANNEL at one bank (rtl/l1/l1_xbar.v: inside the selected channel the lanes are served in
    # the channel's own order, which adds to a lane's wait). T6b as written is NOT MET and stays so; these runs measure the quantity the bound is about, with a monitor
    # at the arbiters' request and select signals: the two saturating round-robin runs and the two with static levels, for the comparison of bounded and unbounded.
    for b in ("kx64_stream", "rv_iii_layered_g72_m4"):
        for pol in ("round_robin", "system_first"):
            hw, opt = POL[pol]
            L["XF6B"].append(dict(id=f"XF6B__{b}__saturating__{pol}", list="XF6B", kind="agent", base=b, ext=STEADY, config=f"saturating, {pol}", hw=dict(AG, **SAT, **hw), opt=opt, scratch=True, sat=1,
                                  what=f"ADDITIONAL: as XF6, with the channel-level wait monitor; bank policy {pol}"))
    for b in ("kx64_result_heavy", "kx64_stream"):
        for cond, hw, opt in (("1r1w", {}, {}), ("1rw_slow_responses", dict(L1TP=0, SARSQ=2), dict(sarslow=4))):
            for sw, o in (("patient", {}), ("eager_backoff_0", dict(saeager=1, sabackoff=0)), ("eager_backoff_16", dict(saeager=1, sabackoff=16)), ("eager_backoff_64", dict(saeager=1, sabackoff=64))):
                L["XF7"].append(dict(id=f"XF7__{b}__{cond}__{sw}", list="XF7", kind="agent", base=b, ext=STEADY, config=f"{cond}, {sw}", cond=cond, software=sw, hw=dict(AG, **hw), opt=dict(opt, **o),
                                     what=f"software {sw}; " + ("1R1W banks, responses taken at once" if cond == "1r1w" else "single-port banks (contention), response queue of 2, a response taken every 4th cycle (backpressure)")))
    for b in ("kx64_stream", "rv_i_layered_g8_m8"):
        for name, hw in (("fw4_cr8", dict(SAFW=4, SAFR=4, SACR=8)), ("fw8_cr16", dict(SAFW=8, SAFR=8, SACR=16)), ("fw4_cr8_q8", dict(SAFW=4, SAFR=4, SACR=8, SAOPQ=8, SARSQ=8)), ("fw8_cr16_q8", dict(SAFW=8, SAFR=8, SACR=16, SAOPQ=8, SARSQ=8))):
            L["XF8"].append(dict(id=f"XF8__{b}__{name}", list="XF8", kind="agent", base=b, ext=STEADY, config=name, hw=dict(AG, **hw), opt=dict(xlat=256, xshared=0), what=f"external request latency 256 cycles; {name}"))
    # XF9: ADDITIONAL, recorded before its runs. Why: the progress lemmas found that the agent's fixed response order can starve a finished operation's response, and a
    # round-robin response stage was added (SARSRR = 1). Every workload run of stages e and f used the fixed order. These four runs put the candidate agent (round robin)
    # through the base configuration of XE5 on the four workloads, to be compared with the recorded XE5 rows of the fixed order.
    for b in E.WL:
        L["XF9"].append(dict(id=f"XF9__{b}__round_robin_responses", list="XF9", kind="agent", base=b, ext=STEADY, config="base, round-robin responses", hw=dict(AG, SARSRR=1), opt=dict(xlat=0, xshared=0),
                             what="ADDITIONAL: the base configuration of XE5 with the round-robin response stage of the candidate agent"))
    assert [len(L[k]) for k in ("XF4", "XF6", "XF6B", "XF7", "XF8", "XF9")] == [14, 8, 4, 16, 8, 4]
    return L


def manifest():
    import pe1_5b as B
    L = lists(); os.makedirs(RES, exist_ok=True)
    json.dump(dict(stage="PE-1.5f", plan="docs/77", evidence="RTL-SIMULATED (C++ harness pe_sim), 64 x 64, 512 KiB arena plans of stage d; the software and the external service are simulation models",
                   recorded="before the first run of each list", cap="60 workload runs (docs/76 section 8)", runs=sum(len(v) for v in L.values()), development_runs_outside_the_lists=DEV_RUNS,
                   thresholds=dict(XF4="reported; the boundary is proposed only if the depth criterion of docs/77 section 1 holds AND the mean total-cycle cost is below 1 %",
                                   XF6="T6a lanes of port 1 ask in at least 80 % of the cycles of the saturating runs; T6b under round robin the largest wait of one lane request is at most 3 cycles (NC - 1, NC = 4 channels on single-port banks); T6c every content check passes",
                                   XF6B="ADDITIONAL, 4 runs, recorded after XF6 and before its runs. T6b as written (a LANE request waits at most 3 cycles under round robin) was NOT MET in XF6: 4 cycles for a write lane of port 1; it stays not met. These runs measure the CHANNEL-level wait, the quantity of the proved bound: T6b-channel: under round robin a channel waits at most 3 cycles at a bank",
                                   XF9="ADDITIONAL, 4 runs, recorded before its runs: the candidate agent with the round-robin response stage on the base configuration of XE5; every content check passes; cycles reported against the XE5 rows of the fixed order",
                                   XF7="T7a at least one DENIED in every eager run; T7b every content check and every drained byte; T7c external requests == data operations that ended OK; T7d every denied operation ends OK",
                                   XF8="none (investigation); the model's 10 % criterion decides the validated domain"),
                   sources_git_head=B.git_head(), lists=L), open(os.path.join(RES, "run_manifest.json"), "w"), indent=1)
    print("stage f:", {k: len(v) for k, v in L.items()}, "runs listed,", sum(len(v) for v in L.values()), "of 60")
    return 0


def workload(x):
    import pe1_5d as D, workload as W
    if x["kind"] == "ideal":
        return D.arena_workload(x["base"], E.CAP, x["ext"], x["cfg"], x["mode"], 8)
    path, w, plan = D.arena_workload(x["base"], E.CAP, x["ext"], E.ARENA, "own", 8, tag="__f")
    w["id"] = x["id"]; w["hardware"].update(dict(dict(L1OWNR=8), **x["hw"])); w["sim"]["options"].update(x["opt"])
    if x.get("scratch"):      # XF6: the L1 twice as deep; the upper half is free of the plan; a scratch region of 1,024 words at its start, entry 15
        cap = w["hardware"]["L1NB"] * w["hardware"]["L1DEPTH"]; w["hardware"]["L1DEPTH"] *= 2
        w["sim"]["options"].update(l1swhi=2 * cap, sasat=x["sat"], sasat_lo=cap, sasat_hi=cap + 1024, sasat_ent=15, sasat_words=16, sasat_out=3)
    p = os.path.join(os.path.dirname(path), x["id"] + ".json"); W.save(w, p)
    return p, w, plan


def one(x):
    import pe1_4_dse as S, pe_run as P, pe1_5d as D
    try:
        p, w, plan = workload(x)
        if x["kind"] == "ideal":
            r = D.rtl_run(p, w)
            return dict(id=x["id"], list=x["list"], base=x["base"], config=x["mode"], external=x["ext"], part=x["part"], reference_rc=x["reference_rc"], run="run", **r)
        P.build_cpp(P.config_for(w["hardware"]))
        r = S.run(p, outdir=os.path.join(os.path.dirname(os.path.dirname(p)), "runs_f", x["id"]))
    except Exception as ex:
        return dict(id=x["id"], list=x["list"], base=x["base"], config=x.get("config", x.get("mode")), external=x["ext"], run="not run", errors=str(ex)[-300:])
    l1s, c, bd = r["_l1s"], r["_cnt"], r["_bd"]
    return dict(id=x["id"], list=x["list"], base=x["base"], config=x["config"], external=x["ext"], run="run", passed=bool(r["passed"]), cycles=r["total_cycles"], errors=r["errors"],
                l0_reference_wrong=r.get("l0_reference_wrong"), l1_reference_wrong=r.get("l1_reference_wrong"), proto_violations=r["proto_violations"], drain_bytes_wrong=l1s.get("xs_drain_bytes_wrong"),
                wait_dma=(c.get("wait_dma_cycles_p0", 0) or 0) + (c.get("wait_dma_cycles_p1", 0) or 0), wait_read_out=bd.get("tile_wait_read_out_p0", 0) + bd.get("tile_wait_read_out_p1", 0),
                **{k: v for k, v in l1s.items() if k.startswith(("own_", "sa_", "sat_", "p0_", "p1_")) or k in ("xs_last_done_cycle", "bank_reads", "bank_writes")})


DEV_RUNS = ["tools/pe1_5d.py try kx64_stream own_rc", "tools/pe1_5d.py try kx64_stream own_rc_rb", "tools/pe1_5f.py try XF6__kx64_stream__saturating__round_robin"]      # development runs made outside the lists: they count against the 60


def run(name, jobs):
    import pe1_5b as B
    man = json.load(open(os.path.join(RES, "run_manifest.json")))
    L = lists()[name]
    assert [x["id"] for x in L] == [x["id"] for x in man["lists"][name]], "the list differs from the recorded one"
    f = os.path.join(RES, name.lower() + ".csv")
    have = {r["id"]: r for r in csv.DictReader(open(f))} if os.path.exists(f) else {}
    todo = [x for x in L if have.get(x["id"], {}).get("run") != "run"]
    new = dict(zip([x["id"] for x in todo], B.pool_map(one, todo, jobs)))
    again = [x for x in todo if new[x["id"]].get("run") == "not run"]
    for x in again:
        new[x["id"]] = dict(one(x), repeated_alone_after_a_harness_failure=True)
    rows = [new.get(x["id"]) or have[x["id"]] for x in L]
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(f, "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=keys); wr.writeheader(); wr.writerows(rows)
    ran = [r for r in rows if r.get("run") == "run"]
    print(f"{name}: {len(rows)} listed, {len(ran)} run, {sum(1 for r in ran if str(r['passed']) == 'True')} pass, {len(again)} repeated alone")
    for r in rows:
        if r.get("run") != "run" or str(r["passed"]) != "True":
            print("  ", r["id"], r.get("run"), str(r.get("errors"))[:300])
    return 0 if len(ran) == len(rows) and all(str(r["passed"]) == "True" for r in ran) else 1


def model():
    """docs/77 section 4: the frozen model with the extension, and the DIAGNOSTIC variant with overlapped latencies (not adopted), on the long-latency runs of
    stage e (XE5: latency 16, 64, 256 at 2 in flight) and of XF8 (latency 256 at 4 and 8 in flight)"""
    import pe1_5b as B, pe1_5c as C
    from model.cycle import sched_e as SE
    rows = []
    e5 = {r["id"]: r for r in csv.DictReader(open(os.path.join(E.RES, "xe5.csv")))}
    todo = [(x, e5[x["id"]], E.workload) for x in E.lists()["XE5"] if x["config"] in ("base", "latency_16", "latency_64", "latency_256")]
    f8 = {r["id"]: r for r in csv.DictReader(open(os.path.join(RES, "xf8.csv")))}
    todo += [(x, f8[x["id"]], workload) for x in lists()["XF8"]]
    for x, r, wl in todo:
        p, w, plan = wl(x)
        a = SE.cycles(w, x["hw"], x["opt"], C.EXT[x["ext"]], B.KL); d = SE.cycles_overlapped(w, x["hw"], x["opt"], C.EXT[x["ext"]], B.KL)
        rtl = int(r["cycles"]); fw = x["hw"].get("SAFW", 2); lat = x["opt"].get("xlat", 0)
        rows.append(dict(id=x["id"], base=x["base"], config=x["config"], external_latency=lat, in_flight_per_direction=fw, rtl_cycles=rtl, model_cycles=a["total_cycles"], model_error=round(a["total_cycles"] / rtl - 1, 5),
                         diagnostic_overlapped_cycles=d["total_cycles"], diagnostic_error=round(d["total_cycles"] / rtl - 1, 5), validated_domain="in" if lat <= 64 else "OUT",
                         rtl_wait_credit_cycles=r["sa_wait_credit_cycles"], rtl_queue_full_cycles=r["sa_operation_queue_full_cycles"], rtl_external_latency_wait_cycles=r["sa_external_wait_latency_cycles"], rtl_matrix_wait_dma=r["wait_dma"]))
    with open(os.path.join(RES, "model.csv"), "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0])); wr.writeheader(); wr.writerows(rows)
    for r in rows:
        print(f"{r['base'][:12]:12s} {r['config']:14s} lat {r['external_latency']:3d} fw {r['in_flight_per_direction']} rtl {r['rtl_cycles']:6d}  model {r['model_error'] * 100:+6.1f}%  diagnostic {r['diagnostic_error'] * 100:+6.1f}%  {r['validated_domain']}")
    return 0


def main():
    a = sys.argv[1:]
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 3
    if a and a[0] == "manifest":
        return manifest()
    if a and a[0] == "model":
        return model()
    if a and a[0] == "run":
        return run(a[1], jobs)
    if a and a[0] == "try":      # development: one listed run by id, nothing written
        x = next(x for v in lists().values() for x in v if x["id"] == a[1]); r = one(x)
        print({k: v for k, v in r.items() if not k.startswith(("p0_", "p1_", "own_")) or "lane" in k}); return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main())
