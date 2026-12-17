"""pe2-n1: SOFTWARE numerical models of the two architectures for a matrix product of inner dimension K > KMAX (PE-2 P4.1, Study A; docs/118, docs/119).

  A  the normative aix-arch rule (docs/42): every K-block is a fixed-window block (W = 48, S = 24, alignment to the BLOCK's row / column exponent maxima,
     one rounding to binary32 per block); the blocks' binary32 results are added in binary32 in block order, starting from +0.
  B  product-wide accumulation (docs/113, CONDITIONAL): one window of W bits with S fraction bits for the whole product, alignment to the product's
     REFERENCE exponents (exact maxima, or bounds), one rounding to binary32 at the end. Executed block by block with a carried integer accumulator.
  exact  the exact rational sum of the products (integer arithmetic of unbounded precision), and its correctly rounded binary32.

One output element = one pair of operand vectors (a row of A, a column of B), as the cell sees it: the per-element form of the pinned definition.
This file is SOFTWARE: no RTL implements B. Its fidelity to the specified semantics is established by tools/pe2_p41_num.py (checks F1 to F6) against
model/reference/numerics.py (the imported aix-arch reference that the engine RTL was checked against bit for bit) and against a scalar transcription
of rtl/matrix/mx_cell.v and win2f32.v. model/reference is imported unchanged; nothing existing is modified.
"""
from fractions import Fraction

import numpy as np

VERSION = "pe2-n1.0"
E0 = -268          # value of a product: ma * mb * 2^(eea + eeb + E0)   (BF16: m * 2^(ee - 134))
QNAN, PINF, NINF = 0x7FC00000, 0x7F800000, 0xFF800000


def decode(u):
    """BF16 bit patterns -> sign, 8-bit significand, effective biased exponent, nan, inf (the engine's `prep`)"""
    u = np.asarray(u).astype(np.int64)
    s, e, fr = (u >> 15) & 1, (u >> 7) & 0xFF, u & 0x7F
    nan, inf = (e == 255) & (fr != 0), (e == 255) & (fr == 0)
    sp = nan | inf
    return s, np.where(sp, 0, np.where(e != 0, 128 | fr, fr)), np.where(sp | (e == 0), 1, e), nan, inf


def flags(da, db):
    """sticky flags of a set of products (axis 1): nan, +inf, -inf"""
    (sa, ma, _, an, ai), (sb, mb, _, bn, bi) = da, db
    az, bz = (ma == 0) & ~an & ~ai, (mb == 0) & ~bn & ~bi
    tn = an | bn | (ai & bz) | (az & bi)
    ti = (ai | bi) & ~tn
    sg = (sa ^ sb) == 1
    return tn.any(1), (ti & ~sg).any(1), (ti & sg).any(1)


def window(da, db, ra, rb, S):
    """integer accumulators of the products (axis 1) aligned to the references ra, rb (per row of the arrays): the cell's arithmetic, deficits saturated
    at 63 per operand, truncation toward zero below the window. -> (acc int64, any operand above its reference)"""
    (sa, ma, ea, _, _), (sb, mb, eb, _, _) = da, db
    xa, xb = ra[:, None] - ea, rb[:, None] - eb
    under = (xa < 0) | (xb < 0)
    d = np.where(xa < 0, 63, np.minimum(xa, 63)) + np.where(xb < 0, 63, np.minimum(xb, 63))      # a negative deficit wraps and saturates in the RTL
    p = ma * mb
    t = np.where(d <= S, p << np.clip(S - d, 0, 62), p >> np.clip(d - S, 0, 62))
    return np.where((sa ^ sb) == 1, -t, t).sum(1), under.any(1)


def rne32(v, e):
    """the integer v times 2^e, rounded to nearest even to binary32 -> bit pattern (gradual underflow, overflow to infinity)"""
    if v == 0:
        return 0
    s, m = (1 if v < 0 else 0), abs(v)
    lsb = max(e + m.bit_length() - 24, -149)
    sh = lsb - e
    if sh <= 0:
        q = m << -sh
    else:
        q, rem, half = m >> sh, m & ((1 << sh) - 1), 1 << (sh - 1)
        if rem > half or (rem == half and q & 1):
            q += 1
    if q >> 24:
        q >>= 1; lsb += 1
    if lsb + 150 >= 255:
        return (s << 31) | PINF
    return (s << 31) | q if q < (1 << 23) else (s << 31) | ((lsb + 150) << 23) | (q & 0x7FFFFF)


def frac(bits):
    """a finite binary32 bit pattern as an exact Fraction"""
    s, e, f = bits >> 31, (bits >> 23) & 0xFF, bits & 0x7FFFFF
    m, x = ((1 << 23) | f, e - 150) if e else (f, -149)
    v = Fraction(m) * Fraction(2) ** x
    return -v if s else v


def special(fn, fp, fm):
    return QNAN if (fn or (fp and fm)) else PINF if fp else NINF if fm else None


def maxima(d, lo=0, hi=None):
    """the exact exponent maxima of the elements lo .. hi-1 of each row (specials and zeros count as 1, as in the engine)"""
    return d[2][:, lo:hi].max(1)


def cut(d, lo, hi):
    return tuple(x[:, lo:hi] for x in d)


def arch_a(da, db, blocks):
    """A: per block a (48, 24) window on the block's own maxima, one rounding per block, binary32 addition in block order from +0 -> bit patterns"""
    n = da[0].shape[0]
    s = np.zeros(n, np.float32)
    with np.errstate(all="ignore"):
        for lo, hi in blocks:
            a, b = cut(da, lo, hi), cut(db, lo, hi)
            ra, rb = maxima(a), maxima(b)
            acc, _ = window(a, b, ra, rb, 24)
            v = np.ldexp(acc.astype(np.float64), (ra + rb + E0 - 24).astype(np.int64)).astype(np.float32)      # |acc| < 2^47: exact in binary64; ONE rounding
            fn, fp, fm = flags(a, b)
            v = np.where(fn | (fp & fm), np.float32(np.nan), np.where(fp, np.float32(np.inf), np.where(fm, np.float32(-np.inf), v))).astype(np.float32)
            s = (s + v).astype(np.float32)
    out = s.view(np.uint32).astype(np.int64)
    return [QNAN if (int(x) & 0x7FFFFFFF) > 0x7F800000 else int(x) for x in out]


def arch_b(da, db, blocks, ra, rb, W=56, S=24):
    """B: one (W, S) window for the product on the references ra, rb, accumulated block by block in the order given, one rounding
    -> (bit patterns, window overflow per element, reference underestimated per element)"""
    n = da[0].shape[0]
    acc = [0] * n
    under = np.zeros(n, bool); fn = np.zeros(n, bool); fp = np.zeros(n, bool); fm = np.zeros(n, bool)
    for lo, hi in blocks:
        a, b = cut(da, lo, hi), cut(db, lo, hi)
        t, u = window(a, b, ra, rb, S)                    # a block's own sum fits int64 (k <= 128 terms below 2^(16 + S))
        acc = [x + int(y) for x, y in zip(acc, t)]        # the carried accumulator: unbounded integers, checked against W below
        under |= u
        x, y, z = flags(a, b); fn |= x; fp |= y; fm |= z
    lim = 1 << (W - 1)
    ovf = [not (-lim <= x < lim) for x in acc]
    out = []
    for i in range(n):
        sp = special(fn[i], fp[i], fm[i])
        out.append(sp if sp is not None else rne32(acc[i], int(ra[i]) + int(rb[i]) + E0 - S))
    return out, ovf, [bool(x) for x in under]


def exact(da, db):
    """per element: (exact sum as a Fraction, its correctly rounded binary32 bits, sum of the magnitudes of the products as a Fraction, special bits or None)"""
    (sa, ma, ea, _, _), (sb, mb, eb, _, _) = da, db
    n = ma.shape[0]
    p = np.where((sa ^ sb) == 1, -(ma * mb), ma * mb)
    ex = ea + eb                                           # 2 .. 508
    idx = (np.arange(n)[:, None] * 512 + ex).ravel()
    sig = np.zeros(n * 512, np.int64); np.add.at(sig, idx, p.ravel())
    mag = np.zeros(n * 512, np.int64); np.add.at(mag, idx, np.abs(p).ravel())
    sig, mag = sig.reshape(n, 512), mag.reshape(n, 512)
    fn, fp, fm = flags(da, db)
    out = []
    for i in range(n):
        nz = np.nonzero(mag[i])[0]
        tot = sum(int(sig[i, j]) << int(j) for j in nz); tm = sum(int(mag[i, j]) << int(j) for j in nz)
        sc = Fraction(2) ** E0
        out.append((Fraction(tot) * sc, rne32(tot, E0), Fraction(tm) * sc, special(fn[i], fp[i], fm[i])))
    return out


def uniform_blocks(K, kb):
    return [(i, min(K, i + kb)) for i in range(0, K, kb)]


def scalar_cell(a_bits, b_bits, ra, rb, W=48):
    """ONE element, written from rtl/matrix/mx_cell.v and win2f32.v line by line (S = 24 as the cell's literal; W as its parameter): the engine's bundle,
    the 40-bit magnitude, the two's-complement accumulator of W bits WITH wrap-around, the converter's leading-one search, guard and sticky -> bits"""
    def prep(x):
        e, fr = (x >> 7) & 0xFF, x & 0x7F
        nan, inf = e == 255 and fr != 0, e == 255 and fr == 0
        return (x >> 15, 0, 1, nan, inf) if (nan or inf) else (x >> 15, (128 if e else 0) | fr, e if e else 1, False, False)

    def sat63(x):
        x &= 0x1FF
        return 63 if x > 63 else x
    acc, fnan, fpi, fni, mask = 0, False, False, False, (1 << W) - 1
    for xa, xb in zip(a_bits, b_bits):
        sa, ma, ea, an, ai = prep(int(xa)); sb, mb, eb, bn, bi = prep(int(xb))
        az, bz = (ma == 0 and not an and not ai), (mb == 0 and not bn and not bi)
        d = sat63(ra - ea) + sat63(rb - eb)
        p = ma * mb
        up = (p << (24 - d)) & ((1 << 40) - 1) if d <= 24 else 0
        rs = d - 24
        dn = 0 if rs >= 16 else (p >> (rs & 15))
        mag = up if d <= 24 else dn
        acc = (acc + (-mag if sa ^ sb else mag)) & mask
        tn = an or bn or (ai and bz) or (az and bi)
        ti = (ai or bi) and not tn
        fnan |= tn; fpi |= ti and not (sa ^ sb); fni |= ti and bool(sa ^ sb)
    sgn = acc >> (W - 1)
    m = ((~acc + 1) & mask) if sgn else acc
    ebase = ra + rb - 268 - 24
    msb = m.bit_length() - 1 if m else 0
    e = ebase + msb
    lsb = e - 23 if e - 23 > -149 else -149
    sh = lsb - ebase
    guard = sticky = 0
    if sh <= 0:
        q = (m << -sh) & ((1 << 25) - 1)
    elif sh > W:
        q, sticky = 0, int(m != 0)
    else:
        q = (m >> sh) & ((1 << 25) - 1); guard = (m >> (sh - 1)) & 1; sticky = int((m & ((1 << (sh - 1)) - 1)) != 0)
    if guard and (sticky or (q & 1)):
        q += 1
    if q >> 24:
        q >>= 1; lsb += 1
    if fnan or (fpi and fni):
        return QNAN
    if fpi:
        return PINF
    if fni:
        return NINF
    if m == 0:
        return 0
    if lsb + 150 >= 255:
        return (sgn << 31) | PINF
    return (sgn << 31) | q if q < (1 << 23) else (sgn << 31) | ((lsb + 150) << 23) | (q & 0x7FFFFF)
