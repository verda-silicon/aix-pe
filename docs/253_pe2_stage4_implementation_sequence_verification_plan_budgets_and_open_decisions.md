# 253. PE-2 Stage 4: PROPOSED implementation sequence, verification plan, execution budgets; unresolved decisions for joint approval

> Status: **PROPOSAL, documentation only** (owner, docs/249 sections 9.G, 11). **Nothing of this plan has been executed and nothing may be until a Stage 4 implementation release.** Contract: docs/251. Acceptance matrix: docs/252. The budgets are proposals for the owner to set; they are not allocations.

## 1. Proposed implementation sequence

| step | content | gate before the next step |
|---|---|---|
| I-0 | governing Stage 4 contract assembled from docs/251 and the joint decisions; preregistration with the exact runs, checks, dependencies, limits and stop conditions | committed before any RTL, harness or execution |
| I-1 | execution infrastructure: runners on the shared policy (`tools/pe2_exec.py`, policy 2) for simulation, formal and synthesis; preflight builds; parameter map entry for the new module; a reference-function checker that exposes the integer accumulator and takes a block partition (verification code; `model/` unchanged unless separately authorized [U-12]) | mock-process self-tests; no project run for the tooling |
| D-1 | ENG-P as a copy of ENG-R with the position input and the product record present, every start SINGLE: **compatibility first** | M-1 and M-2 evidence before any product function is exercised. **A material single-job difference stops the stage** |
| D-2 | product state machine and K accounting: acceptance rules, refusals, `ksum`, `ktot`, the limit, mode lock | M-4, M-7 (refusal) at the reduced sizes |
| D-3 | persistent accumulation: initialization only by the first block; ownership across blocks; no drain for non-final blocks; block-done; finalization by LAST | M-3, M-5 (reduced), M-9 |
| D-4 | product-wide references and the scale path (with DO-1 if approved); launch check for every block | **M-6 before any multi-K numerical result is cited** |
| D-5 | fault and abort: first-block, continuation and LAST fault; abort in LIVE and FINAL; the partition-local discard | M-8, M-12 |
| D-6 | bounded multi-K numerical set; converter-domain classification | M-10 |
| D-7 | structural correspondence at all three sizes; verification obligations V-1 to V-6 as far as their allocations reach; structural synthesis attribution | M-11; V results reported |
| D-8 | submission; stop | no Stage 5 |

ENG-P is written once with its full interface; steps D-1 to D-5 are orders of VERIFICATION and of enabling function in the harness, as in Stage 3. Functional RTL commits are separate from verification-code commits.

## 2. Proposed verification plan

### 2.1 Simulation groups

| group | content | criterion | planned runs |
|---|---|---|---|
| P-H | pinned bench, ENG-P tied off (all SINGLE): recorded Stage 1 workloads at H, W 48 (a selection of 16) and the 14 candidate workloads at C, W 48 and W 56 | M-1 | 44 |
| P-R | Stage 3 directed and auto-reference runs repeated on ENG-P with all starts SINGLE: record equal to the Stage 3 record | M-2 | 30 |
| P-L | directed product lifecycles: 2 to 16 blocks; waits, stalls, backpressure at every state; boundary K; both baselines; FULL and one partition | M-3, M-4 | 32 |
| P-X | refusal, fault and abort cases at every product state, each followed by a legal product | M-7, M-8, M-9, M-12 | 36 |
| P-N | bounded multi-K numerical set: the same K extent under three block partitions and two stall patterns; special values; references above the maxima; reduced and candidate size | M-10, M-6 (simulation part), M-5 (monitor) | 30 |
| P-E | observation only: illegal shapes; products whose accumulators leave the 48-bit domain | S-4 | 4 |
| | | planned | **176** |

### 2.2 Formal groups (each a separate allocation; dependencies explicit; policy 2)

| allocation | content | criterion | sizes mandatory / attempted | proposed seconds |
|---|---|---|---|---|
| F-A | tied-off and single-job equivalence (product machines against `mx_stream` and against ENG-R) | M-1, M-2 | reduced / candidate | 1,500 |
| F-B | lifecycle group: product state, drains, initialization, legal history of a completion | M-3, M-9 | reduced / candidate | 1,500 |
| F-C | K accounting and refusal (one-step relational) | M-4, M-7 | reduced / candidate | 900 |
| F-D | product cell bound (cell alone, term count to KPRODUCT_MAX) | M-5 | cell | 300 |
| F-E | product term-count invariant; per-row decomposition at candidate size | M-5; V-2 | reduced / candidate | 3,000 |
| F-F | reference and scale association SA-1 to SA-6 | **M-6** | reduced (both, mandatory) / candidate | 2,400 |
| F-G | fault and abort invalidation, incl. the single-job failed launch | **M-8**, M-12 | reduced (both, mandatory) / candidate | 2,400 |
| F-H | supporting: interface assertions with and without aborts; stall invariance at 4 x 4; free-reset variants | V-3, V-4, V-5 | reduced | 1,200 |
| F-S | structural correspondence, with a negative control per kind (no solver) | M-11 | all three | 0 |
| **F-X** | **diagnostic reserve [U-14]:** usable ONLY for checks preregistered in an amendment after a timeout, at reduced size, whose purpose is to LOCATE the difficulty (for instance one property of a timed-out group alone). Never for a rerun of a timed-out check; never transferred | - | reduced | 900 |
| | | | total proposed | **14,100** |

| rule proposed for every formal check | |
|---|---|
| per-check maximum | 300 s at the reduced sizes; **600 s at candidate size [U-14]** (Stage 3: every candidate-size check that finished did so within 100 s except the 64 x 64 product machine, 397 s; seven timed out at limits of 180 to 600 s) |
| group structure | base -> step; cover and negative control independent of the step; a larger size needs the smaller size's step (the ladder P-2). All written as `needs` |
| stopping | dependency-aware (policy 2): a timeout or failure stops the attempt and its dependents only; infrastructure failure, failed control or unreached cover stop the batch; one batch per allocation |
| no retry | a timed-out name is final. A reformulation is a new name in a committed amendment and uses the allocation of its group, or F-X if it is diagnostic |
| preflight | every model built, audited and read back before the first solver process of its batch |
| review | every new harness read by a non-author before execution (V-7) |

### 2.3 Synthesis

Two planned runs (ENG-R and ENG-P at 16 x 16, W 56), structural attribution only (S-1).

### 2.4 Proposed budgets (for the owner to set)

| class | planned | contingency | proposed limit | rules |
|---|---|---|---|---|
| simulation | 176 runs | 44 | **220 runs** | every started run counts; contingency only for a rerun after a corrected defect (new name) or to close a coverage gap found by observation; fail-fast with a preflight build of every distinct bench before its runs |
| formal | 14,100 s in ten separate allocations | none beyond F-X | **14,100 solver-seconds** | no transfer between allocations; unused seconds expire |
| synthesis | 2 runs | 2 | **4 runs** | attribution only |
| infrastructure | mock-process self-tests; preflight builds | - | not charged | no toy-tool run unless explicitly authorized |

**Not executed.** These figures come from Stage 3's recorded costs (simulation: 188 planned of 235; formal: 5,416.8 s over four campaigns, of which 2,220 s were seven timeouts) and from nothing measured for Stage 4.

### 2.5 What Stage 3 changes in how this would be run

| lesson (recorded in Stage 3) | consequence proposed |
|---|---|
| 45 simulation runs lost to verification-code defects, 43 in one batch | preflight build per bench; shared fail-fast policy from the first run |
| a criterion and its proof plan were not kept apart | docs/252 |
| five timeouts on properties reading the scale memories at a symbolic index; cause unknown; one hypothesis refuted | P-4 and DO-1; the size ladder so that a property is first established where it is cheap; a small diagnostic reserve instead of a single guessed reformulation |
| one allocation held two independent obligations and one timeout cost the other | one allocation and one batch per obligation; explicit `needs` |
| steps were run without base cases at some sizes | "established" defined as base, step, cover and negative control together |
| a toy rehearsal was run without authorization | none without explicit authorization; preflight builds and a non-author review instead |
| a relocation edit broke two runners unnoticed | a static test that every name a runner uses is defined, from the first commit of a runner |

## 3. Stop conditions proposed for Stage 4

| # | condition | action |
|---|---|---|
| 1 | a single-job or tied-off difference that is not understood (M-1, M-2) | stop the stage before any product function is accepted |
| 2 | a design defect of ENG-P found by a run or a check | stop the affected work; report; a correction is a new functional commit with the affected compatibility runs repeated |
| 3 | an accumulator outside the signed W-bit range for a valid product, or a term count above `ksum` | stop M-5 and M-10 claims; report |
| 4 | a result row or a completion for an invalid or incomplete product | stop M-8, M-9 claims; report |
| 5 | a conflict between governing inputs | stop the affected work; report |
| 6 | a budget limit reached | stop that class or allocation; report what is not established |
| 7 | a required-evidence item of a mandatory criterion that cannot be produced within its allocation | the criterion is reported NOT MET; no substitution |

## 4. Exact unresolved decisions requiring joint approval

| id | decision | proposal | affects |
|---|---|---|---|
| **U-1** | are the S4-tier clauses of `aix-arch` docs/115 (PN-5 to PN-9, V-a to V-g, PN-16 / 17, PL-1 to PL-10, PO-1 to PO-5, PN-20) the approved numerical and lifecycle contract of isolated Stage 4, and in which exact, self-contained form (as docs/120 was written for Stage 3)? The pending amendments for E3-19 and for the failed launch belong to the same text | a final isolated Stage 4 numerical contract from the architecture owner before the Stage 4 release | everything |
| U-2 | ENG-P as a new file `pe2/stage4/rtl/mx_stream_p.v` beside the unchanged ENG-R, or ENG-R extended in place | new file; ENG-R stays the single-job reference | M-2, rollback |
| **U-3** | boundary between Stage 4 and docs/129 stage 5: does Stage 4 acceptance include a bounded multi-K numerical set (M-10), with the large campaign to K = 32,768 left to stage 5? | yes: an implementation cannot be accepted without some numerical conformance; the campaign stays stage 5 | M-10, budgets |
| U-4 | SPLIT: Stage 4 verifies a product in FULL and in one partition, with two live products and the non-interference proof left to stage 6 | as docs/129 | M-3, M-12 |
| U-5 | KPRODUCT_MAX = 32,768 provisional: kept; is a run-time product limit below it part of the isolated engine? | kept; the run-time limit as an input of the product record, default the maximum | M-4, M-5 |
| **U-6** | product identity and the declared total in the ISOLATED engine: which of V-f, V-g are checked by the engine (tag equality, successor index, shape equality, `ksum` against `ktot`) and which are left to integrated admission and therefore NAMED ASSUMPTIONS here | engine-local: tag, index, shape, `ksum` / `ktot` / limit. Not engine-local: destination | M-3, M-4, NA-P |
| **U-7** | design option DO-1: the scale of a reference-using job formed directly from the reference registers instead of a per-slot copy | take it: it makes the mandatory scale association a short, structural statement and changes no result | M-6, M-2 (internal state differs from ENG-R) |
| U-8 | "fault during finalization": none exists in the isolated engine after LAST has launched | accept; a LAST that fails its launch check is a continuation fault | M-8 |
| **U-9** | abort in FINAL: rows already accepted on the output cannot be withdrawn by the engine | accept as boundary L-AB; the discard is the integrated result path's obligation, to be entered in its contract | M-8, integration |
| **U-10** | fault indication of the isolated Stage 4 engine and retirement of a faulted product: automatic return of the partition to IDLE with an indication (as Stage 3), or a held error state that needs an explicit acknowledgment or abort before a new FIRST | automatic, with an indication that distinguishes refusal, fault, abort-gone and completion; nothing frozen for integration (IO-F1 to IO-F5) | M-8, IO-F |
| **U-11** | converter boundary CB-1: Stage 4 claims the converter's inputs for every valid product and the converted result only inside the 48-bit domain; AE-1 unchanged in its own stage | accept CB-1 | M-10, AE-1 |
| U-12 | reference function: an extension so that it takes a block partition and the declared total and exposes the integer accumulator (TX-2); `model/` is frozen | authorize a NEW model version beside pe2-n2.0, or keep the extension in verification code | M-10, I-1 |
| U-13 | the partition-local discard of a live product (abort, continuation fault) is a new engine mechanism (RES-6) | in Stage 4 scope: it is part of the product lifecycle and touches no region or L1 mechanism | M-8 |
| U-14 | per-check maximum of 600 s at candidate size; the diagnostic reserve F-X and its rule | as section 2.2 | budgets |
| U-15 | which sizes are mandatory by proof: docs/252 proposes the two reduced sizes for every proof-requiring criterion, and candidate size by proof only for SA-1 / SA-5 and by proof-or-structure for SA-2, with the rest of candidate size as obligation V-1 | as docs/252 | M-3 to M-9 |
| U-16 | review: non-author read-only review of the same model family as in Stage 3 (V-7), or a differently sourced or human review, or a second toolchain for any mandatory proof | the owner's call; Stage 3 had neither a human review nor a second toolchain | every result |
| U-17 | whether a toy-tool rehearsal of new harness constructs is authorized for Stage 4, and in what form | a small, explicitly authorized allowance, or none (then preflight builds only) | infrastructure |
| U-18 | baselines: H and C both, as in Stage 3; W 48 for M-1 only | yes | M-1 |
