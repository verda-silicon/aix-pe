#!/usr/bin/env python3
"""PE-1.4 closure: docs/44_pe1_4_closure_dse.md, GENERATED from results/pe1_4_closure/e_*.csv and synthesis.csv (Group E: packages E1, E2, E4).

    python3 tools/pe1_4c_e_report.py [--check]
"""
import csv, json, math, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RES = os.path.join(ROOT, "results", "pe1_4_closure")
DOC = os.path.join(ROOT, "docs", "44_pe1_4_closure_dse.md")
REF = "reference: 8 banks 1R1W"


def C(n):
    f = os.path.join(RES, n)
    return list(csv.DictReader(open(f))) if os.path.exists(f) else []


def table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join("" if c is None else str(c) for c in r) + " |" for r in rows] + [""]


def gm(v):
    v = [x for x in v if x]
    return round(math.exp(sum(map(math.log, v)) / len(v)), 3) if v else None


def I(x, d=None):
    try:
        return int(float(x))
    except Exception:
        return d


def F(x, n=3):
    try:
        return round(float(x), n)
    except Exception:
        return None


def ok(r):
    return r["passed"] == "True"


def counts(rows):
    n = len(rows); p = sum(1 for r in rows if ok(r))
    return f"{p} of {n} pass" + ("" if p == n else f"; **{n - p} not passed**")


def e1(L, A, stage, title, syn):
    R = C(f"e_{stage}.csv")
    if not R:
        A(f"### {title}", "", "Not run.", ""); return
    A(f"### {title}", "")
    A(f"`results/pe1_4_closure/e_{stage}.csv`: {counts(R)}. Total cycles relative to the SAME workload on the 256 / 256 hardware (reference L1); `built`: the link has that width in the")
    A("hardware (four L1 lanes kept); `lanes follow`: the L1 lanes are as many as the link's words; `throttle`: the 256 / 256 hardware limited at run time.")
    A("")
    base = {(r["base"], r["experiment"].replace("throttle", "physical_width")): I(r["total_cycles"]) for r in R if ok(r) and r["hardware"] == REF and r["width"] == "256/256" and r["kind"] == "physical"}
    cols = [("256/128", "physical"), ("256/128, 2 write lanes", "physical"), ("256/128", "throttle"), ("256/64", "physical"), ("256/64, 1 write lane", "physical"), ("256/64", "throttle"), ("128/128", "physical"), ("128/128, 2 lanes", "physical"), ("128/128", "throttle")]
    head = ["class", "workload", "second-port traffic", "256/256 cycles"] + ["256/128 built", "lanes follow", "throttle", "256/64 built", "lanes follow", "throttle", "128/128 built", "lanes follow", "throttle"]
    keys, rows, allr = [], [], {c: [] for c in cols}
    for r in R:
        k = (r["workload_class"], r["base"], r["experiment"].replace("throttle", "physical_width"))
        if r["hardware"] == REF and k not in keys:
            keys.append(k)
    for k in keys:
        b = base.get((k[1], k[2]))
        row = [k[0], f"`{k[1]}`", "yes" if "_sys" in k[2] else "", b]
        for wd, kd in cols:
            x = [r for r in R if ok(r) and r["hardware"] == REF and r["base"] == k[1] and r["experiment"].replace("throttle", "physical_width") == k[2] and r["width"] == wd and r["kind"] == kd]
            v = round(I(x[0]["total_cycles"]) / b, 3) if x and b else None
            row.append(v)
            if v:
                allr[(wd, kd)].append(v)
        rows.append(row)
    rows.append(["**geometric mean**", "", "", ""] + [gm(allr[c]) for c in cols])
    rows.append(["**largest**", "", "", ""] + [max(allr[c]) if allr[c] else None for c in cols])
    A(*table(head, rows))
    same = sum(1 for k in keys for wd in ("256/128", "256/64", "128/128") if (lambda a, b: a and b and a[0]["total_cycles"] == b[0]["total_cycles"])(
        [r for r in R if ok(r) and r["hardware"] == REF and r["base"] == k[1] and r["experiment"].replace("throttle", "physical_width") == k[2] and r["width"] == wd and r["kind"] == "physical"],
        [r for r in R if ok(r) and r["hardware"] == REF and r["base"] == k[1] and r["experiment"].replace("throttle", "physical_width") == k[2] and r["width"] == wd and r["kind"] == "throttle"]))
    A(f"A throttle of the wide hardware and the narrow hardware give the SAME cycle count in {same} of {3 * len(keys)} pairs: in performance the two are interchangeable here; in cost they are not (section 1.3).")
    A("")
    # tail latency and occupancy on the reference hardware
    tl = []
    for k in keys:
        for wd in ("256/256", "256/128", "256/64", "128/128"):
            x = [r for r in R if ok(r) and r["hardware"] == REF and r["base"] == k[1] and r["experiment"] == k[2] and r["width"] == wd and r["kind"] == "physical"]
            if x:
                r = x[0]
                tl.append([f"`{k[1]}`" + (" + traffic" if "_sys" in k[2] else ""), wd, F(r["dma_in_words_per_cycle"]), F(r["dma_out_words_per_cycle"]), r["tile_wait_for_dma_cycles"], r["tile_wait_for_read_out_cycles"], r["completion_after_commit_max"], r["egress_backpressure_cycles"],
                           r["l1_read_store_max"], r["l1_receive_fifo_max"], r["l1_write_fifo_full_cycles"]])
    A("Rates, waits and occupancies of the built widths (reference L1). Sustained words per cycle are over the whole run; a word is 64 bytes at the target.")
    A("")
    A(*table(["workload", "width", "DMA-IN words per cycle (sustained)", "DMA-OUT words per cycle (sustained)", "tile wait for DMA-IN (cycles)", "tile wait for read-out (cycles)", "completion after last commit, largest (cycles)", "egress back-pressure (cycles)",
              "L1 read store, largest", "L1 receive FIFO, largest", "L1 receive FIFO full (cycles)"], tl))
    one = [r for r in R if r["experiment"] == "physical_width_1rw"]
    if one:
        rw = []
        for b in sorted({r["base"] for r in one}):
            row = [f"`{b}`"]
            for wd in ("256/256", "256/128", "256/64", "128/128"):
                x = [r for r in one if ok(r) and r["base"] == b and r["width"] == wd]
                y = [r for r in R if ok(r) and r["hardware"] == REF and r["base"] == b and r["experiment"] == "physical_width" and r["width"] == wd and r["kind"] == "physical"]
                row.append(round(I(x[0]["total_cycles"]) / I(y[0]["total_cycles"]), 4) if x and y else None)
            rw.append(row)
        A("Single-port (1RW) banks against 1R1W banks at the same built width (cycles, 1RW / 1R1W):")
        A("")
        A(*table(["workload", "256/256", "256/128", "256/64", "128/128"], rw))


def build():
    syn = {r["job"]: r for r in C("synthesis.csv")}
    man = json.load(open(os.path.join(RES, "e_manifest.json"))) if os.path.exists(os.path.join(RES, "e_manifest.json")) else {}
    L = []

    def A(*x):
        L.extend(x)
    A("# 44. PE-1.4 closure: the experiments of Group E (physical bandwidth, capacity, workload classes, held-out set, arbitration)")
    A("")
    A("> Status: GENERATED by `tools/pe1_4c_e_report.py` from `results/pe1_4_closure/e_*.csv` and `synthesis.csv`. Every run is on the CLOSED DMA path (`DMAC = 1`,")
    A("> `L1CV = 2`, `DIOQ = 2`) with the L1 as RTL: the harness submits descriptors only. Evidence: RTL-SIMULATED (C++ harness: L0 and L1 contents against the")
    A("> functional reference, the monitors, the outcome checks, in every run) and SYNTHESIZED (generic gates: not an area, not a frequency). The lists were written")
    A("> to `e_manifest.json` before their stages ran; its `note` records the two times it was rewritten and why. A candidate is a hardware point to compare, not")
    A("> a selection; a PROXY is a traffic pattern; the vector client is SYNTHETIC. Nothing is frozen. These results stand beside those of `results/pe1_4/`.")
    A("")
    A("## 1. Physical DMA bandwidth (package E1; section 9 of the plan)")
    A("")
    A("Four configurations of DMA-IN / DMA-OUT bytes per cycle: 256 / 256, 256 / 128, 256 / 64, 128 / 128. A word is 64 bytes at the target at every scale, so the")
    A("widths are 4 / 4, 4 / 2, 4 / 1 and 2 / 2 words per cycle (`INGNI`, `DONO`; the L1 ports have the same widths).")
    A("")
    e1(L, A, "e1t", "1.1 Target scale (64 x 64)", syn)
    e1(L, A, "e1r", "1.2 Reduced scale (16 x 16)", syn)
    A("### 1.3 What a narrower link saves (SYNTHESIZED)")
    A("")
    A("Each row is built at its width (64-byte words). Logic is without payload storage; depth is NAND2 levels.")
    A("")
    sr = []
    for blk, jobs in (("L1 read channel", [("256 in, 4 lanes", "e1_l1_rd_ni4_nlr4_wb64"), ("128 in, 4 lanes", "e1_l1_rd_ni2_nlr4_wb64"), ("128 in, 2 lanes", "e1_l1_rd_ni2_nlr2_wb64")]),
                      ("DMA-IN ingress buffer", [("256 in", "e1_ingress_ni4_wb64"), ("128 in", "e1_ingress_ni2_wb64")]),
                      ("L1 write channel", [("256 out, 4 lanes", "e1_l1_wr_no4_nlw4_wb64"), ("128 out, 4 lanes", "e1_l1_wr_no2_nlw4_wb64"), ("128 out, 2 lanes", "e1_l1_wr_no2_nlw2_wb64"), ("64 out, 4 lanes", "e1_l1_wr_no1_nlw4_wb64"), ("64 out, 1 lane", "e1_l1_wr_no1_nlw1_wb64")]),
                      ("read-out engine", [("256 out", "e1_dmao_no4_wb64"), ("128 out", "e1_dmao_no2_wb64"), ("64 out", "e1_dmao_no1_wb64")]),
                      ("L1 subsystem, two ports", [("256 / 256", "e1_l1_top_256_256_wb64"), ("256 / 128, 4 write lanes", "e1_l1_top_256_128_wb64"), ("256 / 128, 2 write lanes", "e1_l1_top_256_128_2wl_wb64"), ("256 / 64, 4 write lanes", "e1_l1_top_256_64_wb64"),
                                                    ("256 / 64, 1 write lane", "e1_l1_top_256_64_1wl_wb64"), ("128 / 128, 4 lanes", "e1_l1_top_128_128_wb64"), ("128 / 128, 2 lanes", "e1_l1_top_128_128_2l_wb64")]),
                      ("integrated subsystem at 8 x 8 (8-byte words), closed path", [("4 / 4 words", "e1_subsystem_8x8_closed_256_256"), ("4 / 2", "e1_subsystem_8x8_closed_256_128"), ("4 / 1", "e1_subsystem_8x8_closed_256_64"), ("2 / 2", "e1_subsystem_8x8_closed_128_128")])):
        first = None
        for nm, j in jobs:
            r = syn.get(j)
            if not r or not r.get("nand2"):
                sr.append([blk, nm, "not synthesized", "", "", "", ""]); continue
            g, nd, dp = float(r["ge_high_without_payload"]), float(r["nand2"]), r["depth_nand2"]
            if g <= 0:      # the declared payload is not all in the netlist: the subtraction does not apply (see the note below)
                sr.append([blk, nm, "n/a (note)", "", f"{nd:,.0f}", r["flip_flops"], dp]); continue
            first = first or g
            sr.append([blk, nm, f"{g:,.0f}", f"{(g / first - 1) * 100:+.0f} %" if g != first else "", f"{nd:,.0f}", r["flip_flops"], dp])
    A(*table(["block", "built for (bytes per cycle)", "logic without payload (GE)", "against the first row of the block", "NAND2 of the netlist", "flip-flops (with payload)", "depth"], sr))
    A("Note on the read-out engine at 64 bytes per cycle: the flow keeps 2,580 flip-flops where the engine's response store alone is declared as 8,192 payload bits, so the")
    A("subtraction of the payload does not apply to that row and its gate count is not comparable with the two rows above it. The cause was not established (the")
    A("engine at that width passes every simulation here). The row is shown as it came out and no conclusion is drawn from it.")
    A("")
    # ---- E2
    A("## 2. L1 capacity and working set (package E2)")
    A("")
    A("**What capacity means in this subsystem.** The DMA schedule transfers every operand block from the L1 to the L0 exactly once and every result from the L0 to")
    A("the L1 exactly once (the imported planner refuses to transfer a block twice): reuse of an operand happens in the L0, not in the L1. The L1 is therefore a")
    A("STAGING store between the system side and the PE, and its capacity decides how far the system side can run ahead with operands and how much result data can")
    A("wait to be taken. It is not a cache, and no experiment here treats it as one.")
    A("")
    A("**The experiment.** The data of a run is several times the L1. Nothing is preloaded: an agent on L1 port 1 (`sim/cpp/pe_sim.cpp`, option `l1cap`; BEHAVIOURAL,")
    A("a stand-in for whatever is on the system side) writes operand words through the port's write channel and reads result words through its read channel, at the")
    A("width and pattern of an external interface. Operand regions and result regions are rings inside the L1 (the result ring a quarter of it); an operation waits")
    A("for what frees its region: a refill for the completion of the DMA-IN transfer that read the words before it, a read-out for the completion of the drain of")
    A("the words before it, a DMA-IN transfer for the acknowledgment of its refill (docs/39: a consumer does not touch a destination before its completion). The")
    A("drained words are checked against the functional reference. The WHOLE L1 is in the simulation at every capacity.")
    A("")
    A("**Live working set** (the definition docs/35 asked for): the words in the L1 that somebody still needs at one time: a refill accepted whose DMA-IN transfer is")
    A("not done, a read-out accepted whose drain is not done. Reported as the largest and the mean over the run; it is not the address footprint.")
    A("")
    for stage, title in (("e2t", "2.1 Target scale (64 x 64): 512 KiB, 1 MiB, 2 MiB"), ("e2r", "2.2 Reduced scale (16 x 16): the same in proportion")):
        R = C(f"e_{stage}.csv")
        A(f"### {title}", "")
        if not R:
            A("Not run.", ""); continue
        A(f"`results/pe1_4_closure/e_{stage}.csv`: {counts(R)}. Total cycles; in brackets the cycles the DMA-IN waited for a refill / the read-out waited for a drain.")
        A("")
        caps = []
        for r in R:
            if r["capacity"] not in caps:
                caps.append(r["capacity"])
        exts = []
        for r in R:
            if r["external"] not in exts:
                exts.append(r["external"])
        rows = []
        for b in sorted({r["base"] for r in R}):
            for e in exts:
                row = [f"`{b}`", e]
                v = []
                for c in caps:
                    x = [r for r in R if ok(r) and r["base"] == b and r["external"] == e and r["capacity"] == c and r["hardware"] == REF]
                    if x:
                        row.append(f"{I(x[0]['total_cycles']):,} [{I(x[0]['xs_dma_in_wait_refill_cycles'], 0):,} / {I(x[0]['xs_read_out_wait_drain_cycles'], 0):,}]"); v.append(I(x[0]["total_cycles"]))
                    else:
                        row.append("not passed" if [r for r in R if r["base"] == b and r["external"] == e and r["capacity"] == c and r["hardware"] == REF] else "")
                row.append(f"{(v[0] / v[-1] - 1) * 100:+.1f} %" if len(v) == len(caps) and v[-1] else "")
                rows.append(row)
        A(*table(["workload", "external interface (bytes per cycle)"] + caps + ["smallest against largest"], rows))
        ws = []
        for b in sorted({r["base"] for r in R}):
            for c in caps:
                x = [r for r in R if ok(r) and r["base"] == b and r["capacity"] == c and r["hardware"] == REF and r["external"] == "256 steady"]
                if x:
                    r = x[0]; wb = I(r["l1_bytes"]) // (I(r["operand_ring_words"]) + I(r["result_ring_words"]))
                    ws.append([f"`{b}`", c, f"{I(r['operand_words']) * wb:,}", f"{I(r['result_words']) * wb:,}", f"{(I(r['operand_words']) + I(r['result_words'])) * wb / I(r['l1_bytes']):.1f}", f"{I(r['xs_live_words_max']) * wb:,}", f"{I(r['xs_live_words_mean_x1000']) * wb // 1000:,}",
                               f"{I(r['xs_live_words_max']) * wb / I(r['l1_bytes']) * 100:.0f} %", I(r["xs_refill_wait_ring_full_cycles"])])
        A("Volume and live working set with a steady 256-byte interface (bytes):")
        A("")
        A(*table(["workload", "L1", "operand bytes of the run", "result bytes of the run", "data / L1", "live working set, largest", "live working set, mean", "largest / L1", "cycles a refill waited for ring space"], ws))
        one = [r for r in R if r["hardware"] != REF]
        if one:
            rw = []
            for r in one:
                y = [q for q in R if ok(q) and q["hardware"] == REF and q["base"] == r["base"] and q["capacity"] == r["capacity"] and q["external"] == r["external"]]
                if ok(r) and y:
                    rw.append(round(I(r["total_cycles"]) / I(y[0]["total_cycles"]), 4))
            if rw:
                A(f"Single-port (1RW) banks in the same experiment ({len(rw)} runs): {min(rw)} to {max(rw)} times the cycles of the 1R1W L1, geometric mean {gm(rw)}.")
                A("")
    A("**Reading (what the record supports, and no more).**")
    A("")
    A("1. Where the interface is steady and at least as fast as the matrix consumes and produces, every capacity gives the same cycles.")
    A("2. A capacity gives a lasting benefit when two things hold together: the interface is unavailable for long stretches, and its AVERAGE rate is still enough.")
    A("   Then a larger L1 holds more staged operands, or more results not yet taken, and bridges the gap in every period.")
    A("3. On the operand side, an average rate below the consumption makes every capacity equally slow: no store turns a rate that is too low into one that is enough.")
    A("4. On the result side, a drain that is steadily slower than the production shows a difference between capacities in these runs (the `steady` rows of the")
    A("   result-heavy workload at 128 and 64 bytes per cycle). That difference is the larger result ring filling later: a fixed number of cycles per run, which a")
    A("   longer run would not increase. It is reported and NOT counted as a benefit of capacity.")
    A("5. No benefit of a larger L1 is claimed from the rows that are equal across capacities.")
    A("")
    # ---- E4 classes
    A("## 3. Workload classes of section 11 (package E4)")
    A("")
    R = C("e_e4c.csv")
    if R:
        A(f"`results/pe1_4_closure/e_e4c.csv`: {counts(R)}.")
        A("")
        rows = []
        for r in R:
            if r["experiment"] == "class" and r["hardware"] == REF:
                y = [q for q in R if q["experiment"] == "class" and q["base"] == r["base"] and q["hardware"] != REF]
                rows.append([r["workload_class"], f"`{r['base']}`", r["array"], I(r["total_cycles"]) if ok(r) else "not passed", I(y[0]["total_cycles"]) if y and ok(y[0]) else "not passed", F(r["matrix_utilisation"]), F(r["dma_in_words_per_cycle"]), F(r["dma_out_words_per_cycle"]),
                             r["tile_wait_for_dma_cycles"], r["tile_wait_for_read_out_cycles"]])
        A(*table(["class (section 11)", "workload", "array", "cycles, 1R1W", "cycles, 1RW", "matrix utilisation", "DMA-IN words per cycle", "DMA-OUT words per cycle", "tile wait for DMA-IN", "tile wait for read-out"], rows))
        rows = []
        for r in R:
            if r["experiment"] != "class":
                rows.append([r["workload_class"], r["experiment"].replace("_", " "), f"`{r['base']}`", r["hardware"], I(r["total_cycles"]) if ok(r) else "not passed", F(r["matrix_utilisation"]), r["system_port_words_read"], r["system_port_words_written"],
                             r["tile_wait_for_dma_cycles"], r["tile_wait_for_read_out_cycles"], r["l1_read_outstanding_max"], r["l1_write_outstanding_max"]])
        A("Experiments at the level of a workload (the same classes as protocol scenarios are in docs/41):")
        A("")
        A(*table(["class", "experiment", "workload", "hardware", "cycles", "matrix utilisation", "port 1 words read", "port 1 words written", "tile wait for DMA-IN", "tile wait for read-out", "L1 reads outstanding, largest", "L1 writes outstanding, largest"], rows))
        A("Starvation: with the PE at the last level and port 1 at the first with no gap between its requests, the PE's workload completes under every policy tried")
        A("and port 1 keeps its throughput: the matrix does not ask for the L1 in every cycle, so the adversary of the formal counterexamples (docs/41: a channel that")
        A("always asks) does not arise from this traffic. R2 orders the channels by port and cannot put port 1 above the PE at all. That no starvation was SEEN is not")
        A("a bound: the bounds, and the policies that have none, are the formal results.")
        A("")
    else:
        A("Not run.", "")
    # ---- E4 held out
    A("## 4. The held-out target set (package E4; section 16 of the plan)")
    A("")
    R = C("e_e4h.csv")
    if R:
        ho = man.get("held_out_set", [])
        A(f"`results/pe1_4_closure/e_e4h.csv`: {counts(R)}. {len(ho)} workloads at 64 x 64 were defined in `tools/pe1_4c_wl.py` before any candidate of the closure was compared, and were run")
        A("once per candidate; no parameter, policy, width or capacity was chosen from them. The reference and two candidates: eight 1RW banks, four 1R1W banks.")
        A("")
        hw = []
        for r in R:
            if r["hardware"] not in hw:
                hw.append(r["hardware"])
        rows, rat = [], {h: [] for h in hw}
        for ex in ("held_out", "held_out_with_system_port_traffic", "held_out_pe1_4"):
            for b in [x for i, x in enumerate([r["base"] for r in R if r["experiment"] == ex]) if x not in [r["base"] for r in R if r["experiment"] == ex][:i]]:
                x = {r["hardware"]: r for r in R if r["experiment"] == ex and r["base"] == b}
                ref = I(x[REF]["total_cycles"]) if REF in x and ok(x[REF]) else None
                row = [f"`{b}`", {"held_out": "", "held_out_with_system_port_traffic": "with traffic on port 1", "held_out_pe1_4": "held out in PE-1.4"}[ex], ref or "not passed"]
                for h in hw[1:]:
                    if h in x:
                        v = round(I(x[h]["total_cycles"]) / ref, 4) if ok(x[h]) and ref else "not passed"
                        row.append(v)
                        if isinstance(v, float):
                            rat[h].append(v)
                    else:
                        row.append("")
                row += [F(x[REF]["matrix_utilisation"]) if REF in x else "", (x[REF]["workload_class"] if REF in x else "")[:90]]
                rows.append(row)
        A(*table(["workload", "", "cycles on the reference"] + [h + " / reference" for h in hw[1:]] + ["matrix utilisation (reference)", "classes"], rows))
        A(*table(["candidate", "runs", "cycles against the reference: smallest", "largest", "geometric mean"], [[h, len(rat[h]), min(rat[h]) if rat[h] else "", max(rat[h]) if rat[h] else "", gm(rat[h])] for h in hw[1:]]))
        bad = [r for r in R if not ok(r)]
        A("Every legal workload completed; there is no timeout to classify." if not bad else "**Not passed** (each one classified; none is left out of the tables above):")
        A("")
        for r in bad:
            A(f"- `{r['id']}`: {r['errors'][:300]}")
        if bad:
            A("")
    else:
        A("Not run.", "")
    # ---- E4 policies
    A("## 5. Arbitration (package E4; section 10 of the plan)")
    A("")
    R = C("e_e4p.csv")
    if R:
        A(f"`results/pe1_4_closure/e_e4p.csv`: {counts(R)}.")
        A("")
        A("### 5.1 L1 policies with continuous traffic on the second port (eight 1RW banks)")
        A("")
        A("R4 is the fourth policy section 10 asks for: an urgent bit (level 0) and round robin, `rtl/l1/l1_arb4.v`, EXPERIMENTAL. Cycles of the PE's workload; in brackets")
        A("the words port 1 read and wrote in that time.")
        A("")
        P = [r for r in R if r["experiment"] == "l1_policy"]
        pol, lv = [], []
        for r in P:
            if r["policy"] not in pol:
                pol.append(r["policy"])
            if r["levels"] not in lv:
                lv.append(r["levels"])
        for l in lv:
            rows = []
            for b in sorted({r["base"] for r in P}):
                row = [f"`{b}`"]
                for p in pol:
                    x = [r for r in P if r["base"] == b and r["policy"] == p and r["levels"] == l]
                    row.append(f"{I(x[0]['total_cycles']):,} [{I(x[0]['system_port_words_read'], 0):,} / {I(x[0]['system_port_words_written'], 0):,}]" if x and ok(x[0]) else "not passed")
                rows.append(row)
            A(f"Levels: {l}.", "")
            A(*table(["workload"] + pol, rows))
        fr = []
        for p in pol:
            for l in lv:
                x = [r for r in P if ok(r) and r["policy"] == p and r["levels"] == l]
                if x:
                    fr.append([p, l, sum(I(r["l1_read_bank_wait_cycles"], 0) for r in x), sum(I(r["l1_write_bank_wait_cycles"], 0) for r in x), sum(I(r["system_port_read_bank_wait_cycles"], 0) for r in x), sum(I(r["system_port_write_bank_wait_cycles"], 0) for r in x),
                               sum(I(r["system_port_words_read"], 0) + I(r["system_port_words_written"], 0) for r in x), gm([I(r["total_cycles"]) / I([q for q in P if q["base"] == r["base"] and q["policy"] == "R1 round robin" and q["levels"] == l][0]["total_cycles"]) for r in x])])
        A("Fairness by client class, summed over the workloads (cycles a channel asked for a bank and was not granted):")
        A("")
        A(*table(["policy", "levels", "PE read channel waits", "PE write channel waits", "port 1 read channel waits", "port 1 write channel waits", "port 1 words moved", "PE cycles against R1 (geometric mean)"], fr))
        ar = []
        for nc in (2, 4, 6):
            for n in ("R1", "R2", "R3", "R4"):
                r = syn.get(f"e4_arb_{n}_c{nc}")
                if r and r.get("nand2"):
                    ar.append([n, nc, f"{float(r['nand2']):,.0f}", r["flip_flops"], r["depth_nand2"]])
        if ar:
            A("The arbiter of one bank (SYNTHESIZED; R3 with bound 16):")
            A("")
            A(*table(["policy", "channels", "NAND2 of the netlist", "flip-flops", "depth (NAND2 levels)"], ar))
        xb = [[n, f"{float(syn[j]['ge_high_without_payload']):,.0f}", syn[j]["control_and_metadata_flip_flops"], syn[j]["depth_nand2"]] for n, j in (("R1", "e4_xbar_R1_1rw_wb64"), ("R3", "e4_xbar_R3_1rw_wb64"), ("R4", "e4_xbar_R4_1rw_wb64")) if syn.get(j, {}).get("nand2")]
        if xb:
            A("The interconnect of eight 1RW banks, two ports, 64-byte words (SYNTHESIZED):")
            A("")
            A(*table(["policy", "logic without payload (GE)", "control flip-flops", "depth (NAND2 levels)"], xb))
        A("Formal (docs/41, `formal/pe1_4c.py` group `arb4`): R4 is safe and an urgent channel is granted within NC - 1 cycles of becoming urgent, by induction; a channel that")
        A("is not urgent has no bound (the expected counterexample is found). R3 bounds every channel by BND + NC - 1 cycles. So R4 trades the bound for the ages.")
        A("")
        A("### 5.2 The two held-out regressions of PE-1.3 with the RTL L1")
        A("")
        A("In PE-1.3, on the behavioural L1, `h64_split_post_b4` and `h16_resident_post_b4` were slower under the L0 read policy R3 than under R1. The same bases on the closed")
        A("path with the RTL L1 (total cycles):")
        A("")
        G = [r for r in R if r["experiment"] == "pe1_3_regression"]
        rows = []
        for b in sorted({r["base"] for r in G}):
            for h in sorted({r["hardware"] for r in G}):
                row = [f"`{b}`", h]
                v = {}
                for p in ("R0", "R1", "R3"):
                    x = [r for r in G if r["base"] == b and r["hardware"] == h and r["l0_read_policy"] == p]
                    v[p] = I(x[0]["total_cycles"]) if x and ok(x[0]) else None
                    row.append(v[p] if v[p] else ("not passed: " + (x[0]["errors"][:80] if x else "")))
                row.append(round(v["R3"] / v["R1"], 4) if v.get("R3") and v.get("R1") else "")
                rows.append(row)
        A(*table(["workload", "L1", "L0 read policy R0", "R1", "R3", "R3 / R1"], rows))
    else:
        A("Not run.", "")
    A("Reproduce: `python3 tools/pe1_4c_dse.py manifest`, `python3 tools/pe1_4c_dse.py run e1r e1t e2r e2t e4c e4h e4p`, `python3 synth/pe1_4c.py`, `python3 tools/pe1_4c_e_report.py`.")
    return "\n".join(L) + "\n"


def main():
    t = build()
    if "--check" in sys.argv:
        ok_ = os.path.exists(DOC) and open(DOC).read() == t
        print("docs/44 " + ("up to date" if ok_ else "NOT up to date")); return 0 if ok_ else 1
    open(DOC, "w").write(t); print(f"docs/44 written ({t.count(chr(10))} lines)"); return 0


if __name__ == "__main__":
    sys.exit(main())
