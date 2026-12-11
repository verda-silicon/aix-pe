"""results/pe1_1/report.html: the engineering report of PE-1.1, one self-contained file. Every table and figure is built from the result
files (tools/pe1_1_report.py passes the summary and the table generators); the two rule diagrams are schematic and say so."""
import gzip, html, json, os, re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "results", "pe1_1")
INK, MUTED, GRID, HUE, HUE2, WARN = "#1f2328", "#57606a", "#d0d7de", "#3b6fb6", "#8fb3de", "#b35900"


def md_table(md):
    """a markdown table (and the paragraphs after it) -> HTML"""
    out, rows, lines = [], [], md.split("\n")
    def flush():
        if rows:
            h, body = rows[0], rows[2:]
            out.append("<div class='tw'><table><thead><tr>" + "".join(f"<th>{c}</th>" for c in h) + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in body) + "</tbody></table></div>")
            rows.clear()
    fmt = lambda t: re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", re.sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(t).replace("&lt;br&gt;", "<br>")))
    for l in lines:
        if l.startswith("|"):
            rows.append([fmt(c.strip()) for c in l.strip().strip("|").split("|")])
        else:
            flush()
            if l.startswith("- "):
                out.append(f"<li>{fmt(l[2:])}</li>")
            elif l.strip():
                out.append(f"<p>{fmt(l)}</p>")
    flush()
    return "\n".join(out)


def bars(items, unit, width=860):
    """horizontal bars, one series: [(label, value, note)]"""
    if not items:
        return ""
    mx, rh, lw = max(v for _, v, _ in items), 22, 250
    h = rh * len(items) + 26
    s = [f"<svg viewBox='0 0 {width} {h}' width='100%' role='img' aria-label='bar chart'>"]
    for i, (lab, v, note) in enumerate(items):
        y, w = 6 + i * rh, (width - lw - 250) * v / mx
        s.append(f"<text x='{lw - 8}' y='{y + 14}' text-anchor='end' font-size='12' fill='{INK}'>{html.escape(lab)}</text>")
        s.append(f"<rect x='{lw}' y='{y + 3}' width='{max(w, 1):.1f}' height='{rh - 8}' rx='3' fill='{HUE}'><title>{html.escape(lab)}: {v} {unit}. {html.escape(note)}</title></rect>")
        s.append(f"<text x='{lw + w + 6:.1f}' y='{y + 14}' font-size='12' fill='{INK}'>{v}</text><text x='{lw + w + 44:.1f}' y='{y + 14}' font-size='11' fill='{MUTED}'>{html.escape(note[:60])}</text>")
    s.append(f"<text x='{lw}' y='{h - 4}' font-size='11' fill='{MUTED}'>{html.escape(unit)}</text></svg>")
    return "".join(s)


def wave(rows, n, title, note):
    """schematic waveform: rows = [(name, [0/1 or label per cycle])]"""
    cw, rh, lw = 46, 30, 150
    W, H = lw + cw * n + 20, rh * len(rows) + 46
    s = [f"<svg viewBox='0 0 {W} {H}' width='100%' role='img' aria-label='{html.escape(title)}'>"]
    for c in range(n + 1):
        s.append(f"<line x1='{lw + c * cw}' y1='16' x2='{lw + c * cw}' y2='{H - 26}' stroke='{GRID}' stroke-width='1'/>")
    for c in range(n):
        s.append(f"<text x='{lw + c * cw + cw / 2}' y='12' text-anchor='middle' font-size='10' fill='{MUTED}'>{c + 1}</text>")
    for i, (name, vals) in enumerate(rows):
        y0 = 24 + i * rh
        s.append(f"<text x='{lw - 8}' y='{y0 + 14}' text-anchor='end' font-size='12' fill='{INK}'>{html.escape(name)}</text>")
        for c, v in enumerate(vals):
            x = lw + c * cw
            if isinstance(v, str):
                if v:
                    s.append(f"<rect x='{x + 1}' y='{y0 + 2}' width='{cw - 2}' height='{rh - 12}' rx='3' fill='{HUE2}'/><text x='{x + cw / 2}' y='{y0 + 15}' text-anchor='middle' font-size='10' fill='{INK}'>{html.escape(v)}</text>")
                else:
                    s.append(f"<line x1='{x}' y1='{y0 + rh - 10}' x2='{x + cw}' y2='{y0 + rh - 10}' stroke='{MUTED}' stroke-width='1'/>")
            else:
                yy = y0 + (2 if v else rh - 10)
                s.append(f"<line x1='{x}' y1='{yy}' x2='{x + cw}' y2='{yy}' stroke='{HUE}' stroke-width='2'/>")
                if c + 1 < len(vals) and not isinstance(vals[c + 1], str) and vals[c + 1] != v:
                    s.append(f"<line x1='{x + cw}' y1='{y0 + 2}' x2='{x + cw}' y2='{y0 + rh - 10}' stroke='{HUE}' stroke-width='2'/>")
    s.append(f"<text x='{lw}' y='{H - 8}' font-size='11' fill='{MUTED}'>{html.escape(note)}</text></svg>")
    return "".join(s)


def timeline(exp, title):
    """the events of a protocol experiment from its transaction log (real data): one row per event kind, one mark per cycle"""
    p = os.path.join(OUT, exp, "events.jsonl.gz")
    if not os.path.exists(p):
        return "<p><i>not run</i></p>"
    ev = [json.loads(l) for l in gzip.open(p, "rt")]
    kinds = [("dma_descriptor_accepted", "descriptor acceptance"), ("link_beat_accepted", "beat acceptance (link words)"), ("dma_words_taken_from_ingress", "data delivery (words to lanes)"), ("l0_write_committed", "destination write commit"),
             ("dma_descriptor_completed", "descriptor completion"), ("vector_descriptor_accepted", "dependent consumer released"), ("l0_read_granted", "consumer reads"), ("reset", "reset")]
    kinds = [(k, n) for k, n in kinds if any(e["event"] == k for e in ev)]
    last = max(e["cycle"] for e in ev)
    lw, rh, W = 210, 20, 900
    sc = (W - lw - 20) / (last + 1)
    H = rh * len(kinds) + 40
    s = [f"<svg viewBox='0 0 {W} {H}' width='100%' role='img' aria-label='{html.escape(title)}'>"]
    for i, (k, name) in enumerate(kinds):
        y = 8 + i * rh
        s.append(f"<text x='{lw - 8}' y='{y + 13}' text-anchor='end' font-size='12' fill='{INK}'>{name}</text><line x1='{lw}' y1='{y + rh - 3}' x2='{W - 20}' y2='{y + rh - 3}' stroke='{GRID}'/>")
        cyc = {}
        for e in ev:
            if e["event"] == k:
                cyc[e["cycle"]] = cyc.get(e["cycle"], 0) + (int(e["args"][0]) if k in ("link_beat_accepted", "dma_words_taken_from_ingress") else 1)
        for c, nn in cyc.items():
            w = max(sc * (int(next(e["args"][0] for e in ev if e["event"] == "reset" and e["cycle"] == c)) if k == "reset" else 1), 2)
            s.append(f"<rect x='{lw + c * sc:.1f}' y='{y + 3}' width='{w:.1f}' height='{rh - 8}' fill='{WARN if k == 'reset' else HUE}'><title>cycle {c}: {name}{'' if k == 'reset' else ', ' + str(nn)}</title></rect>")
    for c in range(0, last + 1, max(1, (last + 1) // 10)):
        s.append(f"<text x='{lw + c * sc:.1f}' y='{H - 16}' font-size='10' fill='{MUTED}' text-anchor='middle'>{c}</text>")
    s.append(f"<text x='{lw}' y='{H - 3}' font-size='11' fill='{MUTED}'>cycle (from the transaction log of results/pe1_1/{exp}; RTL-SIMULATED)</text></svg>")
    return "".join(s)


def write(S, G):
    cp = json.load(open(os.path.join(OUT, "critical_paths.json")))["jobs"] if os.path.exists(os.path.join(OUT, "critical_paths.json")) else {}
    items = sorted([(k, v["gate_level"]["depth_nand2"], f"{v['gate_level'].get('startpoint')} -> {v['gate_level'].get('endpoint')}") for k, v in cp.items() if "error" not in v and v["gate_level"].get("depth_nand2")], key=lambda x: -x[1])
    arch = open(os.path.join(ROOT, "docs", "14_pe1_1_memory_architecture.md")).read()
    arch = arch[arch.index("```text") + 8:arch.index("```", arch.index("```text") + 8)]
    rv = wave([("clk edge", [""] * 8), ("valid", [0, 1, 1, 1, 1, 0, 1, 1]), ("ready", [1, 0, 0, 1, 0, 0, 1, 1]), ("payload", ["", "A", "A", "A", "", "", "B", "C"]), ("transfer", ["", "", "", "A", "", "", "B", "C"])], 8,
              "ready / valid", "Schematic of rules RV1 to RV3 (not simulation data): A is offered in cycle 2, held unchanged while ready is low, transferred in cycle 4.")
    ct = wave([("count (offered)", ["4", "4", "2", "4", "3", "", "1", ""]), ("take (accepted)", ["4", "2", "2", "1", "3", "", "1", ""]), ("words on the link", ["0-3", "4-7", "6,7", "8-11", "9-11", "", "12", ""]), ("room in buffer", ["8", "2", "2", "1", "4", "", "", ""])], 8,
              "count / take", "Schematic of rules CT1 to CT4 (not simulation data): untaken words 6,7 and 9-11 are offered again, first and unchanged; never more than the width (4).")
    acc = "".join(f"<tr><td>{a['n']}</td><td>{html.escape(a['criterion'])}</td><td>{html.escape(a['evidence'])}</td><td class='{'ok' if a['met'] else 'no'}'>{'met' if a['met'] else 'NOT met'}</td></tr>" for a in S["acceptance"])
    plan = open(os.path.join(ROOT, "docs", "21_pe1_2_experiment_plan.md")).read()
    cand = plan[plan.index("## Candidates"):plan.index("## Comparison methodology")].split("\n", 2)[2]
    risks = open(os.path.join(ROOT, "docs", "19_critical_path_analysis.md")).read()
    risk = risks[risks.index("| Rank | Risk"):risks.index("Cross-module combinational paths found")]
    openi = open(os.path.join(ROOT, "docs", "20_pe1_1_engineering_closure.md")).read()
    openi = openi[openi.index("## What remains open") + 21:]
    doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>AIX-PE PE-1.1 engineering report</title>
<style>
body{{font:14px/1.5 -apple-system,Segoe UI,Helvetica,Arial,sans-serif;color:{INK};max-width:1180px;margin:24px auto;padding:0 20px;background:#fff}}
h1{{font-size:24px;margin-bottom:4px}} h2{{font-size:18px;margin-top:34px;border-bottom:1px solid {GRID};padding-bottom:4px}} h3{{font-size:15px;margin-top:22px}}
.tw{{overflow-x:auto}} table{{border-collapse:collapse;font-size:12px;margin:8px 0}} th,td{{border:1px solid {GRID};padding:4px 7px;vertical-align:top;text-align:left}} th{{background:#f6f8fa}}
code{{font-size:11.5px;background:#f6f8fa;padding:0 3px;border-radius:3px}} pre{{background:#f6f8fa;padding:12px;overflow-x:auto;font-size:12px;line-height:1.35}}
.ok{{color:#1a7f37;font-weight:600}} .no{{color:#b42318;font-weight:600}} .note{{color:{MUTED};font-size:12.5px}} li{{margin-left:18px}}
</style></head><body>
<h1>AIX-PE phase PE-1.1: memory interface contract and engineering closure</h1>
<p class="note">Generated by <code>python3 tools/pe1_1.py summary</code> from the files in <code>results/pe1_1/</code>. Baseline: tag <code>{S['baseline']['tag']}</code>, commit <code>{S['baseline']['commit']}</code>.
Evidence classes are named with every result: RTL-SIMULATED, CYCLE-SIMULATED, FUNCTIONAL-SIMULATED, SYNTHESIZED (generic gates), FORMALLY-VERIFIED (bounded unless stated), ANALYTICAL. Nothing in this report is a timing, an area or a power of any technology.</p>
<h2>Acceptance</h2><div class="tw"><table><thead><tr><th>#</th><th>Criterion</th><th>Evidence</th><th>Status</th></tr></thead><tbody>{acc}</tbody></table></div>
<h2>1. Memory subsystem architecture</h2><p>The intended long-term boundary with the status of each element. The diagram as a whole is <b>not</b> implemented hardware (docs/14).</p><pre>{html.escape(arch)}</pre>
<h2>2. Interface contract and timing</h2>
<h3>Rules</h3>{md_table(G['pe11_rules']())}
<h3>Ready / valid</h3>{rv}
<h3>Count / take link (the DMA physical link)</h3>{ct}
<h3>One DMA descriptor on the RTL: acceptance, beats, delivery, commit, completion</h3>{timeline('trace1_continuous_dma_transfer', 'continuous transfer')}
<h3>A dependent consumer: released by the completion, reads the new data</h3>{timeline('trace5b_dependent_consumer_release_protocol', 'dependent consumer')}
<h3>Reset during an active transfer, and recovery</h3>{timeline('trace7_reset_recovery', 'reset')}
<h3>Channels</h3>{md_table(G['pe11_channels']())}
<h3>DMA descriptor, version 1</h3>{md_table(G['pe11_descriptor']())}
<h2>3. Engineering closure</h2>
<h3>A. Operand feeder synthesis</h3><p>Root cause: the synthesis script's parameter rewriting replaced only the first token of a parameter default (<code>(BW &lt; KMAX) ? BW : KMAX</code> became a syntax error). No RTL change.</p>{md_table(G['pe11_feeder']())}
<h3>B. Deterministic stimulus (tb_fwd under Verilator 5.020 and 5.054)</h3><p>Cause, by experiment: Verilator 5.020 evaluates the side-effecting expression of <code>case (rnd() % 12)</code> once per case item; 5.054 once. The <code>&amp;&amp;</code> / <code>?:</code> operands suspected in PE-0 are evaluated alike by both.</p>{md_table(G['pe11_fwd']())}
<h2>4. Regression: before and after</h2><p>Before = PE-0 at the baseline tag; the stimulus is unchanged (same workload files and seeds). Both harnesses, contract monitors on.</p>{md_table(G['pe11_regression']())}
<h2>5. Protocol verification</h2>{md_table(G['pe11_protocol']())}
<h2>6. Formal verification coverage</h2>{md_table(G['pe11_formal']())}
<h2>7. Critical-path attribution</h2><p>Measured NAND2 levels on the longest path of each module (generic flow, <code>ltp</code>), with the path's start and end. <b>NAND2 levels are not delays</b>: this is a ranking of structural risk, not timing against 1.5 GHz.</p>
{bars(items, 'NAND2 levels on the longest topological path (SYNTHESIZED, generic gates)')}
{md_table(G['pe11_critpath']())}
<h3>Timing-risk register (suggested future boundaries; none applied)</h3>{md_table(risk)}
<h2>8. Synthesis</h2>{md_table(G['pe11_synth']())}
<h2>9. Representative profiling traces</h2><p>Open <code>perfetto.json</code> of an experiment in ui.perfetto.dev (one cycle = one microsecond).</p>{md_table(G['pe11_experiments']())}
<h2>10. Remaining risks and open items</h2>{md_table(openi)}
<h2>11. PE-1.2 experimental plan (proposed; not started)</h2><p>Candidates to compare under the unchanged contract (docs/21); none is selected.</p>{md_table(cand)}
</body></html>
"""
    open(os.path.join(OUT, "report.html"), "w").write(doc)
