#!/usr/bin/env python3
"""End-to-end program for tb_pe.sv, built and executed in the functional ISA simulator (model/aixv2/fsim), which supplies
the semaphores (fsim.synchronize) and the expected contents of every STORE.
    python3 tb/pe/gen.py [R C KMAX jobs seed] -> tb/pe/vec.txt
Line formats (hex): I queue w3 w2 w1 w0 | D tag pad base rows | R tag row d[LD] | S tag pad base rows cols | E tag row y[C]
The program reuses a few L0 regions, so LOADs must wait for the matrix jobs still reading a region and matrix jobs for the
STOREs still reading their destination: read-write and write-read hazards across all four queues."""
import os
import sys

import numpy as np

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
sys.path.insert(0, ROOT)
from model.aixv2.fsim.machine import Machine, Macro, synchronize  # noqa: E402
from model.aixv2.numerics import f32_to_bf16  # noqa: E402

QI = {"MMA0": 0, "MMA1": 1, "LD": 2, "ST": 3}
IDW = 4


def main():
    R, C, KMAX, jobs, seed = [int(v) for v in sys.argv[1:6]] if len(sys.argv) > 5 else (8, 8, 16, 24, 1)
    LD, H = max(KMAX, C), R // 2
    rng = np.random.default_rng(seed)
    mc, prog = Machine(), []
    # region slots: (name prefix, partition queue, full, m, k, n); two slots for partition 0, one for partition 1, one FULL slot
    shapes = {}
    slots = []
    for p, ns in ((0, 2), (1, 1)):
        m, k, n = int(rng.integers(1, H + 1)), int(rng.integers(1, KMAX + 1)), int(rng.integers(1, C + 1))
        for s in range(ns):
            slots.append((f"p{p}s{s}", f"MMA{p}", 0, m, k, n))
    slots.append(("full", "MMA0", 1, int(rng.integers(H + 1, R + 1)), int(rng.integers(1, KMAX + 1)), int(rng.integers(1, C + 1))))
    base = {}
    for i, (nm, q, full, m, k, n) in enumerate(slots):
        base[nm] = (i * R, i * KMAX, i * R)                    # INP rows, WGT rows, ACC / VBUF rows
        mc.tile(nm + ".a", m, k, 16); mc.tile(nm + ".b", k, n, 16)
        mc.tile(nm + ".c32", m, n, 32); mc.tile(nm + ".c16", m, n, 16)
    assert len(slots) * max(R, KMAX) <= 64
    loads, stores, ext_off = [], [], 0
    out_off = 1 << 21

    def operand(shape):
        x = rng.standard_normal(shape).astype(np.float32) * np.float32(2.0) ** rng.integers(-6, 7, shape)
        b = f32_to_bf16(x.astype(np.float32)).astype(np.uint16)
        pool = np.array([0x0000, 0x8000, 0x7F80, 0xFF80, 0x7FC0, 0x0001], np.uint16)
        return np.where(rng.random(shape) < 0.04, rng.choice(pool, shape), b).astype(np.uint16)

    for j in range(jobs):
        nm, q, full, m, k, n = slots[int(rng.integers(0, len(slots)))]
        ab, bb, cb = base[nm]
        for suffix, pad, shape, row0 in ((".a", 0, (m, k), ab), (".b", 1, (k, n), bb)):
            if j > 0 and rng.random() < 0.25 and any(l[0] == nm + suffix for l in loads):
                continue                                         # operand reuse: keep what the region already holds
            arr = operand(shape)
            mc.ext[ext_off:ext_off + arr.nbytes] = arr.view(np.uint8).ravel()
            tag = len(loads); loads.append((nm + suffix, pad, row0, arr))
            prog.append((Macro("LD", "LOAD", dict(tile=nm + suffix, addr=ext_off), writes=(nm + suffix,)), dict(tag=tag)))
            ext_off += arr.nbytes
        op, bf, fwd = int(rng.integers(0, 3)), int(rng.integers(0, 2)), int(rng.integers(0, 2))
        epi = ((), (("relu",),), (("neg",),))[op] + ((("bf16",),) if bf else ())
        # separate architectural tiles for the L0 destination and the forwarding buffer, and for the two element widths
        dst = f"{nm}.{'v' if fwd else 'c'}{16 if bf else 32}"
        if dst not in mc.tiles:
            mc.tile(dst, m, n, 16 if bf else 32)
        # in the RTL the 16- and 32-bit results of a region share its rows: declare the sibling tiles written as well
        sib = tuple(f"{nm}.{'v' if fwd else 'c'}{w}" for w in (16, 32))
        prog.append((Macro(q, "MMA", dict(a=nm + ".a", b=nm + ".b", c=dst, epi=epi, kmax=KMAX), reads=(nm + ".a", nm + ".b"), writes=sib),
                     dict(a=ab, b=bb, c=cb, m=m, k=k, n=n, op=op, bf=bf, fwd=fwd, full=full)))
        tag = len(stores); stores.append((dst, fwd, cb, m, n, out_off, bf))
        prog.append((Macro("ST", "STORE", dict(tile=dst, addr=out_off), reads=sib), dict(tag=tag)))
        out_off += m * n * 4
    macros = synchronize([m for m, _ in prog], nsem=1 << IDW)
    mc.run(macros, seed=None)
    with open(os.path.join(os.path.dirname(__file__), "vec.txt"), "w") as fh:
        for (m, enc) in prog:
            if m.op == "MMA":
                pl = enc["a"] | enc["b"] << 6 | enc["c"] << 12 | enc["m"] << 18 | enc["k"] << 24 | enc["n"] << 30 | enc["op"] << 36 | enc["bf"] << 38 | enc["fwd"] << 39 | enc["full"] << 40
            else:
                pl = enc["tag"]
            w, sf = 0, IDW + 9
            for i, (sid, cnt) in enumerate(m.pre):
                w |= ((1 << (sf - 1)) | (sid << 8) | cnt) << (i * sf)
            for i, (sid, cnt) in enumerate(m.post):
                w |= ((1 << (sf - 1)) | (sid << 8) | cnt) << ((3 + i) * sf)
            w |= pl << (6 * sf)
            fh.write(f"I {QI[m.q]:x} {(w >> 96) & 0xFFFFFFFF:x} {(w >> 64) & 0xFFFFFFFF:x} {(w >> 32) & 0xFFFFFFFF:x} {w & 0xFFFFFFFF:x}\n")
        for tag, (name, pad, row0, arr) in enumerate(loads):
            fh.write(f"D {tag:x} {pad:x} {row0:x} {arr.shape[0]:x}\n")
            for r in range(arr.shape[0]):
                row = list(arr[r]) + [0] * (LD - arr.shape[1])
                fh.write(f"R {tag:x} {r:x} " + " ".join(f"{int(v):x}" for v in row) + "\n")
        for tag, (name, fwd, cb, m, n, off, bf) in enumerate(stores):
            fh.write(f"S {tag:x} {fwd:x} {cb:x} {m:x} {n:x}\n")
            got = mc.ext[off:off + m * n * (2 if bf else 4)].view(np.uint16 if bf else np.uint32).reshape(m, n)
            for r in range(m):
                fh.write(f"E {tag:x} {r:x} " + " ".join(f"{int(v):x}" for v in list(got[r]) + [0] * (C - n)) + "\n")
    print(f"{len(prog)} instructions ({jobs} matrix jobs, {len(loads)} loads, {len(stores)} stores), semaphores used {len({s for m in macros for s, _ in m.pre})}")


if __name__ == "__main__":
    main()
