#!/usr/bin/env python3
"""Phase PE-1.2: DMA ingress organisation DSE (docs/22_pe1_2_ingress_dse.md).   make pe1_2 | make pe1_2-quick

    python3 tools/pe1_2.py <step> ... | all | quick          -> results/pe1_2/
      baseline     the PE-1.1 baseline (tag pe1_1-baseline) and what differs from it; historical results unchanged     -> baseline.json
      unit         every organisation's RTL against its cycle-exact model                                               -> unit.json
      screen       analytical screening with the models                                                                 -> screening.csv
      legal        the contract-legal baseline (reference FIFO, senders that hold their offers) beside the historical    -> legal_baseline.csv
      reduced      RTL, 8x8 and 16x16, five organisations                                                               -> reduced.csv
      target       RTL, 64x64 with 64-byte words, four and eight banks: the reference and the two selected             -> target.csv
      differential C++ against SV on the points                                                                         -> differential.csv
      protocol     the PE-1.1 protocol scenarios on every organisation, both benches                                    -> protocol.csv
      formal       bounded checks, induction attempts and seeded bugs for every organisation                            -> formal/contracts.json
      synth        generic synthesis and measured path depths of every organisation                                     -> ingress_synthesis.csv, synthesis/
      regression   the four historical suites on the reference organisation, both harnesses, monitors on                -> regression/, regression.csv
      traces       representative experiments: counters, Perfetto timelines, FST waveforms                              -> traces/
      versions     unit bench, reduced-scale subset and protocol scenarios under Verilator 5.020 (container)                -> verilator_5_020.json
      summary      Pareto table, manifest, analysis.md, report.html, summary.json
No step selects an architecture, and none feeds its result back into another run: the points are fixed lists in tools/ingress_dse.py.
"""
import csv, hashlib, json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
OUT = os.path.join(ROOT, "results", "pe1_2")
PY = sys.executable
TAG = "pe1_1-baseline"
SELECTED = "A,C,D"      # the reference and the two organisations taken to the target scale: fixed after the reduced-scale results (docs/22 says why)


def sh(*a):
    return subprocess.run(list(a), cwd=ROOT)


def git(*a):
    return subprocess.run(["git"] + list(a), cwd=ROOT, capture_output=True, text=True).stdout.strip()


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def baseline():
    """the PE-1.1 baseline: the tag, what changed since in files that existed then, and that the historical results are byte-identical"""
    os.makedirs(OUT, exist_ok=True)
    commit = git("rev-list", "-n", "1", TAG)
    changed = [l.split("\t") for l in git("diff", "--name-status", TAG, "--").splitlines()]
    hist = [c for c in changed if c[-1].startswith(("results/pe0/", "results/pe1_1/", "results/aix_arch/"))]
    rtl_mod = [c[-1] for c in changed if c[0] != "A" and c[-1].startswith("rtl/")]
    imported = json.load(open(os.path.join(ROOT, "provenance", "manifest.json")))
    files = imported.get("files", [])
    imp_bad = [f["path"] for f in files if isinstance(f, dict) and "path" in f and "sha256" in f and os.path.exists(os.path.join(ROOT, f["path"])) and sha(os.path.join(ROOT, f["path"])) != f["sha256"]]
    doc = dict(baseline_tag=TAG, baseline_commit=commit, pe0_tag_commit=git("rev-list", "-n", "1", "pe0-baseline"), head=git("rev-parse", "HEAD"),
               historical_result_files_changed=[c[-1] for c in hist], historical_results_unchanged=not hist,
               rtl_files_modified_since_baseline=rtl_mod, rtl_files_added_since_baseline=[c[-1] for c in changed if c[0] == "A" and c[-1].startswith("rtl/")],
               imported_files_differing_from_provenance=imp_bad,
               note="rtl/matrix_subsystem_top.sv (the wiring top of this repository, not imported RTL) instantiates the ingress buffer through rtl/dma/l0_ingress_sel.v; with INGORG = 0 that is rtl/dma/l0_ingress.v itself, unchanged. No imported RTL file is modified.")
    json.dump(doc, open(os.path.join(OUT, "baseline.json"), "w"), indent=1)
    print(json.dumps({k: doc[k] for k in ("baseline_commit", "historical_results_unchanged", "rtl_files_modified_since_baseline", "rtl_files_added_since_baseline", "imported_files_differing_from_provenance")}))
    # rtl/interfaces/files_sim.f: PE-1.3 added a simulation-only monitor to the list (the monitors of PE-1.1 are unchanged)
    return 0 if not hist and not imp_bad and set(rtl_mod) <= {"rtl/matrix_subsystem_top.sv", "rtl/files.f", "rtl/interfaces/files_sim.f"} else 1


def regression():
    rc = sh(PY, "tools/reproduce.py", "suites", "baseline", "regress", "validate", "pe_point", "--jobs", "6", "--out", os.path.join(OUT, "regression")).returncode
    return rc | regression_table()


def regression_table():
    """this phase's runs beside the PE-0 records and the PE-1.1 runs: cycles, harness identity, final memory, monitors"""
    import pe1_1 as Q
    Q.OUT = OUT
    rows, bad = Q.regression_table()      # against results/pe0/reproduction (the PE-0 baseline)
    old = {(r["suite"], r["config_id"]): r for r in csv.DictReader(open(os.path.join(ROOT, "results", "pe1_1", "regression.csv")))}
    out = []
    for r in rows:
        o = old[(r["suite"], r["config_id"])]
        same = r["pe1_1_cycles_cpp"] == o["pe1_1_cycles_cpp"] and r["pe1_1_cycles_sv"] == o["pe1_1_cycles_sv"] and r["contract_monitor_violations"] == int(o["contract_monitor_violations"]) and str(r["contract_monitor_transfers"]) == o["contract_monitor_transfers"]
        bad += not same
        d = {("pe1_2" + k[5:] if k.startswith("pe1_1") else k): v for k, v in r.items()}
        d.update(pe1_1_cycles_cpp=o["pe1_1_cycles_cpp"], identical_to_pe1_1=int(same))
        out.append(d)
    with open(os.path.join(OUT, "regression.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]), lineterminator="\n"); w.writeheader(); w.writerows(out)
    print(f"regression: {len(out)} runs, {bad} not as PE-0 / PE-1.1")
    return 1 if bad or len(out) != 186 else 0


def versions():
    """the unit bench, the CI subset of the reduced-scale points and the protocol scenarios under Verilator 5.020 (the CI version) in the container
    of tools/docker, against the committed results of the development version -> verilator_5_020.json. Without Docker: recorded as not verified."""
    out = os.path.join(OUT, "verilator_5_020.json")
    img = "aix-pe-verilator-5.020"
    if subprocess.run(["docker", "image", "inspect", img], capture_output=True).returncode:
        json.dump(dict(verified=False, reason="no Docker image " + img), open(out, "w"), indent=1)
        return 0
    code = ("import csv, json\n"
            "u = json.load(open('/tmp/b/o/unit.json'))['rows']; ur = json.load(open('results/pe1_2/unit.json'))['rows']\n"
            "p = list(csv.DictReader(open('/tmp/b/o/protocol.csv'))); pr = list(csv.DictReader(open('results/pe1_2/protocol.csv')))\n"
            "print('RESULT ' + json.dumps(dict(unit_runs=len(u), unit_traces_identical=sum(x['trace_sha256'] == y['trace_sha256'] and x['passed'] for x, y in zip(u, ur)), protocol_runs=len(p), protocol_rows_identical=sum(x == y for x, y in zip(p, pr)))))")
    r = subprocess.run(["docker", "run", "--rm", "-v", f"{ROOT}:/w", "-w", "/w", "-e", "PE_BUILD=/tmp/b", "-e", "PE_COMMITTED_BASES=1", img, "sh", "-c",
                        "verilator --version && python3 tools/ingress_unit.py --out /tmp/b/o/unit.json | tail -1 && python3 tools/ingress_dse.py ci --out /tmp/b/o | tail -1 && python3 tools/ingress_dse.py protocol --out /tmp/b/o > /dev/null && python3 -c \"" + code.replace('"', '\\"') + "\""],
                       capture_output=True, text=True)
    L = r.stdout.strip().splitlines()
    res = next((json.loads(l[7:]) for l in L if l.startswith("RESULT ")), {})
    ci = next((l for l in L if "points," in l), "")
    doc = dict(verified=bool(res), verilator=L[0] if L else "", reduced_ci=ci, **res, note="compared with the committed results of the development Verilator version")
    json.dump(doc, open(out, "w"), indent=1)
    print(json.dumps(doc))
    ok = res and res["unit_runs"] == res["unit_traces_identical"] and res["protocol_runs"] == res["protocol_rows_identical"] and " 0 differ" in ci
    return 0 if ok else 1


def summary():
    import pe1_2_report as RP
    return RP.write()


D = lambda *a: (lambda: sh(PY, "tools/ingress_dse.py", *a).returncode)
STEPS = dict(
    baseline=baseline,
    unit=lambda: sh(PY, "tools/ingress_unit.py", "--out", os.path.join(OUT, "unit.json")).returncode,
    screen=D("screen"), legal=D("baseline"), reduced=D("reduced"), target=D("target", SELECTED), differential=D("differential", "r8_fresh_post_b4,r8_split_post2_b4,r16_b8_w3,t64_fresh_post2_b8"),
    protocol=D("protocol"), traces=D("traces"), versions=versions,
    formal=lambda: sh(PY, "formal/contracts.py", "--set", "pe1_2").returncode,
    synth=lambda: sh(PY, "synth/ingress.py").returncode,
    regression=regression,
    summary=summary,
)
QUICK = dict(STEPS, formal=lambda: sh(PY, "formal/contracts.py", "--set", "pe1_2", "--quick", "--out", os.path.join(ROOT, "build", "formal_pe1_2_ci")).returncode,
             unit=lambda: sh(PY, "tools/ingress_unit.py").returncode, protocol=D("protocol", "--out", os.path.join(ROOT, "build", "pe1_2_ci")), reduced=D("ci", "--out", os.path.join(ROOT, "build", "pe1_2_ci")))


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a == ["all"]:
        todo, S = ["baseline", "unit", "screen", "legal", "reduced", "target", "differential", "protocol", "formal", "synth", "regression", "traces", "versions", "summary"], STEPS
    elif a == ["quick"]:
        todo, S = ["baseline", "unit", "protocol", "reduced"], QUICK      # the formal checks run in CI's synthesis and formal job (formal/contracts.py --set pe1_2 --quick)
    else:
        todo, S = a, STEPS
    rc = 0
    for st in todo:
        r = S[st]()
        print(f"pe1_2 {st}: {'ok' if not r else 'FAILED'}", flush=True)
        rc |= int(bool(r))
    return rc


if __name__ == "__main__":
    sys.exit(main())
