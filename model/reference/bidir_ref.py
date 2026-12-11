"""Functional reference of the bidirectional DMA workloads of PE-1.3 (docs/25_bidirectional_dma.md): what L1 must hold after a workload,
with no notion of time and no knowledge of the RTL or of the harness.

    expected_l1(w)   -> {byte address: value} for every byte a read-out descriptor of the workload writes
    check_l1(w, path)-> (bytes checked, bytes wrong, bytes missing) against the dump of the C++ harness (PREFIX.l1final)

The L0 contents a read-out descriptor copies are those its dependency defines:
    after_tile t   the L0 image after tile t's result rows were written (tiles in list order; the workload must not reuse the region before
                   the descriptor's hold_tile, which the generator guarantees and the harness checks: "written while a read-out descriptor reads it")
    after_dma d    the image with the transfers 0 .. d applied
    neither        the preload image with the initial transfers
Result rows are recomputed from the workload's `expected` values (themselves checked against the bit-accurate datapath model by
model/reference/pe_ref.py check_expected) with the result path's conversion. Evidence class: FUNCTIONAL-SIMULATED.
"""
import os, sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from model.reference.pe_ref import _bf16  # noqa: E402


def expected_l1(w):
    hw, o = w["hardware"], w["sim"]["options"]
    NB, WB, MASKG = hw["L0NB"], hw["L0WB"], hw["L0MASKG"]
    nwl = (hw["C"] * 4 + WB - 1) // WB
    word = lambda h: bytes.fromhex(h.zfill(2 * WB))[::-1]
    phys = lambda u, g, g0: (u >> g) * NB + g0 + (u & ((1 << g) - 1))
    resglg, resg0, bf = o.get("resglg", max(0, (NB - 1).bit_length())), o.get("resg0", 0), o.get("resbf", 0)
    mem = [bytearray(WB) for _ in range(NB * hw["L0DEPTH"])]
    for a, h in w["memory_image"]:
        mem[a][:] = word(h)
    tr = w.get("dma", {}).get("transfers", [])
    eg = w.get("egress", [])
    out = {}

    def copy(e, m):
        for k in range(e["words"]):
            src = m[phys(e["base"] + k, e["glg"], e["g0"])]
            n = e.get("last_bytes", 0) if (k == e["words"] - 1 and e.get("last_bytes", 0)) else WB
            for b in range(n):
                out[e["l1_address"] + k * WB + b] = src[b]

    def dma(i, m):
        t = tr[i]
        if not t["initial"]:
            for j in range(t["words"]):
                m[phys(t["base"] + j, t["glg"], t["g0"])][:] = word(w["dma"]["data"][t["data_offset"] + j])

    ops = w.get("vector", {}).get("operations", [])
    awd = max(1, (NB * hw["L0DEPTH"] - 1).bit_length())

    def vec(op):                                   # the synthetic vector client's function, as model/reference/pe_ref.py final_memory
        r0, r1, wr, fn = op["op"] & 1, op["op"] & 2, op["op"] & 4, op["op"] & 8
        src = [[bytes(mem[phys(op[k] + i, op["glg"][s], op["g0"][s])]) for i in range(op["words"])] if r else None for s, (k, r) in enumerate((("s0", r0), ("s1", r1)))]
        if not wr:
            return
        for i in range(op["words"]):
            if r0 and r1:
                v = bytes(x ^ y for x, y in zip(src[0][i], src[1][i]))
            elif r0 or r1:
                sv = src[1 if r1 else 0][i]
                v = bytes((~x) & 0xFF for x in sv) if fn else sv
            else:
                av = (op["d"] + i) & ((1 << awd) - 1) & 0xFFFF
                v = bytes((((av & 0xFF) ^ (av >> 8)) + b * 29 + (0xFF if fn else 0)) & 0xFF for b in range(WB))
            mem[phys(op["d"] + i, op["glg"][2], op["g0"][2])][:] = v

    for op in ops:
        if op["after_tile"] < 0:
            vec(op)
    for e in eg:                                   # descriptors that follow a transfer or nothing: the image with the transfers up to it
        if e.get("after_tile", -1) < 0:
            m = [bytearray(x) for x in mem]
            for i in range(len(tr)):
                if tr[i]["initial"] or i <= e.get("after_dma", -1):
                    dma(i, m)
            copy(e, m)
    for t in w["tiles"]:                           # descriptors that follow a tile: the result rows of the tiles up to it
        n, nb = t["n"], t["result_nbytes"]
        for r in range(t["m"]):
            vals = [int(t["expected"][8 * (r * n + j):8 * (r * n + j) + 8], 16) for j in range(n)]
            row = b"".join((_bf16(v).to_bytes(2, "little") if bf else v.to_bytes(4, "little")) for v in vals).ljust(nwl * WB, b"\0")
            base = t["result_base"] + r * t["result_stride"]
            for mm in range(nwl * WB):
                if (mm // MASKG) * MASKG < nb:
                    mem[phys(base + mm // WB, resglg, resg0)][mm % WB] = row[mm]
        for e in eg:
            if e.get("after_tile", -1) == t["id"] and e.get("after_vector_operation", -1) < 0:
                copy(e, mem)
        for i, op in enumerate(ops):                # the vector operations that follow the tile, in list order (as pe_ref.final_memory)
            if op["after_tile"] == t["id"]:
                vec(op)
                for e in eg:
                    if e.get("after_vector_operation", -1) == i:
                        copy(e, mem)
    return out


def check_l1(w, path):
    exp = expected_l1(w)
    got = {int(l.split()[0]): int(l.split()[1], 16) for l in open(path)}
    wrong = sum(1 for a, v in exp.items() if a in got and got[a] != v)
    missing = sum(1 for a in exp if a not in got)
    return len(exp), wrong, missing
