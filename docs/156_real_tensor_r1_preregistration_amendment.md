# 156. Real-tensor evaluation R1 (Qwen3-8B): amendment of the preregistration, recorded before the first numerical execution

> Status: AMENDMENT of docs/141 section 3, required by the owner (docs/149 item 8) and by the architecture handoff (`aix-arch` `d6361702`, docs/70: AE-7, AE-8, CF-6). Committed BEFORE the first forward pass and before any dot product of the evaluation is computed. docs/141 is not edited; where the two differ this document governs. The model, its pinned revision, the sites, the samples, the six variants per site and every resource limit are UNCHANGED: one model family; four layers; eight sequences of at most 512 tokens; 96 configurations; 249,856 dot products (limit 250,000); download at most 25 GB; peak storage at most 60 GB; at most four GPU-hours; no paid or cloud compute. The software evaluation of W = 64 / S = 32 authorizes no W = 64 RTL.

## 1. Prerequisites (checked before release)

| prerequisite | state |
|---|---|
| storage | 64.3 GiB free after the authorized cleanup (docs/155); download 16.4 GB; working files below 1 GB |
| model revision, licence | `Qwen/Qwen3-8B` at `b968826d9c46dd6066d109eabc6255188de91218`, Apache-2.0, not gated; downloaded without credentials into `build/pe2_rt/hf` (not version-controlled) |
| toolchain | Python 3.11.4, PyTorch 2.6.0 (Metal backend), transformers 4.51.3, numpy 2.1.3 |
| local compute | Apple M2 Max, 32 GB; no cloud |

## 2. What is added (same dot products, same 96 configurations, no additional configuration)

**A-7a binary32 comparison (as preregistered).** Each variant's binary32 result against the exact value rounded ONCE to binary32.

**A-7b BF16 comparison (new).** Each variant's binary32 result converted to BF16 (round to nearest even), against the exact value rounded ONCE to BF16 directly from the exact sum (not the binary32 reference converted). Reported per site and variant, and aggregated per operator type (`q_proj`, `o_proj`, `up_proj`, `down_proj`) for A and for B.

**A-7c the double-rounding floor (new), reported separately.** The fraction of dot products for which exact -> binary32 -> BF16 differs from exact -> BF16: the mismatch a correctly rounded binary32 result still has after conversion. A variant's BF16 mismatch rate is to be read against this floor. Also reported: each variant's agreement with the converted binary32 reference. No statement that architecture A's errors are invisible after BF16 conversion is made in advance; the measured rates are the result.

**A-8 position against the reference scale (new).** Per dot product, the exponent of the leading bit of the exact result minus `ra + rb - 268` (the reference scale: the exponent of the product of the two reference binades' unit; the largest possible term lies below +16, the window's least significant bit at -S): distribution (minimum, 1st, 50th, 99th percentile, maximum) per site, for the real and the synthetic operands; and each variant's maximum absolute error in units of 2^(ra + rb - 268). The per-term deficit histogram (the preregistered "distribution of the engine's own truncation") is kept.

## 3. Reference, implementation, determinism

| | |
|---|---|
| independent high-precision reference | `tools/pe2_rt.py` class `Oracle`: every BF16 operand decoded to sign, 8-bit significand and exponent; the dot product formed as one exact integer (Python integers of unbounded precision) times a power of two; rounded once to binary32 and, separately, once to BF16 (nearest, ties to even, gradual underflow, overflow to infinity). It shares no code with the window model. Its binary32 result is additionally COMPARED with the exact reference inside `model/pe2/numerics_p41.py`, and the agreement count is reported; a disagreement would be reported, not resolved silently |
| variants 1 to 5 and 6 | `model/pe2/numerics_p41.py`, version pe2-n1.0, unchanged (the model of P4.1). It predates `aix-arch` `numerics_ref` 2.0; its agreement with that reference (AE-14) is NOT established and is not part of this evaluation |
| operand capture | forward passes of the unmodified model in bfloat16; the input of each evaluated linear operator captured by a forward pre-hook at four token positions; weights and activations taken as BF16 bit patterns |
| synthetic control | Gaussian vectors, generator `numpy.random.default_rng(20261217)`, drawn site by site in the fixed order of sites, scaled to each captured vector's root mean square, rounded to BF16 |
| self-test (no model) | `python3 tools/pe2_rt.py selftest`: the same code on small random BF16 tensors, rounding corner cases of both formats, the oracle against the platform's binary32 conversion; PASS before this amendment was committed. It is not part of the evaluation |
| execution | `python3 tools/pe2_rt.py capture`, then `python3 tools/pe2_rt.py eval`; each once. Per-site records `results/pe2_rt/sites/*.json`; per-dot-product result patterns in `build/pe2_rt/results_*.npz` with their sha256 in the records |

## 4. Reporting rules (unchanged in substance, restated)

Per site, not averaged across sites where a criterion is concerned. Q-a, Q-b and Q-c of docs/141 are evaluated on the binary32 metrics as preregistered and are, in addition, reported on the BF16 metrics; they are inputs to the architecture review, not acceptance. To be stated in the report: the actual K covered (4,096 and 12,288); NOT covered: K above 12,288 (including K near 30,000), attention score and value products (activation x activation), contexts above 512 tokens, the embedding and output head, any second model family. No model-level accuracy or perplexity statement follows from sampled dot products. If the model cannot be run in bfloat16 on the local machine within the limits, the evaluation stops and the blocker is reported.
