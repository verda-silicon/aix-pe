# 235. PE-2 Stage 3 targeted closure: RESULTS

> Status: **RESULTS** of the targeted closure authorized by docs/230 and preregistered in docs/234 (commit `c30ace3`, before any check). Ledger `results/pe2_s3c/ledger.jsonl` (commit `7c04300`); one manifest per check. **21 checks attempted, 21 with the required outcome: 18 ESTABLISHED, 3 negative controls FOUND. No failure, no timeout, no infrastructure failure, no check not run, no retry, no amendment. 279.2 of 2,700 solver-seconds.** No simulation, no synthesis, no functional RTL change. Every result is a statement about `pe2/stage3/rtl/mx_stream_r.v` as it is (sha256 `2cd7c9f3...1456c`), on the control abstraction, under the named assumptions. **This document proposes no unconditional acceptance.**

## 1. Execution accounting

| allocation | total | per check | attempts | established | negative control found | failed | timeout | infrastructure failure | not run | used | longest |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A8 | 300 s | 100 s | 3 | 3 | - | 0 | 0 | 0 | 0 | **76.5 s** | 39.7 s |
| RC | 1,800 s | 300 s | 11 | 9 | 2 | 0 | 0 | 0 | 0 | **172.2 s** | 92.3 s |
| IF | 600 s | 300 s | 7 | 6 | 1 | 0 | 0 | 0 | 0 | **30.5 s** | 18.5 s |
| total | 2,700 s | - | **21** | 18 | 3 | 0 | 0 | 0 | 0 | **279.2 s** | - |

| | |
|---|---|
| preflights | three (one per batch), each without a finding: tools present; plan, harness and preregistration committed unchanged; recorded prerequisites established; every model built and audited before the first solver process |
| model builds | 11 models (2 recorded row models, of which row 62 existed; 5 for RC; 4 for IF). **No build failed.** Builds are not solver jobs and are not charged |
| ledger | 45 lines: 3 preflight, 21 attempt, 21 result. Every attempt line precedes its result; no `not_run`, `batch_stopped` or `allocation_stopped` line exists |
| unused budget | 2,420.8 s. **Expired; nothing was moved between allocations** |
| elsewhere | simulation runs: 0. Synthesis runs: 0. `test_cprov.py`: not run. CI: not triggered |
| outside the accounting, disclosed | the toy rehearsal of docs/231 section 5 (Yosys and z3 on a 20-line design without project logic) |

## 2. A8: accumulator-domain invariant

| check | model | mode | outcome | s | properties (asserted / assumed / covers) | label, configuration hash |
|---|---|---|---|---|---|---|
| `f2_jd_row62_ind_64x64k128` | row 62 | induction, k = 2 | **ESTABLISHED** | 33.1 | 192 / 135 / 0 | `CANDIDATE-REDUCED(W)`, `506e7deaab1d0b3a` |
| `f2_jd_row63_base_64x64k128` | row 63 | bounded, 3 | **ESTABLISHED** | 3.7 | 192 / 135 / 0 | the same |
| `f2_jd_row63_ind_64x64k128` | row 63 | induction, k = 2 | **ESTABLISHED** | 39.7 | 192 / 135 / 0 | the same |

With the Stage 3 record (partition check; G0 base and step; rows 0 to 61 base and step; row 62 base) all 12,420 assertions of the job-length model of ENG-R at 64 x 64 are now proved: 132 in G0, 192 in each of 64 rows. The composition argument is docs/234 sections 1.2 to 1.5, written before the checks and unchanged:

| link | status |
|---|---|
| G0 inductive on its own (no assumption but the environment) | established (Stage 3) |
| every row, relative to G0; no row assumes another; the groups partition the full set | **established for all 64 rows** (Stage 3: 0 to 61; here: 62, 63); partition established (Stage 3) |
| `jl_terms` at a cell is the cell bound's assumption `a_terms` for that cell | by the texts (the same count, the same condition, KMAX = 128) |
| cell bound for the real `mx_cell`, any deficits, W 56 and W 48, reset free | established (Stage 3, F-6) |
| the abstraction contains the real engine's behaviours | by construction, with the recorded cell check `cellctl_*`. Not a new check |
| 128 x 255^2 x 2^24 < 2^47 | arithmetic |

**Disposition recorded under docs/230 section 4: A-8 CLOSED — every accumulator value of ENG-R lies in [-2^47, 2^47), at 4 x 4 and at 64 x 64 / KMAX 128 at the candidate engine parameters, W 56, within the single-job, sign-extended W 48 converter domain.** Conditions that belong to it:

| | |
|---|---|
| **NA-K assumed** | 1 <= k <= KMAX at every accepted start. Not enforced by the engine. **IO-K OPEN** |
| abstraction | the job-length half is proved on the control abstraction; the step to the real engine is an argument (docs/234 section 1.4 iii), not an engine-level refinement check of ENG-R |
| sizes | 4 x 4 and 64 x 64. Not run at 16 x 16 |
| reset, stall, backpressure, abort, mode change, references | free in the models (docs/234 section 1.5) |
| **not generalized** | nothing about full-range W 56 conversion, persistent accumulation across jobs, or product-level overflow |
| one toolchain; no independent review | Yosys 0.71, z3 |

## 3. RC: reference configuration (F-4) and launch gate (F-3) at 64 x 64

All models: candidate engine parameters read back (R = C = 64, KMAX 128, RW = CW = 7, KW = 8, NC 2, NCB 1, CARB 1, NBW 2, TW 10; W 56 declared), label `CANDIDATE-REDUCED(W)`, configuration hash `506e7deaab1d0b3a`; reset free after the first cycle; configuration actions, reference-using starts and aborts free.

| check | group (cut points) | mode | outcome | s | asserted / assumed / covers |
|---|---|---|---|---|---|
| `rc_life_base_64x64k128` | L (`conflict`, `chk_ok`) | bounded, 4 | **ESTABLISHED** | 0.5 | 28 / 3 / 6 |
| `rc_life_ind_64x64k128` | L | induction, k = 2 | **ESTABLISHED** | 0.9 | 28 / 3 / 6 |
| `rc_ix_base_64x64k128` | IX (`conflict`, `chk_ok`) | bounded, 4 | **ESTABLISHED** | 1.3 | 20 / 33 / 4 |
| `rc_ix_ind_64x64k128` | IX | induction, k = 2 | **ESTABLISHED** | 2.9 | 20 / 33 / 4 |
| `lg_ix_base_64x64k128` | LG (`conflict`) | bounded, 4 | **ESTABLISHED** | 2.9 | 4 / 5 / 4 |
| `lg_ix_ind_64x64k128` | LG | induction, k = 2 | **ESTABLISHED** | 19.2 | 4 / 5 / 4 |
| `rc_life_cover_64x64k128` | L | cover, 16 | **ESTABLISHED**: 6 of 6 reached (steps 6 to 8) | 6.0 | |
| `rc_ix_cover_64x64k128` | IX | cover, 16 | **ESTABLISHED**: 4 of 4 reached (steps 7, 8) | 3.2 | |
| `rc_ix_canary_64x64k128` | IX + false assertion | bounded, 8 | **NEGATIVE CONTROL FOUND** (`p_canary` fails) | 8.3 | 21 / 33 / 4 |
| `lg_ix_cover_64x64k128` | LG | cover, 14 | **ESTABLISHED**: 4 of 4 reached (steps 6, 7) | 92.3 | |
| `lg_ix_canary_64x64k128` | LG + false assertion | bounded, 10 | **NEGATIVE CONTROL FOUND** (`p_canary` fails) | 34.7 | 5 / 5 / 4 |

| what is established | by |
|---|---|
| **F-4 at 64 x 64:** the lifecycle properties (Q-2 shape, Q-3 and Q-4 state, Q-5, Q-6) and, for every row and column index of both partitions, Q-1 to Q-4 | L base and step; IX base and step with L assumed (L proved first, alone) |
| **F-3 at 64 x 64:** a reference-using job is launched only with its partition IN USE; the failure indication equals the failed check of the previous cycle; and at a launch every compared row and column reference is at least its block maximum | L (`q7_gate`, `q7_fail`); LG base and step, nothing assumed |
| non-vacuity | the covers; the two negative controls |

| what the results are NOT | |
|---|---|
| not the monolithic checks | `f4_ind_64x64k128` and `f3_ind_64x64k128` stay **TIMEOUT** in the Stage 3 ledger. The closure is a different formulation of the same properties (docs/234 sections 2.2 to 2.5), not a rerun |
| not on the unabstracted control | L and IX with `conflict` and `chk_ok` free, LG with `conflict` free: sound over-approximations, each cut confirmed in the model. The covers of L and IX are covers of the cut model |
| not data-level | that no negative deficit reaches a cell for the data actually consumed stays "by simulation and argument" (A-7); the comparison is against the block maxima, whose correctness is the operand-load protocol (NA-L) |
| not the scale snapshot | no property says the output scale of a reference-using job is formed from the references (docs/234 section 2.5); that rests on the simulation conformance |
| not about the failed-launch state | no property asserts the configuration state after a failed launch check (docs/233) |
| not binding | NA-A: that the references belong to the operands is not visible to the engine |
| W | 56, declared; the candidate's is 48. W reaches only the abstracted cells and converters |

## 4. IF: interface assertions on the refined engine (supporting, A-9)

| check | model | mode | outcome | s | asserted / assumed / covers | label, hash |
|---|---|---|---|---|---|---|
| `if_s1_base_4x4k4` | 4 x 4, no cut | bounded, 10 | **ESTABLISHED** | 18.5 | 37 / 4 / 3 | `CANDIDATE-REDUCED(AW, C, CW, KMAX, KW, R, RW, W) + CANDIDATE-REDUCED(W)`, `4e3c3c4ad3d4d163` |
| `if_s1_ind_4x4k4` | the same | induction, k = 2 | **ESTABLISHED** | 2.3 | | |
| `if_s1_ind_rst_4x4k4` | 4 x 4, reset free | induction, k = 2 | **ESTABLISHED** | 1.8 | | |
| `if_s1_base_64x64k128` | 64 x 64, `conflict` and `chk_ok` cut, reset free | bounded, 3 | **ESTABLISHED** | 0.4 | 37 / 4 / 3 | `CANDIDATE-REDUCED(W)`, `506e7deaab1d0b3a` |
| `if_s1_ind_rst_64x64k128` | the same | induction, k = 2 | **ESTABLISHED** | 6.3 | | |
| `if_s1_cover_4x4k4` | 4 x 4 | cover, 14 | **ESTABLISHED**: 3 of 3 (steps 5, 6) | 0.5 | | |
| `if_s1_canary_4x4k4` | 4 x 4 + false assertion | bounded, 14 | **NEGATIVE CONTROL FOUND** | 0.7 | 38 / 4 / 3 | |

| behaviour | statement | how |
|---|---|---|
| **tied off** | the sixteen Stage 1 interface assertions hold for ENG-R at 64 x 64 at the candidate engine parameters | **by transfer, no new check** (docs/234 section 3.1): F-1 equality of every control output with `mx_stream`, and the recorded assertions of `mx_stream` at TW = 10. Not claimed at 4 x 4 or 16 x 16 (the premises are at different tag widths) |
| **reference-enabled, no abort** | the sixteen, with the ghost counting accepted starts and removing a job dropped by its launch check, hold at 4 x 4 (base, step, step with free reset) and at 64 x 64 (base and step, reset free, on the cut model) | **directly**, the seven checks above |
| aborts | **outside**: excluded by assumption `a_noabort`. Nothing is established about the interface assertions across an abort; what an abort does is covered by the directed cases and by F-5 |

A-9 is supporting. The eight `f2_s1_*` names of the Stage 3 plan stay NOT RUN. One invariant (`v_sq`) was added to the Stage 3 harness before any run, by reading (docs/234 section 3.2); it is proved, not assumed.

## 5. Deviations, defects, things found

| # | what | effect |
|---|---|---|
| 1 | **defect of the relocation edit of Stage 3 (mine):** amendment S3-A6's path edit left `STUBS` (formal runner) and `MON`, `AUTO` (simulation runner) inside a comment. The runners committed at `899ae92` and `cb2eeb2` could not have built anything | no recorded result affected (the edit followed every run). Found when the closure runner imported the constant; corrected; a static test added. docs/232 |
| 2 | harness `engr_s1_inst.vh` as committed in Stage 3 lacked an invariant and its inductive step would have failed | found by reading before any run; `v_sq` added in a new file; the old file unchanged |
| 3 | docs/227 described F-3 as also proving the scale snapshot; no such property was written or run | stated (docs/234 section 2.5); not added |
| 4 | at 16 x 16 (F-3, F-4, F-5) and for F-5 at 64 x 64, Stage 3 ran inductive steps without base cases at those sizes | stated (docs/234 section 2.6); F-3 and F-4 at 64 x 64 now have both; **F-5 at 64 x 64 and everything at 16 x 16 still have the step only** |
| 5 | no deviation from the preregistration docs/234 in any check: names, models, modes, depths, limits, order as registered | - |
| 6 | three edits of recorded Stage 3 runners (`pe2_s3.py`, `pe2_s3_formal.py`, `pe2_s3_synth.py`): the closed-stage guard, and the two restored definitions | authorized as runner corrections (docs/230 section 3); listed completely in docs/231 section 3 |

No defect of ENG-R was found by any check of the closure.
