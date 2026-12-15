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
    save("off.json", out)
    print({k: v for k, v in out["sets"].items()}, "differences:", len(bad))
    for b in bad[:5]:
        print("  ", b)
    return 1 if bad else 0


MODES = {      # name -> (hardware parameters on top of the closed path, what)
    "off": ({}, "mechanisms off: the subsystem of the tag"),
    "cfgv": (dict(L1CFGV=1), "validated configuration only"),
    "own": (dict(L1CFGV=1, L1OWN=1), "validated configuration and region ownership; the read-out engine and guard are the variants B"),
    "own_byp": (dict(L1CFGV=1, L1OWN=1, DOBYP=1), "as own, a descriptor authorized while the read stage is free starts in that cycle"),
}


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
    if a and a[0] == "try":
        return try_one(a[1:])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
