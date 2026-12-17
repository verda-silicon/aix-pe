# 116. ARCHITECTURE DECISION REQUEST for `aix-arch`: numerical semantics of a matrix product executed as several K-blocks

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
