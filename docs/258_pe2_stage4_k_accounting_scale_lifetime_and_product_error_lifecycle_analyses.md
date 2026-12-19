# 258. PE-2 Stage 4: three analyses: accepted versus accumulated K; lifetime conditions of direct scale derivation; the held product-error lifecycle

> Status: **ANALYSIS, documentation only** (owner, docs/254 sections 6, 7, 8). By reading the accepted Stage 3 engine `pe2/stage3/rtl/mx_stream_r.v` (line numbers of that file) and the contract S4C r1 (docs/255). Nothing was built, elaborated, simulated or solved. **No RTL mechanism is selected or frozen here.** Statements about a future ENG-P are requirements or conditions, not facts.

## 1. Accepted versus accumulated K

### 1.1 Semantics (the contract: docs/255 K-clauses)

| quantity | meaning | changes when |
|---|---|---|
| KT | declared total of the product | set at FIRST |
| **KA** accepted (reserved) K | sum of k of the ACCEPTED blocks | + k at acceptance of a block; at nothing else |
| **KC** accumulated K, per row | sum of k of the blocks whose every term has been added to that row | when a launched block's last term for the row has been added |
| outstanding, per row | KA - KC | a block accepted and not yet completely added: staged, or travelling through the array |

| event | KA | KC | product |
|---|---|---|---|
| block REFUSED | unchanged | unchanged | unchanged (stays LIVE if it was) |
| block ACCEPTED | + k | unchanged | LIVE |
| accepted block launched and its terms added to a row | unchanged | + k for that row | LIVE (or FINAL for LAST) |
| accepted block FAULTS at its launch | unchanged (it was accepted) | **never grows by this block** | **ERROR** |
| abort, acknowledgment of an error, reset | discarded | discarded | IDLE |

| requirement | statement |
|---|---|
| successful finalization of a row | KC = KA = KT for that row, AND the product is in FINAL (not ERROR, not aborted) |
| a failed accepted block is not a contribution | after a fault KA > KC permanently for every row the block would have fed; the product is in ERROR; K-8 can never hold again for it |
| a refused block advances neither | X-1 |
| bound used by the arithmetic | terms at a cell since initialization <= KC + (terms of the block in flight so far) <= KA <= KT <= 32,768 (docs/257 premise B-4) |

### 1.2 Why one physical counter can be enough (the mechanism is NOT selected)

In ENG-R a partition has one staging register and launches staged work itself, in order (lines 196 to 199, 248 to 255); a row is offered only when its slot's countdown has expired, that is after the last term of the launched job for that row (lines 228 to 233, 379). If the product engine keeps these properties:

| invariant | gives |
|---|---|
| KI-1 blocks of a product launch in acceptance order, one at a time | KC grows in the order KA grew |
| KI-2 a fault occurs only at a block's launch and moves the product to ERROR | once any accepted block failed, the product is ERROR: no row can be offered |
| KI-3 a drain is allocated only when the LAST launches successfully | every earlier accepted block launched successfully (else KI-2), so all of KA except the LAST's k is already launched |
| KI-4 a row is offered only after every term of the LAST for that row has been added | then KC = KA for that row |
| KI-5 the LAST was accepted only with KA = KT (K-5) | then KC = KA = KT |
| KI-6 terms reach every cell in launch order: every earlier block's terms for a row precede the LAST's terms for that row (the array advances in lockstep; to be stated and proved, not assumed) | with KI-4: when the LAST's terms for a row are in, so are all earlier blocks' |

then K-8 holds for every offered row with KA as the only counter, and KC is a GHOST of the verification, not a register. Whether ENG-P is built so, or with a second counter, or with a per-block "contributed" flag, is left open; **the acceptance criterion is K-6 to K-8 and K-11, proved against a ghost KC.**

Subtlety to be carried into the properties: with blocks pipelined (a CONT accepted while the previous block's terms are still travelling) KA - KC is positive for a while in a healthy product; "no outstanding contribution" is required at the offer of a row, not at all times.

## 2. Direct scale derivation: lifetime analysis

### 2.1 What exists in the accepted Stage 3 engine

| fact (line) | |
|---|---|
| at a successful launch every row and column scale of the allocated slot is COPIED: from the references for a reference-using job, from the block maxima otherwise (265 to 271) | the per-slot snapshot `sea`, `seb` |
| the converter's scale is read from the draining slot's copy at the row being drained (396 to 403) | - |
| a reference-using job keeps its configuration IN USE from acceptance until its LAST ROW IS ACCEPTED on the output (446, 447, 478 to 480); while IN USE every WRITE, COMMIT, CLEAR is refused (456, 463, 464) | **the references outlive the whole drain already** |
| a start with references needs COMMITTED, one without needs EMPTY (182, 183) | while a reference-using job is staged, computing or draining, NO other start is accepted in the partition |
| consequence | **in the accepted engine there is no overlap between a NON-ABORTED reference-using job and a LATER job of the same partition** (an aborted one may still be draining internally while new work starts: LT-3 case C)**:** the compute / drain overlap of consecutive jobs exists only between jobs without references, or from a job without references (still draining) to a following reference-using one |

So for reference-using work the per-slot copy duplicates values that are already stable until the job's last row. The copy is NEEDED for jobs without references: their scales are block maxima of operand contexts that the next load overwrites while the job still drains.

### 2.2 Conditions under which direct derivation is admissible (LT-1 to LT-6)

"Direct derivation": for a slot marked reference-using, the scale at the converter is formed from the partition's reference registers at the logical row being drained and at the column; for other slots from the slot's snapshot, as today.

| id | condition (docs/254 section 7) | analysis | status |
|---|---|---|---|
| **LT-1** stable through every dependent accumulator and conversion lifetime | the product's reference set must not change from the acceptance of FIRST to the acceptance of the product's last row | the configuration is IN USE over exactly that interval (R-3); in ENG-R this holds for a job (Q-3, Q-6 proved for one job; at 64 x 64 only by the reformulation with cut points). For a product the interval is longer (all blocks, all waits); the same mechanism applies if IN USE is tied to the product state instead of one job | **a requirement of Stage 4** (reference-lifetime property); plausible by construction; NOT yet proved for products |
| **LT-2** backpressure cannot permit premature reference reuse | the configuration must leave IN USE only at the acceptance of the LAST row, not at the offer of a row or at the end of accumulation | ENG-R ends the use at `row_fire` of the last row (446, 447), which is an ACCEPTED row; a stalled output holds IN USE | a requirement; a property: "a row of a reference-using product offered => configuration IN USE" |
| **LT-3** earlier output and later initialization cannot be mis-associated | case A: an earlier job WITHOUT references still draining while a product's references are written and its FIRST accepted (possible, as in ENG-R): the earlier job's rows must take their scale from ITS snapshot, the product's from the references; the selector is the slot's "reference-using" mark. Case B: an earlier reference-using product draining while a later product is initialized in the same partition: **impossible by LT-1** (no configuration action and no start is accepted before the last row). Case C: an ABORTED earlier job still draining internally while a new configuration is written and a new product initialized (possible: an abort empties the configuration at once): the aborted job's rows read the NEW references but are discarded, never offered; the new product's rows are in the other slot; the aborted job's terms still in flight are also aligned against the new references, into rows that are discarded | case A needs a property on the selector; case C needs "a discarded row's scale is never observable" (F-5 of Stage 3: no row is offered for a squashed slot). **At most one reference-using, non-discarded job or product exists per partition** (Q-6, to be re-proved for products) makes "the partition's references" unambiguous |
| **LT-4** partitions isolated | reference registers, marks and state are per partition; the shared converter bank (candidate: one bank) serves one partition per cycle, so the scale selector must follow the served partition | a connectivity property plus the arbitration; was structural in Stage 3 for the snapshot path | a requirement; structural check plus a property per partition |
| **LT-5** abort, reset and fault preserve independent lifetimes | abort / fault of partition p: p's configuration EMPTY; the OTHER partition's references untouched (Q-4). Reset: everything. A fault in p during an earlier snapshot-job's drain in p: that job reads its snapshot, unaffected | as Stage 3 for the configuration; new for the product error state: in ERROR nothing of the product is offered, so no scale of it is observable |
| **LT-6** legacy and single-job compatibility | outputs must equal ENG-R's. They do if and only if, in ENG-R, the snapshot of a live reference-using job equals the references at every offered row, which is exactly the property Stage 3 did NOT prove (VL-1). It is true by the argument of 2.1 (copy at launch; references frozen until the last row) and by 1,295 simulated jobs, **not by a completed proof** | **direct derivation does not remove the obligation; it changes what has to be proved:** from "a copied memory equals its source over time" to "a register set does not change over an interval" (LT-1) plus a combinational path |

### 2.3 Connectivity is not association

Direct wiring gives "the scale is a function of the partition's CURRENT references". Scale association (R-5) is the temporal statement "those current references are the ones committed for THIS product, and the terms in the accumulator were aligned against the same ones". What closes the gap:

| needed | form of evidence proposed |
|---|---|
| the references at any offered row equal the references at the product's FIRST acceptance | a ghost register per symbolic row and column index, loaded at FIRST acceptance, compared at every offered row and at every launch check and alignment use; with LT-1 as an invariant. The ghost is a single register, not a memory written at many indices |
| the configuration was continuously IN USE in between (no EMPTY and re-commit) | lifecycle invariant: product LIVE or FINAL => IN USE (X-9) |
| the rows drained are the product's | ownership (A-9) |
| alignment used the same set | the deficit path reads the same registers (structural) plus the ghost comparison |

### 2.4 Does direct derivation cost approved concurrency? Where a snapshot must stay

| concurrency | in accepted ENG-R | with direct derivation | verdict |
|---|---|---|---|
| job without references draining while the next job without references computes | yes (the engine's compute / drain overlap) | unchanged: those jobs keep the snapshot | **snapshot RETAINED for jobs without references** |
| job without references draining while a product's references are written and its FIRST runs | yes | unchanged (LT-3 case A) | retained snapshot for the earlier job; selector property |
| reference-using job or product draining while the NEXT reference-using work of the same partition is configured and started | **no: not possible in the accepted engine** (2.1) | not possible | **nothing approved is lost.** If product-to-product overlap in one partition is REQUIRED later, direct derivation alone cannot give it: the draining product would need a retained per-slot snapshot (as today) or a second reference bank. That is a separate requirement and a joint decision (J-4); it is not introduced, and not precluded, by this analysis |
| retirement | at the last accepted row | unchanged | - |

**Conclusion of the analysis (not a decision): direct derivation is compatible with every concurrency and retirement behaviour of the accepted Stage 3 engine; it is admissible under LT-1 to LT-6, of which LT-1, LT-2, LT-3 are properties to be PROVED in Stage 4; the snapshot stays for jobs without references. The functional requirement R-5 and the mandatory verification obligation (docs/259 M-6) are the same under either mechanism.**

## 3. Held product-error lifecycle

### 3.1 The selected disposition (owner, docs/254 section 8)

A product that faults after acceptance enters ERROR and is HELD there until explicit acknowledgment, abort, or reset. No automatic silent retirement.

| in ERROR | requirement (docs/255 X-4) |
|---|---|
| finalization | impossible: no row offered, no completion, ever |
| continuation | impossible: CONT and LAST are refused |
| new work in the partition | FIRST and SINGLE are refused: no silent reuse of the partition or of the persistent state |
| persistent state | accumulators and row ownership stay held, unread and unreused |
| observability | the error disposition is observable for as long as the state lasts (a level, in whatever encoding); the Stage 3 failure pulse alone is not sufficient for a product |
| leaving | acknowledgment or abort: discard, partition released once, IDLE. Reset: IDLE |
| independent work | an earlier job or product already in its drain completes; the other partition is unaffected |

### 3.2 Refusal versus fault

| | pre-acceptance REFUSAL | post-acceptance FAULT |
|---|---|---|
| when | in the cycle the block is presented | at the accepted block's launch check |
| decided from | the block as presented and local state | the data loaded |
| effect | none | block dropped; product ERROR; configuration EMPTY |
| product afterwards | unchanged; LIVE stays LIVE and valid | invalid, held |
| K | neither KA nor KC | KA already counted it; KC never will |
| recovery | present a legal block | acknowledge or abort; then a new product with a new configuration |

### 3.3 Reference-configuration state and product state: related, not the same

| product state | reference configuration state | why |
|---|---|---|
| IDLE | EMPTY, OPEN or COMMITTED; or IN USE by a reference-using SINGLE | configuration is prepared before a product exists; a SINGLE has no product state |
| LIVE, FINAL | IN USE | R-3 |
| **ERROR** | **EMPTY** | the failed block's references are discarded with it: the accepted Stage 3 failed-launch semantics, unchanged in what they say about the REFERENCES |

| the two answer different questions | |
|---|---|
| configuration EMPTY | "there is no usable reference set". True after a Stage 3 single-job failure and after a product fault alike |
| product ERROR | "there is a faulted product that has not been cleaned up". Has no counterpart in Stage 3 |
| what must not be inferred | configuration EMPTY does NOT mean the partition is free: in ERROR it is EMPTY and occupied. In Stage 3 the two coincided because a job has no persistent state |
| configuration actions while ERROR | proposed: refused until cleanup, so that a new reference set cannot be prepared over a held product (joint decision J-3). The alternative (allow preparation, refuse only starts) is also consistent with X-4 |

### 3.4 Relation to the accepted Stage 3 failed-launch semantics

| scope | behaviour |
|---|---|
| SINGLE with references (the Stage 3 isolated single-job configuration) | **unchanged:** dropped before arithmetic; configuration EMPTY; failure indication; partition ready; no product state involved (docs/255 X-7). This preserves C-2 cycle identity with the accepted engine, failure cases included |
| FIRST, CONT, LAST | the same reference-state effect (EMPTY) AND the product enters ERROR, held |
| the open point | whether a failed reference-using SINGLE should also be held. It is "a product of one block" semantically; holding it would change accepted Stage 3 behaviour (an **[S4-AMENDMENT]**) and M-2 would have to be restated as identity up to the first failure. **Joint decision J-2; S4C r1 proposes NOT to change SINGLE** |

### 3.5 What is not fixed

Signal encodings; whether the held disposition is a level, a code or a register; the acknowledgment mechanism and whether it is distinct from abort; block index or failing index in the report; anything distributed. IO-F1 to IO-F5 stay open with their deadline (the integrated command-interface contract).
