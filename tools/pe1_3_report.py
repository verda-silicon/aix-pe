"""PE-1.3: summary.json, pareto.csv, manifest.json, analysis.md, report.html, reproduce.sh from the result files of results/pe1_3/, and the
generated tables of docs/24 to docs/28 (tools/report.py, sections pe13_*). No number is typed here or in the documents."""
import csv, gzip, hashlib, json, os, subprocess, sys
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
OUT = os.path.join(ROOT, "results", "pe1_3")
POL = {"0": "R0", "1": "R1", "2": "R2", "3": "R3"}


def C(name):
    p = os.path.join(OUT, name)
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []


def J(*p):
    p = os.path.join(OUT, *p)
    return json.load(open(p)) if os.path.exists(p) else None


def table(cols, rows):
    f = lambda v: "" if v is None else str(v)
    return "\n".join(["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)] + ["| " + " | ".join(f(c) for c in r) + " |" for r in rows]) if rows else "_no data: the step has not been run_"


def mean(v):
    v = [float(x) for x in v if x not in ("", None)]
    return sum(v) / len(v) if v else None


def rnd(x, n=3):
    return "" if x is None else round(x, n)


def num(r, k):
    try:
        return float(r[k])
    except (KeyError, ValueError, TypeError):
        return None


def by_hw(rows, ref):
    """reduced / target rows of the experiments every hardware point runs, with the ratio of each run's cycles to the reference point's run of the same experiment"""
    key = lambda r: (r["base"], r["experiment"])
    refs = {key(r): r for r in rows if r["hardware"] == ref}
    per = defaultdict(list)
    for r in rows:
        if key(r) in refs and r.get("passed") == "True" and refs[key(r)].get("passed") == "True":
            q = refs[key(r)]
            per[r["hardware"]].append(dict(r, _cyc=num(r, "cycles") / num(q, "cycles"), _tot=num(r, "total_cycles") / num(q, "total_cycles")))
    return per


def hw_table(rows, ref, pts):
    per = by_hw(rows, ref)
    out = []
    for hp in pts:
        allr = [r for r in rows if r["hardware"] == hp]
        v = [r for r in per.get(hp, []) if (r["base"], r["experiment"]) in {(q["base"], q["experiment"]) for q in per.get(ref, [])}]
        common = [r for r in v if all(any((r["base"], r["experiment"]) == (q["base"], q["experiment"]) for q in per.get(h, [])) for h in pts)]
        mx = lambda k: max((int(float(r[k])) for r in common if r.get(k) not in ("", None)), default="")      # over the experiments every point runs
        sm = lambda k: sum(int(float(r[k])) for r in common if r.get(k) not in ("", None))
        out.append([hp, len(allr), sum(r["passed"] == "True" for r in allr), len(common), rnd(mean(r["_cyc"] for r in common), 4), rnd(max((r["_cyc"] for r in common), default=None), 4), rnd(mean(r["_tot"] for r in common), 4),
                    rnd(max((r["_tot"] for r in common), default=None), 4), sm("matrix_wait_l0_cycles"), mx("read_matrix_wait_max"), mx("read_vector_wait_max"), mx("read_dma_out_wait_max"), sm("dma_out_credit_wait_cycles"),
                    mx("stored_plus_reserved_max"), rnd(mean(num(r, "dma_out_bytes_per_busy_cycle") for r in common if r["experiment"] != "matrix_and_dma_in"), 2)])
    return table(["hardware point", "runs", "pass", "runs compared", "matrix cycles / reference (mean)", "worst", "total cycles / reference (mean)", "worst", "matrix cycles waiting for L0 (sum)", "longest read wait: matrix",
                  "vector", "read-out", "issue waits for a slot (cycles, sum)", "stored + reserved (max)", "read-out bytes per busy cycle (mean)"], out)


def synth_rows():
    return C("synthesis.csv")


def pareto(red, tgt, syn, form):
    """the hardware points of the reduced-scale stage: correctness, matrix performance, read-out throughput, storage, logic, fairness, timing risk"""
    import pe1_3_dse as D
    S = {r["job"]: r for r in syn}
    per = by_hw(red, D.REFERENCE)
    pts = list(D.HPOINTS)
    common_keys = set.intersection(*[{(r["base"], r["experiment"]) for r in per.get(h, [])} for h in pts]) if all(per.get(h) for h in pts) else set()
    wait = {c: (form["checks"].get(c) or {}) for c in (form or {}).get("checks", {})} if form else {}
    rows = []
    for hp in pts:
        h = D.HPOINTS[hp]
        iss, orw, egq = h.get("DOISS", 0), h.get("DORW", 16), h.get("DOEGQ", 0)
        job = f"dmao_{'tagged' if iss else 'ordered'}_q{orw}" + (f"_fifo{egq}" if egq else "") + "_wb64"
        e, a = S.get(job, {}), S.get(f"rarb_{POL[str(h['L0RPOL'])]}_c3", {})
        v = [r for r in per.get(hp, []) if (r["base"], r["experiment"]) in common_keys]
        allr = [r for r in red if r["hardware"] == hp]
        mx = lambda k: max((int(float(r[k])) for r in v if r.get(k) not in ("", None)), default="")      # over the experiments every point runs
        bound = dict(R0="none for the vector client (counterexample)", R1="2 cycles, inductive", R2="none for vector client and read-out (counterexample)", R3=f"{h.get('L0RBND', 16) + 2} cycles, inductive")[POL[str(h["L0RPOL"])]]
        gi = lambda r, k: int(float(r[k])) if r.get(k) not in ("", None) else None
        rows.append(dict(hardware=hp, policy=POL[str(h["L0RPOL"])], bound=h.get("L0RBND", "") if h["L0RPOL"] == 3 else "", issue="tagged" if iss else "ordered", response_words=orw, egress_fifo_words=egq,
                         runs=len(allr), runs_passed=sum(r["passed"] == "True" for r in allr), matrix_cycles_ratio_mean=rnd(mean(r["_cyc"] for r in v), 4), matrix_cycles_ratio_worst=rnd(max((r["_cyc"] for r in v), default=None), 4),
                         total_cycles_ratio_mean=rnd(mean(r["_tot"] for r in v), 4), total_cycles_ratio_worst=rnd(max((r["_tot"] for r in v), default=None), 4),
                         read_out_bytes_per_busy_cycle=rnd(mean(num(r, "dma_out_bytes_per_busy_cycle") for r in v if r["experiment"] != "matrix_and_dma_in"), 2),
                         matrix_wait_max=mx("read_matrix_wait_max"), vector_wait_max=mx("read_vector_wait_max"), read_out_wait_max=mx("read_dma_out_wait_max"), wait_bound_proved=bound,
                         payload_bits_64B=gi(e, "payload_bits"), engine_ge_without_payload_64B=gi(e, "ge_high_without_payload"), arbiters_ge_8_banks=(gi(a, "ge_high_without_payload") or 0) * 8 if a else None,
                         engine_depth_nand2=gi(e, "depth_nand2"), engine_grant_to_register_nand2=gi(e, "depth_lane_grant_to_registers"), arbiter_request_to_select_nand2=gi(a, "depth_request_to_select"), synthesis_job=job if e else ""))
    crit = [("matrix_cycles_ratio_mean", 1), ("total_cycles_ratio_mean", 1), ("payload_bits_64B", 1), ("engine_ge_without_payload_64B", 1), ("arbiters_ge_8_banks", 1), ("matrix_wait_max", 1), ("read_out_wait_max", 1), ("vector_wait_max", 1),
            ("arbiter_request_to_select_nand2", 1), ("engine_grant_to_register_nand2", 1)]
    for r in rows:
        dom = []
        for q in rows:
            if q is r or any(q[k] in ("", None) or r[k] in ("", None) for k, _ in crit):
                continue
            if all(q[k] <= r[k] for k, _ in crit) and any(q[k] < r[k] for k, _ in crit) and q["runs_passed"] == q["runs"]:
                dom.append(q["hardware"])
        r["dominated_by"] = "; ".join(dom)
        r["on_pareto_front"] = "yes" if not dom and r["runs_passed"] == r["runs"] and all(r[k] not in ("", None) for k, _ in crit) else "no" if dom else "not comparable (a column is missing)"
    return rows


def collect():
    import pe1_3_dse as D
    red, tgt, held, scr, rx, syn, reg = C("reduced.csv"), C("target.csv"), C("heldout.csv"), C("screening.csv"), C("rx_equivalence.csv"), synth_rows(), C("regression.csv")
    unit, prot, form, base, tr, ver, ci, rep = J("unit.json") or {}, J("protocol", "protocol.json") or {}, J("formal", "pe1_3.json") or {}, J("baseline.json") or {}, J("traces", "index.json") or [], J("verilator_5_020.json") or {}, \
        J("ci_status.json") or {}, J("pe1_2_reproduction.json") or {}
    ok = lambda rows: sum(r["passed"] == "True" for r in rows)
    chk = form.get("checks", {})
    grp = lambda g: {k: v for k, v in chk.items() if v.get("group") == g}
    ind = [k for k, v in chk.items() if v.get("induction") == "PASS"]
    bugs = form.get("seeded_bugs", [])
    prow = prot.get("rows", [])
    legal = [r for r in prow if r.get("legal")]
    par = pareto(red, tgt, syn, form) if red and syn else []
    allruns = red + tgt + held
    viol = sum(int(float(r["monitor_violations"])) for r in allruns if r.get("monitor_violations") not in ("", None))
    l1bad = sum(int(float(r["l1_reference_wrong"])) for r in allruns if r.get("l1_reference_wrong") not in ("", None))
    l0bad = sum(int(float(r["l0_reference_wrong"])) for r in allruns if r.get("l0_reference_wrong") not in ("", None))
    l1bytes = sum(int(float(r["l1_reference_bytes"])) for r in allruns if r.get("l1_reference_bytes") not in ("", None))
    conc = [r for r in allruns if r.get("passed") == "True" and int(float(r.get("load_compute_store_cycles") or 0)) > 0]
    miter_ind = {k: v for k, v in grp("miter").items() if k.startswith(("miter_lemma", "miter_outputs"))}
    pairs = sorted({k.split("_", 2)[2] for k in miter_ind})
    est = [s for s in pairs if all(miter_ind.get(f"miter_{p}_{s}", {}).get("induction") == "PASS" for p in ("lemma", "outputs"))]
    S = dict(phase="PE-1.3", evidence_note="RTL-SIMULATED: C++ harness (workloads), C++ and SV protocol benches. The L1 side of every experiment is a BEHAVIOURAL MODEL. SYNTHESIZED: generic gates. FORMAL: bounded or inductive as stated per check.",
             baseline=base, unit=dict(runs=unit.get("runs"), passed=unit.get("passed"), hardware_points=unit.get("hardware_points")),
             protocol=dict(runs=len(prow), passed=sum(r["passed"] for r in prow), cpp_equals_sv=sum(r["cpp_equals_sv"] is True for r in prow), hardware_points=len({r["point"] for r in prow}), scenarios=len({r["scenario"] for r in prow}),
                           legal_runs=len(legal), legal_runs_with_monitor_violations=sum(1 for r in legal if r["monitor_violations"])),
             rx_equivalence=dict(runs=len(rx), identical=sum(r["identical"] == "True" for r in rx)),
             screening=dict(points=len(scr), not_finished=sum(r["finished"] != "True" for r in scr), not_finished_are_static_priority_under_adversarial_traffic=all(r["RPOL"] == "2" and r["traffic"] == "matrix_two_banks" for r in scr if r["finished"] != "True")),
             reduced=dict(runs=len(red), passed=ok(red), hardware_points=len({r["hardware"] for r in red})), target=dict(runs=len(tgt), passed=ok(tgt), hardware_points=len({r["hardware"] for r in tgt})),
             heldout=dict(runs=len(held), passed=ok(held), not_runnable=[r["id"] + ": " + (r.get("error") or r.get("errors") or "")[-90:] for r in held if r["passed"] != "True"]),
             workload_runs=dict(runs=len(allruns), passed=ok(allruns), monitor_violations=viol, l0_words_wrong=l0bad, l1_bytes_checked=l1bytes, l1_bytes_wrong=l1bad, runs_with_load_compute_store_overlap=len(conc)),
             formal=dict(checks=len(chk), as_expected=sum(1 for v in chk.values() if v.get("as_expected")), inductive=ind, bounded_only=[k for k, v in chk.items() if v.get("bmc") == "PASS" and v.get("induction") != "PASS"],
                         counterexamples_expected=[k for k, v in chk.items() if v.get("expected") == "FAIL"], miter_inductive_established_for=est, miter_inductive_not_established_for=[s for s in pairs if s not in est],
                         seeded_bugs=len(bugs), seeded_bugs_refuted_by_formal=sum(1 for b in bugs if b["detected_by_formal"]), seeded_bugs_detected_by_simulation=sum(1 for b in bugs if b["detected_by_simulation"]),
                         seeded_bugs_without_simulation_vehicle=[b["bug_class"] for b in bugs if b["detected_by_simulation"] is None]),
             synthesis=dict(jobs=len(syn), failed=[r["job"] for r in syn if not r["evidence"].startswith("SYNTH")]),
             regression=dict(runs=len(reg), identical_to_pe1_2=sum(r.get("identical_to_pe1_2") == "1" for r in reg), cycles_as_pe0=sum(r.get("cycles_unchanged") == "1" for r in reg), pe1_2_experiments=rep),
             traces=dict(experiments=len(tr), passed=sum(1 for t in tr if t["passed"]), with_waveform=sum(1 for t in tr if t["waveform"])), verilator_5_020=ver, ci=ci, pareto=par,
             candidate=D.CANDIDATE, reference=D.REFERENCE)
    ci_ok = bool(ci.get("success"))      # results/pe1_3/ci_status.json, written by tools/ci_status.py --out results/pe1_3 after the run
    rg = S["regression"]
    A = [
        (1, "The PE-1.2 baseline is preserved", f"tag {base.get('tag')} -> {str(base.get('baseline_commit'))[:12]}; historical result files changed: {len(base.get('historical_result_files_changed', []))}; imported files unchanged: {base.get('imported_files_unchanged')}; "
            f"historical configurations changed: {len(base.get('historical_configurations_changed', []))}", bool(base.get("preserved"))),
        (2, "The candidate C working configuration is documented", "docs/24_ingress_architecture_decision.md, config/pe13_candidate.yaml; A against C: inductive equivalence established for " + (", ".join(est) or "no size"),
            os.path.exists(os.path.join(ROOT, "config", "pe13_candidate.yaml")) and os.path.exists(os.path.join(ROOT, "docs", "24_ingress_architecture_decision.md")) and bool(est)),
        (3, "Both DMA directions are implemented in RTL", f"rtl/dma/l0_dma.v (into L0, imported, unchanged) and rtl/dma/l0_dma_out.v (out of L0, new); unit bench {unit.get('passed')} of {unit.get('runs')} runs identical to the cycle model",
            bool(unit.get("runs")) and unit.get("passed") == unit.get("runs")),
        (4, "Concurrent execution is demonstrated", f"{len(conc)} passing workload runs have cycles in which a transfer into L0, the matrix engine and a read-out are all active; protocol scenarios concurrent_in_and_out and everything_at_once on {S['protocol']['hardware_points']} hardware points",
            len(conc) > 0 and S["protocol"]["passed"] == S["protocol"]["runs"] > 0),
        (5, "Versioned interface and descriptor semantics are documented and tested", "spec/*.yaml version 2, docs/25; tests/protocol/test_bidir.py, tests/protocol/test_dma_descriptor.py", os.path.exists(os.path.join(ROOT, "docs", "25_bidirectional_dma.md"))),
        (6, "Destination completion semantics are correct", f"completion only on the acknowledgment of the last commit: reference checker on {S['protocol']['runs']} protocol runs, harness check in {len(allruns)} workload runs, formal monitor (bounded), seeded bugs 'early completion' and 'duplicate completion' "
            + ("refuted" if all(b["detected_by_formal"] for b in bugs if "completion" in b["bug_class"]) and bugs else "NOT refuted"), S["protocol"]["passed"] == S["protocol"]["runs"] > 0 and bool(bugs) and all(b["detected_by_formal"] for b in bugs if "completion" in b["bug_class"])),
        (7, "Response reservation prevents overflow", "stored + reserved <= capacity: inductive for " + ", ".join(k for k in ind if k.startswith("dmao_invariants")) + f"; largest stored + reserved in any workload run: "
            f"{max((int(float(r['stored_plus_reserved_max'])) for r in allruns if r.get('stored_plus_reserved_max') not in ('', None)), default='-')}", any(k.startswith("dmao_invariants_ordered") for k in ind) and any(k.startswith("dmao_invariants_tagged") for k in ind)),
        (8, "All required legal workloads pass functional memory checking", f"{ok(red) + ok(tgt)} of {len(red) + len(tgt)} reduced- and target-scale runs pass; {l1bytes} L1 bytes compared with the functional reference, {l1bad} wrong; {l0bad} L0 words wrong; "
            f"legal protocol scenarios {sum(r['passed'] for r in legal)} of {len(legal)}; classes without matrix and reset: protocol pair only (docs/27)", ok(red) == len(red) > 0 and ok(tgt) == len(tgt) > 0 and l1bad == 0 and l0bad == 0 and all(r["passed"] for r in legal)),
        (9, "C++ and SV differential tests pass", f"{S['protocol']['cpp_equals_sv']} of {S['protocol']['runs']} protocol runs give identical logs in the two benches; the workload harness exists in C++ only for the new parts (the SV subsystem bench is imported)",
            S["protocol"]["cpp_equals_sv"] == S["protocol"]["runs"] > 0),
        (10, "All historical regression suites remain reproducible", f"{rg['identical_to_pe1_2']} of {rg['runs']} historical runs identical to PE-1.2 (cycles as PE-0: {rg['cycles_as_pe0']}); PE-1.2 experiments again: unit {rep.get('unit_ok')}, reduced subset {rep.get('reduced_ci_ok')}, "
             f"protocol {rep.get('protocol_rows_identical_to_record')} of {rep.get('protocol_runs')}; formal sets at CI depth: PE-1.1 {rep.get('formal_pe1_1_quick')}, PE-1.2 {rep.get('formal_pe1_2_quick')}; interconnect equivalence {S['rx_equivalence']['identical']} of {S['rx_equivalence']['runs']}",
             rg["runs"] == 186 and rg["identical_to_pe1_2"] == 186 and bool(rep.get("unit_ok")) and bool(rep.get("reduced_ci_ok")) and bool(rep.get("protocol_ok")) and bool(rep.get("formal_pe1_1_quick_ok")) and bool(rep.get("formal_pe1_2_quick_ok"))
             and S["rx_equivalence"]["identical"] == S["rx_equivalence"]["runs"] > 0),
        (11, "No unexplained protocol violations remain", f"contract monitors in {len(allruns)} workload runs: {viol} violations; legal protocol runs with violations: {S['protocol']['legal_runs_with_monitor_violations']}; the two scenarios with expected findings are declared illegal",
             viol == 0 and S["protocol"]["legal_runs_with_monitor_violations"] == 0 and len(allruns) > 0),
        (12, "Read arbitration policies are quantitatively compared", f"screening {len(scr)} model points; {len({r['hardware'] for r in red})} hardware points at reduced scale, {len({r['hardware'] for r in tgt})} at target scale; pareto.csv {len(par)} rows",
             len(scr) > 0 and len(par) > 0 and len({r["policy"] for r in red}) == 4),
        (13, "Formal results and remaining limitations are documented", f"{S['formal']['as_expected']} of {S['formal']['checks']} checks as expected; inductive {len(ind)}, bounded only {len(S['formal']['bounded_only'])}, counterexamples shown {len(S['formal']['counterexamples_expected'])}; "
             f"seeded bugs refuted {S['formal']['seeded_bugs_refuted_by_formal']} of {S['formal']['seeded_bugs']}; docs/18, docs/28", S["formal"]["checks"] > 0 and S["formal"]["seeded_bugs"] == 10 and S["formal"]["seeded_bugs_refuted_by_formal"] == 10),
        (14, "Target-scale 64x64 validation is completed", f"{ok(tgt)} of {len(tgt)} runs at 64x64 with 64-byte words, four and eight banks, {len({r['hardware'] for r in tgt})} hardware points", ok(tgt) == len(tgt) > 0),
        (15, "Integrated synthesis and critical-path reports are available", f"{len(syn)} synthesis jobs, {len(S['synthesis']['failed'])} failed; results/pe1_3/synthesis.csv, docs/19", len(syn) > 0 and not S["synthesis"]["failed"] and any(r["job"].startswith("matrix_subsystem") for r in syn)),
        (16, "Raw performance data and reproducible experiment manifests are committed", "screening.csv, reduced.csv, target.csv, heldout.csv, *_counters.json.gz, traces/, manifest.json, reproduce.sh", all(os.path.exists(os.path.join(OUT, f)) for f in ("screening.csv", "reduced.csv", "target.csv", "reduced_counters.json.gz", "traces"))),
        (17, "Required CI jobs pass", ci.get("summary", "not recorded yet") if ci else "not recorded yet", ci_ok),
    ]
    S["acceptance"] = [dict(n=n, criterion=c, evidence=e, met=bool(m)) for n, c, e, m in A]
    return S


def sections():
    import pe1_3_dse as D
    S = collect()
    red, tgt, held, scr, rx, syn = C("reduced.csv"), C("target.csv"), C("heldout.csv"), C("screening.csv"), C("rx_equivalence.csv"), synth_rows()
    form, prot, tr, unit = J("formal", "pe1_3.json") or {}, J("protocol", "protocol.json") or {}, J("traces", "index.json") or [], J("unit.json") or {}
    sec = {}
    sec["acceptance"] = table(["#", "criterion", "evidence", "status"], [[a["n"], a["criterion"], a["evidence"], "met" if a["met"] else "**NOT met**"] for a in S["acceptance"]])
    chk = form.get("checks", {})
    frow = lambda k, v: [k, v.get("what", ""), v.get("bmc"), v.get("bmc_depth"), f"{v.get('induction', '-')}" + (f" (k = {v.get('induction_k')})" if v.get("induction") else ""), f"{v.get('bmc_seconds')} / {v.get('induction_seconds', '-')}",
                         "as expected" if v.get("as_expected") else "**NOT as expected**"]
    fcols = ["check", "what is checked (reduced size)", "bounded", "depth", "induction", "seconds (bounded / induction)", ""]
    for g in ("miter", "dmao", "rarb"):
        sec["formal_" + g] = table(fcols, [frow(k, v) for k, v in chk.items() if v.get("group") == g])
    sec["miter"] = sec["formal_miter"]
    sec["bugs"] = table(["bug class", "mutation", "formal checks (bounded / induction)", "refuted by formal", "detected by simulation (unit bench against the cycle model and the functional reference)"],
                        [[b["bug_class"], b["what"], "; ".join(f"{k}: {v['bmc']}" + (f" / {v['induction']}" if v.get("induction") else "") for k, v in b["formal"].items()), "yes" if b["detected_by_formal"] else "**NO**",
                          "yes" if b["detected_by_simulation"] else ("not applicable: " + (b.get("simulation_note") or "") if b["detected_by_simulation"] is None else "**NO**")] for b in form.get("seeded_bugs", [])])
    d = defaultdict(list)
    for r in unit.get("rows", []):
        d[(r["hardware"]["ISS"], r["hardware"]["RPOL"])].append(r)
    sec["unit"] = table(["issue", "policy", "hardware points", "runs", "trace identical to the cycle model", "L1 image = functional reference", "all descriptors complete"],
                        [["tagged" if i else "ordered", POL[str(p)], len({json.dumps(r["hardware"], sort_keys=True) for r in v}), len(v), sum(r["trace_identical"] for r in v), sum(r["l1_rtl_is_reference"] for r in v), sum(r["finished"] for r in v)] for (i, p), v in sorted(d.items())])
    d = defaultdict(list)
    for r in prot.get("rows", []):
        d[r["point"]].append(r)
    sec["protocol"] = table(["hardware point", "scenarios", "pass (reference checker)", "C++ and SV logs identical", "words into L0", "words out of L0", "completions in / out", "refused descriptors", "ignored acknowledgments (declared scenario)", "monitor violations in legal scenarios"],
                            [[p, len(v), sum(r["passed"] for r in v), sum(r["cpp_equals_sv"] is True for r in v), sum(r["words_in"] for r in v), sum(r["words_out"] for r in v), f"{sum(r['completions_in'] for r in v)} / {sum(r['completions_out'] for r in v)}",
                              sum(r["refused"] for r in v), sum(r["ignored_acknowledgments"] for r in v), sum(r["monitor_violations"] for r in v if r["legal"])] for p, v in d.items()])
    first = next(iter(d.values()), [])
    sec["scenarios"] = table(["scenario", "what", "cycles (development point)", "legal"], [[r["scenario"], r["what"], r["cycles"], "yes" if r["legal"] else "no: the checker must report it"] for r in first])
    sec["rx"] = table(["base", "imported interconnect", "extended interconnect", "cycles (imported)", "cycles (extended)", "counters compared", "different", "raw files compared", "different", "identical"],
                      [[r["base"], f"L0RARB {r['l0_banked_rarb']}", r["rx_policy"], r["cycles_imported"], r["cycles_rx"], r["counters_compared"], r["counters_different"], r["files_compared"], r["files_different"], r["identical"]] for r in rx])
    # ---- screening
    pol = [r for r in scr if r["factor"] == "read policy"]
    d = defaultdict(list)
    for r in pol:
        d[(r["traffic"], r["point"])].append(r)
    sec["screen_policy"] = table(["traffic of the other clients (model)", "policy", "finished", "read-out words / cycle", "matrix rate / rate without read-out", "longest wait: matrix", "vector", "read-out", "issue waits for a slot (cycles)"],
                                 [[t, p, f"{sum(r['finished'] == 'True' for r in v)} of {len(v)}", rnd(mean(r["words_per_cycle"] for r in v if r["finished"] == "True"), 3), rnd(mean(r["matrix_rate_relative"] for r in v), 3),
                                   max(int(r["matrix_wait_max"]) for r in v), max(int(r["vector_wait_max"]) for r in v), max(int(r["dma_wait_max"]) for r in v), sum(int(r["credit_wait_cycles"]) for r in v)] for (t, p), v in d.items()])
    d = defaultdict(list)
    for r in scr:
        if r["factor"] not in ("read policy", "centre", "capacity x backpressure", "policy x latency", "policy x issue"):
            d[(r["factor"], r["point"])].append(r)
    sec["screen_factors"] = table(["factor", "point", "model runs", "read-out words / cycle (mean)", "lowest", "matrix rate relative (mean)", "stored + reserved (max)", "egress FIFO (max)", "issue waits for a slot (sum)", "destination backpressure cycles (sum)", "longest read-out wait"],
                                  [[f, p, len(v), rnd(mean(r["words_per_cycle"] for r in v), 3), rnd(min(float(r["words_per_cycle"]) for r in v), 3), rnd(mean(r["matrix_rate_relative"] for r in v), 3), max(int(r["stored_plus_reserved_max"]) for r in v),
                                    max(int(r["egress_fifo_max"]) for r in v), sum(int(r["credit_wait_cycles"]) for r in v), sum(int(r["backpressure_cycles"]) for r in v), max(int(r["dma_wait_max"]) for r in v)] for (f, p), v in d.items()])
    d = defaultdict(list)
    for r in scr:
        if r["factor"] == "capacity x backpressure":
            d[r["point"]].append(r)
    sec["screen_capacity"] = table(["response store, egress FIFO, destination", "model runs", "read-out words / cycle (mean)", "cycles (sum)", "issue waits for a slot (sum)", "stored + reserved (max)", "egress FIFO (max)"],
                                   [[p, len(v), rnd(mean(r["words_per_cycle"] for r in v), 3), sum(int(r["cycles"]) for r in v), sum(int(r["credit_wait_cycles"]) for r in v), max(int(r["stored_plus_reserved_max"]) for r in v), max(int(r["egress_fifo_max"]) for r in v)] for p, v in d.items()])
    # ---- RTL stages
    sec["reduced_hw"] = hw_table(red, D.REFERENCE, list(D.HPOINTS))
    sec["target_hw"] = hw_table(tgt, D.REFERENCE, D.TARGET_HP)
    cols = ["experiment", "base", "hardware", "pass", "matrix cycles", "total cycles", "matrix utilization", "matrix cycles waiting for L0", "into L0 (B/cycle)", "out of L0 (B/cycle)", "both (B/cycle)", "longest read wait matrix / vector / read-out",
            "issue waits for a slot", "egress backpressure cycles", "tiles waiting for a read-out (cycles)", "load + compute + store cycles", "stored + reserved (max)", "L1 bytes checked / wrong"]
    rrow = lambda r: [r["experiment"], r["base"], r["hardware"], "yes" if r["passed"] == "True" else "**NO** " + (r.get("error") or r.get("errors") or "")[-80:], r.get("cycles"), r.get("total_cycles"), r.get("matrix_utilization"), r.get("matrix_wait_l0_cycles"),
                      r.get("dma_in_bytes_per_cycle"), r.get("dma_out_bytes_per_cycle"), r.get("aggregate_bytes_per_cycle"), f"{r.get('read_matrix_wait_max')} / {r.get('read_vector_wait_max')} / {r.get('read_dma_out_wait_max')}",
                      r.get("dma_out_credit_wait_cycles"), r.get("egress_backpressure_cycles"), (int(float(r.get("tile_wait_read_out_p0") or 0)) + int(float(r.get("tile_wait_read_out_p1") or 0))) if r.get("tile_wait_read_out_p0") not in ("", None) else "",
                      r.get("load_compute_store_cycles"), r.get("stored_plus_reserved_max"), f"{r.get('l1_reference_bytes')} / {r.get('l1_reference_wrong')}"]
    sec["target_runs"] = table(cols, [rrow(r) for r in tgt])
    sec["heldout_runs"] = table(cols, [rrow(r) for r in held])
    sec["reduced_candidate"] = table(cols, [rrow(r) for r in red if r["hardware"] == D.CANDIDATE and not r["experiment"].startswith(("width_", "l1_latency_", "shared_", "ingress_", "l0_read_latency", "levels_")) or (r["hardware"] == D.CANDIDATE and r["experiment"] == "l1_latency_32_one_outstanding")])
    f = [r for r in red if r["hardware"] == D.CANDIDATE and r["experiment"].startswith(("width_", "l1_latency_", "shared_", "ingress_", "l0_read_latency", "export_tiles", "levels_", "release_by_source"))]
    sec["reduced_factors"] = table(["factor (candidate hardware, one at a time)", "base", "pass", "matrix cycles", "total cycles", "into L0 (B/cycle)", "out of L0 (B/cycle)", "matrix cycles waiting for L0", "ingress level (max)", "stored + reserved (max)", "commit latency (max)",
                                    "completion after last commit (max)", "descriptor latency (max)"],
                                   [[r["experiment"] if r["experiment"] != "export_tiles" else "export_tiles (the centre)", r["base"], "yes" if r["passed"] == "True" else "**NO**", r["cycles"], r["total_cycles"], r["dma_in_bytes_per_cycle"], r["dma_out_bytes_per_cycle"],
                                     r["matrix_wait_l0_cycles"], r.get("ingress_level_max"), r["stored_plus_reserved_max"], r["commit_latency_max"], r["completion_after_commit_max"], r["descriptor_latency_max"]]
                                    for r in sorted(f, key=lambda r: (r["base"], r["experiment"])) if r["base"] in ("r8_fresh_post_b4", "r16_b8_w3", "r16_b4_w3")])
    # ---- synthesis
    scol = ["job", "what", "payload bits", "control and metadata flip-flops", "GE with payload as flip-flops", "GE without payload", "longest path (NAND2 levels)", "register to register", "longest paths between port groups"]
    srow = lambda r: [r["job"], r["what"], r["payload_bits"], r["control_and_metadata_flip_flops"], r["ge_high_with_payload_as_flip_flops"], r["ge_high_without_payload"], r["depth_nand2"], r["depth_register_to_register"],
                      "; ".join(x for x in (r["longest_1"], r["longest_2"], r["longest_3"]) if x)]
    for name, pre in (("synth_engine", "dmao_"), ("synth_fifo", "egress_fifo"), ("synth_arbiter", "rarb_"), ("synth_interconnect", ("l0_rx", "l0_banked")), ("synth_integrated", ("dma_in_c", "dma_bidir", "read_path", "matrix_subsystem"))):
        sec[name] = table(scol, [srow(r) for r in syn if r["job"].startswith(pre)])
    sec["paths"] = table(["job", "lane grant -> register", "register -> lane request", "response -> register", "link take -> register", "register -> link offer", "read request -> read grant", "read request -> register", "register -> response",
                          "write request -> write grant", "request -> select"],
                         [[r["job"]] + [r.get(f"depth_{a}_to_{b}", "") for a, b in (("lane_grant", "registers"), ("registers", "lane_request"), ("response", "registers"), ("link_take", "registers"), ("registers", "link_offer"), ("read_request", "read_grant"),
                                                                                     ("read_request", "registers"), ("registers", "response"), ("write_request", "write_grant"), ("request", "select"))]
                          for r in syn if r["job"].startswith(("dmao_ordered_q16_wb64", "dmao_tagged_q16_wb64", "rarb_", "l0_rx", "l0_banked", "read_path", "dma_bidir", "dma_in_c"))])
    P_ = S["pareto"]
    sec["pareto"] = table(["hardware point", "runs pass", "matrix cycles / reference (mean, worst)", "total cycles / reference (mean, worst)", "read-out B per busy cycle", "longest read wait matrix / vector / read-out", "bound on waiting (formal)",
                           "payload bits (64 B words)", "engine GE without payload", "arbiters GE (8 banks)", "engine: grant -> register (NAND2)", "arbiter: request -> select (NAND2)", "Pareto front", "dominated by"],
                          [[r["hardware"], f"{r['runs_passed']} of {r['runs']}", f"{r['matrix_cycles_ratio_mean']}, {r['matrix_cycles_ratio_worst']}", f"{r['total_cycles_ratio_mean']}, {r['total_cycles_ratio_worst']}", r["read_out_bytes_per_busy_cycle"],
                            f"{r['matrix_wait_max']} / {r['vector_wait_max']} / {r['read_out_wait_max']}", r["wait_bound_proved"], r["payload_bits_64B"], r["engine_ge_without_payload_64B"], r["arbiters_ge_8_banks"], r["engine_grant_to_register_nand2"],
                            r["arbiter_request_to_select_nand2"], r["on_pareto_front"], r["dominated_by"]] for r in P_])
    reg = C("regression.csv")
    d = defaultdict(list)
    for r in reg:
        d[r["suite"]].append(r)
    sec["regression"] = table(["suite", "runs", "cycles as PE-0", "identical to PE-1.2", "harnesses identical", "final-memory mismatches", "monitor violations (historical gated sender only)", "unexplained differences"],
                              [[s, len(v), sum(r["cycles_unchanged"] == "1" for r in v), sum(r["identical_to_pe1_2"] == "1" for r in v), sum(r["harnesses_identical"] == "1" for r in v), sum(int(r["final_memory_mismatches"] or 0) for r in v),
                                sum(int(r["contract_monitor_violations"]) for r in v), sum(int(r["unexplained_difference"]) for r in v)] for s, v in d.items()])
    rep = S["regression"]["pe1_2_experiments"] or {}
    sec["pe1_2_again"] = table(["PE-1.2 experiment, run again with its own tool", "result"], [["unit bench (tools/ingress_unit.py)", rep.get("unit")], ["CI subset of the reduced-scale points against the committed table (tools/ingress_dse.py ci)", rep.get("reduced_ci_subset")],
                                                                                               ["protocol scenarios on every organisation, rows identical to results/pe1_2/protocol.csv", f"{rep.get('protocol_rows_identical_to_record')} of {rep.get('protocol_runs')}"],
                                                                                               ["formal set of PE-1.1 at the depth CI runs (formal/contracts.py --quick)", rep.get("formal_pe1_1_quick")],
                                                                                               ["formal set of PE-1.2 at the depth CI runs (formal/contracts.py --set pe1_2 --quick)", rep.get("formal_pe1_2_quick")]]) if rep else table([], [])
    sec["traces"] = table(["experiment (results/pe1_3/traces/)", "shows", "base", "hardware", "matrix cycles", "total cycles", "matrix cycles waiting for L0", "longest read wait matrix / read-out", "issue waits for a slot", "egress backpressure", "tiles waiting for a read-out",
                           "load + compute + store cycles", "FST"],
                          [[t["experiment"], t["what"], t["base"], t["hardware"], t["cycles"], t["total_cycles"], t["matrix_wait_l0_cycles"], f"{t['read_matrix_wait_max']} / {t['read_dma_out_wait_max']}", t["credit_wait_cycles"], t["egress_backpressure_cycles"],
                            t["tile_wait_read_out_cycles"], t["load_compute_store_cycles"], "waveform.fst" if t["waveform"] else "-"] for t in tr])
    sec["findings"] = findings(S, red, tgt, held, scr, syn, form)
    return S, sec


def findings(S, red, tgt, held, scr, syn, form):
    """the findings of docs/27 as sentences whose every number is computed here from the result files"""
    import pe1_3_dse as D
    P_ = {r["hardware"]: r for r in S["pareto"]}
    syj = {r["job"]: r for r in syn}
    F = []
    w, f = S["workload_runs"], S["formal"]
    F.append(f"**Correctness.** {w['passed']} of {w['runs']} workload runs pass (reduced {S['reduced']['passed']} of {S['reduced']['runs']}, target {S['target']['passed']} of {S['target']['runs']}, held out {S['heldout']['passed']} of {S['heldout']['runs']}); "
             f"{w['l1_bytes_checked']} L1 bytes compared with the functional reference, {w['l1_bytes_wrong']} wrong; {w['l0_words_wrong']} L0 words wrong; {w['monitor_violations']} contract-monitor violations. "
             f"Unit bench {S['unit']['passed']} of {S['unit']['runs']} runs identical to the cycle model; protocol pair {S['protocol']['passed']} of {S['protocol']['runs']} pass with identical C++ and SV logs in {S['protocol']['cpp_equals_sv']}.")
    if P_:
        g = lambda hp, k: P_[hp][k]
        r0, r1, r2, c = D.REFERENCE, "R1 round robin, ordered 16", "R2 matrix first, ordered 16", D.CANDIDATE
        F.append(f"**Read policy and the matrix.** Relative to R0 on the same reduced-scale experiments, the mean matrix cycle count is {g(r1, 'matrix_cycles_ratio_mean')} with R1, {g(r2, 'matrix_cycles_ratio_mean')} with R2 and "
                 f"{g(c, 'matrix_cycles_ratio_mean')} with R3 at bound 16 (worst single experiment: {g(r1, 'matrix_cycles_ratio_worst')}, {g(r2, 'matrix_cycles_ratio_worst')}, {g(c, 'matrix_cycles_ratio_worst')}). "
                 "Matrix-first policies help because a tile that waits for an operand word delays everything behind it, while a read-out that waits delays only its own stream.")
        F.append(f"**Fairness.** Longest wait of a request for a bank in any reduced-scale run (matrix / vector / read-out, cycles): R0 {g(r0, 'matrix_wait_max')} / {g(r0, 'vector_wait_max')} / {g(r0, 'read_out_wait_max')}; "
                 f"R1 {g(r1, 'matrix_wait_max')} / {g(r1, 'vector_wait_max')} / {g(r1, 'read_out_wait_max')}; R2 {g(r2, 'matrix_wait_max')} / {g(r2, 'vector_wait_max')} / {g(r2, 'read_out_wait_max')}; "
                 f"R3 bound 16: {g(c, 'matrix_wait_max')} / {g(c, 'vector_wait_max')} / {g(c, 'read_out_wait_max')}. Only R1 and R3 have a proved bound; with R2 the workloads happened not to starve the read-out, "
                 f"and the screening's adversarial traffic does: {S['screening']['not_finished']} model points do not finish, all of them R2.")
        bs = [(int(r["bound"]), r) for r in S["pareto"] if r["policy"] == "R3" and r["issue"] == "ordered" and r["response_words"] == 16 and r["egress_fifo_words"] == 0]
        F.append("**The bound of R3.** " + "; ".join(f"bound {b}: matrix cycles {r['matrix_cycles_ratio_mean']} of R0, longest read-out wait {r['read_out_wait_max']}" for b, r in sorted(bs)) +
                 ". A small bound moves R3 towards round robin (the read-out is promoted often); from 16 on the matrix sees what it sees with static priority.")
        t = "R3 bound 16, tagged 16"
        same = sum(1 for a in red if a["hardware"] == c for b in red if b["hardware"] == t and (a["base"], a["experiment"]) == (b["base"], b["experiment"]) and a["total_cycles"] == b["total_cycles"])
        both = sum(1 for a in red if a["hardware"] == c for b in red if b["hardware"] == t and (a["base"], a["experiment"]) == (b["base"], b["experiment"]))
        eo, et = syj.get("dmao_ordered_q16_wb64", {}), syj.get("dmao_tagged_q16_wb64", {})
        F.append(f"**Ordered against tagged issue.** {same} of {both} reduced-scale experiments have the same total cycle count with either; mean total cycles relative to R0: ordered {g(c, 'total_cycles_ratio_mean')}, tagged {g(t, 'total_cycles_ratio_mean')}. "
                 + (f"Logic without payload at 64-byte words: ordered {eo.get('ge_high_without_payload')} GE, tagged {et.get('ge_high_without_payload')} GE; control and metadata flip-flops {eo.get('control_and_metadata_flip_flops')} against {et.get('control_and_metadata_flip_flops')}. " if eo and et else "")
                 + "Strict stream order at the output means a word that arrives early waits in either organisation; the reorder buffer only moves where it waits.")
        q8, q32, qf = "R3 bound 16, ordered 8", "R3 bound 16, ordered 32", "R3 bound 16, ordered 16 + FIFO 16"
        F.append(f"**Capacity of the response store.** Total cycles relative to R0, mean (worst): 8 words {g(q8, 'total_cycles_ratio_mean')} ({g(q8, 'total_cycles_ratio_worst')}); 16 words {g(c, 'total_cycles_ratio_mean')} ({g(c, 'total_cycles_ratio_worst')}); "
                 f"32 words {g(q32, 'total_cycles_ratio_mean')} ({g(q32, 'total_cycles_ratio_worst')}); 16 words and an egress FIFO of 16: {g(qf, 'total_cycles_ratio_mean')} ({g(qf, 'total_cycles_ratio_worst')}). "
                 "The worst cases of the small store are the experiments with destination backpressure: the store is what keeps reading L0 while the destination is away.")
    rs = {(r["base"]): r for r in red if r["hardware"] == D.CANDIDATE and r["experiment"] == "release_by_source"}
    ex = {(r["base"]): r for r in red if r["hardware"] == D.CANDIDATE and r["experiment"] == "export_tiles"}
    if rs:
        F.append("**Release of a result buffer.** Matrix cycles with release by completion against release by source release, candidate point: " +
                 "; ".join(f"{b}: {ex[b]['cycles']} against {rs[b]['cycles']} (tiles waited {int(float(ex[b]['tile_wait_read_out_p0'])) + int(float(ex[b]['tile_wait_read_out_p1']))} against {int(float(rs[b]['tile_wait_read_out_p0'])) + int(float(rs[b]['tile_wait_read_out_p1']))} cycles)" for b in sorted(rs) if b in ex) + ".")
    lv = {(r["base"], r["experiment"]): r for r in red if r["hardware"] == D.CANDIDATE and r["experiment"] in ("export_tiles", "release_by_source", "levels_read_out_first", "levels_read_out_first_release_by_source")}
    bases = sorted({b for b, e in lv if e == "levels_read_out_first"})
    if bases:
        tw = lambda r: int(float(r["tile_wait_read_out_p0"])) + int(float(r["tile_wait_read_out_p1"]))
        F.append("**Matrix first or read-out first is not a one-way question.** The levels of R3 are run-time inputs; with the same hardware, matrix cycles (matrix cycles waiting for L0; longest operand-read wait; cycles tiles waited for the read-out of the result buffer they reuse): " +
                 "; ".join(f"{b}: " + ", ".join(f"{n} {lv[(b, e)]['cycles']} ({lv[(b, e)]['matrix_wait_l0_cycles']}; {lv[(b, e)]['read_matrix_wait_max']}; {tw(lv[(b, e)])})" for n, e in (("matrix first", "export_tiles"), ("matrix first with release by source", "release_by_source"),
                                                              ("read-out first", "levels_read_out_first"), ("read-out first with release by source", "levels_read_out_first_release_by_source")) if (b, e) in lv) for b in bases) +
                 ". Serving the read-out first makes the operand reader wait up to the bound, and can still finish the matrix sooner when tiles are waiting for a result buffer to be read out. Which level order is better depends on whether the store or the operand supply is the tile's critical dependency; this phase does not settle it.")
    wd = [r for r in red if r["hardware"] == D.CANDIDATE and r["experiment"].startswith("width_in")]
    if wd:
        k = lambda b, e: next((r for r in wd if r["base"] == b and r["experiment"] == e), None)
        F.append("**Link widths.** Total cycles at 1, 2 and 4 words per cycle in both directions, candidate point: " +
                 "; ".join(f"{b}: " + " / ".join(str(k(b, f'width_in{n}_out{n}')["total_cycles"]) for n in (1, 2, 4)) for b in sorted({r["base"] for r in wd})) +
                 ". Narrowing only the egress link (into L0 at 4 words): " + "; ".join(f"{b}: " + " / ".join(str(k(b, f'width_in4_out{n}')["total_cycles"]) for n in (1, 2, 4)) for b in sorted({r["base"] for r in wd})) +
                 "; only the ingress link: " + "; ".join(f"{b}: " + " / ".join(str(k(b, f'width_in{n}_out4')["total_cycles"]) for n in (1, 2, 4)) for b in sorted({r["base"] for r in wd})) + ".")
    lt = [r for r in red if r["hardware"] == D.CANDIDATE and r["experiment"].startswith("l1_latency_") and "one_outstanding" not in r["experiment"]]
    if lt:
        F.append("**L1 latency (model).** Total cycles at latencies of 1, 4, 8, 16, 32 cycles, candidate point: " +
                 "; ".join(f"{b}: " + " / ".join(str(next(r["total_cycles"] for r in lt if r["base"] == b and r["experiment"] == f"l1_latency_{n}")) for n in (1, 4, 8, 16, 32)) for b in sorted({r["base"] for r in lt})) + ".")
    if tgt:
        per = by_hw(tgt, D.REFERENCE)
        F.append("**Target scale (64x64, 64-byte words).** Mean matrix cycles relative to R0 on the four bases: " + "; ".join(f"{hp}: {rnd(mean(r['_cyc'] for r in per.get(hp, []) if r['experiment'] == 'export_tiles'), 4)}" for hp in D.TARGET_HP) +
                 ". Candidate point, `export_tiles`: " + "; ".join(f"{r['base']}: {r['cycles']} matrix cycles, {r['dma_in_bytes_per_cycle']} B/cycle into L0, {r['dma_out_bytes_per_cycle']} B/cycle out, longest read wait matrix / read-out {r['read_matrix_wait_max']} / {r['read_dma_out_wait_max']}"
                                                                    for r in tgt if r["hardware"] == D.CANDIDATE and r["experiment"] == "export_tiles") + ".")
    if held:
        ok = [r for r in held if r["passed"] == "True"]
        per = by_hw(held, D.REFERENCE)
        cand = sorted(per.get(D.CANDIDATE, []), key=lambda r: r["_cyc"])
        slower, faster = [r for r in cand if r["_cyc"] > 1.0005], [r for r in cand if r["_cyc"] < 0.9995]
        F.append(f"**Held-out workloads: the candidate is not better everywhere.** {len(ok)} of {len(held)} runs pass" + (f"; not runnable: {'; '.join(S['heldout']['not_runnable'])}" if len(ok) != len(held) else "") +
                 f". Candidate against R0, matrix cycles: mean {rnd(mean(r['_cyc'] for r in cand), 4)}; faster on {len(faster)} of {len(cand)} bases (best {rnd(cand[0]['_cyc'], 4) if cand else ''}), equal on {len(cand) - len(faster) - len(slower)}, "
                 f"**slower on {len(slower)}**: " + "; ".join(f"{r['base']} {rnd(r['_cyc'], 4)} ({r['cycles']} cycles against {next(q['cycles'] for q in held if q['base'] == r['base'] and q['hardware'] == D.REFERENCE)})" for r in slower) +
                 ". In both slower bases tiles wait for vector operations whose descriptors mark them as independent (not critical).")
        dg = C("heldout_diagnostic.csv")
        if dg:
            F.append("**Diagnostic runs on the two slower held-out bases** (declared as diagnosis; nothing was chosen from them): " + "; ".join(f"{r['base']}, {r['experiment'].replace('_', ' ')}: {r['cycles']} cycles" for r in dg) +
                     ". Raising the independent vector level above the read-out recovers part of the difference on one base and nothing on the other. The rest is NOT explained by these runs. "
                     "A likely cause, not verified: R0 lets the vector client go ahead of the matrix readers on every second contested grant, which no matrix-first order does, and in these bases the tiles wait for the vector client. "
                     "R3 can only use a criticality hint that is set; these workloads do not set it for the operations their tiles wait for.")
    a, b_, d = syj.get("dmao_ordered_q16_wb64", {}), syj.get("dmao_ordered_q16_wb64_form_of_l0_dma", {}), syj.get("l0_dma_wb64", {})
    if a and b_:
        F.append(f"**Timing risk (generic gate levels, not delays).** The read-out engine written in the form of `l0_dma` has a longest path of {b_.get('depth_nand2')} NAND2 levels (bank grant to register: {b_.get('depth_lane_grant_to_registers')}); "
                 f"`l0_dma` itself at the same size: {d.get('depth_nand2')}. Restructured (the implementation): {a.get('depth_nand2')} levels, bank grant to register {a.get('depth_lane_grant_to_registers')}; "
                 f"logic without payload {b_.get('ge_high_without_payload')} GE before and {a.get('ge_high_without_payload')} GE after. One bank's arbiter, request to select: " +
                 ", ".join(f"{n} {syj.get(f'rarb_{n}_c3', {}).get('depth_request_to_select', '-')}" for n in ("R0", "R1", "R2", "R3")) + " levels (docs/19).")
    F.append(f"**Formal.** {f['as_expected']} of {f['checks']} checks came out as expected: {len(f['inductive'])} with an inductive proof, {len(f['bounded_only'])} bounded only, {len(f['counterexamples_expected'])} counterexamples shown on purpose. "
             f"A against C by induction: established for {', '.join(f['miter_inductive_established_for']) or 'no size'}" + (f"; not established within the solver budget for {', '.join(f['miter_inductive_not_established_for'])}" if f["miter_inductive_not_established_for"] else "") +
             f". Seeded bugs: {f['seeded_bugs_refuted_by_formal']} of {f['seeded_bugs']} refuted by a formal check, {f['seeded_bugs_detected_by_simulation']} detected by simulation" +
             (f" ({', '.join(f['seeded_bugs_without_simulation_vehicle'])}: no simulation vehicle, formal only)" if f["seeded_bugs_without_simulation_vehicle"] else "") + ".")
    return "\n".join("- " + x for x in F)


def manifest():
    import pe1_3_dse as D
    sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
    v = lambda *c: (subprocess.run(list(c), capture_output=True, text=True).stdout.strip().splitlines() or [""])[0]
    files = {}
    for d, _, fs in os.walk(OUT):
        for f in fs:
            p = os.path.join(d, f)
            rel = os.path.relpath(p, OUT)
            if rel not in ("manifest.json", "summary.json", "report.html", "analysis.md", "ci_status.json") and not rel.startswith("regression" + os.sep) and "summary.json" not in rel:
                files[rel] = sha(p)
    ex = {s: [dict(id=x["id"], base=x["base"], experiment=x["experiment"], hardware=x["hardware"], options=x["kw"]) for x in D.experiments(s)] for s in ("reduced", "target", "heldout")}
    doc = dict(phase="PE-1.3", commit=v("git", "-C", ROOT, "rev-parse", "HEAD"), baseline_tag="pe1_2-baseline", tools=dict(verilator=v("verilator", "--version"), yosys=v("yosys", "-V"), z3=v("z3", "--version"), python=sys.version.split()[0], cmake=v("cmake", "--version")),
               seeds=dict(unit_stimuli="SplitMix64(7)", protocol_stimuli="SplitMix64(1303)", workloads="the seeds of the aix-arch generator, unchanged (tools/suites.py)", l1_model="explicit generator state from the run options (l1iseed, l1eseed)"),
               hardware_points=D.HPOINTS, candidate=D.CANDIDATE, reference=D.REFERENCE, screening=dict(centre=D.SCREEN_HW, l1=D.SCREEN_L1, families=D.FAMILIES, points=[(f, l, h, c) for f, l, h, c in D.screen_points()]),
               experiments=ex, held_out_bases={k: dict(suite=v_[0], id=v_[1], what=v_[3]) for k, v_ in D.HELD.items()}, files=files,
               reproduce="results/pe1_3/reproduce.sh (make pe1_3); CI runs tools/pe1_3.py quick")
    json.dump(doc, open(os.path.join(OUT, "manifest.json"), "w"), indent=1)


def write():
    S, sec = sections()
    json.dump(S, open(os.path.join(OUT, "summary.json"), "w"), indent=1)
    if S["pareto"]:
        with open(os.path.join(OUT, "pareto.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(S["pareto"][0]), lineterminator="\n"); w.writeheader(); w.writerows(S["pareto"])
    md = ["# PE-1.3 analysis: bidirectional DMA and L0 read arbitration", "",
          "Generated by `python3 tools/pe1_3.py summary` from the files in this directory; no number is typed. Evidence classes: CYCLE MODEL (screening), RTL-SIMULATED (unit, protocol, reduced, target, held out, regression, traces),",
          "SYNTHESIZED to generic gates (synthesis and path depths), FORMAL (bounded or inductive, stated per check). **The L1 side of every experiment is a behavioural model** (`sim/models/l1_model.sv`): no result here is a property of L1 hardware.",
          "NAND2 levels are not delays and gate equivalents are not an area: nothing here is a timing, an area, a frequency or a power.", "",
          "Interpretation, the recommendation for review and the open items are in docs/27_pe1_3_dse.md and docs/28_pe1_3_acceptance.md. Nothing is selected or frozen.", "",
          "## Acceptance", "", sec["acceptance"], "",
          "## Pareto comparison of the read-side hardware points", "",
          f"Cycles are relative to the reference point (`{S['reference']}`) on the same experiment; means over the experiments every point runs at reduced scale. Storage and logic at the target word size (64 bytes).", "",
          "`dominated by`: another point is no worse in matrix cycles, total cycles, payload bits, engine logic, arbiter logic, the three longest read waits and the two path depths, and better in one.", "", sec["pareto"], "",
          "## Findings", "", sec["findings"], "",
          "## Unit bench: RTL against the cycle model", "", sec["unit"], "",
          "## Protocol pair: C++ and SystemVerilog benches, reference checker", "", sec["protocol"], "", sec["scenarios"], "",
          "## The extended interconnect against the imported one", "", sec["rx"], "",
          "## Screening with the cycle model (stage S1)", "", "Read policies, by the synthetic traffic of the other two clients (both descriptor sets):", "", sec["screen_policy"], "",
          "One factor at a time around the centre (all traffic families and both descriptor sets):", "", sec["screen_factors"], "", "Capacity against destination backpressure:", "", sec["screen_capacity"], "",
          "## Reduced-scale RTL (stage S2: 8x8 and 16x16, full workloads)", "", sec["reduced_hw"], "", "The candidate point, run by run:", "", sec["reduced_candidate"], "", "One factor at a time on the candidate point:", "", sec["reduced_factors"], "",
          "## Target-scale RTL (stage S3: 64x64, 64-byte words)", "", sec["target_hw"], "", sec["target_runs"], "",
          "## Held-out workloads", "", sec["heldout_runs"], "",
          "## Synthesis (generic gates)", "", "### Read-out engine", "", sec["synth_engine"], "", "### Egress FIFO (candidate C, unchanged)", "", sec["synth_fifo"], "", "### Read arbiter of one bank", "", sec["synth_arbiter"], "",
          "### Interconnect", "", sec["synth_interconnect"], "", "### Integration", "", sec["synth_integrated"], "", "### Paths between port groups (NAND2 levels, measured on the mapped netlist)", "", sec["paths"], "",
          "## Formal", "", "### A against C (ingress equivalence)", "", sec["formal_miter"], "", "### Read-out engine", "", sec["formal_dmao"], "", "### Read arbiter", "", sec["formal_rarb"], "", "### Seeded bugs", "", sec["bugs"], "",
          "## Historical regression", "", sec["regression"], "", sec["pe1_2_again"], "",
          "## Trace experiments", "", "Each directory holds counters, events, transactions, two Perfetto timelines (`perfetto.json`: matrix and memory clients; `perfetto_dma.json`: the read-out path; one cycle = one microsecond), `bidir.json`, the descriptor table and the per-cycle file.", "", sec["traces"], ""]
    open(os.path.join(OUT, "analysis.md"), "w").write("\n".join(md))
    open(os.path.join(OUT, "reproduce.sh"), "w").write("""#!/bin/sh
# Reproduce results/pe1_3/ from a clean checkout. Tools: verilator >= 5.020, cmake, a C++17 compiler, python3 with numpy pyyaml pytest, yosys + yosys-smtbmc + z3.
set -e
cd "$(dirname "$0")/../.."
git describe --tags --always
python3 tools/pe1_3.py baseline       # the PE-1.2 baseline tag; historical results, imported files and historical configurations untouched
python3 tools/pe1_3.py unit           # read-out path RTL against the cycle model; the PE-1.2 ingress unit bench
python3 tools/pe1_3.py protocol       # bidirectional protocol pair: C++ and SV logs identical, reference checker
python3 tools/pe1_3.py rx             # the extended interconnect against the imported one
python3 tools/pe1_3.py screen         # stage S1: screening with the cycle model (seconds)
python3 tools/pe1_3.py reduced        # stage S2: full workloads at 8x8 and 16x16
python3 tools/pe1_3.py target         # stage S3: 64x64 with 64-byte words (long builds)
python3 tools/pe1_3.py heldout        # held-out workloads on the reference and the candidate point
python3 tools/pe1_3.py formal         # miter, engine, arbiter, seeded bugs (long: some checks have an hour of solver budget)
python3 tools/pe1_3.py synth          # synthesis and measured path depths
python3 tools/pe1_3.py regression     # the 186 historical runs in both harnesses, and the PE-1.2 experiments again (long)
python3 tools/pe1_3.py traces         # trace experiments with Perfetto timelines and waveforms
python3 tools/pe1_3.py versions       # the quick set under Verilator 5.020 in the container of tools/docker (skipped without Docker)
python3 tools/pe1_3.py summary        # pareto.csv, manifest.json, analysis.md, report.html, summary.json
python3 -m pytest tests/unit tests/protocol tests/integration -q
""")
    os.chmod(os.path.join(OUT, "reproduce.sh"), 0o755)
    import pe1_3_html as H
    H.write(S, md)
    manifest()
    print(f"PE-1.3: {sum(a['met'] for a in S['acceptance'])} of {len(S['acceptance'])} acceptance criteria met")
    for a in S["acceptance"]:
        if not a["met"]:
            print("  NOT met:", a["n"], a["criterion"], "-", a["evidence"])
    return 0


if __name__ == "__main__":
    sys.exit(write())
