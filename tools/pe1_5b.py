#!/usr/bin/env python3
"""PE-1.5b: the modelling framework's entry points (docs/56 section 4.5; docs/57). Results in results/pe1_5b/.

    python3 tools/pe1_5b.py manifest                  the workload sets (tools/pe1_5_wl.py) and the run lists of DV and H2 -> sets_manifest.json, run_manifest.json
    python3 tools/pe1_5b.py matrix                    the closed forms of the matrix-execution abstraction against every tile of the calibration traces
    python3 tools/pe1_5b.py cal                       (1)(2)(4) the scheduling model against the RTL records of the closure (set CAL)      -> cal.csv, cal.json
    python3 tools/pe1_5b.py rtl DV|H2 [--jobs N]      (3) RTL simulation of a set's run list (XB9)                                           -> rtl_<set>.csv
    python3 tools/pe1_5b.py validate DV|H2            (2)(4) the model on the same runs, against the RTL                                    -> val_<set>.csv, val_<set>.json
    python3 tools/pe1_5b.py freeze                    constants, source hashes and candidate policies before the blind evaluation            -> freeze.json
    python3 tools/pe1_5b.py analytic                  (1) Roofline, traffic and bounds for every run that has an RTL measurement (VB4)       -> analytic.csv, analytic.json
    python3 tools/pe1_5b.py attribution               (5) matrix-wait attribution of the target workloads (VB3)                             -> attribution.csv, attribution.json
    python3 tools/pe1_5b.py sweep XB2 ... XB6         (6) the policy and external-side experiments of the manifest (MODEL)                   -> xb.csv
    python3 tools/pe1_5b.py rank                      XB7: the candidate policies ranked by the model and by the RTL, on DV and on H2         -> rank.json
    python3 tools/pe1_5b.py example                   one workload and configuration on all three layers                                      -> example.json
    python3 tools/pe1_5b.py run WORKLOAD.json         one model run of any workload file (with its plan, if it has one)

(1) analytical and Roofline analysis, (2) independent cycle simulation, (3) RTL simulation, (4) model-to-RTL comparison, (5) bottleneck attribution,
(6) architecture parameter sweeps. Evidence classes: ANALYTICAL, MODEL (calibrated), RTL-SIMULATED; a row says which.
The blind set H2: `rtl H2` and `validate H2` refuse to run before `freeze` has been written and committed, and after any frozen file has changed.
"""
import csv, hashlib, json, math, os, subprocess, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import pe1_4_dse as S, pe1_3_dse as D, pe1_4c_dse as E, ingress_dse as ID, workload as WL, pe_run as P, pe1_5_wl as W5  # noqa: E402
from model.config import PEConfig, WorkloadView  # noqa: E402
from model.cycle import sched as SC  # noqa: E402
from model.planner import plan as PL, legality as LG  # noqa: E402
from model.analytical import roofline as RF, memory_bounds as MB, traffic as TF  # noqa: E402

RES = os.path.join(ROOT, "results", "pe1_5b")
# one build per hardware point and process: tools/pe_run.py run_cpp() calls build_cpp() for every run, which is a CMake pass each time
import threading  # noqa: E402
_build, _built, _build_lock = P.build_cpp, {}, threading.Lock()


def _build_once(cfg, trace=False, overlay=None):
    with _build_lock:
        if (cfg, trace, overlay) not in _built:
            _built[(cfg, trace, overlay)] = _build(cfg, trace=trace, overlay=overlay)
    return _built[(cfg, trace, overlay)]


P.build_cpp = _build_once
WORK = os.path.join(P.BUILD, "pe1_5")
CRES = os.path.join(ROOT, "results", "pe1_4_closure")
V3 = dict(L1CV=2, DMAC=1, DIDQ=4, DIOQ=2)
KL = json.load(open(os.path.join(CRES, "model_s1.json")))["constants"]      # the L1 model's constants, fitted in the closure (docs/45) and not refitted
# ---------------------------------------------------------------- the run list of DV and H2 (fixed before any run; none of these is a decision)
CLOSED = {"c_ref": ({}, "reference: 8 banks 1R1W, 256 / 256 bytes per cycle"), "c_1rw": (dict(L1TP=0), "8 banks 1RW"), "c_128": (dict(INGNI=2, DONO=2, L1NLR=2, L1NLW=2), "128 / 128 bytes per cycle, 2 lanes"),
          "c_out64": (dict(DONO=1), "256 / 64 bytes per cycle"), "c_q1": (dict(L1RB=4, L1WF=4, L1RQ=1, L1WQ=1), "4-word stores, 1 outstanding request"), "c_lat2": (dict(L1RLAT=2), "L1 read latency 2")}
POLICIES = {"P0_static": ({}, "the closure's static rings: refill as soon as the region is free, eager drain"), "P1_ahead1": (dict(ahead=1), "refill-ahead 1 block (single buffer)"), "P2_ahead2": (dict(ahead=2), "refill-ahead 2 blocks (double buffer)"),
            "P3_ahead4": (dict(ahead=4), "refill-ahead 4 blocks"), "P4_batch2": (dict(drain=("batch", 2), result_region="fit"), "drain in batches of 2 read-outs"), "P5_batch4": (dict(drain=("batch", 4), result_region="fit"), "drain in batches of 4 read-outs"),
            "P6_lazy50": (dict(drain=("lazy", 0.5)), "drain when the result region is half full"), "P7_lazy75": (dict(drain=("lazy", 0.75)), "drain when the result region is three quarters full"),
            "C_lru": (dict(alloc="cache", reuse=True, evict="lru", result_region="fit"), "object cache, least recently used, result region fitted")}
EXTS = {"x256": (4, 0, 0, "256 bytes per cycle, steady"), "x128": (2, 0, 0, "128 bytes per cycle, steady"), "x64": (1, 0, 0, "64 bytes per cycle, steady"), "x256g": (4, 512, 1024, "256 bytes per cycle, available half of every 1,024 cycles")}
RANKED = [p for p in POLICIES if p.startswith("P")]
CAP_RUNS = [(p, x) for x in ("x128", "x256g") for p in RANKED] + [("P0_static", "x256"), ("P0_static", "x64"), ("C_lru", "x128")]
VAL_L1DEPTH = 128      # capacity runs of DV and H2: an L1 of 64 KiB (8 banks of 128 words of 64 bytes), so that a ten-tile workload fills it
FROZEN_FILES = ["model/config.py", "model/cycle/sched.py", "model/cycle/l1cyc.py", "model/planner/plan.py", "model/analytical/roofline.py", "model/analytical/memory_bounds.py", "model/analytical/traffic.py", "tools/pe1_5_wl.py"]      # the models and the workload generator; the run list and the policies of this file are frozen by value (freeze.json) and by the hash of run_manifest.json


def sha(path):
    return hashlib.sha256(open(os.path.join(ROOT, path), "rb").read()).hexdigest()[:16]


def git_head():
    return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def runs(set_name):
    """the run list of DV or H2: every workload on every configuration of the list"""
    L = []
    for n, s in W5.specs(set_name).items():
        for c, (hw, what) in CLOSED.items():
            L.append(dict(id=f"{n}__{c}", set=set_name, base=n, family=s["family"], export=s["export"], kind="closed", config=c, hw=hw, policy="", ext="", what=what))
        for p, x in CAP_RUNS:
            L.append(dict(id=f"{n}__k_{p}_{x}", set=set_name, base=n, family=s["family"], export=s["export"], kind="capacity", config=f"k_{p}_{x}", hw=dict(L1DEPTH=VAL_L1DEPTH), policy=p, ext=x, what=f"L1 of 64 KiB refilled and drained through port 1; {POLICIES[p][1]}; external interface {EXTS[x][3]}"))
    return L


def derive(x, capw_depth=None):
    """-> path of the run's workload file (cached), or raises PlanError / AssertionError with the reason it cannot be made"""
    W5.register()
    out = os.path.join(WORK, "workloads", x["id"] + ".json")
    if os.path.exists(out):
        return out
    W5.prepare(x["base"]) if x["base"] in W5.specs() else E.prepare_base(x["base"])
    hw = dict(S.L1C, **V3); hw.update(x["hw"])
    if x["kind"] == "closed":
        return D.derive(x["base"], x["id"], hw=hw, opts=dict(x.get("opts", {})), out=os.path.join(WORK, "workloads"), novector=False, export=x["export"])
    flat = D.derive(x["base"], f"{x['base']}__flat_{hw['L1NB']}x{hw['L1DEPTH']}", hw=hw, opts=dict(x.get("opts", {})), out=os.path.join(WORK, "flat"), novector=False, export=x["export"])
    w0 = WL.load(flat)
    pol = x["policy_dict"] if "policy_dict" in x else POLICIES[x["policy"]][0]
    e = x["ext_tuple"] if "ext_tuple" in x else EXTS[x["ext"]]
    plan = PL.make_plan(w0, pol)
    w = PL.apply(w0, plan, dict(words_per_cycle=e[0], on=e[1], period=e[2], name=e[3] if len(e) > 3 else ""), name=x["id"])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    WL.save(w, out)
    return out


def rtl_one(x):
    try:
        p = derive(x)
    except (PL.PlanError, AssertionError) as e:
        return dict(id=x["id"], run="not applicable", passed="", errors=str(e)[:200])
    except Exception as e:
        return dict(id=x["id"], run="not run", passed=False, errors=str(e)[-300:])
    w = WL.load(p)
    lg = LG.check(w) if w.get("l1_system") else dict(legal=True, safe=True, violations=[])
    try:
        P.build_cpp(P.config_for(w["hardware"]))
        r = S.run(p, outdir=os.path.join(WORK, "runs", x["id"]))
    except Exception as e:
        return dict(id=x["id"], run="not run", passed=False, errors=str(e)[-300:])
    c, bd, l1s = r["_cnt"], r["_bd"], r["_l1s"]
    return dict(id=x["id"], run="run", passed=bool(r["passed"]), total_cycles=r["total_cycles"], errors=r["errors"], plan_legal=lg["legal"], plan_violations=" | ".join(lg["violations"][:2]),
                wait_dma=(c.get("wait_dma_cycles_p0", 0) or 0) + (c.get("wait_dma_cycles_p1", 0) or 0), wait_read_out=bd.get("tile_wait_read_out_p0", 0) + bd.get("tile_wait_read_out_p1", 0),
                l0_reference_wrong=r.get("l0_reference_wrong"), l1_reference_wrong=r.get("l1_reference_wrong"), proto_violations=r["proto_violations"],
                xs_live_words_max=l1s.get("xs_live_words_max"), xs_live_words_mean_x1000=l1s.get("xs_live_words_mean_x1000"), xs_last_done_cycle=l1s.get("xs_last_done_cycle"),
                l1_read_bank_wait=l1s.get("p0_read_bank_wait_cycles"), l1_write_bank_wait=l1s.get("p0_write_bank_wait_cycles"), l1_read_window_wait=l1s.get("p0_read_window_wait_cycles"),
                workload_sha256=WL.digest(w)[:16], config_digest=PEConfig.from_workload(w).digest())


def model_one(a):
    path, kw = a
    try:
        w = WL.load(path)
        t = time.time()
        r = SC.run(w, kl=KL, **kw)
        b = MB.bounds(w)
        return dict(model_cycles=r["total_cycles"], model_finished=r["finished"], model_wait=r["matrix_wait_cycles"], model_wait_operand=r["sequencer_wait_operand"], model_wait_read_out=r["sequencer_wait_read_out"], wait_by_class=r["wait_by_class"],
                    secondary=r["secondary"], unattributed=r["wait_by_class"]["unattributed"], model_live_words_max=r["live_words_max"], model_live_words_mean=round(r["live_words_mean"], 1), lower_bound=b["lower"], upper_bound=b["upper"],
                    lower_binding=b["lower_binding"], scope=";".join(r["scope"]), seconds=round(time.time() - t, 2), l1=r["l1"], useful_macs=r["useful_macs"])
    except Exception as e:
        import traceback
        return dict(model_error=traceback.format_exc()[-400:])


def write(name, rows, fields=None):
    os.makedirs(RES, exist_ok=True)
    fields = fields or list(dict.fromkeys(k for r in rows for k in r))
    with open(os.path.join(RES, name), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n", restval="", extrasaction="ignore"); w.writeheader(); w.writerows(rows)


def read(name):
    return list(csv.DictReader(open(os.path.join(RES, name))))


def stats(errs):
    """errs: signed relative errors (model / RTL - 1) -> the figures AC-53a asks for, in percent"""
    if not errs:
        return dict(runs=0)
    a = sorted(abs(e) for e in errs)
    pc = lambda q: a[min(len(a) - 1, int(math.ceil(q * len(a))) - 1)]
    return dict(runs=len(a), mean_abs=round(100 * sum(a) / len(a), 3), median_abs=round(100 * a[len(a) // 2], 3), p95_abs=round(100 * pc(0.95), 3), max_abs=round(100 * a[-1], 3), mean_signed=round(100 * sum(errs) / len(errs), 3),
                above_10=sum(1 for v in a if v > 0.10), above_15=sum(1 for v in a if v > 0.15), within_1=sum(1 for v in a if v <= 0.01), within_3=sum(1 for v in a if v <= 0.03), within_5=sum(1 for v in a if v <= 0.05))


def pool_map(fn, items, jobs=8):
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(jobs) as ex:
        return list(ex.map(fn, items, chunksize=1))


# ---------------------------------------------------------------- manifest
def manifest():
    rc = W5.manifest()
    doc = dict(note="Run lists of the development-validation set DV and of the final blind set H2 (tools/pe1_5b.py runs()): every workload on every configuration below, on the RTL (XB9) and on the scheduling model. Written and committed "
                    "before any run of either set and before any policy comparison. A capacity run that cannot be planned (a block that is in the L0 from the start; a block larger than its region) is reported as 'not applicable' with the reason.",
               closed_path=V3, reference_hardware=S.L1C, closed_configurations={c: dict(hardware=hw, what=what) for c, (hw, what) in CLOSED.items()},
               policies={p: dict(policy={k: (list(v) if isinstance(v, tuple) else v) for k, v in d.items()}, what=what) for p, (d, what) in POLICIES.items()}, ranked_policies=RANKED,
               external_interfaces={x: dict(words_per_cycle=e[0], on=e[1], period=e[2], what=e[3]) for x, e in EXTS.items()}, capacity_runs=CAP_RUNS, capacity_l1=dict(L1NB=S.L1C["L1NB"], L1DEPTH=VAL_L1DEPTH, bytes=S.L1C["L1NB"] * VAL_L1DEPTH * 64),
               runs={s: [dict(id=x["id"], base=x["base"], config=x["config"]) for x in runs(s)] for s in ("DV", "H2")})
    json.dump(doc, open(os.path.join(RES, "run_manifest.json"), "w"), indent=1, sort_keys=True)
    print("run lists:", {s: len(v) for s, v in doc["runs"].items()})
    return rc


# ---------------------------------------------------------------- the matrix-execution abstraction against the calibration traces
def matrix():
    import collections
    tr = os.path.join(P.BUILD, "pe1_4c", "traces")
    if not os.path.isdir(tr):
        print("no calibration traces under build/ (python3 tools/pe1_4c_model.py wl makes them)"); return 1
    res = collections.defaultdict(collections.Counter)
    n = 0
    for wid in sorted(os.listdir(tr)):
        w = WL.load(os.path.join(P.BUILD, "pe1_4c", "workloads", wid + ".json")); d = os.path.join(tr, wid, "cpp")
        T = {}
        for r in csv.DictReader(open(d + ".ev")):
            t = int(r["tile"])
            if t < 0:
                continue
            x = T.setdefault(t, {}); k = r["event"] + ("_" + r["buf"].strip()[:1] if r["event"].startswith("load") else "")
            if r["event"] == "drain_row":
                x.setdefault("drain", int(r["cycle"]))
            else:
                x.setdefault(k, int(r["cycle"]))
        for r in csv.DictReader(open(d + ".wtx")):
            t = int(r["tile_id"])
            if t >= 0 and r["client"] == "result":
                T[t]["commit"] = max(T[t].get("commit", -1), int(r["commit_cycle"]))
        beats = WorkloadView(w).beats
        mode = lambda t: ("FULL" if t["full"] else "SPLIT") + (", synthetic vector client present" if w.get("vector", {}).get("operations") else "")
        for t, x in T.items():
            tl = w["tiles"][t]
            if "inject_first" not in x or "drain" not in x:
                continue
            n += 1; g = mode(tl)
            res[(g, "injection length = k + m - 2")][x["inject_last"] - x["inject_first"] - (tl["k"] + tl["m"] - 2)] += 1
            res[(g, "first drained row = first injection + k + n - 1")][x["drain"] - x["inject_first"] - (tl["k"] + tl["n"] - 1)] += 1
            res[(g, "complete = first drained row + m + 2")][x["commit"] - x["drain"] - (tl["m"] + 2)] += 1
            if "load_start_A" in x:
                res[(g, "M x K load = beats + 2")][x["load_end_A"] - x["load_start_A"] - (beats.get(("A", tl["a"]), 0) + 2)] += 1
            if "load_start_B" in x:
                res[(g, "K x N load = beats + 2")][x["load_end_B"] - x["load_start_B"] - (beats.get(("B", tl["b"]), 0) + 2)] += 1
    out = [dict(mode=g, relation=rel, tiles=sum(c.values()), exact=c.get(0, 0), largest_deviation_cycles=max(abs(k) for k in c)) for (g, rel), c in sorted(res.items())]
    json.dump(dict(evidence="the closed forms of model/cycle/sched.py against the RTL timelines of the closure's reference runs (pe_sim --profile; build/pe1_4c/traces)", reference_runs=len(os.listdir(tr)), tiles=n, relations=out), open(os.path.join(RES, "matrix_abstraction.json"), "w"), indent=1)
    for o in out:
        print(f"{o['mode']:44s} {o['relation']:50s} {o['exact']} of {o['tiles']} exact, largest deviation {o['largest_deviation_cycles']}")
    return 0


# ---------------------------------------------------------------- calibration set
def _cal_one(a):
    st, r = a
    p = os.path.join(P.BUILD, "pe1_4c", "workloads", r["id"] + ".json")
    if not os.path.exists(p):
        return dict(id=r["id"], stage=st, model_error="the workload file is not under build/ (python3 tools/pe1_4c_dse.py run makes it)")
    m = model_one((p, {}))
    w = WL.load(p); cfg = PEConfig.from_workload(w)
    row = dict(id=r["id"], stage=st, experiment=r["experiment"], base=r["base"], hardware=r["hardware"], array=r["array"], width=r.get("width", ""), external=r.get("external", ""), capacity=r.get("capacity", ""), rtl_cycles=int(r["total_cycles"]),
               rtl_wait_dma=int(r.get("tile_wait_for_dma_cycles") or 0), rtl_wait_read_out=int(r.get("tile_wait_for_read_out_cycles") or 0), workload_sha256=WL.digest(w)[:16], config_digest=cfg.digest(), **{k: v for k, v in m.items() if k not in ("wait_by_class", "secondary", "l1")})
    if "model_cycles" in m:
        row["error"] = round(m["model_cycles"] / row["rtl_cycles"] - 1, 5)
        row["inside_bounds"] = m["lower_bound"] <= row["rtl_cycles"] and (m["upper_bound"] is None or row["rtl_cycles"] <= m["upper_bound"])
    return row


def cal():
    L = []
    for st in E.STAGES:
        f = os.path.join(CRES, f"e_{st}.csv")
        L += [(st, r) for r in csv.DictReader(open(f)) if r["passed"] == "True"]
    rows = pool_map(_cal_one, L)
    write("cal.csv", rows)
    ok = [r for r in rows if "error" in r]
    grp = lambda r: "tiles wait for the synthetic vector client (outside the model)" if "wait for vector" in r["scope"] else "synthetic vector client present, no tile waits for it" if r["scope"] else "matrix workloads"
    doc = dict(evidence="MODEL (model/cycle/sched.py) against the RTL-SIMULATED records of the PE-1.4 closure (results/pe1_4_closure/e_*.csv); set CAL, development data", l1_constants=KL, constants=SC.K, runs=len(rows), not_predicted=len(rows) - len(ok),
               by_stage={st: {g: stats([r["error"] for r in ok if r["stage"] == st and grp(r) == g]) for g in sorted({grp(r) for r in ok if r["stage"] == st})} for st in E.STAGES},
               all_matrix=stats([r["error"] for r in ok if grp(r) == "matrix workloads"]), by_scale={a: stats([r["error"] for r in ok if grp(r) == "matrix workloads" and r["array"] == a]) for a in sorted({r["array"] for r in ok})},
               largest=[dict(id=r["id"], rtl=r["rtl_cycles"], model=r["model_cycles"], error=r["error"], scope=r["scope"]) for r in sorted(ok, key=lambda r: -abs(r["error"]))[:25]],
               bounds=dict(runs=len(ok), inside=sum(1 for r in ok if r["inside_bounds"]), upper_claimed=sum(1 for r in ok if r["upper_bound"] is not None)),
               trace_model_of_the_closure="results/pe1_4_closure/model_workloads.json (model/cycle/trace.py; unchanged)")
    json.dump(doc, open(os.path.join(RES, "cal.json"), "w"), indent=1)
    for st in E.STAGES:
        print(st, doc["by_stage"][st])
    print("all matrix workloads:", doc["all_matrix"]); print("bounds:", doc["bounds"])
    return 0


# ---------------------------------------------------------------- DV and H2
def frozen_ok():
    f = os.path.join(RES, "freeze.json")
    if not os.path.exists(f):
        return "results/pe1_5b/freeze.json does not exist: run `freeze` and commit it first"
    fz = json.load(open(f))
    ch = [p for p, h in fz["files"].items() if sha(p) != h]
    if ch:
        return f"files changed after the freeze: {ch}"
    now = json.loads(json.dumps(dict(candidate_policies={p: {k: (list(v) if isinstance(v, tuple) else v) for k, v in d.items()} for p, (d, _) in POLICIES.items()}, capacity_runs=CAP_RUNS, closed_configurations={c: hw for c, (hw, _) in CLOSED.items()}, constants=SC.K, l1_constants=KL)))
    ch = [k for k, v in now.items() if fz[k] != v]
    if ch or fz["run_manifest_sha256"] != hashlib.sha256(open(os.path.join(RES, "run_manifest.json"), "rb").read()).hexdigest()[:16]:
        return f"the run list, the policies or the constants differ from the freeze: {ch}"
    r = subprocess.run(["git", "log", "-1", "--format=%h", "--", "results/pe1_5b/freeze.json"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    d = subprocess.run(["git", "status", "--porcelain", "--", "results/pe1_5b/freeze.json"] + FROZEN_FILES, cwd=ROOT, capture_output=True, text=True).stdout.strip()
    if not r or d:
        return "the freeze is not committed (or a frozen file has uncommitted changes)"
    return None


def rtl(set_name, jobs):
    if set_name == "H2":
        why = frozen_ok()
        if why:
            print("H2 is the final blind set:", why); return 2
    L = runs(set_name)
    from concurrent.futures import ThreadPoolExecutor
    t0 = time.time()
    for b in sorted({x["base"] for x in L}):
        W5.prepare(b)
    for x in L:      # derive one after the other (the derivations share files), then run side by side
        try:
            derive(x)
        except Exception:
            pass
    with ThreadPoolExecutor(jobs) as ex:
        res = list(ex.map(rtl_one, L))
    rows = [dict({k: v for k, v in x.items() if k not in ("hw",)}, **r) for x, r in zip(L, res)]
    write(f"rtl_{set_name}.csv", rows)
    ran = [r for r in rows if r["run"] == "run"]
    print(f"{set_name}: {len(rows)} runs listed, {len(ran)} run, {sum(1 for r in ran if r['passed'])} pass, {sum(1 for r in rows if r['run'] == 'not applicable')} not applicable, {sum(1 for r in rows if r['run'] == 'not run')} not run, in {time.time() - t0:.0f} s")
    for r in rows:
        if r["run"] == "not run" or (r["run"] == "run" and not r["passed"]):
            print("   ", r["id"], str(r["errors"])[:160])
    return 0 if all(r["passed"] for r in ran) and not any(r["run"] == "not run" for r in rows) else 1


def traffic_pattern(r):
    return "no external interface (L1 preloaded)" if r["kind"] == "closed" else EXTS[r["ext"]][3]


def validate(set_name):
    if set_name == "H2":
        why = frozen_ok()
        if why:
            print("H2 is the final blind set:", why); return 2
    R = [r for r in read(f"rtl_{set_name}.csv") if r["run"] == "run" and r["passed"] == "True"]
    M = pool_map(model_one, [(os.path.join(WORK, "workloads", r["id"] + ".json"), {}) for r in R])
    rows = []
    for r, m in zip(R, M):
        row = dict(id=r["id"], set=set_name, base=r["base"], family=r["family"], kind=r["kind"], config=r["config"], policy=r["policy"], ext=r["ext"], traffic=traffic_pattern(r), rtl_cycles=int(r["total_cycles"]), rtl_wait_dma=int(r["wait_dma"]), rtl_wait_read_out=int(r["wait_read_out"]),
                   rtl_live_words_max=r["xs_live_words_max"], workload_sha256=r["workload_sha256"], config_digest=r["config_digest"], **{k: v for k, v in m.items() if k not in ("wait_by_class", "secondary", "l1")})
        if "model_cycles" in m:
            row["error"] = round(m["model_cycles"] / row["rtl_cycles"] - 1, 5)
            row["inside_bounds"] = m["lower_bound"] <= row["rtl_cycles"] and (m["upper_bound"] is None or row["rtl_cycles"] <= m["upper_bound"])
            row.update({"wait_" + k: v for k, v in m["wait_by_class"].items()})
        rows.append(row)
    write(f"val_{set_name}.csv", rows)
    ok = [r for r in rows if "error" in r]
    by = lambda key: {v: stats([r["error"] for r in ok if r[key] == v]) for v in sorted({r[key] for r in ok})}
    wl_err = {b: stats([r["error"] for r in ok if r["base"] == b]) for b in sorted({r["base"] for r in ok})}
    doc = dict(evidence=f"MODEL (model/cycle/sched.py) against RTL-SIMULATED runs of set {set_name} (results/pe1_5b/rtl_{set_name}.csv)", set=set_name, role="final blind test" if set_name == "H2" else "development-validation",
               head=git_head(), freeze=(json.load(open(os.path.join(RES, "freeze.json")))["written_at_head"] if os.path.exists(os.path.join(RES, "freeze.json")) else None),
               overall=stats([r["error"] for r in ok]), mandatory_threshold_percent=5.0, engineering_target_percent=3.0, by_family=by("family"), by_configuration=by("config"), by_kind=by("kind"), by_traffic_pattern=by("traffic"), by_scale={"64x64": stats([r["error"] for r in ok])},
               by_workload=wl_err, above_10_percent=[dict(id=r["id"], rtl=r["rtl_cycles"], model=r["model_cycles"], error=r["error"]) for r in sorted(ok, key=lambda r: -abs(r["error"])) if abs(r["error"]) > 0.10],
               regions_above_15_percent=sorted({(r["family"], r["config"]) for r in ok if abs(r["error"]) > 0.15}), not_predicted=[r["id"] for r in rows if "error" not in r],
               bounds=dict(runs=len(ok), inside=sum(1 for r in ok if r["inside_bounds"]), upper_claimed=sum(1 for r in ok if r["upper_bound"] not in (None, ""))),
               unfinished=[r["id"] for r in ok if not r["model_finished"]])
    json.dump(doc, open(os.path.join(RES, f"val_{set_name}.json"), "w"), indent=1)
    print(set_name, "overall", doc["overall"]); print("by kind", doc["by_kind"]); print("by family", {k: (v["mean_abs"], v["max_abs"]) for k, v in doc["by_family"].items()})
    print("by configuration", {k: (v["mean_abs"], v["max_abs"]) for k, v in doc["by_configuration"].items()}); print("above 10 %:", len(doc["above_10_percent"]), "bounds", doc["bounds"])
    return 0


def freeze():
    dv = json.load(open(os.path.join(RES, "val_DV.json")))
    doc = dict(note="Frozen before the final blind evaluation (docs/56 section 4.4): the constants of the models, the SHA-256 of every model and tool file, the candidate policies and the run list. `rtl H2` and `validate H2` refuse to run if this file is not "
                    "committed or a file below has changed. Nothing is refitted after it.", written_at_head=git_head(), constants=SC.K, l1_constants=KL, upper_bound_latencies=MB.LAT, files={p: sha(p) for p in FROZEN_FILES},
               candidate_policies={p: {k: (list(v) if isinstance(v, tuple) else v) for k, v in d.items()} for p, (d, _) in POLICIES.items()}, ranked=RANKED, capacity_runs=CAP_RUNS, closed_configurations={c: hw for c, (hw, _) in CLOSED.items()},
               development_validation_error=dv["overall"], sets_manifest_sha256=hashlib.sha256(open(os.path.join(RES, "sets_manifest.json"), "rb").read()).hexdigest()[:16],
               run_manifest_sha256=hashlib.sha256(open(os.path.join(RES, "run_manifest.json"), "rb").read()).hexdigest()[:16])
    json.dump(doc, open(os.path.join(RES, "freeze.json"), "w"), indent=1, sort_keys=True)
    print("frozen at", doc["written_at_head"], "; commit results/pe1_5b/freeze.json before the H2 runs")
    return 0


# ---------------------------------------------------------------- analytical layer, attribution
def _an_one(a):
    path, rid, rtlc, src = a
    w = WL.load(path); v = WorkloadView(w)
    rf = RF.roofline(v); b = MB.bounds(v); tr = rf["traffic"]; tb = tr["total_bytes"]; cfg = v.cfg
    return dict(id=rid, source=src, array=f"{cfg.R}x{cfg.C}", useful_macs=v.useful_macs, rtl_cycles=rtlc, theoretical_peak=cfg.peak_macs_per_cycle, mapping_bound=round(rf["mapping"]["mapping_rate"], 2), roofline=round(rf["roofline_macs_per_cycle"], 2), binding_roof=rf["binding_roof"],
                measured_rate=round(v.useful_macs / rtlc, 2), measured_over_roofline=round(v.useful_macs / rtlc / rf["roofline_macs_per_cycle"], 4), measured_utilisation=round(v.useful_macs / rtlc / cfg.peak_macs_per_cycle, 5), mapping_efficiency=round(rf["mapping"]["mapping_efficiency"], 5),
                mean_m=round(rf["mapping"]["small_m"]["mean_m"], 2), lower_bound=b["lower"], lower_binding=b["lower_binding"], upper_bound=b["upper"], inside=(b["lower"] <= rtlc and (b["upper"] is None or rtlc <= b["upper"])),
                position=round((rtlc - b["lower"]) / (b["upper"] - b["lower"]), 4) if b["upper"] and b["upper"] > b["lower"] else "", bytes_external_to_l1=tb["external_to_l1"], bytes_l1_to_l0=tb["l1_to_l0"], bytes_l0_to_array=tb["l0_to_array"], bytes_array_to_l0=tb["array_to_l0"],
                bytes_l0_to_l1=tb["l0_to_l1"], bytes_l1_to_external=tb["l1_to_external"], weight_bytes_l1_to_l0=tr["bytes"]["l1_to_l0"]["weight"], activation_bytes_l1_to_l0=tr["bytes"]["l1_to_l0"]["activation"], l0_operand_reuse=round(tr["reuse"]["l0_operand_reuse"] or 0, 3),
                l1_reuse=round(tr["reuse"]["l1_reuse"], 3) if tr["reuse"]["l1_reuse"] else "", workload_sha256=v.digest(), config_digest=cfg.digest())


def _measured():
    """every run that has an RTL measurement: (path, id, RTL cycles, source)"""
    L = []
    for st in E.STAGES:
        for r in csv.DictReader(open(os.path.join(CRES, f"e_{st}.csv"))):
            p = os.path.join(P.BUILD, "pe1_4c", "workloads", r["id"] + ".json")
            if r["passed"] == "True" and os.path.exists(p):
                L.append((p, r["id"], int(r["total_cycles"]), "CAL " + st))
    for s in ("DV", "H2"):
        f = os.path.join(RES, f"rtl_{s}.csv")
        if os.path.exists(f):
            L += [(os.path.join(WORK, "workloads", r["id"] + ".json"), r["id"], int(r["total_cycles"]), s) for r in read(f"rtl_{s}.csv") if r["run"] == "run" and r["passed"] == "True"]
    return L


def analytic():
    rows = pool_map(_an_one, _measured())
    write("analytic.csv", rows)
    src = sorted({r["source"].split()[0] for r in rows})
    doc = dict(evidence="ANALYTICAL (model/analytical/) beside RTL-SIMULATED totals", runs=len(rows), inside_bounds=sum(1 for r in rows if r["inside"]), below_lower=sum(1 for r in rows if r["lower_bound"] > r["rtl_cycles"]),
               above_upper=sum(1 for r in rows if r["upper_bound"] is not None and r["rtl_cycles"] > r["upper_bound"]), upper_claimed=sum(1 for r in rows if r["upper_bound"] is not None),
               by_source={s: dict(runs=sum(1 for r in rows if r["source"].startswith(s)), inside=sum(1 for r in rows if r["source"].startswith(s) and r["inside"])) for s in src},
               binding_roof={b: sum(1 for r in rows if r["binding_roof"] == b) for b in sorted({r["binding_roof"] for r in rows})}, lower_binding={b: sum(1 for r in rows if r["lower_binding"] == b) for b in sorted({r["lower_binding"] for r in rows})},
               measured_over_roofline=dict(min=min(r["measured_over_roofline"] for r in rows), max=max(r["measured_over_roofline"] for r in rows), mean=round(sum(r["measured_over_roofline"] for r in rows) / len(rows), 4)),
               rtl_over_lower_bound=dict(max=round(max(r["rtl_cycles"] / r["lower_bound"] for r in rows), 3), mean=round(sum(r["rtl_cycles"] / r["lower_bound"] for r in rows) / len(rows), 4), within_5_percent=sum(1 for r in rows if r["rtl_cycles"] <= 1.05 * r["lower_bound"])))
    json.dump(doc, open(os.path.join(RES, "analytic.json"), "w"), indent=1)
    print(doc)
    return 0 if doc["inside_bounds"] == doc["runs"] else 1


def attribution():
    """the target workloads: every 64 x 64 run with an RTL measurement (CAL target stages, DV, H2)"""
    L = [a for a in _measured() if a[3] in ("CAL e1t", "CAL e4h", "CAL e2t", "DV", "H2") or (a[3] in ("CAL e4c", "CAL e4p") and ("64" in a[1].split("_")[1]))]
    M = pool_map(model_one, [(a[0], {}) for a in L])
    cnt = {}
    for st in E.STAGES:
        for r in csv.DictReader(open(os.path.join(CRES, f"e_{st}.csv"))):
            cnt[r["id"]] = (int(r.get("tile_wait_for_dma_cycles") or 0), int(r.get("tile_wait_for_read_out_cycles") or 0))
    for s in ("DV", "H2"):
        if os.path.exists(os.path.join(RES, f"rtl_{s}.csv")):
            cnt.update({r["id"]: (int(r["wait_dma"]), int(r["wait_read_out"])) for r in read(f"rtl_{s}.csv") if r["run"] == "run"})
    rows = []
    for (path, rid, rc, src), m in zip(L, M):
        if "model_cycles" not in m:
            continue
        wc = m["wait_by_class"]; tw = m["model_wait"]
        rows.append(dict(id=rid, source=src, rtl_cycles=rc, model_cycles=m["model_cycles"], scope=m["scope"], matrix_wait_cycles=tw, zero_wait=(tw == 0), unattributed=wc["unattributed"], unattributed_fraction=round(wc["unattributed"] / tw, 5) if tw else "",
                         sum_of_primary_classes=sum(wc.values()), **{"primary_" + k: v for k, v in wc.items()}, **{"secondary_" + k: v for k, v in m["secondary"].items()},
                         model_sequencer_wait_operand=m["model_wait_operand"], rtl_sequencer_wait_operand=cnt.get(rid, ("", ""))[0], model_sequencer_wait_read_out=m["model_wait_read_out"], rtl_sequencer_wait_read_out=cnt.get(rid, ("", ""))[1]))
    write("attribution.csv", rows)
    nz = [r for r in rows if not r["zero_wait"]]
    pair = [(r["model_sequencer_wait_operand"] + r["model_sequencer_wait_read_out"], r["rtl_sequencer_wait_operand"] + r["rtl_sequencer_wait_read_out"], r["rtl_cycles"]) for r in rows if r["rtl_sequencer_wait_operand"] != "" and not r["scope"]]
    d = sorted(abs(a - b) / c for a, b, c in pair)
    doc = dict(evidence="MODEL: every cycle a partition waits has one primary class (model/cycle/sched.py); the RTL harness's own two sequencer counters beside the model's", target_workloads=len(rows), with_zero_wait=len(rows) - len(nz),
               largest_unattributed_fraction=max([r["unattributed_fraction"] for r in nz] or [0]), above_1_percent=[r["id"] for r in nz if r["unattributed_fraction"] > 0.01], primary_sum_equals_total=all(r["sum_of_primary_classes"] == r["matrix_wait_cycles"] for r in rows),
               share_by_class={c: round(sum(r["primary_" + c] for r in rows) / max(1, sum(r["matrix_wait_cycles"] for r in rows)), 4) for c in SC.PRIMARY},
               sequencer_wait_against_rtl=dict(runs=len(pair), note="cycles the sequencer of a partition stands at the operand gate or at the read-out gate: model against the harness's counters, as a fraction of the run's total cycles",
                                               mean_abs_difference=round(sum(d) / max(1, len(d)), 4), p95=round(d[int(0.95 * len(d)) - 1], 4) if d else None, max=round(d[-1], 4) if d else None))
    json.dump(doc, open(os.path.join(RES, "attribution.json"), "w"), indent=1)
    print(doc)
    return 0 if not doc["above_1_percent"] and doc["primary_sum_equals_total"] else 1


# ---------------------------------------------------------------- sweeps (XB2 to XB6): MODEL
KBASES = ["kx64_stream", "kx64_small_m4", "kx64_weights", "kx64_result_heavy"]      # set K of the closure (CAL), 64 x 64
CAPS = {"512 KiB": 1024, "1 MiB": 2048, "2 MiB": 4096}
CENTRE = dict(cap="512 KiB", hw={}, policy={}, ext=dict(width=4, on=0, period=0, thr=0, latency=0, shared=False, feedback="none"), relax=())
XEXT = {"256 steady": dict(width=4), "128 steady": dict(width=2), "64 steady": dict(width=1), "256 gated 50 %, period 256": dict(width=4, on=128, period=256), "256 gated 50 %, period 4,096": dict(width=4, on=2048, period=4096),
        "256 random 50 %": dict(width=4, thr=128, seed=77)}
XWIDTH = {"256/256": {}, "256/128": dict(DONO=2), "256/64": dict(DONO=1), "128/128": dict(INGNI=2, DONO=2)}
XPOL = {"ahead 1": dict(ahead=1), "ahead 2": dict(ahead=2), "ahead 4": dict(ahead=4), "ahead unlimited": {}}
XDRAIN = {"eager": {}, "lazy 50 %": dict(drain=("lazy", 0.5)), "lazy 75 %": dict(drain=("lazy", 0.75)), "batched 2": dict(drain=("batch", 2)), "batched 4": dict(drain=("batch", 4))}


def sweep_points(exp):
    Lp = []
    def pt(base, name, **kw):
        c = dict(CENTRE, **{k: v for k, v in kw.items() if k in ("cap", "hw", "policy", "relax")}); c["ext"] = dict(CENTRE["ext"], **kw.get("ext", {}))
        Lp.append(dict(experiment=exp, base=base, point=name, factors=kw.get("factors", {}), **c))
    for b in KBASES:
        if exp == "XB2":
            for en in ("256 steady", "128 steady", "64 steady", "256 gated 50 %, period 4,096"):
                for pn, pol in XPOL.items():
                    pt(b, f"{pn}; {en}", policy=pol, ext=XEXT[en], factors=dict(refill_ahead=pn, external=en))
        elif exp == "XB3":
            for en in ("256 steady", "64 steady", "256 gated 50 %, period 4,096"):
                for dn, pol in XDRAIN.items():
                    pt(b, f"{dn}; {en}", policy=pol, ext=XEXT[en], factors=dict(drain=dn, external=en))
        elif exp == "XB4":
            for en in ("256 steady", "64 steady", "256 gated 50 %, period 4,096"):
                for rx in ("none",) + SC.RELAX:
                    pt(b, f"relaxed: {rx}; {en}", relax=() if rx == "none" else (rx,), ext=XEXT[en], factors=dict(relaxed_dependency_class=rx, external=en))
        elif exp == "XB5":
            for wn in ("256 steady", "128 steady", "64 steady"):
                pt(b, f"split link; {wn}", ext=XEXT[wn], factors=dict(feedback="(separate budgets per direction)", external=wn))
                for fb in ("none", "occupancy", "credits", "both"):
                    pt(b, f"shared link, feedback {fb}; {wn}", ext=dict(XEXT[wn], shared=True, feedback=fb), factors=dict(feedback=fb, external=wn + ", one budget for both directions"))
        elif exp == "XB6":
            for en, e in XEXT.items():
                pt(b, f"availability and width: {en}", ext=e, factors=dict(external=en))
            for lat in (0, 16, 64, 256):
                pt(b, f"request latency {lat}", ext=dict(latency=lat), factors=dict(request_latency=lat))
            for cn in CAPS:
                pt(b, f"capacity {cn}", cap=cn, factors=dict(capacity=cn))
            for wn, hw in XWIDTH.items():
                pt(b, f"DMA widths {wn}", hw=hw, factors=dict(dma_width=wn))
            for cn in CAPS:      # the cross of the three factors the one-at-a-time rows separate: capacity, availability, request latency (and refill-ahead with the latency)
                for en in ("256 steady", "64 steady", "256 gated 50 %, period 4,096"):
                    for lat in (0, 64, 256):
                        for pn in ("ahead 1", "ahead unlimited"):
                            pt(b, f"cross: {cn}; {en}; latency {lat}; {pn}", cap=cn, ext=dict(XEXT[en], latency=lat), policy=XPOL[pn], factors=dict(capacity=cn, external=en, request_latency=lat, refill_ahead=pn))
    return Lp


def _sweep_one(x):
    try:
        hw = dict(S.L1C, **V3); hw.update(L1DEPTH=CAPS[x["cap"]]); hw.update(x["hw"])
        tag = "_".join(f"{a}{v}" for a, v in sorted(x["hw"].items())) or "c"
        flat = D.derive(x["base"], f"{x['base']}__flat_{hw['L1DEPTH']}_{tag}", hw=hw, opts={}, out=os.path.join(WORK, "flat"), novector=False)
        w0 = WL.load(flat)
        plan = PL.make_plan(w0, x["policy"])
        e = x["ext"]
        w = PL.apply(w0, plan, dict(words_per_cycle=e["width"], on=e.get("on", 0), period=e.get("period", 0)))
        ext = SC.Ext(width=e["width"], on=e.get("on", 0), period=e.get("period", 0), thr=e.get("thr", 0), seed=e.get("seed", 1), latency=e.get("latency", 0), shared=e.get("shared", False), feedback=e.get("feedback", "none"))
        r = SC.run(w, ext=ext, relax=x["relax"], kl=KL)
        lg = LG.check(w)
        return dict(experiment=x["experiment"], base=x["base"], point=x["point"], **x["factors"], l1_capacity=x["cap"], model_cycles=r["total_cycles"], finished=r["finished"], matrix_wait=r["matrix_wait_cycles"], utilisation=round(r["matrix_utilisation"], 5),
                    plan_legal=lg["legal"], **{"wait_" + k: v for k, v in r["wait_by_class"].items()}, live_words_max=r["live_words_max"], live_words_mean=round(r["live_words_mean"], 1), refills=plan["statistics"]["refills"],
                    drains_released_early=plan["statistics"]["drains_released_early_for_space"], system_last_done=r["system_last_done"], workload_sha256=WL.digest(w)[:16])
    except Exception as e:
        return dict(experiment=x["experiment"], base=x["base"], point=x["point"], **x["factors"], l1_capacity=x["cap"], error=str(e)[-200:])


def sweep(exps):
    for n, s in E.CSPECS.items():
        ID.BASES.setdefault(n, (E.WC.SUITE, n, {}, s["what"]))
    for b in KBASES:
        E.prepare_base(b)
    old = [r for r in read("xb.csv") if r["experiment"] not in exps] if os.path.exists(os.path.join(RES, "xb.csv")) else []
    pts = [x for e in exps for x in sweep_points(e)]
    for hw_key in sorted({(x["base"], x["cap"], json.dumps(x["hw"], sort_keys=True)) for x in pts}):      # the flat workloads one after the other, before the pool
        _sweep_one(dict(next(x for x in pts if (x["base"], x["cap"], json.dumps(x["hw"], sort_keys=True)) == hw_key), relax=("operand_arrival",)))
    rows = pool_map(_sweep_one, pts)
    write("xb.csv", old + rows)
    for e in exps:
        q = [r for r in rows if r["experiment"] == e]
        print(e, len(q), "runs,", sum(1 for r in q if "error" in r and r["error"]), "errors,", sum(1 for r in q if r.get("finished") is False), "unfinished")
    return 0


# ---------------------------------------------------------------- XB7: ranking, model against RTL
def rank():
    out = {}
    for s in ("DV", "H2"):
        f = os.path.join(RES, f"val_{s}.csv")
        if not os.path.exists(f):
            continue
        R = [r for r in read(f"val_{s}.csv") if r["kind"] == "capacity" and r["policy"] in RANKED and r.get("error", "") != ""]
        res = {}
        for x in ("x128", "x256g"):
            bases = sorted({r["base"] for r in R if r["ext"] == x})
            full = [b for b in bases if all(any(r["base"] == b and r["ext"] == x and r["policy"] == p for r in R) for p in RANKED)]
            get = lambda b, p, k: int(next(r for r in R if r["base"] == b and r["ext"] == x and r["policy"] == p)[k])
            gm = lambda v: math.exp(sum(math.log(a) for a in v) / len(v))
            rel = {p: dict(rtl=round(gm([get(b, p, "rtl_cycles") / get(b, "P0_static", "rtl_cycles") for b in full]), 5), model=round(gm([get(b, p, "model_cycles") / get(b, "P0_static", "model_cycles") for b in full]), 5)) for p in RANKED} if full else {}
            pairs = [(p, q) for i, p in enumerate(RANKED) for q in RANKED[i + 1:]]
            agree = tie = wrong = 0; dis = []
            err = [abs(float(r["error"])) for r in R if r["ext"] == x]
            unc = (sum(err) / len(err)) if err else 0.0
            for b in full:
                for p, q in pairs:
                    dm = get(b, p, "model_cycles") / get(b, q, "model_cycles") - 1; dr = get(b, p, "rtl_cycles") / get(b, q, "rtl_cycles") - 1
                    if abs(dm) <= unc and abs(dr) <= unc:
                        tie += 1
                    elif (dm > 0) == (dr > 0) and abs(dm) > 0 and abs(dr) > 0:
                        agree += 1
                    else:
                        wrong += 1; dis.append(dict(workload=b, a=p, b=q, model_difference=round(dm, 4), rtl_difference=round(dr, 4)))
            res[EXTS[x][3]] = dict(workloads=len(full), mean_abs_model_error=round(100 * unc, 3), relative_to_static_geometric_mean=rel, model_order=sorted(rel, key=lambda p: rel[p]["model"]), rtl_order=sorted(rel, key=lambda p: rel[p]["rtl"]),
                                   pairs=dict(total=len(full) * len(pairs), both_within_model_error=tie, same_direction=agree, direction_differs=wrong), disagreements=sorted(dis, key=lambda d: -abs(d["rtl_difference"]))[:20],
                                   largest_rtl_gain_over_static={p: round(min(get(b, p, "rtl_cycles") / get(b, "P0_static", "rtl_cycles") for b in full) - 1, 4) for p in RANKED} if full else {},
                                   largest_rtl_loss_over_static={p: round(max(get(b, p, "rtl_cycles") / get(b, "P0_static", "rtl_cycles") for b in full) - 1, 4) for p in RANKED} if full else {})
        out[s] = res
    json.dump(dict(evidence="MODEL and RTL-SIMULATED totals of the same plans (the eight ranked policies are static plans, so the RTL executes each of them); a pair of policies counts as indistinguishable when both differences are inside the model's mean "
                            "absolute error on those runs", sets=out), open(os.path.join(RES, "rank.json"), "w"), indent=1)
    for s, r in out.items():
        for x, v in r.items():
            print(s, x, v["workloads"], "workloads; model order", v["model_order"], "| RTL order", v["rtl_order"], "| pairs", v["pairs"])
    return 0


# ---------------------------------------------------------------- one example on three layers
def example():
    W5.register()
    out = {}
    for x in (dict(id="example__dv64_06_weight__c_ref", base="dv64_06_weight", kind="closed", hw={}, export="tiles"),
              dict(id="example__dv64_06_weight__k_P0_static_x64", base="dv64_06_weight", kind="capacity", hw=dict(L1DEPTH=VAL_L1DEPTH), policy="P0_static", ext="x64", export="tiles")):
        p = derive(x); w = WL.load(p); v = WorkloadView(w)
        rf = RF.roofline(v, frequency_hz=1.0e9); b = MB.bounds(v); m = SC.run(w, kl=KL)
        P.build_cpp(P.config_for(w["hardware"])); r = S.run(p, outdir=os.path.join(WORK, "runs", x["id"]))
        out[x["id"]] = dict(workload=dict(file=os.path.relpath(p, ROOT), sha256=WL.digest(w)[:16], what=w["description"]), configuration=dict(v.cfg.summary(), digest=v.cfg.digest()),
                            analytical=dict(evidence="ANALYTICAL", useful_macs=v.useful_macs, roofs_macs_per_cycle={k: round(a, 2) for k, a in rf["roofs_macs_per_cycle"].items()}, roofline_macs_per_cycle=round(rf["roofline_macs_per_cycle"], 2), binding_roof=rf["binding_roof"],
                                            roofline_cycles=round(rf["roofline_cycles"], 1), lower_bound_cycles=b["lower"], lower_terms=b["lower_terms"], upper_bound_cycles=b["upper"], traffic_bytes=rf["traffic"]["total_bytes"],
                                            arithmetic_intensity_macs_per_byte={k: (round(a, 3) if a else None) for k, a in rf["traffic"]["arithmetic_intensity_macs_per_byte"].items()}, reuse=rf["traffic"]["reuse"], projection=rf["projection"]),
                            cycle_model=dict(evidence="MODEL (calibrated)", total_cycles=m["total_cycles"], rate_macs_per_cycle=round(v.useful_macs / m["total_cycles"], 2), matrix_wait_cycles=m["matrix_wait_cycles"],
                                             wait_by_class={k: a for k, a in m["wait_by_class"].items() if a}, secondary={k: a for k, a in m["secondary"].items() if a}),
                            rtl=dict(evidence="RTL-SIMULATED", passed=bool(r["passed"]), total_cycles=r["total_cycles"], rate_macs_per_cycle=round(v.useful_macs / r["total_cycles"], 2), l0_reference_wrong=r.get("l0_reference_wrong"), l1_reference_wrong=r.get("l1_reference_wrong")),
                            comparison=dict(model_error=round(m["total_cycles"] / r["total_cycles"] - 1, 5), lower_bound_le_rtl=b["lower"] <= r["total_cycles"], rtl_le_upper_bound=(b["upper"] is None or r["total_cycles"] <= b["upper"]),
                                            measured_over_roofline=round(v.useful_macs / r["total_cycles"] / rf["roofline_macs_per_cycle"], 4)))
    json.dump(dict(head=git_head(), sources={p: sha(p) for p in FROZEN_FILES}, runs=out), open(os.path.join(RES, "example.json"), "w"), indent=1)
    print(json.dumps({k: (v["analytical"]["lower_bound_cycles"], v["cycle_model"]["total_cycles"], v["rtl"]["total_cycles"], v["analytical"]["upper_bound_cycles"]) for k, v in out.items()}, indent=1))
    return 0


def main():
    a = sys.argv[1:]
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 6
    if a[:1] == ["manifest"]:
        return manifest()
    if a[:1] == ["matrix"]:
        return matrix()
    if a[:1] == ["cal"]:
        return cal()
    if a[:1] == ["rtl"] and a[1:2] in (["DV"], ["H2"]):
        return rtl(a[1], jobs)
    if a[:1] == ["validate"] and a[1:2] in (["DV"], ["H2"]):
        return validate(a[1])
    if a[:1] == ["freeze"]:
        return freeze()
    if a[:1] == ["analytic"]:
        return analytic()
    if a[:1] == ["attribution"]:
        return attribution()
    if a[:1] == ["sweep"]:
        return sweep([x for x in a[1:] if x.startswith("XB")] or ["XB2", "XB3", "XB4", "XB5", "XB6"])
    if a[:1] == ["rank"]:
        return rank()
    if a[:1] == ["example"]:
        return example()
    if a[:1] == ["run"] and len(a) > 1:
        r = SC.run(WL.load(a[1]), kl=KL)
        print(json.dumps({k: v for k, v in r.items() if k != "times"}, indent=1)); return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main())
