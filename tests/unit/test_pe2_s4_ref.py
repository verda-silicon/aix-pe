"""Validation of the Stage 4 verification-only tuple checker tools/pe2_s4_ref.py: acceptance requirements CK-1 to CK-10 of docs/269 section 3.2. Pure Python; no design tool runs.
Expected values are literals derived by hand from the clauses (S4C A-3, A-4, A-8, R-5), not computed by the code under test. The pinned model is imported READ-ONLY for CK-7 / CK-10."""
import os, random, sys
import numpy as np
import pytest
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path[:0] = [os.path.join(ROOT, "tools"), ROOT]
import pe2_s4_ref as X  # noqa: E402
from model.pe2 import numerics_n2 as N2, numerics_p41 as N1  # noqa: E402

bf = lambda s, e, fr: (s << 15) | (e << 7) | fr
MAXP, MAXN = bf(0, 100, 0x7F), bf(1, 100, 0x7F)                      # significand 255, exponent 100
ONE = lambda a, b, ra, rb: X.evaluate([([[a]], [[b]])], [ra], [rb]).acc[0][0]

def test_ck1_terms_by_hand():
    assert ONE(MAXP, MAXP, 100, 100) == 1090938470400 == 65025 * 2 ** 24          # one maximal term, deficit 0
    assert ONE(MAXP, MAXN, 100, 100) == -1090938470400                            # sign of the product
    assert ONE(MAXP, MAXP, 101, 100) == 545469235200                              # deficit 1
    assert ONE(MAXP, MAXP, 112, 112) == 65025                                     # deficit S = 24: placed at bit 0
    assert ONE(MAXP, MAXP, 113, 112) == 32512 and ONE(MAXN, MAXP, 113, 112) == -32512      # deficit 25: 65025 >> 1, truncated toward zero on the magnitude, then the sign
    assert ONE(MAXP, MAXP, 120, 119) == 1 and ONE(MAXN, MAXP, 120, 119) == -1    # deficit 39: 65025 >> 15 = 1
    assert ONE(MAXP, MAXP, 120, 120) == 0 and ONE(MAXP, MAXP, 254, 254) == 0     # deficit 40 and far larger: nothing left
    assert ONE(bf(0, 0, 0x40), bf(0, 10, 0), 1, 10) == 137438953472 == (64 * 128) << 24      # subnormal: no hidden bit, effective exponent 1
    assert ONE(0x0000, MAXP, 1, 100) == 0 and ONE(0x8000, MAXP, 1, 100) == 0     # zeros
    p = X.evaluate([([[MAXP, MAXN]], [[MAXP], [MAXP]])], [100], [100]); t = p.tuples()[(0, 0)]
    assert t["acc"] == 0 and t["f32"] == 0x00000000 and t["scale"] == 100 + 100 - 268 - 24         # exact cancellation -> +0
    with pytest.raises(ValueError): X.term(MAXP, MAXP, 99, 100)                  # an underestimated reference is never evaluated

def test_ck2_bound_and_converter_domain():
    blk = lambda sgn, k: ([[bf(sgn, 100, 0x7F)] * k], [[MAXP]] * k)
    for sgn, want in ((0, 35747871798067200), (1, -35747871798067200)):
        p = X.evaluate([blk(sgn, 128)] * 256, [100], [100]); assert p.kc == 32768 and p.acc[0][0] == want and abs(want) == 2 ** 55 - 511 * 2 ** 39 and not p.tuples()[(0, 0)]["in_domain"]
    a129 = X.evaluate([blk(0, 128), blk(0, 1)], [100], [100]).tuples()[(0, 0)]; assert a129["acc"] == 140731062681600 <= 2 ** 47 - 1 and a129["in_domain"] and a129["f32"] is not None
    a130 = X.evaluate([blk(0, 128), blk(0, 2)], [100], [100]).tuples()[(0, 0)]; assert a130["acc"] == 141822001152000 > 2 ** 47 - 1 and not a130["in_domain"] and a130["f32"] is None
    p = X.Product(1, 1, [100], [100], w=40)                                       # the partial-sum range check is exercised on a narrow window
    with pytest.raises(OverflowError): p.add(*blk(0, 1))

def test_ck3_flags():
    NAN, PI, NI, Z, SUB = 0x7FC1, 0x7F80, 0xFF80, 0x0000, 0x0001
    f = lambda blocks: X.evaluate(blocks, *X.maxima(blocks)).tuples()[(0, 0)]
    assert f([([[NAN]], [[MAXP]])])["f32"] == 0x7FC00000 and f([([[PI]], [[Z]])])["f32"] == 0x7FC00000 and f([([[Z]], [[NI]])])["f32"] == 0x7FC00000
    assert f([([[PI]], [[MAXP]])])["f32"] == 0x7F800000 and f([([[PI]], [[MAXN]])])["f32"] == 0xFF800000 and f([([[NI]], [[MAXN]])])["f32"] == 0x7F800000
    assert f([([[PI]], [[MAXP]]), ([[NI]], [[MAXP]])])["f32"] == 0x7FC00000      # opposite infinities in different blocks: sticky over the whole product
    t = f([([[PI]], [[MAXP]]), ([[MAXP]], [[MAXP]])]); assert t["flags"] == (False, True, False) and t["f32"] == 0x7F800000 and t["acc"] == 1090938470400
    assert f([([[PI]], [[SUB]])])["flags"] == (False, True, False)               # a subnormal is not a zero

def test_ck4_conversion_by_hand():
    c = X.to_f32
    assert c(1, 0) == 0x3F800000 and c(3, -1) == 0x3FC00000 and c(-3, -1) == 0xBFC00000 and c(0, 50) == 0
    assert c(2 ** 24 + 1, 0) == 0x4B800000 and c(2 ** 24 + 3, 0) == 0x4B800002 and c(2 ** 24 + 2, 0) == 0x4B800001      # ties to even, both directions; an exact value
    assert c(1, -149) == 0x00000001 and c(3, -150) == 0x00000002 and c(5, -151) == 0x00000001       # gradual underflow: 1.5 units ties to 2; 1.25 units rounds to 1
    assert c(1, -150) == 0x00000000 and c(-1, -150) == 0x80000000                 # a non-zero value that converts to zero keeps its sign
    assert c(2 ** 24 - 1, -150) == 0x00800000 and c(2 ** 24 - 1, -173) == 0x00000001      # 8388607.5 units of 2^-149: a tie that rounds up into the smallest normal number; and just under one unit
    assert c(2 ** 24 - 1, 104) == 0x7F7FFFFF and c(1, 128) == 0x7F800000 and c(-1, 128) == 0xFF800000 and c(2 ** 25 - 1, 103) == 0x7F800000      # largest finite; overflow
    assert X.convert(5, (True, False, False), 0) == 0x7FC00000 and X.convert(5, (False, True, True), 0) == 0x7FC00000 and X.convert(5, (False, False, True), 0) == 0xFF800000

def rnd_ops(rng, m, k, n, lo=110, hi=150):
    g = lambda: (rng.randrange(2) << 15) | (rng.randrange(lo, hi) << 7) | rng.randrange(128)
    return [[g() for _ in range(k)] for _ in range(m)], [[g() for _ in range(n)] for _ in range(k)]

def split(A, B, cuts):
    out = []; lo = 0
    for hi in cuts: out.append(([r[lo:hi] for r in A], B[lo:hi])); lo = hi
    return out

def test_ck5_block_division_independence():
    rng = random.Random(5); A, B = rnd_ops(rng, 3, 40, 4, 1, 255); whole = split(A, B, [40]); ra, rb = X.maxima(whole); ref = X.evaluate(whole, ra, rb).tuples()
    for cuts in ([1, 40], [39, 40], [7, 8, 30, 40], list(range(1, 41)), [20, 40]):
        assert X.evaluate(split(A, B, cuts), ra, rb).tuples() == ref

def test_ck6_lifecycle_dispositions():
    o = X.Oracle(8, 8, kmax=16); st = lambda *a, **k: o.start(*a, **k)[0]
    def cfg(p, m, n, v=120):
        for i in range(m): assert o.write(p, 0, i, v)
        for j in range(n): assert o.write(p, 1, j, v)
        assert o.commit(p, m, n)
    lowA = [[bf(0, 110, 1)] * 4] * 2; lowB = [[bf(0, 110, 1)] * 2] * 4; hiA = [[bf(0, 130, 1)] * 4] * 2
    assert st(0, X.FIRST, 1, 2, 4, 2, kt=8) == "REFUSED" and not o.write(0, 0, 0, 0) and not o.write(0, 0, 0, 255) and not o.write(1, 0, 0, 9)      # no configuration; value domain; partition 1 absent in FULL
    cfg(0, 2, 2); assert not o.write(0, 0, 0, 5) and not o.commit(0, 2, 2)
    for bad in (dict(k=0, kt=8), dict(k=17, kt=40), dict(k=4, kt=1), dict(k=4, kt=4), dict(k=4, kt=32769)): assert st(0, X.FIRST, 1, 2, bad["k"], 2, kt=bad["kt"]) == "REFUSED"
    assert st(0, X.CONT, 1, 2, 4, 2) == "REFUSED" and st(0, X.SINGLE, 0, 2, 4, 2) == "REFUSED" and st(0, X.FIRST, 1, 3, 4, 2, kt=8) == "REFUSED" and st(0, X.FIRST, 0, 2, 4, 2, kt=8) == "REFUSED" and o.cfg[0] == X.COMMITTED
    assert st(0, X.SINGLE, 1, 2, 17, 2) == "REFUSED" and st(0, X.SINGLE, 1, 2, 0, 2) == "REFUSED"       # AM-3: reference-enabled single job, illegal block length
    assert st(0, X.FIRST, 1, 2, 4, 2, kt=10, tag=7) == "ACCEPTED" and o.ps[0] == X.LIVE and o.ka[0] == 4 and o.cfg[0] == X.INUSE and not o.write(0, 0, 0, 5) and not o.clear(0)
    assert o.start(0, X.CONT, 1, 2, 2, 2, tag=7)[0] == "NOTREADY" and o.launch(0, lowA, lowB)[0] == "OK"
    for a, kw in (((X.FIRST, 1, 2, 4, 2), dict(kt=8)), ((X.SINGLE, 1, 2, 4, 2), {}), ((X.CONT, 1, 2, 4, 2), dict(tag=8)), ((X.CONT, 1, 1, 4, 2), dict(tag=7)), ((X.CONT, 1, 2, 6, 2), dict(tag=7)), ((X.CONT, 1, 2, 7, 2), dict(tag=7)),
                  ((X.LAST, 1, 2, 5, 2), dict(tag=7)), ((X.LAST, 1, 2, 7, 2), dict(tag=7)), ((X.CONT, 0, 2, 2, 2), dict(tag=7)), ((X.CONT, 1, 2, 17, 2), dict(tag=7))):
        assert st(0, *a, **kw) == "REFUSED" and o.ka[0] == 4 and o.ps[0] == X.LIVE     # a refusal changes nothing (K-10)
    assert o.start(0, X.SINGLE, 0, 2, 4, 2, mode_req=1)[0] == "NOTREADY"                # a mode request while a product is live
    assert st(0, X.CONT, 1, 2, 2, 2, tag=7) == "ACCEPTED" and o.ka[0] == 6 and o.launch(0, [r[:2] for r in hiA], lowB[:2])[0] == "FAULT"      # continuation block above the references
    assert o.ps[0] == X.ERROR and o.cfg[0] == X.EMPTY and o.ka[0] == 6 and o.prod[0].kc == 4      # accepted, never accumulated (K-7)
    assert st(0, X.LAST, 1, 2, 4, 2, tag=7) == "REFUSED" and st(0, X.SINGLE, 0, 2, 4, 2) == "REFUSED" and not o.write(0, 0, 0, 5) and not o.clear(0) and not o.commit(0, 2, 2)
    assert o.start(0, X.SINGLE, 0, 2, 4, 2, mode_req=1)[0] == "NOTREADY" and o.ack(0) and o.ps[0] == X.ERROR
    o.gone(0); assert o.ps[0] == X.IDLE and not o.ack(0) and o.write(0, 0, 0, 5) and o.clear(0)
    cfg(0, 2, 2); assert st(0, X.FIRST, 1, 2, 4, 2, kt=6, tag=1) == "ACCEPTED" and o.launch(0, hiA, lowB)[0] == "FAULT" and o.ps[0] == X.ERROR      # fault on FIRST
    o.abort(0); assert o.ps[0] == X.ERROR; o.gone(0); assert o.ps[0] == X.IDLE
    cfg(0, 2, 2); assert st(0, X.FIRST, 1, 2, 4, 2, kt=6, tag=1) == "ACCEPTED" and o.launch(0, lowA, lowB)[0] == "OK" and st(0, X.LAST, 1, 2, 2, 2, tag=1) == "ACCEPTED"
    assert o.launch(0, [r[:2] for r in hiA], lowB[:2])[0] == "FAULT" and o.ps[0] == X.ERROR      # fault on LAST: no finalization
    o.abort(0); o.gone(0); cfg(0, 2, 2); assert st(0, X.FIRST, 1, 2, 4, 2, kt=6, tag=1) == "ACCEPTED"; o.abort(0); assert o.ps[0] == X.IDLE and o.cfg[0] == X.EMPTY      # abort of a LIVE product: no error
    o.gone(0); cfg(0, 2, 2); assert st(0, X.FIRST, 1, 2, 4, 2, kt=6, tag=2) == "ACCEPTED" and o.launch(0, lowA, lowB)[0] == "OK" and st(0, X.LAST, 1, 2, 2, 2, tag=2) == "ACCEPTED"
    assert o.launch(0, [r[:2] for r in lowA], lowB[:2])[0] == "OK" and o.ps[0] == X.FINAL; o.retire(0, product=True); assert o.ps[0] == X.IDLE and o.cfg[0] == X.EMPTY
    # mode: a legal idle change empties the OTHER partition's committed configuration; the starter's own configuration must be EMPTY; partition 1 never requests FULL
    assert st(0, X.SINGLE, 0, 2, 4, 2, mode_req=1) == "ACCEPTED" and o.mode == 1; o.launch(0, lowA, lowB); o.retire(0, uref=False)
    cfg(1, 2, 2); cfg(0, 2, 2); assert st(0, X.SINGLE, 0, 2, 4, 2, mode_req=0) == "REFUSED" and o.mode == 1 and o.cfg == [X.COMMITTED, X.COMMITTED]
    assert st(0, X.SINGLE, 1, 2, 4, 2, mode_req=0) == "REFUSED" and o.start(1, X.SINGLE, 0, 2, 4, 2, mode_req=0)[0] == "NOTREADY"
    assert o.clear(0) and st(0, X.SINGLE, 0, 2, 4, 2, mode_req=0) == "ACCEPTED" and o.mode == 0 and o.cfg == [X.EMPTY, X.EMPTY]

def n2(A, B, cuts, ra, rb, kmax=128):
    a = np.array(A, np.uint16); b = np.array(B, np.uint16); m, n = a.shape[0], b.shape[1]; da = N1.decode(a); out = {}; lo = 0; blocks = []
    for hi in cuts: blocks.append((lo, hi)); lo = hi
    for j in range(n):
        r = N2.product_b(da, N1.decode(np.tile(b[:, j], (m, 1))), blocks, np.array(ra), int(rb[j]), W=56, S=24, kmax=kmax); assert r["outcome"] == N2.OK
        for i in range(m): out[(i, j)] = r["result"][i]
    return out

def test_ck7_cross_check_against_the_pinned_reference_function():
    rng = random.Random(7); compared = 0
    for case in range(60):
        m, n, k = rng.randrange(1, 5), rng.randrange(1, 5), rng.randrange(2, 60); lo, hi = ((110, 150), (1, 255), (2, 40), (200, 255))[case % 4]; A, B = rnd_ops(rng, m, k, n, lo, hi)
        if case % 5 == 0:
            for _ in range(3): A[rng.randrange(m)][rng.randrange(k)] = rng.choice([0x0000, 0x8000, 0x0001, 0x007F, 0x7F80, 0xFF80, 0x7FC0, 0x0080])
        cuts = sorted(set(rng.sample(range(1, k), min(k - 1, rng.randrange(1, 4)))) | {k}); blocks = split(A, B, cuts); ra, rb = X.maxima(blocks)
        if case % 3 == 0: ra = [min(254, x + rng.randrange(0, 6)) for x in ra]; rb = [min(254, x + rng.randrange(0, 6)) for x in rb]      # slack
        t = X.evaluate(blocks, ra, rb).tuples(); ref = n2(A, B, cuts, ra, rb)
        for ij, e in t.items():
            assert e["in_domain"] and e["f32"] == ref[ij], (case, ij, e, ref[ij]); compared += 1
    assert compared > 300

def test_ck8_negative_controls_of_the_comparison():
    rng = random.Random(8); A, B = rnd_ops(rng, 3, 12, 3); blocks = split(A, B, [5, 12]); ra, rb = X.maxima(blocks); exp = X.evaluate(blocks, ra, rb).tuples()
    obs = {ij: (e["acc"], e["flags"], e["scale"], e["f32"]) for ij, e in exp.items()}; sb = X.Scoreboard(); assert sb.product("p", exp, obs) and sb.verdict()["ok"]
    def differs(blocks2, ra2=ra, rb2=rb):
        e2 = X.evaluate(blocks2, ra2, rb2).tuples(); s = X.Scoreboard(); return not s.product("p", e2, obs) and not s.verdict()["ok"]
    A2 = [r[:] for r in A]; A2[1][3] ^= 0x0001; assert differs(split(A2, B, [5, 12]))                         # one term changed
    assert differs(blocks, [ra[0] + 1] + ra[1:]) and differs(blocks, ra, [rb[0] + 1] + rb[1:])                # one reference off by one (accumulator and scale)
    assert differs(blocks[:1]) and differs(blocks + blocks[1:])                                               # a block dropped; a block duplicated
    assert differs(split([A[1], A[0], A[2]], B, [5, 12]), [ra[1], ra[0], ra[2]])                              # two rows swapped
    A3, B3 = rnd_ops(rng, 3, 12, 3); assert differs(split(A3, B3, [5, 12]), *X.maxima(split(A3, B3, [5, 12])))      # the other partition's product substituted
    for mut in (lambda o: (o[0], (True, o[1][1], o[1][2]), o[2], o[3]), lambda o: (o[0], o[1], o[2] + 1, o[3]), lambda o: (o[0] + 1, o[1], o[2], o[3]), lambda o: (o[0], o[1], o[2], o[3] ^ 1)):
        o2 = dict(obs); o2[(2, 1)] = mut(obs[(2, 1)]); s = X.Scoreboard(); assert not s.product("p", exp, o2) and s.verdict()["mismatches"] == 1      # a flag, the scale, the accumulator, the result
    o2 = dict(obs); del o2[(0, 0)]; s = X.Scoreboard(); assert not s.product("p", exp, o2)                     # a missing element

def test_ck9_two_tallies_never_merged():
    blk = lambda k: ([[MAXP] * k, [bf(0, 100, 0)] * k], [[MAXP]] * k)      # row 1: 128 x 255 x 256 terms = 8,355,840 x 2^24 < 2^47; row 0: 65,025 x 256 above it
    p = X.evaluate([blk(128), blk(128)], [100, 100], [100]); t = p.tuples()
    assert not t[(0, 0)]["in_domain"] and t[(1, 0)]["in_domain"]; sb = X.Scoreboard()
    obs = {ij: (e["acc"], e["flags"], e["scale"], 0xDEADBEEF if not e["in_domain"] else e["f32"]) for ij, e in t.items()}
    assert sb.product("p", t, obs) and sb.verdict() == dict(ok=True, validated=1, observed_only=1, mismatches=0) and sb.records[0][2] == 0xDEADBEEF       # the out-of-domain result is recorded, not judged
    obs[(0, 0)] = (obs[(0, 0)][0] + 1,) + obs[(0, 0)][1:]; sb = X.Scoreboard(); assert not sb.product("p", t, obs) and sb.validated == 1      # its TUPLE is still compared

def test_ck10_special_operands_in_the_accumulator_and_decode_cross_check():
    PI, NAN = 0x7F80, 0x7FFF
    p = X.evaluate([([[PI, MAXP, NAN]], [[MAXP], [MAXP], [MAXP]])], [100], [100]); assert p.acc[0][0] == 1090938470400 and p.flg[0][0] == (True, True, False)      # NaN and infinity add nothing
    assert X.decode(PI) == (0, 0, 1, False, True, False) and X.decode(NAN) == (0, 0, 1, True, False, False) and X.decode(0x8000) == (1, 0, 1, False, False, True) and X.decode(0x0001) == (0, 1, 1, False, False, False)
    u = np.arange(65536); s, sig, e, nan, inf = N1.decode(u)                      # read-only cross-check of the whole operand format against the pinned decode
    for x in range(0, 65536, 7): assert X.decode(x)[:5] == (int(s[x]), int(sig[x]), int(e[x]), bool(nan[x]), bool(inf[x]))
