#!/usr/bin/env python3
"""Phase-4 RTL regression: runs every testbench configuration and the mutation suites, checks the measured matrix-job
cycles against the cycle model's formula, and writes results/p4_rtl_tests.json (consumed by the reports and the tests).
    python3 tb/regress.py            (Verilator 5.x on PATH; ~3 minutes)"""
import io, json, os, re, subprocess, sys
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(__file__))
import run as R  # noqa: E402

ROOT = R.ROOT


def capture(fn, *a):
    buf = io.StringIO()
    with redirect_stdout(buf):
        ok = fn(*a)
    return ok, buf.getvalue().strip().splitlines()


def main():
    out = {"tool": subprocess.run(["verilator", "--version"], capture_output=True, text=True).stdout.strip(), "suites": {}}
    ok_all = True
    # matrix engine
    rows = []
    for cfg in ((8, 8, 16, 150, 1), (8, 8, 16, 400, 99), (4, 4, 8, 300, 5), (16, 16, 32, 120, 7)):
        ok, line = R.mx(*cfg, quiet=True)
        rows.append(dict(config=dict(zip("R C KMAX rounds seed".split(), cfg)), result="PASS" if ok else "FAIL", summary=line))
        ok_all &= ok
        if cfg == (8, 8, 16, 150, 1):
            sim = subprocess.run([os.path.join(R.LAST["mdir"], "sim")], cwd=ROOT, capture_output=True, text=True).stdout
            jobs = [tuple(int(v) for v in l.split()[1:]) for l in sim.splitlines() if l.startswith("JOB")]
            # the cycle model's rtl_p4 timing: k + m + n - 2 compute steps, m drained rows, 1 cycle for the registered done pulse
            diffs = [c - ((k + m + n - 2) + m + 1) for m, k, n, c in jobs]
            out["mx_job_cycles"] = dict(jobs=len(jobs), formula="(k + m + n - 2) + m + 1", max_abs_diff=max(abs(d) for d in diffs) if diffs else None,
                                        samples=[dict(m=m, k=k, n=n, rtl_cycles=c) for m, k, n, c in jobs[:8]])
            ok_all &= bool(jobs) and all(d == 0 for d in diffs)
    ok, lines = capture(R.mx_mutants)
    out["suites"]["mx_engine"] = dict(runs=rows, mutants=lines, mutants_ok=ok)
    ok_all &= ok
    # semaphore engine
    rows = []
    for cfg in ((16, 4, 8, 2, 1, 0, 20000, 1), (16, 4, 8, 2, 1, 1, 20000, 2), (16, 4, 8, 2, 0, 0, 20000, 3), (16, 2, 8, 2, 1, 0, 20000, 4),
                (64, 8, 16, 2, 1, 0, 20000, 5), (32, 8, 8, 2, 1, 1, 20000, 6), (64, 8, 8, 2, 1, 0, 50000, 7), (16, 4, 8, 4, 1, 0, 20000, 9)):
        ok, line = R.sem(*cfg, quiet=True)
        rows.append(dict(config=dict(zip("N U P PI combine banked cycles seed".split(), cfg)), result="PASS" if ok else "FAIL", summary=line))
        ok_all &= ok
    ok, lines = capture(R.sem_mutants)
    out["suites"]["sem_engine"] = dict(runs=rows, mutants=lines, mutants_ok=ok)
    ok_all &= ok
    # drain / forwarding
    rows = []
    for cfg in ((8, 4, 300), (8, 16, 300), (16, 2, 300)):
        ok, line = R.fwd(*cfg, quiet=True)
        rows.append(dict(config=dict(zip("C F tests".split(), cfg)), result="PASS" if ok else "FAIL", summary=line))
        ok_all &= ok
    ok, lines = capture(R.fwd_mutants)
    out["suites"]["drain_fwd"] = dict(runs=rows, mutants=[l for l in lines if l.startswith("mutant")], mutants_ok=ok)
    ok_all &= ok
    if hasattr(R, "pe"):
        rows = []
        for cfg in R.PE_CONFIGS:
            ok, line = R.pe(*cfg, quiet=True)
            rows.append(dict(config=cfg, result="PASS" if ok else "FAIL", summary=line))
            ok_all &= ok
        ok, lines = capture(R.pe_mutants)
        out["suites"]["pe_top"] = dict(runs=[dict(config=dict(zip("R C KMAX jobs seed".split(), r["config"])), result=r["result"], summary=r["summary"]) for r in rows],
                                       mutants=[l for l in lines if l.startswith("mutant")], mutants_ok=ok)
        ok_all &= ok
    out["all_pass"] = ok_all
    json.dump(out, open(os.path.join(ROOT, "results", "p4_rtl_tests.json"), "w"), indent=2)
    for name, s in out["suites"].items():
        print(f"{name}: " + ", ".join(r["result"] for r in s["runs"]) + (f"; mutants {'all detected' if s.get('mutants_ok') else 'PROBLEM'}" if "mutants" in s else ""))
    print("matrix job cycles vs model:", out.get("mx_job_cycles", {}).get("max_abs_diff"), "max |diff| over", out.get("mx_job_cycles", {}).get("jobs"), "jobs")
    print("ALL PASS" if ok_all else "FAILURES")
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
