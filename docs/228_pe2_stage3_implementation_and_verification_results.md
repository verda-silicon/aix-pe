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
| file | `rtl/matrix/mx_stream_r.v`, module `mx_stream_r`, commit `e7e330d`. **One functional RTL commit; the file has not changed since.** `mx_stream.v`, `mx_cell.v`, `win2f32.v`, `mx_feed.v`, `matrix_subsystem_top.sv` untouched |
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
