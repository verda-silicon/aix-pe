# 227. PE-2 Stage 3: PREREGISTRATION

> Status: **PREREGISTRATION, committed before any applicable implementation or execution** (owner, docs/224 section 2; U-S2). Governing contract: docs/226. The plan as data: `results/pe2_s3/plan.json`, written by `python3 tools/pe2_s3_plan.py` (which builds and runs nothing). At the time of this commit: `rtl/matrix/mx_stream_r.v` does not exist; no bench, wrapper, harness or runner of the stage exists; no parameter-map change has been made; nothing of the stage has been elaborated, simulated, solved or synthesized. A name is run once; results are cited with the configuration label and hash computed from the elaboration.

## 1. Resolved configurations and provenance

| | |
|---|---|
| candidate file | `spec/pe1_5/candidate_configuration.yaml`, sha256 `305a637633c13249658ed14c2a2b12fed7113220db7e7f89af11f0564ddc2c28`, unchanged |
| parameter map | to become pmap-1.2 (I-2): CC-1 recorded on RW, CW, KW; `mx_stream_r` added with the engine's seventeen parameters. No value of any existing entry changes |
| H, C, W, sizes | docs/226 section 4 |
| requirement | simulator read-back (`verilator --json-only`) of every distinct bench build, formal read-back inside every model's own script; consistency against the candidate with H's CARB and NBW, the reduced sizes, W = 56 and the feeder's parameters as DECLARED differences; a build with an undeclared difference is refused and its runs are not made. Read-back elaborations are part of the build they belong to and are not simulation runs |
| limits of the read-back | it attests engine, cell and converter parameters. It does not attest bench options, tie-offs or assumptions |

## 2. Simulation: 188 planned runs (limit 235)

| group | runs | bench | pass criterion | criterion of docs/226 |
|---|---|---|---|---|
| S-H1 `h1_<workload>` | 44 | the pinned bench, the engine source replaced by ENG-R with a tie-off wrapper of the original module name | bench PASS, no error line, and `cnt`, event-record hash, per-cycle-record hash and vector hash EQUAL to the Stage 1 ledger record of that workload | A-1 |
| S-H2 `h2_<workload>` | 16 | the same, ENG-R at W 56 | the same against the Stage 2 record `a_<workload>` | A-1 |
| S-C1 `c1o_`, `c1r_<workload>` | 28 | the pinned bench at configuration C (feeder BWR 2, PF 2; CARB 1); `c1o_`: the unmodified engine; `c1r_`: ENG-R tied off | `c1o_`: bench PASS (bench readiness and the reference). `c1r_`: bench PASS and record equal to `c1o_`'s | A-2; docs/226 section 7 |
| S-C2 `c2_<workload>` | 14 | as `c1r_` at W 56 | bench PASS and record equal to `c1o_`'s | A-2 |
| S-B `bh_`, `bc_<workload>` | 20 + 10 | the pinned bench; between it and ENG-R a verification wrapper that, for every job, writes each reference equal to the engine's current block maximum, commits, and starts the job with references (a job that changes the mode is passed on without references: docs/226 section 3.2) | bench PASS (every row equals the bench's model); no refused action, no failed launch check; every job that does not change the mode ran with references (wrapper counters); monitors silent. Timing is NOT compared | A-5, A-7, A-8 |
| S-C `sc_<h or c>_<profile>` | 24 | a directed bench driving ENG-R's ports from a generated script: 12 jobs per run with random legal shapes and BF16 operands (special values in the mixed profiles), references above the block maxima by the profile | every row bit-identical to pe2-n2.0 `product_b` with the same references, W 56, S 24; reported slack equals the generated slack; monitors silent | A-5, A-7, A-8; E3-57 |
| S-D `sd_<c or h>_<case>` | 20 + 8 | the directed bench | the required outcome of the case (section 3), then a legal job with the correct result | A-4, A-6 |
| S-E `se_<...>` | 4 | the directed bench with NA-K lifted | none: observation only | - |

Workload lists: `plan.json`. Baseline C's 14 are those of docs/222 section 4.

### Coverage to be OBSERVED at C (not a pass criterion; reported; a gap is closed inside the budget or reported)

| item (docs/224 section 10) | observation recorded per run |
|---|---|
| FULL and SPLIT | jobs accepted per mode |
| CARB = 1 arbitration | cycles in which both partitions have a final row; number of grants that stayed with the partition last served |
| NBW = 2 B-row loading | cycles with two B rows written into one buffer |
| backpressure | cycles with a valid row not accepted |
| reset during active execution | whether the reset fell while a job was staged, feeding or draining |
| job-length boundaries | minimum and maximum k accepted; whether k = KMAX and k = 1 occurred |
| output retirement | completions against jobs accepted |
| original / refined compatibility; matched W 48 / W 56 | by S-C1, S-C2 |

## 3. Directed cases (S-D)

| case | stimulus | required outcome |
|---|---|---|
| `ir1_row_first`, `_row_last`, `_col_first`, `_col_last` | one reference one below its block maximum, at the first / last row or column of the job | configuration COMMITS; the start is accepted; **launch check fails: no row, error indication, configuration EMPTY**; a following legal job is correct |
| `ir2_illegal_value` | values 0 and 255 on a row and on a column, each followed by a legal write of the same index | each refused with no effect; the legal writes accepted; the configuration commits and the job is correct |
| `ir3_missing` | start with references while EMPTY; COMMIT with one row missing; with one column missing | start refused; commits refused; state unchanged |
| `ir4_wrong_length` | one index beyond m, one beyond n, then COMMIT; an index beyond the axis range | commit refused; out-of-range write refused; after CLEAR a correct set works |
| `ir5_duplicate` | an index twice with the same value, and with another value | second write refused; first value kept; state OPEN; the completed set commits and the job uses the FIRST value |
| `ir6_invalid_index` | beyond the axis range; in SPLIT beyond the partition's rows; partition 1 in FULL | refused |
| `ir7_partial` | a start of each kind while OPEN | both refused; nothing times out |
| `ir8_in_use` | WRITE, COMMIT, CLEAR while IN USE | each refused; the live job's result unchanged |
| `ir9_reconfiguration` | CLEAR then a new set before use; a new set after the job | the new set is used |
| `ir10_mode_change` | a set committed in FULL, then a job without references in the other partition's mode | impossible by construction while COMMITTED (the start without references is refused); after CLEAR the mode changes and a set written before it would be gone; a start with references that would change the mode is refused |
| `ir11_reset_open`, `_committed`, `_in_use` | reset in that state (in use: after terms were accumulated) | EMPTY; no row; nothing pending; a following legal job is correct |
| `ir13_abort_idle`, `_in_use`, `_other_partition` | abort in OPEN and COMMITTED; with a live job; of one partition while the other has a live job | EMPTY; no further row and no completion of the aborted work; the other partition's job correct and its configuration unchanged; a following legal job is correct |
| `ir14_start_without_references_while_configured` | a start without references while OPEN and while COMMITTED | refused (E3-50) |

## 4. Formal: assumptions, obligations, order, allocation

| assumption | source |
|---|---|
| `a_reset` | harness: reset in the first cycle (reset-free variants: and again at any time) |
| `a_shape0`, `a_shape1` | **NA-K: ENVIRONMENT, assumed, not discharged. IO-K OPEN** |
| registered `out_ready`; operand write ports tied off (operand data arbitrary) | harness, as in the recorded checks |
| F-1 only: configuration actions, reference-using starts and aborts absent on the ENG-R side | the definition of "tied off" |
| F-2 interface part only: no abort | scope of A-9 |
| F-6: at most KMAX = 128 terms between two `first` | discharged for ENG-R by the job-length checks of F-2; without them F-6 is conditional |

| order | obligation | checks (names and limits in `plan.json`) | what "established" means | planned | conditional contingency |
|---|---|---|---|---|---|
| 1 | **F-1** tied-off control equivalence | `f1_struct_4x4k4` (structural; if identical the rest of F-1 is still run only as far as needed for A-3); product machine of `mx_stream` and tied-off `mx_stream_r` on the control abstraction: every control output equal and every pair of corresponding registers equal, base and inductive step, at 4 x 4, 16 x 16, 64 x 64; cover; canary | A-3 at the sizes whose base and step both pass. Conditional on the abstraction (cells and converters replaced by the recorded stubs) | 0 s | 900 s |
| 2 | **F-6** cell accumulator bound | `mx_cell` alone, free inputs, a ghost count of terms since `first`: magnitude at most count x 255^2 x 2^24, inductive, W 56 and W 48; cover; canary | A-8 part (i), for every deficit | 300 s | 150 s |
| 3 | **F-4** reference configuration | properties of section 5, free configuration inputs, base, step, free reset, cover, canary at 4 x 4; step at 64 x 64 | A-4 (formal part) | 600 s | 300 s |
| 4 | **F-3** launch gate | a reference-using job is launched only in a cycle in which every compared reference is at least its block maximum; its slot's scale snapshot equals the references; cover; canary | the proved part of A-7 | 1,800 s | 900 s |
| 5 | **F-5** no row for a stopped job | a slot becomes valid only by a launch that passed; no row is valid for a squashed or invalid slot; a refused start changes no register | A-6 (formal part) | 900 s | 450 s |
| 6a | **F-2** job length on ENG-R | the recorded job-length instrumentation (`formal/pe2_pd/mx_stream_inst.vh`, unchanged) included in an instrumented copy of ENG-R, references and aborts FREE: 4 x 4 monolithic; 64 x 64 by the per-row decomposition (partition check, G0, 64 rows) | A-8 part (ii) at the sizes established. 16 x 16 is not run (a reduction against docs/218, stated) | 2,400 s for 6a and 6b | 1,200 s |
| 6b | F-2 interface assertions (supporting) | adapted ghost; 4 x 4 and 64 x 64 | A-9 | | |

| allocation rule | |
|---|---|
| per obligation | a check is started only if the obligation's used solver-seconds plus that check's limit do not exceed the obligation's PLANNED allocation. The sum of F-2's limits (6,750 s) exceeds its allocation on purpose: the recorded cost of the same 130 row checks was 1,015.5 s; if the allocation is reached the remaining checks are NOT RUN and reported so |
| contingency | an obligation's contingency is opened only for a reformulated check under a new name after a defect is corrected, and is recorded when opened. F-1's contingency is the product-machine checks themselves |
| totals | planned 6,000 s, contingency 3,900 s, limit 9,900 s; 900 s per check |
| a timeout | a result; never rerun |
| property-count audit, cover and canary | as in the recorded infrastructure (`tools/vinfra.py`): expected counts are fixed in the runner before the check, from an elaboration-free count of the property text |

## 5. Properties of F-3, F-4, F-5 (text; the harness file states them once)

| id | property |
|---|---|
| Q-1 | a written mark implies a stored value in 1 to 254 |
| Q-2 | COMMITTED or IN USE implies: the written rows are exactly 0 to m - 1 and the written columns exactly 0 to n - 1 for the committed (m, n), with 1 <= m <= row range and 1 <= n <= C |
| Q-3 | from one cycle to the next, while the state stays in {COMMITTED, IN USE}, no stored value, written mark or committed (m, n) changes |
| Q-4 | a refused configuration action, in a cycle with no accepted start, abort, job end, launch failure or mode change of that partition, leaves that partition's state, marks and values unchanged; an action never changes the other partition |
| Q-5 | EMPTY implies no written mark; the first cycle out of reset is EMPTY; the cycle after an abort is EMPTY |
| Q-6 | a reference-using job is staged only with its partition IN USE and its (m, n) equal to the committed pair; a job without references is accepted only in EMPTY |
| Q-7 (F-3) | a reference-using job is launched only in a cycle in which the launch comparison holds for every row i < m and column j < n |
| Q-8 (F-5) | a slot becomes valid only by a launch; a job whose launch check failed leaves no valid slot, no head activity and no staged job; no row is offered for a squashed slot; no completion is signalled for a squashed slot |
| Q-9 (F-5) | a refused start changes no register of the engine |

## 6. Synthesis (limit 6; planned 4)

`y_mx_stream_w48`, `y_mx_stream_w56`, `y_mx_stream_r_w48`, `y_mx_stream_r_w56`: Yosys generic synthesis at 16 x 16, KMAX 128, candidate engine parameters; cell counts by type and the longest topological path. **Structural attribution only (A-10): no threshold, no mapped timing, no frequency, area or closure statement. T-1 and AC-76 stay OPEN.**

## 7. Execution order

I-2 (map annotation; one `test_cprov.py` invocation) -> ENG-R RTL and tie-off wrapper -> S-H1 -> S-H2 -> I-3 with S-C1 (`c1o_` first) -> S-C2 -> F-1 -> [gate: no material tied-off defect open] -> directed bench and wrapper -> S-D -> F-6, F-4 -> S-B, S-C -> F-3, F-5 -> F-2 (job length, then interface) -> S-E -> synthesis -> submission.

Development of ENG-R and of verification code uses the counted runs: there is no uncounted simulation, elaboration-for-debug or solver run of a project design in this stage. Toy designs are used for rehearsal of new runner code where that is possible without a project design.

## 8. Contingency policy and stop conditions

As docs/226 section 8. In addition: a failed run that revealed a defect is kept in the ledger with its outcome; the corrected rerun has a new name (`<name>__r2`) and is a contingency run; the submission lists every such pair and what was corrected. A defect in functional RTL found after S-H1 has passed requires S-H1's affected runs to be repeated as contingency runs before acceptance is claimed, or the claim is limited.

## 9. Inherited obligations

docs/226 section 9. This preregistration closes none.

## 10. Amendments (appended; each committed before the checks it changes)

| id | date | amendment | why | what was already run |
|---|---|---|---|---|
| **S3-A1** | 2026-12-18 | every induction check that `plan.json` lists with depth 1 (`f1_eq_ind_*`, `f6_cell_ind_*`, `f4_ind_*`, `f3_ind_*`, `f5_ind_*`) is run with the solver's step count 2: ONE hypothesis step and one checked step. The properties, models, limits and names are unchanged | **an error of the preregistration (mine):** the runner passes the depth to `yosys-smtbmc -i -t <depth>`, where 1 means a single unconstrained state with no hypothesis, which no invariant survives. I meant "k = 1". The recorded inductions of earlier stages used 2 | `f1_eq_ind_4x4k4` was run as preregistered and is **NOT ESTABLISHED** for this reason (0.2 s); it stays in the ledger. Its amended form is `f1_eq_ind_4x4k4__r2` |
| S3-A2 | 2026-12-18 | none of the plan; recorded here for completeness: the model of the F-1 product machine needed four corrected builds before its first solver run (derived top name; removal of unobserved instances by the clean-up; register classification on the uncleaned model; alias names after purge). Each failed build is an ERROR line at zero solver cost under the names `f1_eq_base_4x4k4`, `__r2`, `__r3`, `__r4`; `__r5` is the first run | defects of new verification code | no solver time was spent on the failed builds |
| **S3-A3** | 2026-12-18 | one check ADDED inside obligation F-1 and inside its allocation: `f1_eq_base_64x64k128`, the base case of the product machine at 64 x 64, bounded, 2 steps, limit 440 s (F-1 has used 450.5 of its 900 s) | **an omission of the plan (mine):** `plan.json` lists the inductive step at 64 x 64 without its base case, and acceptance A-3 needs both. Two steps are what a one-hypothesis-step induction needs as a base. Not an enlargement of scope: the same model, the same properties | `f1_eq_ind_64x64k128` ESTABLISHED (396.8 s). Without this base case A-3 at 64 x 64 would be a step without a base |
| **S3-A4** | 2026-12-18 | one check ADDED inside obligation F-4 and inside its planned allocation (194.4 of 600 s used): `f4_ind_16x16k128`, the inductive step of the configuration properties at 16 x 16, limit 300 s | `f4_ind_64x64k128` TIMED OUT at its 180 s limit. It is not run again. This is a different check at a smaller declared size, so that the properties have an inductive result above 4 x 4; it does not replace the 64 x 64 result, which stays TIMEOUT | F-4 at 4 x 4: base, step, free-reset step, cover, canary all as required |
| S3-A5 | 2026-12-18 | none of the plan; recorded: property names inside the per-partition generate block of `formal/pe2_s3/engr_props.vh` were changed twice (duplicate cell names refused by Yosys: `f4_base_4x4k4` ERROR at zero cost, rerun as `__r2`; then two covers sharing one name were counted as one: `f4_cover_4x4k4` recorded VACUITY although the solver listed no unreached cover, rerun with per-partition cover names as `__r2`, ESTABLISHED). F-3's gate property is checked in a model that also asserts the F-4 invariants, which it needs as induction hypothesis; its expected property counts are the sum | defects of new verification code | - |
| **S3-A6** | 2026-12-18 | AFTER every run and check: the refined engine's file is MOVED, byte-identical, from `rtl/matrix/mx_stream_r.v` to `pe2/stage3/rtl/mx_stream_r.v` (`git mv`; sha256 unchanged). The tools name the new path; nothing was run again | eleven frozen historical tests require that no file is ADDED under `rtl/` and that every RTL file there is of the PE-1.5 tag or the provenance import. Rather than edit eleven frozen tests to exempt a file, the Stage 3 file lives outside the production tree, which is then literally the tag's again. This is also the isolation the release asks for | every ledger line and manifest of the stage names the path `rtl/matrix/mx_stream_r.v` and the sha256 of the same bytes; docs/226 and sections 1 to 9 of this document say `rtl/matrix/`: read them with this amendment |
