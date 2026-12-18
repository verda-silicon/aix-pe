# 176. PE-2 final formal residue: Stage 1 assertion correspondence and the 64 x 64 job-length invariant (preregistration, then results)

> Status: sections 1 to 7 are the PREREGISTRATION, committed BEFORE any solver check or structural comparison of this activity is executed. Section 8 (results) is added afterwards. Authorization: docs/175 items 1, 2 and 4. Budget, new and independent: **3,600 solver-seconds, at most 900 s per check. RTL simulation: zero. Synthesis: zero. Functional RTL changes: zero.** NOT in the plan and not run: the depth-20 bounded check; the monolithic job-length induction; the whole-engine miters; a repetition of the interface-assertion inductions. Every failed and inconclusive attempt is preserved (`results/pe2_fr/ledger.jsonl`); every earlier record is unchanged. Exact matrix: `results/pe2_fr/plan.json` (179 solver checks whose limits sum to 19,320 s, which the budget cannot cover: the ledger refuses a check whose limit does not fit in what is left; 12 structural checks). Tool `tools/pe2_fr.py`; observer `formal/pe2_fr/sc_couple.sv`.
>
> What was done before this record, and nothing else: Yosys ELABORATION of models of both parts at 4 x 4 and of the 64 x 64 job-length base model with three of its group models (G0, rows 5 and 40: 4.5 minutes in all), each with its property counts audited against the expectations below; the assignment of property cells to groups (section 3) ran as part of building those models; the names the ENV recipe looks up were checked to exist in two elaborated models at 4 x 4 (which showed that the recipe must not purge unused nets, and that the engine's port list has to be cut at the right parenthesis: both corrected before this record). During this the coupling property `k_mem` was moved out of the first-cycle guard, by reasoning, not by a solver run (the queues have no reset, so equality of written entries must not lapse in any cycle of an induction window). **No solver was started; no structural comparison (ENV, SAMP, the partition check) was evaluated.** Unit tests of the text editing and of the plan's limits: `tests/unit/test_pe2_fr.py`.

## 1. Configuration scope of every proof record (docs/175 item 1)

The engine `mx_stream` has, besides its size, parameters that change its control or its structure. **The candidate configuration (`spec/pe1_5/candidate_configuration.yaml`) is NOT the engine's default configuration.** The records are not relabelled; this table states what each was run at.

| parameter | engine default | original Stage 1 harness | candidate | what it changes |
|---|---|---|---|---|
| R, C, KMAX | 8, 8, 16 | 4, 4, 4 | 64, 64, 128 | array size, job length |
| CARB (converter arbitration when both partitions have a final row) | 0: alternate | 0 | **1: stay with the partition last served** | control (the grant register) |
| NBW (B rows written per cycle; the system's BWR) | 1 | 1 | **2** | operand write side: structure |
| TW (tag width) | 8 | **4** (the harness's own parameter) | 8 | width of the tag path and of the ghost queue |
| NCB (converter banks) | 1 | 1 | 1 | - |
| NC (operand contexts), PART | 2, 1 | 2, 1 | 2, 1 | - |
| AW, NAW, SW (A write side) | KMAX, 1, 1 | defaults | KMAX, 1, 1 | - |
| W, S | 48, 24 | 48, 24 | 48, 24 (production default; B56: W = 56) | - |

| record | configuration it was run at | scope it keeps |
|---|---|---|
| Stage 1 formal checks `f1` to `f6`, `cf1` to `cf4` (docs/132 to 137) | 4 x 4, KMAX 4, CARB 0, NBW 1, TW 4, real cell and converter, W 48 | DEFAULT parameters, reduced size |
| Stage 2 cell and converter proofs (docs/146), CELLCTL (docs/163), CELLRST (docs/171) | module level: `mx_cell`, `win2f32`; no engine parameter | independent of the engine configuration |
| Stage 2 whole-engine miters (TIMEOUT), Stage 2.1 control cone (docs/153) | 4 x 4, KMAX 4, CARB 0, NBW 1, TW 4 | DEFAULT parameters |
| docs/163: JL (`jl2_*` at 4x4 K4, 4x4 K128, 8x8 K128), S1 (`s1inv_*`, `s1abs_*` at 4x4 K4), IDN (`idn2_*` at four sizes), ABS / INST (`abs3_*`, `inst3_*`) | CARB 0, NBW 1, TW 4 | **DEFAULT parameters. Not candidate-parameter evidence** |
| docs/171: REF, IDNC, XC2, S1C, JLC | 4x4 K4, 8x8 K128, 16x16 K128, 64x64 K128 with NC 2, NCB 1, CARB 1, NBW 2, TW 8 | **CANDIDATE parameters** |
| this activity | stated per check: `d4x4k4` = the original harness's own configuration (default parameters); `c<size>` = candidate parameters | both, never mixed |

## 2. Stage 1 assertion correspondence (CORR): what is compared

The ORIGINAL: `formal/pe2_s1/mxs_fv.sv`, an observer around the engine with a ghost queue of accepted jobs and sixteen labelled assertions over the engine's ports. The RESTATED: the same sixteen labels with a copy of the ghost (`pd_*`) and twenty invariants (ten per partition) in `formal/pe2_pd/mx_stream_inst.vh`, included by one generated line in a copy of the pinned `mx_stream.v`; its top modules are `pd_top` (docs/163) and `fc_top` (docs/171). The inductions `s1inv_*` and `s1c_*` proved the RESTATED set. Both files are unchanged here.

Differences between the two, by reading (each is covered by a check below, not accepted by reading):

| aspect | original harness | restated |
|---|---|---|
| guard of the thirteen unclocked-history properties | `!init && rst_n` | `rst_n` |
| guard of `g_done0/1`, `g_mode` | `!init && rst_n && live`, `live` = registered `rst_n && !init` | `rst_n && pd_live`, `pd_live` = registered `rst_n` |
| guard of `g_reset` | `!init && rst_n && !live` | `rst_n && $past(!rst_n)` |
| four conditions reading the ghost queue (`g_tag0/1`, `g_last0/1`) | the queue read sits inside the guarded block | the same text; the front end folds each side's guard into the read, which is why `ghost_4x4k4` (docs/171) found them different |
| ghost registers | reset with the engine | the same text under other names (docs/171: identical next-state functions, 87 bits) |
| ghost queues `qt`, `qm` | no reset, arbitrary initial contents | the same, a DIFFERENT arbitrary initial content |
| covers | five (six with free reset) | three |
| assumptions | `a_reset`, `a_shape0`, `a_shape1` in the harness | the same text in `pd_top` / `fc_top` |
| engine parameters | default NCB, CARB, NBW; TW = 4 | `pd_top`: the same; `fc_top`: candidate |

**One model contains both.** The unchanged harness instantiates the instrumented copy (compiled with `PD_S1`), so the harness's sixteen and the copy's thirty-six property cells exist side by side over the same engine. The model is flattened; the four ghost queues are turned into registers (`memory_map` on those four only); the observer `sc_couple` is connected by ONE cell inserted into the RTLIL text of the flattened module, whose ports are tied to: the condition (`A`) and enable (`EN`) inputs of the 32 labelled property cells, the ghost registers of both sides, and the harness's `init`, `acc`, `fire`. It drives nothing. For the candidate configurations the engine parameters the harness does not name (NCB, CARB, NBW) are set as the engine module's defaults; ENV checks that this produced the candidate engine.

### 2.1 Structural checks (no solver, each once)

| check, at `d4x4k4`, `c4x4k4`, `c8x8k128`, `c16x16k128`, `c64x64k128` | statement | criteria (all must hold) |
|---|---|---|
| **ENV** `env_*` (original against restated ASSUMPTIONS and environment; non-interference) | model H = the original harness around the PINNED engine; model T = `pd_top` (`d`) or `fc_top` (`c`) around the INSTRUMENTED copy with `PD_S1`, i.e. the model of `s1inv_*` / `s1c_*`. In both: every input of the engine instance (29 ports), the three assumption cells (condition, enable, trigger, kind), and the engine's thirteen control and status outputs with all the state behind them, are the same expression graphs. Twice: first-cycle reset, and free reset (`S1_RST_FREE` against `PD_RST_FREE`) | all signatures and the state closures identical; more than 20 state elements; no unnamed free value; no reported problem; the three cells are assumptions; `wb_valid` is 2 x NBW bits and the tag TW bits wide in H (the parameters took effect) |
| **SAMP** `samp_*` (temporal sampling) | in the combined model the sixteen pairs of property cells are the same kind of check sampled by the same event | for every pair: both are assertion cells with equal trigger enable, polarity and width, and the trigger is the input `clk` |

What ENV gives. The engine under the original harness and the engine the restated properties were proved on are the same machine in the same environment, and the instrumentation is outside the control closure. A property established on every trace of T's engine therefore holds on every trace of the engine in H, and in the combined model (the harness is an observer: it drives only what `pd_top` / `fc_top` drive, which is what ENV compares).

### 2.2 Solver checks

**CORR-EQ: enables and conditions, pointwise (guards, the four conditions, reset and initialization, no strengthening and no weakening).** Model: the combined model with all 52 assertion cells and all covers of harness and copy REMOVED (their condition and enable nets stay, read by the observer), and the engine's control outputs `ready`, `busy`, `done`, `mode`, `out_valid`, `out_last`, `out_tag` CUT FREE (arbitrary in every cycle). The statement therefore holds for any behaviour of the engine whatever, and violations are reachable. Harness reset free after the first cycle (the first-cycle-only reset is a special case of it). Asserted, in every cycle after the first:

| property | statement |
|---|---|
| `k_cnt`, `k_wp`, `k_rp`, `k_rc`, `k_live`, `k_seenf` | the copy's ghost registers equal the harness's (`live` against `pd_live` included) |
| `k_mem` | every ghost queue entry that has been WRITTEN is equal in both (the observer records which entries were written); asserted in every cycle, the first included |
| `e_en_<label>`, sixteen | the harness's property is enabled exactly when the copy's is |
| `e_a_<label>`, sixteen | when enabled, the two conditions have the same truth value. For the four that read the queue: whenever the entry read has been written, or the read does not matter (`g_tag`: no row taken, or the count is zero; `g_last`: no row taken) |

Covers (24): for each label, the property enabled and VIOLATED in both at once; for each of the four queue-reading labels, enabled with a row taken from a written entry of a non-empty queue, once holding and once violated. Canary: `g_busy0` of the harness against `g_busy1` of the copy must be found different.

**CORR-FWD: the original sixteen follow from the restated set.** Model: the combined model on the real control abstraction (no cut). The copy's 36 assertions (sixteen restated, twenty invariants) are turned into ASSUMPTIONS; the harness's sixteen stay ASSERTIONS; the observer adds the coupling properties above and `i_occ` (every occupied queue entry has been written). Proved: base case from reset and induction at k = 2 (AM-1), with first-cycle reset and with free reset. This closes what CORR-EQ leaves conditional: that an entry read by `g_tag` / `g_last` has been written whenever the copy's properties hold.

| group | checks | method, limit | expected asserts / assumes / covers |
|---|---|---|---|
| CORR-EQ | `eq_base_<cfg>`, `eq_ind_<cfg>` at the five configurations; `eq_cover_d4x4k4`, `eq_cover_c4x4k4`; `eq_canary_d4x4k4` | bounded 8; induction 2; cover 8; 120 s each | 39 / 3 / 24 (canary 40) |
| CORR-FWD | `fwd_base_<cfg>`, `fwd_ind_<cfg>`, `fwd_base_rst_<cfg>`, `fwd_ind_rst_<cfg>` at the five configurations | bounded 10, 10, 6, 4, 3 (by size); induction 2; 120 s (64 x 64: 300 s) | 24 / 39 / 5 (free reset: 6 covers) |
| CORR-FWD non-vacuity | `fwd_cover_d4x4k4` (the harness's own five covers, depth 20), `fwd_rst_cover_d4x4k4` (six, depth 16), `fwd_canary_d4x4k4` (the harness's `S1_CANARY`, depth 20) | 300 s each | 24 / 39 / 5; 24 / 39 / 6; 25 / 39 / 5 |

The 36 assumptions of CORR-FWD are not new assumptions about the engine: each is a property ESTABLISHED by induction on model T, and ENV is the check that T's engine and environment are this model's. Their provenance, by configuration: `d4x4k4`: `s1inv_base_a1`, `s1inv_ind_a1`, `s1inv_ind_rst_a1` (docs/163, default parameters). `c<size>`: `s1c_base_<size>`, `s1c_ind_<size>`, `s1c_ind_rst_<size>` (docs/171, candidate parameters). If ENV is not established at a configuration, CORR-FWD at that configuration supports nothing. The harness's covers reached WITH the 36 assumed show that the assumptions exclude none of the behaviours the original covers require (and restore the two covers the restatement did not carry).

### 2.3 What would be proposed, and only then

If ENV, SAMP, CORR-EQ and CORR-FWD are all established at `d4x4k4`: the original sixteen assertions of the original harness hold in every reachable state of the original harness's model with the control abstraction in place of cell and converter, at the original configuration, under the original assumptions, with first-cycle and with free reset; with `abs3_4x4k4`, `inst3_4x4k4` and CELLCTL (docs/163: the abstraction is exact for the control, the instrumentation does not interfere, the abstraction's valid / first registers are the cell's) this is the statement of the ORIGINAL Stage 1 checks `f1`, `f4` at every depth. If they are established at the candidate configurations too, the same holds there with REF (docs/171) for the refinement. Section 8 will reconcile this against each original acceptance requirement of docs/132 and say exactly which evidence each rests on; closure is PROPOSED to the owner, not declared.

## 3. The 64 x 64 job-length invariant (JD): decomposition

The property set is the accepted one (`formal/pe2_pd/mx_stream_inst.vh`, `PD_JL`, unchanged): 3RC + 2R + 4 assertions, 12,420 at 64 x 64. The monolithic induction `jlc_ind_64x64k128` timed out (docs/171) and is not rerun.

**Decomposition boundary: groups of assertions of the ACTUAL full model, not an abstraction boundary.** The model is the full 64 x 64 model of `jlc_*` at the candidate parameters (pinned `mx_stream.v` with the control abstraction of cell and converter, environment `fc_top`), with the reset free after the first cycle. No row is replaced by a generic row, no interface of a row is assumed: every group's model is that same flattened model with the property cells of the other groups removed, reduced by Yosys to the logic the remaining properties depend on (`opt_clean -purge`: cone of influence; exact for the remaining properties).

| group | assertions | what it states | relation of docs/175 item 4 it carries |
|---|---|---|---|
| **G0** (2R + 4 = 132) | `jl_p0/1`: a staged job has 1 <= k <= KMAX and m >= 1. `jl_h0/1`: a head feeder's element index is below its job length, which is at most KMAX. `jl_m1`: partition 1 has work only in SPLIT. `jl_kb` (per row): a valid element presented to a row has index below KMAX. `jl_chain` (per row >= 1): a non-first element entering row i - 1 has its predecessor, of the same job, at row i | the global job controller generates at most KMAX terms per job, and the row chain distributes them in order, under stalls (free `stall`, registered `out_ready`, the engine's own `conflict`), job launches, mode changes with flush, and reset | global job-controller term generation; row control distribution; stalls and enable propagation; reset and job transitions |
| **ROW i**, i = 0 .. 63 (3C = 192 each) | `jl_g0`: when row i is fed element xk != 0, cell (i, 0) has accepted exactly xk terms since its last `first`. `jl_col` (63): the count of cell (i, j) follows the count of cell (i, j + 1) by the pipeline register between them. `jl_n`, `jl_terms` (64 + 64): every cell's count is at most KMAX, and a non-first term is accepted only below KMAX: **the property itself** (assumption `a_terms` of the cell proofs, at each cell's actual inputs) | each cell of row i accepts at most KMAX terms between two `first` | column control distribution; individual cell term acceptance; actual full-scale connectivity (the row's wiring is the full model's, not a template) |

How the row models use G0. G0 reads no cell counter, so it is proved first and alone (base and induction). In the model of row i, G0's 132 assertions are turned into ASSUMPTIONS and row i's 192 are proved, base and induction. This is not an assumption of the property at a boundary: G0 is an invariant of the same model, established by `jd_g0_*`; it is acyclic (G0 never depends on a row; no row depends on another row). The conjunction of G0 and the 64 row groups is the full set: `jd_part_*` checks that the groups partition the 12,420 assertions, each row group consisting of exactly the expected kinds, and that no property reads counters of two rows.

| check | method, limit | expected asserts / assumes / covers |
|---|---|---|
| `jd_part_4x4k4`, `jd_part_64x64k128` | structural: every assertion cell of the full model is assigned by what it READS (no counter: G0; counters of one row i: ROW i). Criteria: 3RC + 2R + 4 assertions in all; G0 = R `jl_kb`, R - 1 `jl_chain`, five named; each row = C `jl_terms`, C `jl_n`, one `jl_g0`, C - 1 `jl_col`; no property reading two rows; the three environment assumptions | - |
| `jd_g0_base_<size>`, `jd_g0_ind_<size>` | bounded from reset (8 cycles at 4 x 4, 3 at 64 x 64); induction 2. 4 x 4: 120 s. 64 x 64: 300 s and 600 s | 2R + 4 / 3 / 0 |
| `jd_row<i>_base_<size>`, `jd_row<i>_ind_<size>`, every row | the same depths; 60 s and 120 s | 3C / 3 + 2R + 4 / 0 |
| `jd_row3_cover_4x4k4`, `jd_row2_cover_4x4k4`, `jd_row3_canary_4x4k4` | non-vacuity at 4 x 4 with G0 assumed: a job of KMAX terms reaches the last cell; a partition-1 job feeds its first row in SPLIT; the false assertion "the last cell never holds KMAX terms" is found. Depth 14, 120 s | 3C / 3 + 2R + 4 / 1; canary 3C + 1 |

The 4 x 4 run (G0, four rows, covers, canary) validates the method where the monolithic induction is established; the 64 x 64 run is the object. 16 x 16 is not run (established monolithically; nothing new).

**What a complete result would be.** If `jd_part_64x64k128`, `jd_g0_*` and all 64 `jd_row*` pairs at 64 x 64 are established: the job-length invariant holds at 64 x 64, KMAX 128, candidate parameters, for every reachable state, with free reset, under the environment assumptions (IO-K included), on the control abstraction; REF, IDNC and CELLCTL carry it to the concrete engine at W = 48 and W = 56 as before. It would supply premise P2 of docs/171 7.6 at 64 x 64. **It would not by itself change the disposition "whole-engine equivalence at 64 x 64: NOT ESTABLISHED" (docs/175 item 3): that is the owner's.**

**What an incomplete result would be.** G0 not established: the missing premise is G0 (named properties reported), and the rows are NOT run at that size (their results would be conditional on an unestablished invariant). A row not established or timed out: that row's group is the missing premise, reported by row; the other rows are still run. Budget exhausted: the rows not run are reported as not attempted. No modified retry; no follow-up budget.

## 4. Assumptions and what is NOT discharged

| assumption | where | status |
|---|---|---|
| `a_shape0`, `a_shape1`: job shapes legal at acceptance, **including 1 <= k <= KMAX** | every solver check here | **IO-K: OPEN. Assumed; assuming it does not discharge it** (docs/172, docs/177) |
| `a_reset`: reset in the first cycle; afterwards free (`*_rst`, CORR-EQ, JD) or absent | every solver check | harness |
| registered `out_ready`; operand write ports tied off; operand data arbitrary | the tops | E-3, E-5 of docs/132 |
| the copy's 36 properties | CORR-FWD only | established (`s1inv_*`, `s1c_*`), transferred by ENV |
| G0 | the row models of JD only | established by `jd_g0_*` on the same model, or the rows are not run |

Scope that does not change: `mx_stream` in isolation (no feeder, no L1, no command stage); two contexts, one converter bank, PART = 1; job control only, numerics not addressed; nothing concerns Architecture B, persistent product accumulation, W = 64, or the W = 56 converter domain beyond the accepted differential proof.

## 5. Rules

One property set per part (the accepted ones and the observer of section 2); no iteration is planned. A check that is NOT ESTABLISHED is reported with its failing properties and is not repeated in a modified form; a modification would be an amendment recorded and committed before execution, and none is promised. A TIMEOUT is never rerun. A name is never run twice. A structural check whose tool reports a problem is NOT ESTABLISHED. A counterexample from reset in a base case is a finding: stop that group. An AUDIT FAILED or ERROR record (wrong property count, a tool failure before the solver) is preserved and counts as not established.

Order: ENV and SAMP at the five configurations; CORR-EQ; CORR-FWD and its non-vacuity checks; JD at 4 x 4; `jd_part_64x64k128`; `jd_g0_*` at 64 x 64; rows 0 to 63 (base, then induction, per row). CORR comes first so that the Stage 1 question is answered whatever the 64 x 64 rows cost.

## 6. Acceptance criteria

| question | answered YES only if |
|---|---|
| correspondence of original and restated assertions at a configuration | `env`, `samp`, `eq_base`, `eq_ind`, `fwd_base`, `fwd_ind`, `fwd_base_rst`, `fwd_ind_rst` all ESTABLISHED at that configuration; and at `d4x4k4` the covers reached and both canaries found (non-vacuity of the method) |
| the original Stage 1 formal obligation may be PROPOSED for closure | the correspondence at `d4x4k4` (the original harness's own configuration), and every original acceptance requirement of docs/132 covered by named evidence in section 8 |
| applicability of the original assertions at the candidate configuration | the correspondence at `c64x64k128` (and reported for the three reduced sizes) |
| job-length invariant at 64 x 64 | `jd_part_64x64k128`, `jd_g0_base`, `jd_g0_ind` and all 128 row checks ESTABLISHED at 64 x 64; method validated at 4 x 4 (all checks, covers, canary) |

## 7. What is not claimed whatever the outcomes

Interface properties and a job-length bound of `mx_stream` in isolation under its environment assumptions; not numerical correctness; not whole-engine equivalence as a single machine-checked theorem; not IO-K; nothing at configurations not run.

## 7a. Amendment FR-A1, recorded before the check it adds and before any solver check (sections 1 to 7 unchanged)

**Results so far (preserved).** `env_*` and `samp_*` at the five configurations: all ten ESTABLISHED (identical in both reset variants; 76, 76, 112, 184 and 616 state elements; 45 roots compared; widths as required; no problem reported; sixteen pairs each with the same kind and trigger).

**What is added, and why.** CORR-EQ, CORR-FWD and JD each have a canary. ENV, on which the transfer of the 36 assumed properties rests, has only its criteria and the unit tests of the signature tool. One NEGATIVE CONTROL is added: `envneg_4x4k4`: the ENV comparison with a deliberately WRONG pairing: model H = the original harness with the engine's DEFAULT NCB, CARB, NBW (and TW = 8, so that only the engine parameters differ), model T = `fc_top` with the instrumented copy at the CANDIDATE parameters, 4 x 4, KMAX 4, both reset variants. Criterion, fixed now: the comparison must report the two as NOT identical in both variants, with differences among the control outputs or the state behind them; outcome CANARY FOUND (non-vacuous); if the comparison reports them identical the outcome is VACUITY: CANARY NOT FOUND and every `env_*` result of this activity is reported as resting on a comparison that failed its control. Structural, no solver, cost 0, run once. The tool gains this one check (`tools/pe2_fr.py`: kind `envneg`, an optional engine-parameter override for model H in `env_check`); nothing else in the tool, the observer or the plan changes; the manifests of all later checks carry the tool's new hash.

## 7b. Amendment FR-A2, recorded before the check it adds, AFTER all preregistered checks and FR-A1 have been executed (sections 1 to 7a unchanged)

**Results so far (preserved; `results/pe2_fr/ledger.jsonl`).** All 179 preregistered solver checks, the 12 preregistered structural checks and `envneg_4x4k4` have been executed: 188 ESTABLISHED, 4 canaries found (the negative control of ENV included: reported different in both variants, by the B write ports and the grant register `dut.rr`), nothing not established, no timeout; 1,053.8 solver-seconds.

**What is added, and why.** Writing the reconciliation of section 2.3 showed a gap in what it cites: section 2.3 names `abs3_4x4k4` for the refinement at the original configuration, but `abs3_*` (docs/163) compares the abstraction with the INSTRUMENTED abstraction; the comparison of the CONCRETE engine (real cell and converter) with the abstraction, `ref_*`, exists only at the CANDIDATE parameters (docs/171). At the default parameters the step from the abstraction to the concrete engine rests on CELLCTL and on the construction of the stubs, not on a machine-checked control comparison. One structural check is added: `refd_4x4k4`: the recipe of the recorded `ref_*` checks, unchanged (`tools/pe2_fc.py`: its elaboration helper and `formal/pe2_fc/ctl_top_c.sv`; signature tool `tools/pe2_fc_struct.py`), at 4 x 4, KMAX 4 with the DEFAULT engine parameters of the original harness (NC 2, NCB 1, CARB 0, NBW 1, TW 4). Criteria as for `ref_*`: control closure of the concrete engine identical to the abstraction's, and identical at W = 48 and W = 56; more than 20 state elements; all thirteen outputs; no unnamed free value; no reported problem. No solver, cost 0, run once. Whatever its outcome, it is reported; if it is not established, the closure proposal for the original configuration says that the refinement there rests on CELLCTL and construction only.
