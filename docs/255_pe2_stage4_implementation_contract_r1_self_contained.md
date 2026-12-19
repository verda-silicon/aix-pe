# 255. PE-2 Stage 4: persistent accumulation: implementation contract, revision 1 (self-contained; PROPOSED)

> Status: **PROPOSED CONTRACT S4C r1, documentation only** (owner, docs/254 sections 2, 3). **Stage 4 implementation is NOT AUTHORIZED. Nothing here is approved until the joint Stage 4 contract and implementation-release decision.** It supersedes the proposal docs/251 as the text under review. It is SELF-CONTAINED in this sense: every requirement of the stage is a numbered clause below, and none takes its meaning from another document by precedence. The accepted Stage 3 single-job semantics that Stage 4 keeps are RESTATED in annex S (not merely cited), and the premises of the bound and the lifetime conditions are restated in annexes B and LT; the derivations behind them stay in docs/257 and docs/258. Naming: clause A-8 below is this contract's conversion clause and has nothing to do with the Stage 3 criterion called A-8, which is always written "Stage 3 A-8". The correspondence of each clause to the architecture-side text is docs/256; contradictions found are listed there and must be resolved before release. Derivations: docs/257 (bound, converter boundary), docs/258 (K accounting, scale lifetime, error lifecycle). Acceptance: docs/259. Nothing was built, elaborated, simulated, solved or synthesized. **No RTL mechanism is frozen by this revision.**

| version | date | change |
|---|---|---|
| S4C r0 | 2026-12-18 | docs/251 (proposal) |
| **S4C r1** | 2026-12-18 | owner's review docs/254: self-contained clauses; accepted versus accumulated K (K-clauses); local legality including block length (K-2, K-3); held product-error state (X-clauses) replacing automatic retirement; direct scale derivation as conditional direction (R-7); exact bound (A-6); converter boundary by tuple (V-clauses); issuer assumptions named (N-clauses) |

## G. General

| # | clause |
|---|---|
| G-1 | Stage 4 delivers an isolated, reversible product-capable engine (working name ENG-P) and its verification. It adopts nothing normatively, changes no production default, and instantiates nothing in the subsystem top. Architecture A remains normative; W 48 the production default; B56/S24 the selected isolated direction; B64/S32 the numerical reserve |
| G-2 | Configuration: W = 56, S = 24, KMAX = 128, reference domain 1 to 254, **KPRODUCT_MAX = 32,768 (PROVISIONAL)**. Candidate engine parameters: R = C = 64, KMAX = 128, two operand contexts per buffer, one converter bank, converter arbitration "stay with the partition last served", two B rows written per cycle, tag width 10. Baseline C: those parameters. Baseline H (historical bench): tag width 10, alternating converter arbitration, one B row per cycle. Evidence is cited at its own configuration only |
| G-3 | Every semantic of the accepted Stage 3 single job (docs/226 section 3 as accepted in docs/250) is preserved for a job of position SINGLE, unless a clause below is marked **[S4-AMENDMENT]**. Clauses so marked need explicit approval |
| G-4 | Terms. JOB or K-BLOCK: one start of the engine in one partition with a shape (k, m, n). LOGICAL PRODUCT: an m x n result over a declared K extent, executed in one partition as a sequence of jobs with ONE accumulation and ONE conversion per output element. POSITION of a job: SINGLE (a complete product of one block), FIRST, CONT, LAST |
| G-5 | KMAX bounds the terms of one job; KPRODUCT_MAX the terms of one logical product; a run-time product limit, if present, a deployment's lower choice. **No check against one limit is evidence for another** |
| G-7 not ready is not an outcome | A start presented while the partition cannot take one (its staging register is occupied; or, for a start without references, a mode change is requested while work is staged or in flight or a product is not IDLE) is NOT READY: it is not accepted, nothing is indicated as refused, nothing changes, and it may be presented again. **Not-ready is backpressure; it is none of the four outcomes of section X.** A CONT or LAST presented while the product's previous block is still staged is not ready and waits |
| G-6 | Not in Stage 4: converter RTL or full-range converter verification; W 64 / S 32; command admission and sequencing; a reference producer; integrated fault reporting; preemption, spill / reload, a second live product per partition, global scheduling; region-table, L1 ownership or system-manager change; operand-context capacity change; the long-K numerical-quality campaign |

## L. Product lifecycle

Two SEPARATE state variables per partition (X-9): the REFERENCE CONFIGURATION state (EMPTY, OPEN, COMMITTED, IN USE: as Stage 3) and the PRODUCT state (IDLE, LIVE, FINAL, ERROR).

| # | clause |
|---|---|
| L-1 one live product | At most one logical product is live per independently operating partition (one in FULL; up to two in SPLIT). A FIRST or SINGLE presented while the partition's product state is not IDLE is REFUSED. Enforced locally |
| L-2 initialization | A product is initialized by exactly one accepted FIRST. Acceptance requires (the partition being ready, G-7): product state IDLE; reference configuration COMMITTED for exactly the start's (m, n) in the current mode; the block legal (K-2) and shorter than the total (K-1); the declared total legal (K-1); no mode change requested (a reference-using start that would change the mode is REFUSED, as accepted for Stage 3). Effect: the product record is created; configuration IN USE; product state LIVE |
| L-3 nothing inherited | Nothing of an earlier product is observable by, or mixed into, a new one: the first term of the FIRST block initializes every accumulator and flag it uses (A-2); no reference, flag, K count or association survives a product |
| L-4 continuation | A CONT or LAST is accepted only for the LIVE product of its partition, under local continuation association (L-5), with a legal block (K-2) and no K overrun (K-4); a LAST additionally only at exact completion (K-5). It continues the same accumulation under the same references. A non-final block produces no result row and no completion |
| L-5 local continuation association | The engine associates a block with the live product of ITS partition by: the position sequence (FIRST, then CONT ..., then LAST), the same (m, n) as the product's, and a local product tag presented with FIRST and required equal on every later block. This is LOCAL association only (N-2) |
| L-6 retention | Between blocks, under stall, backpressure and waits of any length, the accumulators, flags, references, K accounting and product record do not change. A live product occupies its partition from its FIRST to its retirement |
| L-7 finalization | A product is finalized only by a LAST that was accepted at exact completion and passed its launch check. Then product state FINAL; each row is converted once, from the persistent accumulator, with the scale of the product's references (R-5). **No result row is offered and no completion signalled before every check that can invalidate the product has completed** |
| L-8 retirement | When the last row of a product in FINAL has been accepted on the output: ONE completion; product record, row ownership, flags and K accounting discarded; configuration EMPTY; product state IDLE. The partition is released exactly once per product |
| L-9 legal transitions | IDLE -> LIVE (accepted FIRST: the product is LIVE from acceptance, also while its first block is still staged); LIVE -> LIVE (accepted CONT); LIVE -> FINAL (launched LAST); FINAL -> IDLE (retirement); LIVE -> ERROR (post-acceptance fault of any block of the product, the FIRST included: X-3); ERROR -> IDLE (acknowledgment X-5); LIVE, FINAL or ERROR -> IDLE (abort X-6; reset). Every other transition is illegal and must be impossible. A SINGLE does not change the product state |
| L-10 mode | The partition mode changes only by an accepted start without references, when nothing is staged or in flight and every product state is IDLE; then every configuration is EMPTY. Until then such a start is NOT READY (G-7), as in the accepted engine. A reference-using start (hence every FIRST) that would change the mode is REFUSED |
| L-11 reset | Clears everything; no outcome is produced; a live or faulted product is gone without output |

## K. K accounting and local legality

Definitions (per live product): **KT** the declared total. **KA** the ACCEPTED K: the sum of k over the product's accepted blocks. **KC** the ACCUMULATED K of a row: the sum of k over the blocks ALL of whose terms have been added to that row's accumulators. OUTSTANDING contribution of a row: KA - KC > 0. KC is a specification quantity; whether it is a physical register is not fixed (K-9).

| # | clause |
|---|---|
| K-1 declared total | KT is presented with FIRST. FIRST is accepted only if **2 <= KT** <= the limit in force <= KPRODUCT_MAX **and k < KT**. Checked locally, on the whole field. **A product of ONE block is always a SINGLE**: it has no declared total (its extent is its k), no product state and no K accounting. (Without "k < KT" a FIRST could reach the total and the product could never be finalized: found by the non-author review.) "The limit in force" is KPRODUCT_MAX unless a run-time limit is approved (J-5) |
| K-2 block length | **A product block (FIRST, CONT, LAST) is accepted only if 1 <= k <= KMAX**, checked locally on the whole field as presented, before any use of k. (Scope of this check for SINGLE jobs: joint decision J-1; whatever is not checked remains the named assumption N-1.) **This local check is not the integrated admission chain and does not close IO-K** |
| K-3 shape | A product block is accepted only with the product's (m, n), which is the committed shape of the configuration |
| K-4 no K overrun | A block is accepted only if KA + k <= KT, evaluated without truncation. Enforced locally |
| K-5 no premature and no late finalization | A LAST is accepted only if KA + k = KT. A CONT is accepted only if KA + k < KT (a CONT that would complete the total is refused: the completing block must be the LAST). Hence FINAL is reached only with KA = KT |
| K-6 acceptance advances KA only | KA := KA + k at acceptance of a block and at no other event. KA is never decreased while the product is live |
| K-7 accumulation establishes KC | KC of a row grows only by the complete arithmetic contribution of an accepted, launched block to that row. A block that is accepted and then faults (X-3) contributes to KA and NEVER to KC |
| K-8 successful finalization | A row of a product is OFFERED only when, for that row, KC = KA = KT (complete valid K coverage; no outstanding contribution) AND the product state is FINAL (no product fault). A completion is signalled only when this held for every row |
| K-9 mechanism not selected | An implementation with one counter (KA) is conforming if these invariants hold: blocks of a product launch in acceptance order; a fault can occur only at a block's launch and moves the product to ERROR; a drain exists only after the LAST has launched; a row is offered only after every term of the LAST for that row has been added. Then K-8 follows without a second counter. The exact invariant set is part of the preregistration; **the semantics K-6 to K-8 are the contract, the mechanism is not** |
| K-10 refusal | A refused block changes neither KA nor KC nor anything else (X-1) |
| K-11 invariant | At all times 0 <= KC <= KA <= KT <= limit <= KPRODUCT_MAX for every row of a live product, and at every cell the number of terms since initialization is at most KA |

## A. Persistent accumulator

| # | clause |
|---|---|
| A-1 state | The persistent arithmetic state of a product is, for every cell (i, j) with i < m, j < n in its partition: the W-bit two's-complement accumulator and the three sticky special-value flags |
| A-2 initialization | Only the first term of the FIRST (or SINGLE) block initializes a cell: the accumulator takes that term, the flags restart |
| A-3 term | Each term is the exact product of the two 8-bit significands with the sign of the product; with deficit d = (row reference - effective exponent of a) + (column reference - effective exponent of b) it is placed at bit S - d; for d > S the bits below bit 0 are truncated toward zero on the magnitude before the sign is applied. Unchanged cell |
| A-4 continuation | A term of a CONT or LAST block is added to the cell's accumulator; flags are sticky over the whole product. The accumulated value is the exact integer sum of the product's aligned, truncated terms |
| A-5 no intermediate conversion | Nothing is converted, rounded, narrowed or drained between FIRST and LAST. The only conversion is at finalization, once per element, from the full-width accumulator |
| A-6 no overflow | For a product within K-11 no accumulator leaves [-(2^55 - 511 x 2^39), 2^55 - 511 x 2^39], which is strictly inside the signed 56-bit range at both endpoints, at every partial sum. Derivation and premises B-1 to B-9: docs/257. Wraparound is never relied on. **This is not the Stage 3 invariant A-8 and is not derived from it** |
| A-7 order independence | The result of a product does not depend on its partition into blocks, on unequal block lengths, on waits, stalls or backpressure. (Block ORDER independence follows mathematically from A-4; whether blocks of one product may be presented in another order is an issuer matter outside the isolated engine) |
| A-8 conversion function | value = accumulator x 2^(ea + eb - 268 - S), rounded to nearest even to binary32, gradual underflow, overflow to an infinity of the right sign; an exactly zero accumulator gives +0; a non-zero accumulator converting to zero keeps its sign; the flags decide special results. Unchanged converter; its validated domain: V-clauses |
| A-9 ownership | The rows of a live product are written only by that product's blocks and are not drained before its LAST; they are released exactly once (retirement, abort, error cleanup, reset) |

## R. References and scale association

| # | clause |
|---|---|
| R-1 reference configuration | Per partition, as accepted for Stage 3: WRITE, COMMIT, CLEAR; per-index completeness; domain 1 to 254; atomic refusal (a refused action changes no value, mark or state) |
| R-2 a product has references | A product of more than one block always uses references: FIRST requires a COMMITTED configuration. A SINGLE may use references or none (then the block's own maxima, with the configuration EMPTY) |
| R-3 captured once, protected | The product's reference set is the configuration committed when its FIRST was accepted. From that acceptance until the product's retirement, its abort, or a post-acceptance fault of one of its blocks (X-3, which empties the configuration), no reference value, written mark or committed shape of the partition changes: every WRITE, COMMIT and CLEAR is refused while the configuration is IN USE. (Whether configuration actions are also refused during ERROR is joint decision J-3.) |
| R-4 launch check for every block | At the launch of every accepted block of a product, the last included, every row reference i < m is compared with the block maximum of that row of the block's A context and every column reference j < n with that of its B context, on the data loaded. A block that fails is not added (X-3) |
| R-5 scale association | **For every row offered for a product, and for every reference-using SINGLE, the scale presented to the converter for row i, column j is (row reference i) + (column reference j) - 268 - S of the reference set of R-3 for THAT product.** Not a block's maxima; not another job's or product's values; not the other partition's |
| R-6 alignment association | Every term of every block of a product is aligned against the same reference set as R-5 |
| R-7 mechanism (conditional direction, not frozen) | Preferred direction: the scale of reference-using work is derived DIRECTLY from the protected reference state of R-3 at the row being drained, instead of from a per-slot copy. It is admissible only if the lifetime conditions LT-1 to LT-6 of docs/258 section 2 hold in the implementation; where a required concurrency would violate them a retained snapshot or an equivalent protection is used. A job without references keeps its per-slot snapshot of block maxima. **R-5 and R-6 are the requirement under either mechanism** |
| R-8 never carried over | After retirement, abort, error cleanup, clear, reset and a mode change nothing of a reference set is usable; references are never carried to the next product, also when identical |
| R-10 slack | The largest row slack and the largest column slack are observable for reference-using work and are never a pass or fail condition (as accepted for Stage 3, per launched block). Whether Stage 4 reports a product-wide value is joint decision J-20 |
| R-9 what R does not establish | That the reference set was derived for the operands supplied, and that the operands are the intended tensors (N-3 to N-8) |

## X. Refusal, fault, abort, product error

Four outcomes, never expressed as one another: REFUSAL at acceptance; FAULT after acceptance; ABORT; normal RETIREMENT.

| # | clause |
|---|---|
| X-1 refusal has no effect | A refused start (any reason of L-1, L-2, L-4, L-10, K-1 to K-5, X-4), and a refused WRITE, COMMIT or CLEAR, changes nothing: no KA or KC, no accumulator, flag, reference, mark, configuration state, product state, row ownership or pending output. A live product stays live and valid. A refusal is indicated in the cycle of the action and produces no completion |
| X-2 what is decidable at acceptance is refused | A condition decidable when the block is presented is decided then. It is never left to become a fault; a fault is never reported as a refusal |
| X-3 post-acceptance fault | The only engine-detected fault is a failed launch check (R-4) of an accepted block. The block is dropped before arithmetic: no term of it is added, no row ownership is newly taken, no scale is captured. **If the block is FIRST, CONT or LAST: the product state becomes ERROR.** The reference configuration becomes EMPTY with its marks cleared, as accepted for Stage 3 |
| X-4 held product error | In ERROR: **the product is invalid as a whole and cannot become valid again; no CONT, LAST, FIRST or SINGLE is accepted in the partition (refused); no row of the product is ever offered and no completion is ever signalled for it; its accumulators and row ownership are NOT reused (they remain held); the error disposition is observable for as long as the state lasts.** ERROR is left only by X-5, X-6 or X-8 |
| X-5 explicit cleanup | An explicit acknowledgment is accepted ONLY in ERROR (presented in IDLE, LIVE or FINAL it is refused and has no effect). It, or an abort (X-6), discards the faulted product: record, K accounting and row ownership are released and the product state becomes IDLE **when nothing of the product remains in flight** (terms of earlier, successfully launched blocks may still be travelling through the array when a later block faults; they are harmless and are let run out); until then the partition is not ready. The partition is released exactly once. No completion. The form of the acknowledgment is not fixed here |
| X-6 abort | An abort acts on the WHOLE partition, as accepted for Stage 3: the staged block is dropped; every job in flight in the partition, an earlier SINGLE still draining included, exposes no further row and no completion; a product in LIVE, FINAL or ERROR is discarded as in X-5; configuration EMPTY at once; an indication when nothing remains in flight |
| X-14 same-cycle ordering | As accepted for Stage 3 and extended to products: an abort wins over everything of its partition in that cycle (a block that would launch is not launched; an acknowledgment is absorbed). A row ACCEPTED on the output in the abort cycle is accepted, and if it is the last row of a job or product that job or product has completed and its completion stands. A start accepted with references wins over a CLEAR of the same cycle; any configuration action in a cycle in which the mode changes, or in which the partition's product faults, is refused |
| X-7 SINGLE jobs | A SINGLE that fails its launch check follows the accepted Stage 3 semantics exactly: dropped before arithmetic, configuration EMPTY, a failure indication, no row, no completion; the product state stays IDLE (a SINGLE never had a product state). Whether a held error should ALSO apply to a reference-using SINGLE is joint decision J-2: it would be an **[S4-AMENDMENT]** of accepted Stage 3 behaviour |
| X-8 reset | As L-11 |
| X-9 two states, related, not conflated | The reference configuration state says whether a usable reference set exists; the product state says whether a product exists and in what condition. Their relation: product LIVE or FINAL => configuration IN USE; product ERROR => configuration EMPTY (the references were discarded with the failed block; X-3) and configuration actions of the partition are refused until cleanup (proposed; joint decision J-3); product IDLE => configuration EMPTY, OPEN, COMMITTED, or IN USE by a reference-using SINGLE. Configuration EMPTY does NOT imply product IDLE |
| X-10 independent completion | An earlier job of the partition that had legally reached its drain completes normally in the cycle of a later FAULT and while the partition is in ERROR (not after an abort: X-6). The other partition's values, outcomes and state are unaffected by a refusal, fault, error, acknowledgment or abort of this one |
| X-11 no successful result of an invalid or incomplete product | A completion and a final row exist only for a product that reached FINAL by L-7 and K-8 and drained every row |
| X-12 after an abort in FINAL | Rows accepted on the output before the abort cannot be withdrawn by the engine; no completion follows. That those rows are discarded is an obligation of the integrated result path (boundary N-9; joint decision carried from U-9) |
| X-13 local semantics only | These clauses define local fault semantics. They are not integrated fault reporting: no encoding, tag, sticky-status mechanism or acknowledgment protocol is fixed; IO-F1 to IO-F5 remain open with their deadlines |

## V. Converter boundary

| # | clause |
|---|---|
| V-1 | The converter is unchanged. Its evidence covers accumulator inputs in D48 = [-2^47, 2^47 - 1] only. Full-range W 56 converter correctness is a mandatory downstream dependency, assigned to the following stage, not to Stage 4 |
| V-2 | REQUIREMENT: over the whole legal product domain (KT up to KPRODUCT_MAX) the persistent accumulator state and the CONVERTER-INPUT TUPLE of every offered element (accumulator value, flags, scale) are correct. How Stage 4 establishes it is the acceptance matrix's business (docs/259 M-5, M-6, M-10): by a composition for every legal K, and by tuple-compared differential runs that are necessarily samples, including the longest legal product and both signed extremes |
| V-3 | Stage 4 establishes the converted binary32 result only for elements whose accumulator value at finalization lies in D48. KT <= 129 is sufficient for that for every element and all data (docs/257 section 7.2); for a longer product it is decided per row from the accumulator |
| V-4 | A converted result of an element outside D48 is recorded as OBSERVED, OUTSIDE THE VALIDATED CONVERTER DOMAIN. It is never presented as a verified numerical output and never counted as conformance evidence |

## P. Partition and context scope

| # | clause |
|---|---|
| P-1 | Product record, K accounting, product state, reference configuration, row ownership, accumulators and flags, drain and indications are per partition and independent: initialization, continuation, reference association, fault, error, acknowledgment, abort, finalization, drain and retirement of one partition change no VALUE, OUTCOME or STATE of the other. Excepted and stated: the shared converter bank (drain timing of the other partition) and the mode (a partition that is not IDLE, ERROR included, keeps the other from changing the mode) |
| P-2 | Persistent product state is separate from operand contexts: contexts are loaded, used by one block and released per block as today (two per buffer); a product holds no operand context between blocks; the reference set is PE-local product state, not operand storage |
| P-3 | No preemption, no switching between unfinished products, no spill / reload, no additional persistent product, no global scheduling mechanism |
| P-4 | No change to L1 ownership, region-table capacity or system-manager mechanisms |

## C. Compatibility

| # | clause |
|---|---|
| C-1 | With every start SINGLE and no refinement activity ENG-P is the existing engine, cycle for cycle, for legal shapes, at W 48 and W 56, at H and at C |
| C-2 | With every start SINGLE, ENG-P is the accepted Stage 3 engine: the same result words, order, tags, completions, refusals, failure and abort indications and configuration states, cycle for cycle, for legal shapes. An internal difference permitted by R-7 changes no output |
| C-3 | Removing the Stage 4 sources restores the tree's function exactly |

## N. Named assumptions and boundaries (not verified guarantees of Stage 4)

| # | assumed from the issuer or the system | standing |
|---|---|---|
| N-1 | legal shape of any job for which K-2 is not locally checked; m and n within the partition's range | IO-K OPEN: the integrated admission path is not built |
| N-2 | **global product identity**: that blocks carrying one local tag in one partition belong to one logical product of the kernel | issuer; local association (L-5) is all the engine has |
| N-3 | **tensor identity and content version** of the operands | issuer / system |
| N-4 | **operand-view association**: that the loaded operand contexts are the views the product names | issuer; the engine sees loaded data only |
| N-5 | **physical authorization and protected lifetime** of the regions involved | system manager |
| N-6 | **distributed stale-command exclusion** | system |
| N-7 | **reference producer guarantees**: that the reference set was derived for the operands the product consumes, and stays associated | Reference–Operand Binding OPEN |
| N-8 | the operand-load protocol per block (operands and their block maxima complete before the block's launch; a named context not rewritten while in use) | as Stage 3 |
| N-9 | discard of rows accepted before an abort in FINAL | integrated result path |

**Local enforcement of L-1, K-1 to K-5, L-4, L-5, L-9, R-1, R-4 does not establish the integrated admission chain.**

## Annex S. Accepted Stage 3 single-job semantics, restated (kept by G-3; source: docs/226 section 3 as accepted in docs/250)

| # | restated clause |
|---|---|
| S-1 WRITE (partition, axis, index, value) | accepted when: state EMPTY or OPEN; the partition exists in the current mode; index inside the partition's axis range in the current mode; 1 <= value <= 254; that index not written since the configuration was last EMPTY. Effect: value stored, index marked, EMPTY becomes OPEN. Otherwise REFUSED: nothing changes |
| S-2 COMMIT (partition, m, n) | accepted when: state OPEN; 1 <= m <= row range, 1 <= n <= C; the written set is exactly rows 0 to m - 1 and columns 0 to n - 1. Effect: COMMITTED for (m, n). Otherwise REFUSED |
| S-3 CLEAR (partition) | accepted in EMPTY, OPEN, COMMITTED: EMPTY, marks cleared. REFUSED in IN USE |
| S-4 start with references | accepted when ready and: state COMMITTED; (m, n) equal to the committed pair; no mode change; no abort of the partition in the cycle. Effect: accepted; IN USE. Otherwise REFUSED: no effect |
| S-5 start without references | accepted when ready and state EMPTY. Otherwise REFUSED |
| S-6 launch check of a reference-using job | passes iff every row reference i < m and column reference j < n is at least the block maximum of the data loaded. Pass: launched; alignment and output scale use the references. Fail: dropped, no row, nothing accumulated, failure indication, configuration EMPTY |
| S-7 end of a reference-using job | at its last row accepted: configuration EMPTY; references never carried over |
| S-8 abort | X-6. S-9 reset: everything EMPTY, nothing pending |
| S-10 completeness | per index; no count of writes |
| S-11 mode | a reference-using job never changes the mode; writes are validated against the current mode; a mode change empties every configuration |
| S-12 arithmetic of a reference-using job | A-3, A-8; slack R-10; no slack threshold, no total-slack ceiling |
| S-13 signed zero | A-8 |

## Annex B. Premises of the bound A-6, restated (derivation: docs/257)

B-1 the unchanged cell, W = 56, S = 24. B-2 initialization: the first term a cell receives for a product carries `first`, no other term of it does. B-3 retention between blocks; a cell receives terms only from the product that owns its row. B-4 a launched block adds exactly k terms per cell, and the terms at a cell since initialization never exceed KA <= KT <= limit <= 32,768. B-5 an accepted block has 1 <= k <= KMAX. B-6 KA, KT representable (0 to 32,768: 16 bits) and the overrun comparison evaluated without truncation on the whole k field. B-7 a block that faults after acceptance adds no term. B-8 after retirement, abort, error cleanup or reset the next product's first term initializes. B-9 a refused block changes neither KA nor any accumulator.

## Annex LT. Lifetime conditions of direct scale derivation R-7, restated (analysis: docs/258 section 2)

LT-1 the reference set is unchanged from the acceptance of FIRST to the acceptance of the product's last row. LT-2 the configuration leaves IN USE only at an ACCEPTED last row (or abort, fault, reset), never at an offered row or at the end of accumulation. LT-3 an earlier job's rows never take a later product's scale, and the reverse: jobs without references use their own snapshot; at most one reference-using, non-discarded job or product exists per partition; a discarded row's scale is never observable. LT-4 scale selection follows the partition served. LT-5 abort, fault and reset of one partition leave the other's references and the earlier snapshot-jobs' scales intact. LT-6 outputs for SINGLE jobs equal the accepted engine's.
