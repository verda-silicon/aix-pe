#!/usr/bin/env python3
"""Baseline reproduction of PE-0 (docs/10_baseline_reproduction.md): everything is run, nothing is copied from a record.

    python3 tools/reproduce.py legacy [step ...]     the unchanged aix-arch flow (SV bench, its harness) in this repository, compared with what aix-arch recorded
                                                     steps: baseline validate regress mutants progress earlier phase4   (default: all)
    python3 tools/reproduce.py suites [suite ...]    the suites through the C++ harness and the SV bench on the same workload files: baseline regress validate
    python3 tools/reproduce.py pe_point_model        the two runs on config/pe.yaml against the cycle model
    python3 tools/reproduce.py summary               -> results/pe0/reproduction/summary.json from the two above

A legacy step re-runs a command of the aix-arch harness, which rewrites its record files under results/aix_arch/. The rewritten files are
compared with the imported records (ignoring host-dependent fields: wall times, tool versions, the commit id) and the records are then restored.
"""
import csv, hashlib, io, json, os, subprocess, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
OUT = os.path.join(ROOT, "results", "pe0", "reproduction")
REC = os.path.join(ROOT, "results", "aix_arch")
STEPS = {  # name -> (command, what)
    "baseline": (["legacy/tb/p524e1.py", "baseline"], "the six baseline observations: cycle model and SV bench"),
    "validate": (["legacy/tb/p524e1.py", "validate"], "the 88 RTL runs of the phase-5.2.4e.1 validation against the committed predictions"),
    "regress": (["legacy/tb/p524e1.py", "regress"], "8x8 regression: every client, write policy and link model, against the cycle model"),
    "mutants": (["legacy/tb/p524e1.py", "mutants"], "seeded RTL bugs of phase 5.2.4e.1"),
    "progress": (["legacy/tb/p524e1.py", "progress"], "forward-progress runs"),
    "earlier": (["legacy/tb/p524e1.py", "earlier"], "the regressions and seeded bugs of phases 5.1 to 5.2.4e, re-run and compared with their records"),
    "phase4": (["legacy/tb/regress.py"], "phase-4 benches: mx_engine, drain_fwd, sem_engine, pe_top, with their mutation suites"),
}
HOST_KEYS = ("wall", "runtime", "seconds", "tools", "tool", "git", "solver", "elapsed", "time_s", "host", "date", "sim_cmd")


def snapshot():
    out = {}
    for d, _, fs in os.walk(REC):
        if any(x in d for x in ("/workloads", "/traces", "/plots")):
            continue
        for f in fs:
            p = os.path.join(d, f)
            out[os.path.relpath(p, REC)] = open(p, "rb").read()
    return out


def _host(k):
    return any(h in str(k).lower() for h in HOST_KEYS)


def _jdiff(a, b, path=""):
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b), key=str):
            if _host(k):
                continue
            out += [f"{path}/{k}: only in one"] if (k not in a or k not in b) else _jdiff(a[k], b[k], f"{path}/{k}")
        return out
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return [f"{path}: {len(a)} / {len(b)} entries"]
        return [x for i, (u, v) in enumerate(zip(a, b)) for x in _jdiff(u, v, f"{path}[{i}]")]
    return [] if a == b else [f"{path}: recorded {str(a)[:60]!r}, here {str(b)[:60]!r}"]


def file_diff(name, old, new):
    """-> differences that are not host-dependent"""
    if old == new:
        return []
    try:
        if name.endswith(".json"):
            return _jdiff(json.loads(old), json.loads(new))[:12]
        if name.endswith(".csv"):
            a, b = (list(csv.DictReader(io.StringIO(x.decode()))) for x in (old, new))
            if len(a) != len(b):
                return [f"{len(a)} / {len(b)} rows"]
            return [f"row {i} {k}: recorded {u[k]!r}, here {v.get(k)!r}" for i, (u, v) in enumerate(zip(a, b)) for k in u if not _host(k) and u[k] != v.get(k)][:12]
    except Exception as e:
        return [f"not comparable: {e}"]
    return ["bytes differ"]


def legacy(steps):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "legacy_flow.json")
    doc = json.load(open(path)) if os.path.exists(path) else {}
    for st in steps:
        cmd, what = STEPS[st]
        before = snapshot()
        t0 = time.time()
        r = subprocess.run([sys.executable] + cmd, cwd=ROOT, capture_output=True, text=True)
        after = snapshot()
        changed = sorted(k for k in after if after[k] != before.get(k))
        diffs = {k: file_diff(k, before[k], after[k]) for k in changed if k in before}
        new = sorted(k for k in after if k not in before)
        for k, v in before.items():      # the imported records are the reference: put them back
            if after.get(k) != v:
                open(os.path.join(REC, k), "wb").write(v)
        for k in new:
            os.remove(os.path.join(REC, k))
        real = {k: v for k, v in diffs.items() if v}
        doc[st] = dict(command="python3 " + " ".join(cmd), what=what, exit_code=r.returncode, seconds=round(time.time() - t0), records_rewritten=changed, records_identical_apart_from_host_fields=sorted(k for k, v in diffs.items() if not v),
                       records_with_differences=real, new_files=new, last_lines=r.stdout.strip().splitlines()[-4:], equivalent=(r.returncode == 0 and not real))
        json.dump(doc, open(path, "w"), indent=1)
        print(f"{st:9s} exit {r.returncode}, {doc[st]['seconds']} s, {len(changed)} records rewritten, {len(real)} with differences: {'EQUIVALENT' if doc[st]['equivalent'] else 'CHECK'}  | {doc[st]['last_lines'][-1][:150] if doc[st]['last_lines'] else ''}", flush=True)
    return 0 if all(doc[s]["equivalent"] for s in steps) else 1


SUITE_COLS = ["suite", "config_id", "workload_id", "categories", "held_out", "configuration", "recorded_cycles_aix_arch", "cycles_sv_bench", "cycles_cpp_harness", "sv_bench_passed", "cpp_harness_passed", "harnesses_identical",
              "counters_compared", "files_compared", "final_memory_mismatches_sv", "final_memory_mismatches_cpp", "reproduced", "differences"]


def suites(names, jobs=6):
    import pe_run as P
    os.makedirs(OUT, exist_ok=True)
    bad = 0
    for name in names:
        t0 = time.time()
        res = P.suite(name, jobs=jobs)
        with open(os.path.join(OUT, f"{name}.csv"), "w", newline="") as f:
            w = csv.writer(f, lineterminator="\n"); w.writerow(SUITE_COLS)
            for r in res:
                w.writerow([name, r["config_id"], r["id"], "|".join(r["categories"]), int(r["held_out"]), r["config"], r["expected_cycles"], r["cycles_sv"], r["cycles_cpp"], int(r["sv_passed"]), int(r["cpp_passed"]), int(r["equal"]),
                            r["counters_compared"], " ".join(r["files_compared"]), r["final_memory_mismatches_sv"], r["final_memory_mismatches_cpp"], int(r["reproduced"]), "; ".join(r["differences"] + r["errors"])[:300]])
        with open(os.path.join(OUT, f"{name}_host.json"), "w") as f:      # host timing apart: it is not reproducible
            json.dump(dict(suite=name, seconds=round(time.time() - t0), jobs=jobs, runs=[dict(id=r["id"], sim_cycles=r["sim_cycles"], cpp_seconds=r["wall_cpp"], cpp_process_seconds=r["wall_cpp_process"], sv_process_seconds=r["wall_sv_process"]) for r in res]), f, indent=0)
        n = sum(r["reproduced"] for r in res); bad += n != len(res)
        print(f"{name}: {n} of {len(res)} reproduced (recorded cycles = SV bench = C++ harness, all outputs identical) in {time.time() - t0:.0f} s", flush=True)
        for r in res:
            if not r["reproduced"]:
                print("  NOT REPRODUCED", r["config_id"], r["expected_cycles"], r["cycles_sv"], r["cycles_cpp"], r["differences"][:2], r["errors"][:2])
    return 1 if bad else 0


def summary():
    out = dict(source_commit=json.load(open(os.path.join(ROOT, "provenance", "manifest.json")))["source_commit"], suites={}, legacy_flow={})
    for name in ("baseline", "regress", "validate", "pe_point"):
        p = os.path.join(OUT, f"{name}.csv")
        if os.path.exists(p):
            R = list(csv.DictReader(open(p)))
            out["suites"][name] = dict(runs=len(R), reproduced=sum(int(r["reproduced"]) for r in R), sv_bench_equals_record=sum(r["cycles_sv_bench"] == r["recorded_cycles_aix_arch"] for r in R) if name != "pe_point" else None,
                                       cpp_equals_sv_in_every_output=sum(int(r["harnesses_identical"]) for r in R), final_memory_mismatches=sum(int(r["final_memory_mismatches_cpp"]) + int(r["final_memory_mismatches_sv"]) for r in R),
                                       held_out=sum(int(r["held_out"]) for r in R), target_scale=sum(r["config_id"].startswith(("t_", "pe_point__t_")) for r in R), hardware_points=len({r["configuration"] for r in R}),
                                       counters_per_run=sorted({int(r["counters_compared"]) for r in R}), simulated_cycles=sum(x["sim_cycles"] for x in json.load(open(os.path.join(OUT, f"{name}_host.json")))["runs"]))
    p = os.path.join(OUT, "legacy_flow.json")
    if os.path.exists(p):
        for k, v in json.load(open(p)).items():
            out["legacy_flow"][k] = dict(what=v["what"], command=v["command"], exit_code=v["exit_code"], equivalent=v["equivalent"], records_rewritten=len(v["records_rewritten"]), records_with_differences=v["records_with_differences"], result=v["last_lines"][-1] if v["last_lines"] else "")
    json.dump(out, open(os.path.join(OUT, "summary.json"), "w"), indent=1)
    print(json.dumps({k: {n: (s.get("reproduced"), s.get("runs")) if k == "suites" else s["equivalent"] for n, s in v.items()} for k, v in out.items() if isinstance(v, dict)}))
    return 0


def pe_point_model():
    """the two runs on config/pe.yaml against the cycle model (there is no aix-arch record for them) -> pe_point_model.json"""
    import tempfile
    import pe_run as P, suites as SU, workload as WL
    sys.path.insert(0, ROOT)
    from model.cycle import pe_cycle as CY
    rows = []
    for path, ent in SU.prepare("pe_point", quiet=True):
        w = WL.load(path)
        d = tempfile.mkdtemp()
        r = P.run_cpp(path, d)
        m = CY.predict(w)
        done = {}
        for line in open(os.path.join(d, "cpp.ev")):
            f = line.split(",")
            if f[1] == "complete":
                done[int(f[2])] = int(f[0])
        rows.append(dict(config_id=ent[1], configuration=os.path.relpath(r["cfg"], ROOT), rtl_passed=r["ok"], rtl_cycles=r["cnt"].get("cycles"), cycle_model_cycles=m["cycles"], tiles=len(w["tiles"]),
                         tile_completions_equal=m["tile_completion_cycles"] == [done.get(t) for t in range(len(w["tiles"]))], cycles_equal=m["cycles"] == r["cnt"].get("cycles"),
                         matrix_utilization_rtl=round((r["cnt"]["macs_p0"] + r["cnt"]["macs_p1"]) / (w["hardware"]["R"] * w["hardware"]["C"] * r["cnt"]["cycles"]), 5), final_memory_mismatches=r["cnt"].get("l0_image_mismatches"),
                         longest_write_wait=[r["cnt"].get(f"wwait_c{c}_max") for c in range(4)], wait_bound_plus_clients=w["hardware"]["L0WBND"] + 3))
        print(rows[-1], flush=True)
    json.dump(dict(evidence="RTL-SIMULATED (rtl_*), CYCLE-SIMULATED (cycle_model_*)", note="new stimulus on the candidate point of config/pe.yaml; not a reproduction of an aix-arch result", runs=rows), open(os.path.join(OUT, "pe_point_model.json"), "w"), indent=1)
    return 0 if all(x["rtl_passed"] and x["cycles_equal"] and x["tile_completions_equal"] for x in rows) else 1


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 6
    rest = [x for i, x in enumerate(a[1:]) if not x.startswith("--") and a[1:][i - 1] != "--jobs"]
    if a[0] == "pe_point_model":
        sys.exit(pe_point_model())
    sys.exit(legacy(rest or list(STEPS)) if a[0] == "legacy" else suites(rest or ["baseline", "regress", "validate"], jobs) if a[0] == "suites" else summary())
