#!/usr/bin/env python3
"""PE-2 stage 1: the existing-engine compatibility BASELINE (docs/131 item 4; preregistration docs/132). The engine is the pinned, UNMODIFIED
rtl/matrix/mx_stream.v (with mx_cell, win2f32, mx_feed), built from the read-only snapshot of the tag; no functional RTL is written or changed.

    python3 tools/pe2_s1.py list             the preregistered matrices -> results/pe2_s1/plan.json
    python3 tools/pe2_s1.py sim [ids...]     simulation runs of the plan (each once; ledgered; budget 64 runs)
    python3 tools/pe2_s1.py formal [names]   formal checks of the plan (ledgered; budget 8 solver-hours; 3600 s per check; a timeout is never rerun)
    python3 tools/pe2_s1.py dev-sim <id> | dev-formal <name> <depth> <timeout>     development runs: LEDGERED AND COUNTED

Simulation = the pinned engine bench of the snapshot (legacy/tb/p51.py, tb/mx/tb_mxs.sv: every result row is compared bit for bit with the imported
reference model by the bench), configuration full_streaming (NC = 2), with the bench's own build and run functions; build directories are outside the snapshot.
"""
import hashlib, json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import vinfra as V  # noqa: E402
STAGE = "pe2_s1"
RES = os.path.join(ROOT, "results", STAGE)
BUDGET = dict(sim=64, formal=8 * 3600)
TIMEOUT = 3600
CFG = "full_streaming"
SIM_SOURCES = ["rtl/matrix/mx_stream.v", "rtl/matrix/mx_feed.v", "rtl/matrix/mx_cell.v", "rtl/matrix/win2f32.v", "rtl/epilogue/drain_fwd.v", "legacy/tb/mx/tb_mxs.sv", "legacy/tb/p51.py", "legacy/model/aixv2/numerics.py"]
FV = dict(top="mxs_fv", sources=["formal/pe2_s1/mxs_fv.sv", "build/pin_pe1_5/rtl/matrix/mx_stream.v", "build/pin_pe1_5/rtl/matrix/mx_cell.v", "build/pin_pe1_5/rtl/matrix/win2f32.v"])
PROV = {"a_reset": "harness: the engine is reset in the first cycle (S1_RST_FREE: and may be reset again at any time)",
        "a_shape0": "the engine's job contract: 1 <= m <= R (FULL) or R/2 (SPLIT), 1 <= k <= KMAX, 1 <= n <= C (aix-arch docs/50; asserted by the workload generator legacy/tb/p51.py build_workload)",
        "a_shape1": "the same contract for partition 1 (m <= R/2)"}


def extra_runs(T):
    """beyond the bench's own regression suite (8 x 8 and smaller): the scales later stages regress at. T = the snapshot bench's tiles()"""
    rnd = lambda mm, kk, nn, **k: dict(count=10, m=[1, mm], k=[1, kk], n=[1, nn], res="fresh", **k)
    X = []
    for R, cnt in ((16, 8), (64, 4)):
        H, K, p = R // 2, 128, f"s{R}_"
        r = lambda id, wl, opts=None, seed=1: dict(id=p + id, R=R, C=R, KMAX=K, F=4, workload=wl, opts=opts or {}, seed=seed, cyc=True, group=f"{R}x{R}")
        X.append(r("stream_full", T(cnt, R, K, R)))
        X.append(r("split_shared", T(cnt, H, K, R, full=0, split_both=True, shared=1)))
        X.append(r("special_irregular", dict(seed=61, kind="special", segs=[dict(full=1, parts={"0": [rnd(R, K, R)]})])))
        X.append(r("mode_transitions", dict(seed=62, segs=[dict(full=1, parts={"0": [dict(rnd(R, K, R), count=4)]}), dict(full=0, parts={"0": [dict(rnd(H, K, R), count=4)], "1": [dict(rnd(H, K, R), count=4)]}),
                                                         dict(full=1, parts={"0": [dict(rnd(R, K, R), count=4)]})])))
        X.append(r("stalls_backpressure", dict(seed=63, segs=[dict(full=1, parts={"0": [rnd(R, K, R)]}), dict(full=0, parts={"0": [rnd(H, K, R)], "1": [rnd(H, K, R)]})]), dict(stall=1, sinkmode=1, sinkp=10), 64))
        X.append(r("reset_mid_run", dict(seed=65, segs=[dict(full=1, parts={"0": [rnd(R, K, R)]}), dict(full=0, parts={"0": [rnd(H, K, R)], "1": [rnd(H, K, R)]})]), dict(rst=157 if R == 16 else 611)))
        if R == 16:
            X.append(r("resident_weight", T(12, R, 64, R, res="weight")))
            X.append(r("wide_exponents", dict(seed=66, kind="wide", segs=[dict(full=1, parts={"0": [rnd(R, K, R)]})])))
    return X


def formal_plan():
    base = dict(FV, params={}, provenance=PROV, timeout=TIMEOUT)
    e = lambda a, c, u=3: dict(asserts=a, assumes=u, covers=c)
    return [dict(base, name="f1_bmc", defines=[], mode="bmc", depth=20, expect=e(16, 5)),
            dict(base, name="f2_cover", defines=[], mode="cover", depth=20, expect=e(16, 5)),
            dict(base, name="f3_canary", defines=["S1_CANARY"], mode="bmc", depth=20, expect=e(17, 5), want="FAIL"),
            dict(base, name="f4_reset_bmc", defines=["S1_RST_FREE"], mode="bmc", depth=16, expect=e(16, 6)),
            dict(base, name="f5_reset_cover", defines=["S1_RST_FREE"], mode="cover", depth=16, expect=e(16, 6)),
            dict(base, name="f6_induction", defines=[], mode="induction", depth=8, expect=e(16, 5))]


def contingency_plan():
    """recorded in docs/132 addition 1 BEFORE execution, after f1_bmc (depth 20) timed out: the same properties at a shallower bound. Different checks
    (a weaker claim), not reruns: the TIMEOUT of f1_bmc stands and that check is never run again."""
    base = dict(FV, params={}, provenance=PROV, timeout=TIMEOUT)
    return [dict(base, name="cf1_bmc_d12", defines=[], mode="bmc", depth=12, expect=dict(asserts=16, assumes=3, covers=5)),
            dict(base, name="cf2_reset_bmc_d10", defines=["S1_RST_FREE"], mode="bmc", depth=10, expect=dict(asserts=16, assumes=3, covers=6)),
            dict(base, name="cf3_cover_d12", defines=[], mode="cover", depth=12, expect=dict(asserts=16, assumes=3, covers=5)),
            dict(base, name="cf4_reset_cover_d10", defines=["S1_RST_FREE"], mode="cover", depth=10, expect=dict(asserts=16, assumes=3, covers=6))]


def child(payload):
    r = subprocess.run([sys.executable, os.path.abspath(__file__), "_child", json.dumps(payload)], capture_output=True, text=True, cwd=V.SNAP)
    for l in r.stdout.splitlines()[::-1]:
        if l.startswith("@@"):
            return json.loads(l[2:])
    return dict(error=(r.stdout + r.stderr)[-1500:])


def _child(x):
    sys.path.insert(0, os.path.join(V.SNAP, "legacy", "tb"))
    import p51
    if x["what"] == "suite":
        S = p51.regress_suite() + extra_runs(p51.tiles)
        for s in S:
            s["cyc"] = True                                # the per-cycle record of every run is kept (hash): cycle identity for later stages
        print("@@" + json.dumps(S)); return
    run = x["run"]; work = x["work"]; os.makedirs(work, exist_ok=True); os.makedirs(x["obj"], exist_ok=True)      # (Verilator creates one directory level only)
    exe = p51.build(run["R"], run["C"], run["KMAX"], p51.CONFIGS[CFG], run.get("F", 4), mdir=os.path.join(x["obj"], f"obj_{run['R']}x{run['C']}x{run['KMAX']}_f{run.get('F', 4)}"))
    r = p51.run_one(run, CFG, work, exe=exe)
    h = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest() if os.path.exists(p) else None
    pfx = os.path.join(work, f"{run['id']}.{CFG}")
    print("@@" + json.dumps(dict(ok=r["ok"], errors=r["errors"], cnt=r["cnt"], wall=r["wall"], tiles=len(r["wl"].get("tiles", [])) if isinstance(r["wl"], dict) else None,
                                 sha_events=h(pfx + ".ev"), sha_cycles=h(pfx + ".cyc"), sha_vectors=h(os.path.join(work, run["id"] + ".vec")), sim_cmd=r["sim_cmd"])))


def suite():
    S = child(dict(what="suite"))
    assert isinstance(S, list), S
    return S


def plan():
    S = suite(); os.makedirs(RES, exist_ok=True)
    json.dump(dict(what="stage 1: preregistered simulation runs and formal checks, written before any study run", budget=BUDGET, timeout_seconds=TIMEOUT, configuration=CFG,
                   simulation=[dict(id=s["id"], R=s["R"], C=s["C"], KMAX=s["KMAX"], F=s.get("F", 4), opts=s["opts"], seed=s["seed"], source="snapshot regress_suite()" if not s["id"].startswith("s") or s["group"] == "" else "stage 1 scale runs",
                                    workload_sha=hashlib.sha256(json.dumps(s["workload"], sort_keys=True).encode()).hexdigest()[:16]) for s in S],
                   formal=[{k: v for k, v in f.items() if k != "provenance"} for f in formal_plan()], assumption_provenance=PROV), open(os.path.join(RES, "plan.json"), "w"), indent=1)
    print(len(S), "simulation runs;", len(formal_plan()), "formal checks")


def sim(ids, kind="study"):
    led = V.Ledger(STAGE, BUDGET); S = {s["id"]: s for s in suite()}
    done = {e["name"] for e in led.lines() if e["event"] == "planned" and e["kind"] == "sim" and e.get("run_kind") == "study"}
    for i in (ids or list(S)):
        if kind == "study" and i in done:
            continue
        s = S[i]
        m = V.manifest(STAGE, "sim__" + i + ("" if kind == "study" else "__dev"), [os.path.join(V.SNAP, p) for p in SIM_SOURCES],
                       dict(run={k: s[k] for k in ("id", "R", "C", "KMAX", "opts", "seed")}, F=s.get("F", 4), configuration=CFG, workload=s["workload"]), f"python3 tools/pe2_s1.py sim {i}")
        rid = led.plan("sim", m["key"], 1, dict(name=i, run_kind=kind, manifest=m["name"]))
        r = child(dict(what="run", run=s, work=os.path.join(ROOT, "build", STAGE, "sim", kind), obj=os.path.join(ROOT, "build", STAGE, "obj")))
        out = "ERROR" if "error" in r else "PASS" if r["ok"] and not r["errors"] else "FAIL"
        led.result(rid, m["key"], out, 1, dict(name=i, **r))
        print(i, out, r.get("wall"), flush=True)


def formal(names, dev=None):
    led = V.Ledger(STAGE, BUDGET)
    done = {e["name"] for e in led.lines() if e["event"] == "planned" and e["kind"] == "formal"}
    for f in formal_plan():
        if names and f["name"] not in names:
            continue
        if dev:
            f = dict(f, name=f["name"] + f"__dev_d{dev[0]}", depth=dev[0], timeout=dev[1])
        elif f["name"] in done:
            continue
        r = V.formal_check(led, f)
        print(f["name"], r["outcome"], r.get("seconds"), r.get("findings") or r.get("asserts_failed") or r.get("covers_unreached") or r.get("error") or "", flush=True)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "_child":
        _child(json.loads(a[1]))
    elif a[0] == "list":
        plan()
    elif a[0] == "sim":
        sim(a[1:])
    elif a[0] == "formal":
        formal(a[1:])
    elif a[0] == "formal-contingency":
        led = V.Ledger(STAGE, BUDGET)
        for f in contingency_plan():
            if f["name"] in a[1:]:
                r = V.formal_check(led, f); print(f["name"], r["outcome"], r.get("seconds"), r.get("asserts_failed") or r.get("findings") or "", flush=True)
    elif a[0] == "dev-sim":
        sim([a[1]], kind="dev")
    elif a[0] == "dev-formal":
        formal([a[1]], dev=(int(a[2]), int(a[3])))
