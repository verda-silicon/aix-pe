# 256. PE-2 Stage 4: architecture-to-PE clause mapping, and the contradictions that must be resolved before release

> Status: **MAPPING, documentation only** (owner, docs/254 section 3). Architecture side: `aix-arch` docs/115 "final B56 numerical architecture clauses r1" at `d3c19951`, read with `git show` only; its tiers are S3 (one job), S4 (a product of several jobs in one PE, isolated), INT (integration). PE side: contract S4C r1, docs/255. **The PE contract is self-contained; this table shows correspondence, it does not import meaning.** Where the two differ, the difference is listed in section 3 and is NOT resolved here by precedence: resolution is a joint decision before the implementation release. `aix-arch` is not modified.

## 1. Clause correspondence

| architecture clause (tier) | content in brief | PE clause(s), S4C r1 | relation |
|---|---|---|---|
| PN-1 term (S3) | exact product of significands, sign of the product | A-3 | same |
| PN-2 alignment (S3) | deficit against references; bit S - d; no negative deficit reaches a cell | A-3, R-4, R-6 | same |
| PN-3 truncation (S3) | toward zero, on the magnitude, per term | A-3 | same (cell unchanged) |
| PN-4 accumulator (S3) | two's complement, W bits; exact integer sum | A-1, A-4 | same |
| PN-5 no overflow (S3 job; S4 product) | K <= KPRODUCT_MAX because log2 K + 16 + S <= W - 1; "no spare bit" | A-6; docs/257 | **same conclusion; PE gives the exact signed bound and its premises: CX-1 of section 3** |
| PN-6 order independence (S3; S4) | independent of partition into blocks, block order, term order, mode, timing, stalls | A-7 | same for what the isolated engine can exhibit; block order and partition mode: see CX-2 |
| PN-7 conversion (S3; S4 "once") | once per product, at finalization, scale from the product's references | A-5, A-8, L-7, R-5 | same |
| PN-8 zero (S3; S4) | +0 for an exactly zero sum; signed zero otherwise | A-8 | same |
| PN-9 special values (S3; S4 sticky) | flags sticky over the product | A-1, A-4, A-8 | same |
| PN-10 one-block product (S3) | without references: the block's own maxima | R-2, C-1 | same |
| PN-11, PN-12 | per-element scaling; BF16 conversion downstream (INT) | R-5; outside | same; outside |
| PN-13 V-a presence (S4) | references present if more than one block | R-2, L-2 | same |
| V-b legal range and form (S3) | range, exact set | R-1 | same |
| V-c no underestimate (S3; S4 every block) | checked before the block is added, every block | R-4, X-3 | same |
| V-d association, lifetime (INT) | references derived for the operands; holds to retirement | N-7; R-9 | **assumed, named** |
| V-e job shape (S3 named assumption; INT enforced) | 1 <= k <= KMAX, m, n | K-2, K-3, N-1 | **CX-3: the owner now requires LOCAL block-length enforcement in Stage 4** |
| V-f product extent (S4) | at least one block; running sum never above the declared total; total <= limit <= KPRODUCT_MAX; ends EQUAL | K-1, K-4, K-5, K-8 | same; PE adds accepted versus accumulated K: CX-4 |
| V-g product identity (S4) | identity, successor index, same total, same destination on every block | L-5, N-2 | **CX-5: PE enforces local association only** |
| PN-14 three validities (S3) | arithmetic safety, association, none substituting | docs/257 section 5; R-9 | same in intent; **CX-13** on what makes the range safe |
| PN-15, PN-16 (S3) | validity is not quality; no slack threshold | unchanged from Stage 3 (G-3) | same |
| PN-17 (S4) | limits never substituted | G-5 | same |
| PN-18 (INT) | how the issuer learns the limits | outside | - |
| PN-19 (S3) | the engine compares nothing with KMAX; IO-K open | K-2, N-1 | **CX-3** |
| PN-22 (S3) | what an isolated engine can establish | R-9, N-clauses | same |
| PC-1 to PC-3, PC-6, PC-7 (S3) | reference configuration | R-1, R-4 | same (as accepted for Stage 3) |
| PC-4 immutable in use (S3) | from commitment to the end of the product | R-3 | same |
| PC-5 never carried over (S3) | empty after reset, product end, abort, clear, mode change | R-8, X-3 | **CX-6: a FAULT is not in PC-5's list** |
| PC-8 a job without references (S3) | not launched while a configuration is pending | R-2 (Stage 3 behaviour) | same |
| PL-1 initialization (S4) | exactly one accepted first block; no live product; nothing inherited | L-1, L-2, L-3 | same |
| PL-2 references once (S3) | captured once before the first block; unchanged; never reused | R-3, R-8 | same |
| PL-3 continuation (S4) | only for the live product, under V-g; same accumulation, same references; no result from a non-final block | L-4, L-5 | same with CX-5 |
| PL-4 launch check (S3) | a block that fails is not added | R-4, X-3 | same |
| PL-5 retention (S4) | nothing changes between blocks; other partition unaffected | L-6, P-1 | same |
| PL-6 no open wait (INT) | a product is opened only when it can run to its end | outside (issuer) | - |
| PL-7 finalization (S3; S4) | only after the last block's checks, V-f satisfied; nothing observable earlier | L-7, K-8 | same |
| PL-8 r1 (a) (S4) | an invalid product accepts no further block and cannot become valid | X-4 | same |
| PL-8 r1 (b) (S4) | an illegal block is REFUSED; the product stays live | X-1, X-2 | same |
| PL-9 one terminal outcome (S4) | reported once with its cause; for a fault with the block index and the axis and index that violated | X-4, X-13 | **CX-7: failing index is not provided; held state versus "reported once"** |
| PL-10 retirement (S4) | in every terminal outcome state discarded, partition released exactly once | L-8, X-5, X-6 | **CX-8: with a held error the release happens at cleanup, not at the fault** |
| PL-11 (S3) | one function per build | G-1 | same |
| PO-1 r1 (S4) | four outcomes kept apart | X-clauses head, X-2 | same |
| PO-2 (INT) | distinguishable at the PE boundary | X-13 | outside; IO-F |
| PO-3 (S4) | a valid result carries K extent, block count, both slacks | not in S4C r1 | **CX-9: result metadata** |
| PO-4 (INT) | the issuer owns any retry | outside | - |
| PO-5 (S3) | reset: no outcome | L-11 | same |
| PN-20 r1 (S3) | conformance = bit-identical to the reference function for every valid product, no result for an invalid one, at the built configuration | A-clauses; V-2 to V-4 | **CX-10: conformance of converted results is restricted to D48 in Stage 4** |
| PN-21 (S3) | the reference function is the arbiter | docs/257 section 7.4 | **CX-11: the reference function does not express the declared total (TX-2)** |
| Stage 3 contract `aix-arch` docs/120 E3-19, E3-24 | UNUSABLE state after a refused write | R-1 (atomic refusal, as released and accepted) | **CX-12: pending amendment** |

## 2. PE clauses with no architecture counterpart (additions of the implementation contract)

| PE clause | content | why it exists |
|---|---|---|
| K-6 to K-9 | accepted versus accumulated K; single-counter equivalence | owner, docs/254 section 6 |
| K-5, second sentence | a CONT that would complete the total is refused | otherwise a product reaches its total without a LAST and can only be abandoned; joint decision J-6 |
| X-4, X-5 | held ERROR state; explicit cleanup | owner, docs/254 section 8 |
| X-9 | relation of configuration state and product state | owner, docs/254 section 8 |
| X-12, N-9 | rows accepted before an abort in FINAL | boundary of the isolated engine |
| R-7 | direct scale derivation, conditional | owner, docs/254 section 7 |
| V-2 to V-4 | acceptance by converter-input tuple; observation outside D48 | owner, docs/254 section 10 |
| L-5 local tag | local continuation association | owner, docs/254 section 5 |

## 3. Contradictions and gaps (to be resolved jointly before the implementation release; none is resolved here)

| id | architecture text | PE contract / decisions | material? | what is needed |
|---|---|---|---|---|
| CX-1 | PN-5: "K <= 32,768, with no spare bit", argued from log2 K + 16 + S <= W - 1 | exact signed bound: holds with margin 511 x 2^39; largest count that holds is 33,025; premises B-1 to B-9 | no contradiction; a clarification | the architecture text may cite the exact figure; KPRODUCT_MAX stays 32,768 unless decided otherwise |
| CX-2 | PN-6: independent of "the order of its blocks" | the isolated engine receives blocks in one order; A-7 covers partition into blocks, lengths, waits. PN-6 also names the partition MODE (FULL / SPLIT): not in A-7 or the acceptance matrix | scope | state that block order is mathematical (A-4) and not separately exercised; decide whether mode independence of a product's result is a Stage 4 item |
| **CX-3** | V-e / PN-19: job shape is a NAMED ASSUMPTION at the engine; enforcement is INT; "the engine compares nothing with KMAX" | docs/254 section 5 requires LOCAL enforcement of applicable block-length legality in Stage 4 (K-2) | **yes** | an architecture clarification: the engine checks k of product blocks locally from Stage 4 on; IO-K (the admission chain) stays open. And joint decision J-1 on SINGLE jobs |
| CX-4 | V-f speaks of one "running sum" | KA (accepted) and KC (accumulated) are distinguished | no contradiction; a refinement | V-f's running sum is KA; success needs K-8 |
| **CX-5** | V-g: every block carries the product's identity, successor index, the same declared total and the same destination; checked by the PE | the isolated engine checks position sequence, shape and a local tag; **the successor block index and the per-block declared total are NOT checked, so a duplicated or skipped block of the right position and shape is locally invisible**; destination and global identity are issuer assumptions (N-2) | **yes, as a tier question** | which parts of V-g are S4 (engine-local) and which INT |
| **CX-6** | PC-5 lists reset, product end, abort, clear, mode change as the events after which the configuration is empty; E3-27 likewise | accepted Stage 3 behaviour and X-3: a failed launch check also empties it | **yes: amendment pending** | the versioned amendment the architecture owner announced (docs/237 section 2) |
| **CX-7** | PL-9: a fault is reported "with the block index and the axis and index that violated" | docs/243 section 8: failing-index reporting is an optional diagnostic unless separately required; X-13 fixes no reporting | **yes** | amend PL-9's tier or wording, or require the index (then an RTL requirement and an integration obligation) |
| **CX-8** | PL-9 / PL-10: one terminal outcome, reported once; the partition released in every terminal outcome | X-4, X-5: a faulted product is HELD until acknowledgment, abort or reset; release at cleanup | **yes: the held state is new** | the architecture text to state the held error disposition, and what "reported once" means with a held status |
| CX-9 | PO-3: a valid result carries the K extent, block count and both slack values | Stage 3 reports slack per launched job; S4C r1 has no result metadata | open | whether the isolated Stage 4 engine reports product-level slack (the largest over blocks) and K, or that is INT |
| **CX-10** | PN-20: conformance for EVERY valid product | V-3, V-4: converted results verified only inside D48; outside: observed | **yes, as an acceptance boundary** | stated in the release: Stage 4 conformance is to the converter-input tuple over the whole domain and to converted results in D48; full PN-20 needs AE-1 |
| **CX-11** | PN-21: the reference function is the arbiter; TX-2: the declared total is not an input of reference 2.0 | the bounded numerical set needs a reference that takes a block partition and exposes the integer accumulator | **yes: a tooling and model decision** | joint decision J-9 (was U-12) |
| CX-12 | E3-19, E3-24: UNUSABLE state after a refused write | atomic refusal, released, implemented, accepted | amendment pending | as announced (docs/230 section 8) |
| CX-13 | PN-14: "V-c makes the arithmetic safe ... PN-5 holds" | docs/257 section 5: the RANGE is safe for any operand bundles, with or without V-c; V-c makes the VALUE meaningful | wording | the architecture text may separate range safety from validity |
| **CX-14** | V-f, PL-9, PL-10 apply to every product, a one-block product included | in the PE a one-block product is a SINGLE: no declared total, no product state, no held error (K-1, X-7) | **yes, as a scoping question** | whether a one-block product is exempt from the product lifecycle clauses (joint decision J-2) |
| CX-15 | PL-10: "a failed product's destination is left unsealed" | no counterpart: the isolated engine has no destination | tier | INT; name it so |
| CX-16 | PO-2: "not-ready at the command interface is backpressure and none of them" | G-7 | same; recorded because my first draft called it a refusal | - |
| CX-17 | K-1 "the limit in force"; TX-5: the run-time product limit as a third quantity is open | J-5 | open | decide with J-5 |

No contradiction was found between S4C r1 and an approved Stage 3 semantic except where a clause is marked as a possible **[S4-AMENDMENT]** (X-7 / J-2).
