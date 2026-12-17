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
