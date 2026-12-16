#!/usr/bin/env python3
"""PE-1.5 stage e (docs/72): the system-side agent, urgency, shared credits on the RTL; the scheduling model beside it. Results in results/pe1_5e/.

    python3 tools/pe1_5e.py manifest               the run lists of XE5, XE1 and XE3 / XE4, written BEFORE their runs      -> run_manifest.json
    python3 tools/pe1_5e.py run XE5|XE1|XE3 [--jobs N]      RTL (C++ harness), 64 x 64, 512 KiB                             -> <list>.csv
    python3 tools/pe1_5e.py model                  the scheduling model on the runs of XE5 and XE3 (MODEL)                  -> model.csv

The interface configuration is the PROVISIONAL one the refinement PE-1.5d.1 selected (docs/71): registered control operations, combinational permission
check. A run that has executed is not run again; one that did not execute (a build that failed to configure) is.
"""
import csv, json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
RES = os.path.join(ROOT, "results", "pe1_5e")
WL = ["rv_i_layered_g8_m8", "rv_iii_layered_g72_m4", "kx64_stream", "kx64_result_heavy"]
STEADY, GATED, S64 = "256 steady", "256, half of every 4,096", "64 steady"
BASE = dict(hw=dict(L1CFGV=1, L1OWN=1, L1OWNRC=1, SYSA=1, SACR=4, SACRM=1), opt=dict(xlat=0, xshared=0), ext=STEADY)
ARENA = dict(operand_arenas=6, operand_tiles=2, result_arenas=2, result_readouts=4)
CAP = "512 KiB"


def cfgs_xe5():
    C = {"ideal": dict(hw=dict(L1CFGV=1, L1OWN=1, L1OWNRC=1), opt={}, ext=STEADY, what="reference: the harness's ideal agent (stage d), the same plan and hardware"), "base": dict(BASE, what="the RTL agent: latency 0, 4 credits shared, 256 bytes per cycle steady, split link")}
    for l in (16, 64, 256):
        C[f"latency_{l}"] = dict(BASE, opt=dict(xlat=l, xshared=0), what=f"external request latency {l} cycles")
    for c in (1, 2, 8):
        C[f"credits_{c}"] = dict(BASE, hw=dict(BASE["hw"], SACR=c), what=f"credit limit {c}")
    C["shared_link_256"] = dict(BASE, opt=dict(xlat=0, xshared=1), what="one link for both directions, 256 bytes per cycle")
    C["shared_link_64"] = dict(BASE, opt=dict(xlat=0, xshared=1), ext=S64, what="one link for both directions, 64 bytes per cycle")
    C["split_link_64"] = dict(BASE, ext=S64, what="split link, 64 bytes per cycle per direction")
    C["gated"] = dict(BASE, ext=GATED, what="external availability: half of every 4,096 cycles")
    return C


URG = {"round_robin": (dict(L1POL=1), {}, "reference: round robin"), "static_levels": (dict(L1POL=4), dict(l1pr=0, l1pw=0, l1spr=3, l1spw=3), "reference: R4 with static levels (the PE urgent, the system port last)"),
       "retirement_aware": (dict(L1POL=4, L1URG=1), {}, "candidate: a port is urgent while an entry is RETIRING with a request of that port outstanding on it"),
       "inverted": (dict(L1POL=4, L1URG=2), {}, "wrong on purpose: urgent exactly when it has no such request"), "random": (dict(L1POL=4, L1URG=3), {}, "wrong on purpose: random hints")}
CRED = {"fixed": 0, "shared": 1, "shared_with_reserve": 2}
TRAFFIC = {"symmetric": "kx64_stream", "IN-heavy": "rv_iii_layered_g72_m4", "OUT-heavy": "kx64_result_heavy"}


def lists():
    L = dict(XE5=[], XE1=[], XE3=[], XE3B=[])
    for name, c in cfgs_xe5().items():
        for b in WL:
            L["XE5"].append(dict(id=f"XE5__{b}__{name}", list="XE5", base=b, config=name, what=c["what"], hw=c["hw"], opt=c["opt"], ext=c["ext"]))
    for name, (hw, opt, what) in URG.items():
        for b in WL:
            for e in (STEADY, GATED):
                L["XE1"].append(dict(id=f"XE1__{b}__{name}__{'gated' if e == GATED else 'steady'}", list="XE1", base=b, config=name, what=what, hw=dict(BASE["hw"], L1TP=0, **hw), opt=dict(BASE["opt"], **opt), ext=e))
    for mode, crm in CRED.items():
        for tr, b in TRAFFIC.items():
            for cr in (2, 4):
                L["XE3"].append(dict(id=f"XE3__{tr}__{mode}__{cr}", list="XE3", base=b, config=f"{mode}, {cr} credits", what=f"credit mode {mode}, {cr} credits, {tr} traffic; external request latency 64 so that the credits bind",
                                     hw=dict(BASE["hw"], SACR=cr, SACRM=crm), opt=dict(xlat=64, xshared=0), ext=STEADY, traffic=tr))
    # XE3B: ADDITIONAL, recorded after XE3 ran and before its own runs (docs/72 section 7 rule). Why: in XE3 the in-flight limits (2 per direction) make 4 credits
    # never bind, and with 2 credits FIXED and SHARED WITH A RESERVE are the same split (1 + 1), so XE3 cannot tell those two apart. 3 credits and 4 in flight per
    # direction is the smallest point at which the three modes differ (fixed 1 + 2; reserve at most 2 for a direction while the other holds none; shared 3).
    for mode, crm in CRED.items():
        for tr, b in TRAFFIC.items():
            L["XE3B"].append(dict(id=f"XE3B__{tr}__{mode}__3", list="XE3B", base=b, config=f"{mode}, 3 credits, 4 in flight", what=f"ADDITIONAL: credit mode {mode}, 3 credits, 4 in flight per direction, {tr} traffic; external request latency 64",
                                  hw=dict(BASE["hw"], SACR=3, SACRM=crm, SAFW=4, SAFR=4), opt=dict(xlat=64, xshared=0), ext=STEADY, traffic=tr))
    assert len(L["XE5"]) == 48 and len(L["XE1"]) == 40 and len(L["XE3"]) == 18 and len(L["XE3B"]) == 9
    return L


def manifest():
    import pe1_5b as B
    L = lists(); os.makedirs(RES, exist_ok=True)
    json.dump(dict(stage="PE-1.5e", plan="docs/72", evidence="RTL-SIMULATED (C++ harness pe_sim), 64 x 64; the software and the external service model are simulation only; the agent is RTL",
                   recorded="before the first run of each list", cap="150 RTL workload runs at 64 x 64", runs=sum(len(v) for v in L.values()), capacity=CAP, arena_plan=ARENA,
                   provisional_interface_configuration=dict(L1OWNPR=0, L1OWNRC=1, selected_by="docs/70 section 2 on the evidence of docs/71; not the product default"),
                   notes=dict(XE1="single-port (1RW) banks, where the L1's bank arbiter decides between the ports' channels; with 1R1W banks reads and writes of the two ports rarely meet",
                              XE3="external request latency 64 cycles: with latency 0 an external request is outstanding for a few cycles and a credit limit of 2 or 4 never binds",
                              XE3B="ADDITIONAL experiment, 9 runs, recorded after XE3 ran and before its own runs: 3 credits with 4 in flight per direction, the smallest point at which the three credit modes differ (in XE3, 4 credits never bind behind 2 in flight per direction, and at 2 credits FIXED and the RESERVE are the same split)"),
                   sources_git_head=B.git_head(), lists=L), open(os.path.join(RES, "run_manifest.json"), "w"), indent=1)
    print("stage e:", {k: len(v) for k, v in L.items()}, "runs listed")
    return 0


def workload(x):
    import pe1_5d as D, workload as W
    path, w, plan = D.arena_workload(x["base"], CAP, x["ext"], ARENA, "own", 8, tag="__e")
    w["id"] = x["id"]; w["hardware"].update(L1OWNR=8, **x["hw"]); w["sim"]["options"].update(x["opt"])
    p = os.path.join(os.path.dirname(path), x["id"] + ".json"); W.save(w, p)
    return p, w, plan


def one(x):
    import pe1_4_dse as S, pe_run as P, pe1_5b as B  # noqa: F401
    try:
        p, w, plan = workload(x)
        P.build_cpp(P.config_for(w["hardware"]))
        r = S.run(p, outdir=os.path.join(os.path.dirname(os.path.dirname(p)), "runs_e", x["id"]))
    except Exception as ex:
        return dict(id=x["id"], list=x["list"], base=x["base"], config=x["config"], external=x["ext"], run="not run", errors=str(ex)[-300:])
    l1s, c, bd = r["_l1s"], r["_cnt"], r["_bd"]
    return dict(id=x["id"], list=x["list"], base=x["base"], config=x["config"], external=x["ext"], traffic=x.get("traffic", ""), run="run", passed=bool(r["passed"]), cycles=r["total_cycles"], errors=r["errors"],
                l0_reference_wrong=r.get("l0_reference_wrong"), l1_reference_wrong=r.get("l1_reference_wrong"), proto_violations=r["proto_violations"], drain_bytes_wrong=l1s.get("xs_drain_bytes_wrong"),
                wait_dma=(c.get("wait_dma_cycles_p0", 0) or 0) + (c.get("wait_dma_cycles_p1", 0) or 0), wait_read_out=bd.get("tile_wait_read_out_p0", 0) + bd.get("tile_wait_read_out_p1", 0),
                **{k: v for k, v in l1s.items() if k.startswith(("own_", "sa_", "p0_", "p1_")) or k in ("xs_last_done_cycle", "bank_reads", "bank_writes")})


def run(name, jobs):
    import pe1_5b as B
    man = json.load(open(os.path.join(RES, "run_manifest.json")))
    if name == "XE1" and "L1URG" not in open(os.path.join(ROOT, "rtl", "matrix_subsystem_top.sv")).read():
        sys.exit("XE1 needs the urgency hint, which stage f removed from the RTL (docs/76 section 3). Its implementation and these runs are reproducible at commit d9e4d31: git checkout d9e4d31")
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
            print("  ", r["id"], r.get("run"), str(r.get("errors"))[:200])
    return 0 if len(ran) == len(rows) and all(str(r["passed"]) == "True" for r in ran) else 1


def model():
    """the scheduling model (frozen, with the extension model/cycle/sched_e.py) on every run of XE5 and XE3 that has an RTL result"""
    import pe1_5b as B, pe1_5c as C
    from model.cycle import sched_e as SE
    rows = []
    for name in ("XE5", "XE3", "XE3B"):
        rtl = {r["id"]: r for r in csv.DictReader(open(os.path.join(RES, name.lower() + ".csv")))}
        for x in lists()[name]:
            r = rtl[x["id"]]
            if r.get("run") != "run":
                continue
            p, w, plan = workload(x)
            m = SE.cycles(w, x["hw"], x["opt"], C.EXT[x["ext"]], B.KL)
            fit = x["id"] == "XE5__rv_i_layered_g8_m8__base"
            rows.append(dict(id=x["id"], list=name, base=x["base"], config=x["config"], external=x["ext"], rtl_cycles=int(r["cycles"]), model_cycles=m["total_cycles"] if m["finished"] else "", finished=m["finished"],
                             error=round(m["total_cycles"] / int(r["cycles"]) - 1, 5) if m["finished"] else "", role="FIT (the one constant AGENT_ISSUE)" if fit else "validation"))
    with open(os.path.join(RES, "model.csv"), "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0])); wr.writeheader(); wr.writerows(rows)
    v = [abs(r["error"]) for r in rows if r["error"] != "" and r["role"] == "validation"]
    print(f"model: {len(rows)} runs; validation runs {len(v)}: mean absolute error {sum(v) / len(v) * 100:.2f} %, largest {max(v) * 100:.1f} %, above 10 %: {sum(1 for e in v if e > 0.1)}")
    cf = {}
    for r in rows:
        if r["error"] != "":
            cf.setdefault((r["list"], r["config"]), []).append(r["error"])
    for k, e in cf.items():
        print("  ", k, " ".join(f"{x * 100:+.1f}%" for x in e))
    return 0


def main():
    a = sys.argv[1:]
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 6
    if a and a[0] == "manifest":
        return manifest()
    if a and a[0] == "model":
        return model()
    if a and a[0] == "run":
        return run(a[1], jobs)
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main())
