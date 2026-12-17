# 126. ARCHITECTURE DECISION HANDOFF to `aix-arch`: product-wide accumulation (architecture B) and the reference-metadata producer contract

> Status: **HANDOFF FOR SEPARATE ARCHITECTURE-LEVEL REVIEW AND APPROVAL. Nothing is decided; `aix-arch` is read-only and unmodified** (read at `main`
> `279919eb`). Architecture A (docs/42 there) is normative until that approval. Prepared in `aix-pe` by the PE-2 implementer at the PE-2 owner's
> direction (docs/124). It contains (I) the decision request in its final form, (II) the CONSUMER-side requirements PE-2 places on reference metadata,
> (III) what the normative PRODUCER contract, which the upper-level architecture must own, has to specify. History and measurements: docs/116
> (revisions 1 to 3), docs/120, docs/121, docs/125.

## I. Decision requested

**Approve architecture B as the numerical semantics of a logical matrix product executed within one PE**, replacing the "K tiling" clause of docs/42
("Blocks are combined in binary32 ... The compiler fixes the tiling per kernel") for such products, with the text of docs/125 section 1 as the proposed
replacement, the parameters W = 56, S = 24, KPRODUCT_MAX = 32768 as preferred candidates (reserve 64 / 32), and the reference contract of docs/125
section 4. No dual modes (C) are requested.

The approval has to address four things; what PE-2 can offer on each:

| the approval must address | what exists | what does not |
|---|---|---|
| **numerical semantics** | the definition (docs/125 section 1); derivation of invariance and of the overflow and truncation bounds (docs/113); software agreement with the pinned reference model, single-job identity, partition invariance (docs/120) | an updated normative reference model in `aix-arch` (`model/aixv2/numerics.py` needs a product-level function taking references); an ISA-level expression of "continue a product" |
| **real-workload relevance** | results on SYNTHETIC distributions: B correctly rounded on 99.2 to 100 % of the stand-ins against 9 to 44 % for A; B worse when large terms cancel exactly inside one K-block with the result 30 or more binades below (zero result at 44) | ANY evidence on real LLM tensors. Plan for approval: docs/127. Until it is executed the adverse class can be neither confirmed nor excluded for the target workloads |
| **metadata availability** | the consumer requirements (part II); the analysis of producers per operand class and of where producer - consumer overlap is lost (part III) | any producer, format or transport upstream (gap AD-6). B cannot execute a multi-block product without it |
| **physical-feasibility risks** | static quantification of the widening (docs/125 section 3) and the risk list (docs/130) | any synthesis, timing or area result. Proposed route: a separately authorized isolated engine stage (docs/129 stages 1, 2) |

Consequences if B is NOT approved: PE-2 executes long products as architecture A (conversion per block, binary32 combination inside the PE): no
engine change, no metadata, about 191 instead of 163 cycles per K-block in the model, tiling-dependent results as today.

## II. Consumer-side requirements (what PE-2 needs; PROPOSED)

| id | requirement on what reaches the PE |
|---|---|
| CR-1 | per logical product: one 8-bit reference per output row (bounding that row of A over the product's whole K) and one per output column (bounding that column of B): m + n bytes; the value is a BF16 effective biased exponent, 1 .. 254 |
| CR-2 | VALID: never below the true maximum. An underestimate invalidates the product, possibly late (docs/125 section 4.4) |
| CR-3 | slack within the target of its operand class: static weights 0; runtime tensors 0 or 1 bit. The command states the limit to enforce (`slack_max`: 0, 1, or report only) |
| CR-4 | AVAILABLE BEFORE THE FIRST K-BLOCK of the product is launched, in an L1 region the command names (two words) or under a resident handle |
| CR-5 | identity: the reference set names the tensor, its version / generation, the row or column range and the K range it bounds, matching the operands the product's commands deliver |
| CR-6 | immutable for the product's duration; a new version of the tensor needs a new reference set |
| CR-7 | what the PE gives back: validity enforced before every block; the largest slack per product reported at completion; METADATA_INVALID / REFERENCE_SLACK completions; no successful completion of an invalid product; no retry |

## III. The producer contract (to be OWNED AND SPECIFIED by the upper-level architecture)

**III.1 The stages involved, kept apart.**

| stage | where | role for the metadata |
|---|---|---|
| static weight preparation and loading | compiler / model loader, offline and at load | computes exact column (and where used, row) maxima per weight band and product; stores them with the weights; places them with the weight data |
| runtime activation production | the producing PE's matrix results are binary32; NO BF16 tensor exists yet at this point | none can be produced here: the reference is a property of the BF16 tensor |
| intermediate BF16 tensor conversion | the epilogue or the vector unit that rounds binary32 to BF16 (outside PE-2) | the FIRST point where the references exist: a running maximum of the effective exponent per row segment and per column segment as each element is written. No second scan of the data |
| command and descriptor generation | global command processor / compiler | binds a reference set to a product (CR-5), sets `slack_max`, orders the reference delivery before the first block |
| metadata transport | the same paths as operands (external service to L1) or inline | two L1 words per product at every scale |
| PE-side consumption and validation | PE-2 | part II, CR-7 |

**III.2 What the contract must specify.**

| subject | to be specified upstream | PE-2's input |
|---|---|---|
| granularity | per row / column of which unit: output tile of the producer (64 rows x 64 columns), reduced to the consumer's product (rows x whole K); who reduces | the consumer needs per product; reduction of K / 64 per-tile sidecars per band costs 0.3 to 0.6 % of a K = 32768 product if done in the PE (model-only) |
| format | 8-bit effective biased exponent; ordering; padding; the "all zero / special only" value (1) | CR-1 |
| tensor identity and versioning | how a reference set names its tensor, version and ranges; invalidation when the tensor is overwritten | CR-5, CR-6 |
| availability | WHEN a reference of each operand class exists relative to the tensor's data (below) | CR-4 |
| generation cost | comparators and storage at each producer; the reduction; who pays for it | one 8-bit maximum per row and per column of each produced tile: m + n bytes per 64 x 64 tile, 0.8 % of its BF16 size |
| consistency guarantees | that a delivered set is valid and within its slack target for exactly the data delivered; what happens on a producer fault | CR-2, CR-3; the PE invalidates, the issuer retries |

**III.3 Can references be had without an additional scan? Where is producer - consumer overlap lost?**

| operand class | source of the reference | additional scan | overlap between producing and consuming the operand along K |
|---|---|---|---|
| static weights | offline maxima, exact | none | not applicable (the operand is static) |
| a run-time BF16 tensor, EXACT reference (slack 0) | running maxima at the conversion stage, reduced over the consumer's whole K | none of the data; a reduction of the per-tile maxima | **LOST.** The reference of a row of A over K exists only after the LAST tile along that row has been converted. The consumer cannot launch its first block before the whole band exists. (Under A it could start on the first K-block as soon as that block exists.) |
| a run-time tensor, ONE-BIT slack | the same running maxima | none | **STILL LOST in general.** A bound within one bit of the true maximum cannot be stated before the data unless something else bounds it; one bit of slack is a quality target, not an availability mechanism |
| a run-time tensor with a bound known BY CONSTRUCTION of the producing operation (a normalization with known scale, a clamped or saturating activation, a declared range) | the compiler | none | PRESERVED, if the constructed bound meets the slack target; otherwise the product's `slack_max` must be relaxed, at the accuracy cost measured (none on the synthetic stand-ins up to 4 bits; a factor two per bit on wide-range and cancelling data) |
| inputs read from memory (embeddings, cached keys / values) | stored with the data when it was written | none | preserved |

**It must not be assumed that run-time tensors are materialized before their consumer starts, nor that their references are free.** Where the
schedule already materializes the whole operand before the consuming product (the operand resides in memory first), nothing is lost; where it relies
on streaming a tensor from producer to consumer along K, architecture B with tight references forbids it. Which of the two the target schedules do is
an upper-level question this handoff cannot answer.

**III.4 Open questions for the architecture level.** (1) Is tight (0 or 1 bit) slack required for run-time tensors, or may constructed bounds with
larger slack be declared per kernel? (2) Who reduces per-tile maxima to the product? (3) Where do references live between production and use, and
under what identity? (4) How is a producer fault (an underestimate) handled system-wide, given that the PE can only invalidate? (5) Does any target
schedule depend on producer - consumer streaming along K?

## IV. Formal handoff (prepared at the Stage 1 review; owner, docs/131 item 1)

**Addressee:** the `aix-arch` architecture owner. **Status:** prepared in `aix-pe`; NOT delivered into `aix-arch` (read-only under the current
authorization); nothing of the proposal is applied anywhere. PE-2 continues with infrastructure and the isolated Stage 1 baseline while the decision is
pending; Stage 2 may be released as a reversible physical-feasibility investigation; Stages 3 to 6 wait for the decision.

**The review is asked to address, with the material available for each:**

| subject | material | open |
|---|---|---|
| product-wide accumulation semantics | docs/125 section 1; derivations docs/113; software results docs/120 section 2 | the normative reference model and the ISA-level expression |
| numerical quality on representative real tensors | NONE yet; plan docs/127, source and budget proposal docs/135 (three families, 256 configurations, one million dot products; nothing downloaded or run) | the whole item |
| metadata producer responsibilities | part III above | the producer contract itself (owned upstream) |
| reference availability and producer - consumer overlap | part III.3 | whether any target schedule streams a tensor from producer to consumer along K |
| static and runtime reference requirements | docs/125 section 4: static weights exact; runtime tensors zero or one bit of slack; underestimates invalid | the quality policy below |
| physical-feasibility evidence | static counts docs/125 section 3; Stage 2 method docs/134 (not released). The repository's synthesis flow is generic (NAND2 levels, generic area): it cannot give a physical frequency | technology-mapped timing and area; AC-76 |
| compiler and system-level implications | docs/116 section 7; part III.1 | tiling freedom, reference emission, cross-PE sharding (still binary32), fault handling |

**A policy question that only the architecture level can settle: is the slack limit NORMATIVE or a DIAGNOSTIC quality target?**

| | normative limit | diagnostic target |
|---|---|---|
| meaning | a product whose references exceed the slack limit does not satisfy the numerical contract | the contract is satisfied by any valid upper bound; the target describes expected quality |
| PE behaviour | the product must not complete as a successful compliant product: invalidated, destination not sealed, completion REFERENCE_SLACK | the product completes; the completion reports the largest slack; the result is not presented as meeting the tighter guarantee |
| cost | a late invalidation discards a whole product (the slack is known only when the last block is loaded); producers must be tight or the schedule pays | results of different slack are all "valid"; reproducibility requires the references to be part of the record |
| common to both (numerical SAFETY, hardware-enforced) | an underestimated reference, an identity mismatch, invalid metadata: never a successful completion; no result of such a product is ever visible as committed (docs/125, NUM-V) | the same |

PE-2 does not choose between the two and introduces no production diagnostic mode; its command field `slack_max` is a placeholder for this decision.
