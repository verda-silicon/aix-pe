#!/usr/bin/env python3
"""Phase 5.2.4d: Yosys cell counts of the synthetic vector-unit memory client (docs/57). -> results/phase5_2_4d/synth.json

    python3 tb/p524d_synth.py          needs yosys on PATH

Flow and gate-equivalent weights are those of rtl_est/synth.py. Evidence class: SYNTHESIZED to a generic gate library.
No area, no frequency, no power. rtl/l0/l0_vsyn.v with its L0 reader at the 64x64 target (256 KiB L0, 64-byte words):
what a second reading client and a third writing client of L0 need at the memory interface (reader slots for RB beats
of NL words, a held beat, NWL write lane registers, address mapping for three streams). The client's bytewise function
stands for a datapath that is not built; the count says nothing about the vector unit itself.
Results already in synth.json are kept; delete the file to redo all.
"""
from __future__ import annotations

import json, math, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "rtl_est"))
import synth as S  # noqa: E402

OUT = os.path.join(ROOT, "results", "phase5_2_4d")
SRC = [os.path.join(ROOT, "rtl", "l0", "l0_vsyn.v"), os.path.join(ROOT, "rtl", "l0", "l0_reader.v")]
CAP = 256 * 1024
lg = lambda x: max(1, math.ceil(math.log2(x)))
CL = {"l1": (4, 64, 1, 1, 6, "one read lane, one write lane (16 FP32 lanes per step)"), "l2": (4, 64, 2, 2, 6, "two read lanes, two write lanes (32 FP32 lanes)"),
      "l4": (4, 64, 4, 4, 6, "four read lanes, four write lanes (64 FP32 lanes)"), "l4_rb3": (4, 64, 4, 4, 3, "four lanes, three reader slots instead of six"),
      "bench": (4, 64, 5, 4, 6, "as instantiated in the bench: five read lanes (the feeder's count), four write lanes")}


def main():
    ver = subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip()
    path = os.path.join(OUT, "synth.json")
    old = json.load(open(path)) if os.path.exists(path) else {}
    out = dict(tool=ver, evidence="SYNTHESIZED (generic gates; no cell library, no SRAM macro, no wires)", method="rtl_est/synth.py run(): yosys synth; abc -g NAND", capacity_bytes=CAP, client={})
    for name, (nb, wb, nl, nwl, rb, desc) in CL.items():
        if old.get("tool") == ver and old.get("client", {}).get(name, {}).get("ge_high"):
            out["client"][name] = old["client"][name]
            continue
        awd = lg(CAP // wb)
        r = S.run(f"l0_vsyn_{name}", "l0_vsyn", SRC, dict(NB=nb, WB=wb, AWD=awd, NL=nl, NWL=nwl, RB=rb, TGW=lg(rb), DQ=2, LW=16, MASKG=1), timeout=7200)
        r.update(description=desc, read_lanes=nl, write_lanes=nwl, reader_slots=rb, word_bytes=wb, reader_data_bits=rb * nl * wb * 8, held_beat_bits=nl * wb * 8, write_lane_bits=nwl * (wb * 8 + awd + 1))
        out["client"][name] = r
        print("client", name, {k: r.get(k) for k in ("nand2", "ff", "ge_low", "ge_high", "error")}, flush=True)
        os.makedirs(OUT, exist_ok=True)
        json.dump(out, open(path, "w"), indent=1)
    json.dump(out, open(path, "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
