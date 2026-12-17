#!/usr/bin/env python3
"""AE-14 (docs/161 item 4, docs/165): SOFTWARE-ONLY differential verification of the aix-pe numerical model (model/pe2/numerics_p41.py, pe2-n1.0, the model of R1)
against the pinned aix-arch numerical reference 2.0. No RTL, no solver, no synthesis, no download, no GPU, no new activation capture.

    python3 tools/pe2_ae14.py setup               extract the pinned reference from ../aix-arch with `git show` (READ ONLY) into build/pe2_ae14/ref, verify blob ids
    python3 tools/pe2_ae14.py dev                 development configuration on random tensors (counted)
    python3 tools/pe2_ae14.py edge [name ...]     the 16 directed edge-case configurations (each once)
    python3 tools/pe2_ae14.py r1                  the 96 R1 configurations on the existing R1 operands and stored R1 results (each once)

Every configuration execution is a ledger line (results/pe2_ae14/ledger.jsonl): planned before, result after. Budget: 96 R1 + 16 edge + 8 development / failed / contingency = 120.
The reference is imported from the extracted copy as the package `aixv2_ref` (its own relative imports unchanged); aix-arch is never written to and its working tree is not read."""
import hashlib, json, multiprocessing as mp, os, subprocess, sys, time
from fractions import Fraction

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [ROOT, os.path.dirname(__file__)]
ARCH = os.path.abspath(os.path.join(ROOT, "..", "aix-arch"))
REF_COMMIT = "7c0ae46a54de9aa15359826a5c056bc6af00823c"            # aix-arch, branch arch/pe2-product-accumulation-adr; the reference files were last changed in 3cacf604 (reference 2.0)
REF_FILES = {"model/aixv2/numerics_ref.py": "05ce671f3cb435f461378dc0507c4878572a723f", "model/aixv2/numerics.py": "7ff8814427069842b9a0ddb16ce951940ee8a156"}
BUILD = os.path.join(ROOT, "build", "pe2_ae14"); REFDIR = os.path.join(BUILD, "ref"); RES = os.path.join(ROOT, "results", "pe2_ae14"); RT = os.path.join(ROOT, "results", "pe2_rt"); RTB = os.path.join(ROOT, "build", "pe2_rt")
LIMITS = dict(r1=96, edge=16, dev=8, total=120)
VARS = ["1_A_w48s24_blocks128", "2_B_w56s24_exact", "3_B_w56s24_slack1", "4_B_w64s32_exact", "5_B_w64s32_slack1", "6_B_w56s24_exact_synthetic"]
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()


def setup():
    d = os.path.join(REFDIR, "aixv2_ref"); os.makedirs(d, exist_ok=True); rec = {}
    for f, blob in REF_FILES.items():
        data = subprocess.run(["git", "-C", ARCH, "show", f"{REF_COMMIT}:{f}"], capture_output=True, check=True).stdout
        got = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest(); assert got == blob, (f, got)
        open(os.path.join(d, os.path.basename(f)), "wb").write(data); rec[f] = dict(blob=blob, sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
    open(os.path.join(d, "__init__.py"), "w").write("")          # the reference's own package file is documentation only; the two modules are byte-identical copies
    os.makedirs(RES, exist_ok=True)
    json.dump(dict(repository="aix-arch", commit=REF_COMMIT, files=rec, how="git show (read only)", package="aixv2_ref"), open(os.path.join(RES, "reference.json"), "w"), indent=1)
    print(json.dumps(rec))


def ref():
    if REFDIR not in sys.path:
        sys.path.insert(0, REFDIR)
    import aixv2_ref.numerics_ref as NR, aixv2_ref.numerics as NM
    assert NR.REFERENCE_VERSION == "2.0"
    for f, blob in REF_FILES.items():
        data = open(os.path.join(REFDIR, "aixv2_ref", os.path.basename(f)), "rb").read(); assert hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() == blob
    return NR, NM


# ------------------------------------------------------------------ ledger
def ledger():
    p = os.path.join(RES, "ledger.jsonl"); return [json.loads(l) for l in open(p)] if os.path.exists(p) else []


def plan(kind, name, **kw):
    L = ledger(); pl = [e for e in L if e["event"] == "planned"]
    if any(e["name"] == name and e["kind"] == kind for e in pl):
        sys.exit(f"{name}: already executed; a configuration is not executed twice")
    n = sum(1 for e in pl if e["kind"] == kind)
    if n >= LIMITS[kind] or len(pl) >= LIMITS["total"]:
        sys.exit(f"budget exhausted for {kind}")
    e = dict(event="planned", id=len(L), kind=kind, name=name, time=time.strftime("%Y-%m-%dT%H:%M:%S"), **kw)
    os.makedirs(RES, exist_ok=True); open(os.path.join(RES, "ledger.jsonl"), "a").write(json.dumps(e, sort_keys=True) + "\n"); return e["id"]


def result(pid, name, kind, **kw):
    open(os.path.join(RES, "ledger.jsonl"), "a").write(json.dumps(dict(event="result", id=pid, kind=kind, name=name, time=time.strftime("%Y-%m-%dT%H:%M:%S"), **kw), sort_keys=True) + "\n")


# ------------------------------------------------------------------ one element under every model
def pe2_models(wbits, vb, blocks=None):
    """pe2-n1.0 on rows wbits (n, K) against one vector vb (K,) -> dict variant -> (bits list, overflow list | None, underestimate list | None), exact references"""
    import model.pe2.numerics_p41 as M
    K = wbits.shape[1]; blocks = blocks or M.uniform_blocks(K, 128); dw = M.decode(wbits); dv = M.decode(np.broadcast_to(vb, wbits.shape)); ra, rb = M.maxima(dw), M.maxima(dv)
    out = {"A": (M.arch_a(dw, dv, blocks), None, None)}
    for nm_, W, S, sl in (("B56", 56, 24, 0), ("B56s", 56, 24, 1), ("B64", 64, 32, 0), ("B64s", 64, 32, 1)):
        out[nm_] = M.arch_b(dw, dv, blocks, ra + sl, rb + sl, W=W, S=S)
    ex = M.exact(dw, dv)
    return out, [e[3] if e[3] is not None else e[1] for e in ex], ra, rb


def ref_models(NR, a, b, ra, rb):
    """reference 2.0 on one element (lists of int bit patterns) -> dict variant -> bits or ('invalid', message)"""
    out = {"A": NR.arch_a_dot(a, b)}
    for nm_, p, sl in (("B56", NR.B_DEFAULT, 0), ("B56s", NR.B_DEFAULT, 1), ("B64", NR.B_RESERVE, 0), ("B64s", NR.B_RESERVE, 1)):
        try:
            out[nm_] = NR.arch_b_dot(a, b, ra + sl, rb + sl, p)
        except NR.InvalidReference as e:
            out[nm_] = ("invalid", str(e))
    return out


def ref_bf16(NM, bits):
    return int(NM.f32_to_bf16(np.array([bits], np.uint32).view(np.float32))[0])


# ------------------------------------------------------------------ the 96 R1 configurations
def _r1_worker(job):
    lab, vi, wpath = job; NR, NM = ref(); import pe2_rt as R
    z = np.load(os.path.join(RTB, "capture.npz")); L, op = lab[1:].split("_", 1); w = z[f"w_{L}_{op}"]; v = z[f"v_{L}_{op}"][vi]; syn = np.load(wpath)[lab][vi]
    st = np.load(os.path.join(RTB, f"results_{lab}.npz")); n = w.shape[0]; o = vi * n
    key = dict(A=VARS[0], B56=VARS[1], B56s=VARS[2], B64=VARS[3], B64s=VARS[4])
    cnt = {v_: dict(n=0, eq32=0, eq16=0, invalid=0, mism=[]) for v_ in VARS}; orc = dict(n=0, eq32_ref_vs_r1=0, eq16_ref_vs_r1=0)
    b = [int(x) for x in v]; bs = [int(x) for x in syn]; rb = max(NR._ee(x) for x in b); rbs = max(NR._ee(x) for x in bs)
    for i in range(n):
        a = [int(x) for x in w[i]]; ra = max(NR._ee(x) for x in a); rr = ref_models(NR, a, b, ra, rb)
        for k_, vname in key.items():
            c = cnt[vname]; c["n"] += 1; mine = int(st[vname][o + i]); r = rr[k_]
            if isinstance(r, tuple):
                c["invalid"] += 1; c["mism"].append((vi, i, "reference: " + r[1], mine)) if len(c["mism"]) < 5 else None; continue
            c["eq32"] += int(r == mine); c["eq16"] += int(ref_bf16(NM, r) == R.Oracle.f32_to_bf16(mine))
            if r != mine and len(c["mism"]) < 5:
                c["mism"].append((vi, i, r, mine))
        c = cnt[VARS[5]]; c["n"] += 1; mine = int(st[VARS[5]][o + i])
        try:
            r = NR.arch_b_dot(a, bs, ra, rbs, NR.B_DEFAULT); c["eq32"] += int(r == mine); c["eq16"] += int(ref_bf16(NM, r) == R.Oracle.f32_to_bf16(mine))
            if r != mine and len(c["mism"]) < 5:
                c["mism"].append((vi, i, r, mine))
        except NR.InvalidReference as e:
            c["invalid"] += 1
        val = NR.oracle_value(a, b); orc["n"] += 1
        o32 = NR.oracle_dot(a, b); o16 = {"nan": 0x7FC0, "+inf": 0x7F80, "-inf": 0xFF80}[val] if isinstance(val, str) else NR.oracle_round_bf16(val)
        orc["eq32_ref_vs_r1"] += int(o32 == int(st["ref32"][o + i])); orc["eq16_ref_vs_r1"] += int(o16 == int(st["ref16"][o + i]))
    return lab, cnt, orc


def r1():
    import pe2_rt as R
    cap = json.load(open(os.path.join(RT, "capture.json"))); cp = os.path.join(RTB, "capture.npz")
    if not os.path.exists(cp) or sha(cp) != cap["capture_sha256"]:
        sys.exit("the R1 capture cannot be reproduced exactly (file missing or sha256 differs): STOP, report the limitation; no substitute samples")
    z = np.load(cp); rng = np.random.default_rng(R.SEED); syn = {}; sites = []
    for m in cap["sites"]:                                        # the synthetic vectors, regenerated exactly as R1 drew them (same generator, same order)
        lab = f"L{m['layer']}_{m['op']}"; syn[lab] = R.synthetic_like(z[f"v_{m['layer']}_{m['op']}"], rng); sites.append(lab)
        rec = json.load(open(os.path.join(RT, "sites", lab + ".json"))); st = np.load(os.path.join(RTB, f"results_{lab}.npz")); h = hashlib.sha256()
        for name in sorted(VARS):
            h.update(np.array(st[name], dtype=np.uint32).tobytes())
        if h.hexdigest() != rec["results_sha256"]:
            sys.exit(f"{lab}: the stored R1 results do not match the sha256 of the R1 record: STOP")
    sp = os.path.join(BUILD, "synthetic.npz"); os.makedirs(BUILD, exist_ok=True); np.savez(sp, **syn)
    ids = {(lab, v_): plan("r1", f"{lab}__{v_}", site=lab, variant=v_) for lab in sites for v_ in VARS}
    t0 = time.time(); acc = {lab: ({v_: dict(n=0, eq32=0, eq16=0, invalid=0, mism=[]) for v_ in VARS}, dict(n=0, eq32_ref_vs_r1=0, eq16_ref_vs_r1=0)) for lab in sites}
    jobs = [(lab, vi, sp) for lab in sites for vi in range(32)]
    with mp.Pool(int(os.environ.get("AE14_PROCS", "10"))) as pool:
        for k, (lab, cnt, orc) in enumerate(pool.imap_unordered(_r1_worker, jobs, chunksize=1)):
            for v_ in VARS:
                for f in ("n", "eq32", "eq16", "invalid"):
                    acc[lab][0][v_][f] += cnt[v_][f]
                acc[lab][0][v_]["mism"] = (acc[lab][0][v_]["mism"] + cnt[v_]["mism"])[:10]
            for f in acc[lab][1]:
                acc[lab][1][f] += orc[f]
            if k % 64 == 63:
                print(f"{k + 1} of {len(jobs)} vectors, {round(time.time() - t0)} s", flush=True)
    for lab in sites:
        for v_ in VARS:
            c = acc[lab][0][v_]; ok = c["n"] == c["eq32"] == c["eq16"] and c["invalid"] == 0
            result(ids[(lab, v_)], f"{lab}__{v_}", "r1", outcome="AGREES" if ok else "DISCREPANCY", **{k: c[k] for k in ("n", "eq32", "eq16", "invalid")}, mismatches=[[int(x) if not isinstance(x, str) else x for x in m] for m in c["mism"]],
                   oracle=acc[lab][1] if v_ == VARS[0] else None)
    print("r1 done", round(time.time() - t0), "s", {v_: (sum(acc[l][0][v_]["eq32"] for l in sites), sum(acc[l][0][v_]["n"] for l in sites)) for v_ in VARS})


# ------------------------------------------------------------------ directed edge cases
def bf(x):
    import pe2_rt as R
    return R.float_to_bf16(np.asarray(x, np.float32))


def compare_valid(NR, NM, w, v, blocks=None, tag=""):
    """rows w (n, K) against vectors v (m, K): pe2-n1.0 against reference 2.0, five variants, binary32 and BF16, and the three exact references. -> counts, discrepancies"""
    import pe2_rt as R
    c = dict(elements=0, compared=0, eq32=0, eq16=0, oracle3=0, oracle3_eq=0); D = []
    for vi in range(v.shape[0]):
        mine, mex, ra, rb = pe2_models(w, v[vi], blocks); b = [int(x) for x in v[vi]]; orc = R.Oracle.dot(w, v[vi])
        for i in range(w.shape[0]):
            a = [int(x) for x in w[i]]; c["elements"] += 1
            assert int(ra[i]) == max(NR._ee(x) for x in a) and int(rb[i]) == max(NR._ee(x) for x in b)          # identical reference metadata on both sides
            rr = ref_models(NR, a, b, int(ra[i]), int(rb[i]))
            for k_ in ("A", "B56", "B56s", "B64", "B64s"):
                r = rr[k_]; m = int(mine[k_][0][i])
                if isinstance(r, tuple):
                    D.append(dict(case=tag, vector=vi, row=i, variant=k_, reference="INVALID: " + r[1], pe2=f"{m:08x}", pe2_flags=dict(overflow=bool(mine[k_][1][i]), underestimate=bool(mine[k_][2][i])) if mine[k_][1] is not None else None)); continue
                c["compared"] += 1; e32 = r == m; e16 = ref_bf16(NM, r) == R.Oracle.f32_to_bf16(m); c["eq32"] += int(e32); c["eq16"] += int(e16)
                if not (e32 and e16):
                    D.append(dict(case=tag, vector=vi, row=i, variant=k_, reference=f"{r:08x}", pe2=f"{m:08x}", bf16_reference=f"{ref_bf16(NM, r):04x}", bf16_pe2=f"{R.Oracle.f32_to_bf16(m):04x}"))
            N, E, s = orc[i]; o_r1 = R.SPECIAL32[s] if s else R.Oracle.f32(N, E); o_ref = NR.oracle_dot(a, b); o_p41 = int(mex[i]); c["oracle3"] += 1; ok = o_r1 == o_ref == o_p41
            val = NR.oracle_value(a, b); o16r = {"nan": 0x7FC0, "+inf": 0x7F80, "-inf": 0xFF80}[val] if isinstance(val, str) else NR.oracle_round_bf16(val); o16m = R.SPECIAL16[s] if s else R.Oracle.bf16(N, E)
            ok = ok and o16r == o16m; c["oracle3_eq"] += int(ok)
            if not ok:
                D.append(dict(case=tag, vector=vi, row=i, variant="oracles", reference=f"{o_ref:08x}/{o16r:04x}", r1_oracle=f"{o_r1:08x}/{o16m:04x}", p41_exact=f"{o_p41:08x}"))
    return c, D


def edge_cases():
    """name -> (description, function(NR, NM, rng) -> (counts, discrepancies, notes))"""
    import model.pe2.numerics_p41 as M, pe2_rt as R
    FMAX, FMIN, SUB = 0x7F7F, 0x0080, 0x0001                         # largest finite, smallest normal, smallest subnormal BF16
    def merge(parts):
        c = {}; D = []
        for cc, dd in parts:
            for k, x in cc.items():
                c[k] = c.get(k, 0) + x
            D += dd
        return c, D
    def rnd(rng, n, K, lo=-3, hi=3):
        return bf(rng.standard_normal((n, K)) * 10.0 ** rng.uniform(lo, hi, (n, 1)))

    def e01(NR, NM, rng):                                           # zeros and signed zeros
        P = []
        for K in (1, 2, 128, 129, 300):
            w = np.zeros((4, K), np.uint16); w[1] = 0x8000; w[2, ::2] = 0x8000; w[3] = rnd(rng, 1, K)[0]
            v = np.zeros((3, K), np.uint16); v[1] = 0x8000; v[2, 1::2] = 0x8000
            P.append(compare_valid(NR, NM, w, v, tag=f"zeros K={K}"))
        return merge(P) + ("all-zero and signed-zero operands",)

    def e02(NR, NM, rng):                                           # exact cancellation
        P = []
        for K in (2, 128, 130, 256, 1024):
            x = rnd(rng, 6, K // 2); y = rnd(rng, 2, K // 2)
            w = np.concatenate([x, x ^ np.uint16(0x8000)], 1); v = np.concatenate([y, y], 1)         # sum x*y - x*y = 0 exactly, in two halves
            w2 = np.empty_like(w); w2[:, 0::2] = x; w2[:, 1::2] = x ^ np.uint16(0x8000); v2 = np.repeat(y, 2, 1)   # ... and pairwise adjacent
            P += [compare_valid(NR, NM, w, v, tag=f"cancel halves K={K}"), compare_valid(NR, NM, w2, v2, tag=f"cancel pairs K={K}"), compare_valid(NR, NM, w ^ np.uint16(0x8000), v, tag=f"cancel halves negated K={K}")]
        return merge(P) + ("sums that are exactly zero with non-zero terms",)

    def e03(NR, NM, rng):                                           # subnormal operands
        P = []
        for K in (5, 128, 200):
            w = rng.integers(0, 0x80, (6, K)).astype(np.uint16) | (rng.integers(0, 2, (6, K)).astype(np.uint16) << 15); w[3:] = rnd(rng, 3, K, -38, -36)
            v = rng.integers(0, 0x100, (3, K)).astype(np.uint16); v[2] = rnd(rng, 1, K, 30, 36)[0]
            P.append(compare_valid(NR, NM, w, v, tag=f"subnormal K={K}"))
        return merge(P) + ("BF16 subnormal operands, alone and against large operands",)

    def e04(NR, NM, rng):                                           # results that underflow binary32
        P = []
        for K in (1, 3, 128, 129):
            w = np.full((6, K), SUB, np.uint16); w[1] |= 0x8000; w[2] = FMIN; w[3] = FMIN | 0x8000; w[4] = rng.integers(1, 0x180, K); w[5] = w[4] | 0x8000
            v = np.full((4, K), SUB, np.uint16); v[1] = FMIN; v[2] = rng.integers(1, 0x100, K); v[3] = 0x0040
            P.append(compare_valid(NR, NM, w, v, tag=f"underflow K={K}"))
        return merge(P) + ("products far below the smallest binary32 subnormal: zero results and their sign",)

    def e05(NR, NM, rng):                                           # overflow of binary32
        P = []
        for K in (1, 2, 128, 256):
            w = np.full((5, K), FMAX, np.uint16); w[1] |= 0x8000; w[2, ::2] |= 0x8000; w[3] = rnd(rng, 1, K, 18, 19)[0]; w[4] = rnd(rng, 1, K, 19, 19.2)[0]
            v = np.full((3, K), FMAX, np.uint16); v[1] = rnd(rng, 1, K, 18, 19)[0]; v[2] = rnd(rng, 1, K, 19, 19.2)[0]
            P.append(compare_valid(NR, NM, w, v, tag=f"overflow K={K}"))
        return merge(P) + ("results at and beyond the binary32 range (overflow to infinity; block results that overflow under A)",)

    def e06(NR, NM, rng):                                           # special operands
        P = []
        for K in (4, 128, 260):
            w = rnd(rng, 8, K); v = rnd(rng, 4, K)
            w[0, 1] = 0x7FC0; w[1, 2] = 0x7F80; w[2, 2] = 0xFF80; w[3, 0] = 0x7F80; w[3, K - 1] = 0xFF80; w[4, 3] = 0x7F81; w[5, 1] = 0x7F80; w[6, K - 1] = 0x7F80
            v[1, 1] = 0x0000; v[2, 2] = 0x7F80; v[3, K - 1] = 0x8000
            P.append(compare_valid(NR, NM, w, v, tag=f"specials K={K}"))
        return merge(P) + ("NaN, infinities of both signs, infinity times zero, in one block and across blocks",)

    def e07(NR, NM, rng):                                           # K not a multiple of the block length; one block
        P = []
        for K in (1, 2, 127, 128, 129, 255, 256, 257, 1000):
            P.append(compare_valid(NR, NM, rnd(rng, 6, K), rnd(rng, 3, K), tag=f"K={K}"))
        return merge(P) + ("K-block partition in k order: K below, at and above multiples of 128 (A: block maxima and binary32 combination; B: one window)",)

    def e08(NR, NM, rng):                                           # B: partition and order independence, block-executed form of the reference
        c = dict(elements=0, compared=0, eq32=0); D = []
        for K, sizes in ((300, [128, 64, 1, 37]), (513, [100]), (640, [128]), (129, [1])):
            w = rnd(rng, 4, K); v = rnd(rng, 3, K); A = [[int(x) for x in r] for r in w]; Bm = [[int(v[j][k]) for j in range(v.shape[0])] for k in range(K)]
            rng_blocks = NR.partition_blocks(K, sizes); ea, eb = NR.exact_references(A, Bm)
            for order in (list(range(len(rng_blocks))), list(reversed(range(len(rng_blocks)))), [int(x) for x in rng.permutation(len(rng_blocks))]):
                for p, (W, S) in ((NR.B_DEFAULT, (56, 24)), (NR.B_RESERVE, (64, 32))):
                    rep = NR.gemm_arch_b(A, Bm, ea, eb, blocks=sizes, order=order, params=p)
                    for j in range(v.shape[0]):
                        dw = M.decode(w); dv = M.decode(np.broadcast_to(v[j], w.shape)); mine, _, _ = M.arch_b(dw, dv, [rng_blocks[bi] for bi in order], M.maxima(dw), M.maxima(dv), W=W, S=S)
                        for i in range(4):
                            one = NR.arch_b_dot(A[i], [int(x) for x in v[j]], ea[i], eb[j], p); c["elements"] += 1; c["compared"] += 1
                            ok = rep.ok and rep.result[i][j] == one == int(mine[i]); c["eq32"] += int(ok)
                            if not ok:
                                D.append(dict(case=f"partition K={K} sizes={sizes} order={order[:6]} W={W}", row=i, col=j, block_executed=f"{rep.result[i][j]:08x}" if rep.ok else rep.status.value, one_shot=f"{one:08x}", pe2=f"{int(mine[i]):08x}"))
        return c, D, "B: non-uniform K-block partitions executed in forward, reverse and random block order; block-executed reference == one-shot reference == pe2-n1.0"

    def e09(NR, NM, rng):                                           # wide dynamic range: truncation below the window
        P = []
        for K in (128, 512, 2048):
            w = bf(rng.standard_normal((6, K)) * 2.0 ** rng.integers(-40, 40, (6, K))); v = bf(rng.standard_normal((3, K)) * 2.0 ** rng.integers(-40, 40, (3, K)))
            P.append(compare_valid(NR, NM, w, v, tag=f"dynamic range K={K}"))
        return merge(P) + ("operand exponents spread over 80 binades: terms truncated toward zero below the window, both signs",)

    def e10(NR, NM, rng):                                           # rounding ties in binary32 and BF16
        P = []
        one, eps24, eps25 = 0x3F80, 0x3380, 0x3300                  # 1, 2^-24, 2^-25
        for hi in (0x3F80, 0x3F81, 0x4000, 0x3FFF):                 # 1, 1 + 2^-7, 2, 2 - 2^-7 times 1, plus exact half-ulp increments of binary32 and of BF16
            for lo in (0x3380, 0x3300, 0xB380, 0xB300, 0x3B80, 0x3B00, 0xBB80, 0x3B81, 0x3381):
                w = np.array([[hi, lo, 0], [hi, lo, lo], [hi | 0x8000, lo, 0], [hi, lo, 0x2F80]], np.uint16); v = np.array([[one, one, one], [one, one, 0x8000 | one]], np.uint16)
                P.append(compare_valid(NR, NM, w, v, tag=f"ties hi={hi:04x} lo={lo:04x}"))
        return merge(P) + ("sums exactly half-way between two binary32 values and between two BF16 values (ties to even in both directions), and just beside them",)

    def e11(NR, NM, rng):                                           # largest accumulations
        P = []; n1 = 0x3FFF                                          # 255/128: the largest significand
        for K in (128, 4096, 32768):
            w = np.full((3, K), n1, np.uint16); w[1] |= 0x8000; w[2, ::2] |= 0x8000; v = np.full((1, K), n1, np.uint16)
            P.append(compare_valid(NR, NM, w, v, tag=f"maximum accumulation K={K}"))
        return merge(P) + ("every term the largest product of the reference binade, same sign and alternating, up to K = KPRODUCT_MAX = 32,768 (accumulator growth; the reference asserts the window)",)

    def e12(NR, NM, rng):                                           # larger slack
        c = dict(elements=0, compared=0, eq32=0); D = []
        for K in (128, 700):
            w = rnd(rng, 4, K); v = rnd(rng, 2, K); dw = M.decode(w)
            for j in range(2):
                dv = M.decode(np.broadcast_to(v[j], w.shape)); ra, rb = M.maxima(dw), M.maxima(dv)
                for sa in (0, 2, 5, 9):
                    for sb in (0, 3, 9):
                        for p, (W, S) in ((NR.B_DEFAULT, (56, 24)), (NR.B_RESERVE, (64, 32))):
                            mine, _, _ = M.arch_b(dw, dv, M.uniform_blocks(K, 128), ra + sa, rb + sb, W=W, S=S)
                            for i in range(4):
                                r = NR.arch_b_dot([int(x) for x in w[i]], [int(x) for x in v[j]], int(ra[i]) + sa, int(rb[i]) + sb, p); c["elements"] += 1; c["compared"] += 1; c["eq32"] += int(r == int(mine[i]))
                                if r != int(mine[i]):
                                    D.append(dict(case=f"slack row+{sa} col+{sb} K={K} W={W}", row=i, reference=f"{r:08x}", pe2=f"{int(mine[i]):08x}"))
        return c, D, "valid references above the exact maxima by 0 to 9 binades per operand (row and column slack different)"

    def inv(NR, NM, rng, mode):
        """invalid-reference and arithmetic-safety semantics: what each side does"""
        c = dict(elements=0, compared=0, eq32=0, reference_invalid=0, pe2_signals_same_condition=0); D = []; K = 200
        w = rnd(rng, 4, K); v = rnd(rng, 2, K); dw = M.decode(w)
        for j in range(2):
            dv = M.decode(np.broadcast_to(v[j], w.shape)); ra, rb = M.maxima(dw), M.maxima(dv)
            cases = {"underestimate": [(-1, 0), (0, -1), (-3, -2)], "format": [("abs", 0, None), ("abs", 255, None), ("abs", None, 0), ("abs", None, 255), ("abs", 300, 300)]}[mode]
            for cs in cases:
                if mode == "underestimate":
                    xa, xb = ra + cs[0], rb + cs[1]
                else:
                    xa = ra if cs[1] is None else np.full_like(ra, cs[1]); xb = rb if cs[2] is None else np.full_like(rb, cs[2])
                mine, ovf, und = M.arch_b(dw, dv, M.uniform_blocks(K, 128), xa, xb, W=56, S=24)
                for i in range(4):
                    c["elements"] += 1
                    try:
                        r = NR.arch_b_dot([int(x) for x in w[i]], [int(x) for x in v[j]], int(xa[i]), int(xb[i]), NR.B_DEFAULT); c["compared"] += 1; c["eq32"] += int(r == int(mine[i]))
                        if r != int(mine[i]):
                            D.append(dict(case=f"{mode} {cs}", row=i, reference=f"{r:08x}", pe2=f"{int(mine[i]):08x}"))
                    except NR.InvalidReference as e:
                        c["reference_invalid"] += 1; sig = bool(und[i]) if mode == "underestimate" else False; c["pe2_signals_same_condition"] += int(sig)
                        D.append(dict(case=f"{mode} {cs}", row=i, reference="INVALID (no result): " + str(e), pe2=f"returns {int(mine[i]):08x}; underestimate flag {bool(und[i])}; overflow flag {bool(ovf[i])}", semantic_gap=not sig or True))
        return c, D, {"underestimate": "a reference below an operand exponent (V-1): the reference has NO result; pe2-n1.0 returns a bit pattern (computed with saturated deficits, as the existing datapath would) and sets its underestimate flag",
                      "format": "a reference outside 1 .. 254 (V-2): the reference has NO result; pe2-n1.0 has no format check"}[mode]

    def e15(NR, NM, rng):
        c = dict(elements=0, compared=0, eq32=0, reference_invalid=0, pe2_signals_same_condition=0); D = []
        K = 32769; w = np.full((1, K), 0x3F80, np.uint16); v = np.full(K, 0x3F80, np.uint16); dw = M.decode(w); dv = M.decode(v[None, :]); c["elements"] += 1
        mine, ovf, und = M.arch_b(dw, dv, M.uniform_blocks(K, 128), M.maxima(dw), M.maxima(dv))
        try:
            NR.arch_b_dot([int(x) for x in w[0]], [int(x) for x in v], 127, 127); c["compared"] += 1
        except NR.InvalidReference as e:
            c["reference_invalid"] += 1; D.append(dict(case="K = 32769 > KPRODUCT_MAX", reference="INVALID (no result): " + str(e), pe2=f"returns {int(mine[0]):08x}; no K-extent check", semantic_gap=True))
        A = [[0x3F80] * 300]; Bm = [[0x3F80] for _ in range(300)]
        for nm_, kw in (("a 129-term block", dict(blocks=[129])), ("a block of 200 terms", dict(blocks=200))):
            rep = NR.gemm_arch_b(A, Bm, [127], [127], **kw); c["elements"] += 1; c["reference_invalid"] += int(not rep.ok)
            blocks = NR.partition_blocks(300, kw["blocks"]); m2, _, _ = M.arch_b(M.decode(np.array(A, np.uint16)), M.decode(np.array([[0x3F80] * 300], np.uint16)), blocks, np.array([127]), np.array([127]))
            D.append(dict(case=nm_ + " (job K above KMAX)", reference=rep.status.value, pe2=f"returns {int(m2[0]):08x}; no job-length check", semantic_gap=True))
        return c, D, "K extent (V-5): product K above KPRODUCT_MAX and a block longer than KMAX: the reference has NO result; pe2-n1.0 has no K-extent check"

    def e16(NR, NM, rng):
        c = dict(elements=0, compared=0, eq32=0, reference_invalid=0, pe2_signals_same_condition=0); D = []
        for K in (1, 64, 128):                                       # ONE block with its own maxima: B is today's block, and equals A's single block
            w = rnd(rng, 5, K); v = rnd(rng, 3, K); A = [[int(x) for x in r] for r in w]; Bm = [[int(v[j][k]) for j in range(3)] for k in range(K)]
            rep = NR.gemm_arch_b(A, Bm); ga = NR.gemm_arch_a(A, Bm)
            for j in range(3):
                mine, _, _, _ = pe2_models(w, v[j])
                for i in range(5):
                    c["elements"] += 1; c["compared"] += 1; ok = rep.ok and rep.result[i][j] == ga[i][j] == int(mine["B56"][0][i]) and int(mine["A"][0][i]) == ga[i][j]; c["eq32"] += int(ok)
                    if not ok:
                        D.append(dict(case=f"one block, own maxima, K={K}", row=i, col=j, reference_B=f"{rep.result[i][j]:08x}" if rep.ok else rep.status.value, reference_A=f"{ga[i][j]:08x}", pe2_B56=f"{int(mine['B56'][0][i]):08x}", pe2_A=f"{int(mine['A'][0][i]):08x}"))
        A = [[0x3F80] * 300]; Bm = [[0x3F80] for _ in range(300)]; rep = NR.gemm_arch_b(A, Bm); c["elements"] += 1; c["reference_invalid"] += int(not rep.ok)
        D.append(dict(case="multi-block product without references (V-3)", reference=rep.status.value, pe2="pe2-n1.0 has no notion of a missing reference set: references are always arguments", semantic_gap=True))
        return c, D, "one block with its own maxima (B == A == today's block), and a multi-block product without references (the reference: INVALID_REF_MISSING)"

    return {"E01_zeros": e01, "E02_exact_cancellation": e02, "E03_subnormal_operands": e03, "E04_binary32_underflow": e04, "E05_binary32_overflow": e05, "E06_special_operands": e06, "E07_k_partition": e07,
            "E08_b_partition_and_order": e08, "E09_dynamic_range_truncation": e09, "E10_rounding_ties": e10, "E11_maximum_accumulation": e11, "E12_slack_range": e12,
            "E13_invalid_underestimate": lambda NR, NM, rng: inv(NR, NM, rng, "underestimate"), "E14_invalid_reference_format": lambda NR, NM, rng: inv(NR, NM, rng, "format"), "E15_invalid_k_extent": e15, "E16_one_block_and_missing_references": e16}


def run_edge(names, kind="edge"):
    NR, NM = ref(); E = edge_cases()
    for i, (name, fn) in enumerate(E.items()):
        if names and name not in names:
            continue
        pid = plan(kind, name, seed=1000 + i); t0 = time.time()
        try:
            c, D, note = fn(NR, NM, np.random.default_rng(1000 + i))
        except Exception as e:                                      # a failed execution is recorded and counted; it is not silently repeated
            result(pid, name, kind, outcome="ERROR", error=f"{type(e).__name__}: {e}"[:600]); print(name, "ERROR", type(e).__name__, str(e)[:300]); continue
        gaps = [d for d in D if d.get("semantic_gap")]; num = [d for d in D if not d.get("semantic_gap")]
        out = "AGREES" if not D else "SEMANTIC GAP (invalid inputs)" if not num else "DISCREPANCY"
        result(pid, name, kind, outcome=out, note=note, counts=c, numerical_discrepancies=len(num), semantic_gaps=len(gaps), discrepancies=D[:40], seconds=round(time.time() - t0, 1))
        print(name, out, c, "numerical", len(num), "gaps", len(gaps), num[:2], flush=True)


def dev():
    NR, NM = ref(); pid = plan("dev", f"dev_random_{sum(1 for e in ledger() if e['event'] == 'planned' and e['kind'] == 'dev')}"); rng = np.random.default_rng(7); t0 = time.time()
    w = bf(rng.standard_normal((8, 300)) * 0.02); v = bf(rng.standard_normal((2, 300))); c, D = compare_valid(NR, NM, w, v, tag="dev")
    result(pid, "dev_random", "dev", outcome="AGREES" if not D else "DISCREPANCY", counts=c, discrepancies=D[:10], seconds=round(time.time() - t0, 1)); print("dev", c, D[:3])


if __name__ == "__main__":
    a = sys.argv[1:]
    {"setup": setup, "dev": dev, "r1": r1, "edge": lambda: run_edge(a[1:])}[a[0]]()
