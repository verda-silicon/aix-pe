# 247. PE-2 Stage 3 residual formal completion: RESULTS

> Status: **RESULTS** of the residual completion authorized by docs/243 and preregistered in docs/245 (commit `d6dcc3c`, before any check; no amendment). Ledger `results/pe2_s3g/ledger.jsonl` (commit `902b133`). **Seven checks attempted, each once. THREE ESTABLISHED (all base cases). FOUR TIMEOUT at the 300 s per-check maximum: the reformulated failed-launch step, and the scale-snapshot step, cover and negative control. The scale-snapshot obligation is NOT met and the approved failed-launch behaviour is NOT established by proof. That is stated first.** 1,204.7 of 1,920 solver-seconds. No infrastructure failure, no build failure, no retry, no simulation, no synthesis, no RTL change. No acceptance is proposed here.

## 1. What is not established

| obligation | result | consequence |
|---|---|---|
| **scale snapshot** (docs/243 section 4; promised in docs/227 section 4) | `ss_base_64x64k128` ESTABLISHED (2.1 s). **`ss_ind_64x64k128` TIMEOUT (300 s). `ss_cover_64x64k128` TIMEOUT (300 s). `ss_canary_64x64k128` TIMEOUT (300 s).** | a base case alone proves nothing beyond reset exit. **The formal obligation remains unmet.** Not even non-vacuity of the model is shown: the cover and the negative control did not finish. Simulation is not offered in its place |
| **failed launch** (docs/243 section 5) | `fl2_base_64x64k128` ESTABLISHED (2.3 s). **`fl2_ind_64x64k128` TIMEOUT (300 s).** Historical: `fl_base` ESTABLISHED, `fl_ind` TIMEOUT (240 s), preserved | **the approved failed-launch behaviour is not established by proof.** Two formulations of the step have now timed out |
| **the hypothesis of docs/241 section 1 was wrong** | I suggested that keeping the launch comparison in the model might be why `fl_ind` timed out. With the comparison cut the step timed out again, at a larger limit | **the cause of either timeout is NOT established** (as docs/243 section 5 required me not to claim). Nothing was run to investigate |
| what the four timeouts have in common, as an observation only | every one is a query on a model whose properties read the per-slot scale memories (`sea`, `seb`) at a symbolic index (`fl_scale`; `ss_row`, `ss_col`, `ss_out`). Every 64 x 64 induction and cover of the stage on the model with both cuts that does NOT read those memories finished in seconds (groups L, IX, AB, the interface group); the two bounded base cases here, four cycles from reset, also finished. The launch writes all R rows and C columns of a slot's scales in one cycle | **an observation, not a finding.** Whether those memories are the difficulty, and whether a decomposition (for instance proving `fl_scale` apart from the other nine failed-launch properties, or another encoding of the capture) would complete, is unknown and would need a new authorization. A timeout is not evidence about the design in either direction |

## 2. What is established

| check | allocation | outcome | s | asserted / assumed / covers | label, configuration hash | model |
|---|---|---|---|---|---|---|
| `f6_cell_base_w48` | W48 | **ESTABLISHED** | 0.3 | 3 / 2 / 2 | `CANDIDATE`, `d2e4b24232e8e13f` | sha256 `661e4f90...`: **byte-identical to the model of the recorded step `f6_cell_ind_w48`** (enforced in preflight) |
| `fl2_base_64x64k128` | FL | ESTABLISHED | 2.3 | 19 / 5 / 2 | `CANDIDATE-REDUCED(W)`, `506e7deaab1d0b3a` | cuts `conflict`, `chk_ok` |
| `ss_base_64x64k128` | SS | ESTABLISHED | 2.1 | 14 / 33 / 2 | the same | the prepared model `caed8db9...`; cuts `conflict`, `chk_ok` |

**Cell bound at W 48: now base and step** (`f6_cell_base_w48` here; `f6_cell_ind_w48` in Stage 3), on one model, the same properties, assumptions and initialization. The limitation "step only" of docs/241 and docs/242 is removed. It adds the production width to the cell-level bound; it does not extend the A-8 closure, which is at W 56 (docs/246 section 2).

The two other base cases have no step and establish nothing on their own.

## 3. Execution accounting

| allocation | total | per check | planned | attempted | established | timeout | failed | infrastructure failure | not run | used |
|---|---|---|---|---|---|---|---|---|---|---|
| W48 | 120 s | 120 s | 1 | 1 | 1 | 0 | 0 | 0 | 0 | **0.3 s** |
| FL | 600 s | 300 s | 2 | 2 | 1 | **1** | 0 | 0 | 0 | **302.3 s** |
| SS | 1,200 s | 300 s | 4 | 4 | 1 | **3** | 0 | 0 | 0 | **902.1 s** |
| total | 1,920 s | | **7** | **7** | **3** | **4** | 0 | 0 | 0 | **1,204.7 s** |

| | |
|---|---|
| ledger | 21 lines: 3 preflight (one per allocation, none with a finding), 7 attempt, 7 result, 4 `attempt_final` (class TIMEOUT, no dependent left to skip) |
| policy 2 at work | three batches. In SS the step timed out and the cover and the negative control, which do not depend on it, still ran (each then timed out on its own). Under policy 1 they would not have been started. No batch stop, no budget exhaustion, no not-run line |
| models | W48: rebuilt, byte-identical to the recorded step's. SS: the prepared models, hashes as recorded in docs/245. FL2: built in preflight, both cut points confirmed, counts 19 / 5 / 2 |
| unused | 715.3 s. **Expired.** Nothing transferred, nothing carried over |
| simulation, synthesis, toy runs, `test_cprov.py`, CI | none |
| retries | none. The four timed-out names are final |

## 4. Preserved earlier records relevant here

| record | status |
|---|---|
| `fl_base_64x64k128` ESTABLISHED; `fl_ind_64x64k128` TIMEOUT (240 s); `fl_cover`, `fl_canary`, and the four `ss_*` NOT RUN in the final completion (docs/241) | preserved in `results/pe2_s3f/ledger.jsonl`, unchanged. The `ss_*` names had no attempt there; their attempts are here |
| what stands for the failed-launch outcome without group FL | five directed simulation cases (the bench reads EMPTY, no row, no completion, a following job correct); F-5 with base cases at every size (`q8_bad`: nothing staged, no slot became valid, no head activity started); `q7_fail` (the indication). **Not proved: the EMPTY transition, the clearing of marks, the untouched slot registers and scales** |
| what stands for the scale of a reference-using job | simulation conformance only (A-5: 1,295 jobs bit-identical to pe2-n2.0). **No formal result** |

## 5. Deviations and defects of this round

| # | what | effect |
|---|---|---|
| 1 | **four timeouts** | section 1. Limits were at the authorized per-check maximum; nothing more could have been given |
| 2 | my hypothesis about the first timeout was wrong | section 1; stated in docs/241 as a hypothesis, refuted here |
| 3 | my draft plan ran all seven in one batch with SS before FL | found by the narrow non-author review before commit; one batch per allocation (docs/245 section 7). In the event no batch-stopping class occurred |
| 4 | no deviation from the committed preregistration in any executed check | - |
| 5 | no functional RTL change; no earlier record edited; engine, harness and model-building tools identical to `438ab5d` | `git diff 438ab5d -- rtl pe2 formal tools/pe2_s3f.py results/pe2_s3 results/pe2_s3c results/pe2_s3f` is empty |

No defect of ENG-R was found by any check of this round.
