# 268. PE-2 Stage 4 implementation contract S4C r3: final amendments; complete clause-by-clause mapping against the architecture-side contract revision 3 (final, immutable); final contradiction and decision matrices; classification of deferred mechanisms and named assumptions

> Status: **FINAL NARROW RECONCILIATION (owner, docs/267 sections 2 to 7, 10 items 2 to 6), documentation only.** **S4C r3 = docs/255 (r1) + docs/263 (r2) + docs/266 section 2 + the amendments of section 1 below; where they differ, the later text governs.** No earlier document is edited. Architecture side read with `git show` only: **`aix-arch` docs/139, E4 revision 3, "FINAL, IMMUTABLE", clauses E4-1 to E4-101, at commit `4f6c7f9b39211b629b126df9b581c7b30c86da44` (git blob `b4fb8df870e08185f4ce5c568464a37252526d38`)**, with its record docs/140 at `6ca5be4e`. Method of the complete reading: revision 2 (docs/137 at `6938005e`) was read in full, clause by clause; revision 3 appeared while this document was being written; the two were compared clause by clause by program (101 clauses in each; the text of exactly eight differs: E4-6, E4-64, E4-65, E4-66, E4-67, E4-70, E4-95, E4-98; the others differ only in the correspondence column), and the eight changed clauses and the changed row of its section 15 were read in full. **Revision 3 contains the mode-change amendment, the evidence-by-proof-type amendment and the mandatory two-product SPLIT coverage that docs/267 requires.** Nothing was built, elaborated, simulated, solved, synthesized or installed.

## 1. Amendments S4C r2 -> r3

| id | clause | S4C r3 text | authority |
|---|---|---|---|
| **AM-22** | L-10, AM-15 (mode) | **The partition mode changes only by an accepted start WITHOUT references whose requested mode differs, presented when the engine is idle in this sense: nothing is staged or in flight in either partition, and every partition's product state is IDLE** (so: no active reference-dependent job, no live product, no finalization or dependent output drain, no outstanding dependent work, no cleanup in progress, no held ERROR). **A legal idle mode change EMPTIES every reference configuration, a committed but unused one included, with its marks cleared, in the same cycle as the change (atomic); a configuration action presented in that cycle is REFUSED.** As in the accepted engine, "accepted" includes: the starter's OWN configuration is EMPTY (otherwise the start is REFUSED and the mode does not change), and a change to FULL can only be requested through partition 0 (partition 1 is never ready for a start that requests FULL). So the configuration a legal change invalidates while COMMITTED and unused is the OTHER partition's. Until the engine is idle a start that requests the other mode is NOT READY (with or without references: AM-17); when idle, a reference-using start that requests the other mode is REFUSED. Nothing else changes the mode (a reset returns it to FULL). This is the accepted Stage 3 behaviour, extended only by the product-state condition. AM-15 is replaced | docs/267 section 2 |
| **AM-23** | L-1, P-1, AM-18, AM-21 (SPLIT) | **Two simultaneously live persistent products, one per independent partition in SPLIT, are SUPPORTED and are part of mandatory Stage 4 verification.** Each partition has its own product record, tag, declared total, KA, product state, reference configuration, row ownership and accumulators; blocks of the two products may be interleaved in any order; finalization, retirement, fault, held ERROR, cleanup and abort are partition-local; the shared converter bank may delay the other partition's rows; it, the mode (AM-22) and an operand buffer deliberately shared by the issuer (N-8) are the only couplings. Not introduced: a second product in one partition, preemption, spill or reload, SPLIT performance optimization | docs/267 section 4 |
| **AM-24** | L-5, N-2, AM-11, AM-20 (successor index) | AM-20 is confirmed: **the engine has NO successor-block-index comparator.** Locally enforced: block length; declared total; cumulative-K legality; position sequence, shape and local tag (product association); finalization coverage. **Named issuer guarantees (new N-10): each block of a product is presented exactly once, in the issuer's intended order, with the operand view of that block (successor-block identity and ordering, duplicate exclusion, operand views).** Local K accounting does not establish logical operand-slice uniqueness and does not establish distributed Reference–Operand Binding; both stay obligations of integrated verification | docs/267 section 6 |
| **AM-25** | X-5, X-6, L-9 (cleanup; abort of a product): clarification, NO new state | (A draft of this amendment introduced a product state CLEANUP with its own refusals; the non-author review found that it had no owner decision and no architecture clause behind it. It is WITHDRAWN.) **Faulted product:** the product state is ERROR from the fault until its cleanup has COMPLETED, whether the cleanup was requested by an acknowledgment or by an abort (AM-7, AM-9 unchanged; E4-64 revision 3); AM-7 (2) and AM-8 apply for that whole time; a further acknowledgment in that time has no further effect. **Abort of a product that is LIVE or FINAL (no fault):** as r1 L-9 and X-6 state, the product state becomes IDLE with the abort, no error is held, and the discarded work runs out exactly as an aborted job does in the accepted Stage 3 engine: nothing of it is offered, its rows are released once, the partition reports busy until it has gone, an indication follows; starts and configuration actions in that time are treated as the accepted engine treats them after an abort, and a later launch waits for the engine's existing row-ownership protection. In both cases nothing of the product is reused before it has gone. The cleanup may complete in the cycle of its request when nothing of the product is staged, in flight or owned; a start or configuration action presented in a cycle in which the state is still ERROR is refused | r1 L-9, X-6 (accepted Stage 3 abort); r2 AM-7, AM-9; E4-64 revision 3. **Reading recorded:** E4-62 says an abort clears a held error; E4-64 says the ERROR of a faulted product persists until its cleanup has completed. The PE reads the two together: the abort is the cleanup request, and the error ends when that cleanup completes. The only observable consequence is how long the error indication lasts after an abort of a FAULTED product |
| **AM-26** | K-9, AM-5 (KI-3 wording) | KI-3 reads: **"no row of a product can be OFFERED on the output before the successful launch of its LAST"** (rows of a discarded product are released without being offered) (it said "a drain is allocated only when the LAST launches successfully"). Same requirement, stated without prescribing when internal bookkeeping for the product is allocated | wording; mechanism deferred (docs/262 section 8) |
| **AM-27** | new A-10 (outside the footprint) | Cells beyond a product's or job's rows or columns may receive terms aligned against unwritten references or other block maxima. Their sums are never output and never influence an output, in any block | adoption of E4-22 (no PE counterpart existed) |
| **AM-28** | L-4, K-7 (indications) | A non-final block produces no row and no completion. An indication that a block has been absorbed is permitted (E4-26), is not a completion, and is not required. **KA and KC are never output as a result**; where KA is observable it is status, and it is not reported for an invalid product as a result (E4-75) | adoption of E4-26, E4-75 |
| **AM-29** | V-2, new V-5 (comparator) | The comparator of the converter-input tuple in Stage 4 verification is a **verification-only checker derived from the numerical clauses** (A-3, A-4, A-8, R-5; E4-28, E4-59, E4-36), in exact integer arithmetic (docs/269 section 3). It is verification infrastructure and not a normative numerical model; `model/` is not modified. **The numerical clauses are authoritative, for the tuple and for converted results in the validated domain;** the pinned reference functions are read-only cross-checks, and a disagreement is resolved against the clause text | docs/267 section 3 |
| **AM-30** | header; AM-16 | The architecture-side counterpart of S4C r3 is **`aix-arch` docs/139 (E4 revision 3) at commit `4f6c7f9b39211b629b126df9b581c7b30c86da44`** (on its branch `arch/pe2-product-accumulation-adr`), as pinned by the release record docs/270; the sentence "AM-16 (updated)" of docs/266, which named docs/137, is superseded. The second solver is not installed and not used in Stage 4 (docs/267 section 9) | docs/267 sections 9, 10 |

Product state values in r3: IDLE, LIVE, FINAL, ERROR (unchanged). Transitions (L-9, restated): IDLE -> LIVE (accepted FIRST); LIVE -> LIVE (accepted CONT or LAST); LIVE -> FINAL (successfully launched LAST); FINAL -> IDLE (last row accepted: retirement); LIVE -> ERROR (failed launch check of any block of the product); ERROR -> IDLE (a cleanup requested by acknowledgment or abort has completed); LIVE or FINAL -> IDLE (abort); any -> IDLE (reset). A SINGLE never changes the product state.

## 2. Complete clause-by-clause mapping: `aix-arch` docs/139 (E4 r3) at `4f6c7f9b` against S4C r3

Relation: **=** same requirement. **=+** same, the PE text is stricter or more specific (permitted). **A** named assumption on both sides (not a verified guarantee of Stage 4). **D** the semantics are fixed on both sides, the mechanism is deferred to the implementation. **B** boundary: outside Stage 4 on both sides. **≠** the texts differ. Clauses whose text changed in revision 3 are marked (r3).

| E4 | subject | S4C r3 | rel. | note |
|---|---|---|---|---|
| 1 | scope: a product is two or more blocks, one accumulation, one conversion | G-4, L-1, K-1 | = | |
| 2 | standalone single job: accepted Stage 3 contract | G-3, AM-6, annex S | =+ | the PE also checks the block length of a reference-enabled single job (AM-3); E4-4 permits either |
| 3 | block positions | G-4 | = | the PE's start carries a position with four values, SINGLE included; no encoding is architectural |
| 4 | local block-length check | AM-3, K-3, N-1 | =+ | as E4-2 |
| 5 | binding | N-3 to N-7, R-9 | A | |
| 6 (r3) | local association; explicit issuer guarantees | L-5, N-2, N-10, AM-24 | = / A | no successor-index comparator; a compiler's static ordering check is not run-time issuer correctness |
| 7 | outside the contract | G-6, P-3, P-4 | B | |
| 72 | operand load | N-8 | A | |
| 98 (r3) | not ready is not an outcome; readiness is evaluated first | G-7, AM-7 (1), AM-17 | = | |
| 8 | lifetime | L-1, L-6, L-9 | = | |
| 9 | local accumulation guarantee | A-9, L-5 | = | |
| 10 | logical identity | N-2 | A | |
| 11 | terminal outcomes | L-9, section X | = | COMPLETED = retirement; FAULTED; ABORTED |
| 99 | one outcome, held observation, release at cleanup | X-4, X-5, L-8, AM-25 | = | |
| 12 | declared total | K-1, AM-2 | = | |
| 13 | accepted K | K-6 | = | |
| 73 | accumulated K, per row | K-7, K-11 | = | |
| 74 | exactly one term per accumulated index | annex B-4, A-4, K-11 | = | |
| 14 | accounting decided at presentation | K-1, K-4, K-5 | = | |
| 15 | successful finalization | K-8, AM-5 | = | |
| 75 | a faulted block is in Ka, never in Ks | K-7, AM-28 | = | |
| 16 | limits never substituted | G-5, AM-2 | = | |
| 17 | accounting corresponds to arithmetic | K-11, B-4 | = | |
| 100 | one counter permitted | K-9, AM-5, AM-26 | =+ / D | the PE lists six ordering invariants, a superset |
| 18 | one configuration per product | R-1, L-2, annex S-1 to S-3 | = | |
| 19 | meaning of a reference; slack | R-4, R-10, N-7 | = / A | that the references bound ALL blocks is checked block by block at each launch |
| 20 | protection interval | R-3, LT-1, LT-2, AM-10 | = | |
| 21 | ends with the product | R-8, L-8 | = | |
| 22 | outside the footprint | AM-27 | = | |
| 23 | validation of every block | R-4, X-3 | = | |
| 24 | several blocks need references | R-2, annex S-5 | = | |
| 76 | persistent state | A-1 | = | |
| 25 | initialization | A-2, L-3 | = | |
| 26 | continuation; no result of a non-final block | A-4, L-4, AM-28 | = / D | block-absorbed indication optional |
| 77 | no intermediate conversion | A-5 | = | |
| 27 | retention | L-6 | = | |
| 28 | terms | A-3, A-4 | = | |
| 29 | independence of division, order, mode | A-7 | = | order and mode independence are mathematical; verified by sample through the checker, which knows neither |
| 30 | operand contexts | P-2, R-4 | = | |
| 31 | one scale per product | R-5, R-6 | = | |
| 32 | single source | R-5, R-6 | = | |
| 78 | the four-way association | R-5 | = | |
| 79 | mechanism: direct derivation; legacy snapshot | AM-10 | = | |
| 33 | copies | R-7 | = | |
| 80 | lifetime under backpressure and delayed drain | LT-1, LT-2 | = | |
| 81 | no same-partition overlap required; own scale per row | AM-10, LT-3 | = | |
| 34 | continuation aligned as the first block | R-6 | = | |
| 35 | reuse carries nothing | R-8, LT-3 | = | |
| 36 | conversion scale at finalization | R-5, LT-4 | = | |
| 82 | per partition | P-1, LT-4, LT-5 | = | |
| 37 | association ends at fault, abort, reset | R-8, X-3, X-4 | = | |
| 38 | validity does not establish association | R-9; matrix M-6 | = | |
| 83 | the single job is covered | R-5, LT-6 | = | |
| 39 | bound | A-6, annex B | = | |
| 40 | overflow is not an outcome | A-6 | = | |
| 41 | what the bound rests on | AM-14 | = | |
| 42 | parameters approved | AM-1 | = | |
| 84 | not deferred; size transfer | matrix M-5, routes | = | |
| 101 | nine premises | annex B, AM-14 | = | identical list |
| 43 | K <= 129 sufficient | AM-12, V-3 | = | |
| 85 | K >= 130 decided per element | V-3 | = | |
| 86 | converter-input tuple | V-2 | = | |
| 44 | converted results only in the validated domain | V-3, V-4, AM-13 | = | |
| 45 | separation from the converter | V-1 | B | |
| 46 | the following stage | V-1 | B | |
| 87 | bounded numerical verification | matrix M-10 | = | |
| 47 | refusal, reasons, no effect | X-1, X-2, AM-3, AM-7, AM-8, AM-17 | = | |
| 48 | fault of the first block | X-3, L-9 | = | |
| 49 | fault of a continuation block | X-3, X-4 | = | |
| 50 | fault of the final block | X-3 | = | |
| 51 | other finalization faults: none defined | X-3 | = | the PE defines none |
| 52 | invalidation | X-4 | = | |
| 88 | held product error | X-4, AM-6 | = | |
| 89 | while held: refusals | AM-7 (2), AM-8 | = | |
| 90 | two states | X-9 | = | |
| 91 | cleanup | X-5, AM-9, AM-25 | = / D | acknowledgment form and cleanup mechanism deferred |
| 92 | standalone single job | AM-6, X-7 | = | |
| 53 | why invalidation | - | = | rationale; no requirement of its own |
| 54 | no successful result of a faulted or incomplete product | X-11, K-8 | = | |
| 55 | nothing visible early | L-7 | = | |
| 56 | legitimate independent completion; not after an abort | X-10, X-6 | = | |
| 57 | reporting is local | X-13 | B | IO-F1 to IO-F5 open |
| 58 | finalized once | L-7 | = | |
| 59 | conversion function | A-8 | = | |
| 60 | completion once | L-8 | = | |
| 61 | slack | R-10 | = | per launched block, as Stage 3; K extent, block count and destination with a result belong to the integrated interface |
| 62 | abort | X-6, X-14, AM-25 | = (reading) | for a FAULTED product the error ends when the cleanup the abort requests has completed (E4-64); see AM-25 |
| 93 | abort during output | X-12, N-9 | = / A | |
| 63 | reset | L-11, X-8 | = | |
| 64 (r3) | retirement and reuse; ERROR persists until cleanup has completed | L-8, X-5, AM-7, AM-9, AM-25, A-9 | = | |
| 65 (r3) | two simultaneously live products in SPLIT supported; basic two-product correctness mandatory | L-1, AM-23 | = | |
| 66 (r3) | mode change: when legal; what it invalidates; atomic; who changes it | L-10, AM-17, AM-22 | = | parts (a) to (e) correspond one to one |
| 67 (r3) | non-interference, with a product live in each partition, under interleaving and backpressure | P-1, AM-23 | = | |
| 68 | concurrency preserved | P-1, P-2 | = | |
| 69 | conformance | V-2 to V-4 | = | |
| 70 (r3) | the contract is authoritative; a verification-only checker is accepted | AM-29 | = | |
| 71 | evidence at the configuration built | G-2 | = | |
| 94 | compatibility | C-1, C-2 | = | |
| 95 (r3) | evidence by proof type | docs/269 section 1 | =+ | the PE's rule names the required parts per type |
| 96 | the two carried obligations | matrix M-6, M-8 | = | |
| 97 | no acceptance by precedent | matrix, class M | = | |

**Count: 101 clauses. All 101 agree (=, =+, D), are named assumptions on both sides (A) or boundaries on both sides (B). No clause differs. The row of its section 15 on two products now reads "full dual-product performance characterization; distributed admission; system-level progress: later obligations", which agrees with AM-23.** PE clauses without an architecture counterpart: C-3 (removability), P-4, G-1 (isolation), annex LT (restated in E4-20, E4-80, E4-81), K-10 (in E4-47): none conflicts.

## 3. Final dispositions

### 3.1 Contradictions and gaps CX-1 to CX-20

| id | final disposition | by |
|---|---|---|
| CX-1 bound and "no spare bit" | RESOLVED: E4-39, E4-42; A-6, AM-1 | docs/262 section 2 |
| CX-2 order and mode independence | RESOLVED in semantics (E4-29; A-7); verified by sample | mathematics; docs/267 section 4 for SPLIT cases |
| CX-3 local block-length check | RESOLVED: E4-4; AM-3 | docs/262 section 4 |
| CX-4 accepted and accumulated K | RESOLVED: E4-13, E4-73, E4-100; K-6 to K-9, AM-5 | docs/262 section 8 |
| CX-5 identity on every block | RESOLVED: local association plus named issuer guarantees (E4-6; AM-24) | docs/267 section 6 |
| CX-6 fault empties the configuration | RESOLVED (architecture amendment of Stage 3) | docs/237 |
| CX-7 failing index | RESOLVED: optional | docs/243 |
| CX-8 held error | RESOLVED: E4-88 to E4-91, E4-99; X-4, X-5, AM-25 | docs/262 sections 5, 6 |
| CX-9 result metadata, slack | RESOLVED for Stage 4 by E4-61 (per block; product-wide figure at the integrated interface) | architecture clause; not release-critical |
| CX-10 converter domain | RESOLVED: E4-44, E4-86; V-clauses | docs/262 section 9 |
| CX-11 reference source of the tuple | **RESOLVED: verification-only checker (AM-29)** | docs/267 section 3 |
| CX-12 refused write | RESOLVED | docs/224 |
| CX-13 validity and range safety | RESOLVED: E4-41; AM-14 | docs/262 section 2 |
| CX-14 one-block product | RESOLVED: E4-2, E4-92; AM-6 | docs/262 section 5 |
| CX-15 destination | NAMED ASSUMPTION (E4-93; N-9) | - |
| CX-16 not ready | RESOLVED: E4-98; G-7, AM-17 | texts agree |
| CX-17 "limit in force" | RESOLVED: E4-12; AM-2 | docs/262 section 3 |
| CX-18 evidence classes | **RESOLVED: evidence by proof type (E4-95 revision 3; docs/269 section 1)** | docs/267 section 5 |
| CX-19 mode change with a non-EMPTY configuration | **RESOLVED: accepted Stage 3 behaviour (E4-66 revision 3; AM-22)** | docs/267 section 2 |
| CX-20 two live products in SPLIT | **RESOLVED: supported and verified (E4-65, E4-67 revision 3; AM-23)** | docs/267 section 4 |

**For every item of this table and of the next the field "blocks implementation release" is NO.** The other six fields of docs/262 section 13 are as recorded in docs/264 sections 2 and 3, with the disposition and authority replaced by the columns here.

### 3.2 Joint decisions J-1 to J-21

| id | final disposition | by |
|---|---|---|
| J-1 block-length check scope | DECIDED | docs/262 section 4 |
| J-2 standalone single job, no held state | DECIDED | docs/262 section 5 |
| J-3 configuration actions in ERROR | DECIDED | docs/262 section 6 |
| J-4 no same-partition overlap; direct derivation | DECIDED | docs/262 section 7 |
| J-5 KPRODUCT_MAX; no programmable limit | DECIDED | docs/262 sections 2, 3 |
| J-6 a continuation block that would complete the total is refused | RESOLVED BY A CONTROLLING REQUIREMENT: E4-14 and K-5 state it identically; "finalization coverage" preserved (docs/267 section 6) | architecture clause |
| J-7 form of local association | DECIDED: no successor-index comparator | docs/267 section 6 |
| J-8 approval of the contracts | CONDITIONAL RELEASE: docs/267 section 10 | docs/267 |
| J-9 tuple comparator | DECIDED | docs/267 section 3 |
| J-10 cleanup semantics | DECIDED in semantics; mechanism deferred | docs/262 section 6 |
| J-11 second solver | DECIDED: not installed, not executed; deferred option | docs/267 section 9 |
| J-12 new source file | RESOLVED BY A CONTROLLING REQUIREMENT: "preserve the immutable Stage 3 engine baseline; introduce the isolated Stage 4 product-capable engine" | docs/267 section 11 |
| J-13 SPLIT verification scope | DECIDED: two products mandatory | docs/267 section 4 |
| J-14 no engine-detected fault after the LAST has launched | RESOLVED BY A CONTROLLING REQUIREMENT: E4-51, E4-55 and X-3, L-7 agree | architecture clause |
| J-15 rows accepted before an abort | RESOLVED BY A CONTROLLING REQUIREMENT: E4-93 and X-12 agree; named result-path obligation | architecture clause |
| J-16 discard mechanism | DEFERRED MECHANISM; semantics fixed (AM-9, AM-25) | docs/262 section 6 |
| J-17 tool rehearsal | DECIDED: no toy execution (docs/262 section 14; not changed by docs/267) | docs/262 |
| J-18 baselines and widths of the compatibility evidence | NOT ADDRESSED by the owner as such; NOT release-critical (no semantic content). The PE's plan stands: baselines H and C at W 48 and W 56 (docs/260 group P-H), fixed by the preregistration | the PE's plan |
| J-19 budgets | DECIDED: released once section 10 is satisfied | docs/267 section 8 |
| J-20 product-wide slack | RESOLVED for Stage 4 by E4-61; not release-critical | architecture clause |
| J-21 mode independence of a result | NOT REQUIRED as a separate Stage 4 proof (mathematical, E4-29); sampled through the checker | not release-critical |

**No item is resolved by precedence. No item that the owner did not address is marked approved: each such item is either a clause on which the two texts agree, or a deferred mechanism, or not release-critical, and is labelled so.**

## 4. Classification (docs/267 section 10 item 5)

### 4.1 Deferred implementation mechanisms (observable semantics and acceptance requirements fixed)

| mechanism | fixed semantics | chosen in |
|---|---|---|
| encoding of position, declared total, product tag, acknowledgment; widths | G-4, K-1, L-5, X-5 | the implementation (docs/271 when written) |
| one counter or two | K-6 to K-8; the six invariants of AM-5 | implementation; evidence M-4 |
| when the product's internal bookkeeping is allocated; how discarded work runs out | AM-25, AM-26; no row of a discarded product is offered; rows released once | implementation; evidence M-8 |
| scale path wiring for direct derivation | R-5, R-6, AM-10, LT-1 to LT-3 | implementation; evidence M-6 |
| block-absorbed indication | optional (AM-28) | implementation |
| error status observation | observable while ERROR lasts; no encoding fixed (X-13) | implementation |
| how many cycles a cleanup takes; what "in flight" is measured by | AM-25: ERROR ends only when nothing of the product is staged, in flight or owned; the state seen by an action is the state before the clock edge | implementation; evidence M-8 |
| refusal indication of an acknowledgment presented outside ERROR | refused, no effect (X-5) | implementation |

### 4.2 Named issuer and system assumptions (NOT verified guarantees of Stage 4)

N-1 legal shape of a start without references (IO-K open). N-2 global product identity. N-3 tensor identity and content version. N-4 operand-view association. N-5 physical authorization and protected lifetime. N-6 stale-command exclusion. N-7 reference producer guarantees (Reference–Operand Binding open). N-8 operand-load protocol. N-9 discard of rows accepted before an abort. **N-10 each block presented exactly once, in order, with its operand view (AM-24).** Every numerical result of Stage 4 is conditional on N-3, N-4, N-7, N-8, N-10.

### 4.3 Release-critical decisions: confirmation (docs/267 section 10 item 6)

| question | status |
|---|---|
| is any mandatory Stage 4 semantic undecided on the PE side? | **no.** Every semantic clause of S4C r3 is either an owner's decision (docs/262, docs/267), an accepted Stage 3 semantic kept unchanged, or the same requirement as a clause of E4 revision 3. AM-25 adds no state and no refusal; it records one reading of two architecture clauses (E4-62 with E4-64), which is the single item in which the PE text rests on a reading and not on an identical statement |
| does any clause of E4 revision 3 differ from S4C r3? | **none found** (section 2) |
| is the architecture contract revision that contains the approved amendments available to pin? | **yes: docs/139 at `4f6c7f9b`**, declared final and immutable by the architecture side (its docs/140 section 1). See docs/270 |

## 5. Architecture-side amendments: issued in revision 3

While this document was written against revision 2, three architecture-side amendments were needed: the mode change (E4-66), evidence by proof type (E4-95), and the two-product SPLIT extent (E4-65 and a row of section 15). **All three are in revision 3**, with five further clause changes that bring the architecture text to the PE's (E4-6, E4-64, E4-67, E4-70, E4-98). Its record (docs/140 section 3) reports two conflicts found on its side and removed in the PE's favour: E4-64 ("not ready" during cleanup, against the PE's "ERROR until cleanup has completed") and E4-98 (readiness evaluated before any refusal clause).

| the architecture side's release item | answer |
|---|---|
| its UR-54 / REL-2: the PE's contract and mapping against the current architecture text | **this document**, against docs/139 at `4f6c7f9b` |
| REL-3: the PE's confirmation | **no mandatory semantic contradiction is found between E4 revision 3 and S4C r3** |
| its docs/140 section 5: "the PE's acceptance matrix must cover two simultaneously live products" | docs/269 section 2.1 |
