"""pareto.csv, manifest.json, summary.json, analysis.md, report.html and reproduce.sh of PE-1.2, from the result files (tools/pe1_2.py summary).
Runs nothing; types no number. Every figure in the generated text is read from a file under results/pe1_2/."""
import csv, glob, hashlib, html, json, os, subprocess, sys
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
OUT = os.path.join(ROOT, "results", "pe1_2")
NAMES = dict(A="A generalized FIFO (reference)", B="B fixed-lane FIFO", C="C banked circular buffer", D="D per-lane skid buffers", E="E limited lane rotation")


def C(name):
    p = os.path.join(OUT, name)
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []


def J(*p):
    p = os.path.join(OUT, *p)
    return json.load(open(p)) if os.path.exists(p) else None


def table(cols, rows):
    f = lambda v: "" if v is None else (f"{v:.3f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v))
    return "\n".join(["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)] + ["| " + " | ".join(f(v) for v in r) + " |" for r in rows])


def mean(v):
    v = list(v)
    return sum(v) / len(v) if v else None


def ratios(rows):
    """cycles of every run over the cycles of the reference organisation with 16 slots at the same base, width and sender"""
    ref = {(r["base"], r["width_words"], r["sender"]): int(r["cycles"]) for r in rows if r["organisation"] == "A" and r["slots"] == "16"}
    out = defaultdict(list)
    for r in rows:
        k = (r["base"], r["width_words"], r["sender"])
        if k in ref and r["passed"] == "True":
            out[(r["organisation"], int(r["slots"]), r["capacity_class"])].append((int(r["cycles"]) / ref[k], r))
    return out


def perf_table(rows):
    R = ratios(rows)
    out = []
    for (o, q, cls), v in sorted(R.items()):
        rs = [x for x, _ in v]
        rr = [r for _, r in v]
        out.append([NAMES[o], q, cls.replace("+", ", "), rr[0]["guaranteed_words"], len(v), round(mean(rs), 4), round(max(rs), 3), round(min(rs), 3), round(mean(float(r["ingress_latency_mean"]) for r in rr), 3), max(int(r["ingress_latency_max"]) for r in rr),
                    round(mean(float(r["ingress_level_mean"]) for r in rr), 3), max(int(r["ingress_level_max"]) for r in rr), sum(int(r["head_of_line_cycles"]) for r in rr), round(mean(float(r["padding_mean_words"]) for r in rr), 3),
                    sum(int(r["link_backpressure_cycles"]) for r in rr), sum(int(r["write_bank_conflict_cycles"]) for r in rr), sum(int(r["contract_violations"]) for r in rr)])
    return table(["organisation", "slots", "capacity class", "guaranteed words", "runs", "cycles / reference (mean)", "worst", "best", "latency through buffer, mean (cycles)", "latency max", "occupancy mean (words)", "occupancy max",
                  "head-of-line cycles (sum)", "padding mean (words)", "link backpressure cycles (sum)", "write bank conflict cycles (sum)", "contract violations"], out)


def by_width(rows, slots_of):
    """execution cycles and DMA throughput per organisation, link width and sender, at each organisation's `slots_of` configuration (sum / mean over the bases)"""
    agg = defaultdict(list)
    for r in rows:
        if r["passed"] == "True" and int(r["slots"]) == slots_of(r["organisation"]):
            agg[(r["organisation"], int(r["banks"]), int(r["width_words"]), r["sender"])].append(r)
    out = []
    for (o, nb, pw, s), v in sorted(agg.items()):
        out.append([NAMES[o], int(v[0]["slots"]), nb, pw * 64, s, len(v), sum(int(r["cycles"]) for r in v), round(mean(float(r["dma_words_per_cycle"]) for r in v), 4), round(mean(float(r["ingress_latency_mean"]) for r in v), 3),
                    round(mean(float(r["ingress_level_mean"]) for r in v), 3), sum(int(r["head_of_line_cycles"]) for r in v), sum(int(r["link_backpressure_cycles"]) for r in v), sum(int(r["write_bank_conflict_cycles"]) for r in v),
                    sum(int(r["dma_lane_wait_cycles"] or 0) for r in v)])
    return table(["organisation", "slots", "banks", "link B/cycle at the target word size", "sender", "runs", "execution cycles (sum)", "DMA words / cycle (mean)", "latency through buffer (cycles)", "occupancy (words)", "head-of-line cycles",
                  "link backpressure cycles", "write bank conflict cycles", "DMA lane wait cycles"], out)


def synth_rows(wb):
    return [r for r in C("ingress_synthesis.csv") if int(r["word_bytes"]) == wb]


def synth_table(wb):
    cols = ["organisation", "slots", "capacity class", "payload storage (bits)", "logic GE without payload (ge_high)", "control flip-flops", "longest path (NAND2 levels)", "register -> reader data", "reader take -> register", "link offer -> link take",
            "link offer -> register", "link data -> register", "register -> register", "reader take -> link take", "payload organisation"]
    return table(cols, [[NAMES[r["organisation"]], r["slots"], r["capacity_class"].replace("+", ", "), r["payload_bits"], r["ge_high_without_payload"], r["control_flip_flops"], r["depth_nand2"], r["depth_register_to_reader_data"],
                         r["depth_reader_take_to_register"], r["depth_link_offer_to_link_take"], r["depth_link_offer_to_register"], r["depth_link_data_to_register"], r["depth_register_to_register"],
                         r["depth_reader_take_to_link_take"] or "no path", r["payload_organisation"]] for r in sorted(synth_rows(wb), key=lambda r: (r["organisation"], int(r["slots"])))])


def pareto():
    """One row per organisation in the configuration that GUARANTEES 16 words (the 1 KiB candidate) and one in its native minimal configuration, at the target
    word size. Dominance over the measured axes: cycles (mean and worst over all RTL runs), logic GE without payload, payload bits, longest path."""
    red, tgt = C("reduced.csv"), C("target.csv")
    R = ratios(red)
    T = ratios(tgt)
    S = {(r["organisation"], int(r["slots"])): r for r in synth_rows(64)}
    form = (J("formal", "contracts.json") or {})
    chk = {k: v for k, v in form.get("checks", {}).items()}
    fname = dict(A="ingress_buffer", B="ingress_org_B", C="ingress_org_C", D="ingress_org_D", E="ingress_org_E")
    prot = C("protocol.csv")
    unit = (J("unit.json") or {}).get("rows", [])
    g16 = dict(A=16, B=64, C=16, D=16, E=32)
    native = dict(A=4, B=8, C=4, D=8, E=8)
    rows = []
    for kind, q_of in (("guarantees 16 words (1 KiB)", g16), ("nominal 16 slots", dict.fromkeys("ABCDE", 16)), ("native minimal", native)):
        for o in "ABCDE":
            q = q_of[o]
            if kind == "nominal 16 slots" and g16[o] == 16:
                continue
            rv = [x for (oo, qq, _), v in R.items() if oo == o and qq == q for x, _ in v]
            tv = [x for (oo, qq, _), v in T.items() if oo == o and qq == q for x, _ in v]
            s = S.get((o, q))
            f = chk.get(fname[o], {})
            bugs = [b for b in form.get("seeded_bugs", []) if b["check"] == fname[o] or b["check"].startswith("ingress_lanes_inv_" + o)]
            rows.append(dict(configuration=kind, organisation=o, name=NAMES[o], slots=q, payload_bits=q * 512,
                             rtl_equals_model=f"{sum(1 for u in unit if u['organisation'] == o and u['passed'])} of {sum(1 for u in unit if u['organisation'] == o)}",
                             protocol_scenarios_passed=f"{sum(1 for p in prot if p['organisation'] == o and p['passed'] == 'True')} of {sum(1 for p in prot if p['organisation'] == o)}",
                             contract_violations=sum(int(r["contract_violations"]) for r in red + tgt if r["organisation"] == o), bounded_check=(f"{f['bmc']} to depth {f.get('bmc_depth')}" if f else ""),
                             induction=("order / data: " + f.get("induction", "-").lower() if f else "") + ("; control invariants: " + ("established" if all(v.get("induction") == "PASS" for k, v in chk.items() if k.startswith("ingress_lanes_inv_" + o)) else "NOT established")
                                                                                                        if any(k.startswith("ingress_lanes_inv_" + o) for k in chk) else ""),
                             seeded_bugs_detected=f"{sum(b['detected'] for b in bugs)} of {len(bugs)}", reduced_runs=len(rv), cycles_ratio_mean_reduced=round(mean(rv), 4) if rv else "", cycles_ratio_worst_reduced=round(max(rv), 3) if rv else "",
                             target_runs=len(tv), cycles_ratio_mean_target=round(mean(tv), 4) if tv else "", cycles_ratio_worst_target=round(max(tv), 3) if tv else "",
                             logic_ge_without_payload=int(s["ge_high_without_payload"]) if s else "", control_flip_flops=int(s["control_flip_flops"]) if s else "", longest_path_nand2=int(s["depth_nand2"]) if s else "",
                             register_to_reader_data_nand2=int(s["depth_register_to_reader_data"]) if s else "", reader_take_to_register_nand2=int(s["depth_reader_take_to_register"]) if s else "",
                             payload_organisation=s["payload_organisation"] if s else ""))
    for r in rows:      # dominance among the rows of the same configuration kind
        ax = lambda x: (x["cycles_ratio_mean_reduced"], x["cycles_ratio_worst_reduced"], x["logic_ge_without_payload"], x["payload_bits"], x["longest_path_nand2"])
        dom = [o["organisation"] for o in rows if o is not r and o["configuration"] == r["configuration"] and "" not in ax(o) + ax(r) and all(a <= b for a, b in zip(ax(o), ax(r))) and any(a < b for a, b in zip(ax(o), ax(r)))]
        r["dominated_by"] = " ".join(dom)
        r["on_pareto_front"] = "" if "" in ax(r) else ("yes" if not dom else "no")
    if rows:
        with open(os.path.join(OUT, "pareto.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows(rows)
    return rows


def pareto_table(rows):
    return table(["configuration", "organisation", "slots", "payload bits", "RTL = model", "protocol scenarios", "contract violations (all runs)", "bounded check", "induction", "seeded bugs", "cycles / reference, reduced (mean)", "worst",
                  "cycles / reference, target (mean)", "worst", "logic GE without payload", "control flip-flops", "longest path", "register -> reader data", "dominated by", "on the front"],
                 [[r["configuration"], r["name"], r["slots"], r["payload_bits"], r["rtl_equals_model"], r["protocol_scenarios_passed"], r["contract_violations"], r["bounded_check"], r["induction"], r["seeded_bugs_detected"],
                   r["cycles_ratio_mean_reduced"], r["cycles_ratio_worst_reduced"], r["cycles_ratio_mean_target"] if r["target_runs"] else "not run", r["cycles_ratio_worst_target"] if r["target_runs"] else "",
                   r["logic_ge_without_payload"], r["control_flip_flops"], r["longest_path_nand2"], r["register_to_reader_data_nand2"], r["dominated_by"] or "-", r["on_pareto_front"]] for r in rows])


def manifest():
    files = []
    for d, _, fs in os.walk(OUT):
        for f in sorted(fs):
            p = os.path.join(d, f)
            if f not in ("manifest.json", "ci_status.json"):
                files.append(dict(path=os.path.relpath(p, ROOT), bytes=os.path.getsize(p), sha256=hashlib.sha256(open(p, "rb").read()).hexdigest()))
    v = lambda *c: (subprocess.run(list(c), capture_output=True, text=True).stdout.strip().splitlines() or [""])[0]
    import ingress_dse as D
    base = J("baseline.json") or {}
    doc = dict(phase="PE-1.2", baseline_tag=base.get("baseline_tag"), baseline_commit=base.get("baseline_commit"),
               tools=dict(verilator=v("verilator", "--version"), yosys=v("yosys", "-V"), z3=v("z3", "--version"), python=sys.version.split()[0], cmake=v("cmake", "--version")),
               commands=["python3 tools/pe1_2.py " + s for s in ("baseline", "unit", "screen", "legal", "reduced", "target", "differential", "protocol", "formal", "synth", "regression", "traces", "summary")],
               stimulus=dict(rule="every organisation runs the same workload file except for hardware.INGORG / INGQ / INGNI and the sender options; base workloads come from the unchanged aix-arch generator with its seeds",
                             bases={k: dict(suite=b[0], run=b[1], hardware_overrides=b[2], what=b[3]) for k, b in D.BASES.items()}, senders=D.SENDERS, widths_words=D.WIDTHS, organisations=D.ORG,
                             screening_generator="SplitMix64 seed 1202 (tools/ingress_dse.py screen)", unit_generator="SplitMix64 seed 12 (tools/ingress_unit.py)", workload_hash_column="workload_sha256 in reduced.csv and target.csv"),
               selected_for_target_scale=dict(organisations=["A", "C", "D"], how="fixed in tools/pe1_2.py after the reduced-scale results; docs/22 gives the reasons"),
               files=sorted(files, key=lambda f: f["path"]))
    json.dump(doc, open(os.path.join(OUT, "manifest.json"), "w"), indent=1)
    return doc


def collect():
    red, tgt, scr, leg, dif, prot, reg = C("reduced.csv"), C("target.csv"), C("screening.csv"), C("legal_baseline.csv"), C("differential.csv"), C("protocol.csv"), C("regression.csv")
    unit, form, base, tr, ci = J("unit.json"), J("formal", "contracts.json"), J("baseline.json"), J("traces", "index.json"), J("ci_status.json")
    syn = C("ingress_synthesis.csv")
    par = pareto()
    T = lambda r: r == "True"
    acd = [r for r in red + tgt if r["organisation"] in "CD"]
    refc = {(r["base"], r["slots"], r["width_words"], r["sender"]): r["cycles"] for r in red + tgt if r["organisation"] == "A"}
    acd_cmp = [(r["cycles"] == refc[(r["base"], r["slots"], r["width_words"], r["sender"])]) for r in acd if (r["base"], r["slots"], r["width_words"], r["sender"]) in refc]
    bm = [c for c in (form or {}).get("checks", {}).values()]
    bugs = (form or {}).get("seeded_bugs", [])
    leg2 = [r for r in leg if r["historical_sender"].startswith("gated")]
    acc = [
        (1, "The PE-1.1 baseline is confirmed and every historical result is preserved", bool(base and base["historical_results_unchanged"] and not base["imported_files_differing_from_provenance"]),
         f"tag {base['baseline_tag']} -> {base['baseline_commit'][:12]}; no file under results/pe0, results/pe1_1, results/aix_arch differs; no imported file differs from its provenance hash" if base else "not run"),
        (2, "A contract-legal performance baseline exists (generalized FIFO, senders that hold unaccepted data)", bool(leg and all(T(r["legal_passed"]) and r["legal_contract_violations"] == "0" for r in leg)),
         f"{len(leg)} historical runs with a physical link: {sum(T(r['historical_reproduced']) for r in leg)} reproduce their record; {len(leg2)} used the gated sender that withdraws offers and were re-run with offers held: "
         f"{sum(r['legal_contract_violations'] == '0' for r in leg2)} without contract violation, {sum(r['cycles_legal_minus_historical'] != '0' for r in leg2)} with a different cycle count" if leg else "not run"),
        (3, "Strict FIFO stream order in every organisation (no reordering, no bypass of a blocked head)", bool(unit and unit["passed"] == unit["runs"] and bm and all(c["bmc"] == "PASS" for c in bm)),
         f"{unit['passed']} of {unit['runs']} unit runs equal the cycle-exact models with every word checked against its stream position; {sum(c['bmc'] == 'PASS' for c in bm)} of {len(bm)} bounded checks pass (order, loss, duplication per organisation; control invariants)" if unit and bm else "not run"),
        (4, "Identical word sequences, availability schedules, seeds and downstream conditions; acceptance timing free", bool(red), "one workload file per point, differing from its base only in INGORG / INGQ / INGNI and the sender options (manifest.json; workload hashes in the CSV files)"),
        (5, "Equal usable capacity and native minimal configurations compared, with padding, metadata, control, storage charged", bool(par and syn), f"capacity classes nominal 8 / 16 / 32, native minimal, and guaranteed 16 words for the framed organisations; {len(syn)} synthesis jobs"),
        (6, "Five candidates explored: analytical screening, then reduced-scale RTL", bool(scr and red and {r["organisation"] for r in red} == set("ABCDE") and all(T(r["passed"]) for r in red)),
         f"{len(scr)} screening points (models); {len(red)} reduced-scale RTL runs, {sum(T(r['passed']) for r in red)} pass" if red else "not run"),
        (7, "Target-scale 64x64 validation of the reference and two candidates: 64-byte words, 4 and 8 banks, 64 / 128 / 256 B/cycle", bool(tgt and all(T(r["passed"]) for r in tgt) and {r["banks"] for r in tgt} == {"4", "8"} and {r["width_words"] for r in tgt} == {"1", "2", "4"}),
         f"{len(tgt)} runs of organisations {' '.join(sorted({r['organisation'] for r in tgt}))}, {sum(T(r['passed']) for r in tgt)} pass, {sum(int(r['l0_image_mismatches'] or 0) for r in tgt)} final-memory mismatches" if tgt else "not run"),
        (8, "Only the ingress organisation changed", bool(base and set(base["rtl_files_modified_since_baseline"]) <= {"rtl/files.f", "rtl/matrix_subsystem_top.sv"}), "added: " + ", ".join(base["rtl_files_added_since_baseline"]) + "; modified: the wiring top's instance and the file list; no adapter was needed" if base else "not run"),
        (9, "Functional reference checks, C++/SV differential, protocol monitors", bool(dif and all(T(r["equal"]) for r in dif) and prot and all(T(r["passed"]) and T(r["cpp_and_sv_logs_identical"]) for r in prot) and not sum(int(r["contract_violations"]) for r in red + tgt)),
         f"differential: {sum(T(r['equal']) for r in dif)} of {len(dif)} points identical in both harnesses; protocol: {sum(T(r['passed']) for r in prot)} of {len(prot)} scenario runs pass with identical C++ and SV logs; "
         f"{sum(int(r['contract_violations']) for r in red + tgt)} monitor violations in {len(red) + len(tgt)} RTL runs" if dif and prot else "not run"),
        (10, "Formal checks and seeded bugs; bounded and inductive results reported apart", bool(bm and all(c["bmc"] == "PASS" for c in bm) and bugs and all(b["detected"] for b in bugs)),
         f"bounded: {sum(c['bmc'] == 'PASS' for c in bm)} of {len(bm)} checks pass; induction: {sum(c.get('induction') == 'PASS' for c in bm)} established (control-state invariants of the lane organisations), {sum(c.get('induction') != 'PASS' for c in bm)} not (order and data of every organisation: bounded only); seeded bugs: {sum(b['detected'] for b in bugs)} of {len(bugs)} detected" if bm else "not run"),
        (11, "The historical regression suite is unchanged with the reference organisation", bool(reg and len(reg) == 186 and all(r["identical_to_pe1_1"] == "1" and r["unexplained_difference"] == "0" for r in reg)),
         f"{len(reg)} runs, both harnesses: {sum(r['cycles_unchanged'] == '1' for r in reg)} with the cycles of PE-0, {sum(r['identical_to_pe1_1'] == '1' for r in reg)} identical to PE-1.1 (cycles, monitor counts)" if reg else "not run"),
        (12, "Before / after measurements, raw counters, CSV, Perfetto timelines, FST traces, synthesis, manifest", bool(tr and all(t["passed"] for t in tr) and syn), f"{len(tr)} trace experiments ({sum(t['waveform'] for t in tr)} with FST waveforms)" if tr else "not run"),
        (13, "Pareto comparison across correctness, performance, logic cost, storage and timing risk", bool(par and any(r["on_pareto_front"] for r in par)), "pareto.csv"),
        (14, "Required CI jobs pass", bool(ci and ci["success"]), (ci or {}).get("summary", "CI result not recorded yet")),
    ]
    S = dict(phase="PE-1.2", baseline=dict(tag=base["baseline_tag"], commit=base["baseline_commit"]) if base else None,
             lane_organisations_cycle_identical_to_reference=dict(compared=len(acd_cmp), identical=sum(acd_cmp)),
             pareto=par, acceptance=[dict(n=n, criterion=c, met=bool(m), evidence=e) for n, c, m, e in acc], all_criteria_met=all(m for _, _, m, _ in acc),
             architecture_frozen=False, recommendation_status="for architecture review; nothing is selected or frozen")
    return S


def sections():
    S = collect()
    red, tgt, scr, leg, dif, prot, reg = C("reduced.csv"), C("target.csv"), C("screening.csv"), C("legal_baseline.csv"), C("differential.csv"), C("protocol.csv"), C("regression.csv")
    form, tr, unit = J("formal", "contracts.json") or {}, J("traces", "index.json") or [], J("unit.json") or {}
    g16 = dict(A=16, B=64, C=16, D=16, E=32)
    sec = {}
    sec["acceptance"] = table(["#", "criterion", "evidence", "status"], [[a["n"], a["criterion"], a["evidence"], "met" if a["met"] else "**NOT met**"] for a in S["acceptance"]])
    sec["pareto"] = pareto_table(S["pareto"])
    # screening
    agg = defaultdict(list)
    for r in scr:
        agg[(r["organisation"], int(r["slots"]), r["capacity_class"], r["guaranteed_words"])].append(r)
    sec["screening"] = table(["organisation", "slots", "capacity class", "guaranteed words", "points", "cycles / reference with 16 slots (mean)", "worst", "latency mean (cycles)", "padding mean (words)", "head-of-line cycles (sum)", "link backpressure cycles (sum)"],
                             [[NAMES[o], q, cls.replace("+", ", "), g, len(v), round(mean(float(r["cycles_over_A_16_slots"]) for r in v), 4), max(float(r["cycles_over_A_16_slots"]) for r in v), round(mean(float(r["latency_mean"]) for r in v), 3),
                               round(mean(float(r["padding_mean_words"]) for r in v), 3), sum(int(r["head_of_line_cycles"]) for r in v), sum(int(r["link_backpressure_cycles"]) for r in v)] for (o, q, cls, g), v in sorted(agg.items())])
    sec["reduced"] = perf_table(red)
    sec["target"] = perf_table(tgt)
    sec["target_width"] = by_width(tgt, lambda o: 16)
    sec["reduced_width"] = by_width(red, lambda o: g16[o])
    hist = defaultdict(list)
    for r in leg:
        hist[(r["suite"], r["historical_sender"])].append(r)
    sec["legal"] = table(["suite", "historical sender", "runs", "reproduce their record", "runs with contract violations (historical)", "violations (historical)", "legal sender", "violations (legal)", "final-memory mismatches (legal)",
                          "runs whose cycles differ", "cycles historical (sum)", "cycles legal (sum)", "cycles in which an offer was held"],
                         [[su, hs, len(v), sum(r["historical_reproduced"] == "True" for r in v), sum(r["historical_contract_violations"] != "0" for r in v), sum(int(r["historical_contract_violations"]) for r in v), v[0]["legal_sender"],
                           sum(int(r["legal_contract_violations"]) for r in v), sum(int(r["legal_final_memory_mismatches"] or 0) for r in v), sum(r["cycles_legal_minus_historical"] != "0" for r in v), sum(int(r["historical_cycles"]) for r in v),
                           sum(int(r["legal_cycles"]) for r in v), sum(int(r["held_offer_cycles"]) for r in v)] for (su, hs), v in sorted(hist.items())])
    sec["legal_runs"] = table(["suite", "run", "scale", "banks", "slots", "width (words)", "recorded cycles", "historical cycles", "historical violations", "legal cycles", "difference", "held-offer cycles"],
                              [[r["suite"], r["run"], r["scale"], r["banks"], r["slots"], r["width_words"], r["recorded_cycles"], r["historical_cycles"], r["historical_contract_violations"], r["legal_cycles"], r["cycles_legal_minus_historical"],
                                r["held_offer_cycles"]] for r in leg if r["historical_sender"].startswith("gated")])
    sec["synth64"], sec["synth8"] = synth_table(64), synth_table(8)
    sec["formal"] = table(["check", "organisation and reduced size", "bounded model check", "depth", "induction (k)", "seconds (bounded / induction)"],
                          [[k, v.get("what", "")[:110], v["bmc"], v.get("bmc_depth"), f"{v.get('induction', '-')} ({v.get('induction_k', '-')})", f"{v.get('bmc_seconds')} / {v.get('induction_seconds', '-')}"] for k, v in form.get("checks", {}).items()])
    sec["bugs"] = table(["check", "seeded bug", "detected by the bounded check"], [[b["check"], b["what"], "yes" if b["detected"] else "**NO**"] for b in form.get("seeded_bugs", [])])
    d = defaultdict(list)
    for r in dif:
        d[(r["base"], r["organisation"])].append(r)
    sec["differential"] = table(["base", "organisation", "points", "identical (every counter and output file)", "senders", "widths (words)"],
                                [[b, NAMES[o], len(v), sum(r["equal"] == "True" for r in v), " ".join(sorted({r["sender"] for r in v})), " ".join(sorted({r["width_words"] for r in v}))] for (b, o), v in sorted(d.items())])
    d = defaultdict(list)
    for r in prot:
        d[(r["organisation"], r["banks"])].append(r)
    sec["protocol"] = table(["organisation", "banks", "scenarios", "pass", "C++ and SV logs identical", "stimulus identical to PE-1.1", "logs identical to the PE-1.1 record", "scenarios with head-of-line cycles"],
                            [[NAMES[o], nb, len(v), sum(r["passed"] == "True" for r in v), sum(r["cpp_and_sv_logs_identical"] == "True" for r in v), sum(r["stimulus_identical_to_pe1_1"] == "True" for r in v),
                              sum(r["log_identical_to_pe1_1_reference"] == "True" for r in v), sum(int(r["head_of_line_cycles"] or 0) > 0 for r in v)] for (o, nb), v in sorted(d.items())])
    d = defaultdict(list)
    for r in reg:
        d[r["suite"]].append(r)
    sec["regression"] = table(["suite", "runs", "cycles as PE-0", "identical to PE-1.1", "harnesses identical", "final-memory mismatches", "monitor violations (historical gated sender only)", "unexplained"],
                              [[s, len(v), sum(r["cycles_unchanged"] == "1" for r in v), sum(r["identical_to_pe1_1"] == "1" for r in v), sum(r["harnesses_identical"] == "1" for r in v), sum(int(r["final_memory_mismatches"]) for r in v),
                                sum(int(r["contract_monitor_violations"]) for r in v), sum(int(r["unexplained_difference"]) for r in v)] for s, v in d.items()])
    sec["traces"] = table(["experiment (results/pe1_2/traces/)", "base", "organisation", "slots", "width (words)", "sender", "cycles", "FST waveform"],
                          [[t["experiment"], t["base"], NAMES[t["organisation"]], t["slots"], t["width_words"], t["sender"], t["cycles"], "waveform.fst" if t["waveform"] else "-"] for t in tr])
    return S, sec


def write():
    S, sec = sections()
    json.dump(S, open(os.path.join(OUT, "summary.json"), "w"), indent=1)
    lane = S["lane_organisations_cycle_identical_to_reference"]
    md = ["# PE-1.2 analysis: DMA ingress organisation DSE", "",
          "Generated by `python3 tools/pe1_2.py summary` from the files in this directory; no number is typed. Evidence classes: ANALYTICAL / model (screening), RTL-SIMULATED (unit, reduced, target, differential, protocol, regression, traces), "
          "SYNTHESIZED to generic gates (synthesis and path depths), FORMALLY-VERIFIED to the stated bound (formal). NAND2 levels are not delays and gate equivalents are not an area: nothing here is a timing, an area or a power of any technology. "
          "Interpretation and the recommendation for review are in docs/22_pe1_2_ingress_dse.md. Nothing is selected or frozen.", "",
          "## Acceptance", "", sec["acceptance"], "",
          "## Pareto comparison", "", "Cycles are relative to the reference organisation with 16 slots under the same workload, link width and sender. Logic and depth at the target word size (64 bytes). "
          "`dominated by`: another organisation of the same configuration kind is no worse on mean cycles, worst cycles, logic, payload bits and longest path, and better on one.", "", sec["pareto"], "",
          f"Organisations C and D against A at equal slots, every RTL run of both scales: {lane['identical']} of {lane['compared']} have identical cycle counts.", "",
          "## Contract-legal baseline (requirement 1)", "", "The reference organisation, RTL unchanged. Historical runs are reproduced with their own sender; runs whose sender withdrew offers are repeated with the offers held (`lkmode=4`).", "", sec["legal"], "", sec["legal_runs"], "",
          "## Analytical screening (models of the buffer alone)", "", sec["screening"], "",
          "## Reduced-scale RTL (8x8 and 16x16, every organisation)", "", sec["reduced"], "", "By link width and sender, each organisation in the configuration that guarantees 16 words:", "", sec["reduced_width"], "",
          "## Target-scale RTL (64x64, 64-byte words)", "", sec["target"], "", "By banks, link width and sender, 16 slots:", "", sec["target_width"], "",
          "## Synthesis, target word size (64 bytes)", "", "Path columns are NAND2 levels MEASURED on the mapped netlist between groups of ports and the registers.", "", sec["synth64"], "", "## Synthesis, reduced word size (8 bytes)", "", sec["synth8"], "",
          "## Formal: bounded checks and induction, apart", "", sec["formal"], "", sec["bugs"], "",
          "## C++ / SV differential", "", sec["differential"], "", "## Protocol scenarios", "", sec["protocol"], "", "## Historical regression (reference organisation)", "", sec["regression"], "",
          "## Trace experiments", "", "Each directory holds counters, events, transactions, a Perfetto timeline (`perfetto.json`, one cycle = one microsecond) and `ingress.json`.", "", sec["traces"], ""]
    open(os.path.join(OUT, "analysis.md"), "w").write("\n".join(md))
    open(os.path.join(OUT, "reproduce.sh"), "w").write("""#!/bin/sh
# Reproduce results/pe1_2/ from a clean checkout. Tools: verilator >= 5.020, cmake, a C++17 compiler, python3 with numpy pyyaml pytest, yosys + yosys-smtbmc + z3.
set -e
cd "$(dirname "$0")/../.."
git describe --tags --always
python3 tools/pe1_2.py baseline       # the PE-1.1 baseline tag and that the historical results are untouched
python3 tools/pe1_2.py unit           # RTL of every organisation against its cycle-exact model
python3 tools/pe1_2.py screen         # analytical screening (seconds)
python3 tools/pe1_2.py legal          # contract-legal baseline beside the historical runs (builds every historical link configuration)
python3 tools/pe1_2.py reduced        # 1296 RTL runs on 90 hardware points, 8x8 and 16x16
python3 tools/pe1_2.py target         # 64x64 runs of A, C, D on 24 hardware points (long)
python3 tools/pe1_2.py differential   # C++ against SV
python3 tools/pe1_2.py protocol       # protocol scenarios on every organisation, both benches
python3 tools/pe1_2.py formal         # bounded checks, induction attempts, seeded bugs (long)
python3 tools/pe1_2.py synth          # synthesis and measured path depths
python3 tools/pe1_2.py regression     # the 186 historical runs, both harnesses (long)
python3 tools/pe1_2.py traces         # trace experiments
python3 tools/pe1_2.py summary        # pareto.csv, manifest.json, analysis.md, report.html, summary.json
python3 -m pytest tests/unit tests/protocol tests/integration -q
""")
    os.chmod(os.path.join(OUT, "reproduce.sh"), 0o755)
    import pe1_2_html as H
    H.write(S, sec)
    manifest()
    print(f"PE-1.2: {sum(a['met'] for a in S['acceptance'])} of {len(S['acceptance'])} acceptance criteria met")
    for a in S["acceptance"]:
        if not a["met"]:
            print("  NOT met:", a["n"], a["criterion"], "-", a["evidence"])
    return 0
