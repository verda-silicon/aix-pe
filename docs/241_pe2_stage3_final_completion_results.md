# 241. PE-2 Stage 3 final completion: RESULTS

> Status: **RESULTS** of the final completion authorized by docs/237 and preregistered in docs/239 (commit `c2f02d0`, before any check; no amendment). Ledger `results/pe2_s3f/ledger.jsonl` (commit `028359d`). **28 jobs planned; 22 attempted; 21 with the required outcome; ONE TIMEOUT (`fl_ind_64x64k128`, 240 s), which by the preregistered rule stopped allocation B: SIX CHECKS NOT RUN, among them every scale-snapshot check.** 271.1 of 3,600 solver-seconds. No infrastructure failure, no build failure, no retry. No functional RTL change. **The scale-snapshot obligation is NOT met and the approved failed-launch behaviour is NOT established by proof. That is stated first.** No acceptance is proposed here.

## 1. What is not established in this round

| | |
|---|---|
| **failed-launch properties (group FL)** | base case `fl_base_64x64k128` ESTABLISHED (20.2 s). **Inductive step `fl_ind_64x64k128`: TIMEOUT at its 240 s limit. Final; not run again.** A base case alone proves nothing beyond reset exit. `fl_cover`, `fl_canary`: NOT RUN |
| **scale snapshot (group SS)** | `ss_base`, `ss_ind`, `ss_cover`, `ss_canary`: **NOT RUN** (allocation stopped). The formal obligation promised in docs/227 section 4 remains unmet. Simulation evidence is not offered in its place |
| why the allocation stopped | docs/239 section 0, stop condition (2): "a failed or timed-out check: its result is final; its allocation stops". 939.8 s of allocation B were unused and have expired; I did not continue with SS, which does not depend on FL, because the committed rule says the allocation stops. **The order FL-before-SS was my change after the non-author review (so that SS could not forfeit FL); it produced the opposite loss** |
| cause of the timeout | **not established.** Not investigated by any run. Observation only: the abort group, on the same engine with `chk_ok` also cut, completed its step in 0.7 s; group FL kept the engine's launch comparison (128 + 128 comparators against the block-maximum memories) in the model although none of its nine properties depends on the comparison's value, and adds previous-cycle copies of four memory reads. A step with `chk_ok` cut would be a sound over-approximation of the same properties. That is a hypothesis for a possible reformulation, which needs a new authorization |

## 2. Execution accounting

| allocation | total | per check | planned | attempted | as required | timeout | failed | infrastructure failure | not run | used | longest |
|---|---|---|---|---|---|---|---|---|---|---|---|
| C abstraction correspondence | 1,200 s | 300 s | 9 structural | 9 | 9 (8 established, 1 negative control found) | 0 | 0 | 0 | 0 | **0 s** (no solver) | - |
| A missing base cases | 600 s | 300 s | 4 | 4 | 4 established | 0 | 0 | 0 | 0 | **7.0 s** | 3.7 s |
| B scale snapshot, failed launch | 1,200 s | 300 s | 8 | **2** | 1 established | **1** | 0 | 0 | **6** | **260.2 s** | 240.0 s |
| D abort | 600 s | 300 s | 4 | 4 | 4 (3 established, 1 negative control found) | 0 | 0 | 0 | 0 | **3.9 s** | 1.5 s |
| solver total | 3,600 s | | 25 | 19 | 18 | 1 | 0 | 0 | 6 | **271.1 s** | |
| RP1, RP2, RP3 reproducibility | 3 executions | 1 | 3 | 3 | 3 pass, every compared item equal | - | 0 | 0 | 0 | 3 of 3 | - |

| | |
|---|---|
| ledger | 58 lines: 7 preflight (C, A, B, D, RP1, RP2, RP3; none with a finding), 22 attempt, 22 result, 6 not_run, 1 allocation_stopped |
| model builds | all in preflight; none failed; no amendment of docs/239 |
| unused solver budget | 3,328.9 s. **Expired; none transferred.** Allocation C's 1,200 s were not used because the structural evidence was sufficient |
| simulations | exactly 2 (RP1, RP2). Synthesis: exactly 1 (RP3). No other simulation or synthesis |
| toy runs | **none in this round.** The toy rehearsal of the previous round is a recorded authorization deviation (docs/238 section 1) |
| `test_cprov.py` | not run. CI not triggered |

## 3. Allocation C: abstraction correspondence of the refined engine (structural; no solver)

| check | outcome | detail |
|---|---|---|
| `c_ref_neg_4x4k4` | **NEGATIVE CONTROL FOUND** | with CARB changed on one side the comparison reports `state: differs: dut.rr` and nothing else |
| `c_ref_4x4k4`, `c_ref_16x16k128`, `c_ref_64x64k128` | **ESTABLISHED** | closure of the 22 control, status and refinement outputs: ENG-R with real `mx_cell` and `win2f32` (W 56) = ENG-R on the control abstraction (W 56) = ENG-R with real cells at W 48. 108, 264, 888 state elements; no unnamed free value; no structural problem |
| `c_xc_4x4k4`, `c_xc_16x16k128`, `c_xc_64x64k128` | **ESTABLISHED** | 16 / 256 / 4,096 cells and 4 / 16 / 64 converters: the accumulator input of converter j depends bit for bit only on the accumulators of column j of every row, and on no other cell or converter output; cell (i, j) receives the valid and first of cell (i, j - 1); no enable, reset or column-0 valid / first depends on a cell or converter output; interconnect identical at W 48 and W 56 |
| `c_inst_jl_4x4k4`, `c_inst_jl_64x64k128` | **ESTABLISHED** | the job-length instrumentation leaves the closure of the 22 outputs unchanged |

Labels: the W 48 elaborations are `CANDIDATE` at 64 x 64, the W 56 ones `CANDIDATE-REDUCED(W)`; reduced sizes as declared.

**Consequence for A-8 (docs/238 section 3):** links 5, 6 (chain), 7 and 10 now have a machine-checked structural result for ENG-R at 4 x 4 and 64 x 64 (and 16 x 16 for 5, 6, 10). With the row obligations (accepted), the cell bound and the recorded cell check, **the composition from legal shape to the converter input is complete for the concrete refined engine at 4 x 4 and 64 x 64 / KMAX 128, W 56: every converter input is an accumulator of its column or zero, and every accumulator is in [-2^47, 2^47), for a legal job.** Conditions: NA-K assumed (IO-K OPEN); one job per accumulation; structural identity is on one tool's netlist of one source; the scope limits of `c_ref` stated in docs/239 section 1 (the scale snapshots, `ebase`, the chain flags and the cells' own registers are not in the compared cone); the cell bound at W 48 has a step only; job length not run at 16 x 16. Not generalized to full-range W 56 conversion or persistent accumulation.

**Consequence for the control proofs:** the control on which F-1 to F-5, the closure groups L, IX, LG, the interface group and group AB were proved is the control of the engine with real cells, at the three sizes, within the compared cone.

## 4. Allocation A: the four missing base cases

| check | outcome | s | asserted / assumed / covers | label | model = model of the recorded step |
|---|---|---|---|---|---|
| `f5_base_64x64k128` | **ESTABLISHED** | 3.7 | 15 / 3 / 0 | `CANDIDATE-REDUCED(W)` | yes (same model hash, same configuration hash as `f5_ind_64x64k128`) |
| `f5_base_16x16k128` | **ESTABLISHED** | 0.4 | 15 / 3 / 0 | `CANDIDATE-REDUCED(C, CW, R, RW, W) + CANDIDATE-REDUCED(W)` | yes |
| `f4_base_16x16k128` | **ESTABLISHED** | 1.3 | 344 / 3 / 2 | the same | yes |
| `f3_base_16x16k128` | **ESTABLISHED** | 1.6 | 412 / 3 / 6 | the same | yes |

With their recorded steps these are now base and step: F-3, F-4, F-5 at 16 x 16 and F-5 at 64 x 64 are inductive proofs on the control abstraction, with first-cycle reset. Still not provided at those sizes: a free-reset variant, covers, negative controls (they exist at 4 x 4; F-3 and F-4 at 64 x 64 have them in the reformulated groups). **Still a step only: the cell bound at W 48 (`f6_cell_ind_w48`).**

## 5. Allocation B: see section 1

| check | outcome | s |
|---|---|---|
| `fl_base_64x64k128` | ESTABLISHED (19 / 5 / 2; cut `conflict`; `CANDIDATE-REDUCED(W)`) | 20.2 |
| `fl_ind_64x64k128` | **TIMEOUT** | 240.0 |
| `ss_base_64x64k128`, `ss_ind_64x64k128`, `ss_cover_64x64k128`, `ss_canary_64x64k128`, `fl_cover_64x64k128`, `fl_canary_64x64k128` | **NOT RUN** | - |

All four models of the batch built and passed the audit in preflight (so the new constructs elaborate: the reference into the engine's per-column block, the constants in the harness loop). That is all that is known about group SS.

What stands for the approved failed-launch outcome WITHOUT group FL: the five directed simulation cases (the bench reads EMPTY; no row; no completion; a following job correct); `q8_bad` and the rest of F-5, now with base cases at every size (after a failed check nothing is staged, no slot became valid, no head activity started); `q7_fail` (the indication). **Not proved: the EMPTY transition, the clearing of marks, the untouched slot registers and scales, the requirement of a new commit as a consequence of the failure.**

## 6. Allocation D: abort (group AB), 64 x 64

| check | outcome | s | detail |
|---|---|---|---|
| `ab_base_64x64k128` | **ESTABLISHED** | 0.5 | 14 / 5 / 2; cuts `conflict`, `chk_ok`; aborts free; `CANDIDATE-REDUCED(W)` |
| `ab_ind_64x64k128` | **ESTABLISHED** | 0.7 | |
| `ab_cover_64x64k128` | **ESTABLISHED** | 1.5 | both covers reached at step 6 |
| `ab_canary_64x64k128` | **NEGATIVE CONTROL FOUND** (`p_canary` alone) | 1.2 | 15 / 5 / 2 |

Established: after an abort nothing is staged, every job of the partition still in flight is squashed and stays squashed until its slot is free, the configuration is EMPTY with no mark, and the "gone" indication appears only after the last row of a squashed job was discarded, never together with a completion. With F-5 (no row and no completion for a squashed slot): from the cycle after an abort no row of a job that was in flight is offered and none completes. Not established: that an aborted job eventually goes; the sixteen interface assertions across an abort (not attempted, as preregistered). **No claim of complete reference-enabled lifecycle correctness is made.**

## 7. Reproducibility executions at `pe2/stage3/rtl/mx_stream_r.v` (fresh build tree)

| execution | historical record | outcome | compared and EQUAL |
|---|---|---|---|
| `rp_c1r_s64_split_shared` (tied off, actual candidate, label `CANDIDATE`, hash `4c19c07076c7197c`) | `c1r_s64_split_shared__r2`; reference `c1o_s64_split_shared__r2` | **PASS** | bench pass; counters; event-record, per-cycle-record and vector hashes (against both records); label; configuration hash; read-back engine parameters; engine source hash; **generated engine copy hash**; substitutions and defines; every other source hash. **Declared difference:** monitors `ceb10b52...` then, `9f28c26e...` now |
| `rp_sc_c_64_tmix` (reference-enabled, 64 x 64, label `CANDIDATE-REDUCED(W)`, hash `fc58ba050e1b2bdb`) | `sc_c_64_tmix` | **PASS** | checker pass (6 jobs bit-identical to pe2-n2.0); stimulus script hash; **log hash**; summary; observation counters; findings (none); label; hash; read-back; engine source and generated copy hashes; includes; other sources |
| `rp_y_mx_stream_r_w56` (synthesis, 16 x 16) | `y_mx_stream_r_w56` | **PASS** | 2,520,650 cells; 261,026 flip-flops; cells by type; longest topological path 1,841; label; hash; source hashes |

The build trees were new (the Verilator object directories and the synthesis work directory are dated at these executions). **Claim: these three recipes work from the committed source location and reproduce these three records, the first with the current monitors. Not claimed: reproducibility of the other 230 simulation runs, the other five synthesis attempts, or of any formal check not rerun.** The simulation manifests carry the Stage 3 command string; the command run was `python3 tools/pe2_s3f.py run RP`.

## 8. Deviations and defects of this round

| # | what | effect |
|---|---|---|
| 1 | **`fl_ind_64x64k128` TIMEOUT; six checks not run** | sections 1, 5. The limit (240 s) and the order were mine |
| 2 | my draft of the reproducibility comparison would have failed deterministically | found by the non-author review before commit; corrected by a declared difference (docs/240 finding 1) |
| 3 | three further harness and plan risks found by the review | corrected before commit (docs/240 findings 2 to 4). Finding 4's correction is the order that lost SS |
| 4 | a fifth step without a base case (`f6_cell_ind_w48`) | found by the review; recorded; not run (not in the owner's list) |
| 5 | no deviation from the committed preregistration in any executed job | - |
| 6 | no functional RTL change; no Stage 3 or closure record edited | `git diff 8b49eb8 -- rtl pe2 results/pe2_s3 results/pe2_s3c` is empty |

No defect of ENG-R was found by any check or execution of this round. A timeout is not evidence about the design in either direction.
