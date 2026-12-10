#!/usr/bin/env python3
"""The experiments kept in results/pe0/: `make profile`. One directory per experiment with the full artifact set (tools/experiment.py).

    python3 tools/profile_set.py [--target] [--waves NAME]      --target adds the four 64x64 baseline runs (large traces, not committed)
"""
import json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import experiment as EX, suites as SU  # noqa: E402


def main():
    a = sys.argv[1:]
    idx = json.load(open(os.path.join(SU.WLDIR, "index.json")))["workloads"]
    todo = [(w["file"][:-8], os.path.join(SU.WLDIR, w["file"])) for w in idx]
    if "--target" in a:
        todo += [("baseline_target_" + ent[1].split("__")[0] + "_d" + str(ent[2]["rate"]), p) for p, ent in SU.prepare("baseline", quiet=True) if ent[1].startswith("t_")]
    waves = a[a.index("--waves") + 1] if "--waves" in a else None
    out, bad = [], 0
    for name, path in todo:
        r = EX.run(name, path, waves=(name == waves))
        s = r["summary"]
        out.append(dict(experiment=name, passed=r["passed"], cycles=r["cycles"], recorded_cycles_aix_arch=r["expected"], matrix_utilization=s["matrix"]["matrix_utilization"], useful_macs=s["matrix"]["useful_mac_operations"], tiles=s["tiles"]))
        bad += not (r["passed"] and r["cycles"] == r["expected"])
        print(f"{name:44s} {'PASS' if r['passed'] else 'FAIL'} {r['cycles']} cycles (recorded {r['expected']}), utilization {s['matrix']['matrix_utilization']}", flush=True)
    json.dump(dict(evidence="RTL-SIMULATED", experiments=out), open(os.path.join(ROOT, "results", "pe0", "experiments.json"), "w"), indent=1)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
