# 129. PE-2 P5: staged implementation plan, acceptance matrix, verification plan and budgets, entry gates

> Status: PLAN FOR GATE C. **No stage is authorized; nothing in this plan has been started; every budget is a PROPOSAL for a future authorization and
> none is drawn from Gate A or P4.1.** Architecture B is the conditional design assumption (docs/125). Contract: docs/128. Stages 1 to 6 are ISOLATED
> ENGINE refinement (the engine with its feeder and a test harness; no L1, no external service, no descriptor issuer); stages 7 to 9 are INTEGRATED.

## 0. Prerequisite: verification-infrastructure readiness (before the first proof or regression campaign of any stage)

| item (docs/94) | needed before |
|---|---|
| immutable source snapshots and exact manifests for every campaign; a stage ledger written before each run (practised by procedure in P3 and P4.1; to be tooling) | stage 1 |
| a proof-obligation register that binds every check to its RTL defines and detects vacuous records (the five vacuous f.2 records are the precedent) | the first formal campaign (stage 1) |
| per-check wall-clock limits fixed in advance; a timed-out check is never rerun; timeouts are results | the first formal campaign |
| an obligation graph written BEFORE lemmas for every compositional proof (docs/94 item 10) | stage 6 (partition isolation), stage 8 |
| regression of the existing suites as a gate (PE-1.4 / PE-1.5 suites; the 84 P3 records as references) | stage 1 |
| Docker image and CI (AC-38 / AC-81: still NO CI RESULT) | at their established milestones; a stage's local results are labelled NO CI RESULT until then |

## 1. The stages

**Stage 1: existing-engine compatibility baseline** (isolated)

| | |
|---|---|
| exact scope | a new engine module ENG-R beside `mx_stream` (which is not modified), functionally `mx_stream` with every refinement input tied off (`kpos` = SINGLE, no references) and W = 48; its harness; the equivalence set-up |
| source dependencies | `rtl/matrix/mx_stream.v`, `mx_cell.v`, `win2f32.v`, `mx_feed.v` at the pin; existing engine test benches and suites |
| entry gates | section 3, column "isolated", rows marked 1; stage-specific contract approved |
| deliverables | ENG-R (tied off); equivalence harness; the regression list with expected hashes |
| acceptance criteria | ENG-C1: cycle- and bit-identical outputs to `mx_stream` on every existing engine suite at 8 x 8, 16 x 16, 64 x 64; formal equivalence of the control at a reduced size, or the first differing signal named |
| verification methodology | simulation regression against recorded results; sequential equivalence check at reduced size (R = C = 4, KMAX = 8) |
| required evidence | per-suite identity table; equivalence result with its bound or induction class; NO CI RESULT label until CI exists |
| proposed budgets | simulation 64 runs; formal 8 solver-hours; synthesis 0 |
| stop and review | any difference in a single job: stop, report (it would falsify the compatibility premise) |
| rollback, compatibility | none needed: `mx_stream` untouched and remains the default |

**Stage 2: accumulator datapath refinement** (isolated; a COMPUTE-DATAPATH change of every cell)

| | |
|---|---|
| exact scope | W 48 to 56 in ENG-R's cells, accumulator read-out and converter; nothing else; S = 24 |
| source dependencies | stage 1 |
| entry gates | stage 1 accepted; numerical architecture approved OR this stage explicitly authorized as the physical-feasibility investigation the owner allows ahead of it (docs/124 item 1) |
| deliverables | widened ENG-R; the no-overflow invariant; a synthesis comparison W = 48 against 56 (cell, array at reduced size and at 64 x 64 if the flow allows), with the path attribution AC-76 asks for on the widened path |
| acceptance criteria | ENG-V1 at W = 56 (single jobs identical to stage 1); ENG-V2 (|acc| <= terms x 65,025 x 2^24) inductive per cell; synthesis numbers REPORTED (no pass threshold is proposed for area or timing: they are inputs to the feasibility review) |
| verification methodology | the stage 1 regression; an inductive per-cell invariant; synthesis with the existing flow |
| required evidence | identity table; the invariant; area, register count and longest-path reports for both widths, same flow, same constraints |
| proposed budgets | simulation 64 runs; formal 4 solver-hours; synthesis 12 runs |
| stop and review | a single-job difference; or a longest path through the widened adder that the flow cannot close at the existing constraint: stop for the physical-feasibility review |
| rollback, compatibility | W is a parameter: 48 restores stage 1 exactly |

**Stage 3: product-wide reference support** (isolated)

| | |
|---|---|
| exact scope | reference registers, deficit multiplexers (D3), launch check (D5), `prod_err`; still one job per product (references on a SINGLE job) |
| source dependencies | stage 2; docs/125 section 4 |
| entry gates | numerical architecture approved; reference CONSUMER contract defined (docs/125 section 4, docs/126 part II); metadata assumptions explicit (references are an INPUT of the harness) |
| deliverables | ENG-R with references; the extended software reference (`pe2-n1`) as the checker |
| acceptance criteria | references = block maxima reproduce stage 2 bit for bit; a reference t bits high gives the software reference's result; an underestimate is never launched (ENG-V5); references stable while live (ENG-V6) |
| verification methodology | directed and random simulation against `pe2-n1`; ENG-V5 inductive at reduced size |
| required evidence | comparison tables; proof records |
| proposed budgets | simulation 96 runs; formal 8 solver-hours; synthesis 4 runs (the feed path with the multiplexers) |
| stop and review | any mismatch with the software reference: stop; the reference is re-examined before the RTL |
| rollback, compatibility | no references on a job = stage 2 behaviour |

**Stage 4: persistent accumulation lifecycle** (isolated)

| | |
|---|---|
| exact scope | `kpos`, suppressed `first`, ownership across blocks, no drain for non-final blocks, `blk_done`, FINAL, running K and its limit, `prod_abort` with flush (one partition), mode lock |
| source dependencies | stage 3; docs/114 D1, D2, D4, D6, D10, D11 |
| entry gates | as stage 3 |
| deliverables | ENG-R with the product state machine (FULL and one partition) |
| acceptance criteria | ENG-V3 (rows of a live product written only by its blocks; released once), ENG-V7 (one drain per product; one `blk_done` per non-final block), ENG-V8 (abort and reset leave nothing), `ksum` limit enforced |
| verification methodology | inductive invariants at reduced size extending the existing ownership argument; simulation of lifecycles incl. waits, stalls, aborts at every state |
| required evidence | proof records with their size and class; lifecycle coverage table |
| proposed budgets | simulation 96 runs; formal 16 solver-hours; synthesis 0 |
| stop and review | an invariant that is not inductive after the planned strengthening: stop with the counterexample class named |
| rollback, compatibility | `kpos` = SINGLE everywhere = stage 3 |

**Stage 5: multi-K-block numerical verification** (isolated)

| | |
|---|---|
| exact scope | no new RTL: products of 2 to 256 blocks on ENG-R against the software reference |
| source dependencies | stage 4; `pe2-n1` and its fidelity checks; the P4.1 distributions; real tensors only if docs/127 has been approved and executed |
| entry gates | as stage 3; AND, for the result to count beyond a component exercise, the metadata-producer contract specified at the architecture level |
| deliverables | the numerical regression suite; ENG-V4 evidence |
| acceptance criteria | bit equality with `pe2-n1` on every element for every partition, block order and stall pattern tried, at 8 x 8 and 16 x 16 for K up to 32768 and at 64 x 64 for K up to at least 4096; special values, underflow, invalid-reference cases as docs/120 N7 |
| verification methodology | simulation; stall invariance additionally formal at reduced size |
| required evidence | per-configuration equality counts; the list of what was NOT run at 64 x 64 and why |
| proposed budgets | simulation 192 runs; formal 8 solver-hours; synthesis 0 |
| stop and review | one differing bit: stop |
| rollback, compatibility | n/a |

**Stage 6: partition isolation and lifecycle verification** (isolated)

| | |
|---|---|
| exact scope | SPLIT: a product record, references (incl. per-partition column references) and flush per partition; shared-B halves; the converter bank shared at finalization |
| source dependencies | stage 4; docs/128 section 3 (RES-1 .. RES-9) |
| entry gates | as stage 3; obligation graph for the isolation argument written and reviewed |
| deliverables | ENG-R complete; the isolation proof or its bounded class |
| acceptance criteria | ENG-V9 and RES-2, RES-3, RES-6: no action in one partition (jobs, products, abort, errors) changes an accumulator, reference, ownership bit or output row of the other; shared-B halves both complete; mode changes only when idle (RES-7) |
| verification methodology | non-interference formulated as a two-run (miter) property at reduced size; simulation of cross-partition abort at every state |
| required evidence | proof records; the list of shared signals with their disposition |
| proposed budgets | simulation 96 runs; formal 16 solver-hours; synthesis 2 runs |
| stop and review | a shared state element that breaks independence: stop; fall back to `one_product_per_pe` is then the proposal |
| rollback, compatibility | `one_product_per_pe` = stage 4 behaviour in SPLIT |

**Stage 7: tile sequencer and operand-context manager** (INTEGRATED: first stage that issues descriptors)

| | |
|---|---|
| exact scope | CQ, SEQ, PT, OCM, TI against the engine, L0 and the DMA engines; the L1 and the external side still driven by the existing harness models |
| source dependencies | stage 6; docs/112, 115, 128 |
| entry gates | section 3, "integrated" column: OB-2 / OB-3 independent composition review done (the first integrated RTL contains the L1 behind the DMA engines); C1 to C3 established for the read-out engine and its guard RELATIVE TO the stated issuer guarantees S-G1, S-G3, S-G4, S-G5 (the confirmed deadline: before integrated RTL implementation); AC-70 resolved before the sequencer contract is finalized; implementation contract approved |
| deliverables | the control modules; S-G1 to S-G9 and X-1 to X-6, X-10 as assertions and as proof obligations |
| acceptance criteria | every existing workload replayed through commands gives the recorded results; exactly-one completion; S-G and X properties hold in simulation and are inductive at reduced size or bounded with the class named; in particular S-G1, S-G3, S-G4, S-G5, which C1 to C3 were established relative to, are proved of the sequencer (closing the assume-guarantee pair) or the open side is named |
| verification methodology | simulation against the recorded PE-1.5 / P3 runs; inductive invariants over the tables; assume-guarantee with the DMA-OUT guard |
| required evidence | identity tables; proof records; the C1 to C3 disposition |
| proposed budgets | simulation 160 runs; formal 32 solver-hours; synthesis 0 |
| stop and review | a recorded workload that cannot be reproduced; or C1 to C3 not strengthened beyond bounded: stop for review before stage 8 |
| rollback, compatibility | the harness-driven subsystem remains runnable unchanged |

**Stage 8: integrated PE and external-service interfaces** (INTEGRATED)

| | |
|---|---|
| exact scope | SOI, the L1 subsystem and the system port with the stand-in agent under the PE's own issuer; AUTH-1 .. 8; profiles; `pe2_top` |
| source dependencies | stage 7; PE-1.5 L1 at the pin; `rtl/sys/sys_agent.v` |
| entry gates | OB-8 established (the system side now runs under the PE's own issuer; until stage 8 it is driven as in PE-1.5), or its gate explicitly re-decided by the owner; PE2-IF-EXT approved; AUTH contract approved; obligation graph for the top-level composition reviewed |
| deliverables | `pe2_top`; AUTH and X-7 to X-9 obligations; the three profiles as configurations |
| acceptance criteria | the P3 runs reproduced through the top; AUTH-1 .. 8 and Q-4 hold (inductive at reduced size or the class named); abort / flush / reset accounting (X-10) |
| verification methodology | simulation; formal at reduced size; the stand-in agent's existing proofs reused only for the stand-in |
| required evidence | as stage 7, plus the status of OB-8 unchanged or changed by its own evidence |
| proposed budgets | simulation 160 runs; formal 40 solver-hours; synthesis 0 |
| stop and review | any ownership or authorization violation in simulation; any reliance on Q-5 that is not established |
| rollback, compatibility | stage 7 configuration |

**Stage 9: integrated correctness and performance validation** (INTEGRATED)

| | |
|---|---|
| exact scope | no new RTL: the acceptance campaign of the integrated PE, incl. long products, SPLIT residency, the profiles, reduced scales; re-validation of the cycle model on the NEW mechanisms; synthesis of the top |
| source dependencies | stage 8; the P3 method (development / independent holdout, per scale, no pooling) |
| entry gates | all integrated gates; a preregistered acceptance matrix |
| deliverables | acceptance report; model re-validation; path attribution (AC-76) of the integrated top |
| acceptance criteria | every functional requirement of docs/128 exercised; content checks on every run; the cycle model within the P3 thresholds on an independent holdout that includes resident products, or its failure stated; no physical claim beyond what the synthesis reports |
| verification methodology | preregistered simulation campaign; synthesis with the existing flow |
| required evidence | per-scale tables; the list of requirements with their evidence class |
| proposed budgets | simulation 256 runs; formal 16 solver-hours (regression of all proofs at the final revision); synthesis 16 runs |
| stop and review | Gate D (to be defined): before any statement of PE-2 closure |
| rollback, compatibility | n/a |

Total proposed (for information; each stage is authorized separately): simulation 1,184 runs; formal 148 solver-hours; synthesis 34 runs.

## 2. Stage-specific acceptance matrix

| requirement set | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|
| ENG-C1 / ENG-V1 single-job compatibility | ACCEPT | re-check at W 56 | re-check | re-check | | re-check | | | regress |
| ENG-V2 no overflow | | ACCEPT | | with `ksum` | | | | | regress |
| ENG-V5, V6 references | | | ACCEPT | | | | | | regress |
| ENG-V3, V7, V8 lifecycle | | | | ACCEPT | | | | | regress |
| ENG-V4 numerical equality, invariance | | | | | ACCEPT | | | | regress |
| ENG-V9, RES-1 .. 9 partition isolation | | | | | | ACCEPT | | | regress |
| NUM (docs/125): invalid product never completes | | | launch check | abort path | cases | | completion codes | | ACCEPT end to end |
| S-G1 .. 9, X-1 .. 6, X-10; C1 .. C3 | | | | | | | ACCEPT | | regress |
| AUTH-1 .. 8, X-7 .. 9, Q-4, EXT-P | | | | | | | | ACCEPT | regress |
| OB-2, OB-3, OB-8, AC-70 | | | | | | | OB-2, OB-3, AC-70 before | OB-8 before | status reported |
| physical: AC-76 attribution | | cell, array | feed path | | | | | | top |
| cycle-model re-validation on new mechanisms | | | | | | | | | ACCEPT or failure stated |

## 3. Entry gates, exactly

| gate | ISOLATED engine stages 1 to 6 | INTEGRATED stages 7 to 9 |
|---|---|---|
| approved numerical architecture (docs/126) | required for 3, 4, 5, 6. Stages 1 and 2 do not implement B's semantics; stage 2 may alternatively be authorized as the physical-feasibility investigation | required |
| defined reference CONSUMER contract (docs/125 section 4) | required for 3 to 6 | required |
| explicit metadata assumptions | required for 3 to 6: references are harness inputs; no producer is assumed to exist | replaced by the architecture-level PRODUCER contract: required |
| existing-engine compatibility requirements (ENG-C1) | required for all; stage 1 establishes them | inherited |
| approved stage-specific implementation and verification contract with budgets | required per stage | required per stage |
| verification infrastructure and regression prerequisites (section 0) | the applicable items per stage | all |
| Docker and CI | at their established milestones | at their established milestones |
| OB-2, OB-3 (L1 composition review) | NOT a gate: stages 1 to 6 contain no L1, no port, no ownership logic. Demonstration: their source dependencies are `rtl/matrix/*` only; the stage contract must list the instantiated modules, and a stage that instantiates anything of `rtl/l1` or `rtl/sys` is not isolated | **gate of stage 7** (the first integrated RTL; the confirmed deadline "before integrated RTL implementation") |
| OB-8 (word-account alignment, progress) | NOT a gate, same demonstration | **gate of stage 8** (PROPOSED placement, for the owner's decision: stage 7 keeps the system side driven exactly as in PE-1.5, so the agent / L1 alignment first matters under the PE's own issuer in stage 8; the stricter reading, a gate of stage 7, is the alternative) |
| C1 to C3 (DMA-OUT ordering) | NOT a gate: no descriptor issuer and no DMA-OUT in stages 1 to 6 | **gate of stage 7** (the first issuer): established relative to the issuer guarantees before it; the guarantees themselves are stage 7's acceptance |
| AC-70 (arbitration contract) | NOT a gate: no L1 arbitration in the engine | **before the sequencer contract of stage 7 is finalized** |
| approved PE2-IF-EXT; AUTH contract | not applicable | gate of stage 8 |
| AC-75 (conditional), AC-76 | AC-76's attribution is a DELIVERABLE of stage 2 for the widened path | before the PE-2 physical feasibility review; AC-75's condition unchanged |
| AC-57, AC-73, AC-79, AC-80, C5, C6, C7, top-level check | unchanged dispositions | unchanged dispositions and milestones |

**Not deferred by a label.** A stage is isolated only if its instantiated-module list proves it; the first stage whose list includes an affected
mechanism takes that mechanism's gate. Nothing in this table moves a confirmed deadline: C1 to C3 and OB-2 / OB-3 remain "before integrated RTL
implementation", which is stage 7; OB-8 remains a mandatory integration entry gate (placement at stage 8 proposed, stage 7 the alternative).

## 4. AMENDMENTS by the owner's Gate C decision (docs/131). They govern over sections 1 to 3 where they differ

| subject | amendment |
|---|---|
| OB-8 | **entry gate of Stage 7** (not Stage 8): the word-account alignment and the applicable end-to-end progress obligation are resolved before integrated RTL implementation begins. The Stage 8 placement proposed in section 3 is WITHDRAWN |
| before Stage 7, preserved | OB-2 / OB-3 review; C1 to C3 established relative to explicit issuer assumptions; AC-70 resolved before the scheduler contract is finalized. Proof of the sequencer's issuer guarantees is a Stage 7 ACCEPTANCE requirement. The external-service contract is approved before dependent integrated implementation; the metadata producer contract before integrated architecture-B implementation |
| isolation rule | the instantiated-module list is NECESSARY BUT NOT SUFFICIENT. An isolated stage must also demonstrate that its correctness does not depend on unresolved L1 ownership, external-service accounting, arbitration or descriptor-issuer guarantees, and must document its environmental assumptions and component boundaries (first instance: docs/132 section 2) |
| budgets | the totals of section 1 are planning estimates only; each stage is authorized and reviewed separately; no criterion is weakened to fit a budget; no borrowing between stages |
| Stage 1 | authorized with 64 simulation runs, 8 solver-hours, no synthesis; on the pinned existing engine WITHOUT modifying functional RTL: the tied-off refined copy and its equivalence move to the stage that first changes the engine (docs/132 section 2) |
| Stage 2 | budget reserved (64 / 4 solver-hours / 12 synthesis), NOT released; an isolated, reversible physical-feasibility investigation of widening only; no W = 64; preregistration docs/134 |
| Stages 3 to 6; 7 to 9 | not authorized |
| partition-local flush (stage 6) | an explicit future engine-refinement obligation; the existing whole-row-chain flush is not evidence for partition-local abort; not implemented in Stages 1 or 2 |

## AMENDMENT by the owner's decision docs/203 item 1 (2026-12-17): system-operation authority. It governs over the text above where they differ; the text above is preserved as written

> PROPOSED text, as the whole document is: nothing here is an approved contract, and no RTL exists or is modified. The owner approved system-side allocation and release authority; REFILL and DRAIN are system-side operations as well; **the PE does not own an independent system-operation issuer.** The PE may REPORT demand, readiness, consumption completion and local retirement. Clause text: docs/204; interface: docs/197 as revised by docs/204; quiescence and binding requirements: docs/205.

| above | superseded by |
|---|---|
| stage 7, exact scope: "CQ, SEQ, PT, OCM, TI against the engine, L0 and the DMA engines; the L1 and the external side still driven by the existing harness models" | unchanged in scope; the L1 and the system side stay driven from outside the PE's controllers, which is now also the FINAL arrangement, not a stage-7 simplification. Stage 7 additionally carries: admissibility of named regions at acceptance (docs/204 PA-U14); the local-retirement report; the PE's obligations of docs/205 |
| stage 8, exact scope: "SOI, the L1 subsystem and the system port with the stand-in agent under the PE's own issuer; AUTH-1 .. 8; profiles; `pe2_top`" | **stage 8: the integrated PE top with the L1 subsystem and the system-side port, the stand-in agent driven by a SYSTEM-MANAGER MODEL (a harness that performs ACQUIRE, REFILL, SEAL of system-written regions, DRAIN, RELEASE, QUERY under the obligations of docs/205); AUTH-1 .. 8 as amended; region quiescence and release safety verified at the PE / system-manager boundary; `pe2_top`.** No SOI. "Under the PE's own issuer" is withdrawn |
| stage 8, entry gates: "OB-8 established (the system side now runs under the PE's own issuer ...)" | already amended by section 4: OB-8 is the entry gate of STAGE 7. Unchanged by this amendment; not narrowed by the removal of SOI |
| stage 8, acceptance: "AUTH-1 .. 8 and Q-4 hold" | AUTH-1 .. 8 as amended in docs/128; Q-4 as a property of the system-manager model and the endpoint; plus the integrated verification of the system-manager guarantee of docs/205 (RQ-5), or its recording as OPEN with the statement whether additional enforcement is necessary |
| section 2, acceptance matrix, row "AUTH-1 .. 8, X-7 .. 9, Q-4, EXT-P" | the same row with EXT-P as reduced in docs/128's amendment, and a new row: region quiescence and Reference–Operand Binding (docs/205): PE side ACCEPT at stage 7, integrated ACCEPT at stage 8 |
| section 3, entry gates | **every gate and every deadline is unchanged.** Nothing is moved, waived or closed by this amendment |
| budgets | unchanged as planning estimates; none released |
