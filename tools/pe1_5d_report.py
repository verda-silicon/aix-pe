#!/usr/bin/env python3
"""docs/67_pe1_5d_implementation_and_verification.md, generated from results/pe1_5d/ (PE-1.5 stage d; docs/65).

    python3 tools/pe1_5d_report.py [--check]

Every number is read from a result file; hand-written analysis is kept in docs/fragments/67_*.md and inserted at its marker.
"""
import csv, json, math, os, re, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RES = os.path.join(ROOT, "results", "pe1_5d")
esc = lambda s: str(s).replace("|", "\\|").replace("\n", " ")
J = lambda *n: json.load(open(os.path.join(RES, *n))) if os.path.exists(os.path.join(RES, *n)) else None
gm = lambda v: math.exp(sum(math.log(a) for a in v) / len(v)) if v else float("nan")
pct = lambda x: f"{(x - 1) * 100:+.2f} %"
FORMAL_GROUPS = [("cfg", "validated configuration (M1)"), ("pathcfg", "the composed DMA-OUT path of stage a with M1, assumption E1 removed (C4 / FF8)"), ("own", "the region table"), ("ownl1", "the region table composed with the two-port L1, at the banks"),
                 ("guardb", "the read-out guard, variant B"), ("engb", "the read-out engine, variant B"), ("dmain", "the DMA-IN controller"), ("ownpath", "the composed DMA-OUT path under ownership"), ("bugs", "seeded bugs")]


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(esc(c) for c in r) + " |" for r in rows])


def perf_tables(P):
    by = {r["id"]: r for r in P}
    cyc = lambda i: int(by[i]["cycles"]) if i in by and by[i].get("run") == "run" and by[i]["cycles"] else None
    eid = lambda e: e.replace(" ", "").replace(",", "")
    out = {}
    # ---- enabled against disabled on the same plan
    rows = []
    groups = sorted({(r["part"], r["external"], int(r["entries"]), r["plan"]) for r in P if r["entries"]}, key=lambda k: (k[0], k[2], k[1]))
    for part, ext, ent, plan in groups:
        bases = sorted({r["base"] for r in P if (r["part"], r["external"], r["entries"], r["plan"]) == (part, ext, str(ent), plan)})
        pre = lambda b: f"{part}__{b}__{eid(ext)}__{ent}{'c' if 'weight-cache' in plan else ''}__"
        row = [part, plan, ent, ext, len(bases)]
        for m in ("cfgv", "own", "own_byp"):
            v = [cyc(pre(b) + m) / cyc(pre(b) + "off") for b in bases if cyc(pre(b) + m) and cyc(pre(b) + "off")]
            d = [cyc(pre(b) + m) - cyc(pre(b) + "off") for b in bases if cyc(pre(b) + m) and cyc(pre(b) + "off")]
            row.append(f"{pct(gm(v))} (worst {pct(max(v))}; {min(d):+d} to {max(d):+d} cycles)" if v else "not listed")
        rows.append(row)
    out["onoff"] = table(["part", "plan", "table entries", "external interface", "workloads", "validated configuration alone", "ownership", "ownership, engine bypass"], rows)
    # ---- the arena plan against static block-level scheduling (mechanisms off), and the model beside the RTL
    rows = []
    for ext in sorted({r["external"] for r in P if r["part"] == "A"}):
        bases = sorted({r["base"] for r in P if r["part"] == "A"})
        for b in bases:
            s_, a_, o_ = cyc(f"A__{b}__{eid(ext)}__static__off"), cyc(f"A__{b}__{eid(ext)}__8__off"), cyc(f"A__{b}__{eid(ext)}__8__own")
            rows.append([b, ext, s_, a_, pct(a_ / s_), o_, pct(o_ / a_), pct(o_ / s_)])
        v = [cyc(f"A__{b}__{eid(ext)}__8__off") / cyc(f"A__{b}__{eid(ext)}__static__off") for b in bases]
        w = [cyc(f"A__{b}__{eid(ext)}__8__own") / cyc(f"A__{b}__{eid(ext)}__static__off") for b in bases]
        rows.append([f"**geometric mean of {len(bases)}**", ext, "", "", f"**{pct(gm(v))}**", "", "", f"**{pct(gm(w))}**"])
    out["static"] = table(["workload", "external interface", "static block-level plan (cycles)", "arena plan, mechanisms off", "arena planning against static", "arena plan, ownership on", "ownership against off", "ownership and arenas against static"], rows)
    # ---- where the cycles of the mechanism go (counters of the harness; sums over the runs of a group)
    rows = []
    for part, ext, ent, plan in groups:
        R = [r for r in P if (r["part"], r["external"], r["entries"], r["plan"]) == (part, ext, str(ent), plan) and r["mode"] == "own"]
        if not R:
            continue
        s = lambda k: sum(int(r[k] or 0) for r in R)
        gens = s("own_regions")
        rows.append([part, ent, ext, len(R), gens, s("own_control_operations"), s("own_acquire_retries"), f"{s('own_acquire_latency_cycles') / max(1, gens):.2f}", f"{s('own_retiring_entry_cycles') / max(1, gens):.2f}", s("own_refill_wait_acquire_cycles"),
                     s("own_dma_in_wait_seal_cycles"), s("own_drain_wait_seal_cycles"), s("own_read_out_wait_acquire_cycles"), s("own_read_out_wait_authorization_cycles"), s("own_control_wait_cycles"), max(int(r["own_entries_used_max"] or 0) for r in R)])
    out["where"] = table(["part", "entries", "external interface", "runs", "arena generations", "control operations", "ACQUIRE retries (entry still retiring)", "cycles from wanting to having an arena, per generation", "RETIRING cycles per generation",
                          "refill waits for ACQUIRE (cycles)", "transfer waits for SEAL", "drain waits for SEAL", "read-out waits for ACQUIRE", "read-out waits for authorization with the engine idle", "control channel busy", "entries in use, most"], rows)
    mo = [abs(int(r["model_cycles"]) / int(r["cycles"]) - 1) for r in P if r.get("model_cycles") and r.get("cycles") and r["entries"]]
    out["model"] = (len(mo), sum(mo) / len(mo), max(mo))
    return out


def build():
    unit, off, syn, prot, sb, man = J("own_unit.json"), J("off.json"), J("synthesis.json"), J("protocol", "protocol.json"), J("protocol", "seeded_bugs.json"), J("run_manifest.json")
    P = list(csv.DictReader(open(os.path.join(RES, "perf.csv")))) if os.path.exists(os.path.join(RES, "perf.csv")) else []
    F = {g: J("formal", g + ".json") for g, _ in FORMAL_GROUPS}
    led = [json.loads(l) for l in open(os.path.join(RES, "formal", "ledger.jsonl")) if l.strip()] if os.path.exists(os.path.join(RES, "formal", "ledger.jsonl")) else []
    L = []; A = L.append
    A("# 67. PE-1.5 stage d: validated configuration and region ownership in RTL. Implementation, verification, cost and performance")
    A("")
    A("Generated by `tools/pe1_5d_report.py` from `results/pe1_5d/`; the analysis between the tables is in `docs/fragments/67_*.md`. Authorization: docs/65. Contract: docs/60 revision 3 and "
      "`spec/pe1_5/ownership_contract_v1_proposed.yaml`. Preflight: docs/66. Acceptance matrix, risks and the stage-e plan: docs/68.")
    A("")
    A("<!-- FRAGMENT STATUS -->")
    A("")
    A("## 1. What was built")
    A("")
    A("<!-- FRAGMENT BUILT -->")
    A("")
    A("## 2. Finding F-1: resolution and verification (step D2)")
    A("")
    A("<!-- FRAGMENT F1 -->")
    A("")
    for g in ("cfg", "pathcfg"):
        A(formal_table(F, g)); A("")
    A("## 3. The reference checker (XD1, row VD1)")
    A("")
    if unit:
        cov = unit["coverage"]
        A(f"`tools/own_unit.py`: `rtl/l1/l1_own.v` in Verilator against `model/reference/own_contract.py` (written from the contract at step D1, before the RTL), compared in EVERY cycle: the code of every request, which control "
          f"operation is served and its answer, and the state and generation of every entry. Regions 2, 4, 8, 16 x ports 1, 2, 4 x 20 seeds: **{unit['passed']} of {unit['runs']} runs agree in every cycle** "
          f"({unit['cycles']:,} cycles, {unit['requests']:,} requests of which {unit['requests_refused']:,} refused, {unit['control_operations']:,} control operations). Evidence: RTL-SIMULATED.")
        A("")
        A(table(["what was exercised", "times"], [[k.replace("_", " "), f"{v:,}"] for k, v in cov.items()]))
        A("")
    A("<!-- FRAGMENT CHECKER -->")
    A("")
    A("## 4. Protocol scenarios in two harnesses (XD2, row VD2) and seeded bugs in simulation (XD5)")
    A("")
    if prot:
        A(f"`tools/pe1_5d_protocol.py`: {prot['runs']} runs ({len(prot['points'])} hardware points x {len({r['scenario'] for r in prot['rows']})} scenarios), **{prot['passed']} pass**; the C++ driver and the SystemVerilog bench give byte-identical "
          f"logs in {sum(1 for r in prot['rows'] if r['cpp_equals_sv'])}; {sum(len(r['expectations']) for r in prot['rows'])} expectations written from the contract, {sum(len(r['failed']) for r in prot['rows'])} not met. "
          f"Outcomes: OK {sum(r['outcomes_ok'] for r in prot['rows'])}, ABORTED {sum(r['outcomes_aborted'] for r in prot['rows'])}, DENIED {sum(r['outcomes_denied'] for r in prot['rows'])}.")
        A("")
        A("Hardware points: " + "; ".join(f"`{k}` ({', '.join(f'{a} = {v[a]}' for a in ('L1OWNR', 'L1OWNGW', 'L1TP', 'L1RLAT', 'DOBYP', 'DIOQ') if a in v)})" for k, v in prot["points"].items()) + ".")
        A("")
        first = next(iter(prot["points"]))
        A(table(["scenario", "rows and clauses", "what it shows", "expectations met", "expected alias"], [[f"`{r['scenario']}`", r["rows"], r["what"], f"{sum(1 for e in r['expectations'] if e['holds'])} of {len(r['expectations'])}", "yes" if r["shows_an_expected_alias"] else ""]
                                                                                                    for r in prot["rows"] if r["point"] == first]))
        A("")
    if sb:
        A(f"**Seeded bugs in simulation** (`tools/pe1_5d_protocol.py bugs`): each change is built into the C++ bench; the scenario that is its directed test must fail. **{sb['detected']} of {sb['bugs']} detected.**")
        A("")
        A(table(["seeded bug", "file", "directed scenario", "detected by it", "scenarios that fail"], [[r["what"], f"`{r['file']}`", f"`{r['directed_scenario']}`", "yes" if r["detected_by_the_directed_scenario"] else "NO", len(r["scenarios_that_fail"])] for r in sb["rows"]]))
        A("")
    A("<!-- FRAGMENT SCENARIOS -->")
    A("")
    A("## 5. Formal results (FD1 to FD21; docs/61 section 4)")
    A("")
    rows_all = [r for g, _ in FORMAL_GROUPS if F[g] for r in F[g]["rows"]]
    cls = {}
    for r in rows_all:
        k = r["result_class"].split(" (")[0]
        cls[k] = cls.get(k, 0) + 1
    rec = [e for e in led if not e.get("dev")]; dev = [e for e in led if e.get("dev")]
    A(f"`formal/pe1_5d.py` (the driver of stage a), checks `formal/pe1_5d/checks.py`. **{len(rows_all)} checks recorded, {sum(1 for r in rows_all if r['as_planned'])} as planned.** By class, never merged: " + "; ".join(f"{k} {v}" for k, v in sorted(cls.items())) + ".")
    A("")
    A(f"Budget: 3,600 s per solver check, 24 h for the stage. Solver time of the recorded runs: {sum(e['seconds'] for e in rec) / 3600:.2f} h in {len(rec)} invocations; of the development runs (every one is in the ledger): "
      f"{sum(e['seconds'] for e in dev) / 3600:.2f} h in {len(dev)} invocations; together {sum(e['seconds'] for e in led) / 3600:.2f} h of the 24 h. Longest single invocation: {max((e['seconds'] for e in led), default=0):.0f} s. "
      f"Timeouts: {sum(1 for e in led if e['result'] == 'TIMEOUT')}.")
    A("")
    A("<!-- FRAGMENT FORMAL -->")
    A("")
    for g, _ in FORMAL_GROUPS:
        if g not in ("cfg", "pathcfg", "bugs"):
            A(formal_table(F, g)); A("")
    if F["bugs"]:
        A(f"**Seeded bugs, formally** ({len(F['bugs']['rows'])}): every one expects a counterexample from reset.")
        A("")
        A(table(["rows", "seeded bug", "result", "refuted in step", "changed file"], [[r["row"], r["what"].split(": ", 1)[1] if ": " in r["what"] else r["what"], r["result_class"], r.get("failed_in_step", ""), "; ".join(f"`{c['file']}`" for c in r["changed_text"])] for r in F["bugs"]["rows"]]))
        A("")
    A("## 6. The mechanisms off (XD3, FD11)")
    A("")
    if off:
        A("`tools/pe1_5d.py off`: every RTL run of the validation sets DV and H2 of stage b, run again on the stage-d RTL with every stage-d parameter at its default, compared field by field (pass, total cycles, waits, reference "
          "mismatches, monitor violations, L1 statistics, workload and configuration digests) with the records of stage b, which were produced on the RTL of the tag `pe1_4-closure`.")
        A("")
        A(table(["set", "listed", "run on the RTL", "records identical"], [[s, v["listed"], v["run"], v["identical_records"]] for s, v in off["sets"].items()]))
        A("")
        A(f"Differences: **{len(off['differences'])}**. Runs repeated alone after a harness failure (not a result): {len(off.get('runs_repeated_alone_after_a_harness_failure', []))}.")
        A("")
    A("<!-- FRAGMENT OFF -->")
    A("")
    A("## 7. Cost (XD4): flip-flops, logic, depth")
    A("")
    if syn:
        A(f"`synth/pe1_5d.py`, {syn['jobs']} jobs. {syn['evidence']}. Tool: {syn['tool']}. Capacity 2 MiB of 64-byte words (15 address bits), generation width 4, limits of 4 outstanding requests.")
        A("")
        by = {r["name"]: r for r in syn["rows"]}
        A("**The region table alone** (`rtl/l1/l1_own.v`):")
        A("")
        A(table(["entries", "ports", "flip-flops", "flip-flops per entry", "logic (NAND2 equivalents)", "depth (NAND2 levels)", "request to its answer", "control operation to its answer", "to registers"],
                [[r["parameters"]["R"], r["parameters"]["NP"], r["flip_flops"], f"{r['flip_flops'] / r['parameters']['R']:.0f}", f"{r['logic_nand2_equivalents']:,}", r["depth_nand2_levels"], r["depth_by_path"].get("request -> request_answer"),
                  r["depth_by_path"].get("control -> control_answer"), max(v for k, v in r["depth_by_path"].items() if k.endswith("registers"))] for r in syn["rows"] if r["group"] == "table"]))
        A("")
        A("**The acceptance logic of a two-port L1** (`synth/tops/l1_port_own.v`: the front and the port guards; no channels, no banks), the mechanisms off and on:")
        A("")
        o = by["port_off"]
        A(table(["configuration", "flip-flops", "added", "logic (NAND2 equivalents)", "added", "request to the channel's valid and the refusal (THE acceptance path)", "request to registers", "registers to registers", "control operation to its answer"],
                [[r["what"], r["flip_flops"], r["flip_flops"] - o["flip_flops"], f"{r['logic_nand2_equivalents']:,}", f"{r['logic_nand2_equivalents'] - o['logic_nand2_equivalents']:,}", r["depth_by_path"].get("request -> request_answer"),
                  r["depth_by_path"].get("request -> registers"), r["depth_by_path"].get("registers -> registers"), r["depth_by_path"].get("control -> control_answer", "")] for r in syn["rows"] if r["group"] == "port"]))
        A("")
        A("**The PE's controllers:**")
        A("")
        A(table(["module", "flip-flops", "logic (NAND2 equivalents)", "depth (NAND2 levels)"], [[r["what"], f"{r['flip_flops']:,}", f"{r['logic_nand2_equivalents']:,}", r["depth_nand2_levels"]] for r in syn["rows"] if r["group"] == "pe"]))
        A("")
    A("<!-- FRAGMENT COST -->")
    A("")
    A("## 8. Performance on the RTL (XD6): the mechanisms on against off, and arenas against static scheduling")
    A("")
    if P and man:
        t = perf_tables(P)
        ran = [r for r in P if r.get("run") == "run"]
        A(f"`tools/pe1_5d.py perf`: the list `results/pe1_5d/run_manifest.json` was committed before its runs ({man['runs']} runs, the cap of 100 at 64 x 64; part H was added, labelled, before it ran). **{len(ran)} run, "
          f"{sum(1 for r in ran if r['passed'] == 'True')} pass** (every L0 and L1 reference check, every protocol monitor, every drained byte). Capacity {man['capacity']}; 64 x 64. Evidence: RTL-SIMULATED.")
        A("")
        A("**8.1 The mechanism on against off, the same plan and hardware** (geometric mean of the ratio of total cycles; in brackets the worst workload and the range of the difference in cycles):")
        A("")
        A(t["onoff"]); A("")
        A("**8.2 The arena plan against static block-level scheduling** (part A; the static plan is the performance reference and is not changed):")
        A("")
        A(t["static"]); A("")
        A("**8.3 Region control: what it does and what waits for it** (counters of the harness, ownership on; sums over the runs of a group):")
        A("")
        A(t["where"]); A("")
        n, me, mx = t["model"]
        A(f"**8.4 The scheduling model beside the RTL on arena plans** (mechanisms off; the model has no ownership mechanism): {n} runs, mean absolute error {me * 100:.2f} %, largest {mx * 100:.2f} %. "
          "These are the first arena plans executed on the RTL (docs/64 was model only).")
        A("")
    A("<!-- FRAGMENT PERFORMANCE -->")
    A("")
    A("## 9. Findings, open points and limits")
    A("")
    A("<!-- FRAGMENT FINDINGS -->")
    A("")
    A("## 10. Reproduction")
    A("")
    A("<!-- FRAGMENT REPRODUCTION -->")
    A("")
    txt = "\n".join(L)

    def frag(m):
        f = os.path.join(ROOT, "docs", "fragments", f"67_{m.group(1).lower()}.md")
        return open(f).read().strip() if os.path.exists(f) else f"*(no fragment {os.path.basename(f)})*"
    return re.sub(r"<!-- FRAGMENT (\w+) -->", frag, txt) + "\n"


def formal_table(F, g):
    name = dict(FORMAL_GROUPS)[g]
    d = F.get(g)
    if not d:
        return f"**Formal, {name}:** no recorded run."
    rows = []
    for r in d["rows"]:
        cov = f"{r.get('covers_reached')} of {r.get('covers_total')}" if r.get("covers_total") is not None else ""
        rows.append([f"`{r['name']}`", r["row"], f"**{r['result_class']}**", f"{r.get('bmc_depth')}" + (f"; k = {r['induction_k']}" if "induction_k" in r else ""), cov, f"{r['seconds']:.0f}", "yes" if r["as_planned"] else "NO", r["what"]])
    return f"**Formal, {name}** ({d['checks']} checks, {d['as_planned']} as planned):\n\n" + table(["check", "rows", "result class", "bound; induction", "covers reached", "seconds", "as planned", "what is shown, and its configuration"], rows)


if __name__ == "__main__":
    t = build(); p = os.path.join(ROOT, "docs", "67_pe1_5d_implementation_and_verification.md")
    if "--check" in sys.argv:
        ok = os.path.exists(p) and open(p).read() == t
        print("docs/67:", "up to date" if ok else "DIFFERS from the results"); sys.exit(0 if ok else 1)
    open(p, "w").write(t); print("docs/67 written,", len(t.splitlines()), "lines")
