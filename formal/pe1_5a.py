#!/usr/bin/env python3
"""Formal carry-over of PE-1.5a (docs/52 section 2, docs/53 AC-46 to AC-51, docs/54 section 3): Yosys + yosys-smtbmc + z3.

    python3 formal/pe1_5a.py [--only GROUP_OR_NAME] [--dev] [--list] [--out results/pe1_5a]

VERIFICATION ONLY. The RTL is that of the tag pe1_4-closure and is not changed. Where a proof needs the state inside a module, the harness
declares a probe wire and this driver connects it, after the design is flattened, to the named register of the unchanged RTL (`probes`); where a
check needs a changed text (a seeded bug, or an `assume` of a module's formal block turned into an `assert` so that it is CHECKED in a composition
instead of assumed), the change is made in a temporary copy (`mutate`, `variant`) and the exact text is recorded with the result.

Result classes (docs/52 section 1), never merged: INDUCTIVE, BOUNDED, COVERED, EXPECTED COUNTEREXAMPLE, TIMEOUT, UNKNOWN, NOT ESTABLISHED.
Budget (approved, docs/54): 3600 s per solver check, 24 h of wall-clock execution for the stage. EVERY solver invocation of this driver, the
development runs included, is appended to results/pe1_5a/ledger.jsonl with its start, duration and outcome; nothing is rerun to get round a timeout.
"""
import hashlib, importlib.util, json, os, re, shutil, subprocess, sys, tempfile, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
R = lambda *p: os.path.join(ROOT, *p)
_s = importlib.util.spec_from_file_location("formal_solver", R("formal", "solver.py")); SOLVER = importlib.util.module_from_spec(_s); _s.loader.exec_module(SOLVER)
H = lambda f: R("formal", "pe1_5a", f)
OUT = R("results", "pe1_5a")
PER_CHECK = 3600
T_START = time.strftime("%Y-%m-%dT%H:%M:%S")
ARB = [R("rtl", "memory", "l0_rarb.v"), R("rtl", "memory", "l0_warb.v"), R("rtl", "l1", "l1_arb4.v")]
XB = [R("rtl", "l1", "l1_xbar.v")] + ARB
L1 = [R("rtl", "l1", f) for f in ("l1_top.v", "l1_guard.v", "l1_rd.v", "l1_rd_lb.v", "l1_wr_ll.v", "l1_wr.v", "l1_xbar.v", "l1_bank.v")] + ARB
BANK = R("rtl", "l1", "l1_bank.v")

CHECKS = []


def C(name, row, group, top, files, params, depth, k, what, **kw):
    kw.setdefault("budget", PER_CHECK)
    assert kw["budget"] <= PER_CHECK
    CHECKS.append(dict(name=name, row=row, group=group, top=top, files=files, params=params, depth=depth, k=k, what=what, defines=kw.pop("defines", ["FORMAL"]), **kw))


def load_checks():
    spec = importlib.util.spec_from_file_location("pe1_5a_checks", R("formal", "pe1_5a", "checks.py"))
    m = importlib.util.module_from_spec(spec); m.C, m.H, m.R, m.XB, m.L1, m.ARB, m.BANK, m.CHECKS = C, H, R, XB, L1, ARB, BANK, CHECKS
    spec.loader.exec_module(m)


def ledger(entry):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "ledger.jsonl"), "a") as f:
        f.write(json.dumps(entry) + "\n")


def prepared(c, tmp):
    """-> the file list with the temporary copies of `mutate` and `variant` in place of the originals"""
    files = list(c["files"])
    for kind in ("variant", "mutate"):
        for fn, old, new in c.get(kind, []):
            src = next(f for f in files if os.path.basename(f) == fn); txt = open(src).read()
            n = txt.count(old)
            assert n >= 1 and (n == 1 or kind == "variant" and c.get("variant_all")), f"{c['name']}: the replaced text occurs {n} times in {fn}"
            d = os.path.join(tmp, f"{kind}_{c['name']}"); os.makedirs(d, exist_ok=True)
            open(os.path.join(d, fn), "w").write(txt.replace(old, new))
            files = [os.path.join(d, fn) if f == src else f for f in files]
    return files


def smt(c, tmp):
    files = prepared(c, tmp)
    out = os.path.join(tmp, c["name"] + ".smt2")
    # the defines of a check go to the HARNESS files only. A file of rtl/ is read without any define unless the check names `rtl_defines`: so the formal
    # block of a module (its assertions AND its assumptions) is in force only where a check says so, and never by accident in a composition
    d = " ".join(f"-D {x}" for x in c["defines"])
    dr = " ".join(f"-D {x}" for x in c.get("rtl_defines", []))
    isrtl = lambda f: os.path.relpath(os.path.realpath(f), ROOT).startswith("rtl" + os.sep) or (os.path.basename(f) in [os.path.basename(x) for x in c["files"] if os.path.relpath(x, ROOT).startswith("rtl" + os.sep)])
    ch = "".join(f"chparam -set {k} {v} {c['top']}; " for k, v in (c["params"] or {}).items())
    cmd = "; ".join(f"read_verilog -formal -sv {'-icells ' if c.get('probes') and not isrtl(f) else ''}{dr if isrtl(f) else d} {f}" for f in files) + f"; {ch}"
    if c.get("probes"):      # the state of the unchanged RTL made visible to the harness: flatten, then drive each probe wire of the harness from the named register
        cmd += f"hierarchy -top {c['top']}; proc; flatten; memory_map; cd {c['top']}; "
        # every probe vector of the harness is the output of a buffer cell pb_<vector> (a $pos cell instantiated in the harness); its input is connected here
        # to the named registers, most significant first. (`connect -set` on a probe wire is not used: seen in development to detach the harness's own
        # readers of an undriven wire, or to leave a second driver.)
        vec = {}
        for i, (probe, path) in enumerate(c["probes"]):
            cmd += f"rename {path} f_probe_src_{i}; "
            m = re.match(r"(\w+)(?:\[(\d+):(\d+)\])?$", probe)
            vec.setdefault(m.group(1), []).append((int(m.group(3)) if m.group(3) else 0, int(m.group(2)) if m.group(2) else None, f"f_probe_src_{i}"))
        for name, parts in vec.items():
            parts.sort()
            for j in range(1, len(parts)):
                assert parts[j][0] == parts[j-1][1] + 1, f"{c['name']}: the slices of {name} are not contiguous"
            assert parts[0][0] == 0
            cmd += f"connect -port pb_{name} A " + ",".join(src for _, _, src in reversed(parts)) + "; "
        cmd += "cd ..; "
    cmd += f"prep -top {c['top']}; async2sync; dffunmap; write_smt2 -wires {out}"
    y = subprocess.run(["yosys", "-q", "-p", cmd], capture_output=True, text=True)
    bad = [l for l in (y.stdout + y.stderr).splitlines() if "ERROR" in l or ("Warning" in l and "no driver" not in l and "implicitly declared" in l)]
    if y.returncode != 0 or bad:
        return None, (y.stdout + y.stderr)[-1500:]
    return out, None


def run_solver(c, mode, args, budget, dev):
    t0 = time.time(); start = time.strftime("%Y-%m-%dT%H:%M:%S")
    try:
        r = SOLVER.run(["yosys-smtbmc", "-s", "z3"] + args, budget)
        txt, to = r.stdout, False
    except subprocess.TimeoutExpired:
        txt, to = "", True
    sec = round(time.time() - t0, 1)
    res = "TIMEOUT" if to else "PASS" if "Status: PASSED" in txt else "FAIL" if "Status: FAILED" in txt else "UNKNOWN"
    ledger(dict(start=start, check=c["name"], mode=mode, seconds=sec, budget=budget, result=res, dev=bool(dev)))
    return res, sec, txt


def key(l):
    return re.sub(r"^.*/", "", l.split(" (")[0].split(": ")[-1])


def run_check(c, tmp, dev=False, trace=False):
    s, err = smt(c, tmp)
    if not s:
        return dict(bmc="ERROR", detail=err)
    out = {}
    extra = ["--dump-vcd", os.path.join(tmp, c["name"] + ".vcd")] if trace else []
    res, sec, txt = run_solver(c, "bmc", ["-t", str(c["depth"]), "--presat"] + extra + [s], c["budget"], dev)
    out.update(bmc=res, bmc_depth=c["depth"], bmc_seconds=sec)
    m = re.search(r"Assert failed in .*", txt)
    if m:
        out["detail"] = re.sub(r"/\S*/", "", m.group(0))[:200]
    st = re.findall(r"Checking assertions in step (\d+)", txt)
    if res == "FAIL" and st:
        out["failed_in_step"] = int(st[-1])
    if c["k"] and res == "PASS":
        res2, sec2, txt2 = run_solver(c, "induction", ["-i", "-t", str(c["k"])] + extra + [s], c["budget"], dev)
        out.update(induction={"PASS": "PASS", "FAIL": "NOT ESTABLISHED"}.get(res2, res2), induction_k=c["k"], induction_seconds=sec2)
        fails = sorted({re.sub(r"/\S*/", "", l.split("Assert failed in ")[1])[:160] for l in txt2.splitlines() if "Assert failed in" in l})
        if fails and res2 != "PASS":
            out["induction_detail"] = fails[:6]
    if c.get("cover") and res == "PASS":
        res3, sec3, txt3 = run_solver(c, "cover", ["-c", "-t", str(c["cover"]), s], c["budget"], dev)
        hit = {key(l) for l in txt3.splitlines() if "Reached cover statement" in l and "Unreached" not in l}
        steps = {}
        for l in txt3.splitlines():
            m = re.search(r"Reached cover statement in step (\d+) at \S+ (\S+)", l)
            if m:
                steps.setdefault(re.sub(r"^.*/", "", m.group(2)), int(m.group(1)))
        out["cover_steps"] = steps
        miss = {key(l) for l in txt3.splitlines() if "Unreached cover statement" in l}
        out.update(cover_depth=c["cover"], cover_seconds=sec3, covers_reached=None if res3 == "TIMEOUT" else len(hit), covers_total=None if res3 == "TIMEOUT" else len(hit) + len(miss),
                   covers_unreached=["TIMEOUT"] if res3 == "TIMEOUT" else sorted(miss))
    return out


def classify(c, r):
    """-> (class, as planned). One class per check; a timeout or an unknown is never a pass."""
    exp = c.get("expect", "PASS")
    if r.get("bmc") in ("TIMEOUT", "UNKNOWN", "ERROR"):
        return r["bmc"], False
    if exp == "NOT DETECTED":      # a change that is predicted NOT to be refuted by this check, with the reason in its text: reported as it comes out
        if r.get("bmc") == "FAIL":
            return "COUNTEREXAMPLE (the change IS refuted; the prediction was wrong)", False
        return ("NOT REFUTED, AS PREDICTED (the check still holds: " + ("inductive" if c["k"] and r.get("induction") == "PASS" else f"bounded to {c['depth']}") + ")"), True
    if exp == "FAIL":
        if r.get("bmc") == "FAIL":
            return "EXPECTED COUNTEREXAMPLE", True
        return ("NOT DETECTED from reset (the invariant is no longer inductive)" if c["k"] and r.get("induction") == "NOT ESTABLISHED" else "NOT DETECTED"), False
    if r.get("bmc") != "PASS":
        return "COUNTEREXAMPLE", False
    if c.get("informative"):      # covers that are a measurement, not a criterion: reported as they come out
        return (f"COVERED {r.get('covers_reached')} of {r.get('covers_total')}" if r.get("covers_total") is not None else "TIMEOUT"), r.get("covers_total") is not None
    # a cover that cannot be reached in a REDUCED configuration is named by the check with its reason (`cover_not_in_configuration`); it is reported, not hidden
    missing = [u for u in (r.get("covers_unreached") or []) if u not in c.get("cover_not_in_configuration", {})]
    cov_ok = not c.get("cover") or (r.get("covers_total") and not missing)
    if c.get("cover") and r.get("covers_unreached") == ["TIMEOUT"]:
        return "TIMEOUT", False
    if c["k"]:
        if r.get("induction") == "PASS":
            return "INDUCTIVE", bool(cov_ok)
        return ("TIMEOUT" if r.get("induction") == "TIMEOUT" else "UNKNOWN" if r.get("induction") == "UNKNOWN" else "NOT ESTABLISHED"), False
    if c.get("cover_only"):
        return ("COVERED", True) if cov_ok else ("NOT ESTABLISHED", False)
    return "BOUNDED", bool(cov_ok)


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]


def main():
    a = sys.argv[1:]
    load_checks()
    only = a[a.index("--only") + 1] if "--only" in a else None
    dev = "--dev" in a
    sel = [c for c in CHECKS if not only or c["name"] == only or c["group"] == only or c["row"] == only or c["name"].startswith(only)]
    if "--list" in a:
        for c in sel:
            print(f"{c['row']:5s} {c['group']:8s} {c['name']}")
        return 0
    out = a[a.index("--out") + 1] if "--out" in a else OUT
    os.makedirs(out, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="pe1_5a_formal_")
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 1
    rows, ok = [], True

    def one(c):
        t0 = time.time()
        r = run_check(c, tmp, dev=dev, trace="--trace" in a)
        cls, good = classify(c, r)
        row = dict(name=c["name"], row=c["row"], group=c["group"], top=c["top"], parameters=c["params"], defines=c["defines"], rtl_defines=c.get("rtl_defines", []), what=c["what"], expect=c.get("expect", "PASS"), result_class=cls,
                   as_planned=bool(good), seconds=round(time.time() - t0, 1), budget=c["budget"], files={os.path.relpath(f, ROOT): sha(f) for f in c["files"]}, probes=c.get("probes", []),
                   changed_text=[dict(kind=kd, file=fn, old=o, new=n) for kd in ("variant", "mutate") for fn, o, n in c.get(kd, [])], **r)
        print(f"{'ok  ' if good else 'DIFF'} {c['row']:5s} {c['name']:44s} {cls:24s} bmc {r.get('bmc')} to {r.get('bmc_depth')}" + (f", induction k={r.get('induction_k')} {r.get('induction')}" if "induction" in r else "") +
              (f", covers {r.get('covers_reached')}/{r.get('covers_total')} within {c['cover']}" if c.get("cover") and "covers_total" in r else "") + f"  [{row['seconds']} s]" +
              (f"\n       step {r.get('failed_in_step')} {r.get('detail') or ''} {r.get('induction_detail') or ''} {r.get('covers_unreached') or ''}" if not good else ""), flush=True)
        return row

    if jobs > 1:      # several checks side by side, each solver single-threaded; the number is recorded with the results
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=jobs) as ex:
            rows = list(ex.map(one, sel))
    else:
        rows = [one(c) for c in sel]
    ok = all(r["as_planned"] for r in rows)
    if "--merge" in a and not dev:      # replace the rows of the selected checks in the recorded run (used once: the cover steps of four reachability checks were not parsed in the first record)
        pth = os.path.join(out, "pe1_5a.json"); doc = json.load(open(pth))
        for r in rows:
            old = next(x for x in doc["rows"] if x["name"] == r["name"])
            assert old["result_class"] == r["result_class"] and old["as_planned"] == r["as_planned"], f"{r['name']}: the rerun differs from the record"
            r["rerun"] = "run again after the recorded run to record the steps of its covers; class and covers as in the record"
            doc["rows"][doc["rows"].index(old)] = r
        doc["ended"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        json.dump(doc, open(pth, "w"), indent=1)
        return 0 if ok else 1
    if not dev:
        tag = "pe1_5a" if not only else f"pe1_5a_{only}"
        json.dump(dict(tools="yosys + yosys-smtbmc + z3", per_check_budget_seconds=PER_CHECK, concurrent_checks=jobs, started=T_START, ended=time.strftime("%Y-%m-%dT%H:%M:%S"), checks=len(rows), as_planned=sum(r["as_planned"] for r in rows), rows=rows), open(os.path.join(out, tag + ".json"), "w"), indent=1)
    if "--keep" not in a:
        shutil.rmtree(tmp, ignore_errors=True)
    else:
        print("kept:", tmp)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
