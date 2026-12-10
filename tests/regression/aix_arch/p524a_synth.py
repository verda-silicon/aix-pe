#!/usr/bin/env python3
"""Phase 5.2.4a: Yosys cell counts of the L0 write path (docs/54). -> results/phase5_2_4a/synth.json

    python3 tb/p524a_synth.py          needs yosys on PATH

Flow and gate-equivalent weights are those of rtl_est/synth.py. Evidence class: SYNTHESIZED to a generic gate library.
No area, no frequency, no power; no SRAM macro exists here. Two things are counted at the 64x64 target widths:

  writer    rtl/l0/l0_wback.v alone: the row register (4 C bytes), the destination queues, the word masks, the result-space
            address mapping;
  banked    rtl/l0/l0_banked.v with banks of only 4 words, for several write-side configurations on the same read side
            (one reader of the default feeder): one single-lane writer (the phase-5.2.3 write side), the result writer's
            four lanes, two and three clients of four lanes, fixed write-lane wiring. The storage itself is NOT in these
            numbers (4 words per bank are subtracted as flip-flops). What the write side adds is the difference to the
            single-lane row: per bank a write multiplexer over (clients x lanes) words of data, address and mask, and the
            write arbitration.
"""
from __future__ import annotations

import json, math, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "rtl_est"))
import synth as S  # noqa: E402

OUT = os.path.join(ROOT, "results", "phase5_2_4a")
L0 = [os.path.join(ROOT, "rtl", "l0", f) for f in ("l0_banked.v", "l0_bank.v")]
WBK = [os.path.join(ROOT, "rtl", "l0", "l0_wback.v")]
C, BUSB, CAP = 64, 256, 256 * 1024
lg = lambda x: max(1, math.ceil(math.log2(x)))

# name: (NB, WB, write-side parameters, description)
BANKED = {
    "b4x64_w1": (4, 64, dict(NWC=1, NWL=1), "4 x 64 1R1W, one write client of one lane (phase 5.2.3)"),
    "b4x64_wb": (4, 64, dict(NWC=1, NWL=4), "4 x 64 1R1W, the result writer alone (four lanes)"),
    "b4x64_2c": (4, 64, dict(NWC=2, NWL=4), "4 x 64 1R1W, two write clients of four lanes"),
    "b4x64_2c_rr": (4, 64, dict(NWC=2, NWL=4, WARB=1), "4 x 64 1R1W, two clients, round-robin write arbitration"),
    "b4x64_2c_wfix": (4, 64, dict(NWC=2, NWL=4, WFIX=1), "4 x 64 1R1W, two clients, write lane j wired to bank j"),
    "b4x64_3c": (4, 64, dict(NWC=3, NWL=4, WARB=1), "4 x 64 1R1W, three clients of four lanes, round robin"),
    "b4x64_sp_2c": (4, 64, dict(NWC=2, NWL=4, TP=0), "4 x 64 single-port, two clients of four lanes"),
    "b8x64_w1": (8, 64, dict(NWC=1, NWL=1), "8 x 64 1R1W, one write client of one lane (phase 5.2.3)"),
    "b8x64_2c": (8, 64, dict(NWC=2, NWL=4), "8 x 64 1R1W, two write clients of four lanes"),
    "b8x64_2c_wfix": (8, 64, dict(NWC=2, NWL=4, WFIX=1), "8 x 64 1R1W, two clients, write lane j wired to banks j and j + 4"),
    "b8x64_sp_2c": (8, 64, dict(NWC=2, NWL=4, TP=0), "8 x 64 single-port, two clients of four lanes"),
    "b8x32_2c": (8, 32, dict(NWC=2, NWL=8), "8 x 32 1R1W, two write clients of eight lanes"),
}
WRITERS = {"wb64": (4, 64, {}, "64-byte words: 4 lanes, byte mask"), "wb64_mg4": (4, 64, dict(MASKG=4), "64-byte words, one mask bit per 4 bytes (a binary32 element)"),
           "wb64_mg64": (4, 64, dict(MASKG=64), "64-byte words, whole-word writes only"), "wb32": (8, 32, {}, "32-byte words: 8 lanes"), "wb128": (4, 128, {}, "128-byte words: 2 lanes")}


def main():
    ver = subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip()
    out = dict(tool=ver, evidence="SYNTHESIZED (generic gates; no cell library, no SRAM macro, no wires)", method="rtl_est/synth.py run(): yosys synth; abc -g NAND", bus_bytes=BUSB, capacity_bytes=CAP, C=C, writer={}, banked={})
    for name, (nb, wb, kw, desc) in WRITERS.items():
        nwl = -(-4 * C // wb)
        par = dict(C=C, NB=nb, WB=wb, AWD=lg(CAP // wb), MASKG=kw.get("MASKG", 1), DQ=4, SW=8)
        r = S.run(f"l0_wback_{name}", "l0_wback", WBK, par, timeout=3600)
        r.update(description=desc, lanes=nwl, row_register_bits=nwl * wb * 8, mask_bits_per_lane=wb // kw.get("MASKG", 1), destination_queue_entries=2 * 4)
        out["writer"][name] = r
        print("writer", name, {k: r.get(k) for k in ("nand2", "ff", "ge_low", "ge_high", "error")}, flush=True)
    for name, (nb, wb, kw, desc) in BANKED.items():
        nl = BUSB // wb + 1
        depth = 4
        par = dict(NB=nb, WB=wb, DEPTH=depth, AWD=lg(nb * depth), RLAT=1, TP=kw.get("TP", 1), MAP=0, NRC=1, NL=nl, TGW=3, MASKG=1, RDW=0, ARB=0, ACC=1, FIXED=0,
                   NWC=kw["NWC"], NWL=kw["NWL"], WARB=kw.get("WARB", 0), WFIX=kw.get("WFIX", 0))
        r = S.run(f"l0_banked_{name}", "l0_banked", L0, par, timeout=3600)
        if "ff" in r:
            stor = nb * depth * wb * 8
            r.update(storage_bits_subtracted=stor, ff_without_storage=r["ff"] - stor, ge_high_without_storage=round(r["ge_high"] - 5.5 * stor), ge_low_without_storage=round(r["ge_low"] - 4.5 * stor))
        lanes = kw["NWC"] * kw["NWL"]
        r.update(description=desc, banks=nb, word_bytes=wb, write_clients=kw["NWC"], write_lanes_per_client=kw["NWL"], write_lanes=lanes, write_mux_inputs_per_bank=(kw["NWC"] * max(1, kw["NWL"] // nb) if kw.get("WFIX") else lanes),
                 physical_write_bits_into_the_array=lanes * wb * 8, banks_written_per_cycle_max=min(nb, lanes), baseline=("b4x64_w1" if nb == 4 and wb == 64 else "b8x64_w1" if nb == 8 and wb == 64 else None))
        out["banked"][name] = r
        print("banked", name, {k: r.get(k) for k in ("nand2", "ff", "ff_without_storage", "ge_high_without_storage", "error")}, flush=True)
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(os.path.join(OUT, "synth.json"), "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
