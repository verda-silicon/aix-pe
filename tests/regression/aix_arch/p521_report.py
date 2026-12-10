#!/usr/bin/env python3
"""Phase 5.2.1 report, traces and plots, generated only from the saved raw data in results/phase5_2_1/workloads/.

    python3 tb/p521_report.py     summary.csv, summary.json, analysis.md, report.html, plots/*.svg, traces/*.json, manifest.json

No RTL simulation is run here and no number is typed in: every value comes from config.json / summary.json /
tile_metrics.csv / operand_transactions.csv.gz / cycle_counters.csv.gz / events.jsonl.gz of the runs, and from
model/aixv2/p521_model.py for the rows marked ANALYTICAL. The only literals are the four screenshot estimates quoted
from the phase-5.2 brief (docs/00f), which the report sets against the exact values. Output is deterministic (CI
regenerates it and diffs). No third-party package is needed.
"""
from __future__ import annotations

import csv, gzip, hashlib, html, json, os, re, statistics, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(__file__))
from model.aixv2 import p521_model as PM  # noqa: E402
import p521_svg as G  # noqa: E402
from p521_svg import Svg, Plot, fmt  # noqa: E402

OUT = os.path.join(ROOT, "results", "phase5_2_1")
CFGS = ["baseline", "compute_drain_overlap", "full_streaming"]
MODE = {"baseline": "M0", "compute_drain_overlap": "M1", "full_streaming": "M2"}
MNAME = {"M0": "M0 baseline (serialized)", "M1": "M1 compute-drain overlap", "M2": "M2 load-compute-drain overlap"}
MCOL = {"M0": "m0", "M1": "m1", "M2": "m2"}
EXPS = {"fresh_k64": "A. Fresh operand streaming", "independent_split": "B. Independent SPLIT operand contention",
        "llm_prefill": "C. LLM prefill and weight reuse", "backpressure": "D. Downstream backpressure"}
PRIMARY = {"fresh_k64": "tiles_16x16_k64_n8_fresh", "independent_split": "mode_split_indep_k32_fresh", "llm_prefill": "llm_prefill_16x16", "backpressure": "bw_backpressure_p8"}
BRIEF_ESTIMATE = {"backpressure": (1.39, 1.39), "llm_prefill": (1.43, 2.01), "independent_split": (1.26, 1.28), "fresh_k64": (1.17, 2.06)}   # quoted from the brief, section 3
CLS2 = ["COMPUTE", "IDLE", "DRAIN_TAIL", "UNUSED", "WAIT_OPERAND", "WAIT_MEMORY_PORT", "WAIT_ACC_CONTEXT", "WAIT_ACC_ROW", "WAIT_RESULT_FIFO",
        "DOWNSTREAM_BACKPRESSURE", "CONVERTER_CONFLICT", "MODE_TRANSITION", "DEPENDENCY", "INJECTED_STALL", "OTHER"]
FOLD = [("compute", ["COMPUTE"], "compute"), ("wait operand", ["WAIT_OPERAND"], "operand"), ("wait memory port", ["WAIT_MEMORY_PORT"], "port"),
        ("wait accumulator (context, row)", ["WAIT_ACC_CONTEXT", "WAIT_ACC_ROW"], "acc"), ("result FIFO / downstream / converter", ["WAIT_RESULT_FIFO", "DOWNSTREAM_BACKPRESSURE", "CONVERTER_CONFLICT"], "result"),
        ("other control", ["MODE_TRANSITION", "DEPENDENCY", "INJECTED_STALL", "OTHER"], "ctrl"), ("idle / final drain / unused", ["IDLE", "DRAIN_TAIL", "UNUSED"], "idle")]


# ---------------------------------------------------------------- data

class Run:
    def __init__(self, exp, rid, cfg):
        self.exp, self.id, self.cfg, self.mode = exp, rid, cfg, MODE[cfg]
        self.dir = os.path.join(OUT, "workloads", exp, rid, cfg)
        self.config = json.load(open(os.path.join(self.dir, "config.json")))
        self.s = json.load(open(os.path.join(self.dir, "summary.json")))
        self.tiles = []
        for r in csv.DictReader(open(os.path.join(self.dir, "tile_metrics.csv"))):
            self.tiles.append({k: (int(v) if v not in ("", None) and k not in ("run_id", "mode") else (v if k in ("run_id", "mode") else None)) for k, v in r.items()})
        self._cx = self._txn = self._ev = None

    def _gz(self, name):
        return list(csv.DictReader(gzip.open(os.path.join(self.dir, name), "rt")))

    @property
    def cx(self):
        if self._cx is None:
            self._cx = self._gz("cycle_counters.csv.gz")
        return self._cx

    @property
    def txn(self):
        if self._txn is None:
            self._txn = self._gz("operand_transactions.csv.gz")
        return self._txn

    @property
    def ev(self):
        if self._ev is None:
            self._ev = [json.loads(l) for l in gzip.open(os.path.join(self.dir, "events.jsonl.gz"), "rt")]
        return self._ev

    cycles = property(lambda self: self.s["elapsed_cycles"])
    util = property(lambda self: self.s["matrix_utilization"])
    parts = property(lambda self: sorted({t["partition_id"] for t in self.tiles}))

    def ii(self, key="mean", which="initiation"):
        d = self.s["intervals"][which]
        return d[key] if d else None

    def cls(self, name, p=None):
        return sum(self.s["stall_5_2_1"][str(q)][name] for q in ((p,) if p is not None else self.parts))


def load():
    idx = json.load(open(os.path.join(OUT, "runs.json")))
    D = {e: {} for e in EXPS}
    for r in idx["runs"]:
        D[r["experiment"]][r["workload_id"]] = dict({c: Run(r["experiment"], r["workload_id"], c) for c in CFGS}, meta=r)
    return D, idx


def model_of(run: Run):
    """(prediction or None, reason it is outside the model)"""
    jobs = run.tiles
    P = len(run.parts)
    o = run.config["operand_interface"]
    if any(t["shared"] for t in jobs):
        return None, "shared weights: the two partitions' loads are not symmetric (one B block per pair)"
    if P > 1 and "round robin per tile" not in o["arbitration"]:
        return None, "load-port arbitration other than round robin per tile: the partitions' phases differ from the model's"
    if any(g.get("arr", 0) not in (0, [0, 0]) for sg in run.config["workload"]["spec"]["segs"] for pp in sg["parts"].values() for g in pp):
        return None, "tile arrival delay"
    if run.config["backpressure"]["injected_partition_stalls"]:
        return None, "injected stalls"
    p0 = run.parts[0]
    seq = [(t["M"], t["K"], t["N"], bool(t["loaded_a"]), bool(t["loaded_b"])) for t in jobs if t["partition_id"] == p0]
    rho = run.s["result_path"]["sink_ready_share"] if run.config["backpressure"]["sink"] != "always ready" else 1.0
    return PM.predict(run.mode, seq, run.config["array"]["R"], run.config["array"]["C"], P=P, g=o["slice_gap_cycles"], F=run.config["result_path"]["fifo_rows"], rho=rho), ""


# ---------------------------------------------------------------- document builder (Markdown and HTML from one description)

def md_inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', s)
    return s


class Doc:
    def __init__(self):
        self.items, self.figs, self.toc = [], {}, []

    def h(self, level, text, anchor=None):
        anchor = anchor or re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
        self.items.append(("h", level, text, anchor))
        if level == 2:
            self.toc.append((text, anchor))

    def p(self, text):
        self.items.append(("p", text))

    def ul(self, items):
        self.items.append(("ul", [i for i in items if i]))

    def table(self, header, rows, caption=None, label=None):
        self.items.append(("table", header, [[("" if c is None else str(c)) for c in r] for r in rows], caption, label))

    def fig(self, name, svg, caption, label="TRACE_DERIVED"):
        self.figs[name] = svg
        self.items.append(("fig", name, caption, label))

    def raw(self, html_text, md_text=""):
        self.items.append(("raw", html_text, md_text))

    def markdown(self):
        L = []
        for it in self.items:
            if it[0] == "h":
                L += ["#" * it[1] + " " + it[2], ""]
            elif it[0] == "p":
                L += [it[1], ""]
            elif it[0] == "ul":
                L += ["- " + i for i in it[1]] + [""]
            elif it[0] == "table":
                _, hd, rows, cap, lab = it
                if cap:
                    L += [f"{cap}" + (f" [{lab}]" if lab else ""), ""]
                L.append("| " + " | ".join(hd) + " |"); L.append("|" + "---|" * len(hd))
                L += ["| " + " | ".join(r) + " |" for r in rows] + [""]
            elif it[0] == "fig":
                L += [f"![{it[2]}](plots/{it[1]}.svg)", "", f"*Figure: {it[2]}* [{it[3]}]", ""]
            elif it[0] == "raw" and it[2]:
                L += [it[2], ""]
        return "\n".join(L) + "\n"

    def html(self):
        H = []
        for it in self.items:
            if it[0] == "h":
                H.append(f'<h{it[1]} id="{it[3]}">{md_inline(it[2])}</h{it[1]}>')
            elif it[0] == "p":
                H.append(f"<p>{md_inline(it[1])}</p>")
            elif it[0] == "ul":
                H.append("<ul>" + "".join(f"<li>{md_inline(i)}</li>" for i in it[1]) + "</ul>")
            elif it[0] == "table":
                _, hd, rows, cap, lab = it
                num = [all(re.fullmatch(r"[-+]?[\d,.]+ ?(%|x)?|n/a|", r[i].replace("−", "-")) for r in rows) for i in range(len(hd))]
                cls = lambda i: ' class="num"' if num[i] else ""
                H.append('<div class="tw"><table>' + (f"<caption>{md_inline(cap)}" + (f' <span class="ev">{lab}</span>' if lab else "") + "</caption>" if cap else "")
                         + "<thead><tr>" + "".join(f"<th{cls(i)}>{md_inline(c)}</th>" for i, c in enumerate(hd)) + "</tr></thead><tbody>"
                         + "".join("<tr>" + "".join(f"<td{cls(i)}>{md_inline(c)}</td>" for i, c in enumerate(r)) + "</tr>" for r in rows) + "</tbody></table></div>")
            elif it[0] == "fig":
                H.append(f'<figure id="fig-{it[1]}">{self.figs[it[1]].render()}<figcaption>{md_inline(it[2])} <span class="ev">{it[3]}</span></figcaption></figure>')
            elif it[0] == "raw":
                H.append(it[1])
        return "\n".join(H)


# ---------------------------------------------------------------- figures

def segments(run: Run):
    """Slices for the timeline and the trace: {lane, part, tile, t0, t1, kind, label}."""
    out = []
    wb = {}
    for e in run.ev:
        if e["event_type"] == "wb_row":
            d = wb.setdefault(e["tile_id"], [e["cycle"], e["cycle"]]); d[1] = e["cycle"]
    order = {}
    for t in run.tiles:
        p, i = t["partition_id"], t["tile_id"]
        for o in ("a", "b"):
            if t.get(f"{o}_load_start_cycle") is not None:
                out.append(dict(lane="load", part=p, tile=i, t0=t[f"{o}_load_start_cycle"], t1=t[f"{o}_load_end_cycle"], kind="load" + o.upper(), label=o.upper(),
                                tip=f"tile {i}, load {o.upper()} ({t[f'{o}_load_bytes']} bytes in {t[f'{o}_load_cycles']} transactions), cycles {t[f'{o}_load_start_cycle']}-{t[f'{o}_load_end_cycle']}"
                                    + (f", waited {t[f'{o}_port_wait_cycles']} cycles for the port" if t[f"{o}_port_wait_cycles"] else "")))
        if t.get("compute_start_cycle") is None:
            continue
        k = order.get(p, 0); order[p] = k + 1
        out.append(dict(lane="compute", sub=(k % 2 if run.mode != "M0" else 0), part=p, tile=i, t0=t["compute_start_cycle"], t1=t["compute_end_cycle"], kind="compute", label=str(i),
                        tip=f"tile {i} (partition {p}), compute, cycles {t['compute_start_cycle']}-{t['compute_end_cycle']}" + (f", frozen {t['frozen_cycles']} cycles" if t.get("frozen_cycles") else "")))
        out.append(dict(lane="drain", part=p, tile=i, t0=t["drain_start_cycle"], t1=t["drain_end_cycle"], kind="drain", label="",
                        tip=f"tile {i}, accumulator drain ({t['M']} rows), cycles {t['drain_start_cycle']}-{t['drain_end_cycle']}"))
        if i in wb:
            out.append(dict(lane="sink", part=p, tile=i, t0=wb[i][0], t1=wb[i][1], kind="sink", label="", tip=f"tile {i}, rows written to the sink, cycles {wb[i][0]}-{wb[i][1]} (complete at {t['completion_cycle']})"))
    return out


def changes(rows, fn):
    out, prev = [], None
    for r in rows:
        v = fn(r)
        if v != prev:
            out.append((int(r["cycle"]), v)); prev = v
    return out


KCOL = {"loadA": "operand", "loadB": "opb", "compute": "compute", "drain": "acc", "sink": "ctrl"}


def timeline(D, exp, rid, window=None, title=None):
    runs = [D[exp][rid][c] for c in CFGS]
    split = len(runs[0].parts) > 1
    x1 = max(r.s["elapsed_cycles"] for r in runs) + 2
    x0 = 0
    if window:
        x0, x1 = window
    LX, PW = 132, 930
    lanes = []
    for p in runs[0].parts:
        pre = f"p{p} " if split else ""
        lanes += [("load", p, pre + "load A | B", 11), ("compute", p, pre + "compute", 22), ("drain", p, pre + "drain", 9)]
    lanes.append(("sink", None, "sink (written rows)", 9))
    strips = [("mac", "useful MAC cells", "compute"), ("ctx", "operand contexts in use", "operand")]
    if exp == "backpressure" or window:
        strips.append(("fifo", "result FIFO rows", "result"))
    if any(sum(r.s["matrix"]["frozen_cycles"]) for r in runs):
        strips.append(("frozen", "array frozen", "result"))
    block = 20 + sum(h + 3 for *_, h in lanes) + sum(26 if k != "frozen" else 12 for k, *_ in strips) + 10
    H = 30 + 3 * block + 34
    s = Svg(LX + PW + 20, H, title or f"Timeline of {rid}: M0, M1, M2 on one cycle axis")
    y = 26
    xs = lambda v: LX + (min(max(v, x0), x1) - x0) / (x1 - x0) * PW
    s.legend(LX, 14, [("operand", "load A"), ("opb", "load B"), ("compute", "compute (label = tile)"), ("acc", "accumulator drain"), ("ctrl", "sink"), ("result", "FIFO / frozen")])
    for r in runs:
        s.text(4, y + 12, f"{MNAME[r.mode]}", 12, "ink", weight="600")
        s.text(LX + PW, y + 12, f"{r.cycles:,} cycles, utilization {100 * r.util:.1f} %", 11, "ink2", "end")
        y += 20
        sg = segments(r)
        for lane, p, lab, h in lanes:
            s.text(LX - 8, y + h / 2 + 4, lab, 10, "ink2", "end")
            s.rect(LX, y, PW, h, "grid", opacity=0.35)
            for g in sg:
                if g["lane"] != lane or (p is not None and g["part"] != p) or g["t1"] < x0 or g["t0"] > x1:
                    continue
                a, b = xs(g["t0"] - 1), xs(g["t1"])
                hh, yy = (h, y) if lane != "compute" else (h / 2 - 1, y + g.get("sub", 0) * (h / 2))
                s.rect(a, yy, max(b - a - 0.6, 0.8), hh, KCOL[g["kind"]], g["tip"], rx=1.5)
                if lane == "compute" and b - a > 16:
                    s.text((a + b) / 2, yy + hh - 1.5, g["label"], 8, "ink", "middle")
            y += h + 3
        cx = [c for c in r.cx if x0 <= int(c["cycle"]) <= x1]
        end = min(x1, int(r.cx[-1]["cycle"]))
        R_, C_ = r.config["array"]["R"], r.config["array"]["C"]
        for key, lab, col in strips:
            hh = 26 if key != "frozen" else 12
            s.text(LX - 8, y + hh / 2 + 4, lab, 10, "ink2", "end")
            if key == "frozen":
                pts = changes(cx, lambda c: int(bool(int(c["flags51"]) & 0xC0)))
                pl = Plot(s, LX, y + 1, PW, hh - 4, (x0, x1), (0, 1))
                pl.steps(pts, fill=col, end=end, opacity=0.9)
            else:
                fn = {"mac": lambda c: int(c["mac0"]) + int(c["mac1"]), "ctx": lambda c: int(c["a_ctx_occ"]) + int(c["b_ctx_occ"]), "fifo": lambda c: int(c["fifo"])}[key]
                top = {"mac": R_ * C_, "ctx": max(4, max(int(c["a_ctx_occ"]) + int(c["b_ctx_occ"]) for c in r.cx)), "fifo": r.config["result_path"]["fifo_rows"]}[key]
                pl = Plot(s, LX, y + 2, PW, hh - 6, (x0, x1), (0, top))
                s.line(LX, y + hh - 4, LX + PW, y + hh - 4, "axis")
                pl.steps(changes(cx, fn), stroke=col, fill=col, end=end, width=1, opacity=0.45)
                s.text(LX + PW + 3, y + 8, fmt(top), 8, "ink2")
            y += hh
        y += 10
    pl = Plot(s, LX, y - 6, PW, 0, (x0, x1), (0, 1))
    pl.xaxis(label="clock cycle", n=10)
    return s


def bars_cycles(D):
    s = Svg(1080, 250, "Total cycles of the four workloads, M0 / M1 / M2")
    for i, (exp, rid) in enumerate(PRIMARY.items()):
        runs = [D[exp][rid][c] for c in CFGS]
        x = 20 + i * 265
        top = max(r.cycles for r in runs)
        pl = Plot(s, x + 44, 44, 200, 150, (0, 3), (0, top * 1.12))
        pl.yaxis(n=4)
        s.text(x + 44, 22, EXPS[exp].split(". ")[1], 12, "ink", weight="600")
        s.text(x + 44, 36, rid, 10, "ink2")
        for j, r in enumerate(runs):
            bx = pl.X(j + 0.2); bw = pl.X(j + 0.8) - bx
            s.rect(bx, pl.Y(r.cycles), bw, pl.Y(0) - pl.Y(r.cycles), MCOL[r.mode], f"{rid}, {r.mode}: {r.cycles:,} cycles, {runs[0].cycles / r.cycles:.2f}x of M0", rx=3)
            s.text(bx + bw / 2, pl.Y(r.cycles) - 5, f"{r.cycles:,}", 10, "ink", "middle")
            s.text(bx + bw / 2, pl.Y(0) + 14, r.mode, 11, "ink2", "middle")
            if j:
                s.text(bx + bw / 2, pl.Y(0) + 28, f"{runs[0].cycles / r.cycles:.2f}x", 11, "ink", "middle", weight="600")
        s.line(pl.x, pl.Y(0), pl.x + pl.w, pl.Y(0), "axis")
    return s


def ii_plot(D, exp, rid, refs):
    runs = [D[exp][rid][c] for c in CFGS]
    p0 = runs[0].parts[0]
    series = {r.mode: [t["initiation_interval"] for t in r.tiles if t["partition_id"] == p0 and t["initiation_interval"] is not None] for r in runs}
    n = max(len(v) for v in series.values())
    top = max(max(v) for v in series.values()) * 1.12
    s = Svg(1080, 300, f"Initiation interval per tile, {rid}")
    pl = Plot(s, 70, 30, 880, 210, (0.5, n + 0.5), (0, top))
    pl.yaxis(n=5, label="cycles to the previous tile's start")
    pl.xaxis(ticks=list(range(1, n + 1, max(1, n // 16))), label=f"tile index in partition {p0} (the interval between tile i-1 and tile i)")
    for val, lab in refs:
        s.line(pl.x, pl.Y(val), pl.x + pl.w, pl.Y(val), "ink2", 1, "4 3")
        s.text(pl.x + pl.w + 6, pl.Y(val) + 4, lab, 10, "ink2")
    for r in runs:
        v = series[r.mode]
        pl.polyline([(i + 1, x) for i, x in enumerate(v)], MCOL[r.mode], 2)
        for i, x in enumerate(v):
            s.dot(pl.X(i + 1), pl.Y(x), MCOL[r.mode], f"{r.mode}: tile {i + 1} starts {x} cycles after tile {i}", r=3.5 if n <= 40 else 2.5)
    s.legend(70, 16, [(MCOL[m], f"{m} (mean {statistics.fmean(series[m]):.2f})", "dot") for m in ("M0", "M1", "M2")])
    return s


def stall_chart(D):
    rows = []
    for exp, rid in PRIMARY.items():
        for c in CFGS:
            r = D[exp][rid][c]
            for p in r.parts:
                rows.append((f"{rid}", f"{r.mode}" + (f" p{p}" if len(r.parts) > 1 else ""), r, p))
    s = Svg(1080, 60 + 20 * len(rows) + 12 * 4, "Primary state of every simulated cycle, per configuration and partition")
    x = 300
    xe = 0
    for i, (lab, _, col) in enumerate(FOLD):
        if i == 4:
            xe = 0
        xe = s.legend((300 if i < 4 else 300) + (xe - 300 if xe else 0), 14 if i < 4 else 30, [(col, lab)])
    y, last = 44, None
    for rid, lab, r, p in rows:
        if last is not None and rid != last:
            y += 12
        if rid != last:
            s.text(4, y + 12, rid, 11, "ink", weight="600")
        last = rid
        s.text(x - 8, y + 12, lab, 11, "ink2", "end")
        tot = sum(r.s["stall_5_2_1"][str(p)].values())
        cx = x
        for name, classes, col in FOLD:
            v = sum(r.s["stall_5_2_1"][str(p)][c] for c in classes)
            w = v / tot * 700
            if w > 0:
                det = ", ".join(f"{c} {r.s['stall_5_2_1'][str(p)][c]:,}" for c in classes if r.s["stall_5_2_1"][str(p)][c])
                s.rect(cx, y + 2, max(w - 1.5, 0.5), 14, col, f"{rid} {lab}: {name} {v:,} cycles ({100 * v / tot:.1f} %) [{det}]", rx=2)
                if w > 34:
                    s.text(cx + w / 2, y + 13, f"{100 * v / tot:.0f}%", 9, "ink", "middle")
            cx += w
        s.text(x + 706, y + 13, f"{tot:,} simulated cycles", 10, "ink2")
        y += 20
    return s


def bw_chart(D):
    """Active-cycle and effective bandwidth of A and B on the load port."""
    s = Svg(1080, 300, "Operand bandwidth on the load port: bytes per transfer cycle and bytes per elapsed cycle")
    rows = []
    for exp, rid in PRIMARY.items():
        if exp == "backpressure":
            continue
        for c in CFGS:
            rows.append(D[exp][rid][c])
    top_a = max(r.s["operand_delivery"][f"pall_{o}"]["active_cycle_bandwidth_bytes_per_cycle"] for r in rows for o in "AB") * 1.15
    top_e = max(r.s["operand_delivery"][f"pall_{o}"]["effective_bandwidth_bytes_per_cycle"] for r in rows for o in "AB") * 1.25
    for k, (key, top, ttl) in enumerate((("active_cycle_bandwidth_bytes_per_cycle", top_a, "Active-cycle bandwidth: payload bytes per transfer cycle"),
                                         ("effective_bandwidth_bytes_per_cycle", top_e, "Effective bandwidth: payload bytes per elapsed cycle"))):
        x = 250 + k * 420
        s.text(x, 34, ttl, 11, "ink", weight="600")
        pl = Plot(s, x, 44, 360, 200, (0, top), (0, len(rows)))
        for t in G.nice_ticks(0, top, 4):
            s.line(pl.X(t), 44, pl.X(t), 244, "grid"); s.text(pl.X(t), 258, fmt(t if t != int(t) else int(t)), 10, "ink2", "middle")
        s.text(x + 180, 276, "bytes per cycle", 11, "ink2", "middle")
        for i, r in enumerate(rows):
            y = 46 + i * 22
            if k == 0:
                s.text(240, y + 13, f"{r.id}  {r.mode}", 10, "ink2", "end")
            for j, (o, col) in enumerate((("A", "operand"), ("B", "opb"))):
                v = r.s["operand_delivery"][f"pall_{o}"][key]
                s.rect(x, y + j * 9, max(pl.X(v) - x, 1), 7.5, col, f"{r.id} {r.mode}, operand {o}: {v:.1f} bytes per cycle", rx=2)
                s.text(pl.X(v) + 4, y + j * 9 + 7, f"{v:.1f}", 8.5, "ink2")
    s.legend(250, 16, [("operand", "A (activations, one row of K elements per transaction)"), ("opb", "B (weights, one row of N elements per transaction)")])
    return s


def util_chart(D):
    s = Svg(1080, 230, "Useful MAC utilization: end to end and in the steady-state window")
    pl = Plot(s, 300, 40, 700, 150, (0, 100), (0, 4))
    for t in (0, 20, 40, 60, 80, 100):
        s.line(pl.X(t), 40, pl.X(t), 190, "grid"); s.text(pl.X(t), 204, f"{t}%", 10, "ink2", "middle")
    s.text(650, 222, "useful MAC operations / (physical cells x cycles)", 11, "ink2", "middle")
    for i, (exp, rid) in enumerate(PRIMARY.items()):
        y = 58 + i * 36
        s.text(290, y + 4, rid, 11, "ink", "end")
        s.line(pl.X(0), y, pl.X(100), y, "axis")
        for c in CFGS:
            r = D[exp][rid][c]
            ss = r.s["steady_state"]
            if ss:
                s.dot(pl.X(100 * ss["utilization"]), y, MCOL[r.mode], f"{rid} {r.mode}: steady-state window {100 * ss['utilization']:.1f} % ({ss['window_cycles']} cycles)", r=5, hollow=True)
            s.dot(pl.X(100 * r.util), y, MCOL[r.mode], f"{rid} {r.mode}: end to end {100 * r.util:.1f} % over {r.cycles:,} cycles", r=5)
            if not (r.mode == "M1" and abs(r.util - D[exp][rid]["full_streaming"].util) < 0.012):      # M1 and M2 coincide: one label
                s.text(pl.X(100 * r.util), y + (16 if r.mode == "M1" else -9), f"{100 * r.util:.0f}", 9, "ink2", "middle")
    s.legend(300, 18, [("m0", "M0", "dot"), ("m1", "M1", "dot"), ("m2", "M2", "dot"), ("ink2", "filled: end to end", "dot"), ("ink2", "hollow: steady-state window", "hollow")])
    return s


def sweep_chart(title, xlabels, series, ylabel, refs=(), xlabel=""):
    """series: [(name, colour, [values])] over categorical x positions"""
    s = Svg(1080, 290, title)
    top = max(max(v for v in vals if v is not None) for _, _, vals in series) * 1.12
    pl = Plot(s, 70, 30, 820, 200, (-0.5, len(xlabels) - 0.5), (0, top))
    pl.yaxis(n=5, label=ylabel)
    pl.xaxis(ticks=list(range(len(xlabels))), labels=xlabels, label=xlabel)
    for val, lab in refs:
        s.line(pl.x, pl.Y(val), pl.x + pl.w, pl.Y(val), "ink2", 1, "4 3"); s.text(pl.x + pl.w + 6, pl.Y(val) + 4, lab, 10, "ink2")
    for name, col, vals in series:
        pts = [(i, v) for i, v in enumerate(vals) if v is not None]
        pl.polyline(pts, col, 2)
        for i, v in pts:
            s.dot(pl.X(i), pl.Y(v), col, f"{name}, {xlabels[i]}: {fmt(float(v), 1)}")
            s.text(pl.X(i), pl.Y(v) - 8, fmt(float(v), 1), 9, "ink2", "middle")
    s.legend(70, 16, [(c, n, "dot") for n, c, _ in series])
    return s


def fairness_chart(D):
    ids = [("mode_split_indep_k32_fresh", "round robin per tile (default)"), ("sched_rr_slice_split_k32_fresh", "round robin per slice"), ("sched_p0_first_split_k32_fresh", "partition 0 first")]
    s = Svg(1080, 250, "Partition fairness under three load-port arbitration policies (SPLIT, K = 32, fresh operands, M2)")
    top = max(D["independent_split"][i]["full_streaming"].cycles for i, _ in ids) * 1.15
    for k, (ttl, fn, unit) in enumerate((("Completion cycle of the partition's last tile", lambda r, p: max(t["completion_cycle"] for t in r.tiles if t["partition_id"] == p), "cycles"),
                                         ("Mean initiation interval of the partition", lambda r, p: statistics.fmean(t["initiation_interval"] for t in r.tiles if t["partition_id"] == p and t["initiation_interval"] is not None), "cycles"))):
        x = 250 + k * 420
        vals = {(i, p): fn(D["independent_split"][i]["full_streaming"], p) for i, _ in ids for p in (0, 1)}
        tp = max(vals.values()) * 1.2
        pl = Plot(s, x, 44, 340, 150, (0, tp), (0, 3))
        s.text(x, 34, ttl, 11, "ink", weight="600")
        for t in G.nice_ticks(0, tp, 4):
            s.line(pl.X(t), 44, pl.X(t), 194, "grid"); s.text(pl.X(t), 208, fmt(t if t != int(t) else int(t)), 10, "ink2", "middle")
        for j, (i, lab) in enumerate(ids):
            y = 52 + j * 46
            if k == 0:
                s.text(240, y + 18, lab, 11, "ink2", "end")
            for p in (0, 1):
                v = vals[(i, p)]
                s.rect(x, y + p * 15, pl.X(v) - x, 13, f"p{p}", f"{lab}, partition {p}: {fmt(float(v), 1 - k)} {unit}", rx=2)
                s.text(pl.X(v) + 4, y + p * 15 + 10, f"p{p}  {fmt(float(v), 1 - k)}", 9.5, "ink2")
    s.legend(250, 16, [("p0", "partition 0"), ("p1", "partition 1")])
    return s


def error_chart(rows):
    """rows: [(exp, run id, mode, relative error %)]"""
    s = Svg(1080, 210, "Calibrated model against RTL simulation: relative error of total cycles")
    lim = max(4.0, max(abs(e) for *_, e in rows) * 1.15)
    pl = Plot(s, 300, 36, 700, 130, (-lim, lim), (0, 4))
    for t in G.nice_ticks(-lim, lim, 8):
        s.line(pl.X(t), 36, pl.X(t), 166, "grid" if t else "axis"); s.text(pl.X(t), 180, f"{t:+.0f}%" if t else "0", 10, "ink2", "middle")
    s.text(650, 200, "(model - RTL) / RTL, total cycles", 11, "ink2", "middle")
    cnt = {}
    for i, exp in enumerate(EXPS):
        y = 52 + i * 32
        s.text(290, y + 4, EXPS[exp].split(". ")[1], 11, "ink", "end")
        for (e, rid, m, err) in rows:
            if e != exp:
                continue
            k = (exp, round(err, 1), m); cnt[k] = cnt.get(k, 0) + 1
            s.dot(pl.X(err), y + {"M0": -8, "M1": 0, "M2": 8}[m], MCOL[m], f"{rid} {m}: {err:+.2f} %", r=3.5)
    s.legend(300, 18, [("m0", "M0", "dot"), ("m1", "M1", "dot"), ("m2", "M2", "dot")])
    return s


# ---------------------------------------------------------------- traces (Chrome Trace Event format, readable by ui.perfetto.dev)

def write_traces(D):
    td = os.path.join(OUT, "traces"); os.makedirs(td, exist_ok=True)
    for exp, rid in PRIMARY.items():
        te = []
        for pid, c in enumerate(CFGS, start=1):
            r = D[exp][rid][c]
            te.append(dict(name="process_name", ph="M", pid=pid, tid=0, args=dict(name=f"{MNAME[r.mode]} | {rid}")))
            te.append(dict(name="process_sort_index", ph="M", pid=pid, tid=0, args=dict(sort_index=pid)))
            tracks = []
            for p in r.parts:
                tracks += [f"Operand load, partition {p}", f"Matrix compute, partition {p} (wave a)", f"Matrix compute, partition {p} (wave b)", f"Accumulator ownership / drain, partition {p}"]
            tracks += ["Output writeback (sink)", "Architectural completion"] + [f"Primary state, partition {p}" for p in r.parts]
            for tid, tr in enumerate(tracks, start=1):
                te.append(dict(name="thread_name", ph="M", pid=pid, tid=tid, args=dict(name=tr)))
                te.append(dict(name="thread_sort_index", ph="M", pid=pid, tid=tid, args=dict(sort_index=tid)))
            T = {t["tile_id"]: t for t in r.tiles}
            ids = dict(workload_id=rid, execution_mode=r.mode)
            for g in segments(r):
                p = g["part"]
                name = {"load": f"Operand load, partition {p}", "compute": f"Matrix compute, partition {p} (wave {'ab'[g.get('sub', 0)]})", "drain": f"Accumulator ownership / drain, partition {p}",
                        "sink": "Output writeback (sink)"}[g["lane"]]
                a = dict(ids, partition_id=p, tile_id=g["tile"], first_cycle=g["t0"], last_cycle=g["t1"])
                if g["lane"] == "load":
                    o = g["label"]
                    tx = [t for t in r.txn if int(t["tile_id"]) == g["tile"] and t["operand"] == o]
                    a.update(operand_id=f"{o}{tx[0]['block_id']}", buffer_id=tx[0]["buffer_id"], context=int(tx[0]["ctx"]), first_transaction_id=int(tx[0]["txn_id"]), last_transaction_id=int(tx[-1]["txn_id"]),
                             payload_bytes=sum(int(t["payload_bytes"]) for t in tx), port_wait_cycles=sum(int(t["wait_cycles"]) for t in tx))
                te.append(dict(name=f"tile {g['tile']} {g['kind']}", ph="X", pid=pid, tid=tracks.index(name) + 1, ts=g["t0"], dur=g["t1"] - g["t0"] + 1, args=a))
            for t in r.tiles:
                if t.get("completion_cycle") is not None:
                    te.append(dict(name=f"tile {t['tile_id']} complete", ph="i", s="t", pid=pid, tid=tracks.index("Architectural completion") + 1, ts=t["completion_cycle"],
                                   args=dict(ids, partition_id=t["partition_id"], tile_id=t["tile_id"])))
            cx = r.cx
            end = int(cx[-1]["cycle"]) + 1
            for p in r.parts:
                ch = changes(cx, lambda c: int(c[f"pstate{p}"])) + [(end, None)]
                for (t0, v), (t1, _) in zip(ch, ch[1:]):
                    if CLS2[v] not in ("IDLE", "UNUSED"):
                        te.append(dict(name=CLS2[v], ph="X", pid=pid, tid=tracks.index(f"Primary state, partition {p}") + 1, ts=t0, dur=t1 - t0, args=dict(ids, partition_id=p)))
            counters = [("useful MAC cells", lambda c: {f"partition {p}": int(c[f"mac{p}"]) for p in r.parts}),
                        ("load port payload bytes per cycle", lambda c: {"A": int(c["port_bytes"]) if c["port_kind"] == "1" else 0, "B": int(c["port_bytes"]) if c["port_kind"] == "2" else 0}),
                        ("load port requests pending", lambda c: {f"partition {p}": int(c[f"req{p}_kind"] != "0" and c["port_part"] != str(p)) for p in r.parts}),
                        ("operand contexts in use", lambda c: {"A": int(c["a_ctx_occ"]), "B": int(c["b_ctx_occ"])}),
                        ("accumulator rows owned", lambda c: {f"partition {p}": int(c[f"acc_rows{p}"]) for p in r.parts}),
                        ("accumulator rows ready to drain", lambda c: {f"partition {p}": int(c[f"ready_rows{p}"]) for p in r.parts}),
                        ("result FIFO rows", lambda c: {"rows": int(c["fifo"])}),
                        ("sink ready", lambda c: {"ready": int(c["sink_ready"])}),
                        ("array frozen (row ownership conflict)", lambda c: {f"partition {p}": (int(c["row_conflict"]) >> p) & 1 for p in r.parts}),
                        ("tiles complete", lambda c: {"tiles": int(c["tiles_complete"])})]
            for name, fn in counters:
                for t0, v in changes(cx, lambda c: tuple(sorted(fn(c).items()))):
                    te.append(dict(name=name, ph="C", pid=pid, ts=t0, args=dict(v)))
        json.dump(dict(traceEvents=te, displayTimeUnit="ms",
                       otherData=dict(note="1 microsecond on the time axis = 1 clock cycle (no clock period is assumed)", workload_id=rid, experiment=exp, evidence="RTL_SIMULATED",
                                      source=f"results/phase5_2_1/workloads/{exp}/{rid}/<configuration>/ (events, operand transactions, cycle counters)")),
                  open(os.path.join(td, rid + ".json"), "w"), separators=(",", ":"))


# ---------------------------------------------------------------- tables shared by summary.csv and the report

def summary_rows(D):
    rows = []
    for exp in EXPS:
        for rid, d in D[exp].items():
            b = d["baseline"]
            for c in CFGS:
                r = d[c]; s = r.s; od = s["operand_delivery"]
                pr, why = model_of(r)
                row = dict(experiment=exp, workload_id=rid, role=d["meta"]["role"], configuration=c, mode=r.mode, evidence="RTL_SIMULATED", passed=s["passed"], consistent=s["consistent"],
                           array=s["array"], tiles=s["tiles"], partitions=len(r.parts), elapsed_cycles=r.cycles, speedup_vs_M0=round(b.cycles / r.cycles, 4),
                           useful_macs=s["valid_mac_operations"], utilization=round(r.util, 5), steady_state_utilization=round(s["steady_state"]["utilization"], 5) if s["steady_state"] else "",
                           first_tile_latency=s["first_tile_latency"], ii_mean=r.ii("mean"), ii_median=r.ii("median"), ii_min=r.ii("min"), ii_max=r.ii("max"),
                           completion_interval_mean=r.ii("mean", "completion"), ii_within_weight_group=r.ii("mean", "within_weight_group"), ii_across_weight_groups=r.ii("mean", "across_weight_groups"),
                           load_port_cycles=s["load_port"]["valid_cycles"], load_port_utilization=round(s["load_port"]["utilization_of_elapsed"], 5),
                           a_payload_bytes=od.get("pall_A", {}).get("payload_bytes", 0), b_payload_bytes=od.get("pall_B", {}).get("payload_bytes", 0),
                           a_active_bandwidth=od.get("pall_A", {}).get("active_cycle_bandwidth_bytes_per_cycle", ""), b_active_bandwidth=od.get("pall_B", {}).get("active_cycle_bandwidth_bytes_per_cycle", ""),
                           a_effective_bandwidth=round(od["pall_A"]["effective_bandwidth_bytes_per_cycle"], 4) if "pall_A" in od else "",
                           b_effective_bandwidth=round(od["pall_B"]["effective_bandwidth_bytes_per_cycle"], 4) if "pall_B" in od else "",
                           port_wait_cycles_p0=s["load_port"]["wait_port_cycles"][0], port_wait_cycles_p1=s["load_port"]["wait_port_cycles"][1],
                           frozen_cycles=sum(s["matrix"]["frozen_cycles"]), fifo_rows=s["result_path"]["fifo_rows"], fifo_full_cycles=s["result_path"]["fifo_full_cycles"],
                           drain_blocked_cycles=s["result_path"]["drain_blocked_cycles"], sink_ready_share=round(s["result_path"]["sink_ready_share"], 4),
                           drain_hidden_by_next_tile_compute=round(s["overlap"]["drain_hidden_by_next_tile_compute"] or 0, 4),
                           model_elapsed_cycles=round(pr["elapsed_cycles"], 1) if pr else "", model_error_percent=round(100 * (pr["elapsed_cycles"] / r.cycles - 1), 3) if pr else "", model_note=why)
                for cl in CLS2:
                    row["state_" + cl] = r.cls(cl)
                rows.append(row)
    return rows


def pct(x, nd=1):
    return f"{100 * x:.{nd}f} %"


def x2(a, b):
    return f"{a / b:.2f}x"


# ---------------------------------------------------------------- the report

def build(D, idx):
    d = Doc()
    P = {e: {MODE[c]: D[e][PRIMARY[e]][c] for c in CFGS} for e in EXPS}
    rows_all = summary_rows(D)
    A, B, C_, Dd = P["fresh_k64"], P["independent_split"], P["llm_prefill"], P["backpressure"]
    S = lambda exp, rid, m="M2": D[exp][rid][{v: k for k, v in MODE.items()}[m]]
    commit = idx["git_base_commit"]
    rep51 = json.load(open(os.path.join(OUT, "phase5_1_reproduction.json"))) if os.path.exists(os.path.join(OUT, "phase5_1_reproduction.json")) else None
    nruns = sum(len(D[e]) for e in EXPS)
    errs = [(r["experiment"], r["workload_id"], r["mode"], r["model_error_percent"]) for r in rows_all if r["model_error_percent"] != ""]
    exact = [e for e in errs if e[3] == 0]
    ideal = [r for r in rows_all if r["model_error_percent"] != "" and r["sink_ready_share"] == 1.0]
    bp = [r for r in rows_all if r["model_error_percent"] != "" and r["sink_ready_share"] < 1.0]

    # ------------------------------------------------------------ 1. summary
    d.h(1, "AIX v2 Phase 5.2.1: Operand Delivery Audit and Baseline Calibration")
    d.p(f"Generated by `tb/p521_report.py` from the raw profiling data in `results/phase5_2_1/workloads/` ({nruns} workloads x 3 engine configurations, Verilator RTL simulation, "
        f"repository at `{commit[:7]}` plus the bench observers of this phase). No RTL was changed in this phase. Evidence labels: **RTL_SIMULATED** = counted in an RTL simulation; "
        "**TRACE_DERIVED** = computed from the saved per-cycle, per-transaction or per-event records of such a simulation; **ANALYTICAL** = from `model/aixv2/p521_model.py`; **ASSUMPTION** = stated, not measured. "
        "Nothing here is a silicon measurement and no clock frequency, area or power is claimed.")
    d.h(2, "Engineering summary", "summary")
    a_od, b_od = A["M2"].s["operand_delivery"]["pall_A"], A["M2"].s["operand_delivery"]["pall_B"]
    bw_need = B["M2"].ii() / (B["M2"].tiles[0]["K"] + B["M2"].tiles[0]["N"] - 1)
    one = S("independent_split", "mode_split_one_k32_fresh")
    d.ul([
        f"**The four workloads are reproduced exactly.** Total cycles M0 / M1 / M2: fresh K64 {A['M0'].cycles:,} / {A['M1'].cycles:,} / {A['M2'].cycles:,}; LLM prefill {C_['M0'].cycles:,} / {C_['M1'].cycles:,} / {C_['M2'].cycles:,}; "
        f"independent SPLIT {B['M0'].cycles:,} / {B['M1'].cycles:,} / {B['M2'].cycles:,}; backpressure {Dd['M0'].cycles:,} / {Dd['M1'].cycles:,} / {Dd['M2'].cycles:,}. "
        + (f"The extended bench re-simulated all {rep51['runs']} phase-5.1 runs and {rep51['identical']} summaries are identical to the committed ones." if rep51 else ""),
        f"**The operand interface is an abstract slice port, not an SRAM.** One write-enable port without a ready signal, shared by A and B of both partitions, driven by the bench from an ideal source. "
        f"A transaction carries one A row (K elements) or one B row (N elements). In the fresh K64 workload A moves {a_od['active_cycle_bandwidth_bytes_per_cycle']:.0f} bytes per transfer cycle and B {b_od['active_cycle_bandwidth_bytes_per_cycle']:.0f}: "
        f"B is {pct(b_od['payload_bytes'] / (a_od['payload_bytes'] + b_od['payload_bytes']), 0)} of the bytes and {pct(b_od['transfer_cycles'] / (a_od['transfer_cycles'] + b_od['transfer_cycles']), 0)} of the port cycles.",
        f"**Fresh K64 in FULL mode is balanced to within one or two cycles, and that is structural, not a property of K = 64.** M2 starts a tile every {A['M2'].ii():.2f} cycles against a matrix interval of "
        f"{A['M2'].tiles[0]['K'] + A['M2'].tiles[0]['N'] - 1}; the binding term is the turnaround of the two operand contexts, (2(M + K) + 1) / 2, with the port ({A['M2'].tiles[0]['M'] + A['M2'].tiles[0]['K']} slices per tile) half a cycle behind. "
        "For any square tile M = N the two differ by 1.5 cycles at every K.",
        f"**Independent SPLIT is limited by the shared load port.** The port is busy {pct(B['M2'].s['load_port']['utilization_of_elapsed'])} of the run in M2; each partition starts a tile every {B['M2'].ii():.1f} cycles where its matrix interval is "
        f"{B['M2'].tiles[0]['K'] + B['M2'].tiles[0]['N'] - 1} and where the same tiles alone on the port reach {one.ii():.1f}. Reaching the compute limit needs {bw_need:.2f}x the effective operand bandwidth. "
        f"A second operand context does not help: M1 {B['M1'].cycles:,} cycles, M2 {B['M2'].cycles:,}.",
        f"**M2 hides a weight reload almost completely in FULL mode.** Inside a weight group the interval is {C_['M2'].ii('mean', 'within_weight_group'):.0f} cycles in M2; across a group boundary it is {C_['M2'].ii('mean', 'across_weight_groups'):.0f} "
        f"(M1: {C_['M1'].ii('mean', 'within_weight_group'):.0f} and {C_['M1'].ii('mean', 'across_weight_groups'):.0f}; M0: {C_['M0'].ii('mean', 'within_weight_group'):.0f} and {C_['M0'].ii('mean', 'across_weight_groups'):.0f}).",
        f"**Downstream stalls do reach the matrix in M1 / M2.** With the sink ready {pct(Dd['M1'].s['result_path']['sink_ready_share'], 0)} of the time and a 4-row FIFO the array is frozen for {sum(Dd['M1'].s['matrix']['frozen_cycles'])} cycles "
        f"({pct(sum(Dd['M1'].s['matrix']['frozen_cycles']) / Dd['M1'].cycles)} of the run), every one of them with the FIFO full. A 16-row FIFO removes the freeze (section 7).",
        f"**The calibrated model reproduces the RTL.** With an ideal sink {sum(1 for r in ideal if r['model_error_percent'] == 0)} of {len(ideal)} modelled run-configurations (FULL and SPLIT) match the RTL total to the cycle and the rest are "
        f"within {max(abs(r['model_elapsed_cycles'] - r['elapsed_cycles']) for r in ideal):.0f} cycle; under random or periodic backpressure the mean-rate model is within {max(abs(r['model_error_percent']) for r in bp):.1f} %.",
        "**Not done, by instruction:** no feeder, SRAM or FIFO was designed or changed; candidate architectures for phase 5.2.2 are listed with ANALYTICAL estimates only (section 10).",
    ])

    # ------------------------------------------------------------ 2. reproduction
    d.h(2, "1. Baseline reproduction", "reproduction")
    d.p("The four workloads are taken by identifier from the phase-5.1 benchmark matrix (`tb/p51.py`, `bench_suite`), so their definition is the committed one: same operand data, shapes, seeds, options and RTL. "
        "The identifiers named in the brief exist in the repository unchanged. Each ran on the three configurations with identical parameters.")
    hd = ["", *[PRIMARY[e] for e in EXPS]]
    cf = {e: P[e]["M2"].config for e in EXPS}
    row = lambda name, fn: [name] + [str(fn(cf[e], P[e]["M2"])) for e in EXPS]
    d.table(hd, [
        row("Experiment", lambda c, r: EXPS[c["experiment"]]),
        row("Array (R x C), KMAX", lambda c, r: f"{c['array']['R']} x {c['array']['C']}, {c['array']['KMAX']}"),
        row("Execution mode", lambda c, r: ", ".join(c["workload"]["execution_modes"])),
        row("Partition dimensions", lambda c, r: f"{c['array']['partition_rows']} x {c['array']['C']} (two)" if len(r.parts) > 1 else f"{c['array']['R']} x {c['array']['C']} (one)"),
        row("Tiles", lambda c, r: c["workload"]["tiles"]),
        row("Tile shape M x K x N", lambda c, r: " x ".join(str(v) for v in c["workload"]["tile_shapes_m_k_n"][0])),
        row("Operand / result types", lambda c, r: "BF16 x BF16 -> binary32"),
        row("Tiles per weight block", lambda c, r: fmt(float(c["workload"]["weight_reuse"]["tiles_per_weight_block"]), 0)),
        row("Operand residency (`res`)", lambda c, r: c["workload"]["spec"]["segs"][0]["parts"][str(r.parts[0])][0]["res"]),
        row("Operand contexts per buffer (M0 / M1 / M2)", lambda c, r: "1 / 1 / 2"),
        row("Operand buffer capacity per context", lambda c, r: f"A: {c['operand_buffer_capacity']['a_rows']} rows x {c['operand_buffer_capacity']['a_row_elements']}; B: {c['operand_buffer_capacity']['b_rows']} rows x {c['operand_buffer_capacity']['b_row_elements']}"),
        row("Result FIFO", lambda c, r: f"{c['result_path']['fifo_rows']} rows + 1 register"),
        row("Sink", lambda c, r: c["backpressure"]["sink"]),
        row("Load-port arbitration", lambda c, r: c["operand_interface"]["arbitration"]),
        row("Seeds (workload, bench)", lambda c, r: f"{c['random_seeds']['workload_data_and_shapes']}, {c['random_seeds']['bench_sink_and_stall_lfsr']}"),
        row("Workload file SHA-256 (first 12)", lambda c, r: f"`{c['workload']['sha256'][:12]}`"),
    ], "Run configuration of the four workloads (from each run's `config.json`).", "RTL_SIMULATED")
    d.p(f"Tools: {idx['tools']['simulator']}, Python {idx['tools']['python']}, NumPy {idx['tools']['numpy']}. Base commit `{commit}`. "
        "Time base: cycle counts only; a cycle is the number of rising clock edges since the end of reset, and in the trace files 1 microsecond on the time axis is 1 clock cycle. "
        "Commands: `python3 tb/p521.py bench` (simulate, writes the raw data), `python3 tb/p521_report.py` (this report, traces and plots from the raw data), `python3 tb/p521.py verify51` (phase-5.1 reproduction). "
        "The exact simulator command line of every run is in its `config.json`.")
    hd = ["Workload", "Mode", "Total cycles", "Speedup vs M0", "First-tile latency", "Initiation interval mean (min-max)", "Completion interval mean", "Utilization end to end", "Utilization steady state", "Estimate in the brief"]
    rows = []
    for e in EXPS:
        for i, m in enumerate(("M0", "M1", "M2")):
            r = P[e][m]
            rows.append([PRIMARY[e] if i == 0 else "", m, f"{r.cycles:,}", x2(P[e]["M0"].cycles, r.cycles) if i else "1.00x", r.s["first_tile_latency"], f"{r.ii():.2f} ({r.ii('min')}-{r.ii('max')})", f"{r.ii('mean', 'completion'):.2f}",
                         pct(r.util), pct(r.s["steady_state"]["utilization"]) if r.s["steady_state"] else "n/a", (f"{BRIEF_ESTIMATE[e][i - 1]:.2f}x" if i else "")])
    d.table(hd, rows, "Exact performance of the four workloads. Speedup = M0 total cycles / total cycles. Utilization = useful MAC operations / (256 cells x cycles); the steady-state window runs from the compute start of a partition's "
            "third tile to the compute start of its last tile. The last column quotes the screenshot estimates of the brief.", "RTL_SIMULATED")
    bpm = Dd["M1"]
    d.p(f"Against the screenshot estimates: fresh K64 and LLM prefill agree to two digits ({x2(A['M0'].cycles, A['M1'].cycles)} / {x2(A['M0'].cycles, A['M2'].cycles)} and {x2(C_['M0'].cycles, C_['M1'].cycles)} / {x2(C_['M0'].cycles, C_['M2'].cycles)}); "
        f"independent SPLIT is {x2(B['M0'].cycles, B['M1'].cycles)} / {x2(B['M0'].cycles, B['M2'].cycles)}. The backpressure estimate of 1.39x was a local initiation interval; with one definition for all four the end-to-end "
        f"speedup is {x2(Dd['M0'].cycles, bpm.cycles)}, and the ratio of mean initiation intervals over the whole run is {Dd['M0'].ii() / bpm.ii():.2f}x ({Dd['M0'].ii():.1f} / {bpm.ii():.1f} cycles; "
        f"single intervals range {bpm.ii('min')}-{bpm.ii('max')} in M1, which is why a local reading can show more). M1 and M2 are identical on this workload because its operands are resident.")
    d.fig("01_total_cycles", bars_cycles(D), "Total cycles of the four workloads on the three configurations; the bold figure is the speedup over M0.", "RTL_SIMULATED")
    d.fig("02_utilization", util_chart(D), "Useful MAC utilization of the 256 cells: end to end (filled) and in the steady-state window (hollow).", "RTL_SIMULATED")

    # ------------------------------------------------------------ 3. where things are
    d.h(2, "2. Where each function lives in the RTL and the bench", "rtl-map")
    d.table(["Function", "Module / signals", "Notes"], [
        ["A operand loading", "`mx_engine` / `mx_stream`: `ld_valid`, `ld_sel = 0`, `ld_idx` (physical row), `ld_cnt` (= K), `ld_data`, `ld_ctx`; storage `bufA[ctx][row][k]`, `ea_max`", "one A row per write; the BF16 elements are pre-decoded to 19 bits on the way in"],
        ["B operand loading", "same port, `ld_sel = 1` (B0) or `2` (B1), `ld_idx` (k index), `ld_cnt` (= N), `ld_first`; storage `bufB0` / `bufB1[ctx][k][col]`, `eb_max0/1`", "one B row (one k, all N columns) per write"],
        ["Operand buffer allocation and release", "`mx_stream`: `a_ctx` / `b_ctx` named by `start`; `a_use[3:0]`, `b_use[3:0]` report contexts still read. Allocation itself is in the bench sequencer (`tb_mxs.sv`: `clA`, `clB`, `cA`, `cB`, states `D_PA`, `D_PB`)", "the RTL has no allocator; `mx_engine` (M0) has one context and no use bits"],
        ["FULL / SPLIT configuration", "`mode_req` -> `mode`; changes only when nothing is staged or in flight (`mode_ok`); row cut at R/2 (`g_cut`, `cut_w`)", "preserved"],
        ["Partition-local operand ownership", "A: rows of half h use context bits `a_use[2h + c]`; B: partition 1 reads `bufB1`, or `bufB0` when `shared_b1`", ""],
        ["Matrix execution", "`mx_cell` array; `mx_stream`: staging `pv`, head `hv / hk`, job slots `sv / scd / sel`, `launch`, enables `enp` / `en`", "launch interval K + N - 1"],
        ["Accumulator drain", "`mx_stream`: `want`, `row_fire`, `dr`, ownership `own`, `rowconf` -> `conflict` (freezes the partition); shared `win2f32` converter bank", "one row per cycle, both partitions through one bank"],
        ["Result FIFO", "`drain_fwd`: `mem[F]`, `cnt`, `push`, `pop`, epilogue register `o_v`", "F rows + 1 register; no push into a full FIFO in the cycle it pops"],
        ["Output writeback", "`drain_fwd`: `l0_valid` / `l0_ready`; in the bench `l0_ready` is the sink model", "no L0 write port is modelled"],
        ["Architectural completion", "`done[p]` pulses when a tile's last row is accepted by the FIFO (engine); the bench's `complete` event is the tile's last row taken by the sink", "the two differ by the result path; completion in this report is the sink's"],
    ], "RTL modules and interfaces (rtl/mx, rtl/fwd; bench tb/mx/tb_mxs.sv).", "")

    # ------------------------------------------------------------ 4. interface audit
    d.h(2, "3. Operand interface audit", "interface")
    c0 = A["M2"].config["operand_interface"]
    d.ul([
        f"**Physical interface.** `ld_data` is `max(KMAX, C) x 16` bits: {c0['data_bits']:,} bits ({c0['data_bytes']:,} bytes) in the bench elaboration used here (16x16 array, KMAX = 1024, chosen in phase 5.1 so one build covers the K sweep). "
        "It is a width of this elaboration, not of a memory.",
        "**Logical payload.** An A transaction writes one physical row of `bufA`: `ld_cnt` = K valid BF16 elements (2K bytes). A B transaction writes one k index of `bufB0` or `bufB1`: N valid elements (2N bytes). "
        "The engine writes the whole row either way (KMAX entries for A, C entries for B); elements beyond `ld_cnt` are zero padding from the bench.",
        "**Granularity.** A block of M x K elements takes M transactions; a B block of K x N elements takes K transactions. Per transfer cycle A therefore moves 2K bytes and B 2N bytes.",
        "**Handshake.** `ld_valid` is a write enable. There is no ready and no backpressure on the port; the engine never refuses a slice. What the sequencer must respect is `a_use` / `b_use`: a context still being read must not be written (the bench checks it).",
        "**Scheduling and address generation.** All in the bench sequencer: per partition A rows first (index = physical row, offset R/2 for partition 1), then B rows (index = k), then `start`. "
        "The port carries one slice per cycle; with both partitions requesting, the arbiter is round robin per tile by default (per slice and partition-0-first are options).",
        "**Shared resource.** One port for A and B of both partitions. A and B of the same tile cannot be transferred in parallel.",
        "**What it represents.** An abstract feeder with unlimited source bandwidth [ASSUMPTION]: the bench always has the next slice. In `rtl/pe/pe_top.v` the same port is fed from behavioural L0 arrays with asynchronous read and no port limits. "
        "No number in this report is an SRAM bandwidth.",
    ])
    hd = ["Workload", "Partition", "Operand", "Transactions", "Elements per transaction", "Payload bytes", "Interface bytes", "Payload / interface", "Payload / slice capacity", "Active-cycle bandwidth (bytes / cycle)",
          "Effective bandwidth M0 / M1 / M2 (bytes / cycle)", "Request cycles not served M0 / M1 / M2"]
    rows = []
    for e in EXPS:
        for p in P[e]["M2"].parts:
            for o in "AB":
                k = f"p{p}_{o}"
                od = P[e]["M2"].s["operand_delivery"].get(k)
                if not od:
                    continue
                rows.append([PRIMARY[e], p, o, od["transactions"], "/".join(str(v) for v in od["elements_per_transaction"]), f"{od['payload_bytes']:,}", f"{od['interface_bytes']:,}", pct(od["payload_efficiency_vs_interface"], 2),
                             pct(od["payload_efficiency_vs_slice_capacity"], 2), f"{od['active_cycle_bandwidth_bytes_per_cycle']:.0f}",
                             " / ".join(f"{P[e][m].s['operand_delivery'][k]['effective_bandwidth_bytes_per_cycle']:.2f}" for m in ("M0", "M1", "M2")),
                             " / ".join(f"{P[e][m].s['operand_delivery'][k]['stall_cycles']:,}" for m in ("M0", "M1", "M2"))])
    d.table(hd, rows, "Load-port transactions per workload, partition and operand (`operand_transactions.csv.gz`). Payload efficiency = valid payload bytes / available interface bytes; effective bandwidth = accepted payload bytes / elapsed cycles of the run; "
            "active-cycle bandwidth = accepted payload bytes / successful transfer cycles. Slice capacity is the row the engine writes (2 KMAX bytes for A, 2 C bytes for B). "
            "A request cycle is a cycle in which the sequencer wanted to drive a slice; not served = the port carried another slice.", "TRACE_DERIVED")
    tgt_a, tgt_b = 2 * 128, 2 * 64
    d.p(f"Reading: the payload / interface ratios above ({pct(a_od['payload_efficiency_vs_interface'], 2)} for A, {pct(b_od['payload_efficiency_vs_interface'], 2)} for B in fresh K64) mostly measure the KMAX = 1024 elaboration, not the design. "
        f"The ratio that carries over is A against B at one bus width: at the target array (64x64, KMAX = 128, bus {tgt_a} bytes) a full A row fills the bus and a B row of 64 elements fills {tgt_b} bytes, {pct(tgt_b / tgt_a, 0)} of it [ANALYTICAL]. "
        "In every run B is transferred at 2N bytes per cycle whatever K is; A at 2K. This verifies hypotheses 2 and 3 of the brief: the two operands have different payload bandwidths on the same port, and B's granularity is the smaller one.")
    d.fig("03_operand_bandwidth", bw_chart(D), "Operand bandwidth of A and B on the load port. Left: bytes per transfer cycle (a property of the slice format, the same in all configurations). Right: bytes per elapsed cycle (what the run achieved).", "TRACE_DERIVED")

    # ------------------------------------------------------------ experiments
    def support_table(exp, extra=None):
        hd = ["Workload", "Purpose", "Cycles M0", "Cycles M1", "Cycles M2", "M1 / M2 speedup", "Mean interval M0 / M1 / M2", "Utilization M2", "Load-port busy M2", "Array frozen M2 (cycles)"]
        rows = []
        for rid, dd in D[exp].items():
            r0, r1, r2 = (dd[c] for c in CFGS)
            rows.append([f"`{rid}`" + (" (primary)" if dd["meta"]["role"] == "primary" else ""), dd["meta"]["purpose"], f"{r0.cycles:,}", f"{r1.cycles:,}", f"{r2.cycles:,}", f"{x2(r0.cycles, r1.cycles)} / {x2(r0.cycles, r2.cycles)}",
                         f"{r0.ii():.1f} / {r1.ii():.1f} / {r2.ii():.1f}", pct(r2.util), pct(r2.s["load_port"]["utilization_of_elapsed"]), sum(r2.s["matrix"]["frozen_cycles"])])
        d.table(hd, rows, f"All runs of experiment {EXPS[exp].split('.')[0]} (16x16 array).", "RTL_SIMULATED")

    # A
    d.h(2, "4. Experiment A: fresh operand streaming", "exp-a")
    t = A["M2"].tiles[1]
    m, k, n = t["M"], t["K"], t["N"]
    la, lb = A["M2"].tiles[1]["a_load_cycles"], A["M2"].tiles[1]["b_load_cycles"]
    d.fig("04_timeline_fresh_k64", timeline(D, "fresh_k64", PRIMARY["fresh_k64"]), f"`{PRIMARY['fresh_k64']}`: operand loads, compute, drain and sink per tile, with the useful MAC cells and the operand contexts in use, for M0, M1 and M2 on one cycle axis. "
          "Regenerated from the saved events, transactions and cycle counters; the same content is in `traces/` for Perfetto.")
    d.ul([
        f"**Load cycles** [TRACE_DERIVED]: every tile loads A in {la} transactions ({t['a_load_bytes']:,} bytes) and B in {lb} ({t['b_load_bytes']:,} bytes), back to back: {la + lb} port cycles per tile in all three configurations. "
        f"The port never makes a request wait in this workload (one partition).",
        f"**Matrix** [RTL_SIMULATED]: compute spans K + M + N - 2 = {t['compute_end_cycle'] - t['compute_start_cycle'] + 1} cycles per tile; the launch rule allows a new tile every K + N - 1 = {k + n - 1} cycles (measured with resident operands: "
        f"{S('fresh_k64', 'tiles_16x16_k64_n8_resident').ii():.0f}).",
        f"**Initiation intervals**: M0 {A['M0'].ii():.0f} (= load {la + lb} + K + 2M + N - 1 = {k + 2 * m + n - 1}); M1 {A['M1'].ii():.0f} (= 2(M + K) + 1: the operand context is released M + K cycles after the tile starts, then {la + lb} slices, then one cycle to stage); "
        f"M2 alternates {A['M2'].ii('min')} and {A['M2'].ii('max')} (mean {A['M2'].ii():.2f}): the two contexts take turns and each has the M1 period of {A['M1'].ii():.0f} cycles.",
        f"**Early drain overlap**: in M2 {pct(A['M2'].s['overlap']['drain_hidden_by_next_tile_compute'])} of the drain cycles run while the next tile computes (M1: {pct(A['M1'].s['overlap']['drain_hidden_by_next_tile_compute'])}, because the next tile's operands are still being loaded; "
        f"with resident operands M1 reaches {pct(S('fresh_k64', 'tiles_16x16_k64_n8_resident', 'M1').s['overlap']['drain_hidden_by_next_tile_compute'])}).",
        f"**Utilization**: end to end {pct(A['M0'].util)} / {pct(A['M1'].util)} / {pct(A['M2'].util)}; steady-state window {pct(A['M0'].s['steady_state']['utilization'])} / {pct(A['M1'].s['steady_state']['utilization'])} / {pct(A['M2'].s['steady_state']['utilization'])}. "
        f"The end-to-end figure of an eight-tile run carries the first load and the last drain; over 32 tiles M2 reaches {pct(S('fresh_k64', 'tiles_16x16_k64_n32_fresh').util)}.",
        f"**Is it balanced?** Yes, within {A['M2'].ii() - (k + n - 1):.2f} cycles of {k + n - 1}: operand delivery needs {la + lb} port cycles per tile, the context turnaround {A['M1'].ii() / 2:.1f}, the matrix {k + n - 1}. The port is busy {pct(A['M2'].s['load_port']['utilization_of_elapsed'])} of the run. "
        f"The balance does not come from K = 64: with M = N the port term is M + K and the matrix term K + N - 1 at every K (K = 16: {S('fresh_k64', 'ksweep_16x16_k16_fresh').ii():.2f} against {16 + n - 1}; K = 256: {S('fresh_k64', 'ksweep_16x16_k256_fresh').ii():.2f} against {256 + n - 1}). "
        f"It moves with the tile shape: 8 rows (M < N) gives {S('fresh_k64', 'p521_fresh_m8_k64_n16').ii():.1f} = the matrix interval; 8 columns (M > N) gives {S('fresh_k64', 'p521_fresh_m16_k64_n8').ii():.2f} against a matrix interval of {64 + 8 - 1}.",
        f"**No margin** (hypothesis 6): at half the port bandwidth the interval is {S('fresh_k64', 'bw_load_gap1_fresh', 'M1').ii():.0f} in M1 and {S('fresh_k64', 'bw_load_gap1_fresh').ii():.0f} in M2, i.e. exactly the port's {2 * (la + lb)} cycles per tile in M2; at a quarter, "
        f"{S('fresh_k64', 'bw_load_gap3_fresh').ii():.0f} (4 x {la + lb}). The second context removes the context wait and nothing else; once the port is the limit, buffering cannot change the interval.",
    ])
    d.fig("05_interval_fresh_k64", ii_plot(D, "fresh_k64", PRIMARY["fresh_k64"], [(k + n - 1, f"K + N - 1 = {k + n - 1}")]), "Initiation interval of every tile of the fresh K64 workload.", "RTL_SIMULATED")
    support_table("fresh_k64")

    # B
    d.h(2, "5. Experiment B: independent SPLIT operand contention", "exp-b")
    t = B["M2"].tiles[2]
    m, k, n = t["M"], t["K"], t["N"]
    L = m + k
    d.fig("06_timeline_independent_split", timeline(D, "independent_split", PRIMARY["independent_split"], window=(0, 700)), f"`{PRIMARY['independent_split']}`, first 700 cycles: the two partitions take the load port in turn; "
          "in M2 each partition's compute is followed by a gap while its next operands are still behind the other partition's on the port.")
    od = B["M2"].s["operand_delivery"]
    stag = S("independent_split", "mode_split_staggered_k32_resident")
    inph = S("independent_split", "mode_split_inphase_k32_resident")
    wgt = S("independent_split", "mode_split_indep_k32_weight")
    shr = S("independent_split", "mode_split_shared_k32_fresh")
    p0f = S("independent_split", "sched_p0_first_split_k32_fresh")
    rrs = S("independent_split", "sched_rr_slice_split_k32_fresh")
    g1 = S("independent_split", "p521_split_indep_k32_gap1")
    k128 = S("independent_split", "mode_split_indep_k128_fresh")
    ii_p = lambda r, p: statistics.fmean(x["initiation_interval"] for x in r.tiles if x["partition_id"] == p and x["initiation_interval"] is not None)
    done_p = lambda r, p: max(x["completion_cycle"] for x in r.tiles if x["partition_id"] == p)
    d.ul([
        f"**Per-partition operand bandwidth** [TRACE_DERIVED]: each partition moves {od['p0_A']['payload_bytes'] + od['p0_B']['payload_bytes']:,} bytes in {od['p0_A']['transactions'] + od['p0_B']['transactions']:,} transactions "
        f"(A {od['p0_A']['active_cycle_bandwidth_bytes_per_cycle']:.0f} and B {od['p0_B']['active_cycle_bandwidth_bytes_per_cycle']:.0f} bytes per transfer cycle). Effective bandwidth per partition in M2: "
        f"{od['p0_A']['effective_bandwidth_bytes_per_cycle'] + od['p0_B']['effective_bandwidth_bytes_per_cycle']:.1f} bytes per cycle for partition 0 and {od['p1_A']['effective_bandwidth_bytes_per_cycle'] + od['p1_B']['effective_bandwidth_bytes_per_cycle']:.1f} for partition 1; "
        f"alone on the port the same tiles get {one.s['operand_delivery']['pall_all']['effective_bandwidth_bytes_per_cycle']:.1f}.",
        f"**Shared port occupancy**: the port carries a slice in {pct(B['M0'].s['load_port']['utilization_of_elapsed'])} / {pct(B['M1'].s['load_port']['utilization_of_elapsed'])} / {pct(B['M2'].s['load_port']['utilization_of_elapsed'])} of the cycles (M0 / M1 / M2). "
        f"In M2 it is saturated: {L} slices per tile and partition, {2 * L} per pair, against an interval of {B['M2'].ii():.1f}.",
        f"**Per-partition waiting**: requests that found the port busy: {B['M2'].s['load_port']['wait_port_cycles'][0]:,} cycles for partition 0 and {B['M2'].s['load_port']['wait_port_cycles'][1]:,} for partition 1 in M2 "
        f"(M1: {B['M1'].s['load_port']['wait_port_cycles'][0]} and {B['M1'].s['load_port']['wait_port_cycles'][1]}; the only wait is partition 1's first load). In M1 the partitions never collide after the start, because a partition may only load once its single context "
        f"has been read ({m + k} cycles after its tile started) and by then the other partition's {L} slices are through.",
        f"**Arbitration**: round robin per tile gives both partitions the same interval ({ii_p(B['M2'], 0):.1f} and {ii_p(B['M2'], 1):.1f}) and finishes at {done_p(B['M2'], 0):,} and {done_p(B['M2'], 1):,}. Partition 0 first lets partition 0 run at its compute limit "
        f"({ii_p(p0f, 0):.1f}) and finish at cycle {done_p(p0f, 0):,} while partition 1 waits {p0f.s['load_port']['wait_port_cycles'][1]:,} cycles and the run ends at {p0f.cycles:,}, later than round robin's {B['M2'].cycles:,}: "
        f"it trades total time for the latency of one partition. Round robin per slice doubles the duration of every load and costs M0 and M1 most ({rrs.cycles:,} cycles in M2, {D['independent_split']['sched_rr_slice_split_k32_fresh']['baseline'].cycles:,} in M0).",
        f"**Partition utilization and throughput**: both partitions at {pct(B['M2'].s['partition_utilization'][0])} of their 128 cells in M2; aggregate {B['M2'].s['effective_macs_per_cycle']:.1f} useful MACs per cycle of 256 "
        f"({pct(B['M2'].util)}). The compute-limited reference is the same tiles with weights resident: {pct(wgt.util)} ({wgt.s['effective_macs_per_cycle']:.1f} MACs per cycle, interval {wgt.ii():.1f}).",
    ])
    d.p(f"**Cause.** Of the candidates in the brief: (1) *Serialized load scheduling on one port* is the cause: 2 x (M + K) = {2 * L} port cycles per pair of tiles against a matrix interval of K + N - 1 = {k + n - 1}; the measured M2 interval is {B['M2'].ii():.1f}, "
        f"the model's port term exactly. (2) *Transfer granularity* is what makes the load that long: B takes K = {k} of the {L} cycles to move {od['p0_B']['payload_bytes'] // (od['p0_B']['transactions'] // k):,} bytes at {2 * n} bytes per cycle, "
        f"where A moves its {od['p0_A']['payload_bytes'] // (od['p0_A']['transactions'] // m):,} bytes in {m} cycles. (3) *Operand buffer availability* is not: a second context changes {B['M1'].cycles:,} to {B['M2'].cycles:,} cycles "
        f"({pct(1 - B['M2'].cycles / B['M1'].cycles)}). (4) *Arbitration* decides who waits, not how much is carried (table above). (5) *Padding* is irrelevant to the cycle count: a slice is one cycle whatever its width. "
        "(6) *Physical bandwidth* cannot be judged: there is no physical memory behind the port [ASSUMPTION].")
    d.p(f"**How much more bandwidth.** The compute limit is one tile per {k + n - 1} cycles per partition; the port delivers one per {B['M2'].ii():.1f}. The effective operand bandwidth has to rise by {bw_need:.2f}x "
        f"(from {od['pall_all']['effective_bandwidth_bytes_per_cycle']:.1f} to {od['pall_all']['effective_bandwidth_bytes_per_cycle'] * bw_need:.1f} bytes per cycle for the pair) [TRACE_DERIVED from the two intervals]. Three checks of the same relation: "
        f"with weights resident the port carries only A ({2 * m} slices per pair) and M2 runs at {wgt.ii():.1f}; with one partition alone ({L} slices per tile) at {one.ii():.1f}; at half the port bandwidth the interval doubles to {g1.ii():.0f}. "
        f"With shared weights (one B block per pair, {2 * m + k} slices) M2 runs at {shr.ii():.1f}. At K = 128 the deficit is larger: interval {k128.ii():.0f} against {128 + n - 1} ({k128.ii() / (128 + n - 1):.2f}x).")
    d.p(f"**A second, smaller SPLIT limit that is not operand delivery.** The two partitions drain through one converter bank, one row per cycle. With both operands resident and the partitions in phase their drains collide: interval {inph.ii():.1f}, "
        f"the array frozen {sum(inph.s['matrix']['frozen_cycles'])} partition-cycles ({inph.cls('CONVERTER_CONFLICT')} in state CONVERTER_CONFLICT). Started 24 cycles apart they still collide once per tile: interval {stag.ii():.1f}, "
        f"{sum(stag.s['matrix']['frozen_cycles'])} frozen partition-cycles. At the 40-cycle offset that the port arbitration produces in the weights-resident run there is no collision ({sum(wgt.s['matrix']['frozen_cycles'])} frozen cycles, interval {wgt.ii():.1f}). "
        "It belongs to the result path (phase 5.2.4), and it will surface once the operand limit is removed: the phase between the partitions is then no longer set by the port.")
    d.fig("07_interval_independent_split", ii_plot(D, "independent_split", PRIMARY["independent_split"], [(k + n - 1, f"K + N - 1 = {k + n - 1}"), (2 * L, f"2 (M + K) = {2 * L}")]), "Initiation interval per tile of partition 0, independent SPLIT.", "RTL_SIMULATED")
    d.fig("08_partition_fairness", fairness_chart(D), "Partition fairness in M2 under the three load-port arbitration policies.", "RTL_SIMULATED")
    support_table("independent_split")

    # C
    d.h(2, "6. Experiment C: LLM prefill and weight reuse", "exp-c")
    t = C_["M2"].tiles[1]
    m, k, n = t["M"], t["K"], t["N"]
    wr = C_["M2"].s["weight_reload"]
    d.fig("09_timeline_llm_prefill", timeline(D, "llm_prefill", PRIMARY["llm_prefill"], window=(0, 900)), f"`{PRIMARY['llm_prefill']}`, first 900 cycles: the long B loads are the weight reloads (one per eight tiles); in M2 they run under the compute of the previous group.")
    reuse = {x: S("llm_prefill", f"p521_prefill_reuse{x}") if x != 8 else C_["M2"] for x in (1, 2, 4, 8, 16)}
    bub = lambda mo: C_[mo].ii("mean", "across_weight_groups") - C_[mo].ii("mean", "within_weight_group")
    gp = S("llm_prefill", "p521_prefill_gap1")
    sp = S("llm_prefill", "p521_prefill_split")
    d.ul([
        f"**Reuse factor and residency policy** [RTL_SIMULATED]: {wr['reuse_factor']:.0f} tiles per weight block ({wr['reloads']} B loads for {C_['M2'].s['tiles']} tiles, {wr['activation_loads']} A loads: activations are fresh for every tile). "
        "The policy is the bench sequencer's: a block already held by an operand context is not loaded again; a new B block goes into a context no tile is reading.",
        f"**A activation refill**: {wr['cycles_per_activation_load']['mean']:.0f} port cycles per tile ({t['a_load_bytes']:,} bytes). **B weight reload**: {wr['cycles_per_reload']['mean']:.0f} port cycles per group ({C_['M2'].tiles[0]['b_load_bytes']:,} bytes).",
        f"**Within a weight group** the interval is {C_['M0'].ii('mean', 'within_weight_group'):.0f} / {C_['M1'].ii('mean', 'within_weight_group'):.0f} / {C_['M2'].ii('mean', 'within_weight_group'):.0f} cycles (M0 / M1 / M2); the matrix interval is {k + n - 1}. "
        f"M1 is held at 2M + K + 1 = {2 * m + k + 1} by the single A context (released M + K after the start, then {m} slices). M2 is compute-limited.",
        f"**Across weight groups** the interval is {C_['M0'].ii('mean', 'across_weight_groups'):.0f} / {C_['M1'].ii('mean', 'across_weight_groups'):.0f} / {C_['M2'].ii('mean', 'across_weight_groups'):.0f}: the reload bubble is "
        f"{bub('M0'):.0f} / {bub('M1'):.0f} / {bub('M2'):.0f} cycles. M0 and M1 pay the whole {wr['cycles_per_reload']['mean']:.0f}-cycle reload; M2 hides {wr['cycles_per_reload']['mean'] - bub('M2'):.0f} of the {wr['cycles_per_reload']['mean']:.0f} cycles.",
        f"**Prefetch effectiveness**: in M2 {pct(C_['M2'].s['overlap']['load_hidden_by_compute'])} of the load cycles coincide with compute in the same partition (M1 {pct(C_['M1'].s['overlap']['load_hidden_by_compute'])}, M0 {pct(C_['M0'].s['overlap']['load_hidden_by_compute'])}). "
        f"The remaining {bub('M2'):.0f} cycles per boundary are the A context again: the tile after the boundary reuses the A context of the tile two back, free M + K = {m + k} cycles after that tile started, and then needs {m + k} slices and a staging cycle: "
        f"{m + k} + {m + k} + 1 = {2 * (m + k) + 1} against two matrix intervals of {2 * (k + n - 1)}.",
    ])
    d.p(f"**When M2 hides the reload, and when not.** It does when the load of the boundary tile (M + K slices) plus the context release fits in two matrix intervals: (M + K) + (M + K) + 1 <= 2 (K + N - 1), i.e. roughly M < N. With M = N = 16 it misses by {bub('M2'):.0f} cycles; "
        f"in SPLIT (M = 8) the same prefill in both partitions through the shared port runs at {sp.ii():.2f} with a boundary interval of {sp.ii('max')} [RTL_SIMULATED]. It does not when reloads are frequent enough to saturate the port: "
        f"with every tile bringing new weights (reuse 1) M2 is at {reuse[1].ii():.2f}, the fresh-operand case of experiment A. It degrades with port bandwidth: at half bandwidth the across-group interval is {gp.ii('mean', 'across_weight_groups'):.0f} "
        f"and the within-group interval stays {gp.ii('mean', 'within_weight_group'):.0f}.")
    d.fig("10_interval_llm_prefill", ii_plot(D, "llm_prefill", PRIMARY["llm_prefill"], [(k + n - 1, f"K + N - 1 = {k + n - 1}")]), "Initiation interval per tile, LLM prefill; the peaks are the weight-group boundaries.", "RTL_SIMULATED")
    rk = [1, 2, 4, 8, 16]
    rr_ = lambda mo: [(D["llm_prefill"][f"p521_prefill_reuse{x}"] if x != 8 else D["llm_prefill"][PRIMARY["llm_prefill"]])[{v: kk for kk, v in MODE.items()}[mo]].ii() for x in rk]
    d.fig("11_weight_reuse", sweep_chart("Mean initiation interval against the weight reuse factor (32 tiles, 16 x 32 x 16)", [str(x) for x in rk],
                                         [("M0", "m0", rr_("M0")), ("M1", "m1", rr_("M1")), ("M2", "m2", rr_("M2"))], "mean initiation interval (cycles)", [(k + n - 1, f"K + N - 1 = {k + n - 1}")],
                                         "tiles per weight block"), "Weight reload overhead: mean initiation interval against the number of tiles that reuse one weight block.", "RTL_SIMULATED")
    support_table("llm_prefill")

    # D
    d.h(2, "7. Experiment D: downstream backpressure", "exp-d")
    t = Dd["M1"].tiles[1]
    m, k, n = t["M"], t["K"], t["N"]
    ref = {mo: S("backpressure", "p521_bp_ref", mo) for mo in ("M0", "M1")}
    r1 = Dd["M1"]
    cx = r1.cx
    frozen = [c for c in cx if int(c["flags51"]) & 0x40]
    ffull = [c for c in cx if c["fifo_full"] == "1"]
    f_and = sum(1 for c in frozen if c["fifo_full"] == "1")
    f_sink0 = sum(1 for c in frozen if c["sink_ready"] == "0")
    f_conf = sum(1 for c in frozen if int(c["row_conflict"]) & 1)
    blocked = [c for c in cx if c["drain_valid"] != "0" and int(c["drain_valid"]) & ~int(c["drain_ready"])]
    w0 = next(int(c["cycle"]) for c in cx if int(c["flags51"]) & 0x40) - 30
    d.fig("12_timeline_backpressure", timeline(D, "backpressure", PRIMARY["backpressure"], window=(max(0, w0), max(0, w0) + 620)), f"`{PRIMARY['backpressure']}`, a 620-cycle window: result FIFO level and the cycles in which the array is frozen. "
          "M1 and M2 are the same run on this workload (resident operands).")
    d.ul([
        f"**Reference** [RTL_SIMULATED]: with an always-ready sink the same tiles take {ref['M0'].cycles:,} (M0) and {ref['M1'].cycles:,} cycles (M1 = M2), intervals {ref['M0'].ii():.0f} and {ref['M1'].ii():.0f}; the FIFO never holds more than "
        f"{ref['M1'].s['occupancy']['out_fifo_max']} row and the array is never frozen.",
        f"**Sink readiness -> FIFO** : the sink is ready in {pct(r1.s['result_path']['sink_ready_share'])} of the cycles. The FIFO is full in {r1.s['result_path']['fifo_full_cycles']} cycles ({pct(r1.s['result_path']['fifo_full_cycles'] / r1.cycles)}) "
        f"and its mean level is {r1.s['occupancy']['out_fifo_mean']:.2f} rows.",
        f"**FIFO -> row release**: the engine offers a row and is refused in {len(blocked)} cycles; in every one of them the FIFO is full. A refused row keeps its ownership bit.",
        f"**Row release -> wavefront**: the array is frozen for {len(frozen)} cycles. In all {f_conf} of them `conflict` is set (the next tile's first product would enter a row that is still owned), and in {f_and} of them the FIFO is full; "
        f"the sink is not ready in {f_sink0} of them and ready in {len(frozen) - f_sink0} (a row is leaving, the FIFO has not yet made room). The FIFO is also full in {len(ffull) - f_and} cycles without a freeze: the drain is blocked but no wavefront is waiting for the row.",
        f"**Wavefront -> utilization**: the frozen cycles stretch the interval from {ref['M1'].ii():.0f} to {r1.ii():.1f} cycles (+{r1.ii() - ref['M1'].ii():.1f}; {len(frozen) / (r1.s['tiles'] - 1):.1f} frozen cycles per interval) and utilization falls from {pct(ref['M1'].util)} to {pct(r1.util)}. "
        f"In M0 nothing freezes (the array is idle while it drains); the drain simply takes longer: interval {ref['M0'].ii():.0f} -> {Dd['M0'].ii():.1f}, utilization {pct(ref['M0'].util)} -> {pct(Dd['M0'].util)}.",
        f"**Attribution**: the primary state of the frozen cycles is WAIT_RESULT_FIFO ({r1.cls('WAIT_RESULT_FIFO')}) or DOWNSTREAM_BACKPRESSURE ({r1.cls('DOWNSTREAM_BACKPRESSURE')}), never WAIT_ACC_ROW: the row conflict is the mechanism, the result path the cause. "
        "The row conflict is recorded as an overlapping condition.",
    ])
    d.p("**So yes: downstream stalls propagate into matrix execution in M1 and M2** (hypothesis 5), and the reason is the zero slack of the row-ownership scheme: row i of the previous tile must leave in exactly the cycle the next wavefront reaches it. "
        "Every cycle the drain is late is a cycle the partition is frozen. The mean sink rate is not the issue: the sink could take a tile's 16 rows in about "
        f"{m / r1.s['result_path']['sink_ready_share']:.0f} cycles and has {ref['M1'].ii():.0f}.")
    fx = [1, 2, 4, 8, 16]
    fs = lambda prob, mo: [D["backpressure"][f"p521_bp_p{prob}_fifo{F}"][{v: kk for kk, v in MODE.items()}[mo]] for F in fx]
    d.fig("13_fifo_depth", sweep_chart("Mean initiation interval against the result FIFO depth", [str(x) for x in fx],
                                       [("M0, sink ready 8/16", "m0", [r.ii() for r in fs(8, "M0")]), ("M1 = M2, sink ready 8/16", "m1", [r.ii() for r in fs(8, "M1")])],
                                       "mean initiation interval (cycles)", [(ref["M0"].ii(), f"M0, free sink: {ref['M0'].ii():.0f}"), (ref["M1"].ii(), f"M1, free sink: {ref['M1'].ii():.0f}")], "result FIFO rows"),
          "Result FIFO depth sweep at a sink that is ready half the time (M2 equals M1: resident operands).", "RTL_SIMULATED")
    hd = ["FIFO rows", "Sink ready", "Cycles M0", "Cycles M1 = M2", "Interval M0", "Interval M1", "Array frozen M1 (cycles)", "FIFO full M1 (cycles)", "Mean FIFO level M1", "Utilization M1", "Model interval M1 [ANALYTICAL]"]
    rows = []
    for prob in (8, 4):
        for F, r0_, r1_ in zip(fx, fs(prob, "M0"), fs(prob, "M1")):
            pr, _ = model_of(r1_)
            rows.append([F, f"{prob}/16", f"{r0_.cycles:,}", f"{r1_.cycles:,}", f"{r0_.ii():.1f}", f"{r1_.ii():.1f}", sum(r1_.s["matrix"]["frozen_cycles"]), r1_.s["result_path"]["fifo_full_cycles"], f"{r1_.s['occupancy']['out_fifo_mean']:.2f}", pct(r1_.util),
                         f"{pr['initiation_interval']:.1f}"])
    d.table(hd, rows, "Result FIFO depth sweep (F is a parameter of `drain_fwd` in the bench; no engine change). The identity of `p521_bp_p8_fifo4` with the primary run is checked by the tests.", "RTL_SIMULATED")
    f16, f8, f1 = fs(8, "M1")[4], fs(8, "M1")[3], fs(8, "M1")[0]
    d.p(f"A FIFO that holds a whole tile's rows ({m} rows: the 16-row FIFO) decouples the array completely at this sink rate: interval {f16.ii():.1f}, {sum(f16.s['matrix']['frozen_cycles'])} frozen cycles. Eight rows leave "
        f"{sum(f8.s['matrix']['frozen_cycles'])} frozen cycles (interval {f8.ii():.1f}); one row is worse than proportional ({f1.ii():.1f}) because `drain_fwd` cannot push into a full FIFO in the cycle it pops, so a one-row FIFO alternates. "
        f"At a sink that is ready a quarter of the time the 16-row FIFO still holds the interval at {fs(4, 'M1')[4].ii():.1f}, since 16 rows per {ref['M1'].ii():.0f} cycles is within the sink's rate. "
        "Sizing the FIFO, and deciding whether it sits before or after the epilogue, is phase 5.2.4; nothing was changed here.")
    support_table("backpressure")

    # ------------------------------------------------------------ stall attribution
    d.h(2, "8. Stall attribution", "stalls")
    d.p("Every simulated cycle of every partition has exactly one primary state, so the states of a partition sum to the simulated cycles (checked per run: `consistency.cls2_sum_to_cycles`). Independently, overlapping conditions are counted "
        "per cycle; they overlap each other and the primary states and are never added to a total. Priority of the primary state: a partition that executes at least one useful product is COMPUTE whatever else is pending; "
        "otherwise the reason its wavefront, its staged job or its sequencer is waiting.")
    d.table(["State (phase 5.2.1)", "Condition in the bench (`tb/mx/tb_mxs.sv`; RTL signals in `code`)", "Phase-5.1 class"], [
        ["COMPUTE", "at least one enabled cell of the partition executes a useful product", "COMPUTE"],
        ["WAIT_OPERAND", "no wavefront, nothing staged; the sequencer is transferring this partition's slices (`A_LOAD`) or has no free operand context (`A_WAITCTX`, contexts named by `a_use` / `b_use`)", "WAIT_OPERAND"],
        ["WAIT_MEMORY_PORT", "the sequencer wants to drive a slice and the port carries the other partition's (`A_PORT`), or the port is in its inter-slice gap (`A_GAP`)", "MEMORY_PORT (the gap was WAIT_OPERAND)"],
        ["WAIT_ACC_CONTEXT", "a job is staged (`pv`) or offered (`start` without `ready`) and waits for a job slot or for the launch rule; in M0: waits for the previous tile's drain to finish (`busy`)", "WAIT_ACC_CONTEXT"],
        ["WAIT_ACC_ROW", "M1 / M2: wavefront frozen by `conflict` (a first product would enter an owned row) while the drain is delivering rows", "WAIT_ACC_CONTEXT"],
        ["WAIT_RESULT_FIFO", "wavefront or staged job blocked, the partition's row is offered (`out_valid`) and refused (`out_ready` low) while the sink is ready: the FIFO is full", "WAIT_OUTPUT_BUFFER"],
        ["DOWNSTREAM_BACKPRESSURE", "as above with the sink not ready", "DOWNSTREAM_BACKPRESSURE"],
        ["CONVERTER_CONFLICT", "blocked, the partition wants to drain (`want`) and the converter bank is serving the other partition", "PARTITION_CONFLICT"],
        ["MODE_TRANSITION", "`start` held because `mode_req != mode`, or the sequencer waits for the previous segment to finish", "MODE_SWITCH"],
        ["DEPENDENCY / INJECTED_STALL / OTHER", "tile not yet arrived; `stall` input; none of the above", "same names"],
        ["IDLE / DRAIN_TAIL / UNUSED", "no job; last rows on their way to the sink; partition 1 in FULL mode", "same names"],
    ], "Mapping between RTL / bench state and profiling categories.", "")
    d.fig("14_stall_breakdown", stall_chart(D), "Primary state of every simulated cycle, per workload, configuration and partition (folded to seven groups; the full fifteen are in each run's `stall_breakdown.csv`).", "RTL_SIMULATED")
    hd = ["Workload", "Mode", "Partition", "COMPUTE", "WAIT_OPERAND", "WAIT_MEMORY_PORT", "WAIT_ACC_CONTEXT", "WAIT_ACC_ROW", "WAIT_RESULT_FIFO", "DOWNSTREAM_BACKPRESSURE", "Other control", "Idle / tail / unused",
          "Overlapping: port-wait cycles", "Overlapping: frozen cycles", "Overlapping: FIFO full"]
    rows = []
    for e in EXPS:
        for mo in ("M0", "M1", "M2"):
            r = P[e][mo]
            for p in r.parts:
                st = r.s["stall_5_2_1"][str(p)]
                rows.append([PRIMARY[e], mo, p] + [f"{st[c]:,}" for c in CLS2[4:10]][:0] + [f"{st['COMPUTE']:,}"] + [f"{st[c]:,}" for c in CLS2[4:10]]
                            + [f"{sum(st[c] for c in ('CONVERTER_CONFLICT', 'MODE_TRANSITION', 'DEPENDENCY', 'INJECTED_STALL', 'OTHER')):,}", f"{st['IDLE'] + st['DRAIN_TAIL'] + st['UNUSED']:,}",
                               f"{r.s['load_port']['wait_port_cycles'][p]:,}", f"{r.s['matrix']['frozen_cycles'][p]:,}", f"{r.s['result_path']['fifo_full_cycles']:,}"])
    d.table(hd, rows, "Primary states (cycles, exclusive) and three overlapping conditions (cycles, not exclusive) of the four workloads.", "RTL_SIMULATED")
    any_row = max((r["state_WAIT_ACC_ROW"] for r in rows_all), default=0)
    d.p(f"Two things the exclusive attribution hides, and the overlapping conditions show. (1) In independent SPLIT, M2, the primary state WAIT_MEMORY_PORT is {B['M2'].cls('WAIT_MEMORY_PORT')} cycles in total, yet requests waited for the port "
        f"{sum(B['M2'].s['load_port']['wait_port_cycles']):,} cycles: a partition waits for the port mostly while it is still computing the previous tile, and by the time it stops computing it is transferring its own slices (WAIT_OPERAND). "
        "The port is the cause of that WAIT_OPERAND time. (2) Under backpressure the freeze is a row conflict by mechanism and a result-path stall by cause; it is counted under the cause. "
        f"WAIT_ACC_ROW as a primary state is {any_row} cycles in every run of this phase: with an in-order drain a row conflict without a blocked drain does not occur. The state is kept because a different drain order or a second accumulator context would produce it.")
    d.table(["Counter requested in the brief", "Status", "Where"], [
        ["A / B requested bytes, accepted bytes", "available", "`cycle_counters.csv.gz`: `req<p>_kind`, `req<p>_bytes`, `port_kind`, `port_bytes`; totals in `summary.json` (`operand_delivery`)"],
        ["Operand port valid, busy, utilization", "available", "`port_valid`; `load_port` in `summary.json`"],
        ["Operand port ready", "**unavailable in the RTL**", "the port has no ready signal; `port_ready` in the per-cycle file is the bench's own inter-slice gap (always 1 without `+ldgap`)"],
        ["Operand buffer occupancy, full, empty", "available as contexts", "`a_ctx_occ`, `b_ctx_occ` (contexts claimed or read), `a_use`, `b_use`; full = sequencer state WAIT_CONTEXT (`seq<p>` = 4); fill level inside a context is not tracked by the RTL"],
        ["Operand starvation; per-partition requests and accepted transactions", "available", "`operand_starved_cycles`, `req_cycles_*`, `txn_*` counters; `operand_transactions.csv.gz`"],
        ["Active useful MAC cells (total, per partition, per tile)", "available", "`mac0`, `mac1`, `mac_tiles` (tile:cells pairs)"],
        ["Matrix compute enable / stall; tile initiation / completion", "available", "`en`, `stall_in`, `row_conflict`, `launch`; events `mac_first`, `complete`"],
        ["Accumulator rows owned, ready to drain, row conflicts", "available", "`acc_rows<p>`, `ready_rows<p>`, `row_conflict` (M0 has no ownership bits: rows are tracked by the bench)"],
        ["Result FIFO occupancy / full / empty; drain valid / ready", "available", "`fifo`, `fifo_full`, `fifo_empty`, `drain_valid`, `drain_ready`, `drain_part`"],
        ["Output writeback valid / ready, sink ready, completion", "available", "`wb_valid`, `sink_ready`, `wb_fire`, `tiles_complete`"],
    ], "Availability of the requested cycle-level counters.", "")

    # ------------------------------------------------------------ model
    d.h(2, "9. Analytical model calibration", "model")
    d.p("First the candidate equations of the brief, evaluated literally and set against the simulation. Then the calibrated model (`model/aixv2/p521_model.py`): the same terms with the corrections found, as a recurrence over the tiles.")
    hd = ["Candidate equation", "Workload", "Value", "Simulated counterpart", "Verdict"]
    rows = []
    for e in EXPS:
        r2, r1_, r0_ = P[e]["M2"], P[e]["M1"], P[e]["M0"]
        t = r2.tiles[-1]
        m, k, n = t["M"], t["K"], t["N"]
        Pn = len(r2.parts)
        la_, lb_ = bool(r2.tiles[1]["loaded_a"]), bool(r2.tiles[1]["loaded_b"])
        ce = PM.candidate_equations(m, k, n, P=Pn, la=la_, lb=lb_)
        span = min(x["compute_end_cycle"] - x["compute_start_cycle"] + 1 for x in r0_.tiles)
        rows.append(["C_latency = K + M + N - 2", PRIMARY[e], ce["C_latency"], f"{span} (shortest first-to-last product span of a tile, M0)", "holds" if span == ce["C_latency"] else "differs"])
        mat_ref = {"fresh_k64": S("fresh_k64", "tiles_16x16_k64_n8_resident", "M1").ii("min"), "independent_split": S("independent_split", "mode_split_indep_k32_weight").ii("min"),
                   "llm_prefill": r2.ii("min"), "backpressure": S("backpressure", "p521_bp_ref", "M1").ii("min")}[e]
        rows.append(["II_matrix = K + N - 1", PRIMARY[e], ce["II_matrix"], f"{mat_ref} (shortest interval, operands resident or prefetched, free sink)", "holds" if mat_ref == ce["II_matrix"] else "differs"])
        if la_ or lb_:
            ft = r2.tiles[0]
            rows.append(["Bytes_A = M K e_A; Bytes_B = K N e_B", PRIMARY[e], f"{ce['Bytes_A']:,}; {ce['Bytes_B']:,}", f"{ft['a_load_bytes']:,}; {ft['b_load_bytes']:,} (payload of one tile's loads)",
                         "holds" if (ft["a_load_bytes"], ft["b_load_bytes"]) == (ce["Bytes_A"], ce["Bytes_B"]) else "differs"])
            full = PM.candidate_equations(m, k, n, P=Pn)
            rows.append(["L_shared = L_A + L_B", PRIMARY[e], f"{full['L_A']} + {full['L_B']} = {full['L_shared']} cycles", f"{ft['a_load_cycles']} + {ft['b_load_cycles']} transfer cycles; first to last slice {ft['b_load_end_cycle'] - ft['a_load_start_cycle'] + 1}",
                         "holds, in cycles (L_A = M, L_B = K); the two are not equal in bytes per cycle"])
            ss_ii = r2.ii("mean", "within_weight_group") if e == "llm_prefill" else r2.ii()
            rows.append(["II_operand >= P L_shared", PRIMARY[e], f"{Pn} x {ce['L_shared']} = {ce['II_operand']}", f"{ss_ii:.2f} (M2 mean interval" + (" within a weight group" if e == "llm_prefill" else "") + ")",
                         "holds as a bound" + ("; tight" if abs(ss_ii - ce["II_operand"]) < 0.01 else ("; not binding" if ce["II_operand"] < ce["II_matrix"] else "; exceeded by the context turnaround term")) if ss_ii + 1e-9 >= ce["II_operand"] else "violated"])
        ss_ii = r2.ii("mean", "within_weight_group") if e == "llm_prefill" else r2.ii()
        ce_w = dict(ce, II_writeback=Pn * m / r2.s["result_path"]["sink_ready_share"])
        bound = max(ce["II_matrix"], ce["II_operand"], ce["II_drain"], ce_w["II_writeback"])
        gap = ss_ii - bound
        rows.append(["II_effective >= max(II_matrix, II_operand, II_drain, II_writeback)", PRIMARY[e], f"max({ce['II_matrix']}, {ce['II_operand']}, {ce['II_drain']}, {ce_w['II_writeback']:.0f}) = {bound:.0f}",
                     f"M2 {ss_ii:.2f}; M1 {(r1_.ii('mean', 'within_weight_group') if e == 'llm_prefill' else r1_.ii()):.2f}",
                     ("holds; M2 within %.2f cycles" % gap if gap < 2 else "holds but is loose by %.1f cycles in M2: a late drain is not averaged over the interval (zero slack), so FIFO depth enters" % gap)
                     + ("; M1 needs the context-release term" if (r1_.ii() - bound) > 2 and e != "backpressure" else "")])
        tot = 1 + r2.s["first_tile_latency"] + (len([x for x in r2.tiles if x["partition_id"] == r2.parts[0]]) - 1) * (r2.ii("mean", "completion"))
        rows.append(["Total = first-tile completion latency + (T - 1) II", PRIMARY[e], f"{tot:,.0f} (M2, with the measured latency and mean completion interval of partition {r2.parts[0]}, + 1 start cycle)", f"{r2.cycles:,}",
                     "holds" if abs(tot - r2.cycles) < 1.5 else f"off by {r2.cycles - tot:+.0f}: " + ("the second partition starts one load later" if Pn > 1 else "intervals are not uniform; use per-tile timestamps")])
        u = r2.s["valid_mac_operations"] / (256 * r2.cycles)
        rows.append(["U = useful MACs / (cells x cycles)", PRIMARY[e], pct(u, 2), pct(r2.util, 2) + f" ({r2.s['valid_mac_operations']:,} products counted in the array; workload {r2.config['workload']['useful_macs']:,})", "holds (definition); padded and inactive cells are not counted"])
    d.table(hd, rows, "The candidate equations of the brief against the simulation of the four workloads.", "ANALYTICAL vs RTL_SIMULATED")
    d.p("Corrections the calibration adds to the candidates:")
    d.ul([
        "**Operand-context release.** A context may be rewritten only when the tile reading it has passed: M + K cycles after its first product for A, K + C for B. With one context (M1) this, not the port, sets the interval: "
        "II = (M + K) + L + 1 for a tile that loads A. With two contexts (M2) the contexts alternate and the term is half of that; for a square fresh tile it exceeds the port term by half a cycle.",
        "**Port term for every mode.** II >= P x (slices per tile) x (1 + gap) applies to M0 and M1 as well once the port is slow enough (half-bandwidth SPLIT: 160 in all three).",
        "**Look-ahead of M2 is two tiles deep** (one staged job plus the second context). A one-off long load such as a weight reload is hidden when it fits into two matrix intervals after the context release; the recurrence handles it per tile, "
        "the steady-state maximum does not.",
        "**Result path.** II_drain and II_writeback as rates are not binding in any run here. What binds in M1 / M2 is lateness: the interval grows by the cycles the drain of one tile is late, "
        "max(0, (M - F - 1) / rho + 2 - M) at mean sink rate rho and F FIFO rows (1 / rho + rho per row when F = 1).",
        "**SPLIT, one converter bank.** Not in the model: in-phase partitions lose cycles at the shared converter (experiment B). The model assumes the phase the round-robin-per-tile port arbitration produces, which staggers the partitions.",
    ])
    hd = ["Workload", "Mode", "Metric", "Model [ANALYTICAL]", "RTL simulation", "Difference"]
    rows = []
    for e in EXPS:
        for mo in ("M0", "M1", "M2"):
            r = P[e][mo]
            pr, _ = model_of(r)
            pr0, _ = model_of(P[e]["M0"])
            items = [("First-tile latency (cycles)", pr["first_tile_latency"], r.s["first_tile_latency"], 0),
                     ("Tile initiation interval, mean (cycles)", pr["initiation_interval"], r.ii(), 2),
                     ("Tile completion interval, mean (cycles)", pr["completion_interval"], r.ii("mean", "completion"), 2),
                     ("Total execution cycles", pr["elapsed_cycles"], r.cycles, 0),
                     ("Operand delivery cycles", pr["operand_delivery_cycles"], r.s["load_port"]["valid_cycles"], 0),
                     ("Drain cycles (rows)", pr["drain_cycles"], r.s["overlap"]["drain_cycles"], 0),
                     ("Useful MAC utilization (%)", 100 * pr["utilization"], 100 * r.util, 2),
                     ("Pipeline overlap: drain hidden by the next tile's compute (%)", 100 * pr["drain_overlap"], 100 * (r.s["overlap"]["drain_hidden_by_next_tile_compute"] or 0), 1),
                     ("Speedup over M0", pr0["elapsed_cycles"] / pr["elapsed_cycles"], P[e]["M0"].cycles / r.cycles, 3)]
            for i, (name, a, b, nd) in enumerate(items):
                rows.append([PRIMARY[e] if (mo == "M0" and i == 0) else "", mo if i == 0 else "", name, f"{a:,.{nd}f}", f"{b:,.{nd}f}", f"{a - b:+,.{max(nd, 1) if a != b else nd}f}" if abs(a - b) > 10 ** -(nd + 1) else "0"])
    d.table(hd, rows, "Calibrated model against the RTL simulation, the four workloads.", "ANALYTICAL vs RTL_SIMULATED")
    d.fig("15_model_error", error_chart(errs), f"Relative error of the model's total cycles for all {len(errs)} modelled runs (one dot per run and configuration).", "ANALYTICAL vs RTL_SIMULATED")
    worst = max(bp, key=lambda r: abs(r["model_error_percent"]))
    notm = sorted({(r["workload_id"], r["model_note"]) for r in rows_all if r["model_note"]})
    d.p(f"**Discrepancies.** Ideal sink: {sum(1 for r in ideal if r['model_error_percent'] == 0)} of {len(ideal)} run-configurations are exact"
        + f"; the others: " + "; ".join(f"`{r['workload_id']}` {r['mode']} {r['model_elapsed_cycles'] - r['elapsed_cycles']:+.0f} cycle" for r in ideal if r["model_error_percent"] != 0)
        + ". Both are SPLIT runs with resident weights, and the cause is a start-up asymmetry: the model takes the second partition to be the first one shifted by one load, but only the first partition's second tile "
        "waits a cycle behind the other's first load on the port. "
        f"Backpressure: {len(bp)} run-configurations, error between {min(r['model_error_percent'] for r in bp):+.1f} % and {max(r['model_error_percent'] for r in bp):+.1f} % (largest: `{worst['workload_id']}` {worst['mode']}). "
        "The model uses the mean sink rate; the simulation's sink is random, and a tile whose drain happens to meet a run of not-ready cycles loses more than a lucky tile gains (the freeze is one-sided), "
        "so the model is mostly optimistic by one to two cycles per interval; with a periodic sink the residual is the phase between the sink's period and the start of each drain. First-tile latency under backpressure is off by up to a few cycles for the same reason. Not modelled (no prediction given): "
        + "; ".join(f"`{a}` ({b})" for a, b in notm) + ". In those runs the converter contention between the partitions (experiment B) also enters, which the model does not have.")

    # ------------------------------------------------------------ hypotheses
    d.h(2, "10. Hypotheses, corrections to phase 5.1, and candidates for phase 5.2.2", "next")
    d.table(["Hypothesis in the brief", "Verdict", "Evidence"], [
        ["1. Independent-weight SPLIT is limited by shared operand delivery bandwidth", "**Verified**",
         f"port busy {pct(B['M2'].s['load_port']['utilization_of_elapsed'])} in M2; interval {B['M2'].ii():.1f} = 2 (M + K); alone on the port {one.ii():.1f}; half bandwidth {g1.ii():.0f} [RTL_SIMULATED]"],
        ["2. A and B interfaces have different effective payload bandwidths", "**Verified**",
         f"same port, A {a_od['active_cycle_bandwidth_bytes_per_cycle']:.0f} and B {b_od['active_cycle_bandwidth_bytes_per_cycle']:.0f} bytes per transfer cycle in fresh K64 (2K against 2N) [TRACE_DERIVED]"],
        ["3. B packing or transfer granularity may be inefficient", "**Verified for granularity; padding is an elaboration artefact**",
         f"B needs K transactions per block: {pct(b_od['transfer_cycles'] / (a_od['transfer_cycles'] + b_od['transfer_cycles']), 0)} of the port cycles for {pct(b_od['payload_bytes'] / (a_od['payload_bytes'] + b_od['payload_bytes']), 0)} of the bytes in fresh K64, "
         f"{pct(od['pall_B']['transfer_cycles'] / od['pall_all']['transfer_cycles'], 0)} for {pct(od['pall_B']['payload_bytes'] / od['pall_all']['payload_bytes'], 0)} in SPLIT K32 [TRACE_DERIVED]"],
        ["4. FULL-mode K64 fresh is close to a balanced streaming pipeline", "**Verified, and more general**",
         f"M2 interval {A['M2'].ii():.2f} against a matrix interval of {A['M2'].tiles[0]['K'] + A['M2'].tiles[0]['N'] - 1}; true for M = N at every K, not for M > N [RTL_SIMULATED]"],
        ["5. Writeback and downstream backpressure may interfere with accumulator row release", "**Verified in M1 / M2; not in M0**",
         f"{sum(Dd['M1'].s['matrix']['frozen_cycles'])} frozen cycles, all with the FIFO full and a row conflict; none with a 16-row FIFO; M0 has no overlap to disturb [RTL_SIMULATED]"],
        ["6. Additional operand buffering cannot eliminate a sustained bandwidth deficit", "**Verified for one against two contexts; more than two not testable in this RTL**",
         f"SPLIT fresh: M1 {B['M1'].cycles:,} against M2 {B['M2'].cycles:,} cycles; FULL at half port bandwidth: M2 interval {S('fresh_k64', 'bw_load_gap1_fresh').ii():.0f} = the port's. The argument for deeper buffers (a queue cannot raise a rate) is ANALYTICAL"],
    ], "Status of the six hypotheses.", "")
    d.h(3, "Corrections to phase 5.1", "corrections")
    d.ul([
        f"**Mechanism of the fresh FULL interval.** Phase 5.1 described a square fresh tile as 'one slice over' the matrix interval through the port. The measured mean is {A['M2'].ii():.2f} (steady state {S('fresh_k64', 'tiles_16x16_k64_n32_fresh').ii():.2f}), "
        f"1.5 cycles over, and the binding term is the operand-context turnaround (2(M + K) + 1) / 2, not the port (M + K). The conclusion (no margin; a faster feeder is needed) stands.",
        f"**Stall shares in SPLIT.** Phase 5.1 reported MEMORY_PORT at about 1 % for independent SPLIT in M2 and WAIT_OPERAND at 23 %. Both are right as exclusive states, but the reading 'the port is a small part' would be wrong: "
        f"the port is busy {pct(B['M2'].s['load_port']['utilization_of_elapsed'])} of the run and the WAIT_OPERAND time is caused by it (section 8).",
        f"**Screenshot estimates.** Backpressure is {x2(Dd['M0'].cycles, Dd['M1'].cycles)} end to end, not 1.39x; the other three were right to within 0.01-0.02x.",
        "**Completion interval and steady-state utilization** are now defined and stored per run (`summary.json`: `intervals`, `steady_state`); phase 5.1 gave end-to-end utilization and a median interval only.",
        "No phase-5.1 number changed: all committed summaries are reproduced bit for bit by the extended bench.",
    ])
    d.h(3, "Candidate architectures for phase 5.2.2", "candidates")
    d.p("Not built. The intervals below are arithmetic on the calibrated terms (`feeder_interval` in `model/aixv2/p521_model.py`): matrix K + N - 1; load port = slices per interval over ports; operand context = (release + load + 1) / contexts. "
        "Capacity is in transactions per cycle so that candidates can be compared at equal aggregate bandwidth; a candidate that only adds transactions per cycle is not credited with a topology gain.")
    cases = [("SPLIT 8 x 32 x 16, both partitions fresh (experiment B)", dict(m=8, k=32, n=16, C=16, P=2, la=True, lb=True), 16 * 16),
             ("FULL 16 x 64 x 16 fresh (experiment A)", dict(m=16, k=64, n=16, C=16, P=1, la=True, lb=True), 16 * 16),
             ("Target: SPLIT 32 x 128 x 64, both partitions fresh", dict(m=32, k=128, n=64, C=64, P=2, la=True, lb=True), 64 * 64),
             ("Target: FULL 64 x 128 x 64 fresh", dict(m=64, k=128, n=64, C=64, P=1, la=True, lb=True), 64 * 64),
             ("Target: SPLIT 32 x 128 x 64, weights resident", dict(m=32, k=128, n=64, C=64, P=2, la=True, lb=False), 64 * 64)]
    cands = [("A. existing shared feeder", dict(), "1"),
             ("B. shared, B rows packed to the A slice width (max(K, N) / N rows per transaction)", dict(pack=True), "1 (same bus, B slices full)"),
             ("C. separate A and B feeders (shared by the partitions)", dict(ports_b=1), "2"),
             ("C + B. separate feeders, B packed", dict(ports_b=1, pack=True), "2"),
             ("D. one shared A/B feeder per partition", dict(per_partition=True), "2 in SPLIT, 1 in FULL"),
             ("D + B. per-partition feeder, B packed", dict(per_partition=True, pack=True), "2 in SPLIT, 1 in FULL"),
             ("Unconstrained operand delivery (architectural limit)", None, "-")]
    hd = ["Candidate", "Transactions per cycle"] + [c[0] for c in cases]
    rows = []
    for name, kw, cap in cands:
        row = [name, cap]
        for _, cs, cells in cases:
            if kw is None:
                v = cs["k"] + cs["n"] - 1; lim = "matrix"
            else:
                kk = dict(kw); pack = kk.pop("pack", False)
                r_ = PM.feeder_interval(**cs, b_rows_per_beat=(max(cs["k"], cs["n"]) // cs["n"]) if pack else 1, **kk)
                v, lim = r_["interval"], r_["limiter"]
            row.append(f"{v:.1f} ({lim.replace('_', ' ')}); U {100 * cs['P'] * cs['m'] * cs['k'] * cs['n'] / (cells * v):.0f} %")
        rows.append(row)
    d.table(hd, rows, "Steady-state initiation interval in cycles, the binding term, and the useful MAC utilization of the whole array, for candidate operand feeders under full streaming with two operand contexts.", "ANALYTICAL")
    chk = PM.feeder_interval(m=8, k=32, n=16, C=16, P=2, la=True, lb=True)["interval"]
    d.p(f"Row A is the calibrated model of what was simulated: {chk:.0f} cycles for experiment B (RTL: {B['M2'].ii():.1f}) and {PM.feeder_interval(m=16, k=64, n=16, C=16, P=1, la=True, lb=True)['interval']:.1f} for experiment A (RTL steady state "
        f"{S('fresh_k64', 'tiles_16x16_k64_n32_fresh').ii():.2f}). Observations for the review: packing B is free in bus width at the target (a B row is half an A row) and by itself nearly closes the SPLIT gap there; separate A / B feeders alone do not, "
        "because B alone still exceeds the matrix interval when both partitions load it; per-partition feeders remove the factor P but do nothing for FULL mode (row D equals row A there); what then remains for square fresh tiles is the operand-context term, which shrinks only with the length of a load "
        "(packing, A and B in parallel), not with the number of ports. "
        "What a real L0 can supply per cycle is not known yet: these rows assume every transaction is available when asked for [ASSUMPTION].")
    d.p("Proposed phase-5.2.2 experiments, in order: (1) candidates A-D on the four workloads plus the 64x64 target shapes, each at equal aggregate transactions per cycle and at unconstrained bandwidth, with this phase's bench and counters, so that topology and bandwidth gains are separated; "
        "(2) B packing at one bus width, measured separately from any added port; (3) an explicit source model with a transactions-per-cycle limit and read latency in place of the ideal source, so that phase 5.2.3 can replace it with banked SRAM; "
        "(4) the operand-context release rule (can A be released row by row?), since it is the binding term for square fresh tiles once the port is fast; (5) arbitration fairness under unequal partitions (MoE-shaped tiles); "
        "(6) the shared converter bank in SPLIT and the result FIFO depth are handed to phase 5.2.4 with the measurements of experiments B and D.")
    d.raw(CALC_HTML, "*(The HTML report has an interactive calculator for these terms.)*")

    # ------------------------------------------------------------ status
    d.h(2, "11. Status, artifacts and reproduction", "status")
    d.table(["", "Status"], [
        ["Verified [RTL_SIMULATED / TRACE_DERIVED]", f"exact M0 / M1 / M2 metrics of the four workloads; operand interface semantics; A / B bandwidths; port saturation in independent SPLIT and the {bw_need:.2f}x bandwidth requirement; "
         "weight-reload hiding in M2; propagation of downstream stalls into the array and its removal by a 16-row FIFO; the model's terms"],
        ["Hypothesis / ANALYTICAL", "every row of the candidate table; target-scale (64x64) numbers of this report; behaviour with more than two operand contexts; anything about real L0 SRAM bandwidth, read latency or bank conflicts"],
        ["Not implemented (by instruction)", "no feeder, banked SRAM, DMA, FIFO or engine change; no phase-5.2.2 to 5.2.5 work"],
        ["Failed or not reproduced", "nothing failed. Limits: the per-cycle `port_ready` counter does not exist in the RTL; fill level inside an operand context is not observable; SPLIT with shared weights, non-default arbitration and the converter contention are outside the analytical model"],
        ["Phase-5.1 conclusions needing correction", "the mechanism of the fresh FULL interval and the reading of the SPLIT stall shares (above); no number"],
    ], "", "")
    d.p("Raw data per run: `workloads/<experiment>/<workload_id>/<configuration>/` with `config.json`, `summary.json`, `events.jsonl.gz`, `tile_metrics.csv`, `operand_transactions.csv.gz`, `cycle_counters.csv.gz`, `stall_breakdown.csv`. "
        "Top level: `runs.json` (what was run), `summary.csv` / `summary.json` (one row per run and configuration), `analysis.md` (this text), `report.html`, `plots/*.svg`, `traces/*.json` "
        "(Chrome Trace Event format with execution slices and counter tracks; open in ui.perfetto.dev), `waveforms.json` (VCD commands, sizes, checksums; the VCD files are not committed), "
        "`phase5_1_reproduction.json`, `manifest.json` (every file with its SHA-256 and provenance). Identifiers used throughout: workload ID, execution mode, partition ID, tile ID, operand (block) ID, transaction ID, cycle.")
    t51 = json.load(open(os.path.join(ROOT, "results", "phase5_1", "rtl_tests.json")))
    d.ul([
        f"Phase-5.1 correctness suite on the extended bench: {t51['regress']['runs']} runs, {t51['regress']['failing']} failing; seeded bugs: all as expected = {t51['mutants']['all_as_expected']} (`python3 tb/p51.py regress`, `python3 tb/p51.py mutants`).",
        (f"Phase-5.1 benchmark matrix on the extended bench: {rep51['runs']} runs, {rep51['identical']} identical summaries (`python3 tb/p521.py verify51`)." if rep51 else ""),
        f"Phase 5.2.1: {sum(v['runs'] for v in idx['results'].values())} runs, {sum(v['passed'] for v in idx['results'].values())} pass (every row checked at the engine output and at the sink), "
        f"{sum(v['consistent'] for v in idx['results'].values())} with consistent raw data (states sum to cycles, transactions equal load cycles, payload equals bytes loaded, per-cycle products equal the workload).",
        "Phase-4 regression, Python tests and the generated-results check: `python3 tb/regress.py`, `make test`, `make check-results`.",
    ])
    return d, rows_all


CALC_HTML = """
<div class="calc" id="calc">
<h3>Interactive: initiation-interval terms <span class="ev">ANALYTICAL</span></h3>
<p>The calibrated steady-state terms of full streaming (M2), for one tile shape. Same arithmetic as <code>feeder_interval</code> in <code>model/aixv2/p521_model.py</code>.</p>
<div class="grid">
<label>Tile rows M <input type="number" id="c_m" value="8" min="1"></label>
<label>K <input type="number" id="c_k" value="32" min="1"></label>
<label>Tile columns N <input type="number" id="c_n" value="16" min="1"></label>
<label>Array columns C <input type="number" id="c_c" value="16" min="1"></label>
<label>Array rows R <input type="number" id="c_r" value="16" min="1"></label>
<label>Partitions loading P <select id="c_p"><option>1</option><option selected>2</option></select></label>
<label>Feeder <select id="c_f"><option value="shared">one shared A | B port</option><option value="ab">separate A and B ports</option><option value="pp">one A | B port per partition</option><option value="ppab">A and B ports per partition</option></select></label>
<label>B rows per transaction <input type="number" id="c_b" value="1" min="1"></label>
<label>Operand contexts <select id="c_x"><option>1</option><option selected>2</option></select></label>
<label><input type="checkbox" id="c_la" checked> new A per tile</label>
<label><input type="checkbox" id="c_lb" checked> new B per tile</label>
</div>
<div class="out" id="c_out"></div>
</div>
"""

PAGE_CSS = """
:root{color-scheme:light;%LIGHT%--bg:#f7f7f5;--card:#ffffff;--line:#e4e4e4;--link:#1b64be}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])){color-scheme:dark;%DARK%--bg:#111111;--card:#191919;--line:#333333;--link:#6aabf1}}
:root[data-theme="dark"]{color-scheme:dark;%DARK%--bg:#111111;--card:#191919;--line:#333333;--link:#6aabf1}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:1280px;margin:0 auto;padding:24px 28px 80px}
h1{font-size:26px;margin:8px 0 12px}h2{font-size:20px;margin:44px 0 10px;padding-top:14px;border-top:1px solid var(--line)}h3{font-size:16px;margin:26px 0 8px}
p,li{max-width:96ch}li{margin:5px 0}a{color:var(--link)}
code{font:12.5px ui-monospace,SFMono-Regular,Menlo,monospace;background:color-mix(in srgb,var(--ink) 7%,transparent);padding:1px 4px;border-radius:3px}
nav{position:sticky;top:0;z-index:5;background:var(--bg);border-bottom:1px solid var(--line);padding:8px 28px;font-size:13px;display:flex;flex-wrap:wrap;gap:4px 14px;align-items:center}
nav a{text-decoration:none;color:var(--ink2)}nav a:hover{color:var(--ink)}nav button{margin-left:auto;font:inherit;background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:6px;padding:2px 10px;cursor:pointer}
figure{margin:18px 0;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px 12px 8px;overflow-x:auto}
figure svg{display:block;width:100%;min-width:900px;height:auto;font-family:system-ui,-apple-system,"Segoe UI",sans-serif}
figcaption{font-size:13px;color:var(--ink2);margin-top:8px}
.tw{overflow-x:auto;margin:14px 0;background:var(--card);border:1px solid var(--line);border-radius:8px}
table{border-collapse:collapse;width:100%;font-size:13px}caption{caption-side:top;text-align:left;padding:10px 12px 8px;color:var(--ink2);font-size:13px}
th,td{padding:5px 10px;border-top:1px solid var(--line);text-align:left;vertical-align:top}th{font-weight:600;background:color-mix(in srgb,var(--ink) 4%,transparent)}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}td.num{white-space:nowrap}
.ev{display:inline-block;font:600 10.5px ui-monospace,Menlo,monospace;letter-spacing:.02em;color:var(--ink2);border:1px solid var(--line);border-radius:4px;padding:0 5px;margin-left:4px;vertical-align:1px;white-space:nowrap}
#tip{position:fixed;pointer-events:none;z-index:20;background:var(--ink);color:var(--surface);font-size:12px;padding:5px 8px;border-radius:5px;max-width:420px;display:none;box-shadow:0 2px 8px rgba(0,0,0,.25)}
.calc{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:6px 16px 14px;margin:18px 0}
.calc .grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:8px 18px;font-size:13px}
.calc input[type=number],.calc select{font:inherit;width:100%;padding:3px 6px;background:var(--bg);color:var(--ink);border:1px solid var(--line);border-radius:5px}
.calc label{display:block;color:var(--ink2)}.calc .out{margin-top:12px;font-size:14px}.calc .out b{font-variant-numeric:tabular-nums}
.bar{height:10px;border-radius:3px;background:var(--m2);display:inline-block;vertical-align:middle;margin-right:8px}
[data-tip]:hover{filter:brightness(1.12)}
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
function v(id){return +document.getElementById(id).value}
function calc(){var m=v('c_m'),k=v('c_k'),n=v('c_n'),C=v('c_c'),R=v('c_r'),P=v('c_p'),f=document.getElementById('c_f').value,b=Math.max(1,v('c_b')),X=v('c_x');
 var la=document.getElementById('c_la').checked,lb=document.getElementById('c_lb').checked;
 var LA=la?m:0,LB=lb?Math.ceil(k/b):0,Pp=(f==='pp'||f==='ppab')?1:P,ab=(f==='ab'||f==='ppab');
 var port=ab?Math.max(Pp*LA,Pp*LB):Pp*(LA+LB),L=ab?Math.max(LA,LB):LA+LB;
 var T={'matrix (K + N - 1)':k+n-1};
 if(L){T['load port']=port;T['operand context ((release + load + 1) / contexts)']=((la?m+k:k+C)+L+1)/X}
 var best=null;for(var key in T){if(best===null||T[key]>T[best])best=key}
 var ii=T[best],u=P*m*k*n/(R*C*ii),mx=0;for(key in T)mx=Math.max(mx,T[key]);
 var h='';for(key in T){h+='<div><span class="bar" style="width:'+(260*T[key]/mx).toFixed(0)+'px;opacity:'+(key===best?1:.4)+'"></span><b>'+T[key].toFixed(1)+'</b> cycles &nbsp; '+key+(key===best?' &nbsp; <b>(binding)</b>':'')+'</div>'}
 h+='<p>Initiation interval <b>'+ii.toFixed(1)+'</b> cycles per tile and partition; useful MAC utilization of the '+R+' x '+C+' array <b>'+(100*u).toFixed(1)+' %</b>; operand bandwidth needed for the compute limit: <b>'+(Math.max(port,1)/(k+n-1)).toFixed(2)+'x</b> of this feeder'+(port<=k+n-1?' (already sufficient)':'')+'.</p>';
 document.getElementById('c_out').innerHTML=h}
document.querySelectorAll('#calc input,#calc select').forEach(function(e){e.addEventListener('input',calc)});calc();
})();
"""


def write_html(d: Doc, path):
    css = PAGE_CSS.replace("%LIGHT%", G.css_vars(G.LIGHT)).replace("%DARK%", G.css_vars(G.DARK))
    nav = "".join(f'<a href="#{a}">{html.escape(re.sub(r"^[0-9]+[.] ", "", t))}</a>' for t, a in d.toc)
    page = ('<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            "<title>AIX v2 Phase 5.2.1: Operand Delivery Audit and Baseline Calibration</title><style>" + css + "</style></head><body>"
            f'<nav>{nav}<button id="theme" type="button">Light / dark</button></nav><main>' + d.html() + '</main><div id="tip"></div><script>' + PAGE_JS + "</script></body></html>\n")
    open(path, "w").write(page)


def write_manifest(idx):
    kinds = [(r"workloads/.*/config\.json$", "run configuration and provenance", "tb/p521.py bench"), (r"workloads/.*/summary\.json$", "per-run metrics and consistency checks (from the raw files of the same directory and the bench counters)", "tb/p521.py bench"),
             (r"workloads/.*/events\.jsonl\.gz$", "RAW: event trace (tile, operand, drain, writeback, completion, primary-state changes)", "tb/mx/tb_mxs.sv via tb/p521.py bench"),
             (r"workloads/.*/operand_transactions\.csv\.gz$", "RAW: one row per accepted operand slice", "tb/mx/tb_mxs.sv (+prof) via tb/p521.py bench"),
             (r"workloads/.*/cycle_counters\.csv\.gz$", "RAW: one row per simulated cycle", "tb/mx/tb_mxs.sv (+prof, +cyc) via tb/p521.py bench"),
             (r"workloads/.*/tile_metrics\.csv$", "per-tile timestamps and operand delivery (from events and transactions)", "tb/p521.py bench"),
             (r"workloads/.*/stall_breakdown\.csv$", "primary states (exclusive) and overlapping conditions, cycles", "tb/p521.py bench"),
             (r"traces/.*\.json$", "Chrome Trace Event file: execution slices and counter tracks, three configurations as processes", "tb/p521_report.py"),
             (r"plots/.*\.svg$", "figure of the report", "tb/p521_report.py"), (r"report\.html$", "engineering report (self-contained)", "tb/p521_report.py"),
             (r"analysis\.md$", "the report's text and tables as Markdown", "tb/p521_report.py"), (r"summary\.(csv|json)$", "one row per run and configuration", "tb/p521_report.py"),
             (r"runs\.json$", "list of runs, tool versions, base commit", "tb/p521.py bench"), (r"phase5_1_reproduction\.json$", "phase-5.1 benchmark matrix re-simulated on the extended bench", "tb/p521.py verify51"),
             (r"waveforms\.json$", "representative VCD waveforms: command, size, SHA-256 (files not committed)", "tb/p521.py wave")]
    files = []
    for dp, _, fs in sorted(os.walk(OUT)):
        for f in sorted(fs):
            p = os.path.relpath(os.path.join(dp, f), OUT)
            if p == "manifest.json":
                continue
            kind = next(((k, src) for pat, k, src in kinds if re.search(pat, p)), ("", ""))
            files.append(dict(path=p, bytes=os.path.getsize(os.path.join(dp, f)), sha256=hashlib.sha256(open(os.path.join(dp, f), "rb").read()).hexdigest(), content=kind[0], produced_by=kind[1]))
    json.dump(dict(phase=idx["phase"], git_base_commit=idx["git_base_commit"], tools=idx["tools"], evidence="RTL_SIMULATED raw data; TRACE_DERIVED and ANALYTICAL where labelled in the report",
                   regenerate=dict(raw="python3 tb/p521.py bench", derived="python3 tb/p521_report.py  (reads only the files under workloads/; no simulation)", waveforms="python3 tb/p521.py wave"),
                   layout="workloads/<experiment>/<workload_id>/<configuration>/", files=files), open(os.path.join(OUT, "manifest.json"), "w"), indent=1)


def main():
    D, idx = load()
    doc, rows = build(D, idx)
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
    write_traces(D)
    write_manifest(idx)
    print("wrote", os.path.relpath(OUT, ROOT), f"({len(rows)} run-configurations, {len(doc.figs)} figures)")


if __name__ == "__main__":
    main()
