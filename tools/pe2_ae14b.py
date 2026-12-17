#!/usr/bin/env python3
"""AE-14 corrections (docs/170 item 4, docs/173): directed regression and compatibility of the corrected aix-pe software model pe2-n2.0 (model/pe2/numerics_n2.py).
SOFTWARE ONLY. No model download, no activation capture, no full R1 rerun, no numerical exploration. The original R1 and AE-14 evidence is not touched.

    python3 tools/pe2_ae14b.py dev                 one development configuration on random tensors (counted)
    python3 tools/pe2_ae14b.py reg [name ...]      the directed regression configurations (each once)
    python3 tools/pe2_ae14b.py compat [site ...]   compatibility on EXISTING R1 operands at the two preregistered sites, against the STORED R1 results (each once)

Ledger results/pe2_ae14b/ledger.jsonl; budget 24 configuration executions in all (16 regression + 1 oracle + 2 compatibility + 1 development planned; 4 contingency).
Compared sides: pe2-n2.0; the pinned aix-arch reference 2.0 (the extracted copy of docs/165, product-level entry points `gemm_arch_a`, `gemm_arch_b`); the independent oracle
of R1 (tools/pe2_rt.py). Semantic outcomes are compared by NAME; no hardware encoding is involved."""
import hashlib, json, os, sys, time

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [ROOT, os.path.dirname(__file__)]
import pe2_ae14 as A1

RES = os.path.join(ROOT, "results", "pe2_ae14b"); LIMIT = 24; RTB = A1.RTB; RT = A1.RT
SITES = ("L35_down_proj", "L0_q_proj")
VAR = (("B56", 56, 24, 0), ("B56s", 56, 24, 1), ("B64", 64, 32, 0), ("B64s", 64, 32, 1))
STATUS = {"OK": "OK", "INVALID_REF_MISSING": "INVALID_REF_MISSING", "INVALID_REF_FORMAT": "INVALID_REF_FORMAT", "INVALID_REF_UNDERESTIMATE": "INVALID_REF_UNDERESTIMATE", "INVALID_K_EXTENT": "INVALID_K_EXTENT"}


def ledger():
    p = os.path.join(RES, "ledger.jsonl"); return [json.loads(l) for l in open(p)] if os.path.exists(p) else []


def plan(kind, name, **kw):
    L = ledger(); pl = [e for e in L if e["event"] == "planned"]
    if any(e["name"] == name for e in pl):
        sys.exit(f"{name}: already executed")
    if len(pl) >= LIMIT:
        sys.exit("budget of 24 configuration executions exhausted")
    os.makedirs(RES, exist_ok=True); e = dict(event="planned", id=len(L), kind=kind, name=name, time=time.strftime("%Y-%m-%dT%H:%M:%S"), **kw)
    open(os.path.join(RES, "ledger.jsonl"), "a").write(json.dumps(e, sort_keys=True) + "\n"); return e["id"]


def result(pid, name, kind, **kw):
    open(os.path.join(RES, "ledger.jsonl"), "a").write(json.dumps(dict(event="result", id=pid, kind=kind, name=name, time=time.strftime("%Y-%m-%dT%H:%M:%S"), **kw), sort_keys=True) + "\n")


def models():
    import model.pe2.numerics_n2 as N2, model.pe2.numerics_p41 as N1
    assert N2.VERSION == "pe2-n2.0" and N1.VERSION == "pe2-n1.0"
    return N2, N1


def ref_status(NR, st):
    return {NR.Status.OK: "OK", NR.Status.INVALID_REF_MISSING: "INVALID_REF_MISSING", NR.Status.INVALID_REF_FORMAT: "INVALID_REF_FORMAT", NR.Status.INVALID_REF_UNDERESTIMATE: "INVALID_REF_UNDERESTIMATE",
            NR.Status.INVALID_K_EXTENT: "INVALID_K_EXTENT"}[st]


def compare(NR, NM, w, v, tag, blocks=None, slack=(0, 1), ref_override=None, sizes=128, order=None, check_oracle=True):
    """rows w (n, K) against each vector of v: pe2-n2.0 against the reference at PRODUCT level (n rows x 1 column), A and the four B variants; outcome names and results; BF16; oracles.
    ref_override: function(ra, rb) -> (ra', rb') or None for 'no references'. -> counts, discrepancies"""
    import pe2_rt as R
    N2, N1 = models(); c = dict(products=0, outcomes_equal=0, ok_products=0, invalid_products=0, elements=0, eq32=0, eq16=0, oracle=0, oracle_eq=0, n2_gives_a_result_where_reference_has_none=0); D = []
    n, K = w.shape; A = [[int(x) for x in r] for r in w]; rng_blocks = NR.partition_blocks(K, sizes); exe = [rng_blocks[i] for i in (order if order is not None else range(len(rng_blocks)))]; dw = N1.decode(w)
    def cmp(label, mine, ref_ok, ref_stat, ref_res):
        c["products"] += 1; same = mine["outcome"] == ref_stat; c["outcomes_equal"] += int(same)
        if mine["result"] is not None and not ref_ok:
            c["n2_gives_a_result_where_reference_has_none"] += 1
        if not same:
            D.append(dict(case=tag, variant=label, reference=ref_stat, n2=mine["outcome"])); return
        if not ref_ok:
            c["invalid_products"] += 1; assert mine["result"] is None; return
        c["ok_products"] += 1
        for i in range(n):
            r, m_ = int(ref_res[i]), int(mine["result"][i]); c["elements"] += 1; e32 = r == m_; e16 = A1.ref_bf16(NM, r) == R.Oracle.f32_to_bf16(m_); c["eq32"] += int(e32); c["eq16"] += int(e16)
            if not (e32 and e16) and len(D) < 60:
                D.append(dict(case=tag, variant=label, row=i, reference=f"{r:08x}", n2=f"{m_:08x}"))
    for vi in range(v.shape[0]):
        b = [int(x) for x in v[vi]]; Bm = [[x] for x in b]; dv = N1.decode(np.broadcast_to(v[vi], w.shape)); ra, rb = N1.maxima(dw), N1.maxima(dv)
        # architecture A (the reference's A takes one uniform block length in k order)
        if order is None and isinstance(sizes, int):
            mine = N2.arch_a(dw, dv, exe)
            try:
                ga = NR.gemm_arch_a(A, Bm, sizes); cmp("A", mine, True, "OK", [row[0] for row in ga])
            except ValueError:
                cmp("A", mine, False, "INVALID_K_EXTENT", None)
        for label, W, S, sl in VAR:
            if sl not in slack:
                continue
            p = NR.B_DEFAULT if W == 56 else NR.B_RESERVE; xa, xb = ra + sl, rb + sl
            if ref_override is not None:
                o = ref_override(ra, rb, sl)
                xa, xb = (None, None) if o is None else o
            mine = N2.product_b(dw, dv, exe, xa, xb, W=W, S=S)
            rep = NR.gemm_arch_b(A, Bm, None if xa is None else [int(x) for x in xa], None if xb is None else [int(xb[0])], blocks=sizes, order=order, params=p)
            cmp(label, mine, rep.ok, ref_status(NR, rep.status), None if not rep.ok else [row[0] for row in rep.result])
        if check_oracle:
            orc = R.Oracle.dot(w, v[vi])
            for i, (N, E, s) in enumerate(orc):
                c["oracle"] += 1; o1 = R.SPECIAL32[s] if s else R.Oracle.f32(N, E); c["oracle_eq"] += int(o1 == NR.oracle_dot(A[i], b))
    return c, D


def regression():
    """name -> function(NR, NM, rng) -> (counts, discrepancies, note). R01 .. R16 use the operand constructions of the AE-14 families E01 .. E16 (docs/165 section 3), same seeds."""
    FMAX, FMIN, SUB = 0x7F7F, 0x0080, 0x0001; bf = A1.bf
    def merge(parts):
        c = {}; D = []
        for cc, dd in parts:
            for k, x in cc.items():
                c[k] = c.get(k, 0) + x
            D += dd
        return c, D
    rnd = lambda rng, n, K, lo=-3, hi=3: bf(rng.standard_normal((n, K)) * 10.0 ** rng.uniform(lo, hi, (n, 1)))
    def r01(NR, NM, rng):
        P = []
        for K in (1, 2, 128, 129, 300):
            w = np.zeros((4, K), np.uint16); w[1] = 0x8000; w[2, ::2] = 0x8000; w[3] = rnd(rng, 1, K)[0]; v = np.zeros((3, K), np.uint16); v[1] = 0x8000; v[2, 1::2] = 0x8000
            P.append(compare(NR, NM, w, v, f"zeros K={K}"))
        return merge(P) + ("zeros and signed zeros",)
    def r02(NR, NM, rng):
        P = []
        for K in (2, 128, 130, 256, 1024):
            x = rnd(rng, 6, K // 2); y = rnd(rng, 2, K // 2); w = np.concatenate([x, x ^ np.uint16(0x8000)], 1); v = np.concatenate([y, y], 1)
            w2 = np.empty_like(w); w2[:, 0::2] = x; w2[:, 1::2] = x ^ np.uint16(0x8000); v2 = np.repeat(y, 2, 1)
            P += [compare(NR, NM, w, v, f"cancel halves K={K}"), compare(NR, NM, w2, v2, f"cancel pairs K={K}"), compare(NR, NM, w ^ np.uint16(0x8000), v, f"cancel halves negated K={K}")]
        return merge(P) + ("exact cancellation",)
    def r03(NR, NM, rng):
        P = []
        for K in (5, 128, 200):
            w = rng.integers(0, 0x80, (6, K)).astype(np.uint16) | (rng.integers(0, 2, (6, K)).astype(np.uint16) << 15); w[3:] = rnd(rng, 3, K, -38, -36); v = rng.integers(0, 0x100, (3, K)).astype(np.uint16); v[2] = rnd(rng, 1, K, 30, 36)[0]
            P.append(compare(NR, NM, w, v, f"subnormal K={K}"))
        return merge(P) + ("subnormal operands (the family in which pe2-n1.0 returned +0 for a single-block negative underflow)",)
    def r04(NR, NM, rng):
        P = []
        for K in (1, 3, 128, 129):
            w = np.full((6, K), SUB, np.uint16); w[1] |= 0x8000; w[2] = FMIN; w[3] = FMIN | 0x8000; w[4] = rng.integers(1, 0x180, K); w[5] = w[4] | 0x8000
            v = np.full((4, K), SUB, np.uint16); v[1] = FMIN; v[2] = rng.integers(1, 0x100, K); v[3] = 0x0040
            P.append(compare(NR, NM, w, v, f"underflow K={K}"))
        return merge(P) + ("binary32 underflow and the sign of zero (the other family with the single-block difference)",)
    def r05(NR, NM, rng):
        P = []
        for K in (1, 2, 128, 256):
            w = np.full((5, K), FMAX, np.uint16); w[1] |= 0x8000; w[2, ::2] |= 0x8000; w[3] = rnd(rng, 1, K, 18, 19)[0]; w[4] = rnd(rng, 1, K, 19, 19.2)[0]
            v = np.full((3, K), FMAX, np.uint16); v[1] = rnd(rng, 1, K, 18, 19)[0]; v[2] = rnd(rng, 1, K, 19, 19.2)[0]
            P.append(compare(NR, NM, w, v, f"overflow K={K}"))
        return merge(P) + ("binary32 overflow; with one bit of slack on an exact maximum of 254 the reference is 255: INVALID_REF_FORMAT on both sides expected",)
    def r06(NR, NM, rng):
        P = []
        for K in (4, 128, 260):
            w = rnd(rng, 8, K); v = rnd(rng, 4, K); w[0, 1] = 0x7FC0; w[1, 2] = 0x7F80; w[2, 2] = 0xFF80; w[3, 0] = 0x7F80; w[3, K - 1] = 0xFF80; w[4, 3] = 0x7F81; w[5, 1] = 0x7F80; w[6, K - 1] = 0x7F80
            v[1, 1] = 0x0000; v[2, 2] = 0x7F80; v[3, K - 1] = 0x8000; P.append(compare(NR, NM, w, v, f"specials K={K}"))
        return merge(P) + ("special operands",)
    def r07(NR, NM, rng):
        return merge([compare(NR, NM, rnd(rng, 6, K), rnd(rng, 3, K), f"K={K}") for K in (1, 2, 127, 128, 129, 255, 256, 257, 1000)]) + ("K partition in k order",)
    def r08(NR, NM, rng):
        P = []
        for K, sizes in ((300, [128, 64, 1, 37]), (513, [100]), (640, [128]), (129, [1])):
            w = rnd(rng, 4, K); v = rnd(rng, 3, K); nb = len(NR.partition_blocks(K, sizes))
            for order in (list(range(nb)), list(reversed(range(nb))), [int(x) for x in rng.permutation(nb)]):
                P.append(compare(NR, NM, w, v, f"partition K={K} sizes={sizes}", sizes=sizes, order=order, slack=(0,), check_oracle=False))
        return merge(P) + ("B: non-uniform partitions in forward, reverse and random block order (block-executed reference)",)
    def r09(NR, NM, rng):
        P = []
        for K in (128, 512, 2048):
            P.append(compare(NR, NM, bf(rng.standard_normal((6, K)) * 2.0 ** rng.integers(-40, 40, (6, K))), bf(rng.standard_normal((3, K)) * 2.0 ** rng.integers(-40, 40, (3, K))), f"dynamic range K={K}"))
        return merge(P) + ("dynamic range and truncation",)
    def r10(NR, NM, rng):
        P = []; one = 0x3F80
        for hi in (0x3F80, 0x3F81, 0x4000, 0x3FFF):
            for lo in (0x3380, 0x3300, 0xB380, 0xB300, 0x3B80, 0x3B00, 0xBB80, 0x3B81, 0x3381):
                w = np.array([[hi, lo, 0], [hi, lo, lo], [hi | 0x8000, lo, 0], [hi, lo, 0x2F80]], np.uint16); v = np.array([[one, one, one], [one, one, 0x8000 | one]], np.uint16); P.append(compare(NR, NM, w, v, f"ties hi={hi:04x} lo={lo:04x}"))
        return merge(P) + ("rounding ties in binary32 and BF16",)
    def r11(NR, NM, rng):
        P = []; n1 = 0x3FFF
        for K in (128, 4096, 32768):
            w = np.full((3, K), n1, np.uint16); w[1] |= 0x8000; w[2, ::2] |= 0x8000; P.append(compare(NR, NM, w, np.full((1, K), n1, np.uint16), f"maximum accumulation K={K}"))
        return merge(P) + ("maximum accumulation up to K = KPRODUCT_MAX",)
    def r12(NR, NM, rng):
        P = []
        for K in (128, 700):
            w = rnd(rng, 4, K); v = rnd(rng, 2, K)
            for sa in (0, 2, 5, 9):
                for sb in (0, 3, 9):
                    P.append(compare(NR, NM, w, v, f"slack row+{sa} col+{sb} K={K}", slack=(0,), ref_override=lambda ra, rb, sl, sa=sa, sb=sb: (ra + sa, rb + sb), check_oracle=False))
        return merge(P) + ("valid references 0 to 9 binades above the maxima",)
    def r13(NR, NM, rng):
        P = []; K = 200; w = rnd(rng, 4, K); v = rnd(rng, 2, K)
        for da_, db_ in ((-1, 0), (0, -1), (-3, -2)):
            P.append(compare(NR, NM, w, v, f"underestimate {da_},{db_}", slack=(0,), ref_override=lambda ra, rb, sl, x=da_, y=db_: (ra + x, rb + y), check_oracle=False))
        K = 300; w = rnd(rng, 3, K); v = rnd(rng, 1, K)                 # the underestimate only in the LAST block: late detection, still no result
        w[:, :256] = bf(np.asarray(A1.np.float32(1e-3)) * rng.standard_normal((3, 256)))
        import model.pe2.numerics_p41 as N1
        dw = N1.decode(w); first = N1.maxima(N1.cut(dw, 0, 256))
        P.append(compare(NR, NM, w, v, "underestimate only in the last block", slack=(0,), ref_override=lambda ra, rb, sl, f=first: (np.minimum(ra, f), rb), check_oracle=False))
        return merge(P) + ("INVALID_REF_UNDERESTIMATE, including detection at the last block: no result",)
    def r14(NR, NM, rng):
        P = []; K = 200; w = rnd(rng, 4, K); v = rnd(rng, 2, K)
        for xa, xb in ((0, None), (255, None), (None, 0), (None, 255), (300, 300), (-1, 5)):
            P.append(compare(NR, NM, w, v, f"format row={xa} col={xb}", slack=(0,), ref_override=lambda ra, rb, sl, xa=xa, xb=xb: (ra if xa is None else np.full_like(ra, xa), rb if xb is None else np.full_like(rb, xb)), check_oracle=False))
        return merge(P) + ("INVALID_REF_FORMAT: a reference outside 1 .. 254",)
    def r15(NR, NM, rng):
        P = []
        w = np.full((1, 32769), 0x3F80, np.uint16); v = np.full((1, 32769), 0x3F80, np.uint16); P.append(compare(NR, NM, w, v, "K = 32769 > KPRODUCT_MAX", slack=(0,), check_oracle=False))
        w = np.full((2, 300), 0x3F80, np.uint16); v = np.full((1, 300), 0x3F80, np.uint16)
        for sizes in ([129], 200, [128, 129]):
            P.append(compare(NR, NM, w, v, f"block lengths {sizes}", sizes=sizes, slack=(0,), check_oracle=False))
        w = np.full((1, 32768), 0x3F80, np.uint16); v = np.full((1, 32768), 0x3F80, np.uint16); P.append(compare(NR, NM, w, v, "K = 32768 = KPRODUCT_MAX (legal)", slack=(0,), check_oracle=False))
        return merge(P) + ("INVALID_K_EXTENT: product K above KPRODUCT_MAX (32,768) and an engine job above KMAX (128) are DIFFERENT limits; K = 32,768 in blocks of 128 is legal",)
    def r16(NR, NM, rng):
        P = []
        for K in (1, 64, 128):
            P.append(compare(NR, NM, rnd(rng, 5, K), rnd(rng, 3, K), f"one block, own maxima, K={K}", slack=(0,), ref_override=lambda ra, rb, sl: None))
        for K in (129, 300):
            P.append(compare(NR, NM, rnd(rng, 3, K), rnd(rng, 2, K), f"multi-block without references K={K}", slack=(0,), ref_override=lambda ra, rb, sl: None, check_oracle=False))
        return merge(P) + ("one block with its own maxima (OK, = A = today's block); a multi-block product without references: INVALID_REF_MISSING",)
    def r17(NR, NM, rng):
        """the corrected case against the INDEPENDENT oracle: single-block products whose exact value is a non-zero negative below the binary32 range"""
        import pe2_rt as R
        N2, N1 = models(); c = dict(elements=0, n2_equals_oracle=0, n1_equals_oracle=0, negative_zero_expected=0, reference_equals_oracle=0); D = []
        for K in (1, 2, 5, 64, 128):
            w = np.full((6, K), SUB, np.uint16); w[0] |= 0x8000; w[1] = rng.integers(1, 0x80, K).astype(np.uint16) | 0x8000; w[2] = FMIN | 0x8000; w[3] = SUB; w[4, 0] |= 0x8000; w[5] = rng.integers(1, 0x100, K)
            v = np.full((2, K), SUB, np.uint16); v[1] = rng.integers(1, 0x100, K)
            for vi in range(2):
                dw = N1.decode(w); dv = N1.decode(np.broadcast_to(v[vi], w.shape)); blocks = N1.uniform_blocks(K, 128); a2 = N2.arch_a(dw, dv, blocks)["result"]; a1 = N1.arch_a(dw, dv, blocks); orc = R.Oracle.dot(w, v[vi])
                for i, (N, E, s) in enumerate(orc):
                    o = R.SPECIAL32[s] if s else R.Oracle.f32(N, E); c["elements"] += 1; c["n2_equals_oracle"] += int(a2[i] == o) if (o & 0x7FFFFFFF) == 0 else 0; c["n1_equals_oracle"] += int(a1[i] == o) if (o & 0x7FFFFFFF) == 0 else 0
                    c["negative_zero_expected"] += int(o == 0x80000000); c["reference_equals_oracle"] += int(NR.arch_a_dot([int(x) for x in w[i]], [int(x) for x in v[vi]]) == o) if (o & 0x7FFFFFFF) == 0 else 0
                    if (o & 0x7FFFFFFF) == 0 and a2[i] != o:
                        D.append(dict(case=f"K={K}", row=i, oracle=f"{o:08x}", n2=f"{a2[i]:08x}"))
        c["zero_results"] = c["n2_equals_oracle"] + len(D)
        return c, D, "single-block products under A whose exact value underflows to zero: pe2-n2.0 against the independent oracle (the correctly rounded sign of zero); pe2-n1.0 shown for contrast"
    return {"R01_zeros": r01, "R02_exact_cancellation": r02, "R03_subnormal_operands": r03, "R04_binary32_underflow": r04, "R05_binary32_overflow": r05, "R06_special_operands": r06, "R07_k_partition": r07,
            "R08_b_partition_and_order": r08, "R09_dynamic_range_truncation": r09, "R10_rounding_ties": r10, "R11_maximum_accumulation": r11, "R12_slack_range": r12, "R13_invalid_underestimate": r13,
            "R14_invalid_reference_format": r14, "R15_invalid_k_extent": r15, "R16_one_block_and_missing_references": r16, "R17_single_block_zero_sign_against_the_oracle": r17}


def run_reg(names, kind="reg"):
    NR, NM = A1.ref(); G = regression()
    for i, (name, fn) in enumerate(G.items()):
        if names and name not in names:
            continue
        pid = plan(kind, name, seed=1000 + i); t0 = time.time()
        try:
            c, D, note = fn(NR, NM, np.random.default_rng(1000 + i))                # the seeds of the AE-14 families
        except Exception as e:
            result(pid, name, kind, outcome="ERROR", error=f"{type(e).__name__}: {e}"[:600]); print(name, "ERROR", type(e).__name__, str(e)[:300], flush=True); continue
        bad = bool(D) or c.get("n2_gives_a_result_where_reference_has_none", 0)
        result(pid, name, kind, outcome="AGREES" if not bad else "DISCREPANCY", note=note, counts=c, discrepancies=D[:40], seconds=round(time.time() - t0, 1)); print(name, "AGREES" if not bad else "DISCREPANCY", c, D[:2], flush=True)


def compat(names):
    """pe2-n2.0 on the EXISTING R1 operands of one site against the STORED R1 results of pe2-n1.0 (which equal the reference, docs/165): every variant, every dot product of the site"""
    N2, N1 = models(); cap = json.load(open(os.path.join(RT, "capture.json"))); cp = os.path.join(RTB, "capture.npz")
    if A1.sha(cp) != cap["capture_sha256"]:
        sys.exit("the R1 capture cannot be reproduced exactly: STOP; no substitute samples")
    z = np.load(cp)
    for lab in names or SITES:
        assert lab in SITES, "only the two preregistered sites"
        pid = plan("compat", "compat_" + lab, site=lab); t0 = time.time(); L, op = lab[1:].split("_", 1); w = z[f"w_{L}_{op}"]; vec = z[f"v_{L}_{op}"]; st = np.load(os.path.join(RTB, f"results_{lab}.npz")); n = w.shape[0]
        rec = json.load(open(os.path.join(RT, "sites", lab + ".json"))); h = hashlib.sha256()
        for nm in sorted(A1.VARS):
            h.update(np.array(st[nm], dtype=np.uint32).tobytes())
        assert h.hexdigest() == rec["results_sha256"]
        dw = N1.decode(w); blocks = N1.uniform_blocks(w.shape[1], 128); c = {v_: dict(n=0, eq=0, outcome_ok=0) for v_ in A1.VARS[:5]}
        for vi in range(vec.shape[0]):
            dv = N1.decode(np.broadcast_to(vec[vi], w.shape)); ra, rb = N1.maxima(dw), N1.maxima(dv); o = vi * n
            outs = {A1.VARS[0]: N2.arch_a(dw, dv, blocks)}
            for nm, (lab_, W, S, sl) in zip(A1.VARS[1:5], VAR):
                outs[nm] = N2.product_b(dw, dv, blocks, ra + sl, rb + sl, W=W, S=S)
            for nm, r in outs.items():
                c[nm]["n"] += n; c[nm]["outcome_ok"] += n if r["outcome"] == "OK" else 0
                if r["result"] is not None:
                    c[nm]["eq"] += int((np.array(r["result"], np.uint32) == st[nm][o:o + n].astype(np.uint32)).sum())
        ok = all(x["n"] == x["eq"] == x["outcome_ok"] for x in c.values())
        result(pid, "compat_" + lab, "compat", outcome="AGREES" if ok else "DISCREPANCY", site=lab, K=int(w.shape[1]), counts=c, seconds=round(time.time() - t0, 1)); print("compat", lab, "AGREES" if ok else "DISCREPANCY", c, flush=True)


def dev():
    NR, NM = A1.ref(); pid = plan("dev", f"dev_random_{sum(1 for e in ledger() if e['event'] == 'planned' and e['kind'] == 'dev')}"); rng = np.random.default_rng(7); t0 = time.time()
    try:
        c, D = compare(NR, NM, A1.bf(rng.standard_normal((6, 300)) * 0.02), A1.bf(rng.standard_normal((2, 300))), "dev")
        c2, D2 = compare(NR, NM, A1.bf(rng.standard_normal((3, 40))), A1.bf(rng.standard_normal((1, 40))), "dev one block", slack=(0,), ref_override=lambda ra, rb, sl: None)
    except Exception as e:
        result(pid, "dev_random", "dev", outcome="ERROR", error=f"{type(e).__name__}: {e}"[:600]); print("dev ERROR", type(e).__name__, str(e)[:400]); return
    result(pid, "dev_random", "dev", outcome="AGREES" if not (D or D2) else "DISCREPANCY", counts=[c, c2], discrepancies=(D + D2)[:10], seconds=round(time.time() - t0, 1)); print("dev", c, c2, (D + D2)[:3])


if __name__ == "__main__":
    a = sys.argv[1:]
    {"dev": dev, "reg": lambda: run_reg(a[1:]), "compat": lambda: compat(a[1:])}[a[0]]()
