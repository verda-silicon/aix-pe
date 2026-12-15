#!/usr/bin/env python3
"""docs/57_pe1_5b_modelling_framework.md and docs/58_pe1_5b_calibration_and_validation.md, generated from results/pe1_5b/ (PE-1.5b; docs/56 sections 4 and 8).

    python3 tools/pe1_5b_report.py [--check]

Every number is read from a result file; the text around the tables is in this script. A status is computed from the results by the rule written
beside it. --check: fail if a document on disk differs from what the results give.
"""
import csv, json, math, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RES = os.path.join(ROOT, "results", "pe1_5b")
esc = lambda s: str(s).replace("|", "\\|").replace("\n", " ")
J = lambda n: json.load(open(os.path.join(RES, n))) if os.path.exists(os.path.join(RES, n)) else None
C = lambda n: list(csv.DictReader(open(os.path.join(RES, n)))) if os.path.exists(os.path.join(RES, n)) else []
gm = lambda v: math.exp(sum(math.log(a) for a in v) / len(v)) if v else float("nan")


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(esc(c) for c in r) + " |" for r in rows])


def srow(name, s):
    return [name, s.get("runs", 0)] + ([s[k] for k in ("mean_abs", "median_abs", "p95_abs", "max_abs", "mean_signed")] + [s["within_1"], s["within_5"], s["above_10"], s["above_15"]] if s.get("runs") else [""] * 9)


SHEAD = ["", "runs", "mean abs. error (%)", "median (%)", "P95 (%)", "maximum (%)", "mean signed (%)", "within 1 %", "within 5 %", "above 10 %", "above 15 %"]
INVENTORY = [
    ["hierarchical Roofline", "`model/analytical/roofline.py`", "workload file, configuration (through `model/config.py`), plan", "theoretical peak, mapping bound, bandwidth roofs per boundary and direction, binding roof (useful MACs per cycle)", "ANALYTICAL: closed forms, no time", "bound: measured rate never above it on {AN_RUNS} RTL runs (section 4)"],
    ["traffic", "`model/analytical/traffic.py`", "workload file, plan", "bytes per boundary and kind (weight, activation, result), arithmetic intensity, reuse factors", "ANALYTICAL: counting", "exact by construction against the workload file; the RTL's word counters agree where both exist"],
    ["cycle bounds", "`model/analytical/memory_bounds.py`", "workload file, configuration, plan", "lower bound and (under assumptions U1 to U4) upper bound of the execution cycles, with the binding term", "ANALYTICAL: closed forms", "{AN_IN} of {AN_RUNS} RTL runs inside (VB4)"],
    ["independent scheduling model", "`model/cycle/sched.py`", "workload file, configuration, plan, external-interface parameters; NO trace", "total cycles, every event time, counters, matrix-wait attribution, residency", "MODEL: cycle-stepped; DMA, L1, agent and plan simulated; matrix engine and L0 abstracted (section 3)", "calibrated on CAL; validated on DV and H2 (docs/58)"],
    ["L1 cycle model (closure)", "`model/cycle/l1cyc.py` (unchanged)", "requests, limits, link behaviour, L1 parameters", "per-request acceptance and completion cycles, L1 counters", "MODEL: cycle-stepped, written from the contract documents", "docs/45 section 2 (910 unit-bench runs); used here as a component"],
    ["trace-driven model (closure)", "`model/cycle/trace.py` (unchanged)", "workload file AND the timeline of a reference RTL run", "the timeline at another configuration", "MODEL: event graph with reference lags", "docs/45 section 3; kept for calibration, debugging and historical reproduction"],
    ["planner", "`model/planner/plan.py`", "workload file, capacity, policy", "a static plan: placement, refills, drains, dependencies", "software scheduler (not a performance model)", "every plan checked by `legality.py`; executed by the RTL in docs/58 and docs/59"],
    ["legality checker and residency", "`model/planner/legality.py`", "planned workload file; event times for residency", "legal or the violated rule; live working set, footprints, traffic; residency over time", "static reasoning on dependencies; accounting", "nine seeded illegal plans rejected (unit tests); 754 closure workloads legal"],
    ["functional reference", "`model/reference/pe_ref.py`, `bidir_ref.py` (unchanged)", "workload file", "expected results, final L0 and L1 contents", "FUNCTIONAL: no time", "the content checks of every RTL run"],
    ["RTL simulation", "`sim/cpp/pe_sim.cpp` through `tools/pe_run.py` (unchanged)", "workload file", "cycles, counters, content checks, monitors", "RTL-SIMULATED", "the reference of every comparison here"],
    ["synthesis experiments", "`synth/`, docs/46 (unchanged)", "configuration", "generic gate counts and level counts", "SYNTHESIZED (generic), no technology", "not used in stage b; listed for the shared configuration: the same schema (`config/schema.yaml`)"]]


def doc57():
    cal, mat, an, att, ex, dv, h2 = J("cal.json"), J("matrix_abstraction.json"), J("analytic.json"), J("attribution.json"), J("example.json"), J("val_DV.json"), J("val_H2.json")
    xb = C("xb.csv")
    L = []; A = L.append
    A("# 57. PE-1.5b: the PE-level modelling framework (analytical, cycle and RTL layers)")
    A("")
    A("> Status: GENERATED by `tools/pe1_5b_report.py` from `results/pe1_5b/`. Stage b of PE-1.5 (docs/49; docs/56 section 4). Evidence classes: ANALYTICAL (closed forms), MODEL (the calibrated")
    A("> scheduling model), RTL-SIMULATED (the C++ harness on the RTL of the tag `pe1_4-closure`, unchanged). A model number is never reported as a measurement. Calibration, validation and the")
    A("> limits of the models are in docs/58. No RTL was designed or changed in this stage; no matrix datapath, no PE-2. Nothing is frozen.")
    A("")
    A("## 1. What exists")
    A("")
    A("Three layers that read ONE description of an experiment: the workload file (format `aix-pe-workload`, tools/workload.py: tiles, operand blocks, the L0 plan of the imported planner, read-outs, and, where the system side is in the")
    A("experiment, the plan of refills and drains) and its hardware parameters and options, through `model/config.py`. The RTL harness reads the same file.")
    A("")
    A("| layer | answers | costs |")
    A("|---|---|---|")
    A("| ANALYTICAL (`model/analytical/`) | what no schedule can beat, and which resource says so: the Roofline in useful MACs per cycle; a lower and an upper bound in cycles; bytes across every boundary | microseconds; no notion of order beyond the tile chain |")
    A("| CYCLE MODEL (`model/cycle/sched.py`) | what a given plan and policy cost on a given hardware point, and what the matrix waited for, cycle by cycle | about a second per run; an error that docs/58 states |")
    A("| RTL (`sim/cpp/pe_sim`) | what the hardware does, with content checks | seconds to a minute per run, minutes per new hardware point to build |")
    A("")
    A("## 2. Model inventory")
    A("")
    inv = [[c.replace("{AN_RUNS}", str(an["runs"]) if an else "?").replace("{AN_IN}", str(an["inside_bounds"]) if an else "?") for c in r] for r in INVENTORY]
    A(table(["model", "location", "inputs", "outputs", "abstraction level", "validation status"], inv))
    A("")
    A("## 3. The independent scheduling model: what decides, what is simulated, what is abstracted")
    A("")
    A("**No RTL trace is an input.** The model's source reads no timeline file (a unit test checks it), and `model/cycle/l1cyc.py` and `trace.py` are byte-identical to the tag `pe1_4-closure`.")
    A("")
    A("| decided in the model from | simulated per cycle | abstracted (calibrated) | not modelled |")
    A("|---|---|---|---|")
    A("| the workload's dependencies (tile needs block; a transfer may overwrite an L0 slot after a tile; a read-out follows a tile and holds a later one); L0 residency; the engine's two operand contexts per kind; the plan of the system side (which words where, in which order, after what) "
      "| the sequencer's gates per partition; the DMA-IN descriptor queue, its L1 read requests and outstanding limit; read-out descriptors and their L1 write requests; the L1 (lanes, reservation window, receive FIFO, bank arbitration and policies, both ports: `l1cyc.py`); the system-side agent; "
      "the external interface (width, availability pattern, request latency, shared or split budget) "
      "| the matrix engine and the L0: an operand load takes one cycle per beat of the operand schedule plus 2; injection, pipeline and drain take `k + m - 2`, `k + n - 1` and `m + 2` cycles; one operand load at a time per L0 read port; the DMA and read-out engines' fixed latencies (constants `K`) "
      "| L0 bank arbitration among feeder, result writer, DMA and read-out engine (their words are assumed to pass at the engines' rates); the synthetic vector client (a workload that has one is run without it and flagged); the result converter's contention between the two partitions |")
    A("")
    if mat:
        A(f"The closed forms of the matrix abstraction against the RTL timelines of the closure's {mat['reference_runs']} reference runs ({mat['tiles']} tiles; `python3 tools/pe1_5b.py matrix`):")
        A("")
        A(table(["tiles of", "relation", "tiles", "exact", "largest deviation (cycles)"], [[r["mode"], r["relation"], r["tiles"], r["exact"], r["largest_deviation_cycles"]] for r in mat["relations"]]))
        A("")
    A("The constants of the abstraction and of the engines (`sched.K`; the L1's six pipeline constants are those fitted in the closure, docs/45, and were not refitted):")
    A("")
    if cal:
        A(table(["constant", "value"], [[f"`{k}`", v] for k, v in cal["constants"].items()]))
        A("")
    A("## 4. Analytical layer: Roofline, traffic, bounds")
    A("")
    A("- **Theoretical peak**: R x C useful MACs per cycle. **Mapping bound**: the tiles alone on the array (a tile of M x K x N holds the array K + N - 1 cycles in steady state): the small-M limit is here, a property of the mapping. "
      "**Bandwidth roofs**: arithmetic intensity (MACs per byte across a boundary) times the boundary's bytes per cycle, read and write apart, and a combined roof where one resource serves both (single-port banks). "
      "A roof is part of the bound only if a run cannot end before its traffic has passed (operand transfers, read-outs, refills); the drain roof, the duty-averaged roof of a gated interface and the roof of a shared external link are reported as STEADY-STATE roofs, which a short run may exceed.")
    A("- **Lower bound** of the cycles: the largest of the array's tile chain, the words through each link, the accesses through single-port banks, and the refilled words through the external interface's available cycles.")
    A("- **Upper bound**: a serial schedule, valid under U1 (no overlap), U2 (links at their width when available; a gated interface stretched and one off-interval per operation; none for random availability), U3 (no foreign traffic on the second port), U4 (one word per cycle at least). "
      "Where an assumption does not hold the bound is not claimed.")
    A("- Units: cycles, bytes, bytes per cycle, useful MACs. A frequency projection multiplies by an ASSUMED frequency and is not a timing result; no physical timing closure is claimed.")
    A("")
    if an:
        A(f"Against every run that has an RTL measurement ({an['runs']} runs: " + ", ".join(f"{s} {v['runs']}" for s, v in an["by_source"].items()) + f"; `results/pe1_5b/analytic.csv`): **{an['inside_bounds']} inside their bounds**, {an['below_lower']} below the lower bound, "
          f"{an['above_upper']} above the upper bound (claimed for {an['upper_claimed']}). RTL cycles over the lower bound: mean {an['rtl_over_lower_bound']['mean']}, largest {an['rtl_over_lower_bound']['max']}; {an['rtl_over_lower_bound']['within_5_percent']} runs within 5 % of it. "
          f"Measured rate over the Roofline: {an['measured_over_roofline']['min']} to {an['measured_over_roofline']['max']} (mean {an['measured_over_roofline']['mean']}; never above 1).")
        A("")
        A(table(["binding roof of the Roofline", "runs"], [[k, v] for k, v in sorted(an["binding_roof"].items(), key=lambda a: -a[1])]))
        A("")
        A(table(["binding term of the lower bound", "runs"], [[k, v] for k, v in sorted(an["lower_binding"].items(), key=lambda a: -a[1])]))
        A("")
    A("## 5. One example on all three layers")
    A("")
    if ex:
        for rid, x in ex["runs"].items():
            a, m, r, c = x["analytical"], x["cycle_model"], x["rtl"], x["comparison"]
            A(f"**`{rid}`**: {x['workload']['what']} (workload `{x['workload']['sha256']}`, configuration `{x['configuration']['digest']}`: L1 {x['configuration']['l1_bytes']} bytes, {x['configuration']['l1_bank_ports']} banks, "
              f"DMA {x['configuration']['dma_in_bytes_per_cycle']} / {x['configuration']['dma_out_bytes_per_cycle']} bytes per cycle, second port: {x['configuration']['second_port']}" + (f", external {x['configuration']['external_bytes_per_cycle']} bytes per cycle" if x['configuration']['external_bytes_per_cycle'] else "") + ").")
            A("")
            A(table(["layer", "evidence", "result"], [
                ["analytical", "ANALYTICAL", f"{a['useful_macs']} useful MACs; roofs (MACs per cycle): " + ", ".join(f"{k} {v}" for k, v in a["roofs_macs_per_cycle"].items()) + f"; Roofline {a['roofline_macs_per_cycle']} (binding: {a['binding_roof']}), i.e. at least {a['roofline_cycles']} cycles; "
                 f"lower bound {a['lower_bound_cycles']} cycles ({', '.join(f'{k} {v}' for k, v in a['lower_terms'].items())}); upper bound {a['upper_bound_cycles']}; bytes: " + ", ".join(f"{k} {v}" for k, v in a["traffic_bytes"].items())],
                ["cycle model", "MODEL", f"{m['total_cycles']} cycles ({m['rate_macs_per_cycle']} MACs per cycle); the matrix waits {m['matrix_wait_cycles']} cycles: " + ", ".join(f"{k} {v}" for k, v in m["wait_by_class"].items())],
                ["RTL", "RTL-SIMULATED", f"{r['total_cycles']} cycles ({r['rate_macs_per_cycle']} MACs per cycle); passed: {r['passed']}; L0 bytes wrong {r['l0_reference_wrong']}, L1 bytes wrong {r['l1_reference_wrong']}"],
                ["comparison", "", f"model error {100 * c['model_error']:.2f} %; lower bound <= RTL: {c['lower_bound_le_rtl']}; RTL <= upper bound: {c['rtl_le_upper_bound']}; measured rate over the Roofline {c['measured_over_roofline']}"]]))
            A("")
            A(f"Projection at an ASSUMED {a['projection']['assumed_frequency_hz'] / 1e9:g} GHz: the Roofline is {a['projection']['roofline_macs_per_second']:.3g} MACs per second. {a['projection']['note']}.")
            A("")
    A("## 6. Bottleneck attribution (AC-54)")
    A("")
    A("A partition WAITS in a cycle when the array could inject its next tile and does not. Every such cycle has exactly one PRIMARY class, from the state of the chain that blocks the next tile; conditions that are also true in that cycle are SECONDARY and counted apart, never added.")
    A("")
    A(table(["primary class", "the next tile is blocked because"], [
        ["operand_arrival", "an operand transfer is on its way but not yet streaming (descriptor, request, lane load, bank latency), or has arrived and the sequencer has not acted yet"], ["link_credit", "an operand transfer is streaming: the width of the DMA-IN link and the lanes"],
        ["bank_conflict", "the transfer or read-out in the chain lost a bank to another access in this cycle"], ["L0_space", "the transfer cannot start: its L0 slot holds a block a tile has not loaded"], ["result_drain", "a read-out that must release the tile's result region is in progress or queued"],
        ["external_availability", "the refill or drain in the chain cannot use the external interface in this cycle (off-interval, or a request latency)"], ["external_bandwidth", "the refill or drain in the chain is moving words at the external interface's width"],
        ["l1_space", "the refill in the chain waits for the region it overwrites: the L1 is full for this plan"], ["refill_policy", "the refill in the chain waits for the plan's own rule (refill-ahead depth, a not-before time)"],
        ["l0_load", "the tile's operands are being loaded from the L0 into the engine's contexts"], ["engine", "an engine context is taken, a change of mode waits for the array to drain, the start-up between acceptance and injection, or the producer tile of a chained operand or of a held result is computing"],
        ["not_released", "the workload releases the tile later (its arrival time)"], ["unattributed", "no rule names the cycle"]]))
    A("")
    if att:
        A(f"Target workloads: every 64 x 64 run with an RTL measurement ({att['target_workloads']} runs; {att['with_zero_wait']} with zero wait cycles, reported as such and outside the ratio). **Largest unattributed fraction: {att['largest_unattributed_fraction']}** "
          f"(threshold 1 %; runs above it: {len(att['above_1_percent'])}). The primary classes sum to the total wait in every run: {att['primary_sum_equals_total']}.")
        A("")
        A(table(["primary class", "share of all wait cycles of the target workloads"], [[k, f"{100 * v:.2f} %"] for k, v in sorted(att["share_by_class"].items(), key=lambda a: -a[1])]))
        A("")
        s = att["sequencer_wait_against_rtl"]
        A(f"What the RTL can say about it: the harness counts the cycles a partition's sequencer stands at the operand gate and at the read-out gate. The model's same two counts against them on {s['runs']} runs, as a fraction of the run's cycles: "
          f"mean absolute difference {100 * s['mean_abs_difference']:.2f} %, P95 {100 * s['p95']:.2f} %, largest {100 * s['max']:.2f} %. The attribution itself is a MODEL result: the RTL has no counter per class.")
        A("")
    A("## 7. Scheduling experiments on the model (XB2 to XB6; set K of the closure, 64 x 64; MODEL)")
    A("")
    A("Centre: L1 of 512 KiB, external interface 256 bytes per cycle steady, static rings, no request latency. Geometric mean over the four workloads of the cycles relative to the centre; a value is a model prediction with the error of docs/58.")
    A("")
    if xb:
        ok = [r for r in xb if r.get("model_cycles")]
        cyc = lambda r: int(r["model_cycles"])
        def ref(r, **match):
            return next(cyc(z) for z in ok if z["experiment"] == r["experiment"] and z["base"] == r["base"] and all(z.get(k) == v for k, v in match.items()))
        b2 = [r for r in ok if r["experiment"] == "XB2"]
        exts = sorted({r["external"] for r in b2})
        A("**XB2, refill-ahead depth** (relative to unlimited, per external interface):")
        A("")
        A(table(["refill-ahead"] + exts, [[p] + [f"{gm([cyc(r) / ref(r, refill_ahead='ahead unlimited', external=e) for r in b2 if r['refill_ahead'] == p and r['external'] == e]):.4f}" for e in exts] for p in ("ahead 1", "ahead 2", "ahead 4", "ahead unlimited")]))
        A("")
        b3 = [r for r in ok if r["experiment"] == "XB3"]
        exts = sorted({r["external"] for r in b3})
        A("**XB3, drain policy** (relative to eager):")
        A("")
        A(table(["drain"] + exts, [[p] + [f"{gm([cyc(r) / ref(r, drain='eager', external=e) for r in b3 if r['drain'] == p and r['external'] == e]):.4f}" for e in exts] for p in ("eager", "lazy 50 %", "lazy 75 %", "batched 2", "batched 4")]))
        A("")
        b4 = [r for r in ok if r["experiment"] == "XB4"]
        exts = sorted({r["external"] for r in b4})
        A("**XB4, one dependency class relaxed** (relative to none relaxed: what a schedule that removed that class entirely could gain at most; a bound, not a design):")
        A("")
        A(table(["relaxed class"] + exts, [[p] + [f"{gm([cyc(r) / ref(r, relaxed_dependency_class='none', external=e) for r in b4 if r['relaxed_dependency_class'] == p and r['external'] == e]):.4f}" for e in exts] for p in ("none", "operand_arrival", "L0_space", "result_drain", "link_credit", "bank_conflict", "external_availability")]))
        A("")
        b5 = [r for r in ok if r["experiment"] == "XB5"]
        A("**XB5, feedback to the scheduler** (an external link with ONE budget for refill and drain words, divided per cycle; relative to separate budgets per direction at the same width). `none`: the directions alternate; `occupancy`: the direction whose stall is nearer; `credits`: a direction "
          "whose L1 channel cannot take words gets nothing. The shared link, the request latency and the feedback rules are MODEL-ONLY: the harness's agent has separate budgets.")
        A("")
        ws = ("256 steady", "128 steady", "64 steady")
        A(table(["feedback"] + list(ws), [[fb] + [f"{gm([cyc(r) / next(cyc(z) for z in b5 if z['base'] == r['base'] and z['external'] == w and z['feedback'].startswith('(')) for r in b5 if r['feedback'] == fb and r['external'].startswith(w)]):.4f}" for w in ws] for fb in ("none", "occupancy", "credits", "both")]))
        A("")
        b6 = [r for r in ok if r["experiment"] == "XB6"]
        c0 = {r["base"]: cyc(r) for r in b6 if r["point"] == "capacity 512 KiB"}
        one = [r for r in b6 if not r["point"].startswith("cross")]
        A("**XB6, the external side, one factor at a time** (relative to the centre):")
        A("")
        A(table(["point", "cycles relative to the centre", "largest of the four workloads"], [[p, f"{gm([cyc(r) / c0[r['base']] for r in one if r['point'] == p]):.4f}", f"{max(cyc(r) / c0[r['base']] for r in one if r['point'] == p):.4f}"] for p in dict.fromkeys(r["point"] for r in one)]))
        A("")
        cr = [r for r in b6 if r["point"].startswith("cross")]
        A("**XB6, the cross** of capacity, external interface, request latency and refill-ahead (the factors the rows above separate), relative to the centre:")
        A("")
        rows = []
        for e in dict.fromkeys(r["external"] for r in cr):
            for lat in ("0", "64", "256"):
                for pa in ("ahead 1", "ahead unlimited"):
                    rows.append([e, lat, pa] + [f"{gm([cyc(r) / c0[r['base']] for r in cr if r['external'] == e and r['request_latency'] == lat and r['refill_ahead'] == pa and r['capacity'] == c]):.4f}" for c in ("512 KiB", "1 MiB", "2 MiB")])
        A(table(["external interface", "request latency", "refill-ahead", "512 KiB", "1 MiB", "2 MiB"], rows))
        A("")
        A(f"Runs: {len(xb)} listed, {len(ok)} run, {sum(1 for r in xb if r.get('error'))} errors, {sum(1 for r in ok if r['finished'] != 'True')} not finished, {sum(1 for r in ok if r['plan_legal'] != 'True')} illegal plans. Every run of every list is in `results/pe1_5b/xb.csv`.")
        A("")
    A("## 8. Entry points and reproduction")
    A("")
    A("```")
    A("python3 tools/pe1_5b.py manifest            # workload sets and run lists (committed before any run of a set)")
    A("python3 tools/pe1_5b.py analytic            # (1) analytical and Roofline analysis of every run with an RTL measurement")
    A("python3 tools/pe1_5b.py run <workload.json> # (2) independent cycle simulation of one workload file")
    A("python3 tools/pe1_5b.py rtl DV|H2           # (3) RTL simulation of a set's run list")
    A("python3 tools/pe1_5b.py cal | validate DV|H2 # (4) model-to-RTL comparison: calibration set, development-validation, final blind")
    A("python3 tools/pe1_5b.py attribution         # (5) bottleneck attribution")
    A("python3 tools/pe1_5b.py sweep XB2 ... XB6   # (6) architecture and policy parameter sweeps")
    A("python3 tools/pe1_5b.py matrix | freeze | rank | example")
    A("python3 tools/pe1_5b_report.py              # this document and docs/58")
    A("make pe1_5b                                 # all of it, in order")
    A("```")
    A("")
    A("The calibration set needs the closure's workload files and reference timelines under `build/` (`python3 tools/pe1_4c_dse.py run ...`, `python3 tools/pe1_4c_model.py wl`); the sets DV, H2 and RV are generated by `tools/pe1_5_wl.py` (the imported generator, unchanged).")
    if ex:
        A("")
        A("Sources at the time of the example run (`results/pe1_5b/example.json`): " + ", ".join(f"`{p}` {h}" for p, h in ex["sources"].items()) + ".")
    return "\n".join(L) + "\n"


def doc58():
    cal, dv, h2, fz, rk, man, sm = J("cal.json"), J("val_DV.json"), J("val_H2.json"), J("freeze.json"), J("rank.json"), J("run_manifest.json"), J("sets_manifest.json")
    L = []; A = L.append
    A("# 58. PE-1.5b: calibration, held-out validation, limitations and uncertainty of the scheduling model")
    A("")
    A("> Status: GENERATED by `tools/pe1_5b_report.py` from `results/pe1_5b/`. Criteria AC-53, AC-53a, AC-53b, AC-55, AC-55a (docs/53) and rows VB1, VB2, VB5, VB8 (docs/52). The statuses below are computed from the results by the rules")
    A("> written beside them; the decision on a criterion is the owner's. Evidence: MODEL against RTL-SIMULATED.")
    A("")
    A("## 1. Method")
    A("")
    A("| set | role | content | what it was used for |")
    A("|---|---|---|---|")
    if cal:
        A(f"| CAL | development and calibration | every RTL record of the PE-1.4 closure's Group E ({cal['runs']} runs with a workload file; its held-out set H included: seen data) | the structure and the constants of the model were developed against it |")
    if sm:
        n = lambda s: sum(1 for v in sm["workloads"].values() if v["set"] == s)
        A(f"| DV | development-validation | {n('DV')} new workloads at 64 x 64 in six families, each on the run list below | may guide development; no constant was fitted to it (section 3) |")
        A(f"| H2 | final blind test | {n('H2')} further workloads, other seeds, the same ranges and run list | evaluated once, after the freeze |")
        A(f"| RV | stage c | {n('RV-cal')} + {n('RV-held')} revisit workloads | docs/59 |")
    A("")
    A("**Population, stated before any result** (`results/pe1_5b/sets_manifest.json`): " + (sm["population"] if sm else "") + ". The workloads with a synthetic vector client are outside the model and are in CAL only (section 5).")
    A("")
    if man:
        A(f"**Run list** (`results/pe1_5b/run_manifest.json`; {len(man['runs']['DV'])} runs per set): every workload on {len(man['closed_configurations'])} configurations of the closed path with the L1 preloaded, and, with the L1 of {man['capacity_l1']['bytes'] // 1024} KiB refilled and drained by the system side, "
          f"on {len(man['capacity_runs'])} combinations of a plan policy and an external interface. A capacity run that cannot be planned is listed as not applicable with its reason.")
        A("")
        A(table(["configuration", "what"], [[c, v["what"]] for c, v in man["closed_configurations"].items()] + [[p, v["what"]] for p, v in man["policies"].items()] + [[x, v["what"]] for x, v in man["external_interfaces"].items()]))
        A("")
    A("**Order of events** (VB8; from the repository's history):")
    A("")
    log = lambda path: subprocess.run(["git", "log", "--reverse", "--format=%h %s", "--", path], cwd=ROOT, capture_output=True, text=True).stdout.strip().splitlines()
    ev = []
    for name, path in (("the sets and run lists hashed and committed", "results/pe1_5b/sets_manifest.json"), ("first RTL results of DV committed", "results/pe1_5b/rtl_DV.csv"), ("the freeze committed", "results/pe1_5b/freeze.json"), ("first RTL results of H2 committed", "results/pe1_5b/rtl_H2.csv")):
        l = log(path)
        ev.append([name, l[0].split()[0] if l else "(not committed yet)"])
    A(table(["event", "first commit"], ev))
    A("")
    A("The error of a run is `model cycles / RTL cycles - 1`. \"Total cycles\" is the harness's: the later of the last tile's completion and the last read-out's completion.")
    A("")
    A("## 2. Calibration set (VB1; no threshold)")
    A("")
    if cal:
        rows = []
        for st, g in cal["by_stage"].items():
            for name, s in g.items():
                rows.append(srow(f"{st}: {name}", s))
        rows.append(srow("**all matrix workloads**", cal["all_matrix"]))
        for a, s in cal["by_scale"].items():
            rows.append(srow(f"matrix workloads at {a}", s))
        A(table(SHEAD, rows))
        A("")
        A("Largest errors on CAL:")
        A("")
        A(table(["run", "RTL cycles", "model cycles", "error (%)", "note"], [[f"`{r['id'][:96]}`", r["rtl"], r["model"], f"{100 * r['error']:.1f}", r["scope"]] for r in cal["largest"][:14]]))
        A("")
        A("For comparison, the trace-driven model of the closure on its own stages (docs/45 section 3.2, unchanged): mean absolute error 2.5 % to 4.6 % per stage with the timeline of a reference RTL run of the same workload as input. The new model has no such input.")
        A("")
    A("## 3. Development-validation set DV")
    A("")
    if dv:
        A(f"{dv['overall']['runs']} runs with an RTL measurement (`results/pe1_5b/val_DV.csv`). What DV changed: see section 6 (development record).")
        A("")
        A(table(SHEAD, [srow("**overall**", dv["overall"])] + [srow(f"kind: {k}", s) for k, s in dv["by_kind"].items()] + [srow(f"family: {k}", s) for k, s in dv["by_family"].items()] + [srow(f"traffic: {k}", s) for k, s in dv["by_traffic_pattern"].items()]))
        A("")
    A("## 4. Final blind set H2 (AC-53: mandatory mean absolute relative error at most 5 %; engineering target 3 %, not mandatory)")
    A("")
    if h2 and fz:
        o = h2["overall"]
        A(f"Frozen at `{fz['written_at_head']}` (`results/pe1_5b/freeze.json`: constants, SHA-256 of {len(fz['files'])} model and tool files, candidate policies, run list); the H2 runs and the evaluation were made after that commit, once, and nothing was changed afterwards (the tool refuses to run H2 if a frozen file differs).")
        A("")
        A(f"**Held-out mean absolute relative error: {o['mean_abs']} %** over {o['runs']} runs. Mandatory threshold 5 %: **{'MET' if o['mean_abs'] <= 5 else 'NOT MET'}**. Engineering target 3 %: {'met' if o['mean_abs'] <= 3 else 'not met'}. "
          f"Median {o['median_abs']} %, P95 {o['p95_abs']} %, maximum {o['max_abs']} %, mean signed {o['mean_signed']} %. Model runs that did not finish: {len(h2['unfinished'])}; runs not predicted: {len(h2['not_predicted'])}.")
        A("")
        A(table(SHEAD, [srow("**overall**", o)] + [srow(f"kind: {k}", s) for k, s in h2["by_kind"].items()] + [srow(f"family: {k}", s) for k, s in h2["by_family"].items()] + [srow(f"traffic: {k}", s) for k, s in h2["by_traffic_pattern"].items()] + [srow("scale: 64x64 (the only scale of H2)", h2["by_scale"]["64x64"])]))
        A("")
        A("By configuration:")
        A("")
        A(table(SHEAD, [srow(k, s) for k, s in h2["by_configuration"].items()]))
        A("")
        A("By workload:")
        A("")
        A(table(SHEAD, [srow(k, s) for k, s in h2["by_workload"].items()]))
        A("")
        if h2["above_10_percent"]:
            A(f"**Runs above 10 % ({len(h2['above_10_percent'])})**, each explained in section 5:")
            A("")
            A(table(["run", "RTL cycles", "model cycles", "error (%)"], [[f"`{r['id']}`", r["rtl"], r["model"], f"{100 * r['error']:.1f}"] for r in h2["above_10_percent"]]))
        else:
            A("**No run of H2 is above 10 %.**")
        A("")
        A("Regions above 15 % (unsuitable for model-only architectural ranking): " + ("; ".join(f"{a} on {b}" for a, b in h2["regions_above_15_percent"]) if h2["regions_above_15_percent"] else "none on H2 (CAL has such regions: section 5)") + ".")
        A("")
        A(f"Analytical bounds on H2: {h2['bounds']['inside']} of {h2['bounds']['runs']} RTL runs inside.")
        A("")
    else:
        A("Not evaluated yet.")
        A("")
    A("## 5. Limitations and uncertainty")
    A("")
    A("<!--LIMITS-->")
    A("")
    A("## 6. Policy ranking, model against RTL (XB7; AC-55, AC-55a)")
    A("")
    if rk:
        A("The eight ranked policies are static plans, so the RTL executes each of them: the ranking of the model is compared with the RTL's on the same plans. Per external interface, on the workloads of the set that every policy can plan; cycles relative to the static policy, geometric mean. "
          "A pair of policies counts as indistinguishable when both differences are inside the model's mean absolute error on those runs.")
        A("")
        for s, r in rk["sets"].items():
            for x, v in r.items():
                A(f"**{s}, {x}** ({v['workloads']} workloads; model error on these runs {v['mean_abs_model_error']} %):")
                A("")
                A(table(["policy", "RTL (relative to static)", "model", "RTL, its best workload (against static)", "RTL, its worst workload"], [[p, d["rtl"], d["model"], f"{100 * v['largest_rtl_gain_over_static'][p]:+.2f} %", f"{100 * v['largest_rtl_loss_over_static'][p]:+.2f} %"] for p, d in v["relative_to_static_geometric_mean"].items()]))
                A("")
                pr = v["pairs"]
                A(f"Order by the model: {', '.join(v['model_order'])}. Order by the RTL: {', '.join(v['rtl_order'])}. Pairs of policies per workload: {pr['total']}; both differences inside the model error: {pr['both_within_model_error']}; same direction: {pr['same_direction']}; **direction differs: {pr['direction_differs']}**.")
                if v["disagreements"]:
                    A("")
                    A(table(["workload", "policy a", "policy b", "model: a against b", "RTL: a against b"], [[d["workload"], d["a"], d["b"], f"{100 * d['model_difference']:+.2f} %", f"{100 * d['rtl_difference']:+.2f} %"] for d in v["disagreements"][:10]]))
                A("")
    A("<!--RANKING-->")
    A("")
    A("## 7. Status of the criteria of stage b, as evidence")
    A("")
    A("<!--STATUS-->")
    return "\n".join(L) + "\n"


def insert(text, name):
    """hand-written sections kept in docs/fragments/<name>.md (analysis that is not a number): inserted at their markers"""
    import re
    def rep(m):
        f = os.path.join(ROOT, "docs", "fragments", f"{name}_{m.group(1).lower()}.md")
        return open(f).read().strip() if os.path.exists(f) else m.group(0)
    return re.sub(r"<!--([A-Z_]+)-->", rep, text)


def main():
    out = {"docs/57_pe1_5b_modelling_framework.md": insert(doc57(), "57"), "docs/58_pe1_5b_calibration_and_validation.md": insert(doc58(), "58")}
    bad = 0
    for p, t in out.items():
        f = os.path.join(ROOT, p)
        if "--check" in sys.argv:
            same = os.path.exists(f) and open(f).read() == t
            print(p + ":", "up to date" if same else "DIFFERS from the results"); bad += not same
        else:
            open(f, "w").write(t); print("wrote", p, len(t.splitlines()), "lines")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
