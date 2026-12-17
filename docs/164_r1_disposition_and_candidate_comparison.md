# 164. R1 evidence disposition, updated numerical interpretation, and the width candidates

> Status: RECORD of the owner's dispositions (docs/161 items 3 and 6) with the interpretation they fix. No R1 result is changed; docs/157 is the generated record and is not edited. No additional real-tensor capture and no expanded numerical exploration was made. Architecture A remains normative; Architecture B remains unapproved; W = 48 remains the production default; neither W = 56 nor W = 64 is frozen.

## 1. Disposition of R1 (owner)

R1 is ACCEPTED as sampled real-tensor numerical evidence WITHIN ITS ACTUAL COVERAGE: one model (Qwen3-8B, pinned revision), 16 sites (layers 0, 11, 23, 35; `q_proj`, `o_proj`, `up_proj`, `down_proj`), 249,856 weight-times-activation dot products, **K = 4,096 and 12,288 only**, eight sequences of **93 to 183 tokens** (limit 512). It is not model-level accuracy, not perplexity, not long-context behaviour, not K near 30,000.

| preregistered question | disposition (preserved; not reinterpreted) |
|---|---|
| Q-a: B at W = 56 / S = 24 with exact references at least as good as A | **MET at the 16 evaluated sites** |
| Q-b: one bit of reference slack stays within 1 ulp of the exact-reference variant's largest error | **FAILED at four sites** (`L0_down_proj`, `L11_up_proj`, `L23_down_proj`, `L35_down_proj`). This is a failure of the question as preregistered and is not a PASS in any reading |
| Q-c: reserve W = 64 / S = 32 | indicated at those four sites, where it meets both questions |

## 2. What the campaign shows (owner's four statements, with the numbers of docs/157)

| statement | numbers |
|---|---|
| **W56/S24 with exact references is materially better than A in binary32 accuracy** | correctly rounded: A 61,705 of 249,856 (24.7 %), largest error 149,208 ulp, 137,202 results more than 1 ulp away; B56/24 exact 249,796 (99.976 %), largest error 8.75 ulp, 11 results more than 1 ulp away (all at one site). B is correct where A is not for 188,094 dot products; the reverse for 3 |
| **one-bit reference slack can produce substantially larger errors at particular real activation sites** | B56/24 with slack: 249,499 correctly rounded, 59 results more than 1 ulp away at five sites, largest error 553 ulp (`L35_down_proj`: 0.49 % of terms truncated with exact references, 1.35 % with slack). The synthetic control (Gaussian vectors) shows one 1-ulp difference: the effect comes from the distribution of real activations |
| **W64/S32 materially improves the sampled binary32 results** | exact references: all 249,856 correctly rounded; with slack: 249,855, largest error 0.5 ulp |
| **all tested B variants have the same observed BF16 mismatch count** | converted to BF16 and compared with the exact value rounded once to BF16: B56/24 exact, B56/24 with slack, B64/32 exact and B64/32 with slack each differ in exactly 1 of 249,856, the same dot product, which is the double-rounding floor (a correctly rounded binary32 value differs there too). A differs in 18 |

## 3. Execution provenance (to be read with the results)

The first start of the capture failed BEFORE the model was loaded: `transformers` imports `scipy`, whose shared object `scipy/sparse/linalg/_propack/_spropack...so` the present operating system refuses to load on this machine (dlopen error). Workaround, PROCESS-LOCAL only: the capture process masks the optional packages `scipy` and `sklearn` (`sys.modules[...] = None`) before importing `transformers`; the forward pass does not use them; nothing was changed in the installation. The mask is recorded in `results/pe2_rt/capture.json` (`optional_packages_masked`). The preregistration amendment (docs/156) was committed before any forward pass. The evaluation of the 96 configurations is not affected by the workaround (it uses numpy only).

## 4. What must not be claimed

| not to be inferred | why |
|---|---|
| model-level accuracy or perplexity | sampled dot products of four operators at four layers; nothing is propagated through the network |
| long-context behaviour | contexts of 93 to 183 tokens; no attention products |
| K near 30,000 | largest K is 12,288; the synthetic evidence above it is known (from this campaign) to understate real truncation |
| that the R1 software model IS the architecture reference | R1 ran `model/pe2/numerics_p41.py` pe2-n1.0. Its agreement with `aix-arch` reference 2.0 is the subject of AE-14 (docs/165): results there, AE-14 not closed by this document |
| that binary32 differences are immaterial because BF16 counts are equal | measured in this sample only; a consumer that keeps binary32 or accumulates further sees the binary32 differences |

## 5. Candidate disposition (owner) and the tradeoff as it stands

| candidate | standing | evidence available |
|---|---|---|
| W = 48 / S = 24 | **production default; unchanged** | the engine as pinned; architecture A |
| W = 56 / S = 24 | **retained as a candidate; not frozen** | structural (Stage 2): a parameter change, +8 flip-flops per cell; proxy-library mapped timing (T-1A, docs/166); numerical (R1): large binary32 gain over A with exact references, sensitive to reference slack at some real sites |
| W = 64 / S = 32 | **elevated from a numerical reserve to an isolated physical-feasibility comparison candidate; not frozen; not a production implementation** | numerical (R1, software): all sampled results correctly rounded with exact references. Physical: NONE. It is NOT a parameter change: `S` is hard-coded in `mx_cell` (docs/166 section 2), so its feasibility run is blocked pending a separate proposal |

**Tradeoff, both sides stated (owner: the W = 64 numerical improvement does not by itself justify additional hardware cost; the identical BF16 mismatch counts must be part of the tradeoff).**

- For W = 64 / S = 32: in binary32 it removes the 60 incorrectly rounded results of B56/24 with exact references and all but one of the 357 with one bit of slack, i.e. it makes the result robust to one bit of reference slack on the sampled real activations.
- Against, or not shown: after conversion to BF16 the four B variants are indistinguishable in this sample (1 mismatch each, the unavoidable one), so for a consumer of BF16 results W = 64 buys nothing measurable here over W = 56; its hardware cost is unknown (no mapped or even generic synthesis exists; 16 instead of 8 additional accumulator bits per cell, a wider alignment shifter and term, and a functional change of the cell); the binary32 gain is measured at K <= 12,288 and short contexts only.
- The alternative lever that R1 points to is the reference slack itself: with exact references B56/24 is within 1 ulp everywhere except one site. Whether references can be exact or near-exact in practice is the metadata-producer question (AE-11, AE-12), not a width question.

Nothing is implemented for either candidate: no persistent product accumulation, no reference-metadata mechanism, no partition-local flush, no sequencer integration, no Architecture B lifecycle change.
