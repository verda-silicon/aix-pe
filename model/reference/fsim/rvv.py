"""RVV 1.0 subset interpreter on real encodings, with a small assembler (`asm`) for tests and kernels.

Architectural state: x0-x31 (32-bit), f0-f31 (binary32), v0-v31 as one byte array (VLEN bits each, so LMUL register groups are
contiguous), vl, vtype (vlmul, vsew, vta, vma), byte-addressed memory. ELEN = 32. Tail and masked-off elements are left
undisturbed (a legal implementation of both the undisturbed and the agnostic policies). vstart is always 0.

Supported (ratified RVV 1.0 / Zve32f unless noted):
  vsetvli, vsetivli; vle16/32.v, vse16/32.v (unit stride, optional mask)
  integer   vadd vsub vrsub vand vor vxor vmin(u) vmax(u) vsll vsrl vmul (.vv .vx .vi where defined), vmseq vmsne vmslt(u) vmsle(u),
            vmerge / vmv.v.v / vmv.v.x / vmv.v.i, vrgather.vv, vslidedown.vx/.vi, vslideup.vx/.vi, vredsum.vs
  float     vfadd vfsub vfmul vfdiv vfmin vfmax vfsgnj vfsgnjn vfsgnjx (.vv .vf), vfmacc vfnmsac vfmadd (.vv .vf), vfsqrt.v,
            vmfeq vmfle vmflt vmfne, vfredosum vfredusum (both evaluated in element order) vfredmax vfredmin,
            vfmv.v.f, vfmv.f.s, vfmv.s.f, vfmerge.vfm, vfcvt.x.f.v, vfcvt.f.x.v
  BF16      vfncvtbf16.f.f.w, vfwcvtbf16.f.f.v (Zvfbfmin), vfwmaccbf16.vv / .vf (Zvfbfwma)   [ratification status: see docs/45]
  scalar    lui addi add sub slli beq bne jal lw sw flw fsw (enough for loops around vector code)
Anything else raises NotImplementedError: unsupported, not silently ignored.
"""
from __future__ import annotations

import struct

import numpy as np

from ..numerics import bf16_to_f32, f32_to_bf16

OPV, LOADFP, STOREFP = 0x57, 0x07, 0x27


class RVV:
    def __init__(self, vlen: int = 2048, mem_bytes: int = 1 << 20):
        assert vlen % 64 == 0
        self.vlen = vlen
        self.x = [0] * 32
        self.f = np.zeros(32, np.float32)
        self.vb = np.zeros(32 * vlen // 8, np.uint8)
        self.mem = np.zeros(mem_bytes, np.uint8)
        self.vl = 0
        self.vtype = 0
        self.pc = 0
        self.retired = 0
        self.read_hook = self.write_hook = None        # (first register, number of registers): the machine's ownership checks

    # ---- configuration
    @property
    def sew(self) -> int:
        return 8 << ((self.vtype >> 3) & 7)

    @property
    def lmul(self) -> float:
        v = self.vtype & 7
        return {0: 1, 1: 2, 2: 4, 3: 8, 5: 0.125, 6: 0.25, 7: 0.5}[v]

    @property
    def vlmax(self) -> int:
        return int(self.vlen * self.lmul // self.sew)

    def set_vl(self, avl: int, vtype: int) -> int:
        self.vtype = vtype & 0xFF
        if self.sew > 32 or (vtype & 7) == 4:
            raise NotImplementedError("vill: SEW > ELEN or reserved LMUL")
        self.vl = min(avl, self.vlmax)
        return self.vl

    # ---- vector register access (a register group starts at v[r])
    def _np(self, sew: int, signed=False, flt=False):
        return {(16, False, False): np.uint16, (32, False, False): np.uint32, (16, True, False): np.int16, (32, True, False): np.int32,
                (8, False, False): np.uint8, (8, True, False): np.int8, (32, False, True): np.float32}[(sew, signed, flt)]

    def vget(self, r: int, n: int | None = None, sew: int | None = None, signed=False, flt=False) -> np.ndarray:
        sew = sew or self.sew
        n = self.vl if n is None else n
        if self.read_hook:
            self.read_hook(r, max(1, -(-n * sew // self.vlen)))
        off = r * self.vlen // 8
        return self.vb[off:off + n * sew // 8].view(self._np(sew, signed, flt)).copy()

    def vset(self, r: int, vals, sew: int | None = None, mask=None):
        sew = sew or self.sew
        vals = np.asarray(vals)
        n = len(vals)
        if self.write_hook:
            self.write_hook(r, max(1, -(-n * sew // self.vlen)))
        off = r * self.vlen // 8
        dst = self.vb[off:off + n * sew // 8].view(vals.dtype)
        if mask is None:
            dst[:] = vals
        else:
            dst[mask] = vals[mask]

    def mask(self, vm: int):
        """Active-element mask for this instruction: all of vl when vm = 1, else bit i of v0."""
        if vm:
            return None
        if self.read_hook:
            self.read_hook(0, 1)
        bits = np.unpackbits(self.vb[:(self.vl + 7) // 8], bitorder="little")[:self.vl]
        return bits.astype(bool)

    def set_mask_reg(self, r: int, bits, mask=None):
        """Write a mask result (bit i = element i) into v[r]; bits past vl are undisturbed."""
        if self.write_hook:
            self.write_hook(r, 1)
        off = r * self.vlen // 8
        cur = np.unpackbits(self.vb[off:off + (self.vl + 7) // 8], bitorder="little")
        new = np.asarray(bits, np.uint8)
        if mask is not None:
            new = np.where(mask, new, cur[:self.vl])
        cur[:self.vl] = new
        self.vb[off:off + (self.vl + 7) // 8] = np.packbits(cur, bitorder="little")

    # ---- execution
    def run(self, code: list[int] | np.ndarray, base: int = 0, max_steps: int = 1_000_000):
        """Execute a list of 32-bit instruction words starting at index 0 until the pc leaves the list."""
        self.pc = 0
        steps = 0
        while 0 <= self.pc < 4 * len(code) and steps < max_steps:
            self.step(int(code[self.pc // 4]))
            steps += 1
        self.retired += steps
        return steps

    def step(self, w: int):
        op = w & 0x7F
        rd, f3, rs1, rs2 = (w >> 7) & 31, (w >> 12) & 7, (w >> 15) & 31, (w >> 20) & 31
        nxt = self.pc + 4
        sx = lambda v, b: v - (1 << b) if v & (1 << (b - 1)) else v
        if op == OPV:
            self._opv(w, rd, f3, rs1, rs2)
        elif op in (LOADFP, STOREFP) and f3 in (5, 6):
            self._vmem(w, op == LOADFP, rd, f3, rs1)
        elif op == 0x37:
            self._wx(rd, w & 0xFFFFF000)
        elif op == 0x13 and f3 == 0:
            self._wx(rd, self.x[rs1] + sx(w >> 20, 12))
        elif op == 0x13 and f3 == 1:
            self._wx(rd, self.x[rs1] << rs2)
        elif op == 0x33 and f3 == 0:
            self._wx(rd, self.x[rs1] - self.x[rs2] if (w >> 30) & 1 else self.x[rs1] + self.x[rs2])
        elif op == 0x63 and f3 in (0, 1):
            imm = sx(((w >> 31) << 12) | (((w >> 7) & 1) << 11) | (((w >> 25) & 0x3F) << 5) | (((w >> 8) & 0xF) << 1), 13)
            if (self.x[rs1] == self.x[rs2]) == (f3 == 0):
                nxt = self.pc + imm
        elif op == 0x6F:
            imm = sx(((w >> 31) << 20) | (((w >> 12) & 0xFF) << 12) | (((w >> 20) & 1) << 11) | (((w >> 21) & 0x3FF) << 1), 21)
            self._wx(rd, self.pc + 4); nxt = self.pc + imm
        elif op == 0x03 and f3 == 2:
            a = (self.x[rs1] + sx(w >> 20, 12)) & 0xFFFFFFFF
            self._wx(rd, int(self.mem[a:a + 4].view(np.uint32)[0]))
        elif op == 0x23 and f3 == 2:
            a = (self.x[rs1] + sx(((w >> 25) << 5) | rd, 12)) & 0xFFFFFFFF
            self.mem[a:a + 4] = np.frombuffer(struct.pack("<I", self.x[rs2] & 0xFFFFFFFF), np.uint8)
        elif op == 0x07 and f3 == 2:
            a = (self.x[rs1] + sx(w >> 20, 12)) & 0xFFFFFFFF
            self.f[rd] = self.mem[a:a + 4].view(np.float32)[0]
        elif op == 0x27 and f3 == 2:
            a = (self.x[rs1] + sx(((w >> 25) << 5) | rd, 12)) & 0xFFFFFFFF
            self.mem[a:a + 4] = np.array([self.f[rs2]], np.float32).view(np.uint8)
        else:
            raise NotImplementedError(f"instruction {w:08x}")
        self.pc = nxt

    def _wx(self, rd, v):
        if rd:
            self.x[rd] = v & 0xFFFFFFFF

    def _vmem(self, w, load, vd, f3, rs1):
        if (w >> 26) & 3 or (w >> 20) & 31 or (w >> 29):
            raise NotImplementedError("only unit-stride, single-field vector loads / stores")
        ew = 16 if f3 == 5 else 32
        vm, a = (w >> 25) & 1, self.x[rs1]
        m = self.mask(vm)
        if load:
            vals = self.mem[a:a + self.vl * ew // 8].view(self._np(ew)).copy()
            self.vset(vd, vals, ew, m)
        else:
            vals = self.vget(vd, sew=ew)
            dst = self.mem[a:a + self.vl * ew // 8].view(self._np(ew))
            if m is None:
                dst[:] = vals
            else:
                dst[m] = vals[m]

    def _opv(self, w, vd, f3, rs1, vs2):
        f6, vm = w >> 26, (w >> 25) & 1
        if f3 == 7:                                          # vsetvli / vsetivli (vsetvl is not supported)
            if (w >> 31) == 0:
                avl = self.x[rs1] if rs1 else (0xFFFFFFFF if vd else self.vl)
                self._wx(vd, self.set_vl(avl, (w >> 20) & 0x7FF))
            elif (w >> 30) == 3:
                self._wx(vd, self.set_vl(rs1, (w >> 20) & 0x3FF))
            else:
                raise NotImplementedError("vsetvl")
            return
        sew, vl = self.sew, self.vl
        m = self.mask(vm)
        with np.errstate(all="ignore"):
            if f3 in (0, 3, 4):                              # OPIVV / OPIVI / OPIVX
                ut, st = self._np(sew), self._np(sew, True)
                a = self.vget(vs2)
                if f3 == 0:
                    b = self.vget(rs1)
                elif f3 == 4:
                    b = np.full(vl, self.x[rs1] & ((1 << sew) - 1), ut)
                else:
                    simm = rs1 - 32 if rs1 & 16 else rs1
                    b = np.full(vl, simm & ((1 << sew) - 1), ut)
                sa, sb = a.view(st), b.view(st)
                if f6 == 0x17:                               # vmerge / vmv
                    self.vset(vd, np.where(m, b, a) if m is not None else b)
                    return
                if f6 in (0x18, 0x19, 0x1A, 0x1B, 0x1C, 0x1D):
                    r = {0x18: a == b, 0x19: a != b, 0x1A: a < b, 0x1B: sa < sb, 0x1C: a <= b, 0x1D: sa <= sb}[f6]
                    self.set_mask_reg(vd, r, m)
                    return
                if f6 == 0x0C:                               # vrgather.vv: vd[i] = (vs1[i] >= VLMAX) ? 0 : vs2[vs1[i]]
                    if f3 != 0:
                        raise NotImplementedError("vrgather.vx / .vi")
                    src = self.vget(vs2, self.vlmax)
                    r = np.where(b < self.vlmax, src[np.minimum(b, self.vlmax - 1)], 0).astype(ut)
                elif f6 == 0x0F:                             # vslidedown
                    off = int(b[0]) if vl else 0
                    src = self.vget(vs2, self.vlmax)
                    idx = np.arange(vl) + off
                    r = np.where(idx < self.vlmax, src[np.minimum(idx, self.vlmax - 1)], 0).astype(ut)
                elif f6 == 0x0E:                             # vslideup: elements below the offset are undisturbed
                    off = int(b[0]) if vl else 0
                    r = self.vget(vd)
                    if off < vl:
                        r[off:] = a[:vl - off]
                else:
                    r = {0x00: a + b, 0x02: a - b, 0x03: b - a, 0x04: np.minimum(a, b), 0x05: np.minimum(sa, sb).view(ut), 0x06: np.maximum(a, b),
                         0x07: np.maximum(sa, sb).view(ut), 0x09: a & b, 0x0A: a | b, 0x0B: a ^ b, 0x25: a << (b & (sew - 1)), 0x28: a >> (b & (sew - 1))}.get(f6)
                    if r is None:
                        raise NotImplementedError(f"OPI funct6 {f6:#x}")
                self.vset(vd, r.astype(ut), mask=m)
            elif f3 in (2, 6):                               # OPMVV / OPMVX
                ut = self._np(sew)
                a = self.vget(vs2)
                b = self.vget(rs1) if f3 == 2 else np.full(vl, self.x[rs1] & ((1 << sew) - 1), ut)
                if f6 == 0x25:
                    self.vset(vd, (a * b).astype(ut), mask=m)
                elif f6 == 0x00 and f3 == 2:                 # vredsum.vs: vd[0] = vs1[0] + sum(vs2[active])
                    act = a if m is None else a[m]
                    self.vset(vd, np.array([(int(self.vget(rs1, 1)[0]) + int(act.astype(np.uint64).sum())) & ((1 << sew) - 1)], ut))
                else:
                    raise NotImplementedError(f"OPM funct6 {f6:#x}")
            elif f3 in (1, 5):                               # OPFVV / OPFVF
                self._opf(f6, f3, vd, rs1, vs2, m)
            else:
                raise NotImplementedError("funct3")

    def _opf(self, f6, f3, vd, rs1, vs2, m):
        vl = self.vl
        if self.sew == 16:
            # the only FP operations at SEW = 16 here are the BF16 widening ones
            if f6 == 0x12 and f3 == 1 and rs1 == 0x0D:       # vfwcvtbf16.f.f.v
                self.vset(vd, bf16_to_f32(self.vget(vs2, sew=16)), 32, m)
                return
            if f6 == 0x12 and f3 == 1 and rs1 == 0x1D:       # vfncvtbf16.f.f.w: binary32 source (2 * SEW) -> BF16, round to nearest even
                self.vset(vd, f32_to_bf16(self.vget(vs2, sew=32, flt=True)).astype(np.uint16), 16, m)
                return
            if f6 == 0x3B:                                   # vfwmaccbf16: vd(f32) += bf16(vs1 or f[rs1]) * bf16(vs2)
                a = bf16_to_f32(self.vget(vs2, sew=16)).astype(np.float64)
                b = (bf16_to_f32(self.vget(rs1, sew=16)) if f3 == 1 else np.full(vl, bf16_to_f32(f32_to_bf16(np.array([self.f[rs1]])))[0])).astype(np.float64)
                acc = self.vget(vd, sew=32, flt=True).astype(np.float64)
                self.vset(vd, (a * b + acc).astype(np.float32), 32, m)      # the product of two BF16 values is exact in binary64
                return
            raise NotImplementedError("floating-point at SEW = 16 other than the BF16 widening ops")
        if self.sew != 32:
            raise NotImplementedError("floating-point SEW")
        a = self.vget(vs2, flt=True)
        if f3 == 1 and f6 == 0x12:                           # VFUNARY0: conversions, selected by the vs1 field
            if rs1 == 0x01:
                self.vset(vd, np.rint(a).astype(np.int32).view(np.uint32), mask=m)       # vfcvt.x.f.v (round to nearest even, no saturation checks)
            elif rs1 == 0x03:
                self.vset(vd, self.vget(vs2, signed=True).astype(np.float32), mask=m)    # vfcvt.f.x.v
            else:
                raise NotImplementedError(f"VFUNARY0 {rs1:#x}")
            return
        if f3 == 1 and f6 == 0x13 and rs1 == 0:              # vfsqrt.v
            self.vset(vd, np.sqrt(a), mask=m)
            return
        if f3 == 1 and f6 == 0x10 and rs1 == 0:              # vfmv.f.s
            self.f[vd] = self.vget(vs2, 1, flt=True)[0]
            return
        if f3 == 5 and f6 == 0x10 and vs2 == 0:              # vfmv.s.f
            if vl:
                self.vset(vd, np.array([self.f[rs1]], np.float32))
            return
        b = self.vget(rs1, flt=True) if f3 == 1 else np.full(vl, self.f[rs1], np.float32)
        if f6 == 0x17 and f3 == 5:                           # vfmerge.vfm / vfmv.v.f
            self.vset(vd, np.where(m, b, a).astype(np.float32) if m is not None else b)
            return
        if f6 in (0x18, 0x19, 0x1B, 0x1C):
            self.set_mask_reg(vd, {0x18: a == b, 0x19: a <= b, 0x1B: a < b, 0x1C: a != b}[f6], m)
            return
        if f6 in (0x01, 0x03, 0x05, 0x07) and f3 == 1:       # reductions: vd[0] = op(vs1[0], vs2[active elements in order])
            act = a if m is None else a[m]
            acc = np.float32(self.vget(rs1, 1, flt=True)[0])
            for v in act:
                acc = np.float32(acc + v) if f6 in (0x01, 0x03) else (np.float32(min(acc, v)) if f6 == 0x05 else np.float32(max(acc, v)))
            if vl:
                self.vset(vd, np.array([acc], np.float32))
            return
        if f6 in (0x2C, 0x2E, 0x28):
            d = self.vget(vd, flt=True).astype(np.float64)
            a64, b64 = a.astype(np.float64), b.astype(np.float64)
            # fused: one rounding of the exact a * b + d; binary64 holds the binary32 product exactly, and the sum is then rounded
            # once to binary64 and again to binary32 (double rounding is possible in rare cases: a known limitation of this model)
            r = {0x2C: b64 * a64 + d, 0x2E: -(b64 * a64) + d, 0x28: b64 * d + a64}[f6]
            self.vset(vd, r.astype(np.float32), mask=m)
            return
        sign = lambda x: x.view(np.uint32) & 0x80000000
        mag = a.view(np.uint32) & 0x7FFFFFFF
        r = {0x00: lambda: a + b, 0x02: lambda: a - b, 0x24: lambda: a * b, 0x20: lambda: a / b, 0x04: lambda: np.fmin(a, b), 0x06: lambda: np.fmax(a, b),
             0x08: lambda: (mag | sign(b)).view(np.float32), 0x09: lambda: (mag | (sign(b) ^ 0x80000000)).view(np.float32),
             0x0A: lambda: (mag | (sign(a) ^ sign(b))).view(np.float32)}.get(f6)
        if r is None:
            raise NotImplementedError(f"OPF funct6 {f6:#x}")
        self.vset(vd, np.asarray(r(), np.float32), mask=m)


# ---------------------------------------------------------------- assembler (ratified RVV 1.0 encodings)

class asm:
    @staticmethod
    def opv(f6, vm, vs2, rs1, f3, vd):
        return (f6 << 26) | (vm << 25) | (vs2 << 20) | ((rs1 & 31) << 15) | (f3 << 12) | (vd << 7) | OPV

    @staticmethod
    def vsetvli(rd, rs1, sew=32, lmul=1):
        vtype = ({8: 0, 16: 1, 32: 2}[sew] << 3) | {1: 0, 2: 1, 4: 2, 8: 3}[lmul]
        return (vtype << 20) | (rs1 << 15) | (7 << 12) | (rd << 7) | OPV

    @staticmethod
    def vsetivli(rd, uimm, sew=32, lmul=1):
        vtype = ({8: 0, 16: 1, 32: 2}[sew] << 3) | {1: 0, 2: 1, 4: 2, 8: 3}[lmul]
        return (3 << 30) | (vtype << 20) | (uimm << 15) | (7 << 12) | (rd << 7) | OPV

    @staticmethod
    def vle(vd, rs1, ew=32, vm=1):
        return (vm << 25) | (rs1 << 15) | ({16: 5, 32: 6}[ew] << 12) | (vd << 7) | LOADFP

    @staticmethod
    def vse(vs3, rs1, ew=32, vm=1):
        return (vm << 25) | (rs1 << 15) | ({16: 5, 32: 6}[ew] << 12) | (vs3 << 7) | STOREFP

    IVV = dict(vadd=0x00, vsub=0x02, vminu=0x04, vmin=0x05, vmaxu=0x06, vmax=0x07, vand=0x09, vor=0x0A, vxor=0x0B, vrgather=0x0C, vmseq=0x18,
               vmsne=0x19, vmsltu=0x1A, vmslt=0x1B, vmsleu=0x1C, vmsle=0x1D, vsll=0x25, vsrl=0x28)
    FVV = dict(vfadd=0x00, vfsub=0x02, vfmin=0x04, vfmax=0x06, vfsgnj=0x08, vfsgnjn=0x09, vfsgnjx=0x0A, vmfeq=0x18, vmfle=0x19, vmflt=0x1B, vmfne=0x1C,
               vfdiv=0x20, vfmul=0x24, vfmadd=0x28, vfmacc=0x2C, vfnmsac=0x2E, vfredusum=0x01, vfredosum=0x03, vfredmin=0x05, vfredmax=0x07)

    @classmethod
    def vv(cls, name, vd, vs2, vs1, vm=1):
        if name in cls.IVV:
            return cls.opv(cls.IVV[name], vm, vs2, vs1, 0, vd)
        if name == "vmul":
            return cls.opv(0x25, vm, vs2, vs1, 2, vd)
        if name == "vredsum":
            return cls.opv(0x00, vm, vs2, vs1, 2, vd)
        return cls.opv(cls.FVV[name], vm, vs2, vs1, 1, vd)

    @classmethod
    def vx(cls, name, vd, vs2, rs1, vm=1):
        return cls.opv(cls.IVV[name] if name != "vrsub" else 0x03, vm, vs2, rs1, 4, vd)

    @classmethod
    def vi(cls, name, vd, vs2, imm, vm=1):
        code = {"vslidedown": 0x0F, "vslideup": 0x0E, "vrsub": 0x03}.get(name, cls.IVV.get(name))
        return cls.opv(code, vm, vs2, imm & 31, 3, vd)

    @classmethod
    def vf(cls, name, vd, vs2, rs1, vm=1):
        return cls.opv(cls.FVV[name], vm, vs2, rs1, 5, vd)

    @classmethod
    def vfsqrt(cls, vd, vs2, vm=1): return cls.opv(0x13, vm, vs2, 0, 1, vd)
    @classmethod
    def vfmv_v_f(cls, vd, rs1): return cls.opv(0x17, 1, 0, rs1, 5, vd)
    @classmethod
    def vfmv_f_s(cls, rd, vs2): return cls.opv(0x10, 1, vs2, 0, 1, rd)
    @classmethod
    def vfmv_s_f(cls, vd, rs1): return cls.opv(0x10, 1, 0, rs1, 5, vd)
    @classmethod
    def vmv_v_v(cls, vd, vs1): return cls.opv(0x17, 1, 0, vs1, 0, vd)
    @classmethod
    def vmv_v_x(cls, vd, rs1): return cls.opv(0x17, 1, 0, rs1, 4, vd)
    @classmethod
    def vmerge_vvm(cls, vd, vs2, vs1): return cls.opv(0x17, 0, vs2, vs1, 0, vd)
    @classmethod
    def vfwcvtbf16(cls, vd, vs2, vm=1): return cls.opv(0x12, vm, vs2, 0x0D, 1, vd)
    @classmethod
    def vfncvtbf16(cls, vd, vs2, vm=1): return cls.opv(0x12, vm, vs2, 0x1D, 1, vd)
    @classmethod
    def vfwmaccbf16_vv(cls, vd, vs1, vs2, vm=1): return cls.opv(0x3B, vm, vs2, vs1, 1, vd)
    @classmethod
    def vfcvt_x_f(cls, vd, vs2, vm=1): return cls.opv(0x12, vm, vs2, 0x01, 1, vd)
    @classmethod
    def vfcvt_f_x(cls, vd, vs2, vm=1): return cls.opv(0x12, vm, vs2, 0x03, 1, vd)

    @staticmethod
    def addi(rd, rs1, imm): return ((imm & 0xFFF) << 20) | (rs1 << 15) | (rd << 7) | 0x13
    @staticmethod
    def add(rd, rs1, rs2): return (rs2 << 20) | (rs1 << 15) | (rd << 7) | 0x33
    @staticmethod
    def sub(rd, rs1, rs2): return (0x20 << 25) | (rs2 << 20) | (rs1 << 15) | (rd << 7) | 0x33
    @staticmethod
    def slli(rd, rs1, sh): return (sh << 20) | (rs1 << 15) | (1 << 12) | (rd << 7) | 0x13
    @staticmethod
    def lui(rd, imm20): return ((imm20 & 0xFFFFF) << 12) | (rd << 7) | 0x37
    @staticmethod
    def bne(rs1, rs2, off):
        return (((off >> 12) & 1) << 31) | (((off >> 5) & 0x3F) << 25) | (rs2 << 20) | (rs1 << 15) | (1 << 12) | (((off >> 1) & 0xF) << 8) | (((off >> 11) & 1) << 7) | 0x63
    @staticmethod
    def flw(rd, rs1, imm): return ((imm & 0xFFF) << 20) | (rs1 << 15) | (2 << 12) | (rd << 7) | 0x07
