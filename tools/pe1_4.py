#!/usr/bin/env python3
"""PE-1.4, every step: `make pe1_4` (docs/29 to docs/34).

    python3 tools/pe1_4.py [step ...] [--jobs N]
        steps: baseline manifest unit bugs protocol screen reduced target target_added heldout formal synth regression audit versions summary
        quick  = baseline unit(quick) protocol(quick) reduced(subset, against the record)      what CI runs
Results in results/pe1_4/. Every step writes its own files and can be run alone; `summary` evaluates the acceptance criteria from them.
`manifest` writes the fixed list of every experiment stage; it is committed before the stages run.
"""
import csv, gzip, hashlib, json, os, subprocess, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
RES = os.path.join(ROOT, "results", "pe1_4")
PY = sys.executable
STEPS = ["baseline", "manifest", "unit", "bugs", "protocol", "screen", "reduced", "target", "target_added", "heldout", "formal", "synth", "regression", "ci_equivalents", "audit", "versions", "summary"]
TAG = "pe1_3-baseline"
QUICK_BASES = ("r16_m1_fresh", "r16_m4_resident", "r16_proxy_grouped_expert", "r16_proxy_attention_like")


def sh(*a, **k):
    return subprocess.run(list(a), cwd=ROOT, capture_output=True, text=True, **k)


def wcsv(path, rows):
    keys = []
    for r in rows:
        for k in r:
            if k not in keys and not k.startswith("_"):
                keys.append(k)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore"); w.writeheader(); w.writerows(rows)


def baseline():
    """the PE-1.3 baseline: the tag, what changed since, the recorded results of the earlier phases still in place"""
    commit = sh("git", "rev-list", "-n", "1", TAG).stdout.strip()
    ch = [l.split("\t") for l in sh("git", "diff", "--name-status", TAG, "--").stdout.splitlines()]
    hist = [p for st, p in [(c[0], c[-1]) for c in ch] if p.startswith(("results/pe0", "results/pe1_1", "results/pe1_2", "results/pe1_3", "results/aix_arch"))]
    man = sh(PY, "tools/migrate.py", "check").returncode == 0
    cfg = [p for st, p in [(c[0], c[-1]) for c in ch] if p.startswith("config/") and p != "config/schema.yaml" and st != "A"]
    s3 = json.load(open(os.path.join(ROOT, "results", "pe1_3", "summary.json")))
    tags = {t: sh("git", "rev-list", "-n", "1", t).stdout.strip() for t in ("pe0-baseline", "pe1_1-baseline", "pe1_2-baseline", "pe1_3-baseline")}
    doc = dict(tag=TAG, baseline_commit=commit, head=sh("git", "rev-parse", "HEAD").stdout.strip(), tags=tags, historical_result_files_changed=hist, imported_files_unchanged=man, historical_configurations_changed=cfg,
               pe1_3_acceptance=f"{sum(1 for c in s3['acceptance'] if c['met'])} of {len(s3['acceptance'])}" if "acceptance" in s3 else None,
               files_added=sorted(c[-1] for c in ch if c[0] == "A")[:400], files_modified=sorted(c[-1] for c in ch if c[0] == "M"),
               preserved=not hist and man and not cfg)
    json.dump(doc, open(os.path.join(RES, "baseline.json"), "w"), indent=1)
    print(f"baseline {commit[:12]} ({TAG}); historical results untouched: {not hist}; imported files untouched: {man}; historical configurations untouched: {not cfg}")
    return doc["preserved"]


def manifest():
    import pe1_4_dse as S, pe1_4_wl as W4, l1_unit as U, pe1_4_bugs as BG, pe1_4_protocol as PR
    fsha = lambda p: hashlib.sha256(open(os.path.join(ROOT, p), "rb").read()).hexdigest()[:16]
    doc = dict(
        note="the fixed lists of the PE-1.4 experiment stages, written before the stages run (docs/29 section 6). A PROXY is a traffic pattern, not an implemented capability",
        planned_upper_bounds=dict(S0_unit_grid_runs=400, S1_points=1500, S2_reduced_runs=400, S3_target_runs=60, held_out_runs=40),
        S0_unit=dict(runs=len(U.GRID) * len(U.SEEDS), grid=[dict(point=n, **dict(U.HW, **h)) for n, h in U.GRID], seeds=U.SEEDS, directed=sorted(U.directed()), generator="SplitMix64, tools/l1_unit.py"),
        seeded_bugs={n: dict(file=b[0], what=b[3], obligation=b[4], grid_points=b[5], directed_tests=b[6]) for n, b in BG.BUGS.items()},
        protocol=dict(points=PR.POINTS, scenarios="the 20 scenarios of tools/bidir.py (PE-1.3), unchanged stimuli"),
        S1_screen=dict(points=len(S.screen_list()), centre=S.S1_HW, families=S.FAMILIES, hardware_points=[dict(factor=f, point=l, hardware=h, port0=c, link=lk, system_traffic=sy) for f, l, h, c, lk, sy in S.screen_points()]),
        workloads={n: dict(set=s["set"], scale=s["scale"], proxy=s["proxy"], m=s["m"], residency=s["residency"], held_out=s["held_out"], what=s["what"], specification=s["spec"]) for n, s in W4.specs().items()},
        l1_centre=S.L1C, l1_hardware_points=S.HPOINTS,
        stages={st: [dict(id=x["id"], experiment=x["experiment"], base=x["base"], hardware=x["hardware"], kw=x["kw"]) for x in S.experiments(st)] for st in ("reduced", "target", "heldout")},
        sources={p: fsha(p) for p in ("tools/pe1_4_dse.py", "tools/pe1_4_wl.py", "tools/l1_unit.py", "tools/pe1_4_bugs.py", "tools/pe1_4_protocol.py", "sim/cpp/l1_sim.cpp", "rtl/l1/l1_top.v", "rtl/l1/l1_rd.v", "rtl/l1/l1_wr.v", "rtl/l1/l1_xbar.v", "rtl/l1/l1_bank.v")})
    doc["counts"] = dict(S0=doc["S0_unit"]["runs"], S0_directed=len(doc["S0_unit"]["directed"]), S1=doc["S1_screen"]["points"], **{k: len(v) for k, v in doc["stages"].items()})
    json.dump(doc, open(os.path.join(RES, "manifest.json"), "w"), indent=1)
    c = doc["counts"]
    print(f"manifest: S0 {c['S0']} grid runs + {c['S0_directed']} directed, S1 {c['S1']} points, S2 {c['reduced']} runs, S3 {c['target']} runs, held out {c['heldout']} runs")
    return c["S0"] <= 400 and c["S1"] <= 1500 and c["reduced"] <= 400 and c["target"] <= 60 and c["heldout"] <= 40


def unit(jobs, quick=False):
    out = os.path.join(RES, "unit.json") if not quick else os.path.join(ROOT, "build", "pe1_4_unit_quick.json")
    r = sh(PY, "tools/l1_unit.py", "--out", out, "--jobs", str(jobs), *(["--quick"] if quick else []))
    print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-400:])
    if quick and r.returncode == 0:      # the stimuli are those recorded
        rec = {(x["point"], x["seed"]): x for x in json.load(open(os.path.join(RES, "unit.json")))["rows"]}
        now = json.load(open(out))["rows"]
        same = all(rec[(x["point"], x["seed"])]["stimulus_sha256"] == x["stimulus_sha256"] and rec[(x["point"], x["seed"])]["cycles"] == x["cycles"] for x in now)
        print(f"   stimuli and cycle counts identical to the record: {same} ({len(now)} runs)")
        return same
    return r.returncode == 0


def bugs():
    r = sh(PY, "tools/pe1_4_bugs.py", "--out", os.path.join(RES, "seeded_bugs.json"))
    print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-400:])
    return r.returncode == 0


def protocol(quick=False):
    out = os.path.join(RES, "protocol") if not quick else os.path.join(ROOT, "build", "pe1_4_protocol_quick")
    r = sh(PY, "tools/pe1_4_protocol.py", "--out", out, *(["--quick"] if quick else []))
    print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-400:])
    if quick and r.returncode == 0:
        rec = {(x["point"], x["scenario"]): x for x in json.load(open(os.path.join(RES, "protocol", "protocol.json")))["rows"]}
        now = json.load(open(os.path.join(out, "protocol.json")))["rows"]
        same = all(rec[(x["point"], x["scenario"])]["log_sha256"] == x["log_sha256"] and rec[(x["point"], x["scenario"])]["stimulus_sha256"] == x["stimulus_sha256"] for x in now)
        print(f"   protocol logs identical to the record: {same} ({len(now)} runs)")
        return same
    return r.returncode == 0


def screen(jobs):
    import pe1_4_dse as S, l1_unit as U
    t0 = time.time()
    A = S.screen_list()
    from concurrent.futures import ThreadPoolExecutor
    hws = []
    for a in A:
        h = dict(S.S1_HW, **a[2])
        if h not in hws:
            hws.append(h)
    with ThreadPoolExecutor(max(1, jobs // 2)) as ex:      # the benches of the hardware points (a build uses two cores)
        list(ex.map(U._try_build, hws))
    with ThreadPoolExecutor(jobs) as ex:
        rows = list(ex.map(S.screen_one, A))
    wcsv(os.path.join(RES, "screening.csv"), rows)
    bad = [r for r in rows if not r["passed"]]
    print(f"screening: {len(rows)} points on {len(hws)} hardware points in {time.time() - t0:.0f} s; {len(bad)} fail")
    for r in bad[:10]:
        print("   FAIL", r["factor"], r["point"], r["traffic"], r.get("messages") or r.get("errors"))
    return not bad


def stage(name, jobs, subset=None):
    import pe1_4_dse as S, ingress_dse as ID, pe1_4_wl as W4
    t0 = time.time()
    L = S.experiments(name)
    if subset:
        L = [x for x in L if subset(x)]
    for b in sorted({x["base"] for x in L}):      # the bases are generated one after the other (the imported generator is not reentrant)
        try:
            W4.prepare(b) if b in S.SPECS else ID.base_path(b)
        except Exception as e:
            print("   base", b, "could not be prepared:", str(e)[-300:])
    paths = {}
    for x in L:                                    # so are the derived workloads (shared files) and the first use of every hardware point (its build)
        try:
            paths[x["id"]] = S.derive(x)
        except Exception as e:
            paths[x["id"]] = None; print("   derive", x["id"], str(e)[-200:])
    import pe_run as P, workload as WL
    seen = set()
    for x in L:
        if paths[x["id"]]:
            cfg = P.config_for(WL.load(paths[x["id"]])["hardware"])
            if cfg not in seen:
                seen.add(cfg); P.build_cpp(cfg)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(jobs) as ex:
        rows = list(ex.map(lambda x: S.one(x, paths[x["id"]]) if paths[x["id"]] else S.one(x), L))
    out = os.path.join(RES, f"{name}.csv") if not subset else os.path.join(ROOT, "build", f"pe1_4_{name}_quick.csv")
    wcsv(out, rows)
    if not subset:
        json.dump({r["id"]: r.get("_raw") for r in rows if "id" in r}, gzip.open(os.path.join(RES, f"{name}_counters.json.gz"), "wt"), separators=(",", ":"))
    ok = sum(1 for r in rows if r["passed"])
    print(f"{name}: {len(rows)} runs on {len(seen)} hardware points, {ok} pass, in {time.time() - t0:.0f} s")
    for r in rows:
        if not r["passed"]:
            print("   FAIL", r.get("id"), r.get("errors"))
    if subset:      # CI: the cycle counts are those recorded
        rec = {r["id"]: r for r in csv.DictReader(open(os.path.join(RES, f"{name}.csv")))}
        same = all(str(r["cycles"]) == rec[r["id"]]["cycles"] and str(r["total_cycles"]) == rec[r["id"]]["total_cycles"] for r in rows)
        print(f"   cycle counts identical to the record: {same}")
        return ok == len(rows) and same
    return ok == len(rows)


def main():
    a = sys.argv[1:]
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 6
    steps = [x for x in a if x in STEPS or x == "quick"] or STEPS
    os.makedirs(RES, exist_ok=True)
    ok = True
    if "quick" in steps:
        import pe1_4_dse as S
        if not os.environ.get("PE_NO_GIT"):      # the container of tools/docker has no git: the baseline step is skipped there
            ok &= baseline()
        ok &= unit(jobs, quick=True); ok &= protocol(quick=True)
        ok &= stage("reduced", jobs, subset=lambda x: x["base"] in QUICK_BASES and x["hardware"] in (S.CENTRE, S.SP) and x["experiment"] in ("small_m", "proxy", "proxy_with_system_port_traffic"))
        return 0 if ok else 1
    for s in steps:
        print(f"== {s}", flush=True)
        if s == "baseline": ok &= baseline()
        elif s == "manifest": ok &= manifest()
        elif s == "unit": ok &= unit(jobs)
        elif s == "bugs": ok &= bugs()
        elif s == "protocol": ok &= protocol()
        elif s == "screen": ok &= screen(jobs)
        elif s in ("reduced", "target", "target_added", "heldout"): ok &= stage(s, jobs if not s.startswith("target") else min(jobs, 4))
        else:
            import pe1_4_more as MORE
            ok &= bool(getattr(MORE, s)(jobs))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
