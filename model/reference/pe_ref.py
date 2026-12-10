"""Layer 1, functional reference (docs/05_simulation_framework.md): what a workload must compute, with no notion of time.

    expected_rows(w)   every tile's result rows recomputed from its operand blocks with the bit-accurate datapath model
                       (model/reference/numerics.py gemm_fixwin_np: 48-bit fixed window, one rounding to binary32)
    final_memory(w)    the L0 contents after the workload: preload image, DMA transfers, result rows, vector operations

final_memory replays the workload in its dependency order (a tile's result is written before the vector operations that
follow that tile; transfers and operations in list order). It is defined only when that order determines the contents:
not for a looping operation list, whose number of repetitions depends on timing (returned as None).
Evidence class of everything computed here: FUNCTIONAL-SIMULATED.
"""
import os, sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if os.path.join(ROOT, "legacy") not in sys.path:
    sys.path.insert(0, os.path.join(ROOT, "legacy"))
from model.aixv2.numerics import gemm_fixwin_np  # noqa: E402  (model/reference/numerics.py through the legacy view)


def _blocks(w, c):
    out = {}
    for o in w["operands"][c]:
        d0, d1 = (o["m"], o["k"]) if c == "A" else (o["k"], o["n"])
        out[o["id"]] = np.array([int(o["data"][4 * i:4 * i + 4], 16) for i in range(d0 * d1)], np.uint16).reshape(d0, d1)
    return out


def expected_rows(w):
    """-> {tile id: hex string of m * n binary32 words}, in the format of the workload's `expected`"""
    A, B = _blocks(w, "A"), _blocks(w, "B")
    out = {}
    for t in w["tiles"]:
        # window parameters as the validated generator uses them (W = 48, sized for an inner dimension of 128): the RTL's window does not
        # depend on the KMAX parameter of a reduced-scale build (mx_cell: W = 48, S = 24)
        y = gemm_fixwin_np(A[t["a"]][:t["m"], :t["k"]], B[t["b"]][:t["k"], :t["n"]])
        y = y[0] if isinstance(y, tuple) else y
        out[t["id"]] = "".join(f"{int(v) & 0xFFFFFFFF:08x}" for v in np.asarray(y).reshape(-1))
    return out


def check_expected(w):
    """-> tiles whose `expected` rows differ from the reference model"""
    e = expected_rows(w)
    return [t["id"] for t in w["tiles"] if e[t["id"]] != t["expected"].lower()]


def _bf16(x):      # as the result path converts: round to nearest even on the top 16 bits, canonical NaN
    if (x >> 23) & 0xFF == 0xFF and x & 0x7FFFFF:
        return 0x7FC0
    return ((x >> 16) + (1 if ((x >> 15) & 1) and ((x & 0x7FFF) or ((x >> 16) & 1)) else 0)) & 0xFFFF


def final_memory(w):
    """-> list of L0 words (bytes objects, byte 0 least significant), or None when the workload does not determine it"""
    hw, o = w["hardware"], w["sim"]["options"]
    NB, WB, MASKG = hw["L0NB"], hw["L0WB"], hw["L0MASKG"]
    nwl = (hw["C"] * 4 + WB - 1) // WB
    awd = max(1, (NB * hw["L0DEPTH"] - 1).bit_length())
    if w.get("vector", {}).get("loop"):
        return None
    mem = [bytearray(WB) for _ in range(NB * hw["L0DEPTH"])]
    word = lambda h: bytes.fromhex(h.zfill(2 * WB))[::-1]
    phys = lambda u, g, g0: (u >> g) * NB + g0 + (u & ((1 << g) - 1))
    for a, h in w["memory_image"]:
        mem[a][:] = word(h)
    for t in w.get("dma", {}).get("transfers", []):
        if not t["initial"]:
            for i in range(t["words"]):
                mem[phys(t["base"] + i, t["glg"], t["g0"])][:] = word(w["dma"]["data"][t["data_offset"] + i])
    resglg, resg0, bf = o.get("resglg", max(0, (NB - 1).bit_length())), o.get("resg0", 0), o.get("resbf", 0)
    ops = w.get("vector", {}).get("operations", [])

    def vec(op):
        r0, r1, wr, fn = op["op"] & 1, op["op"] & 2, op["op"] & 4, op["op"] & 8
        src = [[bytes(mem[phys(op[k] + i, op["glg"][s], op["g0"][s])]) for i in range(op["words"])] if r else None for s, (k, r) in enumerate((("s0", r0), ("s1", r1)))]
        if not wr:
            return
        for i in range(op["words"]):
            if r0 and r1:
                v = bytes(x ^ y for x, y in zip(src[0][i], src[1][i]))
            elif r0 or r1:
                s = src[1 if r1 else 0][i]
                v = bytes((~x) & 0xFF for x in s) if fn else s
            else:
                av = (op["d"] + i) & ((1 << awd) - 1) & 0xFFFF
                v = bytes((((av & 0xFF) ^ (av >> 8)) + b * 29 + (0xFF if fn else 0)) & 0xFF for b in range(WB))
            mem[phys(op["d"] + i, op["glg"][2], op["g0"][2])][:] = v

    for op in ops:
        if op["after_tile"] < 0:
            vec(op)
    for t in w["tiles"]:
        n, nb = t["n"], t["result_nbytes"]
        for r in range(t["m"]):
            vals = [int(t["expected"][8 * (r * n + j):8 * (r * n + j) + 8], 16) for j in range(n)]
            row = b"".join((_bf16(v).to_bytes(2, "little") if bf else v.to_bytes(4, "little")) for v in vals).ljust(nwl * WB, b"\0")
            base = t["result_base"] + r * t["result_stride"]
            for m in range(nwl * WB):
                if (m // MASKG) * MASKG < nb:
                    mem[(((base + m // WB) >> resglg) * NB + resg0 + ((base + m // WB) & ((1 << resglg) - 1)))][m % WB] = row[m]
        for op in ops:
            if op["after_tile"] == t["id"]:
                vec(op)
    return [bytes(x) for x in mem]


def read_l0final(path, WB):
    """the memory dump of pe_sim (--out PREFIX -> PREFIX.l0final) -> list of words"""
    return [bytes.fromhex(l.split()[1].zfill(2 * WB))[::-1] for l in open(path)]
