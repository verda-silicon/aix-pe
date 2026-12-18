# 200. PE-2 Stage 3: PROPOSED stage contract and execution-budget proposal (isolated engine; product-wide reference support for one job)

> Status: **PROPOSED STAGE CONTRACT AND BUDGET PROPOSAL; DOCUMENTATION ONLY** (owner, docs/194 item 8). **Preparing this document is not implementation authorization. Stage 3 is NOT STARTED and remains NOT AUTHORIZED: no RTL, harness, test, run, solver check or synthesis exists or is started for it.** It is the document that prerequisite P-5 of docs/192 asks for, written ahead of P-1 (numerical architecture) and P-2 (clause-level contract approval), which stay NOT MET. It is not a preregistration: an authorized Stage 3 would preregister the exact matrix from this contract, with source hashes, before its first run. Every inherited safety obligation and deadline is preserved (section 10). Architecture A remains normative; B56/S24 is the design direction; W = 48 is the production default and stays the default of every module.

## 1. Scope

| | |
|---|---|
| what Stage 3 builds | a refined engine **ENG-R**, a NEW module beside `rtl/matrix/mx_stream.v`, which stays unmodified and the default. First tied off to behave as `mx_stream` (deliverable D-1); then with product-wide REFERENCE support for ONE JOB PER PRODUCT: reference registers, the deficit multiplexers, the launch check, the product-error indication (docs/114 D3, D5, D7; docs/183 section 3) |
| what it does NOT build | continuation across blocks (`kpos` other than SINGLE), suppressed first, ownership across blocks, running K, abort and flush of a product, partition-local flush (Stage 4, Stage 6); command admission (Stage 7); anything of the L1, DMA, sequencer, context manager, system side; W = 64 / S = 32; any change of `mx_cell` arithmetic other than what D-3 needs at its inputs; any production default |
| sizes | 8 x 8 and 16 x 16 (regression), 64 x 64 (primary); formal at 4 x 4 and the sizes named in section 7 |
| accumulator width | ENG-R is exercised at W = 48 and at W = 56; S = 24 at both |
| configuration | every run at parameters RESOLVED from `spec/pe1_5/candidate_configuration.yaml` and labelled by rule (docs/201); reduced sizes declared. In particular the tag width is the candidate's (10), not the module default |

## 2. Isolation

| question (owner's rule, docs/129 section 4: the module list is necessary, not sufficient) | answer for Stage 3 |
|---|---|
| instantiated modules | ENG-R, `mx_cell`, `win2f32`, `mx_feed`, and for simulation the engine bench with its L0 model and `drain_fwd`, as in Stage 1 (docs/132 section 2). Nothing of `rtl/l1`, `rtl/sys`, no DMA engine, no descriptor issuer, no ownership table |
| dependence on L1 ownership (OB-2, OB-3), external accounting or progress (OB-8), arbitration (AC-70), issuer guarantees (C1 to C3)? | none: no L1, no region, no external side, no descriptor; operands and references are bench inputs |
| dependence on the memory-ownership or manager-authority decisions (docs/195 to docs/199)? | none: no region exists in the stage |
| what the results DO rest on | the named assumptions of section 3, and nothing else |

## 3. Named environmental assumptions (each appears by name in the preregistration, in every manifest's assumption provenance and beside every result that depends on it)

| name | assumption | kind | note |
|---|---|---|---|
| **NA-K (IO-K)** | at every `start`: 1 <= k <= KMAX, 1 <= m <= R (R / 2 in SPLIT and for partition 1), 1 <= n <= C | **the explicit named legal-K (legal-shape) harness assumption** decided by the owner (docs/187 item 7) | results under it hold "for legal shapes"; **never reported as a discharge of IO-K.** No command-admission implementation is built for it. Runs WITHOUT it: section 6, group IS |
| NA-R | reset is applied before use; in formal, forced in the first cycle and free afterwards | harness | as Stage 1 |
| NA-O | `out_ready` is driven from registered state | harness | the engine's stated requirement |
| NA-L | load sequencing: no operand context is loaded while a job reads it; no `start` before its contexts are loaded | harness (the future sequencer's S-G9) | simulation only |
| NA-W | references are written only while no product is live in the partition | harness; **also checked by ENG-R** (a write while live is not taken: ENG-V6) | the assumption is on the bench's normal runs; the invalid-input group drives the violation |
| NA-D | formal: operand write ports tied off, operand data arbitrary | harness | control results only, as Stage 1 |
| **not assumed** | that references are valid, present, well-formed or of the right extent | - | those are the stage's invalid-input coverage (section 6) |

## 4. Applicable numerical semantics

For one output element of a ONE-BLOCK product with references (docs/125 section 1 restricted to one block; docs/183 PA-R1 to PA-R5, PA-V4 to PA-V7):

| item | definition |
|---|---|
| operands, product | as the existing engine prepares them: sign, 8-bit significand, effective biased exponent ee (1 for zero, subnormal, NaN, infinity); exact 16-bit product |
| references | `ea` per row, `eb` per column; legal values are those of the approved metadata contract (working assumption 1 .. 254; NOT frozen) |
| alignment | deficit d = (ea - ee(a)) + (eb - ee(b)); the product enters at bit S - d; bits below bit 0 truncated toward zero per product; d >= S + 16 contributes nothing; **a negative deficit never reaches a cell** |
| accumulator | W bits two's complement; for one block of at most KMAX = 128 terms the magnitude is at most 128 x 65,025 x 2^24 < 2^47 at either width, with or without references (a deficit only lowers a term) |
| conversion | once, value = accumulator x 2^(ea + eb - 268 - S), round to nearest even to binary32, gradual underflow, overflow to infinity; exact zero gives +0; a non-zero accumulator whose magnitude rounds to zero gives a zero of its sign |
| special values | sticky; the flags decide |
| references absent | a SINGLE job without references uses its block's own maxima: today's behaviour, bit for bit |
| checker | the versioned software model pe2-n2.0 (`model/pe2/numerics_n2.py`), taking the references as inputs; AE-14 PARTIAL with its software component closed |
| quality | slack is REPORTED and never a pass or fail condition of this stage (docs/183 PA-Q1) |

**Full-range converter dependency.** One block keeps every accumulator value inside the sign-extended 48-bit domain, the only domain on which the W = 56 converter has any proof (differential, docs/151). **Stage 3 neither exercises nor claims the converter outside that domain, and makes no statement about the values only a multi-block product produces: AE-1 (docs/183 PA-V1 to PA-V6) stays OPEN, NOT STARTED, at Stage 5 with its own plan and budget.** The reference-derived scale reaches the converter as `ebase`, which the differential proof covers over all its values; agreement with the SPECIFIED result is by simulation against pe2-n2.0 only.

## 5. Deliverables, in order (docs/192 section 3)

| # | deliverable | gates |
|---|---|---|
| **D-1** | **ENG-R tied off** (every refinement input inactive): cycle- and bit-identical to `mx_stream` on the Stage 1 suite at W = 48, and to the Stage 2 W = 56 record at W = 56; control equivalence established or the first differing signal named | everything after it. **No reference logic is accepted before D-1** |
| D-2 | the isolation harness with the named assumptions and the recorded resolved configuration | D-3 |
| D-3 | reference support for one job: registers, deficit selection, launch check, product error, the format and completeness check of section 6 | acceptance |
| D-4 | feed-path structural attribution (generic flow), reported with no pass threshold, as an input to AC-76 | - |

Design points of D-3 that docs/114 does not settle and the preregistration must fix (PROPOSED here for review, not decided): where the legal-value check of a reference sits (at the reference write, or at launch); how ENG-R knows that every reference a job needs was written since the last product (a per-row and per-column written indication, cleared at the product's end and at reset), which is the isolated engine's form of "missing" and "wrong length"; whether the launch check is evaluated in the launch cycle or the one before.

## 6. Behaviour to be verified

**Reference consumption.** References are written while no product is live; stable from launch to the job's last row (ENG-V6); used for every term and for the conversion; a job with references equal to its block maxima reproduces the job without references bit for bit; a reference t bits high gives pe2-n2.0's result for those references.

**Single-job compatibility.** ENG-C1 / ENG-V1: with no references ENG-R equals `mx_stream` at every output and every cycle, at W = 48; at W = 56 it equals the recorded Stage 2 behaviour. This is what keeps every existing engine record evidence about ENG-R.

**Reset behaviour.** After reset: no product live, no reference written, no product error pending, no owned row, no valid slot, no travelling valid; a reset in mid job leaves nothing and produces no further row; references must be written again before the next job that uses them; a reset between the reference write and `start` discards the references. The Stage 1 cover that was read as "a reset in mid job" does not show one (docs/188 section 1): Stage 3 needs a cover that does (an accepted job, at least one term accumulated, then reset).

**Invalid-input coverage (required; driven WITHOUT the assumption concerned, in separately named runs).**

| group | input | required outcome |
|---|---|---|
| IR-1 underestimate | a row reference, and separately a column reference, one below its block maximum; at the first and at the last row or column of the job; with the offending element first and last in K | the job is NOT launched; product error; no row on the output; nothing accumulated (docs/183 PA-R4, PA-R10) |
| IR-2 illegal value | a reference outside the legal range (the two excluded values of the working assumption) | invalid metadata; not launched; no row |
| IR-3 missing | a job that claims references with none written since the last product | not launched; no row |
| IR-4 incomplete (the engine form of the wrong-length vector; the carried AE-14 case) | references written for fewer rows or columns than the job's m or n | not launched; no row; pe2-n2.0 gives the invalid-format outcome for the wrong-length vector |
| IR-5 write while live | a reference write during a live job | not taken; the live job's result unchanged |
| IR-6 recovery | a legal job after each of IR-1 to IR-5 and after reset | correct result; nothing left from the invalid one |
| **IS illegal shape (NA-K lifted)** | k = 0; k = KMAX + 1; m or n out of range | **observation only, NO pass criterion:** the engine compares nothing with KMAX today and no outcome is defined. The run records what ENG-R does. It is never evidence that illegal shapes are safe, and it does not touch IO-K, which stays OPEN with its integrated-stage deadline |

## 7. Verification matrix and budget proposal

Budgets are PROPOSALS for a future authorization; none exists today. They are sized from recorded costs, cited per row. Rules as in every earlier stage: preregistered and committed before execution; a timed-out check is never rerun; no name reused; a ledger line before every run; unfavourable results preserved; no borrowing between classes; nothing weakened to fit a budget.

### 7.1 Simulation

| group | content | runs |
|---|---|---|
| S-A1 | ENG-R tied off at W = 48 against the Stage 1 baseline: the 44 Stage 1 runs | 44 |
| S-A2 | ENG-R tied off at W = 56 against the Stage 2 records: the same 44 workloads | 44 |
| S-B | references equal to the block maxima, W = 56: the 44 workloads; bit for bit equal to S-A2 | 44 |
| S-C | references t bits high against pe2-n2.0: t in {1, 2, 4, 8, 24, 40} (40 = S + 16: no contribution) on rows, on columns and on both, at 8 x 8 and 16 x 16; 4 runs at 64 x 64 | 24 |
| S-D | invalid inputs IR-1 to IR-6 and the reset cases, at 8 x 8 and 16 x 16; 2 at 64 x 64 | 20 |
| S-E | illegal shape IS (observation) | 4 |
| **planned** | | **180** |
| contingency (development, failures, reruns under new names) | 25 % | **45** |
| **simulation budget proposed** | | **225 runs** |

docs/129 proposed 96 runs for this stage; the difference is D-1 at two widths on the full Stage 1 suite (88 runs), which docs/129 had placed in stage 1 and which the owner moved to the stage that first changes the engine.

### 7.2 Formal

| group | content | size | recorded cost of the nearest existing check | proposed reserve |
|---|---|---|---|---|
| F-P | **configuration provenance precondition:** the pre-execution candidate-consistency check on every configuration used (docs/201); structural | all | none (no solver) | 0 s |
| F-TW | **the targeted TW = 10 campaign** of docs/188 section 4 on the UNMODIFIED engine: 13 structural and 8 solver checks (owner, docs/194 items 1 and 9: in the first applicable formal budget, after the provenance infrastructure is ready) | 4 x 4, 16 x 16, 64 x 64 | about 25 s for the eight solver counterparts | 300 s (120 s per check) |
| F-1 | ENG-R tied off: control network identical to `mx_stream`'s (structural); if not identical, the first differing signal and a bounded sequential check | 4 x 4; 16 x 16 and 64 x 64 structural | 0 s structural | 900 s (only used if the structural identity fails) |
| F-2 | the sixteen Stage 1 interface assertions and the job-length invariant on ENG-R (restated set, induction k = 2 under AM-1), with references present | 4 x 4 and 16 x 16; job length at 64 x 64 by the per-row decomposition | 4 x 4: under 30 s; 16 x 16: about 250 s; 64 x 64 per-row: 1,015 s (docs/176) | 2,400 s |
| F-3 | ENG-V5 launch-check soundness: no negative deficit reaches a cell; inductive, with covers and a canary | 4 x 4; one further reduced size | new; no counterpart | 1,800 s |
| F-4 | ENG-V6 reference stability and write-while-live; the written indication cleared at product end and reset | 4 x 4 | new | 600 s |
| F-5 | NUM-V, one-job part: no output row is valid for a job that raised product error; with free reset | 4 x 4 | new | 900 s |
| F-6 | cell with deficit against references: the W = 56 accumulator stays the sign extension of the W = 48 one and inside the one-block bound | module level | cell proofs: under 50 s (docs/171) | 300 s |
| **planned** | | | | **7,200 s** |
| contingency | 50 % (new property classes F-3 to F-5 have no recorded cost) | | | **3,600 s** |
| **formal budget proposed** | **10,800 solver-seconds; maximum individual timeout 900 s** | | | |

docs/129 proposed 8 solver-hours (28,800 s) for this stage. The lower figure rests on the decomposed proofs' recorded costs; the monolithic forms (whole-engine miters, the monolithic 64 x 64 job-length induction) timed out in earlier stages, are not proposed and would not be rerun.

### 7.3 Synthesis

| group | content | runs |
|---|---|---|
| Y-1 | generic flow, matched pairs, ENG-R tied off against ENG-R with references: 8 x 8 and 16 x 16 | 4 |
| Y-2 | feed-path attribution on the 16 x 16 pair (D-4) | included |
| contingency | | 2 |
| **synthesis budget proposed** | | **6 runs** |

No technology-mapped timing, STA, placement or 64 x 64 synthesis is proposed: T-1 target-technology feasibility and AC-76 stay OPEN with their own deadline, and the generic flow gives no physical timing (owner, docs/131).

### 7.4 Summary

| class | planned | contingency | proposed budget |
|---|---|---|---|
| simulation | 180 runs | 45 | 225 runs |
| formal | 7,200 s | 3,600 s | 10,800 solver-seconds, 900 s per check |
| synthesis | 4 runs | 2 | 6 runs |
| functional RTL changes to existing modules | **zero** (ENG-R is new; `mx_stream`, `mx_cell`, `win2f32` unmodified unless the preregistration shows D-3 needs a new cell input, in which case a refined cell is a new module too) | | |
| infrastructure precondition | the provenance work package (docs/201), separately authorized, before the first campaign | | |

## 8. Acceptance

| # | criterion | evidence |
|---|---|---|
| A-0 | D-1: tied-off identity at both widths on every run of S-A1 and S-A2; F-1 | per-run identity table; the structural result |
| A-1 | references = block maxima reproduce S-A2 bit for bit | S-B |
| A-2 | ENG-V5; AE-2: no saturated or wrapped deficit for an accepted job | F-3; IR-1 |
| A-3 | ENG-V6 | F-4; IR-5 |
| A-4 | IR-1 to IR-6: the required outcome in every case; no row for an invalid job (the one-job part of AE-3 / NUM-V); the carried AE-14 case (wrong-length vector) agrees with pe2-n2.0 | S-D; F-5 |
| A-5 | references t bits high: bit equality with pe2-n2.0 on every element | S-C |
| A-6 | every result names the assumptions it rests on; results under NA-K are reported as conditional on IO-K; the IS observations are reported as observations | the report |
| A-7 | every configuration is labelled by rule from resolved parameters; no result is labelled "candidate" unless the consistency check says so | manifests; docs/201 |
| A-8 | the sixteen interface assertions and the job-length invariant hold on ENG-R | F-2 |
| not an acceptance criterion | any timing, area or frequency figure (D-4 is reported); any slack threshold; anything about multi-block products |

## 9. Stop and review

| condition | action |
|---|---|
| any difference between tied-off ENG-R and `mx_stream` in a single job | STOP; report the first difference; no reference logic is accepted |
| one bit of difference from pe2-n2.0 | STOP; the reference model is re-examined before the RTL |
| a row observed for an invalid job | STOP: a safety failure |
| an invariant not inductive after its planned strengthening | STOP with the counterexample class named; not retried under the same name |
| a budget exhausted | STOP; what is unfinished is reported as unfinished |
| rollback | ENG-R with no references is D-1; `mx_stream` is untouched and remains the default throughout |

## 10. Inherited obligations and deadlines: preserved, not consumed by this stage

| obligation | deadline (unchanged) | relation to Stage 3 |
|---|---|---|
| OB-2, OB-3 (independent composition review); OB-8; C1 to C3; AC-70; IO-G; producer contract | entry of Stage 7 (AC-70: before the Stage 7 contract is finalized; producer contract: before integrated Architecture B) | not touched; the stage instantiates none of what they concern |
| **IO-K** implementation and verification | the integrated stage that adds admission; Stage 7 at the latest. Engine-side `ksum`: Stage 4 | NA-K is an assumption; not discharged |
| AE-1 | Stage 5, separate plan and budget | domain not exceeded (section 4) |
| AE-2, AE-3 (one-job part), AE-12 (lifetime in the engine), ENG-V5, ENG-V6, ENG-C1 / ENG-V1 | Stage 3 acceptance | A-0 to A-5 |
| AE-3 across blocks, ENG-V2 to V4, V7 to V9, AE-13, partition-local flush | Stages 4 to 6 | not in scope |
| TW = 10 candidate equivalence | first applicable formal budget | F-TW |
| T-1, AC-76, AC-75 | before the PE-2 physical feasibility review | D-4 is an input only |
| AC-38 / AC-81 (CI) | before unconditional PE-1.5 verification closure | results labelled NO CI RESULT; the `ci.yml` workflow would not reproduce them |
| everything else in docs/185 section 2 as amended by docs/192 | unchanged | - |

## 11. What must still happen before this contract can be used

| | |
|---|---|
| P-1 | the numerical architecture: adoption of B, or the owner's explicit authorization of Stage 3 as isolated, reversible design work. NOT MET. JOINT |
| P-2, P-3 | clause-level approval of the clauses this stage implements (docs/183 sections 0 to 3, 6, PA-V7; docs/196 does not change them). NOT MET. JOINT in part |
| P-5 | this document reviewed and approved, a budget released, and the preregistration written from it |
| P-6 | the provenance infrastructure implemented (docs/201), separately authorized |
