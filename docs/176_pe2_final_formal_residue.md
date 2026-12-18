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

## 8. RESULTS (added after execution; everything above is unchanged)

**Budget: 1,053.8 of 3,600 solver-seconds used; longest check 19.0 s; no timeout. 193 checks recorded (179 solver, 14 structural): 189 ESTABLISHED, 4 canaries found (three solver, one structural negative control), none not established, no error, no audit failure, none incomplete.** Ledger `results/pe2_fr/ledger.jsonl`. No simulation, no synthesis, no RTL change. Two amendments, each recorded and committed before the check it adds: FR-A1 (negative control of ENV), FR-A2 (control refinement at the default parameters). The depth-20 bounded check, the monolithic job-length induction and the whole-engine miters were not run.

### 8.1 Stage 1 assertion correspondence

| check | `d4x4k4` (original harness's configuration, DEFAULT parameters) | `c4x4k4` | `c8x8k128` | `c16x16k128` | `c64x64k128` (candidate) |
|---|---|---|---|---|---|
| ENV: same engine inputs, assumptions, control outputs and state in the original harness and in the top the restated set was proved under; both reset variants | ESTABLISHED (76 state elements) | ESTABLISHED (76) | ESTABLISHED (112) | ESTABLISHED (184) | ESTABLISHED (616) |
| SAMP: sixteen pairs, same kind, same trigger | ESTABLISHED | ESTABLISHED | ESTABLISHED | ESTABLISHED | ESTABLISHED |
| CORR-EQ base (8 cycles) / induction (k = 2), engine outputs cut free | ESTABLISHED / ESTABLISHED (0.8 / 0.2 s) | both (0.9 / 0.2) | both (0.9 / 0.2) | both (1.3 / 0.2) | both (0.7 / 0.2) |
| CORR-FWD base / induction, first-cycle reset | ESTABLISHED / ESTABLISHED (3.2 / 0.6 s) | both (2.8 / 0.6) | both (0.3 / 0.5) | both (0.2 / 0.6) | both (0.6 / 1.4) |
| CORR-FWD base / induction, free reset | ESTABLISHED / ESTABLISHED (4.5 / 0.5 s) | both (5.5 / 0.6) | both (0.6 / 0.7) | both (0.2 / 0.6) | both (0.6 / 1.7) |

Non-vacuity. `eq_cover_d4x4k4`, `eq_cover_c4x4k4`: all 24 covers reached (every one of the sixteen properties enabled and violated in harness and copy at once, by step 2 to 4; each queue-reading property through a written entry, holding and violated, at step 3). `eq_canary_d4x4k4`: found. `fwd_cover_d4x4k4`: the harness's five covers reached with the 36 restated properties assumed, at the same steps as in Stage 1 (5, 6, 6, 6, 7); `fwd_rst_cover_d4x4k4`: all six, the reset hitting a busy engine at step 2. `fwd_canary_d4x4k4`: the harness's own canary found. `envneg_4x4k4` (FR-A1): the deliberately wrong pairing is reported different in both variants (the five B write ports and the grant register `dut.rr`). `refd_4x4k4` (FR-A2): ESTABLISHED: at the default parameters the concrete engine's control closure equals the abstraction's, and is the same at W = 48 and W = 56 (74 state elements, thirteen outputs).

What this establishes, item by item of docs/175 item 2:

| item | result |
|---|---|
| the four remaining assertion conditions (`g_tag0/1`, `g_last0/1`) | equal in harness and copy whenever the queue entry read has been written or the read does not matter (`e_a_*`, CORR-EQ, any engine behaviour); and the entry read HAS been written whenever the restated set holds (`i_occ`, CORR-FWD). The harness's four hold in every reachable state |
| all assertion guards | each of the sixteen enables is EQUAL in harness and copy in every cycle after the first (`e_en_*`): neither stronger nor weaker, under the harness's own reset assumption |
| reset and initialization | ghost registers equal from the first reset on and through any later reset; `live` equals `pd_live`; `g_reset`'s two formulations of "first cycle out of reset" are the same enable; the queues, which have no reset and different arbitrary initial contents, agree on every entry ever written, in every cycle |
| temporal sampling | all 32 cells are assertion checks triggered by the rising edge of the same clock input (SAMP); the `$past` terms are covered by the k = 2 induction |
| original against restated assumptions | the three assumption cells have identical condition, enable, trigger and kind; the engine instance has identical inputs, control outputs and state (ENV), in both reset variants; negative control passed |
| non-vacuity, no unintended strengthening | covers and canaries above; enables equal (no strengthening, no weakening); the harness's own covers are reachable under the assumed restated set |

**Correspondence: ESTABLISHED at all five configurations by the criteria of section 6.** Stated exactly: in the model of the original harness with the control abstraction in place of cell and converter, under the harness's assumptions (job shapes at acceptance, IO-K among them; registered `out_ready`; write ports tied off), the ORIGINAL sixteen assertions hold in every reachable state, with first-cycle reset and with reset free afterwards, at 4 x 4 / KMAX 4 with the default parameters and at 4 x 4, 8 x 8, 16 x 16 and 64 x 64 / KMAX 128 with the candidate parameters. The step it composes: restated set established on model T (`s1inv_*`; `s1c_*`), T's engine and environment are the harness's (ENV), the original sixteen follow from the restated set in the combined model (CORR-FWD). The composition of these three is an argument of three machine-checked parts, not one solver run.

### 8.2 Reconciliation with the original Stage 1 acceptance requirements (docs/132 section 4) and PROPOSAL

| original requirement (4 x 4, KMAX 4, default parameters, real cell and converter) | original record (unchanged) | covered now by |
|---|---|---|
| `f1_bmc`: no assertion fails in 20 cycles from reset | TIMEOUT (3,600 s); `cf1_bmc_d12` ESTABLISHED to 12 | the sixteen hold at EVERY depth: `s1inv_base_a1`, `s1inv_ind_a1` (docs/163) + `env_d4x4k4`, `samp_d4x4k4`, `eq_*_d4x4k4`, `fwd_base_d4x4k4`, `fwd_ind_d4x4k4` (here) + refinement (below). Not by a 20-cycle bounded run: none was made (docs/170 item 1) |
| `f4_reset_bmc`: none fails in 16 cycles with free reset | TIMEOUT; `cf2_reset_bmc_d10` ESTABLISHED to 10; `s1abs_rst_bmc_d16` ESTABLISHED on the abstraction (docs/163) | `s1inv_ind_rst_a1` + `fwd_base_rst_d4x4k4`, `fwd_ind_rst_d4x4k4` + the same |
| `f2_cover`, `f5_reset_cover`: every cover reached | ESTABLISHED (Stage 1, concrete engine) | already met; reached again with the restated set assumed |
| `f3_canary` | CANARY FOUND (Stage 1) | already met; found again |
| `f6_induction` (reported either way; "what a later proof must add") | TIMEOUT | the k = 2 induction with twenty added invariants over the engine's state (docs/163), transferred to the original assertions here |
| HF-1 "f1 and f4 hold to their depths", HF-2 | HF-1 not met by the original checks; HF-2 met | HF-1's statement is implied for every depth by the above; the original records remain TIMEOUT |
| the model: REAL `mx_cell` and `win2f32` | - | the proofs are on the control abstraction. To the concrete engine: `refd_4x4k4` (FR-A2: control closure of the concrete engine = the abstraction's, default parameters), `cellctl_*` (docs/163: the abstraction's valid / first registers are the cell's), `inst3_4x4k4` and ENV (the instrumentation does not interfere). The sixteen assertions read only control and status outputs and the harness's own ghost |

**PROPOSAL (the owner decides): close the original Stage 1 formal obligation (S1-F), with the wording: "the sixteen Stage 1 interface assertions hold in all reachable states of `mx_stream` in isolation at 4 x 4, KMAX 4, default parameters, and at the candidate parameters at 4 x 4, 8 x 8, 16 x 16 and 64 x 64 / KMAX 128, under the Stage 1 environment assumptions; established compositionally (induction on a control abstraction, structural refinement, assertion correspondence), not by the preregistered bounded checks, whose TIMEOUT records stand".** What the closure would NOT say: nothing about numerics; nothing beyond the isolated engine (no feeder, L1, command stage); the legal-shape assumption is IO-K and stays open; at the candidate parameters the refinement is `ref_*` (docs/171). What an independent reader should check before accepting: the composition steps written in 8.1 and 2.1 are arguments joining machine-checked parts; the observer and the tool that inserts it are new code of this activity (unit-tested text editing; canaries and covers on the result).

### 8.3 The 64 x 64 job-length invariant (candidate parameters, free reset)

| check | 4 x 4, KMAX 4 (method validation) | **64 x 64, KMAX 128** |
|---|---|---|
| `jd_part`: the groups partition the full model's assertions as expected; no property reads two rows | ESTABLISHED: 60 = 12 + 4 x 12 | **ESTABLISHED: 12,420 = 132 + 64 x 192** |
| G0 base / induction | ESTABLISHED / ESTABLISHED (0.4 / 0.1 s) | **ESTABLISHED / ESTABLISHED (0.6 / 2.8 s)** |
| rows, base (each) | 4 of 4 ESTABLISHED (0.2 to 0.3 s) | **64 of 64 ESTABLISHED (0.9 to 1.0 s each; 63.3 s)** |
| rows, induction k = 2 (each) | 4 of 4 ESTABLISHED (0.1 s) | **64 of 64 ESTABLISHED (11.4 to 19.0 s each; 948.8 s)** |
| covers, canary (G0 assumed) | both covers reached; canary found | not run at this size (as preregistered) |

**The job-length invariant is ESTABLISHED at 64 x 64, KMAX 128, at the candidate parameters (NC 2, NCB 1, CARB 1, NBW 2, TW 8), by induction (AM-1) with the reset free after the first cycle (which includes the first-cycle-only reset), on the control abstraction, under the environment assumptions (IO-K: assumed, OPEN).** All 12,420 assertions of the accepted property set are covered, each in exactly one group; no premise is missing; nothing was assumed at an abstraction boundary: G0 is proved on the same model and is the only thing the row models assume. The relations of docs/175 item 4: global term generation and row distribution, with stalls, launches, mode flush and reset, are G0; column distribution and each cell's term acceptance are the 64 row groups on the full model's own wiring. To the concrete engine at W = 48 and W = 56: `ref_64x64k128`, `idnc_64x64k128`, `cellctl_*` (docs/171, docs/163), as for the reduced sizes.

The monolithic record `jlc_ind_64x64k128` remains TIMEOUT. This is a different proof of the same statement, with a stronger reset environment.

### 8.4 What this does to the composed W = 48 / W = 56 argument (docs/171 7.6), without changing any disposition

Premise P2 (each cell accepts at most KMAX terms per job) now has machine-checked evidence at 64 x 64 at the candidate parameters, conditional on IO-K. With P1, P3, P4, P5 of docs/171 every premise of the composition is machine-checked at 64 x 64 as it is at 4 x 4 and 16 x 16. **Recorded disposition (owner, docs/175 item 3): CONDITIONAL COMPOSITIONAL EQUIVALENCE ESTABLISHED AT 4x4 AND 16x16 UNDER STATED ASSUMPTIONS; whole-engine equivalence at 64x64 remains NOT ESTABLISHED.** Whether the 64 x 64 premise list now supports extending the conditional disposition to 64 x 64 is the owner's decision; it is not claimed here. Restrictions that stay: IO-K open; the cell proofs' arithmetic scope; the converter proof is differential on the 48-bit domain (not the full W = 56 converter domain); nothing concerns Architecture B's persistent product accumulation, other configurations, or W = 64.

2,546.2 solver-seconds of this budget are unused and are not carried anywhere.

> **Dated pointer, 2026-12-17 (appended; nothing above is changed).** Erratum E-TW, docs/182 section 1: wherever this document says "candidate parameters" for the checks with NC 2, NCB 1, CARB 1, NBW 2, TW 8, read "the candidate configuration's engine parameters except the tag width": the candidate configuration has TW = 10 (`spec/pe1_5/candidate_configuration.yaml`), and TW = 8 is the default of `mx_stream`. Found by the independent static review (docs/181 section 3, F-1). No check was rerun.
