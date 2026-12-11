#!/usr/bin/env python3
"""PE-1.3, every step: `make pe1_3` (docs/23 to docs/28).

    python3 tools/pe1_3.py [step ...] [--jobs N]
        steps: baseline unit protocol rx screen reduced target heldout formal synth regression traces versions summary
        quick  = baseline unit(quick) protocol(quick) rx reduced(subset)      what CI runs
Results in results/pe1_3/. Every step writes its own files and can be run alone; `summary` evaluates the acceptance criteria from them.
"""
import csv, json, os, subprocess, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
RES = os.path.join(ROOT, "results", "pe1_3")
PY = sys.executable
STEPS = ["baseline", "unit", "protocol", "rx", "screen", "reduced", "target", "heldout", "formal", "synth", "regression", "traces", "versions", "summary"]
TAG = "pe1_2-baseline"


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
    """the PE-1.2 baseline: the tag, what changed since, the recorded PE-1.2 results still in place"""
    commit = sh("git", "rev-list", "-n", "1", TAG).stdout.strip()
    ch = [l.split("\t") for l in sh("git", "diff", "--name-status", TAG, "--").stdout.splitlines()]
    hist = [p for st, p in [(c[0], c[-1]) for c in ch] if p.startswith(("results/pe0", "results/pe1_1", "results/pe1_2", "results/aix_arch"))]
    man = sh(PY, "tools/migrate.py", "check").returncode == 0
    cfg = [p for st, p in [(c[0], c[-1]) for c in ch] if p.startswith("config/") and p != "config/schema.yaml" and st != "A"]
    s2 = json.load(open(os.path.join(ROOT, "results", "pe1_2", "summary.json")))
    doc = dict(tag=TAG, baseline_commit=commit, head=sh("git", "rev-parse", "HEAD").stdout.strip(), historical_result_files_changed=hist, imported_files_unchanged=man, historical_configurations_changed=cfg,
               pe1_2_acceptance=f"{sum(1 for c in s2['acceptance'] if c['met'])} of {len(s2['acceptance'])}" if "acceptance" in s2 else None,
               files_added=sorted(c[-1] for c in ch if c[0] == "A")[:400], files_modified=sorted(c[-1] for c in ch if c[0] == "M"),
               preserved=not hist and man and not cfg)
    json.dump(doc, open(os.path.join(RES, "baseline.json"), "w"), indent=1)
    print(f"baseline {commit[:12]} ({TAG}); historical results untouched: {not hist}; imported files untouched: {man}; historical configurations untouched: {not cfg}")
    return doc["preserved"]


def unit(quick=False):
    r = sh(PY, "tools/dmao_unit.py", "--out", os.path.join(RES, "unit.json") if not quick else os.path.join(ROOT, "build", "pe1_3_unit_quick.json"), *(["--quick"] if quick else []))
    print(r.stdout.strip().splitlines()[-1])
    if quick:      # the PE-1.2 ingress unit bench runs in its own CI job
        return r.returncode == 0
    r2 = sh(PY, "tools/ingress_unit.py")
    print(r2.stdout.strip().splitlines()[-1])
    return r.returncode == 0 and r2.returncode == 0


def protocol(quick=False):
    out = os.path.join(RES, "protocol") if not quick else os.path.join(ROOT, "build", "pe1_3_protocol_quick")
    r = sh(PY, "tools/bidir.py", "--out", out, *(["--quick"] if quick else []))
    print(r.stdout.strip().splitlines()[-1])
    if quick:      # the stimulus and the logs are those recorded (identical under this simulator version)
        rec = {(x["point"], x["scenario"]): x for x in json.load(open(os.path.join(RES, "protocol", "protocol.json")))["rows"]}
        now = json.load(open(os.path.join(out, "protocol.json")))["rows"]
        same = all(rec[(x["point"], x["scenario"])]["log_sha256"] == x["log_sha256"] and rec[(x["point"], x["scenario"])]["stimulus_sha256"] == x["stimulus_sha256"] for x in now)
        print(f"protocol logs identical to the record: {same} ({len(now)} runs)")
        return r.returncode == 0 and same
    return r.returncode == 0


def rx(jobs, quick=False):
    import pe1_3_dse as D
    rows = D.rx_compare(jobs, bases=["r8_fresh_post_b4", "r8_chain_b4"] if quick else None)
    if not quick:
        wcsv(os.path.join(RES, "rx_equivalence.csv"), rows)
    ok = all(r["identical"] for r in rows)
    print(f"extended interconnect against the imported one: {sum(r['identical'] for r in rows)} of {len(rows)} runs identical in every counter and raw file")
    return ok


def screen(jobs):
    import pe1_3_dse as D
    t0 = time.time()
    rows = D.screen(jobs)
    wcsv(os.path.join(RES, "screening.csv"), rows)
    ok = all(r["finished"] and r["l1_image_is_reference"] for r in rows if not (r["RPOL"] == 2 and r["traffic"] == "matrix_two_banks"))
    print(f"screening: {len(rows)} model points in {time.time() - t0:.0f} s; {sum(1 for r in rows if not r['finished'])} did not finish (static priority under the adversarial traffic: reported as a finding)")
    return ok


def stage(name, jobs, subset=None):
    import pe1_3_dse as D
    t0 = time.time()
    L = D.experiments(name)
    if subset:
        L = [x for x in L if subset(x)]
    import ingress_dse as ID
    for b in sorted({x["base"] for x in L}):      # the bases are generated one after the other (the imported generator is not reentrant)
        try:
            ID.base_path(b)
        except Exception as e:
            print("   base", b, "could not be prepared:", str(e)[-200:])
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(jobs) as ex:
        rows = list(ex.map(D.one, L))
    out = os.path.join(RES, f"{name}.csv") if not subset else os.path.join(ROOT, "build", f"pe1_3_{name}_quick.csv")
    wcsv(out, rows)
    if not subset:
        import gzip
        json.dump({r["id"]: r.get("_raw") for r in rows}, gzip.open(os.path.join(RES, f"{name}_counters.json.gz"), "wt"), separators=(",", ":"))
    ok = sum(1 for r in rows if r["passed"])
    print(f"{name}: {len(rows)} runs, {ok} pass, in {time.time() - t0:.0f} s")
    for r in rows:
        if not r["passed"]:
            print("   FAIL", r["id"], r.get("error") or r.get("errors"))
    if subset:      # CI: the cycle counts are those recorded
        rec = {r["id"]: r for r in csv.DictReader(open(os.path.join(RES, f"{name}.csv")))}
        same = all(str(r["cycles"]) == rec[r["id"]]["cycles"] and str(r["total_cycles"]) == rec[r["id"]]["total_cycles"] for r in rows)
        print(f"   cycle counts identical to the record: {same}")
        return ok == len(rows) and same
    return ok == len(rows)


def main():
    a = sys.argv[1:]
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 4
    steps = [x for x in a if x in STEPS or x == "quick"] or STEPS
    os.makedirs(RES, exist_ok=True)
    ok = True
    if "quick" in steps:
        if not os.environ.get("PE_NO_GIT"):      # the container of tools/docker has no git: the baseline step is skipped there
            ok &= baseline()
        ok &= unit(quick=True); ok &= protocol(quick=True); ok &= rx(jobs, quick=True)
        ok &= stage("reduced", jobs, subset=lambda x: x["base"] in ("r8_fresh_post_b4", "r8_chain_b4") and x["experiment"] in ("export_tiles", "export_rows_partial", "destination_backpressure") and x["hardware"] in ("R0 (existing policy), ordered 16", "R3 bound 16, ordered 16", "R3 bound 16, tagged 16"))
        return 0 if ok else 1
    for s in steps:
        print(f"== {s}", flush=True)
        if s == "baseline": ok &= baseline()
        elif s == "unit": ok &= unit()
        elif s == "protocol": ok &= protocol()
        elif s == "rx": ok &= rx(jobs)
        elif s == "screen": ok &= screen(jobs)
        elif s in ("reduced", "target", "heldout"): ok &= stage(s, jobs if s != "target" else min(jobs, 3))
        else:
            import pe1_3_more as MORE
            ok &= bool(getattr(MORE, s)(jobs))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
