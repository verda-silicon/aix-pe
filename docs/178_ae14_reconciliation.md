# 178. AE-14: the owner's disposition reconciled against the original acceptance criteria

> Status: RECONCILIATION required by docs/175 item 6. No experiment was run for it: no numerical experiment, R1 rerun, activation capture or model download. It reads the existing records (docs/165, docs/173, their ledgers) and the pinned reference text (`aix-arch` `7c0ae46a`, read-only copy). The original model `model/pe2/numerics_p41.py` (pe2-n1.0), the R1 artifacts and the discrepancy records of docs/165 are unchanged.

## 1. Disposition recorded (owner's wording)

**SOFTWARE REFERENCE AGREEMENT ACCEPTED — WITHIN THE VALIDATED CONFIGURATIONS AND DIRECTED SEMANTIC COVERAGE.**

Accepted with it: the corrected independent numerical model `model/pe2/numerics_n2.py` (pe2-n2.0) within its demonstrated scope; the directed outcome agreement; the binary32 and BF16 result agreement; the independent signed-zero oracle checks; the targeted R1 regression. **pe2-n2.0 is the model for future applicable PE numerical verification.** pe2-n1.0 remains the model of the recorded R1 evidence and is not altered.

## 2. The original criteria

AE-14 (docs/101 section 10): agreement of `model/pe2` with `aix-arch` `numerics_ref` 2.0 "for B (valid products and every invalid status) and with `gemm_arch_a` for A". Its preregistered criteria and closure rule (docs/165 section 4): C-1 to C-6 must ALL hold over the stated scope.

| criterion (docs/165) | original scope | evidence with pe2-n1.0 (docs/165) | evidence with pe2-n2.0 (docs/173) | covered? |
|---|---|---|---|---|
| C-1 binary32 identity on every valid input | all 96 R1 configurations (249,856 dot products x 5 variants, and variant 6); directed families E01 to E12, E16 | R1: identical, 1,499,136 comparisons. Directed: identical except 45 single-block negative-zero results under A | directed R01 to R16 (the same constructions and seeds): 6,265 of 6,265 identical, the 45 included. R1: recomputed at 2 of 16 sites, 5 variants each (10 of 96 configurations, 156,160 results), identical to the stored R1 results | **directed: yes. R1: yes for pe2-n1.0 on all 96; for pe2-n2.0 EXECUTED on 10 of 96.** For the other 86 the equality of the two versions rests on construction (n2.0 calls n1.0's arithmetic for multi-block valid products), not on an execution |
| C-2 BF16 identity | the same | as C-1 | as C-1 | as C-1 |
| C-3 the exact references agree | the same | holds everywhere | 1,104 of 1,104 where compared; R17: 60 of 60 zero results equal the independent oracle | yes |
| C-4 K partition and reduction order | E07, E08 | holds, subject to the single-block case | R07, R08 agree | yes |
| C-5 rounding and signed zero | E01, E02, E04, E10 | rounding holds; signed zero failed for A with one block | holds, R17 against the independent oracle | yes |
| C-6 for every input the reference declares invalid: no result, or the same condition signalled | E13 to E16 | DID NOT HOLD (no validity statuses) | the four invalid PRODUCT outcomes agree by name with no result on either side: 79 invalid products; 0 results where the reference has none | **yes for the cases exercised; see section 3 for what was not exercised** |

## 3. What the original wording covers that the evidence does not

| part of "every invalid status" / of the reference | state |
|---|---|
| `INVALID_REF_FORMAT` by a reference vector of the WRONG LENGTH | implemented in pe2-n2.0; **not exercised** by any directed configuration (the format cases run were values 0, 255, 300, -1 and slack on a maximum of 254) |
| the reference's `ABORTED` report (a block offered after the product has been invalidated is not accepted) | **not represented** in pe2-n2.0 as a separate outcome and not compared. pe2-n2.0 reports the product's outcome and the block at which it was detected; the comparison was at product level |
| element-level raising of the reference's one-shot function against product-level outcomes | compared at product level on both sides by design (docs/173 section 3); recorded as a granularity difference, not a discrepancy |
| the reference's shard reduction rules (`reduce_shards`, `reduce_in_arrival_order`) | **outside the comparison** (docs/165, docs/173). They belong to the reduction above one PE |
| pe2-n2.0 on the 86 R1 configurations not recomputed | not executed (R1 was not rerun, by authorization) |

## 4. Result of the reconciliation

**The software-agreement obligation is NOT closed in its original scope.** The owner's disposition is recorded as it stands: agreement accepted within the validated configurations and the directed semantic coverage. Closing AE-14 as originally worded would require the first two rows of section 3 at least (one directed case each; both are software-only and small), and a decision whether the 86 configurations need an execution or the construction argument is accepted. No experiment is authorized, so none is run; these are stated, not scheduled.

The obligation is therefore kept as separate entries (docs/101 section 13):

| entry | content | status |
|---|---|---|
| **AE-14** (as accepted) | pe2 model against reference 2.0: results for A and B on valid products, and the four invalid product outcomes, within the validated configurations and directed coverage | **ACCEPTED WITHIN SCOPE (owner). Not closed in the original wording** |
| AE-14-R1 residual directed semantics | wrong-length reference vector; the `ABORTED` block report | OPEN, small, software-only, not authorized |
| AE-14-R2 version coverage of R1 | pe2-n2.0 executed on 10 of 96 R1 configurations; the rest by construction | OPEN for the owner's decision (execution or acceptance of the argument) |
| AE-14-R3 parameters | validated windows: (56, 24) and (64, 32), each exact and with one bit of slack, KMAX 128, KPRODUCT_MAX 32,768. Any other window, limit or slack policy is unvalidated | OPEN where another configuration is proposed |
| AE-14-R4 long K | directed up to K = 32,768 (R11, R15) and real tensors up to K = 12,288 (R1). Statistical behaviour at long K on real tensors beyond the 16 sampled sites is not evidence | as recorded in the R1 disposition (docs/164) |
| AE-14-R5 shard reduction | not compared | OPEN; outside one PE |
| AE-14-R6 RTL to reference | **no hardware implements Architecture B or any invalid outcome; the existing engine was compared with its own baseline (Stage 1), not with reference 2.0.** RTL-to-reference agreement is a later-stage obligation (AE-1, Stage 5) | OPEN, not part of the software agreement |

Nothing here changes Architecture A as normative, makes B normative, or says anything about hardware.
