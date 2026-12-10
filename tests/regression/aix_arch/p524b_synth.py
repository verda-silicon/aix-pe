#!/usr/bin/env python3
"""Phase 5.2.4b: Yosys cell counts of the DMA refill client (docs/55). -> results/phase5_2_4b/synth.json

    python3 tb/p524b_synth.py          needs yosys on PATH

Flow and gate-equivalent weights are those of rtl_est/synth.py. Evidence class: SYNTHESIZED to a generic gate library.
No area, no frequency, no power. rtl/l0/l0_dma.v alone at the 64x64 target (256 KiB L0): lane registers (a word and its
address each), the descriptor queue of two, the address mapping. The write multiplexing its lanes add to the banked
array is in results/phase5_2_4a/synth.json (a third write client of four lanes).
"""
from __future__ import annotations

import json, math, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "rtl_est"))
import synth as S  # noqa: E402

OUT = os.path.join(ROOT, "results", "phase5_2_4b")
SRC = [os.path.join(ROOT, "rtl", "l0", "l0_dma.v")]
CAP = 256 * 1024
lg = lambda x: max(1, math.ceil(math.log2(x)))
DMAS = {"wb64_l1": (4, 64, 1, "64-byte words, one lane (64 B/cycle)"), "wb64_l2": (4, 64, 2, "64-byte words, two lanes (128 B/cycle)"), "wb64_l4": (4, 64, 4, "64-byte words, four lanes (256 B/cycle)"),
        "wb32_l8": (8, 32, 8, "32-byte words, eight lanes (256 B/cycle)"), "wb128_l2": (4, 128, 2, "128-byte words, two lanes (256 B/cycle)")}


def main():
    ver = subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip()
    out = dict(tool=ver, evidence="SYNTHESIZED (generic gates; no cell library, no SRAM macro, no wires)", method="rtl_est/synth.py run(): yosys synth; abc -g NAND", capacity_bytes=CAP, dma={})
    for name, (nb, wb, nwl, desc) in DMAS.items():
        r = S.run(f"l0_dma_{name}", "l0_dma", SRC, dict(NB=nb, WB=wb, AWD=lg(CAP // wb), NWL=nwl, DQ=2, LW=16, MASKG=1), timeout=3600)
        r.update(description=desc, lanes=nwl, word_bytes=wb, physical_write_bytes_per_cycle=nwl * wb, lane_register_bits=nwl * (wb * 8 + lg(CAP // wb) + 1))
        out["dma"][name] = r
        print("dma", name, {k: r.get(k) for k in ("nand2", "ff", "ge_low", "ge_high", "error")}, flush=True)
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(os.path.join(OUT, "synth.json"), "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
