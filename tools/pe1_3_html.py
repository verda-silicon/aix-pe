"""results/pe1_3/report.html: the engineering report of PE-1.3, one self-contained file built from the sections of results/pe1_3/analysis.md
(tools/pe1_3_report.py passes the summary and the generated markdown) and three bar charts of the Pareto table. No number is typed here."""
import html, os
from pe1_1_html import md_table, bars, INK, MUTED, GRID

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "results", "pe1_3")
SKETCH = """ L1 (BEHAVIOURAL MODEL)                                  PE: matrix / L0 subsystem (RTL)
 +-----------------+   read request (address, words)
 |                 |<----------------------------------- DMA scheduler (behavioural, in the harness)
 |  byte-addressed |   ingress link (count / take)       +---------+    +--------+   write lanes    +--------------------+
 |  storage        |------------------------------------>| C       |--->| l0_dma |----------------->|                    |
 |                 |                                     | ingress |    +--------+   (W3, unchanged) |   banked L0        |
 |  latencies,     |   L1 write request (addr, len, id)  +---------+                                |   NB banks, 1R1W   |
 |  windows,       |<-----------------------------------+------------------+        read lanes      |                    |
 |  credits,       |   egress link (count / take)       |  l0_dma_out      |<---------------------->|   read arbiter per |
 |  outstanding    |<-----------------------------------|  response store  |  grant per bank;       |   bank: R0 .. R3   |
 |  limits         |   commit acknowledgment (id, epoch)|  [C egress FIFO] |  word back after RLAT  |                    |
 |                 |----------------------------------->|  completion (id) |                        |   matrix readers,  |
 +-----------------+                                    +------------------+                        |   vector client    |
                                                                                                    +--------------------+
 A read is requested only for a word that holds a reserved slot of the response store: stored + reserved <= capacity."""


def write(S, md):
    par = [r for r in S["pareto"] if r["engine_ge_without_payload_64B"] not in ("", None)]
    ge = bars([(r["hardware"], r["engine_ge_without_payload_64B"] + (r["arbiters_ge_8_banks"] or 0), f"engine {r['engine_ge_without_payload_64B']} + arbiters {r['arbiters_ge_8_banks']}; payload {r['payload_bits_64B']} bits") for r in par],
              "logic gate equivalents without payload storage: read-out engine + eight bank arbiters, 64-byte words (SYNTHESIZED, generic)")
    cy = bars([(r["hardware"], r["total_cycles_ratio_mean"], f"matrix cycles {r['matrix_cycles_ratio_mean']} (worst {r['matrix_cycles_ratio_worst']})") for r in S["pareto"] if r["total_cycles_ratio_mean"] not in ("", None)],
              "total execution cycles relative to the reference point, mean over the reduced-scale RTL runs (RTL-SIMULATED)")
    wt = bars([(r["hardware"], max(r["read_out_wait_max"] or 0, 0.01), f"matrix {r['matrix_wait_max']}, vector {r['vector_wait_max']}; bound: {r['wait_bound_proved']}") for r in S["pareto"] if r["read_out_wait_max"] not in ("", None)],
              "longest wait of a read-out request for a bank in any reduced-scale run, cycles (RTL-SIMULATED)")
    body, buf = [], []

    def flush():
        if buf:
            body.append(md_table("\n".join(buf))); buf.clear()
    for l in md:
        if l.startswith("### "):
            flush(); body.append(f"<h3>{html.escape(l[4:])}</h3>")
        elif l.startswith("## "):
            flush(); body.append(f"<h2>{html.escape(l[3:])}</h2>")
            if l[3:].startswith("Pareto"):
                body.append(f"<h3>Logic</h3>{ge}<h3>Cycles</h3>{cy}<h3>Longest read-out wait</h3>{wt}")
        elif l.startswith("# "):
            flush()
        else:
            buf.append(l)
    flush()
    met = sum(a["met"] for a in S["acceptance"])
    doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>AIX-PE PE-1.3 engineering report</title>
<style>
body{{font:14px/1.5 -apple-system,Segoe UI,Helvetica,Arial,sans-serif;color:{INK};max-width:1240px;margin:24px auto;padding:0 20px;background:#fff}}
h1{{font-size:24px;margin-bottom:4px}} h2{{font-size:18px;margin-top:34px;border-bottom:1px solid {GRID};padding-bottom:4px}} h3{{font-size:15px;margin-top:22px}}
.tw{{overflow-x:auto}} table{{border-collapse:collapse;font-size:12px;margin:8px 0}} th,td{{border:1px solid {GRID};padding:4px 7px;vertical-align:top;text-align:left}} th{{background:#f6f8fa}}
code{{font-size:11.5px;background:#f6f8fa;padding:0 3px;border-radius:3px}} pre{{background:#f6f8fa;padding:12px;overflow-x:auto;font-size:12px;line-height:1.35}}
.note{{color:{MUTED};font-size:12.5px}} li{{margin-left:18px}}
</style></head><body>
<h1>AIX-PE, phase PE-1.3: bidirectional DMA and L0 read arbitration</h1>
<p class="note">Generated from results/pe1_3/ by tools/pe1_3.py summary. {met} of {len(S['acceptance'])} acceptance criteria met. Working candidate for review: <b>{html.escape(S['candidate'])}</b>; nothing is frozen.
The L1 side of every experiment is a behavioural model. Gate equivalents are not an area and NAND2 levels are not a delay.</p>
<h2>Structure (schematic)</h2><pre>{html.escape(SKETCH)}</pre>
{''.join(body)}
</body></html>
"""
    open(os.path.join(OUT, "report.html"), "w").write(doc)
