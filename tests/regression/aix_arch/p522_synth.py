#!/usr/bin/env python3
"""Phase 5.2.2: Yosys cell counts of the operand feeder configurations (docs/52). -> results/phase5_2_2/synth.json

    python3 tb/p522_synth.py          (or: python3 tb/p522.py synth)      needs yosys on PATH

Flow and gate-equivalent weights are those of rtl_est/synth.py (yosys `synth`, `abc -g NAND`); see its docstring for
what the GE range means. Evidence class: SYNTHESIZED to a generic gate library. No area in um2, no frequency, no
power: there is no cell library, no SRAM macro and no wire model here. Three things are counted:

  feeder    rtl/mx/mx_feed.v alone, at the 16x16 experiment parameters and at the 64x64 target parameters
            (unpacking, staging registers, port steering);
  engine    rtl/mx/mx_stream.v at 8x8, KMAX 16, with the operand-buffer write side of each kind of feeder
            (segmented A rows, two A write ports, B banks): what the write side costs inside the engine;
  wires     the data wires a feeder drives into the buffers (computed, model/aixv2/p522_model.py storage).
"""
from __future__ import annotations

import json, math, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "rtl_est"))
import synth as S  # noqa: E402
from model.aixv2 import p522_model as M  # noqa: E402

OUT = os.path.join(ROOT, "results", "phase5_2_2")
FEED = [os.path.join(ROOT, "rtl", "mx", "mx_feed.v")]
MXS = [os.path.join(ROOT, "rtl", "mx", f) for f in ("mx_stream.v", "mx_cell.v", "win2f32.v")]
lg = lambda x: max(1, math.ceil(math.log2(x)))


def feed_params(R, C, KMAX, NP=1, BW=None, PF=1, BWR=1, TOPO=0, DENSE=0):
    BW = BW or max(KMAX, C)
    AW = min(BW, KMAX)
    return dict(R=R, C=C, KMAX=KMAX, RW=lg(R) + 1, CW=lg(C) + 1, KW=lg(KMAX) + 1, NP=NP, BW=BW, PF=PF, BWR=BWR, TOPO=TOPO, DENSE=DENSE, SW=lg(KMAX // AW), PW=max(1, math.ceil(math.log2(PF + 1))))


# name: (feeder keyword arguments in units of C for BW, description)
FEEDERS = {
    "A_row": (dict(bwc=None), "existing shared feeder, bus = KMAX elements"),
    "A_2c": (dict(bwc=2), "shared, bus 2C: A rows in segments"),
    "B1_pf2_w2": (dict(bwc=2, PF=2, BWR=2), "2 B rows per beat, 2 banks (no staging)"),
    "B1_pf2_w1": (dict(bwc=2, PF=2, BWR=1), "2 B rows per beat, 1 row staged"),
    "B1_pf4_w4": (dict(bwc=4, PF=4, BWR=4), "4 B rows per beat, 4 banks"),
    "B1_pf4_w1": (dict(bwc=4, PF=4, BWR=1), "4 B rows per beat, 3 rows staged"),
    "B1_pf8_w1": (dict(bwc=8, PF=8, BWR=1), "8 B rows per beat, 7 rows staged"),
    "B1_dense_w1": (dict(bwc=2, PF=8, BWR=1, DENSE=1), "dense packing into 2C, up to 8 rows per beat, 7 staged"),
    "C_2c": (dict(bwc=2, NP=2, TOPO=1), "A port + B port"),
    "C_2c_pf2": (dict(bwc=2, NP=2, TOPO=1, PF=2, BWR=2), "A port + B port, 2 B rows per beat, 2 banks"),
    "D_2c": (dict(bwc=2, NP=2, TOPO=2), "one port per partition"),
    "D_2c_pf2": (dict(bwc=2, NP=2, TOPO=2, PF=2, BWR=2), "one port per partition, 2 B rows per beat, 2 banks"),
    "D_2c_pf2_w1": (dict(bwc=2, NP=2, TOPO=2, PF=2, BWR=1), "one port per partition, 2 B rows per beat, 1 row staged per partition"),
}
ENGINE = {  # write side of the engine at 8x8, KMAX 16 (C = 8)
    "default": (dict(), "one A port writing a whole row, one B row per cycle (phase 5.1 write)"),
    "a_segments": (dict(AW=8, SW=1), "A rows written in 2 segments of 8 elements"),
    "b_2_banks": (dict(NBW=2), "2 B rows per cycle (2 banks)"),
    "b_4_banks": (dict(NBW=4), "4 B rows per cycle (4 banks)"),
    "a_2_ports": (dict(NAW=2), "2 A write ports, one per half"),
    "a_2_ports_b_2_banks_segments": (dict(NAW=2, NBW=2, AW=8, SW=1), "partition-local feeders with packing: 2 A ports, segments, 2 banks"),
}


def main():
    ver = subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip()
    out = dict(tool=ver, evidence="SYNTHESIZED (generic gates; no cell library, no SRAM macro, no wires)", method="rtl_est/synth.py run(): yosys synth; abc -g NAND; GE = weighted gate count, range low / high",
               feeder={}, engine={}, wires={})
    for scale, (R, C, KMAX) in (("16x16_kmax128", (16, 16, 128)), ("64x64_kmax128", (64, 64, 128))):
        out["feeder"][scale] = {}
        for name, (kw, desc) in FEEDERS.items():
            kw = dict(kw); bwc = kw.pop("bwc")
            par = feed_params(R, C, KMAX, BW=(bwc * C if bwc else None), **kw)
            r = S.run(f"mx_feed_{name}", "mx_feed", FEED, par, timeout=1800)
            feed = dict(NP=par["NP"], BW=par["BW"], PF=par["PF"], BWR=par["BWR"], TOPO=par["TOPO"], DENSE=par["DENSE"])
            st = M.storage(R, C, KMAX, 2, feed)
            r.update(description=desc, parameters=feed, staging_bits_expected=st["staging_bits"])
            out["feeder"][scale][name] = r
            out["wires"].setdefault(scale, {})[name] = dict(interface_bits=16 * par["BW"] * par["NP"], a_write_data_wires=st["a_write_data_wires"], b_write_data_wires_per_buffer=st["b_write_data_wires_per_buffer"],
                                                           staging_bits=st["staging_bits"])
            print(scale, name, {k: r.get(k) for k in ("nand2", "ff", "ge_low", "ge_high", "error")}, flush=True)
    for name, (kw, desc) in ENGINE.items():
        par = dict(R=8, C=8, KMAX=16, RW=4, CW=4, KW=5, NC=2); par.update(kw)
        r = S.run(f"mx_stream_{name}", "mx_stream", MXS, par, timeout=3600)
        r.update(description=desc, parameters=kw)
        out["engine"][name] = r
        print("engine", name, {k: r.get(k) for k in ("nand2", "ff", "ge_low", "ge_high", "error")}, flush=True)
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(os.path.join(OUT, "synth.json"), "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
