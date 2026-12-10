#!/usr/bin/env python3
"""Host simulation speed of the two RTL harnesses on the baseline workloads: `make benchmark` -> results/pe0/benchmark/host_speed.{json,csv}

Both run the same RTL under Verilator on one thread: the SV bench as `--binary --timing` (the flow of aix-arch), the C++ harness as `--cc --exe`.
Each workload is run REPEAT times per harness and profiling setting, one process at a time; the fastest run counts. Wall time is the whole
process (workload parsing included). The cycle counts are checked against the aix-arch record on every run.
Host timing depends on the machine and its load: these numbers describe this run, on the host named in the file, and nothing else.
"""
import csv, json, os, platform, shutil, subprocess, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import pe_run as P, suites as SU, workload as WL  # noqa: E402

OUT = os.path.join(ROOT, "results", "pe0", "benchmark")
REPEAT = 3


def main():
    os.makedirs(OUT, exist_ok=True)
    items = SU.prepare("baseline", quiet=True)
    rows = []
    for path, ent in items:
        w = WL.load(path)
        cfg = P.config_for(w["hardware"])
        P.build_cpp(cfg); P.build_sv(cfg)
        for prof in (6, 0):
            ov = dict(prof=prof, cyc=1 if prof else 0)
            best = {}
            for flow in ("sv", "cpp"):
                for _ in range(REPEAT):
                    d = os.path.join(P.BUILD, "bench", w["id"])
                    shutil.rmtree(d, ignore_errors=True)
                    r = P.run_sv(path, d, overrides=ov) if flow == "sv" else P.run_cpp(path, d, extra=[x for k, v in ov.items() for x in ("--opt", f"{k}={v}")])
                    assert r["ok"] and r["cnt"]["cycles"] == w["source"]["expected_cycles"], (w["id"], flow, r["errors"])
                    if flow not in best or r["wall"] < best[flow]["wall"]:
                        best[flow] = dict(wall=r["wall"], inner=r["host"].get("wall_seconds"), sim_cycles=r["cnt"]["sim_cycles"])
                    shutil.rmtree(d, ignore_errors=True)
            n = best["cpp"]["sim_cycles"]
            rows.append(dict(workload=w["id"], config_id=ent[1], array=f"{w['hardware']['R']}x{w['hardware']['C']}", profiling="full (level 6, per-cycle files)" if prof else "off (events and checks only)", simulated_cycles=n,
                             sv_bench_seconds=best["sv"]["wall"], cpp_harness_seconds=best["cpp"]["wall"], cpp_harness_seconds_simulation_only=best["cpp"]["inner"],
                             sv_bench_cycles_per_second=round(n / best["sv"]["wall"]), cpp_harness_cycles_per_second=round(n / best["cpp"]["wall"]), speed_ratio_cpp_over_sv=round(best["sv"]["wall"] / best["cpp"]["wall"], 2)))
            print({k: rows[-1][k] for k in ("workload", "array", "profiling", "simulated_cycles", "sv_bench_seconds", "cpp_harness_seconds", "speed_ratio_cpp_over_sv")}, flush=True)
    host = dict(machine=platform.machine(), system=platform.platform(), cpus=os.cpu_count(), verilator=subprocess.run(["verilator", "--version"], capture_output=True, text=True).stdout.strip(),
                compiler=subprocess.run(["c++", "--version"], capture_output=True, text=True).stdout.splitlines()[0], repeat=REPEAT, measure="fastest of the repeats; whole process, one at a time, one thread")
    json.dump(dict(evidence="measured host wall time of RTL simulations (not a property of the design)", host=host, rows=rows), open(os.path.join(OUT, "host_speed.json"), "w"), indent=1)
    with open(os.path.join(OUT, "host_speed.csv"), "w", newline="") as f:
        cw = csv.writer(f, lineterminator="\n"); cw.writerow(list(rows[0])); cw.writerows([list(r.values()) for r in rows])
    return 0


if __name__ == "__main__":
    sys.exit(main())
