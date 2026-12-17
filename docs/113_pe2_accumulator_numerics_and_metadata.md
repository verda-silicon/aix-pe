# 113. PE-2 P4: product length, accumulator representation, product-wide reference exponents

> Status: P4 SPECIFICATION, PROPOSED; **CONDITIONAL** on the architecture-level decision requested in docs/116: the numerical contract is NOT FROZEN.
> Everything here is DERIVED by reading the existing engine (`rtl/matrix/mx_cell.v`, `mx_stream.v`, `win2f32.v`, unchanged) and the pinned definition
> (aix-arch `main` `279919eb`, docs/42). No RTL accumulates across K-blocks; **no simulation and no numerical experiment was run for this document**; the
> tables are closed-form arithmetic (`tools/pe2_p4_tables.py`). Bounds are worst-case bounds, not measured error distributions (a bounded software
> study is proposed in docs/117 section 7). Supersedes the parts of docs/108 that it corrects (section 8).

## 1. Two lengths

| name | meaning | value |
|---|---|---|
| **KMAX** | the depth of ONE engine job: the operand buffers hold KMAX elements per row (A) and KMAX rows (B) | 128 at every scale (the schema's maximum); unchanged |
| **KPRODUCT_MAX** | the largest inner dimension of ONE LOGICAL PRODUCT, accumulated in the engine across its K-blocks and converted once | to be decided; evaluated here: 4096, 8192, 16384, 32768, and 65536 as sensitivity |

A logical product of inner dimension K is executed as G = ceil(K / k_block) engine jobs (K-blocks), k_block <= KMAX. KMAX fixes operand-buffer storage;
KPRODUCT_MAX fixes only accumulator growth bits and one counter.

## 2. The representation as the engine has it

Operand: BF16 prepared to sign, 8-bit significand m (hidden bit included; subnormals and zeros without it), biased exponent ee (subnormals and zeros
ee = 1; NaN and infinity carry m = 0, ee = 1 and a flag, so they contribute nothing to the window and nothing to the exponent maxima). A cell receives
the deficit of each operand against its REFERENCE exponent (6 bits, saturating at 63) and forms d = da + db. The product p = ma x mb (16 bits, at
most 255^2 = 65,025) enters the accumulator as p x 2^(S - d) when d <= S, as floor(p / 2^(d - S)) when S < d < S + 16, and as nothing when
d >= S + 16; the sign is applied after the truncation, so truncation is toward zero per product. The accumulator is two's complement of W bits. Its unit
is U = 2^(ea + eb - 268 - S), where ea, eb are the row's and the column's reference exponents. Conversion (`win2f32`): the W-bit value times U, rounded
to nearest even to binary32 once, with gradual underflow and overflow to infinity; the sticky flags override.

Two facts of the RTL that matter below (corrections of docs/110 section 5): (1) `mx_cell` declares the parameter S but its datapath uses the LITERAL
24 for the shift and a 40-bit magnitude, so **S is not a free parameter of the existing cell**: any S other than 24 is a datapath change of every cell;
(2) the accumulator width W is a true parameter of the cell and of the converter.

## 3. What the width and the fraction bits must satisfy

**(a) Overflow (a hard bound).** The sum of K products is at most K x 65,025 x 2^S in magnitude. The window cannot overflow, for any operands and any
order, exactly when K x 65,025 x 2^S <= 2^(W-1) - 1; it suffices that **log2(KPRODUCT_MAX) + 16 + S <= W - 1**. This is the pinned formula with
KPRODUCT_MAX in the place of KMAX. It is a WORST-CASE bound (every product at the largest magnitude, same sign, zero deficit). The pinned contract has
no saturation and no overflow flag ("impossible by construction"); a statistical growth bound would need both and is not proposed.

**(b) The growth bound does not choose S (the owner's point).** Solving (a) for S at a fixed W = 48 gives S = 31 - log2(KPRODUCT_MAX): 16 for 32768.
That removes fraction bits to make room for growth and changes the numerical behaviour of EVERY result, single jobs included. S has its own requirement:

**(c) Truncation error.** A product with d > S loses less than one unit U; products with d <= S lose nothing. So the accumulated value differs from the
exact sum of products by less than N_t x U, N_t <= K the number of products with deficit above S (all errors toward zero per product: they add up when the
products have one sign and partly cancel otherwise). The final rounding adds at most half an ulp of the result. If the result's leading bit is at window
position p, its binary32 ulp is 2^(p - 23) U, so the truncation error is below **K x 2^(23 - p) ulp**. For a result at the scale of ONE largest product
(p = S + 15) this is K x 2^(8 - S) ulp: 2^-9 ulp today (K = 128, S = 24). A smaller result (cancellation) has a proportionally larger relative error in
ANY fixed window; the absolute bound, K x 2^-(S + 16) of the largest representable product, is what the window guarantees.

**(d) Exponent window.** A product more than S + 16 bits below the largest representable product of its row and column contributes nothing. With
product-wide references (section 5) the reference of a row is the maximum over the whole K, not over one block of 128, so it is at least as high as
any block's: elements of a "quiet" block are aligned lower than they would be alone. This is exactly what one long job would do and is inherent in
accumulating the product in one window.

**(e) Compatibility of single jobs.** A product of one block with its own block maxima as references must give today's result (docs/111 item 6).
It does, bit for bit, **if and only if S = 24**: with S = 24 a wider W changes nothing (the sum is the same integer; the converter is width-generic).

## 4. Options for KPRODUCT_MAX, W and S

<!-- table:numerics -->
| KPRODUCT_MAX | W (accumulator bits) | largest S without overflow | single-job results bit-identical to today (S = 24) | worst-case truncation error, ulp of a result at largest-product scale | exponent window below the largest product (bits) | note |
|---|---|---|---|---|---|---|
| 128 | 48 | 24 | yes (today) | 2^-9 | 40 | the existing engine |
| 4096 | 48 | 19 | no | 2 | 35 |  |
| 4096 | 56 | 27 | no | 2^-7 | 43 |  |
| 4096 | 64 | 35 | no | 2^-15 | 51 |  |
| 4096 | 53 | 24 | yes | 2^-4 | 40 | smallest W that keeps S = 24 |
| 8192 | 48 | 18 | no | 8 | 34 |  |
| 8192 | 56 | 26 | no | 2^-5 | 42 |  |
| 8192 | 64 | 34 | no | 2^-13 | 50 |  |
| 8192 | 54 | 24 | yes | 2^-3 | 40 | smallest W that keeps S = 24 |
| 16384 | 48 | 17 | no | 32 | 33 |  |
| 16384 | 56 | 25 | no | 2^-3 | 41 |  |
| 16384 | 64 | 33 | no | 2^-11 | 49 |  |
| 16384 | 55 | 24 | yes | 2^-2 | 40 | smallest W that keeps S = 24 |
| 32768 | 48 | 16 | no | 128 | 32 |  |
| 32768 | 56 | 24 | yes | 2^-1 | 40 |  |
| 32768 | 64 | 32 | no | 2^-9 | 48 |  |
| 65536 | 48 | 15 | no | 512 | 31 |  |
| 65536 | 56 | 23 | no | 2 | 39 |  |
| 65536 | 64 | 31 | no | 2^-7 | 47 |  |
| 65536 | 57 | 24 | yes | 1 | 40 | smallest W that keeps S = 24 |
<!-- end -->

Reading: at W = 48 the growth bound forces S below 24: single-job results change, the worst-case truncation error of a result at largest-product
scale rises from 2^-9 ulp to 2 ... 512 ulp, and every cell's datapath changes. Keeping S = 24 and widening W by log2(KPRODUCT_MAX / 128) bits keeps
single-job behaviour bit-identical and leaves the cell's shift untouched; the worst-case truncation bound then grows only with K (more products can each
lose one unit). W = 64 with S = 32 would restore today's 2^-9 ulp bound at K = 32768 but changes single-job results (more exact in the rare truncation
cases) and the cell's shifter.

**Workload grounding (pinned architecture, `model/aixv2/workloads.py`).** The inner dimension of a matrix product in the listed decoder workloads is
the model width d or the feed-forward width d_ff: d = 4096 ... 8192; d_ff = 12288 (Qwen3-235B), 14336 (Llama-3.1-8B), 18432 (DeepSeek-V3 dense layers),
28672 (Llama-3.1-70B), 29568 (Qwen2.5-72B); experts 1536 and 2048. The longest reduction is the feed-forward down-projection, K = d_ff. 4096 covers no
down-projection of a listed dense model; 8192 covers every K = d product; 16384 covers the two smallest d_ff; **32768 is the smallest power of two that
covers every listed workload**; 65536 is needed by none. Whether the reduction of a down-projection is kept in one PE or sharded along K is an upstream
scheduling decision that this repository cannot settle (the pinned cost model shards OUTPUT columns over PEs, which leaves K whole).

**Recommendation (PROVISIONAL, conditional on docs/116).** Static **W = 56, S = 24, KPRODUCT_MAX = 32768**: no overflow by construction up to the
largest listed reduction length; single-job results bit-identical to the existing engine; the cell's alignment datapath unchanged; 8 more accumulator
bits per cell (at 64 x 64: 32,768 more accumulator flip-flops and a 56-bit converter input; no area or timing is claimed; upstream reports a 64-bit
window at about 11 % more per cell, its own figure, not re-derived). Worst-case truncation error of a result at largest-product scale: half an ulp at
K = 32768, and K x 2^-16 ulp for any shorter product (2^-9 at K = 128, as today). Product-specific are only the reference exponents. W = 64, S = 24
would raise KPRODUCT_MAX to 2^23 at the same numerics; nothing listed needs it. A product longer than KPRODUCT_MAX is refused at the command interface.

## 5. Product-wide reference exponents

**What they are.** For a logical product c = A x B (m x K x n): **aref[i]**, i < m: an 8-bit biased exponent with aref[i] >= ee(a[i][k]) for every k
in 0..K-1; **bref[j]**, j < n, likewise for the column j of B. ee as in section 2 (special values and zeros count as 1). m + n bytes per product:
128 bytes at 64 x 64, which is two L1 words at every scale (a word holds as many bytes as the array has rows).

**Validity, exactness, and what the result depends on.**
- VALID: every reference is at least the true maximum. Then no deficit is negative and the accumulation is well defined.
- EXACT: every reference equals the true maximum over the whole K.
- **The result is a function of the operands AND the references.** For given references it is independent of the K partition, of the block order and of
  stalls (section 6). With EXACT references it is the result one job of inner dimension K would give. A valid but inexact reference that is higher by
  t bits moves that row's or column's products t bits down: t fraction bits fewer for them, still a defined result, but a DIFFERENT one in truncation
  cases. Hence the proposed rule: **references must be exact for a result that software can reproduce from the operands alone**; the PE enforces validity
  and REPORTS inexactness (below); whether inexact references are an error or a declared mode is part of the decision of docs/116.

**Where they come from: the three alternatives.**

| | upstream-supplied metadata | pre-scan during operand preparation | dynamic adjustment (running maxima) |
|---|---|---|---|
| who computes | weights: the compiler, offline. Activations: whatever produces the BF16 tensor (outside PE-2: the PE's results leave as binary32; the conversion to BF16 is the epilogue's or the vector unit's), as maxima per row or column segment, reduced to the product's K by the producer, the global processor, or the PE at PREPARE | the PE reads the whole A band (m x K) and B band (K x n) once before the first block and reduces the exponents | nobody: block b uses the maxima of blocks 1..b; when a reference rises, the accumulators are shifted right |
| data scanned in the PE | none (references delivered) or the per-block sidecar (m + n bytes per block) | all operands of the product, a second time | none |
| traffic (64 x 64, K = 32768) | 128 B per product; or 32 KiB of sidecar if the PE reduces | 8 MiB extra per product (operand traffic doubles) | none |
| buffering | two L1 words, or none if inline | the bands do not fit the L1 beyond K of about 2,000 at 64 x 64 (512 KiB of L1 against 8 MiB): they must be fetched twice from the external side | none |
| start-up latency before the first block | one small transfer (two words); with sidecar reduction about 128 link cycles at K = 32768 (0.4 % of the product) | about 32,768 link cycles at K = 32768: roughly the product's whole compute time again | none |
| engine cost | reference registers and comparators (docs/114) | a new exponent-scan datapath in the transfer path, plus the above | a W-bit right shifter per cell (or a serialized realignment that stalls the array), plus truncation at every rise |
| numerics | partition-invariant; equals one long job when exact | the same (references exact by construction) | depends on partition and block order through the realignment truncations; no invariance |
| streaming | preserved | NOT preserved for long products (the operands pass twice) | preserved |
| needs from upstream | an operand-metadata definition and its producers (gap AD-6) | nothing | nothing |

**Selected for the specification (conditional): upstream-supplied references, delivered with the product's first block, validated in the PE.** A
pre-scan undermines streaming exactly for the long products that need K-blocks; dynamic adjustment gives up partition invariance and costs a shifter
in every cell. An OPTIONAL preparation-time reduction of a per-block sidecar (the PE reads m + n bytes per K-block and takes the maxima) is specified
as a variant because it keeps the producer's job local (one maximum per row or column segment as the tensor is written); it is not in the baseline.
**Future K-block exponent information is therefore not free: it is an upstream obligation with a cost** (comparators and one byte per row or column
segment where BF16 tensors are produced; an offline pass for weights; delivery of two words per product).

**Granularity.** One reference per output row (over the product's A row band) and one per output column (over its B column band): the pinned "scaling
granularity per output element (row maximum x column maximum)" unchanged. Not per tile, not per tensor: a coarser bound is valid but costs fraction bits.

**Delivery and lifetime.** The first block's descriptor names the references (docs/115: a small L1 region with its token, or a resident handle). They are
loaded into the product's reference registers BEFORE the first block is launched, are immutable while the product is live, and die with the product
(finalization, abort or reset). Continuation blocks carry none.

**Consistency requirements.** (1) The same references for every block of the product: guaranteed by construction (registers written once per product).
(2) VALID against every block: checked (below). (3) Operand identity: the references belong to the bands the blocks deliver; the PE cannot check that
beyond (2); it is the command issuer's obligation.

**Validation and invalid-metadata handling.** The engine already computes each loaded block's maxima per row and column (it needs them today). Before a
block of a multi-block product is launched they are compared with the references:
- block maximum > reference for a row or column the block uses: **METADATA_INVALID**. The block is NOT launched (no product of it enters a cell), the
  product is aborted (accumulators discarded, rows released, destination not sealed), the block's command completes with the error, later blocks of the
  product complete as aborted. Without this check an out-of-range element would be silently dropped (a negative deficit saturates to "below the window").
- at finalization the running maximum of the block maxima is compared with the references: any difference sets **REFERENCE_INEXACT** in the completion
  record (a status, not an error, unless docs/116 decides otherwise).
- a multi-block product without references is refused at acceptance. A single-block product may omit them: it then uses its own block maxima, exactly
  as a job does today.

## 6. Invariance (by derivation)

For fixed references, W and S, and K <= KPRODUCT_MAX: every product a[i][k] x b[k][j] enters cell (i, j) with a deficit that depends only on its two
operands and the two references; the accumulator holds the integer sum of these terms (no overflow by 3a; integer addition is associative and
commutative); cells update only on valid products, so idle or stalled cycles and waits between blocks change nothing; conversion happens once. Hence the
result is **independent of the number and sizes of the K-blocks, of their order, and of timing**. This is a derivation from the cell's equations, not a
proof on RTL and not a simulation result; its RTL counterpart is verification obligation ENG-V4 of docs/114.

## 7. Long-product blocking and resource occupancy

One product at 64 x 64 in blocks of 128, engine-resident (k cycles per non-final block, k + n - 1 for the last). Lower bounds are closed forms; the
"modelled rate" column scales the cycle model's K = 512 result (4,600 cycles for 24 blocks, docs/107) linearly and is a PROJECTION outside anything
modelled (no run was made at these lengths).

<!-- table:occupancy -->
| product K | K-blocks | array cycles (lower bound) | operand bytes (A and B bands) | link cycles for the operands (256 B / cycle) | operand demand / supply | cycles at the modelled rate (PROJECTED, extrapolated) | metadata: product references | metadata: per-block sidecar reduced in the PE | pre-scan: extra operand traffic |
|---|---|---|---|---|---|---|---|---|---|
| 512 | 4 | 575 | 128 KiB | 512 | 0.89 | 767 | 128 B | 0.5 KiB | 128 KiB |
| 4096 | 32 | 4159 | 1024 KiB | 4096 | 0.98 | 6133 | 128 B | 4.0 KiB | 1024 KiB |
| 8192 | 64 | 8255 | 2048 KiB | 8192 | 0.99 | 12267 | 128 B | 8.0 KiB | 2048 KiB |
| 16384 | 128 | 16447 | 4096 KiB | 16384 | 1.00 | 24533 | 128 B | 16.0 KiB | 4096 KiB |
| 32768 | 256 | 32831 | 8192 KiB | 32768 | 1.00 | 49067 | 128 B | 32.0 KiB | 8192 KiB |
| 65536 | 512 | 65599 | 16384 KiB | 65536 | 1.00 | 98133 | 128 B | 64.0 KiB | 16384 KiB |
<!-- end -->

- **What a live product occupies:** the accumulator rows of its partition (all m rows) for its whole duration: nothing else can compute in that partition;
  its reference registers; its destination region (acquired, unsealed); one entry of the product table. It does NOT occupy the operand contexts between
  blocks (they turn over per block), the result path (idle until the last block), or the L1 beyond the operands in transit.
- **Head-of-line blocking:** with one accumulator context per partition and no preemption (owner, docs/111 item 2), every later command of that partition
  waits for the product: about 33,000 cycles at the lower bound and about 49,000 at the modelled rate for K = 32768 at 64 x 64, against 191 cycles
  for a single 64 x 128 x 64 job. In SPLIT mode the other partition is unaffected. This latency is inherent in the product, not added by the mechanism:
  per-block conversion would occupy the array at least as long (k + n - 1 per block).
- **Bandwidth:** resident accumulation shortens the array's interval per block from k + n - 1 = 191 to k = 128 cycles, which raises the operand demand of
  a stream of blocks from 0.67 to **1.00 of the link supply** (two bands of 16 KiB per 128 cycles against 256 B per cycle). A long product is therefore
  bound by operand delivery, not by the array, with NO margin for latency, gating or single-port banks: the modelled K = 512 result (192 cycles per
  block) already shows it. Operand reuse (a resident weight band) is impossible beyond what the L1 holds (at 64 x 64 with 1024 words per bank: 32 blocks of one band, K = 4096).
- **Waiting between blocks** costs nothing but time: accumulators hold.

**Does the 4,600-cycle projection include the metadata costs? No.** The cycle model's resident mode changed drain timing only. It excludes: the delivery
of the references (two L1 words per product: one small transfer each, six products in that run); any sidecar reduction; any pre-scan (which would add
the operand traffic a second time: about 512 link cycles per K = 512 product, i.e. roughly +3,000 cycles on that run, making a pre-scanned resident
product SLOWER than per-block conversion at 5,286); the block-launch reference check; and every timing effect of the engine changes. With delivered
references the omitted cost is small but not zero and is not quantified by a model run.

## 8. Corrections of earlier documents

| where | statement | correction |
|---|---|---|
| docs/108 section 4, docs/110 section 5 | "S chosen for the largest product (a parameter today)"; S = W - 1 - 16 - ceil(log2 K) at W = 48 (S = 21 for K = 1024) | S is a declared parameter but a literal in the cell's datapath. Lowering S is not the proposal any more: W is widened and S stays 24 (section 4) |
| docs/110 section 5 | "No change of `mx_cell`'s datapath" for the recommended contract | holds only with S = 24; the accumulator WIDTH of every cell changes (W 48 to 56), and the cell needs the continuation qualifier on its `first` input's source (docs/114) |
| docs/108 section 4 | R-COMMON "bit-identical to one long job" | true for EXACT references; with valid inexact references the result is defined but can differ (section 5) |
| docs/108, docs/110 | the references "can travel with the operand or be found by a pre-pass" as equal options | a pre-pass doubles operand traffic and start-up for long products (section 5); and PE-2 does not produce BF16 tensors, so activation references are an upstream obligation |
