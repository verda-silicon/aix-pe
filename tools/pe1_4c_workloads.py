#!/usr/bin/env python3
"""The workloads of PE-1.4 on the CLOSED path (PE-1.4 closure, docs/37; plan sections 6, 16): results beside the original ones, replacing none.

    python3 tools/pe1_4c_workloads.py [reduced] [target] [target_added] [heldout] [--jobs N] [--subset N]

For every experiment of the PE-1.4 stages that ran on the RTL L1 (tools/pe1_4_dse.py, lists unchanged): the same base, the same L1 hardware point,
the same options, with `L1CV = 2` and `DMAC = 1` (pipelined request generation, `DIOQ = 2`): the harness submits descriptors only; rtl/dma/l0_dma_in.v
issues the L1 read requests. The original row is read from results/pe1_4/<stage>.csv (not run again) and the closed row is written beside it to
results/pe1_4_closure/workloads.csv. The list is written to results/pe1_4_closure/workloads_manifest.json before anything runs.
Address windows (decision D6) replace the static half-capacity rule of the PE-1.4 tools: with traffic on port 1 the PE's port has the lower half and
port 1 the upper half, as configured windows; without it the PE's port has the whole capacity. So the one target run PE-1.4 could not derive is run here.
"""
import csv, json, os, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import pe1_4_dse as S, pe1_3_dse as D, pe1_4_wl as W4, ingress_dse as ID, workload as WL, pe_run as P  # noqa: E402

RES = os.path.join(ROOT, "results", "pe1_4_closure")
V3 = dict(L1CV=2, DMAC=1, DIDQ=4, DIOQ=2)
ORG = 0      # --org N: the same runs with the alternative organisation N of the L1 channels (docs/43), written to workloads_org<N>.csv beside the reference runs and compared with them


def closed(x):
    """the experiment on the closed path: an id of its own, the closure's parameters, windows"""
    k = dict(x["kw"]); hw = dict(k.get("hw", {}), **V3)
    if ORG:
        hw["L1ORG"] = ORG
    return dict(x, id=x["id"] + "_closed" + (f"_org{ORG}" if ORG else ""), original=x["id"], kw=dict(k, hw=hw))


def derive(x):
    k = dict(x["kw"])
    hw = dict(S.L1C, **{**S.HPOINTS, **S.ADDED_HP}[x["hardware"]]); hw.update(k.pop("hw", {}))
    opts = dict(k.pop("opts", {}))
    base = WL.load(ID.base_path(x["base"])); WB = base["hardware"]["L0WB"]
    capw = hw["L1NB"] * hw["L1DEPTH"]
    if opts.get("l1s"):      # port 1 in use: two disjoint windows, the lower half for the PE and the upper half for port 1
        opts.update(l1sbase=capw // 2 * WB, l1sspan=min(capw // 2, 4096), l1whi=capw // 2, l1swlo=capw // 2)
    p = D.derive(x["base"], x["id"], hw=hw, opts=opts, out=os.path.join(S.WORK, "workloads_closed"), novector=False, **k)
    w = WL.load(p)
    win = (capw // 2 if opts.get("l1s") else capw) * WB
    assert S.footprint(w) <= win, f"{x['id']}: the workload uses {S.footprint(w)} bytes of L1; the window of the PE's port is {win}"
    return p


def main():
    global ORG
    a = sys.argv[1:]
    ORG = int(a[a.index("--org") + 1]) if "--org" in a else 0
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 4
    sub = int(a[a.index("--subset") + 1]) if "--subset" in a else None
    stages = [s for s in a if s in ("reduced", "target", "target_added", "heldout")] or ["reduced", "target", "target_added", "heldout"]
    os.makedirs(RES, exist_ok=True)
    L = []
    for st in stages:
        ex = [x for x in S.experiments(st) if x["hardware"] != S.MODEL]
        L += [closed(x) for x in (ex[:sub] if sub else ex)]
    man = os.path.join(RES, "workloads_manifest.json")
    prev = json.load(open(man)) if os.path.exists(man) else {}
    prev.update({st: [x["id"] for x in L if x["stage"] == st] for st in stages})
    if not ORG:
        json.dump(dict(prev, note="closed-path runs of the PE-1.4 experiment lists (tools/pe1_4c_workloads.py); written before the runs", parameters=V3), open(man, "w"), indent=1)
    orig = {}
    for st in stages:
        f = os.path.join(ROOT, "results", "pe1_4", f"{st}.csv")
        if os.path.exists(f):
            orig.update({r["id"]: r for r in csv.DictReader(open(f))})
    t0 = time.time()
    for b in sorted({x["base"] for x in L}):
        try:
            W4.prepare(b) if b in S.SPECS else ID.base_path(b)
        except Exception as e:
            print("   base", b, "could not be prepared:", str(e)[-300:])
    paths = {}
    for x in L:
        try:
            paths[x["id"]] = derive(x)
        except Exception as e:
            paths[x["id"]] = None; print("   derive", x["id"], str(e)[-200:])
    seen = set()
    for x in L:
        if paths[x["id"]]:
            cfg = P.config_for(WL.load(paths[x["id"]])["hardware"])
            if cfg not in seen:
                seen.add(cfg); P.build_cpp(cfg)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(jobs) as exe:
        rows = list(exe.map(lambda x: S.one(x, paths[x["id"]]) if paths[x["id"]] else dict(id=x["id"], passed=False, errors="could not be derived"), L))
    out = []
    keep = ("matrix_utilisation", "operand_reuse", "dma_in_descriptors", "dma_in_words_per_descriptor", "dma_in_words_per_cycle", "dma_out_words_per_cycle", "link_in_utilisation", "tile_wait_for_dma_cycles", "tile_wait_for_read_out_cycles",
            "l1_read_outstanding_max", "l1_write_outstanding_max", "l1_read_store_max", "l1_receive_fifo_max", "system_port_words_read", "system_port_errors", "l1_reference_wrong", "l0_reference_wrong", "proto_violations", "errors")
    for x, r in zip(L, rows):
        o = orig.get(x["original"], {})
        oc = int(o["total_cycles"]) if o.get("total_cycles") not in (None, "") else None
        cc = r.get("total_cycles")
        out.append(dict(id=x["id"], original_id=x["original"], stage=x["stage"], experiment=x["experiment"], base=x["base"], hardware=x["hardware"], array=r.get("array"), original_passed=o.get("passed", "not in the record"), original_total_cycles=oc,
                        closed_passed=bool(r.get("passed")), closed_total_cycles=cc, closed_over_original=(round(cc / oc, 4) if oc and cc else None), **{k: r.get(k) for k in keep}))
    ref = {r["original_id"]: r for r in csv.DictReader(open(os.path.join(RES, "workloads.csv")))} if ORG else {}
    for r in out:
        if ORG:
            rc = ref.get(r["original_id"], {}).get("closed_total_cycles")
            r.update(organisation=ORG, reference_total_cycles=int(rc) if rc else None, alternative_over_reference=(round(r["closed_total_cycles"] / int(rc), 4) if rc and r["closed_total_cycles"] else None))
    f = os.path.join(RES, f"workloads_org{ORG}.csv" if ORG else "workloads.csv")
    old = [r for r in csv.DictReader(open(f))] if os.path.exists(f) else []
    old = [r for r in old if r["stage"] not in stages]
    with open(f, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]), lineterminator="\n"); w.writeheader(); w.writerows(old + out)
    ok = sum(1 for r in out if r["closed_passed"])
    rat = [r["closed_over_original"] for r in out if r["closed_over_original"]]
    if ORG:
        import math
        ar = [r["alternative_over_reference"] for r in out if r["alternative_over_reference"]]
        if ar:
            print(f"organisation {ORG} against the reference organisation, {len(ar)} runs: total cycles {min(ar):.4f} to {max(ar):.4f}, geometric mean {math.exp(sum(math.log(v) for v in ar) / len(ar)):.4f}")
    print(f"closed path, stages {stages}: {len(out)} runs on {len(seen)} hardware points, {ok} pass, in {time.time() - t0:.0f} s; total cycles against the original runs: {min(rat):.4f} to {max(rat):.4f}" if rat else f"{len(out)} runs, {ok} pass")
    for r in out:
        if not r["closed_passed"]:
            print("   FAIL", r["id"], str(r.get("errors"))[:200])
    return 0 if ok == len(out) else 1


if __name__ == "__main__":
    sys.exit(main())
