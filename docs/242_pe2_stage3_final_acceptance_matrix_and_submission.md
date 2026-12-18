# 242. PE-2 Stage 3: final acceptance matrix against the original preregistration, remaining limitations, submission

> Status: **SUBMISSION; STOPPED FOR FINAL STAGE 3 ACCEPTANCE** (owner, docs/237 section 13). **No unconditional acceptance is declared or proposed: one preregistered formal obligation (the scale snapshot) has no result, and the approved failed-launch behaviour is not established by proof (`fl_ind_64x64k128` TIMEOUT).** Stage 4 is not started. Architecture A remains normative; W 48 remains the production default; B56/S24 remains the selected implementation direction. `aix-arch` read only at `d3c19951`; tag `pe1_5-conditional-closure` (`be36f63`) unaltered; no production default changed; CI not triggered (NO RESULT — ACCOUNT BILLING REFUSAL).

## 1. Standing disposition and what this round adds

Owner, docs/237: **STAGE 3 IMPLEMENTATION AND FUNCTIONAL SIMULATION ACCEPTED WITHIN DEMONSTRATED SCOPE — TARGETED FORMAL CHECKS COMPLETE; FINAL PROOF-SCOPE AND CONTRACT CLOSURE PENDING.**

| item of docs/237 | result of this round |
|---|---|
| failed-launch decision (section 2) | recorded; implementation correspondence written (docs/238 section 2); **fault reporting at the isolated interface is NOT complete: limitation recorded exactly**; formal establishment: **base case only, step TIMEOUT** |
| A-8 applicability (section 3) | composition reviewed link by link (docs/238 section 3); the three missing correspondences machine-checked structurally (docs/241 section 3): **complete for the concrete engine at 4 x 4 and 64 x 64, under NA-K** |
| reformulated proofs (section 4) | author's review (docs/238 section 4) and non-author review (docs/240): no defect found; their correspondence to the engine with real cells now rests on `c_ref_*` |
| missing base cases (section 5) | **all four ESTABLISHED**, on models identical to the recorded steps'. A fifth step without base (cell bound at W 48) found by the review; recorded; not in the list; not run |
| scale snapshot (section 6) | property written (group SS), reviewed by the non-author; **NOT RUN** |
| failed-launch properties (section 6) | group FL: base ESTABLISHED, **step TIMEOUT**, non-vacuity NOT RUN |
| abort (section 7) | reconciled (docs/238 section 6); group AB **ESTABLISHED** with cover and negative control |
| formal authorization (section 8) | 271.1 of 3,600 s; C used no solver; nothing transferred; no retry |
| reproducibility (section 9) | **three of three PASS, every compared item equal**, one declared difference (monitors) |
| infrastructure (section 10) | every job through the shared policy; toy deviation recorded; no toy run |
| non-author review (section 11) | done before execution; 16 findings and one concern, dispositions in docs/240; independence limits stated |

## 2. Final acceptance matrix against the original Stage 3 preregistration (docs/226 section 6; docs/227 sections 4, 5)

| id | criterion / obligation | evidence at the end of this round | status (evidence; the disposition is the owner's) |
|---|---|---|---|
| A-1 | tied-off compatibility, H | 60 runs equal to the immutable records | accepted within scope (docs/230); unchanged |
| A-2 | tied-off compatibility, C | 42 runs; one of them reproduced from the committed location | accepted within scope; unchanged |
| A-3 / F-1 | tied-off control equivalence | product machine, base and step at three sizes, on the abstraction; **the abstraction's control = the engine's with real cells (`c_ref_*`)** | accepted on the abstraction; the abstraction step now checked structurally |
| A-4 / F-4 | reference configuration | 28 directed cases; Q-1 to Q-6 inductive at 4 x 4 (base, step, free reset, cover, control), **16 x 16 (base now added)**, 64 x 64 (reformulated; monolithic TIMEOUT preserved). Abort part: Q-5 and group AB | formal part complete at the three sizes within model scope |
| A-5 | conformance for legal jobs | 1,295 jobs bit-identical to pe2-n2.0; one run reproduced | accepted within scope; conditional on NA-A; 48-bit converter domain |
| A-6 / F-5 | no row for a stopped job | directed cases; Q-8, Q-9 inductive at 4 x 4, **16 x 16 and 64 x 64 (base cases now added)** | formal part complete at the three sizes (first-cycle reset at 16 and 64) |
| A-7 / F-3 | no negative deficit reaches a cell; launch gate | monitors silent; gate and comparison inductive at 4 x 4, **16 x 16 (base now added)**, 64 x 64 (reformulated) | gate proved at three sizes; data-level soundness by simulation and argument, as preregistered |
| **F-3, second clause (docs/227 section 4): "its slot's scale snapshot equals the references"** | scale snapshot | **no formal result.** Property written and reviewed; NOT RUN (allocation stopped). Simulation conformance (A-5) exists and is not a substitute | **NOT MET** |
| **A-8** / F-6, F-2 | accumulator-domain invariant | cell bound (W 56 base and step; W 48 step only); job length at 4 x 4 and all 64 rows at 64 x 64; **abstraction correspondence and accumulator-to-converter connectivity checked for ENG-R** | **complete for the concrete engine at 4 x 4 and 64 x 64, W 56, single job, under NA-K** |
| A-9 (supporting) | interface assertions | tied off at 64 x 64 by transfer; reference-enabled without aborts at 4 x 4 and 64 x 64 | met in the preregistered scope (aborts excluded by the original criterion) |
| A-10 (supporting) | structural attribution | four reports; one reproduced | accepted as attribution; no timing claim |
| S-E | illegal shape | four observations | observation only |
| **approved after the preregistration (docs/237 section 2)** | failed-launch outcome | five directed cases; F-5 `q8_bad`; `q7_fail`. Group FL: base only, **step TIMEOUT**, cover and control not run | **simulation and partial proof; the EMPTY transition and mark clearing are NOT proved** |
| abort beyond the original formal set | group AB | established at 64 x 64 | added evidence for A-4's abort requirement |

## 3. Exact remaining limitations and unsupported claims

| | |
|---|---|
| **scale snapshot** | not proved at any size |
| **failed launch** | EMPTY transition, mark clearing, untouched slots and scales after a failure: not proved (step TIMEOUT). Cause of the timeout not established |
| **fault reporting** | NOT complete at the isolated interface: one-cycle, per-partition, untagged, unlatched pulse; no failing index; no product-error state; can coincide with a completion or a "gone" indication of another job (docs/238 section 2) |
| **NA-K / IO-K** | legal shape assumed everywhere. **IO-K OPEN** |
| **NA-A / Reference–Operand Binding** | the binding chain is not established; every numerical result is conditional on it |
| **converter domain** | evidence only for the sign-extended 48-bit domain; **full-range W 56 converter correctness OPEN**; A-8 not generalized |
| **one job** | nothing for persistent multi-K accumulation or product-level overflow |
| abstraction correspondence | structural identity on one tool's netlist; the compared cone excludes the scale snapshots, `ebase`, the chain flags and the cells' own registers; `c_xc` and `c_inst_jl` have no negative control of their own |
| steps without base | the cell bound at W 48 |
| not at every size | job length not at 16 x 16; free-reset variants, covers and controls of F-3 to F-5 only at 4 x 4 (and in the 64 x 64 reformulated groups); groups SS, FL, AB only at 64 x 64 |
| monolithic 64 x 64 inductions | TIMEOUT, preserved, not rerun |
| covers | those of cut models show non-vacuity in the cut model |
| aborts | the sixteen interface assertions are not proved across an abort; liveness of the "gone" indication not proved; **no claim of complete reference-enabled lifecycle correctness** |
| W | every 64 x 64 formal property model is W 56, `CANDIDATE-REDUCED(W)`; only structural elaborations and one simulation are at the exact `CANDIDATE` configuration |
| reproducibility | three smoke executions; not the campaign |
| review | one non-author agent of the same model family, briefed by the author, reading only. **No independent toolchain; no human sign-off** |
| toolchain | Verilator 5.054, Yosys 0.71, z3 |
| authorization deviation | the toy rehearsal of the previous round (docs/238 section 1) |

## 4. Inherited obligations: none closed, deadlines unchanged (docs/237 section 12)

G-2 and AC-76; IO-K; full-range W 56 converter correctness; product-level overflow; persistent multi-K correctness; target-technology feasibility; Reference–Operand Binding enforcement; distributed admission and progress; generation-safe reuse; the eleven aliasing paths; OB-2, OB-3, OB-8; C1 to C3; every other row of docs/101. Stage 3 isolated evidence is not integrated PE correctness.

## 5. Decisions requested

| # | decision |
|---|---|
| 1 | whether the scale-snapshot checks (four, never started; models built and audited) and a REFORMULATED failed-launch step (for instance with the launch comparison also cut, which none of the properties depends on) are authorized. `fl_ind_64x64k128` itself is final and is not rerun. Everything unused has expired |
| 2 | whether a stop rule "a timeout stops the whole allocation" is what is wanted when an allocation holds two independent obligations; it is the rule I committed, and it cost the scale snapshot |
| 3 | the amendment of the numerical contract for the failed launch and for E3-19 (the architecture owner's) |
| 4 | whether the fault-reporting limitation is accepted for the isolated stage and carried as an integration obligation |
| 5 | the final Stage 3 disposition |

## 6. Preserved records

| record | status |
|---|---|
| Stage 3 (docs/225 to docs/229; `results/pe2_s3`) | unchanged: 188 of 188 planned runs passed, 233 of 235 used, 45 verification-code failures, six synthesis attempts with two script failures, 3,661.8 solver-seconds, two 64 x 64 timeouts, six amendments |
| targeted closure (docs/231 to docs/236; `results/pe2_s3c`) | unchanged: 21 of 21 as expected, 18 established and 3 negative controls, 279.2 solver-seconds, no failure, timeout, infrastructure failure, retry or amendment |
| unit tests | 287 at `cb2eeb2`; **304 at `ab96724` and `8b49eb8`, four tool-invoking files excluded (`test_vinfra.py`, `test_pe2_s21_cone.py`, `test_pe1_4_closure.py`, `test_cprov.py`): preserved. The excluded tests were not re-established**; 22 provenance tests at `2dee1f1` in the one authorized invocation |
| all earlier unused budgets | expired |

## 7. Submission index (docs/237 section 13)

| # | item | where |
|---|---|---|
| 1 | final acceptance matrix against the original Stage 3 preregistration | section 2 |
| 2 | approved failed-launch disposition and implementation correspondence | docs/238 sections 1, 2 |
| 3 | A-8 composition and applicability review | docs/238 section 3; docs/241 section 3 |
| 4 | missing base-case dispositions | docs/238 section 5; docs/241 section 4 |
| 5 | scale-snapshot property and results | property: `formal/pe2_s3f/engr_props_f.vh` (S3F_SS), docs/239 section 3; **results: NOT RUN**, docs/241 sections 1, 5 |
| 6 | failed-launch property results | docs/241 sections 1, 5: base established, **step TIMEOUT** |
| 7 | applicable abort-interface results | docs/238 section 6; docs/241 section 6 |
| 8 | refined-engine abstraction correspondence | docs/239 section 1; docs/241 section 3 |
| 9 | non-author review findings | docs/240 |
| 10 | source-relocation smoke-check results | docs/241 section 7 |
| 11 | complete execution accounting | docs/241 section 2; `results/pe2_s3f/ledger.jsonl`, `rp_ledger.jsonl` |
| 12 | exact remaining limitations and unsupported claims | section 3 |
| - | record of the owner's decision; preregistration | docs/237 (`ca06c20`); docs/239 (`c2f02d0`), no amendment |

## 8. Regression record

| revision | result | scope |
|---|---|---|
| `8b49eb8` | 304 passed | four files excluded. Preserved |
| `c2f02d0` (preregistration; working tree before the commit) | 308 passed (304 + 4 of `test_pe2_s3f_plan.py`) | the same four excluded |
| `9ae9549` (the commit that adds this document; clean tree) | **311 passed, 0 failed** (304 + 4 of `test_pe2_s3f_plan.py` + 3 of the new record test). Recorded here by the following commit, which changes this row only; the suite was run again on that commit before pushing | the same four excluded; `test_cprov.py` NOT run; **the excluded tests are not re-established** |

No frozen historical test and no earlier record test was modified in this round.
