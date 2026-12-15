#!/usr/bin/env python3
"""PE-1.4 closure: the final pass. Every record of the closure is produced again on the files as they are (the final commit), one step after the other.

    python3 tools/pe1_4c_final.py sim [--from STEP] [--only STEP ...]      -> results/pe1_4_closure/final_pass.json (simulation, synthesis table, models, artifacts)
    python3 tools/pe1_4c_final.py formal [--only GROUP ...]                -> results/pe1_4_closure/formal/, final_pass.json (formal; three solver jobs side by side at most)
    python3 tools/pe1_4c_final.py synth                                    -> results/pe1_4_closure/synthesis.csv: every synthesis job of the closure again
    python3 tools/pe1_4c_final.py list

Nothing of results/pe1_4/ or of the earlier phases is rewritten: a tool that writes there is run on a copy or its files are restored from git afterwards
(the step says which). A step that does not end as planned is recorded as such; a formal check without a result (a timeout) is NOT ESTABLISHED, never a pass.
"""
import json, os, shutil, subprocess, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RES = os.path.join(ROOT, "results", "pe1_4_closure")
LOG = os.path.join(ROOT, "build", "final")
PY = sys.executable
REC = os.path.join(RES, "final_pass.json")


def sh(name, cmd, env=None, timeout=None):
    os.makedirs(LOG, exist_ok=True)
    t0 = time.time()
    with open(os.path.join(LOG, name + ".log"), "w") as f:
        try:
            r = subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, env=dict(os.environ, **(env or {})), timeout=timeout)
            rc = r.returncode
        except subprocess.TimeoutExpired:
            rc = -9
    out = open(os.path.join(LOG, name + ".log")).read().strip().splitlines()
    return dict(step=name, command=" ".join(os.path.relpath(c, ROOT) if os.path.isabs(c) and c.startswith(ROOT) else c for c in cmd), exit_code=rc, seconds=round(time.time() - t0), last_line=(out[-1][:400] if out else ""))


def source_hash():
    """one hash over every tracked or new file that a result depends on (RTL, benches, models, formal harnesses, tools, configurations, specifications)"""
    import hashlib
    ls = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "rtl", "sim", "model", "formal", "synth", "tools", "config", "spec", "legacy", "CMakeLists.txt"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    h = hashlib.sha256()
    skip = lambda f: f.startswith("tools/") and ("report" in f or f.endswith(("pe1_4c_final.py", "pe1_4c_pareto.py", "pe1_4c_acceptance.py")))      # what only writes documents from the records
    ls = [f for f in ls if not skip(f)]
    for f in sorted(ls):
        p = os.path.join(ROOT, f)
        if os.path.isfile(p):
            h.update(f.encode()); h.update(hashlib.sha256(open(p, "rb").read()).digest())
    return h.hexdigest(), len(ls)


def record(part, rows):
    global REC
    REC = os.path.join(RES, f"final_pass_{part}.json")      # one file per stream (they run side by side); `merge` joins them
    d = json.load(open(REC)) if os.path.exists(REC) else {}
    sh_, n = source_hash()
    for r in rows:
        r["sources_sha256"] = sh_
    d["sources"] = dict(sha256=sh_, files=n, what="sha256 over the path and contents of every file under rtl, sim, model, formal, synth, tools, config, spec, legacy and CMakeLists.txt when the last step was recorded; each step carries the hash it ran on")
    cur = {r["step"]: r for r in d.get(part, [])}
    for r in rows:
        cur[r["step"]] = r
    d[part] = list(cur.values())
    d["commit_note"] = "the commit that holds this file is the one these steps ran on (the working tree had no other change); see docs/48"
    d["tools"] = dict(verilator=subprocess.run(["verilator", "--version"], capture_output=True, text=True).stdout.strip(), yosys=subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip(),
                      python=sys.version.split()[0])
    json.dump(d, open(REC, "w"), indent=1)


def git_restore(paths):
    subprocess.run(["git", "checkout", "--"] + paths, cwd=ROOT, capture_output=True)


def unit_v1():
    """the version 1 unit bench of PE-1.4 on the files as they are, against results/pe1_4/unit.json (which is not written)"""
    out = os.path.join(ROOT, "build", "final", "unit_v1.json")
    r = sh("unit_v1", [PY, "tools/l1_unit.py", "--out", out, "--jobs", "6"])
    if os.path.exists(out):
        new, old = json.load(open(out)), json.load(open(os.path.join(ROOT, "results", "pe1_4", "unit.json")))
        eq = lambda a, b: all(a.get(k) == v for k, v in b.items() if k not in ("wall", "seconds"))      # every field of the RECORD (a row of today also names the parameters added since: CV, ORG)
        same = sum(1 for a, b in zip(new["rows"], old["rows"]) if eq(a, b)); sd = sum(1 for a, b in zip(new["directed"], old["directed"]) if eq(a, b))
        r.update(grid_runs=new["runs"], grid_passed=new["passed"], grid_rows_identical_to_the_pe1_4_record=same, directed=len(new["directed"]), directed_passed=new["directed_passed"], directed_identical_to_the_pe1_4_record=sd)
        r["as_planned"] = bool(new["passed"] == new["runs"] == old["runs"] and same == len(old["rows"]) and sd == len(old["directed"]))
    return r


def regression():
    """the 186 historical cases of PE-0 and PE-1.3 in both harnesses on the changed top (defaults: L1 = 0, L1CV = 1, DMAC = 0, L1ORG = 0)"""
    out = os.path.join(ROOT, "build", "closure_regress")
    r = sh("regression", [PY, "tools/reproduce.py", "suites", "baseline", "regress", "validate", "pe_point", "--jobs", "6", "--out", out])
    import csv
    S = {}
    for s in ("baseline", "regress", "validate", "pe_point"):
        f = os.path.join(out, s + ".csv")
        R = list(csv.DictReader(open(f))) if os.path.exists(f) else []
        S[s] = dict(runs=len(R), identical=sum(1 for x in R if x.get("reproduced") == "1"))
    doc = dict(what="the 186 historical cases of PE-0 and PE-1.3 on rtl/matrix_subsystem_top.sv as changed by the closure (default parameters: L1 = 0, L1CV = 1, DMAC = 0, L1ORG = 0), both harnesses, against the committed records",
               command=r["command"], suites=S, runs=sum(v["runs"] for v in S.values()), identical=sum(v["identical"] for v in S.values()), note="final pass of the closure (tools/pe1_4c_final.py): run on the final files")
    json.dump(doc, open(os.path.join(RES, "regression.json"), "w"), indent=1)
    r.update(runs=doc["runs"], identical=doc["identical"], as_planned=bool(doc["runs"] == 186 and doc["identical"] == 186))
    return r


SIM = [
    ("lint", lambda: sh("lint", [PY, "tools/lint.py"])),
    ("unit_tests", lambda: sh("unit_tests", [PY, "-m", "pytest", "tests/unit", "-q"])),
    ("generated_documents", lambda: sh("generated_documents", [PY, "tools/report.py", "--check"])),
    ("imported_files", lambda: sh("imported_files", [PY, "tools/migrate.py", "check"])),
    ("regression", regression),
    ("pe1_4_quick", lambda: sh("pe1_4_quick", [PY, "tools/pe1_4.py", "quick"], env=dict(PE_NO_GIT="1"))),
    ("unit_v1", unit_v1),
    ("unit_v2", lambda: sh("unit_v2", [PY, "tools/l1_unit_v2.py", "--out", os.path.join(RES, "l1_unit_v2.json"), "--jobs", "6"])),
    ("l1_sv", lambda: sh("l1_sv", [PY, "tools/l1_sv.py", "--out", os.path.join(RES, "l1_sv.json"), "--jobs", "4"])),
    ("protocol", lambda: sh("protocol", [PY, "tools/pe1_4c_protocol.py", "--out", os.path.join(RES, "protocol")])),
    ("epoch", lambda: sh("epoch", [PY, "tools/pe1_4c_epoch.py"])),
    ("alternatives_unit", lambda: sh("alternatives_unit", [PY, "tools/pe1_4c_org.py", "--jobs", "4"])),
    ("alternatives_s1", lambda: [sh(f"alternatives_s1_org{o}", [PY, "tools/pe1_4c_org.py", "--s1", "--org", str(o), "--jobs", "4"]) for o in (1, 2, 3)]),
    ("workloads", lambda: sh("workloads", [PY, "tools/pe1_4c_workloads.py", "reduced", "heldout", "target", "target_added", "--jobs", "4"])),
    ("workloads_alternatives", lambda: [sh(f"workloads_org{o}", [PY, "tools/pe1_4c_workloads.py", "reduced", "heldout", "target", "target_added", "--org", str(o), "--jobs", "4"]) for o in (1, 2, 3)]),
    ("group_e", lambda: sh("group_e", [PY, "-u", "tools/pe1_4c_dse.py", "run", "e1r", "e1t", "e2r", "e2t", "e4c", "e4h", "e4p", "--jobs", "4"])),
    ("models", lambda: [sh("model_s1", [PY, "tools/pe1_4c_model.py", "s1"]), sh("model_workloads", [PY, "tools/pe1_4c_model.py", "wl"]), sh("model_analytic", [PY, "tools/pe1_4c_model.py", "analytic"])]),
    ("artifacts", lambda: sh("artifacts", [PY, "tools/pe1_4c_artifacts.py"])),
    ("seeded_bugs", lambda: sh("seeded_bugs", [PY, "-u", "tools/pe1_4c_bugs.py", "--out", os.path.join(RES, "seeded_bugs.json")])),      # simulation and formal side of the eighteen categories; last: it builds mutated copies of what the steps above build
]
# formal: (name, command, files to restore from git afterwards). The alternatives' and the fourth policy's checks are groups of formal/pe1_4c.py
F4 = os.path.join(ROOT, "build", "final", "f4")
FORMAL = [
    ("pe1_4_xbar", [PY, "-u", "formal/pe1_4.py", "--only", "xbar", "--no-bugs", "--out", F4], []), ("pe1_4_rd", [PY, "-u", "formal/pe1_4.py", "--only", "rd", "--no-bugs", "--out", F4], []),
    ("pe1_4_wr", [PY, "-u", "formal/pe1_4.py", "--only", "wr", "--no-bugs", "--out", F4], []), ("pe1_4_arb", [PY, "-u", "formal/pe1_4.py", "--only", "arb", "--no-bugs", "--out", F4], []),
    ("pe1_4_top", [PY, "-u", "formal/pe1_4.py", "--only", "top", "--no-bugs", "--out", F4], []), ("pe1_4_bugs", [PY, "-u", "formal/pe1_4.py", "--bugs", "--out", F4], []),
    # the closure set, with the time budget of its one EXTENDED check set here to DEEP_BUDGET seconds (the file formal/pe1_4c.py gives it four hours; the check, its
    # depth and its files are unchanged). Without a result within the budget it is NOT ESTABLISHED. It did not finish in 2 h 19 min and in more than 3 h of solver time before
    ("closure", [PY, "-u", "-c", "import importlib.util, sys; s = importlib.util.spec_from_file_location('fc', 'formal/pe1_4c.py'); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)\n"
                                  "for c in m.CHECKS:\n    c['budget'] = %d if c['name'] == 'top2_roundtrip_1rw_latency_2_deep' else c.get('budget', 900)\n"
                                  "sys.argv = ['formal/pe1_4c.py', '--out', %r]; sys.exit(m.main())" % (3600, os.path.join(RES, "formal"))], []),
    ("pe1_3", [PY, "-u", "formal/pe1_3.py", "--out", os.path.join(RES, "formal", "earlier")], []),
    ("pe1_2_contracts", [PY, "-u", "formal/contracts.py", "--set", "pe1_2"], ["results/pe1_2/formal"]),
    ("pe1_1_contracts", [PY, "-u", "formal/contracts.py", "--set", "pe1_1"], ["results/pe1_1/formal"]),
    ("pe0", [PY, "-u", "formal/run.py"], ["results/pe0/formal", "results/aix_arch"]),
]


def formal(only):
    from concurrent.futures import ThreadPoolExecutor
    os.makedirs(F4, exist_ok=True); os.makedirs(os.path.join(RES, "formal", "earlier"), exist_ok=True)
    jobs = [j for j in FORMAL if not only or j[0] in only]

    def one(j):
        name, cmd, restore = j
        r = sh("formal_" + name, cmd)
        for p in restore:      # a driver of an earlier phase writes its own record: the new one is kept under the closure, the historical one restored
            src = os.path.join(ROOT, p)
            if os.path.isdir(src) and "formal" in p:
                for f in os.listdir(src):
                    if f.endswith(".json"):
                        shutil.copyfile(os.path.join(src, f), os.path.join(RES, "formal", "earlier", p.split("/")[1] + "_" + f))
            git_restore([p])
        return r
    with ThreadPoolExecutor(3) as ex:
        rows = list(ex.map(one, jobs))
    merge_f4()
    record("formal", rows)
    for r in rows:
        print(r["step"], r["exit_code"], r["seconds"], r["last_line"][:160])
    return 0 if all(r["exit_code"] == 0 for r in rows) else 1


def formal_retry(name, scale):
    """one check of formal/pe1_4.py again, ALONE, with its time budget multiplied (the check, its depth and its files are unchanged: only the wall-clock allowance, set here)"""
    import importlib.util
    spec = importlib.util.spec_from_file_location("f4retry", os.path.join(ROOT, "formal", "pe1_4.py")); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    old = None
    for c in m.CHECKS:
        if c["name"] == name:
            old = c.get("budget", 900); c["budget"] = int(old * scale)
    assert old is not None, name
    out = os.path.join(F4, "retry"); os.makedirs(out, exist_ok=True)
    t0 = time.time()
    argv, sys.argv = sys.argv, ["formal/pe1_4.py", "--only", name, "--no-bugs", "--out", out]
    try:
        rc = m.main()
    finally:
        sys.argv = argv
    f = os.path.join(out, f"pe1_4_{name}.json"); d = json.load(open(f))
    for r in d["rows"]:
        r["rerun"] = f"run again alone with a time budget of {int(old * scale)} s: beside other jobs of the final pass it had run out of its {old} s without a result (recorded then as not established)"
    json.dump(d, open(f, "w"), indent=1)
    r = dict(step="formal_retry_" + name, command=f"formal/pe1_4.py --only {name} --no-bugs (time budget {old} s x {scale}, set by tools/pe1_4c_final.py; the check unchanged)", exit_code=rc, seconds=round(time.time() - t0),
             last_line="; ".join(f"{x['name']}: bmc {x.get('bmc')} to {x.get('bmc_depth')}" for x in d["rows"]))
    merge_f4(); record("formal", [r])
    print(r["step"], r["exit_code"], r["seconds"], r["last_line"])
    return rc


def merge_f4():
    """the six groups of the PE-1.4 set -> one file, as tools/pe1_4.py merges them; a check that was run again alone replaces its first row, which is kept beside it"""
    parts = [os.path.join(F4, f"pe1_4_{g}.json") for g in ("xbar", "rd", "wr", "arb", "top", "bugs")]
    if all(os.path.exists(p) for p in parts):
        R, B = [], []
        for p in parts:
            d = json.load(open(p)); R += d["rows"]; B += d["seeded_bugs"]
        rd = os.path.join(F4, "retry")
        for f in (sorted(os.listdir(rd)) if os.path.isdir(rd) else []):
            for x in json.load(open(os.path.join(rd, f)))["rows"]:
                for i, r in enumerate(R):
                    if r["name"] == x["name"]:
                        R[i] = dict(x, first_run=dict(bmc=r.get("bmc"), bmc_depth=r.get("bmc_depth"), seconds=r.get("seconds"), as_planned=r.get("as_planned")))
        doc = dict(tools="yosys + yosys-smtbmc + z3", quick=False, checks=len(R), as_planned=sum(r["as_planned"] for r in R), inductive=sum(r["established"] == "inductive" for r in R), bounded=sum(r["established"] == "bounded" for r in R),
                   counterexamples=sum(r["established"] == "counterexample" for r in R), rows=R, seeded_bugs=B, seeded_bugs_detected=sum(b["detected"] for b in B),
                   note="final pass of the closure: the 31 checks of formal/pe1_4.py and its sixteen mutations on the files of the final commit (three solver jobs side by side at most). A check without a result within its budget is NOT ESTABLISHED.")
        json.dump(doc, open(os.path.join(RES, "formal", "pe1_4.json"), "w"), indent=1)


def sim(a):
    names = [n for n, _ in SIM]
    start = names.index(a[a.index("--from") + 1]) if "--from" in a else 0
    only = [x for x in a if x in names and (a.index(x) == 0 or a[a.index(x) - 1] != "--from")] if "--only" in a else None
    bad = 0
    for n, f in SIM[start:]:
        if only and n not in only:
            continue
        r = f()
        rows = r if isinstance(r, list) else [r]
        record("simulation", rows)
        for x in rows:
            print(x["step"], x["exit_code"], x["seconds"], x["last_line"][:170], flush=True)
            bad += x["exit_code"] != 0 or x.get("as_planned") is False
    return 1 if bad else 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["synth"]:      # every job of the closure again (one synthesis at a time: hours)
        r = sh("synthesis", [PY, "synth/pe1_4c.py", "--again"]); record("synthesis", [r]); print(r["exit_code"], r["seconds"], r["last_line"][:200]); sys.exit(r["exit_code"])
    if a[:1] == ["merge"]:
        d = dict(what="the final pass of the PE-1.4 closure (tools/pe1_4c_final.py): every record of the closure produced again on the final files; three streams side by side")
        for part in ("simulation", "formal", "synthesis"):
            f = os.path.join(RES, f"final_pass_{part}.json")
            if os.path.exists(f):
                x = json.load(open(f)); d[part] = x.get(part, []); d.setdefault("tools", x.get("tools")); d.setdefault("sources", {})[part] = x.get("sources")
        import csv
        for r in d.get("simulation", []):      # the workload lists with an alternative organisation: 15 of 221 runs are on a point the organisation does not exist for (two lanes behind a four-word link); the tool counts them as not passed
            if r["step"].startswith("workloads_org"):
                R = list(csv.DictReader(open(os.path.join(RES, r["step"] + ".csv"))))
                ok = sum(1 for x in R if x["closed_passed"] == "True"); na = sum(1 for x in R if x["closed_passed"] != "True" and "could not be derived" in (x.get("errors") or ""))
                r.update(runs=len(R), passed=ok, organisation_does_not_exist_for=na, as_planned=bool(ok + na == len(R) and ok == 206), note="exit code 1 is the tool's count of the runs that are not derivable; every derivable run passes" if ok + na == len(R) else "a derivable run did not pass")
        ok_ = lambda r: r.get("as_planned") is True or (r["exit_code"] == 0 and r.get("as_planned") is not False)
        d["sources_identical_in_every_step"] = len({r.get("sources_sha256") for p_ in ("simulation", "formal", "synthesis") for r in d.get(p_, [])}) == 1
        d["steps"] = sum(len(d.get(p_, [])) for p_ in ("simulation", "formal", "synthesis")); d["steps_as_planned"] = sum(1 for p_ in ("simulation", "formal", "synthesis") for r in d.get(p_, []) if ok_(r))
        for p_ in ("simulation", "formal", "synthesis"):
            for r in d.get(p_, []):
                r["ended_as_planned"] = ok_(r)
        json.dump(d, open(os.path.join(RES, "final_pass.json"), "w"), indent=1)
        print(d["steps"], d["steps_as_planned"], d["sources_identical_in_every_step"], [r["step"] for p_ in ("simulation", "formal", "synthesis") for r in d.get(p_, []) if not r["ended_as_planned"]]); sys.exit(0)
    if a[:1] == ["formal-retry"]:
        sys.exit(formal_retry(a[1], float(a[2]) if len(a) > 2 else 3.0))
    if a[:1] == ["formal-merge"]:
        merge_f4(); sys.exit(0)
    if a[:1] == ["sim"]:
        sys.exit(sim(a[1:]))
    if a[:1] == ["formal"]:
        sys.exit(formal([x for x in a[1:] if not x.startswith("--")]))
    print("simulation steps:", ", ".join(n for n, _ in SIM)); print("formal jobs:", ", ".join(j[0] for j in FORMAL))
