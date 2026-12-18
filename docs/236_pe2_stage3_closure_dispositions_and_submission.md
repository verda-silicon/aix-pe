# 236. PE-2 Stage 3 targeted closure: updated acceptance-disposition matrix, remaining limitations, submission

> Status: **SUBMISSION; STOPPED FOR THE FINAL STAGE 3 ACCEPTANCE REVIEW** (owner, docs/230 section 10). **No unconditional Stage 3 acceptance is declared or proposed here**, although every newly authorized check has the required outcome: the disposition is the owner's, one contract question is open (docs/233), and the limitations of section 3 stand. Stage 4 is not started. Architecture A remains normative; W 48 remains the production default; B56/S24 remains the selected implementation direction, not adopted normatively. `aix-arch` was read with `git show` only at `d3c19951`; the tag `pe1_5-conditional-closure` (`be36f63`) is unaltered; no production default changed; CI not triggered (NO RESULT — ACCOUNT BILLING REFUSAL).

## 1. Updated acceptance-disposition matrix (criteria of docs/226 section 6)

The owner's disposition of docs/230 section 1 is the standing one: **STAGE 3 IMPLEMENTATION ACCEPTED WITHIN DEMONSTRATED SCOPE — FUNCTIONAL SIMULATION ACCEPTED; FORMAL CLOSURE INCOMPLETE.** The column "after the closure" is evidence and the implementer's reading, for the owner's final review.

| id | criterion | at the Stage 3 submission (docs/229) | owner, docs/230 | after the targeted closure (docs/235) |
|---|---|---|---|---|
| A-1 | tied-off compatibility, H | met: 60 runs equal to the immutable records | **accepted within demonstrated scope** | unchanged |
| A-2 | tied-off compatibility, C | met: 42 runs; the pinned bench supports C unmodified | **accepted within demonstrated scope** | unchanged |
| A-3 | tied-off control equivalence | met on the control abstraction at 4 x 4, 16 x 16, 64 x 64 | **accepted on the stated abstraction** | unchanged |
| A-4 | reference configuration | 28 directed cases pass; proofs at 4 x 4 and 16 x 16; **64 x 64 TIMEOUT** | the 28 cases accepted; formal closure incomplete | **formal part now ESTABLISHED at 64 x 64 by the reformulated proofs** (lifecycle group, per-index group at a symbolic index; base and step; cover; negative control). The monolithic check stays TIMEOUT. On the control abstraction with two cut points. **Open beside it: the failed-launch question Q-FL (docs/233)** |
| A-5 | conformance for legal jobs | met: 1,295 jobs bit-identical to pe2-n2.0, conditional on NA-A, inside the 48-bit converter domain | **the 1,295 jobs accepted** | unchanged |
| A-6 | no row for a stopped job | met: directed cases; F-5 | (not listed separately) | unchanged. Stated now: F-5 has its base case at 4 x 4 only; at 16 x 16 and 64 x 64 the inductive step alone |
| A-7 | no negative deficit reaches a cell | monitors silent; gate proved at 4 x 4, 16 x 16; **64 x 64 TIMEOUT** | formal closure incomplete | **launch gate and launch comparison now ESTABLISHED at 64 x 64** (base and step; cover; negative control). Data-level soundness remains by simulation and argument, as preregistered |
| **A-8** | accumulator-domain invariant | **not fully established**: rows 62, 63 not proved | formal closure incomplete | **CLOSED under docs/230 section 4: the three remaining checks ESTABLISHED; all 64 rows; composition argument docs/234 section 1.** Within the single-job sign-extended W 48 converter domain; under NA-K; job-length half on the abstraction |
| A-9 | interface assertions (supporting) | no result | - | **MET for the stated scope:** tied off at 64 x 64 by transfer; reference-enabled without aborts directly at 4 x 4 and 64 x 64. Aborts outside |
| A-10 | structural attribution (supporting) | reported; no claim | **accepted as structural attribution** | unchanged |
| S-E | illegal shape | observation only | - | unchanged |

**Implementer's reading, not a disposition:** the three formal gaps named in docs/229 section 1 (A-8 rows, the two 64 x 64 inductions, A-9) each now have a result with the required outcome. What stands between this and a statement without qualification is listed in sections 2 and 3, and is not small.

## 2. Open question and decisions requested

| # | item | where |
|---|---|---|
| 1 | **Q-FL, failed launch:** post-acceptance fault (configuration EMPTY: what the RTL does) or deferred refusal (configuration back to COMMITTED)? Four sub-questions. **Not approved; RTL not changed. If the answer is "COMMITTED", the RTL changes and the lifecycle, per-index and interface results of the closure are results about the previous RTL** | docs/233 |
| 2 | E3-19: the versioned clarification or amendment is the architecture owner's to issue; the RTL follows the release | docs/230 section 8 |
| 3 | whether A-8 is confirmed closed with the composition as argued (in particular step iii: abstraction by construction and the cell check, without an engine-level refinement check of ENG-R) | docs/234 section 1.4; docs/235 section 2 |
| 4 | whether the reformulated 64 x 64 proofs are accepted in place of the timed-out monolithic ones | docs/234 section 2; docs/235 section 3 |
| 5 | the final Stage 3 disposition | - |

## 3. Remaining limitations and unsupported claims

| | |
|---|---|
| **NA-K / IO-K** | legal shape is assumed in every proof and pass criterion. The engine does not check k against KMAX. **IO-K OPEN.** A-8 is conditional on it |
| **NA-A / Reference–Operand Binding** | every numerical result is conditional on the references being those of the operands. **The binding chain is not established.** The launch check compares with block maxima of whatever is loaded |
| **converter domain** | converter evidence only for accumulator values in the sign-extended 48-bit domain. **Full-range W 56 converter correctness OPEN.** A-8 shows the engine stays inside that domain for one job; it does not widen the converter evidence |
| **one job** | nothing is evidence for persistent multi-K accumulation, product-level overflow or K accounting |
| **abstraction** | every control proof of ENG-R is on the stub abstraction; the closure's 64 x 64 proofs additionally cut `conflict` (and `chk_ok` where stated). **No engine-level refinement check of ENG-R against its abstraction exists** |
| **steps without base cases** | F-3, F-4, F-5 at 16 x 16, and F-5 at 64 x 64: inductive step only (base at 4 x 4) |
| **not proved at all** | that the output scale of a reference-using job is the references' (simulation only); anything across an abort in the interface assertions; job length at 16 x 16 |
| **monolithic 64 x 64 inductions** | TIMEOUT, preserved, never rerun |
| **W** | all 64 x 64 formal models are at W 56 (declared); none at the candidate's W 48. The label is `CANDIDATE-REDUCED(W)`, not `CANDIDATE` |
| **reproducibility after relocation** | byte identity established; simulation and synthesis recipes not re-executed at the new path; one defect of the relocation edit found and corrected (docs/232) |
| **evidence scope** | H is not evidence at C nor the reverse; isolated-engine evidence is not integrated PE correctness |
| **toolchain and review** | one toolchain (Verilator 5.054, Yosys 0.71, z3). **No independent review of Stage 3 or of this closure**, human or agent; the inductiveness of the new property files was checked by the author by hand and then by the solver |
| synthesis | structural attribution only; no frequency, area or closure statement |

## 4. Inherited obligations: none closed, deadlines unchanged (docs/230 section 9)

Full-range W 56 converter correctness; product-level overflow; persistent multi-K correctness; G-2 and AC-76; target-technology feasibility; Reference–Operand Binding enforcement; distributed admission and progress; generation-safe reuse; the eleven aliasing paths; OB-2, OB-3, OB-8; C1 to C3; IO-K; every other row of docs/101.

## 5. Preserved execution records (docs/230 section 2)

| record | where it stands, unchanged |
|---|---|
| 188 of 188 planned simulation runs passed; 233 of 235 consumed; the 45 verification-code failures (43 ERROR in one batch, 1 FAIL, 1 INCOMPLETE) | `results/pe2_s3/ledger.jsonl`; docs/228 |
| six synthesis attempts, two script failures | the same |
| 3,661.8 solver-seconds; both 64 x 64 induction timeouts | the same |
| six preregistration amendments S3-A1 to S3-A6 | docs/227 section 10 |
| 287 unit tests passed at `cb2eeb2`, four files excluded; 22 provenance tests at `2dee1f1` in the one authorized invocation | docs/229 section 7 |
| unused Stage 3 budgets | expired; the three Stage 3 runners refuse to start (docs/231) |

No ledger line, manifest or result of Stage 3 was edited. `git diff cb2eeb2 -- results/pe2_s3 docs/225* docs/226* docs/227* docs/228* docs/229*` is empty.

## 6. Submission index (docs/230 section 10)

| # | item | where |
|---|---|---|
| 1 | updated acceptance-disposition matrix | section 1 |
| 2 | fail-fast infrastructure correction and self-test evidence | docs/231; `tools/pe2_exec.py`; `tests/unit/test_pe2_exec.py` (13 tests) |
| 3 | committed targeted-closure preregistration | docs/234, commit `c30ace3`, before every check; no amendment |
| 4 | A-8 results and composition argument | docs/235 section 2; docs/234 section 1 |
| 5 | reference-configuration and launch-gate results | docs/235 section 3; docs/234 section 2 |
| 6 | supporting interface-assertion results | docs/235 section 4; docs/234 section 3 |
| 7 | failed-launch semantic question and actual transition evidence | docs/233 |
| 8 | source-relocation record | docs/232 (r1) |
| 9 | complete execution accounting | docs/235 section 1; `results/pe2_s3c/ledger.jsonl` |
| 10 | remaining limitations and unsupported claims | sections 2 to 4 |
| - | record of the owner's decision | docs/230, commit `a8d413a`, before everything |

## 7. Regression record

| revision | result | scope |
|---|---|---|
| `cb2eeb2` | 287 passed | four tool-invoking files excluded (`test_vinfra.py`, `test_pe2_s21_cone.py`, `test_pe1_4_closure.py`, `test_cprov.py`). Preserved |
| `c30ace3` (preregistration commit; working tree before the commit) | 300 passed (287 + 13 of `test_pe2_exec.py`) | the same four excluded |
| `ab96724` (the commit that adds this document; clean tree) | **304 passed, 0 failed** (287 + 13 of `test_pe2_exec.py` + 4 of the new record test). Recorded here by the following commit, which changes this row only; the suite was run again on that commit before pushing | the same four excluded; `test_cprov.py` NOT run (its tool `tools/cprov.py` is unchanged since `2dee1f1`) |

No frozen historical test was modified. No earlier record test was modified in this round. The new record test `tests/unit/test_pe2_stage3_closure_record.py` compares fixed revisions and committed files only.
