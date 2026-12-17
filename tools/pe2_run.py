#!/usr/bin/env python3
"""PE-2 P3 (docs/105, docs/106): runs of the EXISTING pinned RTL for the validation of the PE-2 models. Results in results/pe2/.

    python3 tools/pe2_run.py baseline                 the 16 baseline reproduction runs (docs/106 section 3)            -> baseline.json
    python3 tools/pe2_run.py manifest D|H             write the manifest of a block (instances, configurations, hashes)  -> manifest_<block>.json
    python3 tools/pe2_run.py run D|H [--only ID]      run a block's manifest on the pinned RTL                            -> raw/<id>.json, <block>.csv

Every simulation is built and run from the read-only snapshot of the tag pe1_5-conditional-closure (build/pin_pe1_5, a git worktree) with the snapshot's own
tools; this file only assembles workload and configuration files and records. One line per attempt, failed ones included, in ledger_rtl.jsonl. Nothing in the
snapshot's tracked files is written (checked before and after every block).
"""
import csv, hashlib, json, os, subprocess, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PIN = os.path.join(ROOT, "build", "pin_pe1_5")
RES = os.path.join(ROOT, "results", "pe2")
TAG, REV = "pe1_5-conditional-closure", "be36f63"
BUDGET = dict(baseline=16, development=36, holdout=32, contingency=12)


def snapshot_state():
    rev = subprocess.run(["git", "-C", PIN, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", PIN, "status", "--short"], capture_output=True, text=True).stdout.strip()
    assert rev == REV and not dirty, f"the snapshot is not the pin: {rev} {dirty[:200]}"
    return dict(tag=TAG, revision=rev, clean=True)


def ledger(**e):
    os.makedirs(RES, exist_ok=True)
    with open(os.path.join(RES, "ledger_rtl.jsonl"), "a") as f:
        f.write(json.dumps(e) + "\n")


def used(line):
    p = os.path.join(RES, "ledger_rtl.jsonl")
    return sum(1 for l in open(p) if json.loads(l)["line"] == line) if os.path.exists(p) else 0


def child(what, arg):
    """one simulation in a process of its own, inside the snapshot (the generators keep module state)"""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1"); env.pop("PE_BUILD", None)
    t0 = time.time(); start = time.strftime("%Y-%m-%dT%H:%M:%S")
    r = subprocess.run([sys.executable, os.path.abspath(__file__), "_child", what, json.dumps(arg)], capture_output=True, text=True, cwd=PIN, env=env)
    out = None
    for l in r.stdout.splitlines():
        if l.startswith("PE2RESULT "):
            out = json.loads(l[10:])
    if out is None:
        out = dict(run="not run", errors=(r.stderr or r.stdout)[-400:])
    out.update(start=start, wall_seconds=round(time.time() - t0, 1))
    return out


def _child(what, arg):
    sys.path[:0] = [os.path.join(PIN, "tools"), PIN]
    if what == "f2":            # a run of stage f.2's manifest, exactly as tools/pe1_5f2.py ran it
        import pe1_5f2 as F
        r = F.one(arg)
    elif what == "e1r":         # a run of the PE-1.4 closure, exactly as tools/pe1_4c_dse.py ran it
        import pe1_4c_dse as E, pe1_4_dse as S, pe_run as P, workload as WL
        x = next(y for y in E.experiments("e1r") if y["id"] == arg)
        E.prepare_base(x["base"]); p = E.derive(x); P.build_cpp(P.config_for(WL.load(p)["hardware"]))
        r = S.one(x, p); r = dict(id=arg, run="run", passed=bool(r.get("passed")), cycles=r.get("total_cycles"), errors=r.get("errors"))
    else:
        import pe2_child
        r = pe2_child.run(what, arg)
    print("PE2RESULT " + json.dumps(r, default=str))


def baseline():
    snap = snapshot_state()
    man = json.load(open(os.path.join(PIN, "results", "pe1_5f2", "run_manifest.json")))
    by = {x["id"]: x for l in man["lists"].values() for x in l}
    rec = {}
    for f in ("xg1.csv", "xg4.csv"):
        for r in csv.DictReader(open(os.path.join(PIN, "results", "pe1_5f2", f))):
            rec[r["id"]] = int(r["cycles"])
    L = [("f2", x["id"]) for x in man["lists"]["XG1"] if x["config"] == "candidate" and x["id"].endswith("__steady")]
    L += [("f2", i) for i in ("XG4__kx64_stream__xlat32_fw2_cr2", "XG4__kx64_stream__xlat128_fw2_cr8", "XG4__kx64_stream__xlat512_fw2_cr2", "XG4__kx64_stream__xlat128_1rw")]
    e1r = {"e1r_r16_m16_fresh_physical_width_c": 875, "e1r_r16_m16_fresh_physical_width_DONO2": 902, "e1r_r16_m16_fresh_physical_width_DONO1": 1179, "e1r_r16_m16_fresh_physical_width_DONO2_INGNI2": 1177}
    L += [("e1r", i) for i in e1r]; rec.update(e1r)
    assert len(L) == 16 and used("baseline") == 0, "the baseline reproduction is run once"
    rows = []
    for what, i in L:
        r = child(what, by[i] if what == "f2" else i)
        ok = r.get("run") == "run" and r.get("passed") and int(r.get("cycles") or -1) == rec[i]
        rows.append(dict(id=i, recorded_cycles=rec[i], cycles=r.get("cycles"), passed=r.get("passed"), identical=bool(ok), wall_seconds=r["wall_seconds"], errors=r.get("errors")))
        ledger(line="baseline", id=i, start=r["start"], wall_seconds=r["wall_seconds"], outcome="identical" if ok else "DIFFERENT or not run", cycles=r.get("cycles"))
        print(("ok   " if ok else "DIFF ") + i, rec[i], r.get("cycles"), r["wall_seconds"], (r.get("errors") or "")[:200], flush=True)
    json.dump(dict(what="baseline reproduction on the pinned RTL (docs/106 section 3)", snapshot=snap, snapshot_after=snapshot_state(), runs=len(rows), identical=sum(r["identical"] for r in rows), rows=rows), open(os.path.join(RES, "baseline.json"), "w"), indent=1)
    return 0 if all(r["identical"] for r in rows) else 1


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "_child":
        _child(a[1], json.loads(a[2]))
    elif a[0] == "baseline":
        sys.exit(baseline())
    else:
        import pe2_blocks
        sys.exit(pe2_blocks.main(a))
