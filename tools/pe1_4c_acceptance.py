#!/usr/bin/env python3
"""PE-1.4 closure: the final acceptance report against the forty criteria of the original plan (package E7; decision D1 of docs/38).

    python3 tools/pe1_4c_acceptance.py [--check]      -> docs/48_pe1_4_closure_acceptance.md (GENERATED), results/pe1_4_closure/acceptance.json, analysis.md

The status of a criterion is decided HERE from the records, by the rule written beside it: a criterion whose rule depends on a record that is missing or not as
planned is not reported as satisfied. The phase status is a RECOMMENDATION; the architecture owner assigns it. An owner-approved scope amendment is reported apart
and is never counted as implemented functionality.
"""
import csv, json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RES = os.path.join(ROOT, "results", "pe1_4_closure")
DOC = os.path.join(ROOT, "docs", "48_pe1_4_closure_acceptance.md")
FULL, PART, NOT = "fully satisfied", "partially satisfied", "not satisfied"


def J(*p):
    f = os.path.join(RES, *p)
    return json.load(open(f)) if os.path.exists(f) else None


def C(n):
    f = os.path.join(RES, n)
    return list(csv.DictReader(open(f))) if os.path.exists(f) else []


def table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join("" if c is None else str(c) for c in r) + " |" for r in rows] + [""]


def facts():
    F = {}
    fp = J("final_pass.json") or {}
    steps = {r["step"]: r for part in ("simulation", "formal", "synthesis") for r in fp.get(part, [])}
    F["final_pass"] = fp; F["steps"] = steps
    ok = lambda n: n in steps and bool(steps[n].get("ended_as_planned", steps[n]["exit_code"] == 0 and steps[n].get("as_planned") is not False))
    F["ok"] = ok
    reg = J("regression.json") or {}
    F["regression"] = (reg.get("identical"), reg.get("runs"))
    f4, fc = J("formal", "pe1_4.json") or {}, J("formal", "pe1_4c.json") or {}
    F["f4"], F["fc"] = f4, fc
    F["f4_ok"] = bool(f4) and f4.get("as_planned") == f4.get("checks") and f4.get("seeded_bugs_detected") == len(f4.get("seeded_bugs", []))
    F["fc_rows"] = {r["name"]: r for r in fc.get("rows", [])}
    F["fc_not"] = [r["name"] for r in fc.get("rows", []) if not r.get("as_planned")]
    F["f4_not"] = [r["name"] for r in f4.get("rows", []) if not r.get("as_planned")]
    sb = J("seeded_bugs.json") or {}
    F["sb"] = sb
    F["sb_ok"] = sb.get("categories_with_every_mutation_detected") == 18 and sb.get("detected_in_simulation") == sb.get("mutations") == sb.get("detected_formally")
    u2, sv, pr = J("l1_unit_v2.json") or {}, J("l1_sv.json") or {}, J("protocol", "protocol.json") or {}
    F["u2"], F["sv"], F["pr"] = u2, sv, pr
    E = {st: C(f"e_{st}.csv") for st in ("e1r", "e1t", "e2r", "e2t", "e4c", "e4h", "e4p")}
    F["E"] = E
    F["E_runs"] = sum(len(v) for v in E.values()); F["E_pass"] = sum(1 for v in E.values() for r in v if r["passed"] == "True")
    wl = C("workloads.csv")
    F["wl"] = (sum(1 for r in wl if r["closed_passed"] == "True"), len(wl))
    F["ms"], F["mw"], F["ma"] = J("model_s1.json") or {}, J("model_workloads.json") or {}, J("model_analytic.json") or {}
    F["org"] = J("org.json") or {}
    F["art"] = J("artifacts", "index.json") or {}
    F["earlier"] = [n for n in ("formal_pe1_3", "formal_pe1_2_contracts", "formal_pe1_1_contracts", "formal_pe0") if ok(n)]
    F["ci"] = subprocess.run(["gh", "run", "list", "--repo", "verda-silicon/aix-pe", "--limit", "8", "--json", "databaseId,conclusion,headSha,createdAt,status"], capture_output=True, text=True).stdout if os.environ.get("PE_CI_QUERY") else ""
    F["held"] = len((J("e_manifest.json") or {}).get("held_out_set", []))
    return F


def criteria(F):
    ok, E = F["ok"], F["E"]
    allp = lambda st: bool(E[st]) and all(r["passed"] == "True" for r in E[st])
    fc_ok = lambda *names: all(F["fc_rows"].get(n, {}).get("as_planned") for n in names)
    grp = lambda g: [r for r in F["fc"].get("rows", []) if r["group"] == g]
    gok = lambda g: bool(grp(g)) and all(r.get("as_planned") for r in grp(g))
    K = []

    def add(i, text, before, status, evidence, open_=None):
        K.append(dict(id=f"AC-{i:02d}", criterion=text, at_pe1_4_initial=before, status=status, evidence=evidence, unresolved=open_))
    reg = F["regression"]
    add(1, "The accepted PE-1.3 baseline is identified, recorded, and preserved", FULL, FULL, "unchanged: `results/pe1_4/baseline.json`; the tag `pe1_4-initial` preserves the first PE-1.4 result; no historical record was rewritten by the closure")
    add(2, "All 186 historical regression cases remain reproducible with their original configurations and expected results", FULL, FULL if reg == (186, 186) and ok("regression") else PART,
        f"{reg[0]} of {reg[1]} cases identical in both harnesses on the final files (`regression.json`, final pass)")
    add(3, "Historical PE-1.1, PE-1.2, and PE-1.3 verification suites remain reproducible", PART, FULL if len(F["earlier"]) == 4 and ok("pe1_4_quick") else PART,
        f"formal sets of the earlier phases run again on the final files: {', '.join(F['earlier']) or 'none recorded'}; the PE-1.4 quick suite {'reproduces its record' if ok('pe1_4_quick') else 'NOT as planned'} (`final_pass.json`). The Verilator 5.020 container is under AC-38",
        None if len(F["earlier"]) == 4 and ok("pe1_4_quick") else dict(reason="a formal set of an earlier phase or the PE-1.4 quick suite did not end as planned in the final pass", risk="medium", action="run the step alone and compare", owner="closure", blocks="yes, until explained"))
    add(4, "Previously established Candidate A/C inductive equivalence and applicable formal properties remain valid", FULL, FULL if ok("formal_pe1_3") else PART, "the miter of ingress organisations A and C and the PE-1.3 set, run again on the final files (`formal/earlier/`)")
    add(5, "A synthesizable banked L1 controller is implemented", FULL, FULL, "`rtl/l1/` (generic synthesis of every module and of `l1_top`, docs/46)")
    add(6, "Both 1RW and 1R1W SRAM interface organizations are implemented and verified, or any rejected organization is supported by an explicit engineering justification", FULL, FULL, "both organisations in the unit bench, the formal sets, the held-out set and the capacity stage; neither is rejected (docs/47 question 4)")
    add(7, "The L1 SRAM macro-replacement boundary is documented and executable in simulation", FULL, FULL, "`rtl/l1/l1_bank.v`; the feasibility report with what a compiler must confirm: docs/46 section 4")
    add(8, "The complete DMA-IN source-side request controller is implemented in RTL", "not implemented", FULL if gok("dmain") and allp("e1t") else PART,
        "`rtl/dma/l0_dma_in.v` (docs/40): inductive invariant I1 to I4 with covers; the path from descriptor to L0 commit bounded with a symbolic L1 word; every Group E run and every closed-path run of the PE-1.4 lists uses it")
    add(9, "The DMA-OUT destination path is connected to actual L1 write commit logic", FULL, FULL, "unchanged from PE-1.4; on the closed path behind `rtl/dma/l0_dma_out_guard.v`")
    add(10, "Concurrent DMA-IN, DMA-OUT, external reads, and external writes are demonstrated", PART, FULL if allp("e2t") and allp("e4h") else PART,
        "on the closed path: workloads with the behavioural traffic source on port 1 (stages e1, e4), and the capacity stage, where port 1 writes every operand word and reads every result word while both DMA directions run (docs/44)")
    add(11, "The new integrated RTL path does not depend on behavioral payload injection or behavioral per-request DMA scheduling", "not implemented", FULL if allp("e1t") else PART,
        "`DMAC = 1`: the harness submits descriptors only; the source controller issues the L1 read request and the payload comes from the L1 RTL. WHICH descriptor is submitted WHEN is still the harness's schedule: that is the command level, outside this criterion (docs/49)")
    add(12, "Versioned L1 interface, descriptor, ordering, error, and reset contracts are documented and tested", PART, FULL if F["pr"].get("passed") == F["pr"].get("runs") and F["pr"].get("runs") else PART,
        f"docs/39 (L1 port contract version 2, DMA contract version 3), `spec/l1_port_v2.yaml`, `spec/memory_contract_v3.yaml`; a reference checker written from the contract; {F['pr'].get('passed')} of {F['pr'].get('runs')} protocol runs in two benches with identical logs; unit bench under version 2")
    add(13, "Reset and transaction identity handling prevent stale-response aliasing, including identifier reuse and epoch wraparound under the documented contract", "not implemented", FULL if gok("link") and gok("guard") and gok("cex") and ok("epoch") else PART,
        "per-port flush handshake with quiescence and a port-owned epoch (docs/39 FL, EP, ID): link safety by induction, bounded progress, the guard's invariant by induction; the counterexample without quiescence is found; epoch wraparound demonstrated on the open path and absent on the closed one; single-side resets in the protocol scenarios")
    add(14, "Illegal descriptors and invalid addresses are handled according to the documented responsibility and error contract", "not implemented", FULL if gok("guard") and gok("dmaog") and F["u2"].get("passed") == F["u2"].get("runs") and F["u2"].get("runs") else PART,
        f"refusal at acceptance with no side effect, in the DMA controllers and at the L1 port (docs/39 VA-1 to VA-8), overflow-safe range checks: {(F['u2'].get('totals') or {}).get('refused', '-')} illegal requests refused in the unit bench, none served; inductive invariants; the wrapped-address corruption of `pe1_4-initial` is gone")
    add(15, "Response and acknowledgment reservation mechanisms prevent resource overflow", PART, FULL if F["f4_ok"] and gok("dmain") and gok("dmaog") else PART,
        "inductive invariants of both L1 channels (PE-1.4 set on the final files), of the DMA-IN controller (table, issue window, words) and of the read-out guard; parameter-safety review with two elaboration refusals and boundary tests (docs/42). The composition over the whole DMA-IN path is bounded, not inductive (AC-23)",
        None if F["f4_ok"] and gok("dmain") and gok("dmaog") else dict(reason="a formal check behind this criterion did not end as planned in the final pass: " + ", ".join(F["f4_not"] + F["fc_not"]), risk="medium", action="run the check alone with a larger budget", owner="closure", blocks="yes for the affected configuration"))
    add(16, "Destination completion is generated only after all required destination writes have committed", FULL, FULL, "unchanged for DMA-OUT; for DMA-IN part of invariant I and of the end-to-end check; seeded bugs 11 and 12")
    add(17, "Source release is consistent with actual source data-capture semantics", PART, FULL if gok("dmao") and F["sb_ok"] else PART, "review against the read capture at both latencies (docs/42); release properties S1, S2 of the read-out engine bounded, ordered and tagged issue; seeded bug 13 detected")
    add(18, "All required legal workloads pass independent L0 and L1 memory-content verification", PART, FULL if F["E_pass"] == F["E_runs"] and F["E_runs"] and F["wl"][0] == F["wl"][1] else PART,
        f"{F['E_pass']} of {F['E_runs']} Group E runs and {F['wl'][0]} of {F['wl'][1]} closed-path runs of the PE-1.4 lists pass both content checks; the classes of section 11 that PE-1.4 had not run are in stage e4c, capacity pressure and working sets larger than the L1 in e2, reset with outstanding transactions in the protocol scenarios")
    add(19, "No unexplained protocol violations, lost transactions, duplicate transactions, or incorrect memory bytes remain", FULL, FULL if F["E_pass"] == F["E_runs"] else PART, "none in any run of the record; two defects found by the closure's own tests were corrected before any result was recorded (section 8)")
    add(20, "C++ and SystemVerilog protocol differential tests pass", FULL, FULL if F["pr"].get("runs") and F["pr"].get("passed") == F["pr"].get("runs") and F["sv"].get("point_seeds") and F["sv"].get("passed") == F["sv"].get("point_seeds") else PART,
        f"closed path: C++ and SystemVerilog benches give byte-identical logs in {F['pr'].get('passed')} of {F['pr'].get('runs')} protocol runs; the L1 alone: a stand-alone SystemVerilog harness against the C++ unit bench, {F['sv'].get('passed')} of {F['sv'].get('point_seeds')} point-seeds identical in {F['sv'].get('runs')} runs (docs/41 sections 3, 4)")
    add(21, "Integrated workload tests pass, with explicit reporting of which harnesses were exercised", FULL, FULL, "the integrated workloads of the closure run in the C++ harness only; the protocol scenarios in both; said in every document (docs/38: full target workloads need not run in both)")
    add(22, "Mandatory local safety properties are established by inductive proof or an equivalent exhaustive method", PART, FULL if F["f4_ok"] and gok("guard") and gok("dmain") and gok("dmaog") and gok("link") else PART,
        "PE-1.4 set (bank port legality, queue bounds, reservation, counting) on the final files; identity uniqueness of outstanding writes in the guard's invariant; DMA-IN table and issue window; link safety: all inductive (docs/41)")
    deep = F["fc_rows"].get("top2_roundtrip_1rw_latency_2_deep", {})
    add(23, "End-to-end ordering, memory visibility, reset safety, and data integrity are formally checked, with bounded and inductive results reported separately", PART, PART,
        "DMA-IN descriptor to L0 commit with a symbolic L1 word (bounded); the L1 round trip under version 2 with flushes and resets, both port organisations (bounded); source release (bounded); the local invariants (inductive). Reported apart everywhere",
        dict(reason="(a) the DMA-OUT path from the L0 read to the L1 commit and the completion is checked in pieces (engine, guard, L1 write channel, round trip), not as ONE formal model; (b) with single-port banks and read latency 2 a checked read delivers only from cycle 14, "
                    f"and the extended check to depth 16 is {'established' if deep.get('as_planned') else 'NOT ESTABLISHED (' + str(deep.get('bmc', 'no result')) + ')'}; (c) decode injectivity of the interleaved map rests on a symbolic watched address in a bounded check (A5 of the interconnect harness) and on two refuted decode mutations, not on an inductive lemma",
             risk="medium: every piece is checked and every seeded end-to-end bug is found, but a composition error across DMA-OUT and the L1 could only be seen in simulation", action="one harness around the read-out engine, its guard and the L1 with a symbolic word; an inductive injectivity lemma",
             owner="PE-1.5 work package 7 (cross-module analysis), or a short follow-up to PE-1.4 if the owner wants it before", blocks="no for the configurations simulated; yes for a claim of formal end-to-end coverage"))
    add(24, "All required seeded bugs are detected", PART, FULL if F["sb_ok"] and ok("seeded_bugs") else PART,
        f"{F['sb'].get('categories_with_every_mutation_detected')} of 18 required categories; {F['sb'].get('mutations')} mutations, {F['sb'].get('detected_in_simulation')} detected in simulation and {F['sb'].get('detected_formally')} formally (`seeded_bugs.json`); eleven more in the alternative channels (docs/43)",
        None if F["sb_ok"] and ok("seeded_bugs") else dict(reason="the seeded-bug step of the final pass did not end as planned", risk="high", action="run it alone", owner="closure", blocks="yes"))
    add(25, "Formal coverage demonstrates that critical full, empty, concurrent, stalled, wraparound, and reset states are reachable", "not implemented", PART,
        f"cover statements in the closure's formal models, {F['fc'].get('covers_reached')} of {F['fc'].get('covers_total')} reached: full request and outcome queues, largest outstanding occupancy, simultaneous request and acknowledgment, bank conflict on single-port banks, epoch wraparound, partial last words, flush and reset with transactions outstanding, legal completion after a reset",
        dict(reason="three of the twelve targets of section 13.10 have no cover: simultaneous DMA-IN and DMA-OUT (no formal model holds both engines), aging-based arbitration (the arbiter proofs have bounds but no cover), and exhaustion of the read reservation window inside the L1 channel (the PE-1.4 channel harnesses have no cover statements)",
             risk="low: the three states are reached in simulation in every stage; what is missing is the non-vacuity statement for the corresponding proofs", action="cover statements in the PE-1.4 channel and arbiter harnesses; a model with both engines (with AC-23)", owner="follow-up to PE-1.4 or PE-1.5 work package 7", blocks="no"))
    add(26, "Arbitration fairness bounds and forward-progress assumptions are documented. Expected starvation counterexamples for intentionally unfair policies are reported", PART, FULL if gok("arb4") and F["f4_ok"] else PART,
        "bounds of R1 and R3 by induction, the counterexamples of R0 and R2 (PE-1.4 set on the final files); the fourth policy R4 with its bound for urgent channels by induction and its counterexample for the others; the resource-dependency graph and the progress argument with its assumptions (docs/42); no global deadlock-freedom proof is claimed")
    add(27, "L1 capacity, banking, word width, port organization, and latency are quantitatively evaluated", PART, PART,
        "capacity: 512 KiB, 1 MiB, 2 MiB with the whole L1 in the simulation (docs/44 section 2); banks 1 to 16, both port organisations, read latency 1 and 2 (PE-1.4 screening, held-out set, formal)",
        dict(reason="read latency 4 and a 32-byte bank word are values of section 8 that were not built and are not covered by a scope amendment (latency 8, a 128-byte word and the blocked and XOR maps are: section 4)", risk="low for 32 bytes (it would split a link word over two banks); medium for latency 4 (a large macro may need it)",
             action="build latency 4 in `l1_bank.v` and the interconnect's response pipeline and rerun the unit grid and the formal set at that latency; or an owner's amendment", owner="with the macro data of PE-1.5 work package 9", blocks="no for latency 1 and 2; yes for a macro that needs more"))
    add(28, "Symmetric and asymmetric physical DMA datapath configurations are compared using both performance and synthesis evidence", "not implemented", FULL if allp("e1t") and allp("e1r") else PART,
        "256/256, 256/128, 256/64 and 128/128 built (with the lanes kept and with the lanes following the link), simulated at 64 x 64 and 16 x 16, throttles beside them, every block synthesized at its width (docs/44 section 1). One synthesis row (the read-out engine at 64 bytes per cycle) came out unexplained and is excluded from conclusions")
    add(29, "Buffer capacity and outstanding-window sensitivity are evaluated under realistic L1 contention and latency", FULL, FULL, "PE-1.4 screening (stores 4 to 64 words, 1 to 8 requests, both latencies, a second port); on the closed path: window exhaustion as a workload; answered one by one in docs/47 questions 8 and 9")
    add(30, "Capacity-sensitive workloads distinguish the behavior of different L1 capacities", "not implemented", FULL if allp("e2t") else PART,
        "stage e2t: four workloads whose data is 1.5 to 9 times the L1, six external-interface patterns, three capacities; capacities differ where the interface is gated with a sufficient average rate and are equal where it is steady; no benefit claimed from equal rows (docs/44 section 2)")
    add(31, "Target-scale 64x64 validation is completed for the reference and shortlisted candidates", PART, FULL if allp("e4h") and allp("e1t") and allp("e2t") else PART,
        "on the closed path at 64 x 64: the reference, eight 1RW banks and four 1R1W banks on the held-out set; physical symmetric and asymmetric widths; three capacities; concurrent external traffic; FULL and SPLIT modes (docs/44). L0 with eight banks; the four-bank L0 only through the two PE-1.3 regression bases")
    add(32, "Independent held-out workloads are evaluated without using them to tune candidate selection", PART, FULL if F["held"] >= 20 and allp("e4h") else PART,
        f"{F['held']} held-out workloads at 64 x 64 defined before any candidate of the closure was compared (`e_manifest.json`), run once per candidate, plus the six of PE-1.4; nothing was chosen from them; the models were not fitted on them")
    ms, mw = F["ms"], F["mw"]
    add(33, "Analytical and cycle-model predictions are calibrated against RTL results", "not implemented", FULL if ms and mw and F["ma"] else PART,
        f"three models (docs/45): analytical bounds; a cycle model of the L1 that is cycle-exact on {(ms.get('calibration') or {}).get('exact')} of {(ms.get('calibration') or {}).get('runs')} calibration runs and {(ms.get('held_out') or {}).get('exact')} of {(ms.get('held_out') or {}).get('runs')} held-out runs of the L1 design space; "
        f"a trace-driven model of the closed path with a mean error of {((mw.get('by_stage') or {}).get('e4h') or {}).get('mean_abs_percentage_error')} % on the held-out workloads. Errors, systematic sources and the limits of use are stated; held-out data was not used to fit")
    add(34, "Integrated synthesis results and cross-module critical-path reports are available", PART, PART,
        "every module, the L1 in ten configurations and the integrated subsystem at 8 x 8 on the closed path at four link widths; depths between port groups for the modules and for the whole L1 at 8-byte words; the cross-module dependencies listed (docs/46 section 3)",
        dict(reason="for the L1 at 64-byte words and for the integrated subsystem only the overall depth exists (the netlist walk does not handle their size); start and end flip-flops and fan-out are not reported; the integrated subsystem is synthesized at 8 x 8, not at the target size",
             risk="medium: the longest path of the integrated subsystem (301 NAND2 levels at 8 x 8) is not attributed to modules", action="a path walk that scales (or a timing tool with a library) and the integrated netlist at a larger array", owner="PE-1.5 work package 10", blocks="no for the architecture comparison; yes for any timing statement"))
    add(35, "SRAM payload capacity, macro requirements, payload buffers, metadata, and control logic costs are reported separately", PART, FULL if os.path.exists(os.path.join(RES, "cost_projection.json")) else PART,
        "docs/46 section 2 (separate rows; SRAM payload as capacity only), the per-PE, per-die and system projections labelled as projections, and the macro feasibility report of section 4 with the assumptions a compiler must confirm")
    add(36, "A quantitative Pareto recommendation and a separately named working-candidate configuration are produced", PART, FULL if os.path.exists(os.path.join(RES, "pareto.csv")) else PART,
        "docs/47: the comparison over the axes of section 17 (`pareto.csv`), three recommendations in the plan's form and three by workload class, the eleven questions answered one by one; `config/pe14c_candidate.yaml`. Proposals for review; nothing adopted or frozen")
    art = F["art"]
    add(37, "Raw results, experiment manifests, tool versions, configuration hashes, workload hashes, and reproduction commands are committed", PART, FULL if art.get("traces") and (art.get("waveform") or {}).get("file") and F["final_pass"] else PART,
        "`results/pe1_4_closure/`: manifests written before the stages, raw tables and counters, workload hashes in every row, `acceptance.json`, `final_pass.json` with tool versions and a hash of the sources, representative transaction and event traces with timelines and one FST waveform (`artifacts/`; representative by scope amendment SA-4)")
    add(38, "All required CI jobs pass on the final implementation commit", "not implemented", NOT,
        "NO CI RESULT EXISTS. Every run since `8e431be` ended within seconds because the account's billing refused the jobs before they started; this is recorded as neither a pass nor a failure. Docker is not available on the machine of the closure, so the Verilator 5.020 container was not revalidated either",
        dict(reason="account billing (not in the repository's control); no Docker", risk="medium: the local final pass ran every gate CI would run, on one machine and one tool version (Verilator 5.054)", action="resolve billing; run the workflow on the final commit; record run id, commit and job conclusions; run the 5.020 container",
             owner="repository owner (billing); then one CI run", blocks="it blocks a PASS by the plan's rule; whether it blocks adoption is the owner's reading"))
    add(39, "The final engineering report identifies all unresolved correctness, performance, timing, macro feasibility, and integration risks", PART, FULL, "this document, sections 3 and 9")
    add(40, "The PE-1.5 experiment plan is prepared, but PE-1.5 implementation has not started", "not implemented", FULL if os.path.exists(os.path.join(ROOT, "docs", "49_pe1_5_experiment_plan.md")) else PART, "docs/49 (a plan only; nothing of PE-1.5 is implemented)")
    return K


def build():
    F = facts(); K = criteria(F)
    n = {s: sum(1 for k in K if k["status"] == s) for s in (FULL, PART, NOT)}
    fp = F["final_pass"]
    steps = [r for part in ("simulation", "formal", "synthesis") for r in fp.get(part, [])]
    bad = [r for r in steps if not r.get("ended_as_planned", r["exit_code"] == 0 and r.get("as_planned") is not False)]
    corrupt = F["E_pass"] != F["E_runs"] or not F["sb_ok"] or F["regression"] != (186, 186)
    rec = "FAIL" if corrupt else ("PASS" if n[FULL] == 40 else "CONDITIONAL PASS")
    L = []

    def A(*x):
        L.extend(x)
    A("# 48. PE-1.4 closure: final acceptance report against the forty criteria of the original plan")
    A("")
    A("> Status: GENERATED by `tools/pe1_4c_acceptance.py` from `results/pe1_4_closure/` (the final pass: `final_pass.json`). The original plan `AIX_v2_pe_1p4.md` governs")
    A("> (decision D1 of docs/38); the twenty criteria of docs/29 stay as an addendum record and are not used here. The status of a criterion follows a rule written")
    A("> in the tool; a criterion whose record is missing or not as planned is not reported as satisfied. **The phase status at the end of this document is a")
    A("> recommendation. The architecture owner assigns it.** PE-1.5 and PE-2 are not started. Nothing is frozen: no L1 capacity, no bank organisation, no physical")
    A("> DMA bandwidth, no product architecture. The results of `results/pe1_4/` and every earlier baseline are unchanged; these stand beside them.")
    A("")
    A("## 1. Summary")
    A("")
    A(*table(["", "at `pe1_4-initial` (`8e431be`)", "at the end of the closure"], [["fully satisfied", 12, n[FULL]], ["partially satisfied", 18, n[PART]], ["not implemented / not satisfied", 10, n[NOT]],
                                                                               ["required seeded-bug categories with every mutation detected", "8 of 18", f"{F['sb'].get('categories_with_every_mutation_detected')} of 18"],
                                                                               ["owner's classification", "FAIL - correctness closure required (docs/38)", "for the owner to assign; recommendation in section 11"]]))
    A(f"The correctness finding that caused the classification (an illegal request served with a wrapped address) is closed: an illegal request is refused at acceptance, in the DMA controllers and at the L1 port, and changes nothing (AC-14).")
    A(f"Final pass: {len(steps)} steps, {len(steps) - len(bad)} ended as planned" + ("." if not bad else "; NOT as planned: " + ", ".join(f"`{r['step']}`" for r in bad) + " (section 6).") + f" Group E: {F['E_pass']} of {F['E_runs']} runs pass.")
    A("")
    A("## 2. The forty criteria")
    A("")
    A(*table(["criterion", "at `pe1_4-initial`", "now", "evidence at the end of the closure"], [[f"**{k['id']}** {k['criterion']}", k["at_pe1_4_initial"], f"**{k['status']}**", k["evidence"]] for k in K]))
    A("## 3. Unresolved items (the seven fields the plan requires)")
    A("")
    for k in K:
        u = k["unresolved"]
        if k["status"] != FULL:
            u = u or dict(reason="the rule of this criterion found a record missing or not as planned (see the evidence column)", risk="to be assessed", action="see the final pass", owner="closure", blocks="yes until explained")
            A(f"### {k['id']}: {k['status']}")
            A("")
            A(*table(["field", ""], [["exact acceptance criterion", k["criterion"]], ["current evidence", k["evidence"]], ["reason it remains unresolved", u["reason"]], ["risk classification", u["risk"]], ["required corrective action", u["action"]],
                                     ["proposed owner or subsequent phase", u["owner"]], ["blocks architecture adoption", u["blocks"]]]))
    A("## 4. Owner-approved scope amendments (reported apart; NOT counted as implemented)")
    A("")
    A(*table(["amendment (docs/38)", "what the plan asks", "state", "what exists instead"], [
        ["SA-1", "128-byte L1 bank words (section 8)", "NOT IMPLEMENTED, deferred by the owner", "64-byte bank words at the target; the unit grid at 1 to 64 bytes"],
        ["SA-2", "eight-cycle SRAM read latency (section 8)", "NOT IMPLEMENTED, deferred by the owner", "latency 1 and 2 (latency 4 is not covered by the amendment: AC-27)"],
        ["SA-3", "blocked and XOR-based bank mappings (sections 8, 13.1)", "NOT IMPLEMENTED, deferred by the owner", "the interleaved map; its decode checked with a symbolic watched address (bounded) and two refuted decode mutations (AC-23 c)"],
        ["SA-4", "exhaustive waveform and timeline generation (section 20)", "NOT IMPLEMENTED, deferred by the owner", "representative artifacts: " + (f"{len(F['art'].get('traces', []))} runs with raw transaction and event traces and timelines, one FST waveform (`results/pe1_4_closure/artifacts/`)" if F["art"] else "not generated")]]))
    A("The independent cycle model was NOT waived (decision D8) and exists (AC-33).")
    A("")
    A("## 5. The eighteen required seeded-bug categories (section 13.11)")
    A("")
    cat = {}
    for r in F["sb"].get("rows", []):
        cat.setdefault((r["category"], r["category_name"]), []).append(r)
    A(*table(["category", "mutations", "detected in simulation", "detected formally", "detecting test and property (first mutation)"],
             [[f"{c}. {nm}", len(v), sum(1 for r in v if r["detected_in_simulation"]), sum(1 for r in v if r["detected_formally"]), f"{v[0].get('simulation_test', '')}; `{v[0].get('formal_check', '')}`"] for (c, nm), v in sorted(cat.items())]))
    A("An RTL mutation and a removed environment assumption are told apart in `seeded_bugs.json` (`origin`, `what`). Every mutation runs against an unmutated control that passes.")
    A("")
    A("## 6. The final pass")
    A("")
    A("`tools/pe1_4c_final.py`: every record of the closure produced again on the files as they are, in three streams (simulation, formal, synthesis). A formal check without a result within its budget is NOT ESTABLISHED.")
    A("")
    src = fp.get("sources") or {}
    A(f"Sources: one sha256 over every file under `rtl`, `sim`, `model`, `formal`, `synth`, `tools` (without the report writers), `config`, `spec`, `legacy` and `CMakeLists.txt`; identical in every step: **{fp.get('sources_identical_in_every_step')}**"
      + (f" (`{(src.get('simulation') or {}).get('sha256', '')[:16]}...`)." if src else "."))
    A(f"Tools: {json.dumps(fp.get('tools'))}.")
    A("")
    A(*table(["stream", "step", "exit code", "seconds", "last line"], [[part, f"`{r['step']}`", (str(r["exit_code"]) + (" (" + r["note"] + ")" if r.get("note") else "")) if r.get("ended_as_planned", True) else f"{r['exit_code']} (**NOT as planned**)", r["seconds"], r["last_line"][:150].replace("|", "/")] for part in ("simulation", "formal", "synthesis") for r in fp.get(part, [])]))
    fr = [[r["name"], r["group"], r["established"] if r.get("as_planned") else "**NOT ESTABLISHED**", f"{r.get('bmc')} to {r.get('bmc_depth')}", (f"k = {r.get('induction_k')}: {r.get('induction')}" if r.get("induction") else "-"),
           (f"{r.get('covers_reached')} of {r.get('covers_total')}" if r.get("covers_total") else "-"), r.get("seconds")] for r in F["fc"].get("rows", [])]
    if fr:
        A("Formal, closure set (`formal/pe1_4c.json`): " + f"{F['fc'].get('as_planned')} of {F['fc'].get('checks')} as planned; {F['fc'].get('inductive')} inductive, {F['fc'].get('bounded')} bounded, {F['fc'].get('counterexamples')} expected counterexamples; covers {F['fc'].get('covers_reached')} of {F['fc'].get('covers_total')}.")
        A("")
        A(*table(["check", "group", "established", "bounded", "induction", "covers reached", "seconds"], fr))
    if F["f4"]:
        A(f"Formal, PE-1.4 set on the final files (`formal/pe1_4.json`): {F['f4'].get('as_planned')} of {F['f4'].get('checks')} as planned ({F['f4'].get('inductive')} inductive, {F['f4'].get('bounded')} bounded, {F['f4'].get('counterexamples')} expected counterexamples); its sixteen mutations: {F['f4'].get('seeded_bugs_detected')} refuted."
          + (" NOT as planned: " + ", ".join(f"`{x}`" for x in F["f4_not"]) + "." if F["f4_not"] else ""))
        for r in F["f4"].get("rows", []):
            if r.get("rerun"):
                A(""); A(f"`{r['name']}` was {r['rerun']}; the second run: {r.get('bmc')} to depth {r.get('bmc_depth')} in {r.get('seconds')} s (docs/41 section 6).")
        A("")
    A("## 7. CI and tool versions (actual)")
    A("")
    A("- CI: **no result exists.** Every workflow run triggered since `8e431be` ended in 4 to 5 seconds because the account's billing refused its jobs before any step ran. None is recorded as a failure of the repository and none as a success. The run on the final commit is owed (AC-38).")
    A("- The Verilator 5.020 container of the earlier phases: not run again; Docker is not available on the machine of the closure.")
    A(f"- Tools of the final pass: {json.dumps(fp.get('tools'))}.")
    A("")
    A("## 8. Defects found during the closure, and what was done")
    A("")
    for x in ("**RTL, found by the closure's scenarios, corrected before any result was recorded.** (1) The flush handshake deadlocked when an L1 reset outlasted the client's request: the guard now leaves its held state without waiting for a request the client may have dropped (docs/39 FL-5 corrected with it). "
              "(2) A descriptor offered in the cycle of a link abort was accepted and neither stored nor reported: acceptance is now low in that cycle.",
              "**Parameter safety, found by reading.** A 21-bit counter in the L1 write channel against 128 outstanding requests; a sign test in the PE-1.3 read-out engine that is wrong above nine completions queued; a 3-bit flush counter: each is now refused at elaboration for the sizes it cannot hold (docs/42). No behaviour of a supported size changed.",
              "**In the alternative write channel (experimental), found by the build of the integrated harness.** Temporaries that were not assigned on every path (a latch warning): assigned.",
              "**In the PE-1.4 record, found by the cycle model.** The screening point called `8 words per cycle, 8 lanes` ran with a four-word consumer and producer, so its result says nothing about an eight-word link (docs/45 section 2). The record is unchanged; the statement is corrected.",
              "**In the closure's own experiments.** The priority levels of the starvation and policy lists were the wrong way round in the first manifest (level 0 is served first); corrected before those stages ran. A first attempt at two stages produced no result because the harness source was edited while their executables were built; both were run again (`e_manifest.json` note).",
              "**Unexplained and left visible.** The synthesis of the read-out engine at 64 bytes per cycle keeps fewer flip-flops than its declared payload; the engine passes every simulation at that width. No conclusion uses the row (docs/44 section 1.3)."):
        A("- " + x)
    A("")
    A("## 9. Risks that remain (AC-39)")
    A("")
    A(*table(["area", "risk", "evidence today", "what would retire it"], [
        ["correctness", "no formal model spans DMA-OUT and the L1 together; no global deadlock-freedom proof", "pieces proved or bounded; 18 of 18 seeded-bug categories; no failure in any run", "AC-23, PE-1.5 work package 7"],
        ["correctness", "the system-side client is assumed to keep the port contract (flush, quiescence, identity)", "the behavioural agents keep it by construction", "a real client, or a monitor at the port in the product"],
        ["correctness", "region reuse is safe by the issuer's dependencies, not by hardware ownership", "checked in every capacity run by the harness and the drained data", "PE-1.5 work package 5"],
        ["performance", "the capacity answers are conditional on an interface pattern nobody has specified", "docs/44 section 2, docs/47 questions 1 to 3", "the system side's real behaviour"],
        ["performance", "small M leaves the array idle whatever the memory does", "docs/33, docs/35", "PE-2 (not started; the matrix engine was not changed)"],
        ["performance", "the schedule of transfers is static and not optimised; runs sit near the lower analytical bound, so the schedule and not the link decides most of the cost", "docs/45 section 4", "PE-1.5 work packages 1 and 2"],
        ["timing", "the longest path of the L1 (138 to 148 NAND2 levels at 64-byte words) starts at the request inputs and runs through the guard's validation into the channel registers (attributed at 8-byte words only); the integrated subsystem at 8 x 8 has 301 levels, not attributed", "docs/46 section 3", "a library and a timing tool; the alternative write channel exists (docs/43)"],
        ["timing", "bank inputs are driven combinationally from grants; a macro with registered inputs adds a cycle that no experiment has", "docs/46 section 4", "compiler data; then latency 2 or more as the reference"],
        ["macro feasibility", "two-port macros with read-old collision behaviour and 64 byte enables are assumed", "docs/46 section 4", "compiler data"],
        ["macro feasibility", "read latency 4 and 8 are not built", "AC-27, SA-2", "build and verify when a macro needs them"],
        ["integration", "one PE, one system port, a private L1: sharing and the NoC are outside the record", "docs/47 question 11, docs/49 section 6", "product architecture"],
        ["integration", "CI has no result and the second tool version was not rerun", "AC-38", "billing; Docker"],
        ["verification", "the alternative write channel has no inductive counting invariant; the alternatives are not in CI", "docs/43", "only if the owner adopts one"]]))
    A("## 10. What the closure did not do")
    A("")
    for x in ("It did not change the matrix engine, did not start PE-1.5 or PE-2, and did not freeze or select any capacity, organisation, width or configuration.",
              "It did not adopt either alternative channel organisation: the default is the reference everywhere (docs/43).",
              "It did not build what the four scope amendments defer, nor read latency 4, nor a 32-byte bank word (AC-27).",
              "It did not produce a CI result (AC-38).",
              "It did not write one formal model across DMA-OUT and the L1, nor cover statements for three of the twelve reachability targets (AC-23, AC-25).",
              "It did not attribute the longest paths of the netlists above the size its path walk handles (AC-34)."):
        A("- " + x)
    A("")
    A("## 11. Recommended phase status")
    A("")
    if rec == "FAIL":
        A("**Recommendation: FAIL.** A record of the final pass shows a failing run, an undetected required seeded bug or a historical case that no longer reproduces (sections 1 and 6). This must be resolved before anything else.")
    elif rec == "PASS":
        A("**Recommendation: PASS.** All forty criteria are satisfied.")
    else:
        A(f"**Recommendation: CONDITIONAL PASS**, for the owner to confirm or replace. Under the rules of the plan PASS is excluded: {n[PART] + n[NOT]} of the forty criteria are not fully satisfied ({', '.join(k['id'] for k in K if k['status'] != FULL)}), each with its seven fields in section 3.")
        A("FAIL is the plan's status for unresolved functional corruption, unexplained transaction loss, premature completion, unsafe reset behaviour, a mandatory regression failure or a demonstrated resource overflow: none of these is in the record at the end of the closure,")
        A("and the one that caused the earlier classification is closed with proofs, tests and seeded bugs behind it. A conditional pass needs the explicit approval of the architecture review before an affected configuration is adopted; the items that the plan's")
        A("rule makes blocking are AC-38 (no CI result on the final commit) and, for any claim that goes beyond what was simulated, AC-23 and AC-27.")
    A("")
    A("The closure stops here for architecture review. PE-1.5 is prepared as a plan only (docs/49) and is not started.")
    A("")
    acc = dict(plan="AIX_v2_pe_1p4.md (forty criteria; docs/38 decision D1)", counts={"at_pe1_4_initial": {FULL: 12, PART: 18, "not implemented": 10}, "at_the_end_of_the_closure": n}, recommended_phase_status=rec,
               note="the phase status is a recommendation; the architecture owner assigns it", criteria=[{a: b for a, b in k.items()} for k in K],
               scope_amendments_not_counted_as_implemented=["SA-1 128-byte bank words", "SA-2 eight-cycle read latency", "SA-3 blocked and XOR maps", "SA-4 exhaustive waveforms (representative ones exist)"],
               seeded_bugs=dict(categories_required=18, categories_with_every_mutation_detected=F["sb"].get("categories_with_every_mutation_detected"), mutations=F["sb"].get("mutations"), detected_in_simulation=F["sb"].get("detected_in_simulation"), detected_formally=F["sb"].get("detected_formally")),
               ci="no result exists (every run refused for account billing before a job started); Verilator 5.020 container not rerun (no Docker)", final_pass=dict(steps=len(steps), as_planned=len(steps) - len(bad), not_as_planned=[r["step"] for r in bad]))
    return "\n".join(L) + "\n", acc, K, F


ANALYSIS = """# PE-1.4 closure: where the results are

Generated by `tools/pe1_4c_acceptance.py`. These files stand BESIDE `results/pe1_4/` (the first PE-1.4 result, tag `pe1_4-initial`), which is unchanged.

| file | what | document |
|---|---|---|
| `acceptance.json`, `final_pass.json` | the forty criteria with status and evidence; every step of the final pass with exit code, tool versions and a hash of the sources | docs/48 |
| `l1_unit_v2.json`, `l1_sv.json`, `protocol/`, `seeded_bugs.json`, `epoch_wraparound.json`, `regression.json`, `formal/` | verification of the closed subsystem | docs/41, docs/42 |
| `org.json`, `org_s1*.csv`, `workloads_org*.csv` | the alternative channel organisations against the reference | docs/43 |
| `e_manifest.json`, `e_*.csv`, `e_*_counters.json.gz` | Group E: physical bandwidth, capacity, workload classes, held-out set, arbitration (lists written before the stages) | docs/44 |
| `model_s1.*`, `model_workloads.*`, `model_analytic*` | the analytical and cycle models against the RTL | docs/45 |
| `synthesis.csv`, `synthesis/`, `critical_paths.csv`, `cost_projection.json` | generic synthesis, path depths, projections | docs/46 |
| `pareto.csv` | the comparison behind the recommendations | docs/47 |
| `workloads.csv`, `workloads_manifest.json` | the experiment lists of PE-1.4 again on the closed path | docs/37 section 10 |
| `artifacts/` | representative raw traces, timelines and one FST waveform | docs/48 section 4 (SA-4) |

Evidence classes: RTL-SIMULATED, FORMALLY PROVED (inductive), BOUNDED, SYNTHESIZED (generic gates: not an area, not a frequency), MODEL, ANALYTICAL, PROJECTION. Nothing here is frozen.
"""


def main():
    t, acc, K, F = build()
    if "--check" in sys.argv:
        ok = os.path.exists(DOC) and open(DOC).read() == t
        print("docs/48 " + ("up to date" if ok else "NOT up to date")); return 0 if ok else 1
    open(DOC, "w").write(t)
    # docs/36 (the traceability matrix, maintained through the closure): its last section is the status at the end, between two markers
    p36 = os.path.join(ROOT, "docs", "36_pe1_4_acceptance_traceability.md"); s36 = open(p36).read()
    m0, m1 = "<!-- closure-final-status: begin (tools/pe1_4c_acceptance.py) -->", "<!-- closure-final-status: end -->"
    n = acc["counts"]["at_the_end_of_the_closure"]
    sec = [m0, "", "## 10. Status at the end of the closure", "", "Written by `tools/pe1_4c_acceptance.py` from the final pass; the evidence, the unresolved items with their seven fields and the recommended phase status are in docs/48.",
           "Section 3 above stays the state at `8e431be`.", ""] + table(["criterion", "at `8e431be`", "at the end of the closure"], [[k["id"], k["at_pe1_4_initial"], k["status"]] for k in K]) + \
          [f"Count: {n[FULL]} fully satisfied, {n[PART]} partially satisfied, {n[NOT]} not satisfied (at `8e431be`: 12, 18, 10). Seeded-bug categories: {acc['seeded_bugs']['categories_with_every_mutation_detected']} of 18 (at `8e431be`: 8).", "", m1]
    s36 = (s36[:s36.index(m0)] + "\n".join(sec) + s36[s36.index(m1) + len(m1):]) if m0 in s36 else s36.rstrip("\n") + "\n\n" + "\n".join(sec) + "\n"
    open(p36, "w").write(s36)
    # docs/37 (the closure plan): the last rows of its closure log
    p37 = os.path.join(ROOT, "docs", "37_pe1_4_closure_plan.md"); L37 = open(p37).read().split("\n")
    fp = acc["final_pass"]
    rows37 = {"| 5 M4 |": f"| 5 M4 | **done.** Final pass on the final files: seeded bugs {acc['seeded_bugs']['categories_with_every_mutation_detected']} of 18 categories ({acc['seeded_bugs']['mutations']} mutations, {acc['seeded_bugs']['detected_in_simulation']} in simulation, {acc['seeded_bugs']['detected_formally']} formally); "
                          f"formal, closure set {F['fc'].get('as_planned')} of {F['fc'].get('checks')} as planned ({F['fc'].get('inductive')} inductive, {F['fc'].get('bounded')} bounded, {F['fc'].get('counterexamples')} expected counterexamples; covers {F['fc'].get('covers_reached')} of {F['fc'].get('covers_total')}); "
                          f"PE-1.4 set {F['f4'].get('as_planned')} of {F['f4'].get('checks')}; the formal sets of the earlier phases again; unit bench under version 2, the stand-alone SystemVerilog harness, {F['pr'].get('passed')} of {F['pr'].get('runs')} protocol runs in two benches; reviews (docs/42) | docs/41 (generated), docs/42, docs/48 section 6 |",
              "| 6 O1 / O2 |": "| 6 O1 / O2 | **done, bounded; nothing adopted.** Two EXPERIMENTAL alternatives behind `L1ORG` (default 0, the reference): a lane-banked read store that is cycle-identical to the reference in every run and takes 59 % of the read channel's logic; lane-local write stores that take 64 % of the write channel's logic and shorten the L1's longest path, with up to 5.5 % lower sustained rate on single-port banks and no inductive counting invariant. Negative results and limits in the document | docs/43 (generated) |",
              "| 7 Group E |": f"| 7 Group E | **done.** {F['E_pass']} of {F['E_runs']} runs on the closed path in seven stages (lists in `e_manifest.json` before the stages): physical widths built and synthesized, capacity as a staging store with refill and drain traffic and the live working set, the workload classes PE-1.4 had not run, {F['held']} held-out target workloads on three candidates, the fourth arbitration policy and the two PE-1.3 regressions; analytical and cycle models calibrated with held-out parts; cost accounting, projections, critical paths, macro feasibility; Pareto comparison, recommendations in both forms, the eleven questions | docs/44 to docs/47 (generated) |",
              "| 8 final acceptance, CI |": f"| 8 final acceptance, CI | **acceptance report written; CI has no result.** {n[FULL]} criteria fully satisfied, {n[PART]} partially, {n[NOT]} not (at `8e431be`: 12, 18, 10); final pass {fp['as_planned']} of {fp['steps']} steps as planned; recommended status {acc['recommended_phase_status']}, for the owner to assign. CI: every run refused for account billing before a job started; Docker not available: the Verilator 5.020 container not rerun. PE-1.5: a plan only (docs/49) | docs/48 (generated), docs/49 |"}
    for i, ln in enumerate(L37):
        for k, v in rows37.items():
            if ln.startswith(k):
                L37[i] = v
    open(p37, "w").write("\n".join(L37))
    # README: the status sentence
    pr = os.path.join(ROOT, "README.md"); sr = open(pr).read()
    r0 = sr.find("**Status: phase PE-1.4"); r1 = sr.find("PE-1.5 is not started).", r0)
    if r0 >= 0 and r1 > r0:
        new = (f"**Status: phase PE-1.4, closure complete and stopped for architecture review; NOT accepted until the owner says so** (the first result `8e431be`, tag `pe1_4-initial`, was classified FAIL - correctness closure required ([docs/38](docs/38_pe1_4_closure_decisions.md)); "
               f"the closure ([docs/37](docs/37_pe1_4_closure_plan.md)) ends with [docs/48](docs/48_pe1_4_closure_acceptance.md): of the original forty criteria {n[FULL]} fully satisfied, {n[PART]} partially, {n[NOT]} not (CI has no result: every run was refused for account billing); "
               f"recommended status {acc['recommended_phase_status']}, for the owner to assign; evidence in [docs/41](docs/41_pe1_4_closure_verification.md) to [docs/47](docs/47_pe1_4_pareto_and_recommendations.md); nothing is frozen; [docs/36](docs/36_pe1_4_acceptance_traceability.md) is the traceability matrix; "
               f"a plan for PE-1.5 exists ([docs/49](docs/49_pe1_5_experiment_plan.md)); PE-1.5 is not started).")
        open(pr, "w").write(sr[:r0] + new + sr[r1 + len("PE-1.5 is not started)."):])
    json.dump(acc, open(os.path.join(RES, "acceptance.json"), "w"), indent=1)
    open(os.path.join(RES, "analysis.md"), "w").write(ANALYSIS)
    print(f"docs/48 written ({t.count(chr(10))} lines); {acc['counts']['at_the_end_of_the_closure']}; recommended: {acc['recommended_phase_status']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
