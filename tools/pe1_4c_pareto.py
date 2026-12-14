#!/usr/bin/env python3
"""PE-1.4 closure: the Pareto comparison, the recommendations and the eleven questions of section 17 (package E6).

    python3 tools/pe1_4c_pareto.py [--check]      -> results/pe1_4_closure/pareto.csv, docs/47_pe1_4_pareto_and_recommendations.md (GENERATED)

Every number is read from the records of the closure (results/pe1_4_closure/) or of PE-1.4 (results/pe1_4/); the sentences are written here and carry the
numbers they rest on. A recommendation is a proposal for the architecture review. Nothing is selected, adopted or frozen by this file.
"""
import csv, json, math, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RES = os.path.join(ROOT, "results", "pe1_4_closure")
DOC = os.path.join(ROOT, "docs", "47_pe1_4_pareto_and_recommendations.md")
REF = "reference: 8 banks 1R1W"


def C(*p):
    f = os.path.join(ROOT, *p)
    return list(csv.DictReader(open(f))) if os.path.exists(f) else []


def J(*p):
    f = os.path.join(ROOT, *p)
    return json.load(open(f)) if os.path.exists(f) else {}


def table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join("" if c is None else str(c) for c in r) + " |" for r in rows] + [""]


def gm(v):
    v = [x for x in v if x]
    return round(math.exp(sum(map(math.log, v)) / len(v)), 3) if v else None


def I(x):
    try:
        return int(float(x))
    except Exception:
        return None


def pct(x):
    return f"{(x - 1) * 100:+.1f} %" if x else "-"


def less(x):
    """a ratio as words: 0.85 -> '15.0 % less', 1.03 -> '3.0 % more'"""
    return f"{abs(x - 1) * 100:.1f} % {'less' if x < 1 else 'more'}" if x else "-"


def slower(x):
    return f"{(x - 1) * 100:.1f} % slower" if x and x >= 1 else (f"{(1 - x) * 100:.1f} % faster" if x else "-")


def data():
    D = dict(e1t=C("results", "pe1_4_closure", "e_e1t.csv"), e1r=C("results", "pe1_4_closure", "e_e1r.csv"), e4h=C("results", "pe1_4_closure", "e_e4h.csv"), e4c=C("results", "pe1_4_closure", "e_e4c.csv"), e4p=C("results", "pe1_4_closure", "e_e4p.csv"),
             e2t=C("results", "pe1_4_closure", "e_e2t.csv"), syn={r["job"]: r for r in C("results", "pe1_4_closure", "synthesis.csv")}, s4={r["job"]: r for r in C("results", "pe1_4", "synthesis.csv")}, org=J("results", "pe1_4_closure", "org.json"),
             w1=C("results", "pe1_4_closure", "workloads_org1.csv"), w3=C("results", "pe1_4_closure", "workloads_org3.csv"), wl=C("results", "pe1_4_closure", "workloads.csv"), s1=C("results", "pe1_4", "screening.csv"))
    return D


def width_ratios(D, wd, kind="physical"):
    """cycles of every e1t class row at a width, relative to 256/256 on the reference L1 -> {(base, experiment): ratio}"""
    R = [r for r in D["e1t"] if r["passed"] == "True" and r["hardware"] == REF]
    b = {(r["base"], r["experiment"]): I(r["total_cycles"]) for r in R if r["width"] == "256/256" and r["kind"] == "physical"}
    return {(r["base"], r["experiment"]): I(r["total_cycles"]) / b[(r["base"], r["experiment"])] for r in R if r["width"] == wd and r["kind"] == kind and (r["base"], r["experiment"]) in b}


def one(D, base, wd, col, exp="physical_width"):
    x = [r for r in D["e1t"] if r["passed"] == "True" and r["hardware"] == REF and r["base"] == base and r["experiment"] == exp and r["width"] == wd and r["kind"] == "physical"]
    return x[0][col] if x else None


def held(D, hw):
    out = []
    for r in D["e4h"]:
        if r["passed"] == "True" and r["hardware"] == hw:
            b = [q for q in D["e4h"] if q["passed"] == "True" and q["hardware"] == REF and q["base"] == r["base"] and q["experiment"] == r["experiment"]]
            if b:
                out.append(I(r["total_cycles"]) / I(b[0]["total_cycles"]))
    return out


def ge(D, job, k="ge_high_without_payload"):
    r = D["syn"].get(job) or D["s4"].get(job)
    try:
        return float(r[k])
    except Exception:
        return None


def cap_ratio(D, cap):
    """total cycles at a capacity relative to 2 MiB, per (workload, external interface), on the reference L1"""
    R = [r for r in D["e2t"] if r["passed"] == "True" and r["hardware"] == REF]
    b = {(r["base"], r["external"]): I(r["total_cycles"]) for r in R if r["capacity"] == "2 MiB"}
    return {(r["base"], r["external"]): I(r["total_cycles"]) / b[(r["base"], r["external"])] for r in R if r["capacity"] == cap and (r["base"], r["external"]) in b}


def candidates(D):
    rows = []

    def add(name, kind, sram, widths, lanes, org, ratios, basis, job, dma_in=None, dma_out=None, tail=None, verif="", note=""):
        v = [x for x in ratios if x]
        rows.append(dict(candidate=name, varies=kind, sram=sram, link_bytes_per_cycle=widths, l1_lanes=lanes, channel_organisation=org, cycles_geometric_mean=gm(v), cycles_largest=round(max(v), 3) if v else None, cycles_runs=len(v), cycles_basis=basis,
                         dma_in_words_per_cycle_gemm=dma_in, dma_out_words_per_cycle_result_heavy=dma_out, completion_after_commit_largest_result_heavy=tail, l1_logic_ge_without_payload=round(ge(D, job)) if ge(D, job) else None,
                         l1_depth_nand2=I((D["syn"].get(job) or {}).get("depth_nand2")), synthesis_job=job, verification=verif, note=note))
    full = "every check, test and seeded bug of the closure (docs/41)"
    add("reference", "-", "2 MiB, 8 banks 1R1W", "256 / 256", "4 / 4", "reference", [1.0], "definition", "l1_top_org0_np2_tp1_wb64", one(D, "t64_m64_fresh", "256/256", "dma_in_words_per_cycle"), one(D, "cx64_result_heavy", "256/256", "dma_out_words_per_cycle"),
        one(D, "cx64_result_heavy", "256/256", "completion_after_commit_max"), full)
    add("8 banks 1RW", "port organisation", "2 MiB, 8 banks 1RW", "256 / 256", "4 / 4", "reference", held(D, "candidate: 8 banks 1RW"), "held-out set (e4h)", "l1_top_org0_np2_tp0_wb64", verif=full, note="one access per bank and cycle; a single-port macro")
    add("4 banks 1R1W", "bank count", "2 MiB, 4 banks 1R1W", "256 / 256", "4 / 4", "reference", held(D, "candidate: 4 banks 1R1W"), "held-out set (e4h)", "e5_l1_top_4banks_1r1w_wb64", verif="unit bench and formal at four banks (PE-1.4); held-out workloads here",
        note="half the macros of twice the depth")
    for nm, wd, lanes, job in (("256 / 128", "256/128", "4 / 4", "e1_l1_top_256_128_wb64"), ("256 / 128, 2 write lanes", "256/128, 2 write lanes", "4 / 2", "e1_l1_top_256_128_2wl_wb64"), ("256 / 64", "256/64", "4 / 4", "e1_l1_top_256_64_wb64"),
                               ("256 / 64, 1 write lane", "256/64, 1 write lane", "4 / 1", "e1_l1_top_256_64_1wl_wb64"), ("128 / 128", "128/128", "4 / 4", "e1_l1_top_128_128_wb64"), ("128 / 128, 2 lanes", "128/128, 2 lanes", "2 / 2", "e1_l1_top_128_128_2l_wb64")):
        add(nm, "link width", "2 MiB, 8 banks 1R1W", nm.split(",")[0], lanes, "reference", list(width_ratios(D, wd).values()), "bandwidth set (e1t)", job, one(D, "t64_m64_fresh", wd, "dma_in_words_per_cycle"), one(D, "cx64_result_heavy", wd, "dma_out_words_per_cycle"),
            one(D, "cx64_result_heavy", wd, "completion_after_commit_max"), "simulated at this width (docs/44); the proofs of the channels are at the centre's widths", "")
    for o, w, job in ((1, D["w1"], "l1_top_org1_np2_tp1_wb64"), (3, D["w3"], "l1_top_org3_np2_tp1_wb64")):
        add(f"L1ORG = {o}", "channel organisation", "2 MiB, 8 banks 1R1W", "256 / 256", "4 / 4", "lane-banked read store" + (" and lane-local write stores" if o == 3 else ""),
            [float(r["alternative_over_reference"]) for r in w if r.get("alternative_over_reference") not in (None, "")], "closed-path lists of PE-1.4 (workloads_org%d.csv)" % o, job,
            verif="docs/43: unit bench, S1, seeded bugs, inductive store invariant" + ("; the write channel's counting invariant is NOT shown inductively" if o == 3 else ""), note="EXPERIMENTAL; not the default")
    for cap in ("1 MiB", "512 KiB"):
        cr = cap_ratio(D, cap)
        add(cap + " of L1", "capacity", f"{cap}, 8 banks 1R1W", "256 / 256", "4 / 4", "reference", list(cr.values()), "capacity set (e2t), relative to 2 MiB, all external interfaces", "l1_top_org0_np2_tp1_wb64", verif=full + "; the same controller",
            note=f"steady 256-byte interface: {gm([v for (b, e), v in cr.items() if e == '256 steady'])}; largest with a gated interface: {round(max(cr.values()), 3) if cr else None}")
    return rows


def dominated(rows):
    """within the rows that share the SRAM organisation and capacity: a row is dominated if another is no worse in geometric-mean cycles, largest cycles and L1 logic, and better in one"""
    for r in rows:
        r["dominated_by"] = ""
        for q in rows:
            if q is r or q["sram"] != r["sram"] or None in (q["cycles_geometric_mean"], r["cycles_geometric_mean"], q["l1_logic_ge_without_payload"], r["l1_logic_ge_without_payload"]):
                continue
            a = (q["cycles_geometric_mean"], q["cycles_largest"], q["l1_logic_ge_without_payload"]); b = (r["cycles_geometric_mean"], r["cycles_largest"], r["l1_logic_ge_without_payload"])
            if all(x <= y for x, y in zip(a, b)) and any(x < y for x, y in zip(a, b)) and q["cycles_basis"] == r["cycles_basis"]:
                r["dominated_by"] = q["candidate"]


def build():
    D = data()
    rows = candidates(D); dominated(rows)
    os.makedirs(RES, exist_ok=True)
    with open(os.path.join(RES, "pareto.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows(rows)
    R = {r["candidate"]: r for r in rows}
    L = []

    def A(*x):
        L.extend(x)
    A("# 47. PE-1.4 closure: Pareto comparison, recommendations and the eleven questions of section 17 (package E6)")
    A("")
    A("> Status: GENERATED by `tools/pe1_4c_pareto.py` from the records named in each table. The recommendations are PROPOSALS for the architecture review, in")
    A("> the three forms the original plan asks for and, beside them, in the three by workload class that the addendum asked for. **Nothing is selected, adopted or")
    A("> frozen**: no L1 capacity, no bank organisation, no physical DMA bandwidth, no product configuration. The 64 x 64 BF16 engine is a validation target; the")
    A("> matrix engine was not changed. The PE-1.3 candidate is the REFERENCE, not an assumed optimum. Evidence classes as in docs/44 to docs/46.")
    A("")
    A("## 1. The comparison")
    A("")
    A("One row per hardware point that the closure built and ran. `cycles` are total cycles of the workloads of the named set relative to the reference on the same")
    A("workloads (geometric mean and largest); the sets differ by row because the stages differ, so cycles are comparable within a set and across sets only as")
    A("orders of magnitude. L1 logic is `l1_top` with two ports at 64-byte words without payload storage (SYNTHESIZED, generic GE; not an area).")
    A("")
    A(*table(["candidate", "varies", "SRAM", "DMA-IN / DMA-OUT (bytes per cycle)", "read / write lanes", "cycles, geometric mean", "cycles, largest", "runs and set", "L1 logic (GE)", "against the reference", "L1 depth (NAND2 levels)", "dominated by (same SRAM, same set)"],
             [[r["candidate"], r["varies"], r["sram"], r["link_bytes_per_cycle"], r["l1_lanes"], r["cycles_geometric_mean"], r["cycles_largest"], f"{r['cycles_runs']}: {r['cycles_basis']}", f"{r['l1_logic_ge_without_payload']:,}" if r["l1_logic_ge_without_payload"] else "-",
               pct(r["l1_logic_ge_without_payload"] / R["reference"]["l1_logic_ge_without_payload"]) if r["l1_logic_ge_without_payload"] and r["candidate"] != "reference" else "", r["l1_depth_nand2"] or "-", r["dominated_by"]] for r in rows]))
    A("The other axes of section 17, where they differ between rows:")
    A("")
    A(*table(["candidate", "DMA-IN words per cycle, sustained (`t64_m64_fresh`)", "DMA-OUT words per cycle, sustained (`cx64_result_heavy`)", "completion after the last commit, largest (`cx64_result_heavy`, cycles)", "verification behind it", "note"],
             [[r["candidate"], r["dma_in_words_per_cycle_gemm"] or "", r["dma_out_words_per_cycle_result_heavy"] or "", r["completion_after_commit_largest_result_heavy"] or "", r["verification"], r["note"]] for r in rows]))
    A("Axes that do NOT differ between the rows: buffer capacity (a reorder store and a receive FIFO of 16 words per port, 1 KiB each at the target; an ingress buffer and a")
    A("response store of 16 words in the PE), outstanding resources (4 requests per direction and port, 2 DMA-IN descriptors issued, 4 accepted). Their sensitivity is")
    A("question 8 and 9 below. External-traffic throughput and fairness depend on the policy, not on the row: section 4, question 10.")
    A("")
    A("`results/pe1_4_closure/pareto.csv` holds the table with the job names and the notes.")
    A("")
    # ---- numbers used in the text
    w128, w64, w1282 = width_ratios(D, "256/128"), width_ratios(D, "256/64"), width_ratios(D, "128/128")
    rw = held(D, "candidate: 8 banks 1RW"); b4 = held(D, "candidate: 4 banks 1R1W")
    c512, c1m = cap_ratio(D, "512 KiB"), cap_ratio(D, "1 MiB")
    steady = lambda cr: [v for (b, e), v in cr.items() if "steady" in e and e.startswith("256")]
    gated = lambda cr: [v for (b, e), v in cr.items() if "every" in e]
    lg = lambda n: R[n]["l1_logic_ge_without_payload"]
    ref = lg("reference")
    A("## 2. Recommendations in the form of the plan (for review; none adopted)")
    A("")
    A("### 2.1 High-performance configuration")
    A("")
    A("**The reference: eight 1R1W banks, 256 / 256 bytes per cycle, four lanes per direction, policy R1, the L1 capacity left open (section 3, questions 1 to 3).**")
    A("")
    A(f"- No candidate of the closure is faster on its set: every row of the table is at or above 1.0 in the geometric mean, apart from the alternative channels, which are within {pct(R['L1ORG = 3']['cycles_largest'])} and {pct(min([float(r['alternative_over_reference']) for r in D['w3'] if r.get('alternative_over_reference')] or [1]))} of the reference.")
    A(f"- Its cost is the highest of the 1R1W rows: {ref:,} GE of L1 logic for two ports. The lane-banked read store (`L1ORG = 1`) needs {less(lg('L1ORG = 1') / ref)} with no cycle changed in any run (docs/43); adopting it is an owner's decision that is independent of this recommendation.")
    A("- Risk carried: the longest structural path of the L1 starts at the request inputs and runs through the guard's validation into the channel's registers (146 NAND2 levels at 8-byte words; docs/46 section 3); the alternative channels shorten it to 107 and are not adopted.")
    A("")
    A("### 2.2 Balanced working configuration")
    A("")
    A("**Eight 1R1W banks, DMA-IN 256 and DMA-OUT 128 bytes per cycle with two write lanes, policy R1.**")
    A("")
    A(f"- Performance: {slower(gm(list(w128.values())))} in the geometric mean over the eleven class rows of stage e1t; the largest loss is {slower(max(w128.values()))}, on the result-heavy workload; GEMM with M = 64 is {slower(w128.get(('t64_m64_fresh', 'physical_width'), 0))}. The lanes following the link change no cycle count against four write lanes.")
    A(f"- Cost: {less(lg('256 / 128, 2 write lanes') / ref)} L1 logic than the reference ({lg('256 / 128, 2 write lanes'):,} GE); with four write lanes kept it is {less(lg('256 / 128') / ref)}, so most of the saving comes from the lanes, not from the link.")
    A("- When NOT: a workload whose result volume per tile is of the order of its operand volume (the result-heavy class). There the narrower read-out is the limit and the tail (completion after the last commit) grows.")
    A("- Not shown: the proofs of the write channel at two lanes on the closed path beyond the unit grid of PE-1.4; a physical width below four words for the system port's own traffic.")
    A("")
    A("### 2.3 Area-oriented configuration")
    A("")
    A("**Eight 1R1W banks, 128 / 128 bytes per cycle with two lanes per direction, policy R1; or, where the system side's interface is steady, the same with a smaller L1.**")
    A("")
    A(f"- Cost: {less(lg('128 / 128, 2 lanes') / ref)} L1 logic than the reference ({lg('128 / 128, 2 lanes'):,} GE): the smallest L1 built in the closure. The alternative channels would reduce it further; that combination was not built.")
    A(f"- Performance: {slower(gm(list(w1282.values())))} in the geometric mean, up to {slower(max(w1282.values()))} (the PE-1.3 GEMM base with fresh operands and vector traffic); small-M and resident workloads are {slower(w1282.get(('t64_m4_fresh', 'physical_width'), 0))}.")
    A(f"- 256 / 64 with one write lane is the other low-cost point ({less(lg('256 / 64, 1 write lane') / ref)} logic): about the same geometric mean ({slower(gm(list(w64.values())))}), but its worst case is the result-heavy class, {slower(max(w64.values()))}. Which of the two is 'area-oriented' depends on whether operands or results dominate the traffic; the record does not choose.")
    A("- Single-port banks are NOT recommended as an area measure on this record: their controller is not smaller (section 3, question 4) and the size of a single-port macro against a two-port one is unknown.")
    A("")
    A("### 2.4 By workload class (the addendum's form; docs/33 gave these on the open path, here on the closed path)")
    A("")
    cls = {}
    for r in D["e1t"]:
        if r["passed"] == "True" and r["hardware"] == REF and r["kind"] == "physical":
            cls.setdefault(r["workload_class"], {}).setdefault(r["width"], []).append((r["base"], r["experiment"], I(r["total_cycles"])))
    crow = []
    for c, d in cls.items():
        base = {(b, e): t for b, e, t in d.get("256/256", [])}
        row = [c]
        for wd in ("256/128", "256/64", "128/128"):
            v = [t / base[(b, e)] for b, e, t in d.get(wd, []) if (b, e) in base]
            row.append(f"{gm(v)} (largest {round(max(v), 3)})" if v else "")
        crow.append(row)
    A(*table(["workload class", "256 / 128", "256 / 64", "128 / 128"], crow))
    A("- **Large-M GEMM (the reference traffic).** 256 bytes per cycle in is what it needs; 128 out is enough. The balanced configuration.")
    A("- **Small M (M = 1 to 32) and resident operands.** Insensitive to every width tested (within 3 %): the array is idle most of the time whatever the memory does (docs/35; a PE-2 topic). The area-oriented configuration loses nothing measurable here.")
    A("- **Result-heavy and PROXY traffic with large results.** The read-out width decides: keep 256 out, or accept the cost stated above. No configuration is proposed for a proxy as if it were a product workload.")
    A("")
    # ---- the eleven questions
    A("## 3. The eleven questions of section 17")
    A("")
    A("Each answer names its evidence; `not answerable from this record` is an answer.")
    A("")
    A("**1. Is 1 MiB L1 justified by the tested workloads?**")
    A(f"Partly. With a steady 256-byte external interface, 1 MiB and 2 MiB give the same cycles as 512 KiB on every capacity workload (ratio to 2 MiB: {gm(steady(c512))} at 512 KiB). With an interface that is unavailable for long stretches,")
    A(f"1 MiB is {pct(gm(gated(c1m)))} from 2 MiB in the geometric mean (largest {pct(max(gated(c1m)) if gated(c1m) else 0)}) where 512 KiB is {pct(gm(gated(c512)))} (largest {pct(max(gated(c512)) if gated(c512) else 0)}). So 1 MiB is justified by the tested workloads IF the system side is bursty in the tested sense")
    A("and its average rate is sufficient; whether the system side is like that is not known (question 11). Evidence: docs/44 section 2 (RTL-SIMULATED, the whole L1 in the simulation).")
    A("")
    A("**2. Under what workload conditions is 512 KiB sufficient?**")
    A("When the external interface is steady at a rate at or above what the matrix consumes (every such row is equal across capacities). On the OPERAND side also when its average rate is below the consumption: then every capacity is equally slow,")
    A("because a store does not turn a rate that is too low into one that is enough. And for workloads whose live working set is small whatever the data volume (resident operands with small results). It is NOT sufficient for result-heavy traffic")
    A("behind a slow or gated drain: there the result ring (a quarter of the L1 in this experiment) is what fills, and a larger one fills later.")
    A("")
    A("**3. Under what conditions does 2 MiB provide meaningful benefit?**")
    b2 = {k: v for k, v in c1m.items() if v > 1.02}
    A(f"In {len(b2)} of {len(c1m)} tested combinations 2 MiB is more than 2 % faster than 1 MiB: " + ("; ".join(f"`{b}` with {e} ({pct(v)})" for (b, e), v in sorted(b2.items(), key=lambda x: -x[1])[:6]) or "none") + ".")
    A("Two different effects are in that list. (a) Long unavailability of the interface (thousands of cycles) together with enough average rate: the larger L1 bridges the gap, in every period; this is a benefit that lasts. (b) A drain that is")
    A("steadily slower than the matrix produces results (the `steady` rows of the result-heavy workload): the larger result ring only postpones the moment the matrix blocks, by a fixed number of cycles per run; in a run several times longer the")
    A("capacities would converge. (b) is reported and is NOT counted as a benefit of capacity. No benefit is claimed where the rows are equal.")
    A("A cache-like benefit (blocks revisited and kept in the L1) could not be tested: the imported planner transfers every block once (docs/44 section 2; proposed for PE-1.5, docs/49 WP4).")
    A("")
    A("**4. Is 1RW competitive with 1R1W?**")
    rwl, r1l = ge(D, "l1_top_org0_np2_tp0_wb64"), ge(D, "l1_top_org0_np2_tp1_wb64")
    one_ = [I(r["total_cycles"]) / I([q for q in D["e2t"] if q["passed"] == "True" and q["hardware"] == REF and q["base"] == r["base"] and q["capacity"] == r["capacity"] and q["external"] == r["external"]][0]["total_cycles"])
            for r in D["e2t"] if r["passed"] == "True" and r["hardware"] != REF]
    A(f"In cycles, yes for the PE's own traffic: on the held-out set eight 1RW banks are {pct(gm(rw))} in the geometric mean and at most {pct(max(rw))} from the reference ({len(rw)} runs, some with traffic on the second port). It is NOT competitive when a second")
    A(f"port moves as much data as the PE at the same time: in the capacity experiment (the agent refills and drains through port 1) single-port banks cost up to {pct(max(one_) if one_ else 0)} (geometric mean {pct(gm(one_))}, {len(one_)} runs), and the sustained rate of the L1")
    A(f"alone under saturating mixed traffic is lower (docs/33, PE-1.4 screening). In logic it is not cheaper: {rwl:,.0f} GE against {r1l:,.0f} ({pct(rwl / r1l)}), and its longest path is {D['syn'].get('l1_top_org0_np2_tp0_wb64', {}).get('depth_nand2')} against {D['syn'].get('l1_top_org0_np2_tp1_wb64', {}).get('depth_nand2')} NAND2 levels.")
    A("Its only possible advantage is the macro, which this record cannot price (docs/46 section 4).")
    A("")
    A("**5. What bank count and bank width are appropriate?**")
    x4, x8, x16 = ge(D, "l1_xbar_4banks_wb64"), ge(D, "l1_xbar_centre_wb64"), ge(D, "l1_xbar_16banks_wb64")
    A(f"Count: eight. Four 1R1W banks are {pct(gm(b4))} in the geometric mean on the held-out set but up to {pct(max(b4))} on one workload (four lanes meet in four banks), for an interconnect of {x4:,.0f} GE against {x8:,.0f}; sixteen banks double the interconnect ({x16:,.0f} GE)")
    A("and gave no gain in the screening of PE-1.4 (docs/33). Width: the bank word is the L0 word (64 bytes at the target), which makes a DMA word one bank access; a 128-byte bank word was not built (scope amendment SA-1 of docs/38) and")
    A("32 bytes would split a link word over two banks: not answerable beyond that from this record.")
    A("")
    A("**6. Is 256 B/cycle DMA-IN necessary?**")
    A(f"For large fresh operands, yes: at 128 / 128 `t64_m64_fresh` is {pct(w1282.get(('t64_m64_fresh', 'physical_width'), 0))} and the PE-1.3 base `t64_fresh_post2_b8` {pct(w1282.get(('t64_fresh_post2_b8', 'physical_width'), 0))}. For small M, resident operands and the proxies it is not")
    A(f"({pct(w1282.get(('t64_m4_fresh', 'physical_width'), 0))} to {pct(w1282.get(('cx64_vector_heavy_map', 'physical_width'), 0))}). Part of the DMA-IN cost of a narrow link is the read-out at the same width in that configuration; a 128-in / 256-out point was not built.")
    A("")
    A("**7. Is 128 B/cycle DMA-OUT sufficient?**")
    A(f"Yes except for result-heavy traffic: {pct(gm([v for k, v in w128.items() if k[0] != 'cx64_result_heavy']))} in the geometric mean over the other ten class rows (largest {pct(max([v for k, v in w128.items() if k[0] != 'cx64_result_heavy']))}), and {pct(w128.get(('cx64_result_heavy', 'physical_width'), 0))} on the result-heavy one.")
    A(f"64 B/cycle is not: {pct(w64.get(('t64_m64_fresh', 'physical_width'), 0))} on GEMM with M = 64 and {pct(w64.get(('cx64_result_heavy', 'physical_width'), 0))} on result-heavy.")
    A("")
    A("**8. What outstanding request window is required?**")
    wx = [r for r in D["e4c"] if r["experiment"] == "window_exhaustion" and r["passed"] == "True"]
    wr = []
    for r in wx:
        b = [q for q in D["e1t"] + D["e1r"] + D["e4c"] if q["passed"] == "True" and q["hardware"] == REF and q["base"] == r["base"] and q["experiment"] in ("physical_width", "class") and q.get("width", "256/256") in ("256/256", "")]
        if b and "1R1W" in r["hardware"]:
            wr.append((r["base"], I(r["total_cycles"]) / I(b[0]["total_cycles"])))
    cen = {x["traffic"]: I(x["cycles"]) for x in D["s1"] if x["factor"] == "centre"}

    def scr(f, p):
        v = [I(x["cycles"]) / cen[x["traffic"]] for x in D["s1"] if x["factor"] == f and x["point"] == p and x["traffic"] in cen]
        return f"{gm(v)} (largest {round(max(v), 3)}, smallest {round(min(v), 3)})" if v else "not in the record"
    A("On the L1 alone under saturating traffic (PE-1.4 screening, `results/pe1_4/screening.csv`, 14 traffic families; cycles relative to the centre of 16-word stores and 4 requests per direction; the cycle model reproduces these points exactly, docs/45):")
    A("")
    A(*table(["reorder store (the plan's `outstanding window` in L0 words)", "4 words", "32 words", "64 words"], [["cycles", scr("reorder store", "4 words"), scr("reorder store", "32 words"), scr("reorder store", "64 words")]]))
    A(*table(["receive FIFO", "4 words", "32 words", "64 words"], [["cycles", scr("receive FIFO", "4 words"), scr("receive FIFO", "32 words"), scr("receive FIFO", "64 words")]]))
    A(*table(["outstanding requests per direction", "1", "2", "8"], [["cycles", scr("outstanding requests", "1 per direction"), scr("outstanding requests", "2 per direction"), scr("outstanding requests", "8 per direction")]]))
    A("So: a window of 16 words is required and enough at read latency 1 and 2 (8 words were not a point of that grid; 4 are too few); four requests are close to enough, and eight still gain on traffic of many short requests.")
    A("On the closed path with ONE outstanding request per direction and four-word stores the cost is " + (", ".join(f"{pct(v)} on `{b}`" for b, v in wr[:4]) or "not measured") + " (docs/44 section 3);")
    A("two DMA-IN descriptors issued are needed (one at a time costs 19 to 27 % where transfers follow each other, docs/37 section 10) and more than two changed nothing. Windows of 32 and 64 words were not run on the closed path at the target: not needed by this evidence, not excluded for latency 4 or 8 (not built).")
    A("")
    A("**9. Are the existing 1 KiB ingress and response buffers sufficient?**")
    occ = [(I(r["l1_read_store_max"]), I(r["l1_receive_fifo_max"]), I(r["l1_write_fifo_full_cycles"]), I(r["egress_backpressure_cycles"])) for r in D["e1t"] if r["passed"] == "True" and r["hardware"] == REF and r["width"] == "256/256" and r["kind"] == "physical"]
    full = [(r["base"], I(r["l1_read_store_full_cycles"])) for r in D["e1t"] if r["passed"] == "True" and r["hardware"] == REF and r["width"] == "256/256" and r["kind"] == "physical" and I(r["l1_read_store_full_cycles"])]
    A(f"At 256 / 256 on the reference, over the {len(occ)} class rows: the L1 read store holds at most {max(o[0] or 0 for o in occ)} of 16 words and the receive FIFO at most {max(o[1] or 0 for o in occ)} of 16; the receive FIFO is full in {sum(o[2] or 0 for o in occ)} cycles in total and the egress is back-pressured in {sum(o[3] or 0 for o in occ)}.")
    A("The read store's reservation window was the limit in " + (", ".join(f"{n} cycles of `{b}`" for b, n in full) if full else "no cycle of any row") + " and in none of the other rows.")
    A("So they are sufficient for the traffic tested at that width, with the read store used to its end on one workload. With a narrower read-out the response store fills by design (the link is the limit, not the store). The PE's own ingress buffer and response store were not swept again in the closure (PE-1.3 did, docs/24):")
    A("for sizes other than 16 words the answer is PE-1.3's, on the behavioural L1.")
    A("")
    A("**10. Does a lightweight arbitration policy provide a better trade-off than full aging?**")
    P = [r for r in D["e4p"] if r["experiment"] == "l1_policy" and r["passed"] == "True"]

    def pol(name):
        v = []
        for r in P:
            if r["policy"] == name:
                b = [q for q in P if q["policy"] == "R1 round robin" and q["base"] == r["base"] and q["levels"] == r["levels"]]
                if b:
                    v.append(I(r["total_cycles"]) / I(b[0]["total_cycles"]))
        return v
    a3, a4 = D["syn"].get("e4_arb_R3_c4", {}), D["syn"].get("e4_arb_R4_c4", {})
    A(f"In cost, clearly: the arbiter of one bank with four channels is {float(a4.get('nand2', 0)):,.0f} NAND2 and {a4.get('flip_flops')} flip-flops at {a4.get('depth_nand2')} levels for R4 (urgent bit and round robin) against {float(a3.get('nand2', 0)):,.0f}, {a3.get('flip_flops')} and {a3.get('depth_nand2')} for R3 (levels with ages, bound 16).")
    A(f"In cycles there is nothing between them on the traffic tested: against R1, R4 is {pct(gm(pol('R4 urgent bit and round robin')))} and R3 with bound 16 {pct(gm(pol('R3 levels, bound 16')))} in the geometric mean over workloads and level settings (largest {pct(max(pol('R4 urgent bit and round robin') or [1]))} and {pct(max(pol('R3 levels, bound 16') or [1]))}).")
    A("In guarantees R3 is stronger: every channel is served within BND + NC - 1 cycles; under R4 only an urgent channel has a bound (NC - 1) and a channel that is not urgent has none (both proved; the counterexample is found, docs/41).")
    A("So R4 is the better trade-off where the urgent bit is set for what must not wait and the rest may starve under a continuous urgent load; R1, with a bound for everybody and no levels, costs less than either and was not worse in cycles. For the L0 read")
    A("arbitration the two held-out bases of PE-1.3 are 16 and 30 % slower under R3 than under R1 with the RTL L1 as well (docs/44 section 5.2): realistic L1 behaviour does not change that order.")
    A("")
    A("**11. Which assumptions remain dependent on future NoC behaviour or actual SRAM compiler information?**")
    A("")
    for x in ("NoC / system side: that an external interface has a width and an availability pattern at all, and which (every capacity answer above is conditional on it); that the system-side client keeps the port contract (flush, quiescence, identity); that the L1 of a PE is private apart from one system port; the traffic of the second port (a behavioural source and a behavioural refill agent, both labelled).",
              "Command processor: that descriptors arrive in order with their dependencies resolved, and that somebody outside the PE knows when a region may be reused.",
              "Vector unit: the synthetic vector client stands for it; its real access pattern and criticality are unknown.",
              "SRAM compiler: a two-port macro with read-old on a same-address collision; byte write enables on 512 bits; a registered read of one cycle at the target frequency; maximum width and depth (the tiling); registered or combinational inputs; the size of a single-port against a two-port macro (docs/46 section 4, item by item).",
              "Technology: every depth is a count of NAND2 levels of a generic netlist. Whether any path meets 667 ps is not known."):
        A("- " + x)
    A("")
    A("## 4. The working-candidate configuration")
    A("")
    A("`config/pe14c_candidate.yaml` (separately named; `config/pe14_candidate.yaml` and every older file unchanged) is the reference row of the table on the closed path: it is the configuration the experiments start from, NOT a selection.")
    A("The balanced and the area-oriented proposals are not written as configuration files: they would look like decisions.")
    A("")
    A("Reproduce: `python3 tools/pe1_4c_pareto.py` after the stages of docs/44.")
    return "\n".join(L) + "\n"


def main():
    t = build()
    if "--check" in sys.argv:
        ok = os.path.exists(DOC) and open(DOC).read() == t
        print("docs/47 " + ("up to date" if ok else "NOT up to date")); return 0 if ok else 1
    open(DOC, "w").write(t); print(f"docs/47 written ({t.count(chr(10))} lines)"); return 0


if __name__ == "__main__":
    sys.exit(main())
