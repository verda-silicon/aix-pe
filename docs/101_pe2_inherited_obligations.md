# 101. PE-2: register of the obligations inherited from PE-1.5 (P0)

> Status: REGISTER, part of the PE-2 Architecture Brief. It carries every open obligation of PE-1.5 into PE-2 planning with its definition, evidence,
> risk, dependencies, closure evidence, role and deadline. **Nothing is waived, upgraded or closed by this register.** PE-1.5 stays CONDITIONAL
> ARCHITECTURAL CLOSURE; VERIFICATION OBLIGATIONS OPEN. Sources: docs/95 (closure document at the tag `pe1_5-conditional-closure`), docs/96 (the reconciled
> gates), docs/99 (this authorization), docs/82 (proof-obligation matrix), docs/53 and docs/61 (the exact definitions).
> Roles: OWNER = the architecture owner; REVIEWER = an independent reviewer named by the owner; VERIF = the implementer of verification; INFRA = whoever
> administers the repository account. A deadline marked CONFIRMED was set by the owner (docs/96, docs/99); one marked UNCONFIRMED is the implementer's
> proposal of docs/95 and has not been decided.

## 1. Obligations with a confirmed gate

| id | exact definition | current status and evidence | risk while open | depends on | closure evidence required | role | deadline (CONFIRMED) |
|---|---|---|---|---|---|---|---|
| **OB-2** | no unauthorized write (docs/60 OI-2; property B1): a bank write to a word for port p only while an entry that is WRITING or RETIRING covers the word and names p as its writer | **ESTABLISHED-COMPOSED — QUALIFIED.** Independently established: S3, S1, the two-port write-count induction of stage f.2, the table's invariants UNDER its environment assumptions, the one-port joint harness. Depends on the unreviewed composition: the environment assumptions for both ports at once; the written chain and generalization (docs/82, docs/97 section 3) | the two-port write-safety conclusion is not independently established; bounded two-port evidence to 12 cycles exists | the review of docs/91 under the charter docs/97 | the review's result accepted by the owner; or a named additional lemma | REVIEWER, OWNER | **before PE-2 integrated RTL implementation** |
| **OB-3** | no unauthorized read (OI-3; B2) and no reuse of a range under an old request (OI-6; B4) | **COMPOSITIONAL PROOF PROPOSED — MANUAL REVIEW PENDING.** Lemmas inductive at reduced sizes; three written steps; the monolithic two-port induction timed out (docs/91) | as OB-2, for reads | the same review | as OB-2; possible disposition "ESTABLISHED BY COMPOSITION — machine-checked lemmas with manually reviewed composition" | REVIEWER, OWNER | **before PE-2 integrated RTL implementation** |
| **OB-8** | conditional end-to-end forward progress of an operation through the agent and the L1 (docs/73 section 2.4) | **NOT ESTABLISHED.** Three inductive layers (agent with bounded delays; L1 service; lane grants); the joining invariant, the alignment of the agent's and the L1's accounting (W-ALIGN, R-ALIGN of docs/92), is a PROPOSED obligation, checked by no run | a hang or a lost acknowledgment at integration is not excluded by proof | a model with the agent, front, guard and channels; PE-2 adds further producer / consumer pairs with the same kind of obligation (PE2-R-08) | the invariant inductive, or an accepted reviewed composition; the end-to-end bound with external assumptions only | VERIF, OWNER | **mandatory PE-2 integration entry gate** |
| **AC-70** | "Fairness of external traffic is measured under a hinted PE port and under a saturating external port, and compared with the proved bounds" (docs/53) | **PARTIALLY SATISFIED.** Original threshold (a lane request waits at most NC - 1 = 3) NOT MET: 4 cycles, a write lane. Lane-specific bounds inductive at REDUCED sizes only; amendment text proposed (docs/93), NOT applied | a client sizing for NC - 1 on a write lane would be wrong; the bounds are not proved at the candidate's sizes | a proof valid at the full configuration (parameterized or justified compositional); then the owner's approval of the text | that proof and the approval; disposition then SATISFIED UNDER AMENDED CONTRACT | VERIF, OWNER | **before finalizing the PE-2 scheduler and arbitration contract** |
| **AC-73** | "The shortlisted mechanisms are validated together at reduced scale and at the 64 x 64 validation target, with independent content checks of L0 and L1 on every run" | **PARTIALLY SATISFIED.** 64 x 64: 59 runs, all passing (accepted). Reduced scale: no residency workload exists for the candidate (every planner base is 64 x 64) | interactions that appear only at other scales are untested by workloads | a planner decision; the PE-2 scalable regression framework; the 8 x 8 and 16 x 16 targets of docs/99 | reduced-scale residency workloads run on the candidate with content checks | VERIF, OWNER | **during establishment of the PE-2 scalable regression framework** |
| **AC-76** | "Generic logic cost and structural timing risks are reported with a module-level path attribution that scales to the L1 at 64-byte words and to the integrated subsystem, including start and end flip-flops and fan-out" | **PARTIALLY SATISFIED.** Done for the L1 at 64-byte words and the subsystem at 8 x 8; the 64 x 64 top did not complete the generic flow in 45 minutes. Proxies only | full-scale structural risks known only by extrapolation | a flow that completes at 64 x 64 (more time, hierarchical, or a technology flow); no synthesis run is authorized now | the attribution on the 64 x 64 top | VERIF | **before the PE-2 physical feasibility review** |
| **AC-38, AC-81** | AC-38 (PE-1.4): all required CI jobs pass on the final implementation commit. AC-81: "A CI result exists for the final PE-1.5 commit, with every required job passing. A refusal for account billing is recorded as NO CI RESULT" | **NO CI RESULT**: every job refused before it starts (account billing) | no result of PE-1.4 or PE-1.5 was reproduced by the CI | the repository account | a completed run of workflow `ci`, recorded | INFRA, VERIF | **before unconditional PE-1.5 verification closure** |
| **Docker validation** | the container of the CI's simulator version reproduces lint and unit results (docs/95 section 10) | NOT PERFORMED (daemon not running; not started) | cross-version behaviour unverified | authorization to start the daemon | the commands of docs/95 section 10 run and recorded | VERIF | **before the first formal PE-2 RTL regression** |
| **verification infrastructure** | the improvements of docs/94: immutable run snapshots; formal-block activation checks; expected and elaborated property counts; assumption provenance; non-vacuity checks; automated source manifests; stage-specific ledgers; explicit cross-component invariants | a LIST; nothing implemented; no implementation authorized | the incidents of PE-1.5 (vacuous records, an over-constraining assumption, a ledger mix-up, a harness edited under a run) can recur | authorization of the implementation plan (Gate C) | each item implemented with its acceptance condition and shown on a deliberately broken example | VERIF | **before the first formal PE-2 proof campaign** |

## 2. The six timeout records (preserved; never run again)

`own_l1_1r1w`, `own_l1_1rw_latency_2`, `own_l1_l1_reset` (stage d); `agent_progress_within_7`, `agent_progress_within_8` (stage e); `rdown_2_ports`
(stage f.3). Dispositions: docs/95 section 2. They are records, not obligations with a deadline; what they left open is OB-2, OB-3 and OB-8.

## 3. Obligations whose deadline is UNCONFIRMED

For each the previously proposed deadline (docs/95 section 9) is repeated as a proposal; the owner has not decided it.

| id | exact definition | current status and evidence | risk while open | depends on | proposed closure evidence | role | deadline (UNCONFIRMED, proposed) |
|---|---|---|---|---|---|---|---|
| **AC-57** | "The new planner supports eviction, re-fetch, repeated operand use and capacity-aware placement; every plan it produces passes an independent legality checker." Added by the owner (docs/63): a production-oriented reuse-aware policy passes every applicable safety and waste rule or reports explicit exceptions | **PARTIALLY SATISFIED** (owner, docs/63). The functions exist and are tested at the L1 level; no plan breaks a SAFETY rule; 614 plans of the reuse-unaware baseline policies break the waste rule C6; the L0 planner is the imported one and was not re-planned (docs/59) | PE-2's sequencer and context manager take over part of what the planner decides; a planner with known waste-rule exceptions is a weak reference for them | the PE-2 decision on what stays in a planner / compiler and what moves into the PE (PE2-IF-CMD); AC-73's reduced-scale bases | a reuse-aware policy with every plan passing all safety and waste rules, or explicit exceptions; and its scope restated once PE-2 fixes the planner's role | VERIF, OWNER | before an unconditional verification closure of PE-1.5; in PE-2: before the workload matrix of the implementation plan is fixed (Gate C) |
| **AC-75** | "Registered descriptor validation and registered memory-interface boundaries are investigated, with their overhead in cycles and credits quantified" | **PARTIALLY SATISFIED** (owner, docs/80). The request-validation half was investigated in three variants with overhead in cycles (registered check, registered control, registered boundary: the last a negative result, kept behind its parameter). Registered boundaries INSIDE the L1's memory interface were not built; no credit overhead exists | structural timing at the L1's memory interface is unexplored; relevant to AC-76 and to any physical feasibility statement | AC-76; no design change is authorized | either the investigation of registered boundaries inside the memory interface, or the owner's decision that the criterion's remaining half is not required for PE-2 | VERIF, OWNER | before the PE-2 physical feasibility review (with AC-76) |
| **AC-79** | "All seeded-bug categories are detected on the final files: the eighteen of PE-1.4 and the classes added by stages a, d and e" | **PARTIALLY SATISFIED** (owner, docs/80). The classes of stages d, d.1, e, f and f.3 are refuted on the candidate; the eighteen of PE-1.4 and those of stage a were not rerun on the files that read latency 4 and the stage-f.3 formal statements changed | a regression of detection power on the changed files would go unseen | the verification infrastructure (source manifests say which records are valid for which files); no run is authorized now | the PE-1.4 and stage-a seeded bugs rerun on the pinned files, each detected or explained | VERIF | before an unconditional verification closure of PE-1.5; proposed for PE-2: within the first formal PE-2 RTL regression |
| **AC-80** | "Every experiment has a manifest committed before its runs; raw results, tool versions, configuration and workload hashes and reproduction commands are committed; a final pass reproduces every record on the final files with identical sources" | NOT DECIDED by the owner; proposed PARTIALLY SATISFIED (docs/84): manifests before runs and hashes in every record hold for stages d.1 to f.3; a single final pass reproducing EVERY PE-1.5 record on the final files was not made | records of different stages are on different file contents; only the regressions of f.2 and f.3 tie the candidate's checks to the final files | the verification infrastructure (immutable snapshots, manifests); a large run budget | one reproduction pass of every record on the pinned files, or the owner's acceptance of the per-stage regressions in its place | VERIF, OWNER | before an unconditional verification closure of PE-1.5 |
| **C1** (docs/61) | "DMA-OUT stream order and completion order, inductive (FF5)" | bounded from reset to depth 16 (14 with resets); the engine's order was only checked bounded in PE-1.3 | the DMA-OUT guard's invariant is inductive only relative to a bounded guarantee (assumption M-engine of docs/88) | none | an inductive invariant of the read-out engine with its guard (a table of outstanding descriptors; the stream offers the words of the oldest place) | VERIF | before an unconditional verification closure of PE-1.5; proposed for PE-2: before PE-2 integrated RTL implementation, because the sequencer becomes the issuer of DMA-OUT descriptors |
| **C2** | "assumption A3 discharged soundly (FF6)": the engine completes only a descriptor it was given and has not completed | guaranteed only BOUNDED (the composed path checks) | as C1 | C1 | A3 becomes a guarantee of C1's invariant | VERIF | as C1 |
| **C3** | "composed DMA-OUT safety from compatible inductive guarantees (FF7)" | the composed properties X1 to X3, D1 to D5 are BOUNDED (16 cycles) | DMA-OUT end-to-end safety is bounded evidence | C1, C2 | an assume-guarantee composition over engine, guard, link controller and L1 write channel, planned with its obligation graph before lemmas (docs/94 item 10) and reviewed | VERIF, REVIEWER | as C1 |
| **C5** (remainder) | "response-pipeline and round-trip invariants at read latency 4 (FF1 to FF4)" | the response pipeline (A4) is inductive at latency 1 to 4; the whole-L1 round trip (read half and full) exists at latency 2 only | DATA alignment at read latency 4 rests on A4, a bounded interconnect check and simulation | none (latency 4 is a supported, not the selected, configuration) | the round-trip invariant at latency 4, or the first invariant that fails, named | VERIF | before read latency 4 is SELECTED in any configuration; otherwise before an unconditional verification closure |
| **C6** | "parameter sensitivity of the round-trip invariants (FF9)": one parameter raised at a time (banks, depth, lanes, outstanding, request length, word width) | not done; every inductive result is for one small configuration | formal evidence at reduced sizes is not known to hold at the candidate's (the same limit as AC-70's and OB-3's) | the PE-2 proof architecture: parameterized or compositional proofs instead of size sweeps (docs/99 item 6) | the grid of docs/61, or parameterized proofs that make it unnecessary, per property | VERIF, OWNER | before an unconditional verification closure of PE-1.5; in PE-2: decided at Gate C as part of the verification plan |
| **C7** | "partial words and byte masks in the composed paths (FF10)" | whole words only in the composed formal checks; partial words are covered by simulation and the unit grid | partial-word commits and zero-fill are unproved in composition | C3 for the composed DMA-OUT step | inductive per step (L1 write channel and bank; round trip; composed DMA-OUT) or the class reached, named | VERIF | before an unconditional verification closure of PE-1.5 |
| **top level** | no formal check of `rtl/matrix_subsystem_top.sv` (docs/84 section 10) | simulation, lint, record equivalence only | wiring errors of the top are caught only by simulation | PE-2 replaces this top by the integrated PE top | for PE-2's top: wiring checked against the harness wiring by a recorded method (docs/97 section 2.5 names the same gap for the L1 harnesses) | VERIF | superseded by the PE-2 top's verification plan (Gate C); for the existing top: before an unconditional verification closure of PE-1.5 |

## 4. How PE-2 planning uses the register

- Every planning result names the inherited obligations it rests on (for example: any statement about L1 write or read safety names OB-2 / OB-3 as
  qualified or pending; any statement about end-to-end progress names OB-8).
- PE2-R-08 (docs/100) generalizes OB-8's kind of obligation to every producer / consumer pair PE-2 adds; C1 to C3 are the existing instance for DMA-OUT.
- The UNCONFIRMED deadlines of section 3 are submitted for decision at Gate A (docs/104).

## 5. Update at Gate B (owner's decisions of docs/105 item 8; evidence of P2 and P3). No obligation is waived, upgraded or closed

| obligation | change since Gate A |
|---|---|
| **C1, C2, C3** (DMA-OUT stream and completion order; assumption A3; composed DMA-OUT safety) | deadline now CONFIRMED by the owner: **before integrated RTL implementation**. The guarantees the new sequencer must provide as the descriptor issuer are stated in docs/109 section 5 (six properties: unique identifiers, issue only under held ownership and inside the window, outstanding count within the engine's queues, issue in stream order, issue only after the L0 commit and after the last reader of an overwritten slot, exact accounting on abort) |
| **AC-75** (remaining half: registered boundaries inside the L1's memory interface) | ALIGNED with AC-76 by the owner (before the PE-2 physical feasibility review), "subject to confirmation that no functional-safety obligation is thereby deferred". The implementer's assessment, for the owner's confirmation: NONE is deferred. The remaining half is a structural-timing investigation (where registers could cut paths inside the memory interface and what they cost in cycles); it adds no functional property and removes none. The functional properties of the L1's interfaces are OB-1 to OB-6, OB-9, OB-10 and the pending OB-2, OB-3, none of which depends on that investigation. A registered boundary, if one is ever built, is a design change and would need its own safety checks then (as the registered request boundary of stage f had) |
| **AC-73** | NEW EVIDENCE that can be MAPPED to its reduced-scale half: the first runs of the PE-1.5 candidate below 64 x 64, with L0 and L1 content checks on every run: 18 at 8 x 8, 24 at 16 x 16, 2 at 32 x 32, all passing (docs/107). The status stays **PARTIALLY SATISFIED**: no upgrade is authorized; the owner decides. Correction of this register's Gate A wording: reduced-scale BASES existed (PE-1.4 suites); what did not exist was any reduced-scale RUN of the candidate and any capacity-bound reduced-scale instance (docs/106 section 1, E-2) |
| **AC-57, AC-79, AC-80, C5, C6, C7, the top-level check** | unchanged: dispositions and PROPOSED milestones kept, UNCONFIRMED, pending review of their exact requirements (owner) |
| **OB-2, OB-3** | unchanged: mandatory safety review gates before integrated RTL implementation. Nothing in P2 or P3 is evidence for them: the runs are simulations, and the models take ownership as given |
| **OB-8** | unchanged: NOT ESTABLISHED, mandatory integration entry gate. P3 adds no evidence for it (every one of the 68 new runs completed, which is not a proof). PE2-R-08 now has two further instances of the same kind of obligation: sequencer / DMA accounting (docs/109 section 5, property 6) and product / accumulator-row ownership (docs/108) |
| **AC-70** | unchanged: PARTIALLY SATISFIED; the amendment is not applied. The PE-2 models do not use the lane bounds; the cycle model simulates bank arbitration |
| **AC-76, AC-38 and AC-81, Docker, verification infrastructure** | unchanged. No synthesis and no formal run was made in P2 or P3; there is still NO CI RESULT; the P3 runner follows docs/94 items 4 to 6 by procedure (a read-only snapshot, manifests before runs, a stage ledger), which is not the infrastructure itself |

## 6. Update at the P4 review (owner's decisions of docs/111 item 11; P4 was specification only). No obligation is waived, upgraded or closed

| obligation | change since Gate B |
|---|---|
| **AC-73** | the owner APPROVED mapping the reduced-scale runs of P3 to its reduced-scale half. Disposition unchanged: **PARTIALLY SATISFIED** |
| **AC-75** | alignment with AC-76 accepted by the owner ONLY IF the exact requirement analysis establishes that no functional-safety obligation is deferred. The analysis is docs/117 section 6: conclusion NONE DEFERRED, on the recorded condition that a registered boundary inside the memory interface, if ever proposed, is a design change with AC-75's quantification and the C5 / C6 / OB-3 consequences due before use. Awaiting the owner's confirmation; disposition unchanged: PARTIALLY SATISFIED |
| **C1, C2, C3** | unchanged: open; before integrated RTL implementation. Issuer-side statements written as PROPOSED guarantees S-G1, S-G3, S-G4, S-G5 and invariant X-4 (docs/115 section 6, docs/112 section 10): not proofs, no change of status |
| **OB-2, OB-3** | unchanged: mandatory safety review gates. No evidence added |
| **OB-8** | unchanged: NOT ESTABLISHED; mandatory integration entry gate; carried in the specification as X-9 / Q-5 and not assumed |
| **AC-70** | unchanged: PARTIALLY SATISFIED; amendment not applied |
| **AC-76** | unchanged; the engine refinements name two further paths it concerns (docs/112 risks R-2, R-3) |
| **AC-57, AC-79, AC-80, C5, C6, C7, the top-level check; AC-38 / AC-81, Docker, verification infrastructure** | unchanged |
| **new, created by P4 (all open, all PROPOSED)** | engine obligations ENG-V1 to ENG-V9 and the compatibility requirement ENG-C1 (docs/114); issuer guarantees S-G1 to S-G9 (docs/115); cross-component invariants X-1 to X-10 and Q-4 (docs/112); the architecture-level numerical decision (docs/116); upstream metadata producers (AD-6) |

## 7. Update at the P4.1 review (owner's decisions of docs/118 items 10, 11). No obligation is waived, upgraded or closed

| obligation | change since the P4 review |
|---|---|
| **AC-75** | alignment with AC-76 ACCEPTED by the owner UNDER THE STATED CONDITION: any future registered memory-interface boundary is a design change; its quantification and the affected latency-dependent obligations, including C5, C6 and OB-3, must be discharged before that boundary is adopted. Original requirement and disposition (PARTIALLY SATISFIED) preserved |
| **entry gates** | restated by the owner and mapped to isolated component refinement against integrated implementation in docs/122 section 6: OB-2 / OB-3 review; OB-8; C1 to C3; AC-70 resolution before the scheduler contract is finalized; approved numerical semantics; a metadata-producer contract if B is selected; an approved external-service contract; verification-infrastructure readiness; Docker and CI at their milestones; an approved P5 implementation contract and acceptance matrix. An obligation not named there is not waived |
| **OB-2, OB-3, OB-8, AC-70, C1 to C3, AC-73, AC-76, AC-57, AC-79, AC-80, C5, C6, C7, AC-38 / AC-81, Docker, infrastructure** | unchanged. P4.1 ran software and model studies only: no evidence for any of them |
| **made mandatory implementation-contract requirements by the owner (still PROPOSED statements, not proofs)** | S-G1 to S-G9; X-1 to X-10; Q-4; and AUTH-1 (new, docs/122 section 3: every system-side operation of the PE is attributable to one accepted command and lies inside the region that command names) |
| **new requirement from the residency analysis** | a per-partition abort flush in the refined engine (docs/122 section 1), added to the engine change set as part of D10 |

## 8. Register at Gate C (owner's decisions of docs/124 item 9; P5 was documentation only). No obligation is waived, upgraded or closed

| obligation | status | where it binds in the staged plan (docs/129) |
|---|---|---|
| OB-2 (ESTABLISHED-COMPOSED, QUALIFIED), OB-3 (COMPOSITIONAL PROOF PROPOSED, MANUAL REVIEW PENDING) | unchanged; independent composition review not done | entry gate of stage 7 (first integrated RTL). Not a gate of the isolated engine stages 1 to 6, which instantiate nothing of `rtl/l1` or `rtl/sys` |
| OB-8 | unchanged: NOT ESTABLISHED | mandatory integration entry gate; placement at stage 8 PROPOSED (stage 7 the alternative): for the owner's decision |
| C1, C2, C3 | unchanged: open | before integrated RTL implementation = entry of stage 7, established relative to the issuer guarantees; the guarantees are stage 7's acceptance |
| AC-70 | unchanged: PARTIALLY SATISFIED; amendment not applied | before the sequencer contract of stage 7 is finalized |
| AC-75 | PARTIALLY SATISFIED; aligned with AC-76 under the accepted condition (a registered memory-interface boundary is a design change; quantification and C5, C6, OB-3 before adoption) | before the PE-2 physical feasibility review; no stage proposes such a boundary |
| AC-76 | unchanged | its path attribution is a deliverable of stage 2 (widened cell and array) and stage 9 (top) |
| AC-73 | PARTIALLY SATISFIED; P3 reduced-scale runs mapped, not upgraded | stages 1 to 9 regress at 8 x 8 and 16 x 16 |
| AC-57, AC-79, AC-80, C5, C6, C7, the top-level check | unchanged dispositions and proposed milestones | unchanged |
| AC-38 / AC-81, Docker, verification infrastructure | unchanged: NO CI RESULT | docs/129 section 0, before the applicable campaigns |
| created in PE-2 planning, all OPEN and now MANDATORY contract requirements | ENG-C1, ENG-V1 .. V9; S-G1 .. S-G9; X-1 .. X-10; Q-4; AUTH-1 .. AUTH-8; RES-1 .. RES-9; the numerical requirements of docs/125 | docs/129 section 2 |
| external to PE-2 | approval of architecture B; the metadata-producer contract; real-tensor evidence | docs/126, docs/127; blockers B-1 to B-3 of docs/130 |

## 9. Update at the Stage 1 review (owner's decisions of docs/131 item 7; Stage 1 touched none of these). No obligation is waived, upgraded or closed

| obligation | change since Gate C |
|---|---|
| **OB-8** | placement DECIDED by the owner: entry gate of Stage 7 (before integrated RTL implementation begins). Status unchanged: NOT ESTABLISHED |
| **OB-2, OB-3** | review before Stage 7 (confirmed). Unchanged |
| **C1, C2, C3** | established relative to explicit issuer assumptions before Stage 7; the issuer guarantees proved as Stage 7 acceptance (confirmed). Unchanged: open |
| **AC-70** | before scheduler-contract finalization (confirmed). Unchanged |
| **external-service contract; metadata producer contract** | before dependent integrated implementation; before integrated architecture-B implementation (confirmed) |
| **AC-76** | unchanged. The owner states that isolated-engine synthesis (Stage 2, if released) does not close it; the repository's generic flow gives no physical timing |
| **AC-38 / AC-81, Docker** | unchanged: NO CI RESULT; Docker never run. A CI job for the infrastructure self-tests was added; its result, if any, is reported in docs/136 |
| **everything else** | unchanged. Stage 1 ran the pinned engine in isolation (no L1, no external side, no descriptors): it is evidence for none of the inherited obligations |
| **new from Stage 1** | the baseline record of the existing engine (docs/133) that ENG-C1 / ENG-V1 will be checked against; requirement NUM-V (docs/125: no result of a product is observable before every invalidating check has completed) |

## 10. Update at the Stage 2 review (owner's decisions of docs/149 item 9): architecture evidence obligations AE-1 to AE-15 and contract conflicts CF-1 to CF-11 from `aix-arch`. No obligation is waived, upgraded or closed

Source: `aix-arch`, branch `arch/pe2-product-accumulation-adr`, commit `d6361702ab1766390dd0b243578808e42f2d5e1a`, `docs/70-pe2-evidence-handoff-supplement.md` (blob `95584ecbd167cabb30f0a52f784399440c8d3a67`), read with `git show`; `aix-arch` was not written to and its working tree not touched. The reply is docs/158. Stage 2 disposition (owner): DIFFERENTIAL BASELINE ACCEPTED; STRUCTURAL FEASIBILITY CONDITIONALLY ACCEPTED; FORMAL AND PHYSICAL OBLIGATIONS OPEN; not a PASS. **Every AE obligation is OPEN in this register. None is closed by the stage disposition, by a provisional observation in the source document, or by anything below; closing one is an explicit decision of the owner on named evidence.** Kind F = Stage 2 feasibility; kind C = Architecture B correctness. **No C obligation is discharged, in whole or in part, by a Stage 2 result: Stage 2 shows that a wider accumulator fits the existing engine; it shows nothing about Architecture B's semantics, which do not exist in RTL.**

### 10.1 The fifteen obligations

| id | kind | obligation (short; the definition is the source's) | status in `aix-pe` at this review, with COMMITTED evidence only | binds at |
|---|---|---|---|---|
| AE-1 | C | full legal-range W = 56 converter verification against an independent specification, whole 56-bit domain, every legal reference pair | **OPEN, NOT STARTED.** Stage 2's `conv_equiv` is differential and covers sign-extended 48-bit values only (docs/151); it does not discharge AE-1 in any part | **Stage 5, as a separate obligation with a separately reviewed verification plan and budget** (owner). Not authorized to run |
| AE-2 | C | invalid-reference rejection; no silent saturation of the deficit for an accepted product | OPEN, NOT STARTED (no RTL of B) | stages 3, 4 |
| AE-3 | C | no successful output visibility before every invalidating check has completed (= NUM-V, section 9) | OPEN, NOT STARTED | stages 3, 4, 9 |
| AE-4 | F | single-job compatibility: a one-block product at W = 56 is bit- and cycle-identical to today's block, on RTL | **OPEN; evidence on record, formal part not established.** Committed (`7bacf27`): T2-A 44 of 44 and T2-B 8 of 8 simulation runs identical in results, events and per-cycle records (accepted by the owner as the differential baseline). Whole-engine formal equivalence NOT ESTABLISHED: the three miter checks TIMEOUT, not rerun. Cell and converter equivalence: docs/150, docs/151. Control cone: recorded NOT ESTABLISHED; corrected Stage 2.1 check ESTABLISHED within its structural scope (docs/153). Closure plan: docs/152 part D (not authorized). The source document's own remark stands: this establishes nothing about AE-1, AE-2, AE-3 or any multi-block behaviour | Stage 2 review (done: accepted as differential baseline, not closed); docs/152 |
| AE-5 | F (cell capacity), C (product level) | overflow invariant: accumulator magnitude at most n x 65,025 x 2^24 for n up to 32,768 at W = 56 | **OPEN.** Committed: `bound56_base` ESTABLISHED (bounded); `bound56_induction` at the preregistered k = 1 **NOT ESTABLISHED** (preserved); contingency `bound56_induction_k2` ESTABLISHED. Audit docs/150: the k = 2 induction is a sound proof of the unbounded ONE-CELL capacity statement under `a_reset` and `a_terms`; an acceptance-method amendment (AM-1) is PROPOSED and not accepted. The product-level statement (`ksum`, continuation across blocks) does not exist | F part: the owner's decision on AM-1; C part: stage 4 |
| AE-6 | F | physical feasibility of the 56-bit cell and array: technology-mapped timing and area, or an explicit statement that none can be produced | **OPEN. T-1 OPEN.** Committed, generic synthesis only: +8 flip-flops per cell at every size including 64 x 64 (+32,768 = 8 x 4,096); engine cells +1.6 % (8 x 8), +2.0 % (16 x 16), about +4 % (64 x 64, approximate counts); cell +4.0 %; converter alone +11.2 % cells (a diagnostic pair; trigger T-2 is defined on whole engines and does not fire); accumulator-to-accumulator depth +13.6 % (cell), +12.4 % (8 x 8), +13.5 % (16 x 16): trigger T-1 FIRED; critical-path class unchanged. Cause of the depth increase identified from the saved netlists: a ripple carry chain produced by area-driven generic mapping (docs/154 section 1). Frequency, area, the owner's physical targets: **NOT EVALUATED**; no technology library in this repository. A proxy-technology timing study is PROPOSED (docs/154), not authorized; it could not establish N4P feasibility | PE-2 physical feasibility review; gate G-3; with AC-76 (not closed) |
| AE-7 | C | real-tensor evaluation reports binary32 AND BF16 comparisons, with the double-rounding floor | **OPEN.** The preregistration amendment docs/156 was committed before the first numerical execution (commit `818ad72`), within the existing 96 configurations. Results or blockers: docs/157 | first real-tensor phase |
| AE-8 | C | error against the reference scale, per element | OPEN. In the amendment docs/156 (A-8); results as AE-7 | as AE-7 |
| AE-9 | C | UNSUPPORTED COVERAGE, long K (near 30,000) | **OPEN, NOT COVERED, NOT PLANNED.** R1 covers K = 4,096 and 12,288 only | before Architecture B numerical acceptance (G-1); needs its own authorization |
| AE-10 | C | UNSUPPORTED COVERAGE, long context (attention products above 512 tokens) | **OPEN, NOT COVERED, NOT PLANNED** | G-1, G-7 |
| AE-11 | C | slack of constructed bounds on real activations | OPEN. R1 applies one bit of UNIFORM slack to exact references only | G-7; later phase |
| AE-12 | C | metadata consumer: identity, generation, lifetime of reference vectors | OPEN, NOT STARTED | stages 3, 7; producer contract before integrated Architecture B implementation (confirmed gate, section 9) |
| AE-13 | C | partition-local invalidation and abort | OPEN, NOT STARTED | stages 4, 6 |
| AE-14 | C | model agreement: `model/pe2` against `aix-arch` `numerics_ref` 2.0 (B, every invalid status) and `gemm_arch_a` (A) | **OPEN, NOT DONE.** `model/pe2/numerics_p41.py` (pe2-n1.0) predates reference 2.0 and is the model R1 uses; R1 results may not be cited to `aix-arch` as agreeing with reference 2.0 until this is done. Needs authorization (reads `aix-arch`, runs software) | before the real-tensor phase is cited to `aix-arch`; G-6 |
| AE-15 | F (record only) | record the sign of an underflowed zero at W = 56 for one-block products | **RECORDED AS NOT OBSERVED.** From existing files only: in the expected-result files of the 52 Stage 2 runs (which the engine matched bit for bit at both widths) no result word is -0 (`80000000`); +0 words occur in five workloads (`e4_max_cancelling`, `special_values`, `small_array`, `s16_special_irregular`, `s64_special_irregular`). Whether any of those +0 is an underflowed non-zero sum was NOT determined (it would need the exact sums recomputed per job layout; not done). By reading of the source, not a checked result: an accumulator of exactly zero converts to +0; a non-zero negative accumulator whose magnitude rounds to zero converts to -0 (docs/151) | Stage 2 review (this line) |

### 10.2 The eleven contract conflicts (all preserved; none resolved here; no normative text amended)

| # | subject | `aix-pe` side | standing |
|---|---|---|---|
| CF-1 | slack limit in the PE | docs/128 CMD field `slack_max` and completion code REFERENCE_SLACK; docs/125 4.4 | OPEN. Proposed future resolution PR-1 below |
| CF-2 | multi-block product without references | refused at acceptance (NO_REFERENCES) | OPEN. PR-2, PR-3 |
| CF-3 | status vocabulary and detection points | no named outcome for a reference outside 1 to 254 or K above KPRODUCT_MAX | OPEN. PR-4 |
| CF-4 | slack report | one value | OPEN. PR-5 |
| CF-5 | generation | `L1OWNGW` = 4 bits, `L1OWNR` = 8 entries, working values | OPEN. PR-6; integration obligation IO-G below |
| CF-6 | real-tensor metrics | docs/141 binary32 only | addressed by the amendment docs/156 (AE-7); the model-version part is AE-14, open |
| CF-7 | column references under a shared B operand | RES-3: per partition | OPEN. PR-7, PR-8; integration obligation IO-S below |
| CF-8 | fallback after invalidation | docs/125 4.4 allows the issuer to fall back to A's execution | OPEN, architecture question, no resolution recommended |
| CF-9 | combination above the logical product | docs/125: "as blocks are today" (from +0) | OPEN, architecture question, no resolution recommended |
| CF-10 | L1 capacity | 512 KiB in the PE-2 baseline against the architecture target 1 MiB | parameter conflict, not changed; reported separately (10.4) |
| CF-11 | operand delivery rate | 256 B per cycle on every PE-side interface against 64 / 32 / 64 B per cycle in `aix-arch` | parameter conflict, not changed; definitions preserved (10.4) |

### 10.3 Proposed future contract resolutions (RECORDED AS PROPOSALS for the future PE contract amendment; not applied; no encoding, generation width, comparator or telemetry mechanism is frozen or implemented)

| | proposal (owner's list, docs/149 item 9) | answers |
|---|---|---|
| PR-1 | reference slack is a quality target, not a default abort threshold | CF-1 (RC-1) |
| PR-2 | missing references may be refused at command acceptance | CF-2 (RC-2) |
| PR-3 | post-acceptance violations require defined invalid-product outcomes | CF-2 (RC-2) |
| PR-4 | out-of-range references and excessive K require explicit semantic outcomes | CF-3 (RC-3) |
| PR-5 | row and column slack must be distinguishable in diagnostic evidence | CF-4 (RC-4) |
| PR-6 | generation reuse must not permit stale-reference aliasing | CF-5 (RC-5) |
| PR-7 | shared B operands must have consistent metadata for the same identity and generation | CF-7 (RC-6) |
| PR-8 | issuer guarantees must be explicit and verified | CF-7 (RC-6), CF-5 |

Integration obligations retained (added to the confirmed-gate obligations of sections 1 and 9):

| id | obligation | binds at |
|---|---|---|
| IO-G | GENERATION WRAPAROUND: equality of a four-bit generation does not establish identity; a proof or an enforceable lifetime mechanism that no reference vector is paired with a written state other than the one it was made for is required. No generation width is selected | before Stage 7 integration |
| IO-S | SHARED-OPERAND CONSISTENCY: the same tensor identity and generation carry the same reference metadata in every partition and PE that consumes it; issuer-side enforcement only with an explicit, verified issuer guarantee | producer contract; Stage 7 |

### 10.4 Configuration profiles kept apart (nothing changed in RTL, configuration or contract)

| quantity | implementation-correlated value (`aix-pe`; what all PE evidence was produced with) | architecture value (`aix-arch`) | rule |
|---|---|---|---|
| L1 per PE | **512 KiB** (`spec/pe1_5/candidate_configuration.yaml`: 8 banks x 1,024 words x 64 B; a working candidate, not a frozen parameter, not an `aix-arch` decision) | **1 MiB architecture target** (D4); 2 MiB high-capacity sensitivity | reported SEPARATELY in every applicable comparison; neither replaces the other |
| L1-to-L0 DMA-IN | 256 B per cycle (peak width) | 64 B per cycle | interface-specific definitions preserved: five distinct quantities (DMA-IN; system-side L1 endpoint capacity; router injection and ejection; mesh link; L0-to-engine feeder), none merged with another |
| system-side L1 endpoint | 256 B per cycle each way; a verification stand-in behind it | not the same quantity as router ejection (32 B per cycle) | a port width is not a sustainable delivery rate |
| L0-to-engine feeder | 256 B per beat, one load port | 512 B per cycle | not a block execution time |
| profiles for system-model work | PE-correlated 256 B per cycle retained | effective-delivery sensitivities 32, 64, 128 B per cycle | the 163 / 191 cycles per K-block (MODEL-ONLY, isolated PE, 256 B per cycle) are NOT applied unchanged at lower bandwidth |

Unchanged by this section: every obligation of sections 1 to 9; AC-76 (not closed); AC-38 / AC-81 (NO CI RESULT); the Stage 1 formal obligation (NOT ESTABLISHED; closure plan docs/152 part A, not authorized).

## 11. Update at the targeted follow-up review (owner's decisions of docs/161). No obligation is waived or closed by this section

Stage 2 remains conditionally accepted, not PASS. Changes of STATUS below are records of evidence added; every item stays OPEN unless the owner closes it explicitly.

| id | status after the final feasibility evidence | evidence |
|---|---|---|
| AE-1 | OPEN, NOT STARTED (Stage 5; unchanged) | - |
| AE-2, AE-3, AE-12, AE-13 | OPEN, NOT STARTED (unchanged). AE-2 note: the software model pe2-n1.0 does not implement the invalid statuses either (docs/165) | - |
| AE-4 single-job compatibility | OPEN. Added: CONTROL preservation between W = 48 and W = 56 established by identity of the control network at 4 x 4, 8 x 8, 16 x 16 and 64 x 64 (KMAX 128), unbounded (docs/163 8.5). Result-DATA equality remains a conditional composition with one unchecked premise (read-out selection in context) and one environment assumption (k <= KMAX at acceptance). Whole-engine equivalence NOT ESTABLISHED | docs/163 |
| AE-5 overflow invariant | OPEN. The one-cell capacity proof is ACCEPTED under AM-1 (docs/162) under its assumptions. The cell proofs' term-count assumption is discharged against the engine's control at 4 x 4 and 8 x 8 (KMAX 4 and 128) and replaced by the open assumption k <= KMAX at acceptance (docs/163 8.2). Product-level statement: stage 4, unchanged | docs/162, docs/163 |
| AE-6 physical feasibility | **OPEN; T-1 OPEN; AC-76 open.** Added: proxy-library (ASAP7, predictive) mapped timing and area, W = 48 against W = 56: feedback path +9 to +14 %, not the critical path; cell minimum period +9.5 % (timing profile) / +10.5 % (area profile); reduced engines' minimum period unchanged; cell area +4.9 % / +6.3 %. NOT target-technology evidence. W = 64 / S = 32 not executed: it needs a functional change of `mx_cell` | docs/166 |
| AE-7, AE-8 | OPEN as obligations of the architecture review; the R1 evidence is accepted within its coverage, Q-b FAILED at four sites (docs/164) | docs/157, docs/164 |
| AE-9, AE-10, AE-11 | OPEN, NOT COVERED (unchanged): K above 12,288, long-context attention, slack of constructed bounds | - |
| **AE-14 model agreement** | **OPEN, NOT CLOSED.** Compared with the pinned reference 2.0 (`aix-arch` `7c0ae46a`): all 96 R1 configurations bit-identical in binary32 and BF16 (1,499,136 comparisons); directed cases identical except (a) architecture A with a SINGLE block whose result is a negative zero: pe2-n1.0 gives +0, the reference and the exact value -0 (45 directed results); (b) the invalid statuses (reference format, K extent, missing references: absent from pe2-n1.0; underestimate: flagged but a value is returned) | docs/165 |
| AE-15 | recorded (section 10). Added by AE-14: for a single-block product under A the reference returns -0 for a negative underflow | docs/165 |
| CF-1 to CF-11, PR-1 to PR-8 | unchanged: all preserved, proposals only. CF-1 note: R1 shows that one bit of reference slack costs binary32 accuracy at S = 24 on some real sites (a fact about the quality target, not a decision about an abort threshold) | docs/164 |
| IO-G generation wraparound; IO-S shared-operand consistency | OPEN (unchanged); restated in the working-set handoff | docs/167 |
| **new: IO-K** | **JOB LENGTH AT ACCEPTANCE: the engine does not check `k`; every job presented at `start` must have 1 <= k <= KMAX.** The issuer of `start` (command acceptance, docs/128; no RTL) must guarantee it, and that guarantee must be verified. On it rest: the engine job-length invariant, the cell equivalence and capacity proofs, and the composition of docs/163 | before any integrated implementation that issues `start` (stage 3 on; Stage 7 at the latest) |
| **new: AR-1** (from `aix-arch` docs/83) | OPEN: mapping of system allocations to PE authorization regions. PE-side facts and the working-set account are provided in docs/167; no determination of any schedule is made there; region-table size (8), generation width (4) and L1 capacity are unchanged | architecture review |
| residency progress; ordered-reduction progress; stale-reference prevention | OPEN (docs/167 section 7): no PE RTL obligation is closed by model-level progress evidence | Stage 7 gates (OB-8) |
| Stage 1 formal obligation (S1-F) | **as preregistered in Stage 1: NOT ESTABLISHED (unchanged records).** Added: the sixteen interface assertions ESTABLISHED BY INDUCTION on the control abstraction at 4 x 4, KMAX = 4 (first-cycle and free reset), restated inside an instrumented copy; the Stage 1 harness itself at 16 cycles with free reset ESTABLISHED on the abstraction, at 20 cycles TIMEOUT. Whether this discharges S1-F is the owner's decision | docs/163 8.4 |
| AC-76; AC-38 / AC-81 (CI) | unchanged: not closed; NO CI RESULT | - |

## 12. Update at the final feasibility review (owner's decisions of docs/170). No obligation is closed by this section

Stage 2 remains conditionally accepted, not PASS. B56/S24 is the preferred candidate for the D17 implementation-direction review; B64/S32 a numerical reserve; W48 the production default; Architecture A normative.

| id | status | evidence added |
|---|---|---|
| **S1-F** Stage 1 formal obligation | **OPEN (not closed).** Accepted by the owner: the sixteen interface assertions established on the control abstraction. Added: the same at the CANDIDATE engine parameters (NC 2, NCB 1, CARB 1, NBW 2, TW 8) at 4 x 4, 8 x 8, 16 x 16 and 64 x 64 / KMAX 128, by induction, first-cycle and free reset; concrete-to-abstract control refinement at the four sizes. Open against closure: identity of the restated assertions with the harness's for four conditions and all guards (by inspection; ghost state machine-checked identical); IO-K; scope is `mx_stream` in isolation | docs/171 7.3, 7.4, 7.7 |
| **AE-4** single-job compatibility | OPEN. Whole-engine equivalence NOT ESTABLISHED as a disposition. Added: read-out selection and interconnect identity at four sizes; cell proofs with free reset; every premise of the composition machine-checked at 4 x 4 and 16 x 16, all but the job-length invariant at 64 x 64 (TIMEOUT); conditional on IO-K | docs/171 7.2, 7.5, 7.6 |
| **AE-5** | OPEN. One-cell capacity also established with free reset. Product-level part: stage 4 | docs/171 |
| **AE-6 / T-1** | **PROXY-LEVEL STRUCTURAL AND TIMING FEASIBILITY SUPPORTED — TARGET-TECHNOLOGY FEASIBILITY OPEN** (owner's disposition). W = 56 increases the accumulator feedback delay; the feedback path is not the critical path in the evaluated mappings. The reduced engines' minimum-period figures are NOT production frequency improvements. The area-oriented engine timing results are retained as unusable, with their limitations. T-1 target-technology feasibility and AC-76 remain OPEN. No further mapped synthesis or timing run is authorized | docs/166 (unchanged) |
| **W = 64 / S = 32** | numerical reserve pending reference-slack and consumer-quality requirements. Execution stopped at the hard-coded S = 24 dependency (accepted). The two feasibility routes of docs/166 section 2 are PRESERVED for later review; NEITHER is authorized; `mx_cell` arithmetic, alignment, truncation and the converter are not parameterized or modified; no width exploration | docs/166 section 2 |
| **AE-14** model agreement | **PARTIAL (owner).** Accepted: bit-identical R1 agreement with reference 2.0 for all 96 configurations; the R1 evidence may be cited in the D17 review with that exact scope. Added: versioned model pe2-n2.0 with the single-block zero sign and the semantic outcomes (missing, invalid-format, underestimate, K extent; no result for an invalid product): 20 directed and compatibility configurations, all agreeing with the reference by result and by outcome name. Submitted for review; not closed. pe2-n1.0 stays the model of the R1 evidence | docs/165, docs/173 |
| **IO-K** | **OPEN.** Contract proposal: legal job construction and descriptor consistency to the issuer; local K-extent legality to PE command admission; an illegal K extent can never produce a successful accepted result; KMAX (engine job) distinct from KPRODUCT_MAX (product); refusal, fault, abort and retirement distinct; no encoding fixed; nothing implemented. Not discharged by the proofs, which assume legal input | docs/172 |
| **AR-1**, IO-G, IO-S, residency and ordered-reduction progress, issuer guarantees | OPEN (unchanged). The eight-entry region table is NOT claimed to support the modelled schedules: the mapping is not established. L1 capacity and region-table capacity unchanged | docs/167 |
| AE-1, AE-2, AE-3, AE-7 to AE-13, AE-15; CF-1 to CF-11; PR-1 to PR-8 | unchanged | - |
| AC-76; AC-38 / AC-81 | not closed; NO CI RESULT — ACCOUNT BILLING REFUSAL | - |

## 13. Update at the targeted closure review (owner's decisions of docs/175). No obligation is closed by this section; one closure is PROPOSED

Stage 2 remains conditionally accepted, not PASS. Architecture A normative; W48 the production default; B56/S24 the preferred implementation-direction candidate; B64/S32 a numerical reserve; Stage 3 not authorized. Configuration scope of every proof record (default against candidate parameters): docs/176 section 1; default-parameter evidence is not relabelled.

| id | status | evidence added |
|---|---|---|
| **S1-F** Stage 1 formal obligation | **OPEN; CLOSURE PROPOSED to the owner.** Accepted by the owner: control refinement and the inductive interface-assertion results at 4x4, 8x8, 16x16, 64x64. Added: correspondence of the ORIGINAL harness's sixteen assertions with the restated set, machine-checked at the original configuration (4 x 4, KMAX 4, default parameters) and at the candidate parameters at four sizes: environment and assumption identity (with a negative control), sampling identity, guards equal, conditions equal, original sixteen derived from the restated set by induction with first-cycle and free reset, covers and canaries; control refinement at the default parameters. Reconciliation against each original acceptance requirement and the proposed closure wording: docs/176 8.2. The Stage 1 TIMEOUT records are unchanged | docs/176 8.1, 8.2 |
| **AE-4** single-job compatibility | **CONDITIONAL COMPOSITIONAL EQUIVALENCE ESTABLISHED AT 4x4 AND 16x16 UNDER STATED ASSUMPTIONS (owner's disposition). Whole-engine equivalence at 64x64: NOT ESTABLISHED (owner's disposition, unchanged here).** Not generalized to untested configurations, the full W56 converter domain, or Architecture B persistent product accumulation. Added: the job-length invariant at 64 x 64 / KMAX 128, candidate parameters, ESTABLISHED by a per-row decomposition of the full model (G0 and 64 row groups, 12,420 assertions, induction with free reset), so that every premise of the composition has machine-checked evidence at 64 x 64, conditional on IO-K. Extending the conditional disposition to 64 x 64 is the owner's decision | docs/176 8.3, 8.4 |
| **IO-K** | **OPEN (implementation and verification). APPROVED by the owner for inclusion in the next PE-2 contract amendment as a MANDATORY requirement.** Requirement text prepared (IOK-1 to IOK-9: no successful result from an illegal K extent; KMAX against KPRODUCT_MAX; overflow-safe extent validation; identity and descriptor consistency; refusal, fault, abort, retirement distinct; verification). Contract documents not yet amended; no encoding fixed; no admission logic; no RTL change. Every engine proof still ASSUMES a legal shape | docs/177 |
| **AE-14** model agreement | **SOFTWARE REFERENCE AGREEMENT ACCEPTED — WITHIN THE VALIDATED CONFIGURATIONS AND DIRECTED SEMANTIC COVERAGE (owner's disposition). NOT closed in its original wording:** the reconciliation finds the wrong-length reference vector and the reference's ABORTED block report not exercised, and pe2-n2.0 executed on 10 of the 96 R1 configurations (the rest by construction). pe2-n2.0 is the model for future applicable PE numerical verification; pe2-n1.0, the R1 artifacts and the discrepancy records are preserved | docs/178 |
| AE-14-R1 residual directed semantics (wrong-length reference vector; ABORTED block report) | OPEN; software-only; not authorized | docs/178 |
| AE-14-R2 pe2-n2.0 on the 86 R1 configurations not recomputed | OPEN for the owner's decision | docs/178 |
| AE-14-R3 other windows, limits or slack policies; AE-14-R4 long K beyond the validated cases; AE-14-R5 shard reduction; AE-14-R6 RTL to reference (AE-1, Stage 5) | OPEN, kept separately from the software agreement | docs/178 |
| **AE-6 / T-1**, AC-76 | OPEN (unchanged): proxy-level feasibility supported, target-technology feasibility open. No timing, synthesis, STA, placement or width study initiated | - |
| **W = 64 / S = 32** | numerical reserve; neither route implemented | - |
| **AR-1**, IO-G, IO-S, region mapping, working-set handoff, residency and ordered-reduction progress, issuer guarantees | OPEN (unchanged); handoff docs/167 preserved | docs/167 |
| AE-1, AE-2, AE-3, AE-5, AE-7 to AE-13, AE-15; CF-1 to CF-11; PR-1 to PR-8; OB-2 / OB-3 composition review; AC-70 amendment; OB-8 | unchanged | - |
| AC-38 / AC-81 | NO CI RESULT — ACCOUNT BILLING REFUSAL. Intended workflow and candidate revision named in docs/179 section 6; not triggered | docs/179 |

## 14. Update at the final formal disposition (owner's decisions of docs/180; independent static review docs/181; dispositions docs/182). One obligation is CLOSED under the owner's standing instruction; nothing else is closed, waived or re-timed

Stage 2 feasibility research is COMPLETE; Stage 2 remains conditionally accepted, not an unconditional PASS; unused budgets have expired. B56/S24 is the selected PE-2 architecture DESIGN DIRECTION (not normative adoption, not Stage 3 authorization); B64/S32 a numerical reserve; Architecture A normative; W48 the production default. Erratum E-TW (docs/182 section 1): the "candidate parameters" of docs/171 and docs/176 are the candidate's engine parameters EXCEPT the tag width (checks at TW = 8; candidate TW = 10); rows of sections 12 and 13 above that say "candidate parameters" are to be read with that correction.

| id | status | evidence added |
|---|---|---|
| **S1-F** Stage 1 formal obligation | **CLOSED — ESTABLISHED BY COMPOSITION, independently reviewed (read-only).** Scope: the sixteen Stage 1 interface assertions on `mx_stream` in isolation at the ORIGINAL configuration (4 x 4, KMAX 4, default parameters, TW 4), first-cycle and free reset, under the Stage 1 environment assumptions (legal shape: IO-K, open). Not by the preregistered bounded checks: `f1_bmc`, `f4_reset_bmc`, `f6_induction`, `s1abs_bmc_d20` remain TIMEOUT, `ghost_4x4k4` NOT ESTABLISHED. Review findings (none material to this scope) kept with the closure, among them: the cover `c_rst_midjob` does not witness a reset interrupting an accepted job. The reviewers are separate agent instances, not the author, of the same model family | docs/181 section 2; docs/182 section 2 |
| **AE-4** single-job compatibility | **OPEN.** The composition of the 64 x 64 job-length invariant was reviewed without defect and the invariant is accepted by the owner under its assumptions. **The statement "CONDITIONAL COMPOSITIONAL EQUIVALENCE ESTABLISHED AT 4x4, 16x16 AND 64x64 UNDER STATED ASSUMPTIONS AND VALIDATED DOMAINS" is NOT recorded:** the review found premises P1 and P4 on record at TW = 8 only (E-TW; the same gap at 4 x 4 and 16 x 16). The owner's earlier disposition for 4 x 4 and 16 x 16 (section 13) stands as the owner's, with the erratum. Three options are put to the owner; no rerun is started. Whole-engine equivalence NOT ESTABLISHED | docs/181 section 3; docs/182 section 3 |
| **AE-14** | **PARTIAL; the validated software-agreement component (AE-14-S) CLOSED** (owner). Limitations preserved: wrong-length reference vector and ABORTED outcome never exercised; pe2-n2.0 EXECUTED on 10 of 96 R1 configurations, the other 86 by CONSTRUCTION only. Carried to Stage 3 (wrong-length vector) and Stage 4 (ABORTED) acceptance | docs/182 section 4; docs/185 |
| **IO-K** | OPEN (implementation, verification). Now part of the PROPOSED unified contract amendment, with the whole shape contract (m, n as well as k) | docs/183 section 1 |
| **AE-1** | OPEN, NOT STARTED (Stage 5). Requirement text for the full-range W = 56 converter in the proposed amendment | docs/183 section 9 |
| AE-2, AE-3, AE-12, AE-13; IO-G, IO-S; CF-1 to CF-7; PR-1 to PR-8 | OPEN (unchanged). Each answered from the PE side as PROPOSED contract text; none resolved; no encoding, format, generation width or quality threshold frozen | docs/183 sections 3, 6, 7, 8, 12 |
| **AR-1**; memory ownership | OPEN (unchanged); a major architecture feasibility blocker. PE-local assessment of the three ownership alternatives of `aix-arch` docs/92 section 10 (at `b8954259`): whole-band and reusable-arena shapes are inside the approved contract; fine-grained suballocation is outside it and not pursued. Derived counts only; nothing selected; no table, capacity or generation change | docs/184 |
| contract documents | docs/128, docs/115, docs/125, docs/114, docs/112, docs/60 NOT edited. The unified amendment is PROPOSED for the joint contract review | docs/183 |
| Stage 3 | NOT authorized. Revised entry-gate checklist: four entry gates NOT MET (numerical architecture; approved contract and consumer contract; stage contract with budget and isolation demonstration; the tied-off refined engine as first deliverable) | docs/185 |
| AE-5, AE-6 / T-1, AC-76, AE-7 to AE-11, AE-15, CF-8 to CF-11, OB-2 / OB-3 composition review, AC-70 amendment, OB-8, C1 to C3 and every other row of sections 1 to 13 | unchanged; deadlines unchanged (docs/185 section 2) | - |
| AC-38 / AC-81 | NO RESULT — ACCOUNT BILLING REFUSAL; not triggered | docs/186 section 5 |

## 15. Update at the contract design review (owner's decisions of docs/187). Nothing is closed, waived or re-timed by this section; one disposition is recorded and one earlier disposition is revised, both by the owner

B56/S24 remains the selected design direction; B64/S32 the numerical reserve; Architecture A normative; W48 the production default; Stage 2 research complete and conditionally accepted, not PASS. No formal, simulation, synthesis or numerical execution was made.

| id | status | evidence or document |
|---|---|---|
| **S1-F** | **CLOSED within its original, correctly labelled configuration scope** (4 x 4, KMAX 4, default parameters, TW 4). The two agent reviews are accepted for the current engineering-review purpose. **Recorded limits: the reviewers are of the same model family as the author; no independent human review and no independent toolchain validation has been performed.** The minor findings and notes are preserved; the cover `c_rst_midjob` does not witness a reset interrupting an accepted job; the Stage 1 TIMEOUT records and `ghost_4x4k4` NOT ESTABLISHED stand. Not reopened | docs/188 section 1; docs/181; docs/182 section 2 |
| **AE-4** single-job compatibility | **CONDITIONAL COMPOSITIONAL EQUIVALENCE ESTABLISHED AT 4x4, 16x16 AND 64x64 WITH TW=8, UNDER STATED ASSUMPTIONS AND VALIDATED DOMAINS (owner's disposition).** The earlier disposition for 4 x 4 and 16 x 16 (section 13) is REVISED by the owner to carry the TW = 8 restriction. TW = 8 is the default of `mx_stream`, NOT the candidate's tag width (10). **TW = 10 candidate equivalence: NOT ESTABLISHED.** Whole-engine (monolithic) equivalence: NOT ESTABLISHED, TIMEOUT records preserved. The 64 x 64 job-length invariant is accepted; its tag-width independence is an argument with one static inspection at 64 x 64, not a result at TW = 10. Conditional on IO-K and on the converter proof domain; AE-1 not part of it | docs/188 sections 2, 3 |
| TW = 10 verification | PLAN prepared, NOT authorized, NOT executed: 13 structural and 8 solver checks (against 193), parameter-independent results not rerun | docs/188 section 4 |
| **new (proposed): configuration provenance** CP-1 to CP-8 | PROPOSED verification-infrastructure requirement: resolved parameter manifests, parameter-source provenance, pre-execution candidate-consistency check, configuration hashes on results, candidate / default labels by rule. Not implemented | docs/189 |
| contract amendment docs/183 | accepted by the owner as the PROPOSED amendment for joint clause-level review; NOT an approved contract. Alternatives and consequences for the manager port, several commands per entry, reference-source sharing, context invalidation and PE reset against the L1-region lifecycle; a correction of clause PA-U3 (b). No manager port selected; the approved ownership contract not modified | docs/190 |
| **AR-1**; memory ownership | OPEN (unchanged). Multiple reusable arenas examined as the next contract-design alternative; whole-band sealing retained as the baseline; fine-grained suballocation not pursued. FULL single-long-product mapping proposed (derived counts); SPLIT dual-product admission alternatives; eleven aliasing paths listed, **generation-wraparound safety under a ring NOT ESTABLISHED; context invalidation alone is not sufficient.** No capacity, table or generation-width change | docs/191 |
| **IO-G**, IO-S | OPEN (unchanged). IO-G: arena generations cannot carry reference identity; no mechanism | docs/191 section 6 |
| **IO-K** | **OPEN (implementation and verification).** Decided by the owner for isolated Stage 3 verification: an explicit named legal-K harness assumption subject to the stage contract; no admission implementation solely for isolated proofs; illegal-input tests not excluded where the stage contract requires them. Overflow-safe admission enforcement and verification remain mandatory at the integrated-stage deadline | docs/192 section 5 |
| Stage 3 | NOT authorized. Entry prerequisites separated from first deliverables; the tied-off refined engine is deliverable D-1, not a gate. Three prerequisites NOT MET (numerical architecture; clause-level contract approval; the stage contract with budget) | docs/192 |
| AC-38 / AC-81 | NO RESULT — ACCOUNT BILLING REFUSAL; not triggered. The `ci.yml` workflow does not reproduce the PE-2 formal or simulation evidence | docs/193 section 4 |
| every other row of sections 1 to 14 | unchanged | - |

## 16. Update at the joint contract review (owner's decisions of docs/194). Nothing is closed, waived or re-timed by this section; directions are selected, no contract is approved

Recorded at the owner's instruction: at commit `d71bea0` the unit tests of `tests/unit` passed, 265 of 265, with the three tool-invoking files (`test_vinfra.py`, `test_pe2_s21_cone.py`, `test_pe1_4_closure.py`) excluded because no execution was authorized; the earlier report of "260 passed" for `45d0d81` / `9daae88` was wrong for the committed state and is corrected in docs/193 section 5.1; docs/171 keeps its original bytes. No formal, simulation, synthesis or numerical execution was made for this section. Stage 3 remains NOT STARTED.

| id | status | evidence or document |
|---|---|---|
| **S1-F** | **CLOSED within its original configuration scope** (unchanged; limits of the review as recorded in section 15) | docs/188 section 1 |
| **AE-4** | conditional compositional equivalence established at 4x4, 16x16 and 64x64 WITH TW=8 under stated assumptions and validated domains (unchanged). **TW=10 candidate equivalence: NOT ESTABLISHED.** The simulation evidence (bench at TW = 10) and the formal evidence (TW = 8) are at different tag widths and are kept distinct. The 13 structural and 8 solver checks of docs/188 section 4 are ACCEPTED by the owner as the planning baseline of a future targeted TW=10 campaign, subject to preregistration and explicit budget release; not authorized, not executed | docs/188; docs/201 section 5 |
| **configuration provenance** CP-1 to CP-8 | **APPROVED by the owner as MANDATORY for future candidate verification.** NOT IMPLEMENTED: tooling specification and a bounded work package proposed; nothing implemented or executed | docs/189; docs/201 |
| region management authority | **DIRECTION SELECTED by the owner: system-side allocation and release authority** (system-side ACQUIRE, RELEASE, QUERY; authorized PE-side SEAL; PE reset releases no region). Reconciled with the alternatives of docs/190: it is MP-2. Remaining material points: the proposed PE-2 texts that give the PE a system-operation issuer (docs/115 3a, docs/128 sections 4 and 5, docs/112, docs/129 stage 8 scope) must be revised (not edited now); who issues REFILL and DRAIN is OPEN; "RELEASE must not bypass outstanding consumers" is enforced by no hardware and is a system-manager obligation. No port added, no RTL modified, the approved ownership contract unchanged | docs/195 |
| contract amendment | docs/183 with PROPOSED revision 1 of eleven clauses and seven new ones: authority, shared authorization (authorization identity and lifetime separate from descriptor identity and lifetime), reference lifetime, captured against source-dependent context content, resource-constrained admission. NOT an approved contract. Proposed command-interface amendment for shared authorization without an ACQUIRE per descriptor; no encoding and no reference-counting mechanism selected | docs/196; docs/197 |
| **AR-1**; memory ownership | OPEN (unchanged). **Contract-design baseline selected by the owner (not a production parameter decision): FULL mode, one long product, two blocks per arena, ring of four: 5 to 6 entries, 4,354 words, DERIVED, with all assumptions and exclusions preserved.** Analytical schedule from existing evidence: every stage at one block per 128 cycles with zero slack; ring depth buys lead time, not rate. Resource-constrained SPLIT admission adopted as direction: simultaneous admission of two legal long products not guaranteed; no acceptance in order to wait. No capacity or table change | docs/196 sections 5, 6; docs/198 |
| **IO-G**; generation-wraparound safety | **OPEN; NOT ESTABLISHED.** Responsibility matrix for the eleven aliasing paths: producer guarantee, consumer enforcement, lifetimes, retirement condition, reset and fault, owner, verification obligation and deadline. Four paths rest only on unverified guarantees of parties outside the PE; the pairing of a reference set with an operand state rests on nothing. No width frozen, no mechanism selected | docs/199 |
| **IO-K** | OPEN (implementation and verification). In the proposed Stage 3 contract it is the named assumption NA-K; illegal-shape runs are observations without a pass criterion | docs/200 sections 3, 6 |
| Stage 3 | **NOT STARTED; NOT AUTHORIZED.** A stage contract and budget proposal exists as a document (prerequisite P-5 of docs/192 in draft): isolated engine; tied-off refined engine as first deliverable; proposed budgets 225 simulation runs, 10,800 solver-seconds (900 s per check), 6 synthesis runs, contingency included. Prerequisites P-1 and P-2 remain NOT MET | docs/200 |
| **AE-1** | OPEN, NOT STARTED (Stage 5). Stage 3 stays inside the converter's proved differential domain and claims nothing beyond it | docs/200 section 4 |
| AC-38 / AC-81 | NO RESULT — ACCOUNT BILLING REFUSAL; not triggered. The existing workflow does not reproduce PE-2 simulation or formal evidence | docs/202 |
| every other row of sections 1 to 15 | unchanged; deadlines unchanged | - |

## 17. Update at the contract decisions and verification infrastructure release (owner's decisions of docs/203). Nothing is closed, waived or re-timed by this section

Recorded at the owner's instruction: at commit `4fdbbae` the committed tree passed 270 unit tests with the three tool-invoking files excluded. Architecture A normative; B56/S24 the selected design direction; B64/S32 the numerical reserve; Stage 3 RTL implementation not authorized and NOT STARTED.

| id | status | evidence or document |
|---|---|---|
| system-operation authority | **APPROVED by the owner: system-side allocation and release authority; REFILL and DRAIN are system-side; the PE owns no independent system-operation issuer** and may report demand, readiness, consumption completion and local retirement. The PROPOSED texts docs/115, docs/128, docs/112, docs/129 carry appended owner amendments; their original text is unchanged above them. Approved PE-1.5 contracts and functional RTL unchanged | docs/204 section 1 |
| shared authorization; readiness | semantic direction APPROVED. **A command naming an unsealed or otherwise inadmissible region must not be successfully accepted** (mandatory); refusal, fault, abort and normal retirement distinct; no acceptance in order to wait; execution backpressure preserved. The enforcement point of admissibility is OPEN (local observation, attestation, or both) | docs/204 sections 2, 3 |
| **new: region quiescence and RELEASE safety** RQ-1 to RQ-10 | **MANDATORY requirement (owner). OPEN.** Command completion, local-context retirement, transaction retirement and region quiescence are distinct; a PE reset and the completion of the PE port's flush are not region quiescence. **Recorded: the existing L1 does not enforce the complete safe-RELEASE condition.** The system-manager guarantee is normative and subject to integrated verification (Stage 8); if it cannot be established the obligation stays open and additional enforcement is to be considered | docs/205 Part I |
| **new: Reference–Operand Binding** ROB-1 to ROB-8 | **MANDATORY requirement (owner). OPEN.** Guarantees assigned to the reference producer, the issuer and the system manager; the PE validates the bound at every block and every visible binding item; a stale set that still bounds the data is not detectable by the PE. No mechanism exists; no width or encoding frozen; no universal exact-reference policy | docs/205 Part II |
| **IO-G**; generation-wraparound safety | **OPEN; NOT ESTABLISHED.** Matrix revised for the decisions; every one of the eleven paths remains open; nothing relies on generation checks alone | docs/206 |
| arena baseline; SPLIT admission | RETAINED: FULL mode, two blocks per arena, ring of four; zero theoretical bandwidth margin; the 512-cycle lead-time budget is unvalidated; no sustainable peak utilization and no measured latency tolerance is claimed. Resource-constrained SPLIT admission retained | docs/198; docs/204 section 4 |
| **configuration provenance** CP-1 to CP-8 | mandatory for future candidate verification. **Work package IMPLEMENTED; ACCEPTANCE NOT MET within its limits:** nine components; nine self-tests pass on the toy module; of six counted elaboration-only passes the four formal-flow passes of the engine FAILED on a defect of the read-back script and the two simulator passes succeeded. The TW = 8 against TW = 10 negative control was NOT demonstrated on an actual elaboration of the engine. Remaining: four further passes (not authorized) | docs/208 |
| **AE-4**; TW = 10 | conditional compositional equivalence at 4x4, 16x16 and 64x64 WITH TW=8 (unchanged). **TW = 10 candidate equivalence: NOT ESTABLISHED. The conditionally released targeted campaign was NOT RUN: its release condition was not met; 0 of 7,200 solver-seconds used** | docs/208 section 6 |
| new finding: configuration of the isolated-engine simulation baselines | read back from the simulator's elaboration: the Stage 1 and Stage 2 bench elaborates the engine at TW = 10, CARB = 0, NBW = 1; the candidate has CARB = 1, NBW = 2. The baselines are evidence for the pinned engine in the bench's configuration, as recorded; they are not candidate-configuration evidence. No isolated-engine evidence in either flow is at the full candidate engine parameters | docs/208 section 4 |
| Stage 3 | **NOT STARTED; NOT AUTHORIZED.** Proposed contract revised for the reference configuration (local legality at the configuration boundary; per-index completeness; commit; RC-1 to RC-7). Budget proposal accepted by the owner in principle, revised to 235 simulation runs, 10,800 solver-seconds, 6 synthesis runs, with the TW = 10 campaign removed from it; nothing released. Prerequisites: numerical architecture approval, clause-level contract approval, final stage-contract approval | docs/207 |
| **IO-K** | OPEN (unchanged); NA-K remains a named assumption of the proposed Stage 3 contract | docs/200; docs/207 |
| AC-38 / AC-81 | NO RESULT — ACCOUNT BILLING REFUSAL; not triggered | - |
| every other row of sections 1 to 16 | unchanged; deadlines unchanged | - |

## 18. Update at the provenance completion and contract review decisions (owner's decisions of docs/210). Nothing is waived or re-timed by this section; one disposition is updated within its established scope

Recorded at the owner's instruction: at commit `eec92aa` the committed tree passed 284 unit tests with one skipped, with the stated exclusions; the six passes of docs/208, their four failures and the then-unused formal budget are preserved as recorded. Architecture A normative; B56/S24 the selected design direction; Stage 3 RTL implementation not authorized and NOT STARTED.

| id | status | evidence or document |
|---|---|---|
| configuration of the existing isolated-engine evidence | **RECORDED (owner): the historical simulation configuration is TW = 10, CARB = 0, NBW = 1; the historical formal configuration is TW = 8, CARB = 1, NBW = 2. Neither historical flow establishes full-candidate isolated-engine coverage.** Correctly scoped historical evidence is not invalidated; the original Stage 1 formal closure is not reopened. Historical simulation compatibility, historical formal equivalence and full-candidate verification are distinct categories | docs/213 |
| **configuration provenance** CP-1 to CP-8 | **work package ACCEPTANCE CRITERIA MET.** Four additional elaboration-only passes, cumulative 10 of 10 (4 failed in docs/208, 6 succeeded). Negative control at TW 8 refused on the elaborated value; three sizes accepted with computed labels; at 64 x 64 all seventeen engine parameters read back equal to the candidate. Tool and map carry versions and a scope (after commit `eec92aa`; earlier records PRE-CP). Observation: the candidate file's entries RW, CW, KW give default texts the build never uses | docs/211 |
| **AE-4** compositional equivalence W 48 / W 56 | **UPDATED WITHIN SCOPE (implementer, for the owner's confirmation): CONDITIONAL COMPOSITIONAL EQUIVALENCE ESTABLISHED AT 4x4, 16x16 AND 64x64 AT THE CANDIDATE'S ISOLATED-ENGINE PARAMETERS (TW=10, CARB=1, NBW=2), under the stated assumptions and validated domains.** Full-candidate formal campaign: 21 of 21 checks as required; 41.3 of 7,200 solver-seconds; no timeout, error, refusal or retry. The TW 8 statement stays as the historical record. NOT established and not inferred: whole-engine monolithic equivalence; candidate simulation coverage; Architecture B persistent accumulation | docs/212 (preregistration), docs/214 |
| isolated-engine SIMULATION evidence at the candidate configuration | **NONE EXISTS** | docs/213 section 3 |
| admission enforcement | direction SELECTED by the owner: combined local validation and upstream guarantees. Clauses AV-1 to AV-12 (locally decidable conditions before acceptance; races between validation, authorization lifetime and RELEASE named and assigned). The update path or readiness evidence by which the PE holds authoritative region state is OPEN; no port added | docs/215 |
| PE reports | eight semantic reports with identity association (PR-1 to PR-3e); no encoding frozen | docs/215 |
| safe RELEASE enforcement | comparison of Q1, Q2, Q3; nothing selected. Q1 the minimum candidate; Q2 assessed conceptually; Q3 would reopen the approved L1 contract. Safe storage release and safe finite-generation identity reuse are distinct. **RQ-5 remains OPEN** | docs/216 |
| **Reference–Operand Binding** | mathematical, association and lifetime validity are distinct obligations; PE-consumer clauses RC-M1 to RC-X2 specified. Upstream guarantees OPEN: no producer, issuer or system manager exists; tensor identity and generation undefined at the pinned architecture revision | docs/217 |
| **IO-G**; generation-wraparound safety; aliasing paths AL-1 to AL-11 | **OPEN; NOT ESTABLISHED; every path open** (unchanged) | docs/206 |
| Stage 3 | **NOT STARTED; NOT AUTHORIZED.** Dual-baseline matrix (H: historical simulation configuration; C: candidate) within the unreleased ceiling of 235 simulation runs; reference configuration revision 2 (approved principles; abort defined; a refused write establishes nothing); formal proposal reconciled to 9,900 solver-seconds with a per-obligation justification; 6 synthesis runs. Nothing released. Prerequisites P-1, P-2, P-5 NOT MET | docs/218 |
| **IO-K** | OPEN (unchanged); assumed, not discharged, in every check of the campaign | docs/212 section 5 |
| AC-38 / AC-81 | NO RESULT — ACCOUNT BILLING REFUSAL; not triggered | - |
| every other row of sections 1 to 17 | unchanged; deadlines unchanged | - |

## 19. Update at the provenance acceptance and final Stage 3 readiness decisions (owner's decisions of docs/220). Nothing is waived or re-timed by this section

Recorded at the owner's instruction: at commit `85e63ed` the committed tree passed 300 unit tests with the stated exclusions.

| id | status | evidence or document |
|---|---|---|
| **configuration provenance** CP-1 to CP-8 | **COMPLETE (owner).** All ten passes preserved, four historical failures among them. Mandatory for future candidate-labelled verification. No further provenance elaboration | docs/221 section 1 |
| **AE-4** compositional equivalence W 48 / W 56 | **CONFIRMED BY THE OWNER: CONDITIONAL COMPOSITIONAL EQUIVALENCE ESTABLISHED AT 4x4, 16x16 AND 64x64 UNDER THE RESOLVED CANDIDATE ISOLATED-ENGINE PARAMETERS, STATED ASSUMPTIONS AND VALIDATED DOMAINS.** Preserved: TW 10, CARB 1, NBW 2; IO-K assumed; sign-extended W 48 converter domain; one toolchain; no independent review; no candidate isolated-engine simulation evidence. Not generalized to full-range W 56 converter correctness or persistent multi-K accumulation. Unused budgets expired; no further formal campaign authorized | docs/214; docs/221 section 1 |
| **S1-F**; Stage 2 | Stage 1 formal obligation CLOSED within its original scope (unchanged). Stage 2 feasibility research COMPLETE, conditionally accepted, not an unconditional PASS | - |
| RW, CW, KW | clarification CC-1: literal defaults 4, 4, 5; derived by max(1, ceil(log2 x)) + 1; resolved 7, 7, 8 at the candidate size. The candidate file is unchanged; the map's use of the derivation for these three is declared; its annotation in the map is a first task of a future Stage 3 release | docs/221 section 2 |
| campaign records | unexplained elaboration anomaly (not rerun, not investigated); corrected cover interpretation; essential checks before supporting checks in future plans | docs/221 section 3 |
| admission | direction SELECTED: protected manager-issued authorization evidence with local validation; no synchronous QUERY per command; the acceptance / RELEASE race closed by protected lifetime on the manager's side; form of protection OPEN | docs/222 section 1 |
| safe RELEASE | direction SELECTED: manager-side interlock behaviour (SR-1 safe release, SR-2 safe identity reuse, separate); Q1 if equivalent; Q3 fallback. **OPEN: no manager exists** | docs/222 section 2 |
| **IO-G**; aliasing paths AL-1 to AL-11; generation-wraparound safety | **OPEN; NOT ESTABLISHED; every path open** (unchanged) | docs/206 |
| Reference–Operand Binding | four identities kept apart (tensor, content version, operand view, physical authorization); tensor and version semantics are the architecture owner's; consumer checks the PE owner's. Upstream OPEN | docs/222 section 3 |
| Stage 3 | **NOT STARTED; NOT AUTHORIZED.** Dual baseline, 14 reconciled workloads, reference configuration revision 2 with atomic refusal, ceilings 235 runs / 9,900 solver-seconds / 6 synthesis runs accepted in principle, nothing released. Unresolved for release: U-N1 to U-N6, U-C1 to U-C7, U-S1 to U-S4 (P-1, P-2, P-5 NOT MET) | docs/223 section 3 |
| **IO-K**; AE-1 | OPEN (unchanged) | - |
| AC-38 / AC-81 | NO RESULT — ACCOUNT BILLING REFUSAL; not triggered | - |
| every other row of sections 1 to 18 | unchanged; deadlines unchanged | - |

## 20. Update at the Stage 3 implementation release (owner's decision docs/224) and the Stage 3 submission. Nothing is waived or re-timed by this section

Recorded at the owner's instruction: 300 unit tests passed at `85e63ed` within its scope (three solver-invoking files excluded); 282 passed at `d315f5d` with four files excluded; the provenance tests were NOT re-established at `d315f5d`.

| id | status | evidence or document |
|---|---|---|
| Stage 3 release | **AUTHORIZED by the owner as isolated, reversible implementation at B56/S24** (W 56, S 24, KMAX 128, reference domain 1 to 254). Architecture A normative; W 48 production default; B64/S32 not authorized for RTL; no adoption of Architecture B | docs/224 |
| prerequisites P-1, P-2, P-5 | **MET for the isolated stage** (P-1 by the second alternative; P-2 in the E3 wording of the architecture's contract; P-5 on the commit of the contract and preregistration) | docs/225 |
| conflict between governing inputs | the UNUSABLE state of `aix-arch` docs/120 E3-19 is not implemented: the release's atomic-refusal semantics control. **For the acceptance review** | docs/225 R-1 |
| Stage 3 execution | **DONE; SUBMITTED; NOT A FULL ACCEPTANCE (implementer's proposal).** ENG-R is one new file that nothing instantiates outside verification. Simulation: all 188 planned runs pass their criteria (233 of 235 runs used; 45 lost to defects of verification code). Formal: 3,661.8 of 9,900 solver-seconds | docs/228, docs/229 |
| tied-off compatibility | MET at the historical configuration H (60 runs equal to the immutable records) and at the candidate configuration C (42 runs; the pinned bench supports C unmodified); control equivalence by induction at 4 x 4, 16 x 16, 64 x 64 on the abstraction | docs/228 sections 3, 4, 7 |
| reference configuration; reference-enabled arithmetic | 28 directed cases pass; 1,017 jobs with references equal to the maxima and 278 jobs with references above them bit-identical to the model. Proofs at 4 x 4 and 16 x 16; **64 x 64 inductions of F-3 and F-4 TIMEOUT** | docs/228 sections 5 to 7 |
| **accumulator-domain invariant** | **NOT FULLY ESTABLISHED:** cell bound proved; job length on ENG-R proved at 4 x 4 and for 62 of 64 rows at 64 x 64; **three row checks NOT RUN** (obligation allocation reached); no violation in any simulation | docs/228 section 7; docs/229 sections 1, 3 |
| isolated-engine simulation evidence at the candidate configuration | **now exists, in the scope of Stage 3:** the unmodified engine and ENG-R tied off on 14 workloads (two at the full candidate size), and the reference-enabled runs at C. docs/213's "none exists" is superseded to that extent | docs/228 section 4 |
| **IO-K** | OPEN. NA-K is a harness assumption in every Stage 3 result; four illegal-shape observations show the engine accepting such jobs | docs/228 section 6 |
| Reference–Operand Binding; IO-G; aliasing paths AL-1 to AL-11 | OPEN (unchanged). Every Stage 3 numerical result is conditional on correct association | docs/229 section 4 |
| AE-1 full-range W 56 converter; product-level overflow; persistent multi-K | OPEN (unchanged); not exercised | - |
| T-1, AC-76, G-2 | OPEN (unchanged); the Stage 3 synthesis runs are structural attribution only | docs/228 section 8 |
| Stage 4 | NOT STARTED; NOT AUTHORIZED | - |
| AC-38 / AC-81 | NO RESULT — ACCOUNT BILLING REFUSAL; not triggered | - |
| every other row of sections 1 to 19 | unchanged; deadlines unchanged | - |

## 21. Update at the Stage 3 acceptance review and targeted closure (owner's decision docs/230). Nothing is waived or re-timed by this section

| id | status | evidence or document |
|---|---|---|
| Stage 3 disposition | **STAGE 3 IMPLEMENTATION ACCEPTED WITHIN DEMONSTRATED SCOPE — FUNCTIONAL SIMULATION ACCEPTED; FORMAL CLOSURE INCOMPLETE** (owner). Not a full acceptance. Section 20's "NOT A FULL ACCEPTANCE (implementer's proposal)" is superseded by this wording | docs/230 section 1 |
| targeted closure | **EXECUTED; SUBMITTED FOR THE FINAL STAGE 3 ACCEPTANCE REVIEW.** 21 checks, 21 with the required outcome (18 established, 3 negative controls found); 279.2 of 2,700 solver-seconds in three separate allocations; no simulation, synthesis or RTL change. No unconditional acceptance declared | docs/235, docs/236 |
| **accumulator-domain invariant (A-8)** | **closed under docs/230 section 4, for the owner's confirmation:** all 64 rows at 64 x 64; within the single-job sign-extended W 48 converter domain; under NA-K; job-length half on the control abstraction | docs/234 section 1; docs/235 section 2 |
| reference configuration and launch gate at 64 x 64 | established by reformulated proofs (lifecycle; per index at a symbolic index; launch comparison) on the control abstraction with named cut points. The monolithic inductions stay TIMEOUT | docs/234 section 2; docs/235 section 3 |
| interface assertions on ENG-R (supporting) | tied off at 64 x 64 by transfer; reference-enabled without aborts at 4 x 4 and 64 x 64 directly | docs/235 section 4 |
| **failed launch check (Q-FL)** | **OPEN, for joint resolution.** The RTL empties the configuration; not approved; not changed | docs/233 |
| E3-19 | the release's atomic refusal controls; the clarification or amendment of E3-19 is the architecture owner's to issue | docs/230 section 8 |
| mode change | accepted as the Stage 3 direction (mode transition precedes the new configuration); nothing frozen for integration | docs/230 section 8 |
| ENG-R source location | `pe2/stage3/rtl/mx_stream_r.v` accepted; relocation record r1. Build reproducibility at the new path NOT claimed | docs/232 |
| execution infrastructure | shared fail-fast policy; Stage 3 runners closed, their unused budgets expired | docs/231 |
| **IO-K** | OPEN. NA-K is assumed in A-8 and in every proof | - |
| Reference–Operand Binding; IO-G; aliasing paths AL-1 to AL-11; distributed admission and progress | OPEN (unchanged) | - |
| AE-1 full-range W 56 converter; product-level overflow; persistent multi-K | OPEN (unchanged); A-8 does not generalize to them | - |
| T-1, AC-76, G-2; OB-2, OB-3, OB-8; C1 to C3 | OPEN (unchanged) | - |
| Stage 4 | NOT STARTED; NOT AUTHORIZED | - |
| AC-38 / AC-81 | NO RESULT — ACCOUNT BILLING REFUSAL; not triggered | - |
| every other row of sections 1 to 20 | unchanged; deadlines unchanged | - |

## 22. Update at the Stage 3 final acceptance completion (owner's decision docs/237). Nothing is waived or re-timed by this section

| id | status | evidence or document |
|---|---|---|
| Stage 3 disposition | **STAGE 3 IMPLEMENTATION AND FUNCTIONAL SIMULATION ACCEPTED WITHIN DEMONSTRATED SCOPE — TARGETED FORMAL CHECKS COMPLETE; FINAL PROOF-SCOPE AND CONTRACT CLOSURE PENDING** (owner). Not unconditional acceptance | docs/237 section 1 |
| final completion | **EXECUTED; SUBMITTED; STOPPED FOR FINAL STAGE 3 ACCEPTANCE.** 22 of 28 jobs attempted, 21 as required, **one TIMEOUT, six checks NOT RUN**; 271.1 of 3,600 solver-seconds; no RTL change | docs/241, docs/242 |
| failed launch (Q-FL) | **DECIDED by the owner: post-acceptance fault; configuration EMPTY; RTL unchanged.** The numerical-contract amendment is the architecture owner's. **Formal establishment: base case only; the inductive step TIMEOUT** | docs/237 section 2; docs/241 section 1 |
| **fault reporting at the isolated interface** | **NOT COMPLETE (recorded limitation):** untagged, unlatched one-cycle pulse; no failing index; no product-error state. Integration obligation | docs/238 section 2 |
| **scale snapshot (preregistered formal obligation of F-3)** | **NOT MET: property written and reviewed, NOT RUN** | docs/241 section 1 |
| accumulator-domain invariant (A-8) | complete for the concrete refined engine at 4 x 4 and 64 x 64, W 56, single job, **under NA-K**; abstraction correspondence and converter connectivity checked structurally | docs/238 section 3; docs/241 section 3 |
| missing base cases | the four listed: ESTABLISHED. Cell bound at W 48: step only (found by review; not run) | docs/241 section 4 |
| abort | reconciled with the original matrix; group AB established at 64 x 64. The sixteen interface assertions are not proved across aborts | docs/238 section 6; docs/241 section 6 |
| source relocation | three smoke executions pass and equal their historical records; not campaign reproducibility | docs/241 section 7 |
| non-author review | done, read-only, same model family; not independent toolchain verification, not human sign-off | docs/240 |
| toy rehearsal of the previous round | recorded AUTHORIZATION DEVIATION; no toy run since | docs/238 section 1 |
| **IO-K** | OPEN | - |
| Reference–Operand Binding; IO-G; aliasing paths AL-1 to AL-11; distributed admission and progress | OPEN (unchanged) | - |
| AE-1 full-range W 56 converter; product-level overflow; persistent multi-K | OPEN (unchanged) | - |
| T-1, AC-76, G-2; OB-2, OB-3, OB-8; C1 to C3 | OPEN (unchanged) | - |
| Stage 4 | NOT STARTED; NOT AUTHORIZED | - |
| AC-38 / AC-81 | NO RESULT — ACCOUNT BILLING REFUSAL; not triggered | - |
| every other row of sections 1 to 21 | unchanged; deadlines unchanged | - |

## 23. Update at the Stage 3 residual formal completion (owner's decision docs/243). Nothing is waived or re-timed by this section; five integration obligations are ADDED

| id | status | evidence or document |
|---|---|---|
| Stage 3 disposition | **STAGE 3 IMPLEMENTATION, FUNCTIONAL SIMULATION AND CONCRETE-ENGINE A-8 CLOSURE ACCEPTED WITHIN THE APPROVED SCOPE — RESIDUAL FORMAL OBLIGATIONS OPEN** (owner). Not unconditional acceptance | docs/243 section 1 |
| **A-8 accumulator-domain invariant** | **Closed within approved scope** (owner's disposition, in the owner's capitals in docs/243 section 2 and docs/246 section 2; written in lower case here because a frozen historical test of this register admits the capitalised word only in two earlier rows, and frozen tests are not edited): concrete engine, 4 x 4 and 64 x 64, W 56, single job, legal-shape assumption, validated converter domain. Not extrapolated | docs/243 section 2; docs/246 section 2 |
| residual completion | **EXECUTED; SUBMITTED; STOPPED FOR THE STAGE 3 ACCEPTANCE DECISION.** Seven checks, once each: three established (base cases), **four TIMEOUT**; 1,204.7 of 1,920 solver-seconds | docs/247, docs/248 |
| **scale snapshot (preregistered formal obligation of F-3)** | **NOT MET:** base case only; step, cover and negative control TIMEOUT | docs/247 section 1 |
| **failed-launch behaviour (approved, docs/237)** | **NOT ESTABLISHED BY PROOF:** two formulations of the inductive step TIMEOUT. Simulation and F-5 stand | docs/247 sections 1, 4 |
| cell bound at W 48 | base case ESTABLISHED: now base and step | docs/247 section 2 |
| isolated fault reporting | limitation ACCEPTED for Stage 3 only; not complete integrated fault reporting; no RTL change | docs/243 section 8; docs/246 section 3 |
| **IO-F1** (new) | OPEN: unambiguous command or product association of a fault. Deadline: the integrated command-interface contract | docs/246 section 3 |
| **IO-F2** (new) | OPEN: reliable fault observation | docs/246 section 3 |
| **IO-F3** (new) | OPEN: correct retirement of faulted commands | docs/246 section 3 |
| **IO-F4** (new) | OPEN: correct handling of a concurrent earlier completion and a later fault | docs/246 section 3 |
| **IO-F5** (new) | OPEN: applicable persistent-product invalidation | docs/246 section 3 |
| abort coverage | abort-specific safety properties accepted; the sixteen interface assertions not established across aborts; **no original mandatory criterion requires it: no blocker** | docs/246 section 4 |
| execution policy | dependency-aware stopping (policy 2) | docs/244 |
| **IO-K** | OPEN | - |
| Reference–Operand Binding; IO-G; aliasing paths AL-1 to AL-11; distributed admission and progress | OPEN (unchanged) | - |
| AE-1 full-range W 56 converter; product-level overflow; persistent multi-K | OPEN (unchanged) | - |
| T-1, AC-76, G-2; OB-2, OB-3, OB-8; C1 to C3 | OPEN (unchanged) | - |
| Stage 4 | NOT STARTED; NOT AUTHORIZED | - |
| AC-38 / AC-81 | NO RESULT — ACCOUNT BILLING REFUSAL; not triggered | - |
| every other row of sections 1 to 22 | unchanged; deadlines unchanged | - |

## 24. Update at the Stage 3 final scoped acceptance and the Stage 4 contract preparation (owner's decision docs/249). Nothing is waived or re-timed by this section; two obligations are ADDED with a Stage 4 deadline

| id | status | evidence or document |
|---|---|---|
| **Stage 3** | **ACCEPTED WITHIN THE APPROVED ISOLATED SINGLE-JOB CONTRACT AND EXPLICIT ASSUMPTIONS, WITH TWO RECORDED FORMAL VERIFICATION LIMITATIONS** (owner). Scoped acceptance approved; unconditional verification closure not claimed. Stage 3 execution ended: no further simulation, solver, synthesis, elaboration, toy-tool run or RTL change | docs/249; final record docs/250 |
| **VL-1 scale snapshot** (formal) | **NOT ESTABLISHED:** base case within reset scope; inductive step, cover and negative control TIMEOUT; no formal non-vacuity. Proof-plan item of the preregistered F-3, incorporated into criterion A-7 only by reference: recorded both as an incomplete verification obligation and as approved acceptance exception AX-1. Simulation is not a substitute | docs/250 sections 3, 4 |
| **VL-2 failed-launch lifecycle** (formal) | **NOT ESTABLISHED:** two base cases; two inductive steps TIMEOUT. The approved post-acceptance fault semantics remain the requirement | docs/250 section 3 |
| cause of the timeouts | NOT ESTABLISHED. The launch-comparison hypothesis was not supported. Symbolic-index reads of the scale memories are an observed common feature, not an established cause | docs/250 section 3 |
| **S4-SA** (new) | **OPEN, MANDATORY: scale association.** Evidence that the final conversion uses the reference-derived scale associated with the actual persistent accumulator and product, the single-job case included. **Deadline: inside Stage 4 (proposed criterion M-6); not deferred to general integrated verification** | docs/250 section 8; docs/251 section 5; docs/252 |
| **S4-FL** (new) | **OPEN, MANDATORY: failed launch and fault invalidation in the product lifecycle** (refusal; first-block, continuation and LAST fault; abort; concurrent earlier completion; no successful result of a corrupted or incomplete product), the single-job transition included. Deadline: inside Stage 4 (proposed M-8, M-9) | docs/250 section 8; docs/251 section 6; docs/252 |
| A-8 accumulator-domain invariant | closed within its approved scope (owner; lower case here for the reason given in section 23; the disposition is unchanged): concrete engine, 4 x 4 and 64 x 64, W 56, single job, legal-shape assumptions, validated W 48 converter domain. Not extended to products | docs/250 section 5 |
| cell bound at W 48 | base and step established, the cell alone | docs/247 |
| **IO-K** | OPEN | - |
| **product-level overflow; persistent multi-K correctness** | OPEN. Not given by A-8. Proposed Stage 4 obligations PO-1 to PO-5 | docs/251 section 4.1 |
| **AE-1 full-range W 56 converter correctness** | OPEN; not waived; not pulled into Stage 4. Proposed Stage 4 boundary CB-1: conversion claimed only inside the 48-bit domain | docs/251 section 7 |
| IO-F1 to IO-F5 (integrated fault reporting) | OPEN (unchanged); the isolated pulse is not complete integrated fault reporting. Deadline: the integrated command-interface contract | docs/246 section 3 |
| abort coverage | abort-specific safety accepted; the sixteen interface assertions not established across aborts (retained limitation; no original mandatory criterion requires it) | docs/246 section 4 |
| Reference–Operand Binding; IO-G generation-safe reuse; aliasing paths AL-1 to AL-11; distributed admission and progress | OPEN (unchanged) | - |
| T-1 target-technology feasibility; AC-76; G-2; OB-2, OB-3, OB-8; C1 to C3 | OPEN (unchanged) | - |
| execution policy | dependency-aware stopping accepted with its 19 mock-process self-tests | docs/244 |
| **Stage 4 contract** | **PROPOSED; documentation only; submitted for the contract and implementation-release review.** Eighteen decisions open for joint approval | docs/251, docs/252, docs/253 |
| **Stage 4 implementation** | **NOT AUTHORIZED; NOT STARTED.** No Stage 4 RTL, harness, tool, simulation, formal check, synthesis or numerical experiment exists | - |
| AC-38 / AC-81 | NO RESULT — ACCOUNT BILLING REFUSAL; not triggered | - |
| every other row of sections 1 to 23 | unchanged; deadlines unchanged | - |

## 25. Update at the Stage 4 contract review decisions and final alignment (owner's decision docs/254). Nothing is waived or re-timed by this section

| id | status | evidence or document |
|---|---|---|
| Stage 3 | final record accepted; accepted within the approved isolated single-job contract and explicit assumptions, with two recorded formal verification limitations; execution ended | docs/254 section 1; docs/250 |
| **S4-SA** scale association | **OPEN, MANDATORY, carried into Stage 4** (single-job case included): proposed criterion M-6 with evidence stated for either scale mechanism. Direct derivation from the protected reference state is the preferred direction, conditionally; mechanism not frozen | docs/255 R-3 to R-7; docs/258 section 2; docs/259 |
| **S4-FL** failed launch and product invalidation | **OPEN, MANDATORY, carried into Stage 4** (single-job case included): proposed criteria M-8, M-9. Held product-error disposition selected by the owner | docs/255 X-clauses; docs/258 section 3; docs/259 |
| Stage 4 contract | **S4C r1 PROPOSED, self-contained; direction accepted in principle; NOT APPROVED.** Twenty-one decisions open for joint approval; seventeen contradictions or gaps against the architecture-side text listed, none resolved | docs/255, docs/256, docs/261 |
| **Stage 4 implementation** | **NOT AUTHORIZED; NOT STARTED.** No Stage 4 RTL, harness, tool, build, simulation, formal check, synthesis or numerical experiment exists | docs/254 section 2 |
| **product-level overflow** | OPEN. The signed W 56 bound for KPRODUCT_MAX = 32,768 is DERIVED (holds at both endpoints, margin 511 x 2^39; arithmetic limit 33,025 terms); its premises B-1 to B-9 are unverified Stage 4 obligations (proposed M-5). KPRODUCT_MAX stays provisional until the owner confirms it | docs/257 |
| persistent multi-K correctness | OPEN. Bounded multi-K differential verification approved as a mandatory Stage 4 component (proposed M-10); the long-K numerical-quality campaign stays in the following stage | docs/254 section 4; docs/259 |
| **AE-1 full-range W 56 converter correctness** | OPEN; mandatory downstream dependency; retained in the following stage. Stage 4 boundary: accumulator state and converter-input tuple over the legal product domain; converted results only inside the validated 48-bit domain (declared total at most 129 is sufficient for that) | docs/257 section 7; docs/255 V-clauses |
| **IO-K** | OPEN. Local block-length enforcement in the Stage 4 engine is required by the owner and is not the integrated admission chain | docs/255 K-2, N-1 |
| named issuer and system assumptions | global product identity; tensor identity and content version; operand-view association; physical authorization and protected lifetime; distributed stale-command exclusion; reference producer guarantees: ASSUMED, not established | docs/255 N-2 to N-7 |
| Reference–Operand Binding; IO-F1 to IO-F5; IO-G generation-safe reuse; aliasing paths AL-1 to AL-11; distributed admission and progress | OPEN (unchanged) | - |
| T-1 target-technology feasibility; AC-76; G-2; OB-2, OB-3, OB-8; C1 to C3 | OPEN (unchanged) | - |
| budgets | the figures of docs/253 not released; the revised proposal of docs/260 not released; nothing may be executed | docs/254 section 14 |
| AC-38 / AC-81 | NO RESULT — ACCOUNT BILLING REFUSAL; not triggered | - |
| every other row of sections 1 to 24 | unchanged; deadlines unchanged | - |

## 26. Update at the Stage 4 design decisions and final joint contract freeze preparation (owner's decision docs/262). Nothing is waived or re-timed by this section

| id | status | evidence or document |
|---|---|---|
| Stage 4 contract | **S4C r2 PROPOSED FOR THE FINAL JOINT FREEZE** (docs/255 with amendments AM-1 to AM-19). Direction accepted by the owner within the decisions of docs/262. Reconciled clause by clause against the architecture-side Stage 4 contract (`aix-arch` docs/134 r1 at `f59d8d75`, read only) | docs/263, docs/264 |
| **Stage 4 implementation** | **NOT YET AUTHORIZED; NOT STARTED.** No Stage 4 RTL, harness, tool, build, simulation, formal check, synthesis or installed tool exists | docs/262 section 1 |
| **release blockers** | **RB-1** the reference source of the converter-input tuple (no agreed comparator for the bounded multi-K verification). **RB-2** mode change while a configuration is not EMPTY (the two texts differ). **RB-3** two simultaneously live products in SPLIT (permitted by the PE text, outside the architecture text, unverified) | docs/265 section 5.1 |
| freeze conditions | PA-1 to PA-4: architecture-side amendments still to be made so that both texts agree with the owner's decisions (local block-length check; standalone single job without held state; evidence by proof type; editorial) | docs/264 section 5 |
| W 56 / S 24 / KPRODUCT_MAX = 32,768 | **APPROVED for isolated Stage 4** (owner); hard ceiling; no programmable limit; not a production parameter selection | docs/262 sections 2, 3 |
| **product-level overflow** | OPEN. The nine premises of the bound are mandatory implementation and verification obligations (proposed M-5); the derivation alone establishes nothing about an engine | docs/263 AM-14 |
| **S4-SA** scale association | OPEN, MANDATORY (single job included). Direct derivation approved for reference-enabled execution, snapshot retained otherwise; three lifetime conditions to be established | docs/263 AM-10; docs/265 M-6 |
| **S4-FL** failed launch and product invalidation | OPEN, MANDATORY (single job included). Standalone single job: accepted Stage 3 behaviour, no held state. Persistent product: held ERROR; configuration actions and every start not accepted; explicit cleanup, never by acknowledgment alone | docs/263 AM-6 to AM-9; docs/265 M-8, M-9 |
| **IO-K** | OPEN. Local block-length checks are required for reference-enabled single jobs and every product block; the legacy path is unchanged; the integrated admission chain is not established | docs/263 AM-3 |
| **AE-1 full-range W 56 converter correctness** | OPEN; mandatory downstream dependency; stays in the following stage. Declared total at most 129 is sufficient for the validated domain; nothing is claimed for 130 | docs/263 AM-12, AM-13 |
| persistent multi-K correctness | OPEN; bounded differential verification mandatory in Stage 4 (M-10), blocked on RB-1 | docs/265 |
| budgets | planning ceilings accepted, NOT released: 236 simulation runs; 11,290 solver-seconds (8,890 mandatory, 1,800 supporting, 600 diagnostic); 4 synthesis runs | docs/265 section 3 |
| second solver | direction approved; proposal made (one solver, solver-level diversity only); nothing installed or run | docs/265 section 4 |
| Reference–Operand Binding; IO-F1 to IO-F5; IO-G generation-safe reuse; aliasing paths AL-1 to AL-11; distributed admission and progress | OPEN (unchanged) | - |
| T-1 target-technology feasibility; AC-76; G-2; OB-2, OB-3, OB-8; C1 to C3 | OPEN (unchanged) | - |
| AC-38 / AC-81 | NO RESULT — ACCOUNT BILLING REFUSAL; not triggered | - |
| every other row of sections 1 to 25 | unchanged; deadlines unchanged | - |
| addendum (after the push of docs/265) | the architecture-side contract moved to revision 2 (`aix-arch` docs/137 at `6938005e`) while the package was written. Against it: PA-1, PA-2, PA-4 RESOLVED; PA-3 remains for the evidence rule E4-95 only; **RB-2 (mode change while a configuration is not EMPTY) remains an unresolved semantic difference in the PE's reading; RB-1 remains as a tool decision;** RB-3 is no longer a semantic difference and becomes a release decision on the verified extent of SPLIT; the PE amendment AM-11 (successor index) and the proposal of AM-18 are withdrawn. A full re-mapping against revision 2 is owed and not done | docs/266 |

## 27. Update at the final contract decisions and conditional implementation release (owner's decision docs/267). Nothing is waived or re-timed by this section

| id | status | evidence or document |
|---|---|---|
| Stage 4 contract | **S4C r3**, mapped clause by clause against the architecture-side contract revision 3 (`aix-arch` docs/139 at `4f6c7f9b`, final and immutable): 101 clauses, none differs; one reading recorded (abort of a faulted product) | docs/268, docs/270 |
| RB-1 tuple comparator | resolved by the owner: a verification-only checker derived from the numerical clauses; `model/` unchanged | docs/267 section 3; docs/269 section 3 |
| RB-2 mode change | resolved by the owner: the accepted Stage 3 behaviour; architecture text amended (E4-66 revision 3) | docs/267 section 2; docs/268 AM-22 |
| RB-3 / RD-1 two products in SPLIT | resolved by the owner: supported; basic two-product correctness is mandatory Stage 4 coverage | docs/267 section 4; docs/269 section 2.1 |
| PA-1 to PA-4 | all resolved in the architecture text (revisions 2 and 3) | docs/268 section 5 |
| **Stage 4 implementation** | **CONDITIONALLY AUTHORIZED by the owner; the ten release prerequisites recorded as satisfied; implementation proceeds from the commit after docs/270.** Budgets in force: 236 simulation attempts; 11,290 solver-seconds; 4 synthesis attempts | docs/267 section 10; docs/270 |
| second solver | not installed, not executed; deferred option | docs/267 section 9 |
| **S4-SA**, **S4-FL**, product-level overflow, persistent multi-K correctness | OPEN, mandatory Stage 4 criteria (M-6, M-8, M-5, M-10); nothing established yet | docs/269 |
| **IO-K**; IO-F1 to IO-F5; **AE-1**; Reference–Operand Binding; IO-G; aliasing paths; distributed admission and progress; T-1; AC-70, AC-73, AC-76; G-2; OB-2, OB-3, OB-8; C1 to C3 | OPEN (unchanged) | - |
| successor-block identity and ordering, duplicate exclusion, operand views | NAMED ISSUER GUARANTEES (new N-10); not enforced by the isolated engine; integrated verification | docs/268 AM-24 |
| AC-38 / AC-81 | NO RESULT — ACCOUNT BILLING REFUSAL; not triggered | - |
| every other row of sections 1 to 26 | unchanged; deadlines unchanged | - |

## 28. Update at the Stage 4 acceptance submission (docs/273). Nothing is waived or re-timed by this section

| id | status | evidence or document |
|---|---|---|
| Stage 4 | **IMPLEMENTED AND VERIFIED IN PART; SUBMITTED FOR THE ACCEPTANCE REVIEW; NOT A FULL ACCEPTANCE.** ENG-P `pe2/stage4/rtl/mx_stream_p.v` at `d3c2d56` | docs/273 |
| criteria | met: M-1, M-3 (listed properties), M-10, M-12; partly met: M-4, M-8, M-9; not met by required type: M-2, M-5, M-6, M-7, M-11 | docs/273 section 3 |
| **S4-SA** (Stage 3 VL-1, scale association) | NOT ESTABLISHED by proof (timeouts at 4 x 4); simulation only | docs/273 |
| **S4-FL** (Stage 3 VL-2, failed launch) | established for the listed properties at 4 x 4, 16 x 16, 64 x 64; release-once ghost not planned | docs/273 |
| budgets | simulation 236 of 236 used; solver 897.3 of 11,290 s used; synthesis 0 of 4 | docs/273 section 2 |
| IO-K; IO-F1 to IO-F5; AE-1; Reference–Operand Binding; N-10; T-1; AC-70, AC-73, AC-76; G-2; OB-2, OB-3, OB-8; C1 to C3 | OPEN (unchanged) | - |
| AC-38 / AC-81 | NO RESULT — ACCOUNT BILLING REFUSAL; not triggered | - |
| every other row of sections 1 to 27 | unchanged | - |


## 29. Update at the Stage 4.1 verification closure submission (docs/277). Nothing is waived or re-timed by this section

| id | status | evidence or document |
|---|---|---|
| Stage 4 | **NOT ACCEPTED (docs/274); Stage 4.1 verification closure executed and SUBMITTED; NOT A FULL ACCEPTANCE.** Final candidate E2 `pe2/stage4/rtl/mx_stream_p.v` at `b1e0f11` (AM-31) | docs/277 |
| criteria on E2 | met: M-1, M-3, M-9, M-10, M-12, M-8 (safety); partly met: M-2, M-4, M-6, M-7 (at the listed sizes); not met by required type: M-5, M-11 | docs/277 section 3 |
| **S4-SA** (Stage 3 VL-1, scale association) | PARTLY ESTABLISHED: lifetime at 3 sizes; derivation and association at 4 x 4 and 16 x 16; 64 x 64 steps TIMEOUT | docs/277, docs/276 |
| **S4-FL** (Stage 3 VL-2, failed launch) | established on E2 for the listed properties and the release / cleanup ghosts at 3 sizes; progress not proved | docs/277 |
| AM-31 reference protection after abort (docs/274 section 5) | implemented (E2); mapped to r3 with no contradiction; proved (lifecycle lines, independent ghost) at 3 sizes; simulated | docs/276 section 2, docs/277 |
| budgets (Stage 4.1) | solver 2,413.2 of 10,393 s; simulation 26 of 40; synthesis 0; requested adjustment MA-3 + 320 s from SA-1 not executed | docs/277 sections 7, 8 |
| IO-K; IO-F1 to IO-F5; AE-1; Reference–Operand Binding; N-10; T-1; AC-70, AC-73, AC-76; G-2; OB-2, OB-3, OB-8; C1 to C3 | OPEN (unchanged) | - |
| AC-38 / AC-81 | NO RESULT — ACCOUNT BILLING REFUSAL; not triggered | - |
| every other row of sections 1 to 28 | unchanged | - |

## 30. Update at the Stage 4.2 plan submission (docs/281). Nothing is waived or re-timed by this section

| id | status | evidence or document |
|---|---|---|
| Stage 4 | **NOT FULLY ACCEPTED** (docs/278); Stage 4.1 evidence accepted within its demonstrated scope; Stage 4.2 revised execution plan SUBMITTED, not executed | docs/278, docs/281 |
| M-4 K accounting | ESTABLISHED on E2 at 4 x 4, 16 x 16, 64 x 64 (account level); cell-level accumulated K open with M-5 | docs/279 section 4 |
| M-5, M-11 | MANDATORY OPEN | docs/281 section 4 |
| budgets | MA-3 + 320 / SA-1 − 320 (approved, recorded); K reproof 36.6 s; Stage 4.1 + 4.2 solver 2,449.8 of 10,393 s; simulation 26 of 40 | docs/279, docs/281 |
| owner decisions open | D-1 to D-6 (allocation r2; CARB = 1 cross-partition progress; SPLIT shared B0 and write ports; M-11 larger sizes; M-2 scope; M-8 progress scope) | docs/281 section 6 |
| every other row of sections 1 to 29 | unchanged | - |

## 31. Update at the Stage 4.2 execution submission (docs/282 to docs/284). Nothing is waived or re-timed by this section

| item | status | source |
|---|---|---|
| owner's decision | execution release of 4,895 s; D-2 to D-6 decided (docs/282) | docs/282 |
| preregistration | formulations revision 3, model inventory, 85 checks + amendments E-7, 10 to 12 | docs/283 |
| execution | 62 checks, 993.9 s; Stage 4.1 + 4.2 solver 3,443.7 of 10,393 s; simulation 26 of 40 (none run) | docs/284 section 0 |
| newly established on E2 | M6-L0 (3 sizes), M6-L2 (64 x 64), slot allocation (16 / 64 x 64), P11 at 16 x 16, cell stall invariance, props read-only | docs/284 section 3 |
| M-2 output data, M-5 per-cell, M-7 larger sizes, M-8 progress, M-11 | OPEN (timeouts or failed induction steps; no functional counterexample) | docs/284 sections 3, 9 |
| D-2 converter fairness | separate conditional-progress blocker; clarification C-1 to C-5 and corrective options R-A to R-C proposed | docs/284 section 1 |
| D-3 responsibility matrix | recorded; interlock completeness not established; contract note: no `wa_row` range check in E2 | docs/284 section 2 |
| D-4 larger-size M-11 | proposal only (840 s, not run) | docs/284 section 5 |
| amendment 13 (head lemma) | prepared, blocked by the session permission control, NOT run; owner decision | docs/284 section 8 |
| every other row of sections 1 to 30 | unchanged | - |

## 32. Update at the Stage 4.3 submission (docs/285 to docs/289). Nothing is waived or re-timed by this section

| item | status | source |
|---|---|---|
| Stage 4 | **NOT FULLY ACCEPTED**; Stage 4.3 submitted for acceptance review on `pe2/stage4.3`; E2 `b1e0f11` unchanged | docs/289 |
| M-5 | head lemma established at 3 sizes (64x64 by T-b); per-cell accounting established at 4x4 and 16x16 (4x4 control TIMEOUT, not found); **64x64 not established; MANDATORY OPEN** | docs/289 sections 1 and 2 |
| M-2, M-6 (rest), M-7 (larger), M-8 progress, M-11, D-3 interlock | open; revised compositional plans proposed, not run | docs/287 |
| D-2 converter progress | separate blocker; corrective designs compared, nothing selected | docs/288 section 1 |
| D-3 retained guarantees (`wa_row` < R, destination, footprint) | retained as loader guarantees; PE obligations open | docs/288 section 2 |
| E4-102 (aix-arch docs/142, proposed) against AM-31 | compared; interpretation questions RPI-A, RPI-B open; nothing changed | docs/288 section 3 |
| content versions (aix-arch docs/144 CVH-P2) | confirmed: no generation, entry or PE context identity used as a content version | docs/288 section 4 |
| solver time | 275.6 s of the 870 s MA-4 release; cumulative 3,719.3 of 10,393 s | docs/289 section 6 |
| every other row of sections 1 to 31 | unchanged | - |

## 33. Update at the Stage 4.4 submission (docs/290 to docs/294). Nothing is waived or re-timed by this section

| item | status | source |
|---|---|---|
| Stage 4 | **NOT FULLY ACCEPTED**; Stage 4.4 submitted on `pe2/stage4.4`; E2 `b1e0f11` unchanged | docs/294 |
| M-5 | head lemma (3 sizes) and per-cell 4x4 / 16x16 accepted as scoped evidence (docs/290); 64x64 and finalization OPEN; plan docs/292 | docs/290, docs/292 |
| M-8 | M8-K established (4x4); M8-T step FAILED on `m8t_own`; last-contribution lemma `m8l_last` formulated and reviewed, NOT RUN | docs/294 |
| M-2 | L1b and O established at 4x4; L3 TIMEOUT; output data OPEN | docs/294 |
| M-6 | M6-DP (16), M6-L2 (16), M6-FL (16, 64) established; frame M6-FS TIMEOUT; 64x64 derivation OPEN | docs/294 |
| M-7 | 16x16 components TIMEOUT | docs/294 |
| M-11 | ctl / arr components established at 4x4; out component FAILED (undiagnosed); condition LC-W (lifecycle list under live writes) not established | docs/294 |
| D-3 | ILK-0 registered as a strengthening after the earlier failure; I-1, I-2 planned; failed records retained | docs/292 |
| D-2 | HS-A (shared converter with holding stages) recommended; E4-106 stable stream | docs/293 |
| E4-102 | approved by aix-arch docs/152; RPI-A / RPI-B supplement requested; VR-1 safe-retirement check planned | docs/293 |
| solver time | 384.9 s of 970 s; cumulative 4,104.2 of 10,393 s | docs/294 |
| every other row of sections 1 to 32 | unchanged | - |

## 34. Update at the Stage 4.5 submission (docs/295 to docs/298). Nothing is waived or re-timed by this section

| item | status | source |
|---|---|---|
| Stage 4 | **NOT FULLY ACCEPTED**; Stage 4.5 submitted on `pe2/stage4.5`; E2 `b1e0f11` unchanged | docs/298 |
| M-5 | row chain (I-r) ESTABLISHED at 4x4, 16x16, 64x64; symbolic-row/cell (I-l) at 4x4 / 16x16, 64x64 base TIMEOUT; finalization OPEN (needs M8-L) | docs/298 |
| M-8 | M8-T failure diagnosed: counterexample to induction excluded by ILK-0; RF-1 prepared, not run; M8-L, M8-A not run | docs/298 |
| M-11 | out failures diagnosed: an invalid token's index overflow (not observable; unreachable by the RTL argument, lemma XK-0 prepared); RF-2 prepared, not run; MANDATORY OPEN | docs/298 |
| LC-W | lifecycle list at 4x4 with live legal-index writes: base and step ESTABLISHED, control found, cover TIMEOUT; larger sizes planned, not authorized | docs/298 |
| D-3 | ILK-0 ESTABLISHED at 3 sizes (nothing assumed); I-1 interlock completeness ESTABLISHED at 3 sizes (tied writes); I-2 OPEN (control TIMEOUT) | docs/298 |
| NA-K / isolation | E2 accepts a SINGLE start without references with k > KMAX; such a start would read and accumulate the other partition's buffer by index overflow. Partition isolation therefore depends on the upstream block-length guarantee (IO-K); decision S45-8 requested | docs/298 |
| E4-102 | aix-arch docs/155 at `2bb1e175` adopted (RPI-A, RPI-B, E4-103..108); VR-1 held until M8-L; MA-7 balance 594.5 s | docs/295, docs/298 |
| D-2 | HS-A selected; corrective release proposed (docs/297), not authorized; CL-1, CL-2 open | docs/297 |
| solver time | 197.1 s of 1,005 s; cumulative 4,301.3 of 10,393 s; unreleased reserve 2,558.2 s | docs/298 |
| every other row of sections 1 to 33 | unchanged | - |

## 35. Update at the Stage 4.6 submission (docs/299 to docs/303). Nothing is waived or re-timed by this section

| item | status | source |
|---|---|---|
| Stage 4 | **NOT FULLY ACCEPTED**; Stage 4.6 submitted on `pe2/stage4.6`; E2 `b1e0f11` unchanged | docs/303 |
| M-8 | RF-1 (M8-T with ILK-0): step FAILED on `m8t_fs_d`, undiagnosed (no trace authorized); M8-L, M8-A not run; VR-1 held | docs/303 |
| M-11 | RF-2 out components TIMEOUT (both partitions) with XK-0 assumed; controls found; MANDATORY OPEN; partition independence NOT claimed | docs/303 |
| LC-W | lifecycle list with live legal-index writes ESTABLISHED at 4x4, 16x16, 64x64 (base and step); live covers not completed | docs/303 |
| drain under the grant cut | list + S42_DR ESTABLISHED at 4x4 with live writes and a free converter grant (cover, control) | docs/303 |
| XK-0 | ESTABLISHED at 4x4; 16x16 base/step PASS, cover TIMEOUT; 64x64 not run; control shows the NA-K dependence | docs/303 |
| D-3 | I-2 OPEN (second control TIMEOUT) | docs/303 |
| NA-K / IO-K | kept as named assumptions for E2 evidence; local `1 <= k <= KMAX` check REQUIRED for the final engine (D-K, proposed in docs/302); whole-shape check D-K' recommended | docs/299, docs/302 |
| M-2 | amendment M2-A1 PROPOSED (SPLIT under contention, timing only), not recorded; M-2 unchanged and OPEN | docs/302 |
| D-2 / E3 | HS-A confirmed; E3 release proposed against aix-arch docs/157 at `ce05a3e0` (BRA-1..16, MTX-1..5); CL-1, CL-2 revised; not authorized | docs/302 |
| M-5 64x64 I-l | reformulation plan docs/301, not executed | docs/301 |
| solver time | 196.3 s of 838 s; cumulative 4,497.6 of 10,393 s; unreleased reserve 1,985.2 s | docs/303 |
| every other row of sections 1 to 34 | unchanged | - |

## 36. Update at the Stage 4.7 submission (docs/304 to docs/310). Nothing is waived or re-timed by this section

| item | status | source |
|---|---|---|
| Stage 4 | **NOT FULLY ACCEPTED**; Stage 4.7 submitted on `pe2/stage4.7`; E2 `b1e0f11` unchanged; Stage 5 closed | docs/310 |
| M-8 | RF-1 counterexample DIAGNOSED (staged SINGLE with n = 0 makes row 0 final at launch); excluded under NA-K by a text argument, not by a check; RF-1b planned; M8-L, M8-A not run; VR-1 held | docs/306 |
| M-5 64x64 I-l | Q-1: CR-1 established (4x4, 16x16) with SJ; Q-1 I-l 4x4, 16x16 established; 64x64 base PASS, **step TIMEOUT**; M-5 OPEN | docs/310 |
| M-11 | MANDATORY OPEN; RF-2 componentwise decomposition planned | docs/306 |
| XK-0 | 16x16 separate covers and 64x64 planned | docs/306 |
| D-3 | I-2 OPEN; control timeouts explained (zero search-depth margin); I-2C2 planned | docs/306 |
| M-2 | M2-A1 PROPOSED with the exact CLR-3 definition (aix-arch docs/159 at `9e49b72f`), non-author reviewed (R-14), not recorded; M-2 unamended and OPEN | docs/308 |
| NA-K / IO-K | NA-K also carries M8-T's n >= 1 premise on E2; D-K' (whole-shape local check) specified and reviewed, intermediate candidate written, not built; IO-K and loader obligations open upstream | docs/307 |
| D-2 / E3 | revised package: D-K', D-HS, D-CLEAN (SQR); reconciled with CLR-1..7, PLS-1..7, KXI-1..7; CL-3 (DO-A versus cycle identity) open with the Architecture; not authorized | docs/307 |
| evidence transfer | per-criterion E2 -> E3 matrix; nothing transfers automatically; new E3 budget proposed (7,000 solver-s, 120 sim runs) | docs/309 |
| solver time | 103.1 s of 220 s; cumulative 4,600.7 of 10,393 s; unreleased reserve 1,765.2 s | docs/310 |
| every other row of sections 1 to 35 | unchanged | - |

## 37. Update at the Stage 4.8 submission (docs/311 to docs/316). Nothing is waived or re-timed by this section

| item | status | source |
|---|---|---|
| Stage 4 | **NOT ACCEPTED**; Stage 4.8 submitted on `pe2/stage4.8`; E2 `b1e0f11` unchanged; Stage 5 not authorized | docs/316 |
| Architecture input | aix-arch `docs/161`, `docs/162` at `44a9dd77` (HSR, CUD, STL, DKS) controlling | docs/311 |
| M-8 | RF-1b step FAILED on `m8t_pnew` (undiagnosed); M8-L, M8-A not run; VR-1 held | docs/316 |
| M-11 | RF-2 decomposition: controls found, 1 of 24 components PASS, 23 TIMEOUT; MANDATORY OPEN | docs/316 |
| XK-0 | 16x16 `c_xk_pk` reached; `c_xk_row`, `c_xk_col` TIMEOUT; 64x64 not run | docs/316 |
| D-3 | I-2 OPEN (I-2C2 TIMEOUT) | docs/316 |
| M-5 | mandatory OPEN; 64x64 base-only; E3 per-assertion decomposition prepared | docs/314 |
| M-2 | M2-A1 r2 (HSR-3 (a) to (e); `fin` kept, HSR-2 returned as AQ-1) reviewed, not recorded; M2-A2 drafted (CUD-3) | docs/313, docs/314 |
| D-K′ | R − H with an even-R parameter domain; KL-0 added; **P1 not executed** (solver estimate 1,150 > 1,000 s; elaboration unit undefined) | docs/314 |
| D-CLEAN | S-1 selected in direction; D-A (regimes N / F, flushing only aborted work), DF-1; SQR withdrawn | docs/314 |
| handoff | AQ-1 to AQ-7 | docs/315 |
| solver time | 283.0 s of 745 s; cumulative 4,883.7 of 10,393 s; reserve 1,285.2 s; MA-7 571.6 s; R45-I 198.4 s | docs/316 |
| every other row of sections 1 to 36 | unchanged | - |

## 38. Update at the Stage 4.9 submission (docs/317 to docs/321). Nothing is waived or re-timed by this section

| item | status | source |
|---|---|---|
| Stage 4 | **NOT ACCEPTED**; Stage 4.9 submitted on `pe2/stage4.9`; E2 `b1e0f11` unchanged; Stage 5 not authorized | docs/321 |
| Architecture input | aix-arch `docs/163`, `docs/164` at `ee1295cf` (CTN, CLB, CLP, DKP) | docs/317 |
| M-8 | RF-1b CTI (`m8t_pnew`) diagnosed: excluded by the established head lemma `[m5_idle_noslot]`; not a reachable state; M8-L, M8-A NOT_RUN; progress carried to E3 | docs/320 |
| D-K′ P1a | 3 lint + 1 model elaboration; the KL-2 control failed on `u_out` (cycle 0) instead of the preregistered `u_state`: INFRA, batch stopped; KL-0, KL-1, KL-2 NOT established; P1a-R and P1b proposed | docs/320, docs/321 |
| M-2 | M2-A1 r3 (`fin` controlling, CLB-2 to CLB-4) and M2-A2 (r6 text, abort only) for contract review; not effective | docs/319 |
| D-CLEAN | D-A (`xs` slot bit, registered per-row cell reset) and DF-1 stale-term argument; SQR vs D-A to the Architecture (AQ-9) | docs/319 |
| record corrections | M8-L, M8-A, XK-0 64x64, I-2 steps NOT_RUN in the present-status records; the docs/316 ledger controls | docs/320 |
| solver time | 1.4 s; cumulative 4,885.1 of 10,393 s; MA-7 571.1 s | docs/321 |
| every other row of sections 1 to 37 | unchanged | - |

## 39. Update at the Stage 4.10 submission (docs/322 to docs/326). Nothing is waived or re-timed by this section

| item | status | source |
|---|---|---|
| Stage 4 | **NOT ACCEPTED**; Stage 4.10 submitted on `pe2/stage4.10`; E2 `b1e0f11` unchanged; Stage 5 not authorized | docs/326 |
| M-8 | RF-1b diagnosis accepted within 4x4 (S49-1); `s48_m8t_ind_4x4k4` DUT_FAILURE retained; not a progress proof; M8-T / L / A carried to E3, head lemma to be re-established there | docs/322 |
| D-K′ P1a-R | control EXPECTED_NEGATIVE (u_out, cause attributed, stored model); **KL-0 ESTABLISHED 4x4 / 16x16 / 64x64**; KL-1, KL-2 TIMEOUT at 4x4 (NOT established); P1b NOT released | docs/325 |
| Architecture handoff | AQ-2b, AQ-3, AQ-5 to AQ-10 requested for r7; contracts remain proposals | docs/324 |
| solver time | 41.3 s; cumulative 4,926.4 of 10,393 s; P1A's remaining 532.8 s and 4 elaborations lapse | docs/326 |
| every other row of sections 1 to 38 | unchanged | - |

## 40. Update at the Stage 4.11 submission (docs/327 to docs/331). Nothing is waived or re-timed by this section

| item | status | source |
|---|---|---|
| Stage 4 | **NOT ACCEPTED**; Stage 4.11 submitted on `pe2/stage4.11`; E2 `b1e0f11` unchanged; Stage 5 not authorized | docs/331 |
| D-K′ | KL-0 and the KL-2 control accepted (S410-1); KL-1, KL-2 NOT ESTABLISHED; structural-first construction preregistered (docs/328), stopped at its first check by a harness defect (INFRA, 0 s) | docs/329 |
| KL-4 | not released; premise-transfer assessment (Route A structural, B / C fallbacks) | docs/330 |
| solver time | 0 s; cumulative 4,926.4 of 10,393 s; S411-4 1 of 6 elaborations used | docs/331 |
| every other row of sections 1 to 39 | unchanged | - |

## 41. Update at the Stage 4.12 submission (docs/332 to docs/336). Nothing is waived or re-timed by this section

| item | status | source |
|---|---|---|
| Stage 4 | **NOT ACCEPTED**; Stage 4.12 submitted on `pe2/stage4.12`; E2 `b1e0f11` unchanged; Stage 5 not authorized | docs/336 |
| D-K′ | S411-R executed: the corrected loader verified; the re-analysed control INFRA (the comparator's x / z rule); KL-1, KL-2 NOT ESTABLISHED | docs/334 |
| KL-4 | not released; Route A conditions preregistered, not evaluated (T-0 and T-4 met); no fallback selected | docs/335 |
| solver time | 0 s; cumulative 4,926.4 of 10,393 s; S411-4: 1 of 6 elaborations used, 5 remain | docs/336 |
| every other row of sections 1 to 40 | unchanged | - |

## 42. Update at the Stage 4.13 submission (docs/337 to docs/339). Nothing is waived or re-timed by this section

| item | status | source |
|---|---|---|
| Stage 4 | **NOT ACCEPTED**; Stage 4.13 submitted on `pe2/stage4.13`; E2 `b1e0f11` unchanged; Stage 5 not authorized | docs/339 |
| D-K′ | the U-1 / U-2 soundness gate: x / z encoded as 0 by the SMT back end, but exploited earlier by `opt_expr` / `wreduce` in the boundary models; **the shared-x premise NOT established**; recovery stopped, nothing run; alternatives A1 to A5 | docs/338 |
| KL-1, KL-2, KL-4 premises | NOT ESTABLISHED / not evaluated | docs/339 |
| solver time | 0 s; cumulative 4,926.4 of 10,393 s; S411-4: 5 of 6 elaborations remain | docs/339 |
| every other row of sections 1 to 41 | unchanged | - |

## 43. Update at the Stage 4.14 submission (docs/340 to docs/345). Nothing is waived or re-timed by this section

| item | status | source |
|---|---|---|
| Stage 4 | **NOT ACCEPTED**; Stage 4.14 submitted on `pe2/stage4.14`; E2 `b1e0f11` unchanged; Stage 5 not authorized | docs/345 |
| D-K′ KL-1 / KL-2 | A1 stopped at its C-S control (INFRA, a one-copy width reduction); NOT ESTABLISHED | docs/344 |
| KL-4 premises | the lifecycle list and S42_DR ESTABLISHED on the intermediate at 4x4 by direct reproof (Route C), subject to the item L premise for use in KL-4; KL-4 not released | docs/344 |
| historical audit | structural transfers CONDITIONAL on definedness; S1-F, TW = 10, W48 / W56, A-8 concrete, M-12, M-11 ctl / arr AT RISK | docs/343 |
| solver time | 22.2 s; cumulative 4,948.6 of 10,393 s; S411-4 2 of 6 elaborations used; S414-C 4 of 4 | docs/345 |
| every other row of sections 1 to 42 | unchanged | - |
