#!/usr/bin/env python3
"""PE-2 Stage 4 VERIFICATION-ONLY converter-input tuple checker (owner's decision docs/267 section 3; definition and acceptance requirements docs/269 section 3; S4C r3 AM-29).

It is verification infrastructure. It is NOT a normative numerical model, not a model version, and it defines nothing: where it disagrees with the clause text it is wrong.
It is written from the clause text in exact integer / rational arithmetic and imports neither `model/` nor any engine source:
  terms and accumulation     S4C A-3, A-4            (architecture E4-28)
  flags and conversion       S4C A-8                 (E4-59)
  scale                      S4C R-5                 (E4-36): ea[i] + eb[j] - 268 - S
  effective exponent         E4-19: the 8-bit biased exponent; 1 for zeros, subnormals, NaN and infinity
  launch check               S4C R-4                 (E4-23)
  converter domain           S4C V-3                 (E4-43, E4-85): [-2^47, 2^47 - 1], decided per element from the final accumulator
  K accounting, lifecycle    S4C K-, L-, X- clauses as amended through docs/268 (AM-1 to AM-30)
Three things the numerical clauses do not spell out are taken from the accepted, unchanged single-job arithmetic (docs/269 section 3.1) and are implemented here from that
description: (a) the 16-bit operand format: sign, 8-bit biased exponent, 7-bit fraction; (b) a NaN or infinity operand contributes a zero significand; (c) the flag bits:
NaN when an operand is NaN or an infinity meets a true zero, otherwise an infinity flag of the product's sign; a subnormal is not a zero."""
from fractions import Fraction

W, S, KMAX, KPRODUCT_MAX = 56, 24, 128, 32768
T = 65025 << 24                                    # contribution bound of one term (A-6)
BOUND = (1 << 55) - 511 * (1 << 39)                # |accumulator| for at most 32,768 terms
D48 = (-(1 << 47), (1 << 47) - 1)                  # validated converter domain
QNAN, PINF, NINF = 0x7FC00000, 0x7F800000, 0xFF800000
SINGLE, FIRST, CONT, LAST = 0, 1, 2, 3
EMPTY, OPEN, COMMITTED, INUSE = 0, 1, 2, 3
IDLE, LIVE, FINAL, ERROR = 0, 1, 2, 3


# ---------------------------------------------------------------- operands and terms
def decode(x):
    """16-bit operand -> (sign, 8-bit significand, effective exponent, is_nan, is_inf, is_zero)"""
    s, e, fr = (x >> 15) & 1, (x >> 7) & 0xFF, x & 0x7F
    if e == 0xFF:
        return s, 0, 1, fr != 0, fr == 0, False
    sig = fr | (0x80 if e != 0 else 0)             # hidden bit; none for a subnormal
    return s, sig, (e if e != 0 else 1), False, False, sig == 0


def ee(x):
    return decode(x)[2]


def term(a, b, ea, eb, s=S):
    """the aligned, truncated integer term of operands a, b under row reference ea and column reference eb (A-3). Requires valid references (deficit >= 0)."""
    sa, ma, xa, _, _, _ = decode(a); sb, mb, xb, _, _, _ = decode(b)
    d = (ea - xa) + (eb - xb)
    if d < 0:
        raise ValueError("reference below an operand's effective exponent: the launch check must have stopped this block")
    p = ma * mb
    mag = (p << (s - d)) if d <= s else (p >> (d - s))            # below bit 0: truncated toward zero on the magnitude
    return -mag if (sa ^ sb) else mag


def term_flags(a, b):
    """-> (nan, +inf, -inf) contributed by one term"""
    sa, _, _, an, ai, az = decode(a); sb, _, _, bn, bi, bz = decode(b)
    nan = an or bn or (ai and bz) or (az and bi)
    inf = (ai or bi) and not nan
    return nan, inf and not (sa ^ sb), inf and bool(sa ^ sb)


# ---------------------------------------------------------------- conversion (A-8), exact rationals
def to_f32(acc, e):
    """acc x 2^e rounded to nearest even to binary32 (bit pattern); gradual underflow; overflow to infinity; exact zero -> +0; a non-zero value that converts to zero keeps its sign"""
    if acc == 0:
        return 0
    sign = 0x80000000 if acc < 0 else 0
    v = Fraction(abs(acc)) * (Fraction(2) ** e)

    def rne(q):
        n = q.numerator // q.denominator; r = q - n
        return n + 1 if (r > Fraction(1, 2) or (r == Fraction(1, 2) and (n & 1))) else n
    ex = v.numerator.bit_length() - v.denominator.bit_length()    # floor(log2 v) or one more
    if Fraction(2) ** ex > v:
        ex -= 1
    if ex < -126:                                                  # subnormal range: units of 2^-149 (a carry into 2^23 is the smallest normal number, the same encoding)
        return sign | rne(v / (Fraction(2) ** -149))
    n = rne(v / (Fraction(2) ** (ex - 23)))
    if n == (1 << 24):
        n >>= 1; ex += 1
    if ex > 127:
        return sign | PINF
    return sign | ((ex + 127) << 23) | (n - (1 << 23))


def convert(acc, flags, scale):
    nan, pinf, ninf = flags
    if nan or (pinf and ninf):
        return QNAN
    if pinf:
        return PINF
    if ninf:
        return NINF
    return to_f32(acc, scale)


# ---------------------------------------------------------------- one product: accumulation over blocks
class Product:
    """the persistent arithmetic state of one m x n product under references ra, rb; blocks are added one at a time"""
    def __init__(self, m, n, ra, rb, w=W, s=S):
        self.m, self.n, self.ra, self.rb, self.w, self.s = m, n, [int(x) for x in ra], [int(x) for x in rb], w, s
        self.acc = [[0] * n for _ in range(m)]; self.flg = [[(False, False, False)] * n for _ in range(m)]; self.kc = 0; self.hist = []

    def check(self, A, B):
        """the launch check of a block (R-4): every row reference >= the block maximum of that row of A, every column reference >= that of B"""
        k = len(B)
        return all(self.ra[i] >= max([1] + [ee(A[i][q]) for q in range(k)]) for i in range(self.m)) and all(self.rb[j] >= max([1] + [ee(B[q][j]) for q in range(k)]) for j in range(self.n))

    def slack(self, A, B):
        k = len(B)
        return max(self.ra[i] - max([1] + [ee(A[i][q]) for q in range(k)]) for i in range(self.m)), max(self.rb[j] - max([1] + [ee(B[q][j]) for q in range(k)]) for j in range(self.n))

    def add(self, A, B):
        """A: m rows of k operands; B: k rows of n operands. Every partial sum is checked against the signed W-bit range and against the bound of A-6"""
        k = len(B); lo, hi = -(1 << (self.w - 1)), (1 << (self.w - 1)) - 1
        for i in range(self.m):
            for j in range(self.n):
                a = self.acc[i][j]; fn, fp, fm = self.flg[i][j]
                for q in range(k):
                    a += term(A[i][q], B[q][j], self.ra[i], self.rb[j], self.s)
                    if not (lo <= a <= hi) or (self.w == 56 and abs(a) > (self.kc + q + 1) * T):
                        raise OverflowError(f"partial sum outside the range at ({i},{j}) term {self.kc + q + 1}")
                    tn, tp, tm = term_flags(A[i][q], B[q][j]); fn, fp, fm = fn or tn, fp or tp, fm or tm
                self.acc[i][j] = a; self.flg[i][j] = (fn, fp, fm)
        self.kc += k; self.hist.append([row[:] for row in self.acc])

    def scale(self, i, j):
        return self.ra[i] + self.rb[j] - 268 - self.s

    def tuples(self):
        """-> {(i, j): dict(acc, flags, scale, in_domain, f32 or None)}: the converter-input tuple of every element, its class, and for elements in the domain the converted result"""
        out = {}
        for i in range(self.m):
            for j in range(self.n):
                a, f, sc = self.acc[i][j], self.flg[i][j], self.scale(i, j); ind = D48[0] <= a <= D48[1]
                out[(i, j)] = dict(acc=a, flags=f, scale=sc, in_domain=ind, f32=convert(a, f, sc) if ind else None)
        return out


def evaluate(blocks, ra, rb, w=W, s=S):
    """blocks: list of (A, B). -> Product after all blocks (no lifecycle; the arithmetic of a valid product only)"""
    m, n = len(blocks[0][0]), len(blocks[0][1][0]); p = Product(m, n, ra, rb, w, s)
    for A, B in blocks:
        if not p.check(A, B):
            raise ValueError("launch check fails")
        p.add(A, B)
    return p


def maxima(blocks):
    """the smallest valid reference set of a product: per row / column the maximum effective exponent over ALL blocks"""
    m, n = len(blocks[0][0]), len(blocks[0][1][0])
    return [max(ee(x) for A, _ in blocks for x in A[i]) for i in range(m)], [max(ee(B[q][j]) for _, B in blocks for q in range(len(B))) for j in range(n)]


# ---------------------------------------------------------------- lifecycle oracle (untimed): what the clauses say each presented action does
class Oracle:
    """Expected dispositions of configuration actions, starts, launches, acknowledgments and aborts, from the clauses of S4C r3. Untimed: an action is presented when the
    partition is ready (the bench waits), and `launch`, `retire`, `gone` are called by the test generator when the hardware has reached that point. `quiet` (nothing staged or
    in flight in either partition) is maintained from those calls."""
    def __init__(self, R, C, kmax=KMAX, part=True):
        self.R, self.C, self.H, self.kmax, self.mode = R, C, R // 2, kmax, 0
        self.cfg = [EMPTY, EMPTY]; self.wa = [set(), set()]; self.wb = [set(), set()]; self.ra = [{}, {}]; self.rb = [{}, {}]; self.cmn = [None, None]
        self.ps = [IDLE, IDLE]; self.kt = [0, 0]; self.ka = [0, 0]; self.tag = [None, None]; self.shape = [None, None]; self.prod = [None, None]
        self.flight = [0, 0]; self.staged = [None, None]; self.cleaning = [False, False]
        self.pslot = [False, False]; self.rpr = [False, False]      # Stage 4.1 AM-31: the product has a launched slot; reference storage protected after an abort

    def rows(self, p):
        return self.H if (p == 1 or self.mode == 1) else self.R

    def _empty(self, p):
        self.cfg[p] = EMPTY; self.wa[p] = set(); self.wb[p] = set(); self.ra[p] = {}; self.rb[p] = {}; self.cmn[p] = None

    # configuration actions (annex S-1 to S-3; AM-8)
    def write(self, p, axis, idx, val):
        ok = self.ps[p] != ERROR and not self.rpr[p] and self.cfg[p] in (EMPTY, OPEN) and (p == 0 or self.mode == 1) and idx < (self.C if axis else self.rows(p)) and 1 <= val <= 254 and idx not in (self.wb[p] if axis else self.wa[p])
        if ok:
            (self.wb[p] if axis else self.wa[p]).add(idx); (self.rb[p] if axis else self.ra[p])[idx] = val; self.cfg[p] = OPEN
        return ok

    def commit(self, p, m, n):
        ok = self.ps[p] != ERROR and not self.rpr[p] and self.cfg[p] == OPEN and (p == 0 or self.mode == 1) and 1 <= m <= self.rows(p) and 1 <= n <= self.C and self.wa[p] == set(range(m)) and self.wb[p] == set(range(n))
        if ok:
            self.cfg[p] = COMMITTED; self.cmn[p] = (m, n)
        return ok

    def clear(self, p):
        ok = self.ps[p] != ERROR and not self.rpr[p] and self.cfg[p] != INUSE
        if ok:
            self._empty(p)
        return ok

    def quiet(self):
        return self.flight == [0, 0] and self.staged == [None, None] and self.ps == [IDLE, IDLE]

    # starts (L-1, L-2, L-4, K-1 to K-5, AM-3, AM-7, AM-17, AM-22; annex S-4, S-5)
    def start(self, p, pos, uref, m, k, n, kt=0, tag=0, mode_req=None):
        """-> ("NOTREADY" | "REFUSED" | "ACCEPTED", reason)"""
        mr = self.mode if mode_req is None else mode_req
        if self.staged[p] is not None:
            return "NOTREADY", "staging occupied"
        if mr != self.mode and not self.quiet():
            return "NOTREADY", "mode request while not idle"
        if p == 1 and mr == 0:
            return "NOTREADY", "partition 1 is never ready for a start that requests FULL"
        why = None
        if self.ps[p] == ERROR:
            why = "AM-7 product ERROR"
        elif pos in (SINGLE, FIRST) and self.ps[p] != IDLE:
            why = "L-1 product not IDLE"
        elif pos in (CONT, LAST) and self.ps[p] != LIVE:
            why = "L-4 no live product"
        elif pos != SINGLE and not uref:
            why = "R-2 a product block uses references"
        elif uref and not (self.cfg[p] == COMMITTED and (m, n) == self.cmn[p] and mr == self.mode) and pos in (SINGLE, FIRST):
            why = "S-4 configuration"
        elif not uref and self.cfg[p] != EMPTY:
            why = "S-5 configuration not EMPTY"
        elif uref and not 1 <= k <= self.kmax:
            why = "AM-3 block length"
        elif pos == FIRST and not (2 <= kt <= KPRODUCT_MAX and k < kt):
            why = "K-1 declared total"
        elif pos in (CONT, LAST) and (mr != self.mode or (m, n) != self.shape[p] or tag != self.tag[p]):
            why = "L-5 association"
        elif pos == CONT and not self.ka[p] + k < self.kt[p]:
            why = "K-5 continuation would reach the total"
        elif pos == LAST and self.ka[p] + k != self.kt[p]:
            why = "K-5 final block not at exact completion"
        if why:
            return "REFUSED", why
        if mr != self.mode:                                        # a legal idle mode change by a start without references: every configuration EMPTY (AM-22)
            self.mode = mr; self._empty(0); self._empty(1)
        if uref and pos in (SINGLE, FIRST):
            self.cfg[p] = INUSE
        if pos == FIRST:
            self.ps[p] = LIVE; self.kt[p] = kt; self.ka[p] = k; self.tag[p] = tag; self.shape[p] = (m, n)
            self.prod[p] = Product(m, n, [self.ra[p][i] for i in range(m)], [self.rb[p][j] for j in range(n)])
        elif pos in (CONT, LAST):
            self.ka[p] += k
        self.staged[p] = (pos, uref, m, k, n)
        return "ACCEPTED", None

    def launch(self, p, A, B):
        """the staged block reaches its launch with operands A, B loaded. -> "OK" | "FAULT"; for an OK reference-using block also the slack (row, column)"""
        pos, uref, m, k, n = self.staged[p]; self.staged[p] = None
        if not uref:
            self.flight[p] += 1; return "OK", None
        pr = self.prod[p] if pos != SINGLE else Product(m, n, [self.ra[p][i] for i in range(m)], [self.rb[p][j] for j in range(n)])
        if not pr.check(A, B):
            self._empty(p)                                         # X-3: configuration EMPTY, marks cleared
            if pos != SINGLE:
                self.ps[p] = ERROR                                 # held product error (X-4)
            return "FAULT", None
        sl = pr.slack(A, B); pr.add(A, B)
        if pos == SINGLE:
            self.single = pr; self.flight[p] += 1
        elif pos == LAST:
            self.ps[p] = FINAL; self.flight[p] += 1
        if pos == FIRST: self.pslot[p] = True
        return "OK", sl

    def retire(self, p, uref=True, product=False):
        """the last row of a job or product of partition p has been accepted"""
        self.flight[p] -= 1
        if uref:
            self._empty(p)
        if product:
            assert self.ps[p] == FINAL and self.ka[p] == self.kt[p] == self.prod[p].kc      # K-8: complete valid coverage, no fault
            self.ps[p] = IDLE; self.prod[p] = None; self.pslot[p] = False

    def ack(self, p):
        """-> accepted? (X-5: only in ERROR). The product is discarded; the state is IDLE once the cleanup has completed (`gone`)"""
        if self.ps[p] != ERROR:
            return False
        self.cleaning[p] = True
        return True

    def abort(self, p):
        """X-6: staged block dropped; configuration EMPTY at once; a LIVE or FINAL product discarded (IDLE); a faulted product: ERROR until the cleanup has completed"""
        self.staged[p] = None; self._empty(p)
        if self.ps[p] in (LIVE, FINAL):
            if self.pslot[p]: self.rpr[p] = True                # AM-31: until the aborted product's squashed slot has gone (`gone`)
            self.ps[p] = IDLE; self.prod[p] = None; self.pslot[p] = False
        elif self.ps[p] == ERROR:
            self.cleaning[p] = True

    def gone(self, p):
        """nothing of partition p's discarded or aborted work remains"""
        self.flight[p] = 0; self.rpr[p] = False
        if self.cleaning[p]:
            self.cleaning[p] = False; self.ps[p] = IDLE; self.prod[p] = None; self.pslot[p] = False


# ---------------------------------------------------------------- scoreboard: two tallies, never merged (AM-13)
class Scoreboard:
    def __init__(self):
        self.validated = 0; self.observed_only = 0; self.mismatch = []; self.records = []

    def element(self, key, exp, acc, flags, scale, f32):
        """compare one observed element (converter-input tuple and binary32 result) with the checker's expectation `exp` (an entry of Product.tuples())"""
        bad = []
        if acc != exp["acc"]: bad.append(("acc", exp["acc"], acc))
        if tuple(bool(x) for x in flags) != tuple(exp["flags"]): bad.append(("flags", exp["flags"], flags))
        if scale != exp["scale"]: bad.append(("scale", exp["scale"], scale))
        if exp["in_domain"]:
            self.validated += 1
            if f32 != exp["f32"]: bad.append(("f32", exp["f32"], f32))
        else:
            self.observed_only += 1; self.records.append((key, acc, f32))       # recorded, never judged
        if bad:
            self.mismatch.append((key, bad))
        return not bad

    def product(self, key, exp, obs):
        """exp: Product.tuples(); obs: {(i, j): (acc, flags, scale, f32)} for exactly the product's elements"""
        if set(exp) != set(obs):
            self.mismatch.append((key, [("elements", sorted(set(exp) ^ set(obs))[:4], None)])); return False
        return all([self.element((key, ij), exp[ij], *obs[ij]) for ij in sorted(exp)])

    def verdict(self):
        return dict(ok=not self.mismatch, validated=self.validated, observed_only=self.observed_only, mismatches=len(self.mismatch))
