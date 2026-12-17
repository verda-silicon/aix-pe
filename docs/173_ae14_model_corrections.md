# 173. AE-14: versioned corrections of the `aix-pe` software numerical model (pe2-n2.0), directed regression and compatibility (preregistration, then results)

> Status: sections 1 to 5 are the PREREGISTRATION, committed BEFORE any configuration is executed (the new model file was imported once to check that it loads; nothing was computed). Section 6 (results) is added afterwards. Authorization: docs/170 item 4. SOFTWARE ONLY. No model download, no activation capture, no full R1 rerun, no numerical exploration. **The original R1 evidence (docs/157, `results/pe2_rt/`) and the original AE-14 evidence (docs/165, `results/pe2_ae14/`) are preserved unchanged; pe2-n1.0 (`model/pe2/numerics_p41.py`) is not edited.** `aix-arch` is read only (the reference copy extracted for docs/165 is reused, blob ids verified). AE-14 remains partial until the corrections are reviewed; this document does not close it.

## 1. The corrected model: `model/pe2/numerics_n2.py`, VERSION "pe2-n2.0"

The PE keeps its OWN model; it does not call the architecture reference. Version 2.0 uses the window arithmetic, rounding and special-value rules of pe2-n1.0 through that file's functions (the part shown bit-identical to the reference on the R1 operands) and adds or changes:

| # | correction (owner's list) | in pe2-n2.0 |
|---|---|---|
| 1 | single-block negative-zero underflow under Architecture A | a product of ONE K-block returns the block's own converted result (a negative value that rounds to zero is -0). For two or more blocks: unchanged (binary32 additions in k order from +0) |
| 2 | missing-reference semantics | `INVALID_REF_MISSING`: a product of more than one K-block without a reference set. One block without references is legal: its own maxima (today's block) |
| 3 | invalid-reference semantics | `INVALID_REF_FORMAT`: a reference outside 1 to 254 or a vector of the wrong length. `INVALID_REF_UNDERESTIMATE`: a reference below the effective exponent of an operand it bounds, detected at the first K-block (in execution order) that contains such an operand |
| 4 | illegal K-extent semantics | `INVALID_K_EXTENT`: a K-block of fewer than 1 or more than **KMAX = 128** terms; a product of more than **KPRODUCT_MAX = 32,768** terms (a candidate, not an approved contract); a product of no block. Two different limits, checked separately. Under A: a K-block outside 1 to KMAX |
| 5 | no-successful-result behaviour | an invalid product has `result = None`: no bit pattern, no partial result, no value beside a flag (pe2-n1.0 returned a value with an underestimate flag) |

**Semantic outcomes, not hardware encodings.** The five names say what happened to a product. How a PE reports each (refusal at acceptance, a completion outcome, a fault) is the contract question of docs/172; no code, width or signal is defined here. The check order (format at the start; then per block in execution order: K extent, missing references, underestimate; the first failure decides) is that of the reference's block-executed product and is part of what is compared.

## 2. Matrix (24 configuration executions at most; 20 planned)

| block | executions | content | compared with |
|---|---|---|---|
| directed regression | 16: `R01` to `R16` | the SAME operand constructions and seeds as the families E01 to E16 of docs/165 (zeros; exact cancellation; subnormal operands; binary32 underflow; overflow; special operands; K partition; B partition and order; dynamic range; rounding ties; maximum accumulation to K = 32,768; slack range; underestimate, with a case detected only at the last block; reference format; K extent, including K = 32,768 legal and 32,769 illegal, and blocks of 129; one block and missing references) | the pinned reference 2.0 at PRODUCT level (`gemm_arch_a`, `gemm_arch_b`): the OUTCOME NAME of every product; for OK products every binary32 result bit for bit and its BF16 conversion; the reference's oracle against R1's oracle |
| oracle | 1: `R17` | single-block products under A whose exact value is a non-zero value below the binary32 range, both signs, K = 1 to 128 | the INDEPENDENT oracle of R1 (the correctly rounded value decides the sign of zero); pe2-n1.0 and the reference shown beside it |
| compatibility | 2: `compat_L35_down_proj`, `compat_L0_q_proj` | pe2-n2.0 on the EXISTING R1 operands of two of the sixteen sites (the one with the largest errors, K = 12,288; and a K = 4,096 site), all five real-operand variants, every dot product of the site | the STORED R1 results of pe2-n1.0 (which docs/165 showed equal to the reference): identical bits and outcome OK expected, because every R1 product has more than one block and valid references. Two sites are a compatibility check, not an R1 rerun |
| development | 1 | random tensors | reference |
| contingency | 4 | a repetition, under a new name, of a configuration that ended in a tool error | |

If the R1 capture or a stored result file does not match its recorded sha256, the compatibility block stops; no other samples are used.

## 3. Criteria, fixed now

| | criterion |
|---|---|
| N-1 | outcome names equal, pe2-n2.0 against the reference, for every product of R01 to R16 |
| N-2 | for every product that is OK on both sides: binary32 results bit-identical and BF16 conversions identical (this includes the 45 single-block zero-sign cases of E03 / E04 that differed for pe2-n1.0) |
| N-3 | pe2-n2.0 never returns a result where the reference has none (counted separately) |
| N-4 | R17: pe2-n2.0 equals the independent oracle for every zero result |
| N-5 | compatibility: all results at the two sites identical to the stored R1 results, all outcomes OK |
| N-6 | the oracles agree wherever compared |

A configuration is AGREES only if every comparison in it holds; otherwise DISCREPANCY with the differing cases in the ledger; ERROR if it did not run. **Expectation stated in advance:** all of N-1 to N-6 hold. One known difference of GRANULARITY, not of semantics, is not a discrepancy by construction of the comparison: the reference's one-shot element function raises for an element whose own reference is invalid, while a product is invalid as a whole; the comparison is at product level on both sides (M rows, one column).

## 4. What a pass would and would not mean

It would mean: on these directed inputs pe2-n2.0 has the reference's results and the reference's product outcomes, including no result for an invalid product, and reproduces the R1 results at two sites. It would not be a proof of equivalence of two programs, would not make B normative, and would say nothing about RTL: **no hardware implements any of these outcomes.** Whether AE-14 is then complete is the owner's decision; the shard-reduction rules of the reference remain outside the comparison.

## 5. Execution

`python3 tools/pe2_ae14b.py dev`, then `reg` (seventeen, each once), then `compat` (two). Ledger `results/pe2_ae14b/ledger.jsonl`; a name is never executed twice; a failed execution is recorded and counted.


## 6. RESULTS (added after execution; sections 1 to 5 unchanged)

**20 of 24 configuration executions used: 17 directed (R01 to R17), 2 compatibility, 1 development; no failure, no contingency used. Every configuration AGREES.** Ledger `results/pe2_ae14b/ledger.jsonl`. The R1 capture and the stored results of the two sites matched their recorded sha256; no sample was substituted. CPU only.

| configuration | outcome | products | of which invalid on both sides | result elements | binary32 / BF16 identical | content |
|---|---|---|---|---|---|---|
| `R01_zeros` | AGREES | 75 | 0 | 300 | 300 / 300 | zeros and signed zeros |
| `R02_exact_cancellation` | AGREES | 150 | 0 | 900 | 900 / 900 | exact cancellation |
| `R03_subnormal_operands` | AGREES | 45 | 0 | 270 | 270 / 270 | subnormal operands (the family in which pe2-n1.0 returned +0 for a single-block negative underflow) |
| `R04_binary32_underflow` | AGREES | 80 | 0 | 480 | 480 / 480 | binary32 underflow and the sign of zero (the other family with the single-block difference) |
| `R05_binary32_overflow` | AGREES | 60 | 24 | 180 | 180 / 180 | binary32 overflow; with one bit of slack on an exact maximum of 254 the reference is 255: INVALID_REF_FORMAT on both sides expected |
| `R06_special_operands` | AGREES | 60 | 0 | 480 | 480 / 480 | special operands |
| `R07_k_partition` | AGREES | 135 | 0 | 810 | 810 / 810 | K partition in k order |
| `R08_b_partition_and_order` | AGREES | 72 | 0 | 288 | 288 / 288 | B: non-uniform partitions in forward, reverse and random block order (block-executed reference) |
| `R09_dynamic_range_truncation` | AGREES | 45 | 0 | 270 | 270 / 270 | dynamic range and truncation |
| `R10_rounding_ties` | AGREES | 360 | 0 | 1440 | 1440 / 1440 | rounding ties in binary32 and BF16 |
| `R11_maximum_accumulation` | AGREES | 15 | 0 | 45 | 45 / 45 | maximum accumulation up to K = KPRODUCT_MAX |
| `R12_slack_range` | AGREES | 144 | 0 | 576 | 576 / 576 | valid references 0 to 9 binades above the maxima |
| `R13_invalid_underestimate` | AGREES | 21 | 14 | 27 | 27 / 27 | INVALID_REF_UNDERESTIMATE, including detection at the last block: no result |
| `R14_invalid_reference_format` | AGREES | 36 | 24 | 48 | 48 / 48 | INVALID_REF_FORMAT: a reference outside 1 .. 254 |
| `R15_invalid_k_extent` | AGREES | 13 | 9 | 4 | 4 / 4 | INVALID_K_EXTENT: product K above KPRODUCT_MAX (32,768) and an engine job above KMAX (128) are DIFFERENT limits; K = 32,768 in blocks of 128 is legal |
| `R16_one_block_and_missing_references` | AGREES | 39 | 8 | 147 | 147 / 147 | one block with its own maxima (OK, = A = today's block); a multi-block product without references: INVALID_REF_MISSING |

Totals of R01 to R16: 1,350 products, outcome names equal for 1,350; 79 products invalid on both sides with no result on either; 6,265 result elements of OK products, 6,265 bit-identical in binary32 and 6,265 in BF16; pe2-n2.0 returned a result where the reference has none in 0 cases; the reference's oracle equals R1's oracle on 1,104 of 1,104 elements.

| criterion | result |
|---|---|
| N-1 outcome names | HOLDS for all 1,350 products |
| N-2 results of OK products, binary32 and BF16 | HOLDS: 6,265 of 6,265. The 45 single-block zero-sign cases that differed for pe2-n1.0 (families E03, E04) now agree (R03, R04) |
| N-3 no result where the reference has none | HOLDS: 0 cases |
| N-4 R17 against the independent oracle | HOLDS: 60 of 60 zero results equal the correctly rounded value (33 of them -0); pe2-n1.0 equals it for 27 (the +0 cases only); the reference for 60 |
| N-5 compatibility with the stored R1 results | HOLDS at both sites: `L35_down_proj` (K = 12,288) and `L0_q_proj` (K = 4,096), five variants each, 15,616 dot products per variant: 156,160 results identical, every outcome OK |
| N-6 oracles | HOLDS |

**Invalid outcomes exercised, each agreeing by name with no result on either side:** `INVALID_REF_FORMAT` (a reference of 0, 255, 300, -1; and one bit of slack on an exact maximum of 254); `INVALID_REF_UNDERESTIMATE` (row, column, both; and an underestimate that exists only in the last K-block: detected there, still no result); `INVALID_K_EXTENT` (K = 32,769; a block of 129; blocks of 200; a 128 block followed by a 129 block) with K = 32,768 in blocks of 128 legal; `INVALID_REF_MISSING` (two or more blocks without references) with one block on its own maxima legal and equal to A and to today's block.

### Disposition as it stands

On every directed input the corrected model has the reference's results and the reference's product outcomes, and it reproduces the R1 results at the two sites checked. **AE-14 is not closed by this document:** the corrections are submitted for review; the comparison is directed and sampled, not a proof; the shard-reduction rules were not compared; and the model of the R1 EVIDENCE remains pe2-n1.0 (R1 was not rerun; for every R1 product, which has more than one block and valid references, the two versions give the same bits at the two sites checked and by construction of the change elsewhere). No hardware implements any of these outcomes.
