# 238. PE-2 Stage 3 final completion: recorded dispositions and the author's static reviews

> Status: **DISPOSITIONS RECORDED (owner, docs/237) AND STATIC REVIEWS BY THE AUTHOR**, written before the final-completion checks are preregistered (docs/239). Nothing was elaborated, simulated, synthesized or solved to write this document. The non-author review is separate (docs/240). Where a review finds that existing evidence is not sufficient, the missing check is named and goes into docs/239; nothing is claimed here in its place.

## 1. Recorded dispositions

| item | disposition (owner, docs/237) |
|---|---|
| Stage 3 | **STAGE 3 IMPLEMENTATION AND FUNCTIONAL SIMULATION ACCEPTED WITHIN DEMONSTRATED SCOPE — TARGETED FORMAL CHECKS COMPLETE; FINAL PROOF-SCOPE AND CONTRACT CLOSURE PENDING.** Not unconditional acceptance. Stage 4 not started |
| targeted campaign (docs/235) | accepted within its demonstrated scope: 21 of 21 as expected (18 established, 3 negative controls), 279.2 solver-seconds, no failure, timeout, infrastructure failure, retry or amendment. Stage 3's failures and timeouts preserved. All earlier unused budgets expired |
| **failed launch (Q-FL of docs/233)** | **APPROVED: post-acceptance fault.** Drop the job before arithmetic; configuration to EMPTY; marks cleared; no successful output or completion; no accumulator side effect; a new legal committed configuration is required before the next reference-enabled execution. The RTL is not changed to return to COMMITTED. Distinct from a pre-acceptance refusal and from a refused write, which preserve existing valid state (atomic refusal preserved). The versioned amendment of the numerical contract is the architecture owner's |
| A-8 | all 64 row obligations at 64 x 64 accepted; explanation of the three checks accepted; concrete-engine closure requires the applicability review of section 3 |
| reformulated 64 x 64 proofs | accepted within their formal-model scope; monolithic timeouts preserved; `CANDIDATE-REDUCED(W)` labels preserved; W 56 models are not relabelled `CANDIDATE` |
| interface assertions | tied-off transfer and reference-enabled non-abort assertions accepted within their scope |
| source location | `pe2/stage3/rtl/mx_stream_r.v` accepted; relocation record and original manifests preserved; three smoke executions authorized |
| fail-fast policy | accepted with its 13 mock-process self-tests within their scope; required for all new execution |
| **toy rehearsal (docs/231 section 5)** | **AUTHORIZATION DEVIATION, recorded:** the infrastructure authorization of docs/230 section 3 covered pure Python and mock-process self-tests; I additionally ran Yosys and z3 on a toy design. It does not invalidate the project proof results and stays disclosed. **No toy elaboration and no toy solver run was made in this round** |
| runner defect of the relocation edit | recorded: docs/232 section 2; docs/235 section 5 item 1 |

## 2. Failed launch: implementation correspondence, and what the interface reports

| approved outcome | where in `pe2/stage3/rtl/mx_stream_r.v` | evidence so far | still to be established (docs/239 group FL) |
|---|---|---|---|
| drop the failed job before arithmetic | line 242 (`pv` cleared); the head feeder and the slot are written only under `launch_ok` (lines 248 to 255) | five directed simulation cases; `q8_bad` (F-5) | no head activity started, no slot allocated, slot registers untouched: `fl_drop`, `fl_slot`, `fl_slotreg`, `fl_head` |
| configuration to EMPTY | lines 478, 479 | the same five cases (the bench reads the state) | **`fl_empty`: no formal property asserted it until now** |
| marks cleared | line 479 | none formal | `fl_marks` |
| no successful output or completion | no slot: rows and `done` exist only for a valid slot (lines 238, 379 to 386) | F-5 `q8_valid`, `q8_slot*`, `q8_done` | `fl_slot` with the base cases of F-5 (allocation A) |
| no accumulator side effect | the array is fed only from the head feeder and the row chain | simulation monitors | `fl_head`; `fl_scale` (no scale captured) |
| a new committed configuration before the next reference-enabled start | line 182, 183 (`cfg_ok`: COMMITTED required) | Q-6 | `fl_need`, with `fl_empty` |

### Does the isolated interface distinguish fault from successful completion?

| question | finding (by reading the port list and lines 211, 238, 475) |
|---|---|
| is a failed launch distinguishable from a completion? | **yes, in kind:** `lc_fail[p]` (failure) and `done[p]` (completion) are separate one-cycle pulses per partition; the failed job never produces `done`, a row or a slack report |
| can `done` and `lc_fail` both pulse in one cycle for one partition? (`lc_fail` can likewise coincide with `abt_done`, the "gone" indication of an aborted earlier job) | **yes.** An EARLIER job of the partition (it can only be one without references) may have its last row accepted in the cycle the staged job fails; then `done[p]` and `lc_fail[p]` are both 1 in the next cycle. They refer to different jobs |
| does the failure name the job? | **no.** `lc_fail` carries no tag. It can only be the one staged job of the partition, which the user of the engine must remember; rows carry `out_tag`, `done` and `lc_fail` do not |
| is the failure held? | **no.** One cycle, no sticky status, no acknowledge. A user that does not sample every cycle misses it; afterwards only `cfg_state` = EMPTY and `busy` remain as indirect signs |
| does it say what failed? | **no.** Neither the axis nor the index of the failing reference, nor the two values |
| is a refused start (pre-acceptance) distinguishable from a failed launch (post-acceptance)? | yes: `st_refused[p]` is combinational in the cycle of the start; `lc_fail[p]` is registered, later |
| a product-error state as in E3-20 / E3-34 ("the product error is raised") | **not implemented as a state.** The isolated engine has pulses only; product-level error state belongs to command sequencing, which Stage 3 does not implement |

**Limitation, recorded exactly: complete fault reporting is NOT implemented at the isolated interface.** What is implemented and (after group FL) proved: a one-cycle, per-partition, untagged, unlatched failure pulse that is never accompanied by a result of the failed job. Not implemented: job identification on the pulse, a held or acknowledged fault status, the failing index or axis, a product-error state. These are integration obligations; no RTL is changed.

## 3. A-8: review of the complete composition, from legal shape to the converter input

| # | link | statement | evidence | sufficient? |
|---|---|---|---|---|
| 1 | legal shape | at an accepted start 1 <= k <= KMAX | **ASSUMED (NA-K). IO-K OPEN.** The engine compares nothing with KMAX | an assumption, stated |
| 2 | controller | staged job and head feeder keep k <= KMAX and the element index below k | G0 (`jl_p*`, `jl_h*`), proved alone on the abstraction, references and aborts free | yes on the abstraction |
| 3 | row chain | every row sees element indices below KMAX, and a job's elements contiguously | G0 (`jl_kb`, `jl_chain`) | yes on the abstraction |
| 4 | cells | at every cell a non-first term is accepted only while its count since `first` is below KMAX | 64 row groups relative to G0 (Stage 3 and docs/235); partition check | yes on the abstraction |
| 5 | **abstraction to engine: control** | controller, row chain, enables, drain and every refinement register are the SAME function of inputs and state in the engine with real cells and converters as in the abstraction | for `mx_stream`: recorded (`ref10_*`). **For ENG-R: NOT YET.** The argument "by construction" of docs/234 section 1.4 (iii) is sound but unchecked | **no: check `c_ref_*` (docs/239, structural)** |
| 6 | abstraction to engine: valid and first of the cells | the real cell's valid and first registers equal the abstraction's for any inputs, W 48 and W 56 | `cellctl_*` (docs/163), on `mx_cell` alone: the cell is unchanged and instantiated by ENG-R with the same ports | yes for one cell; **that cell (i, j) receives the valid and first of cell (i, j - 1), and that a cell's enable depends on no cell output, is read from the text only: check `c_xc_*`** |
| 7 | instrumentation | the job-length counters and assertions do not alter the engine | by reading (declarations and assertions only); recorded for `mx_stream` (`inst3_*`) | **check `c_inst_jl_*`** |
| 8 | count correspondence | `jl_terms` at a cell is `a_terms` of the cell bound: the same count on the cell's own enable, valid and first | by the two texts (`mx_stream_inst.vh` line 16, 18; `cell_bound.sv`) | yes |
| 9 | cell arithmetic | for the real cell, any operand bundles: magnitude at most n x 255^2 x 2^24; with n <= 128 inside the sign-extended 48-bit domain | `f6_cell_*`, reset free: base and step at W 56; **at W 48 the step only (no base case was run at W 48)** | yes at W 56, the stage's width |
| 10 | **accumulator to converter** | the accumulator input of converter j is, bit for bit, an accumulator of column j (or the constant zero when no row is selected); nothing else reaches it | for `mx_stream`: recorded (`xc210_*`). **For ENG-R: read from the text only** (line 400) | **no: check `c_xc_*`** |
| 11 | conclusion | every converter input of ENG-R is in the sign-extended 48-bit domain for a legal job | 1 to 10 | after `c_ref_*`, `c_xc_*`, `c_inst_jl_*` |

| aspect asked for (docs/237 section 3) | review |
|---|---|
| controller and row correspondence | links 2, 3, 5: G0 is about controller and chain registers, which are in the control closure that `c_ref_*` compares |
| signal, guard and transition correspondence | `c_ref_*` compares the full expression graph (every register's next-state function and reset, every root) by signature, not by name lists |
| reset, stall, abort, fault | reset free; `stall`, `abort`, `uref`, configuration inputs free in the job-length models (docs/234 section 1.5). A failed launch feeds nothing (group FL adds the proof). An abort does not stop elements in the array: covered because `abort` is free |
| cell-bound assumptions | `a_terms` only (link 8); `a_reset` |
| non-circular composition | G0 without rows; rows relative to G0, none relative to another row; cell bound independent of the engine; the structural checks assume nothing |
| over-approximation | the abstraction frees cell data and converter outputs: more behaviours, never fewer. After `c_ref_*` the control is not merely contained but identical |
| not generalized | full-range W 56 conversion; persistent multi-K accumulation; product-level overflow. **IO-K stays OPEN** |

Machine-checked correspondence is judged necessary for links 5, 7 and 10 and for the chain part of 6. It is STRUCTURAL (Yosys elaboration and signature comparison, the recorded recipes `b_ref` and `b_xc2` of `tools/pe2_cc.py` applied to ENG-R): **no solver-second of allocation C is planned.**

## 4. Reformulated reference and launch proofs: review

| aspect (docs/237 section 4) | review | finding |
|---|---|---|
| lifecycle premises established independently | group L's model has the three environment assumptions and no other (audited count 28 / 3 / 6); it does not include the symbolic constants. IX is started only after both L checks | holds |
| symbolic index covers every legal entry | assumed only `s3c_ir < R`, `s3c_ic < C`: every row 0 .. R - 1 and column 0 .. C - 1 of BOTH partitions (the generate loop is over the partition). For partition 1 only rows below R / 2 are legal; the properties are also proved for the others, where they hold trivially (never written) | holds; wider than needed |
| boundary indices | index 0 and R - 1 / C - 1 are values of the constant like any other. Q-2 at the boundary m = R (all rows) and m = 1: `s3c_ir < cm` with `cm` one bit wider than the index, no wrap. The covers use the LAST row / column of a configuration | holds. **Not separately exercised:** a cover at the largest index R - 1 = 63 (the covers reach the last index of a small configuration) |
| the two free-input substitutions | `conflict`: every use is as a stall term of `enp`; freeing it adds stalls and removes none that `stall` (a free input) could not produce. `chk_ok`: every use is in `launch_ok` / `launch_bad`; freeing it lets any launch pass or fail. Both replace a net by an unconstrained value: a superset of behaviours. Each cut is confirmed in the model by the tool's own report | sound |
| circularity | L alone; IX assumes L; LG assumes neither; no property assumed is asserted in a model that depends on the assuming one | none |
| correspondence to the actual engine | the models are elaborations of the engine file with the abstraction of cells and converters; the control of that abstraction equals the engine's once `c_ref_*` is established | **depends on `c_ref_*`** |
| provenance | `CANDIDATE-REDUCED(W)` everywhere at 64 x 64; W 56 declared | preserved |

## 5. The four missing base cases

| obligation | recorded step | existing base case | exact correspondence? | disposition |
|---|---|---|---|---|
| launch gate, 16 x 16 | `f3_ind_16x16k128` | `f3_base_4x4k4` | **no:** another configuration (R, C, KMAX and the widths), hence another model | **execute `f3_base_16x16k128`** on the model of the step |
| reference configuration, 16 x 16 | `f4_ind_16x16k128` | `f4_base_4x4k4__r2` | no, as above | **execute `f4_base_16x16k128`** |
| stopped job, 16 x 16 | `f5_ind_16x16k128` | `f5_base_4x4k4` | no | **execute `f5_base_16x16k128`** |
| stopped job, 64 x 64 | `f5_ind_64x64k128` | `f5_base_4x4k4` | no | **execute `f5_base_64x64k128`** |

No existing base case is reused. Each base case is run on the model built by the SAME builder, sources, defines and parameters as its recorded step (first-cycle reset `a_reset: rst_n == !init`, as the steps); whether the rebuilt model file is byte-identical to the step's recorded model hash is recorded per check, not presumed. The inductive steps are not repeated. Until the base case is established the 16 x 16 results and F-5 at 64 x 64 are **steps only, not complete inductive proofs.**

## 6. Abort: reconciliation with the original acceptance matrix (docs/226 section 6; docs/227)

| original criterion | does it require abort behaviour? | how it was preregistered | status |
|---|---|---|---|
| A-4 reference configuration | **yes:** docs/226 section 3.2 ABORT row (E3-31); directed cases IR-13 | S-D `ir13_abort_idle`, `_in_use`, `_other_partition` (simulation); Q-5 "the cycle after an abort is EMPTY" (formal) | simulation: 4 runs pass. Q-5: proved (4 x 4, 16 x 16 step, 64 x 64 in group L, aborts free) |
| A-6 no row for a stopped job | A-6's own text names the refused start and the failed launch check only; for an aborted job the requirement comes from section 3.2 (through A-4) and from Q-8 | Q-8: no row is offered for a squashed slot; no completion for a squashed slot (F-5) | F-5 proved with aborts free; base cases at 16 x 16 and 64 x 64 missing (section 5) |
| A-8 | aborts free in every model | - | covered |
| A-9 interface assertions (supporting) | **no:** docs/226 A-9 and docs/227 section 4 state "abort excluded by assumption" | `a_noabort` | as preregistered. **The exclusion is not a deviation** |

**Gap found by this reconciliation:** Q-8 is conditional on a slot BEING squashed. No formal property says that an abort squashes every job of the partition in flight, drops the staged job, or that a squashed job stays squashed until it has gone. The chain "abort -> no further row, no completion" is therefore closed by the directed simulation cases only. Because A-4 (through section 3.2) and the preregistered Q-8 require the behaviour, a small group AB is preregistered (docs/239, allocation D): five properties per partition and the "gone" indication. The Stage 1 interface campaign is not reopened, and the sixteen assertions are NOT re-proved with aborts: **no claim of complete reference-enabled lifecycle correctness follows from assertions that exclude aborts.**

## 7. Scale snapshot: the approved interpretation and the datapath (for group SS of docs/239)

| | in `pe2/stage3/rtl/mx_stream_r.v` |
|---|---|
| approved interpretation (docs/226 section 3.3; E3-33 to E3-45) | the conversion scale of a reference-using job is `ea + eb - 268 - S` formed from the REFERENCES of the row and of the column, not from the block maxima |
| capture | at `launch_ok` of a reference-using job, into the allocated slot: row scale of every physical row from the row references (partition 1: physical row R / 2 + i from reference i), column scale from the column references (lines 265 to 271) |
| protection | the slot's scales are written only by a launch into that slot, which needs the slot free; the stored references cannot change while the configuration is IN USE (Q-3, Q-6) |
| stall, backpressure | neither writes a scale |
| readout | the converter of column j receives `ebase = ea_sel + eb_sel - 268 - S`, `ea_sel` the row scale of the draining slot at the physical row being drained, `eb_sel` its column scale at j (lines 396 to 403) |
| retirement | the job ends at its last row; the configuration becomes EMPTY (E3-29); the next job's launch captures anew |
| what the property must say | while a reference-using job is live and not aborted: its slot's row and column scales EQUAL the stored references of its partition for every row below m and column below n, and its (m, n) is the committed pair; and whenever one of its rows is offered, the scale at the converter of each of its columns is reference(row) + reference(column) - 268 - S |
| what it will not say | that the references are the right ones for the operands (NA-A); anything about the alignment inside the cells (the cells are abstracted; conformance of the arithmetic is A-5, by simulation); the second converter bank (NCB = 2 is not the candidate) |
