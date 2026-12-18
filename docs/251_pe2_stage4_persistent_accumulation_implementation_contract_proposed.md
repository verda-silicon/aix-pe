# 251. PE-2 Stage 4: persistent accumulation: PROPOSED implementation contract

> Status: **PROPOSAL, documentation only** (owner, docs/249 section 9). **Stage 4 implementation is NOT authorized; nothing here is approved.** No RTL, harness, tool or model was written; no numerical experiment, simulation, formal check, synthesis or DSE was run. Every "shall" below is proposed contract text for the joint review; open choices are marked **[U-n]** and collected in docs/253 section 4. The acceptance matrix is docs/252; sequence, verification plan and budgets are docs/253. Stage 4 stays isolated and reversible: it adopts nothing normatively, changes no production default, instantiates nothing in the subsystem top.

## 0. Governing inputs

| input | role |
|---|---|
| the accepted Stage 3 implementation: `pe2/stage3/rtl/mx_stream_r.v` (sha256 `2cd7c9f3...1456c`) and its record (docs/250) | the starting point and the single-job reference; its two formal limitations VL-1, VL-2 are carried here as S4-SA, S4-FL |
| existing Stage 4 planning in `aix-pe`: docs/114 (engine refinements D1 to D11, ENG-V1 to V9), docs/112 section 5, docs/115 (command lifecycle L-1 to L-8), docs/128 section 3 (RES-1 to RES-9), docs/129 (stage 4 of the nine-stage plan) | proposals of earlier phases; conditional, never approved as a stage contract |
| `aix-arch` docs/115 at `d3c19951` (read only): the S4-tier clauses PN-5 to PN-9, PN-13 (V-a to V-g), PN-16 / PN-17, PL-1 to PL-10, PO-1 to PO-5, PN-20 | the architecture-side numerical and lifecycle text for a product of several jobs. **Its approval as the governing numerical contract of Stage 4 is a joint decision [U-1]**, as docs/120 E3 was for Stage 3 |
| owner's decisions | docs/249 (this authorization), docs/237 section 2 (failed launch), docs/243 section 8 (fault reporting) |

## 1. Scope

| | |
|---|---|
| deliverable (proposed) | a product-capable refined engine **ENG-P**: a NEW module in a NEW file `pe2/stage4/rtl/mx_stream_p.v` **[U-2]**, derived from ENG-R. `mx_stream_r.v`, `rtl/`, `mx_cell.v`, `win2f32.v` unmodified. Nothing instantiates ENG-P outside verification |
| function added | one persistent logical product per partition: a job carries a position (SINGLE, FIRST, CONT, LAST); accumulators persist from FIRST to LAST; one conversion per product; product K accounting; product-wide references; product fault, abort and retirement |
| configuration | W 56, S 24, KMAX 128, reference domain 1 to 254 as Stage 3; **KPRODUCT_MAX = 32,768, PROVISIONAL**; engine parameters of the candidate; baselines H and C as Stage 3 |
| isolated | harness-driven; no command sequencer, no admission path, no producer, no system manager |
| **not in Stage 4** | full-range W 56 converter work or any converter RTL change (section 6); W 64 / S 32; command admission and sequencing; a reference producer; integrated fault reporting (IO-F1 to IO-F5); preemption, spill / reload, more than one live product per partition, any global scheduling; region-table or L1 ownership change; the large multi-K numerical campaign of docs/129 stage 5 **[U-3]**; SPLIT isolation proofs of docs/129 stage 6 **[U-4]** |

## 2. Terms and the two limits

| term | meaning |
|---|---|
| K-block, job | one start of the engine in one partition with a legal shape (k, m, n), 1 <= k <= KMAX |
| logical product | an m x n result over a declared K extent, executed in ONE partition as a sequence of jobs FIRST, CONT ..., LAST (or one SINGLE), with ONE accumulation and ONE conversion per output element |
| position | SINGLE (a complete product of one block: the Stage 3 job), FIRST, CONT, LAST |
| declared total K (`ktot`) | the product's inner dimension, stated with FIRST |
| accumulated K (`ksum`) | the sum of k over the product's ACCEPTED blocks |

| | KMAX | KPRODUCT_MAX | run-time product limit |
|---|---|---|---|
| bounds | the terms of ONE JOB | the terms of ONE LOGICAL PRODUCT | the same, where a deployment sets it lower |
| value | 128 (build parameter; the operand buffers) | **32,768, provisional** | optional, at most KPRODUCT_MAX **[U-5]** |
| reason | structural | arithmetic: log2 K + 16 + S <= W - 1; at W 56 / S 24 exactly 32,768, **with no spare bit** | a system choice |
| substitution | **never: a check against one limit is not evidence for another** (PN-17). In particular the Stage 3 job-length invariant (at most KMAX terms between two `first`) says nothing about a product |

## 3. Persistent product lifecycle (9.A)

Per partition, product state: IDLE, LIVE (accumulating; between blocks or inside one), FINAL (LAST launched; draining), and the transient discard of a faulted or aborted product. SINGLE never leaves IDLE and uses the job machinery of Stage 3.

| event | accepted / occurs when | effect | otherwise |
|---|---|---|---|
| **product initialization = first-block acceptance** | a start with position FIRST; partition IDLE (no live product, nothing of it staged); a reference configuration COMMITTED for exactly the start's (m, n) in the current mode (a product of more than one block ALWAYS has references: V-a); 1 <= k <= `ktot` <= the limit in force <= KPRODUCT_MAX | the product record is created: identity, (m, n), `ktot`, `ksum` := k, next block index := 1; configuration IN USE; state LIVE once the block is launched. Nothing of an earlier product is observable by or mixed into it (PL-1): the first term of the FIRST block initializes every accumulator and flag of the product's rows | **REFUSED: no effect** (no record, no K, no configuration change) |
| **continuation-block acceptance** | position CONT or LAST; a LIVE product in the partition, not in error; the start carries that product's identity, the successor block index, the same (m, n) (V-g); `ksum` + k <= `ktot`; for LAST additionally `ksum` + k = `ktot` (V-f) | `ksum` := `ksum` + k; next index + 1; the block continues the SAME accumulation under the SAME references (PL-3) | **REFUSED: no effect; `ksum`, the index, the accumulators and the references are unchanged; the product STAYS LIVE** (PL-8 b) until it is legally continued or abandoned |
| block launch check | at the engine's launch of every accepted block of a product, the last included: every row reference i < m is at least the block maximum of that row of the block's A context, every column reference j < n at least that of its B context, on the data loaded (V-c, PL-4) | the block's terms are accumulated | **post-acceptance FAULT: section 5** |
| non-final block end | the last term of a FIRST or CONT block has left the array | a block-done indication; the block's operand contexts are released; **no row, no conversion, no completion of the product** | - |
| **finalization** | LAST launched (its check passed; V-f holds by acceptance) | state FINAL; a drain is allocated; **each row is converted ONCE, from the persistent accumulator, with the scale of the product's references** (section 4) | - |
| **output drain and retirement** | the last row of the product accepted on the output | ONE completion; product record, accumulator ownership, flags and reference configuration discarded; configuration EMPTY; partition IDLE; **released exactly once** (PL-10) | - |
| **explicit abort** | in any state | staged block dropped; product record discarded; ownership of its rows released; no further row and NO completion; configuration EMPTY; a "gone" indication when nothing of it is in flight; the other partition unaffected | - |
| **reset** | - | everything cleared; no outcome; a live product is gone without output and its configuration with it (PO-5) | - |
| **product fault and invalidation** | section 5 | the WHOLE product is invalid: every element, every block already accumulated (PL-8 a); it cannot become valid again | - |
| **legal reuse of persistent state** | a new FIRST or SINGLE only after the previous product's retirement, abort or fault discard has completed for the partition | accumulators are reused only through initialization by a first term; **no reference, flag, K count or identity is ever carried to the next product**, also when it would be identical (PC-5) | a FIRST / SINGLE while a product is live: REFUSED |
| mode | the mode changes only when nothing is staged or in flight AND no product is live in any partition | every configuration EMPTY | a start that would change the mode while a product is live: REFUSED |

Product identity in the isolated engine **[U-6]**: proposed as the partition together with a product tag presented with FIRST and required equal on every later block, plus the successor index. What of V-g (destination, declared total repeated on every block) is engine-local and what is left to the integrated admission path is a joint decision; whatever is NOT checked by the engine is a NAMED ASSUMPTION of the stage (NA-P), not a verified guarantee.

K accounting rule: **`ksum` advances at ACCEPTANCE of a block and only then.** A refused block changes nothing. An accepted block that later faults leaves no need to restore `ksum`: the product is invalid as a whole.

## 4. Persistent accumulator semantics (9.B)

| | |
|---|---|
| persistent state of a product | for every cell (i, j) of its partition with i < m, j < n: the W-bit signed accumulator and the three special-value flags; the ownership of rows 0 .. m - 1; the product record; the reference configuration |
| initialization | by the first term of the FIRST (or SINGLE) block at each cell: the accumulator takes that term, the flags restart. No block of a product other than its first initializes |
| continuation | a term of a CONT / LAST block is ADDED to the cell's accumulator, aligned by its deficit against the product's references (section 4.1); flags are sticky over the whole product (PN-9) |
| retention | between blocks, under stall, backpressure and waits of any length: accumulators, flags, references and the product record do not change (PL-5). No job of another product or of the other partition writes or drains the product's rows |
| **no intermediate conversion** | **nothing is converted, rounded, narrowed or drained between FIRST and LAST.** The only conversion is at finalization, once per element, from the full-width accumulator (PN-7). An implementation that converts per block and adds binary32 values is Architecture A, not this stage |
| finalization | value = accumulator x 2^(ea + eb - 268 - S), round to nearest even to binary32, gradual underflow, overflow to infinity; exactly-zero accumulator gives +0; a non-zero accumulator that converts to zero keeps its sign (PN-8); flags decide special results |
| order independence | the product's result does not depend on how K is partitioned into blocks, on block order, on stalls or waits (PN-6) |

| transition | legal? |
|---|---|
| IDLE -> LIVE by an accepted FIRST | legal |
| LIVE -> LIVE by an accepted CONT | legal |
| LIVE -> FINAL by a launched LAST with `ksum` = `ktot` | legal |
| FINAL -> IDLE by the last row accepted | legal (retirement) |
| LIVE or FINAL -> IDLE by abort, fault discard, reset | legal; never with a completion |
| IDLE -> anything by CONT / LAST | ILLEGAL: refused |
| LIVE -> a second product (FIRST, SINGLE) in the same partition | ILLEGAL: refused |
| any drain of a row of a LIVE product before LAST | ILLEGAL: must be impossible |
| initialization of an accumulator of a LIVE product by any block but its first | ILLEGAL: must be impossible |
| `ksum` > `ktot`, or FINAL with `ksum` != `ktot` | ILLEGAL: must be impossible (refusal at acceptance) |
| a row of a faulted, aborted or incomplete product offered, or its completion signalled | ILLEGAL: must be impossible |

### 4.1 Overflow and arithmetic-correctness obligations (none discharged by Stage 3)

**The Stage 3 invariant A-8 does not establish product-level safety.** It rests on "at most KMAX = 128 terms between two initializations", which is false for a product by design, and it concludes the 48-bit domain, which a product may leave.

| id | obligation | why Stage 3 does not give it |
|---|---|---|
| **PO-1** product cell bound | for the real cell: magnitude at most n x 255^2 x 2^24 for n terms since initialization, for n up to KPRODUCT_MAX; hence |acc| <= 32,768 x 65,025 x 2^24 < 2^55: inside the signed 56-bit accumulator, **with no spare bit** | the recorded cell bound assumes n < 128 and asserts the 48-bit domain |
| **PO-2** product term count | at every cell the number of terms since the product's initialization never exceeds `ksum`, and `ksum` <= `ktot` <= KPRODUCT_MAX, across blocks, waits, stalls, aborts of the other partition | the job-length invariant counts inside one job |
| **PO-3** K accounting | `ksum` is the sum of k of the accepted blocks, advances only at acceptance, never by a refused start; LAST is accepted only at the declared total | new state |
| **PO-4** legal shape | every block has 1 <= k <= KMAX: **ASSUMED (NA-K). IO-K OPEN** | the engine compares nothing with KMAX; unchanged |
| **PO-5** arithmetic conformance | for every valid product, every result row bit-identical to the reference function for the same references, W, S, KMAX, KPRODUCT_MAX, whatever the block partition, order and stall pattern (PN-20) | Stage 3 conformance is for one job |

## 5. Product-wide reference and scale association (9.C): obligation S4-SA

The chain that must hold for every result row of a product:

| link | relation | where it can break |
|---|---|---|
| L-1 product <-> references | the product's reference set is the configuration COMMITTED in its partition when its FIRST was accepted; it is captured once, IN USE from that acceptance to the product's retirement, unchanged in between, never reused (PL-2, PC-4, PC-5) | a write, commit or clear accepted while a product is live; a configuration that survives a product |
| L-2 block <-> references | every accepted block is checked at its launch against the SAME references, on the block maxima of the operand contexts THAT block reads (V-c). Operand contexts are reloaded between blocks; the references are not | a block checked against other values; a context reloaded between check and consumption (NA-L) |
| L-3 term <-> references | every term of every block of the product is aligned by its deficit against those same references | an alignment path that reads a block maximum, or another partition's reference, for a product block |
| L-4 accumulator <-> product | the rows converted for the product are rows written only by that product's blocks since its initialization | a foreign job writing an owned row; a row released early; a row not re-initialized |
| L-5 **scale <-> references** | **the scale presented to the converter for row i, column j of the product is `ea[i] + eb[j] - 268 - S` with `ea`, `eb` the product's references of L-1** | a scale taken from a block's maxima, from a stale capture, from another job's slot, from the other partition |
| L-6 result <-> product | a row is offered, and the completion signalled, only for a product that reached FINAL legally; tags are the product's | sections 3, 6 |

**Reference-configuration validity alone does not give L-3, L-4, L-5.** Stage 3 proved the configuration lifecycle (L-1 for one job) and the launch gate (L-2 for one job) and did NOT prove L-5 (VL-1). Stage 4 therefore carries L-5 as a mandatory criterion with its own required evidence (docs/252 M-6), including the single-job case.

Required properties (the composition that establishes S4-SA):

| id | property | covers |
|---|---|---|
| SA-1 | while a product is live in a partition (FIRST accepted to retirement, abort or fault discard), no reference value, written mark or committed shape of that partition changes | continuation, stalls, waits, context reuse |
| SA-2 | whenever a row of a product is offered at a column of the product: the engine's scale input of that converter equals reference(row) + reference(column) - 268 - S of the product's partition | finalization, readout, backpressure |
| SA-3 | the deficit of every term of a product block is formed from the same reference registers as SA-2 | continuation; the alignment path |
| SA-4 | the rows drained in FINAL are owned by the product since its FIRST; no other job wrote them | persistence, context reuse |
| SA-5 | configuration IN USE if and only if a product (or a reference-using SINGLE) of the partition is staged or live; EMPTY after retirement, abort, fault, reset | lifetime; abort; reset; fault |
| SA-6 | a product row is never offered with a scale while the product is not in FINAL | fault, abort |

**Design option DO-1 [U-7], proposed for the review:** in ENG-R the scale of a reference-using job is a per-slot COPY of the references taken at launch (`sea`, `seb`), and the two Stage 3 proofs that read those copies at a symbolic index did not complete. For a product the references are stable from FIRST to retirement (SA-1), so the copy is redundant: ENG-P would form the scale of a reference-using job DIRECTLY from the partition's reference registers at the row being drained, and keep the per-slot copy only for jobs without references (whose block maxima are overwritten by the next load). SA-2 then becomes a statement about a combinational path from registers already covered by SA-1, and "no scale captured after a failed launch" has nothing left to state. This is a design-for-verification choice; it changes no result bit. Whether it is taken, and whether the single-job path of ENG-P may differ in this internal respect from ENG-R while remaining result- and cycle-identical, is a joint decision. **Without DO-1 the obligation is unchanged; only its proof plan is harder.**

Not established by S4-SA and stated so: that the references were derived for the operands (NA-A; Reference–Operand Binding stays OPEN).

## 6. Refusal, fault, abort and product invalidation (9.D): obligation S4-FL

Four outcomes, kept apart (PO-1): refusal at acceptance; fault after acceptance; abort; normal retirement.

| case | required behaviour |
|---|---|
| **pre-acceptance refusal** (wrong position for the product state; configuration not COMMITTED or another shape; identity or index contradiction; `ksum` + k > `ktot`; LAST with the total unreached; `ktot` above the limit; an attempted mode change; partition not ready) | **nothing changes:** no K advance, no accumulator, flag, reference, mark, configuration or product-state change; no completion; an indication in the cycle of the start. **A live product stays live and valid.** A refused write, commit or clear likewise (atomic refusal, as approved for Stage 3) |
| **post-acceptance fault on the FIRST block** (its launch check fails) | the block is dropped before arithmetic: nothing accumulated, no ownership taken; the product never becomes live; configuration EMPTY, marks cleared; error indication; no row, no completion; `ksum` and the record discarded. This is the approved Stage 3 failed-launch outcome, for a product |
| **post-acceptance fault on a CONTINUATION block** (CONT or LAST fails its launch check) | the block is not added; **the whole product is invalidated**: its accumulated rows are discarded without conversion, ownership released, record discarded, configuration EMPTY, marks cleared; error indication; **no row and no completion, ever, for this product**; a later CONT / LAST of it is REFUSED (no live product); the partition is released exactly once. Block-done indications already given for earlier blocks are not results and stand |
| **fault during finalization** | by PL-7 no result is observable before every check that can invalidate the product has completed: the last check is LAST's launch check, which precedes the first drained row. **After LAST has launched no engine-detected fault exists.** A LAST that fails its check is the case above. Proposed: no other finalization fault in the isolated engine **[U-8]** |
| **explicit abort** | LIVE: as a continuation fault without the error indication (a "gone" indication instead). FINAL: no further row is offered and no completion is signalled; **rows already ACCEPTED on the output before the abort cannot be withdrawn by the engine**: that they are discarded is an obligation of the integrated result path (docs/112 section 9), stated here as a boundary, not solved **[U-9]** |
| **concurrent completion of an earlier independent job** | a SINGLE job (or an earlier product in FINAL) of the same partition whose last row is accepted in the cycle of a later product's fault completes legitimately; its completion, rows and tag are untouched. **No global prohibition on a completion in the cycle of a fault** |
| reset | no outcome record |

| invariant of the error lifecycle | |
|---|---|
| a refused block never reaches the accumulation and never advances K | |
| an accepted block that faults invalidates its product explicitly and terminally; no state remains from which the product could continue | |
| **a corrupted or incomplete product never publishes a successful result:** a completion exists only for a product that reached FINAL by a launched LAST with `ksum` = `ktot` and drained every row | |
| every accepted product ends in exactly one terminal outcome (completed, faulted, aborted), its partition released once | |

**Local fault semantics are not integrated fault reporting.** What indication the isolated engine gives for a product fault (pulse, held status, block index, failing axis and index as PL-9 asks) is NOT frozen here; IO-F1 to IO-F5 stay open with their deadline. Proposed minimum for the isolated stage **[U-10]**: the indication must at least distinguish refusal, fault, abort-gone and completion per partition, as Stage 3 does; whether a faulted product needs an explicit acknowledgment before the partition accepts a new FIRST is open.

## 7. Converter dependency (9.E)

| fact | |
|---|---|
| converter evidence | exists only for accumulator values in the sign-extended 48-bit domain, and only differentially (W 56 against W 48). **Full-range W 56 converter correctness (AE-1) is OPEN and is not waived** |
| when a product stays inside that domain | guaranteed for `ktot` <= 129: 129 x 65,025 = 8,388,225 < 2^23, so |acc| < 2^47. For `ktot` >= 130 the bound exceeds 2^47 (130 x 65,025 = 8,453,250): whether a given product leaves the domain depends on its data |
| which Stage 4 operations are converter-independent | initialization, continuation, retention, K accounting, ownership, the product state machine, reference and scale association up to the converter's INPUTS, refusal, fault, abort, retirement. All of these are verifiable on the accumulator and scale values presented to the converter |
| which are not | the binary32 result of a product whose final accumulator value at some cell is outside [-2^47, 2^47) |

**Proposed Stage 4 acceptance boundary CB-1 [U-11]:**

| | |
|---|---|
| claimed in Stage 4 | (a) the converter's INPUTS (accumulator value, flags, scale) are correct for every valid product, checked against the reference function's integer accumulation; (b) the converted binary32 result is conforming for every product all of whose final accumulator values lie in the 48-bit domain: by construction for `ktot` <= 129, and by a per-row classification monitor for longer products |
| NOT claimed in Stage 4 | the binary32 result of a row whose accumulator is outside the 48-bit domain. Such rows are OBSERVED and reported, never counted as conformance evidence |
| dependency | any statement that persistent-product conversion is correct in general requires AE-1. AE-1 stays where the plan has it (its own activity; docs/223 names stage 5; before G-2). **Stage 4 pulls no converter RTL and no converter proof forward** |
| needs | a checker that exposes the reference function's integer accumulator per element. `model/` is frozen; the checker belongs to the stage's verification code, and whether the reference function needs an authorized extension for the declared total (TX-2 of `aix-arch` docs/115) is a joint decision **[U-12]** |

## 8. Partition and context scope (9.F)

| | |
|---|---|
| direction preserved | **at most one live logical product per independently operating partition**: one in FULL; up to two in SPLIT |
| per-partition, independent state | product record (identity, shape, `ktot`, `ksum`, next index, state); reference configuration; row ownership; accumulators and flags of its rows; drain slot in FINAL; indications |
| identity association | a block is matched to the record of ITS partition only |
| abort, fault, reset, finalization, retirement | act on one partition; change no accumulator, reference, ownership bit, pending row or record of the other |
| isolated Stage 4 scope **[U-4]** | proposed as in docs/129: the product machine exists per partition, and Stage 4 VERIFIES products in FULL and in one partition of SPLIT with the other partition running jobs without products; two simultaneously live products and the non-interference proof are docs/129 stage 6 |
| not introduced | product preemption; switching between unfinished products; spill / reload; a second persistent product per partition; any global scheduling mechanism; region-table capacity change; L1 ownership change; operand-context capacity change (two per buffer stays) |
| a new mechanism that IS needed, named | a partition-local discard of a live product (release of row ownership and of the partition's travelling work without draining) for abort and continuation fault: ENG-R has only the drain-and-discard of jobs in flight and the whole-array flush at a mode change (docs/128 RES-6) **[U-13]** |

## 9. Compatibility (9.G, first part)

| id | requirement |
|---|---|
| C-1 legacy tied off | with every refinement input inactive and every start SINGLE without references, ENG-P is `mx_stream`, cycle for cycle, at W 48 and W 56, at baselines H and C |
| C-2 single job | with every start SINGLE, ENG-P is the accepted Stage 3 engine ENG-R: the same result words, row order, tags, completions, refusals, failure and abort indications, configuration states, cycle for cycle. (With DO-1 an internal register differs; no output does) |
| C-3 references equal to the maxima, one block | as Stage 3 (E3-51) |
| C-4 rollback | removing `pe2/stage4/` and the stage's verification code restores the tree's function exactly |

## 10. Named assumptions and limits of the stage (proposed)

| id | | standing |
|---|---|---|
| NA-K | legal shape of every block | assumed; **IO-K OPEN** |
| NA-A | references belong to the operands; upstream lifetime | not visible to the engine; **binding NOT established** |
| NA-L | operand-load protocol per block | as Stage 3 |
| NA-P | whatever of product identity, destination and the legal sequence of blocks is not checked by the engine itself (section 3, [U-6]) | harness assumption; not a verified guarantee |
| L-CV | converter evidence restricted to the 48-bit domain; boundary CB-1 | AE-1 OPEN |
| L-FR | fault indication of the isolated engine is not integrated fault reporting | IO-F1 to IO-F5 OPEN |
| L-AB | rows accepted before an abort in FINAL are the result path's to discard | integration obligation |
