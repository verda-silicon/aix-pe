#!/usr/bin/env python3
"""Phase 5.2.2 report generator (docs/52): everything from the saved raw data, no simulation.

    python3 tb/p522_report.py     reads results/phase5_2_2/workloads/**, predictions.json, rtl_tests.json,
                                  baseline_reproduction.json, synth.json and results/phase5_2_1 (the baseline)
                                  writes summary.csv / summary.json, analysis.md, report.html, plots/*.svg,
                                  traces/*.json, manifest.json

Deterministic; no third-party packages. Evidence labels as in the brief: RTL_SIMULATED (bench counters and raw files),
TRACE_DERIVED (computed here from the raw files), CYCLE_SIMULATED (model/aixv2/p522_model.py simulate), ANALYTICAL
(closed forms), SYNTHESIZED (Yosys, generic gates), ASSUMPTION.
"""
from __future__ import annotations

import csv, gzip, hashlib, html, json, math, os, re, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(__file__))
import p521_report as P1  # noqa: E402
import p521_svg as G  # noqa: E402
import p522 as B  # noqa: E402
from model.aixv2 import p522_model as M  # noqa: E402
from p521_svg import Svg, Plot, fmt  # noqa: E402

OUT = B.OUT
MODE = B.MODE
M2, M1 = B.M2, B.M1
Doc = P1.Doc
PRIMARY = B.PRIMARY
WL = B.workloads()
CANDS = B.CANDS
WLNAME = {"fresh_k64": "FULL fresh K64", "split_k32": "SPLIT independent, in phase", "split_k32_stag": "SPLIT independent, staggered", "prefill": "FULL prefill (weights reused)",
          "split_shared_k32": "SPLIT shared weights", "fresh_bp": "FULL fresh + backpressure", "backpressure": "resident + backpressure"}
LIMCOL = {"matrix": "compute", "converter": "acc", "operand context": "operand", "feeder: load port": "port", "feeder: buffer write": "m1", "feeder: operand source": "m0", "result path": "result",
          "feeder: scheduling": "ctrl"}
pct = P1.pct


# ---------------------------------------------------------------- data

class Run(P1.Run):
    def __init__(self, d):
        self.dir = d
        self.config = json.load(open(os.path.join(d, "config.json")))
        self.s = json.load(open(os.path.join(d, "summary.json")))
        c = self.config
        self.cfg, self.mode, self.id, self.wl, self.cand, self.stage = c["configuration"], c["execution_mode"], c["run_id"], c["workload_id"], c["candidate"], c["stage"]
        self.key = os.path.basename(os.path.dirname(d))        # candidate + option suffix
        self.exp = self.stage
        self.tiles = []
        for r in csv.DictReader(open(os.path.join(d, "tile_metrics.csv"))):
            self.tiles.append({k: (int(v) if v not in ("", None) and k not in ("run_id", "mode") else (v if k in ("run_id", "mode") else None)) for k, v in r.items()})
        self._cx = self._txn = self._ev = None

    def cls(self, name, p=None):
        return sum(self.s["stall_5_2_2"][str(q)][name] for q in ((p,) if p is not None else self.parts))

    def intervals(self, p):
        cs = [t["compute_start_cycle"] for t in self.tiles if t["partition_id"] == p and t.get("compute_start_cycle") is not None]
        return [b - a for a, b in zip(cs, cs[1:])]

    @property
    def steady(self):
        """Initiation interval per partition over the whole run: (last compute start - first compute start) / (tiles - 1).
        Nothing is left out: a partition that is held back for several tiles and catches up later shows it here."""
        out = []
        for p in (0, 1):
            v = self.intervals(p)
            out.append(sum(v) / len(v) if v else None)
        return out

    @property
    def slow(self):
        """the slower partition's interval"""
        v = [x for x in self.steady if x is not None]
        return max(v) if v else None

    @property
    def ii(self):
        """The interval that corresponds to the run's throughput: partitions x (last compute start of the run - first compute
        start of the run - the offset between the partitions' first starts) / (tiles - partitions). Equal to the per-partition
        interval when the partitions run side by side, whatever their offset; when they are served in turns (one runs ahead,
        the other catches up later) or at different paces it is the pace at which the whole workload advances."""
        cs = {p: [t["compute_start_cycle"] for t in self.tiles if t["partition_id"] == p and t.get("compute_start_cycle") is not None] for p in (0, 1)}
        act = [p for p in (0, 1) if len(cs[p]) > 1]
        n = sum(len(cs[p]) for p in act)
        if not act or n <= len(act):
            return None
        first = [cs[p][0] for p in act]
        return len(act) * (max(cs[p][-1] for p in act) - min(first) - (max(first) - min(first))) / (n - len(act))

    @property
    def backpressure(self):
        return self.config["backpressure"]["sink"] != "always ready"

    feeder = property(lambda self: self.s["feeder"])


def load():
    D = {}
    root = os.path.join(OUT, "workloads")
    for dp, dn, fn in sorted(os.walk(root)):
        if "config.json" in fn:
            r = Run(dp)
            D[(r.wl, r.key, r.mode)] = r
    return D


def get(D, wl, cand, mode="M2"):
    return D.get((wl, cand, mode))


def uref(D, r):
    return D.get((r.wl, "U", r.mode))


def pred_of(PR, r):
    return PR["runs"].get(f"{r.id}/{r.cfg}")


def limiter(r, D, PR):
    """Which constraint sets the run's interval (docs/52 section 2). In this order: the matrix interval; the
    result path (a run with a throttled sink that is as fast as the unconstrained run); a closed-form feeder term that
    explains the measured interval (operand context, load port, buffer write, operand source; at a weight-group boundary
    if the tiles differ); the converter bank (the partitions' drains met and froze a wavefront); otherwise scheduling."""
    p = pred_of(PR, r)
    if r.slow is None or p is None:
        return "n/a"
    cf = p["closed_form"]
    T = cf["steady"]["terms"]
    v = r.slow                                                         # the slower partition's interval is what the terms are compared with
    if v <= T["matrix"] + 0.5:
        return "matrix"
    u = uref(D, r)
    if r.backpressure and u is not None and r.ii <= u.ii * 1.02:
        return "result path"
    names = {"operand_context": "operand context", "load_port": "feeder: load port", "buffer_write": "feeder: buffer write", "operand_source": "feeder: operand source"}
    F = {k: T[k] for k in names if k in T}
    name = max(F, key=lambda x: F[x]) if F else None
    if F and F[name] >= min(v, r.ii) - 0.75:
        return names[name]
    if "boundary" in cf and cf["mean_interval"] >= v - 0.75 and cf["boundary"]["limiter"] in names:
        return names[cf["boundary"]["limiter"]]
    conv = r.feeder["converter_contention_cycles"] > 0 and sum(r.s["matrix"]["frozen_by_row_conflict_cycles"]) > 0
    if conv and u is not None and v <= u.slow * 1.005 + 0.25:          # no slower than unconstrained delivery, and the drains collide
        return "converter"
    if F and F[name] > T["matrix"] + 0.5:                              # a feeder term is above the matrix interval; the schedule adds to it
        return names[name]
    if conv:
        return "converter"
    if r.backpressure:
        return "result path"
    return "feeder: scheduling"


def tags(cand):
    c = CANDS[cand]
    if c["uncon"]:
        return "reference, not implementable"
    t = []
    if c["kmaxbus"]:
        t.append("a bus as wide as the longest A row (KMAX elements)")
    if c["pf"] > 1:
        t.append("packing inside the 2C bus" if c["bwc"] <= 2 else f"packing that needs a {c['bwc']}C bus")
    elif c["bwc"] != 2 and not c["kmaxbus"] and c["topo"] == 0:
        t.append(f"{c['bwc']}C bus")
    if c["dense"]:
        t.append("variable row position in the beat")
    if c["bwr"] > 1:
        t.append(f"buffer write bandwidth x{c['bwr']} ({c['bwr']} banks)")
    if c["pf"] > c["bwr"]:
        t.append(f"{c['pf'] - c['bwr']} row(s) staged")
    if c["topo"]:
        t.append("second port")
    if c["ord"] or c["skip"] or c["pol"] != 2:
        t.append("scheduling")
    return "; ".join(t) or "nothing (the reference)"


def bus_of(cand, C=16, KMAX=128):
    c = CANDS[cand]
    if c["uncon"]:
        return None, None
    bw = KMAX if c["kmaxbus"] else c["bwc"] * C
    return bw, bw * (1 if c["topo"] == 0 else 2)


def f1(x, nd=1):
    return "n/a" if x is None else f"{x:,.{nd}f}"


def ratio(a, b):
    return "n/a" if not a or not b else f"{a / b:.2f}x"


def dist(a, b):
    return None if (a is None or not b) else a / b - 1


def sgn(x, nd=1):
    return "n/a" if x is None else f"{100 * x:+.{nd}f} %"


# ---------------------------------------------------------------- figures

def cand_bars(D, PR, wl, cands, title):
    """One bar per candidate: interval (slowest partition), coloured by what limits the run; references: matrix and U."""
    rows = [(c, get(D, wl, c)) for c in cands if get(D, wl, c) is not None]
    vals = [max(x for x in r.steady if x is not None) for _, r in rows]
    top = max(vals) * 1.16
    LX, PW, RH = 150, 760, 17
    s = Svg(LX + PW + 190, 58 + RH * len(rows) + 30, title)
    used = []
    y = 46
    u = get(D, wl, "U")
    p0 = pred_of(PR, rows[0][1])
    mat = p0["closed_form"]["steady"]["terms"]["matrix"] if p0 else None
    pl = Plot(s, LX, y, PW, RH * len(rows), (0, top), (0, 1))
    for t in G.nice_ticks(0, top, 8):
        s.line(pl.X(t), y, pl.X(t), y + RH * len(rows), "grid"); s.text(pl.X(t), y + RH * len(rows) + 14, fmt(t), 10, "ink2", "middle")
    s.text(LX + PW / 2, y + RH * len(rows) + 30, "initiation interval of the slower partition over the run, cycles per tile (shorter is better)", 11, "ink2", "middle")
    prev = None
    for i, ((c, r), v) in enumerate(zip(rows, vals)):
        lim = limiter(r, D, PR)
        if lim not in used:
            used.append(lim)
        yy = y + i * RH
        if CANDS[c]["group"] != prev and i:
            s.line(4, yy - 0.5, LX + PW, yy - 0.5, "axis")
        prev = CANDS[c]["group"]
        s.text(LX - 8, yy + RH - 5, c, 10.5, "ink", "end")
        st = r.steady
        tip = (f"{c} on {wl}: interval " + " / ".join(f1(x, 2) for x in st if x is not None) + f" cycles ({'partition 0 / 1' if st[1] is not None else 'one partition'}), {r.cycles:,} cycles in total, "
               f"utilization {100 * r.util:.1f} %, limited by: {lim}. {CANDS[c]['desc']}")
        s.rect(LX, yy + 3, pl.X(v) - LX, RH - 6, LIMCOL.get(lim, "ctrl"), tip, rx=2)
        s.text(pl.X(v) + 5, yy + RH - 5, f1(v) + ("" if st[1] is None or abs(st[0] - st[1]) < 0.05 else f"  (other partition {f1(min(st))})"), 10, "ink2")
    for val, lab, dash in ((mat, "matrix K + N - 1", "2 3"), (max(x for x in u.steady if x is not None) if u else None, "unconstrained (U)", "5 3")):
        if val is not None:
            s.line(pl.X(val), y - 4, pl.X(val), y + RH * len(rows), "ink", 1, dash)
    s.legend(LX, 14, [(LIMCOL[k], k) for k in LIMCOL if k in used])
    s.text(LX, 32, "dotted line: matrix interval K + N - 1; dashed line: unconstrained delivery (U) on this workload. Hover a bar for the run.", 10, "ink2")
    return s


def timeline(runs, labels, title, window=None, fifo=False):
    """Several runs on one cycle axis (the phase-5.2.1 timeline with a row for the port occupancy)."""
    split = len(runs[0].parts) > 1
    x0, x1 = window if window else (0, max(r.cycles for r in runs) + 2)
    LX, PW = 132, 930
    lanes = []
    for p in runs[0].parts:
        pre = f"p{p} " if split else ""
        lanes += [("load", p, pre + "load A | B", 11), ("compute", p, pre + "compute", 22), ("drain", p, pre + "drain", 9)]
    strips = [("mac", "useful MAC cells", "compute"), ("port", "beats on the ports", "port"), ("ctx", "operand contexts in use", "operand")]
    if fifo:
        strips.append(("fifo", "result FIFO rows", "result"))
    if any(sum(r.s["matrix"]["frozen_cycles"]) for r in runs):
        strips.append(("frozen", "array frozen", "result"))
    block = 20 + sum(h + 3 for *_, h in lanes) + sum(22 if k != "frozen" else 12 for k, *_ in strips) + 10
    s = Svg(LX + PW + 24, 30 + len(runs) * block + 34, title)
    y = 26
    xs = lambda v: LX + (min(max(v, x0), x1) - x0) / (x1 - x0) * PW
    s.legend(LX, 14, [("operand", "load A"), ("opb", "load B"), ("compute", "compute (label = tile)"), ("acc", "accumulator drain"), ("port", "port beats per cycle"), ("result", "FIFO / frozen")])
    for r, lab in zip(runs, labels):
        s.text(4, y + 12, lab, 12, "ink", weight="600")
        s.text(LX + PW, y + 12, f"{r.cycles:,} cycles, utilization {100 * r.util:.1f} %", 11, "ink2", "end")
        y += 20
        sg = P1.segments(r)
        for lane, p, lb, h in lanes:
            s.text(LX - 8, y + h / 2 + 4, lb, 10, "ink2", "end")
            s.rect(LX, y, PW, h, "grid", opacity=0.35)
            for g in sg:
                if g["lane"] != lane or g["part"] != p or g["t1"] < x0 or g["t0"] > x1:
                    continue
                a, b = xs(g["t0"] - 1), xs(g["t1"])
                hh, yy = (h, y) if lane != "compute" else (h / 2 - 1, y + g.get("sub", 0) * (h / 2))
                if lane == "load" and g["kind"] == "loadB" and split is False:
                    pass
                s.rect(a, yy if not (lane == "load" and g["kind"] == "loadB") else yy + h / 2, max(b - a - 0.6, 0.8), hh if lane != "load" else h / 2 - 0.5, P1.KCOL[g["kind"]], g["tip"], rx=1.5)
                if lane == "compute" and b - a > 16:
                    s.text((a + b) / 2, yy + hh - 1.5, g["label"], 8, "ink", "middle")
            y += h + 3
        cx = [c for c in r.cx if x0 <= int(c["cycle"]) <= x1]
        end = min(x1, int(r.cx[-1]["cycle"]))
        R_, C_ = r.config["array"]["R"], r.config["array"]["C"]
        for key, lb, col in strips:
            hh = 22 if key != "frozen" else 12
            s.text(LX - 8, y + hh / 2 + 4, lb, 10, "ink2", "end")
            if key == "frozen":
                pl = Plot(s, LX, y + 1, PW, hh - 4, (x0, x1), (0, 1))
                pl.steps(P1.changes(cx, lambda c: int(bool(int(c["flags51"]) & 0xC0))), fill=col, end=end, opacity=0.9)
            else:
                fn = {"mac": lambda c: int(c["mac0"]) + int(c["mac1"]), "ctx": lambda c: int(c["a_ctx_occ"]) + int(c["b_ctx_occ"]), "fifo": lambda c: int(c["fifo"]),
                      "port": lambda c: (int(c["port_part"] != "-1") + int(c["port1_valid"])) if r.cand != "U" else int(c["port_valid"])}[key]
                top = {"mac": R_ * C_, "ctx": max(4, max(int(c["a_ctx_occ"]) + int(c["b_ctx_occ"]) for c in r.cx)), "fifo": r.config["result_path"]["fifo_rows"], "port": 2}[key]
                pl = Plot(s, LX, y + 2, PW, hh - 6, (x0, x1), (0, top))
                s.line(LX, y + hh - 4, LX + PW, y + hh - 4, "axis")
                pl.steps(P1.changes(cx, fn), stroke=col, fill=col, end=end, width=1, opacity=0.45)
                s.text(LX + PW + 3, y + 8, fmt(top), 8, "ink2")
            y += hh
        y += 10
    pl = Plot(s, LX, y - 6, PW, 0, (x0, x1), (0, 1))
    pl.xaxis(label="clock cycle", n=10)
    return s


FOLD = [("compute", ["COMPUTE"], "compute"), ("wait operand (loading, context)", ["WAIT_OPERAND"], "operand"), ("wait load port", ["WAIT_MEMORY_PORT"], "port"),
        ("wait feeder write / source", ["WAIT_FEEDER_WRITE", "WAIT_OPERAND_SOURCE"], "m1"), ("wait accumulator", ["WAIT_ACC_CONTEXT", "WAIT_ACC_ROW"], "acc"),
        ("result path", ["WAIT_RESULT_FIFO", "DOWNSTREAM_BACKPRESSURE", "CONVERTER_CONFLICT"], "result"),
        ("other", ["MODE_TRANSITION", "DEPENDENCY", "INJECTED_STALL", "OTHER", "DRAIN_TAIL"], "ctrl"), ("idle / unused", ["IDLE", "UNUSED"], "idle")]


def stall_bars(groups, title):
    """groups: [(group label, [(bar label, run, partition)])]: exclusive primary states as shares of the simulated cycles"""
    n = sum(len(g[1]) for g in groups)
    LX, PW, RH = 250, 700, 18
    s = Svg(LX + PW + 60, 50 + RH * n + 12 * len(groups) + 30, title)
    s.legend(LX - 240, 14, [(c, n_) for n_, _, c in FOLD], gap=10)
    y = 34
    for gl, bars in groups:
        s.text(4, y + 9, gl, 11, "ink", weight="600")
        y += 12
        for lab, r, p in bars:
            tot = sum(r.s["stall_5_2_2"][str(p)].values())
            s.text(LX - 8, y + RH - 6, lab, 10, "ink2", "end")
            x = LX
            for name, cl, col in FOLD:
                v = sum(r.s["stall_5_2_2"][str(p)][c] for c in cl)
                w = PW * v / tot
                if w > 0:
                    s.rect(x + 1, y + 2, max(w - 2, 0.6), RH - 5, col, f"{lab}: {name} {v:,} cycles ({100 * v / tot:.1f} % of {tot:,})", rx=2)
                    if w > 34:
                        s.text(x + w / 2, y + RH - 6, f"{100 * v / tot:.0f} %", 9, "ink", "middle")
                x += w
            y += RH
    pl = Plot(s, LX, y, PW, 0, (0, 100), (0, 1)); pl.xaxis(label="share of the simulated cycles of the partition, %", n=10)
    return s


def lines_chart(title, xlabels, series, ylabel, refs=(), xlabel=""):
    """series: [(name, colour, [values])] over categorical x positions; value labels alternate above / below the points of consecutive series"""
    s = Svg(1080, 300, title)
    top = max(max(v for v in vals if v is not None) for _, _, vals in series) * 1.14
    pl = Plot(s, 70, 34, 820, 200, (-0.5, len(xlabels) - 0.5), (0, top))
    pl.yaxis(n=5, label=ylabel)
    pl.xaxis(ticks=list(range(len(xlabels))), labels=xlabels, label=xlabel)
    for val, lab in refs:
        s.line(pl.x, pl.Y(val), pl.x + pl.w, pl.Y(val), "ink2", 1, "4 3"); s.text(pl.x + pl.w + 6, pl.Y(val) + 4, lab, 10, "ink2")
    seen = {}
    for j, (name, col, vals) in enumerate(series):
        pts = [(i, v) for i, v in enumerate(vals) if v is not None]
        pl.polyline(pts, col, 2)
        for i, v in pts:
            s.dot(pl.X(i), pl.Y(v), col, f"{name}, {xlabels[i]}: {fmt(float(v), 1)}")
            k = (i, round(v, 1))
            if k in seen:                         # the same value at the same position is labelled once
                continue
            seen[k] = 1
            near = [u for (ii_, u) in seen if ii_ == i and u != round(v, 1) and abs(pl.Y(u) - pl.Y(v)) < 13]
            if near:                              # a label would sit on another one: the value is in the tooltip and in the table
                seen.pop(k)
                continue
            s.text(pl.X(i), pl.Y(v) - 8, fmt(float(v), 1), 9, "ink2", "middle")
    s.legend(70, 16, [(c, n, "dot") for n, c, _ in series])
    return s


def group_bars(title, cats, series, ylabel, top=None, nd=1, refs=()):
    """grouped vertical bars: cats on x, series = [(name, colour, [values])]"""
    s = Svg(1080, 300, title)
    mx = top or max(v for _, _, vs in series for v in vs if v is not None) * 1.15
    pl = Plot(s, 70, 34, 940, 200, (0, len(cats)), (0, mx))
    pl.yaxis(n=5, label=ylabel)
    s.line(pl.x, pl.y + pl.h, pl.x + pl.w, pl.y + pl.h, "axis")
    bw = min(34, 0.8 * pl.w / len(cats) / len(series))
    for i, c in enumerate(cats):
        cx = pl.X(i + 0.5)
        for j, (name, col, vs) in enumerate(series):
            v = vs[i]
            if v is None:
                continue
            x = cx + (j - len(series) / 2) * (bw + 2) + 1
            s.rect(x, pl.Y(v), bw, pl.Y(0) - pl.Y(v), col, f"{c}, {name}: {fmt(float(v), nd)}", rx=2)
            if bw > 20:
                s.text(x + bw / 2, pl.Y(v) - 4, fmt(float(v), nd), 9, "ink2", "middle")
        for k, part in enumerate(c.split("|")):
            s.text(cx, pl.y + pl.h + 15 + 12 * k, part.strip(), 10, "ink2", "middle")
    for val, lab in refs:
        s.line(pl.x, pl.Y(val), pl.x + pl.w, pl.Y(val), "ink2", 1, "4 3"); s.text(pl.x + pl.w + 4, pl.Y(val) + 4, lab, 10, "ink2")
    s.legend(70, 16, [(c, n) for n, c, _ in series])
    return s


def error_hist(errs, title):
    """errs: RTL - model in cycles"""
    buckets = [("-3 or less", lambda e: e <= -3), ("-2", lambda e: e == -2), ("-1", lambda e: e == -1), ("0 (exact)", lambda e: e == 0), ("+1", lambda e: e == 1), ("+2", lambda e: e == 2), ("+3 or more", lambda e: e >= 3)]
    n = [sum(1 for e in errs if f(e)) for _, f in buckets]
    s = Svg(1080, 250, title)
    pl = Plot(s, 70, 26, 900, 170, (0, len(buckets)), (0, max(n) * 1.15))
    pl.yaxis(n=4, label="runs")
    s.line(pl.x, pl.y + pl.h, pl.x + pl.w, pl.y + pl.h, "axis")
    for i, ((lab, _), v) in enumerate(zip(buckets, n)):
        x = pl.X(i + 0.5)
        if v:
            s.rect(x - 40, pl.Y(v), 80, pl.Y(0) - pl.Y(v), "m2", f"RTL - model = {lab}: {v} runs", rx=2)
        s.text(x, pl.Y(v) - 5, str(v), 10, "ink2", "middle")
        s.text(x, pl.y + pl.h + 16, lab, 10, "ink2", "middle")
    s.text(pl.x + pl.w / 2, pl.y + pl.h + 34, "total cycles, RTL minus frozen cycle-model prediction", 11, "ink2", "middle")
    return s


# ---------------------------------------------------------------- tables shared by summary.csv and the report

def summary_rows(D, PR):
    rows = []
    for (wl, key, mode), r in sorted(D.items(), key=lambda kv: (list(B.STAGES).index(kv[1].stage), kv[0])):
        p = pred_of(PR, r) or {}
        cm = p.get("cycle_model")
        cf = p.get("closed_form", {})
        u = uref(D, r)
        st = r.steady
        f = r.feeder
        bw, agg = bus_of(r.cand, r.config["array"]["C"], r.config["array"]["KMAX"])
        ceil_bw = cf.get("steady", {}).get("bandwidth_ceiling")
        feas = None if u is None or u.ii is None else max(u.ii, ceil_bw or 0)
        rows.append(dict(
            stage=r.stage, workload=wl, candidate=r.cand, candidate_key=key, group=CANDS[r.cand]["group"], mode=mode, array=f"{r.config['array']['R']}x{r.config['array']['C']}", passed=r.s["passed"], consistent=r.s["consistent"],
            cycles=r.cycles, utilization=round(r.util, 5), steady_utilization=None if not r.s.get("steady_state") else round(r.s["steady_state"]["utilization"], 5),
            interval_p0=None if st[0] is None else round(st[0], 3), interval_p1=None if st[1] is None else round(st[1], 3), interval_mean=None if r.ii is None else round(r.ii, 3),
            unconstrained_interval=None if u is None or u.ii is None else round(u.ii, 3), distance_to_unconstrained=None if u is None or r.ii is None else round(dist(r.ii, u.ii), 5),
            bandwidth_ceiling_interval=None if ceil_bw is None else round(ceil_bw, 3), feasible_ceiling_interval=None if feas is None else round(feas, 3),
            distance_to_feasible_ceiling=None if feas is None or r.ii is None else round(dist(r.ii, feas), 5), limiter=limiter(r, D, PR),
            ports=len(f["ports"]), bus_elements_per_port=bw, aggregate_bus_elements=agg, beats=f["beats"], payload_bytes=f["payload_bytes"], physical_bytes=f["physical_bytes"],
            useful_bytes_per_cycle=round(f["useful_bytes_per_cycle"], 3), physical_bytes_per_cycle=round(f["physical_bytes_per_cycle"], 3),
            port0_occupancy=round(f["ports"][0]["occupancy_of_elapsed"], 4) if f["ports"] else None, port1_occupancy=round(f["ports"][1]["occupancy_of_elapsed"], 4) if len(f["ports"]) > 1 else None,
            fill=None if not f["physical_bytes"] else round(f["payload_bytes"] / f["physical_bytes"], 4), a_buffer_writes=f["a_buffer_writes"], b_buffer_rows_written=f["b_buffer_rows_written"],
            staging_busy_cycles=sum(f["staging_busy_cycles"]), wait_port_cycles_p0=f["wait_port_cycles"][0], wait_port_cycles_p1=f["wait_port_cycles"][1],
            wait_feeder_cycles=sum(f["wait_feeder_cycles"]) + sum(f["wait_landing_cycles"]), wait_source_cycles=sum(f["wait_source_cycles"]), converter_contention_cycles=f["converter_contention_cycles"],
            frozen_cycles=sum(r.s["matrix"]["frozen_cycles"]), fifo_mean=round(r.s["occupancy"]["out_fifo_mean"], 4), fifo_max=r.s["occupancy"]["out_fifo_max"],
            predicted_cycles=None if not cm else cm["cycles"], prediction_error_cycles=None if not cm else r.cycles - cm["cycles"],
            closed_form_interval=None if not cf else round(cf["mean_interval"], 3), closed_form_limiter=None if not cf else cf["steady"]["limiter"],
            dir=os.path.relpath(r.dir, OUT)))
    return rows


def cii(r):
    if r is None:
        return "n/a"
    st = [x for x in r.steady if x is not None]
    if not st:
        return "n/a"
    return f1(st[0]) if len(st) == 1 or abs(st[0] - st[1]) < 0.05 else f"{f1(st[0])} / {f1(st[1])}"


def hw_key(cand):
    """the synthesis entry (tb/p522_synth.py FEEDERS) with this candidate's hardware"""
    c = CANDS[cand]
    if c["uncon"]:
        return None
    if c["kmaxbus"] or (c["topo"] == 0 and c["pf"] == 1):
        return "A_row" if c["kmaxbus"] else "A_2c"
    base = {0: "B1", 1: "C_2c", 2: "D_2c"}[c["topo"]]
    if c["topo"] == 0:
        return "B1_dense_w1" if c["dense"] else f"B1_pf{c['pf']}_w{c['bwr']}"
    if c["pf"] == 1:
        return base
    return base + f"_pf{c['pf']}" + ("" if c["bwr"] == c["pf"] else f"_w{c['bwr']}")


def complexity(cand):
    """ordering used for 'simplest': ports, B banks, staged rows, bus width, scheduling change"""
    c = CANDS[cand]
    return (1 if c["topo"] == 0 else 2, c["bwr"], max(0, c["pf"] - c["bwr"]), c["bwc"] if not c["kmaxbus"] else 8, int(bool(c["ord"] or c["skip"] or c["pol"] != 2)), c["dense"])


# ---------------------------------------------------------------- the report

KEYC = ["A_row", "A_2c", "B1_pf2_w2", "B1_pf2_w1", "B2_par", "B12_pf2_w2", "B12_pf2_w1", "B12_pf2_w1_old", "C_1c_par", "C_2c_pf2_par", "D_1c_par", "D_2c_par", "D_2c_pf2_par", "U"]
ORDER = {0: "A, then B", 1: "B, then A", 2: "A and B in parallel"}
ARB = {0: "per beat", 1: "partition 0 first", 2: "per tile", 3: "longest wait first"}


def explain(r, D, PR):
    """one sentence on what holds the run at its interval, from its counters and the closed-form terms"""
    lim = limiter(r, D, PR)
    p = pred_of(PR, r)
    cf = p["closed_form"]["steady"]; T = cf["terms"]
    f = r.feeder
    if lim == "matrix":
        return f"runs at the matrix interval K + N - 1 = {T['matrix']:.0f}; operand delivery is not in the way"
    if lim == "operand context":
        return f"operand-context turnaround, (release + load + 1) / contexts = {T.get('operand_context', 0):.1f} cycles; the port term is {T.get('load_port', 0):.0f}"
    if lim == "feeder: load port":
        hold = sum(q["hold_cycles"] for q in f["ports"])
        return (f"the busiest port is needed {T.get('load_port', 0):.0f} cycles per round against a matrix interval of {T['matrix']:.0f}; a beat is transferred in " + " / ".join(pct(q["occupancy_of_elapsed"]) for q in f["ports"])
                + " of the cycles" + (f" and a port is held against the staging register in {hold:,} cycles" if hold else ""))
    if lim == "feeder: buffer write":
        return f"the B write path is occupied {T.get('buffer_write', 0):.0f} cycles per round (rows staged {sum(f['staging_busy_cycles']):,} cycles); the port itself needs only {T.get('load_port', 0):.0f}"
    if lim == "feeder: operand source":
        return f"the source supplies {cf['payload_bytes_per_round']:,} bytes per round in {T.get('operand_source', 0):.0f} cycles"
    if lim == "converter":
        return (f"both partitions asked for the converter bank in {f['converter_contention_cycles']:,} cycles and a wavefront was frozen for {sum(r.s['matrix']['frozen_by_row_conflict_cycles']):,} cycles; "
                f"no feeder term is above {max([T['matrix']] + [T[k] for k in ('load_port', 'operand_context', 'buffer_write') if k in T]):.0f}")
    if lim == "result path":
        return f"the sink is ready {pct(r.s['result_path']['sink_ready_share'])} of the time; result FIFO full {r.s['result_path']['fifo_full_cycles']:,} cycles, array frozen {sum(r.s['matrix']['frozen_cycles']):,}"
    return "above every closed-form term: an effect of who waits for whom (see the timeline)"


def build(D, PR):
    d = Doc()
    g = lambda wl, c, m="M2": get(D, wl, c, m)
    rd = lambda n: json.load(open(os.path.join(OUT, n))) if os.path.exists(os.path.join(OUT, n)) else None
    RT, BR, SY = rd("rtl_tests.json"), rd("baseline_reproduction.json"), rd("synth.json")
    ST = {s: rd(f"stages/{s}.json") for s in B.STAGES}
    rows = summary_rows(D, PR)
    R16 = [r for r in D.values() if r.config["array"]["R"] == 16]
    npass = sum(r.s["passed"] for r in D.values()); ncons = sum(bool(r.s["consistent"]) for r in D.values())
    withp = [(r, pred_of(PR, r)) for r in D.values() if pred_of(PR, r) and pred_of(PR, r)["cycle_model"]]
    exact = [r for r, p in withp if p["cycle_model"]["cycles"] == r.cycles]
    exact_cs = [r for r, p in withp if p["cycle_model"]["compute_starts"] == [t["compute_start_cycle"] for t in r.tiles]]
    mat = lambda wl: pred_of(PR, g(wl, "U"))["closed_form"]["steady"]["terms"]["matrix"]

    d.h(1, "AIX v2 Phase 5.2.2: Operand Feeder Design Space Exploration")
    d.p("Generated by `tb/p522_report.py` from the raw profiling data in `results/phase5_2_2/workloads/` "
        f"({len(D)} RTL runs), the predictions committed before those runs (`predictions.json`), the correctness and reproduction records and the synthesis results. "
        "Method and definitions: `docs/52-phase522-operand-feeder-dse.md`. Evidence labels: **RTL_SIMULATED** = counted in a Verilator simulation of the RTL; **TRACE_DERIVED** = computed from the saved "
        "per-cycle, per-beat or per-event records of such a simulation; **CYCLE_SIMULATED** = the control-only cycle model `model/aixv2/p522_model.py`; **ANALYTICAL** = closed forms; "
        "**SYNTHESIZED** = Yosys cell counts on a generic gate library; **ASSUMPTION** = stated, not measured. Nothing here is a silicon measurement; no clock frequency, area or power is claimed. "
        "Intervals are initiation intervals in cycles per tile over the whole run, (last compute start - first compute start) / (tiles - 1), per partition; `a / b` = partition 0 / partition 1. "
        "Distances to a reference use the *run interval*: partitions x (last compute start of the run - first compute start - the offset between the partitions' first starts) / (tiles - partitions), the pace at which the whole workload advances; "
        "it equals the per-partition interval when the partitions run side by side and exceeds it when they are served in turns or at different paces.")

    # ------------------------------------------------------------ summary
    A2, AR, U_ = "A_2c", "A_row", "U"
    fr, sp, ss, pf_, sh = "fresh_k64", "split_k32", "split_k32_stag", "prefill", "split_shared_k32"
    d.h(2, "Engineering summary")
    sel = selection(D, PR)
    S = []
    S.append(f"**{len(D)} RTL runs, {npass} pass the bit-exact checks, {ncons} have consistent raw data.** For {len(withp)} runs with an ideal sink a cycle-model prediction was committed before the run: "
             f"{len(exact)} are equal to the RTL total to the cycle and {len(exact_cs)} in every tile's compute start (section 14).")
    S.append(f"**The bus width matters before any candidate does.** Phase 5.2.1 let every A row cross in one beat. On a bus of two B rows (the target's proportion), the FULL K = 64 workload needs two beats per A row and "
             f"the existing feeder (A) goes from {cii(g(fr, AR))} to {cii(g(fr, A2))} cycles per tile ({g(fr, AR).cycles:,} to {g(fr, A2).cycles:,} cycles); with K at most two B rows, as at the target, nothing changes "
             f"(independent SPLIT K = 32: {cii(g(sp, AR))} and {cii(g(sp, A2))}).")
    S.append(f"**B1, two B rows per beat inside the same bus, removes most of the gap, if the buffer can take two rows per cycle.** FULL K = 64: {cii(g(fr, A2))} to {cii(g(fr, 'B1_pf2_w2'))} (matrix interval {mat(fr):.0f}); "
             f"independent SPLIT: {cii(g(sp, A2))} to {cii(g(sp, 'B1_pf2_w2'))} (matrix {mat(sp):.0f}); total cycles {ratio(g(sp, A2).cycles, g(sp, 'B1_pf2_w2').cycles)} lower. "
             f"With one row written per cycle and the second row staged, the same beat format gives {cii(g(fr, 'B1_pf2_w1'))} and {cii(g(sp, 'B1_pf2_w1'))}: packing on the bus without write bandwidth in the buffer buys almost nothing.")
    rng = lambda wl: (lambda v: f"{v[0]:,}" if v[0] == v[-1] else f"{v[0]:,} to {v[-1]:,}")(sorted(g(wl, c).cycles for c in CANDS if CANDS[c]["group"] == "B2"))
    S.append(f"**B2, scheduling alone, changes little.** On the unpacked shared port the five scheduling variants take {rng(sp)} cycles on independent SPLIT (A: {g(sp, A2).cycles:,}) and {rng(fr)} on FULL K = 64 (A: {g(fr, A2).cycles:,}): a port that is busy {pct(g(sp, A2).feeder['ports'][0]['occupancy_of_elapsed'])} of the run cannot be scheduled into carrying more. "
             f"Requesting A and B in parallel does remove the weight-reload penalty of prefill ({cii(g(pf_, A2))} to {cii(g(pf_, 'B2_par'))}).")
    S.append(f"**B1 + B2 makes the staged variant work in FULL mode but not in SPLIT.** With parallel requests the A beats use the port while a B row is staged: FULL K = 64 reaches {cii(g(fr, 'B12_pf2_w1'))} with one row written per cycle. "
             f"In independent SPLIT the two partitions share the one staging path: {cii(g(sp, 'B12_pf2_w1'))} (one partition is served first every round), {cii(g(sp, 'B12_pf2_w1_old'))} with longest-wait-first arbitration.")
    S.append(f"**C and D reach the matrix interval, with more hardware.** Separate A / B ports with packing (C_2c_pf2_par, 4C aggregate): {cii(g(fr, 'C_2c_pf2_par'))} FULL, {cii(g(sp, 'C_2c_pf2_par'))} SPLIT. "
             f"Partition-local ports (D_2c_pf2_par): {cii(g(fr, 'D_2c_pf2_par'))} FULL, {cii(g(ss, 'D_2c_pf2_par'))} staggered SPLIT. At the reference aggregate bus (two ports of 1C, parallel requests) FULL K = 64 runs at "
             f"{cii(g(fr, 'C_1c_par'))} with C and {cii(g(fr, 'D_1c_par'))} with D, staggered SPLIT at {cii(g(ss, 'C_1c_par'))} and {cii(g(ss, 'D_1c_par'))}.")
    S.append(f"**A fast feeder exposes the shared converter bank.** With unconstrained delivery independent SPLIT runs at {cii(g(sp, U_))} when both partitions start together and at {cii(g(ss, U_))} when one starts 24 cycles later "
             f"(matrix {mat(sp):.0f}). Partition-local feeders inherit the collision ({cii(g(sp, 'D_2c_pf2_par'))} in phase); feeders that share a port stagger the partitions as a side effect "
             f"(B1_pf2_w2: {cii(g(sp, 'B1_pf2_w2'))} in phase). The converter bank was not changed (phase 5.2.4).")
    S.append(sel["sentence"])
    if g("t64_split_k128_stag", "B1_pf2_w2") is not None:
        t_ = "t64_split_k128_stag"
        S.append(f"**At the target shape the same candidate is inside the criterion.** 64x64 RTL: B1_pf2_w2 is {sgn(dist(g('t64_fresh_k128', 'B1_pf2_w2').ii, g('t64_fresh_k128', U_).ii))} from U on FULL 64 x 128 x 64 and "
                 f"{sgn(dist(g(t_, 'B1_pf2_w2').ii, g(t_, U_).ii))} on staggered independent SPLIT 32 x 128 x 64 ({sgn(dist(g('s32_split_k64_stag', 'B1_pf2_w2').ii, g('s32_split_k64_stag', U_).ii))} at 32x32): its excess is one cycle per round, "
                 f"whatever the tile size. The existing feeder is at {sgn(dist(g(t_, A2).ii, g(t_, U_).ii))} there and the staged variant B12_pf2_w1 at {sgn(dist(g(t_, 'B12_pf2_w1').ii, g(t_, U_).ii))}. "
                 "**Proposed for the review: B1_pf2_w2**, one shared port at the existing bus width, two B rows per beat, B buffers written two rows per cycle.")
    t64 = [r for r in D.values() if r.config["array"]["R"] == 64]
    if t64:
        S.append(f"**The 64x64 target shape was simulated in RTL** ({len(t64)} runs, 8 tiles each). FULL 64 x 128 x 64 fresh: A {cii(g('t64_fresh_k128', A2))}, B1_pf2_w2 {cii(g('t64_fresh_k128', 'B1_pf2_w2'))}, U {cii(g('t64_fresh_k128', U_))}. "
                 f"Independent SPLIT 32 x 128 x 64, staggered: A {cii(g('t64_split_k128_stag', A2))}, B1_pf2_w2 {cii(g('t64_split_k128_stag', 'B1_pf2_w2'))}, D_2c_pf2_par {cii(g('t64_split_k128_stag', 'D_2c_pf2_par'))}, "
                 f"U {cii(g('t64_split_k128_stag', U_))}; in phase U is at {cii(g('t64_split_k128', U_))} (converter).")
    st64 = M.storage(64, 64, 128, 2)
    S.append(f"**Target storage [ANALYTICAL].** Two operand contexts of a 64x64, KMAX = 128 engine hold {st64['payload_bytes'] / 1024:.0f} KiB of BF16 operands ({st64['stored_bytes'] / 1024:.0f} KiB as stored, 19 bits per element): "
             f"{pct(st64['share_of_l0'])} of the planned 256 KiB L0 [ASSUMPTION of the plan]. It fits; what does not fit the plan is the refill rate: a fresh FULL K = 128 stream consumes "
             f"{M.demand(64, 128, 64)['bytes'] / 191:.0f} operand bytes per cycle at the matrix interval against a planned DMA rate of {M.DMA_BYTES_PER_CYCLE} bytes per cycle (section 13).")
    if BR:
        S.append(f"**Two defects of the phase-5.1 engine control were found and fixed** (FULL-to-SPLIT changes after very small tiles; section 2). Baseline: {BR['phase5_2_1']['identical']} of {BR['phase5_2_1']['runs']} phase-5.2.1 runs reproduce "
                 f"byte for byte with the default feeder; {BR['phase5_1']['identical']} of {BR['phase5_1']['runs']} phase-5.1 summaries are identical and {BR['phase5_1']['cycle_counts_changed']} cycle counts changed.")
    S.append("**Not done, by instruction:** no banked L0 SRAM, no DMA, no change to the converter bank or the result FIFO, no operand-context lifetime optimisation, no K blocking. Phase 5.2.3 has not been started.")
    d.ul(S)
    X = dict(RT=RT, BR=BR, SY=SY, ST=ST, g=g, mat=mat, withp=withp, exact=exact, exact_cs=exact_cs, rows=rows, sel=sel)
    sections(d, D, PR, X)
    return d, rows


def selection(D, PR):
    """The 2 % criterion on the six primary workloads (M2, 16x16) and the simplest candidate that meets it, per aggregate bus."""
    out = {}
    for c in CANDS:
        if c == "U":
            continue
        ds, fs = {}, {}
        for wl in PRIMARY:
            r, u = get(D, wl, c), get(D, wl, "U")
            if r is None or u is None:
                continue
            ds[wl] = dist(r.ii, u.ii)
            p = pred_of(PR, r)
            cb = p["closed_form"]["steady"]["bandwidth_ceiling"] if p else None
            fs[wl] = dist(r.ii, max(u.ii, cb or 0))
        if len(ds) == len(PRIMARY):
            out[c] = dict(dist=ds, worst=max(ds.values()), worst_wl=max(ds, key=lambda x: ds[x]), feas=fs, worst_feas=max(fs.values()), ok=max(ds.values()) <= 0.02, agg=bus_of(c)[1] // 16, complexity=complexity(c))
    best = {}
    for agg in sorted({v["agg"] for v in out.values()}):
        ok = sorted([c for c, v in out.items() if v["agg"] == agg and v["ok"]], key=lambda c: out[c]["complexity"])
        near = sorted([c for c, v in out.items() if v["agg"] == agg and not v["ok"]], key=lambda c: (out[c]["worst"], out[c]["complexity"]))
        best[agg] = dict(ok=ok, near=near[:3])
    ref = best.get(2, dict(ok=[], near=[]))
    wide = best.get(4, dict(ok=[], near=[]))
    s = "**Selection (2 % of the unconstrained throughput on all six primary workloads, M2, 16x16).** "
    if ref["ok"]:
        s += f"At the reference aggregate bus (2C) the simplest candidate that meets it is **{ref['ok'][0]}**" + (f" (also: {', '.join(ref['ok'][1:4])})" if len(ref["ok"]) > 1 else "") + ". "
    else:
        n = ref["near"][0]
        s += (f"At the reference aggregate bus (2C) no candidate meets it; the closest is **{n}**, {sgn(out[n]['worst'])} on its worst workload ({WLNAME.get(out[n]['worst_wl'], out[n]['worst_wl'])}), "
              f"within 2 % on the other {sum(1 for v in out[n]['dist'].values() if v <= 0.02)} of {len(PRIMARY)}. ")
    if wide["ok"]:
        s += f"At 4C aggregate the simplest that meets it is **{wide['ok'][0]}**" + (f"; also {', '.join(wide['ok'][1:5])}" if len(wide["ok"]) > 1 else "") + ". "
    s += "Section 15 gives the table, the hardware each candidate needs, and the same test at 32x32 and 64x64."
    return dict(cands=out, best=best, sentence=s)


def ctable(d, D, PR, cands, wls, caption, mode="M2", extra=None):
    hd = ["Candidate", "Needs beyond A"] + [WLNAME.get(w, w) for w in wls]
    rws = []
    for c in cands:
        if all(get(D, w, c, mode) is None for w in wls):
            continue
        rws.append([c, tags(c)] + [("n/a" if get(D, w, c, mode) is None else f"{cii(get(D, w, c, mode))} ({get(D, w, c, mode).cycles:,})") for w in wls])
    d.table(hd, rws, caption + " Cell: initiation interval in cycles per tile (total cycles of the run).", "RTL_SIMULATED")


def sections(d, D, PR, X):
    g, mat, RT, BR, SY, ST, sel = X["g"], X["mat"], X["RT"], X["BR"], X["SY"], X["ST"], X["sel"]
    fr, sp, ss, pf_, sh, bp = PRIMARY
    grp = lambda *gs: [c for c in CANDS if CANDS[c]["group"] in gs]

    # ------------------------------------------------------------ 1
    d.h(2, "1. Candidates and how they are compared")
    d.p("Scope: the path from 'the operand is available' to 'the operand is in an operand context of the engine'. The source is ideal unless a run names a limit [ASSUMPTION]. Every run has two operand contexts per buffer (equal buffer capacity); "
        "candidates are compared at equal aggregate bus (ports x elements per beat) and, separately, at the width each one naturally wants. Widths are in units of C, the B row: at 16x16 1C = 16 elements = 32 bytes; "
        "at the 64x64 target 1C = 64 elements = 128 bytes and the reference bus 2C = 128 elements = KMAX.")
    rws = []
    for c, v in CANDS.items():
        bw, agg = bus_of(c)
        rws.append([c, v["group"], "-" if v["uncon"] else (1 if v["topo"] == 0 else 2), "-" if v["uncon"] else ("KMAX" if v["kmaxbus"] else f"{v['bwc']}C"), "-" if v["uncon"] else f"{agg // 16}C",
                    "-" if v["uncon"] else v["pf"], "-" if v["uncon"] else v["bwr"], "-" if v["uncon"] else max(0, v["pf"] - v["bwr"]), ORDER[v["ord"]], ARB[v["pol"]], tags(c), v["desc"]])
    d.table(["Candidate", "Group", "Ports", "Bus per port", "Aggregate bus", "B rows per beat", "B rows written per cycle", "B rows staged", "Order", "Arbitration between partitions", "Needs beyond A", "Description"], rws,
            "The candidates (`CANDS` in `tb/p522.py`). 'Needs beyond A' separates packing inside the existing bus, packing that needs a wider bus, and packing that needs more write bandwidth in the buffer.")
    d.p("Three things are kept apart for B packing, as the review asked. **On the bus**: how many B rows a beat carries (PF). **In the buffer**: how many B rows can be written per cycle (BWR); this needs the buffer split into BWR banks by k mod BWR, "
        "each with its own write data path. **In between**: if PF > BWR, a staging register holds PF - BWR rows and the unit takes no further B beat until they are written. A beat of PF rows on the bus is therefore *not* assumed to be PF rows in the buffer; "
        "the `_w1` candidates measure exactly that case. An A row is written through its own path (one segment of AW elements of one row per cycle) and is not affected by B staging.")
    d.table(["Workload", "Array", "Tiles", "Purpose"], [[k, f"{w['R']}x{w['C']}", len(M.jobs_of(w["spec"])), w["why"]] for k, w in WL.items()],
            "Workloads. The first four are the phase-5.2.1 workloads with the same specification and seeds. Primary workloads (all candidates): " + ", ".join(PRIMARY) + ".")

    # ------------------------------------------------------------ 2
    d.h(2, "2. RTL, bench and baseline")
    d.ul(["**Engine** (`rtl/mx/mx_stream.v`): only the operand buffer write side changed. The slice port became write ports: A in segments of AW elements of one row (`wa_*`), B in rows, NBW rows per buffer and cycle into banks by k (`wb_*`). "
          "Default parameters give the phase-5.1 write.",
          "**Feeder** (`rtl/mx/mx_feed.v`, new): physical ports with valid / ready, bus width BW, PF rows per B beat (fixed slot of C elements or dense), staging when PF > BWR, three topologies. With defaults it is wires.",
          "**Bench** (`tb/mx/tb_mxs.sv`): the sequencer sends beats; options for order, parallel requests, arbitration, source limits; the unconstrained reference writes whole blocks through the hierarchy. Added checks: no write into a context still read, "
          "B rows only through their bank, every handshake as expected, no tile accepted while rows of its B block are staged.",
          "**M0** (`rtl/mx/mx_engine.v`) is unchanged; the candidates apply to the streaming engine (M1, M2)."])
    if BR:
        b1, b2 = BR["phase5_2_1"], BR["phase5_1"]
        d.p(f"**Baseline reproduction** [RTL_SIMULATED]. Default feeder against phase 5.2.1: {b1['identical']} of {b1['runs']} runs identical in `summary.json`, `operand_transactions.csv.gz` and `cycle_counters.csv.gz`. "
            f"Current RTL against the phase-5.1 benchmark matrix: {b2['identical']} of {b2['runs']} summaries identical, all pass = {b2['all_pass']}, cycle counts changed in {b2['cycle_counts_changed']} runs. "
            + ("The differing fields: " + "; ".join(f"`{x['run']}` {MODE[x['configuration']]} `{f['field']}` {f['phase5_1']:.6g} -> {f['now']:.6g}" for x in b2["different"] for f in x["fields"]) + "." if b2["different"] else ""))
    eq = []
    for wl, (e, i) in dict(fresh_k64=("fresh_k64", "tiles_16x16_k64_n8_fresh"), split_k32=("independent_split", "mode_split_indep_k32_fresh"), prefill=("llm_prefill", "llm_prefill_16x16"), backpressure=("backpressure", "bw_backpressure_p8")).items():
        ref = {c: json.load(open(os.path.join(ROOT, "results", "phase5_2_1", "workloads", e, i, c, "summary.json")))["elapsed_cycles"] for c in P1.CFGS}
        eq.append([wl, i, f"{ref['baseline']:,}", f"{ref['compute_drain_overlap']:,}", f"{g(wl, 'A_row', 'M1').cycles:,}", f"{ref['full_streaming']:,}", f"{g(wl, 'A_row').cycles:,}",
                   "equal" if (ref["compute_drain_overlap"], ref["full_streaming"]) == (g(wl, "A_row", "M1").cycles, g(wl, "A_row").cycles) else "DIFFERENT"])
    d.table(["Workload", "Phase-5.2.1 id", "M0 (5.2.1)", "M1 (5.2.1, KMAX 1024)", "M1 (now, KMAX 128)", "M2 (5.2.1, KMAX 1024)", "M2 (now, KMAX 128)", ""], eq,
            "Step 1: the four phase-5.2.1 workloads on the default feeder (candidate A_row), total cycles.", "RTL_SIMULATED")
    d.p("**Two corrections of the phase-5.1 engine control.** Both were found by this phase's tests (a packed-feeder run on the irregular workload tripped the 'write into a context in use' check); both fail on the phase-5.1 RTL in its default "
        "configuration and are reproduced by the `tiny_then_split` workload. (1) *Row chain at a mode change*: the tail of a finished job's element stream is still in the row chain below its last row when the job is drained (m + n <= R). "
        "After FULL to SPLIT those stages were read with partition 1's row numbering: rows were marked owned that no job drains, so partition 1 waited forever, and the lower half's A context was reported in use. The mode change now empties the row chain. "
        "(2) *Lower-half A context in FULL mode*: while a FULL job's stream was in the upper rows and had left the head (k < R / 2) the lower half was reported free; a SPLIT tile could be loaded over rows not yet read and the FULL tile's results were wrong. "
        "The lower half is now in use while a job with rows there is above it. Both are engine control, outside the buffer write side this phase was allowed to change; they are corrections of defects with a reproducer, not a redesign, "
        "and they are flagged here for the review.")
    d.table(["Stage", "What", "Runs", "Pass", "Consistent raw data"], [[s_, B.STAGES[s_], ST[s_]["runs"], ST[s_]["passed"], ST[s_]["consistent"]] for s_ in B.STAGES if ST[s_]],
            "Stages in the order they were simulated and committed (`stages/<stage>.json`).", "RTL_SIMULATED")

    # ------------------------------------------------------------ 3
    d.h(2, "3. Analytical derivations")
    d.p("Symbols: tile m x k x n on an R x C array, KMAX the longest K; BW elements per beat, AW = min(BW, KMAX); PF B rows per beat at most, BWR B rows written per cycle; P the active partitions. One *round* = one tile of every active partition. [ANALYTICAL]")
    d.ul(["**Beats.** A: `m * ceil(k / AW)`. B: `ceil(k / rb)` with `rb = min(PF, floor(BW / slot))`, slot = C (fixed) or n (dense), rounded down to a multiple of BWR.",
          "**Buffer write time of B.** A beat of r rows occupies its staging unit `ceil(r / BWR)` cycles: `tb = sum over beats`. With BWR = PF, tb = beats; with BWR = 1, tb = k whatever PF is.",
          "**Matrix.** `k + n - 1`: the next wavefront may enter a row in the cycle the row is drained (phase 5.1).",
          "**Converter capacity.** One row per cycle through one bank: at least `sum of m over the partitions` cycles per round. What a collision adds beyond capacity is not in the closed form; it is measured with U (section 9).",
          "**Operand context.** A context is rewritten only after the tile that read it: the A context `m + k` cycles after that tile's first product, the B context `k + C`. With c contexts: "
          "`c * interval >= turnaround + 1`. Serial order (A, then B): `turnaround = max(rA + ta + tb, rB + tb)`. Parallel requests on one port: `max(rA + ta, rB + tb, min(rA, rB) + ta + B port cycles)`. Parallel on separate ports: `max(rA + ta, rB + tb)`.",
          "**Load port.** Port cycles per round on the busiest port. Shared: `P * (A beats + B port cycles)`; B port cycles = tb if the port holds a beat against the staging register, B beats if it does not. "
          "A port + B port: `max(P * A beats, P * tb)`. Per partition (SPLIT): `A beats + B port cycles` of one partition; (FULL): port 0 carries the upper half's A rows and all B rows, port 1 the lower half's A rows.",
          "**Buffer write.** `sum of tb` over the partitions that share a staging unit (one unit for shared and A / B feeders, one per partition for D).",
          "**Operand source.** `bytes per round / source bytes per cycle`.",
          "**Bandwidth ceiling.** The same bytes perfectly packed onto the same ports: `(ceil(m k / BW) + ceil(k n / BW)) * P / ports`, never below the matrix interval. It tells whether a candidate is limited by the bandwidth it was given or by how it uses it.",
          "**Interval** = the largest term. The closed forms describe a steady round, not a schedule: who waits for whom (order of grants, phase of the partitions) is only in the cycle model. Mostly the RTL is at or above the closed form; "
          "where a held port still lets the other partition's beats through it is slightly below. Section 14 counts both."])
    ex = []
    for wl in (fr, sp, pf_):
        for c in ("A_row", "A_2c", "B1_pf2_w2", "B1_pf2_w1", "B12_pf2_w1", "C_2c_pf2_par", "D_2c_pf2_par"):
            r = g(wl, c); p = pred_of(PR, r); cf = p["closed_form"]["steady"]; T = cf["terms"]
            cl = p["closed_form"]["classes"][0]
            feed, fo = B.feed_of(c, 16, 128)
            bc = M.beat_counts(cl["m"], cl["k"], cl["n"], 16, 128, {k: v for k, v in feed.items() if k != "UNCON"}, cl["la"], cl["lb"])
            ex.append([WLNAME[wl], c, bc["a_beats"], bc["b_beats"], bc["tb"], f1(T["matrix"], 0), f1(T.get("operand_context")), f1(T.get("load_port"), 0), f1(T.get("buffer_write"), 0) if "buffer_write" in T else "-",
                       f1(cf["bandwidth_ceiling"]), f"{f1(cf['interval'])} ({cf['limiter'].replace('_', ' ')})", f1((lambda cs: (cs[-1] - cs[0]) / (len(cs) - 1))([c_ for c_, t_ in zip(p["cycle_model"]["compute_starts"], r.tiles) if t_["partition_id"] == 0])), cii(r)])
    d.table(["Workload", "Candidate", "A beats per tile", "B beats per tile", "B write cycles tb", "Matrix", "Operand context", "Load port", "Buffer write", "Bandwidth ceiling", "Closed-form interval (binding term)",
             "Cycle model, partition 0", "RTL"], ex, "The terms for the steady tile class of three workloads (prefill: a tile inside a weight group, which loads A only). "
            "Where the RTL differs from the closed form the difference is a scheduling or converter effect; sections 9, 10 and 14 name it.", "ANALYTICAL / CYCLE_SIMULATED / RTL_SIMULATED")
    d.raw(CALC_HTML, "*(The HTML report has an interactive calculator for these terms.)*")

    # ------------------------------------------------------------ 4
    d.h(2, "4. Step 2: the existing feeder on a physical bus")
    busc = ["A_1c", "A_2c", "A_4c", "A_8c", "A_row"]
    ctable(d, D, PR, busc, PRIMARY, "Candidate A at bus widths of 1, 2, 4, 8 B rows and with one beat per row (the phase-5.2.1 baseline), M2.")
    rws = []
    for c in busc:
        r = g(fr, c); r2 = g(sp, c)
        bw = bus_of(c)[0]
        rws.append([c, bw, 2 * bw, math.ceil(64 / bw), math.ceil(32 / bw), pct(r.feeder["ports"][0]["fill"]), pct(r.feeder["ports"][0]["occupancy_of_elapsed"]), f1(r.feeder["useful_bytes_per_cycle"]), f1(r.feeder["physical_bytes_per_cycle"]),
                    pct(r2.feeder["ports"][0]["fill"]), pct(r2.feeder["ports"][0]["occupancy_of_elapsed"])])
    d.table(["Candidate", "Bus (elements)", "Bus (bytes)", "Beats per A row, K = 64", "Beats per A row, K = 32", "Fill, FULL K64", "Port busy, FULL K64", "Useful bytes per cycle, FULL K64", "Physical bytes per cycle, FULL K64",
             "Fill, SPLIT K32", "Port busy, SPLIT K32"], rws, "Multi-cycle A rows and what the bus carries. Fill = useful bytes / physical bytes of the accepted beats; port busy = beats / elapsed cycles.", "TRACE_DERIVED")
    ks = [("fresh_k16", 16), ("fresh_k32", 32), ("fresh_k61", 61), ("fresh_k64", 64), ("fresh_k128", 128)]
    d.fig("01_bus_k_sweep", lines_chart("Existing feeder: interval against K, one beat per row and on the 2C bus (FULL 16 x K x 16, fresh, M2)", [f"K = {k}" for _, k in ks],
                                        [("A_row (one beat per A row)", "m0", [g(w, "A_row").ii for w, _ in ks]), ("A_2c (bus of 32 elements)", "m1", [g(w, "A_2c").ii for w, _ in ks]),
                                         ("U (unconstrained)", "m2", [g(w, "U").ii for w, _ in ks])], "cycles per tile", xlabel="tile K"),
          "Interval of FULL fresh tiles against K for the existing feeder with one beat per row, on the reference bus, and without a feeder. Above K = 2C = 32 an A row no longer fits one beat.", "RTL_SIMULATED")
    d.p(f"Reading. With K up to two B rows (K <= 32 here, K <= 128 at the target) a row is one beat on the reference bus and A_2c equals the phase-5.2.1 baseline. Above that every A row costs ceil(K / 32) beats: at K = 64 the port term rises from "
        f"M + K = 80 to 2M + K = 96 and becomes binding ({cii(g(fr, 'A_2c'))} against {cii(g(fr, 'A_row'))}); at K = 128 it is {cii(g('fresh_k128', 'A_2c'))} against {cii(g('fresh_k128', 'A_row'))}. "
        "At 16x16 the K = 64 workload therefore stands for 'K larger than the bus', which the target does not have (KMAX = bus); the workload with the target's proportion is FULL K = 32. Both are kept in every table. "
        f"A bus of one B row (A_1c) is worse everywhere ({cii(g(sp, 'A_1c'))} on independent SPLIT K = 32, two beats per A row); a bus wider than the row buys nothing for A ({cii(g(sp, 'A_4c'))}, {cii(g(sp, 'A_8c'))}) because a B row still takes a whole beat.")

    # ------------------------------------------------------------ 5
    d.h(2, "5. Step 3: B1, B rows packed into a beat")
    b1 = grp("B1")
    ctable(d, D, PR, ["A_2c", "B1_pf2_w2", "B1_pf2_w1", "B1_dense_w1", "A_4c", "B1_pf4_w4", "B1_pf4_w2", "B1_pf4_w1", "A_8c", "B1_pf8_w8", "B1_pf8_w1"], PRIMARY,
           "B1 against A at the same bus width (scheduler unchanged: A rows, then B beats; partitions alternate per tile), M2.")
    rws = []
    for c in b1:
        ref = {2: "A_2c", 4: "A_4c", 8: "A_8c"}[CANDS[c]["bwc"]]
        v = CANDS[c]
        r = g(sp, c)
        rws.append([c, f"{v['bwc']}C", "inside the 2C bus" if v["bwc"] <= 2 else f"needs a {v['bwc']}C bus", f"x{v['bwr']}" + (" (banks)" if v["bwr"] > 1 else " (as A)"), max(0, v["pf"] - v["bwr"]),
                    ratio(g(fr, ref).cycles, g(fr, c).cycles), ratio(g(sp, ref).cycles, g(sp, c).cycles), ratio(g(ss, ref).cycles, g(ss, c).cycles), ratio(g(sh, ref).cycles, g(sh, c).cycles),
                    pct(r.feeder["ports"][0]["fill"]), f"{sum(r.feeder['staging_busy_cycles']):,}", f"{sum(r.feeder['wait_feeder_cycles']) + sum(r.feeder['wait_landing_cycles']):,}"])
    d.table(["Candidate", "Bus", "Bus class", "Buffer write bandwidth", "Rows staged", "Speedup over A at the same bus, FULL K64", "SPLIT in phase", "SPLIT staggered", "SPLIT shared", "Fill, SPLIT", "Staging busy cycles, SPLIT", "Cycles waiting for the feeder, SPLIT"],
            rws, "What each B1 candidate needs and what it returns: total-cycle ratio against candidate A at the same bus width. The gain of a packed beat is credited to packing only at equal bus width; a wider bus alone gives A nothing (section 4).",
            "RTL_SIMULATED")
    pfx = [1, 2, 4, 8]
    banked = [g(ss, "A_2c").ii, g(ss, "B1_pf2_w2").ii, g(ss, "B1_pf4_w4").ii, g(ss, "B1_pf8_w8").ii]
    staged = [g(ss, "A_2c").ii, g(ss, "B1_pf2_w1").ii, g(ss, "B1_pf4_w1").ii, g(ss, "B1_pf8_w1").ii]
    fb = [g(fr, "A_2c").ii, g(fr, "B1_pf2_w2").ii, g(fr, "B1_pf4_w4").ii, g(fr, "B1_pf8_w8").ii]
    fs = [g(fr, "A_2c").ii, g(fr, "B1_pf2_w1").ii, g(fr, "B1_pf4_w1").ii, g(fr, "B1_pf8_w1").ii]
    xl = [f"PF = {x}" + ("" if x <= 2 else f" ({x}C bus)") for x in pfx]
    d.fig("02_packing_factor_split", lines_chart("B1 on independent SPLIT 8 x 32 x 16 (staggered): interval against the packing factor (M2)", xl,
                                                 [("buffer written PF rows per cycle (PF banks)", "m2", banked), ("buffer written 1 row per cycle (PF - 1 rows staged)", "m1", staged)],
                                                 "cycles per tile", refs=[(mat(sp), "matrix")], xlabel="B rows per beat (bus 2C up to PF = 2, PF x C above)"),
          "Independent SPLIT: packing factors 1, 2, 4, 8 with and without the write bandwidth to match. PF = 4 and 8 need a bus of 4C and 8C.", "RTL_SIMULATED")
    d.fig("03_packing_factor_full", lines_chart("B1 on FULL 16 x 64 x 16: interval against the packing factor (M2)", xl,
                                                [("buffer written PF rows per cycle (PF banks)", "m2", fb), ("buffer written 1 row per cycle (PF - 1 rows staged)", "m1", fs)],
                                                "cycles per tile", refs=[(mat(fr), "matrix")], xlabel="B rows per beat (bus 2C up to PF = 2, PF x C above)"),
          "FULL K = 64: the same. At PF >= 4 the wider bus also carries an A row in one beat instead of two, which is why the staged curve drops there.", "RTL_SIMULATED")
    d.p(f"Reading. (a) *Inside the existing bus, PF = 2 with two banks* (B1_pf2_w2): the B load halves. FULL K = 64 reaches the matrix interval ({cii(g(fr, 'B1_pf2_w2'))}); independent SPLIT K = 32 is at {cii(g(sp, 'B1_pf2_w2'))}, one cycle above the matrix "
        f"interval because the shared port needs 2 x (8 + 16) = 48 beats per round. (b) *The same beat with one row written per cycle* (B1_pf2_w1): the second row is staged and the port is held meanwhile, so the port carries no more per round than before: "
        f"{cii(g(fr, 'B1_pf2_w1'))} and {cii(g(sp, 'B1_pf2_w1'))}. Higher packing factors with one row per cycle shorten the SPLIT interval only through the A beats of the other partition that slip in between "
        f"({cii(g(sp, 'B1_pf4_w1'))} at PF = 4, {cii(g(sp, 'B1_pf8_w1'))} at PF = 8), never to the matrix interval. (c) *Wider bus and more banks* (PF = 4 with 4 banks, PF = 8 with 8): the matrix interval in every workload, "
        f"at the price of a 4C or 8C bus and that many write paths into the buffer. (d) *Dense packing* does nothing for tiles with N = C ({cii(g(sp, 'B1_dense_w1'))}); for N < C it puts more rows into a beat but the one-row-per-cycle write still bounds it "
        f"(M > N workload: {cii(g('fresh_m16_n8', 'B1_dense_w1'))} against {cii(g('fresh_m16_n8', 'A_2c'))} for A and {cii(g('fresh_m16_n8', 'B1_pf2_w2'))} for PF = 2 with two banks).")

    # ------------------------------------------------------------ 6
    d.h(2, "6. Step 4: B2, scheduling on the unpacked port")
    ctable(d, D, PR, ["A_2c"] + grp("B2"), PRIMARY + ["split_unequal", "split_late"], "B2 variants against A on the reference bus, M2.")
    d.p(f"Reading. None of the variants changes how many beats a round needs, and where the port is the limit that is all that counts: independent SPLIT stays at {cii(g(sp, 'A_2c'))}, FULL K = 64 on the 2C bus at {cii(g(fr, 'A_2c'))}. "
        f"What scheduling can change: (a) the weight-group boundary of prefill, where requesting B while waiting for the A context hides the weight reload ({g(pf_, 'A_2c').cycles:,} to {g(pf_, 'B2_par').cycles:,} cycles); "
        f"(b) the phase of the partitions and with it the converter: on shared-weight SPLIT, per-beat and longest-wait arbitration bring the partitions into phase and cost throughput ({cii(g(sh, 'A_2c'))} to {cii(g(sh, 'B2_rrs'))}); "
        f"(c) fairness between unequal partitions (section 11). Scheduling is therefore measured as worth having with packing (section 7), not instead of it.")

    # ------------------------------------------------------------ 7
    d.h(2, "7. Step 5: B1 + B2")
    ctable(d, D, PR, ["A_2c", "B1_pf2_w2", "B12_pf2_w2", "B1_pf2_w1", "B12_pf2_w1", "B12_pf2_w1_old", "B1_pf4_w4", "B12_pf4_w4", "B1_pf4_w1", "B12_pf4_w1", "B1_pf8_w1", "B12_pf8_w1"], PRIMARY,
           "Packing with and without the scheduling changes (parallel A / B requests; the port is not held against a busy staging register), M2.")
    rws = []
    for a, b in (("B1_pf2_w2", "B12_pf2_w2"), ("B1_pf2_w1", "B12_pf2_w1"), ("B1_pf4_w4", "B12_pf4_w4"), ("B1_pf4_w1", "B12_pf4_w1"), ("B1_pf8_w1", "B12_pf8_w1")):
        rws.append([f"{a} -> {b}"] + [ratio(g(w, a).cycles, g(w, b).cycles) for w in PRIMARY])
    d.table(["Packing alone -> with scheduling"] + [WLNAME[w] for w in PRIMARY], rws, "What scheduling adds on top of each packing variant: total-cycle ratio (above 1 = scheduling helps).", "RTL_SIMULATED")
    d.p(f"Reading. With banked writes (BWR = PF) there is no staging and nothing for the scheduler to fill: B12_pf2_w2 equals B1_pf2_w2. With a staging register the scheduler matters. In FULL mode the A beats go out while the second B row waits, "
        f"the load takes max(K, M + K / 2) instead of M + K cycles, and FULL K = 64 reaches the matrix interval with one row written per cycle ({cii(g(fr, 'B1_pf2_w1'))} to {cii(g(fr, 'B12_pf2_w1'))}). "
        f"In independent SPLIT both partitions' B rows go through the one staging path at one row per cycle, 2 x 32 = 64 cycles per round whatever the port does: the buffer write term binds. "
        f"With per-tile arbitration one partition gets the path first every round ({cii(g(sp, 'B12_pf2_w1'))}); longest-wait-first shares it ({cii(g(sp, 'B12_pf2_w1_old'))}). "
        f"On shared-weight SPLIT the parallel order even costs throughput ({ratio(g(sh, 'B1_pf2_w1').cycles, g(sh, 'B12_pf2_w1').cycles)}): both partitions become ready together and collide at the converter bank ({cii(g(sh, 'B12_pf2_w1'))}). "
        "So the staged variant is a FULL-mode solution only; independent SPLIT needs either two rows per cycle into a buffer or a write path per partition.")

    # ------------------------------------------------------------ 8
    d.h(2, "8. Step 6: separate A / B feeders (C), partition-local feeders (D), unconstrained (U)")
    d.p(f"The simpler candidates leave two things open, which is why C and D were run: at the reference aggregate bus the best of them is {sgn(sel['cands']['B1_pf2_w2']['worst'])} from the unconstrained reference on its worst workload, "
        "and independent SPLIT with a staging register does not reach the matrix interval at all. U is needed in any case as the ceiling.")
    ctable(d, D, PR, ["A_2c", "B1_pf2_w2", "B12_pf2_w1", "C_1c", "C_1c_par", "D_1c", "D_1c_par", "U"], PRIMARY, "Equal aggregate bus of 2C: one port of 2C against two ports of 1C, M2.")
    ctable(d, D, PR, ["A_4c", "B1_pf4_w4", "B1_pf4_w2", "B12_pf4_w1", "C_2c_par", "C_2c_pf2_par", "D_2c_par", "D_2c_pf2_par", "D_2c_pf2_w1_par", "U"], PRIMARY,
           "Equal aggregate bus of 4C: one port of 4C against two ports of 2C (the natural width of C and D: each port as wide as the existing one), M2.")
    d.p(f"Reading. *C at 2C aggregate*: two ports of one B row each. With the existing order (A, then B) nothing overlaps and the narrower A port doubles the A beats ({cii(g(fr, 'C_1c'))} on FULL K = 64); with parallel requests A and B load at the same time "
        f"and FULL K = 64 reaches the matrix interval ({cii(g(fr, 'C_1c_par'))}), but independent SPLIT is bound by the B port, 2 x 32 unpacked rows per round ({cii(g(ss, 'C_1c_par'))}). "
        f"*C at 4C with packing* (C_2c_pf2_par) is at the matrix interval in FULL and in SPLIT ({cii(g(fr, 'C_2c_pf2_par'))}, {cii(g(ss, 'C_2c_pf2_par'))}). "
        f"*D at 2C aggregate*: a 1C port per partition removes the factor P ({cii(g(ss, 'D_1c'))} on staggered SPLIT) but in FULL mode one partition-local port carries the upper half's A rows in two beats each plus all B rows "
        f"({cii(g(fr, 'D_1c_par'))}). *D at 4C* (D_2c_par) reaches {cii(g(fr, 'D_2c_par'))} in FULL without packing and the matrix interval with it ({cii(g(fr, 'D_2c_pf2_par'))}). "
        "The gains of C and D at 4C are partly bandwidth: the fair comparison is against B1_pf4 at the same 4C, which reaches the same intervals with one port.")

    # ------------------------------------------------------------ 9
    d.h(2, "9. Converter contention and what limits each run")
    rws = []
    for wl in (sp, ss, sh, "split_weight_k32", "prefill_split", "split_k128", "s32_split_k64", "s32_split_k64_stag", "t64_split_k128", "t64_split_k128_stag"):
        u = g(wl, "U")
        if u is None:
            continue
        rws.append([wl, WL[wl]["why"], f1(mat(wl), 0), cii(u), sgn(dist(u.ii, mat(wl))), f"{u.feeder['converter_contention_cycles']:,}", f"{sum(u.s['matrix']['frozen_by_row_conflict_cycles']):,}", limiter(u, D, PR)])
    d.table(["Workload", "", "Matrix interval", "Unconstrained interval (U)", "U above matrix", "Cycles both partitions ask for the converters", "Cycles a wavefront is frozen (row conflict)", "U is limited by"], rws,
            "The non-feeder ceiling of every SPLIT workload: the unconstrained feeder in phase and staggered.", "RTL_SIMULATED")
    d.p(f"Mechanism (unchanged from phase 5.1 / 5.2.1; nothing in the converter bank was modified). The two partitions drain through one converter bank, one row per cycle. When both start a tile in the same cycle their rows become final in the same cycles; "
        f"the bank alternates, each partition's drain takes twice as long, its last rows are still owned when the next wavefront reaches them, and the wavefront is frozen. With unconstrained delivery independent SPLIT K = 32 runs at {cii(g(sp, 'U'))} in phase "
        f"and at {cii(g(ss, 'U'))} when partition 1 starts 24 cycles later: the stagger removes the collision completely. A feeder that shares a port between the partitions staggers them by construction (one loads after the other), "
        "which is why some shared-port candidates are *faster* than U on the in-phase workload; a feeder with a port per partition, or one fast enough to finish both loads together, runs into the bank. "
        "The interval a workload can reach is therefore reported under both conditions, and a candidate is compared with U under the same condition.")
    lim_rows = []
    for c in CANDS:
        lim_rows.append([c] + [limiter(g(w, c), D, PR) if g(w, c) else "n/a" for w in PRIMARY])
    d.table(["Candidate"] + [WLNAME[w] for w in PRIMARY], lim_rows,
            "What sets the interval of each run (M2). matrix = K + N - 1; converter = the partitions' drains collide; operand context = context turnaround with this feeder's load length; "
            "feeder = slower than the other three allow, by the load port, the buffer write path or the source; result path = the throttled sink.", "TRACE_DERIVED")
    rws = []
    for wl in (fr, sp, ss, sh):
        for c in ("A_2c", "B1_pf2_w2", "B12_pf2_w1", "C_2c_pf2_par", "D_2c_pf2_par", "U"):
            r = g(wl, c); T = pred_of(PR, r)["closed_form"]["steady"]["terms"]; u = g(wl, "U")
            rws.append([WLNAME[wl], c, f1(T["matrix"], 0), cii(u), f1(T.get("operand_context")), f1(T.get("load_port"), 0) if "load_port" in T else "-", f1(T.get("buffer_write"), 0) if "buffer_write" in T else "-", cii(r), limiter(r, D, PR)])
    d.table(["Workload", "Candidate", "Matrix-limited interval", "Converter-limited interval (U, same condition)", "Operand-context-limited interval", "Feeder: load port", "Feeder: buffer write", "RTL interval", "Limited by"], rws,
            "The four kinds of limit side by side for the candidates of interest. Matrix, operand context and feeder terms are closed forms [ANALYTICAL]; the converter-limited interval is the measured unconstrained run [RTL_SIMULATED].",
            "ANALYTICAL / RTL_SIMULATED")
    sections2(d, D, PR, X)


def sections2(d, D, PR, X):
    g, mat, RT, BR, SY, ST, sel = X["g"], X["mat"], X["RT"], X["BR"], X["SY"], X["ST"], X["sel"]
    fr, sp, ss, pf_, sh, bp = PRIMARY
    rows = X["rows"]
    rowof = {(r["workload"], r["candidate_key"], r["mode"]): r for r in rows}

    # ------------------------------------------------------------ 10
    d.h(2, "10. Per-workload analysis")
    d.p("For each primary workload: every candidate's interval and what limits it (figure), the counters behind it (table), one line per candidate of interest generated from those counters, the execution timeline of the existing feeder, "
        "the simplest effective candidate and the unconstrained reference on one cycle axis, and the exclusive primary states. The same runs are in the Perfetto traces (`traces/<workload>.json`).")
    for i, wl in enumerate(PRIMARY):
        u = g(wl, "U"); w = WL[wl]
        d.h(3, f"10.{i + 1} {WLNAME[wl]} (`{wl}`)")
        d.p(f"{w['why']}. Matrix interval {mat(wl):.0f} cycles; unconstrained delivery {cii(u)} ({u.cycles:,} cycles, utilization {pct(u.util)}, limited by: {limiter(u, D, PR)}); "
            f"existing feeder with one beat per row {cii(g(wl, 'A_row'))} ({g(wl, 'A_row').cycles:,} cycles), on the reference bus {cii(g(wl, 'A_2c'))} ({g(wl, 'A_2c').cycles:,} cycles, utilization {pct(g(wl, 'A_2c').util)}).")
        d.fig(f"1{i}_candidates_{wl}", cand_bars(D, PR, wl, list(CANDS), f"{WLNAME[wl]}: initiation interval of every candidate (M2) and what limits it"),
              f"`{wl}`: interval of the slower partition for every candidate, grouped A, B1, B2, B1 + B2, C, D, U. The colour is the limiter (section 9).", "RTL_SIMULATED / TRACE_DERIVED")
        rws = []
        for c in CANDS:
            r = g(wl, c)
            if r is None:
                continue
            x = rowof[(wl, c, "M2")]; f = r.feeder
            rws.append([c, cii(r), f"{r.cycles:,}", pct(r.util), sgn(x["distance_to_unconstrained"]), sgn(x["distance_to_feasible_ceiling"]), x["limiter"],
                        " / ".join(pct(q["occupancy_of_elapsed"], 0) for q in f["ports"]) or "-", pct(x["fill"], 0) if x["fill"] else "-", f"{f['wait_port_cycles'][0]:,} / {f['wait_port_cycles'][1]:,}",
                        f"{x['wait_feeder_cycles']:,}", f"{f['converter_contention_cycles']:,}", f"{x['frozen_cycles']:,}", f1(x["fifo_mean"], 2)])
        d.table(["Candidate", "Interval", "Total cycles", "Useful MAC utilization", "Distance to U", "Distance to the feasible ceiling", "Limited by", "Port busy (port 0 / 1)", "Fill", "Cycles waiting for a port (p0 / p1)",
                 "Cycles waiting for the feeder write", "Converter contention cycles", "Array frozen cycles", "Result FIFO rows (mean)"], rws,
                f"`{wl}`, M2: all candidates. Distance = interval / reference interval - 1 (negative: faster than the reference under this condition). The feasible ceiling is the larger of U and the bandwidth ceiling of the candidate's own ports.",
                "RTL_SIMULATED / TRACE_DERIVED")
        d.ul([f"**{c}**, {cii(g(wl, c))}: {explain(g(wl, c), D, PR)}." for c in KEYC if g(wl, c) is not None])
        tl = [("A_2c", "A_2c: existing feeder, 2C bus"), ("B1_pf2_w2", "B1_pf2_w2: 2 B rows per beat, 2 banks"), ("B12_pf2_w1", "B12_pf2_w1: 2 rows per beat, 1 staged, parallel requests"),
              ("D_2c_pf2_par", "D_2c_pf2_par: a port per partition, packed"), ("U", "U: unconstrained")]
        runs = [g(wl, c) for c, _ in tl]
        win = (0, min(max(r.cycles for r in runs) + 2, 760))
        d.fig(f"2{i}_timeline_{wl}", timeline(runs, [l for _, l in tl], f"Timeline of {wl}: existing feeder, three candidates and the unconstrained reference (M2)", window=win, fifo=WL[wl]["opts"].get("sinkmode", 0) != 0),
              f"`{wl}`, cycles {win[0]} to {win[1]}" + ("" if win[1] > max(r.cycles for r in runs) else " (the start of the run; the whole run is in the trace file)") +
              ". Per run: operand loads (A upper half of the lane, B lower half), compute per tile, accumulator drain, useful MAC cells, beats on the ports, operand contexts in use" + (", result FIFO, frozen array." if "fresh_bp" == wl else "."),
              "TRACE_DERIVED")
        grp = [(lab.split(":")[0], [(f"partition {p}", r, p) for p in r.parts]) for (c, lab), r in zip(tl, runs)]
        d.fig(f"3{i}_states_{wl}", stall_bars(grp, f"Primary states of {wl} (M2): share of the simulated cycles, per partition"),
              f"`{wl}`: exclusive primary state of every cycle and partition (the 17 states of `stall_breakdown.csv` folded into 8 groups).", "RTL_SIMULATED")
    d.h(3, "10.7 Controls: no operand traffic, and one operand context")
    b0 = "backpressure"
    d.p(f"*Resident operands with a throttled sink* (the fourth phase-5.2.1 workload, `{b0}`): after the first tile nothing is loaded, so the feeder cannot matter. A_row {g(b0, 'A_row').cycles:,} cycles, "
        f"B12_pf2_w1 {g(b0, 'B12_pf2_w1').cycles:,}, U {g(b0, 'U').cycles:,} (phase 5.2.1: 2,914 in M1 and M2). The differences are the first tile's load.".replace("2,914", f"{g(b0, 'A_row', 'M1').cycles:,}"))
    rws = []
    for wl in PRIMARY:
        rws.append([WLNAME[wl]] + [f"{cii(g(wl, c, m))} ({g(wl, c, m).cycles:,}; {limiter(g(wl, c, m), D, PR)})" for c in ("A_2c", "B12_pf2_w1", "U") for m in ("M1", "M2")])
    d.table(["Workload", "A_2c, M1", "A_2c, M2", "B12_pf2_w1, M1", "B12_pf2_w1, M2", "U, M1", "U, M2"], rws,
            "One operand context (M1) against two (M2) for the existing feeder, a packed candidate and the unconstrained reference: interval (total cycles; limiter). With one context the next tile's operands can only be loaded after the previous tile has "
            "read them: even unconstrained delivery leaves the operand-context turnaround (m + k + 2 against k + n - 1).", "RTL_SIMULATED")

    # ------------------------------------------------------------ 11
    d.h(2, "11. Partition fairness and waiting time")
    fc = ["A_2c", "B1_pf2_w2", "B2_rrs", "B2_old", "B2_par_old", "B12_pf2_w1", "B12_pf2_w1_old", "D_2c_pf2_par", "U"]
    for wl in ("split_unequal", "split_late", sp):
        rws = []
        u = g(wl, "U")
        for c in fc:
            r = g(wl, c)
            if r is None:
                continue
            od = r.s["operand_delivery"]; f = r.feeder
            mw = [max([od[k]["wait_cycles_max"] for k in (f"p{p}_A", f"p{p}_B") if k in od] or [0]) for p in (0, 1)]
            sl = [None if (r.steady[p] is None or u.steady[p] is None) else r.steady[p] / u.steady[p] for p in (0, 1)]
            rws.append([c, f1(r.steady[0]), f1(r.steady[1]), "n/a" if None in sl else f"{sl[0]:.2f}x / {sl[1]:.2f}x", f"{f['wait_port_cycles'][0]:,} / {f['wait_port_cycles'][1]:,}", f"{mw[0]} / {mw[1]}",
                        f"{r.s['load_port']['operand_starved_cycles'][0]:,} / {r.s['load_port']['operand_starved_cycles'][1]:,}", f"{r.cycles:,}"])
        d.table(["Candidate", "Interval, partition 0", "Interval, partition 1", "Slowdown against U (p0 / p1)", "Cycles waiting for a port (p0 / p1)", "Longest wait of one beat (p0 / p1)", "Cycles without operands (p0 / p1)", "Total cycles"], rws,
                f"`{wl}`: {WL[wl]['why']}.", "RTL_SIMULATED / TRACE_DERIVED")
    un = "split_unequal"
    cs = [c for c in fc if g(un, c) is not None and c != "U"]
    d.fig("40_fairness_unequal", group_bars("Unequal partitions (8 x 32 x 16 against 4 x 64 x 8): slowdown of each partition against unconstrained delivery (M2)", cs,
                                            [("partition 0 (8 x 32 x 16)", "p0", [g(un, c).steady[0] / g(un, "U").steady[0] for c in cs]), ("partition 1 (4 x 64 x 8)", "p1", [g(un, c).steady[1] / g(un, "U").steady[1] for c in cs])],
                                            "interval / interval with U", nd=2, refs=[(1.0, "U")]),
          "Slowdown per partition on the unequal workload. Equal bars = the feeder slows both partitions by the same factor.", "RTL_SIMULATED")
    d.p(f"Reading. With per-tile arbitration (A, B1) the partitions take turns tile by tile, so both run at the round time of the port whatever their own tile needs: on `split_unequal` the small-K partition is held to the large-K partition's pace "
        f"({f1(g(un, 'A_2c').steady[0])} and {f1(g(un, 'A_2c').steady[1])} against {f1(g(un, 'U').steady[0])} and {f1(g(un, 'U').steady[1])} unconstrained). Per-beat and longest-wait arbitration let the lighter partition run ahead "
        f"({f1(g(un, 'B2_rrs').steady[0])} and {f1(g(un, 'B2_rrs').steady[1])}). On `split_late`, where partition 1 has a tile only every 60 cycles, every arbitration serves it without holding partition 0 back by more than its own beats. "
        f"The one unfair case is the staged candidate with per-tile arbitration on equal partitions ({cii(g(sp, 'B12_pf2_w1'))} on `split_k32`): one partition always reaches the staging path first; longest-wait-first removes the asymmetry "
        f"({cii(g(sp, 'B12_pf2_w1_old'))}). Partition-local feeders have no shared port and no fairness question.")

    # ------------------------------------------------------------ 12
    d.h(2, "12. Operand source limits and the bandwidth-feasible ceiling")
    d.p("Up to here the source always had the next beat [ASSUMPTION]. Two limits were added in the bench, both aggregate over all ports: a byte rate without burst or carry (after a beat of b useful bytes the source is silent for ceil(b / rate) cycles) "
        "and a start-up latency per operand block. They are not an SRAM model; they show how each candidate degrades when the source, not the feeder, is the limit.")

    def qsrc(wl, c, rate):
        """cycles per round the limiter itself needs for this candidate's beats: sum of ceil(beat bytes / rate)"""
        feed, _ = B.feed_of(c, 16, 128)
        tot = 0
        for cl in pred_of(PR, g(wl, c))["closed_form"]["classes"]:
            bc = M.beat_counts(cl["m"], cl["k"], cl["n"], 16, 128, feed, cl["la"], cl["lb"])
            aw = min(feed.get("BW", 128), 128)
            if cl["la"]:
                tot += cl["m"] * sum(math.ceil(2 * min(aw, cl["k"] - sg * aw) / rate) for sg in range(bc["a_segments"]))
            if cl["lb"]:
                rb = bc["rows_per_beat"]
                tot += sum(math.ceil(2 * cl["n"] * min(rb, cl["k"] - b0) / rate) for b0 in range(0, cl["k"], rb))
        return tot

    rws = []
    for wl in (fr, sp):
        for c in ("A_2c", "B12_pf2_w1", "C_2c_pf2_par", "D_2c_pf2_par"):
            a, b_, l_ = g(wl, c + "_srcmb48000"), g(wl, c + "_srcmb24000"), g(wl, c + "_srclat8")
            by = pred_of(PR, g(wl, c))["closed_form"]["steady"]["payload_bytes_per_round"]
            rws.append([WLNAME[wl], c, f"{by:,}", cii(g(wl, c)), cii(a), f1(by / 48, 1), qsrc(wl, c, 48), cii(b_), f1(by / 24, 1), qsrc(wl, c, 24), cii(l_), limiter(b_, D, PR)])
    d.table(["Workload", "Candidate", "Operand bytes per round", "Ideal source", "48 bytes per cycle", "bytes / rate", "sum of per-beat waits", "24 bytes per cycle", "bytes / rate", "sum of per-beat waits", "Start-up latency 8 cycles per block",
             "Limited by, at 24 bytes per cycle"], rws,
            "Intervals under source limits (RTL) next to two closed forms: bytes per round / rate (a source that could carry credit between beats) and the sum over the round's beats of ceil(beat bytes / rate) (this limiter).",
            "RTL_SIMULATED / ANALYTICAL")
    rates = [16, 24, 32, 48, 64, 96, 128, 192, 256]
    ser = []
    jobs = M.jobs_of(WL[sp]["spec"])
    for c, col in (("A_2c", "m0"), ("B12_pf2_w1", "m1"), ("C_2c_pf2_par", "m2"), ("D_2c_pf2_par", "acc")):
        feed, fo = B.feed_of(c, 16, 128)
        vals = []
        for rt in rates:
            r = M.simulate(jobs, 16, 16, KMAX=128, nc=2, feed=feed, opts=dict(fo, srcmb=rt * 1000))
            vals.append(sum(M.steady(r["intervals"][p]) for p in (0, 1)) / 2)
        ser.append((c, col, vals))
    by = pred_of(PR, g(sp, "A_2c"))["closed_form"]["steady"]["payload_bytes_per_round"]
    ser.append(("bytes per round / rate (a source with carry)", "ctrl", [max(by / rt, mat(sp)) for rt in rates]))
    d.fig("41_source_rate", lines_chart("Independent SPLIT K = 32: interval against the source's byte rate, four candidates (cycle model)", [f"{r}" for r in rates], ser, "cycles per tile (mean of the partitions)", refs=[(mat(sp), "matrix")],
                                        xlabel="source rate, useful bytes per cycle (aggregate)"),
          "Where each candidate saturates. The RTL runs at 24 and 48 bytes per cycle equal these values. Labels that would overlap are left out; every point has a tooltip.", "CYCLE_SIMULATED")
    d.p(f"Reading. Bytes are bytes: independent SPLIT K = 32 needs {by:,} operand bytes per round whatever the feeder, so no candidate can beat bytes / rate, and at the matrix interval of {mat(sp):.0f} cycles a feeder needs {by / mat(sp):.0f} useful bytes per cycle "
        f"from the source. Below that rate the candidates still differ, for a reason that belongs to this limiter: without carry a beat costs a whole number of silent cycles, so few full beats waste less than many half-empty ones. "
        f"At 24 bytes per cycle the packed candidates are at {cii(g(sp, 'B12_pf2_w1_srcmb24000'))} and the existing feeder at {cii(g(sp, 'A_2c_srcmb24000'))} (bytes / rate: {by / 24:.0f}); at 48 all are at {cii(g(sp, 'A_2c_srcmb48000'))} "
        f"(bytes / rate: {by / 48:.0f}). Above its own limit a candidate is flat: the existing feeder from {by / g(sp, 'A_2c').ii:.0f} bytes per cycle on, because the port binds. "
        "A start-up latency of 8 cycles per block is absorbed where the feeder has slack and costs up to the latency per tile where it has none. What a real L0 supplies per cycle, and whether it can carry credit, is phase 5.2.3.")
    rws = []
    for wl in PRIMARY:
        for c in ("A_2c", "B1_pf2_w2", "B12_pf2_w1", "C_1c_par", "D_1c_par", "C_2c_pf2_par", "D_2c_pf2_par"):
            x = rowof[(wl, c, "M2")]
            rws.append([WLNAME[wl], c, f"{x['aggregate_bus_elements'] * 2}", f1(x["bandwidth_ceiling_interval"]), f1(x["unconstrained_interval"]), f1(x["feasible_ceiling_interval"]), f1(x["interval_mean"]),
                        sgn(x["distance_to_unconstrained"]), sgn(x["distance_to_feasible_ceiling"])])
    d.table(["Workload", "Candidate", "Aggregate bus (bytes per cycle)", "Bandwidth ceiling of these ports", "Unconstrained (U)", "Feasible ceiling", "RTL interval (mean of the partitions)", "Distance to U", "Distance to the feasible ceiling"], rws,
            "Is a candidate short of the unconstrained reference because of the bandwidth it was given, or because of how it uses it? Bandwidth ceiling: the same bytes perfectly packed onto the same ports [ANALYTICAL]; "
            "feasible ceiling: the larger of that and U. A candidate at 0 % of the feasible ceiling uses its ports as well as any feeder with those ports could.", "ANALYTICAL / RTL_SIMULATED")

    # ------------------------------------------------------------ 13
    d.h(2, "13. Scale: 32x32 and 64x64 in RTL, and the target storage and bandwidth audit")
    d.h(3, "13.1 RTL at 32x32 and at the 64x64 target shape")
    rws = []
    for wl in ("s32_fresh_k64", "s32_split_k64", "s32_split_k64_stag", "s32_prefill", "t64_fresh_k128", "t64_split_k128", "t64_split_k128_stag"):
        for c in ("A_row", "A_2c", "B1_pf2_w2", "B12_pf2_w1", "C_2c_pf2_par", "D_2c_pf2_par", "U"):
            r = g(wl, c)
            if r is None:
                continue
            x = rowof[(wl, c, "M2")]
            rws.append([wl, x["array"], c, cii(r), f"{r.cycles:,}", pct(r.util), f1(mat(wl), 0), sgn(x["distance_to_unconstrained"]), x["limiter"], f"{x['predicted_cycles']:,}", "exact" if x["prediction_error_cycles"] == 0 else f"{x['prediction_error_cycles']:+d}"])
    d.table(["Workload", "Array", "Candidate", "Interval", "Total cycles", "Useful MAC utilization", "Matrix interval", "Distance to U", "Limited by", "Predicted cycles (cycle model)", "RTL - prediction"], rws,
            "The same candidates on a 32x32 array (KMAX 128, bus 2C = 64 elements) and on the 64x64 target shape (KMAX 128, bus 2C = 128 elements: one A row or two B rows per beat). 8 tiles per partition at 64x64.", "RTL_SIMULATED")
    t = "t64_split_k128_stag"
    d.p(f"Reading. The picture of 16x16 holds at both sizes, with one difference that matters for the selection: the packed shared feeder's one-beat excess over the matrix interval in independent SPLIT is a fixed number of cycles (R - C + 1 for M = R / 2, N = C), "
        f"so its relative size shrinks with the tile: {sgn(dist(g(ss, 'B1_pf2_w2').ii, g(ss, 'U').ii))} at 16x16 K = 32, {sgn(dist(g('s32_split_k64_stag', 'B1_pf2_w2').ii, g('s32_split_k64_stag', 'U').ii))} at 32x32 K = 64, "
        f"{sgn(dist(g(t, 'B1_pf2_w2').ii, g(t, 'U').ii))} at 64x64 K = 128 ({cii(g(t, 'B1_pf2_w2'))} against {cii(g(t, 'U'))}). At the target shape the existing feeder is at {cii(g(t, 'A_2c'))} in independent SPLIT "
        f"({ratio(g(t, 'A_2c').cycles, g(t, 'B1_pf2_w2').cycles)} more cycles than B1_pf2_w2) and at {cii(g('t64_fresh_k128', 'A_2c'))} in FULL ({cii(g('t64_fresh_k128', 'B1_pf2_w2'))} with packing, matrix {mat('t64_fresh_k128'):.0f}). "
        f"The converter collision of in-phase partitions is as large at the target as at 16x16: U {cii(g('t64_split_k128', 'U'))} in phase against {cii(g(t, 'U'))} staggered.")
    audit(d)
    sections3(d, D, PR, X)


def audit(d):
    d.h(3, "13.2 Target storage and bandwidth audit (64x64, KMAX = 128)")
    R_, C_, KM = 64, 64, 128
    d.p("Everything in this subsection is arithmetic on the RTL's structure and on the tile shapes [ANALYTICAL]; the planned L0 size (256 KiB), its read bandwidth (512 bytes per cycle) and the DMA rate (64 bytes per cycle) are "
        "quoted from `docs/38` D5 and `model/aixv2/hardware.py` [ASSUMPTION of the plan]. No operand-context lifetime optimisation and no K blocking is assumed.")
    cand = [("A_2c", dict()), ("B1_pf2_w2", dict(PF=2, BWR=2)), ("B1_pf2_w1", dict(PF=2, BWR=1)), ("B1_pf4_w4", dict(BW=256, PF=4, BWR=4)), ("C_2c_pf2", dict(NP=2, TOPO=1, PF=2, BWR=2)), ("D_2c_pf2", dict(NP=2, TOPO=2, PF=2, BWR=2)),
            ("D_2c_pf2_w1", dict(NP=2, TOPO=2, PF=2, BWR=1))]
    rws = []
    for n, f in cand:
        f = dict(dict(BW=128), **f)
        s = M.storage(R_, C_, KM, 2, f)
        rb = min(f.get("PF", 1), f["BW"] // C_)
        rws.append([n, s["ports"], f"{s['interface_bytes_per_port']} ({s['interface_bytes_per_port'] * 8:,} bits)", s["aggregate_interface_bytes"], f"{2 * min(128, f['BW'])}", f"{2 * C_ * rb}", pct(2 * C_ * rb / s["interface_bytes_per_port"], 0),
                    s["a_write_bytes_per_cycle"], s["b_write_bytes_per_cycle_per_buffer"], f"{s['a_write_data_wires']:,}", f"{s['b_write_data_wires_per_buffer']:,}", f"{s['staging_bits']:,}"])
    d.table(["Feeder", "Ports", "Physical interface per port, bytes", "Aggregate, bytes per cycle", "Useful bytes in an A beat (K = 128)", "Useful bytes in a B beat (N = 64)", "B beat fill", "A buffer write bandwidth, bytes per cycle",
             "B buffer write bandwidth, bytes per cycle per buffer", "A write data wires", "B write data wires per buffer", "Staging register bits"], rws,
            "Interface width, useful payload and operand buffer write bandwidth at the target. The planned L0 read bandwidth is 512 bytes per cycle: one 256-byte port uses half of it, two use all of it.", "ANALYTICAL")
    s = M.storage(R_, C_, KM, 2)
    s1 = M.storage(R_, C_, KM, 1)
    d.table(["Item", "Elements", "BF16 payload", "As stored (19 bits per element)", "Share of the planned L0 (256 KiB), payload"],
            [["A buffer, one context (64 rows x 128)", f"{s['a_elements_per_context']:,}", f"{2 * s['a_elements_per_context'] / 1024:.0f} KiB", f"{19 * s['a_elements_per_context'] / 8192:.1f} KiB", pct(2 * s["a_elements_per_context"] / M.L0_BYTES)],
             ["B buffer, one context (128 rows x 64), per buffer", f"{s['b_elements_per_context_per_buffer']:,}", f"{2 * s['b_elements_per_context_per_buffer'] / 1024:.0f} KiB", f"{19 * s['b_elements_per_context_per_buffer'] / 8192:.1f} KiB",
              pct(2 * s["b_elements_per_context_per_buffer"] / M.L0_BYTES)],
             ["One context of everything (A + B0 + B1)", f"{s['a_elements_per_context'] + 2 * s['b_elements_per_context_per_buffer']:,}", f"{s1['payload_bytes'] / 1024:.0f} KiB", f"{s1['stored_bytes'] / 1024:.1f} KiB", pct(s1["share_of_l0"])],
             ["Two contexts (as built for M2)", f"{2 * (s['a_elements_per_context'] + 2 * s['b_elements_per_context_per_buffer']):,}", f"{s['payload_bytes'] / 1024:.0f} KiB", f"{s['stored_bytes'] / 1024:.1f} KiB", pct(s["share_of_l0"])],
             ["Block exponent maxima, two contexts", f"{2 * (R_ + 2 * C_)} bytes", "-", f"{s['exponent_maxima_bits']:,} bits", "-"],
             ["Result of one 64 x 64 tile (binary32)", f"{R_ * C_:,}", f"{4 * R_ * C_ / 1024:.0f} KiB", "-", pct(4 * R_ * C_ / M.L0_BYTES)]],
            "Operand buffer storage of the streaming engine as built (`rtl/mx/mx_stream.v`). In FULL mode and in shared-weight SPLIT buffer B1 is not used; in independent SPLIT each partition uses half of the A rows and its own B buffer.", "ANALYTICAL")
    rws = []
    for k in (16, 32, 64, 96, 128):
        for name, sh_, full, m in (("FULL 64 x K x 64", False, True, 64), ("SPLIT independent 2 x (32 x K x 64)", False, False, 32), ("SPLIT shared weights 2 x (32 x K x 64)", True, False, 32)):
            dm = M.demand(m, k, 64, full, sh_)
            parts = [dict(m=m, k=k, n=64, full=full, la=True, lb=True, shared=False, part=0)] + ([] if full else [dict(m=m, k=k, n=64, full=False, la=True, lb=not sh_, shared=sh_, part=1)])
            ta = M.terms(parts, R_, C_, KM, 2, dict(BW=128), {})
            tb_ = M.terms(parts, R_, C_, KM, 2, dict(BW=128, PF=2, BWR=2), {})
            mt = k + 63
            used = 2 * (m * k + k * 64) * (1 if full else 2) if not sh_ else 2 * (2 * m * k + k * 64)
            rws.append([name, k, f"{dm['a_bytes']:,}", f"{dm['b_bytes']:,}", mt, f1(dm["bytes"] / mt), f"{dm['bytes'] / mt / 256:.2f}", f"{dm['bytes'] / mt / M.DMA_BYTES_PER_CYCLE:.1f}x",
                        f"{f1(ta['interval'])} ({ta['limiter'].replace('_', ' ')})", f"{f1(tb_['interval'])} ({tb_['limiter'].replace('_', ' ')})", f"{2 * used / 1024:.1f} KiB", pct(2 * used / M.L0_BYTES)])
    d.table(["Mode", "K", "A bytes per round", "B bytes per round", "Matrix interval", "Useful bytes per cycle at the matrix interval", "... as a share of one 256-byte port", "... against the planned DMA rate",
             "Existing feeder: closed-form interval (binding term)", "B1_pf2_w2: closed-form interval (binding term)", "Operands of two rounds held in the contexts", "... share of the planned L0"], rws,
            "K sweep up to KMAX at the target, fresh operands every tile: what a round needs, what the bus must carry at the matrix interval, and the closed-form interval of the existing feeder and of the packed shared feeder on the 2C bus.", "ANALYTICAL")
    need = M.demand(64, 128, 64)["bytes"] / 191
    d.ul([f"**Storage does not exceed the planned L0.** Two full contexts are {s['payload_bytes'] / 1024:.0f} KiB of payload ({pct(s['share_of_l0'])} of 256 KiB), {s['stored_bytes'] / 1024:.0f} KiB in the engine's 19-bit form. "
          "They are, however, *additional* to L0 as the RTL stands: the engine reads R + 2C = 192 different addresses per cycle (every row its own k, every column its own k), which a two-port-per-bank L0 cannot serve; "
          "the contexts are separate storage that L0 is copied into. Whether L0's INP / WGT regions can be organised to *be* the contexts is a phase-5.2.3 question; until then the 96 KiB (114 KiB stored) count on top of L0.",
          f"**What exceeds the plan is refill bandwidth, not capacity.** A fresh FULL K = 128 stream at the matrix interval consumes {need:.0f} useful bytes per cycle, {need / M.DMA_BYTES_PER_CYCLE:.1f}x the planned DMA rate of {M.DMA_BYTES_PER_CYCLE} bytes per cycle "
          "into L0. Any feeder that reaches the matrix interval with fresh operands empties L0 faster than the planned DMA refills it; sustained fresh streaming needs operands that are already in L0 (weights resident, activations produced locally) "
          "or a faster refill. This is input to phases 5.2.3 and 5.2.4, not something a feeder can fix.",
          f"**The bus is just wide enough, if B is packed.** At the matrix interval one {s['interface_bytes_per_port']}-byte port would have to carry {M.demand(64, 128, 64)['bytes'] / 191 / s['interface_bytes_per_port']:.0%} of its capacity for FULL K = 128 "
          f"and {M.demand(32, 128, 64, False)['bytes'] / 191 / s['interface_bytes_per_port']:.0%} for independent SPLIT K = 128 (table, column 7). Above 100 % no single port of that width reaches the matrix interval however the bytes are packed: "
          "that is the one-cycle excess of the packed shared feeder in independent SPLIT. An unpacked B beat fills half of the bus, and that half is what the existing feeder lacks.".replace("%", " %"),
          f"**Buffer write bandwidth is the real cost of packing.** Two B rows per cycle into a buffer are {M.storage(R_, C_, KM, 2, dict(BW=128, PF=2, BWR=2))['b_write_data_wires_per_buffer']:,} data wires and two bank write enables per buffer "
          f"instead of {s['b_write_data_wires_per_buffer']:,} and one; without them a staging register of {M.storage(R_, C_, KM, 2, dict(BW=128, PF=2, BWR=1))['staging_bits']:,} bits per unit is needed and independent SPLIT stays buffer-write bound (section 7).",
          "**Small K.** Below K = C the matrix interval is dominated by N and the A rows (M beats) become the larger part of a load; the closed forms in the table show where the existing feeder stops being the limit by itself."])


def sections3(d, D, PR, X):
    g, mat, RT, BR, SY, ST, sel = X["g"], X["mat"], X["RT"], X["BR"], X["SY"], X["ST"], X["sel"]
    fr, sp, ss, pf_, sh, bp = PRIMARY
    rows = X["rows"]
    rowof = {(r["workload"], r["candidate_key"], r["mode"]): r for r in rows}

    # ------------------------------------------------------------ 14
    d.h(2, "14. Model against RTL")
    withp, exact, exact_cs = X["withp"], X["exact"], X["exact_cs"]
    errs = [r.cycles - p["cycle_model"]["cycles"] for r, p in withp]
    d.p(f"**Cycle model [CYCLE_SIMULATED], frozen before the runs.** `predictions.json` was committed before the candidate benchmarks were simulated (git history of the file: the plan's 374 runs first, the extended scale stage before that stage ran). "
        f"Of {len(D)} RTL runs, {len(withp)} have an ideal sink and a cycle-model prediction: {len(exact)} equal the RTL total to the cycle, {len(exact_cs)} equal it in the compute start of every tile; largest difference {max(abs(e) for e in errs)} cycles. "
        f"The other {len(D) - len(withp)} runs have a throttled sink, which the cycle model does not cover. The model was calibrated beforehand on the phase-5.2.1 RTL runs and on the 8x8 correctness workloads of every feeder configuration "
        "(commit message of the first milestone: 54 and 460 runs, all equal); it is a second implementation of the control rules, so this agreement says that the timing of every candidate follows from those rules, not that an independent theory predicted it.")
    d.fig("50_model_error", error_hist(errs, "Cycle model against RTL: total cycles, all runs with a prediction"), "Distribution of RTL minus predicted total cycles over the runs with a cycle-model prediction.", "CYCLE_SIMULATED / RTL_SIMULATED")
    by_stage = {}
    for r, p in withp:
        s_ = by_stage.setdefault(r.stage, [0, 0]); s_[0] += 1; s_[1] += p["cycle_model"]["cycles"] == r.cycles
    d.table(["Stage", "Runs with a prediction", "Equal to the RTL total"], [[k, v[0], v[1]] for k, v in by_stage.items()], "Per stage.", "CYCLE_SIMULATED / RTL_SIMULATED")
    cmp_ = []
    for r in D.values():
        p = pred_of(PR, r)
        if p and r.slow is not None and not r.backpressure:
            cmp_.append((r.slow - p["closed_form"]["mean_interval"], r, p))
    within = [c for c in cmp_ if abs(c[0]) <= 0.5]; above = [c for c in cmp_ if c[0] > 0.5]; below = [c for c in cmp_ if c[0] < -0.5]
    d.p(f"**Closed forms [ANALYTICAL].** For the {len(cmp_)} ideal-sink runs the closed-form interval (the largest term, weighted over weight-group boundaries) is within 0.5 cycles of the slower partition's RTL interval in {len(within)} runs, "
        f"below it by more than 0.5 cycles in {len(above)} (a lower bound that is not tight) and above it in {len(below)}. The cases where it is not tight, by what the RTL run is limited by: "
        + ", ".join(f"{k} {v}" for k, v in sorted({l: sum(1 for c in above if limiter(c[1], D, PR) == l) for l in {limiter(c[1], D, PR) for c in above}}.items(), key=lambda kv: (-kv[1], kv[0]))) + ".")
    top = sorted(above, key=lambda c: -c[0])[:14]
    d.table(["Run", "Mode", "Closed form (binding term)", "RTL interval", "RTL above closed form", "RTL limited by", "Why the closed form misses it"],
            [[f"{r.wl} / {r.key}", r.mode, f"{f1(p['closed_form']['mean_interval'])} ({p['closed_form']['steady']['limiter'].replace('_', ' ')})", cii(r), f1(e),
              limiter(r, D, PR), "this source limiter waits a whole number of cycles per beat (section 12)" if "_src" in r.key else "the converter collision is not a closed-form term" if limiter(r, D, PR) == "converter" else
              "one partition is served first every round (per-tile arbitration on a shared staging path or port)" if r.steady[1] is not None and abs(r.steady[0] - r.steady[1]) > 2 else "the order of grants on the shared port leaves it idle part of the round"]
             for e, r, p in top], "The largest gaps between closed form and RTL.", "ANALYTICAL / RTL_SIMULATED")
    if below:
        d.table(["Run", "Mode", "Closed form", "RTL interval per partition", "RTL run interval", "Total cycles"],
                [[f"{r.wl} / {r.key}", r.mode, f1(p["closed_form"]["mean_interval"]), cii(r), f1(r.ii), f"{r.cycles:,}"] for e, r, p in sorted(below, key=lambda c: c[0])[:12]],
                "Runs in which a partition's RTL interval is shorter than the closed form (the closed form is then not a lower bound). Three causes: the partitions are served in turns, so each one's own interval is short while it runs "
                "and the other waits (the run interval and the total cycles show the real pace); a port held against the staging register still lets the other partition's A beats through; unequal partitions, for which one round time is an approximation.", "ANALYTICAL / RTL_SIMULATED")

    # ------------------------------------------------------------ 15
    d.h(2, "15. Candidate selection")
    d.p("Criterion (kept from the plan): the simplest candidate whose throughput (tiles per cycle between the first and the last compute start, both partitions) is within 2 % of the unconstrained reference on all six primary workloads (M2), each workload against U under the same condition (in phase or staggered, "
        "with or without backpressure). Where a candidate is faster than U under a condition (the in-phase SPLIT workloads, section 9) the distance is negative and counts as met. The second number is the distance to the feasible ceiling of the candidate's own ports. "
        "'Simplest' is ordered by: ports, B banks, staged rows, bus width, scheduling change.")
    C = sel["cands"]
    fe = (SY or {}).get("feeder", {}).get("64x64_kmax128", {})
    rws = []
    for c in sorted(C, key=lambda c: (C[c]["agg"], C[c]["complexity"])):
        v = C[c]; cc = CANDS[c]
        hk = fe.get(hw_key(c) or "", {})
        st = M.storage(64, 64, 128, 2, dict(BW=128 if cc["kmaxbus"] else cc["bwc"] * 64, PF=cc["pf"], BWR=cc["bwr"], TOPO=cc["topo"], NP=1 if cc["topo"] == 0 else 2))
        rws.append([c, f"{v['agg']}C", "yes" if v["ok"] else "no", sgn(v["worst"]), WLNAME[v["worst_wl"]]] + [sgn(v["dist"][w]) for w in PRIMARY] + [sgn(v["worst_feas"]), 1 if cc["topo"] == 0 else 2, cc["bwr"], f"{st['staging_bits']:,}",
                    "yes" if (cc["ord"] or cc["skip"] or cc["pol"] != 2) else "no", (f"{hk['ge_low']:,} - {hk['ge_high']:,}" if "ge_low" in hk else hk.get("error", "n/a")), f"{hk['ff']:,}" if "ff" in hk else "n/a"])
    d.table(["Candidate", "Aggregate bus", "Within 2 % on all six", "Worst distance to U", "on"] + [WLNAME[w] for w in PRIMARY] + ["Worst distance to the feasible ceiling", "Ports", "B banks", "Staging bits at 64x64", "Scheduling change",
            "Feeder logic at 64x64, GE (low - high)", "Feeder flip-flops at 64x64"], rws,
            "The 2 % criterion at 16x16 and what each candidate costs at the target. GE: gate equivalents of `rtl/mx/mx_feed.v` alone on a generic library [SYNTHESIZED]; the buffers' own write wiring is in section 13.2.", "RTL_SIMULATED / SYNTHESIZED / ANALYTICAL")
    rws = []
    for c in ("A_2c", "B1_pf2_w2", "B12_pf2_w1", "C_2c_pf2_par", "D_2c_pf2_par"):
        cells = []
        for wl in ("s32_fresh_k64", "s32_split_k64_stag", "s32_split_k64", "s32_prefill", "t64_fresh_k128", "t64_split_k128_stag", "t64_split_k128"):
            r, u = g(wl, c), g(wl, "U")
            cells.append("n/a" if r is None else sgn(dist(r.ii, u.ii)))
        rws.append([c] + cells)
    d.table(["Candidate", "32x32 FULL K64", "32x32 SPLIT staggered", "32x32 SPLIT in phase", "32x32 prefill", "64x64 FULL K128", "64x64 SPLIT staggered", "64x64 SPLIT in phase"], rws,
            "The same distance to U at 32x32 and at the 64x64 target shape.", "RTL_SIMULATED")
    b = sel["best"]
    ref, wide = b.get(2, dict(ok=[], near=[])), b.get(4, dict(ok=[], near=[]))
    t = "t64_split_k128_stag"
    L = []
    if ref["ok"]:
        L.append(f"At the reference aggregate bus (2C) **{ref['ok'][0]}** meets the criterion at 16x16.")
    else:
        n = ref["near"][0]
        L.append(f"**At 16x16 no candidate at the reference aggregate bus (2C) meets 2 % on all six workloads.** The closest is **{n}** (two B rows per beat inside the existing bus, the B buffers written two rows per cycle, the scheduler unchanged): "
                 f"within 2 % on {sum(1 for v in C[n]['dist'].values() if v <= 0.02)} of {len(PRIMARY)} and {sgn(C[n]['worst'])} on {WLNAME[C[n]['worst_wl']]}, where one shared 2C port needs one beat more per round than the matrix interval has cycles. "
                 f"Against the feasible ceiling of a single 2C port it is at {sgn(C[n]['worst_feas'])} at worst: it uses its port as well as that port can be used.")
        if g(t, n) is not None:
            L.append(f"**At the target shape the same candidate is inside the criterion**: {sgn(dist(g(t, n).ii, g(t, 'U').ii))} on staggered independent SPLIT 32 x 128 x 64 and {sgn(dist(g('t64_fresh_k128', n).ii, g('t64_fresh_k128', 'U').ii))} on FULL 64 x 128 x 64 "
                     f"(64x64 RTL, section 13.1), because the excess is one cycle and the interval is four times longer. At 32x32 it is {sgn(dist(g('s32_split_k64_stag', n).ii, g('s32_split_k64_stag', 'U').ii))}.")
    if wide["ok"]:
        L.append(f"At 4C aggregate the criterion is met at 16x16 by " + ", ".join(f"**{c}**" for c in wide["ok"][:6]) + f". The simplest by the ordering above is {wide['ok'][0]}; all of them need either a wider bus and more banks or a second port.")
    L.append(f"**The staged variants are not a substitute.** One row written per cycle with the second row staged (B1_pf2_w1, B12_pf2_w1) costs {fe.get('B1_pf2_w1', {}).get('ff', 'n/a'):,} flip-flops at the target instead of none and leaves independent SPLIT at "
             f"{cii(g(ss, 'B12_pf2_w1'))} ({sgn(C['B12_pf2_w1']['dist'][ss])}); it is a FULL-mode solution only." if isinstance(fe.get("B1_pf2_w1", {}).get("ff"), int) else
             f"**The staged variants are not a substitute.** One row written per cycle with the second row staged (B1_pf2_w1, B12_pf2_w1) leaves independent SPLIT at {cii(g(ss, 'B12_pf2_w1'))} ({sgn(C['B12_pf2_w1']['dist'][ss])}); it is a FULL-mode solution only.")
    L.append(f"**Separate A / B feeders and partition-local feeders are not needed to meet the criterion at the target shape.** C and D do reach the matrix interval at 16x16 with 4C of aggregate bus; at equal bus a single packed port (B1_pf4) reaches the same intervals. "
             f"D has one property the others lack, no shared port, and with it the converter collision of in-phase partitions ({cii(g(sp, 'D_2c_pf2_par'))} against {cii(g(sp, 'B1_pf2_w2'))} for the shared packed port on the in-phase workload).")
    L.append("**Recommendation for the review: B1 with PF = 2 and two-row buffer writes on the existing 2C bus (B1_pf2_w2), with the parallel A / B request order of B2 kept as a free scheduler option (it removes the weight-reload penalty of prefill and costs no hardware).** "
             "It is the simplest candidate that meets the workload requirements at the target shape; it keeps one port and one bus width; its cost is in the operand buffers (two write banks per B buffer), not in the feeder. "
             "Open points that the selection depends on and that this phase cannot close: whether L0 can deliver a full 2C beat every cycle (phase 5.2.3), and the converter bank under in-phase SPLIT (phase 5.2.4).")
    d.ul(L)
    if SY:
        d.h(3, "15.1 Synthesis overhead")
        d.p(f"Yosys ({SY['tool']}), generic gates, the flow and gate-equivalent weights of `rtl_est/synth.py`. No cell library, no SRAM macro, no wires: these are counts, not areas, and nothing about timing is claimed. "
            "The feeder module alone shows what unpacking, staging and port steering cost; the engine at 8x8 shows what the different write sides cost inside the engine, where the operand buffers are flip-flops.")
        rws = []
        for n in fe:
            a, b_ = SY["feeder"]["16x16_kmax128"].get(n, {}), fe[n]
            cell = lambda x: (f"{x['nand2']:,}", f"{x['ff']:,}", f"{x['ge_low']:,} - {x['ge_high']:,}") if "nand2" in x else (x.get("error", "n/a"), "", "")
            rws.append([n, b_.get("description", ""), *cell(a), *cell(b_), f"{b_.get('staging_bits_expected', 0):,}"])
        d.table(["Feeder", "", "NAND2, 16x16", "Flip-flops, 16x16", "GE, 16x16", "NAND2, 64x64", "Flip-flops, 64x64", "GE, 64x64", "Staging bits expected, 64x64"], rws,
                "`rtl/mx/mx_feed.v` alone. Banked packing (PF = BWR) is wiring; staging is PF - BWR rows of C x 16 flip-flops plus the unpack and shift multiplexers; dense packing adds a variable shift per row.", "SYNTHESIZED")
        en = SY.get("engine", {})
        if en and "ge_high" in en.get("default", {}):
            base = en["default"]
            d.table(["Engine write side (8x8, KMAX 16, two contexts)", "", "NAND2", "Flip-flops", "GE (low - high)", "GE high against default"],
                    [[n, v.get("description", ""), f"{v['nand2']:,}", f"{v['ff']:,}", f"{v['ge_low']:,} - {v['ge_high']:,}", sgn(v["ge_high"] / base["ge_high"] - 1, 2)] if "nand2" in v else [n, v.get("description", ""), v.get("error", "n/a"), "", "", ""]
                     for n, v in en.items()], "`rtl/mx/mx_stream.v` with each kind of write side. The operand buffers are registers in this netlist, so a banked or segmented write changes enables and data fan-in, not the number of storage bits.", "SYNTHESIZED")
        d.p("Limits of these numbers: with the buffers as registers, a banked B write is only a different enable decode, which is why it is nearly free here. In a real implementation the cost is the second write data bus across each B buffer "
            "(section 13.2) or, if the buffers become memory macros, a split into two banks; neither is visible to a gate count. The synthesis therefore supports one statement only: the feeder logic itself is negligible for banked packing "
            "and is dominated by the staging register for staged packing.")

    # ------------------------------------------------------------ 16
    d.h(2, "16. Correctness verification")
    if RT:
        rg, mu = RT["regress"], RT.get("mutants")
        d.p(f"**Feeder configurations** [RTL_SIMULATED, {RT['tool']}]: {len(rg['feeders'])} feeder configurations x {len(rg['workloads'])} workloads x 2 engine configurations (M1, M2) = {rg['runs']} runs on an 8x8 array (KMAX 16), "
            f"{rg['failing']} failing. Every result row is compared bit for bit with the fixed-window model at the engine output and again at the sink; the bench checks of section 2 are active in every run. "
            f"The {len(D)} benchmark runs of this report are checked the same way.")
        need = [("K not divisible by the packing factor", "k_not_divisible (K = 13 with PF 2, 4, 8), k_odd_small (K = 1 .. 7), irregular_full; benchmark `fresh_k61`"),
                ("Partial final packed transactions", "k_not_divisible, k_odd_small: the last beat carries fewer rows than PF, and fewer than BWR"),
                ("Multi-cycle transaction assembly", "feeders bus8, bus8_ba, c_8, d_8, source_d_gap: every A row of more than 8 elements is two beats; exponent maximum accumulated over the segments"),
                ("Context and partition boundary conditions", "split_p1_only (rows R/2 .. R-1, buffer B1), mode_transitions, tiny_then_split (the corner that exposed the two engine defects), split_shared_resident"),
                ("Simultaneous compute and operand refill", "every M2 run: full_fresh, irregular_full, weight_reuse, activation_reuse (the checker requires that no buffer write lands in a context a tile still reads)"),
                ("Shared-weight and independent-weight SPLIT", "split_independent, split_shared, split_shared_resident, split_irregular"),
                ("Unequal partition arrival times", "split_arrivals (arrival delays 0 - 9 and 0 - 40 cycles per tile)"),
                ("Source backpressure", "feeders source, source_c, source_d_gap: byte-rate limit, start-up latency, random valid (9 - 12 of 16 cycles), port gap"),
                ("Prevention of writes into live operand contexts", "bench check on every buffer write of every run; seeded bugs 'staged rows written into the other operand context' and the two engine defects are detected by it"),
                ("Sink backpressure, injected stalls, reset", "backpressure, stalls, reset_mid_run on every feeder configuration")]
        d.table(["Required by the review", "Covered by (workloads of `tb/p522.py regress`, each on all feeder configurations unless named)"], need, "Coverage of the review's list.")
        d.table(["Feeder configuration", "Build parameters", "Sequencer options"], [[k, ", ".join(f"{a}={b}" for a, b in v["build"].items()) or "default", ", ".join(f"{a}={b}" for a, b in v["options"].items()) or "default"] for k, v in rg["feeders"].items()],
                "The feeder configurations of the correctness suite.")
        if mu:
            d.p(f"**Seeded bugs** in `rtl/mx/mx_feed.v` and the write side of `rtl/mx/mx_stream.v`: all as expected = {mu['all_as_expected']} ({mu['runs_per_mutant']} runs per bug).")
            d.ul([l for l in mu["results"]])
    p51 = json.load(open(os.path.join(ROOT, "results", "phase5_1", "rtl_tests.json")))
    d.p(f"**Phase-5.1 suite on the current RTL**: {p51['regress']['runs']} runs, {p51['regress']['failing']} failing; seeded bugs all as expected = {p51['mutants']['all_as_expected']}. Phase-4 regression (`tb/regress.py`) passes. "
        "Not verified formally: the feeder has no formal proof; its staging protocol is covered by simulation and by the handshake checker only.")

    # ------------------------------------------------------------ 17
    d.h(2, "17. Status, remaining gaps, artifacts")
    n = "B1_pf2_w2"
    gaps = []
    for wl in PRIMARY:
        r, u = g(wl, n), g(wl, "U")
        gaps.append([WLNAME[wl], cii(r), cii(u), f1(mat(wl), 0), sgn(dist(r.ii, u.ii)), limiter(r, D, PR), explain(r, D, PR)])
    d.table(["Workload", f"{n}", "U", "Matrix", "Distance to U", "Limited by", "Explanation"], gaps, f"Remaining gaps of the recommended candidate ({n}) on the primary workloads, 16x16, M2.", "RTL_SIMULATED / TRACE_DERIVED")
    d.ul(["**Gap to the matrix interval that no feeder closes**: the converter bank under in-phase SPLIT (U itself is at " + cii(g(sp, "U")) + f" against {mat(sp):.0f}); the operand-context turnaround with one context (M1); the throttled sink.",
          "**Gap that only more bandwidth closes**: independent SPLIT on one 2C port, one cycle per round (section 13.2: the bytes of a round need slightly more than one port at the matrix interval).",
          "**Gap left by choice**: FULL tiles with K above the bus width need several beats per A row (16x16 K = 64, K = 128; not a target case because KMAX equals the bus there)."])
    d.table(["", "Status"], [
        ["Verified [RTL_SIMULATED / TRACE_DERIVED]", f"all {len(D)} runs bit-exact; the effect of bus width, packing, buffer write bandwidth, staging, scheduling, separate and partition-local feeders on the six primary and eleven secondary workloads; "
         "the non-feeder ceiling in phase and staggered; the same at 32x32 and at the 64x64 target shape for the candidates of interest; correctness of every feeder configuration; two engine defects fixed"],
        ["Verified [CYCLE_SIMULATED]", f"the control-only model reproduces {len(exact)} of {len(withp)} predicted runs to the cycle"],
        ["Hypothesis / ANALYTICAL", "everything in section 13.2 (target storage, bandwidth, the K sweep); the statement that the cost of banked packing is the second write bus; any behaviour with a real L0 behind the feeder"],
        ["Not implemented (by instruction)", "banked L0 SRAM, DMA, writeback paths, converter bank changes, result FIFO changes, operand-context lifetime optimisation, K blocking; phases 5.2.3 to 5.2.5"],
        ["Failed or not done", "nothing failed. Not done: formal verification of the feeder; 64x64 runs of C and of the B2-only candidates; the cycle model with a throttled sink; a clock-period estimate of the unpack path; "
         + ("no synthesis results present" if not SY else ("; ".join(f"synthesis of the {k} feeder at 64x64: {v['error']}" for k, v in fe.items() if v.get("error")) or "all planned synthesis runs completed"))],
        ["Corrections to earlier phases", "phase 5.1: two control defects at FULL-to-SPLIT changes (section 2), no benchmark cycle count affected. Phase 5.2.1: its candidate table assumed one beat per A row and a banked buffer; with the 2C bus and the "
         "write bandwidth made explicit, 'B rows packed' splits into a variant that works (two banks) and one that does not in SPLIT (staged); its 47-cycle entries for per-partition feeders on the in-phase SPLIT workload are converter-limited at "
         + cii(g(sp, "D_2c_pf2_par")) + " in RTL"]])
    d.p("Raw data per run: `workloads/<stage>/<workload>/<candidate>/<configuration>/` with `config.json`, `summary.json`, `events.jsonl.gz`, `tile_metrics.csv`, `operand_transactions.csv.gz` (one row per accepted beat: port, rows, segment, "
        "physical and useful bytes, waits), `cycle_counters.csv.gz` (one row per cycle: both ports, physical and useful bytes, buffer writes, staging, operand contexts, useful MAC cells, converter contention, result FIFO, primary state), "
        "`stall_breakdown.csv`. Top level: `predictions.json`, `stages/*.json`, `rtl_tests.json`, `baseline_reproduction.json`, `synth.json`, `summary.csv` / `summary.json` (one row per run), `analysis.md` (this text), `report.html`, "
        "`plots/*.svg`, `traces/*.json` (Chrome Trace Event format; open in ui.perfetto.dev; each file holds the existing feeder, the candidates of interest and the unconstrained reference of one workload as processes on one time axis, "
        "1 microsecond = 1 cycle), `manifest.json` (every file with its SHA-256 and what produced it). Commands: `docs/52` section 8.")


# ---------------------------------------------------------------- traces

TRACE_CANDS = [("A_2c", "A_2c: existing feeder, 2C bus (before)"), ("B1_pf2_w2", "B1_pf2_w2: 2 B rows per beat, 2 banks (after)"), ("D_2c_pf2_par", "D_2c_pf2_par: a port per partition, packed"),
               ("U", "U: unconstrained reference")]
TRACE_WL = ["fresh_k64", "split_k32", "split_k32_stag", "prefill", "fresh_bp", "t64_split_k128_stag"]


def write_traces(D):
    td = os.path.join(OUT, "traces"); os.makedirs(td, exist_ok=True)
    for f in os.listdir(td):
        os.remove(os.path.join(td, f))
    for wl in TRACE_WL:
        te = []
        pid = 0
        for cand, lab in TRACE_CANDS:
            r = get(D, wl, cand)
            if r is None:
                continue
            pid += 1
            te.append(dict(name="process_name", ph="M", pid=pid, tid=0, args=dict(name=f"{lab} | {wl} | M2")))
            te.append(dict(name="process_sort_index", ph="M", pid=pid, tid=0, args=dict(sort_index=pid)))
            tracks = []
            for p in r.parts:
                tracks += [f"Operand load, partition {p}", f"Matrix compute, partition {p} (wave a)", f"Matrix compute, partition {p} (wave b)", f"Accumulator ownership / drain, partition {p}"]
            tracks += ["Output writeback (sink)", "Architectural completion"] + [f"Primary state, partition {p}" for p in r.parts]
            for tid, tr in enumerate(tracks, start=1):
                te.append(dict(name="thread_name", ph="M", pid=pid, tid=tid, args=dict(name=tr)))
                te.append(dict(name="thread_sort_index", ph="M", pid=pid, tid=tid, args=dict(sort_index=tid)))
            ids = dict(workload_id=wl, candidate=cand, execution_mode=r.mode)
            for gseg in P1.segments(r):
                p = gseg["part"]
                name = {"load": f"Operand load, partition {p}", "compute": f"Matrix compute, partition {p} (wave {'ab'[gseg.get('sub', 0)]})", "drain": f"Accumulator ownership / drain, partition {p}",
                        "sink": "Output writeback (sink)"}[gseg["lane"]]
                a = dict(ids, partition_id=p, tile_id=gseg["tile"], first_cycle=gseg["t0"], last_cycle=gseg["t1"])
                if gseg["lane"] == "load":
                    o = gseg["label"]
                    tx = [t for t in r.txn if int(t["tile_id"]) == gseg["tile"] and t["operand"] == o]
                    a.update(operand_id=f"{o}{tx[0]['block_id']}", buffer_id=tx[0]["buffer_id"], context=int(tx[0]["ctx"]), first_transaction_id=int(tx[0]["txn_id"]), last_transaction_id=int(tx[-1]["txn_id"]), beats=len(tx),
                             payload_bytes=sum(int(t["payload_bytes"]) for t in tx), physical_bytes=sum(int(t["physical_bytes"]) for t in tx), port_wait_cycles=sum(int(t["wait_cycles"]) for t in tx),
                             ports=sorted({int(t["port_id"]) for t in tx}))
                te.append(dict(name=f"tile {gseg['tile']} {gseg['kind']}", ph="X", pid=pid, tid=tracks.index(name) + 1, ts=gseg["t0"], dur=gseg["t1"] - gseg["t0"] + 1, args=a))
            for t in r.tiles:
                if t.get("completion_cycle") is not None:
                    te.append(dict(name=f"tile {t['tile_id']} complete", ph="i", s="t", pid=pid, tid=tracks.index("Architectural completion") + 1, ts=t["completion_cycle"], args=dict(ids, partition_id=t["partition_id"], tile_id=t["tile_id"])))
            cx = r.cx
            end = int(cx[-1]["cycle"]) + 1
            for p in r.parts:
                ch = P1.changes(cx, lambda c: int(c[f"pstate{p}"])) + [(end, None)]
                for (t0, v), (t1, _) in zip(ch, ch[1:]):
                    if B.CLS2[v] not in ("IDLE", "UNUSED"):
                        te.append(dict(name=B.CLS2[v], ph="X", pid=pid, tid=tracks.index(f"Primary state, partition {p}") + 1, ts=t0, dur=t1 - t0, args=dict(ids, partition_id=p)))
            unc = cand == "U"
            counters = [("useful MAC cells", lambda c: {f"partition {p}": int(c[f"mac{p}"]) for p in r.parts}),
                        ("port occupancy (beats per cycle)", lambda c: {"port 0": int(c["port_part"] != "-1") if not unc else int(c["port_valid"]), "port 1": int(c["port1_valid"])}),
                        ("useful operand bytes per cycle", lambda c: {"bytes": int(c["payload_bytes"])}),
                        ("physical operand bytes per cycle", lambda c: {"bytes": int(c["physical_bytes"])}),
                        ("operand buffer writes per cycle", lambda c: {"A segments": int(c["a_buffer_writes"]), "B rows": int(c["b_buffer_rows"])}),
                        ("B rows staged (unit busy)", lambda c: {"unit 0": int(c["staging_busy"]) & 1, "unit 1": (int(c["staging_busy"]) >> 1) & 1}),
                        ("operand contexts in use", lambda c: {"A": int(c["a_ctx_occ"]), "B": int(c["b_ctx_occ"])}),
                        ("converter contention", lambda c: {"both partitions ask": int(c["converter_contention"])}),
                        ("result FIFO rows", lambda c: {"rows": int(c["fifo"])}),
                        ("array frozen (row ownership conflict)", lambda c: {f"partition {p}": (int(c["row_conflict"]) >> p) & 1 for p in r.parts}),
                        ]
            for name, fn in counters:
                for t0, v in P1.changes(cx, lambda c: tuple(sorted(fn(c).items()))):
                    te.append(dict(name=name, ph="C", pid=pid, ts=t0, args=dict(v)))
        json.dump(dict(traceEvents=te, displayTimeUnit="ms",
                       otherData=dict(note="1 microsecond on the time axis = 1 clock cycle (no clock period is assumed); processes = feeder candidates on the same workload, M2", workload_id=wl, evidence="RTL_SIMULATED",
                                      source="results/phase5_2_2/workloads/<stage>/" + wl + "/<candidate>/full_streaming/ (events, operand transactions, cycle counters)")),
                  open(os.path.join(td, wl + ".json"), "w"), separators=(",", ":"))


# ---------------------------------------------------------------- HTML

CALC_HTML = """
<div class="calc" id="calc">
<h3>Interactive: closed-form interval terms of a feeder <span class="ev">ANALYTICAL</span></h3>
<p>The terms of section 3 for a stream of identical tiles (the arithmetic of <code>terms</code> in <code>model/aixv2/p522_model.py</code>). Defaults: the 64x64 target, independent SPLIT, the existing feeder on the 2C bus. Lower bounds: scheduling and converter collisions are not in them.</p>
<div class="grid">
<label>Array rows R <input type="number" id="q_r" value="64" min="2"></label>
<label>Array columns C <input type="number" id="q_c" value="64" min="1"></label>
<label>KMAX <input type="number" id="q_kmax" value="128" min="1"></label>
<label>Mode <select id="q_mode"><option value="full">FULL</option><option value="split" selected>SPLIT, independent weights</option><option value="shared">SPLIT, shared weights</option></select></label>
<label>Tile rows M (per partition) <input type="number" id="q_m" value="32" min="1"></label>
<label>K <input type="number" id="q_k" value="128" min="1"></label>
<label>Tile columns N <input type="number" id="q_n" value="64" min="1"></label>
<label>Topology <select id="q_topo"><option value="0">one shared port</option><option value="1">A port + B port</option><option value="2">one port per partition</option></select></label>
<label>Bus per port, elements <input type="number" id="q_bw" value="128" min="1"></label>
<label>B rows per beat PF <input type="number" id="q_pf" value="1" min="1"></label>
<label>B rows written per cycle BWR <input type="number" id="q_bwr" value="1" min="1"></label>
<label>Order <select id="q_ord"><option value="0">A, then B</option><option value="1">B, then A</option><option value="2">A and B in parallel</option></select></label>
<label>Operand contexts <select id="q_nc"><option>1</option><option selected>2</option></select></label>
<label>Source, useful bytes per cycle (0 = ideal) <input type="number" id="q_src" value="0" min="0"></label>
<label><input type="checkbox" id="q_dense"> dense B packing</label>
<label><input type="checkbox" id="q_skip"> do not hold the port while rows are staged</label>
<label><input type="checkbox" id="q_la" checked> new A per tile</label>
<label><input type="checkbox" id="q_lb" checked> new B per tile</label>
</div>
<div class="out" id="q_out"></div>
</div>
"""

PAGE_JS = """
(function(){
var tip=document.getElementById('tip');
document.addEventListener('mousemove',function(e){var t=e.target.closest&&e.target.closest('[data-tip]');
 if(!t){tip.style.display='none';return}
 tip.textContent=t.getAttribute('data-tip');tip.style.display='block';
 var x=e.clientX+14,y=e.clientY+14,w=tip.offsetWidth,h=tip.offsetHeight;
 if(x+w>innerWidth-8)x=e.clientX-w-10;if(y+h>innerHeight-8)y=e.clientY-h-10;tip.style.left=x+'px';tip.style.top=y+'px'});
document.querySelectorAll('svg title').forEach(function(t){if(t.parentNode.hasAttribute&&t.parentNode.hasAttribute('data-tip'))t.remove()});
document.getElementById('theme').addEventListener('click',function(){var r=document.documentElement,d=r.getAttribute('data-theme');
 var dark=d?d==='dark':matchMedia('(prefers-color-scheme:dark)').matches;r.setAttribute('data-theme',dark?'light':'dark')});
// click a column header to sort a table
document.querySelectorAll('table thead th').forEach(function(th){th.style.cursor='pointer';th.title='click to sort';th.addEventListener('click',function(){
 var tb=th.closest('table').tBodies[0],i=Array.prototype.indexOf.call(th.parentNode.children,th),rows=Array.prototype.slice.call(tb.rows),dir=th.getAttribute('data-dir')==='a'?-1:1;
 th.setAttribute('data-dir',dir===1?'a':'d');
 function key(r){var s=r.cells[i].textContent.replace(/,/g,''),m=s.match(/^[-+]?[0-9.]+/);return m?parseFloat(m[0]):s}
 rows.sort(function(a,b){var x=key(a),y=key(b);if(typeof x==='number'&&typeof y==='number')return dir*(x-y);return dir*String(x).localeCompare(String(y))});
 rows.forEach(function(r){tb.appendChild(r)})})});
function v(id){return +document.getElementById(id).value}
function ck(id){return document.getElementById(id).checked}
function beats(m,k,n,C,KMAX,BW,PF,BWR,dense,la,lb){var AW=Math.min(BW,KMAX),seg=Math.ceil(k/AW),rb=Math.max(1,Math.min(Math.floor(BW/(dense?n:C)),PF));if(rb>BWR)rb-=rb%BWR;
 var nb=Math.ceil(k/rb),last=k-(nb-1)*rb,tb=(nb-1)*Math.ceil(rb/BWR)+Math.ceil(last/BWR);return{a:la?m*seg:0,b:lb?nb:0,tb:lb?tb:0,seg:seg,rb:rb}}
function calc(){var R=v('q_r'),C=v('q_c'),KMAX=v('q_kmax'),mode=document.getElementById('q_mode').value,m=v('q_m'),k=v('q_k'),n=v('q_n'),topo=v('q_topo'),BW=Math.max(v('q_bw'),1),PF=Math.max(v('q_pf'),1),
 BWR=Math.min(Math.max(v('q_bwr'),1),PF),ord=v('q_ord'),nc=v('q_nc'),src=v('q_src'),dense=ck('q_dense'),skip=ck('q_skip'),la=ck('q_la'),lb=ck('q_lb'),H=R/2;
 var parts=mode==='full'?[{full:1,lb:lb,part:0,bb:0}]:[{full:0,lb:lb,part:0,bb:0},{full:0,lb:lb&&mode==='split',part:1,bb:mode==='split'?1:0}];
 var port=[0,0],unit=[0,0],bytes=0,ideal=0,ctx=0,np=topo===0?1:2,msg='';
 if(BW<C)msg='<p>The bus must hold at least one B row (BW >= C).</p>';
 parts.forEach(function(p){var b=beats(m,k,n,C,KMAX,BW,PF,BWR,dense,la,p.lb),hold=skip?b.b:b.tb,ta=b.a,tb=b.tb;
  if(topo===0){port[0]+=b.a+hold;unit[0]+=tb}else if(topo===1){port[0]+=b.a;port[1]+=hold;unit[0]+=tb}
  else if(p.full){port[0]+=(la?Math.min(m,H)*b.seg:0)+hold;port[1]+=la?Math.max(0,m-H)*b.seg:0;ta=la?Math.max(Math.min(m,H),Math.max(0,m-H))*b.seg:0;unit[0]+=tb}
  else{port[p.part]+=b.a;port[p.bb]+=hold;unit[p.bb]+=tb}
  bytes+=(la?2*m*k:0)+(p.lb?2*k*n:0);ideal+=(la?Math.ceil(m*k/BW):0)+(p.lb?Math.ceil(k*n/BW):0);
  var rA=m+k,rB=k+C,turn=0;
  if(la&&p.lb){if(ord!==2){var f=ord===0?[rA,ta]:[rB,tb],s=ord===0?[rB,tb]:[rA,ta];turn=Math.max(f[0]+f[1]+s[1],s[0]+s[1])}
   else if(topo===1)turn=Math.max(rA+ta,rB+tb);else turn=Math.max(rA+ta,rB+tb,Math.min(rA,rB)+ta+hold)}
  else if(la)turn=rA+ta;else if(p.lb)turn=rB+tb;
  if(la||p.lb)ctx=Math.max(ctx,(turn+1)/nc)});
 var T={'matrix (K + N - 1)':k+n-1,'converter capacity (rows per round)':parts.length*m};
 if(ctx)T['operand context ((release + load + 1) / contexts)']=ctx;
 var pm=Math.max(port[0],port[1]);if(pm){T['load port (busiest port, cycles per round)']=pm;if(PF>BWR)T['buffer write (busiest staging unit)']=Math.max(unit[0],unit[1])}
 if(src>0&&bytes)T['operand source (bytes per round / rate)']=bytes/src;
 var best=null,mx=0;for(var key in T){if(best===null||T[key]>T[best])best=key;mx=Math.max(mx,T[key])}
 var ii=T[best],u=parts.length*m*k*n/(R*C*ii),ceil=Math.max(k+n-1,ideal/np),h=msg;
 for(key in T){h+='<div><span class="bar" style="width:'+(260*T[key]/mx).toFixed(0)+'px;opacity:'+(key===best?1:.4)+'"></span><b>'+T[key].toFixed(1)+'</b> cycles &nbsp; '+key+(key===best?' &nbsp; <b>(binding)</b>':'')+'</div>'}
 h+='<p>Interval at least <b>'+ii.toFixed(1)+'</b> cycles per tile; useful MAC utilization of the '+R+' x '+C+' array at that interval <b>'+(100*u).toFixed(1)+' %</b>. A round moves <b>'+bytes.toLocaleString()+'</b> operand bytes: <b>'
  +(bytes/(k+n-1)).toFixed(0)+'</b> useful bytes per cycle at the matrix interval, against '+(2*BW*np)+' physical bytes per cycle on '+np+' port(s). Bandwidth ceiling of these ports (the same bytes perfectly packed): <b>'+ceil.toFixed(1)+'</b> cycles.</p>';
 document.getElementById('q_out').innerHTML=h}
if(document.getElementById('calc')){document.querySelectorAll('#calc input,#calc select').forEach(function(e){e.addEventListener('input',calc)});calc()}
})();
"""


def _md_inline(s):
    """the phase-5.2.1 inline markup plus *emphasis*"""
    return re.sub(r"(?<![*\w])\*([^*\n]+)\*(?![*\w])", r"<em>\1</em>", _MD0(s))


_MD0 = P1.md_inline


def write_html(d, path):
    P1.md_inline = _md_inline                # Doc.html resolves md_inline in its own module
    try:
        _write_html(d, path)
    finally:
        P1.md_inline = _MD0


def _write_html(d, path):
    css = P1.PAGE_CSS.replace("%LIGHT%", G.css_vars(G.LIGHT)).replace("%DARK%", G.css_vars(G.DARK)) + "th[data-dir=a]::after{content:' \\\\2191'}th[data-dir=d]::after{content:' \\\\2193'}\n"
    nav = "".join(f'<a href="#{a}">{html.escape(re.sub(r"^[0-9]+[.] ", "", t))}</a>' for t, a in d.toc)
    page = ('<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            "<title>AIX v2 Phase 5.2.2: Operand Feeder Design Space Exploration</title><style>" + css + "</style></head><body>"
            f'<nav>{nav}<button id="theme" type="button">Light / dark</button></nav><main>' + d.html() + '</main><div id="tip"></div><script>' + PAGE_JS + "</script></body></html>\n")
    open(path, "w").write(page)


def write_manifest(D):
    kinds = [(r"workloads/.*/config\.json$", "run configuration and provenance", "tb/p522.py bench <stage>"), (r"workloads/.*/summary\.json$", "per-run metrics and consistency checks", "tb/p522.py bench <stage>"),
             (r"workloads/.*/events\.jsonl\.gz$", "RAW: event trace (tile, operand, drain, writeback, completion, primary-state changes)", "tb/mx/tb_mxs.sv via tb/p522.py bench"),
             (r"workloads/.*/operand_transactions\.csv\.gz$", "RAW: one row per accepted beat", "tb/mx/tb_mxs.sv (+prof=2) via tb/p522.py bench"),
             (r"workloads/.*/cycle_counters\.csv\.gz$", "RAW: one row per simulated cycle", "tb/mx/tb_mxs.sv (+prof=2, +cyc) via tb/p522.py bench"),
             (r"workloads/.*/tile_metrics\.csv$", "per-tile timestamps and operand delivery (from events and transactions)", "tb/p522.py bench <stage>"),
             (r"workloads/.*/stall_breakdown\.csv$", "primary states (exclusive) and overlapping conditions, cycles", "tb/p522.py bench <stage>"),
             (r"stages/.*\.json$", "the runs of a stage: pass, consistency, cycles, tool versions, base commit", "tb/p522.py bench <stage>"),
             (r"predictions\.json$", "cycle-model result and closed-form terms of every planned run, committed before the RTL runs", "tb/p522.py predict"),
             (r"rtl_tests\.json$", "correctness suite of the feeder configurations and seeded bugs", "tb/p522.py regress, mutants"),
             (r"baseline_reproduction\.json$", "phase 5.2.1 and phase 5.1 re-simulated on the current RTL with the default feeder", "tb/p522.py verify, verify51"),
             (r"synth\.json$", "Yosys cell counts of the feeder configurations and of the engine write sides", "tb/p522.py synth"),
             (r"traces/.*\.json$", "Chrome Trace Event file: execution slices and counter tracks; candidates of one workload as processes", "tb/p522_report.py"),
             (r"plots/.*\.svg$", "figure of the report", "tb/p522_report.py"), (r"report\.html$", "engineering report (self-contained)", "tb/p522_report.py"),
             (r"analysis\.md$", "the report's text and tables as Markdown", "tb/p522_report.py"), (r"summary\.(csv|json)$", "one row per run", "tb/p522_report.py")]
    files = []
    for dp, _, fs in sorted(os.walk(OUT)):
        for f in sorted(fs):
            p = os.path.relpath(os.path.join(dp, f), OUT)
            if p == "manifest.json":
                continue
            kind = next(((k, src) for pat, k, src in kinds if re.search(pat, p)), ("", ""))
            files.append(dict(path=p, bytes=os.path.getsize(os.path.join(dp, f)), sha256=hashlib.sha256(open(os.path.join(dp, f), "rb").read()).hexdigest(), content=kind[0], produced_by=kind[1]))
    st = [json.load(open(os.path.join(OUT, "stages", s + ".json"))) for s in B.STAGES if os.path.exists(os.path.join(OUT, "stages", s + ".json"))]
    json.dump(dict(phase="5.2.2 operand feeder design space exploration", stages=[dict(stage=s["stage"], git_base_commit=s["git_base_commit"], runs=s["runs"], tools=s["tools"]) for s in st],
                   evidence="RTL_SIMULATED raw data; TRACE_DERIVED, CYCLE_SIMULATED, ANALYTICAL and SYNTHESIZED where labelled in the report",
                   regenerate=dict(raw="python3 tb/p522.py bench all", predictions="python3 tb/p522.py predict", derived="python3 tb/p522_report.py  (reads only saved files; no simulation)", correctness="python3 tb/p522.py regress && python3 tb/p522.py mutants",
                                   synthesis="python3 tb/p522.py synth"),
                   random_seeds="per run in config.json (workload data and shapes; bench sink / stall / source LFSR)", layout="workloads/<stage>/<workload>/<candidate>/<configuration>/", files=files),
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
    write_manifest(D)
    print("wrote", os.path.relpath(OUT, ROOT), f"({len(rows)} runs, {len(doc.figs)} figures)")


if __name__ == "__main__":
    main()
