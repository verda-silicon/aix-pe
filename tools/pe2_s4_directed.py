#!/usr/bin/env python3
"""PE-2 Stage 4 VERIFICATION CODE: scenario generators and log checks for the directed bench tb/pe2_s4/tb_s4.sv (groups P-L, P-K, P-X, P-N, P-S, P-E of the simulation
preregistration docs/271). A scenario is a script for the bench plus the expectations, both produced from the verification-only checker tools/pe2_s4_ref.py: the lifecycle
oracle says what every presented action must do (the bench checks each accepted / refused flag in the cycle of the action), and the exact-integer product gives the
converter-input tuple and, inside the validated converter domain, the binary32 result of every output element. Nothing here builds or runs anything (tools/pe2_s4.py does)."""
import hashlib, random
import pe2_s4_ref as X

SIZES = {"4": (4, 4, 4), "4k": (4, 4, 128), "8": (8, 8, 16), "16": (16, 16, 128), "64": (64, 64, 128)}
NBW = {"H": 1, "C": 2}
ANY = 9
bf = lambda s, e, fr: (s << 15) | (e << 7) | fr
SPECIAL = [0x0000, 0x8000, 0x0001, 0x007F, 0x7F80, 0xFF80, 0x7FC0, 0x7F7F, 0x0080]


class G:
    """a script and the expectations of one run"""
    def __init__(self, size, cfg, seed):
        self.R, self.C, self.KMAX = SIZES[size]; self.H = self.R // 2; self.nbw = NBW[cfg]; self.rng = random.Random(seed); self.L = []; self.o = X.Oracle(self.R, self.C, self.KMAX)
        self.tag = 0; self.ctx = [0, 0]; self.exp = {}; self.none = set(); self.slk = []; self.n_done = [0, 0]; self.n_lcf = [0, 0]; self.n_ref = 0; self.observe = False; self.cov = {}

    def hit(self, what):
        self.cov[what] = self.cov.get(what, 0) + 1

    # ---- operands
    def ops(self, m, k, n, kind="mid"):
        r = self.rng
        def el(sign=None):
            if kind == "maxp": return bf(0, 100, 0x7F)
            lo, hi = {"mid": (110, 150), "wide": (1, 255), "low": (1, 40), "high": (215, 255), "special": (110, 150), "near": (118, 124)}[kind]
            x = bf(r.randrange(2), r.randrange(lo, hi), r.randrange(128))
            if kind == "special" and r.random() < 0.08: x = r.choice(SPECIAL)
            return x
        return [[el() for _ in range(k)] for _ in range(m)], [[el() for _ in range(n)] for _ in range(k)]

    def amask(self, p, c):
        return ((1 << c) | (1 << (2 + c))) if (p == 0 and self.o.mode == 0) else (1 << (2 * p + c))

    def load(self, p, A, B, ctx=None, wait=True):
        """operands of one block of partition p into a context; waits until the context is free. Partition 1 reads buffer B1. -> ctx"""
        c = self.ctx[p] if ctx is None else ctx; self.ctx[p] = c ^ 1; m, k, n = len(A), len(B), len(B[0])
        if wait: self.L.append(f"U {self.amask(p, c)} {1 << (2 * p + c)}")
        for i in range(m):
            self.L.append(f"A {c} {(self.H + i) if p == 1 else i} {k} " + " ".join(f"{v:04x}" for v in A[i]))
        Bp = [row + [0] * (self.C - n) for row in B]
        for k0 in range(0, k, self.nbw):
            nr = min(self.nbw, k - k0); self.L.append(f"B {p} {c} {k0} {nr} {1 if k0 == 0 else 0} " + " ".join(f"{v:04x}" for q in range(nr) for v in Bp[k0 + q]))
        return c

    def refs(self, p, ra, rb):
        for i, v in enumerate(ra): assert self.o.write(p, 0, i, v); self.L.append(f"W {p} 0 {i} {v} 1")
        for j, v in enumerate(rb): assert self.o.write(p, 1, j, v); self.L.append(f"W {p} 1 {j} {v} 1")
        assert self.o.commit(p, len(ra), len(rb)); self.L.append(f"K {p} {len(ra)} {len(rb)} 1")

    def cf(self, op, p, *a):
        """a configuration action whose expected disposition the oracle decides"""
        ok = {"W": self.o.write, "K": self.o.commit, "L": self.o.clear}[op](p, *a); self.L.append(f"{op} {p} " + " ".join(str(x) for x in a) + (" " if a else "") + f"{int(ok)}"); self.hit(f"cf_{op}_{'ok' if ok else 'refused'}"); return ok

    def start(self, p, pos, uref, m, k, n, c, kt=0, tag=None, mode=None):
        """present a start; the oracle decides accepted / refused. -> (tag, accepted)"""
        if tag is None: self.tag += 1; tag = self.tag
        mr = self.o.mode if mode is None else mode; d, why = self.o.start(p, pos, uref, m, k, n, kt, tag, mr); assert d != "NOTREADY", (d, why)
        self.L.append(f"N {p} {pos} {uref} {m} {k} {n} {c} {c} 0 {mr} {tag} {kt} {int(d == 'ACCEPTED')}")
        if d == "REFUSED": self.hit("refused: " + why)
        return tag, d == "ACCEPTED"

    def launched(self, p, A, B):
        """wait until the staged block has launched (or was dropped by its launch check) and tell the oracle. -> "OK" | "FAULT" """
        self.L.append(f"V {p} 4"); r, sl = self.o.launch(p, A, B)
        if sl is not None: self.slk.append(sl)
        if r == "FAULT": self.L.append(f"Q {p} 1"); self.n_lcf[p] += 1
        return r

    def expect(self, p, tag, tuples, m, n):
        self.exp[tag] = dict(p=p, t=tuples, m=m, n=n)

    def done(self, p, tag, pr, uref=True, product=False):
        self.L.append(f"Q {p} 0"); self.expect(p, tag, pr.tuples(), pr.m, pr.n); self.o.retire(p, uref=uref, product=product); self.n_done[p] += 1

    # ---- complete legal work
    def single(self, p, m, k, n, kind="mid", slack=None, mode=None, wait=True):
        """a legal standalone single job; slack None: without references. -> tag"""
        A, B = self.ops(m, k, n, kind); c = self.load(p, A, B); ma, mb = X.maxima([(A, B)])
        if slack is None:
            tag, ok = self.start(p, X.SINGLE, 0, m, k, n, c, mode=mode); assert ok; assert self.launched(p, A, B) == "OK"; pr = X.evaluate([(A, B)], ma, mb)
        else:
            ra, rb = [min(254, x + self.sl(slack)) for x in ma], [min(254, x + self.sl(slack)) for x in mb]; self.refs(p, ra, rb)
            tag, ok = self.start(p, X.SINGLE, 1, m, k, n, c); assert ok; assert self.launched(p, A, B) == "OK"; pr = self.o.single; self.n_ref += 1
        if wait: self.done(p, tag, pr, uref=slack is not None)
        else: self.pending = (p, tag, pr, slack is not None)
        return tag

    def sl(self, slack):
        return self.rng.randrange(0, 31) if slack == "mix" else slack

    def cuts(self, K, nb=None):
        """a division of K into blocks of 1 .. KMAX terms (at least two blocks)"""
        out = []; left = K
        while left:
            hi = min(self.KMAX, left - (0 if out else 1)); k = self.rng.randrange(1, hi + 1) if nb is None else min(hi, max(1, -(-left // max(1, nb - len(out))))); out.append(k); left -= k
        return out if len(out) > 1 else [out[0] - 1, 1] if out[0] > 1 else out

    def product_ops(self, m, n, ks, kind="mid", slack="mix"):
        blocks = [self.ops(m, k, n, kind) for k in ks]; ma, mb = X.maxima(blocks)
        return blocks, [min(254, x + self.sl(slack)) for x in ma], [min(254, x + self.sl(slack)) for x in mb]

    def block(self, p, i, blocks, ks, m, n, tag, wait=True):
        """load and start block i of a product and wait for its launch. -> "OK" | "FAULT" """
        A, B = blocks[i]; c = self.load(p, A, B); pos = X.FIRST if i == 0 else X.LAST if i == len(ks) - 1 else X.CONT
        _, ok = self.start(p, pos, 1, m, ks[i], n, c, kt=sum(ks) if i == 0 else 0, tag=tag); assert ok, (i, ks)
        return self.launched(p, A, B) if wait else None

    def product(self, p, m, n, ks, kind="mid", slack="mix"):
        """a complete legal product. -> tag"""
        blocks, ra, rb = self.product_ops(m, n, ks, kind, slack); self.refs(p, ra, rb); self.tag += 1; tag = self.tag
        for i in range(len(ks)):
            assert self.block(p, i, blocks, ks, m, n, tag) == "OK"
        self.done(p, tag, self.o.prod[p], product=True); self.hit("product_completed"); self.hit(f"blocks_{min(len(ks), 4)}{'+' if len(ks) > 4 else ''}"); return tag

    def shape(self, p=0):
        rows = self.H if (p == 1 or self.o.mode == 1) else self.R
        return self.rng.randrange(1, rows + 1), self.rng.randrange(1, self.C + 1)

    def to_split(self):
        self.single(0, 1, 1, 1, mode=1); assert self.o.mode == 1

    def text(self):
        return "\n".join(self.L + ["E"]) + "\n"


def seed_of(name):
    return int(hashlib.sha256(name.encode()).hexdigest()[:8], 16)


# ---------------------------------------------------------------- P-L: product lifecycles
def gen_pl(p, g):
    a = p["args"]; mode = a.get("mode", "full"); part = a.get("part", 0); r = g.rng
    if a.get("bp"): g.L.append(f"P {a['bp']}")
    if mode == "split": g.to_split()
    kinds = ["mid", "special", "wide", "low", "high", "near"]
    for q in range(a["n"]):
        pp = part if mode == "split" else 0; m, n = g.shape(pp)
        if q == 0 and a.get("maxshape"): m, n = (g.H if mode == "split" else g.R), g.C
        what = r.choice(["product"] * 4 + ["single_ref", "single"])
        if what == "product":
            K = r.randrange(2, a.get("kmax_total", 3 * g.KMAX) + 1); ks = g.cuts(K, r.choice([None, 2, 3]))
            if q == 0 and a.get("maxshape"): ks = [g.KMAX, g.KMAX]
            g.product(pp, m, n, ks, kinds[q % 6], r.choice(["mix", 0, 1, 24, 25]))
        elif what == "single_ref": g.single(pp, m, r.randrange(1, g.KMAX + 1), n, kinds[q % 6], "mix")
        else: g.single(pp, m, r.randrange(1, g.KMAX + 1), n, kinds[q % 6])
        if q % 3 == 2: g.L += [f"G {X.EMPTY} {ANY}" if pp == 0 else f"G {ANY} {X.EMPTY}", f"H {X.IDLE} {X.IDLE}"]


# ---------------------------------------------------------------- P-K: K accounting and local legality; long products; both signed extremes; the converter boundary
def gen_pk(p, g):
    a = p["args"]; case = a["case"]
    if case == "refusals":
        m, n = 2, 3; ks = [2, 1, 3] if g.KMAX >= 3 else [2, 1, 2]; KT = sum(ks); blocks, ra, rb = g.product_ops(m, n, ks); A, B = blocks[0]; c = g.load(0, A, B); g.tag += 1; tag = g.tag
        for pos, kw in ((X.CONT, dict(k=1)), (X.LAST, dict(k=1)), (X.FIRST, dict(k=ks[0], kt=KT))):      # no configuration yet
            assert not g.start(0, pos, 1, m, kw["k"], n, c, kt=kw.get("kt", 0), tag=tag)[1]
        g.refs(0, ra, rb)
        for k, kt in ((ks[0], 0), (ks[0], 1), (ks[0], 32769), (ks[0], 65535), (ks[0], ks[0]), (0, KT), (g.KMAX + 1, 4 * g.KMAX), (2 * g.KMAX + 1, 4 * g.KMAX)):      # declared total and block length
            assert not g.start(0, X.FIRST, 1, m, k, n, c, kt=kt, tag=tag)[1]
        assert not g.start(0, X.FIRST, 0, m, ks[0], n, c, kt=KT, tag=tag)[1] and not g.start(0, X.FIRST, 1, m + 1, ks[0], n, c, kt=KT, tag=tag)[1]      # without references; wrong shape
        assert not g.start(0, X.SINGLE, 1, m, 0, n, c)[1] and not g.start(0, X.SINGLE, 1, m, g.KMAX + 1, n, c)[1] and not g.start(0, X.SINGLE, 0, m, 1, n, c)[1]      # AM-3; S-5
        g.L += [f"G {X.COMMITTED} {ANY}", f"H {X.IDLE} {ANY}"]
        assert g.block(0, 0, blocks, ks, m, n, tag) == "OK"; g.L += [f"G {X.INUSE} {ANY}", f"H {X.LIVE} {ANY}"]
        A1, B1 = blocks[1]; c1 = g.load(0, A1, B1)
        for pos, uref, mm, k, nn, t in ((X.FIRST, 1, m, 1, n, tag), (X.SINGLE, 1, m, 1, n, tag), (X.SINGLE, 0, m, 1, n, tag), (X.CONT, 1, m, 1, n, tag + 50), (X.CONT, 1, m + 1, 1, n, tag), (X.CONT, 1, m, 1, n + 1, tag),
                                        (X.CONT, 0, m, 1, n, tag), (X.CONT, 1, m, 0, n, tag), (X.CONT, 1, m, g.KMAX + 1, n, tag), (X.CONT, 1, m, KT - ks[0], n, tag), (X.CONT, 1, m, min(g.KMAX, KT - ks[0] + 1), n, tag),
                                        (X.LAST, 1, m, ks[1], n, tag), (X.LAST, 1, m, min(g.KMAX, KT - ks[0] + 1), n, tag)):
            if pos == X.LAST and k == KT - ks[0]: continue          # (would be legal)
            assert not g.start(0, pos, uref, mm, k, nn, c1, kt=8 if pos == X.FIRST else 0, tag=t)[1], (pos, k)
        g.cf("W", 0, 0, 0, 100); g.cf("K", 0, m, n); g.cf("L", 0); g.L += [f"H {X.LIVE} {ANY}", "Y 0 0"]; g.hit("ack_refused")
        _, ok = g.start(0, X.CONT, 1, m, ks[1], n, c1, tag=tag); assert ok and g.launched(0, A1, B1) == "OK"
        A2, B2 = blocks[2]; c2 = g.load(0, A2, B2)
        assert not g.start(0, X.CONT, 1, m, ks[2], n, c2, tag=tag)[1] and not g.start(0, X.LAST, 1, m, ks[2] - 1, n, c2, tag=tag)[1] if ks[2] > 1 else True
        _, ok = g.start(0, X.LAST, 1, m, ks[2], n, c2, tag=tag); assert ok and g.launched(0, A2, B2) == "OK"; g.L.append(f"H {X.FINAL} {ANY}")
        g.done(0, tag, g.o.prod[0], product=True); g.L += [f"G {X.EMPTY} {ANY}", f"H {X.IDLE} {ANY}"]; g.product(0, 2, 2, [1, 1])      # every refusal left the product valid; the partition is reusable
    elif case in ("ext32768", "ext129", "ext130", "ext_mixed"):
        # rows 0 / 1: every term the largest positive / negative term (both signed extremes of the bound); other rows random. Operand residency: the block is loaded once.
        K = {"ext32768": 32768, "ext129": 129, "ext130": 130, "ext_mixed": a.get("K", 4096)}[case]; m, n = min(4, g.R), min(3, g.C); k = g.KMAX; nb = K // k; rest = K - nb * k; MX, MN = bf(0, 100, 0x7F), bf(1, 100, 0x7F)
        def mk(kk):
            A = [[MX] * kk, [MN] * kk] + [[bf(g.rng.randrange(2), g.rng.randrange(95, 101), g.rng.randrange(128)) for _ in range(kk)] for _ in range(m - 2)]; return A, [[MX] * n for _ in range(kk)]
        full = mk(k); tail = mk(rest) if rest else None; ks = [k] * nb + ([rest] if rest else []); ra, rb = [100] * m, [100] * n; g.refs(0, ra, rb); g.tag += 1; tag = g.tag
        c = g.load(0, *full); ct = g.load(0, *tail) if tail else None
        for i, kk in enumerate(ks):
            blk = full if kk == k else tail; pos = X.FIRST if i == 0 else X.LAST if i == len(ks) - 1 else X.CONT
            _, ok = g.start(0, pos, 1, m, kk, n, c if kk == k else ct, kt=K if i == 0 else 0, tag=tag); assert ok
            r, sl = g.o.launch(0, *blk); assert r == "OK"; g.slk.append(sl)
            if i in (0, len(ks) - 2): g.L.append(f"V 0 4"); g.L.append(f"H {X.LIVE} {ANY}")
        g.done(0, tag, g.o.prod[0], product=True); g.hit(f"KT_{K}"); g.observe_domain = True
    elif case == "unequal":
        for q in range(a["n"]):
            m, n = g.shape(); K = g.rng.randrange(2, a["K"] + 1); g.product(0, m, n, g.cuts(K), ["mid", "wide", "near"][q % 3], "mix")
    elif case == "ones":                                             # the shortest blocks: a product of KT blocks of one term each
        m, n = g.shape(); g.product(0, m, n, [1] * a["K"], "mid", 2)
    elif case == "kmax_blocks":                                      # every block of the largest legal length, back to back
        m, n = g.shape(); g.product(0, m, n, [g.KMAX] * a["nb"], "near", 0)


# ---------------------------------------------------------------- P-X: refusal, fault, held error, acknowledgment, abort, independent completion
def raise_ref(g, blocks, i, ra, rb, axis):
    """make block i exceed the references in one row (axis 0) or column: its launch check must fail"""
    A, B = blocks[i]
    if axis == 0: A[len(A) - 1][0] = bf(0, min(254, ra[len(A) - 1] + 1), 5)
    else: B[0][len(B[0]) - 1] = bf(1, min(254, rb[len(B[0]) - 1] + 1), 9)


def faulted(g, p, at, nb=3, axis=0, m=None, n=None):
    """a product of partition p whose block `at` fails its launch check. Leaves the partition in ERROR. -> tag"""
    mm, nn = g.shape(p); m, n = m or max(2, mm), n or max(2, nn); ks = [g.rng.randrange(1, g.KMAX + 1) for _ in range(nb)]; blocks, ra, rb = g.product_ops(m, n, ks, "mid", 1)
    ra, rb = [min(250, x) for x in ra], [min(250, x) for x in rb]; raise_ref(g, blocks, at, ra, rb, axis); g.refs(p, ra, rb); g.tag += 1; tag = g.tag
    for i in range(at + 1):
        assert g.block(p, i, blocks, ks, m, n, tag) == ("FAULT" if i == at else "OK")
    g.none.add(tag); g.hit(f"fault_at_{['first', 'cont', 'last'][0 if at == 0 else 2 if at == nb - 1 else 1]}"); return tag, m, n


def in_error(g, p):
    """every ordinary action is refused while the error is held; the mode cannot change; the state is observable"""
    q = [X.ERROR, ANY] if p == 0 else [ANY, X.ERROR]; e = [X.EMPTY, ANY] if p == 0 else [ANY, X.EMPTY]; g.L += [f"H {q[0]} {q[1]}", f"G {e[0]} {e[1]}"]
    for pos, uref in ((X.SINGLE, 0), (X.SINGLE, 1), (X.FIRST, 1), (X.CONT, 1), (X.LAST, 1)):
        assert not g.start(p, pos, uref, 1, 1, 1, 0, kt=2, tag=g.tag)[1]
    assert not g.cf("W", p, 0, 0, 100) and not g.cf("K", p, 1, 1) and not g.cf("L", p)
    if p == 0: g.L.append(f"Z {1 - g.o.mode} 0"); g.hit("mode_request_not_ready_in_error")
    g.L += ["D 50", f"H {q[0]} {q[1]}"]


def cleanup(g, p, how="ack"):
    if how == "ack": assert g.o.ack(p); g.L.append(f"Y {p} 1"); g.hit("ack_accepted")
    else: g.o.abort(p); g.L.append(f"X {p}"); g.hit("abort_in_error")
    g.L.append(f"V {p} 5"); g.o.gone(p); g.L.append(f"H {X.IDLE} {ANY}" if p == 0 else f"H {ANY} {X.IDLE}"); g.L.append(f"Y {p} 0")


def gen_px(p, g):
    a = p["args"]; case = a["case"]; r = g.rng
    if a.get("split"): g.to_split()
    pp = a.get("part", 0)
    if case.startswith("fault_") and case != "fault_single_ref":
        at = {"first": 0, "cont": 1, "last": 2}[case.split("_")[1]]; faulted(g, pp, at, axis=a.get("axis", 0)); in_error(g, pp); cleanup(g, pp, a.get("how", "ack")); g.product(pp, *g.shape(pp), g.cuts(3 * g.KMAX)); g.single(pp, *[g.shape(pp)[0], 2, g.shape(pp)[1]])
    elif case == "fault_single_ref":                                 # a standalone reference-using single job: the accepted Stage 3 behaviour, no held state
        m, n = max(2, g.shape()[0]), max(2, g.shape()[1]); k = r.randrange(1, g.KMAX + 1); A, B = g.ops(m, k, n); ma, mb = X.maxima([(A, B)]); ra = [min(250, x + 1) for x in ma]; rb = [min(250, x + 1) for x in mb]; A[0][0] = bf(0, ra[0] + 1, 3)
        c = g.load(0, A, B); g.refs(0, ra, rb); tag, ok = g.start(0, X.SINGLE, 1, m, k, n, c); assert ok and g.launched(0, A, B) == "FAULT"; g.none.add(tag)
        g.L += [f"G {X.EMPTY} {ANY}", f"H {X.IDLE} {ANY}", "Y 0 0"]; g.single(0, m, k, n); g.product(0, m, n, g.cuts(2 * g.KMAX)); g.hit("fault_single_no_held_state")
    elif case in ("abort_live", "abort_final", "abort_staged"):
        m, n = max(2, g.shape(pp)[0]), max(2, g.shape(pp)[1]); ks = [g.KMAX, g.KMAX, max(1, g.KMAX // 2)]; blocks, ra, rb = g.product_ops(m, n, ks); g.refs(pp, ra, rb); g.tag += 1; tag = g.tag; g.none.add(tag)
        if case == "abort_staged":                              # two earlier jobs hold both slots under backpressure, so the accepted FIRST stays staged; the abort drops all three
            g.o._empty(pp); g.L.append(f"L {pp} 1")
            if a.get("resident"):                                   # (amendment after px_abort_staged_8_c__r2: the staged product's operands are loaded FIRST into context 0 and the
                A, B = blocks[0]; c = g.load(pp, A, B, ctx=0)       # two earlier jobs share context 1 by residency, so no load waits for a context that a stalled stream still reads)
                As, Bs = g.ops(m, g.KMAX, n); cs = g.load(pp, As, Bs, ctx=1); g.L.append("P 100")
                for _ in range(2):
                    ts, ok = g.start(pp, X.SINGLE, 0, m, g.KMAX, n, cs); assert ok and g.launched(pp, As, Bs) == "OK"; g.none.add(ts)
                g.L.append("D 100"); g.refs(pp, ra, rb); _, ok = g.start(pp, X.FIRST, 1, m, ks[0], n, c, kt=sum(ks), tag=tag); assert ok
            else:
                g.L.append("P 100")
                for _ in range(2): g.single(pp, m, g.KMAX, n, wait=False); g.none.add(g.pending[1])
                g.L.append("D 100"); g.refs(pp, ra, rb); A, B = blocks[0]; c = g.load(pp, A, B); _, ok = g.start(pp, X.FIRST, 1, m, ks[0], n, c, kt=sum(ks), tag=tag); assert ok
            g.L += ["D 60", f"H {X.LIVE} {ANY}" if pp == 0 else f"H {ANY} {X.LIVE}"]
        else:
            if case == "abort_final": g.L.append("P 100")
            for i in range(3 if case == "abort_final" else 2): assert g.block(pp, i, blocks, ks, m, n, tag) == "OK"
            if case == "abort_final": g.L += ["D 300", f"H {X.FINAL} {ANY}" if pp == 0 else f"H {ANY} {X.FINAL}"]
        g.o.abort(pp); g.L += [f"X {pp}", f"H {X.IDLE} {ANY}" if pp == 0 else f"H {ANY} {X.IDLE}", f"G {X.EMPTY} {ANY}" if pp == 0 else f"G {ANY} {X.EMPTY}", f"Y {pp} 0", "P 0", "Q 0 3"]; g.o.gone(pp); g.hit(case)
        g.product(pp, m, n, g.cuts(2 * g.KMAX)); g.single(pp, m, 3, n, slack=2)
    elif case == "abort_then_start":                                 # the discarded product still runs out while the next product is configured and started
        m, n = max(2, g.shape()[0]), max(2, g.shape()[1]); ks = [g.KMAX, g.KMAX, g.KMAX]; blocks, ra, rb = g.product_ops(m, n, ks); g.refs(0, ra, rb); g.tag += 1; tag = g.tag; g.none.add(tag)
        for i in range(2): assert g.block(0, i, blocks, ks, m, n, tag) == "OK"
        g.o.abort(0); g.L.append("X 0")
        if a.get("wait"): g.L += ["Q 0 2", "Q 0 3"]                # DIAGNOSTIC variant (docs/271 amendment): the next product is configured only after the aborted work has gone
        g.o.gone(0); g.product(0, m, n, [g.KMAX, 1]); g.product(0, *g.shape(), g.cuts(g.KMAX + 2)); g.hit(case)
    elif case == "earlier_completion":                               # an earlier job that reached its drain completes while a later product faults and while the error is held
        m, n = max(2, g.shape(pp)[0]), max(2, g.shape(pp)[1]); g.L.append("P 100"); g.single(pp, m, g.KMAX, n, wait=False); p0, t0, pr0, _ = g.pending; g.L.append("D 200")
        faulted(g, pp, a.get("at", 0), m=m, n=n); in_error(g, pp); g.L.append("P 0"); g.done(p0, t0, pr0, uref=False); g.L.append(f"H {X.ERROR} {ANY}" if pp == 0 else f"H {ANY} {X.ERROR}")
        cleanup(g, pp); g.product(pp, m, n, g.cuts(2 * g.KMAX)); g.hit(case)
    elif case == "ack_states":                                       # an acknowledgment is accepted only while an error is held
        g.L += ["Y 0 0"]; m, n = g.shape(); ks = [1, g.KMAX, 1]; blocks, ra, rb = g.product_ops(m, n, ks); g.refs(0, ra, rb); g.L.append("Y 0 0"); g.tag += 1; tag = g.tag
        assert g.block(0, 0, blocks, ks, m, n, tag) == "OK"; g.L.append("Y 0 0"); assert g.block(0, 1, blocks, ks, m, n, tag) == "OK"; g.L.append("P 100"); assert g.block(0, 2, blocks, ks, m, n, tag) == "OK"
        g.L += ["D 100", f"H {X.FINAL} {ANY}", "Y 0 0", "P 0"]; g.done(0, tag, g.o.prod[0], product=True); g.L.append("Y 0 0"); g.hit("ack_refused")
    elif case == "refusal_no_effect_live":                           # refused starts and actions interleaved with the blocks of a product that must still complete exactly
        m, n = max(2, g.shape()[0]), max(2, g.shape()[1]); ks = g.cuts(4 * g.KMAX); blocks, ra, rb = g.product_ops(m, n, ks); g.refs(0, ra, rb); g.tag += 1; tag = g.tag
        for i in range(len(ks)):
            assert g.block(0, i, blocks, ks, m, n, tag) == "OK"
            if i < len(ks) - 1:
                assert not g.start(0, X.FIRST, 1, m, 1, n, 0, kt=5, tag=tag)[1] and not g.start(0, X.SINGLE, 0, m, 1, n, 0)[1] and not g.start(0, X.CONT, 1, m, 1, n, 0, tag=tag + 99)[1]
                assert not g.start(0, X.LAST, 1, m, g.KMAX if sum(ks[:i + 1]) + g.KMAX != sum(ks) else 1, n, 0, tag=tag)[1]
                g.cf("W", 0, 1, 0, 77); g.cf("L", 0)
        g.done(0, tag, g.o.prod[0], product=True)
    elif case == "mode":                                             # mode change: legal only when idle; empties the other partition's committed configuration; refused with the starter's own configuration
        g.to_split(); m, n = g.shape(1); A, B = g.ops(m, 2, n); ma, mb = X.maxima([(A, B)]); g.refs(1, ma, mb); g.L.append(f"G {X.EMPTY} {X.COMMITTED}")
        g.single(0, 1, 1, 1, mode=0); g.L.append(f"G {X.EMPTY} {X.EMPTY}"); g.hit("mode_change_empties_committed_other"); assert g.o.cfg == [X.EMPTY, X.EMPTY]
        A, B = g.ops(2, 2, 2); ma, mb = X.maxima([(A, B)]); c = g.load(0, A, B); g.refs(0, ma, mb)
        assert not g.start(0, X.SINGLE, 0, 2, 2, 2, c, mode=1)[1] and not g.start(0, X.SINGLE, 1, 2, 2, 2, c, mode=1)[1] and not g.start(0, X.FIRST, 1, 2, 1, 2, c, kt=3, mode=1)[1]
        g.L.append(f"G {X.COMMITTED} {ANY}"); g.hit("mode_change_refused_own_configuration"); tag, ok = g.start(0, X.SINGLE, 1, 2, 2, 2, c); assert ok and g.launched(0, A, B) == "OK"; g.done(0, tag, g.o.single); g.n_ref += 1
        ks = [g.KMAX, g.KMAX, 2]; blocks, ra, rb = g.product_ops(2, 2, ks); g.refs(0, ra, rb); g.tag += 1; tag = g.tag; assert g.block(0, 0, blocks, ks, 2, 2, tag) == "OK"
        g.L += ["Z 1 0", "V 0 4", "Z 1 0"]; g.hit("mode_request_not_ready_live"); assert g.block(0, 1, blocks, ks, 2, 2, tag) == "OK"; g.L.append("P 100"); assert g.block(0, 2, blocks, ks, 2, 2, tag) == "OK"
        g.L += ["D 80", f"H {X.FINAL} {ANY}", "Z 1 0", "P 0"]; g.hit("mode_request_not_ready_final"); g.done(0, tag, g.o.prod[0], product=True); g.to_split(); g.product(1, *g.shape(1), g.cuts(2 * g.KMAX))
    elif case == "cross":                                            # SPLIT: a fault, held error, acknowledgment or abort in one partition while the other runs a standalone job or a product
        q = 1 - pp; faulted(g, pp, a.get("at", 1)); g.product(q, *g.shape(q), g.cuts(2 * g.KMAX)); in_error(g, pp); g.single(q, *[g.shape(q)[0], 3, g.shape(q)[1]], slack="mix"); cleanup(g, pp, a.get("how", "ack")); g.product(pp, *g.shape(pp), g.cuts(g.KMAX + 3))
        g.product(q, *g.shape(q), [1, 1]); g.hit("cross_partition")


# ---------------------------------------------------------------- Stage 4.1 S41-LIFE / S41-MON: reference protection after abort (AM-31; docs/275, docs/276 section 2)
def gen_life(p, g):
    a = p["args"]; case = a["case"]; pp = a.get("part", 0)
    if a.get("split"): g.to_split()
    m, n = (g.H if pp == 1 or g.o.mode == 1 else g.R), g.C
    def try_cf(expect):                                             # every configuration action presented right after the abort: accepted only when the oracle says so
        assert g.cf("W", pp, 0, 0, 120) == expect and g.cf("L", pp) == expect
    if case in ("abort_live", "abort_final", "abort_then_start"):
        ks = [g.KMAX, g.KMAX, g.KMAX]; blocks, ra, rb = g.product_ops(m, n, ks); g.refs(pp, ra, rb); g.tag += 1; tag = g.tag; g.none.add(tag)
        other = None
        if a.get("split"):                                          # the other partition runs a product meanwhile: its configuration actions stay available (partition-local)
            q = 1 - pp; mq, nq = g.shape(q); other = dict(p=q, ks=[g.KMAX, 2], m=mq, n=nq); ob, ora, orb = g.product_ops(mq, nq, other["ks"]); other.update(blocks=ob); g.refs(q, ora, orb); g.tag += 1; other["tag"] = g.tag
            assert g.block(q, 0, ob, other["ks"], mq, nq, other["tag"]) == "OK"
        nb = 3 if case == "abort_final" else 2
        if case == "abort_final": g.L.append(f"P 100")
        for i in range(nb): assert g.block(pp, i, blocks, ks, m, n, tag) == "OK"
        if case == "abort_final": g.L += ["D 300", f"H {X.FINAL if pp == 0 else ANY} {X.FINAL if pp == 1 else ANY}"]
        g.o.abort(pp); g.L.append(f"X {pp}"); assert g.o.rpr[pp]; g.hit("rpr_set")
        try_cf(False); g.hit("cf_refused_while_slot_remains")
        if other: g.cf("W", other["p"], 1, 0, 120)                 # the other partition: decided by its OWN state (its configuration is IN USE by its product)
        if other: assert g.block(other["p"], 1, other["blocks"], other["ks"], other["m"], other["n"], other["tag"]) == "OK"; g.done(other["p"], other["tag"], g.o.prod[other["p"]], product=True); g.hit("other_partition_progress")
        g.L += ["P 0", f"Q {pp} 2"]; g.o.gone(pp); assert not g.o.rpr[pp]
        try_cf(True); g.hit("cf_accepted_after_slot_gone")
        g.product(pp, m, n, [g.KMAX, 1]); g.single(pp, max(1, m // 2), 3, n, slack=2)
    elif case == "abort_staged":                                    # a FIRST still staged: no slot, no protection needed: configuration actions accepted at once
        A, B = g.ops(m, g.KMAX, n); ma, mb = X.maxima([(A, B)]); c0 = g.load(pp, A, B, ctx=0); As, Bs = g.ops(m, g.KMAX, n); cs = g.load(pp, As, Bs, ctx=1); g.L.append("P 100")
        for _ in range(2):
            ts, ok = g.start(pp, X.SINGLE, 0, m, g.KMAX, n, cs); assert ok and g.launched(pp, As, Bs) == "OK"; g.none.add(ts)
        g.L.append("D 100"); g.refs(pp, ma, mb); g.tag += 1; tag = g.tag; _, ok = g.start(pp, X.FIRST, 1, m, g.KMAX, n, c0, kt=2 * g.KMAX, tag=tag); assert ok
        g.L += ["D 60"]; g.o.abort(pp); g.L.append(f"X {pp}"); assert not g.o.rpr[pp]; try_cf(True); g.hit("cf_accepted_no_slot")
        g.L += ["P 0", f"Q {pp} 3"]; g.o.gone(pp); g.product(pp, m, n, [g.KMAX, 2])
    elif case == "fault_ack_abort":                                 # a faulted product (slot exists), acknowledged, then aborted during its cleanup: ERROR until the slot has gone
        tag, m2, n2 = faulted(g, pp, 1, nb=3); assert g.o.ack(pp); g.L.append(f"Y {pp} 1"); g.o.abort(pp); g.L.append(f"X {pp}"); g.hit("ack_then_abort")
        try_cf(False); g.L += [f"V {pp} 5"]; g.o.gone(pp); try_cf(True); g.product(pp, m2, n2, g.cuts(2 * g.KMAX))



def gen_pn(p, g):
    a = p["args"]
    if a.get("bp"): g.L.append(f"P {a['bp']}")
    if a.get("split"): g.to_split()
    for q in range(a["n"]):
        pp = a.get("part", 0) if a.get("split") else 0; m, n = g.shape(pp); K = g.rng.randrange(2, a["K"] + 1) if not a.get("fixK") else a["K"]
        g.product(pp, m, n, g.cuts(K, a.get("nb")), a["kinds"][q % len(a["kinds"])], a["slacks"][q % len(a["slacks"])])


# ---------------------------------------------------------------- P-S: two simultaneously live products, one per partition
def gen_ps(p, g):
    a = p["args"]; case = a["case"]; r = g.rng; g.to_split()
    if a.get("bp"): g.L.append(f"P {a['bp']}")
    def setup(pp, nb=None, K=None, kind="mid"):
        m, n = max(2, g.shape(pp)[0]), max(2, g.shape(pp)[1]); ks = g.cuts(K or (r.randrange(4, 3 * g.KMAX + 1) if nb is None else r.randrange(nb, nb * g.KMAX + 1)), nb); assert nb is None or len(ks) == nb, (ks, nb); blocks, ra, rb = g.product_ops(m, n, ks, kind); g.refs(pp, ra, rb); g.tag += 1
        return dict(p=pp, m=m, n=n, ks=ks, blocks=blocks, tag=g.tag, i=0)
    def step(d):
        assert g.block(d["p"], d["i"], d["blocks"], d["ks"], d["m"], d["n"], d["tag"]) == "OK"; d["i"] += 1
    def left(d): return d["i"] < len(d["ks"])
    def fin(d): g.done(d["p"], d["tag"], g.o.prod[d["p"]], product=True); g.hit("dual_product_completed")
    live2 = lambda: g.L.append(f"H {X.LIVE} {X.LIVE}")
    if case in ("alternate", "random", "nested"):
        for rep in range(a.get("n", 2)):
            d = [setup(0, kind=["mid", "wide"][rep % 2]), setup(1, kind=["near", "special"][rep % 2])]
            if case == "nested":                                    # all blocks of one product inside one gap between two blocks of the other
                step(d[0]); step(d[1]); live2()
                while left(d[1]): step(d[1])
                while left(d[0]): step(d[0])
                fin(d[1]); fin(d[0])
            else:
                step(d[0]); step(d[1]); live2()
                while left(d[0]) or left(d[1]):
                    c = [x for x in d if left(x)]; step(min(c, key=lambda x: x["i"]) if case == "alternate" else r.choice(c))
                order = d if rep % 2 == 0 else d[::-1]
                # both have launched their LAST: both drain through the shared converter bank
                for x in order: fin(x)
    elif case == "simultaneous":                                     # both FIRST blocks presented in the same cycle; then both LAST blocks in the same cycle
        for rep in range(a.get("n", 2)):
            d = [setup(0, nb=2), setup(1, nb=2)]; cs = []
            for x in d: A, B = x["blocks"][0]; cs.append(g.load(x["p"], A, B))
            for x in d: assert g.o.start(x["p"], X.FIRST, 1, x["m"], x["ks"][0], x["n"], sum(x["ks"]), x["tag"])[0] == "ACCEPTED"
            g.L.append("M " + " ".join(f"{X.FIRST} 1 {x['m']} {x['ks'][0]} {x['n']} {c} {c} " + ("0 " if x["p"] else "") + f"{x['tag']} {sum(x['ks'])}" for x, c in zip(d, cs)))
            for x in d: g.L.append(f"V {x['p']} 4"); rr, sl = g.o.launch(x["p"], *x["blocks"][0]); assert rr == "OK"; g.slk.append(sl); x["i"] = 1
            live2(); cs = []
            for x in d: A, B = x["blocks"][1]; cs.append(g.load(x["p"], A, B))
            for x in d: assert g.o.start(x["p"], X.LAST, 1, x["m"], x["ks"][1], x["n"], 0, x["tag"])[0] == "ACCEPTED"
            g.L.append("M " + " ".join(f"{X.LAST} 1 {x['m']} {x['ks'][1]} {x['n']} {c} {c} " + ("0 " if x["p"] else "") + f"{x['tag']} 0" for x, c in zip(d, cs)))
            for x in d: g.L.append(f"V {x['p']} 4"); rr, sl = g.o.launch(x["p"], *x["blocks"][1]); assert rr == "OK"; g.slk.append(sl)
            for x in d: fin(x)
            g.hit("simultaneous_starts")
    elif case == "finalize_while_live":                              # one product finalizes and retires, and its partition is reused, while the other stays LIVE
        d0 = setup(0, nb=4, K=4 * g.KMAX); step(d0)
        for rep in range(2):
            d1 = setup(1, nb=2)
            while left(d1): step(d1)
            g.L.append(f"H {X.LIVE} {ANY}"); fin(d1); g.L.append(f"H {X.LIVE} {X.IDLE}"); step(d0)
        while left(d0): step(d0)
        fin(d0); g.hit(case)
    elif case in ("fault", "abort"):                                 # partition-local fault + held error + cleanup, or abort, of one product while the other is LIVE and then completes
        v = a.get("part", 0); q = 1 - v; dq = setup(q, nb=3, K=3 * g.KMAX); step(dq)
        if case == "fault":
            faulted(g, v, a.get("at", 1)); g.L.append(f"H {X.ERROR} {X.LIVE}" if v == 0 else f"H {X.LIVE} {X.ERROR}"); step(dq); in_error(g, v); cleanup(g, v, a.get("how", "ack"))
        else:
            dv = setup(v, nb=3, K=3 * g.KMAX); step(dv); step(dv); live2(); g.none.add(dv["tag"]); g.o.abort(v); g.L += [f"X {v}", f"H {X.IDLE} {X.LIVE}" if v == 0 else f"H {X.LIVE} {X.IDLE}"]; step(dq); g.L.append(f"Q {v} 2"); g.o.gone(v); g.hit("abort_one_of_two")
        dn = setup(v, nb=2)                                          # the cleaned partition is reused while the other product is still live
        while left(dn): step(dn)
        while left(dq): step(dq)
        fin(dn); fin(dq); g.hit(f"dual_{case}")
    elif case == "backpressure":                                     # output backpressure on one partition only, then on the other: values never change; whether the other partition
        for v in (0, 1):                                             # drains meanwhile depends on the shared converter bank's arbitration (the stated exception of P-1) and is recorded
            d = [setup(0, nb=2), setup(1, nb=2)]
            for x in d: step(x)
            g.L.append(f"O {int(v != 0)} {int(v != 1)}")              # the hold is in force BEFORE the LAST blocks are presented (run ps_backpressure_8_c applied it after them: the product had already drained)
            for x in d: step(x)
            g.L += ["D 400", f"H {X.FINAL if v == 0 else ANY} {X.FINAL if v == 1 else ANY}", "O 1 1"]; fin(d[1 - v]); fin(d[v])
        g.L.append("P 60"); d = [setup(0, nb=3, K=3 * g.KMAX), setup(1, nb=3, K=3 * g.KMAX)]
        for x in d + d + d: step(x)
        fin(d[0]); fin(d[1]); g.hit("output_backpressure_one_partition")
    elif case == "mode":                                             # no global mode change while either partition has a product that is live, finalizing or in error
        d = [setup(0, nb=2), setup(1, nb=2)]; step(d[1]); g.L += ["Z 0 0", "P 100"]; step(d[1]); g.L += ["D 60", f"H {ANY} {X.FINAL}", "Z 0 0", "P 0"]; fin(d[1]); assert g.o.clear(0); g.L.append("L 0 1")
        faulted(g, 1, 0); g.L += ["Z 0 0", f"H {ANY} {X.ERROR}"]; cleanup(g, 1); m, n = g.shape(1); A, B = g.ops(m, 2, n); ma, mb = X.maxima([(A, B)]); g.refs(1, ma, mb)
        g.single(0, 2, 2, 2, mode=0); assert g.o.cfg == [X.EMPTY, X.EMPTY]; g.L.append(f"G {X.EMPTY} {X.EMPTY}"); g.product(0, *g.shape(), g.cuts(g.KMAX + 1)); g.hit("dual_mode")


# ---------------------------------------------------------------- P-E: observation only (no pass criterion on the observed behaviour)
def gen_pe(p, g):
    a = p["args"]; case = a["case"]; g.observe = True
    if case in ("k_zero", "k_above_kmax"):                           # an illegal block length on the legacy path (not checked: named assumption N-1)
        A, B = g.ops(3, 5, 4); c = g.load(0, A, B); g.tag += 1; kk = 0 if case == "k_zero" else g.KMAX + 1; g.L += [f"N 0 0 0 3 {kk} 4 {c} {c} 0 0 {g.tag} 0 1", "D 2000"]
    else:                                                            # products of ordinary data that leave the validated converter domain: the tuple is compared, the result only recorded
        g.observe = False; g.observe_domain = True
        for q in range(a["n"]):
            m, n = g.shape(); g.product(0, m, n, g.cuts(a["K"], a["K"] // g.KMAX + 1), "near", 0)


GEN = {"S41-LIFE": gen_life, "P-L": gen_pl, "P-K": gen_pk, "P-X": gen_px, "P-N": gen_pn, "P-S": gen_ps, "P-E": gen_pe}


def generate(p):
    g = G(p["size"], p["config"], seed_of(p.get("seed_name") or p["name"])); g.observe_domain = False; GEN[p["group"]](p, g); return g


# ---------------------------------------------------------------- the check of a run's logs
def check(g, pfx):
    """-> (findings, summary). Every expected product / job: rows, order, last flag, the converter-input tuple of every element, and (inside the domain) the binary32 result"""
    f = []; rows = {}; tup = {}; ev = {k: [0, 0] for k in ("DONE", "LCFAIL", "ABTDONE", "STREFUSED")}; slk = []; nerr = 0; sb = X.Scoreboard()
    for l in open(pfx + ".log"):
        w = l.split()
        if not w: continue
        if w[0] == "ROW": rows.setdefault((int(w[2]), int(w[3])), []).append((int(w[1]), int(w[4]), int(w[5]), [int(x, 16) for x in w[6:]]))
        elif w[0] == "SLK": slk.append((int(w[3]), int(w[4])))
        elif w[0] == "ERROR": nerr += 1; f.append("bench: " + " ".join(w[1:])[:160])
        elif w[0] in ev: ev[w[0]][int(w[2])] += 1
    for l in open(pfx + ".tup"):
        w = l.split(); tup[(int(w[1]), int(w[2]), int(w[3]), int(w[4]))] = [tuple(int(x) for x in e.split(":")) for e in w[5:]]
    for tag, e in g.exp.items():
        got = rows.get((e["p"], tag))
        if got is None: f.append(f"tag {tag}: no row, {e['m']} expected"); continue
        if [r[1] for r in got] != list(range(e["m"])) or [r[2] for r in got] != [0] * (e["m"] - 1) + [1]: f.append(f"tag {tag}: row order or last flag {[(r[1], r[2]) for r in got][:6]}"); continue
        obs = {}
        for cyc, i, _, words in got:
            t = tup.get((cyc, e["p"], tag, i))
            if t is None: f.append(f"tag {tag}: no tuple line for row {i}"); break
            for j in range(e["n"]): obs[(i, j)] = (t[j][0], (bool(t[j][1] & 4), bool(t[j][1] & 2), bool(t[j][1] & 1)), t[j][2], words[j])
            if any(words[e["n"]:]): f.append(f"tag {tag}: a column beyond n is not zero in row {i}")
        if len(obs) == e["m"] * e["n"] and not sb.product(tag, e["t"], obs):
            k, bad = sb.mismatch[-1]; f.append(f"tag {tag}: element {k[1] if isinstance(k, tuple) else k} differs from the checker in {[b[0] for b in bad]}: expected {bad[0][1]}, observed {bad[0][2]}")
    for tag in g.none:
        for p in (0, 1):
            if (p, tag) in rows: f.append(f"tag {tag}: {len(rows[(p, tag)])} rows of work that must produce none")
    extra = {k for k in rows if k[1] not in g.exp and k[1] not in g.none}
    if extra and not g.observe: f.append(f"rows with unexpected (partition, tag) {sorted(extra)[:5]}")
    if not g.observe:
        if ev["DONE"] != g.n_done: f.append(f"completions {ev['DONE']} differ from the expected {g.n_done}")
        if ev["LCFAIL"] != g.n_lcf: f.append(f"failed launch checks {ev['LCFAIL']} differ from the expected {g.n_lcf}")
        if sorted(slk) != sorted(g.slk): f.append(f"slack reports ({len(slk)}) differ from the checker's ({len(g.slk)})")
    v = sb.verdict()
    return f, dict(expected=len(g.exp), expected_none=len(g.none), rows=sum(len(x) for x in rows.values()), events=ev, slack_reports=len(slk), validated_conversion=v["validated"], observed_only_conversion=v["observed_only"],
                   tuple_mismatches=v["mismatches"], bench_errors=nerr, coverage=dict(sorted(g.cov.items())))
