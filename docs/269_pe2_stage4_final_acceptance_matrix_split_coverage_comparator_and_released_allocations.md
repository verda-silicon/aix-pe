# 269. PE-2 Stage 4: final acceptance matrix with the mandatory two-product SPLIT coverage; the verification-only tuple comparator and its acceptance requirements; the execution allocations as released

> Status: **FINAL MATRIX AND DEFINITIONS (owner, docs/267 sections 3, 4, 5, 8, 10 items 7 and 8), documentation only.** It completes docs/259 as amended by docs/265 (MX-1 to MX-10); the amendments of this document are MX-11 to MX-16. Contract: S4C r3 (docs/268). **The ceilings of section 4 are released by docs/267 section 8 only once its section 10 is satisfied (docs/270); nothing has been executed.** The exact runs and checks are fixed by the preregistration of each campaign, committed before its first attempt (docs/267 section 11).

## 1. Evidence by proof type (docs/267 section 5): the rule of the matrix

The rule is docs/259 section 2, unchanged, now selected by the owner and stated on the architecture side by E4-95 revision 3: **each criterion names the evidence its kind of claim needs; base, step, cover and negative control are not required mechanically for every proof.**

| type | claim | required |
|---|---|---|
| IND | inductive invariant | base case AND step on one model; a reached cover of the states it is about; one negative control per model |
| REL | one-step relation from an arbitrary state (post-event state; non-interference in the two-run form) | the step; a reached cover of the event; one negative control. No base case |
| CMB | combinational relation | complete proof from an arbitrary state; a negative control; reachability of the antecedent shown once |
| STR | structural correspondence | the comparison at the stated configurations, auditable (recorded signatures); one negative control per KIND of comparison |
| CMP | composition | every premise by its own type; sound correspondence (STR) at the configuration claimed; a written non-circularity argument; non-author review |
| ARI | mathematical bound | exact derivation, every integer machine-checked; every premise established by its own type |
| DIF | differential simulation | the listed runs compared in full; never a substitute where another type is required |

**Never counted as established: a missing base case; a vacuous proof (unreached cover); a size extrapolation without one of the routes T-a to T-d; a timed-out or not-run property.** Where a negative control is impracticable for a harness, a written alternative harness validation must be preregistered with its justification; none is planned.

## 2. Final acceptance matrix

**All twelve mandatory criteria M-1 to M-12 of docs/259 are preserved, with MX-1 to MX-10 (docs/265). None is weakened.** M-6 (scale association) and M-8 with M-9 (failed launch, invalidation) carry the two Stage 3 obligations and stay mandatory, the single-job case included. Further amendments:

| id | criterion | amendment |
|---|---|---|
| **MX-11** | M-3, M-8 lifecycle | AM-25: (IND) while the product state is ERROR, before and after a cleanup request, no start and no configuration action is accepted, and ERROR ends only with no staged block, no term in flight and no owned row of the product; (DIF) abort of a LIVE and of a FINAL product: no error, nothing offered, rows released, the partition usable again with a correct product; abort of a faulted product |
| **MX-12** | M-3, M-11 mode | AM-22: (IND) the mode changes only in a cycle in which an accepted start without references requests it, nothing is staged or in flight and every product state is IDLE; (REL) in that cycle every configuration becomes EMPTY with marks cleared and a presented configuration action is refused; (DIF) a legal idle mode change with a COMMITTED unused configuration in the OTHER partition (emptied); a start that requests the other mode while its OWN configuration is not EMPTY (refused, no change); an attempted change with a product LIVE, in FINAL and in ERROR in the other partition (not ready, nothing changes) |
| **MX-13** | M-4 association | "tag, successor index and shape equal" (MX-3) becomes "position sequence, tag and shape": there is no successor-index comparator (AM-24). A duplicated or skipped block of legal position, tag and shape is NOT a refusal case and is not tested as one; its only local effect is through K accounting |
| **MX-14** | **M-11 partition independence: mandatory two-product SPLIT coverage** | EXTENDS the criterion: the original evidence of docs/259 M-11 stays (REL in the two-run form for a refusal, fault, error, acknowledgment or abort in one partition; STR that per-partition state shares nothing but the listed resources; DIF), and the ten items of docs/267 section 4 are added, each with its evidence: section 2.1 |
| **MX-15** | M-10 and the tuple-compared parts of M-5, M-6 | the comparator is the verification-only checker of section 3; its acceptance requirements CK-1 to CK-10 are part of the criterion: a tuple comparison counts only from a checker that has met them |
| **MX-16** | M-2 single-job compatibility | with the product inputs tied off (every start SINGLE, no acknowledgment) ENG-P is compared against the IMMUTABLE ENG-R (`pe2/stage3/rtl/mx_stream_r.v`, sha256 `2cd7c9f3...1456c`), which is not edited |

### 2.1 M-11: two simultaneously live persistent products, one per partition (mandatory)

| # | item (docs/267 section 4) | 4 x 4 and 16 x 16 (detailed) | 64 x 64 (applicability) |
|---|---|---|---|
| S-a | independent product identity and declared total K | IND: each partition's tag, KT, KA change only by that partition's accepted blocks. DIF: two products with different tags, totals and block divisions | STR: per-partition product record has no shared element; DIF |
| S-b | independent committed references | REL (two-run): a configuration action, commit or product event of partition p leaves partition q's references, marks, shape and configuration state as without it. DIF | T-b; DIF |
| S-c | independent accumulator state | STR: the rows of partition q are written only by terms of partition q's chain in SPLIT; DIF with tuple comparison of both products | STR at 64 x 64; DIF |
| S-d | interleaved block execution | DIF: blocks of the two products presented in several interleavings (alternating; one product's blocks all inside one inter-block gap of the other; simultaneous starts), each product tuple-compared against the checker, which knows no interleaving | DIF: representative dual-product cases |
| S-e | independent finalization and retirement | IND: completion and release once per product per partition; DIF: one product finalizes and retires while the other is LIVE; both finalize in the same window | T-b; DIF |
| S-f | partition-local fault and held ERROR | REL (two-run): a failed launch in p, and p held in ERROR, leave q's next state as without it; DIF: q's product completes with a correct tuple while p is in ERROR | T-b; DIF |
| S-g | partition-local abort | REL (two-run) for an abort of p in LIVE, FINAL, ERROR; DIF | T-b; DIF |
| S-h | independent output backpressure | DIF: p's output held not ready for long intervals while q drains, and the reverse; shared converter bank: q's rows may be delayed, never changed. IND (lifetime): references of p unchanged until its last ACCEPTED row under any backpressure (M-6, LT-1) | DIF |
| S-i | cleanup of one partition without corrupting the other | REL (two-run) for the cycle of the acknowledgment; IND (base and step) for the cleanup interval: q's per-partition state evolves as without p's cleanup, stated on q's own state with the shared converter arbitration excepted (delay, never a changed value); DIF: q's tuple correct across p's cleanup; p reusable afterwards with a correct product | T-b; DIF |
| S-j | prevention of unsafe global mode changes | MX-12 | T-b or T-c; DIF |

Not required in Stage 4 (docs/267 section 4): exhaustive long-K dual-product numerical characterization; SPLIT performance optimization. Not introduced: additional persistent products, preemption, spill or reload. **Independent-partition concurrency is preserved and is itself tested by S-d, S-e, S-h.**

## 3. The verification-only converter-input tuple comparator (docs/267 section 3)

### 3.1 Definition

| | |
|---|---|
| what it is | verification infrastructure: `tools/pe2_s4_ref.py` (pure Python, exact integers). **Not a normative numerical model; not a new model version; `model/` is not modified** |
| authority | the approved numerical clauses: terms and accumulation (S4C A-3, A-4; E4-28), flags and conversion (A-8; E4-59), scale (R-5; E4-36), effective exponent and reference meaning (E4-19), converter domain (V-3; E4-43, E4-85), K accounting and outcomes (K-clauses, X-clauses) |
| inputs | per product: the operand elements of each block as 16-bit patterns in the engine's operand format (A: m rows by k; B: k by n), the block division, the references per row and column, W, S, the position and declared total of each presented block, and the events (refusal expected, abort, acknowledgment) of the directed case |
| numerical outputs, per output element (i, j) | (1) the exact integer accumulator after every block and at finalization, as an unbounded integer, with a check that every partial sum lies in the signed W-bit range and in the bound of A-6; (2) the three sticky flags over the whole product; (3) the scale exponent ea[i] + eb[j] - 268 - S; (4) the class: IN the validated converter domain [-2^47, 2^47 - 1] or OUTSIDE it, from the final accumulator value; (5) for elements IN the domain only: the binary32 result by A-8, computed with exact rational arithmetic |
| lifecycle outputs, per presented block | expected disposition from the clauses alone: accepted or refused (with the clause that refuses); KA after it; launch check pass or fault (from the operand exponents and the references); product state after it; whether a finalization is valid (KA = KT, no fault); expected rows (count, order, row index, partition) and expected completion |
| association outputs | which product (partition, tag) each output row belongs to and which row and column each element is; the checker is given the two products of a SPLIT case separately and knows nothing of their interleaving |
| independence | written from the clause text. It does not import, translate or copy `mx_cell`, `win2f32` or any engine source, and it does not import `model/` for its own results. Its conversion uses exact rationals, not the converter's algorithm |
| what forms the VALIDATED CONVERSION tally | the checker's own output (5), for every element in the domain, whether or not a pinned function can express the case; the cross-check below is additional |
| authority for what the numerical clauses do not spell out | three things are taken from the ACCEPTED, UNCHANGED single-job arithmetic (S4C A-3 "unchanged cell", annex S-12; the header of `mx_cell.v`; the decode of the pinned model), and are named here so that the independence claim is exact: (a) the 16-bit operand format (sign, 8-bit biased exponent, 7-bit fraction) and its decode; (b) a NaN or infinity operand contributes a zero significand to the integer accumulator; (c) the three flag bits: NaN when an operand is NaN or an infinity meets a true zero, otherwise an infinity flag of the product's sign; a subnormal is not a zero. The checker implements these from that description, not from the source text, and CK-10 tests them |
| cross-checks (read-only) | the pinned reference function `model/pe2/numerics_n2.py` (pe2-n2.0; `product_b`, and `arch_a` for one block) on every case both can express: converted results for elements in the domain. The Stage 3 recorded results for single jobs |
| disagreement | a disagreement between the checker and a pinned reference function, or between the checker and the engine, is recorded in the ledger with the element and all three values, and is **investigated before any affected claim is accepted**; the numerical clauses decide which is right; nothing is rerun under the same name to make it disappear |

### 3.2 Acceptance requirements of the checker (all required before a tuple comparison counts)

| id | requirement |
|---|---|
| CK-1 | directed arithmetic cases with values derived BY HAND from the clauses and written as literals: one maximal term (65,025 x 2^24); a negative term; deficits 0, 1, S, S + 1, S + 15, S + 16 and larger (truncation toward zero on the magnitude, then the sign); a subnormal (no hidden bit, effective exponent 1); a zero; exact cancellation to zero |
| CK-2 | the bound: 32,768 maximal terms of one sign give exactly +(2^55 - 511 x 2^39) and -(2^55 - 511 x 2^39); 129 maximal terms lie in the converter domain; the checker's partial-sum range check is exercised |
| CK-3 | flags: NaN operand; infinity times zero; opposite infinities across blocks; infinity of each sign; sticky across blocks |
| CK-4 | conversion (elements in the domain): round to nearest even at a tie in both directions; gradual underflow; overflow to infinity; exact zero gives +0; a non-zero value converting to zero keeps its sign; each with a hand-derived binary32 literal |
| CK-5 | block-division independence: the same product divided in several ways gives the identical tuple |
| CK-6 | lifecycle: every refusal reason of S4C r3; launch fault on FIRST, CONT, LAST; KA after refusal and after fault; no valid finalization of a faulted or incomplete product |
| CK-7 | cross-check against pe2-n2.0 on a set of random and directed products both can express: every converted result in the domain bit-identical, or the disagreement recorded and investigated |
| CK-8 | **negative controls of the comparison harness:** with the checker's expected tuple perturbed in each way that a defect could show (one term changed; one reference off by one; a block dropped; a block duplicated; two rows swapped; the other partition's product substituted; a flag cleared; the scale off by one; the domain class inverted) the comparison must report a mismatch, each time |
| CK-10 | accumulator value and flags with special operands: NaN and infinity operands add nothing to the integer accumulator; infinity times a subnormal is an infinity, infinity times a true zero a NaN; hand-derived literals; cross-checked against the pinned decode |
| CK-9 | the scoreboard keeps VALIDATED CONVERSION and OBSERVED-ONLY CONVERSION as two tallies (AM-13); a test shows that an out-of-domain element never enters the first |

CK-1 to CK-10 are pure Python tests: no design tool runs and no released budget is used; their count and result are recorded per commit. **The checker does not establish full-range W 56 converter correctness, and nothing about an element outside the domain except its converter-input tuple.**

## 4. Execution allocations as released by docs/267 section 8 (in force only once docs/270 records section 10 as satisfied)

| class | ceiling | division |
|---|---|---|
| simulation | **236 attempts** | mandatory planned 206 (docs/260 groups P-H 52, P-R 30, P-L 28, P-K 18, P-X 36, P-N 30, **plus P-S 12: dual-product SPLIT**); supporting P-E 6; contingency for mandatory groups 24 |
| formal | **11,290 solver-seconds** | **8,890 mandatory** in the separate allocations MA-1 to MA-8 of docs/260 (2,520; 760; 750; 1,040; 760; 1,050; 1,440; 570); **1,800 supporting** (SA-1); **600 diagnostic** (DG) |
| synthesis | **4 attempts** | supporting only |

| rule | |
|---|---|
| per check | default maximum 300 s. A 600 s exception needs a property-specific justification and must be written into the preregistration of its campaign; none is granted by this document |
| counting | every started attempt counts, failures and negative controls included; a timed-out check at its limit |
| no movement | nothing is expanded, transferred between classes or allocations, or carried over; unused budget expires; the diagnostic reserve is not retry budget |
| stopping | the shared policy `tools/pe2_exec.py` (policy 2): fail-fast, dependency-aware, separate failure classes |
| second solver | not installed, not executed (docs/267 section 9). The exception DX-1 and the item VO-8 of docs/265 are NOT in force; the proposal is kept as a deferred option |

Not granted and to be noted: docs/260 sized MA-1 with two 600 s steps at 64 x 64. Those exceptions are NOT approved; unless the preregistration justifies them property by property they run at 300 s, where the analogous Stage 3 check (396.8 s) would not have completed; route T-b is then the planned route.

### 4.1 Does the mandatory SPLIT coverage fit? (docs/267 section 8, last two lines)

| class | how it is accommodated | fits? |
|---|---|---|
| simulation | group P-S, 12 runs: S-d interleavings 3; S-e 1; S-f 2; S-g 1; S-h 1; S-i 1; S-j 1 (with MX-12's cases); 64 x 64 representative dual-product cases 2. Taken from the contingency, which falls from 36 to 24; the ceiling of 236 is unchanged. The cross-partition cases already in P-X stay there. Sizes: the ten reduced-size runs are split between 4 x 4 and 16 x 16 by the preregistration; every run carries two tuple-compared products, so S-a, S-b and S-c are observed in every one of the twelve; S-j's scenarios are several runs' worth only if MX-12's cases cannot share a script, which the preregistration decides. **The 64 x 64 column's DIF entries are all served by the two 64 x 64 runs (interleaving with backpressure; fault, cleanup and abort in one partition while the other completes); an item they do not exercise at 64 x 64 is reported as not exercised there** | **yes, within 236**, at the price of a third of the contingency |
| formal | MA-8 (570 s: 3 checks at 4 x 4, 3 at 16 x 16, 1 at 64 x 64) was sized for the two-run independence relation and keeps that form; the two-product items S-b, S-f, S-g, S-i are instances of the same relation with the product state free in both partitions, so they are the same relation with a wider antecedent; each event still needs its own reached cover, and covers and controls are counted attempts. S-a and S-e are per-partition invariants stated for both partitions inside MA-2 and MA-3 (the models contain both partitions). S-j is in MA-2 (MX-12). The 64 x 64 route for MA-8 is one check of 300 s | **planned to fit within 570 s and the unchanged MA-2, MA-3.** Whether one 64 x 64 check can carry the relation for all events is NOT KNOWN. **If the preregistration of the formal campaign finds that it cannot, the exact deficit in solver-seconds is stated there BEFORE that campaign starts, and the affected checks are not started** |
| synthesis | none needed | yes |
