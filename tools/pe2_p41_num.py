#!/usr/bin/env python3
"""PE-2 P4.1 Study A (docs/118 item 7, docs/119 section 2): software numerical accuracy of architecture A (binary32 block combination) and B
(product-wide accumulation) against the exact sum. SOFTWARE ONLY; synthetic operands only (no real workload trace exists in the repositories).

    python3 tools/pe2_p41_num.py list        the preregistered matrix                      -> results/pe2_p41/num_plan.json
    python3 tools/pe2_p41_num.py fidelity    checks F1 to F6 (must all pass before `run`)  -> num_fidelity.json
    python3 tools/pe2_p41_num.py run         every configuration of the plan once          -> num.csv, num_bits/<key>.npy, ledger_num.jsonl
    python3 tools/pe2_p41_num.py dev ...     development call on the DEVELOPMENT seed (logged in ledger_num_dev.jsonl; never a study result)

Budget: 512 distinct configurations (fidelity checks included). A configuration = (block, distribution, K, architecture, partition, reference mode, W, S)
with a fixed sample count; its operands are a function of (seed, distribution, K) only, so A and B see the same operands.
"""
import csv, hashlib, json, os, sys, time

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [ROOT]
from model.pe2 import numerics_p41 as NM  # noqa: E402
from model.reference import numerics as REF  # noqa: E402
RES = os.path.join(ROOT, "results", "pe2_p41")
LIMIT, SEED, DEV_SEED = 512, 20261216, 77
KS = (1024, 4096, 8192, 16384, 29568, 32768)
REAL = ("gauss", "relu", "heavy")                                       # synthetic stand-ins for realistic operands
STRESS = ("wide", "blockscale", "cancel", "sbin30", "sbin44", "sbx30", "sbx44", "quiet30", "quiet44")
DISTS = REAL + STRESS
SPECIALS = ("nan", "inf", "infzero", "pminf", "ovf_cancel", "ovf_final", "underflow", "under_ref")


def samples(K):
    return 1000 if K <= 1024 else 256 if K <= 8192 else 128


def bf(x):
    return REF.f32_to_bf16(np.asarray(x, np.float32))


def gen(dist, K, seed):
    """-> (a bits, b bits) uint16 [samples, K]. Everything is SYNTHETIC."""
    n = samples(K); r = np.random.default_rng(int(hashlib.sha256(f"{seed}/{dist}/{K}".encode()).hexdigest()[:12], 16))
    g = lambda s=1.0: r.standard_normal((n, K)) * s
    nb = -(-K // 128); blk = np.arange(K) // 128
    if dist == "gauss":                                                 # activations x weights
        a, b = g(), g(0.02)
    elif dist == "relu":                                                # half of the activations exactly zero
        a, b = np.maximum(g(), 0), g(0.02)
    elif dist == "heavy":                                               # heavy-tailed activations, weights with rare outliers
        a = r.standard_t(3, (n, K)); b = g(0.02) * np.where(r.random((n, K)) < 0.001, 50.0, 1.0)
    elif dist == "wide":                                                # exponents spread over 40 binades on both sides
        a = np.ldexp(r.uniform(1, 2, (n, K)), r.integers(-20, 21, (n, K))) * r.choice([-1, 1], (n, K))
        b = np.ldexp(r.uniform(1, 2, (n, K)), r.integers(-20, 21, (n, K))) * r.choice([-1, 1], (n, K))
    elif dist == "blockscale":                                          # loud and quiet K-blocks
        a = np.ldexp(g(), r.integers(-12, 13, (n, nb))[:, blk]); b = np.ldexp(g(0.02), r.integers(-6, 7, (n, nb))[:, blk])
    elif dist == "cancel":                                              # the last term cancels the rest to about 2^-8 of its size
        a, b = g(), g(0.02)
        a[:, -1] = 8.0
        af, bfv = REF.bf16_to_f32(bf(a)).astype(np.float64), REF.bf16_to_f32(bf(b)).astype(np.float64)
        b[:, -1] = -(af[:, :-1] * bfv[:, :-1]).sum(1) / 8.0
    else:                                                               # small terms with large cancelling pairs, `gap` binades apart
        kind, gap = dist[:-2], int(dist[-2:])
        a, b = np.ldexp(g(), -gap // 2), np.ldexp(g(), -(gap - gap // 2))          # small terms: products about 2^-gap
        big = lambda m: (r.uniform(1, 2, (n, m)) * r.choice([-1, 1], (n, m)), r.uniform(1, 2, (n, m)))
        if kind == "sbin":                                              # partners adjacent: both in the same block, in every block
            i = np.arange(0, K - 1, 8); x, y = big(len(i))
            a[:, i], b[:, i], a[:, i + 1], b[:, i + 1] = x, y, x, -y
        elif kind == "sbx":                                             # partners 128 apart: in different blocks
            i = np.array([k for k in range(0, K - 128, 8) if (k // 128) % 2 == 0], dtype=int); x, y = big(len(i))
            a[:, i], b[:, i], a[:, i + 128], b[:, i + 128] = x, y, x, -y
        else:                                                           # "quiet": the large pairs are all in block 0 and cancel there; the other blocks are small only
            i = np.arange(0, 126, 2); x, y = big(len(i))
            a[:, i], b[:, i], a[:, i + 1], b[:, i + 1] = x, y, x, -y
    return bf(a), bf(b)


def gen_special(sc, K, seed):
    ua, ub = gen("gauss", K, f"{seed}/sp/{sc}")
    one = lambda v: bf(np.float32(v))
    if sc == "nan":
        ua[:, 5] = 0x7FC0
    elif sc == "inf":
        ua[:, 5] = 0x7F80; ub[:, 5] = one(1.5)
    elif sc == "infzero":
        ua[:, 5] = 0x7F80; ub[:, 5] = 0
    elif sc == "pminf":
        ua[:, 5] = 0x7F80; ub[:, 5] = one(1.5); ua[:, 300] = 0x7F80; ub[:, 300] = one(-1.5)
    elif sc == "ovf_cancel":                                            # products of 2^200 that cancel EXACTLY, in different blocks
        ua[:, 5] = one(2.0 ** 100); ub[:, 5] = one(2.0 ** 100); ua[:, 300] = one(2.0 ** 100); ub[:, 300] = one(-2.0 ** 100)
    elif sc == "ovf_final":
        ua[:, 5] = one(2.0 ** 100); ub[:, 5] = one(2.0 ** 100)
    elif sc == "underflow":                                             # products around 2^-150: subnormal and zero results
        a = np.ldexp(REF.bf16_to_f32(ua).astype(np.float64), -75); b = np.ldexp(REF.bf16_to_f32(ub).astype(np.float64) * 50, -75)
        ua, ub = bf(a), bf(b)
    return ua, ub


def partition(name, K, seed):
    if name in ("u128", "u64"):
        return NM.uniform_blocks(K, int(name[1:]))
    if name == "rev128":
        return NM.uniform_blocks(K, 128)[::-1]
    r = np.random.default_rng(int(hashlib.sha256(f"{seed}/part/{K}".encode()).hexdigest()[:12], 16)); out = []; i = 0      # "uneven"
    while i < K:
        j = min(K, i + int(r.integers(1, 129))); out.append((i, j)); i = j
    return out


def configs():
    C = []

    def add(block, dist, K, arch, part="u128", ref="exact", W=56, S=24):
        if arch == "A":
            ref, W, S = "block", 48, 24
        C.append(dict(block=block, dist=dist, K=K, arch=arch, part=part, ref=ref, W=W, S=S))
    for d in DISTS:                                                     # N1: A against B, every distribution, every product length
        for K in KS:
            add("N1 A against B", d, K, "A"); add("N1 A against B", d, K, "B")
    for d in ("gauss", "wide", "blockscale", "sbx30"):                  # N2: K-block partitions
        for K in (1024, 8192, 32768):
            for arch, part in (("A", "u64"), ("A", "uneven"), ("B", "u64"), ("B", "uneven"), ("B", "rev128")):
                add("N2 partitions", d, K, arch, part)
    for d in ("gauss", "relu", "wide", "blockscale", "cancel", "sbx30"):     # N3: reference exponents: overestimated by t bits (row reference), and one bound per tensor
        for K in (4096, 32768):
            for t in (1, 2, 4, 8):
                add("N3 references", d, K, "B", ref=f"over{t}")
            add("N3 references", d, K, "B", ref="tensor")
    for d in ("gauss", "wide", "blockscale", "sbx30"):                  # N4: other accumulator settings: W = 48 with the growth-bound S; W = 64 with the largest S
        for K in (4096, 8192, 16384, 32768):
            lk = int(np.log2(K))
            add("N4 width and fraction bits", d, K, "B", W=48, S=31 - lk); add("N4 width and fraction bits", d, K, "B", W=64, S=47 - lk)
        add("N4 width and fraction bits", d, 4096, "B", W=48, S=16); add("N4 width and fraction bits", d, 128, "B", W=48, S=16)   # the static S of W = 48 for 32768
    for d in DISTS:                                                     # N5: single-job compatibility: B (56, 24) on one block against A
        for K in (1, 16, 64, 128):
            add("N5 single job", d, K, "A"); add("N5 single job", d, K, "B")
    for K in KS + (128,):                                               # N6: exact zero results (every term has an exactly cancelling partner in ANOTHER block)
        add("N6 zero results", "zero", K, "A"); add("N6 zero results", "zero", K, "B")
    for sc in SPECIALS:                                                 # N7: special values, overflow, underflow, an underestimated reference
        for K in (1024, 32768):
            if sc != "under_ref":
                add("N7 specials", "sp_" + sc, K, "A")
            add("N7 specials", "sp_" + sc, K, "B", ref="under1" if sc == "under_ref" else "exact")
    return C


def key(c):
    return hashlib.sha256(json.dumps(c, sort_keys=True).encode()).hexdigest()[:16]


def operands(c, seed):
    d, K = c["dist"], c["K"]
    if d == "zero":
        ua, ub = gen("gauss", K, f"{seed}/zero")
        if K >= 256:                                                    # partner 128 further on, in the next block
            h = (np.arange(K) // 128) % 2 == 1; src = np.arange(K)[h] - 128
        else:
            h = np.arange(K) >= K // 2; src = np.arange(K)[h] - K // 2
        ua[:, h] = ua[:, src]; ub[:, h] = ub[:, src] ^ 0x8000
        if K % 256 and K >= 256:                                        # an unpaired tail block (K = 29568 has an odd number of blocks): zeroed
            last = (np.arange(K) // 128) == (K - 1) // 128
            if ((K - 1) // 128) % 2 == 0:
                ua[:, last] = 0
        return ua, ub
    if d.startswith("sp_"):
        return gen_special(d[3:], K, seed)
    if K < 256:                                                         # single jobs: the block structure of the stress distributions shrinks to 16-element groups
        ua, ub = gen(d, (max(K * 8, 128) if d.startswith("quiet") else K * 8) if d in STRESS and d not in ("wide", "cancel") else K, seed)   # (quiet: at least one whole block; fix after the failed run recorded in ledger_num_dev.jsonl)
        return ua[:, :K].copy(), ub[:, :K].copy()
    return gen(d, K, seed)


def evaluate(c, seed):
    ua, ub = operands(c, seed)
    da, db = NM.decode(ua), NM.decode(ub)
    K = c["K"]; blocks = partition(c["part"], K, seed)
    ex = NM.exact(da, db)
    if c["arch"] == "A":
        bits = NM.arch_a(da, db, blocks); ovf = under = [False] * len(bits)
    else:
        ra, rb = NM.maxima(da), NM.maxima(db)
        if c["ref"].startswith("over"):
            ra = ra + int(c["ref"][4:])
        elif c["ref"] == "tensor":
            ra = np.full_like(ra, ra.max()); rb = np.full_like(rb, rb.max())
        elif c["ref"] == "under1":
            ra = ra - 1
        bits, ovf, under = NM.arch_b(da, db, blocks, ra, rb, c["W"], c["S"])
    return bits, ex, ovf, under


def metrics(bits, ex):
    from fractions import Fraction
    ulp, rel, nrm = [], [], []
    m = dict(samples=len(bits), correctly_rounded=0, special_expected=0, special_mismatch=0, nonfinite_unexpected=0, zero_expected=0, zero_mismatch=0, zero_result_nonzero_exact=0)
    for b, (x, cr, mag, sp) in zip(bits, ex):
        if sp is not None:
            m["special_expected"] += 1; m["special_mismatch"] += int(b != sp); continue
        m["correctly_rounded"] += int(b == cr)
        fin = (b >> 23) & 0xFF != 0xFF
        if not fin:
            m["nonfinite_unexpected"] += int(b != cr); continue
        if x == 0:
            m["zero_expected"] += 1; m["zero_mismatch"] += int(b & 0x7FFFFFFF != 0)
        elif b & 0x7FFFFFFF == 0:
            m["zero_result_nonzero_exact"] += 1
        err = abs(NM.frac(b) - x)
        e = (cr >> 23) & 0xFF
        u = Fraction(2) ** ((e - 150) if e else -149) if e != 0xFF else Fraction(2) ** 104
        ulp.append(float(err / u))
        if x != 0:
            rel.append(float(err / abs(x)))
        if mag != 0:
            nrm.append(float(err / mag))
    pc = lambda v, q: float(np.percentile(v, q)) if v else None
    m.update(ulp_p50=pc(ulp, 50), ulp_p90=pc(ulp, 90), ulp_p99=pc(ulp, 99), ulp_max=max(ulp) if ulp else None, ulp_mean=float(np.mean(ulp)) if ulp else None,
             rel_p50=pc(rel, 50), rel_p99=pc(rel, 99), rel_max=max(rel) if rel else None, norm_p99=pc(nrm, 99), norm_max=max(nrm) if nrm else None)
    return m


def ops(u):
    return [REF.dec_bf16(int(x)) for x in u]


def fidelity():
    """F1 to F6: the software of this study against the imported reference model and the scalar transcription of the cell and converter."""
    r = np.random.default_rng(SEED + 1); out = []; pool = np.array([0x0000, 0x8000, 0x0001, 0x007F, 0x7F80, 0xFF80, 0x7FC0, 0x7F7F, 0x0080], np.uint16)

    def data(d, K, n, sp=0.0):
        ua, ub = gen(d, K, f"fid/{d}/{K}/{n}"); ua, ub = ua[:n].copy(), ub[:n].copy()
        if sp:
            for u in (ua, ub):
                m = r.random(u.shape) < sp; u[m] = r.choice(pool, int(m.sum()))
        return ua, ub

    def rec(name, what, cases, bad):
        out.append(dict(check=name, what=what, cases=cases, mismatches=bad, passed=bad == 0)); print(name, cases, "cases,", bad, "mismatches", flush=True)
    c = bad = 0                                                         # F1: A, one block, against REF.fixwin
    for d in ("gauss", "wide", "heavy"):
        for K in (1, 7, 64, 128):
            for sp in (0.0, 0.02):
                ua, ub = data(d, K, 150, sp); got = NM.arch_a(NM.decode(ua), NM.decode(ub), [(0, K)])
                for i in range(len(got)):
                    c += 1; bad += int(got[i] != REF.fixwin(ops(ua[i]), ops(ub[i])))
    rec("F1", "architecture A, one block (K = 1, 7, 64, 128; with and without special operands) = model/reference fixwin(48), bit for bit", c, bad)
    c = bad = 0                                                         # F2: A tiled against REF.tiled
    for d in ("gauss", "wide", "blockscale"):
        for K in (256, 1000, 1024):
            ua, ub = data(d, K, 60, 0.001 if d == "gauss" else 0.0); got = NM.arch_a(NM.decode(ua), NM.decode(ub), NM.uniform_blocks(K, 128))
            for i in range(len(got)):
                c += 1; bad += int(got[i] != REF.tiled(REF.fixwin, ops(ua[i]), ops(ub[i])))
    rec("F2", "architecture A, several blocks (K = 256, 1000, 1024) = model/reference tiled(fixwin, 128), bit for bit", c, bad)
    c = bad = 0                                                         # F3: the exact reference against REF.exact
    for d in ("gauss", "wide", "cancel", "sbx44"):
        for K in (128, 1024):
            ua, ub = data(d, K, 100, 0.001 if d == "gauss" else 0.0); ex = NM.exact(NM.decode(ua), NM.decode(ub))
            for i in range(len(ex)):
                c += 1; bad += int((ex[i][3] if ex[i][3] is not None else ex[i][1]) != REF.exact(ops(ua[i]), ops(ub[i])))
    rec("F3", "the exact sum, correctly rounded = model/reference exact (two independent implementations)", c, bad)
    c = bad = 0                                                         # F4: the scalar transcription of the RTL against REF.fixwin; W = 56 against W = 48 on single jobs
    for d in ("gauss", "wide", "heavy"):
        for K in (1, 16, 128):
            ua, ub = data(d, K, 80, 0.02); da, db = NM.decode(ua), NM.decode(ub); ra, rb = NM.maxima(da), NM.maxima(db)
            for i in range(len(ua)):
                ref = REF.fixwin(ops(ua[i]), ops(ub[i]))
                c += 2; bad += int(NM.scalar_cell(ua[i], ub[i], int(ra[i]), int(rb[i]), 48) != ref) + int(NM.scalar_cell(ua[i], ub[i], int(ra[i]), int(rb[i]), 56) != ref)
    rec("F4", "scalar transcription of mx_cell.v and win2f32.v at W = 48 and at W = 56 on single jobs = model/reference fixwin(48)", c, bad)
    c = bad = 0                                                         # F5: B against REF.fixwin(W = 56, kmax = 32768) and against the transcription with product references
    for d in ("gauss", "wide", "blockscale", "sbx30", "quiet44"):
        for K in (1024, 4096):
            ua, ub = data(d, K, 24); da, db = NM.decode(ua), NM.decode(ub); ra, rb = NM.maxima(da), NM.maxima(db)
            got, ovf, und = NM.arch_b(da, db, NM.uniform_blocks(K, 128), ra, rb)
            for i in range(len(got)):
                c += 2; bad += int(got[i] != REF.fixwin(ops(ua[i]), ops(ub[i]), W=56, kmax=32768)) + int(got[i] != NM.scalar_cell(ua[i], ub[i], int(ra[i]), int(rb[i]), 56)) + int(ovf[i] or und[i])
    rec("F5", "architecture B (56, 24), exact references, K = 1024 and 4096 = model/reference fixwin(W = 56, kmax = 32768) = the transcription at W = 56 with product references", c, bad)
    c = bad = 0                                                         # F6: the rounding function against REF.round_f32
    for _ in range(20000):
        v = max(1, int(r.integers(1, 1 << 62)) >> int(r.integers(0, 62))); e = int(r.integers(-330, 140)); s = int(r.integers(0, 2))      # magnitude >= 1: an integer zero has no sign (a zero accumulator is +0 in the RTL and in both models)
        c += 1; bad += int(NM.rne32(-v if s else v, e) != REF.round_f32(s, v, e))
    rec("F6", "rounding to binary32 (subnormals, overflow, ties) = model/reference round_f32", c, bad)
    json.dump(dict(model=NM.VERSION, seed=SEED + 1, checks=out, all_passed=all(x["passed"] for x in out)), open(os.path.join(RES, "num_fidelity.json"), "w"), indent=1)
    return 0 if all(x["passed"] for x in out) else 1


def plan():
    C = configs(); seen = {}
    for c in C:
        seen.setdefault(key(c), c)
    assert len(seen) + 6 <= LIMIT
    json.dump(dict(what="Study A: the preregistered numerical matrix, written before any study run", model=NM.VERSION, seed=SEED, limit=LIMIT, fidelity_checks=6, listed=len(C), distinct=len(seen),
                   samples={str(k): samples(k) for k in (1, 16, 64, 128) + KS}, plan=[dict(key=k, **c) for k, c in seen.items()]), open(os.path.join(RES, "num_plan.json"), "w"), indent=1)
    print(len(C), "listed,", len(seen), "distinct + 6 fidelity checks; limit", LIMIT)
    return 0


def run():
    assert json.load(open(os.path.join(RES, "num_fidelity.json")))["all_passed"], "fidelity first"
    P = json.load(open(os.path.join(RES, "num_plan.json")))["plan"]
    lp = os.path.join(RES, "ledger_num.jsonl")
    os.makedirs(os.path.join(RES, "num_bits"), exist_ok=True)
    out = os.path.join(RES, "num.csv"); rows = list(csv.DictReader(open(out))) if os.path.exists(out) else []
    done = {r["key"] for r in rows}                                      # a configuration whose run FAILED has a ledger line and no row: it is run again (a new ledger line, counted)
    for p in P:
        if p["key"] in done:
            continue
        c = {k: v for k, v in p.items() if k != "key"}; t0 = time.time()
        with open(lp, "a") as f:
            f.write(json.dumps(dict(key=p["key"], config=c, seed=SEED)) + "\n")
        bits, ex, ovf, under = evaluate(c, SEED)
        m = metrics(bits, ex); m.update(window_overflow=sum(ovf), reference_underestimated=sum(under), seconds=round(time.time() - t0, 2))
        np.save(os.path.join(RES, "num_bits", p["key"] + ".npy"), np.array(bits, np.uint32))
        rows.append(dict(key=p["key"], **c, **m))
        w = csv.DictWriter(open(out, "w", newline=""), fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    print(len(rows), "configurations in num.csv")
    return 0


if __name__ == "__main__":
    os.makedirs(RES, exist_ok=True)
    a = sys.argv[1:]
    if a[0] == "list":
        sys.exit(plan())
    if a[0] == "fidelity":
        sys.exit(fidelity())
    if a[0] == "run":
        sys.exit(run())
    if a[0] == "dev":                                                   # development: DEV_SEED, small, logged
        c = json.loads(a[1]); t0 = time.time(); bits, ex, ovf, under = evaluate(c, DEV_SEED); m = metrics(bits, ex)
        open(os.path.join(RES, "ledger_num_dev.jsonl"), "a").write(json.dumps(dict(config=c, seed=DEV_SEED, seconds=round(time.time() - t0, 2), ulp_max=m["ulp_max"])) + "\n")
        print(json.dumps(m)); sys.exit(0)
