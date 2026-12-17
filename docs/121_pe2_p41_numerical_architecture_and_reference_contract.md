# 121. PE-2 P4.1: numerical architecture recommendation; W, S, KPRODUCT_MAX; the reference-exponent contract; metadata producers

> Status: P4.1 REVIEW MATERIAL, PROPOSED. **Architecture A (binary32 block combination) remains the normative `aix-arch` baseline; B is a research
> direction and is NOT approved** (owner, docs/118). Nothing here is frozen; nothing in `aix-arch` is changed. Evidence: SOFTWARE-NUMERICAL results on
> SYNTHETIC operands (docs/120 section 2), MODEL-ONLY timing (docs/120 section 3), derivations (docs/113). No RTL implements B; no result here is RTL
> validation. Supersedes docs/113 where it corrects it (section 7).

## 1. Recommended numerical architecture and its justification

**Recommendation to carry to the architecture decision: B (product-wide accumulation, one final conversion) for a logical product executed within
one PE, with the reservations below. It is a recommendation for the decision request, not a selection.** By the preregistered methodology (docs/119):

| basis | finding | class |
|---|---|---|
| fidelity of the software | agrees with the imported reference model and with a transcription of the cell and converter (six checks, zero mismatches) | software; A's single block is component-correlated with the engine |
| single-job compatibility | B (56, 24) on a block's own maxima equals A on 48,000 of 48,000 elements | software; the RTL requirement ENG-C1 is still to be verified |
| partition invariance | B identical across block sizes, uneven blocks, reversed order (16,608 of 16,608); A changes on 60 to 96 % of ordinary elements | software |
| accuracy on the realistic stand-ins | B correctly rounded on 99.2 to 100 % (maximum 0.5001 ulp) at every K up to 32768; A on 9 to 44 % (p99 18 to 387 ulp, maximum 1,664 ulp) | software, synthetic |
| wide exponents, block scales, ordinary cancellation | B 97 to 100 % correctly rounded (maximum 14 ulp; 8 on `cancel`); A 0 to 49 % (maximum 650 ulp; 1.9 million on `cancel`) | software, synthetic |
| overflow | no window overflow in any of 444 configurations; by construction impossible for K <= 32768 | software and derivation |

**Not decided by the average or by the bound alone.** The classes where B is WORSE are reported at their full size:

| class | what happens | could it occur in the target workloads? | protection |
|---|---|---|---|
| large terms that cancel EXACTLY inside one K-block while the result comes from blocks at least 2^24 smaller (`quiet30`, `quiet44`) | A keeps the quiet blocks at their own scale (median relative error 2e-5 to 3.5 %); B aligns them to the product-wide maxima: median relative error 0.3 % at 30 binades, and a ZERO result at 44 | it needs a dynamic range above 2^24 between product terms of ONE output element AND cancellation of the large terms to that precision. Not expected of activations times weights, but **not excludable without real traces**: none exists in the repositories | more fraction bits (W = 64, S = 32 moved `sbx30` by three to four orders of magnitude); or keeping A for such kernels (a mode, which the owner does not want without a demonstrated need) |
| large cancelling pairs in every block with the product-wide maximum above most block maxima (`sbin30`) | both lose most of the result; B is 1.5 to 4 times worse | as above | as above |
| products that overflow binary32 and cancel across blocks | A: non-finite; B: finite but ZERO (the remaining terms are below the window) | operands near 2^100: not expected | none needed for A's behaviour to be the worse one |

Where the cancellation is ACROSS blocks (`sbx30`) the roles reverse: A loses the whole result, B keeps it to under 1 %. Under severe exact cancellation
NEITHER architecture is accurate once the result is more than S = 24 binades below the cancelling terms: this is a property of the fixed window that
docs/42 already records for one block; B extends it from the block to the product.

**Open before B could be approved:** (1) evidence on real tensors (a bounded trace study, proposed in docs/123); (2) the RTL compatibility and
invariance obligations ENG-V1, ENG-V4; (3) the metadata-producer contract (section 5); (4) the architecture-level decision itself (docs/116 revision 2).

## 2. Recommended W, S, KPRODUCT_MAX (feasibility candidates, not frozen)

| parameter | recommendation | basis |
|---|---|---|
| S | **24, unchanged** | the only value that keeps single jobs bit-identical (software: 0 of 48,000 differ; at static S = 16 the `wide` single job is correctly rounded on 73.9 % only, maximum 78 ulp); S is a literal of the existing cell |
| W | **56** | the smallest width without overflow at K = 32768 with S = 24. W = 48 with the growth-bound S (16 to 19) degrades `wide` and `blockscale` to 44 to 96 % correctly rounded (maximum 262 ulp). W = 64 with S = 24 changes nothing numerically and only raises KPRODUCT_MAX |
| W = 64, S = 32 (alternative, not recommended now) | changes nothing on the realistic stand-ins; removes B's residual errors on `blockscale` and cuts its error on cross-block cancellation by 10^3 to 10^4 | it gives up single-job bit-identity and changes every cell's alignment datapath. It is the remedy to hold in reserve if the adverse classes of section 1 turn out to matter |
| KPRODUCT_MAX | **32768** (provisional) | covers the longest listed reduction (29,568); directly modelled (docs/120 section 3); 65536 needs W = 57 at S = 24 and is needed by no listed workload |

Widening every accumulator from 48 to 56 bits is a COMPUTE-DATAPATH refinement of all R x C cells and of the converter, not a job-control change
(owner, docs/118 item 1); no physical feasibility is claimed from the bit count.

## 3. The reference-exponent contract (PROPOSED; exact against conservative)

| item | contract |
|---|---|
| **definition** | for a logical product m x K x n: `aref[i]` >= the largest effective biased exponent of row i of A over k = 0 .. K-1; `bref[j]` likewise for column j of B. Effective exponent as the engine's `prep`: zeros, subnormals, NaN and infinity count as 1 |
| **granularity** | one per output row and one per output column of the product (the pinned "row maximum x column maximum" scaling, unchanged). A coarser bound (one per tensor, per tile band) is a VALID reference of this granularity with the same value repeated |
| **range and precision** | 8 bits, 1 .. 254: the BF16 biased exponent itself; integer, no fraction. m + n bytes per product (two L1 words at every scale) |
| **overflow protection** | independent of the references: every term is at most 65,025 x 2^S whatever the reference (a deficit is never negative for a valid reference); K <= KPRODUCT_MAX is checked by the running block count before each launch. A reference cannot cause window overflow; an UNDERESTIMATED one is caught first (below) |
| **error caused by overestimation** | a reference t bits too high lowers that row's (column's) terms t bits in the window: the truncation bound grows by 2^t. Measured (software, synthetic): on the realistic stand-ins no effect up to t = 4 and maximum 0.514 ulp at t = 8; on `wide`, `blockscale`, `cancel` about a factor of two per bit (maximum 1 to 3 ulp at t = 1; 0.5 to 11 at t = 2; up to 128 at t = 4; up to 9,220 at t = 8). One bound for the whole tensor: no effect on the stand-ins, up to 11 ulp on `cancel` |
| **detection and handling of underestimation** | before a block is launched the block's maxima (which the engine computes while loading, as today) are compared with the references for every row and column the block uses. A block maximum above its reference: the block is NOT launched, the product is aborted, the command completes METADATA_INVALID. Software: an underestimate of one bit was flagged on every affected element; unflagged it gives garbage (the offending terms are dropped by the saturating deficit) |
| **conditions for K-block partition invariance** | the same references for every block of the product; no underestimation; K <= KPRODUCT_MAX; the same W and S. Then the result is independent of block sizes, boundaries and order (software: 0 differences in 16,608 elements; derivation in docs/113 section 6). **Invariance does NOT need exact references: it holds for any fixed valid references.** What inexact references cost is reproducibility FROM THE OPERANDS ALONE: the result is a function of (operands, references) |
| **metadata lifetime** | written into the product's reference registers before the first block; immutable while the product is live; discarded at finalization, abort or reset. Continuation blocks carry none |
| **operand consistency** | the references must bound the bands the blocks actually deliver. The PE enforces this exactly as far as validity goes (the launch check sees every block). It cannot check that a bound is TIGHT before the product ends; at finalization the running maximum of the block maxima against the references gives the slack per row and column, reported in the completion (REFERENCE_INEXACT with the largest slack) |
| **validation before block launch** | mandatory for every block of a multi-block product (docs/114 D5): m + n 8-bit comparisons on registered values |

**Exact or conservative: the finding.** By the preregistered rule exact references are NOT numerically necessary: bounds up to the tested 8 bits keep
B far ahead of A on the realistic stand-ins. Two things argue against loose bounds all the same: every bit of slack costs a factor of two on the
classes where B is already the weaker one, and a result that depends on the bound is reproducible only if the bound is part of the contract.
**Proposed rule for the decision:** references are valid upper bounds; the NORMATIVE reference model takes the references as an input (so any valid
bound gives a defined, reproducible result); producers SHOULD deliver exact maxima and MUST keep the slack within a stated limit (proposal: 1 bit for
run-time tensors, 0 for static weights); the PE reports the slack. Whether the limit is 0, 1 or larger is put to the review.

## 4. Operand classes and feasible producers

| operand class | who can produce the references | when they exist | second scan needed? | streaming overlap |
|---|---|---|---|---|
| **static weights** (B operand of most products; A of none) | the compiler / model loader, offline: column maxima of each weight tile band over the product's K, exact | before execution; stored with the weights (1 byte per column per product: 64 B per 64 x K x 64 product, against 4 MiB of weights at K = 32768) | no | unaffected |
| **dynamic activations and intermediate BF16 tensors** (A operand; B of attention-type products) | whatever converts the PE's binary32 results to BF16: the epilogue or the vector unit (OUTSIDE PE-2). It sees every element once as it writes it and can keep a running maximum per row segment and per column segment of the tile it produces: an 8-bit comparator per row and per column of the output tile, no extra pass | per PRODUCED TILE when that tile is complete. The CONSUMER's reference for a row of A over its whole K is the maximum over all the produced tiles along that row: it exists only when the LAST of them has been produced | no second scan of data; a reduction of K / 64 per-tile sidecars per row band (32 KiB at K = 32768 and 64 x 64: 0.3 to 0.6 % of the product's time in the model) by the producer side, the global processor, or the PE at preparation | **LOST between producer and consumer for exact references:** the consumer cannot launch its first block until the whole A band (all K) has been produced. Under A the consumer may start on the first K-block as soon as it exists |
| the same, with a CONSERVATIVE bound known in advance | the compiler, from the producing operation: after a normalization the range is bounded by construction; after a saturating or clamped activation likewise; a declared bound per tensor | before execution | no | preserved; the bound's slack costs accuracy as section 3 quantifies (none measurable on the stand-ins up to 4 bits) |
| operands arriving from outside (inputs, embeddings read from memory) | the loader, as weights | before execution | no | unaffected |

**Feasibility.** Generation during tensor production is feasible WITHOUT a second operand scan (a running maximum where the tensor is written).
What it cannot give for free is AVAILABILITY: an exact reference of a run-time operand needs the whole band, which serializes producer and
consumer along K. This cost is not in any model result (it is upstream of the PE) and is the main reason to admit conservative bounds. **No such
producer exists or is specified upstream (gap AD-6); PE-2 cannot provide it (its results are binary32). A metadata-producer contract is an entry gate
if B is selected (docs/122 section 6).**

**Cost accounting (64 x 64, K = 32768).** Transport: 128 B per product. Generation: one 8-bit maximum per row and column of every produced tile.
Storage if kept per tile: m + n bytes per 64 x 64 tile (0.8 % of its BF16 size). Reduction to the product: K / 64 sidecars per band. Start-up in the
PE (model): +5 to +133 cycles delivered, +132 to +260 with the reduction in the PE, of a 42,300-cycle product. Pre-scan in the PE instead: +32,772
cycles and twice the operand traffic: rejected.

## 5. Operand-link bandwidth recommendation

**Keep the current link (4 words per cycle). No wider link is recommended.** In the model the long product is bound by the L0-to-engine operand load
(163 cycles per block); the link delivers a block in 128 (0.79 of capacity) and widening it by 1.25x, 1.5x or 2x changes a K = 32768 product by 0.4 %
or less. The margin is not large: latency above about 128 cycles needs the 8 / 16 profile, an L1 read latency of 4 costs 18 %, a half-gated link 57 %.
If long products must be faster the operand load path is where to look (not studied here: it would be an engine and feeder question). KPRODUCT_MAX is
not lowered and no link is selected by this document (owner).

## 6. What remains unknown numerically

Real tensors; correlated rows and columns of a real tile; more than one seed; the tail beyond the sample counts (128 elements at the longest
products); FP8 / FP16 operand formats (BF16 only); any RTL behaviour.

## 7. Corrections of docs/113

| docs/113 statement | correction |
|---|---|
| section 7: resident accumulation "raises the operand demand of a stream of blocks ... to 1.00 of the link supply ... bound by operand delivery ... with NO margin" | the array's interval alone was used. Directly modelled, the block interval is 163 cycles, set by the L0-to-engine operand load; link demand is 0.79 of supply; a wider link does not help (docs/120 section 3) |
| section 7: K = 32768 "about 49,000 at the modelled rate" (extrapolated) | directly modelled: 42,300 cycles |
| section 5: "references must be exact for a result that software can reproduce from the operands alone" as the proposed rule | kept as a statement of fact; the proposed rule is now section 3 above (valid bounds, a reference model that takes them as input, a slack limit) |
| section 3(d): the exponent window of S + 16 = 40 bits | unchanged, with the emphasis the study adds: partial truncation starts S = 24 binades below the largest product; 40 is where a term vanishes entirely |
