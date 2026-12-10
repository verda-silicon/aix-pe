#!/usr/bin/env python3
"""Stimulus and expected results for tb_mx.sv from the bit-accurate model (model/aixv2/numerics.py gemm_fixwin).
    python3 tb/mx/gen.py [R C KMAX rounds seed] -> tb/mx/vec.txt
Line formats (hex fields): L sel first idx cnt d[LD]  |  E part row y[C]  |  S mode shared v0 m0 k0 n0 v1 m1 k1 n1 seed probe
Rounds cover: FULL jobs, SPLIT with independent weights, SPLIT with shared weights, partition 1 alone with a mode-change
probe, partial and irregular tiles, special values (zero, subnormal, inf, NaN, wide exponents), random stalls and
output backpressure (seed != 0)."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from model.aixv2.numerics import f32_to_bf16, gemm_fixwin  # noqa: E402


def operands(rng, rows, cols, kind):
    x = rng.standard_normal((rows, cols)).astype(np.float32)
    if kind == "wide":
        x = (x * 2.0 ** rng.integers(-30, 31, (rows, cols))).astype(np.float32)
    if kind == "tiny":
        x = (x * 1e-22).astype(np.float32)
    b = f32_to_bf16(x).astype(np.uint16)
    if kind == "special":
        pool = np.array([0x0000, 0x8000, 0x0001, 0x007F, 0x7F80, 0xFF80, 0x7FC0, 0x7F7F, 0x0080], np.uint16)   # +-0, subnormals, +-inf, NaN, max, min normal
        mask = rng.random((rows, cols)) < 0.15
        b = np.where(mask, rng.choice(pool, (rows, cols)), b).astype(np.uint16)
    return b


def main():
    R, C, KMAX, rounds, seed = (int(v) for v in (sys.argv[1:6] + ["8", "8", "16", "120", "1"][len(sys.argv) - 1:]))
    H, LD = R // 2, max(KMAX, C)
    rng = np.random.default_rng(seed)
    out = []

    def load_a(row, vals):
        d = list(vals) + [0] * (LD - len(vals))
        out.append(f"L 0 0 {row:x} {len(vals):x} " + " ".join(f"{int(v):04x}" for v in d))

    def load_b(sel, B, n):
        for k in range(B.shape[0]):
            d = list(B[k]) + [0] * (LD - B.shape[1])
            out.append(f"L {sel:x} {1 if k == 0 else 0:x} {k:x} {n:x} " + " ".join(f"{int(v):04x}" for v in d))

    def expect(part, A, B):
        Y = gemm_fixwin([[int(v) for v in r] for r in A], [[int(v) for v in r] for r in B])
        for i, row in enumerate(Y):
            out.append(f"E {part:x} {i:x} " + " ".join(f"{(row[j] if j < len(row) else 0):08x}" for j in range(C)))

    n_jobs = 0
    for r in range(rounds):
        kind = ["gauss", "gauss", "wide", "special", "tiny"][r % 5]
        style = ["full", "split", "split_shared", "p1_only", "full_small"][(r // 5) % 5]
        sd = 0 if (r < 10 or r % 5 == 0) else int(rng.integers(1, 0xFFFF))      # seed 0: no stalls, used to measure job cycles
        if style in ("full", "full_small"):
            m = int(rng.integers(1, R + 1)) if style == "full" else int(rng.integers(1, 3))
            k, n = int(rng.integers(1, KMAX + 1)), int(rng.integers(1, C + 1))
            if r == 0:
                m, k, n = R, KMAX, C
            A, B = operands(rng, m, k, kind), operands(rng, k, n, kind)
            for i in range(m):
                load_a(i, A[i])
            load_b(1, np.pad(B, ((0, 0), (0, C - n))), n)
            expect(0, A, B)
            out.append(f"S 0 0 1 {m:x} {k:x} {n:x} 0 0 0 0 {sd:x} 0")
            n_jobs += 1
        else:
            v0 = style != "p1_only"
            m0, k0, n0 = int(rng.integers(1, H + 1)), int(rng.integers(1, KMAX + 1)), int(rng.integers(1, C + 1))
            m1, k1, n1 = int(rng.integers(1, H + 1)), int(rng.integers(1, KMAX + 1)), int(rng.integers(1, C + 1))
            shared = style == "split_shared"
            if shared:
                k1, n1 = k0, n0                               # the shared B block has one shape
            B0 = operands(rng, k0, n0, kind)
            if v0 or shared:
                A0 = operands(rng, m0, k0, kind)
                if v0:
                    for i in range(m0):
                        load_a(i, A0[i])
                load_b(1, np.pad(B0, ((0, 0), (0, C - n0))), n0)
                if v0:
                    expect(0, A0, B0)
            A1 = operands(rng, m1, k1, kind)
            B1 = B0 if shared else operands(rng, k1, n1, kind)
            for i in range(m1):
                load_a(H + i, A1[i])
            if not shared:
                load_b(2, np.pad(B1, ((0, 0), (0, C - n1))), n1)
            expect(1, A1, B1)
            out.append(f"S 1 {int(shared):x} {int(v0):x} {m0:x} {k0:x} {n0:x} 1 {m1:x} {k1:x} {n1:x} {sd:x} {int(style == 'p1_only'):x}")
            n_jobs += 1 + int(v0)
    with open(os.path.join(os.path.dirname(__file__), "vec.txt"), "w") as fh:
        fh.write("\n".join(out) + "\n")
    print(f"wrote tb/mx/vec.txt: {rounds} rounds, {n_jobs} jobs, R={R} C={C} KMAX={KMAX} seed={seed}")


if __name__ == "__main__":
    main()
