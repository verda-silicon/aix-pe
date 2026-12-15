#!/usr/bin/env python3
"""PE-1.5c: capacity-aware residency and scheduling experiments (docs/49 stage c; docs/56 section 5; AC-56 to AC-59). Results in results/pe1_5c/.

    python3 tools/pe1_5c.py manifest            every list of the stage, written BEFORE its runs                              -> run_manifest.json
    python3 tools/pe1_5c.py xc1                 the new planner beside the imported one and beside the closure's plans (VC1)   -> xc1.json
    python3 tools/pe1_5c.py xc0                 live working sets and actual residency (VC5)                                   -> xc0.csv
    python3 tools/pe1_5c.py xc23                capacity x policy x external interface on the revisit workloads (MODEL)        -> xc23.csv
    python3 tools/pe1_5c.py xc4 [--jobs N]      plans executed on the RTL with the whole L1 simulated (RV-held)                -> xc4.csv
    python3 tools/pe1_5c.py xc5                 architecture sensitivity (MODEL): capacity knee, bandwidth, outstanding, stores -> xc5.csv
    python3 tools/pe1_5c.py summary             knee, Pareto, policy comparison, model against RTL                              -> summary.json

A plan is made by model/planner/plan.py, checked by model/planner/legality.py (every plan of every run), and executed by the scheduling model
(model/cycle/sched.py) and, in xc4, by the RTL harness. Policies are software scheduling; nothing here is hardware protection.
`belady` is the eviction rule that knows the future: an analytical upper-bound reference, not an implementable scheduler.
The 256 KiB capacity is a MODEL-ONLY exploratory point and is reported apart (docs/56 section 5.3); no RTL run uses it.
"""
import csv, hashlib, json, math, os, subprocess, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import pe1_4_dse as S, pe1_3_dse as D, pe1_4c_dse as E, ingress_dse as ID, workload as WL, pe_run as P, pe1_5_wl as W5, pe1_5b as B  # noqa: E402
from model.config import PEConfig, WorkloadView  # noqa: E402
from model.cycle import sched as SC  # noqa: E402
from model.planner import plan as PL, legality as LG  # noqa: E402
from model.analytical import traffic as TF  # noqa: E402

RES = os.path.join(ROOT, "results", "pe1_5c")
WORK = os.path.join(P.BUILD, "pe1_5")
V3, KL = B.V3, B.KL
CAPS = {"256 KiB (model only)": 512, "512 KiB": 1024, "1 MiB": 2048, "2 MiB": 4096}      # words per bank; eight banks of 64-byte words
RTL_CAPS = ["512 KiB", "1 MiB", "2 MiB"]
POL = {      # name -> (policy, what, class of docs/56 section 5.2)
    "static": ({}, "static scheduling: the closure's rings, a quarter of the L1 for results, eager drain", "static scheduling"),
    "fit": (dict(result_region="fit"), "capacity-aware scheduling: rings, the result region sized to what the drain needs", "capacity-aware scheduling"),
    "fifo": (dict(alloc="cache", reuse=True, evict="fifo", result_region="fit"), "reuse-aware residency, first-in-first-out eviction", "reuse-aware residency; eviction and re-fetch"),
    "lru": (dict(alloc="cache", reuse=True, evict="lru", result_region="fit"), "reuse-aware residency, least-recently-used eviction", "reuse-aware residency; eviction and re-fetch"),
    "belady": (dict(alloc="cache", reuse=True, evict="belady", result_region="fit"), "reuse-aware residency, farthest next use (FUTURE KNOWLEDGE: an upper-bound reference, not implementable)", "bound"),
    "lru_demand": (dict(alloc="cache", reuse=True, evict="lru", result_region="fit", ahead=1), "as lru, a block fetched only when the one before it has been read (no prefetch)", "prefetch (off)"),
    "lru_double": (dict(alloc="cache", reuse=True, evict="lru", result_region="fit", ahead=2), "as lru, refill-ahead 2 blocks (double buffering)", "double buffering"),
    "lru_ahead4": (dict(alloc="cache", reuse=True, evict="lru", result_region="fit", ahead=4), "as lru, refill-ahead 4 blocks (prefetch)", "prefetch"),
    "static_double": (dict(ahead=2), "static rings with refill-ahead 2 blocks (double buffering)", "double buffering")}
# ADDED AFTER THE FIRST RESULTS (not in the list committed before the runs; reported apart as list xc6, MODEL only, no RTL run): the RTL runs of xc4 showed the
# reuse-aware policies SLOWER than static scheduling on the gated interface at every capacity. They differ from `static` in two things at once: reuse, and a
# result region fitted to the minimum. These two policies separate the two.
POL_ADDED = {
    "lru_quarter": (dict(alloc="cache", reuse=True, evict="lru", result_region="quarter"), "reuse-aware residency (lru) with the closure's result region of a quarter of the L1", "reuse-aware residency; added after the first results"),
    "belady_quarter": (dict(alloc="cache", reuse=True, evict="belady", result_region="quarter"), "as lru_quarter with the farthest-next-use rule (FUTURE KNOWLEDGE: a bound)", "bound; added after the first results")}
EXT = {"256 steady": dict(width=4), "128 steady": dict(width=2), "64 steady": dict(width=1), "256, half of every 4,096": dict(width=4, on=2048, period=4096), "64 steady, request latency 256": dict(width=1, latency=256)}
XC23_EXT = ["256 steady", "64 steady", "256, half of every 4,096", "64 steady, request latency 256"]
XC4 = dict(policies=["static", "lru"], ext="64 steady", second_ext="256, half of every 4,096", second_workloads=["rvh_ii_layered_g40_m8", "rvh_iii_grouped_g80_m8"])


def spec(exp, base, cap, pol, ext, hw=None, tag=""):
    hw = hw or {}
    hid = "_".join(f"{a}{v}" for a, v in sorted(hw.items()))
    eid = ext.replace(" ", "").replace(",", "").replace("/", "")
    return dict(experiment=exp, id=f"{exp}__{base}__{CAPS[cap]}__{pol}__{eid}" + (f"__{hid}" if hid else "") + tag, base=base, capacity=cap, policy=pol, external=ext, hw=hw)


def lists():
    rv = W5.specs("RV"); held = [n for n, s in rv.items() if s["set"] == "RV-held"]
    L = dict(xc23=[], xc4=[], xc5=[], xc0=[])
    for b in rv:
        for cap in RTL_CAPS:
            for pol in POL:
                for ext in XC23_EXT:
                    L["xc23"].append(spec("xc23", b, cap, pol, ext))
    for b in held:
        for cap in RTL_CAPS:
            for pol in XC4["policies"]:
                L["xc4"].append(spec("xc4", b, cap, pol, XC4["ext"]))
    for b in XC4["second_workloads"]:
        for cap in RTL_CAPS:
            for pol in XC4["policies"]:
                L["xc4"].append(spec("xc4", b, cap, pol, XC4["second_ext"]))
    sens = ["rv_i_grouped_g12_m4", "rv_ii_layered_g36_m4", "rv_ii_grouped_g44_m8", "rv_iii_layered_g72_m4", "rvh_ii_grouped_g40_m4", "rvh_iii_layered_g88_m8"]
    for b in sens:      # capacity (with the model-only point) x policy x external interface
        for cap in CAPS:
            for pol in ("static", "lru", "belady"):
                for ext in ("256 steady", "128 steady", "64 steady", "256, half of every 4,096"):
                    L["xc5"].append(spec("xc5", b, cap, pol, ext, tag="__cap"))
        for q in (1, 2, 4):      # outstanding requests x stores, at 512 KiB, lru, 128 steady
            for st in (4, 8, 16):
                L["xc5"].append(spec("xc5", b, "512 KiB", "lru", "128 steady", hw=dict(L1RQ=q, L1WQ=q, DIOQ=min(q, 2), L1RB=st, L1WF=st), tag="__q"))
        for wn, hw in B.XWIDTH.items():      # DMA widths x capacity
            for cap in RTL_CAPS:
                if hw:
                    L["xc5"].append(spec("xc5", b, cap, "lru", "128 steady", hw=hw, tag="__w"))
        for hw in (dict(L1TP=0), dict(L1NB=4, L1DEPTH_scale=2)):      # bank organisation at 512 KiB: single-port banks; four banks of twice the depth
            L["xc5"].append(spec("xc5", b, "512 KiB", "lru", "128 steady", hw=hw, tag="__b"))
    L["xc6"] = []
    for b in rv:
        for cap in RTL_CAPS:
            for pol in POL_ADDED:
                for ext in XC23_EXT:
                    L["xc6"].append(spec("xc6", b, cap, pol, ext))
    for b in sens:
        for pol in POL_ADDED:
            for ext in ("256 steady", "128 steady", "64 steady", "256, half of every 4,096"):
                L["xc6"].append(spec("xc6", b, "256 KiB (model only)", pol, ext, tag="__cap"))
                if ext == "128 steady":
                    for cap in RTL_CAPS:
                        L["xc6"].append(spec("xc6", b, cap, pol, ext, tag="__cap"))
    for b in list(rv) + B.KBASES:
        L["xc0"].append(spec("xc0", b, "512 KiB", "static", "256 steady"))
        if b in rv:
            L["xc0"].append(spec("xc0", b, "512 KiB", "lru", "256 steady"))
    return L


def build(x):
    """-> (workload with the plan, plan) of a run; PlanError if it cannot be planned"""
    W5.register()
    for n, s in E.CSPECS.items():
        ID.BASES.setdefault(n, (E.WC.SUITE, n, {}, s["what"]))
    extra = dict(x["hw"]); scale = extra.pop("L1DEPTH_scale", 1)
    hw = dict(S.L1C, **V3); hw.update(L1DEPTH=CAPS[x["capacity"]] * scale); hw.update(extra)
    tag = "_".join(f"{a}{v}" for a, v in sorted(extra.items())) or "c"
    (W5.prepare if x["base"] in W5.specs() else E.prepare_base)(x["base"])
    flat = D.derive(x["base"], f"{x['base']}__flat_{hw['L1NB']}x{hw['L1DEPTH']}_{tag}", hw=hw, opts={}, out=os.path.join(WORK, "flat"), novector=False)
    w0 = WL.load(flat)
    plan = PL.make_plan(w0, {**POL, **POL_ADDED}[x["policy"]][0])
    e = EXT[x["external"]]
    w = PL.apply(w0, plan, dict(words_per_cycle=e["width"], on=e.get("on", 0), period=e.get("period", 0), name=x["external"]), name=x["id"])
    return w, plan


def metrics(x, w, plan, r, lg, res=None):
    cfg = PEConfig.from_workload(w); tr = TF.traffic(w); tb = tr["total_bytes"]; st = plan["statistics"]; wc = r["wait_by_class"]; l1 = r["l1"]
    capw = cfg.l1_words
    row = dict(experiment=x["experiment"], id=x["id"], base=x["base"], set=W5.specs().get(x["base"], {}).get("set", "CAL"), working_set_class=W5.specs().get(x["base"], {}).get("working_set_class", ""), capacity=x["capacity"], l1_bytes=cfg.l1_bytes,
               policy=x["policy"], external=x["external"], hardware=json.dumps(x["hw"], sort_keys=True) if x["hw"] else "", plan_legal=lg["legal"], plan_safe=lg["safe"], refetches_without_cause=lg["refetches_without_cause"], model_cycles=r["total_cycles"], model_finished=r["finished"],
               useful_macs=r["useful_macs"], utilisation=round(r["matrix_utilisation"], 5), matrix_wait=r["matrix_wait_cycles"], **{"wait_" + k: v for k, v in wc.items()},
               bytes_external_to_l1=tb["external_to_l1"], bytes_l1_to_l0=tb["l1_to_l0"], bytes_l0_to_array=tb["l0_to_array"], bytes_array_to_l0=tb["array_to_l0"], bytes_l0_to_l1=tb["l0_to_l1"], bytes_l1_to_external=tb["l1_to_external"],
               l1_reuse=round(tr["reuse"]["l1_reuse"], 4), refills=st["refills"], cache_hits=st["hits"], evictions=st["evictions"], refetches=st["refetches"], evicted_before_reuse=st["evicted_before_reuse"], allocation_hole_words_max=st["hole_words_max"], operand_regions_max=st["operand_regions_max"], result_regions_max=st["result_regions_max"],
               operand_region_words=plan["operand_region_words"], result_region_words=plan["result_region_words"],
               capacity_pressure_wait=wc["l1_space"], live_words_max=r["live_words_max"], live_words_mean=round(r["live_words_mean"], 1), live_fraction_max=round(r["live_words_max"] / capw, 4),
               read_window_wait=l1["read_window_wait"][0], write_fifo_full=l1["write_fifo_full"][0], read_outstanding_max=l1["read_outstanding_max"][0], write_outstanding_max=l1["write_outstanding_max"][0],
               bank_wait_pe=l1["read_bank_wait"][0] + l1["write_bank_wait"][0], bank_wait_system=(l1["read_bank_wait"][1] + l1["write_bank_wait"][1]) if len(l1["read_bank_wait"]) > 1 else 0,
               system_last_done=r["system_last_done"], workload_sha256=WL.digest(w)[:16], config_digest=cfg.digest())
    if res:
        row.update(residency_mean_useful=res["mean_useful_bytes"], residency_mean_occupied=res["mean_occupied_bytes"], residency_peak_useful=res["peak_useful_bytes"], residency_peak_occupied=res["peak_occupied_bytes"],
                   **{"residency_mean_" + k: v for k, v in res["mean_bytes"].items()}, **{"at_peak_" + k: v for k, v in res["at_peak_useful"].items()})
    return row


def model_one(a):
    x, want_res = a
    try:
        w, plan = build(x)
    except (PL.PlanError, AssertionError) as e:
        return dict(experiment=x["experiment"], id=x["id"], base=x["base"], capacity=x["capacity"], policy=x["policy"], external=x["external"], not_applicable=str(e)[:160])
    try:
        lg = LG.check(w)
        e = EXT[x["external"]]
        ext = SC.Ext(width=e["width"], on=e.get("on", 0), period=e.get("period", 0), latency=e.get("latency", 0))
        r = SC.run(w, ext=ext, kl=KL, record=want_res)
        res = LG.residency(w, r["times"]) if want_res and r["finished"] else None
        row = metrics(x, w, plan, r, lg, res)
        q = lg["quantities"]      # the untimed quantities of VC5, for every run; the whole set (with the decomposition) where the residency is accounted too
        row.update({"q_" + k: (json.dumps(v) if isinstance(v, dict) else v) for k, v in q.items() if want_res or k in ("live_working_set_peak", "live_working_set_mean", "address_footprint_planned", "address_footprint_unique", "distinct_operand_bytes")})
        return row
    except Exception as ex:
        import traceback
        return dict(experiment=x["experiment"], id=x["id"], base=x["base"], capacity=x["capacity"], policy=x["policy"], external=x["external"], error=traceback.format_exc()[-300:])


def write(name, rows):
    os.makedirs(RES, exist_ok=True)
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(os.path.join(RES, name), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n", restval=""); w.writeheader(); w.writerows(rows)


def read(name):
    return list(csv.DictReader(open(os.path.join(RES, name))))


def prederive(L):
    """the flat workloads one after the other (they are shared files), before a pool starts"""
    seen = set()
    for x in L:
        k = (x["base"], x["capacity"], json.dumps(x["hw"], sort_keys=True))
        if k not in seen:
            seen.add(k)
            try:
                build(x)
            except Exception:
                pass


def manifest():
    L = lists()
    os.makedirs(RES, exist_ok=True)
    doc = dict(history="First written and committed at 97fef25 with the lists xc0, xc23, xc4, xc5, before any run. Rewritten ONCE, after xc0 and xc4 had run, to add the list xc6 (two policies, MODEL only), for the reason given in "
                       "tools/pe1_5c.py POL_ADDED. A first attempt of xc23 was stopped before it wrote a result; xc5 had not started. No list was changed; every list was then run on the final files.", policies_added_after_the_first_results={k: dict(policy={a: (list(b) if isinstance(b, tuple) else b) for a, b in v[0].items()}, what=v[1], kind=v[2]) for k, v in POL_ADDED.items()},
               note="The run lists of PE-1.5c (tools/pe1_5c.py lists()), written and committed before any of these runs. The workloads are those of results/pe1_5b/sets_manifest.json (RV-cal, RV-held) and set K of the closure. "
                    "xc4 is the only list that runs RTL: RV-held, three capacities, two policies, at most 72 runs (docs/51 XC4). The 256 KiB capacity appears in xc5 only and is a model-only exploratory point.",
               capacities={k: dict(words_per_bank=v, bytes=8 * v * 64) for k, v in CAPS.items()}, rtl_capacities=RTL_CAPS, policies={k: dict(policy={a: (list(b) if isinstance(b, tuple) else b) for a, b in v[0].items()}, what=v[1], kind=v[2]) for k, v in POL.items()},
               external_interfaces=EXT, xc4=XC4, lists={k: [dict(id=x["id"], base=x["base"], capacity=x["capacity"], policy=x["policy"], external=x["external"], hardware=x["hw"]) for x in v] for k, v in L.items()})
    json.dump(doc, open(os.path.join(RES, "run_manifest.json"), "w"), indent=1, sort_keys=True)
    print({k: len(v) for k, v in L.items()})
    return 0


def xc1():
    """VC1: the imported planner's files by hash; XC1: the new planner's static policy against the closure's plans, where no eviction decision is involved"""
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "migrate.py"), "check"], capture_output=True, text=True)
    st = subprocess.run(["git", "status", "--porcelain", "--", "legacy", "provenance", "results/pe1_4_closure", "results/pe1_4", "model/cycle/l1cyc.py", "model/cycle/trace.py"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    df = subprocess.run(["git", "diff", "--stat", "pe1_4-closure", "--", "legacy", "provenance", "model/cycle/l1cyc.py", "model/cycle/trace.py", "results/pe1_4_closure", "results/pe1_4", "rtl", "sim"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    import glob
    n = same = 0; diff = []
    for f in sorted(glob.glob(os.path.join(P.BUILD, "pe1_4c", "workloads", "e2*_kx*.json"))):
        wid = os.path.basename(f)[:-5]; flat = os.path.join(P.BUILD, "pe1_4c", "workloads_flat", wid + "_flat.json")
        if not os.path.exists(flat):
            continue
        w = WL.load(f); w0 = WL.load(flat); w0["hardware"] = w["hardware"]; o = w["sim"]["options"]
        x = PL.apply(w0, PL.make_plan(w0), dict(words_per_cycle=o["xsw"], on=o["xson"], period=o["xsper"]))
        ok = x["l1_system"] == w["l1_system"] and all(a.get("l1_phys") == b.get("l1_phys") and a.get("after_sys") == b.get("after_sys") for a, b in zip(x["dma"]["transfers"], w["dma"]["transfers"])) and \
            all(a["l1_phys"] == b["l1_phys"] and a["after_sys"] == b["after_sys"] for a, b in zip(x["egress"], w["egress"]))
        n += 1; same += ok
        if not ok:
            diff.append(wid)
    doc = dict(imported_files_check=dict(command="python3 tools/migrate.py check", exit_code=r.returncode, output=r.stdout.strip().splitlines()[-1:] if r.stdout.strip() else r.stderr.strip()[-200:]),
               historical_files_uncommitted_changes=st or "none", difference_to_tag_pe1_4_closure=df or "none (legacy/, provenance/, rtl/, sim/, model/cycle/l1cyc.py, model/cycle/trace.py and the historical result directories are identical to the tag)",
               static_policy_against_closure_plans=dict(what="model/planner/plan.py with the default (static ring) policy against tools/pe1_4c_dse.py capacity_plan() on every capacity workload of the closure (stages e2r and e2t)", plans=n, identical=same, different=diff),
               l0_plan="the L0 plan (slots, transfers, after_tile) is the imported planner's in every workload and is not re-planned; the new planner works on the L1 level above it")
    os.makedirs(RES, exist_ok=True)
    json.dump(doc, open(os.path.join(RES, "xc1.json"), "w"), indent=1)
    print(json.dumps(doc, indent=1)[:900])
    return 0 if r.returncode == 0 and n == same and not st else 1


def run_model(name, want_res=False):
    L = lists()[name]
    prederive(L)
    rows = B.pool_map(model_one, [(x, want_res) for x in L])
    write(name + ".csv", rows)
    ok = [r for r in rows if "model_cycles" in r]
    print(name, len(rows), "listed;", len(ok), "run;", sum(1 for r in rows if r.get("not_applicable")), "not applicable;", sum(1 for r in rows if r.get("error")), "errors;", sum(1 for r in ok if not r["plan_safe"]), "plans that break a safety rule;", sum(1 for r in ok if r["plan_safe"] and not r["plan_legal"]), "plans that break only C6 (a re-fetch without a cause);", sum(1 for r in ok if not r["model_finished"]), "unfinished")
    for r in rows:
        if r.get("error"):
            print("   ", r["id"], r["error"][-200:])
    return 0 if not any(r.get("error") for r in rows) and all(r["plan_safe"] and r["model_finished"] for r in ok) else 1


def rtl_one(x):
    try:
        w, plan = build(x)
    except (PL.PlanError, AssertionError) as e:
        return dict(experiment="xc4", id=x["id"], base=x["base"], capacity=x["capacity"], policy=x["policy"], external=x["external"], not_applicable=str(e)[:160])
    lg = LG.check(w)
    e = EXT[x["external"]]
    m = SC.run(w, ext=SC.Ext(width=e["width"], on=e.get("on", 0), period=e.get("period", 0)), kl=KL, record=True)
    row = metrics(x, w, plan, m, lg, LG.residency(w, m["times"]) if m["finished"] else None)
    row.update({"q_" + k: (json.dumps(v) if isinstance(v, dict) else v) for k, v in lg["quantities"].items()})
    path = os.path.join(WORK, "workloads", x["id"] + ".json"); os.makedirs(os.path.dirname(path), exist_ok=True); WL.save(w, path)
    try:
        P.build_cpp(P.config_for(w["hardware"]))
        r = S.run(path, outdir=os.path.join(WORK, "runs", x["id"]))
        l1s, c, bd = r["_l1s"], r["_cnt"], r["_bd"]
        row.update(rtl_passed=bool(r["passed"]), rtl_cycles=r["total_cycles"], rtl_errors=r["errors"], rtl_l0_reference_wrong=r.get("l0_reference_wrong"), rtl_l1_reference_wrong=r.get("l1_reference_wrong"), rtl_proto_violations=r["proto_violations"],
                   rtl_drain_bytes_wrong=l1s.get("xs_drain_bytes_wrong"), rtl_live_words_max=l1s.get("xs_live_words_max"), rtl_live_words_mean=(l1s.get("xs_live_words_mean_x1000", 0) or 0) / 1000.0, rtl_words_refilled=l1s.get("xs_words_written"), rtl_words_drained=l1s.get("xs_words_read"),
                   rtl_wait_dma=(c.get("wait_dma_cycles_p0", 0) or 0) + (c.get("wait_dma_cycles_p1", 0) or 0), rtl_wait_read_out=bd.get("tile_wait_read_out_p0", 0) + bd.get("tile_wait_read_out_p1", 0), rtl_dma_wait_refill=l1s.get("xs_dma_in_wait_refill_cycles"),
                   rtl_refill_wait_region=l1s.get("xs_refill_wait_ring_full_cycles"), model_error=round(m["total_cycles"] / r["total_cycles"] - 1, 5) if r["total_cycles"] else "")
    except Exception as ex:
        row.update(rtl_passed=False, rtl_errors=str(ex)[-300:])
    return row


def xc4(jobs):
    L = lists()["xc4"]
    assert len(L) <= 72
    prederive(L)
    from concurrent.futures import ThreadPoolExecutor
    t0 = time.time()
    with ThreadPoolExecutor(jobs) as ex:
        rows = list(ex.map(rtl_one, L))
    write("xc4.csv", rows)
    ran = [r for r in rows if "rtl_passed" in r]
    print(f"xc4: {len(rows)} listed, {len(ran)} run on the RTL, {sum(1 for r in ran if r['rtl_passed'])} pass, {sum(1 for r in ran if not r['plan_safe'])} plans that break a safety rule, {sum(1 for r in ran if r['plan_safe'] and not r['plan_legal'])} that break only C6, in {time.time() - t0:.0f} s")
    for r in ran:
        if not r["rtl_passed"]:
            print("   FAIL", r["id"], str(r.get("rtl_errors"))[:200])
    return 0 if all(r["rtl_passed"] and r["plan_safe"] for r in ran) and len(ran) == len(rows) else 1


def summary():
    gm = lambda v: math.exp(sum(math.log(a) for a in v) / len(v)) if v else None
    doc = dict(evidence="MODEL (xc23, xc5, xc0) and RTL-SIMULATED (xc4); a model number carries the model's error (docs/58)")
    R = [r for r in read("xc23.csv") if r.get("model_cycles")]
    I = lambda r, k: int(float(r[k]))
    key = lambda r: (r["base"], r["capacity"], r["external"])
    base = {key(r): I(r, "model_cycles") for r in R if r["policy"] == "static"}
    # ---- policies against static scheduling, per working-set class, capacity and external interface
    pol = {}
    for cls in ("i", "ii", "iii"):
        for cap in RTL_CAPS:
            for ext in XC23_EXT:
                q = [r for r in R if r["working_set_class"] == cls and r["capacity"] == cap and r["external"] == ext]
                pol[f"class {cls}; {cap}; {ext}"] = {p: dict(cycles_over_static=round(gm([I(r, "model_cycles") / base[key(r)] for r in q if r["policy"] == p]), 4), external_bytes_over_static=round(gm([I(r, "bytes_external_to_l1") / next(I(z, "bytes_external_to_l1") for z in q if z["policy"] == "static" and z["base"] == r["base"]) for r in q if r["policy"] == p]), 4),
                                                             refetches=sum(I(r, "refetches") for r in q if r["policy"] == p), hits=sum(I(r, "cache_hits") for r in q if r["policy"] == p), wait_l1_space=sum(I(r, "wait_l1_space") for r in q if r["policy"] == p)) for p in POL if any(r["policy"] == p for r in q)}
    doc["policies_against_static"] = pol
    # ---- capacity: 512 KiB -> 1 MiB -> 2 MiB per policy and external interface
    cap = {}
    for cls in ("i", "ii", "iii"):
        for ext in XC23_EXT:
            for p in ("static", "lru", "belady"):
                q = {c: {r["base"]: I(r, "model_cycles") for r in R if r["working_set_class"] == cls and r["external"] == ext and r["policy"] == p and r["capacity"] == c} for c in RTL_CAPS}
                if q["512 KiB"]:
                    cap[f"class {cls}; {ext}; {p}"] = {c: round(gm([q[c][b] / q["512 KiB"][b] for b in q[c] if b in q["512 KiB"]]), 4) for c in RTL_CAPS}
    doc["capacity_against_512KiB"] = cap
    doc["largest_gain_of_a_larger_l1"] = sorted(([k, v["2 MiB"]] for k, v in cap.items()), key=lambda a: a[1])[:8]
    # ---- xc4: model against RTL, and the direction of every difference
    if os.path.exists(os.path.join(RES, "xc4.csv")):
        X = [r for r in read("xc4.csv") if r.get("rtl_cycles")]
        errs = [float(r["model_error"]) for r in X]
        d = dict(runs=len(X), passed=sum(1 for r in X if r["rtl_passed"] == "True"), plans_safe=sum(1 for r in X if r["plan_safe"] == "True"), plans_legal=sum(1 for r in X if r["plan_legal"] == "True"), model_error=B.stats(errs))
        kk = lambda r: (r["base"], r["external"])
        pairs = []
        for a in X:
            for b in X:
                if kk(a) == kk(b) and (a["capacity"], a["policy"]) < (b["capacity"], b["policy"]):
                    dm = I(a, "model_cycles") / I(b, "model_cycles") - 1; dr = I(a, "rtl_cycles") / I(b, "rtl_cycles") - 1
                    pairs.append(dict(workload=a["base"], external=a["external"], a=f"{a['capacity']} {a['policy']}", b=f"{b['capacity']} {b['policy']}", model=round(dm, 5), rtl=round(dr, 5)))
        unc = d["model_error"]["mean_abs"] / 100
        d["pairs"] = dict(total=len(pairs), both_inside_model_error=sum(1 for p in pairs if abs(p["model"]) <= unc and abs(p["rtl"]) <= unc), same_direction=sum(1 for p in pairs if not (abs(p["model"]) <= unc and abs(p["rtl"]) <= unc) and (p["model"] > 0) == (p["rtl"] > 0)),
                          direction_differs=[p for p in pairs if not (abs(p["model"]) <= unc and abs(p["rtl"]) <= unc) and (p["model"] > 0) != (p["rtl"] > 0)])
        rl = lambda p, c: gm([I(r, "rtl_cycles") / next(I(z, "rtl_cycles") for z in X if kk(z) == kk(r) and z["policy"] == "static" and z["capacity"] == "512 KiB") for r in X if r["policy"] == p and r["capacity"] == c and r["external"] == XC4["ext"]])
        d["rtl_cycles_over_static_512KiB"] = {f"{p}, {c}": round(rl(p, c), 4) for p in XC4["policies"] for c in RTL_CAPS}
        d["rtl_by_class"] = {cls: {f"{p}, {c}": round(gm([I(r, "rtl_cycles") / next(I(z, "rtl_cycles") for z in X if kk(z) == kk(r) and z["policy"] == "static" and z["capacity"] == "512 KiB") for r in X if r["policy"] == p and r["capacity"] == c and r["external"] == XC4["ext"] and r["working_set_class"] == cls]), 4)
                                   for p in XC4["policies"] for c in RTL_CAPS} for cls in ("i", "ii", "iii")}
        d["live_words_model_against_rtl"] = B.stats([I(r, "live_words_max") / max(1, I(r, "rtl_live_words_max")) - 1 for r in X])
        doc["xc4_rtl"] = d
    # ---- xc5: the knee and Pareto
    if os.path.exists(os.path.join(RES, "xc5.csv")):
        Q = [r for r in read("xc5.csv") if r.get("model_cycles")]
        C = [r for r in Q if r["id"].endswith("__cap")]
        knee = {}
        order = list(CAPS)
        for b in sorted({r["base"] for r in C}):
            for p in ("static", "lru", "belady"):
                for ext in sorted({r["external"] for r in C}):
                    q = {r["capacity"]: I(r, "model_cycles") for r in C if r["base"] == b and r["policy"] == p and r["external"] == ext}
                    if len(q) == len(order):
                        best = min(q.values())
                        knee[f"{b}; {p}; {ext}"] = dict(cycles=q, knee=next(c for c in order if q[c] <= 1.01 * best), gain_512_to_2M=round(q["2 MiB"] / q["512 KiB"] - 1, 4), gain_256_to_512=round(q["512 KiB"] / q["256 KiB (model only)"] - 1, 4))
        doc["knee"] = dict(rule="the smallest capacity whose predicted cycles are within 1 % of the best of the four (1 % is above the model's mean error and below its P95: a knee is a region, not a decision)",
                           count={c: sum(1 for v in knee.values() if v["knee"] == c) for c in order}, by_policy={p: {c: sum(1 for k, v in knee.items() if v["knee"] == c and f"; {p}; " in k) for c in order} for p in ("static", "lru", "belady")}, points=knee)
        par = {}
        for ext in sorted({r["external"] for r in C}):
            pts = []
            for cap_ in order:
                for p in ("static", "lru", "belady"):
                    q = [r for r in C if r["capacity"] == cap_ and r["policy"] == p and r["external"] == ext]
                    ref = {r["base"]: I(r, "model_cycles") for r in C if r["capacity"] == "512 KiB" and r["policy"] == "static" and r["external"] == ext}
                    if q:
                        pts.append(dict(capacity=cap_, bytes=I(q[0], "l1_bytes"), policy=p, cycles_over_static_512KiB=round(gm([I(r, "model_cycles") / ref[r["base"]] for r in q]), 4), external_bytes_per_workload=round(sum(I(r, "bytes_external_to_l1") for r in q) / len(q)),
                                        evidence="MODEL only (no RTL at this capacity)" if "model only" in cap_ else "MODEL; bound" if p == "belady" else "MODEL; RTL for RV-held in xc4" if p in XC4["policies"] else "MODEL"))
            for a in pts:
                a["dominated"] = any(b is not a and b["bytes"] <= a["bytes"] and b["cycles_over_static_512KiB"] <= a["cycles_over_static_512KiB"] and b["external_bytes_per_workload"] <= a["external_bytes_per_workload"] and
                                     (b["bytes"], b["cycles_over_static_512KiB"], b["external_bytes_per_workload"]) != (a["bytes"], a["cycles_over_static_512KiB"], a["external_bytes_per_workload"]) for b in pts)
            par[ext] = pts
        doc["pareto"] = dict(axes="storage (bytes of L1), performance (cycles relative to static scheduling at 512 KiB, geometric mean over the six workloads), external traffic (bytes refilled per workload); implementation evidence per point", by_external_interface=par)
        qq = [r for r in Q if r["id"].endswith("__q")]
        hwv = lambda r: json.loads(r["hardware"])
        doc["outstanding_and_stores"] = {f"outstanding {q}, stores {s}": round(gm([I(r, "model_cycles") / next(I(z, "model_cycles") for z in qq if z["base"] == r["base"] and hwv(z)["L1RQ"] == 4 and hwv(z)["L1RB"] == 16) for r in qq if hwv(r)["L1RQ"] == q and hwv(r)["L1RB"] == s]), 4)
                                         for q in (1, 2, 4) for s in (4, 8, 16)}
        ww = [r for r in Q if r["id"].endswith("__w")]
        refw = {(r["base"], r["capacity"]): I(r, "model_cycles") for r in C if r["policy"] == "lru" and r["external"] == "128 steady"}
        doc["dma_width"] = {f"{wn}; {c}": round(gm([I(r, "model_cycles") / refw[(r["base"], r["capacity"])] for r in ww if json.loads(r["hardware"]) == hw and r["capacity"] == c]), 4) for wn, hw in B.XWIDTH.items() if hw for c in RTL_CAPS}
        bb = [r for r in Q if r["id"].endswith("__b")]
        doc["bank_organisation"] = {r["hardware"]: round(gm([I(z, "model_cycles") / refw[(z["base"], "512 KiB")] for z in bb if z["hardware"] == r["hardware"]]), 4) for r in bb}
        doc["bank_conflicts"] = {r["hardware"]: sum(I(z, "bank_wait_pe") + I(z, "bank_wait_system") for z in bb if z["hardware"] == r["hardware"]) for r in bb}
    # ---- xc6: the two policies added after the first results (MODEL only)
    if os.path.exists(os.path.join(RES, "xc6.csv")):
        Z = [r for r in read("xc6.csv") if r.get("model_cycles")]
        add = {}
        for cls in ("i", "ii", "iii"):
            for cap_ in RTL_CAPS:
                for ext in XC23_EXT:
                    q = [r for r in Z if r["working_set_class"] == cls and r["capacity"] == cap_ and r["external"] == ext and not r["id"].endswith("__cap")]
                    row = {p: round(gm([I(r, "model_cycles") / base[key(r)] for r in q if r["policy"] == p]), 4) for p in POL_ADDED if any(r["policy"] == p for r in q)}
                    for p in ("lru", "fit"):
                        v = [I(r, "model_cycles") / base[key(r)] for r in R if r["working_set_class"] == cls and r["capacity"] == cap_ and r["external"] == ext and r["policy"] == p]
                        row[p] = round(gm(v), 4) if v else None
                    add[f"class {cls}; {cap_}; {ext}"] = row
        capq = {}
        for cls in ("i", "ii", "iii"):
            for ext in XC23_EXT:
                q = {c: {r["base"]: I(r, "model_cycles") for r in Z if r["working_set_class"] == cls and r["external"] == ext and r["policy"] == "lru_quarter" and r["capacity"] == c and not r["id"].endswith("__cap")} for c in RTL_CAPS}
                if q["512 KiB"]:
                    capq[f"class {cls}; {ext}; lru_quarter"] = {c: round(gm([q[c][b] / q["512 KiB"][b] for b in q[c] if b in q["512 KiB"]]), 4) for c in RTL_CAPS}
        kq = {}
        order = list(CAPS)
        for b in sorted({r["base"] for r in Z if r["id"].endswith("__cap")}):
            for ext in ("256 steady", "128 steady", "64 steady", "256, half of every 4,096"):
                q = {r["capacity"]: I(r, "model_cycles") for r in Z if r["base"] == b and r["policy"] == "lru_quarter" and r["external"] == ext}
                if len(q) == len(order):
                    best = min(q.values())
                    kq[f"{b}; lru_quarter; {ext}"] = dict(cycles=q, knee=next(c for c in order if q[c] <= 1.01 * best), gain_512_to_2M=round(q["2 MiB"] / q["512 KiB"] - 1, 4), gain_256_to_512=round(q["512 KiB"] / q["256 KiB (model only)"] - 1, 4))
        doc["added_after_first_results"] = dict(note="list xc6, MODEL only: lru_quarter and belady_quarter keep the result region at a quarter of the L1; beside them `lru` and `fit` of the committed list, which fit it to the minimum", cycles_over_static=add,
                                                capacity_against_512KiB=capq, knee=dict(count={c: sum(1 for v in kq.values() if v["knee"] == c) for c in order}, points=kq))
    json.dump(doc, open(os.path.join(RES, "summary.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in doc.items() if k in ("largest_gain_of_a_larger_l1", "outstanding_and_stores", "dma_width", "bank_organisation")}, indent=1)[:2500])
    if "xc4_rtl" in doc:
        print({k: v for k, v in doc["xc4_rtl"].items() if k not in ("pairs",)}); print("pairs", {k: (v if not isinstance(v, list) else len(v)) for k, v in doc["xc4_rtl"]["pairs"].items()})
    if "knee" in doc:
        print("knee", doc["knee"]["count"], doc["knee"]["by_policy"])
    return 0


def main():
    a = sys.argv[1:]
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 6
    if a[:1] == ["manifest"]:
        return manifest()
    if a[:1] == ["xc1"]:
        return xc1()
    if a[:1] == ["xc0"]:
        return run_model("xc0", want_res=True)
    if a[:1] == ["xc23"]:
        return run_model("xc23")
    if a[:1] == ["xc5"]:
        return run_model("xc5")
    if a[:1] == ["xc6"]:
        return run_model("xc6")
    if a[:1] == ["xc4"]:
        return xc4(jobs)
    if a[:1] == ["summary"]:
        return summary()
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main())
