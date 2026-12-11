#!/usr/bin/env python3
"""PE-1.1 entry point: every step runs real tests or simulations and writes results/pe1_1/ (docs/20_pe1_1_engineering_closure.md).

    python3 tools/pe1_1.py all                 everything below, in order (long: the regression includes the 64x64 runs and builds ~60 hardware points)
    python3 tools/pe1_1.py quick               what CI runs: baseline protocol formal-quick synth-smoke profile-small summary
    python3 tools/pe1_1.py <step> ...          baseline   the PE-0 baseline: tag, commit, tool versions, configuration and workload hashes; what changed since
                                               synth      every synthesis job (feeder included)            -> synthesis/, synthesis_summary.csv
                                               critpath   critical-path attribution                         -> critical_paths.json
                                               stimulus   tb_fwd under two Verilator versions               -> stimulus/tb_fwd_versions.json
                                               formal     contract checks + the PE-0 proofs                 -> formal/, formal_summary.json
                                               protocol   protocol scenarios, C++ and SV benches            -> protocol/protocol.json
                                               regression the four suites, both harnesses, monitors on      -> regression/, regression.csv
                                               profile    the trace scenarios with their artifact sets      -> <experiment>/
                                               summary    summary.json, analysis.md, report.html, reproduce.sh (from the files above; runs nothing)
Evidence classes are written into every file. Nothing here writes a number that a step did not measure.
"""
import csv, glob, hashlib, json, os, shutil, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), os.path.join(ROOT, "sim", "profiling"), ROOT]
OUT = os.path.join(ROOT, "results", "pe1_1")
TAG = "pe0-baseline"
PY = sys.executable


def sh(*a, check=False):
    return subprocess.run(a, cwd=ROOT, capture_output=True, text=True, check=check)


def J(*p):
    f = os.path.join(OUT, *p)
    return json.load(open(f)) if os.path.exists(f) else None


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def baseline():
    """the PE-0 baseline this phase is compared with, and what differs from it in the working tree"""
    os.makedirs(OUT, exist_ok=True)
    commit = sh("git", "rev-parse", f"{TAG}^{{commit}}").stdout.strip()
    tagobj = sh("git", "cat-file", "-t", TAG).stdout.strip()
    man = json.load(open(os.path.join(ROOT, "provenance", "manifest.json")))
    at = lambda p: sh("git", "show", f"{TAG}:{p}").stdout
    cfg = {os.path.basename(p): dict(sha256_now=sha(p), sha256_at_baseline=(hashlib.sha256(at(os.path.relpath(p, ROOT)).encode()).hexdigest() if sh("git", "cat-file", "-e", f"{TAG}:{os.path.relpath(p, ROOT)}").returncode == 0 else None))
           for p in sorted(glob.glob(os.path.join(ROOT, "config", "*.yaml")))}
    for v in cfg.values():
        v["unchanged"] = v["sha256_at_baseline"] is None or v["sha256_now"] == v["sha256_at_baseline"]
    idx = json.load(open(os.path.join(ROOT, "tests", "workloads", "index.json")))["workloads"]
    changed = [l.split("\t") for l in sh("git", "diff", "--name-status", TAG, "--").stdout.splitlines()] + [["A", l[3:]] for l in sh("git", "status", "--porcelain").stdout.splitlines() if l.startswith("??")]
    def cat(p):
        if p.startswith("results/pe0") or p.startswith("results/aix_arch"):
            return "PE-0 evidence"
        if p.startswith(("rtl/interfaces", "formal/contracts")):
            return "new: contract monitors and formal harnesses (simulation / formal only)"
        if p == "rtl/matrix_subsystem_top.sv":
            return "integration top: monitor block added under PE_PROTOCOL_MONITORS (simulation only)"
        if p in ("rtl/dma/l0_ingress_sel.v", "rtl/dma/l0_ingress_lanes.v", "rtl/dma/l0_ingress_framed.v", "rtl/files.f"):
            return "PE-1.2: candidate ingress organisations (new files beside the unchanged l0_ingress.v) and the file list"
        if p in ("rtl/dma/l0_dma_out.v", "rtl/memory/l0_banked_rx.v", "rtl/memory/l0_rarb.v"):
            return "PE-1.3: read-out engine, read arbiter and extended read interconnect (new files beside the unchanged imported ones)"
        if p.startswith("rtl/"):
            return "RTL"
        if p.startswith("sim/sv/") and "protocol" not in p and "tb_fwd_det" not in p:
            return "imported benches"
        return "tools, tests, documents, new benches, results of this phase"
    cats = {}
    for st, p in changed:
        cats.setdefault(cat(p), []).append(f"{st} {p}")
    s0 = json.load(open(os.path.join(ROOT, "results", "pe0", "reproduction", "summary.json")))
    ci = json.load(open(os.path.join(ROOT, "results", "pe0", "ci_status.json")))
    ex = json.load(open(os.path.join(ROOT, "results", "pe0", "experiments.json")))["experiments"]
    m0 = json.load(open(os.path.join(ROOT, "results", "pe0", ex[0]["experiment"], "manifest.json")))
    doc = dict(tag=TAG, tag_object=tagobj, baseline_commit=commit, head=sh("git", "rev-parse", "HEAD").stdout.strip(), commits_since_baseline=sh("git", "log", "--oneline", f"{TAG}..HEAD").stdout.strip().splitlines(),
               source=dict(repository=man["source_repository"], commit=man["source_commit"], imported_files=len(man["files"])),
               pe0_tools=m0["tools"], pe0_ci=ci["summary"], configuration_hashes=cfg, workload_hashes={w["file"]: w["sha256"] for w in idx},
               pe0_evidence=dict(differential_runs_cpp_vs_sv=f"{sum(v['cpp_equals_sv_in_every_output'] for v in s0['suites'].values())} of {sum(v['runs'] for v in s0['suites'].values())}",
                                 recorded_cycle_counts_reproduced=f"{sum(v['reproduced'] for k, v in s0['suites'].items() if k != 'pe_point')} of {sum(v['runs'] for k, v in s0['suites'].items() if k != 'pe_point')}",
                                 target_scale_runs=sum(v["target_scale"] for v in s0["suites"].values()), experiments_with_raw_artifacts=len(ex), files="results/pe0/ (unchanged since the tag: see below)"),
               changed_since_baseline={k: sorted(v) for k, v in cats.items()},
               pe0_evidence_untouched="PE-0 evidence" not in cats, imported_rtl_untouched="RTL" not in cats and sh(PY, "tools/migrate.py", "check").returncode == 0, imported_benches_untouched="imported benches" not in cats,
               historical_configurations_unchanged=all(v["unchanged"] for k, v in cfg.items() if k != "schema.yaml"))      # the schema gained an optional parameter with a default in PE-1.2 (INGORG = 0: the reference); the configurations themselves are unchanged
    json.dump(doc, open(os.path.join(OUT, "baseline.json"), "w"), indent=1)
    print(f"baseline {commit[:12]} ({tagobj} {TAG}); PE-0 evidence untouched: {doc['pe0_evidence_untouched']}; imported RTL untouched: {doc['imported_rtl_untouched']}; configurations unchanged: {doc['historical_configurations_unchanged']}")
    return 0 if doc["pe0_evidence_untouched"] and doc["imported_rtl_untouched"] and doc["historical_configurations_unchanged"] else 1


# the trace scenarios of the brief: (experiment, kind, source, what)
PROFILE = [
    ("trace1_continuous_dma_transfer", "protocol", "continuous_transfer", "1. Continuous DMA transfer"),
    ("trace2_width_limited_burst_with_backpressure", "workload", "irregular_tiles_gated_link_w3", "2. Width-limited burst with backpressure (a gated link into a small ingress buffer)"),
    ("trace3_concurrent_refill_and_matrix_execution", "workload", "full_fresh_width_limited_link_w2", "3. Concurrent DMA refill and matrix execution"),
    ("trace4_concurrent_refill_and_result_writeback", "workload", "full_fresh_bursty_link_w0", "4. Concurrent refill and result writeback (and vector fill traffic)"),
    ("trace5_dependent_operation_waiting_for_dma", "workload", "split_bursty_link_credits_w2", "5. Dependent matrix operations waiting for DMA completion"),
    ("trace5b_dependent_consumer_release_protocol", "protocol", "dependent_consumer_release", "5b. The same dependency at the protocol level (a consumer released by the completion)"),
    ("trace6_w3_arbitration_sustained_contention", "workload", "full_resident_fill_w3", "6. W3 arbitration under sustained contention"),
    ("trace7_reset_recovery", "protocol", "reset_during_active_transfer", "7. Reset during an active transfer, and recovery"),
    ("baseline_16x16_d256", "workload", "baseline_16x16_full_fresh_binary_d256", "The 16x16 baseline workload of phase 5.2.4e.1 (abstract link; historical reproduction)"),
]
WAVES = ("trace7_reset_recovery", "trace5b_dependent_consumer_release_protocol", "trace5_dependent_operation_waiting_for_dma")


def profile(small=False):
    import experiment as EX, protocol as PR, suites as SU
    out, bad = [], 0
    todo = list(PROFILE)
    if not small:
        p = [(pp, ent) for pp, ent in SU.prepare("pe_point", quiet=True) if "t_split_post" in ent[1]]
        todo.append(("target_64x64_pe_point_split", "file", p[0][0], "Target scale: 64x64 SPLIT with unary post-processing on config/pe.yaml (eight banks, W3)"))
    for name, kind, src, what in todo:
        if small and name == "baseline_16x16_d256":
            continue
        d = os.path.join(OUT, name)
        shutil.rmtree(d, ignore_errors=True)
        if kind == "protocol":
            s = PR.artifacts(src, os.path.join(ROOT, "config", "proto.yaml"), d, waves=name in WAVES and not small)
            row = dict(experiment=name, what=what, kind="protocol scenario", source=src, passed=s["passed"], cycles=s["cycles"], dma_descriptors=f"{s['descriptors_completed']} of {s['descriptors_accepted']}", monitor_violations=sum(s["monitor_violations"].values()))
        else:
            wl = src if kind == "file" else os.path.join(ROOT, "tests", "workloads", src + ".json.gz")
            r = EX.run(name, wl, out=OUT, waves=name in WAVES and not small, pe1_1=True)
            s = r["summary"]
            row = dict(experiment=name, what=what, kind="workload", source=os.path.basename(wl), passed=r["passed"], cycles=r["cycles"], recorded_cycles_pe0=r["expected"], dma_descriptors=s["memory"].get("dma", {}).get("transfers"),
                       monitor_violations=s["protocol_monitors"]["total_violations"], violating_channels=sorted(k for k, v in s["protocol_monitors"]["channels"].items() if v["violations"]),
                       matrix_utilization=s["matrix"]["matrix_utilization"])
            bad += r["expected"] is not None and r["cycles"] != r["expected"]
        bad += not row["passed"]
        out.append(row)
        print({k: row[k] for k in ("experiment", "passed", "cycles", "monitor_violations")}, flush=True)
    json.dump(dict(evidence="RTL-SIMULATED", experiments=out), open(os.path.join(OUT, "experiments.json"), "w"), indent=1)
    return 1 if bad else 0


def regression_table():
    """results/pe1_1/regression/*.csv (this phase) beside results/pe0/reproduction/*.csv (the baseline) -> regression.csv"""
    rows, bad = [], 0
    for suite in ("baseline", "regress", "validate", "pe_point"):
        new, old = os.path.join(OUT, "regression", f"{suite}.csv"), os.path.join(ROOT, "results", "pe0", "reproduction", f"{suite}.csv")
        if not os.path.exists(new):
            continue
        O = {r["config_id"]: r for r in csv.DictReader(open(old))}
        M = {r["config_id"]: r for r in json.load(open(os.path.join(OUT, "regression", f"{suite}_monitors.json")))}
        for r in csv.DictReader(open(new)):
            o, m = O[r["config_id"]], M[r["config_id"]]
            same = r["cycles_cpp_harness"] == o["cycles_cpp_harness"] and r["cycles_sv_bench"] == o["cycles_sv_bench"]
            # a violation on the producer side of the link is the historical gated sender of the harness (lkmode 2) withdrawing untaken words at the end of a window:
            # a property of that behavioural model, known and documented (docs/15); every other violation would be unexplained
            sender_only = m["proto_violations"] > 0 and m["proto_channels_with_violations"] == ["link_to_ingress_producer"]
            ok = same and r["harnesses_identical"] == "1" and r["cpp_harness_passed"] == "1" and r["final_memory_mismatches_cpp"] == "0" and (m["proto_violations"] == 0 or sender_only)
            bad += not ok
            rows.append(dict(suite=suite, config_id=r["config_id"], configuration=r["configuration"], recorded_cycles_aix_arch=r["recorded_cycles_aix_arch"], pe0_cycles_cpp=o["cycles_cpp_harness"], pe1_1_cycles_cpp=r["cycles_cpp_harness"],
                             pe1_1_cycles_sv=r["cycles_sv_bench"], cycles_unchanged=int(same), harnesses_identical=r["harnesses_identical"], counters_compared=r["counters_compared"], final_memory_mismatches=r["final_memory_mismatches_cpp"],
                             contract_monitor_transfers=m["proto_transfers"], contract_monitor_violations=m["proto_violations"], channels_with_violations=" ".join(m["proto_channels_with_violations"]), violations_explained_by=("historical gated link sender withdraws untaken words (CT4); RTL channels clean" if sender_only else ""),
                             useful_macs=(m["metrics"]["macs_p0"] or 0) + (m["metrics"]["macs_p1"] or 0), dma_words=m["metrics"]["dma_words"], result_words=m["metrics"]["wbk_words"], longest_write_wait_dma=m["metrics"]["wwait_c1_max"],
                             stimulus="unchanged (the workload files of PE-0, regenerated from the same seeds)", unexplained_difference=int(not ok)))
    if rows:
        with open(os.path.join(OUT, "regression.csv"), "w", newline="") as f:
            w = csv.writer(f, lineterminator="\n"); w.writerow(list(rows[0])); w.writerows([list(r.values()) for r in rows])
    return rows, bad


def formal_summary():
    c, p0 = J("formal", "contracts.json"), J("formal", "formal.json")
    if not c:
        return None
    out = dict(evidence="FORMALLY-VERIFIED where a row says PASS, to the depth or by the method it names; nothing here is a statement about the PE", tools=dict(yosys=c["tool"], solver=c["solver"]), checks=[], seeded_bugs=[], not_verified=[
        "induction for the DMA write side and the ingress buffer (the harnesses carry no invariants over internal state)", "result writer l0_wback, L0 readers, the vector client and the banked interconnect: simulation monitors only",
        "no premature dependency release: the releasing logic is behavioural (harness); checked in simulation, not formally", "ready / valid of the descriptor channels under a held offer inside the full subsystem (formal on l0_dma alone; simulation in the protocol benches)",
        "deadlock freedom or liveness of the memory subsystem or the PE"])
    for k, v in c["checks"].items():
        out["checks"].append(dict(check=k, module=v["module"], property=v["what"], bmc=v["bmc"], bmc_depth=v.get("bmc_depth"), induction=v.get("induction", "-"), induction_k=v.get("induction_k"), new_in_pe1_1=True))
    out["seeded_bugs"] = [dict(check=b["check"], bug=b["what"], detected=b["detected"]) for b in c["seeded_bugs"]]
    if p0:
        for r in p0["checks"]["write_arbiter"]["results"]:
            if "must FAIL" not in r["tag"]:
                out["checks"].append(dict(check="write_arbiter", module="rtl/memory/l0_warb.v", property=r["tag"], bmc=r["bmc"], bmc_depth=r["bmc_depth"], induction=r.get("induction", "-"), induction_k=r.get("induction_k"), new_in_pe1_1=False))
            else:
                out["seeded_bugs"].append(dict(check="write_arbiter", bug=r["tag"], detected=r["bmc"] == "FAIL"))
        for r in p0["checks"]["semaphore_engine"]["results"]:
            if "must FAIL" not in r["tag"]:
                out["checks"].append(dict(check="semaphore_engine", module="rtl/control/sem_engine.v", property=r["tag"], bmc=r["status"], bmc_depth=r["depth"], induction="-", induction_k=None, new_in_pe1_1=False))
            else:
                out["seeded_bugs"].append(dict(check="semaphore_engine", bug=r["tag"], detected=r["status"] == "FAIL"))
        out["pe0_proofs_same_verdicts_as_recorded"] = p0["all_as_expected"]
    out["all_bounded_checks_pass"] = all(x["bmc"] == "PASS" for x in out["checks"])
    out["all_seeded_bugs_detected"] = all(x["detected"] for x in out["seeded_bugs"])
    json.dump(out, open(os.path.join(OUT, "formal_summary.json"), "w"), indent=1)
    return out


def synth_summary():
    s, p0 = J("synthesis", "synth.json"), json.load(open(os.path.join(ROOT, "results", "pe0", "synthesis", "synth.json")))["jobs"]
    if not s:
        return None
    rows = []
    for k, r in s["jobs"].items():
        o = p0.get(k, {})
        sb = r.get("storage_bits", {})
        rows.append(dict(job=k, top=r["top"], pe0_status=("failed: " + str(o.get("error"))[-70:]) if "error" in o else "ok" if o else "not in PE-0", status="ok" if "ge_high" in r else "FAILED: " + str(r.get("error"))[:80],
                         nand2=r.get("nand2"), inverters=r.get("inv"), flip_flops=r.get("ff"), depth_nand2=r.get("depth_nand2"), ge_low=r.get("ge_low"), ge_high=r.get("ge_high"), sram_storage_bits=sb.get("sram", 0), register_file_bits=sb.get("register_file", 0),
                         control_flip_flops=r.get("ff_logic"), ge_low_without_storage=r.get("ge_low_logic"), ge_high_without_storage=r.get("ge_high_logic"), inferred_memory_bits=r.get("inferred_memory_bits"),
                         interface_bits_in=r.get("input_bits"), interface_bits_out=r.get("output_bits"), runtime_s=r.get("runtime_s"),
                         same_counts_as_pe0=(all(r.get(x) == o.get(x) for x in ("nand2", "inv", "ff", "depth_nand2")) if "nand2" in o else ""), evidence="SYNTHESIZED (generic gates; not a technology)"))
    with open(os.path.join(OUT, "synthesis_summary.csv"), "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(list(rows[0])); w.writerows([list(r.values()) for r in rows])
    return rows


def summary():
    import pe1_1_report as RP
    return RP.write()


STEPS = dict(
    baseline=baseline,
    synth=lambda: sh(PY, "synth/run.py", "--all", "--out", os.path.join(OUT, "synthesis")).returncode,
    critpath=lambda: sh(PY, "synth/critpath.py", "--set").returncode,
    stimulus=lambda: sh(PY, "tools/fwd_versions.py").returncode,
    formal=lambda: max(sh(PY, "formal/contracts.py").returncode, sh(PY, "formal/run.py", "--out", os.path.join(OUT, "formal")).returncode),
    protocol=lambda: sh(PY, "tools/protocol.py", "--waves", "reset_during_active_transfer").returncode,
    regression=lambda: sh(PY, "tools/reproduce.py", "suites", "baseline", "regress", "validate", "pe_point", "--jobs", "6", "--out", os.path.join(OUT, "regression")).returncode,
    profile=profile,
    summary=summary,
)
QUICK = dict(STEPS, synth=lambda: sh(PY, "synth/run.py", "--group", "smoke", "--out", os.path.join(ROOT, "build", "synth_ci")).returncode,
             formal=lambda: sh(PY, "formal/contracts.py", "--quick", "--out", os.path.join(ROOT, "build", "formal_ci")).returncode,
             protocol=lambda: sh(PY, "tools/protocol.py", "--out", os.path.join(ROOT, "build", "protocol_ci")).returncode, profile=lambda: profile(small=True))


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a == ["all"]:
        todo, S = ["baseline", "synth", "critpath", "stimulus", "formal", "protocol", "regression", "profile", "summary"], STEPS
    elif a == ["quick"]:
        todo, S = ["baseline", "protocol", "formal", "synth"], QUICK
    else:
        todo, S = a, STEPS
    rc = 0
    for st in todo:
        r = S[st]()
        print(f"pe1_1 {st}: {'ok' if not r else 'FAILED'}", flush=True)
        rc |= int(bool(r))
    return rc


if __name__ == "__main__":
    sys.exit(main())
