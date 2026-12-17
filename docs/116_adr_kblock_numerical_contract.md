# 116. ARCHITECTURE DECISION REQUEST for `aix-arch`: numerical semantics of a matrix product executed as several K-blocks

> **REVISION 2 (P4.1, after the owner's P4 review, docs/118): section 9 below.** The owner's disposition: A REMAINS the normative baseline; B is the
> preferred research direction, NOT approved; C is not selected without a demonstrated requirement. Sections 1 to 8 are revision 1 as submitted, with
> their statements now qualified by the measurements of section 9.

> Status: **REQUEST. Nothing is decided and nothing is changed.** Prepared in `aix-pe` for the architecture owner; `aix-arch` is read-only and was not
> modified; its normative contract (docs/42 at `main` `279919eb`) stands until an architecture-level decision replaces it. The PE-2 owner's preferred
> direction is B, "subject to numerical analysis and implementation feasibility" (docs/111 item 5); that preference does not override the contract.
> Until the decision: PE-2's accumulator mechanism is CONDITIONAL and its numerical contract is NOT FROZEN. Analysis basis: derivations from the pinned
> definition and the existing engine RTL (docs/113); model-only timing (docs/107). **No numerical experiment and no RTL supports direction B yet.**

## 1. The existing architecture clauses (quoted from aix-arch docs/42, "Selected: fixed-window accumulation, one rounding")

- Scope: "For one output element `c = sum_k a[k] * b[k]` of a block (A row i, B column j, K <= KMAX = 128)".
- "Exponent alignment | relative to the block maxima `ea = max_k ee(a[i][k])`, `eb = max_k ee(b[k][j])`. A product with deficit
  `d = (ea - ee(a)) + (eb - ee(b))` is placed at bit `S - d`"
- "Accumulator | two's complement, W = 48 bits, S = W - 1 - 16 - log2(KMAX) = 24: 24 fraction bits below the largest possible product, 7 bits of growth
  for K = 128"
- "Below the window | bits of a product falling below bit 0 (d > S) are truncated toward zero, per product"
- "Overflow of the window | impossible by construction for K <= KMAX (asserted in the model)"
- "Rounding | once, at the end: round to nearest even to binary32"
- "Accumulation order | irrelevant inside a block (integer addition is associative): the result does not depend on k order, systolic timing, or stalls"
- **"K tiling | part of the contract. Blocks are combined in binary32, so one K = 128 block and two K = 64 blocks can differ in the last bit. The
  compiler fixes the tiling per kernel"**
- "Scaling granularity | per output element (row maximum x column maximum), not per tile"

The conflict: PE-2 is required to accumulate a logical product across K-blocks at accumulator precision with no conversion at intermediate block
boundaries (docs/105, docs/111). The clause in bold defines the opposite: one conversion per block and binary32 addition of the blocks.

## 2. The alternatives

| | A. keep binary32 block combination | B. product-wide internal accumulation, one final conversion | C. both, as explicitly distinguished modes |
|---|---|---|---|
| definition | unchanged: each K-block is a block of docs/42 with its own maxima and its own rounding; the blocks' binary32 results are added in binary32 in the order the tiling fixes | the block of docs/42 becomes the LOGICAL PRODUCT (K <= KPRODUCT_MAX): alignment to the product's row and column maxima, one window, one rounding; K-blocks are an execution detail | a product carries its mode; A is the default of existing kernels, B is selected per kernel |
| result depends on K tiling | yes (already stated: "part of the contract") | no, for exact references (docs/113 section 6) | per mode |
| conversions per product | G (one per block) and G - 1 binary32 additions | 1 | per mode |
| PE-2 mechanism | conversion per block; combination in the PE (a binary32 adder with read-modify-write of the partial result) or outside | engine-resident accumulators (docs/114) | both mechanisms |
| engine change | none | docs/114: continuation, product references, W 48 to 56, block check | docs/114, and the per-block path kept |
| new metadata | none | product reference exponents (m + n bytes per product), exact; producers upstream | as B for mode-B products |
| reference models, simulator | unchanged | product-level reference function with references; block function kept for K <= KMAX | both, selected by mode |
| compiler | fixes the tiling per kernel (numerics depend on it) | tiling free of numerical meaning within one PE; must guarantee the references; K sharding ACROSS PEs still combines in binary32 and stays part of the contract | must choose and record the mode per kernel |
| verification | existing | new obligations ENG-V1 to ENG-V9; equivalence of single jobs with today | both sets, plus mode separation |

## 3. Proposed replacement semantics for direction B (text for review, not adopted)

For one output element of a logical product executed in one PE, `c = sum over k in 0..K-1 of a[k] * b[k]`, K <= KPRODUCT_MAX:

1. Operands, product precision, truncation below the window, rounding (once, to nearest even, to binary32), output overflow and underflow, special
   values, zero, saturation (none), scaling granularity: **as docs/42**, with "block" read as "logical product".
2. Exponent alignment: relative to the product's REFERENCE exponents `ea >= max_k ee(a[i][k])`, `eb >= max_k ee(b[k][j])` over the whole K. In the
   normative (reproducible) form the references ARE the maxima.
3. Accumulator: two's complement, W bits, S fraction bits, with `log2(KPRODUCT_MAX) + 16 + S <= W - 1`. Proposed: **W = 56, S = 24,
   KPRODUCT_MAX = 32768** (S unchanged, so that a product with K <= 128 gives exactly today's result).
4. Overflow of the window: impossible by construction for K <= KPRODUCT_MAX; a longer product is not a logical product (it is split by the compiler
   and its parts are combined in binary32, as blocks are today).
5. Accumulation order and K partition: irrelevant inside a logical product. The K-block partition, the block order, stalls and waits between blocks do
   not change the result.
6. K tiling: part of the contract only ABOVE the logical product (products longer than KPRODUCT_MAX, or reductions split across PEs).

## 4. Numerical equivalence and non-equivalence (DERIVED; docs/113 sections 3 to 6)

| question | answer |
|---|---|
| B against today, K <= 128 in one block | **identical, bit for bit**, if S stays 24 (wider W does not change an integer sum that fits both). With any other S: different in truncation cases |
| B against A, several blocks | identical when (i) no product is truncated under either alignment (all deficits against the product-wide references at most S), and (ii) every block's partial sum and every binary32 addition of A is exact. Otherwise they can differ, typically in the last bits |
| which is closer to the exact sum | **neither uniformly.** A rounds G times and adds in binary32: its error grows with the number of blocks and it loses small terms when large blocks cancel across block boundaries. B rounds once, but aligns every block to the product-wide maxima: terms of a block whose elements are all far below the product's maxima fall lower in the window than they would in their own block, and below S + 16 = 40 bits they are lost, which A would have kept if the large blocks happened to cancel exactly. That is the cross-block form of the adversarial case docs/42 already records for one block |
| worst-case bound of B | truncation below K x 2^-(S+16) of the largest representable product; for a result at largest-product scale K x 2^(8 - S) ulp: 2^-9 ulp at K = 128, **half an ulp at K = 32768** with S = 24, plus the half ulp of the one rounding |
| worst-case bound of A | each block as today, then up to G - 1 binary32 additions of half an ulp of the running sum each: on the order of G / 2 ulp in the worst case (128 at G = 256), with no bound relative to the exact result under cancellation between blocks |
| accumulation order | A: fixed by the tiling, results depend on it. B: none |
| window truncation | both: toward zero per product; B's alignment reference is product-wide |
| overflow | A: per block, impossible; binary32 additions can overflow to infinity as IEEE. B: impossible up to KPRODUCT_MAX; output overflow only at the final rounding |
| special values | A: flags per block, then IEEE addition of NaN and infinities (inf - inf across blocks gives NaN, as B). B: sticky flags over the whole product: identical outcomes for NaN and infinities; a difference is possible only where A's intermediate binary32 OVERFLOWS to infinity in one block and B's window does not |
| exact zero | A: IEEE sum of block results (sign rules of binary32 addition; -0 cannot arise from blocks that give +0). B: +0 |
| K-block partition invariance | A: none (by definition). B: full, given the same references, W, S and K <= KPRODUCT_MAX; with valid but inexact references the result is still partition-invariant but is not the result of the exact-maxima form |

These are derivations and worst-case bounds. **Typical-case accuracy of B against A on realistic distributions has not been measured**; aix-arch's own
accuracy study (docs/42, "long K = 1024 in tiles") measured the tiled form A. A bounded software study is proposed in docs/117 section 7.

## 5. Performance, traffic and implementation trade-offs (PE-2 view)

| | A (conversion per block, combined in the PE) | B (resident) | source |
|---|---|---|---|
| cycles, K = 512 as four blocks of 128, 64 x 64, latency 0 | 5,286 | 4,600 (references assumed delivered at no cost) | cycle model, MODEL-ONLY (docs/107 S5) |
| the same at latency 128 | 5,666 | 5,602 | MODEL-ONLY: the external side binds, the mechanisms converge |
| array interval per non-final block | k + n - 1 | k | DERIVED |
| operand bandwidth of a block stream | 0.67 of the link | 1.00 of the link (the array is no longer the limit) | DERIVED |
| result traffic | one tile per block inside the PE (read-modify-write in the L0), one per product out | one tile per product | analytical |
| metadata traffic | none | 2 words per product (or m + n bytes per block if reduced in the PE) | DERIVED |
| engine | unchanged | changed (docs/114); +8 accumulator bits per cell | reading of RTL; no area or timing claim |
| elsewhere | a binary32 adder and partial-result storage in the result path | reference producers upstream; a product-level reference model | - |
| blocking | the partition is busy for the product either way | the same, with accumulator rows held and no intermediate result | docs/113 section 7 |

## 6. Required metadata and its cost (direction B, and mode B of C)

Per logical product: one 8-bit reference per output row (maximum biased exponent of that row of A over the whole K) and per output column (of B).
Cost: for weights an offline pass of the compiler; for run-time tensors, comparators and one byte per row or column segment wherever BF16 tensors are
produced (the epilogue or the vector unit, both outside PE-2), a reduction to the product's K (producer, global processor, or the PE at preparation),
and two L1 words of delivery per product. Without it direction B cannot execute a multi-block product: obtaining the maxima inside the PE needs
either a second pass over all operands (doubling traffic and start-up for long products) or running maxima with accumulator realignment (which destroys
partition invariance). Details and the comparison: docs/113 section 5. **No operand-metadata format exists in the pinned architecture (gap AD-6).**

## 7. Implications for software, compiler and the architectural reference models

- `model/aixv2/numerics.py` (the single reference for RTL): needs a product-level function (operands, references, W, S) -> binary32; today's block
  function is its K <= 128 case. Under C both stay.
- The functional simulator (docs/45) and the ISA draft (docs/10): a matrix instruction would have to express "continue the product" (no counterpart
  today; gap AD-3) or the product-level operation must be lowered outside the ISA.
- Compiler: under A it fixes the tiling per kernel and results depend on it; under B it may re-tile along K freely within a PE but must emit or
  guarantee exact references and respect KPRODUCT_MAX; reductions sharded across PEs remain binary32 combinations and remain tiling-dependent.
- Conformance: the note of docs/42 on matrix-ISA compatibility (a fixed-window sum is not bit-compatible with IEEE sequences) applies unchanged to both;
  B moves further from per-operation IEEE semantics in name only (it is the same kind of reduction over a longer block).
- Reproducibility across deployments: A reproduces across machines with the same tiling; B reproduces across ANY tiling but only across machines with
  the same W, S and exact references.

## 8. What is asked of the architecture owner

1. Choose A, B or C for a logical product executed within one PE.
2. If B or C: confirm or change W, S and KPRODUCT_MAX (proposal 56, 24, 32768); decide whether references must be EXACT (reproducible from the
   operands) or may be any valid upper bound (result then defined as a function of operands and references); define the operand metadata and its
   producers (AD-6).
3. If C: the default mode and how a kernel selects it.
4. Whether a bounded software accuracy study (docs/117 section 7) is wanted before the decision.

**Recommendation of the implementer (for what a recommendation from inside PE-2 is worth): B, with S = 24 and exact references**, because it is
partition-invariant, bit-compatible with today for single blocks, has the better worst-case bound for long products, and removes G - 1 conversions;
its price is the engine change, eight accumulator bits per cell, and an upstream metadata obligation that does not exist yet. If that obligation cannot
be met for run-time tensors, C (B for products whose operands carry references, A otherwise) is the fallback, at the cost of keeping both paths.

## 9. REVISION 2: what P4.1 measured, and the request as it now stands

Evidence: SOFTWARE-NUMERICAL (444 preregistered configurations, synthetic operands, one seed; docs/119, docs/120 section 2) and MODEL-ONLY timing
(docs/120 sections 3, 4). No RTL implements B. No real workload trace exists in the repositories.

**9.1 Statements of revision 1 that the measurements confirm.**
- B with S = 24 is bit-identical to A on single blocks (0 of 48,000 elements differ, in software).
- B is independent of the K partition and block order (0 of 16,608); A changes on 60 to 96 % of ordinary elements when the partition changes.
- On the realistic stand-ins B is correctly rounded on 99.2 to 100 % of the elements at every K to 32768 (maximum 0.5001 ulp); A on 9 to 44 %
  (p99 18 to 387 ulp, maximum 1,664 ulp): A's differences are not confined to the last bit once a product has tens of blocks.
- B is not uniformly more accurate (section 4): confirmed and now quantified.

**9.2 Statements of revision 1 that the measurements correct.**

| revision 1 | measured |
|---|---|
| section 4: worst-case bound of A "on the order of G / 2 ulp ... 128 at G = 256" | on the stand-ins A's observed maximum reaches 1,664 ulp, because a block's rounding error is relative to the BLOCK's result while the product's result can be smaller; the G / 2 figure assumed block results of the size of the sum |
| section 4: special values "identical outcomes ... a difference is possible only where A's intermediate binary32 overflows" | confirmed for NaN and infinities. In the overflow case A is non-finite and B is finite but ZERO, not exact: the remaining terms lie below B's window |
| section 4: B loses small blocks "below S + 16 = 40 bits" | degradation starts at S = 24 binades: with the large cancelling terms in one block and the result 30 binades below, B's median relative error is 0.3 % against A's 2e-5 to 1.5e-4; at 44 binades B returns zero |
| section 5: K = 512 timing as the only performance evidence | directly modelled to K = 32768: 163 cycles per block (B's mechanism) against 191 (A's, combined in the PE): 42,300 against 49,598 cycles; the limit is the L0-to-engine operand load, not the link |
| section 5: operand bandwidth of a resident block stream "1.00 of the link" | 0.79 in the model; a wider link does not shorten the product |
| section 6: a pre-pass as an alternative source of the references | +77 % at K = 32768 with twice the operand traffic: not viable |
| section 8: "exact references" recommended | not numerically necessary: valid bounds up to 8 bits of slack keep B ahead of A on the stand-ins; each bit costs about a factor of two on the adverse classes. Partition invariance holds for ANY fixed valid references |

**9.3 The new consideration: availability of references.** For static weights the references are an offline by-product. For run-time tensors they
can be generated where the tensor is written, without a second scan, but an EXACT reference of an operand exists only when its whole K extent has been
produced: under B with exact references a consumer cannot start on the first K-blocks of an operand that is still being produced; under A it can.
Conservative bounds known in advance (from the producing operation) restore that overlap at a measured accuracy cost. No producer is specified
upstream (AD-6).

**9.4 The request, revision 2.**
1. Confirm that A stays normative until the items below are settled (the owner's disposition).
2. Decide whether B is to be pursued to approval. The implementer's recommendation is YES, on the measured basis of 9.1, subject to: (a) the adverse
   classes of 9.2 being assessed on real tensors (a bounded trace study is proposed in docs/123); (b) the reference contract of docs/121 section 3
   (valid upper bounds; a normative reference model that takes the references as input; a slack limit, proposed 0 bits for static weights and 1 bit for
   run-time tensors); (c) a specified metadata-producer contract for each operand class (docs/121 section 4); (d) W = 56, S = 24,
   KPRODUCT_MAX = 32768 as candidates, with W = 64, S = 32 held in reserve as the remedy if the adverse classes matter.
3. C (two modes) is NOT requested. The one situation that would demonstrate a requirement for it is a real workload containing the adverse class of
   9.2 together with a need for B's properties elsewhere; none is known.
4. If B is not pursued, PE-2 falls back to conversion per block combined in the PE (the pinned semantics): no engine change, 191 instead of 163
   cycles per block in the model, no metadata, no partition invariance.

## 10. REVISION 3 (P5 planning, after the owner's P4.1 review, docs/124)

The PE-2 owner RECOMMENDS architecture B for formal approval at the `aix-arch` level; A remains normative until that approval; C and dual modes are
not introduced. Preferred candidates W = 56, S = 24, KPRODUCT_MAX = 32768; reserve 64 / 32. References: valid conservative upper bounds accepted in
principle; targets: static weights exact, runtime tensors 0 or 1 bit of slack, underestimates invalid. **The request in its final form, with the
consumer-side requirements and the producer-contract handoff, is docs/126; the conditional specification is docs/125; the real-tensor evaluation plan
is docs/127.** The synthetic numerical evidence supports the recommendation within the evaluated envelope only; it is not validation on real tensors or
on RTL; the adverse cancellation results of section 9 stand.
