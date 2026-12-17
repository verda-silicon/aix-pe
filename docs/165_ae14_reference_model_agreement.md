# 165. AE-14: agreement of the `aix-pe` numerical model with the `aix-arch` numerical reference 2.0 (preregistration, then results)

> Status: sections 1 to 6 are the PREREGISTRATION, committed BEFORE any configuration is executed. Section 7 (results) is added afterwards. Authorization: docs/161 item 4. SOFTWARE ONLY: no RTL, no solver, no synthesis, no model download, no GPU, no new activation capture, no new samples. `aix-arch` is a read-only source and is not modified; no normative semantics is changed on either side to force agreement. AE-14 is not closed here if an applicable discrepancy remains; closing it is the owner's decision in any case.

## 1. What is compared

| side | implementation | pinned as |
|---|---|---|
| reference | `aix-arch` `model/aixv2/numerics_ref.py` (REFERENCE_VERSION "2.0": independent oracle; `arch_a_dot` / `gemm_arch_a`, normative A; `arch_b_dot`, `LogicalProductB`, `gemm_arch_b`, `convert_b`, experimental B with explicit invalid statuses) and the module it imports, `model/aixv2/numerics.py` (`fixwin(strict=True)`, `tiled`, `round_f32`, `f32_to_bf16`) | repository `aix-arch`, commit `7c0ae46a54de9aa15359826a5c056bc6af00823c` (branch `arch/pe2-product-accumulation-adr`); blobs `05ce671f3cb435f461378dc0507c4878572a723f` and `7ff8814427069842b9a0ddb16ce951940ee8a156` (both last changed in `3cacf604`, the commit that introduced reference 2.0). Extracted with `git show` into `build/pe2_ae14/ref` and imported from there, byte-identical, blob ids verified at every run (`results/pe2_ae14/reference.json`) |
| model under test | `aix-pe` `model/pe2/numerics_p41.py`, version pe2-n1.0, unchanged: `arch_a`, `arch_b`, `exact` (the model of P4.1 and of R1) | this repository's HEAD; unchanged since P4.1 |
| arbiter | the independent oracle of R1 (`tools/pe2_rt.py` `Oracle`: exact integers, one rounding to binary32, one to BF16), which shares code with neither side; where the two sides disagree on a valid input, the exact value says which is the correctly rounded one, and the semantics text of each side says which is the intended one |

Semantics of the reference, as read from the pinned files (the comparison tests them; this is the expectation): A = per K-block of at most 128 terms one (48, 24) window on the block's own maxima and one rounding, blocks added in binary32 in k order starting from +0, EXCEPT that a product of a single block returns the block's result itself; B = one (W, S) window on supplied references, one rounding, `InvalidReference` (no result) for a reference outside 1 to 254, a reference below an operand's exponent, or K above 32,768; block-executed B with statuses OK, INVALID_REF_MISSING, INVALID_REF_FORMAT, INVALID_REF_UNDERESTIMATE, INVALID_K_EXTENT, ABORTED; an accumulator of exactly zero converts to +0 and a non-zero value that rounds to zero keeps its sign.

## 2. Matrix (120 configuration executions at most)

| block | executions | inputs | compared |
|---|---|---|---|
| R1 | 96 = 16 sites x 6 variants | the EXISTING R1 operands: `build/pe2_rt/capture.npz` (sha256 `9959d4f2d40d403f38749e220012d40a5940a03fc0427ea1b1cc8fd1bcda0c0f`, as recorded in `results/pe2_rt/capture.json`), 249,856 dot products of real operands, and the synthetic vectors of variant 6 regenerated with R1's generator and seed; the EXISTING R1 results of pe2-n1.0 (`build/pe2_rt/results_<site>.npz`, checked against the sha256 in each site record) | for every dot product and variant: the reference's result against the stored pe2-n1.0 result, bit for bit in binary32; both converted to BF16 (the reference's `f32_to_bf16` against R1's conversion); the reference's oracle against R1's oracle in binary32 and in BF16 (once-rounded). References: exact maxima and one binade above, computed by each side from the same operands and asserted equal |
| edge | 16 directed configurations (section 3), new small operands from fixed seeds | constructed | as above plus partition, order, signed zero, ties, and invalid-input semantics |
| development, failed, contingency | at most 8 | random tensors (development); a repetition of an edge configuration that ended in a tool error | counted |

If the capture file or a stored result file is missing or does not match its recorded sha256, the R1 block STOPS and the limitation is reported; no other samples are substituted.

## 3. The sixteen directed configurations

| # | name | content |
|---|---|---|
| E01 | zeros | all-zero and signed-zero operands, K = 1 to 300 |
| E02 | exact cancellation | sums exactly zero with non-zero terms, cancelling across blocks and inside a block, both sign orders |
| E03 | subnormal operands | BF16 subnormals, alone and against large operands |
| E04 | binary32 underflow | products far below the smallest binary32 subnormal: zero and subnormal results and the sign of zero |
| E05 | binary32 overflow | results at and beyond the binary32 range; block results that overflow under A |
| E06 | special operands | NaN, both infinities, infinity times zero, in one block and across blocks |
| E07 | K partition | K = 1, 2, 127, 128, 129, 255, 256, 257, 1000 in k order |
| E08 | B partition and order | non-uniform block lengths, forward, reverse and random block order: block-executed reference = one-shot reference = pe2-n1.0 |
| E09 | dynamic range | exponents spread over 80 binades: truncation below the window, both signs |
| E10 | rounding ties | sums exactly half-way between binary32 values and between BF16 values, and beside them |
| E11 | maximum accumulation | every term the largest product, up to K = 32,768 |
| E12 | slack range | valid references 0 to 9 binades above the maxima, row and column different |
| E13 | INVALID: underestimate | a reference below an operand's exponent |
| E14 | INVALID: reference format | a reference outside 1 to 254 |
| E15 | INVALID: K extent | K = 32,769; a block longer than 128 |
| E16 | one block; missing references | one block with its own maxima (B = A = today's block); a multi-block product without references |

## 4. Criteria, fixed now

| | criterion | scope |
|---|---|---|
| C-1 | binary32 results bit-identical, reference against pe2-n1.0, for A, B56/24 exact, B56/24 with one bit of slack, B64/32 exact, B64/32 with slack, on every valid input | R1 (all 249,856 x 5, and variant 6), E01 to E12, E16 |
| C-2 | BF16: both sides' results converted to BF16 are identical (and the two conversion functions agree on every result) | the same |
| C-3 | the exact references agree: the reference's oracle, R1's oracle and pe2-n1.0's `exact`, in binary32; the first two also in once-rounded BF16 | the same |
| C-4 | K-block partition and reduction order: A as in C-1 at every K of E07; B independent of partition and order (E08) | E07, E08 |
| C-5 | rounding and signed zero: included in C-1 on E01, E02, E04, E10 | |
| C-6 | invalid-reference and arithmetic-safety semantics: for every input the reference declares invalid, pe2-n1.0 produces no result, or signals the same condition | E13 to E16 |

Outcome of a configuration: AGREES (no difference of any kind); DISCREPANCY (a numerical difference on a valid input: C-1 to C-5); SEMANTIC GAP (the reference has no result and pe2-n1.0 returns one or lacks the notion: C-6); ERROR (did not run). Every discrepancy is recorded with its operands' case label and both bit patterns; the first forty per configuration are kept in the ledger.

**Expectation, stated before execution so that it cannot be adjusted afterwards.** By reading: C-6 will NOT hold. pe2-n1.0 is an arithmetic model; it has an underestimate flag but no reference-format check, no K-extent check and no notion of a missing reference set, and it returns a bit pattern where the reference has no result. A difference in the sign of a zero result for single-block products under A is possible (the reference returns a single block's result itself; pe2-n1.0 adds it to +0). Whether C-1 holds on the R1 operands is not known.

**Closure rule.** AE-14 asks for bit-for-bit agreement "for B (valid products and every invalid status) and with `gemm_arch_a` for A". It can be proposed for closure only if C-1 to C-6 all hold. If any applicable discrepancy or gap remains, AE-14 stays OPEN and the report says exactly which part agrees and which does not. Nothing is changed in either model under this authorization.

## 5. Execution

`python3 tools/pe2_ae14.py setup` (extraction; no configuration); `dev` (one development configuration on random tensors); `edge` (the sixteen, each once); `r1` (the ninety-six, each once; ten worker processes, CPU only; estimated 30 minutes). Ledger `results/pe2_ae14/ledger.jsonl`: a planned line before and a result line after every configuration; a configuration name is never executed twice; a failed execution is recorded and counted, and its repetition, if any, is a contingency execution under a new name.

## 6. Limits stated in advance

Agreement on these inputs is agreement on these inputs: 249,856 real dot products at K = 4,096 and 12,288, and sixteen directed families. It is not a proof of equivalence of the two programs. The reference's B is "experimental, not normative"; agreeing with it does not make B normative. No RTL is involved: this says nothing about any hardware. The shard-reduction rules of the reference (`reduce_shards`, a proposal of `aix-arch` docs/65) are outside the comparison: pe2-n1.0 has no counterpart.

## 7. RESULTS (added after execution; sections 1 to 6 unchanged)

**113 of 120 configuration executions used: 96 R1, 16 edge, 1 development; no failed execution, no contingency used.** Ledger `results/pe2_ae14/ledger.jsonl`. The R1 inputs were reproduced exactly: the capture file's sha256 and the sha256 of every site's stored results matched their records; the synthetic vectors were regenerated with R1's generator and reproduce R1's variant-6 results bit for bit. No sample was substituted. CPU only, 2,596 s wall clock with ten processes; no GPU, no download.

### 7.1 R1 operands: complete agreement

| variant | dot products | binary32 identical, reference 2.0 against pe2-n1.0 | BF16 identical | reference declares invalid |
|---|---|---|---|---|
| A (blocks of 128, W = 48 / S = 24, binary32 combination) | 249,856 | **249,856** | 249,856 | 0 |
| B W = 56 / S = 24, exact references | 249,856 | **249,856** | 249,856 | 0 |
| B W = 56 / S = 24, one bit of slack | 249,856 | **249,856** | 249,856 | 0 |
| B W = 64 / S = 32, exact references | 249,856 | **249,856** | 249,856 | 0 |
| B W = 64 / S = 32, one bit of slack | 249,856 | **249,856** | 249,856 | 0 |
| synthetic control, B W = 56 / S = 24 | 249,856 | **249,856** | 249,856 | 0 |

All 96 configurations AGREE. The reference's oracle equals R1's oracle for all 249,856 real dot products, in binary32 and in once-rounded BF16. **Consequence for R1: every number of docs/157 is also what `aix-arch` reference 2.0 computes on those operands**, for A, for both B widths, with exact references and with one bit of slack, in both output formats. (At K = 4,096 and 12,288 every product has more than one block, so the single-block difference of 7.2 does not arise.)

### 7.2 Directed configurations

| configuration | outcome | detail |
|---|---|---|
| E01 zeros; E02 exact cancellation; E06 special operands; E07 K partition; E09 dynamic range; E10 rounding ties; E11 maximum accumulation (to K = 32,768) | AGREES | 4,245 variant comparisons identical in binary32 and BF16; the three exact references agree on all 849 elements |
| E08 B partition and order | AGREES | 288 elements: block-executed reference (non-uniform block lengths; forward, reverse and random order) = one-shot reference = pe2-n1.0, at both widths |
| E12 slack range (0 to 9 binades, row and column different) | AGREES | 384 of 384 |
| **E03 subnormal operands, E04 binary32 underflow** | **DISCREPANCY (numerical), one cause** | 45 results, ALL of them architecture A with a SINGLE block (K <= 128) whose exact value is negative and rounds to zero: **reference 2.0 returns -0 (`80000000`), pe2-n1.0 returns +0.** The reference returns a single block's converted result itself; pe2-n1.0 adds every block result to +0, and (+0) + (-0) = +0 in binary32. The exact value correctly rounded is -0, so the reference is the correctly rounded one. For two or more blocks both models start from +0 and agree (E04 at K = 129: no difference). All B variants agree on the same inputs. No other numerical difference exists anywhere in the campaign |
| E05 binary32 overflow | AGREES on every valid input (212 of 212); 88 inputs are INVALID in the reference | the one-bit-slack variants at operands whose exact maximum exponent is 254: the reference at 255 is outside 1 to 254 and has no result; pe2-n1.0 computes one. This is the gap of E14, met here by construction of the case. (The ledger labels the configuration DISCREPANCY because the tool did not mark these records as semantic; there is no numerical difference in it) |
| E13 INVALID: underestimate | SEMANTIC GAP, partly signalled | 24 of 24: the reference has NO result (`InvalidReference`); pe2-n1.0 returns a bit pattern, computed with saturated deficits as the existing datapath would, and SETS its underestimate flag in all 24 |
| E14 INVALID: reference format | SEMANTIC GAP | 40 of 40: the reference has no result for a reference of 0, 255 or beyond; pe2-n1.0 has no format check and returns a bit pattern, no flag |
| E15 INVALID: K extent | SEMANTIC GAP | K = 32,769 and blocks longer than 128: the reference has no result (`INVALID_K_EXTENT`); pe2-n1.0 has no K-extent check |
| E16 one block; missing references | AGREES on values (45 of 45: B with one block's own maxima = A = pe2-n1.0); SEMANTIC GAP for the missing reference set | a multi-block product without references is `INVALID_REF_MISSING` in the reference; pe2-n1.0 has no notion of a missing reference set |

### 7.3 Criteria

| | result |
|---|---|
| C-1 binary32 identity on valid inputs | **HOLDS on all R1 operands (1,499,136 comparisons) and on E01, E02, E05 to E12, E16. FAILS on 45 directed results: architecture A, single block, negative underflow to zero (sign of zero)** |
| C-2 BF16 identity | the same: holds everywhere except those 45 (the BF16 values are -0 against +0) |
| C-3 exact references | HOLDS everywhere: the three oracles agree on every element, binary32 and BF16 |
| C-4 K-block partition and reduction order | HOLDS (E07, E08), subject to the single-block case of C-1 |
| C-5 rounding and signed zero | rounding: holds, ties included (E10). Signed zero: holds for B and for A with two or more blocks; FAILS for A with a single block (above) |
| C-6 invalid-reference and arithmetic-safety semantics | **DOES NOT HOLD**, as expected in section 4: pe2-n1.0 is an arithmetic model without validity statuses. Underestimate: flagged but a value is returned. Reference format, K extent, missing references: not represented |

### 7.4 Disposition of AE-14 as it stands

**AE-14 is NOT closed.** What can be said exactly:

- VALID products, B: pe2-n1.0 is bit-identical to reference 2.0 on everything compared, in binary32 and BF16, at both candidate widths, with and without slack, for every partition and order tried.
- Architecture A: bit-identical for two or more K-blocks (all of R1); **differs for a single block whose result is a negative zero** (pe2-n1.0: +0; reference and exact value: -0). pe2-n1.0's `arch_a` is the deviating side. Nothing is changed in either model here.
- INVALID statuses ("every invalid status" of AE-14): pe2-n1.0 does not implement them; it is not a model of the consumer's validity rules. This part of AE-14 cannot be met by pe2-n1.0 as it is.

Open for the owner: (1) whether the R1 results may now be cited against reference 2.0 (the evidence of 7.1 says they are the same numbers on the R1 operands); (2) whether pe2-n1.0 should be corrected for the single-block sign of zero and extended with the validity statuses in a new model version (a model change, with its own agreement record), or retired in favour of importing the reference; (3) whether AE-14 is to be split into its numerical part and its validity part. No normative semantics was changed on either side; `aix-arch` was read only.

Limits: agreement on these inputs, not a proof of equivalence of the two programs; software only; the shard-reduction rules of the reference were not compared.
