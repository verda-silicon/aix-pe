#!/usr/bin/env python3
"""PE-1.5 stage f.2 (docs/80, docs/81): workload runs on the RTL. Results in results/pe1_5f2/. Budget 180 runs: XG1 80, XG2 24, XG3 24, XG4 32, contingency 20.

    python3 tools/pe1_5f2.py manifest                      the run lists, written BEFORE their runs      -> run_manifest.json
    python3 tools/pe1_5f2.py run XG1|XG2|XG3|XG4|... [--jobs N]                                           -> <list>.csv
    python3 tools/pe1_5f2.py model                         model V1 and V2 on XG4 (holdout) and on the development runs -> model.csv

XG1 integrated validation and bounded DSE of the candidate (AC-73); XG2 read latency 4 (AC-74); XG3 L1ORG = 1 (AC-78); XG4 the holdout matrix of model V2.
Every run, listed or development, counts; a development run is appended to DEV_RUNS below before it is made.
"""
import csv, json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
RES = os.path.join(ROOT, "results", "pe1_5f2")
import pe1_5e as E, pe1_5f as F  # noqa: E402
STEADY, GATED = E.STEADY, E.GATED
CAND = dict(L1CFGV=1, L1OWN=1, L1OWNRC=1, L1OWNPR=0, L1OWNRB=0, L1POL=1, SYSA=1, SARSRR=1, SACRM=1, SACR=4, SAFW=2, SAFR=2, L1ORG=0, L1RLAT=1, L1TP=1)      # docs/80 item 2
W6 = ["rv_i_layered_g8_m8", "rv_ii_layered_g36_m4", "rv_iii_layered_g72_m4", "rv_iii_grouped_g84_m4", "kx64_stream", "kx64_result_heavy"]
W3 = ["kx64_stream", "rv_iii_layered_g72_m4", "kx64_result_heavy"]
W2 = ["kx64_stream", "rv_iii_layered_g72_m4"]
HELD = ["h264_03_fresh", "h264_07_weight"]
PEF = (dict(L1TP=0, L1POL=4), dict(l1pr=0, l1pw=0, l1spr=3, l1spw=3))
LV = {"rlat2": (dict(L1RLAT=2), {}), "rlat4": (dict(L1RLAT=4), {}), "fw4": (dict(SAFW=4, SAFR=4), {}), "cr2": (dict(SACR=2), {}), "cr8": (dict(SACR=8), {}), "1rw": (dict(L1TP=0), {}), "1rw_pe_first": PEF,
      "xlat64": ({}, dict(xlat=64)), "xlat256": ({}, dict(xlat=256)), "org1": (dict(L1ORG=1), {}), "xshared": ({}, dict(xshared=1))}
DEV_RUNS = []      # development runs outside the lists (each counts against the 180)


def X(lst, base, levels, ext=STEADY, kind="agent", what="", **kw):
    hw, opt = dict(CAND), dict(xlat=0, xshared=0)
    for l in levels:
        hw.update(LV[l][0]); opt.update(LV[l][1])
    cfg = "candidate" + "".join("+" + l for l in levels)
    return dict(id=f"{lst}__{base}__{cfg}__{'gated' if ext == GATED else 'steady'}", list=lst, kind=kind, base=base, ext=ext, config=cfg, levels=list(levels), hw=hw, opt=opt, what=what, **kw)


def lists():
    L = dict(XG1=[], XG2=[], XG3=[], XG4=[])
    # ---- XG1-A: validation of the candidate at 64 x 64
    for b in W6:
        for e in (STEADY, GATED):
            L["XG1"].append(X("XG1", b, [], e, part="A", what="integrated validation of the candidate"))
    for b in HELD:
        L["XG1"].append(X("XG1", b, [], part="A", what="integrated validation of the candidate, held-out workload"))
    # ---- XG1-D: bounded DSE. One factor at a time on 3 workloads, then nine chosen interactions on 2
    for l in ("rlat2", "rlat4", "fw4", "cr2", "cr8", "1rw", "1rw_pe_first", "xlat64", "xlat256"):
        for b in W3:
            L["XG1"].append(X("XG1", b, [l], part="D1", what="one factor away from the candidate"))
    for lv in (["rlat4", "xlat256"], ["rlat4", "1rw"], ["rlat4", "fw4"], ["xlat256", "fw4"], ["xlat256", "cr2"], ["xlat256", "fw4", "cr2"], ["1rw", "xlat256"], ["1rw", "cr2"], ["rlat4", "1rw", "xlat256", "fw4"]):
        for b in W2:
            L["XG1"].append(X("XG1", b, lv, part="D2", what="interaction"))
    # ---- XG2: read latency 4
    for b in W6:
        L["XG2"].append(X("XG2", b, ["rlat4"], what="the candidate at read latency 4"))
    for b in W3:
        L["XG2"].append(X("XG2", b, ["rlat4"], GATED, what="read latency 4, gated interface"))
        L["XG2"].append(X("XG2", b, ["rlat4", "1rw"], what="read latency 4, single-port banks") if False else X("XG2", b, ["1rw", "rlat4"], what="read latency 4, single-port banks"))
        L["XG2"].append(X("XG2", b, ["rlat2"], GATED, what="read latency 2, gated interface (latency 2 through the candidate; steady is in XG1)"))
    for b in ("rv_i_layered_g8_m8", "rv_iii_layered_g72_m4", "kx64_stream", "kx64_result_heavy"):
        x = X("XG2", b, ["rlat4"], kind="ideal", what="read latency 4 behind the harness's ideal agent (registered control), against the XR4 row at latency 1"); x["id"] += "__ideal_agent"; L["XG2"].append(x)
    for b in HELD:
        L["XG2"].append(X("XG2", b, ["rlat4"], what="read latency 4, held-out workload"))
    # ---- XG3: L1ORG = 1, everything else equal
    for b in W6:
        L["XG3"].append(X("XG3", b, ["org1"], what="L1ORG = 1"))
    for b in W3:
        L["XG3"].append(X("XG3", b, ["org1"], GATED, what="L1ORG = 1, gated interface"))
        L["XG3"].append(X("XG3", b, ["org1", "1rw"], what="L1ORG = 1, single-port banks"))
    for b in W2:
        L["XG3"].append(X("XG3", b, ["org1", "rlat2"], what="L1ORG = 1, read latency 2")); L["XG3"].append(X("XG3", b, ["org1", "rlat4"], what="L1ORG = 1, read latency 4"))
        L["XG3"].append(X("XG3", b, ["org1", "xlat256"], what="L1ORG = 1, external request latency 256"))
    # ---- XG4: the holdout matrix of model V2 (none of these configurations has been run before)
    W4 = ["kx64_stream", "rv_iii_layered_g72_m4", "kx64_result_heavy", "rv_ii_layered_g36_m4"]
    for wi, b in enumerate(W4):
        for li, lat in enumerate((32, 128, 512)):
            for fw, cr in (((2, 2), (4, 8)) if (wi * 3 + li) % 2 == 0 else ((2, 8), (4, 2))):
                x = X("XG4", b, [], what=f"holdout: external latency {lat}, {fw} in flight per direction, {cr} credits")
                x["hw"].update(SAFW=fw, SAFR=fw, SACR=cr); x["opt"].update(xlat=lat); x["config"] = f"xlat{lat}_fw{fw}_cr{cr}"; x["id"] = f"XG4__{b}__{x['config']}"; x["klass"] = f"latency {lat}, credits {'binding (2)' if cr == 2 else 'free (8)'}"; L["XG4"].append(x)
        x = X("XG4", b, ["xshared"], what="holdout, contention: one external link for both directions, latency 128"); x["opt"].update(xlat=128); x["config"] = "xlat128_shared_link"; x["id"] = f"XG4__{b}__{x['config']}"; x["klass"] = "shared link, latency 128"; L["XG4"].append(x)
        x = X("XG4", b, ["1rw"], what="holdout, contention: single-port banks, latency 128"); x["opt"].update(xlat=128); x["config"] = "xlat128_1rw"; x["id"] = f"XG4__{b}__{x['config']}"; x["klass"] = "single-port banks, latency 128"; L["XG4"].append(x)
    assert [len(L[k]) for k in ("XG1", "XG2", "XG3", "XG4")] == [59, 21, 18, 32] and len({x["id"] for v in L.values() for x in v}) == 130
    return L


def manifest():
    import pe1_5b as B
    L = lists(); os.makedirs(RES, exist_ok=True)
    json.dump(dict(stage="PE-1.5f.2", plan="docs/81", evidence="RTL-SIMULATED (C++ harness pe_sim), 64 x 64, 512 KiB arena plans of stage d; the software and the external service are simulation models",
                   recorded="before the first run of each list", budget=dict(XG1=80, XG2=24, XG3=24, XG4=32, contingency=20, total=180), candidate=CAND, runs=sum(len(v) for v in L.values()),
                   development_runs_outside_the_lists=DEV_RUNS,
                   thresholds=dict(XG1="AC-73: every content check of the L0 and the L1, every drained byte and no protocol violation in every run; the DSE selects nothing",
                                   XG2="AC-74: every content check at read latency 4; latency 1 and 2 cycle-identical to their records (the mechanisms-off pass and the unit grid's historical points)",
                                   XG3="AC-78: every content check; L1ORG = 1 reported against the L1ORG = 0 rows of XG1 and XG2 with equal workloads, plans, interface and capacity; not adopted whatever the result",
                                   XG4="AC-53: at most 10 % per run; V2 is proposed valid for a configuration class only if every run of the class is within 10 %; no refit"),
                   sources_git_head=B.git_head(), lists=L), open(os.path.join(RES, "run_manifest.json"), "w"), indent=1)
    print("stage f.2:", {k: len(v) for k, v in L.items()}, "runs listed,", sum(len(v) for v in L.values()) + len(DEV_RUNS), "of 180 with", len(DEV_RUNS), "development runs")
    return 0


def workload(x):
    import pe1_5d as D, workload as W
    if x["kind"] == "ideal":
        path, w, plan = D.arena_workload(x["base"], E.CAP, x["ext"], D.STREAM8, "own_rc", 8, tag="__f2")
        w["id"] = x["id"]; w["hardware"].update({k: v for k, v in x["hw"].items() if not k.startswith("SA") and k != "SYSA"}); p = os.path.join(os.path.dirname(path), x["id"] + ".json"); W.save(w, p)
        return p, w, plan
    path, w, plan = D.arena_workload(x["base"], E.CAP, x["ext"], E.ARENA, "own", 8, tag="__f2")
    w["id"] = x["id"]; w["hardware"].update(dict(dict(L1OWNR=8), **x["hw"])); w["sim"]["options"].update(x["opt"])
    p = os.path.join(os.path.dirname(path), x["id"] + ".json"); W.save(w, p)
    return p, w, plan


def one(x):
    import pe1_4_dse as S, pe_run as P
    try:
        p, w, plan = workload(x)
        P.build_cpp(P.config_for(w["hardware"]))
        r = S.run(p, outdir=os.path.join(os.path.dirname(os.path.dirname(p)), "runs_f2", x["id"]))
    except Exception as ex:
        return dict(id=x["id"], list=x["list"], base=x["base"], config=x["config"], external=x["ext"], run="not run", errors=str(ex)[-300:])
    l1s, c, bd = r["_l1s"], r["_cnt"], r["_bd"]
    return dict(id=x["id"], list=x["list"], part=x.get("part", ""), base=x["base"], config=x["config"], external=x["ext"], klass=x.get("klass", ""), run="run", passed=bool(r["passed"]), cycles=r["total_cycles"], errors=r["errors"],
                l0_reference_wrong=r.get("l0_reference_wrong"), l1_reference_wrong=r.get("l1_reference_wrong"), proto_violations=r["proto_violations"], drain_bytes_wrong=l1s.get("xs_drain_bytes_wrong"),
                wait_dma=(c.get("wait_dma_cycles_p0", 0) or 0) + (c.get("wait_dma_cycles_p1", 0) or 0), wait_read_out=bd.get("tile_wait_read_out_p0", 0) + bd.get("tile_wait_read_out_p1", 0),
                **{k: v for k, v in l1s.items() if k.startswith(("own_", "sa_", "p0_", "p1_")) or k in ("xs_last_done_cycle", "bank_reads", "bank_writes")})


def run(name, jobs, L=None):
    import pe1_5b as B
    man = json.load(open(os.path.join(RES, "run_manifest.json")))
    L = (L or lists())[name]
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
    """model V1 (frozen, with the stage-e extension) and V2 (proposed) on the holdout runs XG4, and on the runs of XG1 that vary what the models take"""
    import pe1_5b as B, pe1_5c as C
    from model.cycle import sched_e as SE, sched_v2 as V2
    rows = []
    for name, role in (("XG4", "HOLDOUT"), ("XG1", "integrated DSE (not holdout: the same workloads and levels as development runs)")):
        rtl = {r["id"]: r for r in csv.DictReader(open(os.path.join(RES, name.lower() + ".csv")))}
        for x in lists()[name]:
            r = rtl[x["id"]]
            if r.get("run") != "run" or x["ext"] != STEADY or x["base"] in HELD or any(l in x.get("levels", []) for l in ("rlat2", "rlat4", "1rw_pe_first")):
                continue      # the models take neither the L1 read latency of the arena plans' hardware as a factor here nor R4 levels; gated runs are stage d's domain statement
            p, w, plan = workload(x)
            a = SE.cycles(w, x["hw"], x["opt"], C.EXT[x["ext"]], B.KL); b = V2.cycles(w, x["hw"], x["opt"], C.EXT[x["ext"]], B.KL); n = int(r["cycles"])
            rows.append(dict(id=x["id"], list=name, role=role, base=x["base"], config=x["config"], klass=x.get("klass") or x["config"], rtl_cycles=n, v1_cycles=a["total_cycles"], v1_error=round(a["total_cycles"] / n - 1, 5),
                             v2_cycles=b["total_cycles"], v2_error=round(b["total_cycles"] / n - 1, 5), v2_version=V2.VERSION))
    with open(os.path.join(RES, "model.csv"), "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0])); wr.writeheader(); wr.writerows(rows)
    for role in ("HOLDOUT",):
        rr = [r for r in rows if r["role"] == role]; e1 = [abs(r["v1_error"]) for r in rr]; e2 = [abs(r["v2_error"]) for r in rr]
        print(f"{role}: {len(rr)} runs; V1 mean {sum(e1) / len(e1) * 100:.2f} % worst {max(e1) * 100:.1f} % above 10 %: {sum(1 for e in e1 if e > 0.1)}; V2 mean {sum(e2) / len(e2) * 100:.2f} % worst {max(e2) * 100:.1f} % above 10 %: {sum(1 for e in e2 if e > 0.1)}")
        for r in rr:
            if abs(r["v2_error"]) > 0.03:
                print("   ", r["id"], f"V1 {r['v1_error'] * 100:+.1f} %  V2 {r['v2_error'] * 100:+.1f} %")
    return 0


def main():
    a = sys.argv[1:]
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 4
    if a and a[0] == "manifest":
        return manifest()
    if a and a[0] == "model":
        return model()
    if a and a[0] == "run":
        return run(a[1], jobs)
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main())
