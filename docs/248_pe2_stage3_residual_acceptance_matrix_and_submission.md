# 248. PE-2 Stage 3: updated acceptance matrix after the residual completion, remaining limitations, submission

> Status: **SUBMISSION; STOPPED FOR THE STAGE 3 ACCEPTANCE DECISION** (owner, docs/243 section 12). **No unconditional acceptance is declared or proposed. Two formal obligations remain unmet after this round: the scale snapshot (step, cover and negative control TIMEOUT) and the approved failed-launch behaviour (a second formulation of the step TIMEOUT).** Stage 4 is not started. Architecture A remains normative; W 48 remains the production default; B56/S24 remains the selected implementation direction. `aix-arch` read only at `d3c19951`; tag `pe1_5-conditional-closure` (`be36f63`) unaltered; no production default changed; CI not triggered (NO RESULT — ACCOUNT BILLING REFUSAL).

## 1. Standing disposition, and this round against it

Owner, docs/243: **STAGE 3 IMPLEMENTATION, FUNCTIONAL SIMULATION AND CONCRETE-ENGINE A-8 CLOSURE ACCEPTED WITHIN THE APPROVED SCOPE — RESIDUAL FORMAL OBLIGATIONS OPEN.**

| item of docs/243 | result |
|---|---|
| A-8 (section 2) | **CLOSED within approved scope: recorded** (docs/246 section 2). Nothing rerun |
| dependency-aware stop policy (section 3) | implemented; 19 mock-process self-tests; committed before the checks (docs/244). It worked as intended in the run (docs/247 section 3) |
| scale snapshot (section 4) | the four prepared checks executed on the prepared models: base ESTABLISHED; **step, cover, negative control TIMEOUT.** **Obligation still unmet** |
| failed launch (section 5) | one reformulated step with its matching base case: base ESTABLISHED; **step TIMEOUT.** **Not established.** The original timeout preserved; its cause not established; my earlier hypothesis refuted |
| W 48 cell-bound base case (section 6) | **ESTABLISHED**, on the model of the recorded step, byte-identical |
| residual authorization (section 7) | seven of seven attempted, once each; 1,204.7 of 1,920 s; nothing transferred or carried over; zero simulation, synthesis, RTL change |
| fault-reporting limitation (section 8) | ACCEPTED for Stage 3 only: recorded; five integration obligations IO-F1 to IO-F5 entered in the register (docs/246 section 3; docs/101 section 23) |
| abort coverage (section 9) | reconciled: **no original mandatory criterion requires across-abort evidence for the sixteen interface assertions; no blocker** (docs/246 section 4). Limitation preserved |
| reproducibility and review (section 10) | smoke checks and the broad review accepted as recorded; a narrow non-author review of the reformulation, the base-case correspondence and the policy was made before execution (docs/245 section 7) |

## 2. Updated acceptance matrix against the original Stage 3 preregistration (docs/226 section 6; docs/227 sections 4, 5)

| id | criterion / obligation | evidence at the end of this round | status |
|---|---|---|---|
| A-1 | tied-off compatibility, H | 60 runs equal to the immutable records | **ACCEPTED within scope** (owner) |
| A-2 | tied-off compatibility, C | 42 runs; one reproduced from the committed location | **ACCEPTED within scope** |
| A-3 / F-1 | tied-off control equivalence | product machine at three sizes; abstraction's control = the engine's with real cells | **ACCEPTED** (equivalence; abstraction correspondence) |
| A-4 / F-4 | reference configuration | 28 directed cases; Q-1 to Q-6 inductive at 4 x 4, 16 x 16, 64 x 64 (reformulated; monolithic TIMEOUT preserved); abort: Q-5, group AB | **ACCEPTED within scope** (reformulated proofs, base cases, abort properties) |
| A-5 | conformance for legal jobs | 1,295 jobs bit-identical to pe2-n2.0; conditional on NA-A; 48-bit converter domain | **ACCEPTED within scope** |
| A-6 / F-5 | no row for a stopped job | directed cases; Q-8, Q-9 base and step at three sizes | **ACCEPTED within scope** (base cases) |
| A-7 / F-3, first clause | launch gate; no negative deficit reaches a cell | gate and comparison inductive at three sizes; monitors silent; data-level soundness by simulation and argument | **ACCEPTED within scope** |
| **F-3, second clause: "its slot's scale snapshot equals the references"** | scale snapshot | property written, reviewed twice; base case ESTABLISHED; **step TIMEOUT; cover TIMEOUT; negative control TIMEOUT** | **NOT MET.** Original preregistered formal obligation. Simulation conformance exists and is not a substitute |
| **A-8** / F-6, F-2 | accumulator-domain invariant | docs/246 section 2 | **CLOSED within approved scope** (owner): 4 x 4 and 64 x 64, W 56, single job, under NA-K |
| cell bound at W 48 (part of F-6) | | base (this round) and step | complete at the cell level; not part of the A-8 closure |
| A-9 (supporting) | interface assertions | tied off by transfer at 64 x 64; reference-enabled without aborts at 4 x 4 and 64 x 64; aborts excluded by the criterion itself | **ACCEPTED within scope**; coverage limitation across aborts preserved; no blocker |
| A-10 (supporting) | structural attribution | four reports; one reproduced | ACCEPTED as attribution |
| S-E | illegal shape | four observations | observation only |
| **approved after the preregistration (docs/237 section 2)** | failed-launch outcome: drop before arithmetic; EMPTY; marks cleared; no side effect; no successful output or completion of the failed job; new commit required | five directed simulation cases; F-5 (`q8_bad`, slots, rows, completions) base and step at three sizes; `q7_fail`. Group FL: two base cases ESTABLISHED; **two formulations of the step TIMEOUT**; no cover, no negative control | **NOT ESTABLISHED BY PROOF** for: the EMPTY transition, the clearing of marks, the untouched slot registers and scales. Established: nothing staged, no slot, no head activity, the indication (F-5, F-3) |

**Against the ORIGINAL mandatory criteria A-1 to A-8: all have an owner's acceptance within scope or closure, EXCEPT that the preregistration's formal obligation F-3 carried a second clause (the scale snapshot) which has no result.** Whether that clause is part of A-7 as an acceptance criterion (A-7's text in docs/226 names the monitor and "the launch gate itself is proved", not the snapshot) or only of the preregistered proof plan (docs/227 section 4) is a reading the owner has to make; I preregistered it and did not deliver it.

## 3. Exact remaining limitations and unsupported claims

| | |
|---|---|
| **scale snapshot** | not proved at any size; three timeouts; non-vacuity of its model not shown |
| **failed launch** | EMPTY transition, mark clearing, untouched slots and scales after a failure: not proved; two step timeouts; no cover or negative control for the group. Cause of the timeouts not established |
| **fault reporting** | accepted limitation for Stage 3 only: one-cycle, per-partition pulse, distinct from completion, untagged, not held, no failing index, can coincide with an earlier job's completion, no persistent product-error state. **Not complete integrated fault reporting.** IO-F1 to IO-F5 OPEN |
| **NA-K / IO-K** | legal shape assumed everywhere. **IO-K OPEN** |
| **NA-A / Reference–Operand Binding** | the binding chain is not established; every numerical result is conditional on it |
| **converter domain** | evidence only for the sign-extended 48-bit domain; **full-range W 56 converter correctness OPEN**; A-8 not generalized; persistent accumulation bounds and product-level overflow OPEN |
| A-8 | closed at 4 x 4 and 64 x 64, W 56 only; not extrapolated |
| abstraction correspondence | structural identity on one tool's netlist; the compared cone excludes the scale snapshots, `ebase`, the chain flags and the cells' own registers; `c_xc` and `c_inst_jl` have no negative control of their own |
| not at every size | job length not at 16 x 16; free-reset variants, covers and controls of F-3 to F-5 only at 4 x 4 (and in the 64 x 64 reformulated groups); groups AB, SS, FL only at 64 x 64 |
| monolithic 64 x 64 inductions; `fl_ind`; `fl2_ind`; `ss_ind`; `ss_cover`; `ss_canary` | TIMEOUT, preserved, never rerun under those names |
| covers | those of cut models show non-vacuity in the cut model |
| aborts | the sixteen interface assertions not proved across an abort; liveness of the "gone" indication not proved; **no claim of complete reference-enabled lifecycle correctness** |
| W | every 64 x 64 formal property model is W 56, `CANDIDATE-REDUCED(W)` |
| reproducibility | three smoke executions; not the campaign |
| review | non-author agents of the same model family, briefed by the author, reading only. **No independent toolchain; no human sign-off** |
| toolchain | Verilator 5.054, Yosys 0.71, z3 |
| authorization deviation | the toy rehearsal of the targeted-closure round (docs/238 section 1); no toy run since |

## 4. Inherited obligations: none closed, deadlines unchanged (docs/243 section 11)

G-2 and AC-76; IO-K; full-range W 56 converter correctness; product-level overflow; persistent multi-K correctness; target-technology feasibility; Reference–Operand Binding enforcement; distributed admission and progress; generation-safe reuse; the eleven aliasing paths; OB-2, OB-3, OB-8; C1 to C3; **new: IO-F1 to IO-F5** (integrated fault reporting); every other row of docs/101.

## 5. Decisions requested

| # | decision |
|---|---|
| 1 | how the two unmet formal obligations are to be treated: (a) accepted as recorded limitations of the isolated stage, with the simulation and the partial proofs named for what they are; or (b) a further, differently decomposed attempt (the timed-out names are final; any attempt would be new checks under a new authorization). I have no evidence that a particular reformulation would complete: my one hypothesis was wrong |
| 2 | whether the scale-snapshot clause of the preregistered F-3 is an acceptance criterion of Stage 3 or a proof-plan item (section 2, last paragraph) |
| 3 | the amendments of the numerical contract (failed launch; E3-19): the architecture owner's |
| 4 | the Stage 3 acceptance decision |

## 6. Preserved records

| record | status |
|---|---|
| Stage 3 (`results/pe2_s3`; docs/225 to docs/229) | unchanged |
| targeted closure (`results/pe2_s3c`; docs/231 to docs/236) | unchanged: 21 of 21 as expected |
| final completion (`results/pe2_s3f`; docs/238 to docs/242) | unchanged: 22 attempted, 21 as required, `fl_ind_64x64k128` TIMEOUT, six not run |
| unit tests | **311 at `9ae9549` and `438ab5d`, four tool-invoking files excluded (`test_vinfra.py`, `test_pe2_s21_cone.py`, `test_pe1_4_closure.py`, `test_cprov.py`): preserved. The excluded tests were not re-established**; 22 provenance tests at `2dee1f1` in the one authorized invocation |
| all earlier unused budgets, and this round's 715.3 s | expired |

## 7. Submission index (docs/243 section 12)

| # | item | where |
|---|---|---|
| 1 | updated Stage 3 acceptance matrix against the original preregistration | section 2 |
| 2 | final A-8 closure disposition | docs/246 section 2 |
| 3 | dependency-aware stop-policy correction and self-test evidence | docs/244; `tools/pe2_exec.py`; `tests/unit/test_pe2_exec.py` (19 tests) |
| 4 | the four scale-snapshot results | docs/247 sections 1, 2: base established; **step, cover, negative control TIMEOUT** |
| 5 | reformulated failed-launch results and base-case applicability | docs/245 section 3 (matching base case executed); docs/247 sections 1, 2: base established; **step TIMEOUT** |
| 6 | W 48 cell-bound base-case result | docs/247 section 2: **ESTABLISHED** |
| 7 | abort-coverage reconciliation | docs/246 section 4: no blocker |
| 8 | accepted isolated fault-reporting limitation and integration obligations | docs/246 section 3; docs/101 section 23 |
| 9 | complete execution accounting | docs/247 section 3; `results/pe2_s3g/ledger.jsonl` |
| 10 | exact remaining limitations and unsupported claims | section 3 |
| - | record of the owner's decision; policy; preregistration; narrow review | docs/243 (`054b0aa`); docs/244 (`c6f6da5`, updated `d6dcc3c`); docs/245 (`d6dcc3c`), no amendment; docs/245 section 7 |

## 8. Regression record

| revision | result | scope |
|---|---|---|
| `438ab5d` | 311 passed | four files excluded. Preserved |
| `d6dcc3c` (preregistration; working tree before the commit) | 320 passed (311 + 6 of `test_pe2_exec.py` + 3 of `test_pe2_s3g_plan.py`) | the same four excluded |
| `c0b6a7e` (the commit that adds this document) | **322 passed, 1 FAILED:** the frozen historical test `test_pe2_contract_review_record.py::test_register_is_append_only_and_only_the_authorized_closures_appear` rejects the capitalised word for a closure in any register row but two earlier ones; my new A-8 row of docs/101 section 23 used it. **The frozen test was not edited.** | the same four excluded |
| the following commit (register row reworded in lower case, with the reason stated in the row; my new record test adjusted to the wording; this row added) | **323 passed, 0 failed**, run on that commit before pushing | the same four excluded; `test_cprov.py` NOT run; **the excluded tests are not re-established** |

No frozen historical test and no earlier record test was modified in this round. One wording in the register follows from a frozen test (the row above): the disposition itself is unchanged and is the owner's. Two functional self-test files of mine were changed with the policy (docs/244 section 3).
