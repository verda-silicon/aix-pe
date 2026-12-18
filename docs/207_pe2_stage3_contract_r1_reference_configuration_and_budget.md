# 207. PE-2 Stage 3: proposed stage contract, revision 1 (reference configuration), and revised budget proposal

> Status: **PROPOSED; DOCUMENTATION ONLY** (owner, docs/203 items 6 and 9). **The refined engine is not implemented and Stage 3 is NOT STARTED and NOT AUTHORIZED.** The owner approved design principles for the reference configuration of the proposed isolated Stage 3 contract and accepted the docs/200 budget proposal in principle without releasing execution. This document REPLACES, in docs/200: the open design points of section 5, the invalid-input table of section 6, and section 7 (budgets). Everything else of docs/200 stands: isolated scope, the tied-off refined engine as first deliverable D-1, the named assumptions (NA-K the legal-shape assumption among them), the applicable numerical semantics, the converter dependency (AE-1 open, Stage 5), stop conditions, and every inherited obligation and deadline. docs/200 is not edited. Prerequisites still NOT MET: numerical architecture approval; clause-level contract approval; final stage-contract approval. Nothing was run for this document.

## 1. Three kinds of reference requirement, kept apart

| kind | what | decidable by | where it is enforced |
|---|---|---|---|
| **LOCAL LEGALITY** | index in range, value in the legal range, no duplicate, the set complete for the job, the configuration in a state that permits the action, partition and mode consistent | the engine, from the write and its own state, with no knowledge of the operands | **at the reference-configuration acceptance boundary** (sections 2, 3): before any dependent execution |
| **MATHEMATICAL BOUND** | every reference is at least the maximum effective exponent of what it bounds, over the K extent the job consumes | only against the operand data. The PRODUCER guarantees it (docs/205 ROB-1); the engine checks it for the data actually loaded | the launch check of the dependent job (ENG-V5; docs/183 PA-R4). Not at configuration time: the data is not there |
| **BINDING** | the set was made for the operand state consumed | upstream (docs/205 ROB-1 to ROB-3); the engine validates what is visible | not an isolated-engine property; Stage 7 |

A configuration that is locally legal is not thereby valid for the data; a configuration that satisfies the bound is not thereby the right set. Stage 3 verifies the first two.

## 2. Reference configuration: states, actions, commit (PROPOSED mechanism; "or a demonstrably equivalent mechanism", section 5)

One reference configuration per partition. Names are placeholders; no signal, encoding or timing is fixed.

| state | meaning |
|---|---|
| EMPTY | no reference is held. After reset, after a product ends or is abandoned, after a clear, after a mode change |
| OPEN | writes are being accepted; a WRITTEN indication exists per row index and per column index |
| INVALID | a write was refused in this configuration; nothing more is accepted until a clear |
| COMMITTED | the set is complete and legal for a stated (m, n); immutable; bound to the NEXT start of this partition |
| IN USE | a job launched under it is live; immutable until that job's product ends |

| action | accepted when | effect | refused when (the refusal is at the boundary, with no effect on a live job) |
|---|---|---|---|
| WRITE (axis, index, value) | EMPTY or OPEN | stores the value; sets WRITTEN[axis][index]; EMPTY becomes OPEN | index outside the axis range of the partition in the current mode; value outside the legal range; **WRITTEN[axis][index] already set (duplicate)**; state COMMITTED, IN USE or INVALID. A refusal in OPEN makes the configuration INVALID |
| COMMIT (m, n) | OPEN | COMMITTED for (m, n) | **the WRITTEN set is not EXACTLY the rows 0 .. m - 1 and the columns 0 .. n - 1** (a missing index: incomplete; an extra index: the wrong length); m or n outside the shape contract; state EMPTY (nothing to commit), INVALID, COMMITTED, IN USE |
| CLEAR | EMPTY, OPEN, INVALID, COMMITTED | EMPTY; all WRITTEN indications cleared | IN USE (a live job's references are never withdrawn: ENG-V6) |
| START claiming references | COMMITTED, and the start's (m, n) equal the committed (m, n) | IN USE; the launch check then compares the block maxima with the references | any other state; or a different (m, n): the job is NOT launched and the product error is raised |
| START not claiming references | EMPTY | the job runs with its block maxima, as today | OPEN, INVALID or COMMITTED: not launched (a configuration is pending for this partition and the start contradicts it). PROPOSED as the conservative choice; the alternative (ignore a pending configuration) is for the stage contract's final text |
| end of the product (last row accepted), abort | IN USE | EMPTY; references are never carried to the next product, also when the next product's would be identical | - |
| reset | any | EMPTY in every partition, no completion, no error pending | - |
| mode change (FULL / SPLIT) | only when nothing is staged or in flight and no product is live (RES-7) | every configuration becomes EMPTY: the row set of a partition changes with the mode | - |

**Completeness is tracked per index, never counted.** A count of writes cannot tell m distinct rows from one row written m times, nor rows 0 .. m - 1 from another set of m rows; the proposal therefore keeps one WRITTEN indication per row and per column and compares the SET at COMMIT. An unqualified write count is not accepted as proof of completeness in any equivalent mechanism either (section 5).

## 3. The cases the owner listed

| case | handling | what is verified in Stage 3 |
|---|---|---|
| **missing references** | COMMIT refused (incomplete set), or a reference-claiming START with no COMMITTED configuration: not launched | no launch, no row, product error; a later legal configuration and job give the correct result |
| **duplicate writes** | refused at the write; the configuration becomes INVALID and must be cleared and rewritten. (Alternative for review: refuse and keep the first value without invalidating. Never: last write wins silently) | the stored value is the first one; COMMIT refused until CLEAR |
| **invalid indices** | an index outside the partition's axis range: refused at the write. An index inside the axis range and outside the job's m or n: accepted at the write, and COMMIT refused (the set is not exactly the job's) | both; in SPLIT the row range of each partition |
| **invalid values** | outside the legal reference range: refused at the write (working assumption 1 .. 254; the range is the architecture's and is not frozen: the check is parameterized by the range) | the two excluded values of the working assumption; no saturation or substitution |
| **reset** | EMPTY everywhere; a configuration in progress, committed or in use is gone; references must be written and committed again | reset in each state; nothing survives; no error pending |
| **partial configuration** | stays OPEN without bound; it is never usable; no START can use it; nothing times out. CLEAR or reset ends it | a START of either kind while OPEN is not launched |
| **mode changes** | a mode change empties every configuration; a write naming partition 1 in FULL is refused | configuration written in one mode is not usable in the other |
| **reconfiguration** | before use: CLEAR, then write and commit again. While IN USE: every WRITE, COMMIT and CLEAR is refused and the live job is unaffected. After the product: from EMPTY | each; references stable while live (ENG-V6) |
| underestimate (the mathematical bound, not local legality) | not detectable at configuration time. Detected by the launch check of the dependent job: not launched, product error | docs/200 IR-1 |

## 4. Properties the mechanism must have (acceptance of the reference-configuration part)

| id | property |
|---|---|
| RC-1 | no job that claims references is launched unless a configuration is COMMITTED for exactly its (m, n) in its partition |
| RC-2 | COMMITTED implies: every row 0 .. m - 1 and every column 0 .. n - 1 was written exactly once since the configuration was last EMPTY, each with a legal value, and no other index was written |
| RC-3 | from COMMITTED to the end of the product no reference value and no WRITTEN indication changes (ENG-V6) |
| RC-4 | every illegal action is refused at the boundary with no effect on any live job and no effect on the other partition |
| RC-5 | after reset, product end, abort, clear and mode change the configuration is EMPTY and nothing of the old one is observable |
| RC-6 | a locally illegal configuration never reaches the launch check, and a locally legal one never bypasses it: both barriers exist |
| RC-7 | no value is substituted, saturated or defaulted for a missing or illegal reference |

## 5. "A demonstrably equivalent mechanism"

Another mechanism is acceptable in the final stage contract only if it is shown to satisfy RC-1 to RC-7 by the same verification (the simulation groups and formal checks below). Not equivalent: a count of writes; a single "references valid" flag set by the environment; completeness inferred from the last index written; a commit that checks only that at least m + n writes occurred.

## 6. Invalid-input coverage (replaces the table of docs/200 section 6)

| group | input | required outcome |
|---|---|---|
| IR-1 underestimate | as docs/200: a row reference, and separately a column reference, one below its block maximum; first and last row or column; offending element first and last in K | the configuration COMMITS (it is locally legal); the job is NOT launched; product error; no row; nothing accumulated |
| IR-2 illegal value | each excluded value, on a row and on a column | refused at the write; INVALID; COMMIT refused; no launch |
| IR-3 missing | reference-claiming START with EMPTY; COMMIT with one row missing, one column missing | not launched; COMMIT refused |
| IR-4 wrong length (the carried AE-14 case) | one index beyond m, one beyond n, written and then COMMIT | COMMIT refused; pe2-n2.0 gives the invalid-format outcome for the wrong-length vector |
| IR-5 duplicate | the same index twice with the same value, and with different values | second write refused; INVALID |
| IR-6 invalid index | beyond the axis range; in SPLIT beyond the partition's rows; partition 1 in FULL | refused at the write |
| IR-7 partial | START of each kind while OPEN | not launched |
| IR-8 write, commit, clear while IN USE | each | refused; the live job's result unchanged |
| IR-9 reconfiguration | CLEAR then a new legal set before use; a new set after the product | the new set is used; nothing of the old one |
| IR-10 mode change | a set written in FULL, mode changed, START in SPLIT | not launched: the configuration is EMPTY |
| IR-11 reset | reset in OPEN, INVALID, COMMITTED, IN USE (with at least one term accumulated: a real mid-job reset) | EMPTY; no row; a following legal job is correct |
| IR-12 recovery | a legal job after each of the above | correct result |
| IS illegal shape (NA-K lifted) | k = 0; k = KMAX + 1; m or n out of range | **observation only, no pass criterion**; never evidence that illegal shapes are safe; IO-K stays OPEN |

## 7. Revised budget proposal (replaces docs/200 section 7; a PROPOSAL; nothing is released)

**Reconciliation with the separately authorized TW = 10 campaign (owner, docs/203 items 8 and 9).** docs/200 carried the targeted TW = 10 campaign inside the Stage 3 formal budget as group F-TW (300 s). The owner has since authorized that campaign SEPARATELY, with its own limits (7,200 solver-seconds, 900 s per check), conditional on the provenance work package. **It is therefore REMOVED from the Stage 3 budget: it is not counted twice, and nothing of its separate limit is moved into Stage 3.** Its condition was NOT met in this round (docs/208): the campaign has not run, none of its solver time is spent, and no completed verification work exists to account for. If it is completed later under its own authorization, Stage 3's F-2 below does not repeat it; if it is never completed, Stage 3 does not absorb it automatically: that would need the owner's decision.

### 7.1 Simulation

| group | content | runs |
|---|---|---|
| S-A1, S-A2 | ENG-R tied off at W = 48 and at W = 56 on the 44 Stage 1 workloads (deliverable D-1) | 88 |
| S-B | references equal to the block maxima, through WRITE and COMMIT, W = 56: the 44 workloads | 44 |
| S-C | references t bits high against pe2-n2.0 | 24 |
| S-D | invalid inputs IR-1 to IR-12 (was 20 runs for six groups; twelve groups now) | 28 |
| S-E | illegal shape IS (observation) | 4 |
| **planned** | | **188** |
| contingency, 25 % | | **47** |
| **simulation budget proposed** | | **235 runs** (docs/200: 225) |

**Configuration note for these runs, from the provenance work (docs/208):** the bench of the Stage 1 and Stage 2 baselines elaborates the engine at TW = 10 with CARB = 0 and NBW = 1, which is NOT the candidate configuration (CARB = 1, NBW = 2). The 44 workloads are therefore a baseline of the engine at the bench's configuration. Whether Stage 3's D-1 comparison is run at the bench's configuration (to match the recorded baselines bit for bit), at the candidate configuration (which has no recorded isolated-engine baseline), or both, must be decided in the final stage contract; "both" would add up to 88 runs and a new baseline. Not decided here.

### 7.2 Formal

| group | content | proposed reserve |
|---|---|---|
| F-P | configuration-provenance precondition on every configuration (structural; docs/201) | 0 s |
| F-1 | ENG-R tied off: control network identical to `mx_stream`'s; fallback bounded check only if not identical | 900 s |
| F-2 | the sixteen interface assertions and the job-length invariant on ENG-R; 4 x 4, 16 x 16; job length at 64 x 64 by the per-row decomposition | 2,400 s |
| F-3 | ENG-V5 launch-check soundness, with covers and a canary | 1,800 s |
| F-4 | reference configuration: RC-1 to RC-5, RC-7 as inductive properties of the configuration state (was ENG-V6 only, 600 s) | 900 s |
| F-5 | NUM-V, one-job part; RC-6 | 900 s |
| F-6 | cell with deficit against references, both widths | 300 s |
| **planned** | (F-TW removed: 300 s; F-4 raised by 300 s) | **7,200 s** |
| contingency, 50 % | | **3,600 s** |
| **formal budget proposed** | **10,800 solver-seconds; maximum individual timeout 900 s** | |

The total equals docs/200's by coincidence of the two changes; its content differs as stated.

### 7.3 Synthesis: unchanged

4 runs planned, 2 contingency: **6 runs.** Generic flow only; no mapped timing; T-1 and AC-76 stay OPEN.

### 7.4 Infrastructure the stage depends on, not part of its budget

| item | status |
|---|---|
| configuration provenance (docs/201) | implemented; its formal-flow read-back on the engine is NOT yet demonstrated (docs/208). Must be complete before the first Stage 3 campaign |
| targeted TW = 10 campaign | separately authorized, conditional, not run |

### 7.5 Summary

| class | planned | contingency | proposed budget | against docs/200 |
|---|---|---|---|---|
| simulation | 188 runs | 47 | 235 runs | + 10 (the six additional invalid-input groups) |
| formal | 7,200 s | 3,600 s | 10,800 s, 900 s per check | same total; F-TW out, F-4 enlarged |
| synthesis | 4 | 2 | 6 runs | unchanged |
| released | **nothing** | | | |

## 8. Unchanged prerequisites and obligations

Numerical architecture approval, clause-level contract approval and final stage-contract approval remain prerequisites (docs/192 P-1, P-2, P-5). The tied-off refined engine remains the first implementation deliverable. NA-K remains a named assumption; IO-K implementation and verification remain OPEN with their integrated-stage deadline. Every inherited deadline of docs/200 section 10 is unchanged.
