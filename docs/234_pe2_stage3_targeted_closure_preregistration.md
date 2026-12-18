# 234. PE-2 Stage 3 targeted closure: PREREGISTRATION

> Status: **PREREGISTRATION, committed before any targeted check is built or executed** (owner, docs/230 sections 4 to 7). The plan as data: `results/pe2_s3c/plan.json`, written by `python3 tools/pe2_s3c.py plan` (which builds and runs nothing); the runner refuses to start unless that file, this document and the harness are committed unchanged. At the time of this commit: no model of the closure has been built; no solver has been started; nothing of the project has been elaborated since `cb2eeb2`. **Formal only: zero simulation, zero synthesis, zero functional RTL change.** Solver budget 2,700 s in three separate, non-transferable allocations. Every check runs once; there is no retry.

## 0. Allocations, order, rules

| allocation | obligation | total | per check | checks planned | sum of limits |
|---|---|---|---|---|---|
| **A8** | accumulator-domain invariant A-8: the three remaining row checks | 300 s | 100 s | 3 | 300 s |
| **RC** | reference configuration (F-4) and launch gate (F-3) at 64 x 64, reformulated | 1,800 s | 300 s | 11 | 1,740 s |
| **IF** | interface assertions on ENG-R (A-9, supporting) | 600 s | 300 s | 7 | 600 s |

| rule | |
|---|---|
| order | A8, then RC, then IF: essential obligations before the supporting one. Inside RC: proofs before the non-vacuity checks |
| policy | `tools/pe2_exec.py` (docs/231): preflight; an infrastructure failure or a vacuous check stops the batch; a failed or timed-out check stops its allocation and everything that needs it; every started check is counted; an attempt without a result costs its full limit |
| a check starts only if | its allocation's used seconds plus its limit do not exceed the allocation's total |
| preflight builds | every model of a batch is built, audited (property counts from the text, assumption provenance, cut points made) and read back (engine parameters against the candidate) BEFORE the first solver process. A build is not a solver job. A refused preflight is recorded with its findings. **If a build fails: the defect is recorded as an amendment of this document and committed before a corrected build; this is a manual step, at most as often as there are distinct defects, and no solver check is ever started twice** |
| a result | a check that returned any solver verdict (established, failed, timeout) is final. A timeout is never run again |
| no expansion | no check is added to enlarge coverage. No allocation is moved. Unused seconds expire |
| amendments | section 7, each committed before what it changes |

## 1. A8: the accumulator-domain invariant

### 1.1 Why three checks remain for two rows

A row's job-length result at 64 x 64 is TWO checks: a base case (`f2_jd_row<i>_base`, bounded 3) and an inductive step (`f2_jd_row<i>_ind`, k = 2). In Stage 3 the checks ran in row order until obligation F-2 reached its planned 2,400 s: rows 0 to 61 have both, **row 62 has its base case only** (ESTABLISHED, 3.7 s), row 63 has neither. Remaining: `f2_jd_row62_ind_64x64k128`, `f2_jd_row63_base_64x64k128`, `f2_jd_row63_ind_64x64k128`. These names were never started.

### 1.2 Controller-to-row coverage (the decomposition, recorded in Stage 3; `tools/pe2_fr.py`, unchanged)

The full job-length model of ENG-R at 64 x 64 (instrumented copy, control abstraction, references and aborts free, reset free after the first cycle) has 3RC + 2R + 4 = **12,420** assertions. They are partitioned by what each one reads:

| group | assertions | what they say | count |
|---|---|---|---|
| **G0** (controller and chains; reads no cell counter) | `jl_h0`, `jl_h1`, `jl_p0`, `jl_p1`, `jl_m1` | head feeder and staged job: element index below the job length, job length at most KMAX, partition 1 active only in SPLIT | 5 |
| | `jl_kb`, one per row | an element presented to the row has index below KMAX | 64 |
| | `jl_chain`, rows 1 to 63 | a non-first element at row i - 1 has its predecessor, of the same job, at row i (the row chain carries a job contiguously) | 63 |
| **row i**, i = 0 .. 63 (reads counters of row i only) | `jl_terms`, one per cell | **the property:** a non-first term is accepted by cell (i, j) only while its count of terms since `first` is below KMAX | 64 |
| | `jl_n`, one per cell | the count is at most KMAX | 64 |
| | `jl_g0` | at column 0 the count equals the element index presented to the row | 1 |
| | `jl_col`, columns 0 .. 62 | the count of a cell equals its right neighbour's, corrected by the element in the register between them | 63 |

G0: 132. Each row: 192. 132 + 64 x 192 = 12,420. The structural partition check `f2_jd_part_64x64k128` (every assertion in exactly one group, the expected kinds and numbers in each, the three environment assumptions and nothing else) is **ESTABLISHED** (Stage 3).

| already established (Stage 3, preserved, NOT repeated) | |
|---|---|
| `f2_jd_g0_base`, `f2_jd_g0_ind` | G0 is inductive ON ITS OWN: its model has the three environment assumptions and no other (3.3 s, 18.8 s) |
| rows 0 to 61: base and step; row 62: base | each in a model that keeps row i's 192 assertions, converts G0's 132 to assumptions, and removes everything else (125 checks, 2,305.0 s) |
| `f2_jl_*_4x4k4` | the whole set, undivided, at 4 x 4: base, step, step with free reset, cover, canary |
| `f6_cell_*` | the cell bound (1.4) |

### 1.3 Why the composition is sound

1. **G0 is an invariant of the model** (base and step, no assumption but the environment). So G0's 132 properties hold in every reachable state.
2. **Row i, relative to G0.** The row check proves: the row's properties hold initially; and if they hold in a state in which G0 holds, they hold in the next state in which G0 holds. Because G0 holds in every reachable state (1), row i's properties hold in every reachable state. Assuming G0 in the row's model removes no reachable behaviour.
3. **No circularity.** G0 is proved without any row property. No row check assumes another row's properties: a row's counters are tied to the row chain (`jl_g0`: the count at column 0 equals the element index, which G0 bounds), not to the row above or below.
4. **Completeness.** By the partition check every assertion of the full model is in G0 or in exactly one row. When the three remaining checks are established, all 12,420 are proved, hence `jl_terms` at every one of the 4,096 cells.

There is no dependency that requires an established check to be repeated: the three checks use the recorded model base (built from the same bytes of ENG-R) and G0's result.

### 1.4 From job length to the accumulator domain

| step | statement | evidence |
|---|---|---|
| (i) cell bound | for the REAL `mx_cell`, any operand bundles (hence any deficits a reference can produce), reset free: magnitude of the accumulator at most n x 255^2 x 2^24, n = terms since `first`, PROVIDED a non-first term is accepted only while n < 128 (`a_terms`) | `f6_cell_base_w56`, `_ind_w56`, `_ind_w48`, cover, canary: ESTABLISHED (Stage 3) |
| (ii) job length | `jl_terms` at cell (i, j) of ENG-R IS `a_terms` for that cell instance: the same count (reset to 0; `first` sets 1; otherwise + 1; on the cell's own enable and valid input), the same condition, KMAX = 128 | 4 x 4: established. 64 x 64: G0 and rows 0 to 61 established; **rows 62, 63: the three checks of this allocation** |
| (iii) abstraction | (ii) is proved on the control abstraction: each cell replaced by a module with the same ports whose valid and first registers are the real cell's (`cellctl_*`, real `mx_cell` at W 48 and W 56, reset free: ESTABLISHED, docs/163) and whose data outputs are free in every cycle; each converter's output free. Every behaviour of the real engine is a behaviour of this model, and the counts read only enables, valid and first. Substituting the components leaves the engine text unchanged | by construction and the recorded cell check. **The engine-level structural refinement recorded for `mx_stream` (`ref10_*`) was not repeated for ENG-R; the argument here does not use it: it needs only that the abstraction contains the real behaviours, not that it equals them** |
| (iv) arithmetic | 128 x 255^2 x 2^24 = 8,323,200 x 2^24 < 2^23 x 2^24 = 2^47 | - |
| conclusion | every accumulator value of ENG-R is in [-2^47, 2^47): the sign-extended 48-bit domain on which the converter evidence stands (L-CV) | (i) to (iv) |

### 1.5 Reset, stall, abort, job transitions, assumptions

| item | how the proofs cover it |
|---|---|
| reset | free after the first cycle in every job-length model and in the cell bound: a reset at any time, also in mid job, is inside the proved behaviours. Counters and chains reset with the engine |
| stall | `stall` is a free input; the row-conflict stall is the engine's own logic, unabstracted in these models. Counts advance only on the cell's enable |
| backpressure | `out_ready` is a free registered input |
| abort | `abort` is a free input of the model (`fc_top_r.sv`). An abort does not stop elements already in the array (aborted work drains internally), so the counts must stay bounded through an abort; the proofs include it |
| job transitions | a new job's elements follow the previous job's down the row chain; `jl_chain` and `jl_g0` are what keep the counts of two consecutive jobs apart (`first` restarts the count). Mode changes, including the flush of the row chain, are free (`mode_req` free; `jl_chain` is conditional at the cut row in SPLIT) |
| references | every configuration action and every reference-using start is free. A launch check that fails launches nothing; one that passes changes alignment only, which the cell bound covers for any deficit |
| **assumption NA-K** (`a_shape0`, `a_shape1`) | **ASSUMED, not discharged: 1 <= k <= KMAX at an accepted start. The engine compares nothing with KMAX. IO-K OPEN.** The whole invariant is conditional on it |
| `a_reset` | reset in the first cycle (harness) |
| operand write ports | tied off; operand data are free through the abstraction |
| scope | **one job at a time per accumulator row: the count restarts at every `first`. Nothing here is about persistent accumulation across jobs, product-level overflow, or converter inputs outside the 48-bit domain** |

### 1.6 Checks and acceptance

| # | check | model | mode | limit | needs |
|---|---|---|---|---|---|
| 1 | `f2_jd_row62_ind_64x64k128` | row 62 (recorded model) | induction, k = 2 | 100 s | recorded: partition, G0 base and step, row 62 base, cell bound |
| 2 | `f2_jd_row63_base_64x64k128` | row 63 | bounded, 3 | 100 s | the same |
| 3 | `f2_jd_row63_ind_64x64k128` | row 63 | induction, k = 2 | 100 s | check 2 |

Expected: each row model has 192 assertions, 135 assumptions (3 environment, 132 converted from G0, listed by the tool), no cover. Preflight confirms the recorded prerequisites in `results/pe2_s3/ledger.jsonl`.

**A-8 is closed, within the single-job sign-extended W 48 converter domain and under NA-K, if and only if the three checks are ESTABLISHED.** If one fails or times out: the result is preserved, the allocation stops, A-8 stays open. No retry.

## 2. RC: reference configuration and launch gate at 64 x 64

### 2.1 What timed out, and what is done instead

`f4_ind_64x64k128` (180 s) and `f3_ind_64x64k128` (600 s) were ONE query each over 1,304 and 1,564 assertions: five properties for each of the 2 x (64 + 64) stored references, each reading the reference memories at a fixed index, together with the lifecycle properties, on a model that also contains the row chain. They are not run again, with any limit. The reformulation:

| element (docs/230 section 5) | here |
|---|---|
| configuration lifecycle; launch authorization | **group L**: the 28 lifecycle properties (14 per partition), proved alone |
| per-index invariants | **group IX**: Q-1 to Q-4 at ONE symbolic row index and ONE symbolic column index per partition |
| completeness aggregation | `q5_empty` in L (EMPTY: no mark at all); Q-2 in IX (COMMITTED or IN USE: index i is marked exactly if i < m, resp. j < n), which the step proves from the engine's own whole-set comparison at COMMIT |
| launch comparison | **group LG**: Q-7 at the symbolic indices, nothing assumed |
| structural decomposition | two cut points (2.3) remove from the proof what the properties do not read |

All models are elaborated at the candidate engine parameters, 64 x 64, KMAX 128. Nothing is extrapolated from a smaller size.

### 2.2 The symbolic index, and why it is all the indices

`s3c_ir` and `s3c_ic` are constants declared in the property file: the solver chooses their values freely, once, the same in every cycle; assumed only `s3c_ir < R`, `s3c_ic < C`. A property proved inductively for the symbolic index is proved for EVERY value the constant can take, because the solver must refute a violation for each choice. For each concrete row i the original per-index property of `formal/pe2_s3/engr_props.vh` is the instance `s3c_ir = i` of the symbolic one (the texts differ only in the index); likewise for columns. So group IX is the 1,280 per-index properties of F-4, and group LG the 256 comparison properties of F-3, stated once. This is an argument about one fixed model at 64 x 64, not a parameter-independent proof.

### 2.3 Cut points (over-approximation)

| abstraction | nets of the flattened engine replaced by free inputs (any value in every cycle) | used in | effect |
|---|---|---|---|
| AB-1 | `conflict` (2 bits: the row-conflict stall of each partition) | LG | the row chain, the ownership bits and the cell array leave the cone of the properties |
| AB-2 | `conflict`; `chk_ok` (2 bits: the result of the launch comparison) | L, IX, the 64 x 64 interface model | also the comparators against the block maxima |

Soundness: a cut net can take any value, including the value its logic would have produced. Every run of the candidate engine is therefore a run of the cut model, and an invariant of the cut model is an invariant of the engine. Nothing is assumed about a cut net. A cut can only make a proof FAIL that would hold on the engine, never the reverse. Connectivity evidence, per model, checked in preflight and recorded: the model is produced by ONE Yosys script from the candidate elaboration (the same sources and parameters as the Stage 3 models), in which each named net exists exactly once and is reported cut by the tool; no other net is cut; the engine parameters are read back from that elaboration before the cut.

`chk_ok` is NOT cut in group LG: there the comparison is what is being checked.

### 2.4 Groups, assumptions, and why nothing is circular

| group | asserted | assumed | proved by |
|---|---|---|---|
| **L** | 28: `q2_shape`, `q5_empty`, `q6_inuse`, `q6_one`, `q6_shape`, `q6_plain`, `q6_split`, `q3_state`, `q4_state`, `q4_cm`, `q5_abort`, `q5_reset` (F-4) and `q7_gate`, `q7_fail` (F-3), per partition. Text of the Stage 3 properties, in `formal/pe2_s3c/life_list.vh` | the environment only (`a_reset`, `a_shape0`, `a_shape1`) | `rc_life_base`, `rc_life_ind` |
| **IX** | 20: Q-1, Q-2, Q-3, Q-4 (value), Q-4 (mark), for the symbolic row and the symbolic column, per partition | the environment; the two index ranges; **group L's 28 properties (the same text, included as assumptions)** | `rc_ix_base`, `rc_ix_ind`; started only if both L checks are established |
| **LG** | 4: Q-7 for the symbolic row and the symbolic column, per partition | the environment; the two index ranges. **Not group L, not IX, nothing about the comparison** | `lg_ix_base`, `lg_ix_ind` |

L is proved first and alone, so it holds in every reachable state; assuming it in IX removes no reachable behaviour (the argument of 1.3). IX is not used to prove L. LG assumes neither. **The launch property is nowhere assumed:** `q7_gate` (a reference-using job is launched only with the partition IN USE) is asserted in L, where `chk_ok` is a free input, so the proof cannot lean on the comparison; Q-7 (launched only when every compared reference is at least its block maximum) is asserted in LG with the engine's comparison logic intact and with no hypothesis. Q-7 is a statement about one cycle (the launch decision and the comparison are combinational functions of the state): it must hold from ANY state, which the inductive step checks.

### 2.5 Correspondence with the preregistered properties (docs/227 section 5)

| docs/227 | closure |
|---|---|
| Q-1 | IX |
| Q-2 | IX (written set = 0 .. m - 1, 0 .. n - 1) and L `q2_shape` (the ranges of m, n) |
| Q-3 | IX (values) and L `q3_state` (committed shape); marks: Q-4 |
| Q-4 | IX (value changes only by an accepted write of that index; mark only by a cause of the partition) and L `q4_state`, `q4_cm` |
| Q-5 | L `q5_empty`, `q5_reset`, `q5_abort` |
| Q-6 | L `q6_*` |
| Q-7 | LG (comparison), L `q7_gate` (authorization), L `q7_fail` (indication) |

**Stated limitation of the recorded F-3, found while writing this:** docs/227 section 4 describes F-3 as also proving that "its slot's scale snapshot equals the references". No such property exists in `formal/pe2_s3/engr_props.vh` and none was run; docs/228 does not claim it. It is NOT added here (no expansion): that the output scale of a reference-using job is formed from the references rests on the simulation conformance (A-5: 1,295 jobs bit-identical to the model), not on a proof.

### 2.6 Checks, order, acceptance

| # | check | model (cuts) | mode | limit | expectation | needs |
|---|---|---|---|---|---|---|
| 1 | `rc_life_base_64x64k128` | L (AB-2) | bounded, 4 | 120 s | established | - |
| 2 | `rc_life_ind_64x64k128` | L | induction, k = 2 | 300 s | established | 1 |
| 3 | `rc_ix_base_64x64k128` | IX (AB-2) | bounded, 4 | 120 s | established | 1, 2 |
| 4 | `rc_ix_ind_64x64k128` | IX | induction, k = 2 | 300 s | established | 3 |
| 5 | `lg_ix_base_64x64k128` | LG (AB-1) | bounded, 4 | 120 s | established | - |
| 6 | `lg_ix_ind_64x64k128` | LG | induction, k = 2 | 300 s | established | 5 |
| 7 | `rc_life_cover_64x64k128` | L | cover, 16 | 120 s | six covers reached: per partition a live reference-using job, a launch, a failed launch check | - |
| 8 | `rc_ix_cover_64x64k128` | IX | cover, 16 | 100 s | four covers: per partition a live job whose configuration has the symbolic row / column as its last | - |
| 9 | `rc_ix_canary_64x64k128` | IX + false assertion | bounded, 8 | 60 s | **negative control: must FAIL** ("no row reference is ever written and committed") | - |
| 10 | `lg_ix_cover_64x64k128` | LG | cover, 14 | 100 s | four covers: per partition a launch with the symbolic row / column as the job's last | - |
| 11 | `lg_ix_canary_64x64k128` | LG + false assertion | bounded, 10 | 100 s | **negative control: must FAIL** ("a launched job's reference is strictly above its block maximum": equality passes the check) | - |

Every model: reset free after the first cycle; every configuration action, reference-using start and abort free. Expected property counts (asserted / assumed / covers): L 28 / 3 / 6; IX 20 / 33 / 4 (canary 21); LG 4 / 5 / 4 (canary 5).

| acceptance | |
|---|---|
| **F-4 at 64 x 64** (A-4, formal part) | checks 1 to 4 ESTABLISHED |
| **F-3 at 64 x 64** (A-7, the proved part: gate and comparison) | checks 1, 2 (for `q7_gate`, `q7_fail`) and 5, 6 ESTABLISHED |
| non-vacuity | checks 7 to 11 as expected. A cover in a cut model shows the property is not vacuous IN THAT MODEL (in AB-2 a failed launch check is reachable by the free `chk_ok`); reachability in the engine itself is shown by the uncut covers of Stage 3 at 4 x 4 and by the simulation cases, and in LG the comparison is the engine's own |
| what is NOT claimed even if all pass | the recorded 64 x 64 monolithic checks stay TIMEOUT; the proofs are on the control abstraction with the cuts named; data-level soundness of A-7 stays "by simulation and argument"; Reference–Operand Binding is untouched |
| preserved | the 4 x 4 and 16 x 16 results of Stage 3 as recorded. **Noted, not changed: at 16 x 16 only the inductive steps were run in Stage 3 (`f4_ind_16x16k128`, `f3_ind_16x16k128`, `f5_ind_16x16k128`), and for F-5 at 64 x 64 likewise; their base cases exist at 4 x 4 only** |

### 2.7 Provenance

Every model's engine parameters are read back from its own elaboration, before the cuts, and compared with the candidate through the Stage 3 parameter map; a model with an undeclared difference is refused in preflight. All engine parameters are at their candidate values (R = C = 64, KMAX 128, RW = CW = 7, KW = 8, NC 2, NCB 1, CARB 1, NBW 2, TW 10). **W is 56, the stage's width, a declared difference from the candidate's W = 48; the tool's label for that is `CANDIDATE-REDUCED(W)`**, as for every 64 x 64 formal model of Stage 3. W reaches only the abstracted cells and converters. The label, the configuration hash and the model hash go into every ledger line. A read-back attests engine, cell and converter parameters; it does not attest defines, cut points or assumptions: those are recorded separately in the same line.

### 2.8 The failed-launch question does not decide any of these checks

docs/233 section 8: no property of L, IX or LG asserts the configuration state after a failed launch check. `q6_inuse` requires only "not IN USE" once the failed job is gone; `q4_state` permits a change and requires none. The expected outcome of every check is the same under both readings of docs/233; none is evidence for either. The checks are statements about the RTL as it is.

## 3. IF: interface assertions on the refined engine (supporting)

### 3.1 Tied off: by transfer, no solver

| premise | evidence (recorded) |
|---|---|
| the sixteen Stage 1 interface assertions hold for `mx_stream` at the candidate engine parameters INCLUDING TW = 10, at 64 x 64 / KMAX 128, under the Stage 1 environment | `s1c10_*`, `fwd10_*` of the full-candidate campaign (docs/214), with S1-F closed by composition (docs/182). At 4 x 4 and 16 x 16 the recorded results are at TW = 8 (erratum E-TW, docs/182), which is not the configuration of F-1 |
| tied-off ENG-R and `mx_stream` have equal control outputs (`ready`, `busy`, `done`, `mode`, `out_valid`, `out_row`, `out_last`, `out_tag`, the second bus, `a_use`, `b_use`) in every cycle from reset, and the refinement state stays at its reset value | F-1: base and step at 4 x 4, 16 x 16, 64 x 64 (Stage 3) |

The sixteen assertions and their ghost read only the engine's inputs and those outputs. Two engines with the same inputs and the same outputs in every cycle give the ghost the same history, so each assertion has the same value. **Hence the sixteen hold for tied-off ENG-R at 64 x 64 at the candidate engine parameters, on the control abstraction, under NA-K and the Stage 1 environment.** No transfer is claimed at 4 x 4 or 16 x 16, where the two premises are at different tag widths. This is a derived statement, not a new check, and it says nothing about a reference-using job.

### 3.2 Reference-enabled: direct

With configuration actions and reference-using starts free, ENG-R has behaviours `mx_stream` has not: a start can be refused, an accepted job can be dropped by its launch check. No equivalence covers them, so the assertions are checked directly, with the harness prepared in Stage 3 and never run: the ghost counts ACCEPTED starts and removes a job dropped by a failed launch check; **aborts are excluded by assumption** (`a_noabort`), as preregistered in docs/227 (an aborted job produces no completion and is outside these assertions).

**One invariant is added before any run** (`formal/pe2_s3c/engr_s1c_inst.vh`): `v_sq`, "no slot is squashed". With aborts excluded it is true from reset, but an inductive step starts from an arbitrary state, and a state with a squashed valid slot drains rows without offering them, which the ghost does not follow; without `v_sq` the step would fail for a reason that is no defect of the engine. It is proved with the others; nothing is assumed. The harness file of Stage 3 is included unchanged.

| # | check | model | mode | limit | expectation | needs |
|---|---|---|---|---|---|---|
| 1 | `if_s1_base_4x4k4` | 4 x 4, no cut | bounded, 10 | 30 s | established | - |
| 2 | `if_s1_ind_4x4k4` | the same | induction, k = 2 | 60 s | established | 1 |
| 3 | `if_s1_ind_rst_4x4k4` | 4 x 4, reset free | induction, k = 2 | 60 s | established | 1 |
| 4 | `if_s1_base_64x64k128` | 64 x 64, AB-2, reset free | bounded, 3 | 90 s | established | - |
| 5 | `if_s1_ind_rst_64x64k128` | the same | induction, k = 2 | 300 s | established | 4 |
| 6 | `if_s1_cover_4x4k4` | 4 x 4 | cover, 14 | 30 s | three covers | - |
| 7 | `if_s1_canary_4x4k4` | 4 x 4 + false assertion | bounded, 14 | 30 s | **negative control: must FAIL** | - |

Expected counts: 37 assertions (16 interface, 20 invariants, `v_sq`), 4 assumptions, 3 covers; canary 38. The eight names `f2_s1_*` of the Stage 3 plan stay NOT RUN: these seven replace them (the harness text differs by `v_sq`; the 64 x 64 model by the cuts and by having only the reset-free variant).

A-9 is met for reference-enabled behaviour without aborts at the sizes whose base and step are established. It is supporting: it does not change the disposition of A-1 to A-8. The Stage 1 campaign is not reopened.

## 4. What is not done

| | |
|---|---|
| simulation, synthesis, STA, DSE | none |
| functional RTL | `pe2/stage3/rtl/mx_stream_r.v` unchanged; `rtl/` is the tag's |
| the recorded timeouts | not rerun |
| 16 x 16 | nothing added |
| engine-level refinement of ENG-R against its abstraction | not run; 1.4 (iii) states what the argument needs instead |
| full-range W 56 converter; persistent accumulation; product-level overflow; binding; admission; aliasing paths | untouched (docs/230 section 9) |

## 5. Harness and tools of the closure

| file | role |
|---|---|
| `formal/pe2_s3c/life_list.vh` | group L's 14 properties per partition, written once |
| `formal/pe2_s3c/engr_props_c.vh` | groups L, IX, LG; the symbolic indices; covers; canaries |
| `formal/pe2_s3c/engr_s1c_inst.vh` | the Stage 3 interface harness, included unchanged, plus `v_sq` |
| `formal/pe2_s3/fc_top_r.sv`, `formal/pe2_pd/stubs.sv`, `formal/pe2_pd/mx_stream_inst.vh` | the Stage 3 environment, the control abstraction, the job-length instrumentation: unchanged |
| `tools/pe2_s3c.py`, `tools/pe2_exec.py` | runner and policy (docs/231) |
| `results/pe2_s3c/` | plan, ledger (attempts, results, not-run lines, preflights), manifests |

Verification harness only: nothing here drives a signal of the engine. The property files were read for inductiveness before this commit, by hand, case by case over the configuration transitions; **they have not been elaborated or solved against the project design.** A toy rehearsal of the tool mechanics is disclosed in docs/231 section 5.

## 6. Inherited obligations

docs/226 section 9 and docs/230 section 9. This preregistration closes none.

## 7. Amendments (appended; each committed before what it changes)

| id | date | amendment | why | what was already run |
|---|---|---|---|---|
