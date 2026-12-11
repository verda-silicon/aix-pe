#!/usr/bin/env python3
"""Baseline reproduction of PE-0 (docs/10_baseline_reproduction.md): everything is run, nothing is copied from a record.

    python3 tools/reproduce.py legacy [--pass-only] [step ...]     the unchanged aix-arch flow (SV bench, its harness) in this repository, compared with what aix-arch recorded
                                                     steps: baseline validate regress mutants progress p51_regress ... p524e_mutants phase4   (default: all)
    python3 tools/reproduce.py reference <clone of aix-arch> [step ...]     the same commands in the original repository, and their output against the migrated flow's
    python3 tools/reproduce.py suites [suite ...]    the suites through the C++ harness and the SV bench on the same workload files: baseline regress validate
    python3 tools/reproduce.py pe_point_model        the two runs on config/pe.yaml against the cycle model
    python3 tools/reproduce.py summary               -> results/pe0/reproduction/summary.json from the two above

A legacy step re-runs a command of the aix-arch harness, which rewrites its record files under results/aix_arch/. The rewritten files are
compared with the imported records (ignoring host-dependent fields: wall times, tool versions, the commit id) and the records are then restored.
"""
import csv, hashlib, io, json, os, shutil, subprocess, sys, time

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
    # the regressions and seeded bugs of the earlier phases, on today's RTL and bench. In aix-arch `tb/p524e1.py earlier` wraps these twelve commands;
    # the wrapper then reads records with `git show HEAD:results/phase5_2_4e/...`, a path that exists only in aix-arch, so the commands are run directly here
    "p51_regress": (["legacy/tb/p51.py", "regress"], "phase 5.1: engine regression"),
    "p522_regress": (["legacy/tb/p522.py", "regress"], "phase 5.2.2: feeder regression"),
    "p523_regress": (["legacy/tb/p523.py", "regress"], "phase 5.2.3: L0 unit bench and the engine on every kind of L0"),
    "p523_mutants": (["legacy/tb/p523.py", "mutants"], "phase 5.2.3: seeded bugs in the banked L0"),
    "p524a_regress": (["legacy/tb/p524a.py", "regress"], "phase 5.2.4a: unit benches and the engine with result writeback"),
    "p524a_mutants": (["legacy/tb/p524a.py", "mutants"], "phase 5.2.4a: seeded bugs in the write path"),
    "p524b_regress": (["legacy/tb/p524b.py", "regress"], "phase 5.2.4b: DMA unit bench and the engine with DMA refill"),
    "p524c_regress": (["legacy/tb/p524c.py", "regress"], "phase 5.2.4c: the engine with converter candidates and FIFO depths"),
    "p524d_regress": (["legacy/tb/p524d.py", "regress"], "phase 5.2.4d: the vector-unit client, unit bench and engine"),
    "p524d_mutants": (["legacy/tb/p524d.py", "mutants"], "phase 5.2.4d: seeded bugs in the client and the read arbitration"),
    "p524e_regress": (["legacy/tb/p524e.py", "regress"], "phase 5.2.4e: every client with the phase's arbitrations"),
    "p524e_mutants": (["legacy/tb/p524e.py", "mutants"], "phase 5.2.4e: seeded bugs in the arbitrations"),
    "phase4": (["legacy/tb/regress.py"], "phase-4 benches: mx_engine, drain_fwd, sem_engine, pe_top, with their mutation suites"),
}
HOST_KEYS = ("wall", "runtime", "seconds", "tools", "tool", "git", "solver", "elapsed", "time_s", "host", "date", "sim_cmd")


def snapshot(rec=None):
    rec = rec or REC
    out = {}
    for d, _, fs in os.walk(rec):
        if any(x in d for x in ("/workloads", "/traces", "/plots")):
            continue
        for f in fs:
            p = os.path.join(d, f)
            out[os.path.relpath(p, rec)] = open(p, "rb").read()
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


def legacy(steps, pass_only=False):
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
        ad = os.path.join(ROOT, "build", "legacy_after", st)      # what the command wrote, kept for the comparison with a run of the original repository (`reference`)
        shutil.rmtree(ad, ignore_errors=True)
        for k in changed:
            os.makedirs(os.path.dirname(os.path.join(ad, k)), exist_ok=True)
            open(os.path.join(ad, k), "wb").write(after[k])
        real = {k: v for k, v in diffs.items() if v}
        doc[st] = dict(command="python3 " + " ".join(cmd), what=what, exit_code=r.returncode, seconds=round(time.time() - t0), records_rewritten=changed, records_identical_apart_from_host_fields=sorted(k for k, v in diffs.items() if not v),
                       records_with_differences=real, new_files=new, last_lines=r.stdout.strip().splitlines()[-4:], equivalent=(r.returncode == 0 and not real))
        json.dump(doc, open(path, "w"), indent=1)
        print(f"{st:9s} exit {r.returncode}, {doc[st]['seconds']} s, {len(changed)} records rewritten, {len(real)} with differences: {'EQUIVALENT' if doc[st]['equivalent'] else 'CHECK'}  | {doc[st]['last_lines'][-1][:150] if doc[st]['last_lines'] else ''}", flush=True)
        for k, v in real.items():
            for x in v[:6]:
                print(f"     {k}{x[:230]}", flush=True)
    if pass_only:      # another simulator version than the records': the commands must pass; their records are compared and printed, not required to be equal
        return 0 if all(doc[s]["exit_code"] == 0 for s in steps) else 1
    return 0 if all(doc[s]["equivalent"] for s in steps) else 1


def reference(clone, steps):
    """the same commands in a checkout of the ORIGINAL repository at the source commit, and what they write compared with what the migrated flow wrote
    (build/legacy_after/, from `legacy`). This is the direct comparison: both freshly run, same host, same tools. -> reference_flow.json
    The checkout must be a throw-away clone (the commands rewrite its result files): git clone <aix-arch> build/aix_arch_ref"""
    man = json.load(open(os.path.join(ROOT, "provenance", "manifest.json")))
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=clone, capture_output=True, text=True).stdout.strip()
    assert head == man["source_commit"], f"{clone} is at {head}, the source commit is {man['source_commit']}"
    assert os.path.realpath(clone).startswith(os.path.realpath(os.path.join(ROOT, "build"))), "the reference checkout must be a throw-away clone under build/"
    rec = os.path.join(clone, "results")
    path = os.path.join(OUT, "reference_flow.json")
    doc = json.load(open(path)) if os.path.exists(path) else {}
    for st in steps:
        cmd, what = STEPS[st]
        cmd = [cmd[0].replace("legacy/", "", 1)] + cmd[1:]
        before = snapshot(rec)
        t0 = time.time()
        r = subprocess.run([sys.executable] + cmd, cwd=clone, capture_output=True, text=True)
        after = snapshot(rec)
        for k, v in before.items():
            if after.get(k) != v:
                open(os.path.join(rec, k), "wb").write(v)
        for k in after:
            if k not in before:
                os.remove(os.path.join(rec, k))
        ad = os.path.join(ROOT, "build", "legacy_after", st)
        mine = {os.path.relpath(os.path.join(d, f), ad): open(os.path.join(d, f), "rb").read() for d, _, fs in os.walk(ad) for f in fs}
        ref = {k: after[k] for k in after if after[k] != before.get(k)}
        diffs = {}
        for k in sorted(set(mine) | set(ref)):
            d = file_diff(k, ref.get(k, before.get(k, b"")), mine.get(k, before.get(k, b"")))      # a file only one side rewrote is compared with the record on the other side
            if d:
                diffs[k] = d
        doc[st] = dict(command="python3 " + " ".join(cmd), what=what, original_repository_commit=head, exit_code_original=r.returncode, seconds=round(time.time() - t0), files_written_by_the_original=sorted(ref), files_written_by_the_migrated_flow=sorted(mine),
                       differences_between_original_and_migrated=diffs, last_line_original=(r.stdout.strip().splitlines() or [""])[-1], identical=(not diffs))
        json.dump(doc, open(path, "w"), indent=1)
        print(f"{st:14s} original exit {r.returncode}, {doc[st]['seconds']} s; files {len(ref)} / {len(mine)}; original vs migrated: {'IDENTICAL apart from host fields' if not diffs else 'DIFFERENT ' + str(list(diffs.items())[:1])[:300]}", flush=True)
    return 0 if all(doc[s_]["identical"] for s_ in steps) else 1


SUITE_COLS = ["suite", "config_id", "workload_id", "categories", "held_out", "configuration", "recorded_cycles_aix_arch", "cycles_sv_bench", "cycles_cpp_harness", "sv_bench_passed", "cpp_harness_passed", "harnesses_identical",
              "counters_compared", "files_compared", "final_memory_mismatches_sv", "final_memory_mismatches_cpp", "reproduced", "differences"]


def suites(names, jobs=6, out=None):
    import pe_run as P
    OUT = out or globals()["OUT"]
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
        if out:      # PE-1.1: the contract monitors and the counters compared with the baseline, per run
            json.dump([dict(config_id=r["config_id"], id=r["id"], proto_violations=r["proto_violations"], proto_channels_with_violations=r["proto_channels_with_violations"], proto_transfers=r["proto_transfers"], metrics=r["metrics"]) for r in res],
                      open(os.path.join(OUT, f"{name}_monitors.json"), "w"), indent=0)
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
    p, pr = os.path.join(OUT, "legacy_flow.json"), os.path.join(OUT, "reference_flow.json")
    if os.path.exists(p):
        ref = json.load(open(pr)) if os.path.exists(pr) else {}
        for k, v in json.load(open(p)).items():
            if k not in STEPS:
                continue
            o = ref.get(k)
            out["legacy_flow"][k] = dict(what=v["what"], command=v["command"], exit_code=v["exit_code"], equals_the_imported_record=v["equivalent"], records_rewritten=len(v["records_rewritten"]), records_with_differences=v["records_with_differences"],
                                         original_repository_rerun=(dict(exit_code=o["exit_code_original"], identical_to_migrated=o["identical"], differences=o["differences_between_original_and_migrated"]) if o else None),
                                         equivalent=bool(v["exit_code"] == 0 and (v["equivalent"] or (o and o["identical"] and o["exit_code_original"] == 0))), result=v["last_lines"][-1] if v["last_lines"] else "")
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
    if a[0] == "reference":
        sys.exit(reference(os.path.abspath(rest[0]), rest[1:] or [k for k in STEPS if k.startswith("p5") or k == "phase4"]))
    if a[0] == "pe_point_model":
        sys.exit(pe_point_model())
    out = a[a.index("--out") + 1] if "--out" in a else None
    rest = [x for x in rest if x != out]
    sys.exit(legacy(rest or list(STEPS), pass_only="--pass-only" in a) if a[0] == "legacy" else suites(rest or ["baseline", "regress", "validate"], jobs, out) if a[0] == "suites" else summary())
