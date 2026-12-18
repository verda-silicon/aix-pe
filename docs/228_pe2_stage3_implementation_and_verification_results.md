# 228. PE-2 Stage 3: implementation and verification results (isolated engine refinement ENG-R, B56/S24)

> Status: **RESULTS OF AN AUTHORIZED, PREREGISTERED STAGE** (owner: docs/224; contract docs/226; preregistration docs/227, committed at `81b0445` before any tool, bench or RTL change). **Reversible, isolated design work: Architecture A remains normative, W 48 the production default; nothing instantiates ENG-R outside verification; no production default changed.** Every number below is from `results/pe2_s3/ledger.jsonl` and is cited at the configuration read back from the elaboration. Failed runs, infrastructure failures and deviations are in section 9 and in the accounting; they are part of the result. Acceptance dispositions: docs/229.

## 1. Infrastructure (I-2)

| | |
|---|---|
| parameter map | `tools/cprov_parameter_map_s3.yaml`, version pmap-1.2, a NEW file: CC-1 recorded on RW, CW, KW (`overrides_candidate_key`, `clarification`); `mx_stream_r` added with the engine's seventeen parameters. The campaign's map `tools/cprov_parameter_map.yaml` (pmap-1.1) is byte-identical to before, so every frozen record test still reads what it read |
| tool | `tools/cprov.py` cprov-1.3: the CC-1 override appears in the derivation text and in every consistency record (`candidate_file_overrides`: key, literal, used). No earlier behaviour changed |
| the ONE authorized invocation of `tests/unit/test_cprov.py` | **22 passed** (`results/pe2_s3/infra_test_cprov_invocation.txt`, 2026-12-18 07:20). Not invoked again in this stage. It is an infrastructure allowance, not a simulation run |

## 2. The refined engine (functional RTL)

| | |
|---|---|
| file | `pe2/stage3/rtl/mx_stream_r.v`, module `mx_stream_r`. Written in commit `e7e330d` as `rtl/matrix/mx_stream_r.v` and MOVED byte-identical after all runs (amendment S3-A6: the production `rtl/` tree stays exactly the PE-1.5 tag's, and no frozen test is edited). **One functional RTL commit; the bytes have not changed since:** every run and check of the stage used them. `mx_stream.v`, `mx_cell.v`, `win2f32.v`, `mx_feed.v`, `matrix_subsystem_top.sv` untouched |
| derivation | the text of `mx_stream.v` with: added ports (reference-using start, abort, one configuration action per cycle, indications); a configuration state per partition (EMPTY, OPEN, COMMITTED, IN USE), reference values and per-index written marks; start acceptance gated by the configuration state; a launch check against the block maxima of the data loaded; alignment and output scale taken from the references for a reference-using job (a bit travelling with the job down the row and column chains selects the source); a squash of aborted jobs in the drain; slack registers. `mx_cell` and `win2f32` are used unchanged: a reference only enlarges deficits, which the cell already aligns |
| what it does not contain | a count of writes; a default, saturation or repair of a reference; an UNUSABLE state (docs/225 R-1); anything across jobs (no product-level accumulation, no K accounting); any admission, producer or manager function |
| stated limitation of the design | a reference-using job cannot be the job that changes the mode (docs/226 3.2) |
| cells outside the job's footprint | as in the existing engine, the cells of the columns beyond n receive the row's stream; with references their alignment uses unwritten column references. Their sums are never output (masked by n) and the accumulator bound holds for any alignment (section 7). Found by the first directed run, where the monitor counted them; the monitor now looks at the job's columns only |

## 3. Candidate-bench readiness (I-3)

| aspect | finding | evidence |
|---|---|---|
| does the pinned bench support the candidate configuration? | **yes, unmodified.** Its build accepts NCB, CARB and the feeder's BWR, PF as parameters; with BWR 2, PF 2, CARB 1 it elaborates the engine at the candidate's CARB 1, NBW 2 (read back) and the UNMODIFIED engine passes all 14 workloads: every result row equal to the bench's reference model, no protocol error | `c1o_*__r2` (14 PASS) |
| bench adaptation | **none needed; the pinned bench files are unchanged.** New verification code only: generated engine copies, monitors, an auto-reference driver, a directed bench (`tb/pe2_s3/`, `tools/pe2_s3*.py`), in commits separate from the RTL commit |
| stimulus, B-row delivery | two B rows written into one buffer in one cycle: 2,272 cycles over the 14 runs (every run has some); the bench's own checks of bank port and of rows per beat silent |
| arbitration (CARB 1) | both partitions with a final row in the same cycle: 233 cycles (six of the fourteen workloads, 199 of them in `backpressure_split_1`); a row taken by the partition last served while both waited: 83 |
| FULL and SPLIT | 126 jobs accepted in FULL, 368 in SPLIT |
| backpressure | 349 cycles with a valid row not accepted (`backpressure_split_1`, `random_stalls`, `reset_split`) |
| reset during active execution | 2 resets, both with jobs in flight (head feeding and slots valid; one also with a job staged) |
| job-length boundaries | k from 1 to 16 at 8 x 8 (KMAX 16: the size's maximum), and k = 128 = KMAX at 64 x 64 |
| retirement | 488 completions |
| timing | none compared across H and C; inside C the unmodified engine is the reference and ENG-R equals it cycle for cycle |
| limit of the assessment | observed on these 14 workloads; the bench's scoreboard is its own imported model (the one of the PE-1.5 evidence) |

## 4. Tied-off compatibility (D-1; A-1, A-2)

"Equal record": bench PASS with no error line, and counters, event-record hash, per-cycle-record hash and vector hash equal to the reference record.

| group | configuration (read back) | runs | result |
|---|---|---|---|
| S-H1 | H: TW 10, CARB 0, NBW 1; W 48; sizes of the 44 workloads | 44 | **44 PASS: equal to the immutable Stage 1 record of each workload** |
| S-H2 | H; W 56; 16 workloads | 16 | **16 PASS: equal to the Stage 2 record `a_<workload>`** |
| S-C1 | C: TW 10, CARB 1, NBW 2; W 48; 14 workloads; unmodified engine, then ENG-R tied off | 28 | **28 PASS: ENG-R tied off equal to the unmodified engine, cycle for cycle** |
| S-C2 | C; W 56; ENG-R tied off | 14 | **14 PASS: equal to the W 48 record of the unmodified engine** |

Four of these runs are at the COMPLETE candidate isolated-engine configuration (label `CANDIDATE`: the two 64 x 64 workloads, unmodified and tied off, W 48). **They are the first isolated-engine simulation evidence at the candidate configuration** (docs/213 recorded that none existed): two workloads, 12 jobs.

## 5. Reference configuration (D-2; A-4, A-6) by simulation

Directed bench, ENG-R at W 56; every run ends with a legal job whose rows equal pe2-n2.0.

| group | runs | result |
|---|---|---|
| S-D at C | 20 cases | **20 PASS** (`sd_c_ir2_illegal_value` on its second run: the first was failed by a monitor false alarm, section 9) |
| S-D at H | 8 cases | **8 PASS** |

| behaviour shown (docs/227 section 3) | cases |
|---|---|
| a write of 0 or 255 refused with no effect, the index writable afterwards | ir2 |
| a duplicate write refused whatever its value; the FIRST value kept; the state stays OPEN; the completed set commits and the job's result is the one for the first values | ir5 |
| an index outside the axis range, outside a partition's rows in SPLIT, or of partition 1 in FULL: refused | ir6 |
| commit refused for a missing row, a missing column, an extra row, an extra column; accepted for exactly the job's set | ir3, ir4 |
| a start with references refused in EMPTY and in OPEN; a start without references refused in OPEN and in COMMITTED; nothing times out | ir3, ir7, ir14 |
| WRITE, COMMIT, CLEAR refused while IN USE; the live job's rows unchanged | ir8 |
| CLEAR and rewrite before use; a new set after the job | ir9 |
| a start that would change the mode refused while a configuration is committed; a mode change empties the other partition's committed configuration | ir10 |
| an underestimated row or column reference (first and last index): the configuration commits, the start is accepted, **the launch check fails: no row, error indication, configuration EMPTY**, the next job correct | ir1 (four cases) |
| reset in OPEN, COMMITTED, IN USE (with terms accumulated): EMPTY, no row, next job correct | ir11 |
| abort in OPEN and COMMITTED; of a live job while it is fed and while its rows are held back; of one partition while the other's job completes correctly with its configuration untouched | ir13 |

## 6. Reference-enabled single-job arithmetic (D-3; A-5, A-7)

| group | what | runs | result |
|---|---|---|---|
| S-B | the pinned bench's workloads with every reference written equal to the engine's block maximum, through WRITE and COMMIT (auto-reference driver), W 56: 20 workloads at H, 10 at C | 30 | **30 PASS: every row equal to the bench's model, i.e. to the job without references. 1,017 jobs ran with references; 22 jobs that change the mode ran without (by the design's limitation); no refused action, no failed launch check** |
| S-C | references ABOVE the maxima (1, 2, 8, 23, 24, 25, 40 above; mixed 0 to 30; all 254), random legal shapes incl. the largest and 1 x 1 x 1, operands of mid, wide, low exponent and special values; 8 x 8, 16 x 16, 64 x 64; FULL and SPLIT; both baselines | 24 | **24 PASS: 278 jobs, every result word bit-identical to pe2-n2.0 with the same references; reported slack equal to the generated slack (up to 242)** |

| | |
|---|---|
| monitors, in every ENG-R run (S-H, S-C1/2 tied off; S-B, S-C, S-D) | a term of a reference-using job whose reference is below the element's effective exponent (inside the job's rows and columns): **0**. An accumulator value outside the sign-extended 48-bit domain, any cell, any cycle: **0** |
| what S-C exercises of the converter | output scales not reachable without references (E3-57), on accumulator values inside the 48-bit domain only |
| conditional on | NA-A: the references were generated from the operands of the same job by the test. **Nothing here establishes association or lifetime of references in a system** |
| signed zero | the low-exponent profiles produce accumulated values that round to zero; the results equal the model's, which gives the zero the accumulated value's sign and +0 for an exact zero |
| illegal shape, S-E (observation only, no criterion) | 4 runs: k = 0, k = KMAX + 1, m and n out of range. In each the engine accepted the job, produced rows and signalled completion. **Not evidence that illegal shapes are safe; NA-K is an assumption; IO-K OPEN** |

## 7. Formal results (limit 9,900 solver-seconds; used 3,661.8; 900 s per check)

Every model's engine parameters were read back from its own elaboration; sizes below 64 x 64 are declared reductions; W = 56 is a declared difference from the candidate's 48. All proofs are on the CONTROL ABSTRACTION of the recorded checks (cells and converters replaced by stubs that keep the valid / first pipeline and leave data free), except F-6, which is the real cell. All assume NA-K (legal shape; IO-K OPEN).

| obligation | check | size | outcome | solver-s | what it shows |
|---|---|---|---|---|---|
| **F-1** tied-off control equivalence (A-3) | `f1_struct_4x4k4` | 4 x 4 | NOT ESTABLISHED (expected: the refinement's registers do not fold away structurally) | 0 | - |
| | `f1_eq_base_*`, `f1_eq_ind_*` (the 4 x 4 pair as `__r5`, `__r3`) | 4 x 4, 16 x 16, **64 x 64** | **ESTABLISHED, base and inductive step, at all three sizes** | 2.3 + 1.6; 36.7 + 7.7; 26.0 + 396.8 | product machine of `mx_stream` and ENG-R tied off: every control output and every control register equal in every cycle from reset, the reset free; the refinement's own registers stay at zero. The tool checked that every register surviving in the model is compared, held at zero, or a named data register |
| | `f1_eq_cover_4x4k4`, `f1_eq_canary_4x4k4` | 4 x 4 | ESTABLISHED; CANARY FOUND | 0.6; 4.6 | not vacuous |
| **F-6** cell accumulator bound (A-8 i) | `f6_cell_base_w56`, `_ind_w56`, `_ind_w48`, `_cover_w56`, `_canary_w56` | `mx_cell` | **ESTABLISHED** (inductive, both widths); cover; CANARY FOUND | 0.9 in all | for ANY operand bundles: magnitude at most (terms since `first`) x 255^2 x 2^24, hence inside the sign-extended 48-bit domain while there are at most 128 terms. The 128 is ASSUMED here (it is F-2's result) |
| **F-4** reference configuration (A-4) | `f4_base` (`__r2`), `f4_ind`, `f4_ind_rst`, `f4_cover` (`__r2`), `f4_canary` | 4 x 4 | **ESTABLISHED**; cover; CANARY FOUND | 10.2; 0.7; 0.7; 1.2; 0.3 | Q-1 to Q-6 with every configuration action, reference-using start and abort free |
| | `f4_ind_16x16k128` (amendment S3-A4) | 16 x 16 | **ESTABLISHED** | 4.5 | the inductive step |
| | `f4_ind_64x64k128` | 64 x 64 | **TIMEOUT** at 180 s; never rerun | 180.0 | **not established at 64 x 64** |
| **F-3** launch gate (A-7, proved part) | `f3_base`, `f3_ind`, `f3_cover`, `f3_canary` | 4 x 4 | **ESTABLISHED**; cover (a reference-using launch and a failed launch check, both partitions); CANARY FOUND | 13.4; 0.8; 3.4; 0.3 | Q-7, in a model that also asserts Q-1 to Q-6 |
| | `f3_ind_16x16k128` | 16 x 16 | **ESTABLISHED** | 6.6 | |
| | `f3_ind_64x64k128` | 64 x 64 | **TIMEOUT** at 600 s; never rerun | 600.0 | **not established at 64 x 64** |
| **F-5** no row for a stopped job (A-6) | `f5_base_4x4k4`, `f5_ind_4x4k4`, `f5_ind_16x16k128`, `f5_ind_64x64k128` | 4 x 4, 16 x 16, **64 x 64** | **ESTABLISHED** | 0.6; 0.2; 0.7; 9.0 | Q-8, Q-9. No base case was planned above 4 x 4 |
| **F-2** job length on ENG-R (A-8 ii) | `f2_jl_base`, `_ind`, `_ind_rst`, `_cover`, `_canary` | 4 x 4 | **ESTABLISHED**; cover; CANARY FOUND | 1.3; 0.5; 0.5; 2.4; 18.7 | at most KMAX terms between two `first` in every cell, references and aborts free |
| | `f2_jd_part`, `f2_jd_g0_base`, `f2_jd_g0_ind` | 64 x 64 | **ESTABLISHED** | 0; 3.3; 18.8 | the assertion groups partition the full model; the controller and row-chain group |
| | `f2_jd_row<i>_base`, `_ind`, i = 0 .. 61; `f2_jd_row62_base` | 64 x 64 | **125 ESTABLISHED** | 2,305.0 (largest 47.8) | rows 0 to 61 complete; row 62 base only |
| | **`f2_jd_row62_ind`, `f2_jd_row63_base`, `f2_jd_row63_ind`** | 64 x 64 | **NOT RUN: F-2's planned allocation of 2,400 s was reached** (2,350.5 used; the next limit is 60 s) | - | **the job-length invariant is NOT established for rows 62 and 63 at 64 x 64.** The row checks cost about 37 s each on ENG-R against about 8 s on the existing engine, which my allocation did not foresee |
| F-2 interface assertions (A-9, supporting) | `f2_s1_*` (eight checks) | 4 x 4, 64 x 64 | **NOT RUN**: no allocation left in F-2 | - | A-9 has no result |

| per obligation | planned | conditional contingency | used |
|---|---|---|---|
| F-1 | 0 | 900 | 476.5 (the product-machine checks are its contingency, as preregistered) |
| F-2 | 2,400 | 1,200 | 2,350.5. Contingency NOT opened: it is for a corrected or reformulated check, and the three row checks are neither |
| F-3 | 1,800 | 900 | 624.5 (600.0 of it the timeout) |
| F-4 | 600 | 300 | 198.9 (180.0 of it the timeout) |
| F-5 | 900 | 450 | 10.5 |
| F-6 | 300 | 150 | 0.9 |
| total | 6,000 | 3,900 | **3,661.8 of 9,900**. Unused budget expires; none was moved between obligations |

### The accumulator-domain invariant (A-8), as far as it is established

| part | status |
|---|---|
| (i) cell: bound by the number of terms, any deficits | ESTABLISHED, W 56 and W 48 (F-6) |
| (ii) at most KMAX terms between two `first`, on ENG-R | ESTABLISHED at 4 x 4; at 64 x 64 for the controller group and rows 0 to 61. **NOT established for rows 62, 63 at 64 x 64 (not run). Not run at 16 x 16 (not planned)** |
| composition | (i) and (ii) give: every accumulator value of a legal job in [-2^47, 2^47). **It is therefore established by proof at 4 x 4, and at 64 x 64 for 62 of 64 rows; under NA-K; on the abstraction for (ii).** The step from (ii) on the abstraction to the real engine is the recorded control refinement of the existing engine (`ref10_*`), which was not repeated for ENG-R |
| by simulation | the monitor found no accumulator value outside the domain in any cell and any cycle of any ENG-R run (170 passing runs and the 4 observation runs; three sizes, both baselines), which includes rows 62 and 63 of the 64 x 64 runs |
| no legal reachable state outside the domain was found | the stop condition of docs/226 section 8 (1) was not triggered |

## 8. Synthesis (limit 6 runs; A-10: structural attribution only)

| run | design | W | label (read back) | hash | cells | of which flip-flops | longest topological path |
|---|---|---|---|---|---|---|---|
| `y_mx_stream_w48__r3` | `mx_stream` | 48 | CANDIDATE + CANDIDATE-REDUCED(C, CW, R, RW) | `e0d492118897b14a` | 2,454,557 | 258,343 | 1,866 |
| `y_mx_stream_r_w48` | ENG-R | 48 | CANDIDATE + CANDIDATE-REDUCED(C, CW, R, RW) | `fdd2d1ebdc19e631` | 2,474,411 | 258,978 | 1,915 |
| `y_mx_stream_w56` | `mx_stream` | 56 | CANDIDATE-REDUCED(C, CW, R, RW, W) + CANDIDATE-REDUCED(W) | `438eb4f1c0aeb0eb` | 2,502,933 | 260,391 | 1,857 |
| `y_mx_stream_r_w56` | ENG-R | 56 | CANDIDATE-REDUCED(C, CW, R, RW, W) + CANDIDATE-REDUCED(W) | `cb8784db64cc7f38` | 2,520,650 | 261,026 | 1,841 |

| | |
|---|---|
| flow | Yosys generic synthesis at 16 x 16, KMAX 128, candidate engine parameters: `hierarchy; proc; flatten; synth; abc -g NAND; ltp -noff; stat` (the recorded Stage 2 flow). No library, no timing |
| attribution | ENG-R against the existing engine: + 19,854 cells (+ 0.81 %) and + 635 flip-flops at W 48; + 17,717 cells (+ 0.71 %) and + 635 flip-flops at W 56. W 56 against W 48: + 48,376 cells (+ 1.97 %) on the existing engine. The counts are dominated by the operand buffers, which this flow builds from flip-flops |
| longest topological path | 1,841 to 1,915 NAND / NOT levels; the four values differ by at most 4 % with no consistent direction (ENG-R is longer at W 48 and shorter at W 56), which is within what the technology-independent optimizer varies. **No conclusion about timing is drawn** |
| runs | 6 of 6 used: these four, and two ERROR runs of a wrong script (section 9) |
| **not claimed** | frequency, area, power, physical closure, or target-technology feasibility of ENG-R or of W 56. T-1, AC-76, G-2, G-3 OPEN |

## 9. Failures, infrastructure failures and deviations (all preserved in the ledger)

| # | what | cause | cost | consequence |
|---|---|---|---|---|
| 1 | `h2_s64_special_irregular`: INCOMPLETE | I stopped a simulator build that had compiled for over 15 minutes: my domain monitor was one expression over 4,096 cells | 1 run | rerun as `__r3`: PASS |
| 2 | **43 simulation runs ERROR** (`h2_s64_special_irregular__r2`, all of S-C1 and S-C2 at their first names) | **two errors of mine:** an edit of the monitor file put a comment in front of a declaration on the same line; and the batch runner did not stop at its first failure. The lesson of docs/208 was recorded and I did not apply it to this runner | **43 runs** | every one rerun as `__r2` after the monitor was checked on toy modules: all PASS. The runner now stops a batch at its first non-pass |
| 3 | `sd_c_ir2_illegal_value`: FAIL | the monitor counted cells of the columns beyond the job's n as negative deficits; the results were correct | 1 run | monitor restricted to the job's columns; `__r2` PASS. The observation about those cells is in section 2 |
| 4 | simulation total | 188 planned runs all executed with a passing result; 45 further runs spent on 1 to 3 | **233 of 235** | contingency 47: 45 used, **all on defects of verification code; none on a defect of ENG-R** |
| 5 | F-1 model: four ERROR builds (`f1_eq_base_4x4k4`, `__r2`, `__r3`, `__r4`), one stale-cache ERROR (`f1_eq_ind_4x4k4__r2`) | new verification code (docs/227 S3-A2) | 0 solver-s | `__r5`, `__r3` established |
| 6 | `f1_eq_ind_4x4k4`: NOT ESTABLISHED | induction preregistered with step count 1, which has no hypothesis (S3-A1) | 0.2 s | amended before any other induction |
| 7 | `f4_base_4x4k4` ERROR; `f4_cover_4x4k4` VACUITY | duplicate property names in a generate block; then two covers under one name counted as one (S3-A5) | 1.3 s | `__r2` of each as required |
| 8 | **`f4_ind_64x64k128`, `f3_ind_64x64k128`: TIMEOUT** | the configuration and launch-gate invariants at 64 x 64 did not close in 180 s and 600 s | 780 s | not rerun; 16 x 16 added for F-4 (S3-A4). **Not established at 64 x 64** |
| 9 | **three row checks and the eight interface checks NOT RUN** | F-2's planned allocation reached | - | section 7 |
| 10 | `y_mx_stream_w48`, `y_mx_stream_w48__r2`: ERROR | the synthesis script named the derived top wrongly, then hit an internal error of the tool with another parameter form; I rehearsed on a toy only after the second | **2 of 6 synthesis runs** | the recorded Stage 2 flow was then used; `__r3` reported |
| 11 | deviations from docs/218 as planning proposal | 16 x 16 job-length check not planned; interface assertions not run; `f1_eq_base_64x64k128` and `f4_ind_16x16k128` added by amendment inside their obligations | - | docs/227 sections 4, 10 |
| 12 | a parse-only syntax check (`yosys read_verilog -defer`, no elaboration) of new files before their first counted use, and lint of verification code against toy stubs | not counted: no project design was elaborated or simulated by them | - | stated because the preregistration says there is no uncounted elaboration of a project design; there was none |
| 13 | the governing-input conflict on the UNUSABLE state (docs/225 R-1) and the reading on the configuration after a failed launch check (R-5 c) | resolved by the release's precedence; implemented as stated | - | **for the acceptance review** |

## 10. Execution accounting

| class | limit | used | of which failures |
|---|---|---|---|
| simulation runs | 235 (188 planned + 47) | **233** | 1 incomplete, 43 ERROR, 1 FAIL (all verification-code defects); 188 passing or observed |
| solver-seconds | 9,900; 900 per check | **3,661.8**; largest single check 600.0 (a timeout) | two timeouts, 780 s |
| synthesis runs | 6 | **6** | 2 ERROR (script); 4 reported |
| infrastructure allowance | one invocation of `test_cprov.py` | one: 22 passed | - |
| functional RTL commits | - | one (`e7e330d`); no later change | - |
| pinned bench, `rtl/` other than the new file, `spec/`, `legacy/`, `model/`, earlier results | - | unchanged | - |
| CI | not triggered | not triggered | NO RESULT — ACCOUNT BILLING REFUSAL |
