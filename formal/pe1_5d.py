#!/usr/bin/env python3
"""Formal obligations of PE-1.5 stage d (docs/61 section 4: FD1 to FD21; docs/65 section 9): Yosys + yosys-smtbmc + z3.

    python3 formal/pe1_5d.py [--group GROUP | --only ROW_OR_NAME_PREFIX] [--skip NAME] [--dev] [--list] [--jobs N]

The driver is that of stage a (formal/pe1_5a.py: its text preparation, its solver calls, its result classes), used as a module; the checks are
formal/pe1_5d/checks.py and the harnesses formal/pe1_5d/. Result classes, never merged: INDUCTIVE, BOUNDED, COVERED, EXPECTED COUNTEREXAMPLE,
TIMEOUT, UNKNOWN, NOT ESTABLISHED. Budget (approved, docs/65): 3,600 s per solver check, 24 h of wall clock for the stage. EVERY solver invocation,
the development runs included (--dev), is appended to results/pe1_5d/formal/ledger.jsonl; a check that timed out is not run again to get round it.
Recorded runs: results/pe1_5d/formal/<group>.json, one file per group, written whole by a run of that group.
"""
import importlib.util, json, os, shutil, sys, tempfile, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
R = lambda *p: os.path.join(ROOT, *p)
_s = importlib.util.spec_from_file_location("pe1_5a_driver", R("formal", "pe1_5a.py")); A = importlib.util.module_from_spec(_s); _s.loader.exec_module(A)
# the records of stage d (results/pe1_5d/formal, review stop 3) are closed; runs since then go to the refinement's directory unless PE_FORMAL_OUT names another
A.OUT = os.environ.get("PE_FORMAL_OUT") or R("results", "pe1_5d1", "formal")
H = lambda f: R("formal", "pe1_5d", f)


def load_checks():
    spec = importlib.util.spec_from_file_location("pe1_5d_checks", R("formal", "pe1_5d", "checks.py"))
    m = importlib.util.module_from_spec(spec); m.C, m.H, m.HA, m.R, m.L1, m.ARB, m.CHECKS = A.C, H, A.H, R, A.L1, A.ARB, A.CHECKS
    spec.loader.exec_module(m)


def main():
    a = sys.argv[1:]
    load_checks()
    only = a[a.index("--only") + 1] if "--only" in a else None
    dev = "--dev" in a
    grp = a[a.index("--group") + 1] if "--group" in a else None      # exactly one group (a name prefix given to --only can match checks of other groups)
    skip = [a[i + 1] for i, x in enumerate(a) if x == "--skip"]
    sel = [c for c in A.CHECKS if (c["group"] == grp if grp else (not only or only in (c["name"], c["group"], c["row"]) or c["name"].startswith(only))) and c["name"] not in skip]
    if "--list" in a:
        for c in sel:
            print(f"{c['row']:10s} {c['group']:8s} {c['name']}")
        print(len(sel), "checks")
        return 0
    os.makedirs(A.OUT, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="pe1_5d_formal_")
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 1
    started = time.strftime("%Y-%m-%dT%H:%M:%S")

    def one(c):
        t0 = time.time()
        r = A.run_check(c, tmp, dev=dev, trace="--trace" in a)
        cls, good = A.classify(c, r)
        row = dict(name=c["name"], row=c["row"], group=c["group"], top=c["top"], parameters=c["params"], defines=c["defines"], rtl_defines=c.get("rtl_defines", []), what=c["what"], expect=c.get("expect", "PASS"), result_class=cls,
                   as_planned=bool(good), seconds=round(time.time() - t0, 1), budget=c["budget"], files={os.path.relpath(f, ROOT): A.sha(f) for f in c["files"]}, probes=c.get("probes", []),
                   changed_text=[dict(kind=kd, file=fn, old=o, new=n) for kd in ("variant", "mutate") for fn, o, n in c.get(kd, [])], **r)
        print(f"{'ok  ' if good else 'DIFF'} {c['row']:10s} {c['name']:46s} {cls:26s} bmc {r.get('bmc')} to {r.get('bmc_depth')}" + (f", induction k={r.get('induction_k')} {r.get('induction')}" if "induction" in r else "") +
              (f", covers {r.get('covers_reached')}/{r.get('covers_total')} within {c['cover']}" if c.get("cover") and "covers_total" in r else "") + f"  [{row['seconds']} s]" +
              (f"\n       step {r.get('failed_in_step')} {r.get('detail') or ''} {r.get('induction_detail') or ''} {r.get('covers_unreached') or ''}" if not good else ""), flush=True)
        return row

    if jobs > 1:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=jobs) as ex:
            rows = list(ex.map(one, sel))
    else:
        rows = [one(c) for c in sel]
    # a check that timed out in an earlier run is NOT run again (docs/65 section 9): named with --skip, it enters the record from the ledger as what it is
    for c in [c for c in A.CHECKS if c["name"] in skip and (not grp or c["group"] == grp)]:
        led = [json.loads(l) for l in open(os.path.join(A.OUT, "ledger.jsonl")) if l.strip()]
        to = [e for e in led if e["check"] == c["name"] and e["result"] == "TIMEOUT"]
        if to and not dev:
            e = to[0]
            rows.append(dict(name=c["name"], row=c["row"], group=c["group"], top=c["top"], parameters=c["params"], defines=c["defines"], rtl_defines=c.get("rtl_defines", []), what=c["what"], expect=c.get("expect", "PASS"),
                             result_class="TIMEOUT", as_planned=False, seconds=e["seconds"], budget=c["budget"], files={os.path.relpath(f, ROOT): A.sha(f) for f in c["files"]}, probes=c.get("probes", []), changed_text=[],
                             bmc="TIMEOUT", bmc_depth=c["depth"], bmc_seconds=e["seconds"], not_run_again=f"timed out at {e['start']} in its first run (a development run, in the ledger); a timed-out check is not restarted"))
            print(f"DIFF {c['row']:10s} {c['name']:46s} TIMEOUT (from the ledger; not run again)")
    if not dev:
        by = {}
        for r in rows:
            by.setdefault(r["group"], []).append(r)
        for g, rs in by.items():
            whole = {c["name"] for c in A.CHECKS if c["group"] == g} == {r["name"] for r in rs}
            only = only or grp or "selection"
            json.dump(dict(tools="yosys + yosys-smtbmc + z3", per_check_budget_seconds=A.PER_CHECK, concurrent_checks=jobs, started=started, ended=time.strftime("%Y-%m-%dT%H:%M:%S"), group=g, whole_group=whole, checks=len(rs),
                           as_planned=sum(r["as_planned"] for r in rs), rows=rs), open(os.path.join(A.OUT, (g if whole else f"partial_{g}_{only}") + ".json"), "w"), indent=1)
    if "--keep" in a:
        print("kept:", tmp)
    else:
        shutil.rmtree(tmp, ignore_errors=True)
    return 0 if all(r["as_planned"] for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
