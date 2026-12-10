#!/usr/bin/env python3
"""Phase 5.2.4c: Yosys cell counts of the result FIFO and of a converter bank (docs/56). -> results/phase5_2_4c/synth.json

    python3 tb/p524c_synth.py          needs yosys on PATH

Flow and gate-equivalent weights are those of rtl_est/synth.py. Evidence class: SYNTHESIZED to a generic gate library.
No area, no frequency, no power. At the 64x64 target:

  fifo      rtl/fwd/drain_fwd.v (the result path: FIFO of F rows of 64 binary32 values, epilogue register) for the
            depths of the sweep, with and without the dual push;
  bank      rtl_est/conv_bank.v, a proxy of one converter bank of rtl/mx/mx_stream.v (per column a row multiplexer and a
            window-to-binary32 converter): the shared bank reaches all 64 rows, a second bank the 32 rows of partition 1.
            The columns of a bank are identical and independent of each other, so ONE column is synthesized and the
            counts are multiplied by the 64 columns. The whole engine is not synthesized at this size.

Results already in synth.json are kept (a depth that has been synthesized is not run again); delete the file to redo all.
"""
from __future__ import annotations

import json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "rtl_est"))
import synth as S  # noqa: E402

OUT = os.path.join(ROOT, "results", "phase5_2_4c")
C, R = 64, 64
FIFO = [(1, 0), (2, 0), (4, 0), (8, 0), (16, 0), (32, 0), (4, 1), (16, 1), (32, 1)]
BANKS = {"shared_64_rows": (64, "the shared bank: 64 columns, every one of the 64 rows"), "second_32_rows": (32, "a second bank for partition 1: 64 columns, its 32 rows")}


def main():
    ver = subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip()
    path = os.path.join(OUT, "synth.json")
    old = json.load(open(path)) if os.path.exists(path) else {}
    out = dict(tool=ver, evidence="SYNTHESIZED (generic gates; no cell library, no wires)", method="rtl_est/synth.py run(): yosys synth; abc -g NAND", C=C, R=R, fifo={}, bank={})
    for F, dp in FIFO:
        key = f"f{F}" + ("_dual" if dp else "")
        if old.get("tool") == ver and old.get("fifo", {}).get(key, {}).get("ge_high"):
            out["fifo"][key] = old["fifo"][key]
            continue
        fw = max(1, (F).bit_length())
        r = S.run(f"drain_fwd_f{F}_dp{dp}", "drain_fwd", [os.path.join(ROOT, "rtl", "fwd", "drain_fwd.v")], dict(C=C, F=F, FW=fw, RW=7, DP=dp), timeout=7200)
        r.update(rows=F, dual_push=bool(dp), row_bits=C * 32 + 9, storage_bits=F * (C * 32 + 9))
        out["fifo"][f"f{F}" + ("_dual" if dp else "")] = r
        print("fifo", F, dp, {k: r.get(k) for k in ("nand2", "ff", "ge_low", "ge_high", "error")}, flush=True)
    for name, (rows, desc) in BANKS.items():
        r = S.run(f"conv_bank_{name}", "conv_bank", [os.path.join(ROOT, "rtl_est", "conv_bank.v"), os.path.join(ROOT, "rtl", "mx", "win2f32.v")], dict(C=1, ROWS=rows, W=48, S=24), timeout=7200)
        if r.get("ge_high"):
            r["one_column"] = {k: r[k] for k in ("nand2", "ff", "ge_low", "ge_high")}
            for k in ("nand2", "ff", "ge_low", "ge_high"):
                r[k] = r[k] * C
        r.update(description=desc, columns=C, rows_reached=rows, converters=C, scaled_from_one_column=True)
        out["bank"][name] = r
        print("bank", name, {k: r.get(k) for k in ("nand2", "ff", "ge_low", "ge_high", "error")}, flush=True)
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(os.path.join(OUT, "synth.json"), "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
