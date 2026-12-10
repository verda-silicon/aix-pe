"""Numerical accumulation candidates as bit-accurate integer models, with an exact reference (docs/41).

Every operand is decoded to (sign, integer significand m, exponent e, class flags): value = (-1)^s * m * 2^e exactly.
A dot product of K operand pairs is evaluated by:
  exact        the exact rational sum, rounded once to binary32 (RNE): the correctly rounded result; the reference
  fp32_seq     products rounded to binary32, then sequential binary32 adds in k order (IEEE; ISA erratum E1 order)
  fixwin(W)    fixed window: every product is aligned to the row / column exponent maxima of the block and added in a
               W-bit signed integer; products more than S bits below the window top are truncated toward zero
               (S = W - 1 - product_bits - ceil(log2 Kmax)); one RNE rounding to binary32 at the end
  bfp(P)       block floating point: each operand is pre-shifted to its block maximum and truncated to P bits before
               the integer multiply (the v1 FPGA cell's structure, single level)
  hybrid(c)    fixed window over chunks of c products, each chunk rounded to binary32, chunks added sequentially
Cross-tile accumulation (K > Kmax) is binary32: tile results are added in k-tile order, as in ISA v1.
The RTL cell rtl/mx/mx_cell.v + rtl/mx/win2f32.v implements fixwin(48) for BF16 and is checked bit for bit against
`fixwin` here (tb/mx). Nothing in this file is IEEE-equivalent except fp32_seq and exact.
"""
from __future__ import annotations

import math
import struct
from dataclasses import dataclass
from fractions import Fraction

import numpy as np


# ---------------------------------------------------------------- operand formats

@dataclass(frozen=True)
class Op:
    s: int          # sign
    m: int          # integer significand (0 for zero / NaN / inf)
    e: int          # exponent of the lsb of m: value = m * 2^e
    ee: int         # effective biased exponent used for window placement (format-specific; 1 for zero / subnormal / specials)
    nan: bool = False
    inf: bool = False

    @property
    def zero(self) -> bool:
        return self.m == 0 and not self.nan and not self.inf

    def frac(self) -> Fraction:
        return (-1) ** self.s * Fraction(self.m) * Fraction(2) ** self.e


def _ieee(bits: int, ebits: int, fbits: int, ieee_specials: bool = True) -> Op:
    s = (bits >> (ebits + fbits)) & 1
    e = (bits >> fbits) & ((1 << ebits) - 1)
    f = bits & ((1 << fbits) - 1)
    bias = (1 << (ebits - 1)) - 1
    if ieee_specials and e == (1 << ebits) - 1:
        return Op(s, 0, 0, 1, nan=f != 0, inf=f == 0)
    m = ((1 << fbits) | f) if e else f
    ee = e if e else 1
    return Op(s, m, ee - bias - fbits, ee)


def dec_bf16(u: int) -> Op:      # the top 16 bits of a binary32: 8-bit exponent, 7-bit fraction
    return _ieee(u & 0xFFFF, 8, 7)


def dec_fp16(u: int) -> Op:
    return _ieee(u & 0xFFFF, 5, 10)


def dec_fp8_e5m2(u: int) -> Op:  # OCP FP8 E5M2: IEEE-like specials
    return _ieee(u & 0xFF, 5, 2)


def dec_fp8_e4m3(u: int) -> Op:  # OCP FP8 E4M3: no infinities; S.1111.111 is NaN
    if (u & 0x7F) == 0x7F:
        return Op((u >> 7) & 1, 0, 0, 1, nan=True)
    return _ieee(u & 0xFF, 4, 3, ieee_specials=False)


def dec_fp4_e2m1(u: int, scale_exp: int = 0) -> Op:   # E2M1: no specials; MX block scale 2^scale_exp applied to the exponent
    o = _ieee(u & 0xF, 2, 1, ieee_specials=False)
    return Op(o.s, o.m, o.e + scale_exp, o.ee + scale_exp)


def dec_int8(u: int) -> Op:
    v = u - 256 if u & 0x80 else u
    return Op(1 if v < 0 else 0, abs(v), 0, 1)


FORMATS = {"bf16": (dec_bf16, 8, 16), "fp16": (dec_fp16, 11, 16), "fp8_e4m3": (dec_fp8_e4m3, 4, 8), "fp8_e5m2": (dec_fp8_e5m2, 3, 8),
           "fp4_e2m1": (dec_fp4_e2m1, 2, 4), "int8": (dec_int8, 7, 8)}     # decoder, significand bits, storage bits


def f32_to_bf16(x) -> np.ndarray:
    """RNE of binary32 to BF16 bit patterns (uint16), NaN canonical."""
    b = np.ascontiguousarray(x, np.float32).view(np.uint32).astype(np.uint64)
    lsb = (b >> 16) & 1
    r = (b + 0x7FFF + lsb) >> 16
    r = np.where(np.isnan(np.asarray(x, np.float32)), 0x7FC0, r)
    return r.astype(np.uint16)


def bf16_to_f32(u) -> np.ndarray:
    return (np.asarray(u, np.uint32) << 16).view(np.float32)


# ---------------------------------------------------------------- rounding to binary32

def round_f32(sign: int, mag: int, exp: int) -> int:
    """(-1)^sign * mag * 2^exp rounded to nearest even binary32; returns the bit pattern. Handles subnormals and overflow."""
    if mag == 0:
        return sign << 31
    nb = mag.bit_length()
    e = exp + nb - 1                      # exponent of the leading one
    if e > 127:
        return (sign << 31) | 0x7F800000
    lsb_exp = max(e - 23, -149)           # exponent of the result's lsb (subnormals share -149)
    sh = lsb_exp - exp
    if sh <= 0:
        q, rem, half = mag << (-sh), 0, 1
    else:
        q, rem, half = mag >> sh, mag & ((1 << sh) - 1), 1 << (sh - 1)
        if rem > half or (rem == half and (q & 1)):
            q += 1
    if q.bit_length() > 24:               # rounding carried into a new binade
        q >>= 1
        lsb_exp += 1
    if lsb_exp + 23 > 127:
        return (sign << 31) | 0x7F800000
    if q.bit_length() == 24:
        return (sign << 31) | ((lsb_exp + 23 + 127) << 23) | (q & 0x7FFFFF)
    return (sign << 31) | q               # subnormal (or zero after rounding)


def bits_to_float(b: int) -> float:
    return struct.unpack("<f", struct.pack("<I", b & 0xFFFFFFFF))[0]


def _special(a: list[Op], b: list[Op]):
    """IEEE-style outcome of the special operands of a dot product: None, or the result bit pattern."""
    nan = pinf = ninf = False
    for x, y in zip(a, b):
        if x.nan or y.nan or (x.inf and y.zero) or (x.zero and y.inf):
            nan = True
        elif x.inf or y.inf:
            if x.s ^ y.s:
                ninf = True
            else:
                pinf = True
    if nan or (pinf and ninf):
        return 0x7FC00000
    if pinf:
        return 0x7F800000
    if ninf:
        return 0xFF800000
    return None


# ---------------------------------------------------------------- candidates (one output element)

def exact(a: list[Op], b: list[Op]) -> int:
    sp = _special(a, b)
    if sp is not None:
        return sp
    emin = min([x.e + y.e for x, y in zip(a, b) if x.m and y.m] or [0])
    tot = sum((-1) ** (x.s ^ y.s) * x.m * y.m << (x.e + y.e - emin) for x, y in zip(a, b) if x.m and y.m)
    return round_f32(1 if tot < 0 else 0, abs(tot), emin)


def fp32_seq(a: list[Op], b: list[Op]) -> int:
    s = np.float32(0.0)
    with np.errstate(all="ignore"):
        for x, y in zip(a, b):
            if x.nan or y.nan:
                p = np.float32(np.nan)
            elif x.inf or y.inf:
                p = np.float32(np.nan) if (x.zero or y.zero) else np.float32(-np.inf if x.s ^ y.s else np.inf)
            else:
                p = np.float32(bits_to_float(round_f32(x.s ^ y.s, x.m * y.m, x.e + y.e)))
            s = np.float32(s + p)
    out = int(np.array(s, np.float32).view(np.uint32))
    return 0x7FC00000 if out & 0x7FFFFFFF > 0x7F800000 else out


def window_params(W: int, sig_bits: int, kmax: int) -> int:
    return W - 1 - 2 * sig_bits - max(1, math.ceil(math.log2(kmax)))


def fixwin(a: list[Op], b: list[Op], W: int = 48, sig_bits: int = 8, kmax: int = 128, ea_max: int | None = None, eb_max: int | None = None,
           stats: dict | None = None) -> int:
    """ea_max / eb_max: the block's exponent maxima for this row of A and this column of B (default: maxima of the operands
    given). The RTL passes the deficits da = ea_max - ee(a), db = eb_max - ee(b)."""
    sp = _special(a, b)
    S = window_params(W, sig_bits, kmax)
    ea = max(x.ee for x in a) if ea_max is None else ea_max
    eb = max(y.ee for y in b) if eb_max is None else eb_max
    acc = 0
    for x, y in zip(a, b):
        d = (ea - x.ee) + (eb - y.ee)
        p = x.m * y.m
        t = p << (S - d) if d <= S else p >> (d - S)
        if stats is not None and d > S and p and (p & ((1 << (d - S)) - 1)):
            stats["truncated"] = stats.get("truncated", 0) + 1
        acc += -t if x.s ^ y.s else t
    assert -(1 << (W - 1)) <= acc < (1 << (W - 1)), "window overflow"
    if sp is not None:
        return sp
    # lsb weight of the accumulator: products of the two maxima sit S bits up
    e0 = (a[0].e - a[0].ee) + (b[0].e - b[0].ee)          # format constant: e - ee is the same for every finite operand
    return round_f32(1 if acc < 0 else 0, abs(acc), ea + eb + e0 - S)


def bfp(a: list[Op], b: list[Op], P: int = 16, sig_bits: int = 8) -> int:
    sp = _special(a, b)
    if sp is not None:
        return sp
    ea, eb = max(x.ee for x in a), max(y.ee for y in b)
    up = P - sig_bits
    acc = 0
    for x, y in zip(a, b):
        xa = (x.m << up) >> (ea - x.ee)
        yb = (y.m << up) >> (eb - y.ee)
        acc += -(xa * yb) if x.s ^ y.s else xa * yb
    e0 = (a[0].e - a[0].ee) + (b[0].e - b[0].ee)
    return round_f32(1 if acc < 0 else 0, abs(acc), ea + eb + e0 - 2 * up)


def hybrid(a: list[Op], b: list[Op], chunk: int = 16, W: int = 48, sig_bits: int = 8) -> int:
    s = np.float32(0.0)
    with np.errstate(all="ignore"):
        for i in range(0, len(a), chunk):
            r = fixwin(a[i:i + chunk], b[i:i + chunk], W, sig_bits, chunk)
            s = np.float32(s + np.float32(bits_to_float(r)))
    out = int(np.array(s, np.float32).view(np.uint32))
    return 0x7FC00000 if out & 0x7FFFFFFF > 0x7F800000 else out


def tiled(fn, a: list[Op], b: list[Op], ktile: int = 128, **kw) -> int:
    """K > ktile: tile results are accumulated in binary32 in k-tile order (the AIX cross-tile semantics)."""
    s = np.float32(0.0)
    with np.errstate(all="ignore"):
        for i in range(0, len(a), ktile):
            s = np.float32(s + np.float32(bits_to_float(fn(a[i:i + ktile], b[i:i + ktile], **kw))))
    out = int(np.array(s, np.float32).view(np.uint32))
    return 0x7FC00000 if out & 0x7FFFFFFF > 0x7F800000 else out


CANDIDATES = {
    "fp32_seq (IEEE adds)": lambda a, b, sb: tiled(fp32_seq, a, b),
    "fixwin48": lambda a, b, sb: tiled(fixwin, a, b, W=48, sig_bits=sb),
    "fixwin64 (wide)": lambda a, b, sb: tiled(fixwin, a, b, W=64, sig_bits=sb),
    "bfp16 (operand pre-shift)": lambda a, b, sb: tiled(bfp, a, b, P=max(16, 2 * sb), sig_bits=sb),
    "hybrid (16-product chunks)": lambda a, b, sb: tiled(hybrid, a, b, sig_bits=sb),
}


# ---------------------------------------------------------------- matrix-level reference used by the RTL tests

def gemm_fixwin(A_bits, B_bits, W: int = 48, kmax: int = 128):
    """A_bits [M, K], B_bits [K, N] BF16 bit patterns -> [M, N] binary32 bit patterns, with the block's row / column maxima."""
    M, K = len(A_bits), len(A_bits[0])
    N = len(B_bits[0])
    A = [[dec_bf16(v) for v in row] for row in A_bits]
    B = [[dec_bf16(B_bits[k][j]) for k in range(K)] for j in range(N)]
    ea = [max(x.ee for x in row) for row in A]
    eb = [max(y.ee for y in col) for col in B]
    return [[fixwin(A[i], B[j], W, 8, kmax, ea[i], eb[j]) for j in range(N)] for i in range(M)]


def gemm_fixwin_np(A_bits, B_bits, W: int = 48, kmax: int = 128):
    """Vectorized gemm_fixwin for BF16 (same results bit for bit; tests/test_p51.py compares the two). The K loop runs in
    NumPy int64, so the accumulator wraps at W bits exactly as the RTL register does; `overflow` in the returned info counts
    the outputs whose exact sum left the W-bit window (possible only for K > kmax: the window's headroom is log2(kmax))."""
    A = np.asarray(A_bits, np.int64)
    B = np.asarray(B_bits, np.int64)
    S = window_params(W, 8, kmax)

    def dec(u):
        s, e, f = (u >> 15) & 1, (u >> 7) & 0xFF, u & 0x7F
        spec = e == 0xFF
        nan, inf = spec & (f != 0), spec & (f == 0)
        m = np.where(spec, 0, np.where(e != 0, 0x80 | f, f))
        ee = np.where(spec | (e == 0), 1, e)
        return s, m, ee, nan, inf, (m == 0) & ~spec

    sa, ma, ea, na, ia, za = dec(A)                    # [M, K]
    sb, mb, eb, nb, ib, zb = dec(B)                    # [K, N]
    ea_max, eb_max = ea.max(axis=1), eb.max(axis=0)
    d = (ea_max[:, None] - ea)[:, :, None] + (eb_max[None, :] - eb)[None, :, :]          # [M, K, N]
    p = ma[:, :, None] * mb[None, :, :]
    t = np.where(d <= S, p << np.clip(S - d, 0, 62), p >> np.clip(d - S, 0, 62))
    sgn = sa[:, :, None] ^ sb[None, :, :]
    acc = np.where(sgn == 1, -t, t).sum(axis=1)
    lim = 1 << (W - 1)
    overflow = int(((acc < -lim) | (acc >= lim)).sum())
    acc = ((acc + lim) & ((1 << W) - 1)) - lim           # two's-complement wrap at W bits
    t_nan = na[:, :, None] | nb[None, :, :] | (ia[:, :, None] & zb[None, :, :]) | (za[:, :, None] & ib[None, :, :])
    t_inf = (ia[:, :, None] | ib[None, :, :]) & ~t_nan
    f_nan, f_pinf, f_ninf = t_nan.any(axis=1), (t_inf & (sgn == 0)).any(axis=1), (t_inf & (sgn == 1)).any(axis=1)
    out = np.zeros(acc.shape, np.uint32)
    for i in range(acc.shape[0]):
        for j in range(acc.shape[1]):
            if f_nan[i, j] or (f_pinf[i, j] and f_ninf[i, j]):
                out[i, j] = 0x7FC00000
            elif f_pinf[i, j]:
                out[i, j] = 0x7F800000
            elif f_ninf[i, j]:
                out[i, j] = 0xFF800000
            else:
                a = int(acc[i, j])
                out[i, j] = round_f32(1 if a < 0 else 0, abs(a), int(ea_max[i]) + int(eb_max[j]) - 268 - S)
    return out, dict(overflow=overflow)
