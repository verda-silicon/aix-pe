# 239. PE-2 Stage 3 final formal completion and reproducibility executions: PREREGISTRATION

> Status: **PREREGISTRATION, committed before any check is built or executed** (owner, docs/237 sections 5 to 9). The plan as data: `results/pe2_s3f/plan.json`, written by `python3 tools/pe2_s3f.py plan` (builds and runs nothing); the runner refuses to start unless that file, this document, the tools and the harness are committed unchanged. At the time of this commit nothing of the project has been elaborated, simulated, synthesized or solved since `8b49eb8`, and **no toy design was elaborated or solved** (docs/237 section 10): the new harness has been read, not run. **No functional RTL change.** Every job runs once through `tools/pe2_exec.py`; there is no retry.

## 0. Allocations, order, rules

| allocation | content | total | per check | jobs planned | sum of limits |
|---|---|---|---|---|---|
| **A** | the four missing induction base cases | 600 s | 300 s | 4 solver | 600 s |
| **B** | scale snapshot; failed launch | 1,200 s | 300 s | 8 solver | 1,200 s |
| **C** | refined-engine abstraction correspondence | 1,200 s | 300 s | **9 structural, 0 solver** | **0 s** |
| **D** | abort | 600 s | 300 s | 4 solver | 500 s |
| **RP1, RP2, RP3** | reproducibility at the committed source location: three allocations of ONE execution each, so that a difference found by one does not stop the others | 3 executions | 1 | 2 simulations, 1 synthesis | 3 |

| rule | |
|---|---|
| order of batches | C, A, B, D, RP. C first: it is the applicability of everything proved on the abstraction and costs no solver time. Then the essential proof obligations; the reproducibility smoke checks last |
| policy | `tools/pe2_exec.py`: preflight; an infrastructure failure or a vacuous check stops the batch; a failed or timed-out check stops its allocation and whatever needs it; every started job counted; an attempt without a result charged its full limit |
| budget | a job starts only if its allocation's used amount plus its limit fits the allocation. Nothing is transferred. **Allocation C's solver budget is not used because structural evidence is sufficient; it is not spent elsewhere.** Unused budget expires |
| preflight builds | every formal model and every structural elaboration of a batch is built and audited before the batch's first job. A build is not a solver job. A refused preflight is recorded with its findings. **A build failure: the defect is recorded as an amendment (section 8), committed, then ONE corrected build per distinct defect, manually. No solver check and no execution is ever started twice** |
| stop conditions | (1) a design defect of ENG-R found: stop the affected allocation, report; no RTL change. (2) a failed or timed-out check: its result is final; its allocation stops. (3) an infrastructure failure after a job has started: the batch stops; nothing is rerun. (4) allocation reached: remaining jobs NOT RUN. (5) a reproducibility execution that differs from its historical record: recorded as a difference; not repeated |
| negative controls | a negative control counts as found only if the deliberately false assertion, and no other, fails; another failing assertion in a control model is an infrastructure failure and stops the batch |
| what is not done | no monolithic 64 x 64 induction; no row check; no check of the previous targeted campaign; no inductive step that is already established; no simulation or synthesis beyond the three of RP; no toy run |

## 1. Allocation C: abstraction correspondence of the refined engine (structural)

Recipes: `b_ref` and `b_xc2` of `tools/pe2_cc.py` (recorded for `mx_stream` in docs/171 and docs/214), applied to ENG-R through `formal/pe2_s3f/ctl_top_rf.sv` (every input free, including the refinement inputs; every control, status and refinement output a root) and through the recorded interconnect stubs `formal/pe2_fc/stubs_leaf.sv`. Comparison is by signature of the whole expression graph behind the roots, including every state element's next-state function and reset (`tools/pe2_fc_struct.py`, unchanged). No solver.

| check | what is compared | established when | what it supports |
|---|---|---|---|
| `c_ref_neg_4x4k4` | **negative control:** ENG-R with real cells against the abstraction elaborated with ONE engine parameter changed (CARB = 0) | the comparison reports a difference | the comparison can fail |
| `c_ref_<size>`, 4 x 4, 16 x 16, 64 x 64 | the closure of the 22 control, status and refinement outputs of ENG-R with the REAL `mx_cell` and `win2f32` (W 56) against ENG-R on the control abstraction (W 56); and W 56 against W 48 | all three closures identical; more than 20 state elements; no unnamed free value; no structural problem | docs/238 section 3 link 5: every register and net in the cone of those 22 outputs (controller, row and column chains, enables, drain, configuration state, references, block maxima). **Not in that cone, hence not compared by this check:** the scale snapshots `sea` / `seb` and `ebase`, the chain flags `hu` / `xu`, the cells' own valid and first registers. For those the argument stays by construction (their logic contains no cell or converter output; the engine text is the same file), with `c_xc` for the cell chain |
| `c_xc_<size>`, 4 x 4, 16 x 16, 64 x 64 | on ENG-R with every cell and converter output a named free value: (a) the accumulator input of converter j depends, bit i on bit i, only on the accumulators of column j, of every row, and on no other cell or converter output; (b) cell (i, j) receives the valid and first of cell (i, j - 1); a cell's enable and reset, and the valid and first of column 0, depend on no cell or converter output; (c) the interconnect is identical at W 48 and W 56 | (a), (b), (c) at both widths; R x C cells and C converters found | links 6 and 10 |
| `c_inst_jl_<size>`, 4 x 4, 64 x 64 | the instrumented copy used by the job-length checks (include of `formal/pe2_pd/mx_stream_inst.vh`, PD_JL) against the plain engine, both on the abstraction: closure of the same 22 outputs | identical | link 7, as far as the 22 outputs' cone: the instrumentation changes nothing the control depends on. The enable, valid and first nets the counters READ are compared by `c_xc` (b), not here |

Order: negative control; then 4 x 4, 16 x 16, 64 x 64. Provenance: every elaboration's engine parameters are read back and compared with the candidate (the deliberately wrong side of the negative control excepted: no record is made for it). Limits of these checks: they are structural identity on Yosys's netlist of the same source text, by one tool; they do not show the netlist is what a simulator or another synthesizer would build; `c_xc` checks dependence and bit position, not the multiplexer's select logic (which is control, inside `c_ref`); `c_xc` (b) looks at the combinational cone of an enable up to registers (those registers are in `c_ref`'s cone); only `c_ref` has a negative control.

**If all are established:** the control of the abstraction IS the control of ENG-R at the three sizes, the cell chain and the converter inputs are connected as argued, and A-8's composition (docs/238 section 3) is complete for the concrete engine at 4 x 4 and 64 x 64 under NA-K.

## 2. Allocation A: the four missing base cases

| # | check | model | mode | limit | recorded step it completes |
|---|---|---|---|---|---|
| 1 | `f5_base_64x64k128` | F-5 properties (Q-8, Q-9), 64 x 64 | bounded, 4 | 150 s | `f5_ind_64x64k128` |
| 2 | `f5_base_16x16k128` | F-5, 16 x 16 | bounded, 4 | 100 s | `f5_ind_16x16k128` |
| 3 | `f4_base_16x16k128` | F-4 properties (Q-1 to Q-6), 16 x 16 | bounded, 4 | 150 s | `f4_ind_16x16k128` |
| 4 | `f3_base_16x16k128` | F-3 with F-4 (Q-1 to Q-7), 16 x 16 | bounded, 4 | 200 s | `f3_ind_16x16k128` |

Models: built by the builder of the recorded steps (`tools/pe2_s3_formal.py` `b_props`) from `formal/pe2_s3/engr_props.vh` and `fc_top_r.sv`, unchanged: the same properties, defines, parameters, environment (reset in the first cycle only, as the steps; NA-K; references and aborts free), no cut point. Expected counts as the steps'. Depth 4 covers the two-state window of the recorded k = 2 steps with margin (the 4 x 4 base cases used 10; stated as a difference). Recorded per check: whether the rebuilt model's hash and configuration hash equal those in the step's ledger line. Order: the candidate size first, then by expected cost. **A fifth step without a base case exists and is NOT in this allocation:** `f6_cell_ind_w48` (the cell bound at W 48; its base case was run at W 56 only). The owner's list names four; nothing is added. The cell bound at W 48 is therefore a step only; A-8 at the stage's width W 56 does not depend on it.

Established base case + recorded step = an inductive proof of those properties at that size, on the control abstraction. **Still not provided:** a free-reset variant at 16 x 16 or for F-5 at 64 x 64 (the steps were run with first-cycle reset only); covers and negative controls at those sizes (they exist at 4 x 4).

## 3. Allocation B: scale snapshot (group SS) and failed launch (group FL), 64 x 64

Harness: `formal/pe2_s3f/engr_props_f.vh`. Symbolic row and column index as in docs/234 section 2.2 (`s3f_ir < R`, `s3f_ic < C`). Reset free after the first cycle; every configuration action, reference-using start and abort free. Candidate engine parameters, W 56 declared, label expected `CANDIDATE-REDUCED(W)`.

### Group SS (cut points `conflict`, `chk_ok`; group L of docs/234 ASSUMED, established by `rc_life_base`, `rc_life_ind`)

For partition p, slot s of p, "live" = valid, reference-using, not squashed:

| property | statement |
|---|---|
| `ss_shape` (2 per partition) | a live job's (m, n) in its slot equals the committed (m, n) of the partition |
| `ss_row` (2) | live, symbolic row i < m (partition 1: i < R / 2): the slot's row scale at the physical row of i EQUALS the stored row reference i of the partition |
| `ss_col` (2) | live, symbolic column j < n: the slot's column scale at j equals the stored column reference j |
| `ss_out` (1) | a row of a reference-using, not squashed draining job is offered, it is the symbolic row i < m, and j < n: **the engine's own `ebase` at the converter of column j equals reference(i) + reference(j) - 268 - S**, in the engine's expression and width |

How the phases are covered: CAPTURE and PROTECTION by `ss_row`, `ss_col` holding from the cycle after launch for as long as the job is live (the inductive step has to carry them across every transition, including a launch into the other slot, the other partition's writes, stalls, backpressure, mode requests); READOUT by `ss_out`; STALL by the free `stall`, `conflict` and `out_ready`; RETIREMENT: the properties are conditional on the job being live, and group L (`q6_inuse`, proved) ties "live" to IN USE, which ends with the job. Why L may be assumed: it is proved alone on a model that contains the engine's behaviours (docs/234 section 2.4); assuming it removes no reachable behaviour. SS is not used to prove L. `ss_out` reads the engine's `g_conv[j].ebase` for every j through a selector in the harness; nothing is assigned to an engine signal.

Not said by SS: that references belong to the operands (NA-A); the alignment in the cells; the case NCB = 2 (second converter bank; not the candidate); rows of a job whose drain pointer were at or beyond m (excluded by `i < m`; that the pointer stays below m is the interface invariant `v_dr`, proved without aborts only).

### Group FL (cut point `conflict` only: the launch comparison is the engine's own; NOTHING assumed beyond the environment)

In the cycle after `launch_bad[p]` (both cycles outside reset):

| property | statement | approved outcome it establishes (docs/237 section 2) |
|---|---|---|
| `fl_empty` | the configuration of p is EMPTY | transition to EMPTY |
| `fl_marks` | no written mark of p remains | validity and completeness cleared |
| `fl_ind` | `lc_fail[p]` is 1 and no slack is reported | the error indication |
| `fl_drop` | nothing is staged in p | job dropped |
| `fl_slot` | neither slot of p became valid; the slot allocator did not move | no job exists that could produce a row or a completion |
| `fl_slotreg` | shape, tag and kind of both slots unchanged | - |
| `fl_head` (and `fl_hsh` for partition 1) | the head feeder was not started and its job registers are unchanged (the property allows its element index to advance by one; by the launch condition it does not move in a launch cycle, so the allowance is wider than needed) | **no element of the failed job enters the array: no arithmetic side effect** |
| `fl_scale` | no row or column scale of either slot changed (symbolic physical row, symbolic column) | no scale captured |
| `fl_need` (every cycle) | a start with references is accepted only under COMMITTED | a new committed configuration is required afterwards |

"No successful result publication" = `fl_slot` here + F-5 (`q8_valid`: a row is offered only for a valid, not squashed slot; `q8_slot*`: a slot becomes valid only by a launch that passed; `q8_done`), whose base cases are allocation A. **`done[p]` is deliberately not asserted to be 0 after a failure:** an earlier job of the partition may complete in the same cycle (docs/238 section 2); what is proved is that the failed job has no slot.

These are one-step statements (what the engine does in the cycle of the failure) plus one combinational one; they need no invariant and must hold from any state.

| # | check | model | mode | limit | expectation | needs |
|---|---|---|---|---|---|---|
| 1 | `fl_base_64x64k128` | FL | bounded, 4 | 60 s | established | - |
| 2 | `fl_ind_64x64k128` | FL | induction, k = 2 | 240 s | established | 1 |
| 3 | `ss_base_64x64k128` | SS | bounded, 4 | 60 s | established | recorded: `rc_life_base`, `rc_life_ind`, on the same bytes of engine, environment, abstraction and property list (checked in preflight) |
| 4 | `ss_ind_64x64k128` | SS | induction, k = 2 | 240 s | established | 3 |
| 5 | `ss_cover_64x64k128` | SS | cover, 16 | 100 s | per partition: a row of a reference-using job offered at the symbolic row and column | - |
| 6 | `ss_canary_64x64k128` | SS + false assertion | bounded, 16 | 100 s | **negative control: must FAIL** (the scale off by one) | - |
| 7 | `fl_cover_64x64k128` | FL | cover, 12 | 250 s | per partition: a failed launch check, by the engine's own comparison against block maxima that are arbitrary constants in the model (the operand write ports are tied off) | - |
| 8 | `fl_canary_64x64k128` | FL + false assertion | bounded, 12 | 150 s | **negative control: must FAIL** ("the configuration is not EMPTY after a failure") | - |

Order and limits follow the non-author review (docs/240): FL's proofs first, because they assume nothing and must not be forfeited by a failure of SS; the two non-vacuity checks on the model that keeps the engine's comparison last and with the largest limits (the comparable executed cover took 92.3 s). The bounded base cases start in reset and reach little of the engine in four cycles: they establish the properties at reset exit, which is what a base case of these one-hypothesis steps needs, and no more.

Expected counts (asserted / assumed / covers): SS 14 / 33 / 2 (canary 15); FL 19 / 5 / 2 (canary 20).

Acceptance: the scale-snapshot obligation of docs/227 section 4 is met at 64 x 64 if 1, 2, 5, 6 are as expected; the approved failed-launch behaviour is established at 64 x 64 if 3, 4, 7, 8 are as expected, with F-5's base case. On the control abstraction (whose control equals the engine's if allocation C is established) with the cuts named.

## 4. Allocation D: abort (group AB), 64 x 64

Why: docs/238 section 6. Cut points `conflict`, `chk_ok`; nothing assumed; aborts free. In the cycle after `abort[p]`: `ab_stage` nothing staged; `ab_squash` every still-valid slot of p is squashed; `ab_empty` configuration EMPTY, no mark. Every cycle: `ab_sticky` (2) a squashed valid slot that is still valid is still squashed; `ab_gone` the indication `abt_done[p]` only in the cycle after the LAST row (drain pointer + 1 = m) of a squashed draining job was discarded; `ab_excl` never together with `done[p]`.

With F-5 (`q8_valid`, `q8_done`): from the cycle after an abort no row of a job that was in flight is offered and none completes. **Deliberately not asserted:** `done[p]` = 0 in the cycle after the abort: a job whose last row was ACCEPTED in the abort cycle has completed and signals it. Not covered: that an aborted job eventually goes (liveness); the other partition's undisturbed operation beyond its configuration (`q4_state`) is by simulation (`ir13_abort_other_partition`). The sixteen interface assertions are not re-proved with aborts.

| # | check | mode | limit | expectation |
|---|---|---|---|---|
| 1 | `ab_base_64x64k128` | bounded, 4 | 100 s | established |
| 2 | `ab_ind_64x64k128` | induction, k = 2 | 200 s | established (needs 1) |
| 3 | `ab_cover_64x64k128` | cover, 16 | 100 s | per partition: the "gone" indication of an aborted job (the solver may choose a job without references; the properties do not depend on the kind) |
| 4 | `ab_canary_64x64k128` | bounded, 16 | 100 s | **negative control: must FAIL** ("an aborted job never goes") |

Expected counts: 14 / 5 / 2 (canary 15).

## 5. RP: exactly three reproducibility executions

| # | name | what | historical record | compared |
|---|---|---|---|---|
| 1 | `rp_c1r_s64_split_shared` | simulation: ENG-R TIED OFF at the actual candidate configuration (64 x 64, KMAX 128, CARB 1, NBW 2, TW 10, W 48; label `CANDIDATE`), workload `s64_split_shared`, pinned bench | `c1r_s64_split_shared__r2` (PASS); its reference `c1o_s64_split_shared__r2` (the unmodified engine) | bench pass; counters, event-record hash, per-cycle-record hash, vector hash equal to BOTH records; configuration label and hash; read-back engine parameters |
| 2 | `rp_sc_c_64_tmix` | simulation: REFERENCE-ENABLED, directed bench, 64 x 64 at baseline C, W 56, six jobs with references above the block maxima, checked against pe2-n2.0 | `sc_c_64_tmix` (PASS) | pass; stimulus script hash; **log hash (every event with its cycle)**; summary; observation counters; label, hash, read-back |
| 3 | `rp_y_mx_stream_r_w56` | synthesis: the recorded generic recipe on ENG-R, 16 x 16, W 56 | `y_mx_stream_r_w56` (REPORTED) | total cells, flip-flops, cells by type, longest topological path; label and hash |

For each: the engine is read from `pe2/stage3/rtl/mx_stream_r.v`; **a fresh build tree** (`build/pe2_s3f/rp`, required absent in preflight) so that no object, model or read-back of Stage 3 is reused; parameters resolved by the recorded read-back and compared with the historical line; source selection, defines and module selection verified by comparing the GENERATED engine copy (hash), the substitution list, the include hashes and every other source hash with the historical manifest. The simulation recipes are the Stage 3 functions themselves (`pe2_s3.legacy_run`, `pe2_s3_directed.run`), called by the new runner under the policy with a separate ledger; the synthesis recipe is the Yosys script text of `tools/pe2_s3_synth.py`, restated in the runner because the old entry point is closed. Tools differ from the historical run by the closed-stage guard and the two restored definitions (docs/231 section 3), which is exactly what is being tested.

**Declared difference for execution 1:** the monitors `tb/pe2_s3/engr_mon.vh` were corrected during Stage 3 AFTER every tied-off run (sha256 `ceb10b52...` at the historical run, `9f28c26e...` now; docs/228 section 9). The monitors are verification code spliced into the generated engine copy by an include line; they drive nothing. Execution 1 therefore runs the tied-off build with the CURRENT monitors, a combination never built before; the monitor's hash is excluded from the equality and both hashes are recorded. Every other source, the generated copy and all results must be equal. (Found by the non-author review; my first draft compared the monitor hash and would have reported a difference whatever the simulation did.) Execution 2's historical run already used the current monitors. The manifests the simulation recipes write carry the Stage 3 command string; the command actually run is `python3 tools/pe2_s3f.py run RP`.

PASS = the recipe passes AND every compared item equals the historical record. Any difference is a FAIL of the smoke check and is reported; nothing is repeated. **Three executions say that these three recipes work at the committed location and reproduce three records. They are not reproduction of the Stage 3 campaign.**

## 6. Provenance

As docs/234 section 2.7. Every formal model and structural elaboration: engine parameters read back from its own elaboration and compared with the candidate; label and hash in the ledger line. 64 x 64 models at W 56 are `CANDIDATE-REDUCED(W)`, never `CANDIDATE`. 16 x 16 and 4 x 4 are declared reductions. Cut points and defines are recorded beside the label; a read-back does not attest them.

## 7. Harness and tools

| file | role |
|---|---|
| `formal/pe2_s3f/engr_props_f.vh` | groups SS, FL, AB; covers; negative controls |
| `formal/pe2_s3f/ctl_top_rf.sv` | ENG-R with every input free and every control, status and refinement output connected (for `c_ref`, `c_inst`) |
| `formal/pe2_s3c/life_list.vh`, `formal/pe2_s3/engr_props.vh`, `fc_top_r.sv`, `formal/pe2_pd/stubs.sv`, `formal/pe2_fc/stubs_leaf.sv`, `formal/pe2_pd/mx_stream_inst.vh` | unchanged |
| `tools/pe2_s3f.py` | runner; every job through `tools/pe2_exec.py` |
| `results/pe2_s3f/` | plan, ledger, manifests; `rp_ledger.jsonl` (the detailed lines the simulation recipes write) |

**The new property file and the two new structural analyses have not been elaborated or run: no toy rehearsal was made (docs/237 section 10).** Constructs used for the first time: a hierarchical reference from the harness into the engine's per-column generate block (`g_conv[j].ebase`); constants declared inside the harness's generate loop (`localparam` slot indices). After the non-author review every value compared with its previous cycle is read through a wire, the pattern of the executed group IX; no `$past` of a variable-index read remains. A construct the tool refuses shows as a preflight build failure and is handled by the rule of section 0.

## 8. Amendments (appended; each committed before what it changes)

| id | date | amendment | why | what was already run |
|---|---|---|---|---|
