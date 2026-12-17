#!/usr/bin/env python3
"""PE-2 real-tensor evaluation R1 (Qwen3-8B, pinned revision): docs/141 (preregistration), docs/156 (amendment: binary32 AND BF16 comparisons, reference-scale position).

    python3 tools/pe2_rt.py selftest          the evaluation code on small random BF16 tensors (no model, no download); checks the oracle against the P4.1 model
    python3 tools/pe2_rt.py capture           load the pinned model, eight forward passes, save weight rows and activation vectors as BF16 bit patterns
    python3 tools/pe2_rt.py eval              the 96 configurations on the captured operands -> results/pe2_rt/sites/*.json, results/pe2_rt/summary.json

SOFTWARE ONLY: no RTL, no solver, no synthesis. Variants 1 to 5 are computed by model/pe2/numerics_p41.py (pe2-n1.0, unchanged). The reference (`Oracle`) is written
here, separately: exact integer arithmetic on the decoded BF16 operands, one rounding to binary32 and, separately, ONE rounding to BF16. It shares no code with the
window model; their agreement on the binary32 reference is counted and reported."""
import hashlib, json, os, sys, time
from fractions import Fraction

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [ROOT]
RES = os.path.join(ROOT, "results", "pe2_rt"); BUILD = os.path.join(ROOT, "build", "pe2_rt")
MODEL, REV = "Qwen/Qwen3-8B", "b968826d9c46dd6066d109eabc6255188de91218"
LAYERS = (0, 11, 23, 35); OPS = (("q_proj", "self_attn"), ("o_proj", "self_attn"), ("up_proj", "mlp"), ("down_proj", "mlp")); NROWS = 488; NPOS = 4; SEED = 20261217
VARIANTS = (("1_A_w48s24_blocks128", "A", 48, 24, 0), ("2_B_w56s24_exact", "B", 56, 24, 0), ("3_B_w56s24_slack1", "B", 56, 24, 1), ("4_B_w64s32_exact", "B", 64, 32, 0), ("5_B_w64s32_slack1", "B", 64, 32, 1),
            ("6_B_w56s24_exact_synthetic", "B", 56, 24, 0))
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()


# ------------------------------------------------------------------ the independent reference (no code shared with model/pe2)
class Oracle:
    """BF16 operand = (-1)^s * m * 2^(x - 134), m the 8-bit significand with its hidden bit, x the biased exponent (a subnormal has x = 1 and no hidden bit).
    A dot product is the integer N = sum of sa*sb*ma*mb*2^(xa + xb - XMIN), exactly, times 2^(XMIN - 268)."""
    @staticmethod
    def fields(bits):
        b = np.asarray(bits, dtype=np.uint16).astype(np.int64)
        s = b >> 15; x = (b >> 7) & 255; f = b & 127
        return s, x, f

    @classmethod
    def dot(cls, wbits, vbits):
        """rows wbits (n, K) against one vector vbits (K,) -> list of (N, E, special) with value N * 2^E; special in (None, 'nan', '+inf', '-inf')"""
        sw, xw, fw = cls.fields(wbits); sv, xv, fv = cls.fields(vbits)
        mw = np.where(xw == 0, fw, fw | 128); mv = np.where(xv == 0, fv, fv | 128); ew = np.where(xw == 0, 1, xw); ev = np.where(xv == 0, 1, xv)
        wn, wi, vn, vi = (xw == 255) & (fw != 0), (xw == 255) & (fw == 0), (xv == 255) & (fv != 0), (xv == 255) & (fv == 0)
        out = []; anyspecial = bool(wn.any() or wi.any() or vn.any() or vi.any())
        p = mw * mv[None, :]; p = np.where((sw ^ sv[None, :]) == 1, -p, p); e = ew + ev[None, :]
        for i in range(p.shape[0]):
            sp = None
            if anyspecial:
                wz, vz = (mw[i] == 0) & (xw[i] != 255), (mv == 0) & (xv != 255)
                nan = wn[i] | vn | (wi[i] & vz) | (wz & vi); inf = (wi[i] | vi) & ~nan; neg = (sw[i] ^ sv) == 1
                pi, ni = bool((inf & ~neg).any()), bool((inf & neg).any())
                sp = "nan" if (nan.any() or (pi and ni)) else "+inf" if pi else "-inf" if ni else None
                ok = ~(wn[i] | wi[i] | vn | vi); pp, ee = p[i][ok], e[i][ok]
            else:
                pp, ee = p[i], e[i]
            nz = pp != 0
            if not nz.any():
                out.append((0, 0, sp)); continue
            pp, ee = pp[nz], ee[nz]; lo = int(ee.min()); order = np.argsort(ee, kind="stable"); pp, ee = pp[order], ee[order]
            cuts = np.flatnonzero(np.diff(ee)) + 1; sums = np.add.reduceat(pp, np.concatenate(([0], cuts))); exps = ee[np.concatenate(([0], cuts))]
            N = 0
            for sm, ex in zip(sums.tolist(), exps.tolist()):          # a group of equal exponents: at most 12,288 terms below 2^16, exact in int64
                N += sm << (ex - lo)
            out.append((N, lo - 268, sp))
        return out

    @staticmethod
    def round_to(N, E, prec, emin_lsb, bias_lsb, width):
        """N * 2^E rounded ONCE, to nearest even, to a binary format of `prec` significand bits whose smallest lsb exponent is emin_lsb -> bit pattern (sign zero for an exact zero)"""
        fbits = prec - 1; ebits = width - 1 - fbits; emax = (1 << ebits) - 1
        if N == 0:
            return 0
        s = 1 if N < 0 else 0; m = -N if N < 0 else N
        lsb = max(E + m.bit_length() - prec, emin_lsb); sh = lsb - E
        if sh <= 0:
            q = m << (-sh)
        else:
            q = m >> sh; r = m - (q << sh); h = 1 << (sh - 1)
            if r > h or (r == h and (q & 1)):
                q += 1
        if q >> prec:
            q >>= 1; lsb += 1
        if q >> fbits == 0:
            return (s << (width - 1)) | q                         # subnormal or zero after rounding (signed)
        be = lsb + bias_lsb
        if be >= emax:
            return (s << (width - 1)) | (emax << fbits)           # overflow to infinity
        return (s << (width - 1)) | (be << fbits) | (q & ((1 << fbits) - 1))

    @classmethod
    def f32(cls, N, E):
        return cls.round_to(N, E, 24, -149, 150, 32)

    @classmethod
    def bf16(cls, N, E):
        return cls.round_to(N, E, 8, -133, 134, 16)

    @staticmethod
    def f32_value(bits):
        """finite binary32 bits -> (N, E)"""
        s, e, f = bits >> 31, (bits >> 23) & 255, bits & 0x7FFFFF
        m, x = ((1 << 23) | f, e - 150) if e else (f, -149)
        return (-m if s else m), x

    @classmethod
    def f32_to_bf16(cls, bits):
        """a binary32 result converted to BF16 (round to nearest even): the second rounding of an output path that produces binary32 first"""
        e, f = (bits >> 23) & 255, bits & 0x7FFFFF
        if e == 255:
            return ((bits >> 31) << 15) | (255 << 7) | (0x40 if f else 0)
        N, E = cls.f32_value(bits)
        return cls.round_to(N, E, 8, -133, 134, 16) | (((bits >> 31) << 15) if N == 0 else 0)


SPECIAL32 = {"nan": 0x7FC00000, "+inf": 0x7F800000, "-inf": 0xFF800000}
SPECIAL16 = {"nan": 0x7FC0, "+inf": 0x7F80, "-inf": 0xFF80}


def ulp_err(bits, N, E, ref_bits):
    """|result - exact| in units of the last place of the correctly rounded binary32 `ref_bits` (Fraction); None for a non-finite result or reference"""
    if ((bits >> 23) & 255) == 255 or ((ref_bits >> 23) & 255) == 255:
        return None
    rn, re_ = Oracle.f32_value(bits); ue = max(((ref_bits >> 23) & 255), 1) - 150
    return abs(Fraction(rn) * Fraction(2) ** re_ - Fraction(N) * Fraction(2) ** E) / Fraction(2) ** ue


# ------------------------------------------------------------------ one site
def evaluate_site(wbits, vecs, synth, label):
    """wbits (NROWS, K) uint16 weight rows; vecs (V, K) uint16 captured vectors; synth (V, K) uint16 synthetic vectors -> record with the six variants"""
    import model.pe2.numerics_p41 as M
    K = wbits.shape[1]; blocks = M.uniform_blocks(K, 128); dw = M.decode(wbits)
    acc = {v[0]: dict(n=0, eq32=0, eq16=0, eq16_double=0, sign=0, gt1ulp=0, nonfinite=0, ovf=0, under=0, special=0, ulps=[], rel_max=Fraction(0), refscale_max=Fraction(0)) for v in VARIANTS}
    floor16 = dict(n=0, differs=0); agree = dict(n=0, same=0); pos = []; pos_s = []; defhist = np.zeros(140, np.int64); pairs = {"3_vs_2": [0, 0], "5_vs_4": [0, 0], "2_vs_1": [0, 0, 0]}
    res = {v[0]: [] for v in VARIANTS}; refs32 = []; refs16 = []
    for vi in range(vecs.shape[0]):
        for kind, vb in (("real", vecs[vi]), ("synthetic", synth[vi])):
            dv = M.decode(np.broadcast_to(vb, wbits.shape)); ra, rb = M.maxima(dw), M.maxima(dv)
            orc = Oracle.dot(wbits, vb); o32 = [SPECIAL32[s] if s else Oracle.f32(N, E) for N, E, s in orc]; o16 = [SPECIAL16[s] if s else Oracle.bf16(N, E) for N, E, s in orc]
            mref = M.exact(dw, dv)                                       # the P4.1 model's own exact reference: compared with the oracle, not used as the reference
            for i in range(len(orc)):
                agree["n"] += 1; agree["same"] += int((mref[i][3] if mref[i][3] is not None else mref[i][1]) == o32[i])
            outs = {}
            if kind == "real":
                outs[VARIANTS[0][0]] = (M.arch_a(dw, dv, blocks), None, None)
                for name, arch, W, S, slack in VARIANTS[1:5]:
                    outs[name] = M.arch_b(dw, dv, blocks, ra + slack, rb + slack, W=W, S=S)
                refs32 += o32; refs16 += o16
                d = (ra[:, None] - dw[2]) + (rb[:, None] - dv[2]); defhist += np.bincount(np.clip(d, 0, 139).ravel(), minlength=140)
                for i, (N, E, s) in enumerate(orc):
                    floor16["n"] += 1; floor16["differs"] += int(Oracle.f32_to_bf16(o32[i]) != o16[i])
                    if not s and N:
                        pos.append((E + abs(N).bit_length() - 1) - (int(ra[i]) + int(rb[i]) - 268))
            else:
                name, arch, W, S, slack = VARIANTS[5]; outs[name] = M.arch_b(dw, dv, blocks, ra, rb, W=W, S=S)
                for i, (N, E, s) in enumerate(orc):
                    if not s and N:
                        pos_s.append((E + abs(N).bit_length() - 1) - (int(ra[i]) + int(rb[i]) - 268))
            for name, (bits, ovf, under) in outs.items():
                a = acc[name]; res[name] += [int(b) for b in bits]
                for i, (N, E, s) in enumerate(orc):
                    b = int(bits[i]); a["n"] += 1; a["eq32"] += int(b == o32[i]); b16 = Oracle.f32_to_bf16(b); a["eq16"] += int(b16 == o16[i]); a["eq16_double"] += int(b16 == Oracle.f32_to_bf16(o32[i]))
                    a["special"] += int(s is not None); a["ovf"] += int(bool(ovf[i])) if ovf is not None else 0; a["under"] += int(bool(under[i])) if under is not None else 0
                    if s:
                        continue
                    if ((b >> 23) & 255) == 255:
                        a["nonfinite"] += 1; continue
                    u = ulp_err(b, N, E, o32[i])
                    if u is None:
                        a["nonfinite"] += 1; continue
                    a["ulps"].append(float(u)); a["gt1ulp"] += int(u > 1)
                    rn, re_ = Oracle.f32_value(b); a["sign"] += int((rn < 0) != (N < 0) and rn != 0 and N != 0)
                    if N:
                        err = abs(Fraction(rn) * Fraction(2) ** re_ - Fraction(N) * Fraction(2) ** E)
                        a["rel_max"] = max(a["rel_max"], err / abs(Fraction(N) * Fraction(2) ** E)); a["refscale_max"] = max(a["refscale_max"], err / Fraction(2) ** (int(ra[i]) + int(rb[i]) - 268))
            if kind == "real":
                b1, b2, b3, b4, b5 = (outs[VARIANTS[j][0]][0] for j in range(5))
                for i in range(len(orc)):
                    pairs["3_vs_2"][0] += 1; pairs["3_vs_2"][1] += int(b3[i] != b2[i]); pairs["5_vs_4"][0] += 1; pairs["5_vs_4"][1] += int(b5[i] != b4[i])
                    pairs["2_vs_1"][0] += 1; pairs["2_vs_1"][1] += int(b2[i] == o32[i] and b1[i] != o32[i]); pairs["2_vs_1"][2] += int(b1[i] == o32[i] and b2[i] != o32[i])
    def fin(a):
        u = np.array(a.pop("ulps")) if a["ulps"] else np.zeros(1)
        return dict(a, frac_correctly_rounded_binary32=a["eq32"] / max(a["n"], 1), frac_equal_bf16_once_rounded=a["eq16"] / max(a["n"], 1), frac_equal_bf16_of_rounded_binary32=a["eq16_double"] / max(a["n"], 1),
                    ulp_mean=float(u.mean()), ulp_p99=float(np.percentile(u, 99)), ulp_max=float(u.max()), rel_max=float(a["rel_max"]), refscale_max=float(a["refscale_max"]), finite_compared=int(len(u)))
    q = lambda x: dict(n=len(x), min=int(min(x)), p01=float(np.percentile(x, 1)), p50=float(np.percentile(x, 50)), p99=float(np.percentile(x, 99)), max=int(max(x))) if x else dict(n=0)
    hd = hashlib.sha256()
    for name in sorted(res):
        hd.update(np.array(res[name], dtype=np.uint32).tobytes())
    return dict(site=label, K=K, k_blocks=len(blocks), rows=int(wbits.shape[0]), vectors=int(vecs.shape[0]), variants={k: fin(a) for k, a in acc.items()},
                bf16_double_rounding_floor=dict(floor16, what="exact -> binary32 -> BF16 differs from exact -> BF16 (a correctly rounded binary32 result cannot do better)"),
                oracle_vs_p41_exact=agree, pairs=dict(slack_changes_result_3_vs_2=pairs["3_vs_2"], slack_changes_result_5_vs_4=pairs["5_vs_4"], b_correct_where_a_not__a_correct_where_b_not=pairs["2_vs_1"][1:], n=pairs["2_vs_1"][0]),
                result_position_bits_relative_to_reference_scale=dict(real=q(pos), synthetic=q(pos_s), what="exponent of the leading bit of the exact result minus (ra + rb - 268), the exponent of one unit of the product of two reference-binade lsbs; the largest term is below +16"),
                deficit_histogram=dict(counts=defhist.tolist(), what="per term of the real operands: (ra - ea) + (rb - eb) at exact references; a term is truncated when its deficit exceeds S and loses (deficit - S) bits; slack of one binade per reference adds 2"),
                results_sha256=hd.hexdigest()), res, refs32, refs16


def synthetic_like(vbits, rng):
    """Gaussian vectors scaled to each captured vector's root mean square, rounded to BF16 (via torch-free arithmetic): bit patterns"""
    v = bf16_to_float(vbits); rms = np.sqrt((v.astype(np.float64) ** 2).mean(axis=1, keepdims=True))
    g = (rng.standard_normal(v.shape) * rms).astype(np.float32)
    return float_to_bf16(g)


def bf16_to_float(bits):
    return (np.asarray(bits, dtype=np.uint16).astype(np.uint32) << 16).view(np.float32)


def float_to_bf16(x):
    """binary32 array -> BF16 bit patterns, round to nearest even (finite values)"""
    u = np.asarray(x, dtype=np.float32).view(np.uint32).astype(np.uint64)
    r = (u + 0x7FFF + ((u >> 16) & 1)) >> 16
    return r.astype(np.uint16)


# ------------------------------------------------------------------ commands
def selftest():
    rng = np.random.default_rng(1); ok = True
    for K, scale in ((300, 1.0), (1000, 1e-3), (130, 1e20)):
        w = float_to_bf16((rng.standard_normal((16, K)) * scale).astype(np.float32)); v = float_to_bf16((rng.standard_normal((3, K)) * (10 ** rng.uniform(-3, 3, (3, 1)))).astype(np.float32))
        v[0, :5] = [0x0000, 0x8000, 0x0001, 0x807F, 0x0080]                    # zeros and subnormals
        rec, res, r32, r16 = evaluate_site(w, v, synthetic_like(v, rng), f"selftest K={K}")
        a = rec["oracle_vs_p41_exact"]; ok &= a["n"] == a["same"]
        for name in ("2_B_w56s24_exact", "4_B_w64s32_exact"):
            ok &= rec["variants"][name]["ulp_max"] <= 1.0
        # the oracle against float64 where float64 is exact enough: BF16 products of small K
        x = bf16_to_float(w[:, :4]).astype(np.float64) @ bf16_to_float(v[1, :4]).astype(np.float64)
        o = [Oracle.f32(N, E) for N, E, s in Oracle.dot(w[:, :4], v[1, :4])]; ok &= all(np.float32(x[i]).view(np.uint32) == o[i] for i in range(16))
        print(rec["site"], "oracle == P4.1 exact:", a, {k: (round(vv["frac_correctly_rounded_binary32"], 4), round(vv["frac_equal_bf16_once_rounded"], 4), vv["ulp_max"]) for k, vv in rec["variants"].items()}, rec["bf16_double_rounding_floor"]["differs"])
    # rounding corners of the two formats
    T = [(1, 0, 0x3F800000, 0x3F80), ((1 << 24) + 1, 0, 0x4B800000, 0x4B80), ((1 << 24) + 3, 0, 0x4B800002, 0x4B80), (3, -150, 0x00000002, 0x0000), (1, -134, 0x00008000, 0x0000), (3, -134, 0x00018000, 0x0002), (-1, -200, 0x80000000, 0x8000),
         (0x1FF, 120, 0x7F800000 if False else Oracle.f32(0x1FF, 120), 0x7F80), (0xFF, 120, Oracle.f32(0xFF, 120), 0x7F7F), (0x181, 0, 0x43C08000, 0x43C0), (0x183, 0, 0x43C18000, 0x43C2), (0x101, 0, 0x43808000, 0x4380), (0x103, 0, 0x43818000, 0x4382)]
    for N, E, e32, e16 in T:
        g32, g16 = Oracle.f32(N, E), Oracle.bf16(N, E)
        if (g32, g16) != (e32, e16):
            ok = False; print("ROUNDING CORNER FAILS", N, E, hex(g32), hex(e32), hex(g16), hex(e16))
    import struct
    for _ in range(2000):                                                       # Oracle.f32 against the platform's own conversion of an exactly representable binary64
        m = int(rng.integers(1, 1 << 52)); e = int(rng.integers(-200, 100)); neg = bool(rng.integers(0, 2)); val = float(m) * 2.0 ** e * (-1 if neg else 1)
        want = struct.unpack("<I", struct.pack("<f", val))[0] if abs(val) < 3.4028235677973366e38 else None
        if want is not None and Oracle.f32(-m if neg else m, e) != want:
            ok = False; print("f32 FAILS", m, e)
    print("selftest", "PASS" if ok else "FAIL"); return ok


def capture():
    # this machine's scipy has a shared object the present OS refuses to load; transformers imports scipy only for optional features that the forward pass does not use.
    # The two optional packages are masked for this process (recorded in capture.json); nothing is changed in the installation.
    sys.modules["scipy"] = None; sys.modules["sklearn"] = None
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    os.makedirs(BUILD, exist_ok=True); t0 = time.time(); inp = json.load(open(os.path.join(RES, "inputs.json")))
    dev = "mps" if torch.backends.mps.is_available() and "--cpu" not in sys.argv else "cpu"
    tok = AutoTokenizer.from_pretrained(MODEL, revision=REV, cache_dir=os.path.join(BUILD, "hf"), local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(MODEL, revision=REV, cache_dir=os.path.join(BUILD, "hf"), local_files_only=True, torch_dtype=torch.bfloat16, low_cpu_mem_usage=True).to(dev).eval()
    t_load = time.time() - t0; bits = lambda t: t.detach().to("cpu").contiguous().view(torch.int16).numpy().astype(np.uint16)
    sites = [(L, op, parent) for L in LAYERS for op, parent in OPS]; mods = {(L, op): getattr(getattr(model.model.layers[L], parent), op) for L, op, parent in sites}
    grab = {}; hooks = [m.register_forward_pre_hook(lambda mod, args, key=key: grab.__setitem__(key, args[0])) for key, m in mods.items()]
    vecs = {k: [] for k in mods}; seqs = []; t_fwd = 0.0
    for s in inp["sequences"]:
        ids = tok(s["text"], return_tensors="pt", truncation=True, max_length=inp["max_tokens"]).input_ids; n = ids.shape[1]; pos = [(n * j) // 5 for j in (1, 2, 3, 4)]
        t1 = time.time()
        with torch.no_grad():
            model(ids.to(dev))
        if dev == "mps":
            torch.mps.synchronize()
        t_fwd += time.time() - t1
        for k in mods:
            x = grab[k]; assert x.dtype == torch.bfloat16 and x.shape[1] == n, (x.dtype, x.shape)
            vecs[k].append(bits(x[0, pos, :]))
        seqs.append(dict(id=s["id"], name=s["name"], tokens=int(n), positions=pos, text_sha256=hashlib.sha256(s["text"].encode()).hexdigest()))
    for h in hooks:
        h.remove()
    out = {}; meta = []
    for (L, op), m in mods.items():
        W = m.weight; assert W.dtype == torch.bfloat16
        N, K = W.shape; rows = [(i * N) // NROWS for i in range(NROWS)]
        out[f"w_{L}_{op}"] = bits(W[rows, :]); out[f"v_{L}_{op}"] = np.concatenate(vecs[(L, op)], 0); meta.append(dict(layer=L, op=op, N=int(N), K=int(K), bias=m.bias is not None))
    p = os.path.join(BUILD, "capture.npz"); np.savez(p, **out)
    rec = dict(model=MODEL, revision=REV, device=dev, torch=torch.__version__, optional_packages_masked=["scipy", "sklearn"], dtype="bfloat16", seconds_load=round(t_load, 1), seconds_forward=round(t_fwd, 1), sequences=seqs, sites=meta, capture_sha256=sha(p), capture_bytes=os.path.getsize(p),
               time=time.strftime("%Y-%m-%dT%H:%M:%S"))
    json.dump(rec, open(os.path.join(RES, "capture.json"), "w"), indent=1); print(json.dumps({k: v for k, v in rec.items() if k not in ("sequences", "sites")}), [s["tokens"] for s in seqs])


def evaluate():
    cap = json.load(open(os.path.join(RES, "capture.json"))); z = np.load(os.path.join(BUILD, "capture.npz")); assert sha(os.path.join(BUILD, "capture.npz")) == cap["capture_sha256"]
    os.makedirs(os.path.join(RES, "sites"), exist_ok=True); rng = np.random.default_rng(SEED); summ = []; allres = {}
    for m in cap["sites"]:
        lab = f"L{m['layer']}_{m['op']}"; out = os.path.join(RES, "sites", lab + ".json"); w, v = z[f"w_{m['layer']}_{m['op']}"], z[f"v_{m['layer']}_{m['op']}"]; syn = synthetic_like(v, rng)   # the generator is advanced for every site, done or not
        if os.path.exists(out):
            summ.append(json.load(open(out))); continue
        t0 = time.time(); rec, res, r32, r16 = evaluate_site(w, v, syn, lab); rec.update(layer=m["layer"], op=m["op"], N=m["N"], seconds=round(time.time() - t0, 1), dot_products_real=len(r32))
        np.savez_compressed(os.path.join(BUILD, f"results_{lab}.npz"), ref32=np.array(r32, np.uint32), ref16=np.array(r16, np.uint16), **{k: np.array(x, np.uint32) for k, x in res.items()})
        json.dump(rec, open(out, "w"), indent=1); summ.append(rec)
        print(lab, rec["seconds"], "s", {k: round(x["frac_correctly_rounded_binary32"], 4) for k, x in rec["variants"].items()}, flush=True)
    json.dump(dict(sites=[s["site"] for s in summ], dot_products=sum(s["dot_products_real"] for s in summ), configurations=sum(len(s["variants"]) for s in summ), seconds=round(sum(s["seconds"] for s in summ), 1)),
              open(os.path.join(RES, "summary.json"), "w"), indent=1)


if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else ""
    sys.exit(0 if {"selftest": selftest, "capture": capture, "eval": evaluate}[c]() in (None, True) else 1)
