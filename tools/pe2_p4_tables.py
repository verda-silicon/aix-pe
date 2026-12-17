#!/usr/bin/env python3
"""Derived tables of the PE-2 P4 specification (docs/113). ARITHMETIC ONLY: closed forms of the engine's number representation
(rtl/matrix/mx_cell.v, win2f32.v) and of the analytical model's rates. No simulation, no numerical experiment, no model run.

    python3 tools/pe2_p4_tables.py            # prints the tables (markdown)
"""
import math

KMAX, PMAX = 128, 255 * 255                    # engine-job depth; largest product of two 8-bit significands
KS = (4096, 8192, 16384, 32768, 65536)
WS = (48, 56, 64)


def table(h, rows):
    return "\n".join(["| " + " | ".join(map(str, h)) + " |", "|" + "---|" * len(h)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows])


def ulp(x):                                    # 2^x as text
    return f"2^{x}" if x < 0 else str(2 ** x)


def numerics():
    """S_max = W - 17 - log2 K (no overflow by construction: K * 255^2 * 2^S <= 2^(W-1) - 1).
    Worst-case truncation error of a result at the scale of ONE largest product (leading bit S + 15): K * 2^(8 - S) ulp of binary32."""
    rows = [[128, 48, 24, "yes (today)", ulp(7 + 8 - 24), 24 + 16, "the existing engine"]]
    for k in KS:
        lk = int(math.log2(k))
        for w in WS:
            s = w - 17 - lk
            assert k * PMAX * 2 ** s <= 2 ** (w - 1) - 1          # the overflow bound, exactly
            rows.append([k, w, s, "yes" if s == 24 else "no", ulp(lk + 8 - s), s + 16, ""])
        if 17 + lk + 24 not in WS:
            rows.append([k, 17 + lk + 24, 24, "yes", ulp(lk + 8 - 24), 40, "smallest W that keeps S = 24"])
    return table(["KPRODUCT_MAX", "W (accumulator bits)", "largest S without overflow", "single-job results bit-identical to today (S = 24)",
                  "worst-case truncation error, ulp of a result at largest-product scale", "exponent window below the largest product (bits)", "note"], rows)


def occupancy(n=64, word=64, words_per_cycle=4):
    """one product m x K x n at n = 64 in blocks of KMAX: blocks, array cycles (resident: k per non-final block, k + n - 1 for the last),
    operand bytes, the cycles the link needs for them, and the projection at the cycle model's measured rate for K = 512 (4,600 cycles for 24 blocks)."""
    rows = []
    for k in (512,) + KS:
        g = k // KMAX; arr = (g - 1) * KMAX + KMAX + n - 1; ob = 2 * n * k * 2; link = ob / (word * words_per_cycle)
        rows.append([k, g, arr, f"{ob / 1024:.0f} KiB", f"{link:.0f}", f"{link / arr:.2f}", round(g * 4600 / 24), f"{2 * n} B", f"{g * 2 * n / 1024:.1f} KiB", f"{ob / 1024:.0f} KiB"])
    return table(["product K", "K-blocks", "array cycles (lower bound)", "operand bytes (A and B bands)", "link cycles for the operands (256 B / cycle)", "operand demand / supply",
                  "cycles at the modelled rate (PROJECTED, extrapolated)", "metadata: product references", "metadata: per-block sidecar reduced in the PE", "pre-scan: extra operand traffic"], rows)


if __name__ == "__main__":
    print(numerics()); print(); print(occupancy())
