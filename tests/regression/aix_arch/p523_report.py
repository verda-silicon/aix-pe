#!/usr/bin/env python3
"""Phase 5.2.3 report generator (docs/53): everything from the saved raw data, no simulation.

    python3 tb/p523_report.py     reads results/phase5_2_3/{workloads/**, predictions.json, rtl_tests.json, baseline_reproduction.json,
                                  compiler_track.json, contracts/, synth.json}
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
import p523 as B  # noqa: E402
from model.aixv2 import p522_model as M, l0c  # noqa: E402
from p521_svg import Svg, Plot, fmt  # noqa: E402

OUT = B.OUT
Doc = P1.Doc
pct, f1, sgn, ratio, dist = P1.pct, R2.f1, R2.sgn, R2.ratio, R2.dist
ORGS = B.ORGS
W = B.workloads()
WLNAME = {"fresh_k32": "FULL K32", "fresh_k64": "FULL K64", "split_k32": "SPLIT in phase", "split_k32_stag": "SPLIT staggered", "split_shared_k32": "SPLIT shared weights", "prefill": "FULL prefill", "fresh_k30": "FULL K30 (60-byte rows)",
          "fresh_n12": "FULL N12", "s32_split_k64_stag": "32x32 SPLIT", "s32_fresh_k64": "32x32 FULL", "t64_fresh_k128": "64x64 FULL K128", "t64_split_k128_stag": "64x64 SPLIT K128", "t64_split_k100_stag": "64x64 SPLIT K100",
          "t64_split_k120_stag": "64x64 SPLIT K120"}
FOLD = R2.FOLD[:3] + [("wait L0 (words on their way, reader full)", ["WAIT_L0_RESPONSE", "WAIT_OPERAND_SOURCE", "WAIT_FEEDER_WRITE"], "m1")] + R2.FOLD[4:]


class Run(R2.Run):
    feeder = None                            # here: the feeder's name (the phase-5.2.2 class has the feeder's counters under this name; they are `feeder_`)

    def __init__(self, d):
        super().__init__(d)
        c = self.config
        self.feeder, self.org, self.layout = c["feeder_name"], (c.get("l0") or {}).get("organisation"), (c.get("layout") or {}).get("policy")
        self.writer = (c.get("background_writer") or {}).get("spec") if c.get("background_writer") else None
        self.held = c["held_out"]
        self.l0 = self.s.get("l0")
        self.key = self.id

    def cls(self, name, p=None):
        return sum(self.s["stall_5_2_3"][str(q)][name] for q in ((p,) if p is not None else self.parts))

    @property
    def useful(self):
        return self.feeder_["useful_bytes_per_cycle"]

    feeder_ = property(lambda self: self.s["feeder"])


def load():
    D = {}
    for dp, dn, fn in sorted(os.walk(os.path.join(OUT, "workloads"))):
        if "config.json" in fn:
            r = Run(dp)
            D[(r.id, r.mode)] = r
    return D


def rid(wl, feeder="B1", org=None, layout="padded", w=None):
    return B.run_id(dict(workload=wl, feeder=feeder, org=org, layout=layout, writer=w))


def ideal_of(D, r):
    return D.get((f"{r.wl}__{r.feeder}", r.mode))


def dd(D, r):
    """distance to the ideal-source run of the same workload and feeder (run interval)"""
    i = ideal_of(D, r)
    return None if i is None or r.ii is None else dist(r.ii, i.ii)


def scale_bytes(r):
    """target-equivalent bytes: a run at RxR moves (64 / R) times fewer bytes per beat"""
    return 64 // r.config["array"]["R"]


def summary_rows(D, PR):
    rows = []
    for (i, mode), r in sorted(D.items(), key=lambda kv: (list(B.STAGES).index(kv[1].stage), kv[0])):
        p = PR["runs"].get(f"{r.id}/{r.cfg}") or {}
        l0, f = r.l0 or {}, r.feeder_
        idl = ideal_of(D, r)
        c = r.config
        rows.append(dict(stage=r.stage, run_id=r.id, workload=r.wl, feeder=r.feeder, organisation=r.org, layout=r.layout, writer=B.wname(r.writer) if r.writer else "", mode=mode, array=f"{c['array']['R']}x{c['array']['C']}",
                         held_out=r.held, passed=r.s["passed"], consistent=r.s["consistent"], cycles=r.cycles, utilization=round(r.util, 5), interval_p0=None if r.steady[0] is None else round(r.steady[0], 3),
                         interval_p1=None if r.steady[1] is None else round(r.steady[1], 3), run_interval=None if r.ii is None else round(r.ii, 3), ideal_cycles=None if idl is None else idl.cycles,
                         ideal_run_interval=None if idl is None or idl.ii is None else round(idl.ii, 3), distance_to_ideal=None if dd(D, r) is None else round(dd(D, r), 5),
                         useful_bytes_per_cycle=round(f["useful_bytes_per_cycle"], 3), beats=f["beats"],
                         l0_banks=(c.get("l0") or {}).get("NB"), l0_word_bytes=(c.get("l0") or {}).get("WB"), l0_port=None if not r.org else ("1R1W" if c["l0"]["TP"] else "SP"), l0_read_latency=(c.get("l0") or {}).get("RLAT"),
                         l0_read_words=l0.get("read_words"), l0_conflict_cycles=l0.get("conflict_cycles"), l0_reader_stall_cycles=None if not l0 else sum(l0["reader_stall_cycles"]),
                         l0_wait_cycles=None if not l0 else sum(l0["wait_l0_cycles"]), l0_beat_cycles_mean=None if not l0 else l0["beat_l0_cycles"]["mean"], l0_slots_max=None if not l0 else max(l0["reader_slots_max"]),
                         write_bytes_per_cycle_requested=l0.get("requested_write_bytes_per_cycle"), write_bytes_per_cycle=None if not l0 else round(l0["write_bytes_per_cycle"], 3), write_wait_cycles=l0.get("write_wait_cycles"),
                         bank_port_utilization_max=None if not l0 else round(max(l0["bank_port_utilization"]), 4), layout_storage_utilization=None if not r.org else round(c["layout"]["utilization"], 4),
                         layout_share_of_capacity=None if not r.org else round(c["layout"]["share_of_capacity"], 4), estimated_cycles_per_beat=None if not r.org else c["layout"]["estimate"]["cycles_per_beat"],
                         predicted_cycles=p.get("cycles"), prediction_error_cycles=None if "cycles" not in p else r.cycles - p["cycles"], dir=os.path.relpath(r.dir, OUT)))
    return rows


def cell(D, i, mode="M2", what="both"):
    r = D.get((i, mode))
    if r is None:
        return "n/a"
    d = dd(D, r)
    return f"{R2.cii(r)} ({r.cycles:,}; {sgn(d)})" if d is not None else f"{R2.cii(r)} ({r.cycles:,})"


def stall_bars(groups, title):
    n = sum(len(g[1]) for g in groups)
    LX, PW, RH = 300, 660, 18
    s = Svg(LX + PW + 60, 50 + RH * n + 12 * len(groups) + 30, title)
    s.legend(10, 14, [(c, n_.split(" (")[0]) for n_, _, c in FOLD], gap=10)
    y = 34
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
    """per bank: share of cycles with a read, a write, a request that was not granted"""
    nb = max(len(r.l0["bank_reads"]) for r in runs)
    LX, PW, RH = 250, 700, 15
    rowsn = sum(len(r.l0["bank_reads"]) for r in runs)
    s = Svg(LX + PW + 70, 44 + RH * rowsn + 16 * len(runs) + 34, title)
    s.legend(LX, 14, [("port", "read granted"), ("m1", "write granted"), ("result", "a request not granted (conflict)")])
    y = 30
    for r, lab in zip(runs, labels):
        s.text(4, y + 10, lab, 11, "ink", weight="600")
        y += 14
        cyc = r.s["elapsed_cycles"]
        for b in range(len(r.l0["bank_reads"])):
            rd, wr, cf = r.l0["bank_reads"][b] / cyc, r.l0["bank_writes"][b] / cyc, r.l0["bank_conflict_cycles"][b] / cyc
            s.text(LX - 8, y + RH - 4, f"bank {b}", 9.5, "ink2", "end")
            s.rect(LX, y + 1, PW, RH - 3, "grid", opacity=0.35)
            two = r.config["l0"]["TP"] != 0          # 1R1W: the read port and the write port are separate, drawn one above the other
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
            s.text(LX + PW + 4, y + RH - 4, f"{100 * rd:.0f} % / {100 * wr:.0f} %" if two else f"{100 * (rd + wr):.0f} %", 9, "ink2")
            y += RH
        y += 2
    pl = Plot(s, LX, y, PW, 0, (0, 100), (0, 1)); pl.xaxis(label="share of the run's cycles (red bar from the right: cycles in which a request for the bank was not granted); right: port time used (1R1W: read port / write port)", n=10)
    return s


# ---------------------------------------------------------------- the report

def build(D, PR):
    d = Doc()
    g = lambda i, m="M2": D.get((i, m))
    rd = lambda n: json.load(open(os.path.join(OUT, n))) if os.path.exists(os.path.join(OUT, n)) else None
    RT, BR, CT, SY = rd("rtl_tests.json"), rd("baseline_reproduction.json"), rd("compiler_track.json"), rd("synth.json")
    ST = {s: rd(f"stages/{s}.json") for s in B.STAGES}
    rows = summary_rows(D, PR)
    rowof = {(r["run_id"], r["mode"]): r for r in rows}
    npass = sum(r.s["passed"] for r in D.values()); ncons = sum(bool(r.s["consistent"]) for r in D.values())
    withp = [(r, PR["runs"][f"{r.id}/{r.cfg}"]) for r in D.values() if f"{r.id}/{r.cfg}" in PR["runs"]]
    exact = [r for r, p in withp if p["cycles"] == r.cycles and p["compute_starts"] == [t["compute_start_cycle"] for t in r.tiles]]
    held = [r for r, p in withp if p["held_out"]]
    heldx = [r for r in held if r in exact]
    ss, fk, t = "split_k32_stag", "fresh_k32", "t64_split_k128_stag"
    I = lambda wl, org, lay="padded", w=None, f="B1": rid(wl, f, org, lay, w)
    wr = B.writer

    d.h(1, "AIX v2 Phase 5.2.3: Banked L0 behind the Operand Feeder")
    d.p("Generated by `tb/p523_report.py` from the raw profiling data in `results/phase5_2_3/workloads/` "
        f"({len(D)} RTL runs), the predictions committed before those runs, the correctness records, the compiler track's tables and the synthesis results. Method and definitions: `docs/53-phase523-banked-l0.md`. "
        "Evidence labels: **RTL_SIMULATED** (Verilator), **TRACE_DERIVED** (from the saved per-cycle, per-beat and per-event records), **CYCLE_SIMULATED** (control-only cycle model), **ANALYTICAL** (closed forms and the compiler track's "
        "estimates), **SYNTHESIZED** (Yosys, generic gates), **ASSUMPTION**. The L0 banks are synthesizable behavioural memories behind a macro-shaped interface: no SRAM macro, no timing closure, no area or power is claimed. "
        "Sizes are given at the target (64x64, 256-byte bus, 256 KiB L0); a 16x16 run uses the same organisation scaled by four in bytes (64-byte bus, 16 KiB), which is what 'target-equivalent' means below. "
        "Intervals are per partition over the whole run; distances to the ideal source use the run interval of phase 5.2.2 (`a / b` = partition 0 / partition 1).")

    # ------------------------------------------------------------ summary
    d.h(2, "Engineering summary")
    S = []
    S.append(f"**{len(D)} RTL runs, {npass} pass bit-exact, {ncons} with consistent raw data; {len(exact)} of {len(withp)} equal the predictions committed beforehand in total cycles and in every tile's compute start, "
             f"the {len(heldx)} of {len(held)} held-out configurations included** (section 9).")
    b, ib = g(I(ss, "b4x64")), g(f"{ss}__B1")
    S.append(f"**A banked L0 can feed the default feeder at its ideal-source rate.** With beat-aligned operands, every organisation of one bus of read bandwidth (2 x 128, 4 x 64, 8 x 32 bytes) and of two delivers one beat per cycle: "
             f"staggered SPLIT {R2.cii(b)} against {R2.cii(ib)} with the ideal source ({b.cycles:,} against {ib.cycles:,} cycles: the {b.cycles - ib.cycles} cycles are the pipeline of the first load), FULL K = 32 "
             f"{g(I(fk, 'b4x64')).cycles:,} against {g(f'{fk}__B1').cycles:,}; at 64x64 {g(I(t, 'b4x64')).cycles:,} against {g(f'{t}__B1').cycles:,}. No bank conflict occurs in any of these runs.")
    r2, a2, a8 = g(I(ss, "b4x64_r2")), g(I(ss, "b4x64_acc2")), g(I(ss, "b8x64_acc2"))
    S.append(f"**Read latency is not read throughput.** A second cycle of read latency costs {r2.cycles - b.cycles} cycle in the run ({r2.cycles:,}): the reader has several beats outstanding. A bank that accepts an access only every second cycle "
             f"halves the bandwidth: {a2.cycles:,} cycles on 4 x 64 ({sgn(dd(D, a2))}), and nothing on 8 x 64, which has the bandwidth twice ({a8.cycles:,}). "
             f"The reader needs read latency + 3 assembly slots: with 2 slots the same run takes {g(I(ss, 'b4x64_rb2')).cycles:,} cycles, with 3 {g(I(ss, 'b4x64_rb3')).cycles:,}, with 4 or more {g(I(ss, 'b4x64_rb4')).cycles:,}.")
    k30 = "fresh_k30"; k120 = "t64_split_k120_stag"
    S.append(f"**Layout decides whether the bandwidth is usable (compiler track).** Rows packed back to back that are not a multiple of a word make a beat straddle one word more than there are banks: "
             f"FULL K = 30 on 2 x 128 {sgn(dd(D, g(I(k30, 'b2x128', 'row_major'))))}, on 4 x 64 {sgn(dd(D, g(I(k30, 'b4x64', 'row_major'))))}, none from 8 banks on; at 64x64 with K = 120, "
             f"{sgn(dd(D, g(I(k120, 'b4x64', 'row_major'))))} on 4 x 64 and {sgn(dd(D, g(I(k120, 'b2x128', 'row_major'))))} on 2 x 128. Padding every row to a beat removes it at "
             f"{pct(1 - g(I(k120, 'b4x64')).config['layout']['utilization'])} more storage for that tensor set. A blocked address map (one bank per contiguous region) makes sequential rows hit one bank: "
             f"{ratio(g(I(ss, 'b4x64_blk')).cycles, b.cycles)} the cycles; address swizzling in the layout restores {g(I(ss, 'b4x64_blk', 'swizzle')).cycles:,}.")
    sp, spw, spa = g(I(ss, "b4x64_sp", w=wr(2))), g(I(ss, "b4x64_sp_wf", w=wr(2))), g(I(ss, "b8x64_sp", "bank_aware", wr(2, rel="apart")))
    sc = scale_bytes(sp)
    S.append(f"**Concurrent writes separate the organisations.** A background writer asking for {sp.l0['requested_write_bytes_per_cycle'] * sc:.0f} bytes per cycle (target-equivalent) on staggered SPLIT: "
             f"on single-port 4 x 64 with reads first it gets {sp.l0['write_bytes_per_cycle'] * sc:.1f} bytes per cycle (the feeder keeps every bank busy) and with writes first the feeder slows to {spw.cycles:,} cycles ({sgn(dd(D, spw))}); "
             f"on 1R1W 4 x 64 it gets all of it at no cost ({g(I(ss, 'b4x64', w=wr(2))).l0['write_bytes_per_cycle'] * sc:.0f}); on single-port 8 x 64 with a bank-aware layout (operands in six banks, writer in two) it also gets all of it "
             f"({spa.l0['write_bytes_per_cycle'] * sc:.0f}, {spa.l0['conflict_cycles']} conflict cycles), against {g(I(ss, 'b8x64_sp', w=wr(2))).l0['write_bytes_per_cycle'] * sc:.1f} when it writes the banks the feeder reads.")
    dd4, dd8 = g(I(ss, "b4x64", f="D")), g(I(ss, "b8x64", f="D"))
    S.append(f"**Two readers need two buses.** Partition-local feeders (held-out configuration) on 4 x 64: {dd4.cycles:,} cycles against {g(f'{ss}__D').cycles:,} ideal ({sgn(dd(D, dd4))}, {dd4.l0['conflict_cycles']:,} conflict cycles); on 8 x 64: "
             f"{dd8.cycles:,} ({sgn(dd(D, dd8))}).")
    sel = selection(D)
    S.append(sel["sentence"])
    if SY and "ge_high" in SY["reader"].get("wb64", {}):
        S.append(f"**The reader is the expensive part of the L0 logic [SYNTHESIZED].** A general reader for 64-byte words (five lanes, six slots, byte shifter) is {SY['reader']['wb64']['ge_low']:,} - {SY['reader']['wb64']['ge_high']:,} GE with "
                 f"{SY['reader']['wb64']['ff']:,} flip-flops; restricted to beat-aligned operands (four lanes, no shifter) it is {SY['reader']['wb64_fix']['ge_low']:,} - {SY['reader']['wb64_fix']['ge_high']:,} GE. "
                 "Alignment is therefore worth making a rule of the memory contract, not an optimisation (section 10).")
    st = M.storage(64, 64, 128, 2, dict(BW=128, PF=2, BWR=2))
    S.append(f"**Storage budget of the PE [ANALYTICAL].** L0 256 KiB (planned) plus two operand contexts kept separate from it: {st['payload_bytes'] / 1024:.0f} KiB of BF16 payload, {st['stored_bytes'] / 1024:.0f} KiB in the engine's internal 19-bit form "
             f"({pct(st['stored_bytes'] / M.L0_BYTES)} of L0 in addition to L0). Merging the contexts into L0 is not possible with these banks: the engine reads 192 different addresses per cycle (section 10).")
    need = M.demand(64, 128, 64)["bytes"] / 191
    S.append(f"**The DMA refill problem is separate and remains.** L0 delivers the {need:.0f} bytes per cycle a fresh FULL K = 128 stream consumes, and a 1R1W or bank-aware L0 accepts writes at the same time; but the planned refill of L0 is "
             f"{M.DMA_BYTES_PER_CYCLE} bytes per cycle [ASSUMPTION of the plan], {need / M.DMA_BYTES_PER_CYCLE:.1f}x too little. A high-bandwidth L0 does not by itself sustain end-to-end matrix utilization (section 11).")
    S.append("**Not done, by instruction:** DMA, GVU and result-writeback clients (phase 5.2.4); no change to matrix computation, row ownership, operand-context release, K blocking or the converter bank. Phase 5.2.4 has not been started.")
    d.ul(S)
    X = dict(g=g, I=I, rows=rows, rowof=rowof, RT=RT, BR=BR, CT=CT, SY=SY, ST=ST, withp=withp, exact=exact, held=held, heldx=heldx, sel=sel)
    sections(d, D, PR, X)
    return d, rows


def selection(D):
    """Read-only criterion: within 2 % of the ideal source on the primary workloads (16x16) and on the 64x64 runs, padded layout."""
    out = {}
    for on in ("b2x128", "b4x64", "b8x32", "b4x128", "b8x64", "b16x32"):
        ds = {}
        for wl in B.PRIMARY + ["fresh_k30"]:
            r = D.get((rid(wl, "B1", on), "M2"))
            if r is not None:
                ds[wl] = dd(D, r)
        rm = {wl: dd(D, D[(rid(wl, "B1", on, "row_major"), "M2")]) for wl in ("fresh_k30", "fresh_k32") if (rid(wl, "B1", on, "row_major"), "M2") in D}
        out[on] = dict(dist=ds, worst=max(ds.values()), ok=max(ds.values()) <= 0.02, row_major=rm, rm_ok=max(rm.values()) <= 0.02, banks=ORGS[on]["NB"], agg=ORGS[on]["NB"] * ORGS[on]["wb8"] // 8)
    ok1 = [o for o, v in out.items() if v["ok"] and v["agg"] == 1]
    s = (f"**Selection.** Read only, every organisation tested is within 2 % of the ideal source with a padded layout (worst {sgn(max(v['worst'] for v in out.values()))}), so the criterion does not separate them; "
         "the requirements that do are tolerance of unaligned rows, concurrent writes, and cost. "
         "**Proposed for the review: 4 banks of 64-byte words (256 bytes per cycle), 1R1W, interleaved address map, read latency 1 or 2, a reader with read latency + 3 slots, and a memory contract that requires beat-aligned operands** "
         "(padded rows; B rows in slots of C elements). It is the simplest organisation that keeps the default feeder at its ideal rate and takes a concurrent writer without loss. If the macro can only be single-port, "
         "the alternative is 8 banks of 64-byte words with a bank-aware layout, at twice the read data path. Section 12 gives the table.")
    return dict(orgs=out, sentence=s)


def sections(d, D, PR, X):
    g, I, rows, rowof, RT, BR, CT, SY, ST = X["g"], X["I"], X["rows"], X["rowof"], X["RT"], X["BR"], X["CT"], X["SY"], X["ST"]
    ss, fk, t = "split_k32_stag", "fresh_k32", "t64_split_k128_stag"
    wr = B.writer
    PRIM = B.PRIMARY

    # ------------------------------------------------------------ 1
    d.h(2, "1. What was built and how it is compared")
    d.ul(["**`rtl/l0/l0_bank.v`**: one bank, a behavioural memory behind the interface of a compiled macro: registered read (latency 1 or 2), write with a byte mask, single-port or 1R1W, a defined result for a read of the word being written.",
          "**`rtl/l0/l0_banked.v`**: NB banks, word addresses, an interleaved (bank = word mod NB) or blocked (bank = word div depth) map, per-bank arbitration between read lanes and one writer, an acceptance rate per bank. "
          "A word request names one bank and waits for it; no bank has more ports than its type and there is no memory-wide multiport behaviour.",
          "**`rtl/l0/l0_reader.v`**: one per feeder port. A beat descriptor names the words of the beat; the reader requests them (one request per lane and cycle, several beats outstanding), collects them as they return from different banks, "
          "and hands complete beats to `mx_feed` in order. General form: any lane reaches any bank and a beat may start inside a word (one lane more, a byte shifter). Fixed form: lane j is wired to the banks with bank mod lanes = j, beats are aligned.",
          "**Compiler track** (`model/aixv2/l0c.py`): the memory contract, layouts, the operand-load schedule and a conflict estimator. The bench executes the generated schedule and memory image as they are.",
          "**Bench**: the sequencer sends descriptors instead of data; a tile is issued when all its beats have arrived. A rate-limited background writer writes a region of L0 the operands do not use. At the end every bank word is compared with "
          "the expected contents (image plus accepted writes).",
          "**Operands of a workload live in L0.** 'Fresh' operands cycle through a pool of three blocks per partition and operand, so that a workload fits the capacity while every tile still loads new operands into the engine "
          "(with the ideal source the cycles equal those of phase 5.2.2 with distinct blocks, section 2)."])
    rws = []
    for on in ("b2x128", "b4x64", "b8x32", "b4x128", "b8x64", "b16x32"):
        o = B.org_desc(ORGS[on]); l0 = B.l0_of(ORGS[on], 64, 64)
        nl = l0c.lanes(l0, 256)
        sy = (SY or {}).get("banked", {}).get(on, {})
        rws.append([on, o["banks"], o["word_bytes"], f"{o['depth_words']:,}", f"{o['capacity_bytes'] // 1024} KiB", o["aggregate_bytes_per_cycle"], f"{o['banks'] * o['word_bytes'] * 8:,}", nl, f"{o['banks']} : 1 x {nl} lanes",
                    f"{256 // o['word_bytes']} of {o['banks']}", f"{sy['ge_low_without_storage']:,} - {sy['ge_high_without_storage']:,}" if "ge_high_without_storage" in sy else "n/a"])
    d.table(["Organisation", "Banks", "Word, bytes", "Depth, words", "Capacity", "Aggregate read, bytes per cycle", "Read data path, bits", "Reader lanes (general)", "Response multiplexing (general wiring)",
             "Banks read by one aligned beat", "Arbitration, address map and response multiplexers, GE (low - high)"], rws,
            "The equal-resource organisations at the target: the same capacity, one bus (256 bytes per cycle) or two (512) of aggregate read bandwidth. Each exists with 1R1W and with single-port banks. "
            "Routing proxies: the read data path in bits and the response multiplexer per lane. GE: `rtl/l0/l0_banked.v` without the storage [SYNTHESIZED].", "ANALYTICAL / SYNTHESIZED")
    d.table(["Stage", "What", "Runs", "Pass", "Consistent raw data"], [[s_, B.STAGES[s_], ST[s_]["runs"], ST[s_]["passed"], ST[s_]["consistent"]] for s_ in B.STAGES if ST[s_]], "Stages (`stages/<stage>.json`).", "RTL_SIMULATED")
    d.table(["Workload", "Array", "Tiles", "L0", "Purpose"], [[k, f"{w['R']}x{w['C']}", len(M.jobs_of(w["spec"])), f"{B.cap_of(w['R']) // 1024} KiB", w["why"]] for k, w in W.items()], "Workloads.")

    # ------------------------------------------------------------ 2
    d.h(2, "2. Baseline and correctness")
    if BR:
        d.p(f"**The ideal-source baseline of phase 5.2.2 is preserved** [RTL_SIMULATED]: {BR['equal']} of {BR['runs']} ideal-source runs of this phase (operand pools) give the cycles of the phase-5.2.2 runs of the same tiles with distinct blocks. "
            "With the L0 switched off the bench is the phase-5.2.2 bench: the 126 phase-5.2.1 runs are byte-identical and the re-simulated phase-5.2.2 stages give the committed cycles (commit message of the first milestone).")
    if RT:
        u, e, mu = RT["regress"]["unit"], RT["regress"]["engine"], RT.get("mutants")
        tot = lambda k: sum(x.get(k, 0) for x in u["tests"])
        d.p(f"**L0 unit bench** (`tb/l0/tb_l0.sv`, randomized, word-level reference): {u['runs']} runs over {len(u['parameter_sets'])} parameter sets, {u['failing']} failing; {tot('beats'):,} beats, {tot('words_returned'):,} words, "
            f"{tot('writes'):,} writes, {tot('same_word_read_write_cycles'):,} cycles with a read and a write of the same word, {tot('beats_with_two_words_in_one_bank'):,} beats with two words in one bank, {tot('partial_beats'):,} partial beats, "
            f"{tot('backpressure_cycles'):,} cycles of backpressure, up to {max(x.get('max_outstanding_beats', 0) for x in u['tests'])} beats outstanding. Checked: {u['checks']}.")
        d.p(f"**Engine on the banked L0**: {e['runs']} runs on {len(e['l0'])} kinds of L0 ({e['array']}), M1 and M2, {e['failing']} failing; every result row bit-exact at the engine output and at the sink, every L0 word compared at the end. "
            f"The {len(D)} benchmark runs of this report are checked the same way.")
        d.table(["Required by the review", "Covered by"], [
            ["Response ordering", "unit bench: every word response checked for lane, tag, data and the cycle it is due; beats must leave in descriptor order with their header"],
            ["Partial beat assembly", "unit bench: beats of 1 .. lanes words, random byte shift and length, words of one beat granted in different cycles and from the same bank; engine: row-major layouts, K = 13"],
            ["Multiple outstanding requests", "unit bench: up to the slot count outstanding in every run; engine: every run (the sequencer issues a descriptor per cycle)"],
            ["Backpressure", "unit bench: the beat sink ready 5 / 12 / 16 of 16 cycles; engine: `b4x8_w_bp` (random sink with a writer)"],
            ["Request conservation", "unit bench: descriptors = beats, words granted = words returned, nothing left; engine: descriptors without a beat are an error, L0 reads = scheduled words (consistency check of every run)"],
            ["Same-address read / write", "unit bench with reads and writes confined to a few words: old data (RDW = 0) and new data (RDW = 1) both checked"],
            ["Write mask granularity", "unit bench: random masks at 1, 2, 4 and 8 bytes per bit; final contents of every bank"],
            ["Single-port exclusivity, no extra ports", "unit bench: a single-port bank never reads and writes in one cycle; structurally one read and one write enable per bank"],
            ["Concurrent writes", "engine: writers at several rates, sequential / irregular, bursty, with masks, on shared and on separate banks, with two readers"]], "Coverage of the review's list (section B).")
        if mu:
            d.p(f"**Seeded bugs** in `rtl/l0/*.v`: all as expected = {mu['all_as_expected']} ({mu['unit_runs_per_mutant']} unit runs and {mu['engine_runs_per_mutant']} engine runs per bug).")
            d.ul(mu["results"])
    d.p("Not verified formally: arbitration fairness and the reader's slot protocol are covered by simulation only.")

    # ------------------------------------------------------------ 3
    d.h(2, "3. SRAM access semantics: latency, acceptance rate, response buffering")
    acc = [("b4x64", "reference: latency 1, 6 slots"), ("b4x64_r2", "read latency 2"), ("b8x64_r2", "8 x 64, read latency 2"), ("b4x64_acc2", "a bank accepts every 2nd cycle"), ("b8x64_acc2", "8 x 64, every 2nd cycle"),
           ("b4x64_rb2", "2 slots"), ("b4x64_rb3", "3 slots"), ("b4x64_rb4", "4 slots"), ("b4x64_rb8", "8 slots"), ("b4x64_r2_rb3", "latency 2, 3 slots"), ("b4x64_fix", "fixed lane wiring (aligned beats only)"),
           ("b8x64_fix", "8 x 64, fixed wiring")]
    awl = ["fresh_k32", "fresh_k64", "split_k32_stag", "prefill"]
    rws = []
    for on, desc in acc:
        r = g(I(ss, on))
        rws.append([on, desc] + [cell(D, I(w, on)) for w in awl] + [f1(r.l0["beat_l0_cycles"]["mean"], 2), r.l0["reader_slots_max"][0], f"{r.l0['reader_stall_cycles'][0]:,}", f"{r.l0['conflict_cycles']:,}"])
    d.table(["L0", "", *[WLNAME[w] for w in awl], "Cycles of a beat through L0 (mean, SPLIT)", "Slots in use (max)", "Reader stall cycles (SPLIT)", "Bank conflict cycles (SPLIT)"], rws,
            "Access semantics on the 4 x 64 and 8 x 64 organisations, default feeder, padded layout. Cell: interval (total cycles; distance to the ideal source).", "RTL_SIMULATED")
    slots = ["b4x64_rb2", "b4x64_rb3", "b4x64_rb4", "b4x64", "b4x64_rb8"]
    d.fig("01_slots", R2.lines_chart("Assembly slots of the reader: interval against the number of slots (4 x 64, read latency 1, M2)", ["2", "3", "4", "6", "8"],
                                     [(WLNAME[w], c, [g(I(w, o)).ii for o in slots]) for w, c in (("split_k32_stag", "m2"), ("fresh_k32", "m0"), ("fresh_k64", "m1"))], "cycles per tile", xlabel="assembly slots (beats outstanding)"),
          "Response buffering. A beat occupies a slot from its descriptor until it leaves (read latency + 2 cycles); below read latency + 3 slots the reader cannot keep one beat per cycle.", "RTL_SIMULATED")
    b, r2, a2 = g(I(ss, "b4x64")), g(I(ss, "b4x64_r2")), g(I(ss, "b4x64_acc2"))
    d.p(f"Reading. *Latency*: a beat takes read latency + 2 cycles from descriptor to feeder ({f1(b.l0['beat_l0_cycles']['mean'], 1)} and {f1(r2.l0['beat_l0_cycles']['mean'], 1)} cycles); the stream is delayed once, not per beat, because requests overlap. "
        f"*Acceptance rate*: a bank that takes one access every two cycles delivers half the words, so one bus of aggregate bandwidth becomes half a bus ({a2.cycles:,} cycles on staggered SPLIT, {a2.l0['conflict_cycles']:,} conflict cycles); "
        "with two buses the same banks are still enough for one beat per cycle. Sustainable throughput is banks x word / acceptance interval and has to be at least the bus; read latency does not enter. "
        f"*Slots*: read latency + 3, or the reader stalls ({g(I(ss, 'b4x64_rb3')).l0['reader_stall_cycles'][0]:,} stall cycles with 3 slots at latency 1; {g(I(ss, 'b4x64_r2_rb3')).cycles:,} cycles with 3 slots at latency 2). "
        "*Fixed wiring*: with aligned beats the lane-to-bank wiring can be fixed without any loss.")

    # ------------------------------------------------------------ 4
    d.h(2, "4. Equal-resource bank organisations, read only")
    orgs = ["b2x128", "b4x64", "b8x32", "b4x128", "b8x64", "b16x32"]
    wl4 = PRIM + ["fresh_k30"]
    d.table(["Organisation", "Aggregate"] + [WLNAME[w] for w in wl4], [[on, f"{ORGS[on]['NB'] * ORGS[on]['wb8'] * 32} B/cycle"] + [cell(D, I(w, on)) for w in wl4] for on in orgs],
            "Padded layout (every A row and every B beat starts on a beat boundary), default feeder, M2. Cell: interval (total cycles; distance to the ideal source).", "RTL_SIMULATED")
    d.table(["Organisation"] + [f"{WLNAME[w]}, row-major" for w in ("fresh_k32", "fresh_k30")] + ["Words per beat (K30)", "Beats not word-aligned (K30)", "Extra cycles, same bank twice (K30, estimate)", "Conflict cycles (K30, RTL)",
                                                                                                   "Storage utilization, row-major / padded (K30)"],
            [[on] + [cell(D, I(w, on, "row_major")) for w in ("fresh_k32", "fresh_k30")] +
             [f1(g(I("fresh_k30", on, "row_major")).config["layout"]["estimate"]["words_per_beat"], 2), g(I("fresh_k30", on, "row_major")).config["layout"]["estimate"]["beats_not_word_aligned"],
              g(I("fresh_k30", on, "row_major")).config["layout"]["estimate"]["extra_cycles_same_bank"], f"{g(I('fresh_k30', on, 'row_major')).l0['conflict_cycles']:,}",
              f"{pct(g(I('fresh_k30', on, 'row_major')).config['layout']['utilization'])} / {pct(g(I('fresh_k30', on)).config['layout']['utilization'])}"] for on in orgs],
            "Row-major layout (rows packed back to back). With K = 32 a row is exactly one beat and row-major is aligned by itself; with K = 30 a row is 60 bytes and beats start inside words.", "RTL_SIMULATED / ANALYTICAL")
    d.fig("02_organisations", R2.group_bars("Bank organisations, read only: distance to the ideal source, padded and row-major (FULL K = 30, M2)", [f"{o}|{ORGS[o]['NB'] * ORGS[o]['wb8'] * 32} B/cycle" for o in orgs],
                                            [("padded", "m2", [100 * dd(D, g(I("fresh_k30", o))) for o in orgs]), ("row-major", "m1", [100 * dd(D, g(I("fresh_k30", o, "row_major"))) for o in orgs])],
                                            "cycles above the ideal source, %", nd=1),
          "The one workload on which the organisations differ read-only: rows of 60 bytes. A beat that starts inside a word needs one word more; with few wide banks that word falls into a bank the beat already uses.", "RTL_SIMULATED")
    d.p(f"Reading. With aligned operands the organisations are indistinguishable: a beat reads each of the banks it needs once, successive beats overlap in the reader, and the stream runs at one beat per cycle whether the bandwidth is "
        f"one bus or two. The feeder never asks for more than one bus, so the second bus buys nothing for reads. What separates the organisations read-only is tolerance of misalignment: an unaligned beat needs (bus / word) + 1 words, "
        f"which fit distinct banks only if there are more banks than that. 2 x 128 and 4 x 64 lose ({sgn(dd(D, g(I('fresh_k30', 'b2x128', 'row_major'))))} and {sgn(dd(D, g(I('fresh_k30', 'b4x64', 'row_major'))))} on K = 30), "
        "8 x 32 and every two-bus organisation do not. The choice is therefore between spending banks (or bandwidth) on tolerance and requiring alignment in the memory contract; section 5 quantifies the padding.")

    # ------------------------------------------------------------ 5
    d.h(2, "5. Compiler track: memory contract, layouts, schedules")
    ct = json.load(open(os.path.join(OUT, "contracts", "b4x64__B1__64x64.json")))
    d.p("The memory contract is a JSON document a compiler can read without knowing the RTL (`contracts/<organisation>__<feeder>__<array>.json`; one per configuration that is run). For the proposed configuration at the target:")
    d.table(["Item", "Value"], [
        ["L0 capacity", f"{ct['l0']['capacity_bytes'] // 1024} KiB in {ct['l0']['banks']} banks of {ct['l0']['bank_depth_words']:,} words of {ct['l0']['bank_word_bytes']} bytes"],
        ["Address-to-bank mapping", ct["l0"]["address_to_bank"]], ["Ports", ct["l0"]["bank_ports"]], ["Access granularity", f"read {ct['l0']['read_granularity_bytes']} bytes (a word), write a word with a mask of {ct['l0']['write_mask_granularity_bytes']} byte(s) per bit"],
        ["Read latency and throughput", f"{ct['l0']['read_latency_cycles']} cycle(s); {ct['l0']['accesses_per_bank_per_cycle']:.0f} access per bank and cycle; {ct['l0']['aggregate_read_bytes_per_cycle']:.0f} bytes per cycle aggregate; "
                                        f"a beat reaches the feeder {ct['reader']['beat_latency_cycles']} cycles after its descriptor; {ct['reader']['outstanding_beats']} beats outstanding"],
        ["Operand layout: A", ct["operand_layout"]["a_block"]], ["Operand layout: B", ct["operand_layout"]["b_block"]], ["B packing", ct["operand_layout"]["b_packing"]],
        ["Alignment", ct["operand_layout"]["alignment"]], ["Supported access patterns", "; ".join(ct["supported_access_patterns"])]], "`contracts/b4x64__B1__64x64.json`, abridged.", "ANALYTICAL")
    d.p("Tools (`model/aixv2/l0c.py`): `layout` places the operand tensors of a workload (row-major; padded; bank-aware: padded and restricted to three quarters of the banks; swizzle: consecutive words spread over the banks by address arithmetic); "
        "`schedule` writes, for every beat of every block, the words to read, the byte shift and the byte count; `estimate` counts words per bank per beat without simulating; `image` writes the L0 contents. "
        "The bench reads the schedule and the image (`+sched`, `+l0img`); the schedule each run executed is saved next to its raw data (`operand_schedule.txt.gz`).")
    lr = [x for x in CT["layouts"] if x["workload"] in ("fresh_k30", "t64_split_k120_stag", "t64_split_k128_stag", "fresh_n12") or (x["workload"] == "t64_split_k100_stag")]
    lr = [x for x in CT["layouts"] if x["workload"] in ("t64_split_k128_stag", "t64_split_k100_stag", "fresh_k30") and x["organisation"] in ("b2x128", "b4x64", "b8x64", "b4x64_blk")]
    rws = []
    for x in lr:
        k = (rid(x["workload"], "B1", x["organisation"], x["policy"]), "M2")
        r = D.get(k)
        idl = D.get((f"{x['workload']}__B1", "M2"))
        meas = "n/a"
        if r is not None and idl is not None:
            meas = f"{r.cycles:,} ({sgn(dd(D, r))})"
        rws.append([WLNAME[x["workload"]], x["organisation"], x["policy"], "yes" if x["fits"] else "no", "yes" if x["legal"] else "no", pct(x["storage_utilization"]), pct(x["share_of_capacity"]), f1(x["words_per_beat"], 2),
                    x["beats_not_word_aligned"], x["extra_cycles_same_bank"], f1(x["estimated_cycles_per_beat"], 2), meas])
    d.table(["Workload", "Organisation", "Layout", "Fits", "Legal under the contract", "Storage utilization", "Share of the capacity used", "Words per beat", "Beats not word-aligned", "Extra cycles (a bank used twice in a beat)",
             "Estimated cycles per beat", "RTL: cycles (distance to ideal)"], rws,
            "Layout policies on the operand tensors of three workloads (the complete table for seven workloads and eight organisations is `compiler_track.json`). Storage utilization = operand bytes / bytes allocated "
            "(B rows always occupy a slot of C elements; padded layouts round every A row up to a beat). Estimates [ANALYTICAL]; RTL where the combination was simulated.", "ANALYTICAL / RTL_SIMULATED")
    lay = [("b4x64", "row_major"), ("b4x64", "padded"), ("b8x64", "row_major"), ("b8x64", "bank_aware"), ("b4x64_blk", "row_major"), ("b4x64_blk", "padded"), ("b4x64_blk", "swizzle"), ("b8x64_blk", "padded"), ("b8x64_blk", "swizzle"),
           ("b2x128", "row_major"), ("b2x128", "padded")]
    lw = ["fresh_k32", "split_k32_stag", "fresh_k30", "fresh_n12"]
    d.table(["Organisation", "Layout"] + [WLNAME[w] for w in lw], [[o, l] + [cell(D, I(w, o, l)) for w in lw] for o, l in lay],
            "Layouts in RTL, default feeder, M2 (`_blk` = blocked address map). Cell: interval (total cycles; distance to the ideal source).", "RTL_SIMULATED")
    est = [(r.config["layout"]["estimate"]["cycles_per_beat"], r) for r in D.values() if r.org and not r.writer and r.feeder == "B1" and r.mode == "M2"]
    k120 = "t64_split_k120_stag"
    d.p(f"Reading. (a) *Row-major against padded*: the cost of padding is storage, {pct(1 - g(I(k120, 'b4x64')).config['layout']['utilization'])} for the K = 120 tensors at the target (240-byte rows in 256-byte strides) and nothing when 2K is a "
        f"multiple of the bus; the cost of not padding is a beat that needs five words from four banks ({sgn(dd(D, g(I(k120, 'b4x64', 'row_major'))))} on 4 x 64, {sgn(dd(D, g(I(k120, 'b2x128', 'row_major'))))} on 2 x 128, "
        f"{sgn(dd(D, g(I(k120, 'b8x64', 'row_major'))))} on 8 x 64). K = 100 at the target happens to be harmless: 200-byte rows never straddle five 64-byte words. A compiler can see this from the contract without simulating. "
        f"(b) *B rows narrower than their slot* (N = 12 of 16): the slot rule costs {pct(1 - g(I('fresh_n12', 'b4x64')).config['layout']['utilization'])} of the storage of that tensor set and keeps a B beat one contiguous run. "
        f"(c) *Blocked address map*: sequential words in one bank, {f1(g(I(ss, 'b4x64_blk')).l0['beat_l0_cycles']['mean'], 1)} cycles per beat through L0 instead of {f1(g(I(ss, 'b4x64')).l0['beat_l0_cycles']['mean'], 1)}, "
        f"{ratio(g(I(ss, 'b4x64_blk')).cycles, g(I(ss, 'b4x64')).cycles)} the cycles; swizzling (word w of a tensor placed in bank w mod NB) gives the interleaved behaviour back without touching the hardware. "
        f"(d) *Bank-aware* (operands in six of eight banks): no cost read-only, {pct(g(I(ss, 'b8x64', 'bank_aware')).config['layout']['share_of_capacity'])} of the reduced capacity used by this workload; its use is section 6. "
        f"(e) *The estimator* agrees with the RTL about which layouts conflict: its cycles-per-beat is 1.00 in {sum(1 for e, r in est if e <= 1.0001)} of the {len(est)} read-only runs of the default feeder and all "
        f"{sum(1 for e, r in est if e <= 1.0001 and r.l0['conflict_cycles'] == 0)} of those have no conflict cycle in RTL, except where a bank accepts only every second cycle on one bus (which the estimate also reports as 2.00).")
    d.raw(CALC_HTML, "*(The HTML report has an interactive calculator for layouts and banks.)*")
    tl = [(f"{ss}__B1", "1. ideal source"), (I(ss, "b4x64"), "2. banked L0 4 x 64, padded: no conflicts"), (I(ss, "b4x64_blk"), "3. conflicting layout: blocked address map"),
          (I(ss, "b4x64_blk", "swizzle"), "4. bank-aware: swizzled layout on the blocked map"), (I(ss, "b4x64_sp_wf", w=B.writer(2)), "5. concurrent writes: single-port, writes first, 64 B/cycle")]
    runs = [g(i) for i, _ in tl]
    d.fig("05_timeline_conditions", R2.timeline(runs, [l for _, l in tl], "Staggered SPLIT 8 x 32 x 16 under five operand-source conditions (M2), first 520 cycles", window=(0, 520)),
          "`split_k32_stag`, cycles 0 to 520: ideal source; banked L0 without conflicts; a conflicting layout; the layout fix; concurrent writes. Per run: operand loads, compute per tile, drain, useful MAC cells, beats into the feeder, "
          "operand contexts in use. The complete runs with per-bank counters are in `traces/split_k32_stag.json`.", "TRACE_DERIVED")
    d.fig("06_states_conditions", stall_bars([(l, [(f"partition {p}", r, p) for p in r.parts]) for (i, l), r in zip(tl, runs)], "Primary states under the five conditions: share of the simulated cycles, per partition"),
          "Exclusive primary state of every cycle and partition. 'Wait L0' = descriptors issued and words on their way, or the reader has no free slot: matrix starvation caused by the operand source.", "RTL_SIMULATED")
    return sections2(d, D, PR, X)


def sections2(d, D, PR, X):
    g, I, rows, rowof, RT, BR, CT, SY, ST = X["g"], X["I"], X["rows"], X["rowof"], X["RT"], X["BR"], X["CT"], X["SY"], X["ST"]
    ss, fk, t = "split_k32_stag", "fresh_k32", "t64_split_k128_stag"
    wr = B.writer

    # ------------------------------------------------------------ 6
    d.h(2, "6. Concurrent background writes")
    d.p("A writer writes words into a region of L0 the operands do not use, at a requested byte rate, while the feeder loads operands. It moves one word per cycle at most, so its ceiling is the word size (64 bytes per cycle with 64-byte words, "
        "128 with 128-byte words): the 128 and 256 bytes-per-cycle settings of the sweep are supported only as far as that. Rates are target-equivalent bytes per cycle. Three things are measured: what the writer gets, what it costs the feeder, "
        "and bank conflicts. Full DMA, GVU and result-writeback clients are phase 5.2.4.")

    def wrow(wl, on, lay, w, label):
        r = g(I(wl, on, lay, w))
        if r is None:
            return None
        sc = scale_bytes(r); l0 = r.l0
        words = l0["read_words"]; nb = r.config["l0"]["NB"]
        idl = ideal_of(D, r)
        # feasible ceiling with single-port banks: the round's read words and the writes the run achieved share the banks' port time
        wach = l0["write_bytes_per_cycle"] / r.config["l0"]["WB"]             # words per cycle the writer actually got
        rpr = words / max(1, len(r.tiles)) * len(r.parts)
        ceil = idl.ii if r.config["l0"]["TP"] else max(idl.ii, rpr / max(1e-9, nb - wach))
        return [label, on, lay, f"{l0['requested_write_bytes_per_cycle'] * sc:.0f}", f"{l0['write_bytes_per_cycle'] * sc:.1f}", pct(l0["write_bytes_per_cycle"] / max(1e-9, min(l0["requested_write_bytes_per_cycle"], r.config["l0"]["WB"]))),
                f"{l0['write_wait_cycles']:,}", f"{r.cycles:,}", sgn(dd(D, r)), f1(r.useful * sc), f"{l0['conflict_cycles']:,}", f"{sum(l0['wait_l0_cycles']):,}", pct(r.util), pct(max(l0["bank_port_utilization"])), sgn(dist(r.ii, ceil))]

    hdr = ["", "Organisation", "Layout", "Write requested, B/cycle", "Write achieved, B/cycle", "... of what one word per cycle allows", "Write wait cycles", "Total cycles", "Distance to ideal (no writer)",
           "Useful feeder bandwidth, B/cycle", "Bank conflict cycles", "Cycles a partition waits for L0", "Matrix utilization", "Busiest bank's port time", "Distance to the feasible ceiling"]
    for wl in (ss, fk):
        rws = []
        for on, lay, rel in (("b4x64_sp", "padded", "any"), ("b4x64", "padded", "any"), ("b8x64_sp", "padded", "any"), ("b8x64", "padded", "any"), ("b8x64_sp", "bank_aware", "apart"), ("b8x64", "bank_aware", "apart"),
                             ("b4x128_sp", "padded", "any"), ("b4x128", "padded", "any")):
            for r8 in (1, 2, 4, 8):
                x = wrow(wl, on, lay, wr(r8, rel=rel), {"any": "writer on the banks the feeder reads", "apart": "writer on its own banks"}[rel])
                if x:
                    rws.append(x)
        d.table(hdr, rws, f"`{wl}` ({WLNAME[wl]}): sequential, periodic writer; single-port banks arbitrate reads first. 'Feasible ceiling' for single-port banks: the round's read words and the writes the run achieved share the banks' port time "
                          "(interval >= read words per round / (banks - written words per cycle)); for 1R1W it is the ideal interval.", "RTL_SIMULATED / ANALYTICAL")
    rws = []
    for on in ("b4x64_sp", "b8x64_sp"):
        for w, lab in ((wr(2), "sequential, periodic"), (wr(2, "irr"), "irregular addresses"), (wr(2, burst=8), "bursts of 8 words"), (wr(4, "irr", burst=8), "irregular, bursts of 8, 128 B/cycle")):
            for wl in (ss, fk):
                x = wrow(wl, on, "padded", w, f"{WLNAME[wl]}: {lab}")
                if x:
                    rws.append(x)
    d.table(hdr, rws, "Address and time pattern of the writer on single-port banks (reads first).", "RTL_SIMULATED / ANALYTICAL")
    rws = []
    for on, lab in (("b4x64_sp", "reads first"), ("b4x64_sp_alt", "alternate"), ("b4x64_sp_wf", "writes first"), ("b8x64_sp", "reads first"), ("b8x64_sp_alt", "alternate"), ("b8x64_sp_wf", "writes first")):
        for r8 in (2, 4):
            for wl in (ss, fk):
                x = wrow(wl, on, "padded", wr(r8), f"{WLNAME[wl]}: {lab}")
                if x:
                    rws.append(x)
    d.table(hdr, rws, "Arbitration between read and write on a single-port bank.", "RTL_SIMULATED / ANALYTICAL")
    runs = [g(I(ss, "b4x64_sp", w=wr(2))), g(I(ss, "b4x64_sp_wf", w=wr(2))), g(I(ss, "b4x64", w=wr(2))), g(I(ss, "b8x64_sp", w=wr(2))), g(I(ss, "b8x64_sp", "bank_aware", wr(2, rel="apart")))]
    d.fig("03_banks_writes", bank_chart(runs, ["4 x 64 single-port, reads first", "4 x 64 single-port, writes first", "4 x 64 1R1W", "8 x 64 single-port, writer on the feeder's banks", "8 x 64 single-port, bank-aware layout: writer on its own banks"],
                                       "Staggered SPLIT with a 64 B/cycle writer: what every bank does (share of the run's cycles)"),
          "Per-bank port activity under a 64 bytes-per-cycle writer. Single-port banks show reads and writes on one port; the red bar is the share of cycles in which a request for that bank had to wait.", "RTL_SIMULATED")
    sp, spw, spa, d1 = g(I(ss, "b4x64_sp", w=wr(2))), g(I(ss, "b4x64_sp_wf", w=wr(2))), g(I(ss, "b4x64_sp_alt", w=wr(2))), g(I(ss, "b4x64", w=wr(2)))
    e8, e8a = g(I(ss, "b8x64_sp", w=wr(2))), g(I(ss, "b8x64_sp", "bank_aware", wr(2, rel="apart")))
    f4 = g(I(fk, "b4x64_sp", w=wr(2)))
    sc = scale_bytes(sp)
    d.p(f"Reading. (a) *Single-port, one bus (4 x 64)*: an aligned beat reads all four banks, so every write conflicts with a read. Reads first: the feeder is untouched and the writer gets what the feeder leaves, "
        f"{sp.l0['write_bytes_per_cycle'] * sc:.1f} of 64 bytes per cycle on staggered SPLIT (the port is saturated) and {f4.l0['write_bytes_per_cycle'] * sc:.1f} on FULL K = 32 (it is idle a third of the time). Writes first: the writer gets its 64 and "
        f"the feeder pays, {spw.cycles:,} cycles ({sgn(dd(D, spw))}); alternating: {spa.cycles:,} ({sgn(dd(D, spa))}) for {spa.l0['write_bytes_per_cycle'] * sc:.1f} bytes per cycle. Against the feasible ceiling of those banks the write-first "
        f"run is at {sgn(dist(spw.ii, max(ideal_of(D, spw).ii, (spw.l0['read_words'] / len(spw.tiles) * 2) / (4 - 1))))}: the loss is the port time, not the arbitration. "
        f"(b) *1R1W, one bus*: reads and writes do not meet; the writer gets {d1.l0['write_bytes_per_cycle'] * sc:.0f} bytes per cycle, the feeder loses nothing, no conflict cycle. "
        f"(c) *Single-port, two buses (8 x 64)*: a beat uses four of eight banks, so a writer that walks all banks collides about half the time ({e8.l0['write_bytes_per_cycle'] * sc:.1f} of 64, {e8.l0['conflict_cycles']:,} conflict cycles); "
        f"with the bank-aware layout the operands stay in six banks and the writer in the other two, and it gets {e8a.l0['write_bytes_per_cycle'] * sc:.0f} with {e8a.l0['conflict_cycles']} conflicts. "
        "(d) *Irregular addresses and bursts* change the conflict counts by a few percent and not the picture: with reads first only the writer's wait moves. "
        f"(e) *128-byte words* double what one writer word carries: {g(I(ss, 'b4x128', w=wr(4))).l0['write_bytes_per_cycle'] * sc:.0f} bytes per cycle on 1R1W 4 x 128, {g(I(ss, 'b4x128_sp', w=wr(4))).l0['write_bytes_per_cycle'] * sc:.1f} on single-port. "
        "Above one word per cycle the writer itself is the limit; a wider write path is a phase-5.2.4 question (DMA width).")

    # ------------------------------------------------------------ 7
    d.h(2, "7. Other feeders on the banked L0")
    rws = []
    for wl in (fk, ss, "prefill"):
        rws.append([WLNAME[wl], cell(D, f"{wl}__A"), cell(D, I(wl, "b4x64", f="A")), cell(D, I(wl, "b8x64", f="A")), cell(D, f"{wl}__B1"), cell(D, I(wl, "b4x64")), cell(D, I(wl, "b8x64"))])
    d.table(["Workload", "Original feeder, ideal source", "Original, 4 x 64", "Original, 8 x 64", "Default feeder, ideal source", "Default, 4 x 64", "Default, 8 x 64"], rws,
            "The original feeder (one B row per beat) kept as the comparison baseline. Cell: interval (total cycles; distance to its own ideal source).", "RTL_SIMULATED")
    rws = []
    for wl in ("split_k32", ss):
        for on, lay in (("b4x64", "padded"), ("b8x64", "padded"), ("b8x64_sp", "bank_aware"), ("b8x64_blk", "swizzle")):
            r = g(I(wl, on, lay, f="D"))
            rws.append([WLNAME[wl], on, lay, cell(D, f"{wl}__D"), cell(D, I(wl, on, lay, f="D")), f"{r.l0['conflict_cycles']:,}", f"{sum(r.l0['reader_stall_cycles']):,}", f1(r.l0["beat_l0_cycles"]["mean"], 2), "exact" if rowof[(r.id, "M2")]["prediction_error_cycles"] == 0 else "differs"])
    d.table(["Workload", "Organisation", "Layout", "Partition-local feeders, ideal source", "On the banked L0", "Bank conflict cycles", "Reader stall cycles (both)", "Cycles of a beat through L0", "Held-out prediction"], rws,
            "Partition-local feeders: two readers ask the same banks. These runs were held out from the model's calibration.", "RTL_SIMULATED")
    d4 = g(I(ss, "b4x64", f="D"))
    d.p(f"Reading. The original feeder is as indifferent to the organisation as the default one: it also asks for one beat per cycle, its beats are just half empty. Two readers are different: both partitions ask for full beats in the same cycle, "
        f"and one bus of banks serves one ({sgn(dd(D, d4))} on 4 x 64, {d4.l0['conflict_cycles']:,} conflict cycles); two buses serve both. Partition-local feeders therefore double the L0 read bandwidth requirement, "
        "which is one more reason they are not the proposed feeder.")

    # ------------------------------------------------------------ 8
    d.h(2, "8. Scale: 32x32 and the 64x64 target shape")
    rws = []
    for wl in ("s32_fresh_k64", "s32_split_k64_stag", "t64_fresh_k128", "t64_split_k128_stag", "t64_split_k100_stag", "t64_split_k120_stag"):
        for i, r in sorted(((i, r) for (i, m), r in D.items() if r.wl == wl and m == "M2"), key=lambda kv: kv[0]):
            x = rowof[(i, "M2")]
            sc = scale_bytes(r)
            rws.append([WLNAME[wl], x["array"], r.feeder, r.org or "ideal source", r.layout or "-", B.wname(r.writer) if r.writer else "-", R2.cii(r), f"{r.cycles:,}", sgn(x["distance_to_ideal"]) if r.org else "-", pct(r.util),
                        f1(r.useful * sc), "-" if not r.l0 else f"{r.l0['conflict_cycles']:,}", "-" if not r.l0 else f"{r.l0['write_bytes_per_cycle'] * sc:.1f}", "exact" if x["prediction_error_cycles"] == 0 else str(x["prediction_error_cycles"]),
                        "yes" if r.held else ""])
    d.table(["Workload", "Array", "Feeder", "L0", "Layout", "Writer", "Interval", "Total cycles", "Distance to ideal", "Matrix utilization", "Useful feeder bandwidth, B/cycle (target-equivalent)", "Bank conflict cycles",
             "Write achieved, B/cycle", "RTL - prediction", "Held out"], rws,
            "32x32 (64 KiB L0, 128-byte bus) and 64x64 (256 KiB L0, 256-byte bus: the real 256 and 512 bytes-per-cycle organisations).", "RTL_SIMULATED")
    t1, ti = g(I(t, "b4x64")), g(f"{t}__B1")
    d.p(f"Reading. The target shape behaves as the 16x16 runs say. SPLIT 32 x 128 x 64 on 4 x 64-byte banks: {t1.cycles:,} cycles against {ti.cycles:,} with the ideal source ({sgn(dd(D, t1))}), useful feeder bandwidth "
        f"{f1(t1.useful)} bytes per cycle of the 256 the port can carry, no conflict. With a 64 bytes-per-cycle writer: single-port 4 x 64 gives it {g(I(t, 'b4x64_sp', w=wr(2))).l0['write_bytes_per_cycle']:.1f}, "
        f"single-port 8 x 64 {g(I(t, 'b8x64_sp', w=wr(2))).l0['write_bytes_per_cycle']:.1f}, bank-aware 8 x 64 {g(I(t, 'b8x64_sp', 'bank_aware', wr(4, rel='apart'))).l0['write_bytes_per_cycle']:.0f} "
        f"(of 128 requested: one word per cycle), 1R1W 4 x 64 {g(I(t, 'b4x64', w=wr(8))).l0['write_bytes_per_cycle']:.0f} (of 256 requested). "
        f"Row-major K = 120: {g(I('t64_split_k120_stag', 'b4x64', 'row_major')).cycles:,} cycles against {g(I('t64_split_k120_stag', 'b4x64')).cycles:,} padded.")

    # ------------------------------------------------------------ 9
    d.h(2, "9. Model against RTL, with held-out configurations")
    withp, exact, held, heldx = X["withp"], X["exact"], X["held"], X["heldx"]
    errs = [r.cycles - p["cycles"] for r, p in withp]
    d.p(f"**Cycle model [CYCLE_SIMULATED], frozen before the runs.** `predictions.json` was committed before the experiments were simulated (two commits: the plan's 295 runs, then 14 added runs before those were run). "
        f"All {len(withp)} runs have a prediction; {len(exact)} equal the RTL in total cycles and in every tile's compute start; largest difference {max(abs(e) for e in errs)} cycles. "
        f"**Held out**: {len(held)} runs use a kind of configuration the model had never been compared with in RTL when it was written: two readers (partition-local feeders), 32x32 arrays, and combinations of read latency 2, "
        f"acceptance rate 1/2, single-port banks and an irregular bursty writer. {len(heldx)} of them are exact. The model was calibrated on 77 small (8x8) L0 runs (commit message of the first milestone). "
        "As in phase 5.2.2 it is a second implementation of the control rules: the agreement shows that the timing follows from those rules.")
    d.fig("04_model_error", R2.error_hist(errs, "Cycle model against RTL: total cycles, all runs"), "RTL minus predicted total cycles.", "CYCLE_SIMULATED / RTL_SIMULATED")
    cnts = []
    for r, p in withp:
        if r.l0:
            cnts.append((r.l0["bank_reads"] == p["l0_bank_reads"], r.l0["bank_conflict_cycles"] == p["l0_bank_conflict_cycles"], 0 <= r.l0["write_words"] - p["l0_write_words"] <= 3, r.l0["reader_stall_cycles"] == p["l0_reader_stall_cycles"]))
    d.p(f"The model's L0 counters are also compared, for the {len(cnts)} runs with an L0: reads per bank equal in {sum(c[0] for c in cnts)}, conflict cycles per bank in {sum(c[1] for c in cnts)}, "
        f"reader stall cycles in {sum(c[3] for c in cnts)}; written words equal up to the end of the run in {sum(c[2] for c in cnts)} (the model stops counting at the last drained row, the RTL when the last result row has been written, "
        "two cycles later, so the RTL has up to three words more).")
    es = [(r.config["layout"]["estimate"], r) for r in D.values() if r.org and r.feeder == "B1" and r.mode == "M2" and not r.writer and r.config["l0"]["RB"] >= r.config["l0"]["RLAT"] + 3]
    agree = sum(1 for e, r in es if (e["cycles_per_beat"] <= 1.0001) == (r.l0["conflict_cycles"] == 0))
    d.p(f"**Conflict estimator [ANALYTICAL]** (`l0c.estimate`, no simulation): for the {len(es)} read-only runs of the default feeder with enough reader slots, 'one cycle per beat' coincides with 'no conflict cycle in RTL' in {agree}. "
        "It is a classifier for layouts, not a timing model: it does not know the feeder's own limits or the writer's phase.")
    return sections3(d, D, PR, X)


def sections3(d, D, PR, X):
    g, I, rows, rowof, RT, BR, CT, SY, ST, sel = X["g"], X["I"], X["rows"], X["rowof"], X["RT"], X["BR"], X["CT"], X["SY"], X["ST"], X["sel"]
    ss, fk, t = "split_k32_stag", "fresh_k32", "t64_split_k128_stag"
    wr = B.writer

    # ------------------------------------------------------------ 10
    d.h(2, "10. PE storage and logic budget")
    st = M.storage(64, 64, 128, 2, dict(BW=128, PF=2, BWR=2))
    a_el, b_el = st["a_elements_per_context"], st["b_elements_per_context_per_buffer"]
    rd_bits = lambda wb, fixed, rb: rb * (256 // wb + (0 if fixed else 1)) * wb * 8
    d.table(["Storage", "What it holds", "External representation (BF16 payload)", "Internal representation", "Kind"], [
        ["L0", "operand tensors, results, vectors (planned)", "256 KiB", "256 KiB (BF16 as stored by the program)", "SRAM banks [ASSUMPTION: 256 KiB planned]"],
        ["A operand context x 2", "64 rows x 128 elements each", f"{2 * 2 * a_el / 1024:.0f} KiB", f"{2 * 19 * a_el / 8192:.0f} KiB (19 bits per element: sign, mantissa, exponent, NaN, Inf)", "dedicated, read at 64 addresses per cycle"],
        ["B operand context x 2, two buffers", "128 rows x 64 elements each", f"{2 * 2 * 2 * b_el / 1024:.0f} KiB", f"{2 * 2 * 19 * b_el / 8192:.0f} KiB", "dedicated, read at 64 (128 with shared weights) addresses per cycle, written two rows per cycle (two banks)"],
        ["Block exponent maxima", "one per A row and per B column, per context", "-", f"{st['exponent_maxima_bits']:,} bits", "registers"],
        ["Reader assembly slots", "beats on their way from L0 (general reader, 64-byte words, 6 slots / aligned reader, 4 slots)", "-", f"{rd_bits(64, 0, 6):,} / {rd_bits(64, 1, 4):,} bits", "registers"],
        ["Feeder staging", "none with two-row buffer writes", "-", "0 bits", "-"],
        ["Total dedicated operand storage", "", f"{st['payload_bytes'] / 1024:.0f} KiB", f"{st['stored_bytes'] / 1024:.0f} KiB + {st['exponent_maxima_bits'] + rd_bits(64, 0, 6):,} bits", f"{pct(st['stored_bytes'] / M.L0_BYTES)} of L0, in addition to L0"]],
        "Storage of a PE around the matrix engine at the target, as the RTL stands. The operand contexts are kept separate from L0 (decision 2 of the review) and counted in the budget.", "ANALYTICAL")
    d.p("**Merging the operand contexts into L0 (analytical study only).** The engine reads a different element index in every row and every column in every cycle (the skewed wavefront): 64 A addresses and 64 to 128 B addresses per cycle, "
        "192 in total at the target, each a 19-bit prepared element. A banked L0 offers one read per bank per cycle of a 64-byte word. To be the contexts, L0 would need (a) 192 independently addressed reads per cycle, that is 192 banks of "
        f"one element each per row or column, about {st['payload_bytes'] / 192 / 1024:.1f} KiB each for two contexts, which is the dedicated storage under another name; or (b) the engine's skew removed so that a row reads one wide word per cycle, "
        "which changes operand-context release and the feed chains (excluded in this phase); or (c) the element preparation (BF16 to the 19-bit form with block exponent maxima) moved behind the read, which adds a block-wide pass before a tile can start. "
        f"None of these is a layout change. The contexts therefore stay separate, and the {st['stored_bytes'] / 1024:.0f} KiB are a real addition to the 256 KiB; what the merge would save is that copy, what it would cost is the engine's read side.")
    if SY:
        rws = []
        for n, v in SY["reader"].items():
            rws.append([n, v.get("description", ""), v.get("lanes"), v.get("slots"), f"{v['slot_data_bits']:,}", f"{v['nand2']:,}" if "nand2" in v else v.get("error", "n/a"), f"{v['ff']:,}" if "ff" in v else "",
                        f"{v['ge_low']:,} - {v['ge_high']:,}" if "ge_low" in v else ""])
        d.table(["Reader (256-byte bus)", "", "Lanes", "Slots", "Slot data bits", "NAND2", "Flip-flops", "GE (low - high)"], rws, f"`rtl/l0/l0_reader.v` alone ({SY['tool']}; generic gates, no timing, no area).", "SYNTHESIZED")
        rws = []
        for n, v in SY["banked"].items():
            rws.append([n, v.get("description", ""), v["banks"], v["word_bytes"], v["lanes"], v["readers"], f"{v['response_mux_inputs_per_lane']} : 1", f"{v['read_data_bits']:,}",
                        f"{v['ff_without_storage']:,}" if "ff_without_storage" in v else v.get("error", "n/a"), f"{v['ge_low_without_storage']:,} - {v['ge_high_without_storage']:,}" if "ge_low_without_storage" in v else ""])
        d.table(["Banked L0 logic", "", "Banks", "Word, bytes", "Lanes", "Readers", "Response multiplexer per lane", "Read data path, bits", "Flip-flops without storage", "GE without storage (low - high)"], rws,
                "`rtl/l0/l0_banked.v` with 4-word stand-in banks, the storage subtracted: arbitration, address map, response multiplexers and the banks' output registers.", "SYNTHESIZED")
        r64, r64f = SY["reader"].get("wb64", {}), SY["reader"].get("wb64_fix", {})
        if "ge_high" in r64 and "ge_high" in r64f:
            d.p(f"Reading. The reader dominates: a general reader for 64-byte words is {r64['ge_low']:,} - {r64['ge_high']:,} GE, of which the slot data registers are {r64['slot_data_bits']:,} bits and the rest the multiplexers that select a slot and shift a beat. "
                f"Restricted to aligned beats (four lanes, lane j from bank j, no shift) and four slots it would be far smaller; the aligned six-slot form is {r64f['ge_low']:,} - {r64f['ge_high']:,} GE. "
                "The banked array's own logic grows with banks x lanes (the response multiplexers) and is small next to the reader with fixed wiring. These are gate counts on a generic library: they rank the options and say nothing about area or timing. "
                "The unsolved cost question is the banks themselves: no SRAM macro specification exists yet, so bank count against periphery overhead cannot be weighed here.")

    # ------------------------------------------------------------ 11
    d.h(2, "11. The DMA refill problem (reported separately)")
    rws = []
    for name, m, k, full in (("FULL 64 x 128 x 64, fresh", 64, 128, True), ("SPLIT independent 2 x (32 x 128 x 64), fresh", 32, 128, False), ("FULL 64 x 128 x 64, weights resident (activations fresh)", 64, 128, True),
                             ("FULL 64 x 64 x 64, fresh", 64, 64, True)):
        dm = M.demand(m, k, 64, full, False, True, "resident" not in name)
        ii = k + 63
        need = dm["bytes"] / ii
        rws.append([name, f"{dm['bytes']:,}", ii, f1(need), f"{need / 256:.0%}".replace("%", " %"), f"{need / M.DMA_BYTES_PER_CYCLE:.1f}x", f"{dm['result_bytes'] / ii:.0f}"])
    d.table(["Stream at the matrix interval", "Operand bytes per round", "Interval, cycles", "Operand bytes consumed per cycle", "Share of one 256-byte L0 read port", "Against the planned DMA refill (64 B/cycle)", "Result bytes produced per cycle"], rws,
            "What the engine consumes from L0 at the matrix interval, against what the planned DMA puts into L0 [ASSUMPTION of the plan: `model/aixv2/hardware.py`].", "ANALYTICAL")
    b1 = g(I(t, "b4x64", w=wr(8)))
    d.p(f"This phase shows that L0 can *deliver* operands at the feeder's rate and can *accept* writes at the same time: at 64x64 a 1R1W 4 x 64 L0 took {b1.l0['write_bytes_per_cycle']:.0f} bytes per cycle of background writes (one word per cycle, the writer's own "
        f"limit) while feeding SPLIT 32 x 128 x 64 at {f1(b1.useful)} useful bytes per cycle with no loss. What it does not show, and what no L0 organisation provides, is a source for those writes. "
        f"A fresh-operand stream at the matrix interval consumes {M.demand(64, 128, 64)['bytes'] / 191:.0f} bytes per cycle; the planned DMA brings {M.DMA_BYTES_PER_CYCLE}. Sustained end-to-end matrix utilization on fresh operands therefore needs one of: "
        "a DMA path about three times wider (and an L0 write path of more than one 64-byte word per cycle, which this phase's writer does not have); operands that are produced inside the PE (results of a previous tile, written back by the "
        "epilogue); or weights that stay resident in L0 for many tiles (then only activations flow: a third of the bytes in the table). Which of these the workloads allow is phase 5.2.4 (writeback, DMA) and the system level, not the L0 organisation. "
        "The numbers of sections 3 to 8 are valid for the matrix engine's side of L0 only.")

    # ------------------------------------------------------------ 12
    d.h(2, "12. Architecture selection")
    O = sel["orgs"]
    fe = (SY or {}).get("banked", {})
    rws = []
    for on in ("b2x128", "b4x64", "b8x32", "b4x128", "b8x64", "b16x32"):
        v = O[on]
        w1r, w1s = g(I(ss, on, w=wr(2))), g(I(ss, on + "_sp", w=wr(2)))
        sc = 4
        syv = fe.get(on, {})
        rws.append([on, f"{v['agg'] * 256} B/cycle", v["banks"], sgn(v["worst"]), "yes" if v["ok"] else "no", " / ".join(sgn(x) for x in v["row_major"].values()), "yes" if v["rm_ok"] else "no",
                    "n/a" if w1r is None else f"{w1r.l0['write_bytes_per_cycle'] * sc:.0f} ({sgn(dd(D, w1r))})", "n/a" if w1s is None else f"{w1s.l0['write_bytes_per_cycle'] * sc:.1f} ({sgn(dd(D, w1s))})",
                    f"{v['banks'] * ORGS[on]['wb8'] * 32 * 8:,}", f"{syv['ge_low_without_storage']:,} - {syv['ge_high_without_storage']:,}" if "ge_high_without_storage" in syv else "n/a"])
    d.table(["Organisation", "Aggregate read", "Banks", "Worst distance to ideal, padded (7 workloads)", "Within 2 %", "Row-major: K = 30 / K = 32", "Tolerates unaligned rows", "64 B/cycle writer, 1R1W: achieved (feeder)",
             "64 B/cycle writer, single-port, reads first: achieved (feeder)", "Read data path, bits", "L0 logic without storage, GE"], rws,
            "The organisations against the requirements: read-only performance (2 % criterion against the ideal source), tolerance of unaligned layouts, a concurrent writer, and cost proxies.", "RTL_SIMULATED / SYNTHESIZED")
    d.ul([f"**Read only, every organisation meets the 2 % criterion** with a padded layout (worst {sgn(max(v['worst'] for v in O.values()))}; the distance is the pipeline of the first load in an 8- to 32-tile run). "
          "Aggregate bandwidth beyond one bus does not improve the default feeder: it asks for one beat per cycle. An organisation is therefore not selected on bandwidth.",
          "**Alignment as a contract rule.** One-bus organisations with few banks need aligned beats; with alignment required, the reader also loses a lane and its shifter (section 10). Padding costs storage only when 2K is not a multiple of the bus. "
          "The alternative, tolerating misalignment by hardware, needs more banks than a beat has words plus one (8 x 32 at one bus) and the general reader.",
          "**Concurrent writes decide the port type.** On one bus, single-port banks cannot serve a writer while the feeder is saturated (reads first: the writer starves; writes first: the feeder loses the port time, about a third at 64 bytes per cycle). "
          "1R1W banks serve both. With single-port banks the working arrangement is two buses and a bank-aware layout, which costs twice the read data path and a quarter of the capacity reserved for the writer's banks.",
          "**Fairness.** One reader has no fairness question; with two readers (partition-local feeders) the per-bank arbitration alternates and both partitions are slowed equally (section 7).",
          "**Proposed for the review**: 4 x 64-byte banks (256 bytes per cycle), 1R1W, interleaved map, read latency 1 or 2 (a reader with latency + 3 slots), aligned operands by contract, the fixed-wiring reader. "
          "**If the macro is single-port**: 8 x 64 with the bank-aware layout rule. **Not proposed**: 2 x 128 (no tolerance, widest words to shift), 16 x 32 (twice the banks and response multiplexing for no measured gain), a blocked address map "
          "(needs swizzling by every program to reach what interleaving gives for free).",
          "**Open, and not decidable here**: the SRAM macro (no N4 specification: whether 1R1W at this size is available and what it costs against single-port is the largest unknown of the proposal); the writer's width (phase 5.2.4); the refill source (section 11)."])

    # ------------------------------------------------------------ 13
    d.h(2, "13. Status, remaining gaps, artifacts")
    d.table(["", "Status"], [
        ["Verified [RTL_SIMULATED / TRACE_DERIVED]", f"all {len(D)} runs bit-exact with every L0 word checked at the end; a banked L0 feeds the default feeder at the ideal rate (16x16, 32x32, 64x64); the effects of read latency, acceptance rate, slots, "
         "address map, layout, port type, writer rate / pattern / arbitration; the original and the partition-local feeders on L0; the L0 unit bench and seeded bugs"],
        ["Verified [CYCLE_SIMULATED]", f"the control model predicted {len(X['exact'])} of {len(X['withp'])} runs to the cycle before they were simulated, {len(X['heldx'])} of {len(X['held'])} held-out configurations included"],
        ["ANALYTICAL / hypothesis", "the storage budget and the merge study (section 10); the refill requirement (section 11); the conflict estimator; every statement about what a compiler can do with the contract beyond the four layout policies"],
        ["SYNTHESIZED", "gate counts of the reader and of the banked array's logic on a generic library; nothing about SRAM area, timing closure or power"],
        ["ASSUMPTION", "L0 capacity 256 KiB, read bandwidth and DMA rate of the plan; the behavioural bank stands for a macro whose latency, mask granularity and port type are parameters here"],
        ["Not implemented (by instruction)", "DMA, GVU, result writeback and epilogue clients; writer wider than one word per cycle; merging contexts into L0; operand-context lifetime optimisation; K blocking; converter changes; phases 5.2.4 and 5.2.5"],
        ["Failed or not done", "nothing failed. Not done: formal verification of the arbiter and the reader; a 64x64 run of two readers; bursts of backpressure on the writer side; a real macro model; "
         + ("; ".join(f"synthesis of {k}: {v['error']}" for sec in ("reader", "banked") for k, v in (X["SY"] or {}).get(sec, {}).items() if v.get("error")) or "all planned synthesis runs completed")],
        ["Corrections to earlier phases", "none to results. Phase 5.2.2's source-limit runs used a byte-rate limiter; this phase replaces that stand-in by banks with ports. The bench pitfall described in the first commit (a delay in the clocked "
         "block) did not exist in earlier phases' benches"]])
    d.p("Raw data per run: `workloads/<stage>/<run>/<configuration>/` with the seven files of phases 5.2.1 / 5.2.2 plus `operand_schedule.txt.gz` (the schedule the bench executed). `operand_transactions.csv.gz` has one row per beat with its descriptor cycle, "
        "its cycles through L0 and the words it read; `cycle_counters.csv.gz` has per cycle the banks read, written and in conflict (one bit per bank), lane requests, grants and responses (arbitration decisions), reader slots (queue occupancy), "
        "reader stalls (beat assembly), descriptors, the writer's valid / ready, useful and physical bytes, and the primary state of each partition (matrix starvation is the WAIT states); `stall_breakdown.csv` adds per-bank totals. "
        "Top level: `predictions.json`, `stages/*.json`, `rtl_tests.json`, `baseline_reproduction.json`, `contracts/*.json`, `compiler_track.json`, `synth.json`, `summary.csv` / `summary.json`, `analysis.md`, `report.html`, `plots/*.svg`, "
        "`traces/*.json` (Perfetto; the five conditions of one workload as processes on one time axis), `manifest.json`. Commands: `docs/53` section 8.")
    return d


# ---------------------------------------------------------------- traces

TRACES = {  # file -> [(run id, process label)]
    "split_k32_stag": [("split_k32_stag__B1", "1. ideal source"), (rid("split_k32_stag", "B1", "b4x64"), "2. banked L0 4 x 64, no conflicts (padded)"),
                       (rid("split_k32_stag", "B1", "b4x64_blk"), "3. conflicting layout: blocked address map, padded"), (rid("split_k32_stag", "B1", "b4x64_blk", "swizzle"), "4. bank-aware layout: swizzled on the blocked map"),
                       (rid("split_k32_stag", "B1", "b4x64_sp_wf", w=B.writer(2)), "5a. concurrent writes: single-port 4 x 64, writes first, 64 B/cycle"),
                       (rid("split_k32_stag", "B1", "b8x64_sp", "bank_aware", B.writer(2, rel="apart")), "5b. concurrent writes: single-port 8 x 64, bank-aware layout, 64 B/cycle")],
    "fresh_k30": [("fresh_k30__B1", "1. ideal source"), (rid("fresh_k30", "B1", "b4x64"), "2. banked L0 4 x 64, no conflicts (padded)"), (rid("fresh_k30", "B1", "b4x64", "row_major"), "3. conflicting layout: row-major, 60-byte rows"),
                  (rid("fresh_k30", "B1", "b8x64", "bank_aware"), "4. bank-aware layout on 8 x 64"), (rid("fresh_k30", "B1", "b4x64_blk"), "3b. conflicting layout: blocked address map")],
    "t64_split_k120_stag": [("t64_split_k120_stag__B1", "1. ideal source"), (rid("t64_split_k120_stag", "B1", "b4x64"), "2. banked L0 4 x 64, padded"),
                            (rid("t64_split_k120_stag", "B1", "b4x64", "row_major"), "3. conflicting layout: row-major, 240-byte rows"), (rid("t64_split_k120_stag", "B1", "b8x64", "row_major"), "4. the same layout on 8 x 64")],
    "t64_split_k128_stag": [("t64_split_k128_stag__B1", "1. ideal source"), (rid("t64_split_k128_stag", "B1", "b4x64"), "2. banked L0 4 x 64"), (rid("t64_split_k128_stag", "B1", "b4x64_sp", w=B.writer(2)), "5a. single-port 4 x 64, 64 B/cycle writer"),
                            (rid("t64_split_k128_stag", "B1", "b4x64", w=B.writer(8)), "5b. 1R1W 4 x 64, writer at one word per cycle")],
}


def write_traces(D):
    td = os.path.join(OUT, "traces"); os.makedirs(td, exist_ok=True)
    for f in os.listdir(td):
        os.remove(os.path.join(td, f))
    for name, procs in TRACES.items():
        te = []
        for pid, (i, lab) in enumerate(procs, start=1):
            r = D[(i, "M2")]
            te.append(dict(name="process_name", ph="M", pid=pid, tid=0, args=dict(name=f"{lab} | {r.wl} | {r.cycles} cycles")))
            te.append(dict(name="process_sort_index", ph="M", pid=pid, tid=0, args=dict(sort_index=pid)))
            tracks = []
            for p in r.parts:
                tracks += [f"Operand load, partition {p}", f"Matrix compute, partition {p} (wave a)", f"Matrix compute, partition {p} (wave b)", f"Accumulator ownership / drain, partition {p}"]
            tracks += ["Architectural completion"] + [f"Primary state, partition {p}" for p in r.parts]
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
                    a.update(operand_id=f"{sg['label']}{tx[0]['block_id']}", first_transaction_id=int(tx[0]["txn_id"]), last_transaction_id=int(tx[-1]["txn_id"]), beats=len(tx), payload_bytes=sum(int(x["payload_bytes"]) for x in tx))
                    if "l0_words" in tx[0]:
                        a.update(l0_words=sum(int(x["l0_words"]) for x in tx), l0_cycles_mean=round(sum(int(x["l0_cycles"]) for x in tx) / len(tx), 2), first_descriptor_cycle=int(tx[0]["descriptor_cycle"]))
                te.append(dict(name=f"tile {sg['tile']} {sg['kind']}", ph="X", pid=pid, tid=tracks.index(tn) + 1, ts=sg["t0"], dur=sg["t1"] - sg["t0"] + 1, args=a))
            for t_ in r.tiles:
                if t_.get("completion_cycle") is not None:
                    te.append(dict(name=f"tile {t_['tile_id']} complete", ph="i", s="t", pid=pid, tid=tracks.index("Architectural completion") + 1, ts=t_["completion_cycle"], args=dict(ids, tile_id=t_["tile_id"])))
            cx = r.cx
            end = int(cx[-1]["cycle"]) + 1
            for p in r.parts:
                ch = P1.changes(cx, lambda c: int(c[f"pstate{p}"])) + [(end, None)]
                for (t0, v), (t1, _) in zip(ch, ch[1:]):
                    if B.CLS2[v] not in ("IDLE", "UNUSED"):
                        te.append(dict(name=B.CLS2[v], ph="X", pid=pid, tid=tracks.index(f"Primary state, partition {p}") + 1, ts=t0, dur=t1 - t0, args=dict(ids, partition_id=p)))
            bits = lambda v: bin(int(v)).count("1")
            counters = [("useful MAC cells", lambda c: {f"partition {p}": int(c[f"mac{p}"]) for p in r.parts}),
                        ("useful operand bytes per cycle (into the feeder)", lambda c: {"bytes": int(c["payload_bytes"])}),
                        ("operand contexts in use", lambda c: {"A": int(c["a_ctx_occ"]), "B": int(c["b_ctx_occ"])})]
            if r.l0:
                counters += [("L0 banks read", lambda c: {"banks": bits(c["l0_bank_read"])}), ("L0 banks written", lambda c: {"banks": bits(c["l0_bank_write"])}),
                             ("L0 banks with a request not granted", lambda c: {"banks": bits(c["l0_bank_conflict"])}), ("L0 word requests / grants", lambda c: {"requests": bits(c["l0_lane_request"]), "grants": bits(c["l0_lane_grant"])}),
                             ("L0 reader slots in use", lambda c: {"reader 0": int(c["l0_slots0"])}), ("L0 beat assembly stall", lambda c: {"stalled": int(c["l0_reader_stall"]) & 1}),
                             ("L0 writer", lambda c: {"valid": int(c["l0_write_valid_ready"]) >> 1, "accepted": int(int(c["l0_write_valid_ready"]) == 3)})]
            for cn, fn in counters:
                for t0, v in P1.changes(cx, lambda c: tuple(sorted(fn(c).items()))):
                    te.append(dict(name=cn, ph="C", pid=pid, ts=t0, args=dict(v)))
        json.dump(dict(traceEvents=te, displayTimeUnit="ms", otherData=dict(note="1 microsecond = 1 clock cycle; processes = the conditions of section E of the review on one workload, M2", workload=name, evidence="RTL_SIMULATED",
                                                                            runs=[i for i, _ in procs])), open(os.path.join(td, name + ".json"), "w"), separators=(",", ":"))


# ---------------------------------------------------------------- HTML

CALC_HTML = """
<div class="calc" id="calc">
<h3>Interactive: does a layout fit the banks? <span class="ev">ANALYTICAL</span></h3>
<p>Words and banks a beat touches for one operand row layout (the arithmetic of <code>schedule</code> and <code>estimate</code> in <code>model/aixv2/l0c.py</code>, interleaved address map). Defaults: the target, K = 120 packed row-major on 4 x 64-byte banks.</p>
<div class="grid">
<label>Bus, bytes per beat <input type="number" id="q_bus" value="256" min="1"></label>
<label>Banks <input type="number" id="q_nb" value="4" min="1"></label>
<label>Bank word, bytes <input type="number" id="q_wb" value="64" min="1"></label>
<label>K (elements of an A row) <input type="number" id="q_k" value="120" min="1"></label>
<label>Rows M <input type="number" id="q_m" value="32" min="1"></label>
<label>Layout <select id="q_lay"><option value="rm">row-major (rows back to back)</option><option value="pad">padded (row stride rounded up to a beat)</option></select></label>
<label>Bank accepts an access every n cycles <input type="number" id="q_acc" value="1" min="1"></label>
<label>Writer on the same single-port banks, words per cycle <input type="number" id="q_wr" value="0" min="0" step="0.25"></label>
</div>
<div class="out" id="q_out"></div>
</div>
"""
PAGE_JS = R2.PAGE_JS.split("function v(id)")[0] + """
function v(id){return +document.getElementById(id).value}
function calc(){var bus=v('q_bus'),nb=v('q_nb'),wb=v('q_wb'),k=v('q_k'),m=v('q_m'),pad=document.getElementById('q_lay').value==='pad',acc=Math.max(1,v('q_acc')),wr=v('q_wr');
 var row=2*k,stride=pad?Math.ceil(row/bus)*bus:row,beats=0,words=0,extra=0,mis=0,worst=1;
 for(var r=0;r<m;r++){for(var s=0;s*bus<row;s++){var a=r*stride+s*bus,n=Math.min(bus,row-s*bus),w0=Math.floor(a/wb),w1=Math.floor((a+n-1)/wb),cnt={},mx=0;
  for(var w=w0;w<=w1;w++){var b=w%nb;cnt[b]=(cnt[b]||0)+1;mx=Math.max(mx,cnt[b])}
  beats++;words+=w1-w0+1;extra+=mx-1;if(a%wb)mis++;worst=Math.max(worst,mx)}}
 var serial=acc*(beats+extra)/beats,bank=(words/beats/nb)*acc/Math.max(1e-9,1-wr/nb*acc),cyc=Math.max(1,serial,bank);
 var h='<div><b>'+beats+'</b> beats for the block, <b>'+(words/beats).toFixed(2)+'</b> words per beat, <b>'+mis+'</b> beats that start inside a word, at most <b>'+worst+'</b> word(s) of one beat in the same bank.</div>';
 h+='<div><span class="bar" style="width:'+Math.min(400,160*cyc).toFixed(0)+'px"></span><b>'+cyc.toFixed(2)+'</b> cycles per beat ('+(cyc<=1.0001?'the banks keep up with one beat per cycle':'the banks are the limit')+')</div>';
 h+='<p>Storage: '+(m*row).toLocaleString()+' operand bytes in '+(m*stride).toLocaleString()+' bytes allocated (<b>'+(100*row/stride).toFixed(1)+' %</b> utilization). '
  +'A reader for this layout needs <b>'+(Math.floor(bus/wb)+(mis?1:0))+'</b> lanes'+(mis?' and a byte shifter':' and no shifter')+'.</p>';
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
                "<title>AIX v2 Phase 5.2.3: Banked L0 behind the Operand Feeder</title><style>" + css + "</style></head><body>"
                f'<nav>{nav}<button id="theme" type="button">Light / dark</button></nav><main>' + d.html() + '</main><div id="tip"></div><script>' + PAGE_JS + "</script></body></html>\n")
        open(path, "w").write(page)
    finally:
        P1.md_inline = R2._MD0


def write_manifest():
    kinds = [(r"workloads/.*/config\.json$", "run configuration and provenance (L0 organisation, layout, writer, memory contract)", "tb/p523.py bench <stage>"), (r"workloads/.*/summary\.json$", "per-run metrics and consistency checks", "tb/p523.py bench <stage>"),
             (r"workloads/.*/events\.jsonl\.gz$", "RAW: event trace", "tb/mx/tb_mxs.sv via tb/p523.py bench"), (r"workloads/.*/operand_transactions\.csv\.gz$", "RAW: one row per beat (descriptor cycle, cycles through L0, words read)", "tb/mx/tb_mxs.sv (+prof=3)"),
             (r"workloads/.*/cycle_counters\.csv\.gz$", "RAW: one row per cycle (banks read / written / in conflict, lane requests and grants, reader slots and stalls, writer)", "tb/mx/tb_mxs.sv (+prof=3, +cyc)"),
             (r"workloads/.*/operand_schedule\.txt\.gz$", "the operand-load schedule the bench executed (compiler track output)", "model/aixv2/l0c.py via tb/p523.py bench"),
             (r"workloads/.*/tile_metrics\.csv$", "per-tile timestamps and operand delivery", "tb/p523.py bench <stage>"), (r"workloads/.*/stall_breakdown\.csv$", "primary states, overlapping conditions, per-bank and reader totals", "tb/p523.py bench <stage>"),
             (r"stages/.*\.json$", "the runs of a stage", "tb/p523.py bench <stage>"), (r"predictions\.json$", "cycle-model predictions of every planned run, committed before the RTL runs; held-out marks", "tb/p523.py predict"),
             (r"rtl_tests\.json$", "L0 unit bench, engine-on-L0 correctness runs, seeded bugs", "tb/p523.py regress, mutants"), (r"baseline_reproduction\.json$", "ideal-source runs against phase 5.2.2", "tb/p523.py verify"),
             (r"contracts/.*\.json$", "machine-readable memory contract of one (L0 organisation, feeder, array)", "tb/p523.py contracts"), (r"compiler_track\.json$", "layout policies and conflict estimates per organisation", "tb/p523.py contracts"),
             (r"synth\.json$", "Yosys cell counts of the reader and of the banked array's logic", "tb/p523_synth.py"), (r"traces/.*\.json$", "Chrome Trace Event file", "tb/p523_report.py"), (r"plots/.*\.svg$", "figure of the report", "tb/p523_report.py"),
             (r"report\.html$", "engineering report (self-contained)", "tb/p523_report.py"), (r"analysis\.md$", "the report's text and tables as Markdown", "tb/p523_report.py"), (r"summary\.(csv|json)$", "one row per run", "tb/p523_report.py")]
    files = []
    for dp, _, fs in sorted(os.walk(OUT)):
        for f in sorted(fs):
            p = os.path.relpath(os.path.join(dp, f), OUT)
            if p == "manifest.json":
                continue
            kind = next(((k, src) for pat, k, src in kinds if re.search(pat, p)), ("", ""))
            files.append(dict(path=p, bytes=os.path.getsize(os.path.join(dp, f)), sha256=hashlib.sha256(open(os.path.join(dp, f), "rb").read()).hexdigest(), content=kind[0], produced_by=kind[1]))
    st = [json.load(open(os.path.join(OUT, "stages", s + ".json"))) for s in B.STAGES if os.path.exists(os.path.join(OUT, "stages", s + ".json"))]
    json.dump(dict(phase="5.2.3 banked L0 behind the operand feeder", stages=[dict(stage=s["stage"], git_base_commit=s["git_base_commit"], runs=s["runs"], tools=s["tools"]) for s in st],
                   evidence="RTL_SIMULATED raw data; TRACE_DERIVED, CYCLE_SIMULATED, ANALYTICAL and SYNTHESIZED where labelled in the report",
                   regenerate=dict(raw="python3 tb/p523.py bench all", predictions="python3 tb/p523.py predict", contracts="python3 tb/p523.py contracts", derived="python3 tb/p523_report.py  (reads only saved files)",
                                   correctness="python3 tb/p523.py regress && python3 tb/p523.py mutants", synthesis="python3 tb/p523_synth.py"),
                   random_seeds="per run in config.json; the writer's and the unit bench's LFSR seeds are fixed in the benches", layout="workloads/<stage>/<run>/<configuration>/", files=files),
              open(os.path.join(OUT, "manifest.json"), "w"), indent=1)


def main():
    D = load()
    PR = json.load(open(os.path.join(OUT, "predictions.json")))
    doc, rows = build(D, PR)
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
