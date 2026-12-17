# 125. PE-2: CONDITIONAL numerical architecture specification (architecture B), accumulator parameters, reference-exponent contract

> Status: PROPOSED FOR GATE C; **CONDITIONAL.** Architecture A (aix-arch docs/42: one conversion per K-block, binary32 combination) REMAINS NORMATIVE
> until a separate architecture-level decision approves B (request: docs/126). This document is the design ASSUMPTION P5 planning uses; it is not a
> contract in force and freezes nothing. Evidence behind it: derivations from the existing engine's representation (docs/113); SOFTWARE-NUMERICAL
> results on SYNTHETIC operands within the evaluated envelope (docs/120 section 2: 444 configurations, one seed, per-element model); MODEL-ONLY timing.
> **It is not validated on real LLM tensors and not on RTL: no RTL implements it.** Supersedes docs/113 and docs/121 where more exact.

## 1. Semantics (per output element of a logical product executed in one PE)

`c = sum over k = 0 .. K-1 of a[k] * b[k]`, K <= KPRODUCT_MAX, executed as K-blocks of at most KMAX = 128 in any partition and order.

| item | definition |
|---|---|
| operands, product | BF16 prepared as the engine does (sign, 8-bit significand, effective biased exponent ee; zeros, subnormals, NaN, infinity have ee = 1); exact 16-bit product |
| references | `ea`, `eb`: 8-bit values with `ea >= ee(a[k])`, `eb >= ee(b[k])` for every k of the product (section 4) |
| alignment | deficit `d = (ea - ee(a)) + (eb - ee(b))`; the product enters at bit `S - d`; bits below bit 0 truncated toward zero per product; a product with `d >= S + 16` contributes nothing |
| accumulator | two's complement, W bits; no overflow by construction for K <= KPRODUCT_MAX, since `log2(KPRODUCT_MAX) + 16 + S <= W - 1`; no saturation |
| conversion | ONCE per product: value = accumulator x 2^(ea + eb - 268 - S), round to nearest even to binary32, gradual underflow, overflow to infinity; an exact zero sum gives +0 |
| special values | sticky over the whole product: any NaN operand, infinity x 0, or +infinity and -infinity give the canonical quiet NaN; otherwise the infinity of the right sign; flags decide, not the window |
| invariance | for fixed valid references the result does not depend on block sizes, block boundaries, block order, stalls or waits |
| single block | a product of one block with the block's own maxima as references is, by definition, a block of aix-arch docs/42 when S = 24 |
| above the logical product | a reduction longer than KPRODUCT_MAX, or split across PEs, is combined in binary32 as blocks are today: architecture A's rule at that level |

**Known numerical limits (preserved from docs/120, docs/121).** Truncation begins S = 24 binades below the largest representable product of the element's
row and column and is total at 40. When large terms cancel exactly and the result lies that far below them, the result is degraded: under B whenever
this happens anywhere in the product (measured: median relative error 0.3 % at 30 binades with the large terms in one block, zero result at 44; 1.5 to
4 times worse than A with large pairs in every block); under A when the cancellation is across blocks (A loses the whole result where B keeps it to
under 1 %). B is not uniformly more accurate than A. Whether such tensors occur in the target workloads is unknown: no real trace was evaluated
(plan: docs/127).

## 2. Accumulator parameters (preferred implementation candidates; reserve; no further width exploration)

| | preferred | reserve |
|---|---|---|
| W, S | 56, 24 | 64, 32: reconsidered only on real-workload evidence or an approved numerical requirement |
| KPRODUCT_MAX | 32768 | 2^15 as well (64 - 17 - 32) |
| single jobs against today's engine | identical by definition (S unchanged); **a mandatory verification requirement (ENG-C1 / ENG-V1), NOT established: software agreement on 48,000 elements is not RTL compatibility** | not identical: every cell's alignment changes |

## 3. What widening every accumulator cell means (static analysis of `mx_cell.v`, `mx_stream.v`, `win2f32.v`; counts, not physical results)

It is a compute-datapath refinement of all R x C cells and of the result converters, not a job-control change.

| element | today (W = 48) | preferred (W = 56) | at 64 x 64 |
|---|---|---|---|
| **registers** per cell | 91 flip-flops (a 19, b 19, valid and first 2, accumulator 48, flags 3) | 99 (+8, +8.8 % of the cell's flip-flops; accumulator +16.7 %) | 4,096 cells: 372,736 to 405,504 (+32,768) |
| **arithmetic** per cell | 8 x 8 multiplier; 40-bit aligned magnitude; conditional negation and sign extension to 48; 48-bit adder with the accumulator | multiplier and alignment UNCHANGED (S = 24); negation / extension and adder 56 bits (+8 adder bit positions; the carry path is 8 positions longer for a ripple structure, one prefix level at most for a parallel-prefix one) | +32,768 adder bit positions |
| **converter** (`win2f32`), one per column of a converter bank | two's-complement magnitude of 48 bits; leading-one search over 48; shifter of 72 bits; guard / sticky over 48 | magnitude 56; leading-one search over 56; shifter of 80 bits; sticky over 56 | 64 converters per bank (one bank in the candidate) |
| **routing** | every accumulator's 48 bits are routed to its row's drain selection: R x C x 48 wires into the row multiplexer, C x 48 out to the converter bank | x 56: +16.7 % of the accumulator read-out wiring; the operand buses between cells (19 bits each way) are unchanged | 196,608 to 229,376 accumulator output bits; 3,072 to 3,584 bits per drained row |
| new for B, apart from widening | - | reference registers 2 x (R + C) x 8 bits per partition, deficit multiplexers per row and column, R + C comparators for the launch check | 4,096 bits; docs/114 |

**Physical-feasibility implications (stated as risks; NOTHING is measured).** (1) The cell's longest combinational path today runs multiplier ->
alignment shift -> negation -> W-bit add into the accumulator; widening lengthens exactly its last element. Whether that path limits the array's
clock at 64 x 64 is UNKNOWN: the full-scale path attribution (AC-76) was never done. (2) Area: the only figure available is upstream's own (aix-arch
docs/42: a 64-bit window costs about 11 % more per cell); a linear interpolation would put 56 bits near half of that, which is an INTERPOLATION of
someone else's estimate, not a result. (3) The read-out wiring grows by a sixth across the whole array: a routing-density risk in the densest
block of the PE. (4) Power: not estimated. **These are what the isolated accumulator-datapath stage (docs/129 stage 2) must measure before the
candidate can be called physically feasible.**

## 4. The reference-exponent contract

**4.1 Two semantics.**

| | EXACT reference | VALID UPPER BOUND |
|---|---|---|
| definition | `ea[i] = max over k of ee(a[i][k])`, `eb[j] = max over k of ee(b[k][j])`, over the WHOLE product | `ea[i] >= ` that maximum; `eb[j] >= ` that maximum |
| SLACK | 0 | `ea[i] - max`, per row; `eb[j] - max`, per column; an integer number of exponent bits |
| result | the result of section 1; a function of the operands alone | the result of section 1 for THOSE references: a function of (operands, references). Defined and reproducible if the references are part of the record |
| effect of slack t on a row or column | - | its terms sit t bits lower: t fraction bits fewer, truncation bound x 2^t. Measured on synthetic operands: no effect up to 4 bits on the realistic stand-ins; about a factor two per bit on wide-range and cancelling data |
| UNDERESTIMATE (`ea[i] <` the maximum) | **INVALID** | **INVALID** |

**4.2 Provisional numerical-quality targets (owner).** Static weights: exact (slack 0). Runtime tensors: slack 0 or 1 bit. These are requirements on
PRODUCERS (upstream), not properties the PE can establish in advance.

**4.3 Hardware-enforced safety against upstream numerical-quality guarantees.**

| property | who guarantees it | when it is known |
|---|---|---|
| **no element above its reference enters a cell** (no silently dropped term) | the PE: the launch check compares every block's maxima with the references before the block is launched | per block, before any of its terms is accumulated |
| no window overflow | the PE: `ksum <= KPRODUCT_MAX` before every launch; independent of the references | per block |
| the references are the same for all blocks | the PE: registers written once per product | by construction |
| **the slack is within its target** | **the PRODUCER** (upstream). The PE cannot know the product-wide maximum before the last block has been loaded | only at the END of the product, when the PE has seen every block's maxima |
| the references belong to these operands (identity) | the command issuer and the producer (4.5); the PE checks validity only | - |

So the PE enforces VALIDITY early and can only REPORT slack late. A one-bit bound is a numerical-quality target; it does not make the reference
available earlier than its producer can state it, and **it does not remove the metadata-availability dependency**: a bound still has to exist before
the first block, and for a run-time operand a tight bound (0 or 1 bit) is known only when the whole K extent has been produced or when the producing
operation bounds its output by construction (docs/126).

**4.4 Consumer validation and what happens to the product.**

| event | detected | product | completion of the block's command | later blocks | result |
|---|---|---|---|---|---|
| multi-block product without references | at acceptance | not started | REFUSED (NO_REFERENCES); no effect | - | none |
| a block's maximum exceeds a reference (UNDERESTIMATE) | at that block's launch check, before launch; possibly after earlier blocks were accumulated (LATE detection: the first offending element may be in the last block) | **INVALIDATED**: accumulators discarded, rows released, destination NOT sealed | ERROR (METADATA_INVALID, with row / column and the excess) | complete ABORTED | none: no partial result, nothing readable |
| slack above the configured limit, found at finalization | when the last block has been loaded (running maxima against references) | **INVALIDATED if a slack limit is configured for the product** (`slack_max` field: 0, 1, or "report only") : the final rows are NOT converted into the destination, the destination is not sealed | ERROR (REFERENCE_SLACK, with the largest slack) | - | none |
| slack within the limit, or limit "report only" | at finalization | completes | DONE, with the largest slack in the record | - | the result of section 1 for the delivered references |
| references change, or operand identity differs, between blocks | cannot change in the PE (registers); identity is the issuer's obligation | - | - | - | - |

> AMENDMENT at the Stage 1 review (owner, docs/131 item 6). The row "slack above the configured limit" above is NOT a finalized policy and PE-2 does not
> introduce a production diagnostic mode. Two things are kept apart. **Numerical SAFETY (hardware-enforced, not negotiable):** an underestimated
> reference, a metadata identity mismatch the PE can see, or otherwise invalid metadata never yields a successful completion. **Numerical QUALITY
> (slack of a valid bound):** handled as the APPROVED architecture-level quality contract says. If that contract makes the slack limit NORMATIVE, a
> product exceeding it must not complete as a successful compliant product (the invalidation of the row above). If it makes the limit a DIAGNOSTIC
> target, the product completes and the violation is reported in the completion, and the result is never presented as meeting the stricter guarantee.
> Which of the two holds is asked of the architecture level (docs/126 part IV); until then the `slack_max` field is a placeholder for that decision.
>
> **Output visibility under late detection (requirement NUM-V, new).** Every check that can invalidate a product completes BEFORE any of its results
> can be observed: the launch check of each block precedes that block's accumulation; the last block's launch check and the slack evaluation (which
> needs only the maxima of blocks already LOADED) precede the launch of the LAST block, hence precede the conversion of the product's first row; the
> destination is written only by rows converted after that point and is SEALED only after the last of them is committed. So a product found invalid at
> any block, including the last, has produced no row, written nothing to its destination and admitted no reader; a product found invalid can never have
> been reported or exposed as committed.

**An invalid product never completes successfully:** its LAST command cannot return DONE, its destination is never sealed (no reader is admitted,
docs/60), and no data of it is exported. **Retry is not the PE's:** the PE does not re-fetch, recompute references or re-run. The issuer learns the
cause from the completion and must supply correct references (or fall back to architecture A's execution for that product) in NEW commands; the
operands have to be delivered again. The cost of a late invalidation is therefore the whole product so far: a producer that underestimates is an
upstream defect, not a normal path.

**4.5 Metadata identity, lifetime, operand consistency.** A reference set is identified by (tensor identity, version / generation, row or column
range, K range): the same identity the operand's SOURCE descriptor carries (L1 entry and generation, or the external handle). The command issuer must
name references whose identity matches the product's operands; the PE compares what it can (the generation of an L1-resident reference region is
checked by the L1 like any read) and otherwise relies on 4.4. Lifetime in the PE: from the write of the reference registers before the first block to
finalization, abort or reset; never reused across products. Upstream lifetime, versioning and transport: docs/126.

## 5. What is NOT claimed

That B is approved; that it is accurate on real tensors; that the RTL engine, widened, still reproduces single jobs; that W = 56 is physically
feasible at 64 x 64; that references of run-time tensors can be produced at the targets without losing producer - consumer overlap.
