# 185. PE-2: revised Stage 3 entry-gate checklist and implementation-stage dependency matrix

> Status: **PLANNING DOCUMENT FOR THE JOINT CONTRACT REVIEW** (owner, docs/180 item 8). Documentation only; nothing was run. **Stage 3 is NOT authorized and nothing here starts it.** It revises docs/129 section 3 (entry gates) and section 2 (acceptance matrix) with everything decided or found since Gate C (docs/131 to docs/182), without editing docs/129. **Rule applied throughout (owner): no inherited obligation is waived, closed, narrowed or re-timed here, and no existing safety gate is satisfied by moving it to a later stage.** Where this document places an item at a stage, the placement is the one already confirmed (cited), or it is marked PROPOSED and is not earlier decisions' replacement. Staging, stage names and stage scopes are those of docs/129 as amended by docs/131 (docs/129 section 4); budgets are not proposed here (none is released, docs/180 item 4).

Status words: **MET** (evidence on record and accepted by the owner); **MET WITHIN SCOPE** (accepted with stated limits that carry forward); **NOT MET**; **OPEN** (an obligation with no closing evidence); **JOINT** (needs the architecture owner). "Stage 3" is docs/129's stage 3: product-wide reference support in an ISOLATED refined engine (reference registers, deficit multiplexers, launch check, `prod_err`; one job per product).

## 1. Stage 3 entry-gate checklist

### 1.1 Gates that must be MET before Stage 3 is entered

| # | gate | source of the gate | status today | what meets it | joint? |
|---|---|---|---|---|---|
| E-1 | **Approved numerical architecture** for the semantics Stage 3 implements | docs/129 section 3 (required for stages 3 to 6); docs/122 section 6 | **NOT MET.** B56/S24 is selected as the DESIGN DIRECTION (docs/180 item 5): "not normative adoption of Architecture B and not authorization for Stage 3 RTL implementation". Architecture A is normative; `aix-arch` records its gate G-2 NOT MET and G-6 OPEN at `b8954259` | normative adoption of B by the architecture decision, OR an explicit owner authorization of Stage 3 as isolated, reversible design work ahead of adoption (the form docs/124 item 1 allowed for Stage 2). The second does not make B normative | **JOINT** |
| E-2 | **Approved contract amendment** covering what Stage 3 implements | docs/129 section 3 ("approved stage-specific implementation and verification contract"); docs/180 item 6 | **NOT MET.** docs/183 is PROPOSED; it is the subject of the joint contract review this submission stops for | approval of docs/183 (as amended by the review), at least sections 0, 1, 2, 3, 6 and 9 and the not-frozen list | **JOINT** for sections 3, 7 and the class G clauses; PE-local for the rest |
| E-3 | **Defined reference CONSUMER contract; metadata assumptions explicit** | docs/129 section 3 | PROPOSED: docs/183 section 3 (PA-R1 to PA-R16), with references as HARNESS INPUTS in the isolated stages and no producer assumed to exist | approval with E-2. The representation (value range, vector length, axis) used by the Stage 3 harness is stated as a working assumption (arch:61, non-normative) and is not frozen | **JOINT** (J-2, J-3 of docs/183) |
| E-4 | **Existing-engine compatibility baseline (ENG-C1 inputs)** | docs/129 section 3; docs/131 | **MET WITHIN SCOPE.** Stage 1 simulation baseline accepted: 44 of 44 (docs/137). Stage 2 differential baseline accepted: 52 of 52 identical at W = 48 and W = 56 (docs/149). Stage 1 formal obligation and the W = 48 / W = 56 compositional equivalence: dispositions in docs/182. All engine-level proofs are conditional on IO-K and on the converter proof domain (docs/151) | the dispositions of docs/182 | no |
| E-5 | **Stage-specific implementation and verification contract with budgets, preregistered** | docs/129 section 3; docs/131 (each stage authorized and reviewed separately; no borrowing) | **NOT MET: not written, not authorized.** No budget exists: every earlier budget has expired (docs/180 item 4) | a Stage 3 preregistration (scope, instantiated-module list, environment assumptions, proof matrix, limits, acceptance criteria, stop conditions) approved by the owner with its own budget | no |
| E-6 | **Isolation demonstrated** | docs/129 section 4 (owner's rule: the instantiated-module list is necessary but not sufficient) | NOT MET for Stage 3 (to be written in E-5). Precedent: docs/132 section 2 | the Stage 3 contract shows that correctness of the stage does not depend on unresolved L1 ownership, external-service accounting, arbitration or descriptor-issuer guarantees, and documents every environmental assumption, in particular **a legal shape at `start` (IO-K) and valid-format references as harness assumptions, each named as an assumption and not as a discharged property** | no |
| E-7 | **The refined engine exists beside the unmodified one and is equivalent when tied off** | docs/129 stage 1 scope, moved by docs/131 "to the stage that first changes the engine" | **NOT MET; it is the FIRST deliverable of Stage 3, not a precondition that can be skipped.** Stage 2 changed only the parameter W of the pinned engine; no refined copy (ENG-R) exists | ENG-R created beside `mx_stream` (which stays unmodified and the default); with every refinement input tied off it is cycle- and bit-identical to `mx_stream` on the Stage 1 suites at 8 x 8, 16 x 16, 64 x 64, and the control equivalence at reduced size is established or the first differing signal named. **PROPOSED ordering inside Stage 3: this precedes any reference logic** | no |
| E-8 | **Verification infrastructure ready** | docs/129 section 0; docs/101 section 1 | **MET WITHIN SCOPE:** immutable snapshots, manifests, stage ledgers, activation and property-count audits, nonvacuity and canary conventions exist and were used in Stages 1 and 2 (`tools/vinfra.py`; docs/132 to docs/176). The obligation graph "written before lemmas" (docs/94 item 10) is due again for any compositional proof of Stage 3 | the Stage 3 preregistration uses the same infrastructure | no |
| E-9 | **Software reference for the stage's checker** | docs/129 stage 3 deliverables; docs/175 item 6 | **MET WITHIN SCOPE:** the versioned model pe2-n2.0 is the model for applicable PE numerical verification; its agreement with `aix-arch` reference 2.0 is the CLOSED software-agreement component of AE-14, AE-14 overall PARTIAL (docs/182). Limitations carried into Stage 3 as tests to be run there: section 3, rows AE-14-R1 | Stage 3's acceptance includes the residual directed cases that apply to it (a wrong-length reference vector; the ABORTED report where Stage 3 has such an outcome) | no |
| E-10 | **Docker and CI "at their established milestones"** | docs/129 section 0; docs/101 section 1 | Docker: the PE-1.5 regression PASSED on the third invocation in a repaired image (docs/144); all three authorized invocations are used. CI: **NO RESULT — ACCOUNT BILLING REFUSAL.** Its milestone ("before unconditional PE-1.5 verification closure") is not Stage 3's entry; a stage's local results are labelled NO CI RESULT until a run exists | billing restored and the owner's release of a named workflow and revision (docs/186). Not waived: it remains a condition of unconditional closure | no |

### 1.2 Open obligations that are NOT Stage 3 entry gates under the confirmed staging, and why that is not a waiver

For each, the confirmed deadline is repeated; Stage 3 may not consume it, and the Stage 3 contract (E-6) must show it does not depend on it.

| obligation | confirmed deadline (unchanged) | why Stage 3 does not reach it | what Stage 3 must not do |
|---|---|---|---|
| OB-2, OB-3 (L1 write and read safety; independent composition review pending) | before PE-2 integrated RTL implementation = entry of Stage 7 | an isolated engine stage instantiates nothing of `rtl/l1` or `rtl/sys` | instantiate, model or rely on L1 ownership |
| OB-8 (word-account alignment; end-to-end progress; NOT ESTABLISHED) | entry gate of Stage 7 (owner, docs/131) | no L1, no external side, no issuer in Stage 3 | claim any progress property beyond the engine's own |
| C1, C2, C3 (DMA-OUT order, A3, composed safety) | established relative to explicit issuer assumptions before Stage 7; the issuer guarantees proved as Stage 7 acceptance | no descriptor issuer, no DMA-OUT | - |
| AC-70 (arbitration bound; amendment not applied) | before the scheduler and arbitration contract is finalized (Stage 7 contract) | no L1 arbitration in the engine | cite a lane bound |
| IO-K implementation and verification (IOK-9) | "before any integrated implementation that issues `start` (stage 3 on; Stage 7 at the latest)" (docs/101 section 11) | in Stage 3 `start` is issued by a HARNESS, which is not an implementation of admission. **This reading is PROPOSED and is put to the owner explicitly:** the stricter reading (a checked admission stub already in Stage 3) is the alternative | call any engine property unconditional; every Stage 3 proof states `k` legality as an assumption. The engine-side `ksum` check is Stage 4; admission is Stage 7 |
| IO-G, IO-S (generation is not identity; shared-operand consistency) | before Stage 7 integration; producer contract before integrated Architecture B implementation | references are harness inputs; no region, generation or second consumer exists in Stage 3 | bind a reference to anything by a generation value |
| producer contract; external-service contract | before integrated Architecture B implementation; before dependent integrated implementation | none exists or is needed in isolation | assume a producer exists |
| AE-1 (full-range W = 56 converter against an independent specification) | Stage 5, separate plan and budget (owner) | Stage 3 is one job per product: accumulator values stay in the sign-extended 48-bit domain | exercise or claim the converter beyond the proved domain; a multi-block product is Stage 4 and 5 |
| T-1 target-technology feasibility; AC-76; AC-75 | before the PE-2 physical feasibility review | Stage 3 adds the reference multiplexers and the launch check on the feed path, which is exactly where AC-76's attribution is missing (docs/114 section 8). The attribution of the feed path is a Stage 3 deliverable in docs/129's matrix | make any timing or area claim; no synthesis is authorized today |
| AR-1 region mapping; ownership alternative (docs/184) | architecture review; Stage 7 and 8 contracts | no L1 in Stage 3 | - |
| AC-73, AC-57, AC-79, AC-80, C5, C6, C7, top-level check | as docs/101 sections 1 and 3 (unchanged; several UNCONFIRMED) | not engine-isolated matters, or regression-framework matters | - |

### 1.3 What Stage 3 itself must accept (so that no gate is pushed past it)

| at Stage 3 acceptance | source |
|---|---|
| ENG-C1 / ENG-V1 for ENG-R tied off (E-7) and re-checked with references = block maxima: bit for bit the Stage 2 result | docs/129 stage 3; docs/183 PA-P6 |
| ENG-V5: no element above its reference reaches a cell; no saturated or wrapped deficit for an accepted block (AE-2) | docs/183 PA-R4, PA-R5 |
| ENG-V6: references stable while a product is live | docs/183 PA-R2 |
| invalid-format, missing and underestimated references: the defined outcomes, no result (the part of AE-3 / NUM-V a one-job product has) | docs/183 PA-R6, PA-R7, PA-R9, PA-R10 |
| a reference t bits high gives the software reference's result (pe2-n2.0) | docs/129 stage 3 |
| the residual AE-14 directed cases that apply (wrong-length reference vector) | docs/182; docs/178 |
| feed-path structural attribution reported as an input to AC-76, with no pass threshold | docs/129 section 2 |

## 2. Implementation-stage dependency matrix

Columns are docs/129's stages. **E** = must be resolved before the stage is ENTERED; **A** = acceptance criterion OF the stage; **r** = regressed at the stage; **(a)** = holds only as a named assumption in the stage's harness; blank = not involved. A row's E is never later than its confirmed deadline.

### 2.1 Decisions and contracts

| item | 3 refs | 4 lifecycle | 5 multi-block numerics | 6 partitions | 7 sequencer, contexts | 8 integrated PE | 9 validation | joint? |
|---|---|---|---|---|---|---|---|---|
| numerical architecture approved (or explicit isolated authorization) | E | E | E | E | E (normative adoption) | E | E | JOINT |
| contract amendment docs/183 sections 1 to 3, 6, 9 | E | E | E | E | E | E | E | partly |
| docs/183 sections 4, 5, 7 (contexts, admission, authorization) | | | | | E | E | E | JOINT (section 7) |
| docs/183 section 8 (partitions) | | E (one partition) | | E | E | E | E | no |
| reference CONSUMER contract | E | E | E | E | E | E | E | JOINT |
| metadata PRODUCER contract | (a) harness inputs | (a) | E for the result to count beyond a component exercise (docs/129) | (a) | **E** (before integrated B) | E | E | JOINT |
| identity mechanism; IO-G | | | | | **E** | E | r | JOINT |
| IO-S shared-operand consistency | | | | A (PE side: PA-R16) | **E** (issuer guarantee) | | r | JOINT |
| slack policy (CF-1), outcome vocabulary (CF-2, CF-3), slack report (CF-4) | (a) placeholder | E for the report format | E | | E | | r | JOINT |
| CF-8 fallback, CF-9 combination above the product, AE-15 zero sign | | | E for the cases it defines | | E | | r | JOINT |
| external-service contract (PE2-IF-EXT) | | | | | | **E** | r | JOINT |
| AUTH contract (docs/128 section 4 + docs/183 section 7); manager port; several commands per entry | | | | | E (the sequencer names regions) | **E** | r | JOINT |
| memory ownership alternative; AR-1 | | | | | E for the residency the sequencer assumes | E | r | JOINT |
| stage contract, preregistration and budget | E | E | E | E | E | E | E | no |
| obligation graph before lemmas (docs/94 item 10) | E if compositional | E if compositional | | **E** | **E** | **E** | | no |

### 2.2 Inherited PE-1.5 obligations (docs/101 sections 1 to 9; deadlines unchanged)

| obligation | status | 3 | 4 | 5 | 6 | 7 | 8 | 9 | deadline as confirmed or proposed |
|---|---|---|---|---|---|---|---|---|---|
| OB-2 | ESTABLISHED-COMPOSED, QUALIFIED; review pending | | | | | **E** | r | r | CONFIRMED: before integrated RTL implementation |
| OB-3 | COMPOSITIONAL PROOF PROPOSED, MANUAL REVIEW PENDING | | | | | **E** | r | r | CONFIRMED: the same |
| OB-8 | NOT ESTABLISHED | | | | | **E** | r | r | CONFIRMED: entry gate of Stage 7 |
| C1, C2, C3 | open, bounded evidence | | | | | **E** (relative to S-G1, S-G3, S-G4, S-G5); issuer side **A** | r | r | CONFIRMED: before integrated RTL implementation |
| AC-70 | PARTIALLY SATISFIED; amendment not applied | | | | | **E** (before the Stage 7 contract is finalized) | r | r | CONFIRMED |
| AC-73 | PARTIALLY SATISFIED | r at 8 x 8, 16 x 16 | r | r | r | r | r | A (reduced-scale residency workloads) | CONFIRMED: during establishment of the scalable regression framework |
| AC-76 | PARTIALLY SATISFIED | feed-path attribution reported | | | | | | top attribution | CONFIRMED: before the PE-2 physical feasibility review |
| AC-75 | PARTIALLY SATISFIED; aligned with AC-76 under the accepted condition | | | | | | | | with AC-76; a registered memory-interface boundary is a design change with C5, C6, OB-3 due before adoption |
| AC-38, AC-81 (CI) | NO RESULT — ACCOUNT BILLING REFUSAL | stage results labelled NO CI RESULT | the same | the same | the same | the same | the same | the same | CONFIRMED: before unconditional PE-1.5 verification closure |
| Docker validation | PASSED once in a repaired image (docs/144); no invocation left | | | | | | | | CONFIRMED milestone met for the first formal PE-2 RTL regression; a further run needs authorization |
| verification infrastructure | in use (E-8) | E | E | E | E | E | E | E | CONFIRMED |
| AC-57 | PARTIALLY SATISFIED | | | | | E for what the sequencer takes over from the planner (PROPOSED) | | | UNCONFIRMED |
| AC-79 | PARTIALLY SATISFIED | PROPOSED: within the first formal PE-2 RTL regression | | | | | | | UNCONFIRMED |
| AC-80 | not decided | | | | | | | | UNCONFIRMED: before unconditional PE-1.5 closure |
| C5 (read latency 4) | open | | | | | | E only if latency 4 is selected | | UNCONFIRMED |
| C6 (parameter sensitivity) | not done | | | | | E for the L1 proofs Stage 7 leans on (PROPOSED) | | | UNCONFIRMED |
| C7 (partial words in composition) | open | | | | | | E for composed DMA-OUT with partial words (PROPOSED) | | UNCONFIRMED |
| top-level wiring check | none | | | | | | A for `pe2_top` | r | superseded by the PE-2 top's plan |
| six PE-1.5 timeout records; Stage 1 and Stage 2 timeout and NOT ESTABLISHED records | preserved; never rerun | | | | | | | | records, not obligations |

### 2.3 PE-2 obligations

| obligation | status | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|
| S1-F Stage 1 formal obligation | docs/182 | (input to E-4) | | | | | | r |
| AE-4 single-job compatibility (W = 48 / W = 56) | docs/182: conditional compositional equivalence; monolithic whole-engine miters TIMEOUT (preserved) | A for ENG-R (E-7) | r | | r | | | r |
| ENG-C1 / ENG-V1 | open for ENG-R (no ENG-R exists) | **A** | r | | r | | | r |
| ENG-V2 no overflow; AE-5 | one-cell capacity accepted under AM-1; product level open | | **A** (with `ksum`) | | | | | r |
| ENG-V5, ENG-V6; AE-2 | NOT STARTED | **A** | r | r | | | | r |
| AE-3 = NUM-V no visibility before every invalidating check | NOT STARTED | A (one-job part) | **A** | cases | | completion outcomes | | **A** end to end |
| ENG-V3, ENG-V7, ENG-V8 lifecycle | NOT STARTED | | **A** | | | | | r |
| ENG-V4 partition, order and stall invariance | NOT STARTED | | | **A** | | | | r |
| AE-1 full-range W = 56 converter (docs/183 PA-V1 to PA-V6) | OPEN, NOT STARTED | (a) domain not exceeded | (a) | **A, separate plan and budget** | | | | r |
| ENG-V9; RES-1 to RES-9; AE-13; partition-local flush (new engine requirement) | NOT STARTED | | A (one partition's flush) | | **A** | r | r | r |
| IO-K (IOK-1 to IOK-9) | OPEN: implementation and verification | (a) harness, named | A for the engine's `ksum` barrier; (a) for `k <= KMAX` | (a) | (a) | **A** (admission: IOK-9 a to d). Until then every engine proof is conditional | r | r |
| AE-12 metadata consumer: identity, generation, lifetime | NOT STARTED | A (lifetime in the engine: PA-R2, PA-R14) | | | | **A** (identity at acceptance, PA-R12) | | r |
| S-G1 to S-G9; X-1 to X-6, X-10 | PROPOSED statements | | | | | **A** | r | r |
| docs/183 PA-C1 to PA-C5 (contexts; identity under reuse) | PROPOSED | | | | | **A** | r | r |
| docs/183 PA-A1 to PA-A6, PA-O1 to PA-O9 (admission, outcomes, retirement) | PROPOSED | A (engine-visible outcomes of one job) | A (abort, reset) | | A (partition-local) | **A** | A (system side) | r |
| AUTH-1 to AUTH-8; docs/183 PA-U1 to PA-U10; X-7 to X-9; Q-4; EXT-P | PROPOSED | | | | | A for what the sequencer issues into the harness-driven L1 (PROPOSED: AUTH-1, AUTH-2, AUTH-3) | **A** | r |
| AE-14 overall PARTIAL: AE-14-R1 wrong-length reference vector; ABORTED report | not exercised | **A** (wrong-length vector, against pe2-n2.0) | **A** (ABORTED: a block offered after an invalidation, or an issuer abort) | | | | | r |
| AE-14-R2 pe2-n2.0 on the 86 R1 configurations not recomputed (agreement there is BY CONSTRUCTION, not executed) | open limitation | | | A if real-tensor products are part of the Stage 5 suite (needs its own authorization) | | | | |
| AE-14-R3 to R5 (other windows, limits or slack policies; long K; shard reduction) | open, separate | | | A for long K within the stage's K range | | | | |
| AE-14-R6 RTL against the reference | = AE-1, ENG-V4 | | | **A** | | | | r |
| AE-6 / T-1; W = 64 / S = 32 reserve | proxy-level feasibility supported; target technology OPEN; reserve not implemented | | | | | | | physical review |
| AE-7, AE-8 (real-tensor metrics), AE-9, AE-10, AE-11 (unsupported coverage) | open with the architecture review | | | informs the suite | | | | JOINT |
| residency progress; ordered-reduction progress; stale-reference prevention | OPEN | | | | | **E** with OB-8 and IO-G | | |
| cycle-model re-validation on the new mechanisms | not started | | | | | | | **A** or failure stated |

## 3. What must be resolved jointly with the architecture owner, by the stage that first needs it

| needed before | joint item (docs/183 section 11) |
|---|---|
| **Stage 3 entry** | J-1 (adoption of B, or explicit isolated authorization); J-2 as a WORKING representation for the harness; approval of the class V clauses of docs/183 sections 1 to 3, 6, 9 |
| Stage 4 entry | J-4 slack report format (the engine reports slack at finalization); J-5 outcome classes for product fault and abort (encodings still open) |
| Stage 5 entry | J-7 (zero sign and combination above the product for the cases the suite defines); the producer contract if results are to count beyond a component exercise; the AE-1 plan |
| Stage 6 entry | J-6 (shared-B reference consistency) |
| **Stage 7 entry** | J-1 as NORMATIVE adoption; J-2, J-3 (identity mechanism; IO-G), J-5, J-8 (ownership alternative, manager port, several commands per entry, AR-1), J-10 (issuer guarantees with owners), the producer contract; plus the PE-side gates OB-2, OB-3, OB-8, C1 to C3, AC-70 |
| Stage 8 entry | external-service contract; AUTH contract approved; J-9 (capacity and rate profiles for what is validated); J-11 if a reduction endpoint is in scope |
| physical feasibility review | T-1 target technology, AC-76, AC-75 (PE-local evidence; the acceptance of the risk is joint: arch G-2, G-3) |

## 4. Checks against the owner's rule

| check | result |
|---|---|
| every obligation of docs/101 sections 1 to 13 appears in section 1.2 or section 2 | yes: OB-2, OB-3, OB-8, AC-70, AC-73, AC-76, AC-38 / AC-81, Docker, infrastructure, AC-57, AC-75, AC-79, AC-80, C1 to C3, C5, C6, C7, top level; ENG, S-G, X, Q-4, AUTH, RES, NUM-V; AE-1 to AE-15; CF-1 to CF-11 (through docs/183 section 12 and the joint rows); IO-G, IO-S, IO-K; AR-1; S1-F; AE-14 residuals; T-1 |
| no confirmed deadline is later here than in docs/101 and docs/129 section 4 | yes: Stage 7 entry for OB-2, OB-3, OB-8, C1 to C3, AC-70 (contract), IO-G, the producer contract (integrated B); Stage 5 for AE-1; physical review for AC-76 |
| nothing is marked MET that the owner has not accepted | E-4, E-8, E-9 are MET WITHIN SCOPE with their limits; every other entry gate is NOT MET |
| placements that are this document's proposals, not confirmed decisions | E-7's ordering inside Stage 3; IO-K as a named harness assumption in Stages 3 to 6 (the stricter alternative is stated); the E entries of AC-57, C6, C7; AUTH-1 to AUTH-3 as partial acceptance at Stage 7; AE-14 residuals at Stages 3 and 4 |

**Summary of readiness: Stage 3 cannot be entered today.** Four entry gates are NOT MET (E-1, E-2 with E-3, E-5 with E-6, and E-7 as the stage's first deliverable). Two of them (E-1, E-2 / E-3) need the architecture owner.

> **Dated pointer, 2026-12-17 (appended; nothing above is changed).** Section 1 and the closing summary are replaced by docs/192: the tied-off refined engine (E-7) is a first DELIVERABLE of Stage 3, not an entry gate (listing it as a gate was circular); the IO-K reading for isolated stages is decided by the owner (docs/187 item 7). Section 2 stands with the amendments listed in docs/192 section 4.
