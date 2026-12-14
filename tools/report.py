#!/usr/bin/env python3
"""Fill the generated sections of the documents from the result files: `make docs`.

A section between  <!-- GEN:name -->  and  <!-- /GEN -->  in docs/*.md, README.md or results/pe0/README.md is replaced by the output of the
generator `name` below. Every number in those sections comes from a file under results/, provenance/, config/ or sim/profiling/; none
is typed. A generator whose input does not exist yet writes "not run yet" rather than a number.
"""
import csv, glob, json, os, re, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import gen_params as GP  # noqa: E402
import yaml  # noqa: E402

PE0 = os.path.join(ROOT, "results", "pe0")
MAN = json.load(open(os.path.join(ROOT, "provenance", "manifest.json")))
NOT_RUN = "_not run yet_"


def J(*p):
    f = os.path.join(PE0, *p)
    return json.load(open(f)) if os.path.exists(f) else None


def C(*p):
    f = os.path.join(PE0, *p)
    return list(csv.DictReader(open(f))) if os.path.exists(f) else None


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(str(x) for x in r) + " |" for r in rows])


def n(x):
    return f"{int(x):,}" if x not in (None, "") else ""


# ---------------------------------------------------------------- provenance and inventory
def source_commit():
    return f"`{MAN['source_commit']}` ({MAN['source_commit_date']}) of {MAN['source_repository']}"


def provenance_table():
    rows = [(f"`{f['source']}`", f"`{f['path']}`", f["class"], f"`{f['sha256'][:12]}`") for f in MAN["files"] if f["class"] != "recorded result"]
    rec = [f for f in MAN["files"] if f["class"] == "recorded result"]
    return table(["aix-arch path", "path here", "class", "SHA-256"], rows) + f"\n\nRecorded results: {len(rec)} files, `results/...` to `results/aix_arch/...`, {sum(f['bytes'] for f in rec) / 1e6:.1f} MB (listed in `provenance/manifest.json`)."


INVENTORY = [  # module, path, implementation status, verification status (evidence in this repository), dependencies, migration decision
    ("mx_cell", "rtl/matrix/mx_cell.v", "validated synthesizable RTL", "RTL-SIMULATED in every engine run (bit-accurate against the reference model); mutation suite of phase 4", "-", "migrated unchanged"),
    ("win2f32", "rtl/matrix/win2f32.v", "validated synthesizable RTL", "RTL-SIMULATED in every engine run", "-", "migrated unchanged"),
    ("mx_engine", "rtl/matrix/mx_engine.v", "validated synthesizable RTL (phase-4 serialized engine)", "RTL-SIMULATED: phase-4 benches tb_mx, tb_pe and their mutants (legacy flow)", "mx_cell, win2f32", "migrated unchanged; not part of matrix_subsystem_top"),
    ("mx_stream", "rtl/matrix/mx_stream.v", "validated synthesizable RTL (partitionable streaming engine, operand contexts, converter)", "RTL-SIMULATED: all suites, both harnesses; mutants of phases 5.1 to 5.2.4c (legacy flow)", "mx_cell, win2f32", "migrated unchanged"),
    ("mx_feed", "rtl/matrix/mx_feed.v", "validated synthesizable RTL (operand feeder)", "RTL-SIMULATED: all suites, both harnesses; mutants of phase 5.2.2", "-", "migrated unchanged"),
    ("l0_bank", "rtl/memory/l0_bank.v", "simulation-only behavioral model of an SRAM bank (written to be replaced by a macro)", "RTL-SIMULATED as a memory model; says nothing about a macro", "-", "migrated unchanged; the SRAM macro boundary"),
    ("l0_banked", "rtl/memory/l0_banked.v", "validated synthesizable RTL (bank interconnect, read and write arbitration)", "RTL-SIMULATED: all suites; tb_l0; mutants of phases 5.2.3 to 5.2.4e.1", "l0_bank, l0_warb", "migrated unchanged"),
    ("l0_warb", "rtl/memory/l0_warb.v", "validated synthesizable RTL (per-bank write arbiter, levels, wait bound)", "FORMALLY-VERIFIED (BMC + k-induction, local properties); RTL-SIMULATED", "-", "migrated unchanged"),
    ("l0_reader", "rtl/memory/l0_reader.v", "validated synthesizable RTL (beat assembly)", "RTL-SIMULATED: all suites; tb_l0", "-", "migrated unchanged"),
    ("l0_wback", "rtl/memory/l0_wback.v", "validated synthesizable RTL (result writeback)", "RTL-SIMULATED: all suites; tb_wb; mutants of phase 5.2.4a", "-", "migrated unchanged"),
    ("l0_dma", "rtl/dma/l0_dma.v", "experimental synthesizable RTL (DMA write side only; no read-out, no L1 side)", "RTL-SIMULATED: all suites; tb_dma; mutants of phase 5.2.4b", "-", "migrated unchanged; not optimized (PE-1)"),
    ("l0_ingress", "rtl/dma/l0_ingress.v", "experimental synthesizable RTL (ingress buffer, flip-flop storage)", "RTL-SIMULATED: link suites; seeded bugs of phase 5.2.4e.1 in both harnesses", "-", "migrated unchanged; not optimized (PE-1)"),
    ("l0_vsyn", "rtl/vector/l0_vsyn.v", "experimental synthesizable RTL: a synthetic memory client. NOT a vector unit", "RTL-SIMULATED: all suites with vector traffic; tb_vs", "l0_reader", "migrated unchanged; a stand-in until PE-5"),
    ("drain_fwd", "rtl/epilogue/drain_fwd.v", "validated synthesizable RTL (result FIFO, fixed epilogue register, forward select)", "RTL-SIMULATED: all suites; tb_fwd and mutants (phase 4)", "-", "migrated unchanged; the forward port is tied off in matrix_subsystem_top"),
    ("sem_engine", "rtl/control/sem_engine.v", "validated synthesizable RTL (semaphore engine)", "FORMALLY-VERIFIED (bounded, restricted inputs); RTL-SIMULATED: tb_sem, tb_pe", "-", "migrated unchanged; not part of matrix_subsystem_top"),
    ("pe_top (phase 4)", "rtl/pe_top.v", "validated synthesizable RTL: mx_engine + drain_fwd + sem_engine + four instruction queues; L0 pads behavioural", "RTL-SIMULATED: tb_pe and mutants (legacy flow)", "mx_engine, drain_fwd, sem_engine", "migrated unchanged; the phase-4 integration, kept apart from the streaming subsystem"),
    ("matrix_subsystem_top", "rtl/matrix_subsystem_top.sv", "experimental synthesizable RTL, NEW here: wiring only", "RTL-SIMULATED: equal to the SV bench's own wiring in every output of every run of the three suites", "mx_feed, mx_stream, l0_*, drain_fwd", "new: the bench's wiring as a module"),
    ("tb_mxs (sequencer, DMA scheduler, link, checker, profiler)", "sim/sv/mx/tb_mxs.sv", "testbench infrastructure (behavioural stand-ins for the PE's control)", "the reference flow of aix-arch", "all subsystem RTL", "migrated unchanged; kept as the reference"),
    ("pe_sim (the same, in C++)", "sim/cpp/pe_sim.cpp", "testbench infrastructure, NEW here", "byte-identical outputs to tb_mxs on every run of the three suites", "matrix_subsystem_top", "new"),
    ("tb_mx, tb_fwd, tb_sem, tb_pe, tb_l0, tb_dma, tb_vs, tb_wb", "sim/sv/*/", "testbench infrastructure (unit benches)", "run by the legacy flow", "the modules they test", "migrated unchanged"),
    ("regression / experiment harness", "tests/regression/aix_arch/*.py", "testbench infrastructure", "re-run here against its own records", "the SV benches, the models", "migrated unchanged; run through legacy/"),
    ("numerics", "model/reference/numerics.py", "analytical or cycle-level model (bit-accurate functional reference)", "FUNCTIONAL-SIMULATED; the RTL equals it on every row of every run", "-", "migrated unchanged"),
    ("sem_model, fsim (machine, rvv)", "model/reference/sem_model.py, model/reference/fsim/", "analytical or cycle-level model (functional references of the phase-4 benches)", "FUNCTIONAL-SIMULATED; the phase-4 RTL equals them in tb_sem and tb_pe (legacy flow)", "numerics", "migrated unchanged"),
    ("p522_model, p521_model, l0c, l0s", "model/cycle/*.py", "analytical or cycle-level model", "CYCLE-SIMULATED; equal to RTL on the compared events of the suites", "numerics", "migrated unchanged"),
    ("L1 memory", "-", "proposed but not implemented", "-", "-", "PE-8"),
    ("DMA engine with an L1 / mesh side, read-out of results", "-", "proposed but not implemented (only the L0 write side exists)", "-", "-", "PE-1"),
    ("General vector unit (RVV-compatible)", "-", "proposed but not implemented (l0_vsyn only imitates its memory traffic)", "-", "-", "PE-5"),
    ("Programmable matrix epilogue", "-", "proposed but not implemented (drain_fwd has a fixed epilogue register; cfg_op is tied to 0)", "-", "-", "PE-4"),
    ("Persistent K-blocking", "-", "proposed but not implemented", "-", "-", "PE-3"),
    ("Tile sequencer / operand context manager in RTL", "-", "proposed but not implemented for the streaming engine (behavioural in both harnesses; pe_top has sequencers for mx_engine only)", "-", "-", "PE-2"),
    ("Command processor, instruction queues for the streaming subsystem", "-", "proposed but not implemented (pe_top has four queues for the phase-4 engine)", "-", "-", "PE-7"),
    ("NoC port / router", "-", "proposed but not implemented in this repository", "-", "-", "PE-10"),
]


def inventory_table():
    old = {f["path"]: f["source"] for f in MAN["files"]}
    rows = []
    for m, p, impl, ver, dep, dec in INVENTORY:
        src = f"`{p}`" + (f" (aix-arch `{old[p]}`)" if p in old else "") if p != "-" else "-"
        rows.append((m, src, impl, ver, dep, dec))
    return table(["Module", "Source path", "Implementation status", "Verification status", "Dependencies", "Migration decision"], rows)


def rtl_sizes():
    rows = []
    for f in sorted(glob.glob(os.path.join(ROOT, "rtl", "**", "*.*v"), recursive=True)):
        rows.append((f"`{os.path.relpath(f, ROOT)}`", len(open(f).read().splitlines())))
    return table(["file", "lines"], rows) + f"\n\nTotal: {sum(r[1] for r in rows):,} lines of RTL."


# ---------------------------------------------------------------- configuration, counters
def config_table():
    cfgs = [GP.load(p) for p in sorted(glob.glob(os.path.join(ROOT, "config", "*.yaml"))) if not p.endswith("schema.yaml")]
    order = ["baseline", "baseline_target", "dev", "pe"]
    cfgs.sort(key=lambda c: order.index(c["name"]) if c["name"] in order else 9)
    rows = [(f"`{k}`", s["doc"], *[c["rtl"][k] for c in cfgs]) for k, s in GP.SCHEMA["rtl"].items()]
    rows.append(("", "**L0 capacity**", *[f"{GP.capacity(c) // 1024} KiB" for c in cfgs]))
    rows.append(("", "**matrix feeder width**", *[f"{2 * (c['rtl']['BW'] or max(c['rtl']['KMAX'], c['rtl']['C']))} B/cycle" for c in cfgs]))
    rows.append(("", "**ingress buffer**", *[(f"{c['rtl']['INGQ'] * c['rtl']['L0WB']} B" if c["rtl"]["INGQ"] else "none (abstract link)") for c in cfgs]))
    return table(["parameter", "meaning"] + [f"`{c['name']}`" for c in cfgs], rows)


def architecture_table():
    a = GP.load(os.path.join(ROOT, "config", "pe.yaml"))["architecture"]
    text = open(os.path.join(ROOT, "config", "pe.yaml")).read()
    rows = []
    for k, v in a.items():
        m = re.search(rf"^\s*{k}:.*?#\s*(.*)$", text, re.M)
        rows.append((f"`{k}`", v, m.group(1) if m else ""))
    return table(["architecture parameter (no RTL)", "value in `config/pe.yaml`", "evidence class and note"], rows)


def counters_table():
    cat = yaml.safe_load(open(os.path.join(ROOT, "sim", "profiling", "counters.yaml")))
    out = []
    for g, title in (("matrix", "Matrix"), ("operand", "Operand supply"), ("memory", "Memory"), ("result", "Result pipeline"), ("vector", "Synthetic vector traffic"), ("control", "Control")):
        out.append(f"**{title}**\n\n" + table(["counter (pattern)", "source", "unit", "definition"], [(f"`{c['pattern']}`", c["source"], c["unit"], c["definition"]) for c in cat if c["group"] == g]))
    return "\n\n".join(out)


# ---------------------------------------------------------------- reproduction
def suites_summary():
    s = J("reproduction", "summary.json")
    if not s or not s["suites"]:
        return NOT_RUN
    what = dict(pe_point="candidate point of config/pe.yaml, 64x64 (new stimulus; no aix-arch record)", baseline="phase-5.2.4e.1 baseline (16x16 and 64x64)", regress="8x8 regression: every client, W0 to W3, link models L1 to L3, chains, stalls", validate="phase-5.2.4e.1 RTL validation suite (target scale and held-out runs included)")
    rows = [(k, what[k], v["runs"], v["hardware_points"], v["target_scale"], v["held_out"], f"{v['sv_bench_equals_record']} of {v['runs']}" if v["sv_bench_equals_record"] is not None else "no record", f"{v['cpp_equals_sv_in_every_output']} of {v['runs']}", v["final_memory_mismatches"], n(v["simulated_cycles"]),
             f"**{v['reproduced']} of {v['runs']}**") for k, v in s["suites"].items()]
    return table(["suite", "content", "runs", "hardware points", "at 64x64", "held out", "SV bench = recorded cycles", "C++ harness = SV bench in every output", "final memory mismatches", "simulated cycles", "reproduced"], rows)


def baseline_table():
    R = C("reproduction", "baseline.csv")
    if not R:
        return NOT_RUN
    old = {r["config_id"]: r for r in csv.DictReader(open(os.path.join(ROOT, "results", "aix_arch", "phase5_2_4e_1", "baseline_reproduction.csv")))}
    rows = [(old[r["config_id"]]["workload"], f"`{r['config_id']}`", old[r["config_id"]]["dma_rate"], n(old[r["config_id"]]["phase_5_2_4e_cycles"]), n(old[r["config_id"]]["model_cycles"]), n(r["recorded_cycles_aix_arch"]), n(r["cycles_sv_bench"]), n(r["cycles_cpp_harness"]),
             "yes" if r["harnesses_identical"] == "1" else "NO", "yes" if r["reproduced"] == "1" else "NO") for r in R]
    return table(["workload", "configuration", "DMA rate B/cycle", "phase 5.2.4e cycles", "cycle model (aix-arch)", "RTL recorded by aix-arch", "SV bench here", "C++ harness here", "harness outputs identical", "reproduced"], rows)


def coverage_table():
    idx = json.load(open(os.path.join(ROOT, "tests", "workloads", "index.json")))["workloads"]
    ex = {e["experiment"]: e for e in (J("experiments.json") or {}).get("experiments", [])}
    rows = []
    for w in idx:
        name = w["file"][:-8]
        e = ex.get(name)
        rows.append((f"`{name}`", ", ".join(w["covers"]), w["array"], w["tiles"], n(w["expected_cycles"]), n(e["cycles"]) if e else NOT_RUN, e["matrix_utilization"] if e else ""))
    return table(["workload (tests/workloads)", "covers", "array", "tiles", "RTL cycles recorded by aix-arch", "C++ harness", "matrix utilization"], rows)


def validation_categories():
    R = C("reproduction", "validate.csv")
    if not R:
        return NOT_RUN
    cats = {}
    for r in R:
        for c in r["categories"].split("|"):
            d = cats.setdefault(c, [0, 0]); d[0] += 1; d[1] += int(r["reproduced"])
    return table(["category of the phase-5.2.4e.1 selection", "runs", "reproduced"], [(k, v[0], v[1]) for k, v in sorted(cats.items())])


def legacy_table():
    L, Rf = J("reproduction", "legacy_flow.json"), J("reproduction", "reference_flow.json") or {}
    if not L:
        return NOT_RUN
    rows = []
    for k, v in L.items():
        d = "; ".join(f"`{f}`: {len(x)} fields, e.g. {x[0]}" for f, x in v["records_with_differences"].items())[:330]
        o = Rf.get(k)
        fresh = "-" if not o else ("identical" if o["identical"] else "DIFFERENT: " + str(list(o["differences_between_original_and_migrated"].items())[:1])[:200]) + f" (original exit {o['exit_code_original']}, {len(o['files_written_by_the_original'])} files)"
        ok = v["exit_code"] == 0 and (v["equivalent"] or (o and o["identical"] and o["exit_code_original"] == 0))
        rows.append((f"`{v['command']}`", v["what"], v["exit_code"], "equal" if not v["records_with_differences"] else d, fresh, (v["last_lines"][-1] if v["last_lines"] else "")[:150], "**equivalent**" if ok else "**NOT equivalent**"))
    return table(["command (unchanged aix-arch harness)", "what", "exit", "against the imported record (host fields ignored)", "against a fresh run of the original repository", "last line of its output", "result"], rows)


def legacy_explained():
    """the steps whose output differs from the imported record: what differs, and what the original repository gives today"""
    L, Rf = J("reproduction", "legacy_flow.json"), J("reproduction", "reference_flow.json") or {}
    if not L:
        return NOT_RUN
    rows = []
    for k, v in L.items():
        for f, x in v["records_with_differences"].items():
            o = Rf.get(k)
            rows.append((f"`{v['command']}`", f"`results/aix_arch/{f}`", len(x), "<br>".join(y[:150] for y in x[:4]), ("the original repository, run now, writes the same file as the migrated flow" if o and o["identical"] else "NOT explained by a run of the original") if o else "original not run"))
    return table(["command", "record", "differing fields (of those compared; at most 12 are listed)", "examples", "finding"], rows) if rows else "No step differs from its imported record."


def comparisons_table():
    s, L = J("reproduction", "summary.json"), J("reproduction", "legacy_flow.json")
    if not s or not s["suites"]:
        return NOT_RUN
    tot = sum(v["runs"] for v in s["suites"].values())
    eq = sum(v["cpp_equals_sv_in_every_output"] for v in s["suites"].values())
    R_ = {k: v for k, v in s["suites"].items() if v["sv_bench_equals_record"] is not None}      # the suites with an aix-arch record
    trec = sum(v["runs"] for v in R_.values())
    rec = sum(v["sv_bench_equals_record"] for v in R_.values())
    rep = sum(v["reproduced"] for v in R_.values())
    mm = sum(v["final_memory_mismatches"] for v in s["suites"].values())
    cn = sorted({c for v in s["suites"].values() for c in v["counters_per_run"]})
    Rf = J("reproduction", "reference_flow.json") or {}
    eqr = [k for k, v in L.items() if v["exit_code"] == 0 and v["equivalent"]] if L else []
    eqo = [k for k, v in L.items() if v["exit_code"] == 0 and not v["equivalent"] and k in Rf and Rf[k]["identical"] and Rf[k]["exit_code_original"] == 0] if L else []
    leg = (f"{len(L)} commands of the unchanged harness: {len(eqr)} write records equal to the imported ones (host fields apart); {len(eqo)} differ from a stale record and equal a fresh run of the original repository; "
           f"{len(L) - len(eqr) - len(eqo)} unexplained") if L else NOT_RUN
    rows = [
        ("Original RTL vs migrated RTL", "bit-exact", f"{len([f for f in MAN['files'] if f['path'].startswith('rtl/')])} RTL files byte-identical to the blobs of the source commit (`tools/migrate.py check <aix-arch>`; SHA-256 in `provenance/manifest.json`)"),
        ("Original SV testbench vs migrated SV testbench", "equivalent results", f"benches byte-identical; {leg}"),
        ("SV testbench vs new C++ harness", "bit-exact", f"{eq} of {tot} runs ({trec} with an aix-arch record, {tot - trec} on the candidate point of `config/pe.yaml`): event file, per-cycle files, transaction files and every counter identical"),
        ("Original vs migrated cycle counts", "exact under equivalent stimulus", f"{rec} of {trec} recorded runs in the SV bench, and {rep} of {trec} in both harnesses, give the cycles aix-arch recorded"),
        ("Performance counters", "exact under identical definitions", f"{' / '.join(map(str, cn))} counters per run compared between the harnesses, all equal in {eq} of {tot} runs"),
        ("Final memory contents", "bit-exact", f"{mm} mismatching L0 words over {tot} runs in either harness (each compares every bank word with the expected image); the C++ dump equals the functional reference model on the committed workloads"),
    ]
    return table(["Comparison", "Required result", "Result"], rows)


def host_speed():
    b = J("benchmark", "host_speed.json")
    if not b:
        return NOT_RUN
    rows = [(f"`{r['workload']}`", r["array"], r["profiling"], n(r["simulated_cycles"]), r["sv_bench_seconds"], r["cpp_harness_seconds"], n(r["sv_bench_cycles_per_second"]), n(r["cpp_harness_cycles_per_second"]), r["speed_ratio_cpp_over_sv"]) for r in b["rows"]]
    h = b["host"]
    return table(["workload", "array", "profiling", "simulated cycles", "SV bench s", "C++ harness s", "SV bench cycles/s", "C++ harness cycles/s", "C++ / SV speed"], rows) + \
        f"\n\nHost: {h['system']}, {h['cpus']} CPUs; {h['verilator']}; {h['compiler']}. {h['measure']}. Measured wall time of this run on this host; not a property of the design."


def synth_table():
    s = J("synthesis", "synth.json")
    if not s:
        return NOT_RUN
    rows = []
    for k, r in s["jobs"].items():
        if "ge_high" not in r:
            rows.append((f"`{k}`", r["what"], *[""] * 9, f"FAILED: {r.get('error')}", "")); continue
        sb = r.get("storage_bits", {})
        ax = r.get("aix_arch")
        cmp_ = "" if not ax else "identical" if ax.get("identical") else ("record not found" if ax.get("error") else "differs: " + ", ".join(f"{a} {b['aix_arch']} / {b['here']}" for a, b in ax["differences"].items()))
        rows.append((f"`{k}`", r["what"], n(r["nand2"]), n(r["inv"]), n(r["ff"]), n(r["other"]), r["depth_nand2"], f"{n(r['ge_low'])} - {n(r['ge_high'])}", f"{n(sb.get('sram', 0))} / {n(sb.get('register_file', 0))}", f"{n(r['ge_low_logic'])} - {n(r['ge_high_logic'])}",
                     f"{n(r.get('input_bits'))} / {n(r.get('output_bits'))}", r["runtime_s"], cmp_))
    return table(["job", "what", "NAND2", "inverters", "flip-flops", "other cells", "NAND2 levels on the longest path", "GE range", "storage bits SRAM / register file", "GE range without storage", "interface bits in / out", "runtime s", "against the aix-arch record"],
                 rows) + f"\n\nTool: {s['tool']}. Method: `{s['method']}`. {s['gate_equivalents']}.\nEvidence class: SYNTHESIZED to generic gates. Not an area, power or timing of any technology."


def formal_table():
    f = J("formal", "formal.json")
    if not f:
        return NOT_RUN
    w, s = f["checks"]["write_arbiter"], f["checks"]["semaphore_engine"]
    rows = [(r["tag"], f"BMC {r['bmc']} to depth {r['bmc_depth']}", f"induction {r['induction']} (k = {r['induction_k']})" if r.get("induction") else "-", "same" if r["same_verdict_as_aix_arch"] else "DIFFERENT") for r in w["results"]]
    rows += [(r["tag"], f"BMC {r['status']} to depth {r['depth']}", "- (no induction)", f"same verdict; aix-arch reached depth {r['aix_arch']['depth']}" if r["same_verdict_as_aix_arch"] else "DIFFERENT") for r in s["results"]]
    return table(["check", "bounded model checking", "inductive proof", "against the aix-arch record"], rows) + \
        f"\n\nTools: {f['tools']['yosys']}; {f['tools']['solver']}.\nWrite arbiter assumptions: {'; '.join(w['assumptions'])}.\nSemaphore engine: {s['input_restriction']}; parameters {s['parameters']}; bounded only."


def property_table():
    sys.path.insert(0, os.path.join(ROOT, "formal"))
    import run as FR
    return table(["property", "module", "how it is established", "status", "limit / assumptions"], [(p["property"], p["module"], p["method"], p["status"], "; ".join(x for x in (p.get("assumptions"), p.get("limit")) if x) or "-") for p in FR.PROPERTIES])


def experiments_table():
    e = J("experiments.json")
    if not e:
        return NOT_RUN
    rows = []
    for x in e["experiments"]:
        s = J(x["experiment"], "summary.json") or {}
        m, mem, rp = s.get("matrix", {}), s.get("memory", {}), s.get("result_pipeline", {})
        rows.append((f"`results/pe0/{x['experiment']}/`", "PASS" if x["passed"] else "FAIL", n(x["cycles"]), n(x["recorded_cycles_aix_arch"]), x["tiles"], n(x["useful_macs"]), x["matrix_utilization"], m.get("tile_latency_cycles", {}).get("mean", ""),
                     n(mem.get("l0_read_bytes")), n(mem.get("l0_write_bytes")), mem.get("dma", {}).get("accepted_bytes_per_cycle", ""), rp.get("result_fifo_level_max", "")))
    return table(["experiment", "result", "cycles", "recorded by aix-arch", "tiles", "useful MACs", "matrix utilization", "mean tile latency (cycles)", "L0 read bytes", "L0 write bytes", "DMA bytes / cycle", "result FIFO max rows"], rows) + \
        "\n\nEvidence class: RTL-SIMULATED (C++ harness). Each directory holds config.yaml, manifest.json, summary.json, counters.json, tile_metrics.csv, events.jsonl.gz, perfetto.json and simulation.log."


def tool_versions():
    m = next((J(d, "manifest.json") for d in sorted(os.listdir(PE0)) if os.path.exists(os.path.join(PE0, d, "manifest.json"))), None) if os.path.isdir(PE0) else None
    s, f = J("synthesis", "synth.json"), J("formal", "formal.json")
    rows = [("Verilator", ">= 5.020 (CI: 5.020; results here: " + (m["tools"]["verilator"] if m else "?") + ")"), ("C++ compiler", "C++17 (results here: " + (m["tools"]["cxx"] if m else "?") + ")"),
            ("CMake", ">= 3.16 (results here: " + (m["tools"]["cmake"] if m else "?") + ")"), ("Python", ">= 3.10 with numpy, pyyaml, pytest (results here: " + (m["tools"]["python"] if m else "?") + ")"),
            ("Yosys", "results here: " + (s["tool"] if s else "?")), ("Yosys-SMTBMC", "the one shipped with that Yosys"), ("Z3", "results here: " + (f["tools"]["solver"] if f else "?"))]
    return table(["tool", "version"], rows)


def cpp_command():
    import pe_run as P
    return "```bash\n" + P.cpp_command(os.path.join(ROOT, "config", "baseline.yaml"), trace=True) + "\n```"


def acceptance_table():
    s, L, e, sy, f, ci = J("reproduction", "summary.json"), J("reproduction", "legacy_flow.json"), J("experiments.json"), J("synthesis", "synth.json"), J("formal", "formal.json"), J("ci_status.json")
    if not (s and s["suites"] and L and e and sy and f):
        return NOT_RUN
    S = s["suites"]
    tot, rep = sum(v["runs"] for v in S.values()), sum(v["reproduced"] for v in S.values())
    Rf = J("reproduction", "reference_flow.json") or {}
    leg_ok = sum(1 for k, v in L.items() if v["exit_code"] == 0 and (v["equivalent"] or (k in Rf and Rf[k]["identical"] and Rf[k]["exit_code_original"] == 0)))
    ex_ok = sum(1 for x in e["experiments"] if x["passed"] and x["cycles"] == x["recorded_cycles_aix_arch"])
    ref = [r for r in sy["jobs"].values() if "aix_arch" in r and "identical" in r["aix_arch"]]
    rtl = [x for x in MAN["files"] if x["path"].startswith("rtl/")]
    ok = lambda c: "**met**" if c else "**NOT met**"
    rec = {k: v for k, v in S.items() if k != "pe_point"}
    rows = [
        (1, "The new private repository exists and is independently buildable", f"`verda-silicon/aix-pe`; CI builds and tests it from a clean checkout: {ci['summary'] if ci else 'CI result not recorded yet'}", ok(bool(ci and ci["success"]))),
        (2, "The exact source commit and migration provenance are documented", f"commit `{MAN['source_commit'][:12]}`; {len(MAN['files'])} files with source path and SHA-256 in `provenance/manifest.json`; docs/01", ok(True)),
        (3, "Existing validated RTL migrated without unexplained behavioral changes", f"{len(rtl)} RTL files byte-identical to the source blobs; {sum(v['reproduced'] for v in rec.values())} of {sum(v['runs'] for v in rec.values())} recorded runs reproduce their cycles", ok(all(v["reproduced"] == v["runs"] for v in rec.values()))),
        (4, "The existing SystemVerilog simulation flow works in the new repository", f"{leg_ok} of {len(L)} commands of the unchanged harness pass and give the recorded results, or the results of the original repository run today (docs/10)", ok(leg_ok == len(L))),
        (5, "A standalone C++ Verilator executable has been built and successfully executed", f"`build/<config>/pe_sim`; {sum(1 for x in e['experiments'] if x['passed'])} of {len(e['experiments'])} kept experiments pass; {tot} suite runs", ok(all(x["passed"] for x in e["experiments"]))),
        (6, "Representative workloads pass differential testing between the old and new harnesses", f"{sum(v['cpp_equals_sv_in_every_output'] for v in S.values())} of {tot} runs identical in every output file and counter", ok(all(v["cpp_equals_sv_in_every_output"] == v["runs"] for v in S.values()))),
        (7, "Required baseline regressions reproduced, or remaining failures documented", "; ".join(f"{k} {v['reproduced']} of {v['runs']}" for k, v in S.items()) + "; no open failure", ok(rep == tot)),
        (8, "Performance counters and raw Perfetto traces generated from actual simulations", f"{ex_ok} of {len(e['experiments'])} experiments under `results/pe0/` with counters.json, tile_metrics.csv, events.jsonl.gz, perfetto.json; catalog of every counter (docs/07)", ok(ex_ok == len(e["experiments"]))),
        (9, "Selected synthesis and formal results reproduced", f"{sum(1 for r in ref if r['aix_arch']['identical'])} of {len(ref)} synthesis records identical; formal verdicts {'equal to' if f['all_as_expected'] else 'DIFFERENT from'} the records (arbiter: BMC + induction; semaphore engine: BMC)", ok(all(r["aix_arch"]["identical"] for r in ref) and f["all_as_expected"])),
        (10, "Hardware configuration is centralized and versioned", "`config/*.yaml` with `config/schema.yaml`; generated definitions for SystemVerilog, C++ and Python; the simulator checks the file it was built from (docs/04)", ok(True)),
        (11, "CI passes its required checks", ci["summary"] if ci else "CI result not recorded yet", ok(bool(ci and ci["success"]))),
        (12, "Known limitations and unimplemented hardware are explicitly documented", "docs/11, docs/02, docs/03", ok(True)),
    ]
    return table(["#", "Criterion", "Evidence", "Status"], rows)


def pe_point_table():
    d = J("reproduction", "pe_point_model.json")
    R = C("reproduction", "pe_point.csv")
    if not d or not R:
        return NOT_RUN
    eq = {r["config_id"]: r for r in R}
    rows = [(f"`{x['config_id']}`", f"`{x['configuration']}`", x["tiles"], "PASS" if x["rtl_passed"] else "FAIL", n(x["rtl_cycles"]), n(eq[x["config_id"]]["cycles_sv_bench"]), "yes" if eq[x["config_id"]]["harnesses_identical"] == "1" else "NO", n(x["cycle_model_cycles"]),
             "yes" if x["tile_completions_equal"] else "NO", x["matrix_utilization_rtl"], x["final_memory_mismatches"], " / ".join(str(v) for v in x["longest_write_wait"][:3]), x["wait_bound_plus_clients"]) for x in d["runs"]]
    return table(["run", "configuration", "tiles", "C++ harness", "cycles C++ harness", "cycles SV bench", "harness outputs identical", "cycle model cycles", "every tile completion equal to the model", "matrix utilization (RTL)",
                  "final memory mismatches", "longest write wait: result / DMA / vector (cycles)", "bound + clients"], rows) + \
        "\n\nEvidence: RTL-SIMULATED (both harnesses), CYCLE-SIMULATED (model columns). New stimulus on a candidate point, not a reproduction: there is no aix-arch record for these runs."


# ---------------------------------------------------------------- PE-1.1 (results/pe1_1)
P11 = os.path.join(ROOT, "results", "pe1_1")


def J11(*p):
    f = os.path.join(P11, *p)
    return json.load(open(f)) if os.path.exists(f) else None


def pe11_baseline():
    b = J11("baseline.json")
    if not b:
        return NOT_RUN
    rows = [("Tag", f"`{b['tag']}` ({b['tag_object']} object) -> `{b['baseline_commit']}`"), ("Source of the imported files", f"{b['source']['repository']} `{b['source']['commit'][:12]}`, {b['source']['imported_files']} files"),
            ("C++ versus SV differential runs (PE-0)", b["pe0_evidence"]["differential_runs_cpp_vs_sv"]), ("Recorded cycle counts reproduced (PE-0)", b["pe0_evidence"]["recorded_cycle_counts_reproduced"]),
            ("Target-scale 64x64 runs (PE-0)", b["pe0_evidence"]["target_scale_runs"]), ("Experiments with raw profiling artifacts (PE-0)", f"{b['pe0_evidence']['experiments_with_raw_artifacts']} under `results/pe0/`"),
            ("PE-0 tools", "; ".join(f"{k}: {v}" for k, v in b["pe0_tools"].items())), ("PE-0 CI", b["pe0_ci"]),
            ("PE-0 evidence (`results/pe0`, `results/aix_arch`) since the tag", "unchanged" if b["pe0_evidence_untouched"] else "CHANGED"), ("Imported RTL and benches since the tag", "unchanged" if b["imported_rtl_untouched"] and b["imported_benches_untouched"] else "CHANGED"),
            ("Configurations that existed at the tag", "unchanged: " + ", ".join(f"`{k}` `{v['sha256_now'][:10]}`" for k, v in b["configuration_hashes"].items() if v["sha256_at_baseline"]) if b["historical_configurations_unchanged"] else "CHANGED"),
            ("Workload hashes", f"{len(b['workload_hashes'])} committed workloads, SHA-256 in `results/pe1_1/baseline.json` and `tests/workloads/index.json`")]
    return table(["Item", "Value"], rows)


def pe11_feeder():
    R = [r for r in (list(csv.DictReader(open(os.path.join(P11, "synthesis_summary.csv")))) if os.path.exists(os.path.join(P11, "synthesis_summary.csv")) else []) if r["job"].startswith("mx_feed")]
    if not R:
        return NOT_RUN
    what = {k: v["what"] for k, v in (J11("synthesis", "synth.json") or {"jobs": {}})["jobs"].items()}
    return table(["job", "configuration", "PE-0 status", "PE-1.1 status", "NAND2", "inverters", "flip-flops", "NAND2 levels", "GE range", "storage bits (register file)", "runtime s"],
                 [(f"`{r['job']}`", what.get(r["job"], ""), r["pe0_status"], r["status"], n(r["nand2"]), n(r["inverters"]), n(r["flip_flops"]), r["depth_nand2"], f"{n(r['ge_low'])} - {n(r['ge_high'])}", n(r["register_file_bits"]), r["runtime_s"]) for r in R])


def pe11_fwd():
    d = J11("stimulus", "tb_fwd_versions.json")
    if not d:
        return NOT_RUN
    V = [(k, v) for k, v in d.items() if isinstance(v, dict) and "verilator" in v]
    V.sort(key=lambda x: x[1]["verilator"])
    if len(V) < 2:
        return "Only one Verilator version was available in this run; the other half is NOT verified.\n\n" + str(d.get("ci_version"))
    ver = lambda v: v["verilator"].split()[1]
    cols = [f"Original {ver(v)}" for _, v in V] + [f"Corrected {ver(v)}" for _, v in V]
    get = lambda f: [f(v["original"]["F4"]) for _, v in V] + [f(v["corrected"]["F4"]) for _, v in V]
    bugs = lambda key: [f"{sum(b[key] for b in v['seeded_bugs'].values())} of {len(v['seeded_bugs'])}" for _, v in V]
    rows = [("Tests passed", *get(lambda x: f"{x['tests']} ({'PASS' if x['passed'] else 'FAIL'})")), ("Errors", *get(lambda x: x["errors"])), ("Processed rows", *get(lambda x: n(x["rows"]))), ("Stall cycles", *get(lambda x: n(x["stall_cycles"]))),
            ("Cycles", *get(lambda x: n(x["cycles"]))), ("Seeded bugs detected", *(bugs("original_detected") + bugs("corrected_detected"))),
            ("Stimulus hash", *(["n/a: drawn by a function with a side effect; differs with the simulator"] * len(V) + [f"`{v['corrected']['F4']['applied_stimulus_hash']}` (stream `{v['stimulus']['stream_sha256'][:12]}`)" for _, v in V]))]
    out = table(["Metric"] + cols, rows)
    dg = [(nm, *[f"{n(v['diagnostic'][nm]['rows'])} / {n(v['diagnostic'][nm]['stall_cycles'])} / {n(v['diagnostic'][nm]['rnd_calls'])}" for _, v in V]) for nm in ("counted", "lrm", "eager", "case_once")]
    lab = dict(counted="tb_fwd.sv unchanged, calls of `rnd()` counted", lrm="`rnd()` calls in `&&` / `?:` operands made explicit, short-circuit as IEEE 1800 says", eager="the same, every operand evaluated", case_once="only the expression of `case (rnd() % 12)` evaluated once, into a variable")
    out += "\n\nDiagnostic copies of the original bench (rows / stall cycles / calls of the random function):\n\n" + table(["variant"] + [f"Verilator {ver(v)}" for _, v in V], [(lab[r[0]], *r[1:]) for r in dg])
    f = d["findings"]
    out += f"\n\nOriginal differs between the versions: {f['original_differs_between_versions']}. Corrected identical between the versions (FIFO of 4 and of 16): {f['corrected_identical_between_versions']}. `case_once` identical between the versions: {f['diagnostics_identical_between_versions'].get('case_once')}."
    return out


SUGGEST = {  # future pipeline boundaries: what the attribution points at. Suggestions, not decisions; nothing was changed.
    "mx_cell": "between the 8x8 multiply and the align shift, or a carry-save accumulator with a final adder outside the cell",
    "win2f32": "between leading-zero count and the normalising shift, and before rounding",
    "mx_stream_8x8": "a register between the converter input select (drain slot) and win2f32, or at the converter output before the result FIFO",
    "matrix_subsystem_8x8": "the same path: engine drain slot -> converter -> result FIFO storage; a registered converter output would end it at the engine boundary",
    "sem_engine": "split the issue decision (claim scan over the queues) from the counter update",
    "l0_banked_b4x64_w3": "a registered slice between write-lane requests and the per-bank arbiters (the grant is combinational from the request)",
    "l0_reader": "between slot selection (head) and the address / request outputs",
    "l0_dma": "between the grant inputs (free-lane count) and the lane address computation",
    "l0_ingress_q16_i4": "none needed at this depth; the read multiplexer of a larger buffer is what PE-1.2 compares",
    "l0_warb_c3_b16": "none needed at this depth per bank; the age comparison grows with clients and age bits",
    "l0_wback_c16": "the region mapping of the row address (base + stride) before the lane outputs",
    "drain_fwd_c16": "the FIFO read multiplexer into the epilogue register",
    "mx_feed_8x8_staged": "none: routing",
    "mx_feed_16x16": "none: routing",
}


def pe11_critpath():
    d = J11("critical_paths.json")
    if not d:
        return NOT_RUN
    rows = []
    for k, v in sorted(d["jobs"].items(), key=lambda x: -(x[1].get("gate_level", {}).get("depth_nand2") or 0)):
        if "error" in v:
            rows.append((f"`{k}`", "ERROR " + v["error"][:60], *[""] * 8)); continue
        g, p = v["gate_level"], (v["paths"][0] if v["paths"] else {})
        st = ", ".join(f"{a} {b}" for a, b in sorted(p.get("depth_by_structure", {}).items(), key=lambda x: -x[1]))
        feat = "; ".join(x for x in (("arithmetic: " + ", ".join(dict.fromkeys(p.get("arithmetic_operators", [])))[:90]) if p.get("arithmetic_operators") else "", ("variable shifts: " + ", ".join(dict.fromkeys(p["variable_shifts"]))[:60]) if p.get("variable_shifts") else "",
                                     ("wide multiplexers: " + ", ".join(dict.fromkeys(p["wide_multiplexers"]))) if p.get("wide_multiplexers") else "", f"multiplexer chain of {p['longest_mux_chain']}" if p.get("longest_mux_chain", 0) >= 4 else "",
                                     ("reductions / compares: " + ", ".join(dict.fromkeys(p["reductions"]))[:60]) if p.get("reductions") else "", f"highest fanout on the path {p['highest_fanout_on_path'][0]}" if p.get("highest_fanout_on_path") else "") if x)
        rows.append((f"`{k}`", g.get("depth_nand2"), f"`{g.get('startpoint')}` -> `{g.get('endpoint')}`", g.get("path_class", ""), p.get("kind", ""), " -> ".join(p.get("modules", [])) + (" (cross-module)" if p.get("cross_module") else ""),
                     f"{p.get('estimated_depth_nand2', '')} ({v.get('estimate_over_measured', '')}x)" + ("" if p.get("is_measured_critical_endpoint") else " *other endpoint*"), st, feat, SUGGEST.get(k, "")))
    return table(["module / subsystem", "measured NAND2 levels (ltp)", "measured longest path: start -> end", "class", "kind", "source modules on the word-level path", "word-level estimate (ratio to measured)",
                  "estimate by structure (NAND2 levels)", "structures on the path", "suggested future boundary (not applied)"], rows) + \
        f"\n\nTool: {d['tool']}. {d['method']}. Evidence: {d['evidence']}."


def pe11_protocol():
    d = J11("protocol", "protocol.json")
    if not d:
        return NOT_RUN
    C = d["configurations"]
    names = list(next(iter(C.values()))["scenarios"])
    rows = []
    for nm in names:
        x = [C[c]["scenarios"][nm] for c in C]
        a = x[0]
        rows.append((f"`{nm}`" + (" (negative test)" if a["negative_test"] else ""), a["what"], *[("PASS" if y["passed"] else "FAIL") + (", logs identical" if y["cpp_and_sv_logs_identical"] else ", LOGS DIFFER") for y in x],
                     f"{a['descriptors_completed']} of {a['descriptors_accepted']}", a["dma_words_committed"], a["max_link_words_per_cycle"], a["hazards"], a["resets"], sum(a["monitor_violations"].values()), f"`{a['stimulus_sha256'][:12]}`"))
    hw = "; ".join(f"`{c}`: {v['hardware']['L0NB']} banks x {v['hardware']['L0WB']} B x {v['hardware']['L0DEPTH']}, link port {v['hardware']['INGNI']} words, ingress {v['hardware']['INGQ']} words, write bound {v['hardware']['L0WBND']}" for c, v in C.items())
    return table(["scenario", "what", *[f"`{c}`" for c in C], "descriptors completed / accepted", "DMA words committed", "most link words in a cycle", "same-address collisions", "resets", "monitor violations", "stimulus SHA-256 (4 banks)"], rows) + \
        f"\n\nHardware points: {hw}. Columns after the verdicts are those of the four-bank run. Evidence: RTL-SIMULATED in both benches; checked by the functional reference."


def pe11_regression():
    s = J11("summary.json")
    if not s or not s["regression"]["suites"]:
        return NOT_RUN
    rows = [(k, v["runs"], f"{v['cycles_unchanged']} of {v['runs']}", f"{v['harnesses_identical']} of {v['runs']}", v["final_memory_mismatches"], n(v["monitor_transfers"]), v["monitor_violations"], v["runs_with_sender_violations"], v["unexplained"]) for k, v in s["regression"]["suites"].items()]
    return table(["suite", "runs", "cycles equal to PE-0 (both harnesses)", "C++ = SV in every output", "final memory mismatches", "transfers seen by the contract monitors", "monitor violations", "runs where the only violation is the historical gated sender (CT4)",
                  "unexplained differences"], rows) + "\n\nPer run: `results/pe1_1/regression.csv` (before = `results/pe0/reproduction/*.csv` at the tag; the stimulus is unchanged). Evidence: RTL-SIMULATED."


def pe11_formal():
    f = J11("formal_summary.json")
    if not f:
        return NOT_RUN
    rows = [(c["check"] + (" (new)" if c["new_in_pe1_1"] else " (PE-0, re-run)"), f"`{c['module']}`", c["property"], f"{c['bmc']} to depth {c['bmc_depth']}", (f"{c['induction']} (k = {c['induction_k']})" if c["induction"] != "-" else "not attempted")) for c in f["checks"]]
    out = table(["check", "module", "property", "bounded model checking", "k-induction"], rows)
    out += "\n\nSeeded bugs (each must make its check fail):\n\n" + table(["check", "seeded bug", "detected"], [(b["check"], b["bug"], "yes" if b["detected"] else "NO") for b in f["seeded_bugs"]])
    out += "\n\nNot verified formally:\n\n" + "\n".join(f"- {x}" for x in f["not_verified"]) + f"\n\nTools: {f['tools']['yosys']}; {f['tools']['solver']}."
    return out


def pe11_synth():
    p = os.path.join(P11, "synthesis_summary.csv")
    if not os.path.exists(p):
        return NOT_RUN
    R = list(csv.DictReader(open(p)))
    return table(["job", "PE-0", "PE-1.1", "NAND2", "inverters", "flip-flops", "NAND2 levels", "GE range", "payload storage bits SRAM / register file", "control flip-flops", "GE without storage", "inferred memory bits", "interface bits in / out", "runtime s", "counts as in PE-0"],
                 [(f"`{r['job']}`", r["pe0_status"][:40], r["status"], n(r["nand2"]), n(r["inverters"]), n(r["flip_flops"]), r["depth_nand2"], f"{n(r['ge_low'])} - {n(r['ge_high'])}", f"{n(r['sram_storage_bits'])} / {n(r['register_file_bits'])}", n(r["control_flip_flops"]),
                   f"{n(r['ge_low_without_storage'])} - {n(r['ge_high_without_storage'])}", n(r["inferred_memory_bits"]), f"{n(r['interface_bits_in'])} / {n(r['interface_bits_out'])}", r["runtime_s"], {"True": "yes", "False": "NO", "": "-"}[r["same_counts_as_pe0"]]) for r in R]) + \
        "\n\nEvidence: SYNTHESIZED to generic gates. Not an area, a power or a timing of any technology. The contract monitors are in no job."


def pe11_experiments():
    e = J11("experiments.json")
    if not e:
        return NOT_RUN
    return table(["experiment", "what", "kind", "result", "cycles", "cycles in PE-0", "DMA descriptors", "monitor violations"],
                 [(f"`results/pe1_1/{x['experiment']}/`", x["what"], x["kind"], "PASS" if x["passed"] else "FAIL", n(x["cycles"]), n(x.get("recorded_cycles_pe0")) if x.get("recorded_cycles_pe0") else "-", x.get("dma_descriptors", ""), str(x["monitor_violations"]) + (f" ({', '.join(x['violating_channels'])}: the historical gated sender, docs/15)" if x.get("violating_channels") else "")) for x in e["experiments"]]) + \
        "\n\nEach directory: manifest.json, config.yaml, summary.json, counters.json, transactions.jsonl.gz, events.jsonl.gz, tile_metrics.csv, perfetto.json, simulation.log; waveform.fst for the reset and dependency scenarios when generated locally (not committed)."


def pe11_acceptance():
    s = J11("summary.json")
    if not s:
        return NOT_RUN
    return table(["#", "Criterion", "Evidence", "Status"], [(a["n"], a["criterion"], a["evidence"], "**met**" if a["met"] else "**NOT met**") for a in s["acceptance"]])


def pe11_channels():
    c = yaml.safe_load(open(os.path.join(ROOT, "spec", "memory_contract.yaml")))
    rows = []
    for ch in c["channels"]:
        sg = ch.get("signals", {})
        rows.append((f"`{ch['name']}`", ch["class"], ch["status"], ch["producer"], ch["consumer"], ", ".join(f"`{v}`" if isinstance(v, str) else ", ".join(f"`{x}`" for x in v) for v in sg.values()) or ", ".join(ch.get("payload", [])),
                     ", ".join(ch.get("stability", []) + ch.get("rules", [])) or ch.get("transfer", ""), ch.get("outstanding", "-"), ch.get("reset", ch.get("doc", "-"))))
    return table(["channel", "class", "status", "producer", "consumer", "signals / payload", "rules", "outstanding", "reset / note"], rows)


def pe11_rules():
    c = yaml.safe_load(open(os.path.join(ROOT, "spec", "memory_contract.yaml")))
    return table(["rule", "statement"], [(k, v) for k, v in c["rules"].items()])


def pe11_descriptor():
    d = yaml.safe_load(open(os.path.join(ROOT, "spec", "dma_descriptor.yaml")))
    out = table(["field", "bits", "status", "RTL port", "meaning"], [(f"`{f['name']}`", f"{f['lsb'] + f['width'] - 1}:{f['lsb']}", f["status"], f"`{f['port']}`" if "port" in f else "-", f["doc"]) for f in d["fields"]])
    out += "\n\nEvents of one descriptor, in order:\n\n" + table(["event", "observable as", "status"], [(f"`{e['name']}`", e["observable"], e["status"]) for e in d["events"]])
    return out


GEN = {k: v for k, v in globals().items() if callable(v) and not k.startswith("_") and k not in ("J", "C", "J11", "table", "n", "main")}
_PE12 = {}


def _pe12(key):
    def f():
        if not _PE12:
            import pe1_2_report as RP
            _PE12.update(RP.sections()[1])
        return _PE12[key]
    return f


GEN.update({"pe12_" + k: _pe12(k) for k in ("acceptance", "pareto", "legal", "legal_runs", "screening", "reduced", "reduced_width", "target", "target_width", "synth64", "synth8", "formal", "bugs", "differential", "protocol", "regression", "traces")})      # PE-1.2: the tables of results/pe1_2/analysis.md


_PE13 = {}


def _pe13(key):
    def f():
        if not _PE13:
            import pe1_3_report as RP
            _PE13.update(RP.sections()[1])
        return _PE13[key]
    return f


GEN.update({"pe13_" + k: _pe13(k) for k in ("acceptance", "pareto", "miter", "unit", "protocol", "scenarios", "rx", "screen_policy", "screen_factors", "screen_capacity", "reduced_hw", "reduced_candidate", "reduced_factors", "target_hw", "target_runs",
                                             "heldout_runs", "synth_engine", "synth_fifo", "synth_arbiter", "synth_interconnect", "synth_integrated", "paths", "formal_miter", "formal_dmao", "formal_rarb", "bugs", "regression", "pe1_2_again", "traces", "findings")})      # PE-1.3: tables of docs/24 to docs/28


_PE14 = {}


def _pe14(key):
    def f():
        if not _PE14:
            import pe1_4_report as RP
            _PE14.update(RP.sections())
        return _PE14[key]
    return f


GEN.update({"pe14_" + k: _pe14(k) for k in ("acceptance", "counts", "findings", "unit_grid", "unit_values", "unit_directed", "bugs", "protocol", "formal_xbar", "formal_rd", "formal_wr", "formal_arb", "formal_top", "model_rtl", "screen_centre",
                                             "screen_factors", "screen_latency", "reduced_hw", "reduced_factors", "target_small_m", "target_proxy", "target_hw", "target_failed", "heldout", "synth_rd", "synth_wr", "synth_xbar", "synth_top",
                                             "synth_arb", "synth_integrated", "audit", "regression", "earlier")})


def _l1port():
    return yaml.safe_load(open(os.path.join(ROOT, "spec", "l1_port.yaml")))


def pe14_channels():
    return table(["channel", "class", "direction", "signals (per port)", "rules of contract version 1", "meaning"], [(f"`{c['name']}`", c["class"], c["direction"], f"`{c['signals']}`", ", ".join(c["rules"]) or "-", c["doc"]) for c in _l1port()["channels"]])


def pe14_parameters():
    return table(["parameter of `l1_top`", "parameter of the subsystem top", "meaning", "runtime limit"], [(f"`{c['name']}`", f"`{c['top']}`", c["doc"], f"`{c['runtime']}`" if c["runtime"] != "-" else "-") for c in _l1port()["parameters"]])


def pe14_obligations():
    d = _l1port()
    out = table(["id", "proposed clause (PE-R0)", "obligation on the L1", "how the RTL meets it", "observed by"], [(c["id"], c["clause"], c["text"] + (" **Difference from the proposal:** " + c["difference_from_the_proposal"] if c.get("difference_from_the_proposal") else ""),
                                                                                                                c["how"], c["observed_by"]) for c in d["obligations"]])
    return out + "\n\nOpen (not decided; what the RTL does today):\n\n" + table(["id", "proposed clause", "subject", "today"], [(c["id"], c["clause"], c["text"], c["today"]) for c in d["open_items"]])


GEN.update(pe14_channels=pe14_channels, pe14_parameters=pe14_parameters, pe14_obligations=pe14_obligations)


def pe13_descriptor():
    d = yaml.safe_load(open(os.path.join(ROOT, "spec", "dma_descriptor_v2.yaml")))
    out = table(["field", "bits", "status", "RTL port (direction 0 | 1)", "meaning"], [(f"`{f['name']}`", f"{f['lsb'] + f['width'] - 1}:{f['lsb']}", f["status"], f"`{f['port']}`" if "port" in f else "-", f["doc"]) for f in d["fields"]])
    out += "\n\nEvents of a read-out descriptor (direction 1), in order:\n\n" + table(["event", "observable as", "status"], [(f"`{e['name']}`", e["observable"], e["status"]) for e in d["events_direction_1"]])
    return out


def pe13_rules():
    d = yaml.safe_load(open(os.path.join(ROOT, "spec", "memory_contract_v2.yaml")))
    return table(["rule", "statement (version 2)"], [(r["id"] + (f" (direction {r['direction']})" if "direction" in r else ""), r["text"]) for r in d["rules"]])


def pe13_channels():
    d = yaml.safe_load(open(os.path.join(ROOT, "spec", "memory_contract_v2.yaml")))
    return table(["channel", "class", "status", "producer", "consumer", "signals", "rules", "outstanding", "reset"],
                 [(f"`{c['name']}`", c["class"], c["status"], c["producer"], c["consumer"], c["signals"], ", ".join(c["rules"]), c["outstanding"], c["reset"]) for c in d["channels"]])


GEN.update(pe13_descriptor=pe13_descriptor, pe13_rules=pe13_rules, pe13_channels=pe13_channels)


def main():
    files = sorted(glob.glob(os.path.join(ROOT, "docs", "*.md"))) + [os.path.join(ROOT, "README.md"), os.path.join(PE0, "README.md")]      # results/pe1_1/analysis.md is written whole by tools/pe1_1.py summary
    changed = 0
    for f in files:
        if not os.path.exists(f):
            continue
        text = open(f).read()

        def rep(m):
            if m.group(1) not in GEN:
                raise KeyError(f"{f}: no generator {m.group(1)}")
            return f"<!-- GEN:{m.group(1)} -->\n{GEN[m.group(1)]()}\n<!-- /GEN -->"
        new = re.sub(r"<!-- GEN:(\w+) -->.*?<!-- /GEN -->", rep, text, flags=re.S)
        if new != text:
            open(f, "w").write(new); changed += 1
    print(f"{len(files)} documents, {changed} updated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
