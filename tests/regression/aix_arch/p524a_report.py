#!/usr/bin/env python3
"""Phase 5.2.4a report generator (docs/54): everything from the saved raw data, no simulation.

    python3 tb/p524a_report.py    reads results/phase5_2_4a/{workloads/**, predictions.json, rtl_tests.json, baseline_reproduction.json,
                                  earlier_phases.json, contracts/, synth.json}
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
import p523_report as R3  # noqa: E402
import p524a as B  # noqa: E402
from p521_svg import Svg, Plot, fmt  # noqa: E402

OUT = B.OUT
Doc = P1.Doc
pct, f1, sgn, ratio, dist = P1.pct, R2.f1, R2.sgn, R2.ratio, R2.dist
ORGS = B.ORGS
W = B.workloads()
wb = B.wb
WLNAME = dict(R3.WLNAME, resident_k32="FULL resident weights", split_resident_k32="SPLIT resident weights", chain_full="FULL chain", chain_split="SPLIT chains", chain_k32="FULL fresh then chain",
              s32_resident_k64="32x32 FULL resident", t64_resident_k128="64x64 FULL resident K128", t64_split_k128="64x64 SPLIT K128 in phase", t64_chain="64x64 FULL chain", fresh_k16="FULL K16 (no chain)",
              split_k16="SPLIT K16 (no chain)", fresh_n13="FULL N13 (52-byte rows)", t64_fresh_k64="64x64 FULL K64 (no chain)")
FOLD = [("compute", ["COMPUTE"], "compute"), ("wait operand", ["WAIT_OPERAND", "WAIT_L0_RESPONSE", "WAIT_OPERAND_SOURCE", "WAIT_FEEDER_WRITE"], "operand"), ("wait load port", ["WAIT_MEMORY_PORT"], "port"),
        ("wait accumulator (rows owned / context)", ["WAIT_ACC_CONTEXT", "WAIT_ACC_ROW"], "acc"), ("result path full / L0 write backpressure", ["WAIT_RESULT_FIFO", "DOWNSTREAM_BACKPRESSURE"], "result"),
        ("converter", ["CONVERTER_CONFLICT"], "m2"), ("dependency (result not committed, arrival)", ["DEPENDENCY"], "m0"), ("mode / other", ["MODE_TRANSITION", "INJECTED_STALL", "OTHER"], "ctrl"),
        ("drain tail, idle, unused", ["DRAIN_TAIL", "IDLE", "UNUSED"], "idle")]
ORGLAB = {"b4x64": "4 x 64 1R1W", "b4x64_sp": "4 x 64 SP", "b8x32": "8 x 32 1R1W", "b8x32_sp": "8 x 32 SP", "b8x64": "8 x 64 1R1W", "b8x64_sp": "8 x 64 SP", "b4x128": "4 x 128 1R1W", "b4x128_sp": "4 x 128 SP"}
ARBN = {0: "reads first", 1: "writes first", 2: "alternate"}
WARBN = {0: "result writer first", 1: "round robin", 2: "background writer first"}
RPLN = {"shared": "with the operands, all banks", "apart": "own banks: last quarter", "half": "own banks: upper half"}


class Run(R3.Run):
    def __init__(self, d):
        super().__init__(d)
        self.layout = self.s["layout"]
        self.wbo, self.wb, self.bg, self.traffic = self.s.get("writeback"), self.s.get("wb"), self.s.get("bg"), self.s["traffic"]
        self._wtx = None

    @property
    def wtx(self):
        if self._wtx is None:
            self._wtx = self._gz("write_transactions.csv.gz") if self.wbo else []
        return self._wtx

    def cls(self, name, p=None):
        return sum(self.s["stall_5_2_3"][str(q)][name] for q in ((p,) if p is not None else self.parts))

    @property
    def sc(self):
        """target-equivalent bytes: a run at RxR moves (64 / R) times fewer bytes per word"""
        return 64 // self.config["array"]["R"]

    @property
    def rounds(self):
        return len(self.tiles) / len(self.parts)

    def client(self, name):
        return next((c for c in self.traffic["clients"] if c["client"].startswith(name)), None)


def load():
    D = {}
    for dp, dn, fn in sorted(os.walk(os.path.join(OUT, "workloads"))):
        if "config.json" in fn:
            r = Run(dp)
            D[(r.id, r.mode)] = r
    return D


def rid(wl, org, w=None, lay=None):
    lay = lay or ("bank_aware" if (w and w["rpl"] == "apart") else "bank_half" if (w and w["rpl"] == "half") else "padded")
    return B.run_id(dict(workload=wl, org=org, layout=lay, wb=w))


def base_org(o):
    """the organisation without its read / write arbitration (which an ideal-sink run does not exercise)"""
    return o.replace("_sp_wf", "_sp").replace("_sp_alt", "_sp")


def sink_of(D, r):
    """the ideal-sink run of the same workload and layout on the same organisation; an ideal-sink run does not write, so where the single-port
    organisation was not run with the sink, the 1R1W organisation of the same banks and word is the same run"""
    s = D.get((f"{r.wl}__{base_org(r.org)}__{r.layout}__sink", r.mode))
    return s if s is not None else D.get((f"{r.wl}__{base_org(r.org).replace('_sp', '')}__{r.layout}__sink", r.mode))


REFWL = {"chain_full": "fresh_k16", "chain_split": "split_k16", "t64_chain": "t64_fresh_k64"}


def ref_of(D, r):
    """what a run is compared with: the ideal sink on the same organisation and layout; for a chain (which needs writeback) the same shapes without the dependency"""
    s = sink_of(D, r)
    if s is None and r.wl in REFWL and r.wbo:
        s = D.get((B.run_id(dict(workload=REFWL[r.wl], org=r.org, layout=r.layout, wb=dict(r.wbo, bg=0, lanes=1, mode="seq", burst=1, rel="any", warb=0))), r.mode))
    return s


def dd(D, r):
    """distance to the reference run in the run interval"""
    s = ref_of(D, r)
    return None if s is None or r.ii is None or s.ii is None else dist(r.ii, s.ii)


def dcyc(D, r):
    s = ref_of(D, r)
    return None if s is None else dist(r.cycles, s.cycles)


def demand_of(r):
    """Words per round the run moves through the banks, and what that needs of them. [ANALYTICAL on TRACE_DERIVED counts]
    A round is one tile (FULL) or one tile per partition (SPLIT). read / write words per round against the banks: single-port
    banks share the port time (interval >= (read + write words) / banks); 1R1W banks have it twice (interval >= read words / banks
    and >= write words / banks); result regions in g banks need interval >= result words / g whatever the port type."""
    l0, c = r.l0, r.config["l0"]
    nb, acc = c["NB"], c["ACC"]
    rw = l0["read_words"] / r.rounds
    ww = (r.wb["words"] / r.rounds) if r.wb else 0.0
    bgw = (r.bg["words"] / r.cycles) if r.bg else 0.0
    g = len(r.wb["result_banks"]) if (r.wb and r.wb["result_banks"]) else nb
    og = len(r.config["layout"]["bank_group"]) if r.config["layout"]["bank_group"] else nb
    if c["TP"]:
        b = max(rw / og, ww / g) * acc
    elif r.wb and r.wb["result_banks"]:
        b = max(rw / og, ww / g) * acc
    else:
        b = (rw + ww) / nb * acc
    return dict(read_words=rw, write_words=ww, bg_words_per_cycle=bgw, bound=b, result_banks=g, operand_banks=og)


def summary_rows(D, PR):
    rows = []
    for (i, mode), r in sorted(D.items(), key=lambda kv: (list(B.STAGES).index(kv[1].stage), kv[0])):
        p = PR["runs"].get(f"{r.id}/{r.cfg}") or {}
        l0, c, w, wo, bg, tr = r.l0, r.config, r.wb or {}, r.wbo or {}, r.bg or {}, r.traffic
        s = ref_of(D, r)
        rd, wr = r.client("operand"), r.client("result")
        rows.append(dict(stage=r.stage, run_id=r.id, workload=r.wl, organisation=r.org, layout=r.layout, array=f"{c['array']['R']}x{c['array']['C']}", held_out=r.held, passed=r.s["passed"], consistent=r.s["consistent"],
                         l0_banks=c["l0"]["NB"], l0_word_bytes=c["l0"]["WB"], l0_port="1R1W" if c["l0"]["TP"] else "SP", l0_read_write_arbitration=None if c["l0"]["TP"] else ARBN[c["l0"]["ARB"]],
                         l0_read_latency=c["l0"]["RLAT"], l0_accept_interval=c["l0"]["ACC"],
                         result_sink="writeback" if wo else "ideal sink", result_format=wo.get("fmt"), result_placement=wo.get("rpl"), write_write_arbitration=None if not wo else WARBN[wo["warb"]],
                         fixed_write_wiring=wo.get("wfix"), mask_granularity=wo.get("maskg"), cycles=r.cycles, utilization=round(r.util, 5), run_interval=None if r.ii is None else round(r.ii, 3),
                         reference_run=None if s is None else s.id, reference_cycles=None if s is None else s.cycles, reference_run_interval=None if s is None or s.ii is None else round(s.ii, 3),
                         distance_to_reference=None if dd(D, r) is None else round(dd(D, r), 5), distance_in_cycles=None if dcyc(D, r) is None else round(dcyc(D, r), 5),
                         read_words=l0["read_words"], read_physical_bytes_per_cycle=round(rd["physical_bytes_per_cycle"], 3), read_payload_bytes_per_cycle=round(rd["payload_bytes_per_cycle"], 3),
                         l0_conflict_cycles=l0["conflict_cycles"], write_write_conflict_cycles=None if not wo else sum(l0["bank_write_write_conflict_cycles"]),
                         wb_lanes=w.get("lanes"), wb_rows=w.get("rows"), wb_words=w.get("words"), wb_payload_bytes_per_cycle=None if not wo else round(w["payload_bytes_per_cycle"], 3),
                         wb_physical_bytes_per_cycle=None if not wo else round(w["physical_bytes_per_cycle"], 3), wb_lane_wait_cycles=w.get("lane_wait_cycles"), wb_row_blocked_cycles=w.get("row_blocked_cycles"),
                         wb_result_path_hold_cycles=w.get("result_path_hold_cycles"), result_fifo_full_cycles=w.get("fifo_full_cycles", r.s["result_path"]["fifo_full_cycles"]),
                         wb_rows_in_several_cycles=w.get("rows_written_in_several_cycles"), tile_commit_after_last_drain_mean=None if not wo else w["tile_commit_after_last_drain_cycles"]["mean"],
                         dependency_wait_cycles=None if not wo else sum(w["dependency_wait_cycles"]), chained_tiles=w.get("chained_tiles"),
                         bg_requested_bytes_per_cycle=bg.get("requested_bytes_per_cycle"), bg_lanes=bg.get("lanes"), bg_bytes_per_cycle=None if not bg else round(bg["bytes_per_cycle"], 3), bg_wait_lane_cycles=bg.get("wait_lane_cycles"),
                         total_physical_bytes_per_cycle=round(tr["total_physical_bytes_per_cycle"], 3), read_utilization=round(tr["read_utilization"], 4), write_utilization=round(tr["write_utilization"], 4),
                         port_time_utilization=None if tr["port_time_utilization"] is None else round(tr["port_time_utilization"], 4), bank_port_utilization_max=round(max(l0["bank_port_utilization"]), 4),
                         predicted_cycles=p.get("cycles"), prediction_error_cycles=None if "cycles" not in p else r.cycles - p["cycles"], dir=os.path.relpath(r.dir, OUT)))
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
            st = r.s["stall_5_2_3"][str(p)]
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


def bank_chart(runs, labels, title):
    """per bank: share of cycles with a read, a write, a request that was not granted, a write that lost the bank to another write"""
    LX, PW, RH = 300, 660, 15
    rowsn = sum(len(r.l0["bank_reads"]) for r in runs)
    s = Svg(LX + PW + 90, 44 + RH * rowsn + 16 * len(runs) + 34, title)
    s.legend(LX, 14, [("port", "read granted"), ("m1", "write granted"), ("result", "a request not granted"), ("acc", "of which: a write that lost the bank to another write")])
    y = 30
    for r, lab in zip(runs, labels):
        s.text(4, y + 10, lab, 11, "ink", weight="600")
        y += 14
        cyc = r.s["elapsed_cycles"]
        ww = r.l0.get("bank_write_write_conflict_cycles") or [0] * len(r.l0["bank_reads"])
        for b in range(len(r.l0["bank_reads"])):
            rd, wr, cf, wc = r.l0["bank_reads"][b] / cyc, r.l0["bank_writes"][b] / cyc, r.l0["bank_conflict_cycles"][b] / cyc, ww[b] / cyc
            s.text(LX - 8, y + RH - 4, f"bank {b}", 9.5, "ink2", "end")
            s.rect(LX, y + 1, PW, RH - 3, "grid", opacity=0.35)
            two = r.config["l0"]["TP"] != 0
            x = LX
            for k, (v, col, nm) in enumerate(((rd, "port", "read"), (wr, "m1", "write"))):
                if v > 0:
                    if two:
                        s.rect(LX + 0.5, y + 2 + k * (RH - 5) / 2, max(PW * v - 1, 0.6), (RH - 5) / 2 - 0.5, col, f"{lab}, bank {b}: {nm} port busy in {100 * v:.1f} % of the cycles", rx=1)
                    else:
                        s.rect(x + 0.5, y + 2, max(PW * v - 1, 0.6), RH - 5, col, f"{lab}, bank {b}: {nm} in {100 * v:.1f} % of the cycles", rx=1.5)
                x += PW * v
            if cf > 0:
                s.rect(LX + PW * (1 - min(cf, 1)), y + RH - 5, PW * min(cf, 1), 3, "result", f"{lab}, bank {b}: a request waited in {100 * cf:.1f} % of the cycles")
            if wc > 0:
                s.rect(LX + PW * (1 - min(wc, 1)), y + RH - 8, PW * min(wc, 1), 3, "acc", f"{lab}, bank {b}: a write lost the bank to another write in {100 * wc:.1f} % of the cycles")
            s.text(LX + PW + 4, y + RH - 4, f"{100 * rd:.0f} % / {100 * wr:.0f} %" if two else f"{100 * (rd + wr):.0f} %", 9, "ink2")
            y += RH
        y += 2
    pl = Plot(s, LX, y, PW, 0, (0, 100), (0, 1)); pl.xaxis(label="share of the run's cycles (bars from the right: cycles with a request not granted); right: port time used (1R1W: read port / write port)", n=10)
    return s


def write_timeline(runs, labels, title, window):
    """the write path over a window of cycles: per run, result-writer lanes granted / waiting, background lanes granted, result FIFO level, tile commits"""
    x0, x1 = window
    LX, PW, RH = 250, 780, 46
    s = Svg(LX + PW + 30, 40 + (RH + 22) * len(runs) + 30, title)
    s.legend(10, 14, [("m1", "result words granted"), ("result", "result words waiting for a bank"), ("m0", "background words granted"), ("acc", "result FIFO rows (0 to 4)"), ("ink", "tile committed")], gap=12)
    y = 30
    bits = lambda v: bin(int(v)).count("1")
    for r, lab in zip(runs, labels):
        s.text(4, y + 14, lab, 11, "ink", weight="600")
        s.text(4, y + 28, f"{r.cycles:,} cycles", 10, "ink2")
        nl = max(1, r.wb["lanes"]) if r.wb else 1
        pl = Plot(s, LX, y, PW, RH, (x0, x1), (0, nl))
        s.rect(LX, y, PW, RH, "grid", opacity=0.25)
        cx = [c for c in r.cx if x0 <= int(c["cycle"]) < x1]
        w = PW / (x1 - x0)
        for c in cx:
            t = int(c["cycle"])
            if "wb_lane_grant" in c:
                g, v, b = bits(c["wb_lane_grant"]), bits(c["wb_lane_valid"]), bits(c["bg_lane_grant"])
                if g:
                    s.rect(pl.X(t), pl.Y(g), max(w - 0.3, 0.5), pl.Y(0) - pl.Y(g), "m1")
                if v - g > 0:
                    s.rect(pl.X(t), pl.Y(v), max(w - 0.3, 0.5), pl.Y(g) - pl.Y(v), "result")
                if b:
                    s.rect(pl.X(t), y + RH + 2, max(w - 0.3, 0.5), 3 + 1.5 * b, "m0")
                if int(c["wb_tile_commit"]):
                    s.line(pl.X(t) + w / 2, y - 3, pl.X(t) + w / 2, y + RH, "ink", 1.2)
        pts = [(int(c["cycle"]), nl * int(c["fifo"]) / 4) for c in cx]
        if pts:
            pl.steps(pts, stroke="acc", end=x1, width=1.2)
        y += RH + 22
    pl = Plot(s, LX, y - 10, PW, 0, (x0, x1), (0, 1)); pl.xaxis(label="cycle", n=8)
    return s


# ---------------------------------------------------------------- the report

def build(D, PR):
    d = Doc()
    g = lambda i, m="M2": D.get((i, m))
    rd = lambda n: json.load(open(os.path.join(OUT, n))) if os.path.exists(os.path.join(OUT, n)) else None
    RT, BR, SY, EP = rd("rtl_tests.json"), rd("baseline_reproduction.json"), rd("synth.json"), rd("earlier_phases.json")
    rows = summary_rows(D, PR)
    npass = sum(r.s["passed"] for r in D.values()); ncons = sum(bool(r.s["consistent"]) for r in D.values())
    withp = [(r, PR["runs"][f"{r.id}/{r.cfg}"]) for r in D.values() if f"{r.id}/{r.cfg}" in PR["runs"]]
    comp = lambda r: [t["completion_cycle"] for t in r.tiles]
    exact = [r for r, p in withp if p["cycles"] == r.cycles and p["compute_starts"] == [t["compute_start_cycle"] for t in r.tiles] and p["completions"] == comp(r)]
    held = [r for r, p in withp if p["held_out"]]
    heldx = [r for r in held if r in exact]
    WBR = [r for r in D.values() if r.wbo]
    I = rid
    rk, ss, fk, sr = "resident_k32", "split_k32_stag", "fresh_k32", "split_resident_k32"
    X = dict(g=g, I=I, rows=rows, RT=RT, BR=BR, SY=SY, EP=EP, exact=exact, held=held, heldx=heldx, withp=withp, WBR=WBR)
    N = lambda v, nd=0: "n/a" if v is None else f"{v:,.{nd}f}"
    P = lambda v, nd=1: sgn(v, nd)
    X.update(N=N, P=P)

    d.h(1, "AIX v2 Phase 5.2.4a: Multi-Client L0 Write Path and Result Writeback")
    d.p("Generated by `tb/p524a_report.py` from the raw profiling data in `results/phase5_2_4a/workloads/` "
        f"({len(D)} RTL runs), the predictions committed before those runs, the correctness records and the synthesis results. Method and definitions: `docs/54-phase524a-l0-write-path.md`. "
        "Evidence labels: **RTL_SIMULATED** (Verilator), **TRACE_DERIVED** (from the saved per-cycle, per-beat, per-write and per-event records), **CYCLE_SIMULATED** (control-only cycle model), **ANALYTICAL**, "
        "**SYNTHESIZED** (Yosys, generic gates), **ASSUMPTION**. The L0 banks are behavioural memories behind a macro-shaped interface: no SRAM macro, no timing closure, no area or power is claimed. "
        "Sizes are given at the target (64x64, 256-byte bus, 256 KiB L0, 64-byte words unless stated); a 16x16 run uses the same organisation scaled by four in bytes, which is what 'target-equivalent' means below. "
        "This is milestone **a** of five; DMA refill (b), FIFO depth and converter contention (c), vector-unit traffic (d) and the concurrent system (e) are not part of it, and the L0 architecture is not frozen here.")
    sections(d, D, PR, X)
    return d, rows


def sections(d, D, PR, X):
    g, I, N, P, RT, BR, SY, EP = X["g"], X["I"], X["N"], X["P"], X["RT"], X["BR"], X["SY"], X["EP"]
    rk, ss, fk, sr = "resident_k32", "split_k32_stag", "fresh_k32", "split_resident_k32"
    exact, held, heldx, withp, WBR = X["exact"], X["held"], X["heldx"], X["withp"], X["WBR"]
    npass = sum(r.s["passed"] for r in D.values()); ncons = sum(bool(r.s["consistent"]) for r in D.values())
    tf, tr_, tss, tsp = "t64_fresh_k128", "t64_resident_k128", "t64_split_k128_stag", "t64_split_k128"
    cyc = lambda i: g(i).cycles
    W0 = wb()

    # ------------------------------------------------------------ engineering summary
    d.h(2, "Engineering summary")
    SY = X["SY"]
    b0, s0 = g(I(rk, "b4x64", W0)), g(I(rk, "b4x64", None))
    t0, ts0 = g(I(tf, "b4x64", W0)), g(I(tf, "b4x64", None))
    spw, spr, spa = g(I(ss, "b4x64_sp_wf", W0)), g(I(ss, "b4x64_sp", W0)), g(I(ss, "b4x64_sp_alt", W0))
    sps = g(I(ss, "b4x64_sp", None))
    t4sp = g(I(tsp, "b4x64_sp_wf", W0)); t4s = g(I(tsp, "b4x64", None)); t8sp = g(I(tsp, "b8x64_sp", W0)); tf4sp = g(I(tf, "b4x64_sp_wf", W0))
    ap, hf = g(I(rk, "b8x64_sp", wb(rpl="apart"))), g(I(rk, "b8x64_sp", wb(rpl="half")))
    tap, thf = g(I(tf, "b8x64_sp", wb(rpl="apart"))), g(I(tf, "b8x64_sp", wb(rpl="half")))
    c1, c2, c3 = g(I(rk, "b4x64", wb(bg=4, lanes=4))), g(I(rk, "b4x64", wb(bg=4, lanes=4, warb=1))), g(I(rk, "b4x64", wb(bg=4, lanes=4, warb=2)))
    chn, chr_ = g(I("chain_full", "b4x64", wb(fmt="bf16"))), g(I("fresh_k16", "b4x64", wb(fmt="bf16")))
    dem = demand_of
    L = [
        f"**{len(D)} RTL runs, {npass} pass bit-exact with every L0 word checked at the end, {ncons} with consistent raw data; {len(exact)} of {len(withp)} equal the predictions committed beforehand in total cycles, in every tile's "
        f"compute start and in every tile's completion, the {len(heldx)} of {len(held)} held-out configurations included** (section 11).",
        f"**A result row is written in the cycle after it leaves the result path, when its banks are free.** On the provisional default (4 x 64-byte 1R1W banks) result writeback costs {b0.cycles - s0.cycles} cycle per run against the ideal sink "
        f"at 16x16 ({N(b0.cycles)} against {N(s0.cycles)}) and {t0.cycles - ts0.cycles} at the 64x64 target ({N(t0.cycles)} against {N(ts0.cycles)}, FULL 64 x 128 x 64 with binary32 results); no result word waits for a bank in either run. "
        "A tile is now complete when its last word is in the memory: " + f"{N(b0.wb['tile_commit_after_last_drain_cycles']['mean'], 1)} cycles after its last accumulator row is drained.",
        "**Independent ports do not remove write / write contention.** A bank takes one write per cycle. " + (
            f"With a second writer of four words per cycle on the same 1R1W banks, the run is unchanged while the result writer has priority ({N(c1.cycles)} cycles), and {P(dcyc(D, c2))} / {P(dcyc(D, c3))} slower with round-robin / "
            f"background-first arbitration ({N(c2.wb['lane_wait_cycles'])} / {N(c3.wb['lane_wait_cycles'])} lane-cycles of result words waiting): a blocked result row stops the drain, and a blocked drain freezes the engine (section 6)."
            if c1 and c2 and c3 else ""),
        "**Single-port banks: the arbitration policy decides who pays, the aggregate bandwidth decides whether anyone has to.** " + (
            f"4 x 64 single-port, staggered SPLIT with fresh operands: reads first {P(dcyc(D, spr))}, alternate {P(dcyc(D, spa))}, writes first {P(dcyc(D, spw))} against the ideal sink. "
            if spr and spa and spw else "") + (
            f"At the target, in-phase SPLIT needs {N(dem(t4sp)['read_words'] + dem(t4sp)['write_words'])} bank words per round of {N(t4s.ii, 0)} cycles, more than four single-port banks have: {P(dcyc(D, t4sp))} "
            f"with writes first ({N(t4sp.cycles)} against {N(t4s.cycles)} cycles); FULL with fresh operands is at the edge ({P(dcyc(D, tf4sp))}); eight 64-byte single-port banks, two buses of bandwidth, carry both "
            f"({P(dcyc(D, t8sp))}), and eight 32-byte ones behave as four 64-byte ones (sections 4, 5 and 9)." if t4sp and t8sp else ""),
        "**Bank-separated results on single-port banks need as many result banks as a row has words.** " + (
            f"Results in a quarter of 8 x 64 (two banks, a 256-byte row takes two cycles) cost {P(dcyc(D, ap))} at 16x16 and {P(dcyc(D, tap))} at the target, on 1R1W banks as well: the engine drains a row per cycle at the end of a tile and "
            f"the four-row result FIFO cannot absorb a writer at half that rate. Results in half of the banks (four banks, a row per cycle): {P(dcyc(D, hf))} and {P(dcyc(D, thf))}; but then the operands must fit the other half "
            "(the staggered SPLIT workload with fresh operands does not). The result FIFO depth is the subject of milestone c (section 5)." if ap and hf and tap and thf else ""),
        "**A tile can read what another tile wrote.** " + (
            f"A chain of {len(chn.tiles)} tiles 16 x 16 x 16, each reading the BF16 result of the one before it from L0, runs bit-exact on every organisation tried; the consumer is held until its producer's commit. The chain takes "
            f"{N(chn.cycles)} cycles against {N(chr_.cycles)} for the same tiles without the dependency: a tile cannot be loaded while the tile before it computes, so the engine's overlap of load, compute and drain is lost "
            "(section 8)." if chn and chr_ else ""),
        ("**Cost of the write path [SYNTHESIZED]:** " + (
            f"the result writer is {N(SY['writer']['wb64']['ge_low'])} - {N(SY['writer']['wb64']['ge_high'])} gate equivalents, mostly its {N(SY['writer']['wb64']['row_register_bits'])}-bit row register; two write clients of four "
            f"lanes add {N(SY['banked']['b4x64_2c']['ge_high_without_storage'] - SY['banked']['b4x64_w1']['ge_high_without_storage'])} GE of write multiplexing to the 4 x 64 array over a single one-lane writer, and "
            f"{N(SY['banked']['b4x64_2c_wfix']['ge_high_without_storage'] - SY['banked']['b4x64_w1']['ge_high_without_storage'])} with write lanes wired to fixed banks, which aligned result rows allow (section 12)."
            if SY and "ge_high" in SY["writer"].get("wb64", {}) and all("ge_high_without_storage" in SY["banked"].get(k, {}) for k in ("b4x64_2c", "b4x64_w1", "b4x64_2c_wfix")) else "section 12.")),
        "**Not in this milestone:** the DMA client and sustained execution beyond the operand pools (b), result FIFO depth and converter contention (c), vector-unit traffic (d), the concurrent system (e). No change to matrix computation, "
        "row ownership, operand-context release, K blocking or the converter. Milestone 5.2.4b has not been started.",
    ]
    d.ul(L)
    X["summary_index"] = len(d.items) - 1

    # ------------------------------------------------------------ 1
    d.h(2, "1. What was built and how it is compared")
    d.ul([
        "**`rtl/l0/l0_banked.v`, write side**: NWC write clients of NWL lanes each. A lane carries one word per cycle (address, data, byte mask) and gets its grant in the same cycle. A bank takes one write per cycle whatever its "
        "port type; among the lanes that ask for a bank the arbitration picks by client (lowest first, round robin, or highest first) and then the lowest lane. Optionally a write lane is wired to fixed banks.",
        "**`rtl/l0/l0_wback.v`, the result writer**: one row register of 4 C bytes with a pending bit per word; lane j is word j of the row; a word stays requested until its bank grants it; the next row is taken in the cycle the last "
        "word is granted. Destinations (word of row 0, row stride, bytes per row) are queued per partition. Rows start on word boundaries: no shifter. The last word of a short row is written with a byte mask. "
        "A commit pulse marks the cycle in which a tile's last word is written.",
        "**Bench**: the phase-4 result path (`rtl/fwd/drain_fwd.v`: a FIFO of four rows and an epilogue register) feeds the result writer instead of the ideal sink. Client 0 is the result writer, client 1 the background writer of "
        "phase 5.2.3, which can now issue several words per cycle. A tile is complete at its commit. A tile whose A block is another tile's result waits for that tile's completion.",
        "**Comparison**: every writeback run has an ideal-sink run of the same workload on the same L0 organisation and operand layout (stage `baseline`): the difference is what writeback costs. 'Distance' is the relative difference in the "
        "run interval (the pace of compute starts over the whole run); 'in cycles' is the relative difference in total cycles, which also contains the wait for the last commit. An ideal-sink run does not write, so the read / write "
        "arbitration of single-port banks plays no part in it, and where a single-port organisation was not run with the sink the 1R1W organisation of the same banks is the same run.",
        "**Organisations**: the square the review asked for, at one capacity: 4 x 64 and 8 x 32 (one bus of aggregate bandwidth, four and eight banks), 4 x 128 and 8 x 64 (two buses), each 1R1W and single-port; "
        "for single-port banks the three read / write arbitration policies.",
    ])
    hdr = ["Workload", "Array", "Tiles", "Shape M x K x N", "What it is", "Operand bytes read per round", "Result bytes per round (binary32)", "Matrix interval K + N - 1"]
    rws = []
    for wl in ("resident_k32", "fresh_k32", "split_resident_k32", "split_k32_stag", "split_k32", "split_shared_k32", "fresh_n12", "chain_full", "chain_split", "chain_k32", "s32_resident_k64", "t64_resident_k128", "t64_fresh_k128",
               "t64_split_k128_stag", "t64_split_k128", "t64_chain"):
        r = next((x for x in D.values() if x.wl == wl and x.wbo and x.wbo["fmt"] == ("bf16" if "chain" in wl else "f32") and not x.bg), None)
        if r is None:
            continue
        j = r.config["workload"]
        sh = j["tile_shapes_m_k_n"]
        rdb = r.client("operand")["payload_bytes"] / r.rounds
        wrb = r.wb["payload_bytes"] / r.rounds
        rws.append([f"`{wl}`", r.config["array"]["R"], j["tiles"], "; ".join(f"{m} x {k} x {n}" for m, k, n in sh), W[wl]["why"], N(rdb, 0), N(wrb, 0) + (" (BF16)" if "chain" in wl else ""), " / ".join(str(k + n - 1) for m, k, n in sh)])
    d.table(hdr, rws, "The workloads. A round is one tile (FULL) or one tile of each partition (SPLIT). Fresh operands and results that nothing reads cycle through pools of three blocks / regions so that the workload fits L0.", "TRACE_DERIVED")

    # ------------------------------------------------------------ 2
    d.h(2, "2. Correctness")
    if RT:
        u, uw, e, mu = RT["regress"]["unit_l0"], RT["regress"]["unit_writer"], RT["regress"]["engine"], RT.get("mutants")
        d.p(f"**L0 unit bench with several write clients** (`tb/l0/tb_l0.sv`): {u['runs']} runs ({u['parameter_sets']} parameter sets x 5 stimulus settings), {u['failing']} failing; {N(u['writes'])} words written, "
            f"{N(u['write_write_conflict_cycles'])} cycles with a write / write conflict, {N(u['cycles_with_several_banks_written'])} cycles with several banks written. Checked: one write per bank per cycle, a grant only for the bank "
            "the lane names and only on a lane wired to it, every word issued written exactly once, a single-port bank never reading and writing together, and fairness: with round-robin arbitration a client that asks for a bank loses "
            f"it to the other clients at most (clients - 1) times in a row (true in all {sum(1 for t in u['tests'] if t['parameters'].get('WARB') == 1)} round-robin runs: "
            f"{all(t['max_losses_in_a_row_to_other_write_clients'] <= t['parameters'].get('NWC', 1) - 1 for t in u['tests'] if t['parameters'].get('WARB') == 1)}; the largest value seen is "
            f"{u['max_losses_in_a_row_to_other_write_clients_round_robin']}, with four clients); with fixed priority the worst case seen was {u['max_losses_in_a_row_to_other_write_clients_fixed_priority']} "
            "(no bound: fixed priority can starve). Within one client the lowest lane goes first, so a client must not keep re-requesting a bank on a low lane while a higher lane waits for it; the result writer never does. [RTL_SIMULATED]")
        d.p(f"**Result writer unit bench** (`tb/l0/tb_wb.sv`): {uw['runs']} runs ({uw['parameter_sets']} parameter sets x 5), {uw['failing']} failing; {N(uw['tiles'])} tiles, {N(uw['rows'])} rows, {N(uw['result_words'])} result words, "
            f"{N(uw['competitor_words'])} words of a competing writer, {N(uw['reads'])} reads. Per granted word: address, data and mask against the row; every word of a row once; "
            f"{N(uw['rows_written_in_several_cycles'])} rows were written in several cycles (partial row writes). At every commit all bytes of the tile were in the reference memory; {N(uw['reads_of_committed_tiles'])} reads were aimed at "
            f"committed tiles and returned the reference's data. Same-address hazards: {N(uw['same_word_read_write_cycles'])} cycles with a read and a write of the same word (old or new data as configured), "
            f"{N(uw['competitor_writes_into_the_row_being_written'])} competitor writes into the row being written (the memory then follows the order of the grants). "
            f"{N(uw['rows_presented_before_their_descriptor'])} rows were presented before their destination existed and were not taken until it did. Result-path backpressure: {N(uw['row_hold_cycles'])} cycles with a row held back. "
            "Conservation at the end: rows in = rows committed, words expected = words written, every bank word equal to the reference. [RTL_SIMULATED]")
        d.p(f"**Engine with result writeback** (8x8, 64 KiB L0): {e['runs']} runs on 15 kinds of L0, {e['failing']} failing: {N(e['tiles'])} tiles, {N(e['result_rows'])} result rows, {N(e['result_words'])} words, "
            f"{N(e['rows_written_in_several_cycles'])} rows written in several cycles, {N(e['chained_tiles'])} chained tiles with {N(e['dependency_wait_cycles'])} dependency-wait cycles, {N(e['background_words'])} background words, "
            f"{N(e['write_write_conflict_cycles'])} write / write conflict cycles. Shapes are random in two workloads, operands contain NaN, infinities, zeros and subnormals in two (one of them a chain, so the BF16 conversion of "
            f"special values is read back and multiplied). The cycle model was compared on the {e['model_compared']} runs with fixed shapes: {e['model_differs']} differ. [RTL_SIMULATED / CYCLE_SIMULATED]")
        if mu:
            d.p(f"**Seeded bugs**: {mu['seeded']} in the write path, {mu['detected']} detected, all as expected: {mu['all_as_expected']}. The one not detected is the one that must not be (fixed write-lane wiring not enforced: "
                "the benches only send what the wiring allows).")
            d.table(["Seeded bug", "Outcome"], [[l.split(": detected")[0].split(": not detected")[0], ("detected: " + l.split("detected (")[1].rstrip(")")[:150]) if "detected (" in l else "not detected (as intended)"] for l in mu["results"]],
                    "Seeded bugs in `rtl/l0/l0_banked.v` (write side) and `rtl/l0/l0_wback.v`, and the first check that fails.", "RTL_SIMULATED")
    if BR:
        d.p(f"**Baseline reproduction**: {BR['runs']} ideal-sink runs of this milestone are runs phase 5.2.3 also made (same workload, organisation and layout); {BR['equal']} have the same total cycles and the same compute start "
            "of every tile, on the changed bench, write side and workload builder. [RTL_SIMULATED]")
    if EP:
        d.p("**Earlier phases on the changed sources**: " + "; ".join(f"{c['what']}: {'pass' if c['exit_code'] == 0 else 'FAIL'}" for c in EP["checks"]) + ". [RTL_SIMULATED]")
    d.table(["Check asked for by the review", "Where it is verified in this milestone", "Status"], [
        ["A tile is not complete before its result writes are committed and visible", "bench: completion = commit pulse; unit bench: every byte in the memory at the commit; chained tiles read it", "verified"],
        ["Producer - consumer chaining", "engine runs `chain*` (8x8, 16x16, 64x64): the consumer's operand is read from the producer's result region; stale data in the region otherwise", "verified"],
        ["Partial result writes", "unit and engine benches: rows written in several cycles, short rows with byte masks (N < C), mask granularity 1 and 4", "verified"],
        ["Same-address hazards", "unit benches: read during write of the same word (both RDW settings), two writers on the same word", "verified for the L0; scheduling-level protection is 5.2.4b"],
        ["Result FIFO backpressure", "every run with a waiting result word: the row register holds, the FIFO fills, the drain stops, nothing is lost", "verified (depth 4 only; sweep is 5.2.4c)"],
        ["Request conservation; no lost or duplicated transaction", "words expected = words written = write transactions; rows; descriptors = beats; final image", "verified"],
        ["Arbitration fairness", "unit bench bound for round robin; fixed priority reported as unbounded", "verified"],
        ["DMA overwrite prevention, live operand protection", "needs the DMA client and residency tracking", "milestone 5.2.4b"],
    ], "The correctness list of the review against this milestone.")
    sections2(d, D, PR, X)


def otable(d, D, wls, orgs, w, caption, extra=()):
    N, P, g, I = lambda v, nd=0: "n/a" if v is None else f"{v:,.{nd}f}", lambda v, nd=1: sgn(v, nd), lambda i: D.get((i, "M2")), rid
    hdr = ["Workload", "Organisation", "Port", "Banks", "Aggregate B/cycle", "Ideal sink, cycles", "Writeback, cycles", "In cycles", "Distance (run interval)", "Result words waiting, lane-cycles", "Rows written in several cycles",
           "Result path held, cycles", "Result FIFO full, cycles", "Commit after last drain, cycles", "Bank conflict cycles", "Matrix utilization"]
    rws = []
    for wl in wls:
        for o in orgs:
            oo, ww = (o if isinstance(o, str) else o[0]), (w if isinstance(o, str) else o[1])
            r = g(I(wl, oo, ww))
            if r is None:
                continue
            s = sink_of(D, r)
            c = r.config["l0"]
            rws.append([WLNAME.get(wl, wl), oo + ("" if ww["rpl"] == "shared" else f" ({RPLN[ww['rpl']]})"), "1R1W" if c["TP"] else "SP, " + ARBN[c["ARB"]], c["NB"], N(c["NB"] * c["WB"] * r.sc / c["ACC"]), N(s.cycles) if s else "n/a", N(r.cycles),
                        P(dcyc(D, r)), P(dd(D, r)), N(r.wb["lane_wait_cycles"]), N(r.wb["rows_written_in_several_cycles"]), N(r.wb["result_path_hold_cycles"]), N(r.wb["fifo_full_cycles"]),
                        N(r.wb["tile_commit_after_last_drain_cycles"]["mean"], 1), N(r.l0["conflict_cycles"]), pct(r.util)])
    d.table(hdr, rws, caption, "RTL_SIMULATED")


def sections2(d, D, PR, X):
    g, I, N, P, SY = X["g"], X["I"], X["N"], X["P"], X["SY"]
    rk, ss, fk, sr = "resident_k32", "split_k32_stag", "fresh_k32", "split_resident_k32"
    tf, tr_, tss, tsp = "t64_fresh_k128", "t64_resident_k128", "t64_split_k128_stag", "t64_split_k128"
    W0 = wb()

    # ------------------------------------------------------------ 3 analytical requirements
    d.h(2, "3. What the banks must carry: the arithmetic")
    d.p("A round of the matrix (one tile in FULL mode, one tile per partition in SPLIT mode) cannot repeat faster than the matrix interval T = K + N - 1. In that interval the L0 banks must serve, in bank words of W bytes: "
        "the operand beats the feeder reads (an A row of K BF16 elements is one beat of 2 K bytes; two B rows of C elements are one beat of 4 C bytes), and the result rows written (M rows of 4 N bytes as binary32, 2 N as BF16). "
        "With beat-aligned operands and word-aligned result rows, a beat or a row of b bytes is ceil(b / W) words in ceil(b / W) different banks. [ANALYTICAL]")
    d.ul([
        "**Read words per round** R = sum over the blocks loaded of beats x words per beat. **Write words per round** V = M x ceil(4 N / W) per tile.",
        "**1R1W banks** (B banks): the read ports must carry R and the write ports V: T >= R / B and T >= V / B. Reads and writes do not compete; writes compete with other writes.",
        "**Single-port banks**: one access per bank and cycle, so T >= (R + V) / B, and the arbitration policy decides which side waits when the sum does not fit.",
        "**Result rows in g banks of their own**: T >= V / g, and a row of w words takes ceil(w / g) cycles; the operands then have B - g banks: T >= R / (B - g).",
        "**A second writer** of v words per cycle takes v / B of every bank's write time (1R1W) or port time (single-port) if it writes all banks alike.",
        "These are throughput bounds. They say nothing about bursts: the engine drains the M rows of a tile one per cycle, so a writer slower than a row per cycle fills the four-row result FIFO within a tile even when the average fits.",
    ])
    hdr = ["Target workload (64x64, K = 128, 64-byte words)", "T", "Operand bytes read / round", "Read words R", "Read B/cycle at T", "Result bytes / round", "Write words V", "Write B/cycle at T", "Total words per cycle at T",
           "4 single-port banks: (R + V) / 4", "4 x 1R1W: max(R, V) / 4", "8 single-port banks: (R + V) / 8", "Measured interval, ideal sink", "Measured, 4 x 64 1R1W", "4 x 64 SP writes first", "8 x 64 SP"]
    rws = []
    for wl, name in ((tr_, "FULL 64 x 128 x 64, resident weights"), (tf, "FULL 64 x 128 x 64, fresh operands"), (tss, "SPLIT 2 x (32 x 128 x 64), independent, fresh, staggered"), (tsp, "the same, in phase")):
        r = g(I(wl, "b4x64", W0)); s = g(I(wl, "b4x64", None)); a, b8 = g(I(wl, "b4x64_sp_wf", W0)), g(I(wl, "b8x64_sp", W0))
        if r is None:
            continue
        dm = demand_of(r)
        T = 191
        R_, V_ = dm["read_words"], dm["write_words"]
        rws.append([name, T, N(r.client("operand")["payload_bytes"] / r.rounds), N(R_), N(R_ * 64 / T, 1), N(r.wb["payload_bytes"] / r.rounds), N(V_), N(V_ * 64 / T, 1), N((R_ + V_) / T, 2),
                    N((R_ + V_) / 4, 1), N(max(R_, V_) / 4, 1), N((R_ + V_) / 8, 1), N(s.ii, 1) if s else "n/a", N(r.ii, 1), N(a.ii, 1) if a else "n/a", N(b8.ii, 1) if b8 else "n/a"])
    d.table(hdr, rws, "The 64x64 BF16 K = 128 target with binary32 result writeback: bank words per round against the banks (columns 10 to 12 are the bounds of the list above, to compare with T), and the run intervals measured "
            "(last four columns). Where a bound exceeds T, the bound is the floor of the interval.", "ANALYTICAL / RTL_SIMULATED")
    qr, qf, qs = (demand_of(g(I(w_, "b4x64", W0))) for w_ in (tr_, tf, tsp))
    wpc = lambda q, rd_only=False: N((q["read_words"] + (0 if rd_only else q["write_words"])) / 191, 2)
    same = all((g(I(tss, o, w_)) is None) == (g(I(tsp, o, w_)) is None) and (g(I(tss, o, w_)) is None or g(I(tss, o, w_)).cycles == g(I(tsp, o, w_)).cycles)
               for o, w_ in (("b4x64", None), ("b4x64", W0), ("b4x64_sp_wf", W0), ("b8x64_sp", W0), ("b8x64", W0)))
    if same:
        d.p("(The staggered and the in-phase SPLIT workloads have the same total cycles in every run at the target: the one feeder bus loads the two partitions' tiles one after the other, which staggers them by a load time "
            "whether or not they arrive together.)")
    d.p(f"Reading. Resident weights need {wpc(qr)} bank words per cycle at the matrix interval: the banks are less than three quarters used even if they are four single-port ones. Fresh operands in FULL mode need {wpc(qf)} with "
        f"writeback, marginally more than four single-port banks have. Independent SPLIT with fresh operands needs {wpc(qs, True)} words per cycle of reads alone (one bus is 4 words per cycle: the feeder's bus, not L0, is the limit, "
        f"as phase 5.2.2 found) and {wpc(qs)} with writeback: four single-port banks cannot carry it, four 1R1W banks carry the writes on their write ports, eight single-port banks carry both. The measured intervals sit on these floors.")
    # ------------------------------------------------------------ 4 the square
    d.h(2, "4. Result writeback on the square of organisations")
    otable(d, D, (rk, fk, sr, ss), B.SQUARE, W0, "Result writeback against the ideal sink, binary32 results placed after the operands in all banks; single-port banks arbitrate reads first here. 16x16 runs, bytes target-equivalent.")
    cats = [ORGLAB[o].replace(" ", " ").replace("1R1W", "| 1R1W").replace("SP", "| single-port") for o in B.SQUARE]
    ser = []
    for wl, col in ((rk, "m0"), (fk, "m2"), (sr, "acc"), (ss, "m1")):
        ser.append((WLNAME[wl], col, [None if g(I(wl, o, W0)) is None else max(0.0, 100 * dcyc(D, g(I(wl, o, W0)))) for o in B.SQUARE]))
    d.fig("01_square", R2.group_bars("Result writeback: additional cycles against the ideal sink, by L0 organisation (reads first on single-port banks)", cats, ser, "additional cycles, %", nd=1),
          "Additional total cycles of a run with result writeback against the same run with the ideal sink. Port type x bank count x aggregate bandwidth at one capacity; single-port banks with reads first.", "RTL_SIMULATED")
    sp4 = {wl: g(I(wl, "b4x64_sp", W0)) for wl in (rk, fk, sr, ss)}
    b8s, b8x, b4w = (g(I(ss, o, W0)) for o in ("b8x64_sp", "b8x32_sp", "b4x128_sp"))
    worst1 = max(dcyc(D, g(I(wl, o, W0))) for wl in (rk, fk, sr, ss) for o in ("b4x64", "b8x32", "b8x64", "b4x128"))
    d.p(f"Reading. (1) On 1R1W banks writeback is free in all four organisations and all four workloads (at most {P(worst1)}: the pipeline of the last commit): the write ports are otherwise idle and a row's words fall into "
        "different banks. (2) On single-port banks with one bus of bandwidth and reads first it is not, and not only when the sum of reads and writes exceeds the port time: "
        + ", ".join(f"{WLNAME[wl]} {P(dcyc(D, r))}" for wl, r in sp4.items()) + " on 4 x 64. With reads first a result row waits whenever a burst of operand beats holds its banks, and the engine drains a tile's rows one per "
        "cycle into a FIFO of four: a FULL tile's sixteen rows meet the next tile's A load and stall the drain, even though the banks are idle most of the time (resident weights); the SPLIT workload with resident weights escapes "
        f"because its eight-row drains fit between the loads. (3) Bank count alone does not help: 8 x 32 has the same aggregate bandwidth as 4 x 64 and the same cycles in every workload ({P(dcyc(D, b8x))} on staggered SPLIT, "
        f"with twice the words waiting, {N(b8x.wb['lane_wait_cycles'])} lane-cycles, because a row is eight words). Aggregate bandwidth does: 8 x 64 and 4 x 128 single-port ({P(dcyc(D, b8s))}, {P(dcyc(D, b4w))} on staggered SPLIT) "
        f"have port time left even with reads first; a few rows wait ({N(b8s.wb['lane_wait_cycles'])} and {N(b4w.wb['lane_wait_cycles'])} lane-cycles) and the FIFO absorbs them. "
        "(4) The tile's completion moves from the drain of its last row to the write of its last word, a constant pipeline delay when nothing waits. The arbitration policy is the next section.")
    # ------------------------------------------------------------ 5 SP arbitration and placement
    d.h(2, "5. Single-port banks: arbitration policy and where the results go")
    hdr = ["Workload", "Organisation", "Read / write arbitration", "Result placement", "Operand banks / result banks", "Cycles", "Against the ideal sink on the same operand layout", "Against the ideal sink with the operands in all banks",
           "Result words waiting", "Result FIFO full", "Bank conflict cycles", "Cycles a partition waits for L0", "Analytic floor of the interval", "Measured interval", "Above the floor"]
    pad = lambda r: g(f"{r.wl}__{base_org(r.org)}__padded__sink") or g(f"{r.wl}__{base_org(r.org).replace('_sp', '')}__padded__sink")
    dpad = lambda r: dist(r.cycles, pad(r).cycles)
    over = {}
    rws = []
    for wl in (rk, fk, sr, ss):
        for o, w in (("b4x64_sp", W0), ("b4x64_sp_alt", W0), ("b4x64_sp_wf", W0), ("b4x64_sp", wb(rpl="apart")), ("b8x32_sp", W0), ("b8x32_sp_alt", W0), ("b8x32_sp_wf", W0), ("b8x32_sp", wb(rpl="apart")),
                     ("b8x64_sp", W0), ("b8x64_sp_alt", W0), ("b8x64_sp_wf", W0), ("b8x64_sp", wb(rpl="apart")), ("b8x64_sp_wf", wb(rpl="apart")), ("b8x64_sp", wb(rpl="half")), ("b8x64_sp_wf", wb(rpl="half")),
                     ("b8x64", wb(rpl="apart")), ("b8x64", wb(rpl="half")), ("b4x128_sp", W0), ("b4x128_sp_wf", W0)):
            r = g(I(wl, o, w))
            if r is None:
                continue
            c, dm = r.config["l0"], demand_of(r)
            s = sink_of(D, r)
            fl = max(dm["bound"], pad(r).ii)
            if w["rpl"] == "shared" and not c["TP"]:
                over.setdefault(c["ARB"], []).append((r.ii / fl - 1, r))
            rws.append([WLNAME[wl], o, "1R1W" if c["TP"] else ARBN[c["ARB"]], RPLN[w["rpl"]], f"{dm['operand_banks']} / {dm['result_banks']}", N(r.cycles), P(dcyc(D, r)), P(dpad(r)), N(r.wb["lane_wait_cycles"]),
                        N(r.wb["fifo_full_cycles"]), N(r.l0["conflict_cycles"]), N(sum(r.l0["wait_l0_cycles"])), N(fl, 1), N(r.ii, 1), P(r.ii / fl - 1)])
    d.table(hdr, rws, "Single-port organisations under the three read / write arbitration policies and three result placements (1R1W 8 x 64 with separated results for comparison). The analytic floor is max(interval with the ideal "
            "sink and the operands in all banks, port-time bound of section 3).", "RTL_SIMULATED / ANALYTICAL")
    runs = [g(I(ss, o, w)) for o, w in (("b4x64", W0), ("b4x64_sp", W0), ("b4x64_sp_wf", W0), ("b8x64_sp", W0), ("b8x64_sp", wb(rpl="apart")))]
    labs = ["4 x 64 1R1W", "4 x 64 single-port, reads first", "4 x 64 single-port, writes first", "8 x 64 single-port, results with the operands", "8 x 64 single-port, results in banks 6 and 7"]
    if all(runs):
        d.fig("02_banks", bank_chart(runs, labs, "Per-bank port time with result writeback: staggered SPLIT, fresh operands"),
              "Share of the run's cycles in which each bank read, wrote, and had a request that was not granted. With results in two banks of their own those banks write half of the time and the other six only read.", "TRACE_DERIVED")
    a1, a2, h1 = g(I(rk, "b8x64_sp", wb(rpl="apart"))), g(I(rk, "b8x64", wb(rpl="apart"))), g(I(rk, "b8x64_sp", wb(rpl="half")))
    wf, rf, al = g(I(ss, "b4x64_sp_wf", W0)), g(I(ss, "b4x64_sp", W0)), g(I(ss, "b4x64_sp_alt", W0))
    w8, r8, l8 = g(I(ss, "b8x64_sp_wf", W0)), g(I(ss, "b8x64_sp", W0)), g(I(ss, "b8x64_sp_alt", W0))
    q4, s2, s2f = g(I(rk, "b4x64_sp", wb(rpl="apart"))), g(I(ss, "b8x64_sp", wb(rpl="apart"))), g(I(sr, "b8x64_sp", wb(rpl="apart")))
    mx = lambda a: max(over[a], key=lambda t: t[0])
    d.p("Reading. **Arbitration.** " + f"Where the reads and the writes together exceed the port time (staggered SPLIT with fresh operands on 4 x 64), writes first sits on the analytic floor ({P(dpad(wf))}), alternating is "
        f"the same ({P(dpad(al))}), and reads first is far above it ({P(dpad(rf))}): the result writer starves until the engine has stalled far enough for the feeder to pause. Where there is port time to spare (8 x 64), "
        f"the order reverses but nothing is far off: reads first {P(dpad(r8))}, alternating {P(dpad(l8))}, writes first {P(dpad(w8))} (every result word written takes a slot from a feeder that is using its whole bus). "
        f"Over all the single-port runs of the table with the results among the operands, the measured interval is above the analytic floor by at most {P(mx(1)[0])} with writes first (`{mx(1)[1].id}`), {P(mx(2)[0])} alternating "
        f"(`{mx(2)[1].id}`) and {P(mx(0)[0])} with reads first (`{mx(0)[1].id}`). **Writes first is the robust policy for single-port banks**: its loss is bounded by the port time the result rows need, whereas reads first "
        "can stop the drain, which holds accumulator rows and freezes the matrix; a delayed operand beat only delays the next tile. (Writes first needs a bound on what other writers may take: section 11.) "
        "**Placement.** " + f"Results in a quarter of the banks: on 8 x 64 a row of four words goes into two banks and takes two cycles. For FULL tiles that costs {P(dpad(a1))} single-port and {P(dpad(a2))} 1R1W: the port type "
        f"is irrelevant, it is the write / write conflict of a row with itself, and a FIFO of four rows cannot absorb a drain of sixteen. For SPLIT tiles of eight rows it costs {P(dpad(s2f))} (resident weights) and {P(dpad(s2))} "
        f"(fresh, staggered). On 4 x 64 single-port a quarter is one bank, a row takes four cycles and the operands have three banks: {P(dpad(q4))}. Results in half of 8 x 64: a row per cycle, {P(dpad(h1))}. "
        "A bank-aware layout therefore needs result banks >= words per row, or a result FIFO deep enough for a tile's rows (milestone c), and the operand capacity that is left limits it: with half of the banks for the results "
        "the staggered SPLIT workload with fresh operands no longer fits.")
    sections3(d, D, PR, X)


def sections3(d, D, PR, X):
    g, I, N, P, SY = X["g"], X["I"], X["N"], X["P"], X["SY"]
    rk, ss, fk, sr = "resident_k32", "split_k32_stag", "fresh_k32", "split_resident_k32"
    tf, tr_, tss, tsp = "t64_fresh_k128", "t64_resident_k128", "t64_split_k128_stag", "t64_split_k128"
    W0 = wb()
    exact, held, heldx, withp, WBR = X["exact"], X["held"], X["heldx"], X["withp"], X["WBR"]

    # ------------------------------------------------------------ 6 two clients
    d.h(2, "6. Two write clients")
    d.p("The background writer of phase 5.2.3 is the second write client. It asks for a rate (target-equivalent bytes per cycle) and can issue up to `lanes` words per cycle, each a full word into a region nothing else uses; "
        "sequential addresses walk the banks in turn. The result writer is client 0. [RTL_SIMULATED]")
    hdr = ["Workload", "Organisation", "Write / write arbitration", "Writer asks, B/cycle", "Writer lanes", "Writer physical width, B/cycle", "Writer gets, B/cycle", "... of what it asks", "Writer words waiting, lane-cycles",
           "Result words waiting, lane-cycles", "Write / write conflict cycles (all banks)", "Cycles", "In cycles against the ideal sink", "Feeder useful B/cycle"]
    rws = []
    for wl in (rk, ss):
        for o in ("b4x64", "b8x64", "b8x64_sp", "b4x64_sp_wf"):
            for w in [wb(bg=r8, lanes=ln) for r8 in (1, 2, 4, 8) for ln in ((1,) if r8 <= 2 else (1, 2, 4))] + [wb(bg=4, lanes=4, warb=1), wb(bg=4, lanes=4, warb=2), wb(bg=4, lanes=4, mode="irr", burst=8)]:
                r = g(I(wl, o, w))
                if r is None:
                    continue
                c = r.config["l0"]
                rws.append([WLNAME[wl], o, WARBN[w["warb"]] + (", irregular bursts of 8" if w["mode"] == "irr" else ""), N(r.bg["requested_bytes_per_cycle"] * r.sc), w["lanes"], N(w["lanes"] * c["WB"] * r.sc),
                            N(r.bg["bytes_per_cycle"] * r.sc, 1), pct(r.bg["bytes_per_cycle"] / r.bg["requested_bytes_per_cycle"]), N(r.bg["wait_lane_cycles"]), N(r.wb["lane_wait_cycles"]),
                            N(sum(r.l0["bank_write_write_conflict_cycles"])), N(r.cycles), P(dcyc(D, r)), N(r.useful * r.sc, 1)])
    d.table(hdr, rws, "Result writeback and a background writer on the same banks. The writer's physical width is lanes x word; what it gets is also bounded by the rate it asks for.", "RTL_SIMULATED")
    xs = ["32", "64", "128 | 1 lane", "128 | 2 lanes", "128 | 4 lanes", "256 | 1 lane", "256 | 2 lanes", "256 | 4 lanes"]
    ws = [wb(bg=1), wb(bg=2), wb(bg=4), wb(bg=4, lanes=2), wb(bg=4, lanes=4), wb(bg=8), wb(bg=8, lanes=2), wb(bg=8, lanes=4)]
    ser = []
    for o, col, nm in (("b4x64", "m0", "4 x 64 1R1W"), ("b8x64", "m2", "8 x 64 1R1W"), ("b8x64_sp", "acc", "8 x 64 single-port"), ("b4x64_sp_wf", "m1", "4 x 64 single-port, writes first")):
        ser.append((nm, col, [None if g(I(rk, o, w)) is None else g(I(rk, o, w)).bg["bytes_per_cycle"] * 4 for w in ws]))
    d.fig("03_writer", R2.group_bars("Background writer beside result writeback: bytes per cycle it gets (FULL, resident weights; result writer first)", xs, ser, "B/cycle (target-equivalent)", nd=0,
                                     refs=[(64, "one word"), (256, "four words")]),
          "What a second writer gets beside result writeback, by the rate it asks for and its lanes. One lane is one 64-byte word per cycle at most; more lanes help until the banks' write time is shared with the result rows.", "RTL_SIMULATED")
    c1, c2, c3 = g(I(rk, "b4x64", wb(bg=4, lanes=4))), g(I(rk, "b4x64", wb(bg=4, lanes=4, warb=1))), g(I(rk, "b4x64", wb(bg=4, lanes=4, warb=2)))
    e1, e2 = g(I(rk, "b8x64", wb(bg=4, lanes=4))), g(I(rk, "b8x64", wb(bg=4, lanes=4, warb=1)))
    w1 = g(I(rk, "b4x64", wb(bg=8, lanes=4)))
    o1 = g(I(rk, "b4x64", wb(bg=8)))
    s2, s3 = g(I(ss, "b4x64", wb(bg=4, lanes=4, warb=1))), g(I(ss, "b4x64", wb(bg=4, lanes=4, warb=2)))
    xa, xa0, xh, xh0 = g(I(rk, "b8x64_sp", wb(rpl="apart", bg=2, rel="apart"))), g(I(rk, "b8x64_sp", wb(rpl="apart"))), g(I(rk, "b8x64_sp", wb(rpl="half", bg=2, rel="apart"))), g(I(rk, "b8x64_sp", wb(rpl="half")))
    d.p("Reading. (1) **Physical write width.** One lane moves at most one word per cycle, 64 bytes at the target, whatever is asked" + (f" (beside a FULL stream of result rows on 4 x 64 a one-lane writer gets "
        f"{N(o1.bg['bytes_per_cycle'] * 4, 0)} B/cycle: it walks the banks in turn and waits whenever a result row has them)" if o1 else "") + ". Wider needs more lanes, and each lane is a full word of data into every bank's write "
        "multiplexer (section 12). "
        "(2) **Banks written per cycle.** Four lanes on four banks can write all of them in a cycle only when no other client wants one. " + (
            f"With the result writer first, a four-lane writer asking for 256 B/cycle gets {N(w1.bg['bytes_per_cycle'] * 4, 0)} B/cycle on 4 x 64 1R1W beside a FULL stream of result rows: the rest of the write time is the result rows'. " if w1 else "") +
        "(3) **Write / write arbitration matters on 1R1W banks.** " + (
            f"Result writer first: the engine does not notice the writer ({N(c1.cycles)} cycles). Round robin: {P(dcyc(D, c2))}; background first: {P(dcyc(D, c3))}. On 8 x 64: {P(dcyc(D, e2))} with round robin against "
            f"{P(dcyc(D, e1))} with the result writer first. " if c1 and c2 and c3 and e1 and e2 else "") +
        "A result row that loses a bank is not delayed by one cycle only: the row register holds, the FIFO fills, the drain stops, accumulator rows stay owned and the next tile's wavefront freezes. "
        + (f"How much it costs depends on how long the drain bursts are: the same writer with round robin or first costs the SPLIT workload with its eight-row tiles {P(dcyc(D, s2))} / {P(dcyc(D, s3))}. " if s2 and s3 else "") +
        "**The result writer must have priority over writers whose data is not needed in order** (a refill can wait a cycle; the matrix cannot). Fair arbitration is the wrong policy here. "
        + (f"(4) A writer confined to the result banks of a bank-separated layout competes with the result rows only: with results in two banks of 8 x 64 single-port the run takes {N(xa.cycles)} cycles with a 64 B/cycle writer there and "
           f"{N(xa0.cycles)} without it (the writer gets {N(xa.bg['bytes_per_cycle'] * 4, 1)} B/cycle); with results in four banks {N(xh.cycles)} and {N(xh0.cycles)} ({N(xh.bg['bytes_per_cycle'] * 4, 1)} B/cycle)." if all((xa, xa0, xh, xh0)) else ""))
    # ------------------------------------------------------------ 7 semantics
    d.h(2, "7. Partial rows, masks, BF16 results, fixed wiring, latency and acceptance rate")
    hdr = ["Run", "What is varied", "Cycles", "In cycles against the ideal sink", "Result payload bytes", "Result physical bytes", "Fill", "Words per row", "Result words waiting", "Bank conflict cycles"]
    rws = []
    L = [("fresh_n12", "b4x64", W0, "N = 12 of 16 columns: three of the four words of a row slot, whole words"), ("fresh_n12", "b8x32", W0, "N = 12 on 8 x 32: six of eight lanes"),
         ("fresh_n12", "b8x64_sp_wf", W0, "N = 12 on 8 x 64 single-port, writes first"),
         ("fresh_n13", "b4x64", W0, "N = 13: the fourth word of a row holds one element, byte mask"), ("fresh_n13", "b4x64", wb(maskg=4), "the same, one mask bit per 4 bytes"),
         ("fresh_n13", "b4x128", W0, "N = 13 on 4 x 128: the second word of a row is partly written"), ("fresh_n13", "b4x128", wb(maskg=4), "the same, one mask bit per 4 bytes"),
         ("fresh_n13", "b8x64_sp_wf", W0, "N = 13 on 8 x 64 single-port, writes first"),
         (rk, "b4x64", wb(fmt="bf16"), "BF16 results (half the bytes, half the words)"), (ss, "b4x64", wb(fmt="bf16"), "BF16 results, SPLIT"), (rk, "b8x64_sp_wf", wb(fmt="bf16"), "BF16 results, 8 x 64 single-port"),
         (rk, "b4x64", wb(wfix=1), "write lane j wired to bank j"), (rk, "b8x64", wb(wfix=1), "write lane j wired to banks j and j + 4"), (rk, "b4x64", wb(wfix=1, bg=4, lanes=4), "fixed wiring, with a four-lane writer"),
         (ss, "b4x64", wb(wfix=1), "fixed wiring, SPLIT"), (rk, "b4x64_r2", W0, "read latency 2"), (ss, "b4x64_r2", W0, "read latency 2, SPLIT"), (rk, "b4x64_acc2", W0, "a bank accepts every second cycle (4 x 64)"),
         (rk, "b8x64_acc2", W0, "a bank accepts every second cycle (8 x 64)"), (ss, "b4x64_acc2", W0, "acceptance 1/2, SPLIT (4 x 64)"), (ss, "b8x64_acc2", W0, "acceptance 1/2, SPLIT (8 x 64)"),
         (rk, "b4x64_sp_r2", W0, "single-port, reads first, read latency 2"), (rk, "b4x64_rb4", W0, "reader with 4 slots"), (rk, "b4x64_sp_wf_acc2", W0, "single-port, writes first, acceptance 1/2 (held out)"),
         (rk, "b8x64_sp_wf_r2", wb(bg=4, lanes=2, warb=1), "8 x 64 single-port, writes first, latency 2, two-lane writer, round robin (held out)")]
    for wl, o, w, what in L:
        r = g(I(wl, o, w))
        if r is None:
            continue
        c = r.client("result")
        rws.append([f"`{r.id}`", what, N(r.cycles), P(dcyc(D, r)), N(c["payload_bytes"] * r.sc), N(c["physical_bytes"] * r.sc), pct(c["fill"]), N(r.wb["words"] / r.wb["rows"], 1), N(r.wb["lane_wait_cycles"]), N(r.l0["conflict_cycles"])])
    d.table(hdr, rws, "Write-path semantics. Bytes target-equivalent. 'Fill' is payload over physical bytes of the result writer.", "RTL_SIMULATED")
    n13, n13w, bf, a4, a8, fx = g(I("fresh_n13", "b4x64", W0)), g(I("fresh_n13", "b4x128", W0)), g(I(rk, "b4x64", wb(fmt="bf16"))), g(I(rk, "b4x64_acc2", W0)), g(I(rk, "b8x64_acc2", W0)), g(I(rk, "b4x64", wb(wfix=1)))
    if all((n13, n13w, bf, a4, a8, fx)):
        d.p(f"Reading. A row of N < C results is written as fewer words, with a byte mask on the last one when the row ends inside it; nothing above the row is touched (the final image of every run is compared). The physical bytes "
            f"exceed the payload only by the rest of that last word: {pct(n13.client('result')['fill'])} fill at N = 13 on 64-byte words, {pct(n13w.client('result')['fill'])} on 128-byte words. A mask bit per binary32 element "
            "(4 bytes) gives the same memory contents with a quarter of the mask wires. BF16 results halve the words per row "
            f"({N(bf.wb['words'] / bf.wb['rows'], 0)} instead of {N(fx.wb['words'] / fx.wb['rows'], 0)}). Fixed write-lane wiring changes nothing in behaviour (the same cycles, also with a four-lane writer beside it) and removes "
            "most of the write multiplexers (section 12); it needs result rows that start on a multiple of the row slot, which the layout tool produces. Read latency is invisible to the write path (one cycle more per run, "
            f"as without writeback). The acceptance rate is not: a bank that takes an access every second cycle writes a four-word row every two cycles on four banks ({P(dcyc(D, a4))} against the ideal sink on the same banks); on "
            f"eight banks consecutive rows fall into alternate halves of the banks, each bank is written every second cycle at most, and the rate is met ({P(dcyc(D, a8))}).")
    # ------------------------------------------------------------ 8 chains
    d.h(2, "8. Producer - consumer chains")
    d.p("In a chained workload the A block of every tile after the first is the BF16 result of the tile before it. The block has no storage of its own: the layout aliases it to the producer's result region (two regions per "
        "partition, alternating). The result regions are preloaded with non-zero stale data, so a read before the commit would give a wrong product and fail the run. The sequencer holds a consumer until its producer's commit pulse "
        "has been seen; its first descriptor is issued in the following cycle and its words are granted after the last result word is in the memory. [RTL_SIMULATED]")
    hdr = ["Workload", "Organisation", "Cycles", "Same tiles without the dependency, cycles", "Chain against no dependency", "Tiles chained", "Dependency wait, cycles", "Result words waiting", "Interval per tile", "Matrix interval K + N - 1",
           "Matrix utilization", "Held out"]
    rws = []
    for wl in ("chain_full", "chain_split", "chain_k32", "t64_chain"):
        for o, w in (("b4x64", wb(fmt="bf16")), ("b4x64_r2", wb(fmt="bf16")), ("b4x64_sp_wf", wb(fmt="bf16")), ("b8x64", wb(fmt="bf16")), ("b8x64_sp", wb(fmt="bf16")), ("b8x64_sp", wb(fmt="bf16", rpl="apart")),
                     ("b4x64", wb(fmt="bf16", bg=2))):
            r = g(I(wl, o, w))
            if r is None:
                continue
            s = ref_of(D, r)
            k_, n_ = r.config["workload"]["tile_shapes_m_k_n"][-1][1:]
            rws.append([WLNAME[wl], o + ("" if w["rpl"] == "shared" else " (results apart)") + (", 64 B/cycle writer" if w["bg"] else ""), N(r.cycles), N(s.cycles) if s else "n/a", P(dcyc(D, r)) if s else "n/a",
                        N(r.wb["chained_tiles"]), N(sum(r.wb["dependency_wait_cycles"])), N(r.wb["lane_wait_cycles"]), N(r.ii, 1), k_ + n_ - 1, pct(r.util), "yes" if r.held else ""])
    d.table(hdr, rws, "Chains. The reference is the same tile shape with fresh operands and BF16 writeback on the same organisation (no dependency).", "RTL_SIMULATED")
    ch, cr = g(I("chain_full", "b4x64", wb(fmt="bf16"))), g(I("fresh_k16", "b4x64", wb(fmt="bf16")))
    if ch and cr:
        d.p(f"Reading. The chain is correct on every organisation, and slow for a reason that is not L0: a consumer cannot be loaded before its producer has finished, so the streaming engine's overlap (load the next tile while this "
            f"one computes and drains) is gone. Per tile the chain needs load + compute + drain + writeback in sequence: {N(ch.ii, 1)} cycles against {N(cr.ii, 1)} for the same shape without the dependency and a matrix interval of "
            f"{ch.config['workload']['tile_shapes_m_k_n'][-1][1] + ch.config['workload']['tile_shapes_m_k_n'][-1][2] - 1}. {N(sum(ch.wb['dependency_wait_cycles']))} of {N(ch.cycles)} cycles are dependency wait. "
            + (f"Two chains side by side in SPLIT mode do the same per partition ({N(g(I('chain_split', 'b4x64', wb(fmt='bf16'))).ii, 1)} cycles per round against "
               f"{N(g(I('split_k16', 'b4x64', wb(fmt='bf16'))).ii, 1)}). " if g(I("chain_split", "b4x64", wb(fmt="bf16"))) and g(I("split_k16", "b4x64", wb(fmt="bf16"))) else "") +
            "Interleaving two independent chains (one per partition, or two in turn on one engine) or forwarding a result row to the operand context without the detour through L0 would recover the overlap; both are scheduling and "
            "architecture questions outside this milestone (the scheduler is 5.2.4b; forwarding touches operand-context ownership, which this phase does not modify).")
    # ------------------------------------------------------------ 9 scale
    d.h(2, "9. 32x32 and the 64x64 target")
    hdr = ["Workload", "Organisation", "Result placement", "Ideal sink, cycles", "Writeback, cycles", "In cycles", "Distance", "Read B/cycle (physical)", "Result B/cycle (payload)", "Result words waiting", "Result FIFO full, cycles",
           "Port time used, busiest bank", "Matrix utilization", "Predicted cycles", "Held out"]
    rws = []
    for wl in ("s32_resident_k64", "s32_fresh_k64", "s32_split_k64_stag", tr_, tf, tss, tsp):
        for o, w in (("b4x64", W0), ("b4x64_sp_wf", W0), ("b8x64", W0), ("b8x64_sp", W0), ("b8x64_sp", wb(rpl="apart")), ("b8x64_sp", wb(rpl="half")), ("b4x64", wb(bg=2))):
            r = g(I(wl, o, w))
            if r is None:
                continue
            s = sink_of(D, r)
            p = PR["runs"][f"{r.id}/{r.cfg}"]
            rws.append([WLNAME[wl], o + (", 64 B/cycle writer" if w["bg"] else ""), RPLN[w["rpl"]], N(s.cycles) if s else "n/a", N(r.cycles), P(dcyc(D, r)), P(dd(D, r)), N(r.client("operand")["physical_bytes_per_cycle"] * r.sc, 1),
                        N(r.wb["payload_bytes_per_cycle"] * r.sc, 1), N(r.wb["lane_wait_cycles"]), N(r.wb["fifo_full_cycles"]), pct(max(r.l0["bank_port_utilization"])), pct(r.util), N(p["cycles"]), "yes" if r.held else ""])
    d.table(hdr, rws, "Larger arrays. Every run with writeback in this table is held out: its prediction was committed before any writeback run at these sizes had been simulated.", "RTL_SIMULATED / CYCLE_SIMULATED")
    t4, t4s, t8 = g(I(tsp, "b4x64_sp_wf", W0)), g(I(tsp, "b4x64", None)), g(I(tsp, "b8x64_sp", W0))
    f4, f4s = g(I(tf, "b4x64_sp_wf", W0)), g(I(tf, "b4x64", None))
    tap, thf = g(I(tf, "b8x64_sp", wb(rpl="apart"))), g(I(tf, "b8x64_sp", wb(rpl="half")))
    if t4 and t8 and f4 and tap and thf:
        d.p(f"Reading. The target behaves as the arithmetic of section 3 says. 4 x 64 1R1W: no result word waits in any workload. 4 x 64 single-port with writes first: FULL with fresh operands {P(dcyc(D, f4))} "
            f"({N((demand_of(f4)['read_words'] + demand_of(f4)['write_words']) / 191, 2)} words per cycle against four), in-phase SPLIT {P(dcyc(D, t4))} "
            f"({N((demand_of(t4)['read_words'] + demand_of(t4)['write_words']) / 191, 2)} against four). 8 x 64 single-port: {P(dcyc(D, t8))} for in-phase SPLIT. Results in two banks of their own: {P(dcyc(D, tap))} for FULL "
            f"(a row every two cycles while the engine drains a tile's rows one per cycle); in four: {P(dcyc(D, thf))}.")
    runs = [g(I(tsp, o, w)) for o, w in (("b4x64", None), ("b4x64", W0), ("b4x64_sp_wf", W0), ("b8x64_sp", W0))]
    if all(runs):
        d.fig("04_target_stall", stall_bars([("64x64 SPLIT 32 x 128 x 64, in phase, fresh operands", [(lab + f", partition {p}", r, p) for r, lab in zip(runs, ("4 x 64 1R1W, ideal sink", "4 x 64 1R1W, writeback",
                                              "4 x 64 single-port, writes first, writeback", "8 x 64 single-port, writeback")) for p in r.parts])], "Where the cycles go at the target (primary state per partition)"),
              "Primary state of each partition per cycle at the 64x64 target. On four single-port banks the time lost appears as waiting for operands: the result rows are written first and the feeder gets what is left.", "TRACE_DERIVED")
    sections4(d, D, PR, X)


def sections4(d, D, PR, X):
    g, I, N, P, SY = X["g"], X["I"], X["N"], X["P"], X["SY"]
    rk, ss, fk, sr = "resident_k32", "split_k32_stag", "fresh_k32", "split_resident_k32"
    tf, tr_, tss, tsp = "t64_fresh_k128", "t64_resident_k128", "t64_split_k128_stag", "t64_split_k128"
    W0 = wb()
    exact, held, heldx, withp, WBR = X["exact"], X["held"], X["heldx"], X["withp"], X["WBR"]

    # ------------------------------------------------------------ 10 unified accounting
    d.h(2, "10. Unified read / write accounting")
    d.p("Every byte that passes a bank port, per client: **bank words** (accesses), **physical bytes** (words x word size), **payload bytes** (the operand or result bytes in them), per cycle of the run, and what the banks could have "
        "carried. Read capacity is banks x word per cycle; write capacity is min(banks, write lanes of all clients) x word per cycle; on single-port banks both come out of one port time. Bytes target-equivalent. [TRACE_DERIVED]")
    hdr = ["Run", "Client", "Bank words", "Words / cycle", "Physical B/cycle", "Payload B/cycle", "Fill", "Capacity B/cycle", "Utilization of its side", "Port time of all banks used (single-port)"]
    rws = []
    for wl, o, w in ((tr_, "b4x64", W0), (tf, "b4x64", W0), (tf, "b4x64", wb(bg=2)), (tsp, "b4x64", W0), (tsp, "b4x64_sp_wf", W0), (tsp, "b8x64_sp", W0), (tf, "b8x64_sp", wb(rpl="half")), (rk, "b4x64", wb(bg=8, lanes=4)),
                     (ss, "b8x64_sp", wb(bg=8, lanes=4)), (ss, "b4x64_sp_wf", wb(bg=4, lanes=2))):
        r = g(I(wl, o, w))
        if r is None:
            continue
        tr = r.traffic
        for k, c in enumerate(tr["clients"]):
            cap = tr["read_capacity_bytes_per_cycle"] if c["direction"] == "read" else tr["write_capacity_bytes_per_cycle"]
            rws.append([f"`{r.id}`" if k == 0 else "", c["client"], N(c["bank_words"]), N(c["bank_words_per_cycle"], 2), N(c["physical_bytes_per_cycle"] * r.sc, 1), N(c["payload_bytes_per_cycle"] * r.sc, 1), pct(c["fill"]) if c["fill"] is not None else "n/a",
                        N(cap * r.sc), pct(c["physical_bytes"] / r.cycles / cap), pct(tr["port_time_utilization"]) if (k == 0 and tr["port_time_utilization"] is not None) else ""])
    d.table(hdr, rws, "Traffic per client for representative runs (the first six at the 64x64 target). Rates are averages over the whole run, including its start and end; the peak within a round is what section 3 bounds.",
            "TRACE_DERIVED")
    d.p("Read / read contention exists as well (two readers on one bus of banks, phase 5.2.3, section 7 there) and is not re-measured here: every run of this milestone has one reader. Write / write contention is in the tables of "
        "sections 5 to 7 (a row with itself when its words share banks; a row with the other writer). Operand reads move whole beats: the difference between physical and payload read bytes is beat padding (short A rows, N < C).")
    # ------------------------------------------------------------ 11 model
    d.h(2, "11. Model against RTL")
    cnts = []
    for r, p in withp:
        ok = [r.l0["bank_reads"] == p["l0_bank_reads"], r.l0["bank_writes"] == p["l0_bank_writes"] or bool(r.bg),
              (r.l0["bank_conflict_cycles"] == p["l0_bank_conflict_cycles"]) if not r.bg else all(0 <= a - b <= 3 for a, b in zip(r.l0["bank_conflict_cycles"], p["l0_bank_conflict_cycles"]))]
        if r.wbo:
            ok += [r.wb["words"] == p["wbk_words"], r.wb["lane_wait_cycles"] == p["wbk_lane_wait_cycles"], r.wb["rows"] == p["wbk_rows"], r.wb["row_blocked_cycles"] == p["wbk_blocked_cycles"],
                   r.wb["result_path_hold_cycles"] == p["wbk_result_path_hold_cycles"], r.wb["fifo_full_cycles"] == p["fifo_full_cycles"], r.l0["bank_write_write_conflict_cycles"] == p["l0_bank_write_write_conflict_cycles"] or bool(r.bg)]
        if r.bg:
            ok += [0 <= r.bg["words"] - p["bg_words"] <= 4 * r.bg["lanes"]]
        cnts.append((r, all(ok), ok))
    st = {}
    for r, p in withp:
        s = st.setdefault(r.stage, [0, 0, 0, 0]); s[0] += 1; s[1] += r in exact; s[2] += p["held_out"]; s[3] += p["held_out"] and r in exact
    d.table(["Stage", "Runs", "Total cycles, every compute start and every completion as predicted", "Held out", "Held out, as predicted"], [[k, v[0], v[1], v[2], v[3]] for k, v in st.items()] +
            [["all", len(withp), len(exact), len(held), len(heldx)]], "Predictions (committed before the runs, `predictions.json`) against RTL. A run counts as predicted only if all three are equal.", "CYCLE_SIMULATED / RTL_SIMULATED")
    bad = [r for r, p in withp if r not in exact]
    d.p(f"The model's counters are also compared, for all {len(cnts)} runs: per-bank reads and conflict cycles, and for the writeback runs the result writer's words, waiting lane-cycles, rows, blocked cycles, result-path hold cycles, "
        f"result-FIFO full cycles and per-bank write / write conflict cycles: all equal in {sum(c[1] for c in cnts)} runs. (With a background writer, its words and the banks' conflict cycles are compared up to the end of the "
        "run: the model stops at the last commit, the RTL a few cycles later, so the RTL has up to a few background words, and conflict cycles of those words, more.)" + (f" Runs not as predicted: {', '.join('`' + r.id + '`' for r in bad[:8])}." if bad else ""))
    hp = PR.get("held_out", "")
    d.p("Held-out configurations: " + hp + " The model was written against RTL on the 8x8 regression and on 68 of the 16x16 runs (listed in `predictions.json`); it was not changed after the predictions were committed.")
    if PR.get("starvation"):
        sv = PR["starvation"]
        d.p(f"**A configuration that does not terminate** (not part of the plan): {sv['why']}. {sv['result'][0].upper() + sv['result'][1:]}. With writes first and a writer that takes every bank in every cycle the feeder "
            "never reads: writes-first arbitration needs a bound on what the writers can take, or it starves the matrix.")
    # ------------------------------------------------------------ 12 cost
    d.h(2, "12. Hardware cost of the write path")
    if SY:
        d.p(f"`rtl/l0/l0_wback.v` alone at the 64x64 target ({SY['tool']}; generic gates, no timing, no area). [SYNTHESIZED]")
        rws = []
        for k, v in SY["writer"].items():
            rws.append([k, v["description"], v["lanes"], N(v["row_register_bits"]), v["mask_bits_per_lane"], N(v.get("nand2")), N(v.get("ff")), f"{N(v.get('ge_low'))} - {N(v.get('ge_high'))}" if "ge_low" in v else str(v.get("error"))])
        d.table(["Result writer", "", "Lanes", "Row register, bits", "Mask bits per lane", "NAND2", "Flip-flops", "GE (low - high)"], rws, "The result writer: row register, destination queues (two partitions x four tiles), masks, address mapping.", "SYNTHESIZED")
        d.p("`rtl/l0/l0_banked.v` with 4-word stand-in banks and one reader of the default feeder, for several write sides; the storage is subtracted. The difference to the single-lane row is what the multi-client write path adds. [SYNTHESIZED]")
        rws = []
        for k, v in SY["banked"].items():
            b = SY["banked"].get(v.get("baseline") or "", {})
            dl = (v["ge_high_without_storage"] - b["ge_high_without_storage"]) if ("ge_high_without_storage" in v and "ge_high_without_storage" in b) else None
            rws.append([k, v["description"], v["write_clients"], v["write_lanes_per_client"], f"{v['write_mux_inputs_per_bank']} : 1", N(v["physical_write_bits_into_the_array"]), v["banks_written_per_cycle_max"], N(v.get("ff_without_storage")),
                        f"{N(v.get('ge_low_without_storage'))} - {N(v.get('ge_high_without_storage'))}" if "ge_low_without_storage" in v else str(v.get("error")), "baseline" if k == v.get("baseline") else (sgn(dl, 0) if dl is not None else "n/a")])
        d.table(["Banked L0 logic", "", "Write clients", "Lanes per client", "Write multiplexer per bank", "Write data bits presented", "Banks written per cycle, max", "Flip-flops without storage", "GE without storage (low - high)",
                 "GE (high) more than one single-lane writer"], rws, "The banked array's logic by write side. Read side: one reader with five lanes (the general reader of phase 5.2.3).", "SYNTHESIZED")
        w64, wfx, c2, b1 = SY["writer"].get("wb64", {}), SY["banked"].get("b4x64_2c_wfix", {}), SY["banked"].get("b4x64_2c", {}), SY["banked"].get("b4x64_w1", {})
        if all("ge_high" in x for x in (w64, wfx, c2, b1)):
            d.p(f"Reading. The result writer is {N(w64['ge_low'])} - {N(w64['ge_high'])} GE, most of it the {N(w64['row_register_bits'])}-bit row register. In the array, every bank's write port needs a multiplexer over all lanes of all "
                f"clients (each lane a {64 * 8}-bit word, its address and its mask): two clients of four lanes add {N(c2['ge_high_without_storage'] - b1['ge_high_without_storage'])} GE to 4 x 64 over a single one-lane writer; "
                f"with lane j wired to bank j it is {N(wfx['ge_high_without_storage'] - b1['ge_high_without_storage'])}. Aligned result rows (a contract rule) and writers that address banks in lane order make the wiring fixed; "
                "a general any-lane-to-any-bank write path is the expensive form and nothing measured here needs it. These are gate counts on a generic library: they rank the options and say nothing about area or timing.")
    else:
        d.p("(synthesis results not present: `python3 tb/p524a_synth.py`)")
    # ------------------------------------------------------------ 13 timelines
    d.h(2, "13. Execution timelines and bottleneck attribution")
    runs = [g(I(ss, o, w)) for o, w in (("b4x64", None), ("b4x64", W0), ("b4x64_sp", W0), ("b4x64_sp_wf", W0), ("b8x64_sp", wb(rpl="apart")))]
    labs = ["4 x 64 1R1W, ideal sink", "4 x 64 1R1W, writeback", "4 x 64 single-port, reads first", "4 x 64 single-port, writes first", "8 x 64 single-port, results in two banks"]
    if all(runs):
        d.fig("05_timeline", R2.timeline(runs, labs, "Staggered SPLIT with fresh operands: load, compute, drain and port occupancy (cycles 300 to 700)", window=(300, 700), fifo=True),
              "Five runs of one workload on one cycle axis: operand load, the compute waves, accumulator drain, the result FIFO and the load port.", "TRACE_DERIVED")
        d.fig("06_write_timeline", write_timeline(runs[1:], labs[1:], "The write path in the same window: result words granted and waiting, result FIFO, tile commits", (300, 700)),
              "Per cycle: words of the result row granted (orange) and still waiting for their bank (red), the result FIFO's level (purple line, 0 to 4 rows), and tile commits (vertical lines). "
              "With reads first the rows wait until the feeder pauses; with results in two banks every row takes two cycles.", "TRACE_DERIVED")
    grp = []
    for wl in (rk, ss):
        bars = []
        for o, w, lab in (("b4x64", None, "4 x 64 1R1W, ideal sink"), ("b4x64", W0, "4 x 64 1R1W, writeback"), ("b4x64", wb(bg=4, lanes=4, warb=1), "+ four-lane writer, round robin"), ("b4x64_sp", W0, "4 x 64 SP, reads first"),
                          ("b4x64_sp_wf", W0, "4 x 64 SP, writes first"), ("b8x64_sp", W0, "8 x 64 SP"), ("b8x64_sp", wb(rpl="apart"), "8 x 64 SP, results in two banks"), ("b8x64_sp", wb(rpl="half"), "8 x 64 SP, results in four banks")):
            r = g(I(wl, o, w))
            if r is not None:
                bars.append((lab, r, 0))
        grp.append((WLNAME[wl] + ", partition 0", bars))
    d.fig("07_stall", stall_bars(grp, "Where the cycles go (primary state of partition 0)"),
          "Primary state per cycle. A write path that makes result rows wait shows up as 'result path full / L0 write backpressure' and, behind it, as accumulator rows that stay owned; one that takes port time from the feeder shows up "
          "as waiting for operands. In SPLIT mode the two partitions drain through one converter bank: while one partition's row is held back by the write path, the other partition's wait is classified as 'converter' "
          "(it wants to drain and is not granted), which is the same backpressure seen from the other side.", "TRACE_DERIVED")
    d.p("Perfetto traces (`traces/*.json`, open in ui.perfetto.dev; 1 microsecond = 1 cycle) put the before and after of every experiment on one time axis as processes, with tracks for operand load, compute waves, accumulator "
        "drain, result writeback per tile (first row taken to commit), commits and primary states, and counters for the result writer's words granted and waiting, the background writer's words, write / write conflicts, "
        "the result FIFO level, banks read and written, and dependency waits: " + ", ".join(f"`{k}.json`" for k in TRACES) + ".")
    # ------------------------------------------------------------ 14 findings
    d.h(2, "14. What this milestone establishes, and what it leaves open")
    d.ul([
        "**Write path shape.** One row register in the result writer, as many write lanes as a row has words, word-aligned rows, a byte (or element) mask on the last word, a commit pulse per tile. This is sufficient for a row per "
        "cycle, which is the engine's peak drain rate.",
        "**Priority.** The result writer first, on both arbitrations it takes part in: before other writers (write / write) and, on single-port banks, before the feeder (read / write), with a bound on what other writers may take.",
        "**Provisional default (4 x 64 1R1W).** Carries result writeback at no cost in every workload measured, including the target; a second writer costs the engine nothing as long as the result writer has priority, and gets the "
        "write time the result rows leave.",
        "**Alternative (8 x 64 single-port).** Carries reads and result writes together at the target with results placed among the operands (no bank separation needed for writeback alone). Bank-separated results need four "
        "result banks" + (f"; two cost {P(dcyc(D, g(I(tf, 'b8x64_sp', wb(rpl='apart')))))} for FULL tiles at the target with a four-row FIFO." if g(I(tf, "b8x64_sp", wb(rpl="apart"))) else "."),
        "**4 x 64 single-port** is not sufficient at the target for SPLIT with fresh operands and marginal for FULL; **8 x 32** adds banks without bandwidth and behaves as 4 x 64; **4 x 128 single-port** behaves as 8 x 64 "
        "single-port for these loads with half the banks and twice the word.",
        "**Chaining through L0 is correct and loses the engine's overlap**: a design question for the scheduler (interleaved chains) or for a forwarding path, not for L0.",
        "**Open, by plan:** where the operand bytes come from (DMA, 5.2.4b) and whether the second writer's share of the write time is enough for it; the result FIFO depth that would make two result banks sufficient (5.2.4c); "
        "the vector unit's reads and writes (5.2.4d). The L0 architecture is not frozen by this milestone.",
    ])
    # ------------------------------------------------------------ 15 reproduce
    d.h(2, "15. Reproduction and raw data")
    d.p("Commands: `docs/54-phase524a-l0-write-path.md`, section 8. Every table and figure above is computed by `python3 tb/p524a_report.py` from the files under `results/phase5_2_4a/`; `manifest.json` lists them with their hashes. "
        "Per run (`workloads/<stage>/<run>/full_streaming/`): `config.json` (provenance, L0, layout, writeback options, memory contract), `summary.json`, `events.jsonl.gz`, `tile_metrics.csv`, `operand_transactions.csv.gz` (one row per "
        "beat), `write_transactions.csv.gz` (one row per result row and per background word), `cycle_counters.csv.gz` (one row per cycle), `stall_breakdown.csv`, `operand_schedule.txt.gz`, `result_map.txt`. "
        "`summary.csv` has one row per run.")


TRACES = {  # file -> [(workload, organisation, writeback options, process label)]
    "split_k32_stag__writeback": [(("split_k32_stag", "b4x64", None), "1. ideal sink, 4 x 64 1R1W"), (("split_k32_stag", "b4x64", wb()), "2. result writeback, 4 x 64 1R1W"),
                                  (("split_k32_stag", "b4x64_sp", wb()), "3a. 4 x 64 single-port, reads first"), (("split_k32_stag", "b4x64_sp_wf", wb()), "3b. 4 x 64 single-port, writes first"),
                                  (("split_k32_stag", "b8x64_sp", wb()), "4a. 8 x 64 single-port, results with the operands"), (("split_k32_stag", "b8x64_sp", wb(rpl="apart")), "4b. 8 x 64 single-port, results in two banks")],
    "resident_k32__two_writers": [(("resident_k32", "b4x64", None), "1. ideal sink"), (("resident_k32", "b4x64", wb()), "2. result writeback"), (("resident_k32", "b4x64", wb(bg=4, lanes=4)), "3a. + four-lane writer, result writer first"),
                                  (("resident_k32", "b4x64", wb(bg=4, lanes=4, warb=1)), "3b. + four-lane writer, round robin"), (("resident_k32", "b8x64_sp", wb(rpl="half")), "4a. 8 x 64 single-port, results in four banks"),
                                  (("resident_k32", "b8x64_sp", wb(rpl="apart")), "4b. 8 x 64 single-port, results in two banks")],
    "chain_full": [(("fresh_k16", "b4x64", wb(fmt="bf16")), "1. the same tiles without the dependency"), (("chain_full", "b4x64", wb(fmt="bf16")), "2. chain, 4 x 64 1R1W"),
                   (("chain_full", "b4x64_sp_wf", wb(fmt="bf16")), "3. chain, 4 x 64 single-port, writes first")],
    "t64_split_k128": [(("t64_split_k128", "b4x64", None), "1. ideal sink, 4 x 64 1R1W"), (("t64_split_k128", "b4x64", wb()), "2. result writeback, 4 x 64 1R1W"),
                       (("t64_split_k128", "b4x64_sp_wf", wb()), "3. 4 x 64 single-port, writes first"), (("t64_split_k128", "b8x64_sp", wb()), "4. 8 x 64 single-port")],
    "t64_fresh_k128": [(("t64_fresh_k128", "b4x64", None), "1. ideal sink"), (("t64_fresh_k128", "b4x64", wb()), "2. result writeback, 4 x 64 1R1W"), (("t64_fresh_k128", "b8x64_sp", wb(rpl="apart")), "3a. 8 x 64 single-port, results in two banks"),
                       (("t64_fresh_k128", "b8x64_sp", wb(rpl="half")), "3b. 8 x 64 single-port, results in four banks")],
}


def write_traces(D):
    td = os.path.join(OUT, "traces"); os.makedirs(td, exist_ok=True)
    for f in os.listdir(td):
        os.remove(os.path.join(td, f))
    bits = lambda v: bin(int(v)).count("1")
    for name, procs in TRACES.items():
        te, used = [], []
        for pid, ((wl, o, w), lab) in enumerate(procs, start=1):
            r = D.get((rid(wl, o, w), "M2"))
            if r is None:
                continue
            used.append(r.id)
            te.append(dict(name="process_name", ph="M", pid=pid, tid=0, args=dict(name=f"{lab} | {r.wl} | {r.cycles} cycles")))
            te.append(dict(name="process_sort_index", ph="M", pid=pid, tid=0, args=dict(sort_index=pid)))
            tracks = []
            for p in r.parts:
                tracks += [f"Operand load, partition {p}", f"Matrix compute, partition {p} (wave a)", f"Matrix compute, partition {p} (wave b)", f"Accumulator ownership / drain, partition {p}", f"Result writeback, partition {p}"]
            tracks += ["Architectural completion (commit)"] + [f"Primary state, partition {p}" for p in r.parts]
            for tid, tr in enumerate(tracks, start=1):
                te.append(dict(name="thread_name", ph="M", pid=pid, tid=tid, args=dict(name=tr)))
                te.append(dict(name="thread_sort_index", ph="M", pid=pid, tid=tid, args=dict(sort_index=tid)))
            ids = dict(workload_id=r.wl, run_id=r.id, execution_mode=r.mode)
            for sg in P1.segments(r):
                if sg["lane"] == "sink":
                    continue
                p = sg["part"]
                tn = {"load": f"Operand load, partition {p}", "compute": f"Matrix compute, partition {p} (wave {'ab'[sg.get('sub', 0)]})", "drain": f"Accumulator ownership / drain, partition {p}"}[sg["lane"]]
                a = dict(ids, partition_id=p, tile_id=sg["tile"], first_cycle=sg["t0"], last_cycle=sg["t1"])
                if sg["lane"] == "load":
                    tx = [x for x in r.txn if int(x["tile_id"]) == sg["tile"] and x["operand"] == sg["label"]]
                    a.update(operand_id=f"{sg['label']}{tx[0]['block_id']}", beats=len(tx), payload_bytes=sum(int(x["payload_bytes"]) for x in tx), l0_words=sum(int(x["l0_words"]) for x in tx))
                te.append(dict(name=f"tile {sg['tile']} {sg['kind']}", ph="X", pid=pid, tid=tracks.index(tn) + 1, ts=sg["t0"], dur=sg["t1"] - sg["t0"] + 1, args=a))
            if r.wbo:
                per = {}
                for t in r.wtx:
                    if t["client"] == "result":
                        per.setdefault((int(t["partition_id"]), int(t["tile_id"])), []).append(t)
                for (p, tile), L in sorted(per.items()):
                    t0, t1 = int(L[0]["first_request_cycle"]), int(L[-1]["commit_cycle"])
                    te.append(dict(name=f"tile {tile} writeback", ph="X", pid=pid, tid=tracks.index(f"Result writeback, partition {p}") + 1, ts=t0, dur=t1 - t0 + 1,
                                   args=dict(ids, partition_id=p, tile_id=tile, rows=len(L), words=sum(int(x["words"]) for x in L), payload_bytes=sum(int(x["payload_bytes"]) for x in L), physical_bytes=sum(int(x["physical_bytes"]) for x in L),
                                             waited_lane_cycles=sum(int(x["wait_lane_cycles"]) for x in L), first_word_address=int(L[0]["word_address"]), commit_cycle=t1)))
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
            counters = [("useful MAC cells", lambda c: {f"partition {p}": int(c[f"mac{p}"]) for p in r.parts}), ("useful operand bytes per cycle (into the feeder)", lambda c: {"bytes": int(c["payload_bytes"])}),
                        ("result FIFO rows", lambda c: {"rows": int(c["fifo"])}), ("converter contention", lambda c: {"both partitions want to drain": int(c["converter_contention"])}),
                        ("L0 banks read", lambda c: {"banks": bits(c["l0_bank_read"])}), ("L0 banks written", lambda c: {"banks": bits(c["l0_bank_write"])}),
                        ("L0 banks with a request not granted", lambda c: {"banks": bits(c["l0_bank_conflict"])})]
            if r.wbo:
                counters += [("result writer words", lambda c: {"granted": bits(c["wb_lane_grant"]), "waiting": bits(c["wb_lane_valid"]) - bits(c["wb_lane_grant"])}),
                             ("background writer words", lambda c: {"granted": bits(c["bg_lane_grant"]), "waiting": bits(c["bg_lane_valid"]) - bits(c["bg_lane_grant"])}),
                             ("L0 banks with a write / write conflict", lambda c: {"banks": bits(c["l0_bank_write_write_conflict"])}), ("result path held by the writer", lambda c: {"held": int(c["wb_result_path_hold"])}),
                             ("dependency wait", lambda c: {"partitions": bits(c["dependency_wait"])})]
            for cn, fn in counters:
                for t0, v in P1.changes(cx, lambda c: tuple(sorted(fn(c).items()))):
                    te.append(dict(name=cn, ph="C", pid=pid, ts=t0, args=dict(v)))
        json.dump(dict(traceEvents=te, displayTimeUnit="ms", otherData=dict(note="1 microsecond = 1 clock cycle; processes = before and after on one workload", trace=name, evidence="RTL_SIMULATED", runs=used)),
                  open(os.path.join(td, name + ".json"), "w"), separators=(",", ":"))


# ---------------------------------------------------------------- HTML

CALC_HTML = """
<div class="calc" id="calc">
<h3>Interactive: do the banks carry the reads and the result writes? <span class="ev">ANALYTICAL</span></h3>
<p>The bounds of section 3 for one tile shape. Defaults: the target, FULL 64 x 128 x 64 with fresh operands and binary32 results on four single-port banks of 64-byte words.</p>
<div class="grid">
<label>Mode <select id="q_mode"><option value="1">FULL (one tile per round)</option><option value="2">SPLIT, independent weights (two tiles per round)</option></select></label>
<label>M (rows of a tile) <input type="number" id="q_m" value="64" min="1"></label>
<label>K <input type="number" id="q_k" value="128" min="1"></label>
<label>N <input type="number" id="q_n" value="64" min="1"></label>
<label>C (array columns) <input type="number" id="q_c" value="64" min="1"></label>
<label>Operands loaded per tile <select id="q_ld"><option value="ab">A and B (fresh)</option><option value="a">A only (resident weights)</option></select></label>
<label>Result format <select id="q_fmt"><option value="4">binary32 (4 bytes)</option><option value="2">BF16 (2 bytes)</option></select></label>
<label>Banks <input type="number" id="q_nb" value="4" min="1"></label>
<label>Bank word, bytes <input type="number" id="q_wb" value="64" min="1"></label>
<label>Port type <select id="q_tp"><option value="0">single-port</option><option value="1">1R1W</option></select></label>
<label>Result banks of their own (0: with the operands) <input type="number" id="q_g" value="0" min="0"></label>
<label>Second writer, words per cycle <input type="number" id="q_bg" value="0" min="0" step="0.25"></label>
</div>
<div class="out" id="q_out"></div>
</div>
"""
PAGE_JS = R2.PAGE_JS.split("function v(id)")[0] + """
function v(id){return +document.getElementById(id).value}
function calc(){var P=v('q_mode'),m=v('q_m'),k=v('q_k'),n=v('q_n'),C=v('q_c'),nb=v('q_nb'),wb=v('q_wb'),tp=v('q_tp'),g=v('q_g'),bg=v('q_bg'),fmt=v('q_fmt'),ab=document.getElementById('q_ld').value==='ab';
 var T=k+n-1,bus=4*C,aw=Math.ceil(Math.min(2*k,bus)/wb)*Math.ceil(2*k/bus),bw=Math.ceil(bus/wb);
 var R=P*(m*aw+(ab?Math.ceil(k/2)*bw:0)),rw=Math.ceil(fmt*n/wb),V=P*m*rw,ob=g>0?nb-g:nb,rb=g>0?g:nb,rowc=Math.ceil(rw/rb);
 var br=R/ob,bwv=V/rb,bound;
 if(g>0){bound=Math.max(br,bwv)}else if(tp){bound=Math.max(R/nb,(V+bg*T)/nb)}else{bound=(R+V+bg*T)/nb}
 var iv=Math.max(T,bound),h='<div>Matrix interval T = <b>'+T+'</b> cycles. Read words per round R = <b>'+R+'</b> ('+(R*wb/T).toFixed(1)+' B/cycle at T), result words V = <b>'+V+'</b> ('+(V*wb/T).toFixed(1)+' B/cycle), <b>'+((R+V)/T+bg).toFixed(2)+'</b> bank words per cycle in all.</div>';
 h+='<div><span class="bar" style="width:'+Math.min(400,200*bound/T).toFixed(0)+'px"></span>the banks need <b>'+bound.toFixed(1)+'</b> cycles per round: '+(bound<=T?'they keep up with the matrix interval':'the interval cannot be below <b>'+iv.toFixed(1)+'</b> cycles (+'+(100*(iv/T-1)).toFixed(1)+' %)')+'</div>';
 h+='<p>A result row is '+rw+' word(s) in '+Math.min(rw,rb)+' bank(s): <b>'+rowc+'</b> cycle(s) per row'+(rowc>1?'; the engine drains a row per cycle at the end of a tile, so the result FIFO fills even if the average fits':'')+'.</p>';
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
                "<title>AIX v2 Phase 5.2.4a: Multi-Client L0 Write Path and Result Writeback</title><style>" + css + "</style></head><body>"
                f'<nav>{nav}<button id="theme" type="button">Light / dark</button></nav><main>' + d.html() + '</main><div id="tip"></div><script>' + PAGE_JS + "</script></body></html>\n")
        open(path, "w").write(page)
    finally:
        P1.md_inline = R2._MD0


def write_manifest():
    kinds = [(r"workloads/.*/config\.json$", "run configuration and provenance (L0 organisation, layout, writeback options, memory contract)", "tb/p524a.py bench <stage>"), (r"workloads/.*/summary\.json$", "per-run metrics, traffic per client and consistency checks", "tb/p524a.py bench <stage>"),
             (r"workloads/.*/events\.jsonl\.gz$", "RAW: event trace", "tb/mx/tb_mxs.sv via tb/p524a.py bench"), (r"workloads/.*/operand_transactions\.csv\.gz$", "RAW: one row per operand beat", "tb/mx/tb_mxs.sv (+prof)"),
             (r"workloads/.*/write_transactions\.csv\.gz$", "RAW: one row per result row and per background word (first request, commit, words, bytes, waited lane-cycles, address)", "tb/mx/tb_mxs.sv (+prof=4)"),
             (r"workloads/.*/cycle_counters\.csv\.gz$", "RAW: one row per cycle (banks, lanes of the reader and of both write clients, write / write conflicts, writer row register, commits, FIFO, dependency waits)", "tb/mx/tb_mxs.sv (+prof, +cyc)"),
             (r"workloads/.*/operand_schedule\.txt\.gz$", "the operand-load schedule the bench executed", "model/aixv2/l0c.py via tb/p524a.py bench"), (r"workloads/.*/result_map\.txt$", "the result destinations and dependencies the bench executed", "model/aixv2/l0c.py via tb/p524a.py bench"),
             (r"workloads/.*/tile_metrics\.csv$", "per-tile timestamps (completion = commit)", "tb/p524a.py bench <stage>"), (r"workloads/.*/stall_breakdown\.csv$", "primary states, overlapping conditions, per-bank, reader and writer totals", "tb/p524a.py bench <stage>"),
             (r"stages/.*\.json$", "the runs of a stage", "tb/p524a.py bench <stage>"), (r"predictions\.json$", "cycle-model predictions of every planned run, committed before the RTL runs; held-out marks", "tb/p524a.py predict"),
             (r"rtl_tests\.json$", "unit benches, engine runs with writeback, seeded bugs", "tb/p524a.py regress, mutants"), (r"baseline_reproduction\.json$", "ideal-sink runs against phase 5.2.3", "tb/p524a.py verify"),
             (r"earlier_phases\.json$", "the earlier phases' regressions re-run on the changed sources", "tb/p524a.py earlier"), (r"contracts/.*\.json$", "machine-readable memory contract of one configuration", "tb/p524a.py contracts"),
             (r"synth\.json$", "Yosys cell counts of the result writer and of the banked array's write side", "tb/p524a_synth.py"), (r"traces/.*\.json$", "Chrome Trace Event file", "tb/p524a_report.py"), (r"plots/.*\.svg$", "figure of the report", "tb/p524a_report.py"),
             (r"report\.html$", "engineering report (self-contained)", "tb/p524a_report.py"), (r"analysis\.md$", "the report's text and tables as Markdown", "tb/p524a_report.py"), (r"summary\.(csv|json)$", "one row per run", "tb/p524a_report.py")]
    files = []
    for dp, _, fs in sorted(os.walk(OUT)):
        for f in sorted(fs):
            p = os.path.relpath(os.path.join(dp, f), OUT)
            if p == "manifest.json":
                continue
            kind = next(((k, src) for pat, k, src in kinds if re.search(pat, p)), ("", ""))
            files.append(dict(path=p, bytes=os.path.getsize(os.path.join(dp, f)), sha256=hashlib.sha256(open(os.path.join(dp, f), "rb").read()).hexdigest(), content=kind[0], produced_by=kind[1]))
    st = [json.load(open(os.path.join(OUT, "stages", s + ".json"))) for s in B.STAGES if os.path.exists(os.path.join(OUT, "stages", s + ".json"))]
    json.dump(dict(phase="5.2.4a multi-client L0 write path and result writeback", stages=[dict(stage=s["stage"], git_base_commit=s["git_base_commit"], runs=s["runs"], tools=s["tools"]) for s in st],
                   evidence="RTL_SIMULATED raw data; TRACE_DERIVED, CYCLE_SIMULATED, ANALYTICAL and SYNTHESIZED where labelled in the report",
                   regenerate=dict(raw="python3 tb/p524a.py bench all", predictions="python3 tb/p524a.py predict", contracts="python3 tb/p524a.py contracts", derived="python3 tb/p524a_report.py  (reads only saved files)",
                                   correctness="python3 tb/p524a.py regress && python3 tb/p524a.py mutants && python3 tb/p524a.py verify && python3 tb/p524a.py earlier", synthesis="python3 tb/p524a_synth.py"),
                   random_seeds="per run in config.json; the writers' and the unit benches' LFSR seeds are fixed in the benches", layout="workloads/<stage>/<run>/<configuration>/", files=files),
              open(os.path.join(OUT, "manifest.json"), "w"), indent=1)


def main():
    D = load()
    PR = json.load(open(os.path.join(OUT, "predictions.json")))
    doc, rows = build(D, PR)
    for i, it in enumerate(doc.items):                         # the calculator follows section 3's table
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
