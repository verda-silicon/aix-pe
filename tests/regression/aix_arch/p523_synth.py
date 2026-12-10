#!/usr/bin/env python3
"""Phase 5.2.3: Yosys cell counts of the banked L0's logic (docs/53). -> results/phase5_2_3/synth.json

    python3 tb/p523_synth.py          needs yosys on PATH

Flow and gate-equivalent weights are those of rtl_est/synth.py. Evidence class: SYNTHESIZED to a generic gate library.
No area, no frequency, no power; no SRAM macro exists here. Two things are counted at the 64x64 target widths (256-byte bus):

  reader    rtl/l0/l0_reader.v alone: assembly slots, word requests, the shifter that aligns a beat;
  banked    rtl/l0/l0_banked.v with banks of only 4 words: arbitration, address map, response multiplexers and the
            banks' output registers. The storage itself is NOT in these numbers (4 words per bank are subtracted as
            flip-flops, the rest of a bank is an SRAM macro in any implementation).
"""
from __future__ import annotations

import json, math, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "rtl_est"))
import synth as S  # noqa: E402

OUT = os.path.join(ROOT, "results", "phase5_2_3")
L0 = [os.path.join(ROOT, "rtl", "l0", f) for f in ("l0_banked.v", "l0_bank.v")]
RD = [os.path.join(ROOT, "rtl", "l0", "l0_reader.v")]
BUSB, CAP = 256, 256 * 1024
lg = lambda x: max(1, math.ceil(math.log2(x)))

# name: (NB, WB, extra parameters, description)
ORGS = {
    "b2x128": (2, 128, {}, "2 banks of 128-byte words (256 B/cycle)"), "b4x64": (4, 64, {}, "4 x 64 (256 B/cycle)"), "b8x32": (8, 32, {}, "8 x 32 (256 B/cycle)"),
    "b4x128": (4, 128, {}, "4 x 128 (512 B/cycle)"), "b8x64": (8, 64, {}, "8 x 64 (512 B/cycle)"), "b16x32": (16, 32, {}, "16 x 32 (512 B/cycle)"),
    "b4x64_fix": (4, 64, dict(FIXED=1), "4 x 64, lane j wired to bank j"), "b8x64_fix": (8, 64, dict(FIXED=1), "8 x 64, lane j wired to banks j and j + 4"),
    "b4x64_sp": (4, 64, dict(TP=0), "4 x 64, single-port banks"), "b8x64_sp": (8, 64, dict(TP=0), "8 x 64, single-port banks"),
    "b8x64_2rd": (8, 64, dict(NRC=2), "8 x 64, two readers (partition-local feeders)"), "b4x64_r2": (4, 64, dict(RLAT=2), "4 x 64, read latency 2"),
}
READERS = {"wb128": (128, {}, "128-byte words: 3 lanes"), "wb64": (64, {}, "64-byte words: 5 lanes"), "wb32": (32, {}, "32-byte words: 9 lanes"), "wb64_fix": (64, dict(FIXED=1), "64-byte words, aligned beats only: 4 lanes, no shift"),
           "wb64_rb4": (64, dict(RB=4), "64-byte words, 4 slots"), "wb64_rb8": (64, dict(RB=8), "64-byte words, 8 slots")}


def main():
    ver = subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip()
    out = dict(tool=ver, evidence="SYNTHESIZED (generic gates; no cell library, no SRAM macro, no wires)", method="rtl_est/synth.py run(): yosys synth; abc -g NAND", bus_bytes=BUSB, capacity_bytes=CAP, reader={}, banked={})
    for name, (wb, kw, desc) in READERS.items():
        fixed = kw.get("FIXED", 0); rb = kw.get("RB", 6)
        nl = BUSB // wb + (0 if fixed else 1)
        par = dict(NL=nl, WB=wb, AWD=lg(CAP // wb), BUSB=BUSB, RB=rb, TGW=lg(rb), MW=24, SHW=lg(wb), NBW=lg(BUSB + 1), NWW=lg(nl + 1))
        r = S.run(f"l0_reader_{name}", "l0_reader", RD, par, timeout=3600)
        r.update(description=desc, lanes=nl, slots=rb, slot_data_bits=rb * nl * wb * 8)
        out["reader"][name] = r
        print("reader", name, {k: r.get(k) for k in ("nand2", "ff", "ge_low", "ge_high", "error")}, flush=True)
    for name, (nb, wb, kw, desc) in ORGS.items():
        fixed, nrc = kw.get("FIXED", 0), kw.get("NRC", 1)
        nl = BUSB // wb + (0 if fixed else 1)
        depth = 4
        par = dict(NB=nb, WB=wb, DEPTH=depth, AWD=lg(nb * depth), RLAT=kw.get("RLAT", 1), TP=kw.get("TP", 1), MAP=0, NRC=nrc, NL=nl, TGW=3, MASKG=1, RDW=0, ARB=0, ACC=1, FIXED=fixed)
        r = S.run(f"l0_banked_{name}", "l0_banked", L0, par, timeout=3600)
        if "ff" in r:
            stor = nb * depth * wb * 8
            r.update(storage_bits_subtracted=stor, ff_without_storage=r["ff"] - stor, ge_high_without_storage=round(r["ge_high"] - 5.5 * stor), ge_low_without_storage=round(r["ge_low"] - 4.5 * stor))
        r.update(description=desc, banks=nb, word_bytes=wb, real_depth_words=CAP // (nb * wb), lanes=nl, readers=nrc, response_mux_inputs_per_lane=(nb // nl if fixed else nb), read_data_bits=nb * wb * 8,
                 note="the write-data multiplexing inside the 4-word stand-in banks is part of the count; a macro has it inside")
        out["banked"][name] = r
        print("banked", name, {k: r.get(k) for k in ("nand2", "ff", "ff_without_storage", "ge_high_without_storage", "error")}, flush=True)
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(os.path.join(OUT, "synth.json"), "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
