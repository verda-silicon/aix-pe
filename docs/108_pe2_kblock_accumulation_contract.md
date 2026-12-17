# 108. PE-2: K-block accumulation. Mechanisms, the numerical contract, required engine changes (P3; for Gate B)

> Status: PROPOSAL FOR GATE B. The numerical statements are DERIVED from the pinned definition (aix-arch `main` `279919eb`, docs/42) and from the existing
> engine (`rtl/matrix/mx_stream.v`, `mx_cell`); no RTL accumulates across K-blocks, so nothing here was or could be simulated on RTL, and no numerical
> experiment was run. Performance figures of the mechanisms are MODEL-ONLY and are in docs/107. No engine RTL was changed; the changes listed in section 5
> are what an implementation WOULD need and are not authorized.

## 1. Requirement and the upstream discrepancy

Owner (docs/105 item 1): PE-local accumulation across K-blocks is a REQUIRED PE-2 capability; accumulator precision is preserved across K-block
boundaries; no additional low-precision output conversion at intermediate boundaries.

**Upstream (pinned architecture, docs/42, row "K tiling"):** "part of the contract. Blocks are combined in binary32, so one K = 128 block and two
K = 64 blocks can differ in the last bit. The compiler fixes the tiling per kernel." That is combination AFTER conversion. **The owner's requirement and
the pinned architecture differ** (discrepancy AD-2, corrected from "gap" in docs/106 section 1). It is reported for architecture review; `aix-arch` is
not modified. What follows keeps every other part of docs/42 unchanged.

## 2. What the existing engine does (the baseline)

Per output element c[i][j] of ONE job (k <= KMAX = 128): operands are BF16 (sign, 8-bit significand, exponent); each product is an exact 16-bit
integer; it is placed in a two's-complement WINDOW of W = 48 bits at bit S - d, where S = W - 1 - 16 - log2(KMAX) = 24 and d is the product's exponent
deficit against the BLOCK MAXIMA of row i of A and column j of B; bits below the window are truncated toward zero per product; the window cannot
overflow for k <= KMAX; special values are sticky flags per cell; the window is converted ONCE, round to nearest even, to binary32 when the row is
drained. A job's rows are drained at its end. The maxima are computed while the job's operands are loaded and are snapshotted per job.

## 3. Mechanisms, reconciled with the candidates of docs/100

| mechanism | docs/100 | accumulator precision across K-blocks | status by the owner's decision |
|---|---|---|---|
| **M-0 single job** (k <= KMAX; larger K refused) | KA-0 | not applicable | the existing-engine BASELINE; not the sole final capability |
| **M-RES persistent engine-resident accumulator state**: the rows stay owned by the product between its K-blocks; one drain and one conversion at the end | KA-1 | preserved | candidate; needs engine control changes (section 5) |
| **M-SPILL accumulator-precision spill and reload, PE-local**: after a block the windows, their reference exponents and flags are written UNCONVERTED to PE-local storage and loaded back before the product continues | (new; a second form of KA-1) | preserved | candidate; needs an unconverted drain path and a preload path (section 5) |
| **M-B32 conversion per block, combination in binary32 inside the PE** | KA-2 | NOT preserved (one rounding per block) | this is the pinned architecture's numerics; a reference, not the default |
| **M-EXP conversion per block, partial results exported and reduced outside** | KA-3 | NOT preserved | reference alternative only |
| other feasible mechanism considered: a deeper operand buffer (larger KMAX) | - | preserved up to KMAX | KMAX is already at the schema's maximum (128); operand-buffer storage grows with KMAX x (R + 2 C); does not scale to K of several hundred. Not pursued |

## 4. The numerical contract (PROPOSED)

> ERRATA (added at the P4 review): superseded in part by docs/113: S stays 24 and W is widened; "bit-identical to one job" holds for EXACT references;
> a pre-pass for the references is not an equal option (it doubles operand traffic for long products). The contract is CONDITIONAL on docs/116.

A PRODUCT is one output tile c = A x B with inner dimension K, executed as G K-blocks b = 1..G over consecutive, disjoint k-ranges that together cover
0..K-1. The partition into K-blocks is fixed by the command (upstream already makes the tiling part of the contract).

| item (docs/105) | contract |
|---|---|
| **accumulator representation and precision** | unchanged: per output element one two's-complement window of W = 48 bits with S fraction bits below the largest representable product, plus the sticky special-value flags; per row and per column one reference exponent. Between K-blocks the state of a product is exactly this: m x n windows and flag sets, m row references, n column references. No other format is introduced; when the state is stored outside the engine (M-SPILL) the same fields are stored |
| **reference exponents (alignment)** | **R-COMMON (proposed default):** the row and column references of a product are the maxima over the WHOLE inner dimension K, the same for every K-block. **R-RUNNING (alternative):** block b uses the running maxima over blocks 1..b; when a reference rises by delta the carried window is shifted right by delta, truncating toward zero (the rule products already follow), before the block's products are added |
| **accumulation order** | inside a block: irrelevant (integer addition), as today. Across blocks: in block order. **With R-COMMON the result does not depend on the order or on the partition at all** (every product has the same place in the window whatever block it is in). With R-RUNNING it depends on the partition and order through the truncations of the realignments; bit-identity across partitions is then NOT claimed and not required |
| **K-block partitioning semantics** | R-COMMON: a product executed as G blocks gives, bit for bit, the result the same engine would give as ONE job of inner dimension K with the same S (by derivation: same alignment, associative integer sum, one rounding). R-RUNNING: equal to that whenever no reference rises after the first block or the bits shifted out are zero; otherwise it differs by at most G - 1 truncations of less than one window unit each |
| **rounding and conversion points** | exactly ONE conversion per product: window to binary32, round to nearest even, at FINALIZATION. None at a K-block boundary. Truncation toward zero below the window per product (unchanged) and, with R-RUNNING only, at a realignment: window-domain truncations, not output conversions |
| **overflow** | the window must not overflow (docs/42: "impossible by construction"). With S = 24 that is guaranteed for K <= 128 only. For a product of K > KMAX the pinned formula is applied to K: **S = W - 1 - 16 - ceil(log2(K_max_product))** (K_max_product = 1024 gives S = 21: three fraction bits fewer below the largest product; 37 bits of the sum remain exact above the truncation point). Whether S is a static parameter for the largest supported product (then single-block results can differ in rare truncation cases from today's S = 24) or a per-product setting is a decision for P4. No saturation and no overflow flag is introduced |
| **special values** | the sticky flags accumulate over the whole product exactly as over one job: any NaN operand, inf x 0, or +inf and -inf anywhere in the sum give the canonical quiet NaN; otherwise an infinity of the right sign; the flags, not the window, decide. An exact zero sum gives +0 |
| **initialization** | first K-block of a product: windows zero, flags clear; references loaded (R-COMMON: the product's maxima, supplied with the operands or the command; R-RUNNING: the first block's own maxima) |
| **continuation** | a continuation block adds to the carried state. It names the product it continues; a continuation without a live product of that identity is refused. Between blocks the state is either in the engine (M-RES: the rows stay owned, nothing else may use them) or in PE-local storage (M-SPILL) |
| **finalization** | the last block: after its last product the rows are converted and drained under the output contract PE2-IF-OUT; the product completes exactly once; the rows are released |
| **reset, flush, abort** | a reset of the PE or an abort of the command discards the product's accumulator state (in the engine and in PE-local spill storage); the product completes as ABORTED; no partial result is delivered and none is defined. An L1 port flush does not touch engine-resident state but aborts the transfers the product waits for, hence the product |

**Justification of the default (R-COMMON).** It is the only rule under which K-blocking is numerically invisible, it needs no shifter on the
accumulator, and it keeps "one rounding". Its cost is that the maxima of a row of A and a column of B over the whole K must be known before the first
block: today the engine computes a block's maxima while that block is loaded. They are a few bits per row and column and can travel with the operand
(computed by its producer) or be found by a pre-pass over the operand in the L0; which, is a P4 question (it touches PE2-IF-CMD and the operand format).
R-RUNNING needs no such knowledge and one right-shift per reference rise, and gives up partition independence.

## 5. Changes of existing engine RTL each mechanism would need (NOT authorized; for the decision only)

| mechanism | engine (`mx_stream`, `mx_cell`) | result path | elsewhere |
|---|---|---|---|
| M-0 | none | none | larger K refused at the command interface |
| M-RES with R-COMMON | job control: a CONTINUE attribute (a non-final block does not drain; row ownership persists across the product's jobs; the next block may be launched one block length after the previous one); the block-exponent registers take the PRODUCT's references instead of recomputing them per block; S chosen for the largest product | none (one drain per product, as a job today) | references delivered with the operands or by a pre-pass |
| M-RES with R-RUNNING | as above, and per cell a right-shift of the accumulator when a reference rises (a datapath change in `mx_cell`) | none | none |
| M-SPILL | an unconverted drain (bypassing `win2f32`) and a PRELOAD of windows and flags into the accumulator rows (a new write path into `mx_cell`); references saved and restored | result FIFO and writeback carry 48-bit windows with flags for spilled rows; a format tag | PE-local storage for the spilled state (L0 space or dedicated), its ownership and lifetime |
| M-B32 | none | an adder in binary32 and a read-modify-write of the partial result in the L0 (a small fixed function, not a general epilogue) | none |
| M-EXP | none | none | the reduction is outside the PE |

## 6. What is recommended for Gate B (decision requested; performance evidence in docs/107, MODEL-ONLY)

1. **Default mechanism: M-RES with R-COMMON.** It meets the requirement exactly (accumulator precision, one conversion), is partition-independent,
   needs no accumulator shifter and no new storage format, and is the fastest mechanism in the model.
2. **M-SPILL only where a product must be interrupted** (another product interleaved in the same partition, or accumulator state held across a long
   wait): it preserves precision but costs a reload per block and unconverted traffic, and it is the largest engine change. Whether PE-2 needs
   interruption at all is a P4 question for the command interface.
3. **M-0 stays as the baseline; M-B32 and M-EXP as references** (M-B32 reproduces the pinned architecture's numerics, which the owner's requirement
   supersedes for PE-2).
4. **Open for P4:** the source of the product-wide reference exponents; S static or per product; the largest product K to support.
