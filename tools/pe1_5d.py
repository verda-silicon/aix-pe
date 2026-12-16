#!/usr/bin/env python3
"""PE-1.5 stage d: validated configuration and region ownership in RTL (docs/60, docs/61, docs/65). EXPERIMENTAL; nothing selected or frozen.

    python3 tools/pe1_5d.py off [--jobs N]        XD3: the mechanisms off (L1CFGV = 0, L1OWN = 0, the defaults). Every RTL run of the validation sets DV and
                                                  H2 of stage b is run again on the files as they are and compared, field by field, with the records of
                                                  stage b (results/pe1_5b/rtl_DV.csv, rtl_H2.csv; produced on the RTL of the tag pe1_4-closure).
                                                  -> results/pe1_5d/off.json. Nothing of results/pe1_5b is written.

The other commands are added with the steps of the stage; each writes only below results/pe1_5d/.
"""
import csv, json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
RES = os.path.join(ROOT, "results", "pe1_5d")


def save(name, doc):
    os.makedirs(RES, exist_ok=True)
    json.dump(doc, open(os.path.join(RES, name), "w"), indent=1)


def off(jobs):
    import pe1_5b as B
    out = dict(evidence="RTL-SIMULATED (C++ harness pe_sim): the runs of stage b again with the stage-d RTL and every stage-d parameter at its default (mechanisms off)", sets={})
    bad = []
    for s in ("DV", "H2"):
        old = {r["id"]: r for r in csv.DictReader(open(os.path.join(B.RES, f"rtl_{s}.csv")))}
        L = B.runs(s)
        new = B.pool_map(B.rtl_one, L, jobs)
        # a run that did not execute in the pool (the first build of a hardware point can collide with another worker's) is run once more, alone, and counted
        again = [i for i, (x, r) in enumerate(zip(L, new)) if r["run"] == "not run"]
        for i in again:
            new[i] = B.rtl_one(L[i])
        out.setdefault("runs_repeated_alone_after_a_harness_failure", []).extend(L[i]["id"] for i in again)
        n_same = n_run = 0
        for x, r in zip(L, new):
            o = old[x["id"]]
            if o["run"] != r["run"]:
                bad.append(dict(id=x["id"], field="run", was=o["run"], now=r["run"])); continue
            if r["run"] != "run":
                n_same += 1; continue
            n_run += 1
            diff = [k for k in ("passed", "total_cycles", "errors", "wait_dma", "wait_read_out", "l0_reference_wrong", "l1_reference_wrong", "proto_violations", "xs_live_words_max", "xs_live_words_mean_x1000", "xs_last_done_cycle",
                                "l1_read_bank_wait", "l1_write_bank_wait", "l1_read_window_wait", "workload_sha256", "config_digest") if str(r.get(k, "") if r.get(k) is not None else "") != o[k]]
            if diff:
                bad.append(dict(id=x["id"], fields=diff, was={k: o[k] for k in diff}, now={k: r.get(k) for k in diff}))
            else:
                n_same += 1
        out["sets"][s] = dict(listed=len(L), run=n_run, identical_records=n_same)
    out["differences"] = bad
    od = os.environ.get("PE_OFF_OUT", RES1); os.makedirs(od, exist_ok=True); json.dump(out, open(os.path.join(od, "off.json"), "w"), indent=1)      # results/pe1_5d/off.json is the closed record of stage d
    print({k: v for k, v in out["sets"].items()}, "differences:", len(bad))
    for b in bad[:5]:
        print("  ", b)
    return 1 if bad else 0


MODES = {      # name -> (hardware parameters on top of the closed path, what)
    "off": ({}, "mechanisms off: the subsystem of the tag"),
    "cfgv": (dict(L1CFGV=1), "validated configuration only"),
    "own": (dict(L1CFGV=1, L1OWN=1), "validated configuration and region ownership; the read-out engine and guard are the variants B"),
    "own_byp": (dict(L1CFGV=1, L1OWN=1, DOBYP=1), "as own, a descriptor authorized while the read stage is free starts in that cycle"),
    # PE-1.5d.1 (docs/70): the registered interfaces
    "own_pr": (dict(L1CFGV=1, L1OWN=1, L1OWNPR=1), "ownership with the registered permission check"),
    "own_rc": (dict(L1CFGV=1, L1OWN=1, L1OWNRC=1), "ownership with registered control operations"),
    "own_pr_rc": (dict(L1CFGV=1, L1OWN=1, L1OWNPR=1, L1OWNRC=1), "ownership with both registered"),
}
MODES["own_rc_rb"] = (dict(L1CFGV=1, L1OWN=1, L1OWNRC=1, L1OWNRB=1), "stage f: registered control operations and the registered request boundary (docs/60 section 19)")
MODES["agent"] = (dict(L1CFGV=1, L1OWN=1, L1OWNRC=1, SYSA=1), "stage e: the system-side agent in RTL on port 1; registered control operations (the provisional integration configuration)")
MODES["ideal"] = (dict(L1CFGV=1, L1OWN=1, L1OWNRC=1), "stage e reference: the harness's ideal agent, registered control operations")
RES1 = os.path.join(ROOT, "results", "pe1_5d1")


def arena_workload(base, cap, ext, cfg, mode, entries, tag=""):
    """-> (path, workload, plan): an arena plan of model/planner/arena.py on the flat workload of stage c, with its regions; the hardware of `mode`"""
    import pe1_5c as C, workload as WL
    from model.planner import plan as PL, arena as AR, regions as RG
    C.build(C.spec("d", base, cap, "static", ext))      # makes the flat workload if it is not there
    flat = WL.load(os.path.join(C.WORK, "flat", f"{base}__flat_8x{C.CAPS[cap]}_c.json"))
    e = C.EXT[ext]
    plan = AR.make_plan(flat, cfg)
    cid = "_".join(str(cfg[k]) for k in ("operand_arenas", "operand_tiles", "result_arenas", "result_readouts")) + (f"_c{cfg['cache_arenas']}" if cfg.get("cache_arenas") else "")
    name = f"d__{base}__{C.CAPS[cap]}__{ext.replace(' ', '').replace(',', '')}__{cid}__{mode}{tag}"
    w = PL.apply(flat, plan, dict(words_per_cycle=e["width"], on=e.get("on", 0), period=e.get("period", 0), name=ext), name=name)
    RG.annotate(w, plan)
    need = 1 + max(r["entry"] for r in w["l1_regions"])
    assert need <= entries, f"the plan needs {need} table entries, the table has {entries}"
    hw = dict(MODES[mode][0])
    if hw.get("L1OWN"):
        hw.update(L1OWNR=entries)
    w["hardware"].update(hw)
    path = os.path.join(C.WORK, "workloads_d", name + ".json"); os.makedirs(os.path.dirname(path), exist_ok=True); WL.save(w, path)
    return path, w, plan


def rtl_run(path, w):
    import pe1_4_dse as S, pe_run as P, pe1_5b as B  # noqa: F401  (pe1_5b: one build per hardware point and process)
    P.build_cpp(P.config_for(w["hardware"]))
    r = S.run(path, outdir=os.path.join(os.path.dirname(os.path.dirname(path)), "runs_d", w["id"]))
    l1s = r["_l1s"]
    return dict(passed=bool(r["passed"]), cycles=r["total_cycles"], errors=r["errors"], l0_reference_wrong=r.get("l0_reference_wrong"), l1_reference_wrong=r.get("l1_reference_wrong"), proto_violations=r["proto_violations"],
                drain_bytes_wrong=l1s.get("xs_drain_bytes_wrong"), **{k: v for k, v in l1s.items() if k.startswith("own_")})


# ---------------------------------------------------------------- XD6: arena plans on the RTL, the mechanisms off and on (recorded before the first run)
PERF_A = ["rv_i_layered_g8_m8", "rv_ii_layered_g36_m4", "rv_iii_layered_g72_m4", "rv_iii_grouped_g84_m4", "kx64_stream", "kx64_result_heavy"]
PERF_B = ["rv_i_layered_g8_m8", "rv_iii_layered_g72_m4", "kx64_result_heavy"]
PERF_EXT = ["256 steady", "256, half of every 4,096"]
STREAM8 = dict(operand_arenas=6, operand_tiles=2, result_arenas=2, result_readouts=4)                       # the working table of 8 entries (docs/64: 6 operand + 2 result arenas)
SIZES = {2: dict(operand_arenas=1, operand_tiles=1, result_arenas=1, result_readouts=4), 4: dict(operand_arenas=3, operand_tiles=1, result_arenas=1, result_readouts=4),
         16: dict(operand_arenas=12, operand_tiles=2, result_arenas=4, result_readouts=4)}
CACHE8 = dict(cache_arenas=4, operand_arenas=2, operand_tiles=2, result_arenas=2, result_readouts=4)       # reuse-aware: 4 weight-cache + 2 activation + 2 result arenas
CAP = "512 KiB"


def perf_list():
    L = []
    for b in PERF_A:
        for e in PERF_EXT:
            L.append(dict(part="A", base=b, external=e, plan="static block-level (the performance reference)", entries="", cfg=None, mode="off"))
            for m in ("off", "own", "own_byp") + (("cfgv",) if e == PERF_EXT[0] else ()):
                L.append(dict(part="A", base=b, external=e, plan="stream arenas, 6 operand + 2 result", entries=8, cfg=STREAM8, mode=m))
    for b in PERF_B:
        for e in PERF_EXT:
            for n, cfg in SIZES.items():
                for m in ("off", "own"):
                    L.append(dict(part="B", base=b, external=e, plan=f"stream arenas, {cfg['operand_arenas']} operand + {cfg['result_arenas']} result", entries=n, cfg=cfg, mode=m))
    for b in ("rv_i_layered_g8_m8", "rv_ii_layered_g36_m4", "rv_iii_layered_g72_m4"):
        for m in ("off", "own"):
            L.append(dict(part="C", base=b, external=PERF_EXT[0], plan="weight-cache arenas, 4 cache + 2 activation + 2 result (reuse-aware)", entries=8, cfg=CACHE8, mode=m))
    # ADDED after parts A to C had run and before these ran (labelled; manifest version 4, second note): AC-66 asks for the added cycles on HELD-OUT workloads too and
    # parts A to C use the revisit set and set K. Two workloads of H2 (a fresh and a weight-reuse one), the 8-entry stream-arena plan, steady interface, off and on:
    # the four runs left of the 100. H2 is not used to fit anything here; these are RTL measurements
    for b in ("h264_03_fresh", "h264_07_weight"):
        for m in ("off", "own"):
            L.append(dict(part="H", base=b, external=PERF_EXT[0], plan="stream arenas, 6 operand + 2 result (held-out workload, added)", entries=8, cfg=STREAM8, mode=m))
    for x in L:
        x["id"] = f"{x['part']}__{x['base']}__{x['external'].replace(' ', '').replace(',', '')}__{x['entries'] or 'static'}{'c' if x['cfg'] and x['cfg'].get('cache_arenas') else ''}__{x['mode']}"
    assert len({x["id"] for x in L}) == len(L) <= 100
    return L


def perf_manifest():
    import pe1_5b as B
    L = perf_list()
    doc = dict(experiment="XD6", stage="PE-1.5d", evidence="RTL-SIMULATED (C++ harness pe_sim), 64 x 64; model figures beside them are MODEL",
               recorded="before the first run of the list; a run that cannot be planned is recorded as not applicable, none is replaced",
               budget="at most 100 RTL workload runs at 64 x 64 (docs/61 section 4, approved in docs/65 section 9)", runs=len(L), capacity=CAP,
               question="what do validated configuration and region ownership cost on the RTL, on the SAME arena plan and hardware, and what does the arena plan itself cost against static block-level scheduling",
               added_after_the_first_runs="part H (4 runs): recorded in this file before they ran; parts A to C had run (96 of 96 pass) and their rows are not touched",
               parts=dict(H="ADDED: two held-out workloads of H2, the 8-entry stream-arena plan, steady interface, off and on (AC-66: the cost on held-out workloads)", A="6 workloads x 2 external interfaces: the static block-level plan (reference); the 8-entry stream-arena plan with the mechanisms off, with ownership (engine variant B), with ownership and the engine's bypass; "
                            "with validated configuration alone on the steady interface",
                          B="table-size sensitivity: 2, 4 and 16 entries, 3 workloads x 2 external interfaces, the mechanisms off and on",
                          C="reuse-aware arenas (weight cache), 8 entries, 3 workloads, steady interface, off and on"),
               modes={k: dict(hardware=v[0], what=v[1]) for k, v in MODES.items()}, sources_git_head=B.git_head(), list=L)
    save("run_manifest.json", doc)
    print(f"XD6: {len(L)} runs listed ->", os.path.join(RES, "run_manifest.json"))
    return 0


def perf_one(x):
    import pe1_5c as C, pe1_5b as B, workload as WL
    from model.planner import plan as PL, legality as LG
    from model.cycle import sched as SC
    row = dict(id=x["id"], part=x["part"], base=x["base"], external=x["external"], plan=x["plan"], entries=x["entries"], mode=x["mode"])
    try:
        if x["cfg"] is None:
            w, plan = C.build(C.spec("d", x["base"], CAP, "static", x["external"]))
            w["id"] = x["id"]; path = os.path.join(C.WORK, "workloads_d", x["id"] + ".json"); os.makedirs(os.path.dirname(path), exist_ok=True); WL.save(w, path)
        else:
            path, w, plan = arena_workload(x["base"], CAP, x["external"], x["cfg"], x["mode"], x["entries"], tag="__" + x["part"])
    except (PL.PlanError, AssertionError) as ex:
        return dict(row, run="not applicable", why=str(ex)[:160])
    lg = LG.check(w); e = C.EXT[x["external"]]; st = plan["statistics"]
    row.update(plan_safe=lg["safe"], plan_legal=lg["legal"], refills=st["refills"], drains=st["drains"], arena_generations=st.get("arena_generations", ""), workload_sha256=WL.digest(w)[:16])
    if x["mode"] == "off":      # the scheduling model on the same plan (it has no ownership mechanism: it models the plan only)
        m = SC.run(w, ext=SC.Ext(width=e["width"], on=e.get("on", 0), period=e.get("period", 0)), kl=B.KL)
        row.update(model_cycles=m["total_cycles"] if m["finished"] else "")
    try:
        r = rtl_run(path, w)
    except Exception as ex:
        return dict(row, run="not run", passed=False, errors=str(ex)[-300:])
    return dict(row, run="run", **r)


def perf(jobs, part=None):
    import pe1_5b as B
    man = json.load(open(os.path.join(RES, "run_manifest.json")))
    L = perf_list()
    assert [x["id"] for x in L] == [x["id"] for x in man["list"]], "the list differs from the recorded one"
    if part:      # an added part: its runs only; the rows of the parts that ran before are kept as they are
        old = [r for r in csv.DictReader(open(os.path.join(RES, "perf.csv"))) if r["part"] != part]
        L = [x for x in L if x["part"] == part]
    rows = B.pool_map(perf_one, L, jobs)
    again = [i for i, r in enumerate(rows) if r.get("run") == "not run"]      # the first build of a hardware point can collide with another worker's: once more, alone, and counted
    for i in again:
        rows[i] = dict(perf_one(L[i]), repeated_alone_after_a_harness_failure=True)
    if part:
        rows = old + rows
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    os.makedirs(RES, exist_ok=True)
    with open(os.path.join(RES, "perf.csv"), "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=keys); wr.writeheader(); wr.writerows(rows)
    ran = [r for r in rows if r.get("run") == "run"]
    for r in ran:
        r["passed"] = str(r["passed"]) == "True"
    print(f"XD6: {len(rows)} listed, {len(ran)} run, {sum(1 for r in ran if r['passed'])} pass, {sum(1 for r in rows if r.get('run') == 'not applicable')} not applicable, {len(again)} repeated alone")
    for r in ran:
        if not r["passed"]:
            print("  FAIL", r["id"], str(r.get("errors"))[:200])
    return 0 if all(r["passed"] for r in ran) else 1


# ---------------------------------------------------------------- XR4 (docs/70 section 2): the registered interfaces on the RTL workloads of XD6
def perf1_list():
    L = []
    for b in PERF_A:
        for e in PERF_EXT:
            for m in ("own_pr", "own_rc", "own_pr_rc"):
                L.append(dict(part="A", base=b, external=e, plan="stream arenas, 6 operand + 2 result", entries=8, cfg=STREAM8, mode=m))
    for b in ("kx64_result_heavy", "rv_i_layered_g8_m8"):
        L.append(dict(part="B", base=b, external=PERF_EXT[0], plan="stream arenas, 1 operand + 1 result", entries=2, cfg=SIZES[2], mode="own_pr_rc"))
    for b in ("h264_03_fresh", "h264_07_weight"):
        for m in ("own_pr", "own_rc", "own_pr_rc"):
            L.append(dict(part="H", base=b, external=PERF_EXT[0], plan="stream arenas, 6 operand + 2 result (held-out workload, short)", entries=8, cfg=STREAM8, mode=m))
    for x in L:
        x["id"] = f"{x['part']}__{x['base']}__{x['external'].replace(' ', '').replace(',', '')}__{x['entries']}__{x['mode']}"
    assert len({x["id"] for x in L}) == len(L) == 44
    return L


def perf1(jobs):
    import pe1_5b as B
    L = perf1_list(); os.makedirs(RES1, exist_ok=True)
    json.dump(dict(experiment="XR4", stage="PE-1.5d.1", listed_in="docs/70 section 2 (committed before execution)", runs=len(L), capacity=CAP, reference="the rows of results/pe1_5d/perf.csv with mode off and own (XD6), not run again", list=L),
              open(os.path.join(RES1, "run_manifest.json"), "w"), indent=1)
    have = {r["id"]: r for r in csv.DictReader(open(os.path.join(RES1, "perf.csv")))} if os.path.exists(os.path.join(RES1, "perf.csv")) else {}
    todo = [x for x in L if have.get(x["id"], {}).get("run") != "run"]      # a run that executed is not run again; one that did not (a build that failed to configure) is
    new = dict(zip([x["id"] for x in todo], B.pool_map(perf_one, todo, jobs)))
    again = [x for x in todo if new[x["id"]].get("run") == "not run"]
    for x in again:
        new[x["id"]] = dict(perf_one(x), repeated_alone_after_a_harness_failure=True)
    rows = [new.get(x["id"]) or have[x["id"]] for x in L]
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(os.path.join(RES1, "perf.csv"), "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=keys); wr.writeheader(); wr.writerows(rows)
    ran = [r for r in rows if r.get("run") == "run"]
    for r in ran:
        r["passed"] = str(r["passed"]) == "True"
    print(f"XR4: {len(rows)} listed, {len(ran)} run, {sum(1 for r in ran if r['passed'])} pass, {len(again)} repeated alone")
    for r in ran:
        if not r["passed"]:
            print("  FAIL", r["id"], str(r.get("errors"))[:200])
    return 0 if all(r["passed"] for r in ran) and len(ran) == len(rows) else 1


def try_one(a):
    base, cap, ext = a[0], a[1], a[2]
    cfg = dict(operand_arenas=int(a[3]), operand_tiles=int(a[4]), result_arenas=int(a[5]), result_readouts=int(a[6]))
    for mode in a[7:]:
        path, w, plan = arena_workload(base, cap, ext, cfg, mode, 8)
        print(mode, rtl_run(path, w))
    return 0


def main():
    a = sys.argv[1:]
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 8
    if a and a[0] == "off":
        return off(jobs)
    if a and a[0] == "perf1":
        return perf1(jobs)
    if a and a[0] == "off":
        pass
    if a and a[0] == "perf-manifest":
        return perf_manifest()
    if a and a[0] == "perf":
        return perf(jobs, a[a.index("--part") + 1] if "--part" in a else None)
    if a and a[0] == "try":
        return try_one(a[1:])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
