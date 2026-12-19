# 297. PE-2: HS-A corrective release plan (shared converter, per-partition holding stages, skid bypass, N = 1). PROPOSAL, not authorized

> Status: **PROPOSED corrective-release plan** (owner, docs/295 section 7). The owner selected HS-A with skid bypass and finite bypass constant N = 1 as the preferred corrective design. **No converter RTL is written or authorized by this document.** E2 `b1e0f11` is unchanged. Nothing is simulated, synthesized or solved for this plan.
>
> Architecture source, read with `git show`: aix-arch `docs/155` at `2bb1e175`: SBD-1 to SBD-4, the final E4-103 to E4-108, RPI-A and RPI-B, adopted by docs/295 section 6. Earlier PE design assessment: docs/293 section 2. This plan **corrects two points of docs/293**:
> - docs/293 mapped E4-103's "consumer ready" to "room in HS_p". That conflates holding-stage availability with external readiness, which docs/295 forbids. Section 2 separates them.
> - docs/293 released a drained row's ownership at conversion. That would change FULL standalone single-job timing under backpressure. Section 3 releases it at external acceptance, as in E2 and ENG-R.

## 1. Vocabulary: internal and external events are kept apart

| term | meaning in the corrected engine (E3 if implemented) | what it is NOT |
|---|---|---|
| **final row** | a row of p's draining slot with `scd = 0`, `dr ≤ sel`, not held by `snf` (E2 `want`) | not yet offered |
| **convertible** | a final, non-squashed row of p that is not already held in HS_p (`want_n[p] && !hsv[p]`) | not E4-103 eligibility: that needs p's consumer, and this does not |
| **conversion (grant)** | the shared converter computes p's row in this cycle: one internal event, at most one partition per cycle | **not acceptance.** A grant is not a result accepted by anyone |
| **capture** | the converted row is written into HS_p at the end of a cycle in which it was offered and not accepted | not acceptance. Capture changes neither `dr`, `own`, `sv` nor `done` |
| **HS_p available** | HS_p is empty, or its row is accepted in this cycle | **not external readiness.** `out_ready[p]` is the environment's (SBD-3) |
| **offer** | `out_valid[p] = 1` with row, tag, last and data. From HS_p when HS_p is valid, otherwise the bypass of a conversion granted to p | — |
| **acceptance** | an engine-enabled cycle with `out_valid[p] && out_ready[p]` (E4-106). The ONLY event that advances `dr[p]`, releases `own`, retires the slot and pulses `done` | not a grant, not a capture |
| **eligible** (E4-103) | p has an offerable row AND `out_ready[p]` in that engine-enabled cycle | not "HS_p available" |

## 2. The corrected output path (structure only; for the RTL owner)

**Holding stage HS_p, one entry per partition.** It holds:
- `hsv` (valid);
- data, `C × 32` bits, post-conversion: storage choice of docs/293;
- the row index, tag and last;
- the slot index `{p, dsl[p]}`;
- the generation of that slot (for identity: see 3.3).

**Grant (N = 1).**
- Candidates: the partitions with a convertible row.
- One candidate: it is granted.
- Two candidates: the one not granted at the last conversion with two candidates. This is one bit, the existing `rr`, updated on conversions with two candidates. It is **not** updated on acceptances, as E2's `rr` is.
- The grant reads no `out_ready` and no `stall`.

**Offer and capture.**
- **HS_p valid:** p's offer is HS_p, from registers.
- **HS_p empty and p granted:** p's offer is the converter output (skid bypass, combinational, as E2's offer).
  - Accepted in this cycle: nothing is captured.
  - Not accepted: it is captured into HS_p, with the same content.
  - Abort of p in this cycle: nothing is captured (3.5).

**Drain state.** `dr`, `own`, `sv` retirement, `done`/`abt_done`, `rret`/`pret` and `rr`'s E2 role keep E2's definitions. They are driven by **acceptance** (`row_fire = out_valid & out_ready | want & sqd`), never by conversion or capture.

**Squashed rows.** As in E2: `want & sqd` drains them without conversion, without an offer and without HS.

## 3. The obligations the plan covers (docs/295 section 7 list)

### 3.1 Contents
HS_p holds exactly the conversion of `(p, slot, row)` computed in the capture cycle:
- the converter output for p's served row;
- its scale (direct derivation from the protected references, or the slot snapshot);
- row, tag, last.

Because the row is not released at capture (3.4), the converted row's cells, references and snapshot are those the bypass offer showed in that cycle. So capture copies the offer.

### 3.2 Order
- Rows of p are offered and accepted in output order: slot `dsl[p]` first, rows `dr = 0 .. sm − 1`. This is E2's order, unchanged.
- HS_p holds at most one row. That row is always row `dr[p]` of slot `dsl[p]`: a second row of p is not convertible while HS_p is valid, and `dr[p]` advances only at acceptance.

### 3.3 Identity
- An offered row is identified by `(p, slot, generation, row)`.
- The generation is a verification ghost (the M8-L slot tags of docs/291 are of this form). It distinguishes two jobs in the same slot index.
- **Obligation:** HS_p's identity equals that of `(p, dsl[p], current generation, dr[p])` whenever `hsv[p]`.

### 3.4 Stability (E4-106)
While `out_valid[p] && !out_ready[p]`, and there is no abort of p and no reset, the next cycle has `out_valid[p]` with the same row, tag, last and data. This holds because:
- HS_p is unchanged until acceptance;
- with the skid bypass, the unaccepted bypass offer is captured with its content.

**Exceptions:** only an abort of p (E4-62, E4-93) and reset (E4-63). Nothing of q withdraws or changes p's offer: not q's grant, offer, acceptance, abort, fault, reset of its work or configuration action.

**A later fault in p** does not withdraw an offered row: an offered row's checks are complete (E4-55, E4-56). E2's launch fault concerns the next block, not offered rows.

### 3.5 Abort priority
In a cycle with `abort[p]`:
- an offer **accepted in that cycle counts as accepted** (E2 semantics: the squash mark takes effect from the next cycle, and an acceptance in the abort cycle pulses `done` as E2 does);
- an offer not accepted is **withdrawn**: HS_p is cleared at the end of the cycle, and nothing is captured;
- from the next cycle, `sq` makes every remaining row of p's slots drain without conversion.

The order of precedence in one cycle is: reset > acceptance > abort clear > capture. q's abort clears only HS_q.

### 3.6 Slot and tag lifetime
- The slot of a row held in HS_p stays valid, so `sm`, `sn`, `stag` and `su` keep their values: the slot retires only when its last row is accepted.
- So `out_tag` and `out_last` read from HS_p are also equal to the slot's fields, a checkable consistency.
- No slot is reallocated under a held row. E2's slot-free launch (`m6_slot_free`) is unchanged.

### 3.7 Completion
- `done[p]` pulses in the cycle after the acceptance of the slot's last row, as in E2.
- `abt_done[p]` pulses after the last squashed row is discarded, as in E2.
- `busy[p]` additionally includes `hsv[p]`. Since a row held in HS_p belongs to a valid slot (3.6), `busy` is already set and the addition is redundant.

### 3.8 Fault isolation
- q's held ERROR, its cleanup and its configuration actions touch neither HS_p nor p's grant eligibility. The grant reads only `want_n`, `hsv` and `rr`.
- A fault of p leaves an offered row of p offered (3.4).

### 3.9 Reset and mode change
- Reset clears `hsv` of both partitions.
- A mode change requires nothing in flight (AM-22, `all_idle`). `all_idle` needs `sv = 0`, and a row in HS belongs to a valid slot (3.6), so HS is empty at every mode change with no new term.
- The obligation is recorded as a proof item ("`hsv[p]` implies `sv` of its slot").

## 4. Timing: FULL standalone single-job requirements retained; the exact SPLIT difference

**FULL and SPLIT with one active partition: cycle-identical to E2 / ENG-R, so M-2 is not weakened there.**
- Only one partition ever has a convertible row, so every conversion is granted immediately.
- The bypass offer appears in the same cycle as E2's offer, with the same content.
- If it is not accepted, it is captured. The captured offer is externally indistinguishable from E2's held offer: same valid, same content, the cells unchanged because the row is not released.
- Acceptance advances `dr`, `own` and `done` exactly as in E2.
- **Claimed obligation:** cycle equality with ENG-R of every output on every input sequence in which no cycle has a convertible row in both partitions. Section 6, X-6.

**The exact arbitration-related timing difference (architecture clarification requested, CL-1).** The difference arises only in a cycle in which both partitions have a final, non-squashed row and neither row is held. It has two parts:

| | ENG-R / E2 at the candidate parameters (NCB = 1, CARB = 1) | HS-A (N = 1) |
|---|---|---|
| **TD-1, both consumers ready** | `g = rr` with `rr <= g` on acceptance (CARB = 1): the grant **stays** with the partition last served while it keeps wanting. The other partition is bypassed for as long as the first one has final rows. With back-to-back jobs or products this is unbounded, which violates E4-104 | the grant alternates on every conversion with two candidates. The other partition's row is converted within one conversion |
| **TD-2, q's consumer not ready** | q's offer is combinational from the shared converter and the grant cannot move without an acceptance. p is blocked for as long as q's consumer is not ready, which violates E4-105 | q's row is captured into HS_q and the converter serves p. p's row is offered while q's stays held |

In both cases:
- each partition's stream has the same rows, content, tags, order and completion signals;
- **only the cycles at which rows of the two partitions are first offered differ.**

With CARB = 0, E2 alternates on acceptance, so TD-1 disappears when both consumers are ready every cycle and TD-2 remains.

**CL-1 (to the architecture owner).** E4-92 and E4-94 ask standalone single jobs to keep Stage 3 behaviour.
- Is that behaviour, in SPLIT with both partitions active, cycle identity with ENG-R, or per-partition stream equivalence (same rows, content, order and completion, cycles possibly different)?
- Cycle identity in SPLIT under contention is incompatible with E4-104 and E4-105 at the candidate arbitration. So the question is which clause yields.
- The PE proposal: cycle identity in FULL, and in SPLIT whenever no cycle has convertible rows in both partitions (X-6); per-partition stream equivalence otherwise (X-7). **M-2 is not weakened for SPLIT silently.** This remains open until CL-1 is answered.

## 5. Progress, in engine-enabled cycles, with nothing assumed of q's consumer

**Definitions:** SBD-1 to SBD-4 of aix-arch docs/155.
- **CL-2.** SBD-1 speaks of an engine-wide stall. E2's `stall[p]` is per partition, and E2's conversion and offer read no stall. **The PE reading:** conversion, offer and acceptance are not gated by `stall[p]`. Row finality (`scd`, `sel`) counts p's enabled cycles (`enp[p] = !stall[p] && !conflict[p]`), so a finality bound is in p's enabled cycles. Clarification is asked whether `stall[p]` counts as engine-wide (SBD-1) or as partition-local.

| bound | statement for HS-A | assumes |
|---|---|---|
| **grant-count** (E4-104) | while p has a convertible row in every cycle, at most N = 1 conversion of q precedes p's conversion | nothing about either consumer |
| **acceptance bound, eligible p** (E4-104, E4-107 (1)) | p's row that is offerable and eligible in every engine-enabled cycle is accepted within 2 engine-enabled cycles: at most one conversion of q, then p's bypass offer is accepted in the cycle of its conversion | p's consumer continuously ready (SBD-3), SBD-4. **Nothing about q's consumer** |
| **isolation** (E4-105) | q's consumer not ready for any length of time does not delay the bound above: HS_q holds q's row, q has no convertible row, and the grant goes to p | nothing about q |
| **finality** (precondition of offerability) | a row becomes final within `k + n − 1 + i` enabled cycles of p after its job's first term (E2 timing, the M8-L exact timing of docs/291) | `enp[p]` (p's stall and p's own row conflicts) |
| **fault cleanup** (E4-107 (2)) | older non-squashed rows of p ahead of the faulted slot: as normal output; the faulted slot drains without conversion | p's consumer continuously ready for those rows, SBD-4 |
| **abort cleanup** (E4-107 (3)) | independent of both consumers and of q: squashed rows drain without conversion; HS_p is cleared at the abort (M-8 rank lemma M8-A, not yet established on E2) | SBD-4 |
| **wall clock** (SBD-2) | none promised | — |

**Proof method.** A ranking function over engine-enabled cycles:
- p's convertible row together with `rr` gives at most 2 steps;
- the rank decreases in every engine-enabled cycle in which p is eligible.

It is stated with the other partition's inputs (`out_ready[q]`, `start`, `abort`, configuration) left free in every cycle. The ranking needs no fairness of q. "Eventually" claims are not used as assumptions.

## 6. Proof obligations of the release (each its own model; none discharged by another's evidence)

| # | obligation | kind |
|---|---|---|
| X-1 | contents: HS_p equals the conversion of its identity at capture and is unchanged until acceptance, abort of p or reset (3.1, 3.4) | IND, relational to the converter |
| X-2 | stability and withdrawal only by p's abort or reset (E4-106) | IND |
| X-3 | order and identity: each row accepted once, in output order; HS_p is row `dr[p]` of slot `dsl[p]` at the current generation (3.2, 3.3) | IND with ghosts |
| X-4 | grant ranking N = 1 and the acceptance bound with q free (section 5) | IND ranking |
| X-5 | abort priority and fault isolation (3.5, 3.8); `hsv[p]` implies `sv` of its slot (3.6, 3.9) | IND |
| X-6 | M-2 retained: cycle equality with ENG-R on every sequence in which no cycle has convertible rows in both partitions | relational product machine (as e2_pm1/e2_pm2m), with that condition as a named, checkable restriction of the compared inputs |
| X-7 | per-partition stream equivalence with ENG-R under contention: the same accepted rows, content, order and completion | two-copy relation with per-partition FIFO ghosts; **only if CL-1 answers "stream equivalence"** |
| X-8 | M-11 part B re-run with HS_p in P's state; the grant is no longer cut as an external schedule (it depends only on both partitions' `want_n`, `hsv` and `rr`) | the M-11 component split (docs/291) |
| X-9 | the lifecycle list, M-6 derivation (now at conversion), M-8 and M-5 lemmas re-run on E3 (section 7) | re-runs |

## 7. Evidence-transfer impact: HS-A against NCB-2

| item | HS-A (new RTL, E3) | NCB-2 (a parameter of E2: `NCB = 2`, RTL exists) |
|---|---|---|
| **design change** | output path, grant, `rr` update rule, HS registers, abort clear | none in RTL. A candidate-parameter change: the configuration hash changes, and the Stage 3 accepted candidate was NCB = 1 |
| **proofs reading only array, staging, slot or lifecycle state** (lifecycle list, s42_dr, M-5 head, M-5 slices, M-6 L0/L2, K group) | re-run on E3: the engine file changes. Statements unchanged because `row_fire` keeps its meaning (acceptance) | re-run at the NCB = 2 configuration. Statements unchanged |
| **proofs reading the offer** (m9_row, m9_snf, lt2_ref, M-6 derivation `sc_scale` / `m6_der`, M-7 relations) | restated: the offer comes from HS_p or the bypass. The derivation moves to the conversion cycle, plus X-1 | re-run. `out1_*` adds partition 1's bus, and the properties must name it |
| **M-2** (e2_pm1, e2_pm2m) | X-6 plus the CL-1 outcome. Not transferable as is in SPLIT under contention | holds without clarification **if** ENG-R at NCB = 2 is the base. That base is not the accepted Stage 3 candidate, so a decision is needed (CL-3) |
| **E4-106 stability** | by construction (X-2) | **an open data obligation:** the offer is combinational from the draining row's cells. It needs "a final undrained row does not change", which is M8-L on the term side and M-4 on the value side. Neither is established |
| **E4-104 / E4-105** | X-4 | trivial: no sharing |
| **M-11** | HS_p is P-owned, and the converter depends only on `want_n`, `hsv` and `rr` | converter isolation by construction. The out component still needs its own diagnosis (docs/298, M-11 traces) |
| **integration** | one result stream per partition, as today | a consumer of two concurrent result streams |
| **structural size** (not physical evidence) | 4,134 flip-flops at 64x64 (docs/293) | a second bank of 64 converters and a second 2,048-bit bus. **No synthesis has been run for either; neither number is physical evidence** |

**Reading.** HS-A changes the RTL and so forces re-runs, but its new obligations are local and by construction. NCB-2 keeps the RTL but moves the candidate, and leaves E4-106 data stability open on unestablished lemmas. The owner's preference for HS-A stands. CL-3 is recorded only so that the comparison is complete.

## 8. Proposed release content and budget (NOT requested here; for a later decision)

| item | proposal |
|---|---|
| RTL | E3 = E2 plus the section 2 output path. An isolated copy; E2 is kept immutable as ENG-R is |
| simulation | the Stage 4 directed sets re-run on E3; new directed tests for TD-1, TD-2, abort-in-offer-cycle, capture-then-abort and both-not-ready |
| formal | X-1 to X-8 at 4x4 and 16x16 first, then 64x64 where the earlier analogues completed; X-9 re-runs |
| order | X-2, X-5 and X-3, then X-4, then X-6, then X-8 and X-9. X-7 only after CL-1 |
| budgets | to be proposed with the release request, after CL-1 to CL-3 are answered |

## 9. Open clarifications

| # | to | question |
|---|---|---|
| CL-1 | architecture owner | standalone single-job compatibility in SPLIT under contention: cycle identity or per-partition stream equivalence (section 4) |
| CL-2 | architecture owner | whether E2's per-partition `stall[p]` is an engine-wide stall (SBD-1) or a partition-local hold for the bounds of E4-104 and E4-107 |
| CL-3 | PE owner | only if NCB-2 is reconsidered: which ENG-R configuration is the M-2 base |
