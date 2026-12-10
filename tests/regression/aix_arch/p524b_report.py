#!/usr/bin/env python3
"""Phase 5.2.4b report generator (docs/55): everything from the saved raw data, no simulation.

    python3 tb/p524b_report.py    reads results/phase5_2_4b/{workloads/**, predictions.json, schedules.json, rtl_tests.json, earlier_phases.json, synth.json}
                                  writes summary.csv / summary.json, analysis.md, report.html, plots/*.svg, traces/*.json, manifest.json

Deterministic; no third-party packages. Evidence labels as in the brief.
"""
from __future__ import annotations

import csv, gzip, hashlib, html, json, math, os, re, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(__file__))
import p521_report as P1  # noqa: E402
import p521_svg as G  # noqa: E402
import p522_report as R2  # noqa: E402
import p524a_report as R4  # noqa: E402
import p524b as B  # noqa: E402
from p521_svg import Svg, Plot, fmt  # noqa: E402

OUT = B.OUT
Doc = P1.Doc
pct, sgn, dist = P1.pct, R2.sgn, R2.dist
W = B.workloads()
sch = B.sch
WLNAME = {"fresh": "FULL fresh", "resident": "FULL resident weights", "actstat": "FULL resident activations", "weights4": "FULL four weight blocks", "split_fresh": "SPLIT fresh", "split_resident": "SPLIT resident weights",
          "chain_res": "FULL chain, resident weights", "chain_fresh": "FULL chain, fresh weights", "s32_fresh": "32x32 FULL fresh", "s32_resident": "32x32 FULL resident", "t64_fresh": "64x64 FULL fresh",
          "t64_resident": "64x64 FULL resident weights", "t64_split_fresh": "64x64 SPLIT fresh", "t64_split_resident": "64x64 SPLIT resident weights", "t64_chain_res": "64x64 FULL chain, resident weights"}
ORGLAB = {"b4x64": "4 x 64 1R1W", "b4x64_sp_wf": "4 x 64 single-port", "b8x64": "8 x 64 1R1W", "b8x64_sp_wf": "8 x 64 single-port"}
FOLD = [("compute", ["COMPUTE"], "compute"), ("wait for the DMA (block not in L0)", ["WAIT_DMA"], "m0"), ("wait operand (loading from L0)", ["WAIT_OPERAND", "WAIT_L0_RESPONSE", "WAIT_OPERAND_SOURCE", "WAIT_FEEDER_WRITE", "WAIT_MEMORY_PORT"], "operand"),
        ("wait accumulator", ["WAIT_ACC_CONTEXT", "WAIT_ACC_ROW"], "acc"), ("result path / L0 write backpressure", ["WAIT_RESULT_FIFO", "DOWNSTREAM_BACKPRESSURE"], "result"),
        ("converter", ["CONVERTER_CONFLICT"], "m2"), ("dependency", ["DEPENDENCY"], "m1"), ("mode / other", ["MODE_TRANSITION", "INJECTED_STALL", "OTHER"], "ctrl"), ("drain tail, idle, unused", ["DRAIN_TAIL", "IDLE", "UNUSED"], "idle")]


class Run(R4.Run):
    def __init__(self, d):
        super().__init__(d)
        self.dma, self.resd, self.ph, self.sc_ = self.s["dma"], self.s["residency"], self.s["phases"], self.s["schedule"]
        self.entry = self.config["schedule"]["policy"]
        self.rate = self.config["dma"]["link_bytes_per_cycle_target_equivalent"]
        self._dtx = None

    @property
    def dtx(self):
        if self._dtx is None:
            self._dtx = self._gz("dma_transactions.csv.gz")
        return self._dtx

    def cls(self, name, p=None):
        return sum(self.s["stall_5_2_4"][str(q)][name] for q in ((p,) if p is not None else self.parts))

    tm = property(lambda self: self.sc_["analytic"]["matrix_interval"])
    steady = property(lambda self: self.ph["steady_interval"])
    sutil = property(lambda self: self.ph["steady_matrix_utilization"])

    def words(self):
        """bank words per round: operand reads, result writes, DMA writes"""
        return self.l0["read_words"] / self.rounds, self.wb["words"] / self.rounds, self.dma["words"] / self.rounds

    def bank_floor(self):
        """interval the banks allow: 1R1W: max(reads, writes) / banks; single-port: (reads + writes) / banks [ANALYTICAL on TRACE_DERIVED counts]"""
        r, v, d = self.words()
        nb, c = self.config["l0"]["NB"], self.config["l0"]
        return (max(r, v + d) if c["TP"] else (r + v + d)) / nb * c["ACC"]

    def floor(self):
        return max(self.tm, self.sc_["analytic"]["link_interval"] or 0, self.bank_floor())


def load():
    D = {}
    for dp, dn, fn in sorted(os.walk(os.path.join(OUT, "workloads"))):
        if "config.json" in fn:
            r = Run(dp)
            D[r.id] = r
    return D


def rid(wl, rate=64, org="b4x64", s=None, lanes=None, warm=False, cap=None):
    return B.run_id(dict(workload=wl, org=org, sched=s or sch(), rate=rate, lanes=lanes, warm=warm, cap=cap))


def summary_rows(D, PR):
    rows = []
    for i, r in sorted(D.items(), key=lambda kv: (list(B.STAGES).index(kv[1].stage), kv[0])):
        p = PR["runs"].get(f"{r.id}/{r.cfg}") or {}
        c, dm, rs, ph, an = r.config, r.dma, r.resd, r.ph, r.sc_["analytic"]
        rw, vw, dw = r.words()
        rows.append(dict(stage=r.stage, run_id=r.id, workload=r.wl, scenario=c["scenario"], organisation=r.org, array=f"{c['array']['R']}x{c['array']['C']}", held_out=r.held, passed=r.s["passed"], consistent=r.s["consistent"],
                         schedule=B.sname(r.entry), slots=r.sc_["slots"], release=r.sc_["release"], order=r.sc_["order"], start="warm" if r.sc_["warm"] else "cold",
                         link_bytes_per_cycle_target=r.rate, link_bytes_per_cycle=dm["link_bytes_per_cycle"], dma_lanes=dm["lanes"], link_ready_bytes=dm["link_ready_bytes"],
                         cycles=r.cycles, tiles=len(r.tiles), matrix_utilization=round(r.util, 5), startup_cycles=ph["startup_cycles"], steady_interval=None if ph["steady_interval"] is None else round(ph["steady_interval"], 3),
                         steady_matrix_utilization=None if ph["steady_matrix_utilization"] is None else round(ph["steady_matrix_utilization"], 5), final_drain_cycles=ph["final_drain_cycles"],
                         matrix_interval=an["matrix_interval"], link_interval=None if an["link_interval"] is None else round(an["link_interval"], 3), bank_interval=round(r.bank_floor(), 3), analytic_floor=round(r.floor(), 3),
                         dma_transfers=dm["transfers"], initial_transfers=dm["initial_transfers"], initial_resident_bytes=dm["initial_resident_bytes"], dma_physical_bytes=dm["physical_bytes"], dma_payload_bytes=dm["payload_bytes"],
                         dma_bytes_per_cycle=round(dm["bytes_per_cycle"], 3), dma_share_of_link=round(dm["share_of_link"], 4), dma_lane_wait_cycles=dm["lane_wait_cycles"], dma_link_limited_cycles=dm["link_limited_cycles"],
                         dma_no_region_cycles=dm["no_region_cycles"], wait_dma_cycles=sum(dm["wait_dma_cycles"]), resident_bytes_mean=round(dm["resident_bytes_mean"], 1), resident_bytes_max=dm["resident_bytes_max"],
                         operand_slot_bytes=dm["operand_bytes_capacity"], times_l0_capacity=round(dm["times_l0_capacity"], 3), operand_uses=rs["operand_uses"], l0_loads=rs["l0_load_count"], context_reuses=rs["context_reuses"], reloads=rs["reloads"],
                         operand_bytes_read_from_l0=rs["operand_bytes_read_from_l0"], blocks_resident_ahead_mean=dm["blocks_resident_ahead_at_load_start"]["mean"], cycles_in_l0_before_first_read_median=dm["cycles_in_l0_before_first_read"]["median"],
                         read_words_per_round=round(rw, 2), result_words_per_round=round(vw, 2), dma_words_per_round=round(dw, 2), wb_lane_wait_cycles=r.wb["lane_wait_cycles"], result_fifo_full_cycles=r.wb["fifo_full_cycles"],
                         total_physical_bytes_per_cycle=round(r.traffic["total_physical_bytes_per_cycle"], 3), predicted_cycles=p.get("cycles"), prediction_error_cycles=None if "cycles" not in p else r.cycles - p["cycles"],
                         dir=os.path.relpath(r.dir, OUT)))
    return rows


def stall_bars(groups, title):
    n = sum(len(g[1]) for g in groups)
    LX, PW, RH = 330, 640, 18
    s = Svg(LX + PW + 60, 66 + RH * n + 12 * len(groups) + 30, title)
    s.legend(10, 14, [(c, n_) for n_, _, c in FOLD[:5]], gap=10)
    s.legend(10, 30, [(c, n_) for n_, _, c in FOLD[5:]], gap=10)
    y = 50
    for gl, bars in groups:
        s.text(4, y + 9, gl, 11, "ink", weight="600")
        y += 12
        for lab, r, p in bars:
            st = r.s["stall_5_2_4"][str(p)]
            tot = sum(st.values())
            s.text(LX - 8, y + RH - 6, lab, 10, "ink2", "end")
            x = LX
            for name, cl, col in FOLD:
                v = sum(st.get(c, 0) for c in cl)
                w = PW * v / tot
                if w > 0:
                    s.rect(x + 1, y + 2, max(w - 2, 0.6), RH - 5, col, f"{lab}: {name} {v:,} cycles ({100 * v / tot:.1f} % of {tot:,})", rx=2)
                    if w > 34:
                        s.text(x + w / 2, y + RH - 6, f"{100 * v / tot:.0f} %", 9, "ink", "middle")
                x += w
            y += RH
    pl = Plot(s, LX, y, PW, 0, (0, 100), (0, 1)); pl.xaxis(label="share of the simulated cycles of the partition, %", n=10)
    return s


def occupancy(runs, labels, title, window):
    """operand bytes resident in L0 and the DMA's words per cycle over a window of cycles, with the compute starts"""
    x0, x1 = window
    LX, PW, RH = 250, 780, 50
    s = Svg(LX + PW + 30, 40 + (RH + 24) * len(runs) + 30, title)
    s.legend(10, 14, [("m0", "operand bytes resident in L0 (share of the slots)"), ("m1", "DMA words written per cycle"), ("result", "a partition waits for the DMA"), ("ink", "compute start of a tile")], gap=12)
    y = 30
    bits = lambda v: bin(int(v)).count("1")
    for r, lab in zip(runs, labels):
        s.text(4, y + 14, lab, 11, "ink", weight="600")
        s.text(4, y + 28, f"{r.cycles:,} cycles, steady interval {r.steady:.1f}", 10, "ink2")
        cap = r.dma["operand_bytes_capacity"]
        pl = Plot(s, LX, y, PW, RH, (x0, x1), (0, 1))
        s.rect(LX, y, PW, RH, "grid", opacity=0.25)
        cx = [c for c in r.cx if x0 <= int(c["cycle"]) < x1]
        w = PW / (x1 - x0)
        nl = max(1, r.dma["lanes"])
        for c in cx:
            t = int(c["cycle"])
            g = bits(c["dma_lane_grant"])
            if g:
                s.rect(pl.X(t), y + RH + 2, max(w - 0.2, 0.4), 2 + 1.5 * g, "m1")
            if int(c["dma_wait"]):
                s.rect(pl.X(t), y - 4, max(w - 0.2, 0.4), 3, "result")
        pl.steps([(int(c["cycle"]), min(1.0, int(c["resident_bytes"]) / cap)) for c in cx], stroke="m0", end=x1, width=1.4)
        for t_ in r.tiles:
            cs = t_.get("compute_start_cycle")
            if cs is not None and x0 <= cs < x1:
                s.line(pl.X(cs), y, pl.X(cs), y + RH, "ink", 0.8)
        y += RH + 24
    pl = Plot(s, LX, y - 12, PW, 0, (x0, x1), (0, 1)); pl.xaxis(label="cycle", n=8)
    return s


# ---------------------------------------------------------------- the report

def build(D, PR):
    d = Doc()
    g = lambda i: D.get(i)
    rd = lambda n: json.load(open(os.path.join(OUT, n))) if os.path.exists(os.path.join(OUT, n)) else None
    RT, SY, EP, SC = rd("rtl_tests.json"), rd("synth.json"), rd("earlier_phases.json"), rd("schedules.json")
    rows = summary_rows(D, PR)
    withp = [(r, PR["runs"][f"{r.id}/{r.cfg}"]) for r in D.values() if f"{r.id}/{r.cfg}" in PR["runs"]]
    same = lambda r, p: (p["cycles"] == r.cycles and p["compute_starts"] == [t["compute_start_cycle"] for t in r.tiles] and p["completions"] == [t["completion_cycle"] for t in r.tiles]
                         and p["dma_done_cycles"] == [int(x["done_cycle"]) for x in r.dtx])
    exact = [r for r, p in withp if same(r, p)]
    held = [r for r, p in withp if p["held_out"]]
    heldx = [r for r in held if r in exact]
    N = lambda v, nd=0: "n/a" if v is None else f"{v:,.{nd}f}"
    P = lambda v, nd=1: sgn(v, nd)
    X = dict(g=g, rows=rows, RT=RT, SY=SY, EP=EP, SC=SC, exact=exact, held=held, heldx=heldx, withp=withp, N=N, P=P)
    d.h(1, "AIX v2 Phase 5.2.4b: DMA Refill, Operand Residency and Compiler-Generated Schedules")
    d.p("Generated by `tb/p524b_report.py` from the raw profiling data in `results/phase5_2_4b/workloads/` "
        f"({len(D)} RTL runs), the predictions committed before those runs, the schedules, the correctness records and the synthesis results. Method and definitions: `docs/55-phase524b-dma-residency-schedules.md`. "
        "Evidence labels: **RTL_SIMULATED** (Verilator), **TRACE_DERIVED**, **CYCLE_SIMULATED** (control-only cycle model), **ANALYTICAL**, **SYNTHESIZED** (Yosys, generic gates), **ASSUMPTION**. "
        "The L0 banks are behavioural memories behind a macro-shaped interface and the link is a rate: no SRAM macro, no timing closure, no area or power, and nothing about what delivers the link rate is claimed. "
        "Sizes are given at the target (64x64, 256-byte bus, 256 KiB L0, 64-byte words); a 16x16 run uses the same organisation scaled by four in bytes ('target-equivalent'). Link rates are always quoted at the target. "
        "In every run L0 starts without operands unless the run is marked warm, every operand block read was brought in by the DMA during the run, and the results are written back into L0. "
        "This is milestone **b** of five; the L0 architecture is not frozen here.")
    sections(d, D, PR, X)
    return d, rows


def rtab(d, D, runs, caption, extra=None, label="RTL_SIMULATED / ANALYTICAL"):
    N = lambda v, nd=0: "n/a" if v is None else f"{v:,.{nd}f}"
    hdr = ["Workload", "Organisation", "Schedule", "Slots", "Link, B/cycle", "DMA lanes (B/cycle)", "Start", "Cycles", "Startup", "Steady interval", "Matrix interval", "Link bound", "Bank bound", "Above the floor", "Steady matrix utilization",
           "DMA delivers, B/cycle", "... of the link", "DMA words waiting for a bank, lane-cycles", "Link-limited cycles", "No free region, cycles", "Partitions wait for the DMA, cycles", "Blocks resident ahead (mean)"]
    rws = []
    for r in runs:
        if r is None:
            continue
        an = r.sc_["analytic"]
        rws.append([WLNAME.get(r.wl, r.wl), r.org, B.sname(r.entry), r.sc_["slots"], N(r.rate), f"{r.dma['lanes']} ({N(r.dma['lanes'] * r.config['l0']['WB'] * r.sc)})" + (f", {N(r.dma['link_ready_bytes'] * r.sc)} B ready" if r.config["schedule"] and r.id.count("_cap") else ""),
                    "warm" if r.sc_["warm"] else "cold", N(r.cycles), N(r.ph["startup_cycles"]), N(r.steady, 1), an["matrix_interval"], N(an["link_interval"], 1), N(r.bank_floor(), 1), sgn(r.steady / r.floor() - 1),
                    pct(r.sutil), N(r.dma["bytes_per_cycle"] * r.sc, 1), pct(r.dma["share_of_link"]), N(r.dma["lane_wait_cycles"]), N(r.dma["link_limited_cycles"]), N(r.dma["no_region_cycles"]), N(sum(r.dma["wait_dma_cycles"])),
                    N(r.dma["blocks_resident_ahead_at_load_start"]["mean"], 2)])
    d.table(hdr, rws, caption, label)


def sections(d, D, PR, X):
    g, N, P, RT, SY, EP, SC = X["g"], X["N"], X["P"], X["RT"], X["SY"], X["EP"], X["SC"]
    exact, held, heldx, withp = X["exact"], X["held"], X["heldx"], X["withp"]
    I = rid
    npass = sum(r.s["passed"] for r in D.values()); ncons = sum(bool(r.s["consistent"]) for r in D.values())
    RATES = B.RATES
    tf, tr_, tsf, tsr, tc = "t64_fresh", "t64_resident", "t64_split_fresh", "t64_split_resident", "t64_chain_res"

    def need(wl, org="b4x64", lanes=None, cap=None):
        """the lowest link rate of the sweep at which the steady interval is within 2 % of the matrix interval, or None"""
        for r_ in RATES:
            r = g(I(wl, r_, org, lanes=lanes, cap=cap))
            if r is not None and r.steady <= 1.02 * r.tm:
                return r_
        return None

    # ------------------------------------------------------------ engineering summary
    d.h(2, "Engineering summary")
    r64, r256 = g(I("resident", 64)), g(I("resident", 256))
    f64, f256, f256_8 = g(I("fresh", 64)), g(I("fresh", 256)), g(I("fresh", 256, "b8x64"))
    t_r64, t_r128, t_f64, t_f256, t_c64 = g(I(tr_, 64)), g(I(tr_, 128)), g(I(tf, 64)), g(I(tf, 256)), g(I(tc, 64))
    t_f172, t_f172w = g(I(tf, 172)), g(I(tf, 172, lanes=4, cap=4096))
    t_s256, f256_4s, f256_8s = g(I(tsf, 256)), g(I("fresh", 256, "b4x64_sp_wf")), g(I("fresh", 256, "b8x64_sp_wf"))
    nv, cp = g(I("resident", 172, s=sch("naive"))), g(I("resident", 172))
    tmin = min(r.dma["times_l0_capacity"] for r in D.values() if "chain" not in r.wl)
    tmax = max(r.dma["times_l0_capacity"] for r in D.values())
    L = [
        f"**{len(D)} RTL runs, {npass} pass bit-exact with every L0 word checked at the end, {ncons} with consistent raw data; {len(exact)} of {len(withp)} equal the predictions committed beforehand in total cycles, every tile's compute "
        f"start and completion, and the cycle every DMA transfer completes, the {len(heldx)} of {len(held)} held-out configurations included** (section 11). In every run the operand blocks are distinct and are brought into L0 by the "
        f"DMA while the run executes: {N(tmin, 1)} to {N(tmax, 1)} times the L0 capacity per workload (the chains, by construction, need only their weights).",
        "**The plan's 64 bytes per cycle does not sustain the matrix in any scenario that takes its activations from the DMA.** At the 64x64 target with K = 128: " + (
            f"resident weights with fresh activations reach {pct(t_r64.sutil)} steady matrix utilization at 64 B/cycle (interval {N(t_r64.steady, 0)} against a matrix interval of {t_r64.tm}) and {pct(t_r128.sutil)} at 128; "
            f"fresh operands {pct(t_f64.sutil)} at 64 and {pct(t_f256.sutil)} at 256. Only the chain, whose activations are the previous tile's results, is independent of the link "
            f"({pct(t_c64.sutil)} at 64, limited by the dependency, section 4)." if all((t_r64, t_r128, t_f64, t_f256, t_c64)) else ""),
        "**What the DMA delivers is less than the link rate when it shares the banks' write time.** The result writer has priority (phase 5.2.4a); while a tile's rows are written, a four-bank L0 has no write slot left. " + (
            f"At the target with fresh operands a 172 B/cycle link delivers {N(t_f172.dma['bytes_per_cycle'], 0)} B/cycle through three lanes, and {N(t_f172w.dma['bytes_per_cycle'], 0)} through four lanes with 4 KiB ready at the link. "
            if t_f172 and t_f172w else "") + "The link's rate has to be met with physical write width and bank write time to spare, and with data waiting at the link (sections 5 and 7).",
        "**With operands refilled as fast as they are read, the write side is as loaded as the read side.** Every byte the feeder reads was written by the DMA first, and the results are written as well: writes per round = reads + results. " + (
            f"For FULL tiles with fresh operands that is exactly what four write ports have: at the target, 4 x 64 1R1W reaches {N(t_f256.steady, 1)} cycles at 256 B/cycle against a matrix interval of {t_f256.tm} "
            f"(bank bound {N(t_f256.bank_floor(), 1)}), with nothing to spare. For independent SPLIT with fresh operands it is more than they have: {N(t_s256.steady, 1)} cycles (bank bound {N(t_s256.bank_floor(), 1)}). At 16x16 scale, "
            f"fresh FULL at 256 B/cycle: 4 x 64 1R1W {N(f256.steady, 1)}, 4 x 64 single-port {N(f256_4s.steady, 1)}, 8 x 64 single-port {N(f256_8s.steady, 1)}, 8 x 64 1R1W {N(f256_8.steady, 1)} against {f256.tm} (section 8). "
            if all((f256, f256_8, f256_4s, f256_8s, t_f256, t_s256)) else "") + "Resident weights halve the DMA's share and fit four 1R1W banks with room.",
        "**A schedule has to know two things: which tile actually reads a block from L0, and when a slot is free.** " + (
            f"The compiler-generated schedule (double buffering, a slot released when its block is in an operand context) against the naive one (one round's operands in L0): {N(cp.steady, 1)} against {N(nv.steady, 1)} cycles steady "
            f"interval for resident weights at 172 B/cycle; more than two rounds of slots change nothing measurable (section 6). " if nv and cp else "") +
        "Overwrite protection is the transfer's precondition (the tile whose acceptance frees the slot); four kinds of broken schedule are all caught by the bench's residency checks (section 2).",
        ("**Cost [SYNTHESIZED]:** the DMA client is " + f"{N(SY['dma']['wb64_l1']['ge_low'])} - {N(SY['dma']['wb64_l1']['ge_high'])} gate equivalents with one lane and {N(SY['dma']['wb64_l4']['ge_low'])} - "
         f"{N(SY['dma']['wb64_l4']['ge_high'])} with four (section 12)." if SY else "**Cost:** section 12."),
        "**Not in this milestone:** result FIFO depth and converter contention (c), vector-unit traffic (d), the concurrent system (e); what delivers the link rate; a compiler back end. No change to the engine, row ownership, "
        "operand-context lifetime or K blocking. Milestone 5.2.4c has not been started.",
    ]
    d.ul(L)

    # ------------------------------------------------------------ 1
    d.h(2, "1. What was built and how it is compared")
    d.ul([
        "**`rtl/l0/l0_dma.v`**: the DMA refill client, the second of three write clients of the banked L0 (result writer, DMA, background writer, in that priority). A transfer is a run of words; up to `lanes` words per cycle come "
        "from the link; each waits in a lane register until its bank grants it.",
        "**`model/aixv2/l0s.py`**: the tile scheduler. Slots in L0, one transfer per block instance in the order the tiles need them, a precondition per transfer (the tile whose acceptance frees the slot), prefetch by having more slots "
        "than one round needs. A tile reads a block from L0 only if the tile before it in its partition used another block of that kind; otherwise the engine still holds it (operand-context residency).",
        "**Bench**: executes the scheduler's files (operand-load schedule, transfer list with data, result map, start image). A link of a given rate feeds the DMA; a tile waits (`WAIT_DMA`) until its blocks are in L0 or in a context. "
        "It is not told which tiles reuse a context; it checks that no block is read before its transfer is done and that no transfer starts on a slot somebody is reading.",
        "**Three intervals bound a run** and every table shows them: the matrix interval K + N - 1; the link bound (bytes the schedule transfers per round / link rate); the bank bound (words per round the banks must read and write / banks, "
        "section 3). 'Above the floor' is the measured steady interval over the largest of the three. The link and bank bounds are averages over the run and include one-time transfers (a resident weight block), so a steady interval "
        "can lie slightly below them.",
        "**Startup, steady state, final drain** are separated: startup is cycle 0 to the first compute start; the steady interval runs from the fourth tile of a partition to its last; matrix utilization is quoted for that span.",
    ])
    hdr = ["Workload", "Scenario", "Array", "Tiles", "Shape M x K x N", "Operand bytes through the DMA", "... times the L0 capacity", "Transfers", "L0 loads / context reuses", "DMA bytes per round", "Result bytes per round", "What it is"]
    rws = []
    for wl in W:
        r = next((x for x in D.values() if x.wl == wl and B.sname(x.entry) == "compiler" and not x.sc_["warm"]), None)
        if r is None:
            continue
        c = r.config
        rws.append([f"`{wl}`", c["scenario"], c["array"]["R"], c["workload"]["tiles"], "; ".join(f"{m} x {k} x {n}" for m, k, n in c["workload"]["tile_shapes_m_k_n"]), N(r.dma["physical_bytes"] * r.sc), N(r.dma["times_l0_capacity"], 2),
                    r.dma["transfers"], f"{r.resd['l0_load_count']} / {r.resd['context_reuses']}", N(r.sc_["analytic"]["dma_bytes_per_round"] * r.sc), N(r.wb["payload_bytes"] / r.rounds * r.sc), W[wl]["why"]])
    d.table(hdr, rws, "The workloads (compiler schedule, cold start). Bytes target-equivalent. No block is in L0 at the start; no pool: every block is distinct.", "TRACE_DERIVED")

    # ------------------------------------------------------------ 2
    d.h(2, "2. Correctness")
    if RT:
        u, e, mu = RT["regress"]["unit_dma"], RT["regress"]["engine"], RT.get("mutants")
        d.p(f"**DMA unit bench** (`tb/l0/tb_dma.sv`): {u['runs']} runs ({u['parameter_sets']} parameter sets x 5 stimulus settings), {u['failing']} failing; {N(u['transfers'])} transfers, {N(u['dma_words'])} words, "
            f"{N(u['competitor_words'])} words of a competing writer with and without priority over the DMA, {N(u['reads'])} reads. Checked: the DMA takes at most what the link offers and what its free lanes hold "
            f"({N(u['cycles_with_fewer_words_taken_than_offered'])} cycles with fewer words taken than offered, {N(u['cycles_with_all_lanes_filled'])} with every lane filled); every word written is a word of the transfer in progress, at its "
            "address, with its data, once; the done pulse once per transfer, in order, in the cycle the last word is granted, with every word of the transfer in the reference memory; reads return the reference; conservation; the final "
            "memory. [RTL_SIMULATED]")
        d.p(f"**Engine with DMA refill and result writeback** (8x8, L0 of 4 KiB): {e['runs']} runs on ten combinations of L0, schedule and link, {e['failing']} failing: {N(e['tiles'])} tiles, {N(e['dma_transfers'])} transfers, "
            f"{N(e['dma_words'])} DMA words (up to {N(e['operand_bytes_over_l0_capacity_max'], 1)} times the L0 capacity in a run), {N(e['l0_loads'])} L0 loads and {N(e['context_reuses'])} context reuses, "
            f"{N(e['wait_dma_cycles'])} cycles of partitions waiting for the DMA, {N(e['chained_tiles'])} chained tiles. Random shapes in two workloads, special values in two (one a chain with fresh weights). "
            f"The cycle model was compared on the {e['model_compared']} runs with fixed shapes, including the completion cycle of every transfer: {e['model_differs']} differ. [RTL_SIMULATED / CYCLE_SIMULATED]")
        if mu:
            d.p(f"**Seeded bugs**: {mu['seeded']} in `rtl/l0/l0_dma.v`, {mu['detected']} detected. **Broken schedules** on the unchanged RTL: {mu['broken_schedules']}, {mu['broken_schedules_detected']} detected. "
                f"All as expected: {mu['all_as_expected']}.")
            d.table(["Seeded bug or broken schedule", "Outcome"], [[l.split(": detected")[0].split(": not detected")[0], ("detected: " + l.split("detected (")[1].rstrip(")")[:150]) if "detected (" in l else "not detected"]
                                                                    for l in mu["results"] + mu["schedule_results"]], "Seeded bugs in the DMA client, broken schedules, and the first check that fails.", "RTL_SIMULATED")
    if EP:
        d.p("**Earlier phases on the changed sources**: " + "; ".join(f"{c['what']}: {'pass' if c['exit_code'] == 0 else 'FAIL'}" for c in EP["checks"]) +
            f"; a sample of {len(EP['phase5_2_4a_sample'])} phase-5.2.4a runs re-simulated on the changed bench: {sum(x['equal'] for x in EP['phase5_2_4a_sample'])} with the committed cycles. [RTL_SIMULATED]")
    nrd = sum(1 for r in D.values() if r.s["consistency"]["read_only_after_transfer"]); now_ = sum(1 for r in D.values() if r.s["consistency"]["overwrite_only_after_release"])
    d.table(["Check asked for by the review", "Where it is verified", "Status"], [
        ["DMA overwrite prevention", f"bench: a transfer's descriptor is issued only after the tile that frees its slot was accepted (true for every transfer of {now_} of {len(D)} runs, from the transfer records); "
                                     "a transfer that starts on a slot whose block a tile is reading is an error (caught for two broken schedules)", "verified"],
        ["Live operand protection", f"bench: a descriptor for a block that is not L0-resident is an error; every block's first read is after its transfer completed in {nrd} of {len(D)} runs; the results are bit-exact", "verified"],
        ["No lost or duplicated transaction, request conservation", "every DMA word against the transfers' words (exactly once); words taken = words written = words scheduled; all transfers done; final L0 image", "verified"],
        ["Producer - consumer chaining under DMA refill", "chains with resident and with fresh weights; the chained block has no transfer and no slot", "verified"],
        ["Arbitration fairness", "fixed priority by design (result writer, DMA, background writer): the DMA can be starved by result rows and is, measurably (section 5); bounded because result rows are bounded by the matrix", "by design"],
        ["Result FIFO backpressure", "unchanged from phase 5.2.4a (depth 4); the sweep is 5.2.4c", "5.2.4c"],
    ], "The correctness list of the review against this milestone.")
    sections2(d, D, PR, X, need)


def sections2(d, D, PR, X, need):
    g, N, P, SY = X["g"], X["N"], X["P"], X["SY"]
    I = rid
    RATES = B.RATES
    tf, tr_, tsf, tsr, tc = "t64_fresh", "t64_resident", "t64_split_fresh", "t64_split_resident", "t64_chain_res"

    # ------------------------------------------------------------ 3
    d.h(2, "3. What the link and the banks must carry: the arithmetic")
    d.p("Per round (one tile in FULL mode, one tile per partition in SPLIT mode), in bank words of W bytes: R words are read by the feeder (phase 5.2.4a, section 3), V words of results are written, and D words are written by the DMA. "
        "In steady state every operand byte read from L0 was written there first, so **D = the words of the blocks that are read from L0 = R**, and the bytes per round through the link are D x W. [ANALYTICAL]")
    d.ul([
        "**Link bound**: T >= D x W / link rate.",
        "**Bank bound, 1R1W** (B banks): the read ports carry R, the write ports carry V + D: T >= max(R, V + D) / B.",
        "**Bank bound, single-port**: T >= (R + V + D) / B.",
        "**Fresh operands**: D = R, so the write ports carry more than the read ports (R + V against R). A 1R1W bank does not help a workload whose writes exceed its reads.",
        "**Resident weights**: the weight block is transferred and read once; per round only the activations move: D = R = the A block.",
        "**Chain**: the activations are results already in L0: D = 0 after the start.",
        "These are averages. The DMA has the lowest priority that matters here (the result writer goes first), and a link that cannot save up what it could not deliver loses it: the delivered rate is below the link rate whenever "
        "the DMA waits (section 5).",
    ])
    hdr = ["Target workload (64x64, K = 128, 64-byte words)", "Matrix interval T", "Read words R", "Result words V", "DMA words D", "DMA bytes per round", "Link rate for T, B/cycle", "Link bound at 64 B/cycle", "4 x 1R1W: max(R, V + D) / 4",
           "4 single-port: (R + V + D) / 4", "8 x 1R1W: max(R, V + D) / 8", "8 single-port: (R + V + D) / 8"]
    rws = []
    for wl in (tr_, tf, tsr, tsf, tc):
        r = g(I(wl, 256))
        if r is None:
            continue
        R_, V_, D_ = r.words()
        rws.append([WLNAME[wl], r.tm, N(R_), N(V_), N(D_), N(D_ * 64), N(D_ * 64 / r.tm, 1), N(D_ * 64 / 64, 1), N(max(R_, V_ + D_) / 4, 1), N((R_ + V_ + D_) / 4, 1), N(max(R_, V_ + D_) / 8, 1), N((R_ + V_ + D_) / 8, 1)])
    d.table(hdr, rws, "The 64x64 target: words per round as measured in the 256 B/cycle runs (averages over the run, so the one-time weight transfer of a resident workload is spread over its tiles), and the bounds they imply. "
            "A bound above T is the floor of the interval on that organisation.", "ANALYTICAL on TRACE_DERIVED counts")
    q = {wl: g(I(wl, 256)) for wl in (tr_, tf, tsf)}
    if all(q.values()):
        wr = lambda r: (r.words()[1] + r.words()[2]) / r.tm
        lr = lambda r: r.words()[2] * 64 / r.tm
        d.p(f"Reading. To hold the matrix interval the link must deliver {N(lr(q[tr_]), 1)} B/cycle for resident weights, {N(lr(q[tf]), 1)} for fresh operands and {N(lr(q[tsf]), 1)} for independent SPLIT with fresh operands: "
            f"{N(lr(q[tr_]) / 64, 2)}, {N(lr(q[tf]) / 64, 2)} and {N(lr(q[tsf]) / 64, 2)} times the plan's 64. On the banks, fresh operands in FULL mode write {N(wr(q[tf]), 2)} words per cycle at the matrix interval, against four "
            f"write ports; SPLIT with fresh operands writes {N(wr(q[tsf]), 2)}; resident weights write {N(wr(q[tr_]), 2)}.")
    # ------------------------------------------------------------ 4 rate
    d.h(2, "4. Link rate against the three operand sources")
    S16 = ["resident", "actstat", "split_resident", "weights4", "fresh", "split_fresh", "chain_res", "chain_fresh"]
    rtab(d, D, [g(I(wl, r_)) for wl in S16 for r_ in RATES], "Link rate sweep at 16x16 scale on 4 x 64 1R1W, compiler schedule, cold start. The DMA has as many lanes as the link rate needs (one lane = 64 B/cycle).")
    xs = [str(r_) for r_ in RATES]
    ser = [(WLNAME[wl], col, [None if g(I(wl, r_)) is None else 100 * g(I(wl, r_)).sutil for r_ in RATES]) for wl, col in (("resident", "m0"), ("split_resident", "acc"), ("fresh", "m1"), ("split_fresh", "result"), ("chain_res", "m2"))]
    ref = g(I("resident", 256, "b8x64"))
    d.fig("01_rate", R2.lines_chart("Steady-state matrix utilization against the DMA link rate (16x16 scale, 4 x 64 1R1W, compiler schedule)", xs, ser, "matrix utilization, %", xlabel="link rate, bytes per cycle (target-equivalent)",
                                    refs=[(100 * ref.sutil, "matrix interval")] if ref else ()),
          "Steady-state matrix utilization by link rate and operand source. The dashed line is the utilization at the matrix interval. The chain does not depend on the link but is held back by its dependency.", "RTL_SIMULATED")
    nd = {wl: need(wl) for wl in S16}
    r64 = {wl: g(I(wl, 64)) for wl in S16}
    d.p("Reading. " + "Lowest link rate of the sweep at which the steady interval is within 2 % of the matrix interval, on 4 x 64 1R1W: " +
        "; ".join(f"{WLNAME[wl]}: {('%d B/cycle' % nd[wl]) if nd[wl] else 'none up to 256'}" for wl in S16) + ". At the plan's 64 B/cycle the steady matrix utilization is " +
        ", ".join(f"{pct(r64[wl].sutil)} ({WLNAME[wl]})" for wl in ("resident", "split_resident", "fresh", "split_fresh", "chain_res")) +
        ". A workload that reuses one operand needs half the link of one that reuses none; the chains need the link only for weights and are limited by the dependency between consecutive tiles (phase 5.2.4a, section 8), "
        "not by memory. Below its bound a run sits on the link bound plus what the DMA loses to result rows; at high rates the fresh workloads stay above the matrix interval on four banks: that is the write side (section 8).")
    # ------------------------------------------------------------ 5 delivered
    d.h(2, "5. Link rate against delivered rate")
    d.p("The DMA writes through the same bank write ports as the result writer and has lower priority (a delayed result row stops the matrix, a delayed refill word does not: phase 5.2.4a). While the rows of a tile are being written, "
        "a row takes all four banks of 4 x 64 in every cycle and the DMA gets nothing. The link in these runs has one cycle of the DMA's width ready and no more: what it could not hand over in a cycle is not available later. [RTL_SIMULATED]")
    hdr = ["Workload", "Link, B/cycle", "DMA lanes (physical B/cycle)", "Ready at the link, B", "DMA delivers, B/cycle", "... of the link", "DMA words waiting for a bank, lane-cycles", "Link-limited cycles", "Steady interval", "Link bound",
           "Steady matrix utilization"]
    rws = []
    for wl in ("resident", "fresh", "split_fresh"):
        for r_, ln, cap in ((64, None, None), (64, 2, None), (64, 4, None), (64, 4, 1024), (128, 1, None), (128, 2, None), (128, 4, None), (172, None, None), (172, 3, 1024), (172, 4, None), (172, 4, 1024), (256, 1, None), (256, 2, None), (256, 4, None)):
            r = g(I(wl, r_, lanes=ln, cap=cap)) or (g(I(wl, r_)) if (ln, cap) == (None, None) else None)
            if r is None:
                continue
            rws.append([WLNAME[wl], N(r.rate), f"{r.dma['lanes']} ({N(r.dma['lanes'] * r.config['l0']['WB'] * r.sc)})", N(r.dma["link_ready_bytes"] * r.sc), N(r.dma["bytes_per_cycle"] * r.sc, 1), pct(r.dma["share_of_link"]),
                        N(r.dma["lane_wait_cycles"]), N(r.dma["link_limited_cycles"]), N(r.steady, 1), N(r.sc_["analytic"]["link_interval"], 1), pct(r.sutil)])
    d.table(hdr, rws, "Physical write width of the DMA and data ready at the link, at one link rate (16x16 scale, 4 x 64 1R1W, compiler schedule, cold start).", "RTL_SIMULATED")
    a1, a2, a4, b3, b4, b4c = g(I("fresh", 256, lanes=1)), g(I("fresh", 256, lanes=2)), g(I("fresh", 256, lanes=4)), g(I("fresh", 172)), g(I("fresh", 172, lanes=4)), g(I("fresh", 172, lanes=4, cap=1024))
    r1, r2, r4c = g(I("resident", 64)), g(I("resident", 64, lanes=2)), g(I("resident", 64, lanes=4, cap=1024))
    if all((a1, a2, a4, b3, b4, b4c, r1, r2, r4c)):
        d.p(f"Reading. (1) **Width caps the rate.** A link of 256 B/cycle through one lane delivers {N(a1.dma['bytes_per_cycle'] * 4, 0)} B/cycle, through two {N(a2.dma['bytes_per_cycle'] * 4, 0)}, through four "
            f"{N(a4.dma['bytes_per_cycle'] * 4, 0)} (fresh operands). (2) **A DMA exactly as wide as its link falls behind.** Resident weights at 64 B/cycle: one lane delivers {pct(r1.dma['share_of_link'])} of the link "
            f"(steady interval {N(r1.steady, 1)} against a link bound of {N(r1.sc_['analytic']['link_interval'], 1)}), because it waits {N(r1.dma['lane_wait_cycles'])} lane-cycles for banks the result rows hold and cannot catch up; "
            f"two lanes deliver {pct(r2.dma['share_of_link'])}, four lanes with 1 KiB ready {pct(r4c.dma['share_of_link'])} (interval {N(r4c.steady, 1)}). (3) **Catching up needs both width and data waiting.** "
            f"Fresh operands at 172 B/cycle: three lanes {pct(b3.dma['share_of_link'])}, four lanes {pct(b4.dma['share_of_link'])}, four lanes with 1 KiB ready {pct(b4c.dma['share_of_link'])}: here the banks' write time, not the link, "
            "is what is missing (section 8). The link rate that the arithmetic of section 3 asks for is a delivered rate; the DMA needs headroom over it in lanes, and the link a buffer of about one tile's result burst.")
    # ------------------------------------------------------------ 6 schedules
    d.h(2, "6. Schedules: naive, compiler-generated, hand-written")
    d.p("`naive`: slots for one round's operands, a slot kept until its block's last use. `compiler`: slots for two rounds (double buffering), a slot released as soon as its block has been loaded into an operand context. "
        "The hand-written references vary one thing each: more slots (deeper prefetch), B before A, or the naive release rule with the compiler's slots. All schedules of a workload transfer the same blocks; "
        "none reloads a block. [RTL_SIMULATED]")
    SW = ["resident", "weights4", "fresh", "split_resident", "split_fresh"]
    runs = []
    for wl in SW:
        for r_ in (64, 172, 256):
            for s in [sch("naive"), sch()] + [sch("compiler", slots=ns) for ns in (3, 4, 6, 8)] + [sch("compiler", order="ba"), sch("compiler", release="last")]:
                r = g(I(wl, r_, s=s))
                if r is not None and r not in runs:
                    runs.append(r)
    rtab(d, D, runs, "Schedules at three link rates (16x16 scale, 4 x 64 1R1W, cold start). 'Blocks resident ahead' is the mean number of blocks already in L0 for later tiles when a tile starts to load.")
    cats = [f"{WLNAME[wl]} | {r_} B/cycle" for wl in ("resident", "weights4", "fresh") for r_ in (64, 172, 256)]
    def col(s):
        return [None if g(I(wl, r_, s=s)) is None else g(I(wl, r_, s=s)).steady for wl in ("resident", "weights4", "fresh") for r_ in (64, 172, 256)]
    d.fig("02_schedules", R2.group_bars("Steady interval by schedule (16x16 scale, 4 x 64 1R1W; lower is better)", cats, [("naive", "m1", col(sch("naive"))), ("compiler (double buffering)", "m0", col(sch())),
                                                                                                                    ("compiler, 8 slots", "m2", col(sch("compiler", slots=8)))], "cycles per tile", nd=1, refs=[(47, "matrix interval")]),
          "Steady interval of FULL workloads under the naive schedule, the compiler-generated schedule and a reference with eight slots, at three link rates.", "RTL_SIMULATED")
    nv = {(wl, r_): g(I(wl, r_, s=sch("naive"))) for wl in SW for r_ in (64, 172, 256)}
    cp = {(wl, r_): g(I(wl, r_)) for wl in SW for r_ in (64, 172, 256)}
    best = max(((nv[k].steady / cp[k].steady - 1, k) for k in nv if nv[k] and cp[k]), key=lambda t: t[0])
    worst = min(((nv[k].steady / cp[k].steady - 1, k) for k in nv if nv[k] and cp[k]), key=lambda t: t[0])
    s8 = [(g(I(wl, r_, s=sch("compiler", slots=8))).steady / cp[(wl, r_)].steady - 1, wl, r_) for wl in SW for r_ in (64, 172, 256) if g(I(wl, r_, s=sch("compiler", slots=8)))]
    ba = [(g(I(wl, r_, s=sch("compiler", order="ba"))).steady / cp[(wl, r_)].steady - 1) for wl in SW for r_ in (64, 172, 256) if g(I(wl, r_, s=sch("compiler", order="ba")))]
    la = [(g(I(wl, r_, s=sch("compiler", release="last"))).steady / cp[(wl, r_)].steady - 1) for wl in SW for r_ in (64, 172, 256) if g(I(wl, r_, s=sch("compiler", release="last")))]
    r_nv, r_cp = nv[("resident", 172)], cp[("resident", 172)]
    fl = [(nv[(wl, r_)].steady / cp[(wl, r_)].steady - 1) for wl in ("resident", "weights4", "fresh") for r_ in (64, 172, 256)]
    d.p(f"Reading. (1) **Double buffering matters at every link rate**: for the FULL workloads the naive schedule is {P(min(fl))} to {P(max(fl))} slower than the compiler's (most for {WLNAME[best[1][0]]} at {best[1][1]} B/cycle). "
        f"With one round of slots the DMA can only start the next round's blocks when the current tile has been accepted, and stands idle until then ({N(r_nv.dma['no_region_cycles'])} cycles without a free region against "
        f"{N(r_cp.dma['no_region_cycles'])} for resident weights at 172 B/cycle); link time that is not used is lost, also when the link is the limit. The schedules are equal ({P(worst[0])}) for {WLNAME[worst[1][0]]}: its four naive "
        "slots already hold two rounds of activations once the weights are in the operand contexts. "
        f"(2) **More than two rounds of slots buy nothing**: eight slots against the compiler's change the steady interval by {P(min(x[0] for x in s8))} to {P(max(x[0] for x in s8))} over these workloads and rates; a DMA slower than "
        f"the matrix never gets ahead by more than a block, and a faster one is stopped by the first full slot. (3) **Order and release rule**: B before A changes the interval by {P(min(ba))} to {P(max(ba))}, the naive release "
        f"rule with the compiler's slots by {P(min(la))} to {P(max(la))}: with enough slots the release rule only matters for capacity. (4) **What the scheduler must know** is which tiles read from L0: for resident weights it "
        f"schedules {r_cp.resd['scheduled_l0_loads']} loads for {r_cp.resd['operand_uses']} operand uses and the engine performed {r_cp.resd['l0_load_count']}; the other {r_cp.resd['context_reuses']} uses were served from an operand context "
        "and needed nothing in L0.")
    runs = [g(I("resident", 172, s=sch("naive"))), g(I("resident", 172)), g(I("resident", 172, s=sch("compiler", slots=8)))]
    if all(runs):
        d.fig("03_occupancy", occupancy(runs, ["naive (2 slots)", "compiler (4 slots)", "reference (8 slots)"], "Operand bytes resident in L0 and DMA activity: resident weights, 172 B/cycle (cycles 400 to 1000)", (400, 1000)),
              "L0 occupancy of the operand slots (blue), DMA words written per cycle (orange, below each row), partitions waiting for the DMA (red, above) and compute starts (vertical lines).", "TRACE_DERIVED")
    sections3(d, D, PR, X, need)


def sections3(d, D, PR, X, need):
    g, N, P, SY = X["g"], X["N"], X["P"], X["SY"]
    exact, held, heldx, withp = X["exact"], X["held"], X["heldx"], X["withp"]
    I = rid
    RATES = B.RATES
    tf, tr_, tsf, tsr, tc = "t64_fresh", "t64_resident", "t64_split_fresh", "t64_split_resident", "t64_chain_res"
    # ------------------------------------------------------------ 7 start
    d.h(2, "7. Cold and warm start; startup, steady state, final drain")
    hdr = ["Workload", "Link, B/cycle", "Start", "Ready at the link, B", "Operand bytes in L0 at cycle 0", "Transfers during the run", "Startup, cycles", "Steady interval", "Final drain, cycles", "Total cycles", "Steady matrix utilization",
           "Whole-run matrix utilization"]
    rws = []
    for wl in ("resident", "fresh", "split_fresh"):
        for r_ in (64, 172):
            for warm, cap in ((False, None), (True, None), (False, 1024), (True, 1024)):
                r = g(I(wl, r_, warm=warm, cap=cap))
                if r is None:
                    continue
                rws.append([WLNAME[wl], r_, "warm" if warm else "cold", N(r.dma["link_ready_bytes"] * r.sc), N(r.dma["initial_resident_bytes"] * r.sc), r.dma["transfers"], N(r.ph["startup_cycles"]), N(r.steady, 1),
                            N(r.ph["final_drain_cycles"]), N(r.cycles), pct(r.sutil), pct(r.util)])
    d.table(hdr, rws, "Cold start (L0 without operands) against warm start (the slots full at cycle 0), and a link with 1 KiB ready instead of one cycle of the DMA's width. 16x16 scale, 4 x 64 1R1W, compiler schedule.", "RTL_SIMULATED")
    c0, w0 = g(I("resident", 64)), g(I("resident", 64, warm=True))
    f0, fw = g(I("fresh", 172)), g(I("fresh", 172, warm=True))
    if all((c0, w0, f0, fw)):
        d.p(f"Reading. A warm start removes the startup ({N(c0.ph['startup_cycles'])} against {N(w0.ph['startup_cycles'])} cycles to the first compute start for resident weights at 64 B/cycle) and nothing else: the steady interval is "
            f"{N(w0.steady, 1)} against {N(c0.steady, 1)}, because the slots hold two rounds and the workload is {N(c0.dma['times_l0_capacity'], 1)} times the L0. For fresh operands at 172 B/cycle: {N(fw.steady, 1)} against {N(f0.steady, 1)}. "
            "A measurement of preloaded L0 data would have shown the matrix interval in every one of these runs. The whole-run utilization differs from the steady one by the startup and the final drain, which is why both are given.")
    # ------------------------------------------------------------ 8 organisations
    d.h(2, "8. The four L0 organisations under reads, result writes and DMA writes together")
    runs = []
    for wl in ("resident", "split_resident", "fresh", "split_fresh", "chain_fresh"):
        for r_ in (64, 172, 256):
            for o in B.SQUARE:
                runs.append(g(I(wl, r_, o)))
    rtab(d, D, runs, "The organisations of the review's decision 1, at one capacity, under DMA refill with result writeback (16x16 scale; single-port banks arbitrate writes first; compiler schedule, cold start). "
         "The bank bound is that of section 3 with the words measured in the run.")
    cats = [f"{WLNAME[wl]} | {r_} B/cycle" for wl in ("resident", "fresh", "split_fresh") for r_ in (172, 256)]
    ser = [(ORGLAB[o], col, [None if g(I(wl, r_, o)) is None else g(I(wl, r_, o)).steady / g(I(wl, r_, o)).tm for wl in ("resident", "fresh", "split_fresh") for r_ in (172, 256)])
           for o, col in (("b4x64", "m0"), ("b4x64_sp_wf", "m1"), ("b8x64", "m2"), ("b8x64_sp_wf", "acc"))]
    d.fig("04_orgs", R2.group_bars("Steady interval over the matrix interval, by L0 organisation (1.0 = the matrix is never held up)", cats, ser, "interval / matrix interval", nd=2, refs=[(1.0, "matrix interval")]),
          "How far each organisation is from the matrix interval when the DMA refills L0 and the results are written back, at two link rates.", "RTL_SIMULATED")
    q = {o: g(I("fresh", 256, o)) for o in B.SQUARE}
    qs = {o: g(I("split_fresh", 256, o)) for o in B.SQUARE}
    qr = {o: g(I("resident", 172, o)) for o in B.SQUARE}
    if all(q.values()) and all(qs.values()) and all(qr.values()):
        d.p("Reading. **Resident weights** at 172 B/cycle: " + ", ".join(f"{ORGLAB[o]} {N(qr[o].steady, 1)}" for o in B.SQUARE) + f" cycles against a matrix interval of {qr['b4x64'].tm}: the provisional default carries it; "
            "four single-port banks do not quite (reads, result writes and DMA writes share one port time). **Fresh operands** at 256 B/cycle: " +
            ", ".join(f"{ORGLAB[o]} {N(q[o].steady, 1)} (bank bound {N(q[o].bank_floor(), 1)}, {N(q[o].dma['bytes_per_cycle'] * 4, 0)} B/cycle delivered)" for o in B.SQUARE) +
            f". Only 8 x 64 1R1W holds the matrix interval. Four 1R1W banks are at their write limit: the DMA and the result rows together ask for every write slot, the DMA has the lower priority and falls behind in the bursts. "
            "Eight single-port banks have the port time on average and lose about as much, because with writes first every DMA word takes a read slot from a feeder that needs its whole bus. Four single-port banks are far off. "
            "**SPLIT with fresh operands**: " + ", ".join(f"{ORGLAB[o]} {N(qs[o].steady, 1)}" for o in B.SQUARE) + f" against {qs['b4x64'].tm}: the feeder's single bus is at its limit as well (phase 5.2.2), and only 8 x 64 1R1W comes "
            "close. For the organisation decision this adds a requirement that the read-only experiments of phase 5.2.3 and the writeback-only experiments of phase 5.2.4a could not show: **an L0 that is refilled at the rate it is "
            "read needs write bandwidth equal to its read bandwidth plus the results.** Four banks of one bus have exactly that for FULL tiles with 1R1W ports and less in every other case measured; eight 1R1W banks have it with room.")
    # ------------------------------------------------------------ 9 scale
    d.h(2, "9. 32x32 and the 64x64 target")
    runs = []
    for wl in ("s32_resident", "s32_fresh", tr_, tsr, tf, tsf, tc):
        for r_, o, s, ln, cap in [(x, "b4x64", None, None, None) for x in (64, 128, 172, 256)] + [(172, "b8x64_sp_wf", None, None, None), (64, "b4x64", sch("naive"), None, None), (64, "b4x64", None, 2, 4096),
                                                                                              (172, "b4x64", None, 4, 4096), (192, "b4x64", None, 4, 4096)]:
            runs.append(g(I(wl, r_, o, s=s, lanes=ln, cap=cap)))
    rtab(d, D, runs, "Larger arrays. The runs of the four link rates, of 8 x 64 single-port and of the naive schedule were held out; the three with wider lanes and 4 KiB ready at the link were added afterwards (section 11).",
         label="RTL_SIMULATED / ANALYTICAL")
    cats = [str(r_) for r_ in (64, 128, 172, 256)]
    ser = [(WLNAME[wl], col, [None if g(I(wl, r_)) is None else 100 * g(I(wl, r_)).sutil for r_ in (64, 128, 172, 256)]) for wl, col in ((tr_, "m0"), (tsr, "acc"), (tf, "m1"), (tsf, "result"), (tc, "m2"))]
    d.fig("05_target", R2.group_bars("64x64 target, K = 128: steady-state matrix utilization by DMA link rate (4 x 64 1R1W, compiler schedule, cold start)", cats, ser, "matrix utilization, %", nd=1),
          "Steady-state matrix utilization at the target by link rate and operand source.", "RTL_SIMULATED")
    t = {(wl, r_): g(I(wl, r_)) for wl in (tr_, tsr, tf, tsf, tc) for r_ in (64, 128, 172, 256)}
    if all(t.values()):
        e8 = g(I(tf, 172, "b8x64_sp_wf")); e4 = t[(tf, 172)]; w4 = g(I(tf, 192, lanes=4, cap=4096))
        nd = {wl: need(wl) for wl in (tr_, tsr, tf, tsf, tc)}
        d.p("Reading. Steady matrix utilization at the target, by link rate (64 / 128 / 172 / 256 B/cycle): " + "; ".join(f"{WLNAME[wl]}: " + " / ".join(pct(t[(wl, r_)].sutil) for r_ in (64, 128, 172, 256)) for wl in (tr_, tsr, tf, tsf, tc)) +
            ". Lowest link rate of the sweep at which the steady interval is within 2 % of the matrix interval: " + "; ".join(f"{WLNAME[wl]}: {('%d B/cycle' % nd[wl]) if nd[wl] else 'none up to 256'}" for wl in (tr_, tsr, tf, tsf, tc)) +
            f". Fresh operands in FULL mode reach it only at 256 B/cycle through four lanes, with the banks' write time fully used (interval {N(t[(tf, 256)].steady, 1)}, bank bound {N(t[(tf, 256)].bank_floor(), 1)}); at 172 B/cycle the "
            f"interval is {N(e4.steady, 0)} with {N(e4.dma['bytes_per_cycle'], 0)} B/cycle delivered" + (f", {N(e8.steady, 0)} on 8 x 64 single-port with {N(e8.dma['bytes_per_cycle'], 0)} delivered" if e8 else "") +
            (f", and {N(w4.steady, 0)} with a 192 B/cycle link through four lanes with 4 KiB ready" if w4 else "") + f". SPLIT with fresh operands stays at {N(t[(tsf, 256)].steady, 0)} cycles at 256 B/cycle "
            f"(bank bound {N(t[(tsf, 256)].bank_floor(), 0)}). The chain does not need the link and runs at the pace of its dependency ({N(t[(tc, 64)].steady, 0)} cycles per tile against a matrix interval of {t[(tc, 64)].tm}).")
    runs = [g(I(tr_, 64)), g(I(tr_, 128)), g(I(tf, 64)), g(I(tf, 256)), g(I(tsf, 256)), g(I(tc, 64))]
    if all(runs):
        d.fig("06_target_stall", stall_bars([("64x64 target, 4 x 64 1R1W, partition 0", [(lab, r, 0) for r, lab in zip(runs, ("resident weights, 64 B/cycle", "resident weights, 128 B/cycle", "fresh operands, 64 B/cycle",
                                             "fresh operands, 256 B/cycle", "SPLIT fresh, 256 B/cycle", "chain, 64 B/cycle"))])], "Where the cycles go at the target (primary state of partition 0)"),
              "Primary state per cycle at the target. Waiting for the DMA is the dominant loss wherever activations come over the link; the chain waits on its dependency instead.", "TRACE_DERIVED")
    # ------------------------------------------------------------ 10 accounting
    d.h(2, "10. Unified read / write accounting")
    d.p("Per client, every byte that passes a bank port: bank words, physical bytes (words x word), payload bytes, per cycle of the whole run; and the residency counts. Bytes target-equivalent. [TRACE_DERIVED]")
    hdr = ["Run", "Client", "Bank words", "Words / cycle", "Physical B/cycle", "Payload B/cycle", "Fill", "Capacity of its side, B/cycle", "Utilization of its side"]
    rws = []
    sel = [(tr_, 64, "b4x64"), (tr_, 128, "b4x64"), (tf, 172, "b4x64"), (tf, 172, "b8x64_sp_wf"), (tsf, 256, "b4x64"), (tc, 64, "b4x64"), ("fresh", 256, "b8x64"), ("fresh", 256, "b4x64_sp_wf")]
    for wl, r_, o in sel:
        r = g(I(wl, r_, o))
        if r is None:
            continue
        tr = r.traffic
        for k, c in enumerate(tr["clients"]):
            cap = tr["read_capacity_bytes_per_cycle"] if c["direction"] == "read" else tr["write_capacity_bytes_per_cycle"]
            rws.append([f"`{r.id}`" if k == 0 else "", c["client"], N(c["bank_words"]), N(c["bank_words_per_cycle"], 2), N(c["physical_bytes_per_cycle"] * r.sc, 1), N(c["payload_bytes_per_cycle"] * r.sc, 1),
                        pct(c["fill"]) if c["fill"] is not None else "n/a", N(cap * r.sc), pct(c["physical_bytes"] / r.cycles / cap)])
    d.table(hdr, rws, "Traffic per client (the first six runs at the 64x64 target). Write capacity is min(banks, lanes of the write clients) x word per cycle; on single-port banks reads and writes share one port time.", "TRACE_DERIVED")
    hdr = ["Run", "Operand uses", "L0 loads (A / B)", "Context reuses", "Reloads", "Transfers", "Operand bytes in L0 at cycle 0", "DMA bytes", "Bytes read from L0", "Operand slots, bytes", "Mean / max bytes resident", "Blocks resident ahead, mean",
           "Cycles in L0 before the first read, median", "Partitions wait for the DMA, cycles"]
    rws = []
    for wl, r_, o in sel:
        r = g(I(wl, r_, o))
        if r is None:
            continue
        rs, dm = r.resd, r.dma
        rws.append([f"`{r.id}`", rs["operand_uses"], f"{rs['l0_loads']['A']} / {rs['l0_loads']['B']}", rs["context_reuses"], rs["reloads"], dm["transfers"], N(dm["initial_resident_bytes"] * r.sc), N(dm["physical_bytes"] * r.sc),
                    N(rs["operand_bytes_read_from_l0"] * r.sc), N(dm["operand_bytes_capacity"] * r.sc), f"{N(dm['resident_bytes_mean'] * r.sc)} / {N(dm['resident_bytes_max'] * r.sc)}",
                    N(dm["blocks_resident_ahead_at_load_start"]["mean"], 2), N(dm["cycles_in_l0_before_first_read"]["median"], 0), N(sum(dm["wait_dma_cycles"]))])
    d.table(hdr, rws, "Residency of the same runs: what was consumed from L0 and from operand contexts, what the DMA moved, and how far ahead of the tiles it was.", "TRACE_DERIVED")
    d.p("The DMA's bytes equal the bytes read from L0 in every run (each block is transferred once and read from L0 by the tiles that do not find it in a context); the physical and the payload bytes of the DMA differ only by the padding "
        "of a block to whole beats. 'Blocks resident ahead' below one means the tiles wait for the DMA; around one or two means the DMA keeps the double buffer full.")
    # ------------------------------------------------------------ 11 model
    d.h(2, "11. Model against RTL")
    st = {}
    for r, p in withp:
        s = st.setdefault(r.stage, [0, 0, 0, 0]); s[0] += 1; s[1] += r in exact; s[2] += p["held_out"]; s[3] += p["held_out"] and r in exact
    d.table(["Stage", "Runs", "Total cycles, compute starts, completions and every transfer's completion as predicted", "Held out", "Held out, as predicted"], [[k, v[0], v[1], v[2], v[3]] for k, v in st.items()] +
            [["all", len(withp), len(exact), len(held), len(heldx)]], "Predictions (committed before the runs, `predictions.json`) against RTL. A run counts only if all four are equal.", "CYCLE_SIMULATED / RTL_SIMULATED")
    cn = sum(1 for r, p in withp if (r.dma["words"], r.dma["lane_wait_cycles"], r.dma["link_limited_cycles"], r.dma["no_region_cycles"], r.dma["wait_dma_cycles"], r.l0["bank_reads"], r.l0["bank_writes"], r.wb["lane_wait_cycles"],
                                     r.wb["fifo_full_cycles"]) == (p["dma_words"], p["dma_lane_wait_cycles"], p["dma_link_limited_cycles"], p["dma_no_region_cycles"], p["wait_dma_cycles"], p["l0_bank_reads"], p["l0_bank_writes"],
                                                                   p["wbk_lane_wait_cycles"], p["fifo_full_cycles"]))
    d.p(f"The model's counters are compared as well: DMA words, DMA lane-wait, link-limited and no-region cycles, the cycles each partition waits for the DMA, per-bank reads and writes, the result writer's waiting lane-cycles and the "
        f"result FIFO's full cycles: all equal in {cn} of {len(withp)} runs.")
    an = [(r.steady / r.floor() - 1, r) for r in D.values() if r.steady]
    within = sum(1 for a, r in an if a <= 0.05)
    d.p(f"The analytic floor (the largest of matrix interval, link bound and bank bound) is a bound, not a prediction: the steady interval is within 5 % of it in {within} of {len(an)} runs and above it by up to "
        f"{P(max(a for a, r in an))} (`{max(an, key=lambda t: t[0])[1].id}`); the difference is the DMA's lost link time and the dependency of the chains, which the cycle model has and the arithmetic has not. [ANALYTICAL]")
    d.p("Held-out configurations: " + PR.get("held_out", "") + " " + PR.get("revised", "").capitalize() + ". " + PR.get("added", "").capitalize() + ".")
    # ------------------------------------------------------------ 12 cost
    d.h(2, "12. Hardware cost")
    if SY:
        d.p(f"`rtl/l0/l0_dma.v` alone at the 64x64 target ({SY['tool']}; generic gates, no timing, no area). [SYNTHESIZED]")
        d.table(["DMA client", "", "Lanes", "Physical write width, B/cycle", "Lane register bits", "NAND2", "Flip-flops", "GE (low - high)"],
                [[k, v["description"], v["lanes"], v["physical_write_bytes_per_cycle"], N(v["lane_register_bits"]), N(v.get("nand2")), N(v.get("ff")), f"{N(v.get('ge_low'))} - {N(v.get('ge_high'))}" if "ge_low" in v else str(v.get("error"))]
                 for k, v in SY["dma"].items()], "The DMA client: lane registers (a word and its address each), a descriptor queue of two, the address mapping.", "SYNTHESIZED")
        a = json.load(open(os.path.join(ROOT, "results", "phase5_2_4a", "synth.json")))["banked"]
        d.p(f"Reading. The DMA client is small and grows with its lanes ({N(SY['dma']['wb64_l1']['ge_high'])} GE for one, {N(SY['dma']['wb64_l4']['ge_high'])} for four). What its lanes cost is in the array: every lane is one more "
            f"input of every bank's write multiplexer. From phase 5.2.4a's synthesis of the 4 x 64 array: one single-lane writer {N(a['b4x64_w1']['ge_high_without_storage'])} GE, two clients of four lanes "
            f"{N(a['b4x64_2c']['ge_high_without_storage'])}, three clients of four lanes {N(a['b4x64_3c']['ge_high_without_storage'])}, and {N(a['b4x64_2c_wfix']['ge_high_without_storage'])} for two clients with lanes wired to fixed banks. "
            "A DMA that writes whole aligned blocks can use fixed wiring as the result writer does. The sequencer that executes a schedule (a ring of transfer descriptors with a release per region) is not designed or counted here. "
            "These are gate counts on a generic library: they rank the options and say nothing about area or timing.")
    # ------------------------------------------------------------ 13 timelines
    d.h(2, "13. Execution timelines and bottleneck attribution")
    grp = []
    for wl in ("resident", "fresh"):
        bars = []
        for r_, o, s, lab in ((64, "b4x64", None, "64 B/cycle, compiler"), (64, "b4x64", sch("naive"), "64 B/cycle, naive"), (172, "b4x64", None, "172 B/cycle, compiler"), (172, "b4x64", sch("naive"), "172 B/cycle, naive"),
                              (256, "b4x64", None, "256 B/cycle, 4 x 64 1R1W"), (256, "b4x64_sp_wf", None, "256 B/cycle, 4 x 64 single-port"), (256, "b8x64", None, "256 B/cycle, 8 x 64 1R1W"), (256, "b8x64_sp_wf", None, "256 B/cycle, 8 x 64 single-port")):
            r = g(I(wl, r_, o, s=s))
            if r is not None:
                bars.append((lab, r, 0))
        grp.append((WLNAME[wl], bars))
    d.fig("07_stall", stall_bars(grp, "Where the cycles go (primary state of partition 0, 16x16 scale)"),
          "Primary state per cycle. Below the link bound the partition waits for the DMA; a naive schedule adds waiting at the same link rate; on four banks fresh operands still wait at 256 B/cycle because the DMA cannot write.", "TRACE_DERIVED")
    runs = [g(I("fresh", 256, o)) for o in ("b4x64", "b8x64")] + [g(I("fresh", 64))]
    if all(runs):
        d.fig("08_occupancy_orgs", occupancy(runs, ["4 x 64 1R1W, 256 B/cycle", "8 x 64 1R1W, 256 B/cycle", "4 x 64 1R1W, 64 B/cycle"], "Fresh operands: L0 occupancy and DMA activity (cycles 400 to 1000)", (400, 1000)),
              "With fresh operands on four banks the DMA's words (orange) stop whenever result rows are written and the tiles wait (red); on eight banks it writes through and the slots stay full.", "TRACE_DERIVED")
    d.p("Perfetto traces (`traces/*.json`, open in ui.perfetto.dev; 1 microsecond = 1 cycle): processes are the runs of one comparison; tracks for DMA transfers (one slice per transfer, from its first word to done, with slot, bytes and "
        "waits), operand load, compute waves, drain, result writeback, commits and primary states; counters for resident bytes, DMA words written and waiting, link-limited, partitions waiting for the DMA, result writer words, "
        "result FIFO, banks read and written: " + ", ".join(f"`{k}.json`" for k in TRACES) + ".")
    # ------------------------------------------------------------ 14 findings
    d.h(2, "14. What this milestone establishes, and what it leaves open")
    d.ul([
        "**The matrix interval is a memory-system property, not an L0 property.** With L0 refilled during the run, utilization follows the link rate up to the point where the banks' write time runs out. The numbers of phases 5.2.2 to 5.2.4a "
        "(operand pools preloaded) are the ceiling that a sufficient link and sufficient write bandwidth reach.",
        "**Link rate.** " + (f"At the target, 64 B/cycle gives {pct(g(I(tr_, 64)).sutil)} steady matrix utilization with resident weights and {pct(g(I(tf, 64)).sutil)} with fresh operands, against {pct(g(I(tr_, 256)).sutil)} at the "
                              f"matrix interval. Resident weights hold the matrix interval from {need(tr_)} B/cycle of the sweep on; fresh operands in FULL mode only at {need(tf)}. " if all((g(I(tr_, 64)), g(I(tf, 64)), g(I(tr_, 256)), need(tr_), need(tf))) else ""),
        "**Delivered rate needs headroom**: DMA lanes wider than the link rate, data waiting at the link, and bank write time left by the result rows.",
        "**Write bandwidth.** Refilled operands make the write side as loaded as the read side. Four 1R1W banks of one bus carry resident weights with room, FULL tiles with fresh operands with none, and SPLIT with fresh operands not; "
        "four single-port banks carry none of them at the matrix interval; " + (
            f"eight 1R1W banks hold the matrix interval for FULL tiles with fresh operands and are {sgn(g(I('split_fresh', 256, 'b8x64')).steady / g(I('split_fresh', 256, 'b8x64')).tm - 1)} above it for SPLIT with fresh operands, "
            "where the feeder's bus is at its limit too. " if g(I("split_fresh", 256, "b8x64")) else "") + "This is new evidence for the organisation decision: in phase 5.2.4a alone, four 1R1W banks looked free.",
        "**Schedules.** Double buffering with a slot released at context load is sufficient; deeper prefetch is not needed; the naive schedule loses where the link has slack. The contract between scheduler and hardware is one "
        "precondition per transfer.",
        "**Chains** avoid the link and are limited by their dependency; interleaving independent chains is the open scheduling question from phase 5.2.4a.",
        "**Open, by plan:** the result FIFO depth and converter contention (5.2.4c), which decide how much of the write time result rows take in a burst; the vector unit's traffic (5.2.4d); all clients together (5.2.4e). "
        "Open beyond the plan: what delivers the link rate, and where results go after L0. The L0 architecture is not frozen by this milestone.",
    ])
    d.h(2, "15. Reproduction and raw data")
    d.p("Commands: `docs/55-phase524b-dma-residency-schedules.md`, section 8. Every table and figure above is computed by `python3 tb/p524b_report.py` from the files under `results/phase5_2_4b/`; `manifest.json` lists them with their hashes. "
        "Per run (`workloads/<stage>/<run>/full_streaming/`): the files of phase 5.2.4a plus `dma_transactions.csv.gz` (one row per transfer) and `dma_schedule.txt.gz` (the transfer list executed); `cycle_counters.csv.gz` has the DMA's "
        "lanes, the link state, the resident bytes and the DMA waits per cycle. `schedules.json` has every schedule with its analytic statistics; `summary.csv` one row per run.")


TRACES = {
    "resident__link_rate": [(("resident", 64), "1. 64 B/cycle (the plan)"), (("resident", 128), "2. 128 B/cycle"), (("resident", 256), "3. 256 B/cycle"), (("resident", 64, "b4x64", None, None, True), "4. 64 B/cycle, warm start")],
    "resident__schedules": [(("resident", 172, "b4x64", sch("naive")), "1. naive schedule (2 slots)"), (("resident", 172), "2. compiler schedule (4 slots, double buffering)"),
                            (("resident", 172, "b4x64", sch("compiler", slots=8)), "3. reference, 8 slots")],
    "fresh__organisations": [(("fresh", 256, "b4x64"), "1. 4 x 64 1R1W"), (("fresh", 256, "b4x64_sp_wf"), "2. 4 x 64 single-port"), (("fresh", 256, "b8x64"), "3. 8 x 64 1R1W"), (("fresh", 256, "b8x64_sp_wf"), "4. 8 x 64 single-port")],
    "fresh__lanes": [(("fresh", 256, "b4x64", None, 1), "1. one lane"), (("fresh", 256, "b4x64", None, 2), "2. two lanes"), (("fresh", 256, "b4x64", None, 4), "3. four lanes")],
    "t64_resident": [(("t64_resident", 64), "1. 64 B/cycle (the plan)"), (("t64_resident", 128), "2. 128 B/cycle"), (("t64_resident", 64, "b4x64", sch("naive")), "3. 64 B/cycle, naive schedule")],
    "t64_fresh": [(("t64_fresh", 64), "1. 64 B/cycle"), (("t64_fresh", 172), "2. 172 B/cycle"), (("t64_fresh", 172, "b8x64_sp_wf"), "3. 172 B/cycle, 8 x 64 single-port"), (("t64_fresh", 256), "4. 256 B/cycle")],
}


def write_traces(D):
    td = os.path.join(OUT, "traces"); os.makedirs(td, exist_ok=True)
    for f in os.listdir(td):
        os.remove(os.path.join(td, f))
    bits = lambda v: bin(int(v)).count("1")
    for name, procs in TRACES.items():
        te, used = [], []
        for pid, (a, lab) in enumerate(procs, start=1):
            a = tuple(a) + (None,) * (6 - len(a))
            r = D.get(rid(a[0], a[1], a[2] or "b4x64", s=a[3], lanes=a[4], warm=bool(a[5])))
            if r is None:
                continue
            used.append(r.id)
            te.append(dict(name="process_name", ph="M", pid=pid, tid=0, args=dict(name=f"{lab} | {r.wl} | {r.cycles} cycles, steady interval {r.steady:.1f}")))
            te.append(dict(name="process_sort_index", ph="M", pid=pid, tid=0, args=dict(sort_index=pid)))
            tracks = ["DMA transfers, A blocks", "DMA transfers, B blocks"]
            for p in r.parts:
                tracks += [f"Operand load, partition {p}", f"Matrix compute, partition {p} (wave a)", f"Matrix compute, partition {p} (wave b)", f"Accumulator ownership / drain, partition {p}", f"Result writeback, partition {p}"]
            tracks += ["Architectural completion (commit)"] + [f"Primary state, partition {p}" for p in r.parts]
            for tid, tr in enumerate(tracks, start=1):
                te.append(dict(name="thread_name", ph="M", pid=pid, tid=tid, args=dict(name=tr)))
                te.append(dict(name="thread_sort_index", ph="M", pid=pid, tid=tid, args=dict(sort_index=tid)))
            ids = dict(workload_id=r.wl, run_id=r.id, execution_mode=r.mode)
            for x in r.dtx:
                t0, t1 = int(x["first_word_cycle"]), int(x["done_cycle"])
                te.append(dict(name=f"{x['operand']}{x['block_id']} -> slot {x['slot']}", ph="X", pid=pid, tid=1 + (x["operand"] == "B"), ts=t0, dur=t1 - t0 + 1,
                               args=dict(ids, transfer_id=int(x["id"]), operand_id=f"{x['operand']}{x['block_id']}", slot=int(x["slot"]), words=int(x["words"]), payload_bytes=int(x["payload_bytes"]), physical_bytes=int(x["physical_bytes"]),
                                         after_tile=int(x["after_tile"]), eligible_cycle=int(x["eligible_cycle"]), descriptor_cycle=int(x["descriptor_cycle"]), waited_lane_cycles=int(x["wait_lane_cycles"]),
                                         link_limited_cycles=int(x["link_limited_cycles"]))))
            for sg in P1.segments(r):
                if sg["lane"] == "sink":
                    continue
                p = sg["part"]
                tn = {"load": f"Operand load, partition {p}", "compute": f"Matrix compute, partition {p} (wave {'ab'[sg.get('sub', 0)]})", "drain": f"Accumulator ownership / drain, partition {p}"}[sg["lane"]]
                te.append(dict(name=f"tile {sg['tile']} {sg['kind']}", ph="X", pid=pid, tid=tracks.index(tn) + 1, ts=sg["t0"], dur=sg["t1"] - sg["t0"] + 1, args=dict(ids, partition_id=p, tile_id=sg["tile"])))
            per = {}
            for t in r.wtx:
                if t["client"] == "result":
                    per.setdefault((int(t["partition_id"]), int(t["tile_id"])), []).append(t)
            for (p, tile), L in sorted(per.items()):
                t0, t1 = int(L[0]["first_request_cycle"]), int(L[-1]["commit_cycle"])
                te.append(dict(name=f"tile {tile} writeback", ph="X", pid=pid, tid=tracks.index(f"Result writeback, partition {p}") + 1, ts=t0, dur=t1 - t0 + 1, args=dict(ids, partition_id=p, tile_id=tile, rows=len(L))))
            for t_ in r.tiles:
                if t_.get("completion_cycle") is not None:
                    te.append(dict(name=f"tile {t_['tile_id']} complete", ph="i", s="t", pid=pid, tid=tracks.index("Architectural completion (commit)") + 1, ts=t_["completion_cycle"], args=dict(ids, tile_id=t_["tile_id"])))
            cx = r.cx
            end = int(cx[-1]["cycle"]) + 1
            for p in r.parts:
                ch = P1.changes(cx, lambda c: int(c[f"pstate{p}"])) + [(end, None)]
                for (t0, v), (t1, _) in zip(ch, ch[1:]):
                    if B.CLS2[v] not in ("IDLE", "UNUSED"):
                        te.append(dict(name=B.CLS2[v], ph="X", pid=pid, tid=tracks.index(f"Primary state, partition {p}") + 1, ts=t0, dur=t1 - t0, args=dict(ids, partition_id=p)))
            counters = [("useful MAC cells", lambda c: {f"partition {p}": int(c[f"mac{p}"]) for p in r.parts}), ("operand bytes resident in L0", lambda c: {"bytes": int(c["resident_bytes"])}),
                        ("DMA words", lambda c: {"written": bits(c["dma_lane_grant"]), "waiting for a bank": bits(c["dma_lane_valid"]) - bits(c["dma_lane_grant"])}),
                        ("DMA link", lambda c: {"words offered": int(c["dma_words_offered"]), "words taken": int(c["dma_words_taken"]), "link limited": int(c["dma_link_limited"])}),
                        ("partitions waiting for the DMA", lambda c: {"partitions": bits(c["dma_wait"])}), ("DMA without a free region", lambda c: {"idle": int(c["dma_no_region"])}),
                        ("result writer words", lambda c: {"granted": bits(c["wb_lane_grant"]), "waiting": bits(c["wb_lane_valid"]) - bits(c["wb_lane_grant"])}), ("result FIFO rows", lambda c: {"rows": int(c["fifo"])}),
                        ("L0 banks read", lambda c: {"banks": bits(c["l0_bank_read"])}), ("L0 banks written", lambda c: {"banks": bits(c["l0_bank_write"])}),
                        ("useful operand bytes per cycle (into the feeder)", lambda c: {"bytes": int(c["payload_bytes"])})]
            for cn, fn in counters:
                for t0, v in P1.changes(cx, lambda c: tuple(sorted(fn(c).items()))):
                    te.append(dict(name=cn, ph="C", pid=pid, ts=t0, args=dict(v)))
        json.dump(dict(traceEvents=te, displayTimeUnit="ms", otherData=dict(note="1 microsecond = 1 clock cycle; processes = the runs of one comparison", trace=name, evidence="RTL_SIMULATED", runs=used)),
                  open(os.path.join(td, name + ".json"), "w"), separators=(",", ":"))


CALC_HTML = """
<div class="calc" id="calc">
<h3>Interactive: what link rate and which banks sustain the matrix? <span class="ev">ANALYTICAL</span></h3>
<p>The bounds of section 3 for one tile shape with operands refilled through the DMA. Defaults: the target, FULL 64 x 128 x 64 with fresh operands on four 1R1W banks of 64-byte words at the plan's 64 B/cycle.</p>
<div class="grid">
<label>Mode <select id="q_mode"><option value="1">FULL (one tile per round)</option><option value="2">SPLIT, independent weights (two tiles per round)</option></select></label>
<label>M <input type="number" id="q_m" value="64" min="1"></label>
<label>K <input type="number" id="q_k" value="128" min="1"></label>
<label>N <input type="number" id="q_n" value="64" min="1"></label>
<label>C (array columns) <input type="number" id="q_c" value="64" min="1"></label>
<label>Operands from the DMA per tile <select id="q_ld"><option value="ab">A and B (fresh)</option><option value="a">A only (resident weights)</option><option value="b">B only (resident activations)</option><option value="0">none (chain on resident weights)</option></select></label>
<label>Link rate, B/cycle <input type="number" id="q_rate" value="64" min="1"></label>
<label>Banks <input type="number" id="q_nb" value="4" min="1"></label>
<label>Bank word, bytes <input type="number" id="q_wb" value="64" min="1"></label>
<label>Port type <select id="q_tp"><option value="1">1R1W</option><option value="0">single-port</option></select></label>
</div>
<div class="out" id="q_out"></div>
</div>
"""
PAGE_JS = R2.PAGE_JS.split("function v(id)")[0] + """
function v(id){return +document.getElementById(id).value}
function calc(){var P=v('q_mode'),m=v('q_m'),k=v('q_k'),n=v('q_n'),C=v('q_c'),nb=v('q_nb'),wb=v('q_wb'),tp=v('q_tp'),rate=v('q_rate'),ld=document.getElementById('q_ld').value;
 var T=k+n-1,bus=4*C,aw=m*Math.ceil(2*k/bus)*Math.ceil(Math.min(2*k,bus)/wb),bw=Math.ceil(k/2)*Math.ceil(bus/wb);
 var D=P*((ld==='ab'||ld==='a'?aw:0)+(ld==='ab'||ld==='b'?bw:0)),R=D,V=P*m*Math.ceil(4*n/wb);
 var link=D*wb/rate,bank=tp?Math.max(R,V+D)/nb:(R+V+D)/nb,iv=Math.max(T,link,bank),lim=iv===T?'the matrix':(iv===link?'the link':'the banks');
 var h='<div>Matrix interval T = <b>'+T+'</b>. Per round: <b>'+D+'</b> words ('+(D*wb).toLocaleString()+' bytes) through the DMA and read by the feeder, <b>'+V+'</b> result words.</div>';
 h+='<div>Link bound <b>'+link.toFixed(1)+'</b> cycles (the matrix interval needs <b>'+(D*wb/T).toFixed(1)+'</b> B/cycle delivered); bank bound <b>'+bank.toFixed(1)+'</b> cycles ('+(tp?'write ports: '+((V+D)/T).toFixed(2)+' words per cycle at T':'one port time: '+((R+V+D)/T).toFixed(2)+' words per cycle at T')+' on '+nb+' banks).</div>';
 h+='<div><span class="bar" style="width:'+Math.min(400,200*T/iv).toFixed(0)+'px"></span>interval at least <b>'+iv.toFixed(1)+'</b> cycles: at most <b>'+(100*T/iv).toFixed(1)+' %</b> of the matrix-interval utilization, limited by '+lim+'.</div>';
 document.getElementById('q_out').innerHTML=h}
if(document.getElementById('calc')){document.querySelectorAll('#calc input,#calc select').forEach(function(e){e.addEventListener('input',calc)});calc()}
})();
"""


def write_html(d, path):
    P1.md_inline = R2._md_inline
    try:
        css = P1.PAGE_CSS.replace("%LIGHT%", G.css_vars(G.LIGHT)).replace("%DARK%", G.css_vars(G.DARK)) + "th[data-dir=a]::after{content:' \\\\2191'}th[data-dir=d]::after{content:' \\\\2193'}\n"
        nav = "".join(f'<a href="#{a}">{html.escape(re.sub(r"^[0-9]+[.] ", "", t))}</a>' for t, a in d.toc)
        page = ('<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                "<title>AIX v2 Phase 5.2.4b: DMA Refill, Operand Residency and Compiler-Generated Schedules</title><style>" + css + "</style></head><body>"
                f'<nav>{nav}<button id="theme" type="button">Light / dark</button></nav><main>' + d.html() + '</main><div id="tip"></div><script>' + PAGE_JS + "</script></body></html>\n")
        open(path, "w").write(page)
    finally:
        P1.md_inline = R2._MD0


def write_manifest():
    kinds = [(r"workloads/.*/config\.json$", "run configuration and provenance (L0, schedule, link, DMA)", "tb/p524b.py bench <stage>"), (r"workloads/.*/summary\.json$", "per-run metrics: phases, DMA, residency, traffic per client, consistency checks", "tb/p524b.py bench <stage>"),
             (r"workloads/.*/events\.jsonl\.gz$", "RAW: event trace (with dma_start / dma_end)", "tb/mx/tb_mxs.sv via tb/p524b.py bench"), (r"workloads/.*/operand_transactions\.csv\.gz$", "RAW: one row per operand beat", "tb/mx/tb_mxs.sv (+prof)"),
             (r"workloads/.*/write_transactions\.csv\.gz$", "RAW: one row per result row", "tb/mx/tb_mxs.sv (+prof=4)"), (r"workloads/.*/dma_transactions\.csv\.gz$", "RAW: one row per DMA transfer (eligible, descriptor, first word, done, waits)", "tb/mx/tb_mxs.sv (+prof=5)"),
             (r"workloads/.*/cycle_counters\.csv\.gz$", "RAW: one row per cycle (banks, lanes of the reader and of the write clients, DMA link and lanes, resident bytes, DMA waits, FIFO)", "tb/mx/tb_mxs.sv (+prof, +cyc)"),
             (r"workloads/.*/operand_schedule\.txt\.gz$", "the operand-load schedule executed", "model/aixv2/l0s.py via tb/p524b.py bench"), (r"workloads/.*/dma_schedule\.txt\.gz$", "the transfer list executed (without data words)", "model/aixv2/l0s.py via tb/p524b.py bench"),
             (r"workloads/.*/result_map\.txt$", "the result destinations and dependencies executed", "model/aixv2/l0s.py via tb/p524b.py bench"), (r"workloads/.*/tile_metrics\.csv$", "per-tile timestamps", "tb/p524b.py bench <stage>"),
             (r"workloads/.*/stall_breakdown\.csv$", "primary states (with WAIT_DMA), overlapping conditions, per-bank, reader, writer and DMA totals", "tb/p524b.py bench <stage>"), (r"stages/.*\.json$", "the runs of a stage", "tb/p524b.py bench <stage>"),
             (r"predictions\.json$", "cycle-model predictions of every planned run, committed before the RTL runs; held-out marks", "tb/p524b.py predict"), (r"schedules\.json$", "the schedule of every planned run with its analytic statistics", "tb/p524b.py schedules"),
             (r"rtl_tests\.json$", "DMA unit bench, engine runs with DMA refill, seeded bugs, broken schedules", "tb/p524b.py regress, mutants"), (r"earlier_phases\.json$", "the earlier phases' regressions re-run on the changed sources", "tb/p524b.py earlier"),
             (r"synth\.json$", "Yosys cell counts of the DMA client", "tb/p524b_synth.py"), (r"traces/.*\.json$", "Chrome Trace Event file", "tb/p524b_report.py"), (r"plots/.*\.svg$", "figure of the report", "tb/p524b_report.py"),
             (r"report\.html$", "engineering report (self-contained)", "tb/p524b_report.py"), (r"analysis\.md$", "the report's text and tables as Markdown", "tb/p524b_report.py"), (r"summary\.(csv|json)$", "one row per run", "tb/p524b_report.py")]
    files = []
    for dp, _, fs in sorted(os.walk(OUT)):
        for f in sorted(fs):
            p = os.path.relpath(os.path.join(dp, f), OUT)
            if p == "manifest.json":
                continue
            kind = next(((k, src) for pat, k, src in kinds if re.search(pat, p)), ("", ""))
            files.append(dict(path=p, bytes=os.path.getsize(os.path.join(dp, f)), sha256=hashlib.sha256(open(os.path.join(dp, f), "rb").read()).hexdigest(), content=kind[0], produced_by=kind[1]))
    st = [json.load(open(os.path.join(OUT, "stages", s + ".json"))) for s in B.STAGES if os.path.exists(os.path.join(OUT, "stages", s + ".json"))]
    json.dump(dict(phase="5.2.4b DMA refill, operand residency and compiler-generated schedules", stages=[dict(stage=s["stage"], git_base_commit=s["git_base_commit"], runs=s["runs"], tools=s["tools"]) for s in st],
                   evidence="RTL_SIMULATED raw data; TRACE_DERIVED, CYCLE_SIMULATED, ANALYTICAL and SYNTHESIZED where labelled in the report",
                   regenerate=dict(raw="python3 tb/p524b.py bench all", predictions="python3 tb/p524b.py predict", schedules="python3 tb/p524b.py schedules", derived="python3 tb/p524b_report.py  (reads only saved files)",
                                   correctness="python3 tb/p524b.py regress && python3 tb/p524b.py mutants && python3 tb/p524b.py earlier", synthesis="python3 tb/p524b_synth.py"),
                   random_seeds="per run in config.json; the unit bench's LFSR seeds are fixed in the bench", layout="workloads/<stage>/<run>/<configuration>/", files=files),
              open(os.path.join(OUT, "manifest.json"), "w"), indent=1)


def main():
    D = load()
    PR = json.load(open(os.path.join(OUT, "predictions.json")))
    doc, rows = build(D, PR)
    for i, it in enumerate(doc.items):
        if it[0] == "h" and it[2].startswith("4. "):
            doc.items.insert(i, ("raw", CALC_HTML, ""))
            break
    cols = list(rows[0])
    with open(os.path.join(OUT, "summary.csv"), "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n"); w.writerow(cols); w.writerows([[r[c] for c in cols] for r in rows])
    json.dump(rows, open(os.path.join(OUT, "summary.json"), "w"), indent=1)
    os.makedirs(os.path.join(OUT, "plots"), exist_ok=True)
    for f in os.listdir(os.path.join(OUT, "plots")):
        os.remove(os.path.join(OUT, "plots", f))
    for name, svg in doc.figs.items():
        open(os.path.join(OUT, "plots", name + ".svg"), "w").write(svg.render(standalone=True) + "\n")
    open(os.path.join(OUT, "analysis.md"), "w").write(doc.markdown())
    write_html(doc, os.path.join(OUT, "report.html"))
    if "--no-traces" not in sys.argv:
        write_traces(D)
    write_manifest()
    print("wrote", os.path.relpath(OUT, ROOT), f"({len(rows)} runs, {len(doc.figs)} figures)")


if __name__ == "__main__":
    main()
