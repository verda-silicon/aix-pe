# 171. PE-2 final targeted formal activity: read-out and interconnect premise, control refinement, applicability at the candidate configuration, remaining composition assumptions (preregistration, then results)

> Status: sections 1 to 6 are the PREREGISTRATION, committed BEFORE any solver check or structural check of this activity is executed (harness debugging used elaboration without a solver, and a probe of the structural models' net and cell NAMES at 4 x 4: no property and no comparison was evaluated). Section 7 (results) is added afterwards. Authorization: docs/170 items 1 and 2. Budget, new and independent: **3,600 solver-seconds, at most 900 s per check.** No RTL simulation, no synthesis, no functional RTL change. NOT in the plan and not run: the depth-20 bounded check; the monolithic whole-engine miters. Every failed and inconclusive attempt is preserved (`results/pe2_fc/ledger.jsonl`); the earlier records (docs/163 and before) are unchanged. Exact matrix: `results/pe2_fc/plan.json`.

## 1. A finding that defines "required configurations"

The checks of docs/163 used the engine's DEFAULT parameters for everything but the size: one B row written per cycle (NBW = 1), converter arbitration CARB = 0, tags of 4 bits. **The candidate configuration (`spec/pe1_5/candidate_configuration.yaml`) sets NC = 2, NCB = 1, CARB = 1, BWR = 2 (the engine's NBW = 2), with AW = KMAX and one A write port, and the system uses 8-bit tags; its size is R = C = 64, KMAX = 128.** CARB changes the converter-grant logic, which is control. The results of docs/163 are therefore results at a configuration that is not the candidate's in two control-relevant respects (CARB) and two structural ones (NBW, TW). Every check below is at the candidate's engine parameters.

## 2. Structural checks (Yosys `proc; flatten` and `tools/pe2_fc_struct.py`; no solver; each once)

The comparison tool is a second version of the docs/163 one (which is unchanged): signatures over the netlist graph, now with named free values as leaves, memories followed through their write ports, registers created by the front end for `$past` identified by what they register, relabelling, net roots, and bit-slicing of bitwise cells. Unit tests `tests/unit/test_pe2_fc_struct.py` (five, on constructed netlists, run before this record): positive cases; a swapped bit, a special top bit, a wrong source row, another memory write port, different address logic, an unnamed free value, a missing net, are each detected.

| check, sizes 4x4 K4, 8x8 K128, 16x16 K128, **64x64 K128** | statement | criteria (all must hold) |
|---|---|---|
| **REF** `ref_*` (concrete-to-abstract control refinement) | the logic and state that can influence the thirteen control and status outputs in the CONCRETE engine (real `mx_cell`, real `win2f32`) is the same expression graph as in the control abstraction (`formal/pe2_pd/stubs.sv`); and the same in the concrete engine at W = 48 and at W = 56 | closures of the control outputs identical (concrete W = 48 against abstraction; concrete W = 48 against concrete W = 56); no unnamed free value; more than 20 state elements; all thirteen outputs present; no reported problem |
| **IDNC** `idnc_*` | control identity between W = 48 and W = 56 on the abstraction at the CANDIDATE parameters (docs/163 showed it at the defaults) | closures identical; as above |
| **XC** `xc_*` (interconnect identity, including the read-out selection) | in the INTERCONNECT model (`formal/pe2_fc/stubs_leaf.sv`: every output of every cell and converter a named free leaf, every input a kept sink; the unmodified `mx_stream.v` around them): (X-a) every cell's inputs (operands, valid, first, enable, reset), every converter's flag and `ebase` inputs, the result outputs `out_data` / `out1_data` and the control outputs are the SAME functions of the same leaves, inputs, state and memories at W = 48 and W = 56; (X-b) **read-out selection:** bit i of each converter's accumulator input depends, among accumulator leaves, only on bit i of the cells of ITS column, of every row; all bits of the vector have the same signature once the bit index is abstracted; and that per-bit signature is the same at W = 48 and W = 56 | (X-a) closures identical; (X-b) holds for every converter column at both widths; R x C cells and C converters found; no reported problem |
| **GHOST** `ghost_4x4k4` | the ghost bookkeeping restated inside the instrumented engine copy (docs/163) is the same registers as the Stage 1 harness's (`formal/pe2_s1/mxs_fv.sv`), and the conditions of the sixteen assertions are the same | in one model containing both: each inner ghost register bit, renamed, has the SAME next-state signature as the harness register of that name (a different function under the same name is a reported clash); every inner ghost bit has a harness counterpart; the asserted condition (input `A`) of each of the sixteen labelled properties is identical. The ENABLE conditions are NOT compared: they differ by design (the harness guards by its start flag, the copy by `rst_n`), which is stated as a limit |

What XC means. If (i) the control is identical (IDNC), (ii) the interconnect is identical and the read-out is a bit-uniform selection (XC), (iii) every cell at W = 56 produces the same operand, valid, first and flag outputs and the sign extension of the W = 48 accumulator when it receives the same inputs (the accepted cell proof, under its assumptions), and (iv) the converter gives the same word on sign-extended input (`conv_equiv`), then by induction over cycles every leaf of the W = 56 engine equals, or sign-extends, the corresponding leaf of the W = 48 engine, and the result outputs are equal. XC supplies the premise that had no machine-checked evidence (read-out selection in context) and the connectivity premise.

## 3. Solver checks (z3, existing flow; counts declared and audited)

| group | checks | statement | method, limit |
|---|---|---|---|
| **CELLRST** | `cellrst_base`, `cellrst_ind`, `cellrst_cover`, `cellrst_canary`; `b56rst_base`, `b56rst_ind` | the two accepted cell statements (W = 56 sign-extends W = 48 with equal flags and pipeline; one-cell capacity for 32,768 terms) with the reset FREE after the first cycle, i.e. also for a reset in the middle of a job. Harness: `formal/pe2_fc/cell_eq_rst.sv` = the Stage 2 harness with exactly the reset assumption changed | bounded 6; induction k = 2 (AM-1); 120 to 600 s |
| **S1C** | `s1c_base_<s>`, `s1c_ind_<s>`, `s1c_ind_rst_<s>` for s = 4x4k4, 8x8k128, 16x16k128, **64x64k128**; `s1c_cover_4x4k4`, `s1c_canary_4x4k4` | the sixteen Stage 1 interface assertions with the ten invariants per partition (`formal/pe2_pd/mx_stream_inst.vh`, UNCHANGED from the accepted proof), on the control abstraction at the CANDIDATE parameters | base from reset (10, 6, 4, 3 cycles: at least the 2 that AM-1 needs); induction k = 2 with first-cycle and with free reset; 120 to 900 s |
| **JLC** | `jlc_base_<s>`, `jlc_ind_<s>`, `jlc_ind_rst_<s>` for s = 4x4k4, 16x16k128; `jlc_base_64x64k128`, `jlc_ind_64x64k128` | the engine job-length invariant at the candidate parameters | as above. **The 64 x 64 pair is attempted LAST and only if the remaining budget covers its limits (1,500 s); it has about 12,400 assertions and may not close in 900 s. It is run at most once and reported whatever happens.** Its free-reset variant is not planned |

Larger-size solver checks are used because applicability of an induction at one size to another size is exactly what cannot be argued structurally: the row chain, the slot logic and the stage count scale with R. IDNC and REF cover the two widths and the abstraction at every size; S1C and JLC must be run per size.

## 4. Assumptions and what is NOT discharged

`a_shape0` / `a_shape1` (job shapes at acceptance, **including 1 <= k <= KMAX: the open obligation IO-K**) are assumed in S1C and JLC exactly as before. **Assuming them does not discharge IO-K** (docs/172 is the contract proposal; the obligation stays open). `a_terms` in CELLRST is the cell proofs' assumption, discharged against the engine's control by JL / JLC under IO-K. Registered `out_ready`; operand write ports tied off in S1C / JLC (not in REF, IDNC, XC, where they are free inputs).

## 5. Rules

One invariant set (the accepted one); no iteration is planned. A check that is NOT ESTABLISHED is reported with its failing properties and is not repeated in a modified form under this preregistration (a modification would be an amendment recorded before execution, as in docs/163). A TIMEOUT is never rerun. A structural check whose tool reports a problem is NOT ESTABLISHED. A counterexample from reset in a base case is a finding: stop that group.

Order: CELLRST; structural checks at 4 x 4 (REF, IDNC, XC, GHOST); S1C and JLC at 4 x 4; structural checks at 8, 16, 64; S1C at 8, 16; JLC at 16; S1C at 64; JLC at 64.

## 6. What the outcomes can and cannot support

| owner's condition for closing the Stage 1 formal obligation | what would bear on it |
|---|---|
| abstraction refinement | REF (control closure of the concrete engine = that of the abstraction, per size), with CELLCTL for the cells' valid / first registers and GHOST for the restated properties |
| applicability to the required configurations | S1C at the candidate parameters, at each size checked; a statement is made only for sizes at which the induction is ESTABLISHED |
| relevant assumptions | listed in section 4; IO-K open |

Whatever the outcomes: the result concerns the INTERFACE properties of `mx_stream` in isolation, under its environment assumptions; it is not numerical correctness of the baseline. **Whole-engine equivalence W = 48 / W = 56 remains a COMPOSED argument conditional on IO-K, the cell proofs' assumptions and the differential converter proof; this activity can complete its list of machine-checked premises, it cannot turn it into a single machine-checked theorem, and it is not claimed as established here.** Whether the completed list is accepted as establishing it is the owner's decision. Nothing concerns Architecture B or W = 64.

## 6a. Amendment FC-A1, recorded before any further check (sections 1 to 6 unchanged)

**Results so far (preserved).** CELLRST: all six ESTABLISHED (canary found). `ref_4x4k4`, `idnc_4x4k4`: ESTABLISHED. **`xc_4x4k4` and `ghost_4x4k4`: NOT ESTABLISHED.**

| check | what the record shows | diagnosis (from the saved models; no rerun) |
|---|---|---|
| `xc_4x4k4` | X-a HOLDS: the interconnect closures at W = 48 and W = 56 are identical. X-b failed: for every bit of every converter's accumulator input the tool found NO accumulator leaf of the expected name, and 48 distinct "generic" signatures | a defect of the check's recipe, the third of this kind in this work: the tool names a net by its smallest public alias, and a cell's accumulator output has three: the engine's array `acc_w[<row x C + column>][<bit>]`, the cell port, and the stub's `acc_l`. The recipe looked for `acc_l`; the tool calls the leaf `acc_w[...]`. The saved model shows what was expected in substance: bit 5 of converter 0's input depends on `acc_w[0][5]`, `acc_w[4][5]`, `acc_w[8][5]`, `acc_w[12][5]` (rows 0 to 3 of column 0, bit 5) and on the drain control |
| `ghost_4x4k4` | all 87 ghost register bits of the instrumented copy have a harness counterpart with the SAME next-state signature (no clash, none missing); the asserted conditions are identical for 12 of the 16 properties and differ for `g_tag0`, `g_tag1`, `g_last0`, `g_last1` | those four read an element of the ghost queue with a variable index inside the guarded block; the front end builds that read through a multiplexer controlled by the guard, so the guard (the harness's start flag; the copy's `rst_n`) is INSIDE the asserted condition for exactly these four, and the two differ there by the one leaf `init`. This is the guard difference the preregistration set aside for the enable inputs, appearing in the condition. It is not a difference of the ghost state or of the compared expression, but the criterion "all sixteen identical" is not met and the check stays NOT ESTABLISHED |

**Corrections, fixed now.** `xc2_<size>` at the four sizes: the same check with the accumulator leaves recognized as `acc_w[<index>][<bit>]`, row = index div C, column = index mod C, and an added condition that `acc_w[r x C + j]` is bit for bit the leaf net `g_row[r].g_col[j].u_cell.acc_l` of that cell (so the name cannot point at another cell). Everything else as preregistered; `xc_*` at the larger sizes is not run. **No corrected GHOST check is run:** its informative content is in the record (identical ghost registers; twelve identical conditions; four that differ only by where the guard sits) and is reported as that, with the check NOT ESTABLISHED.


## 7. RESULTS (added after execution; everything above is unchanged)

**Budget: 1,305.9 of 3,600 solver-seconds used; longest check 900.0 s (a timeout); 42 checks recorded (28 solver, 14 structural), all preserved.** Ledger `results/pe2_fc/ledger.jsonl`. No simulation, no synthesis, no RTL change; the depth-20 bounded check and the whole-engine miters were not run. One amendment (6a), recorded before the check it concerns.

### 7.1 Every check, in the order executed

| check | method, depth | outcome | solver s | asserts / assumes / covers | detail |
|---|---|---|---|---|---|
| `cellrst_base` | bmc, 6 | **ESTABLISHED** | 0.9 | 5 / 2 / 3 |  |
| `cellrst_ind` | induction, 2 | **ESTABLISHED** | 0.6 | 5 / 2 / 3 |  |
| `cellrst_cover` | cover, 6 | **ESTABLISHED** | 0.2 | 5 / 2 / 3 | covers at steps 4, 5, 5 |
| `cellrst_canary` | bmc, 6 | **CANARY FOUND (non-vacuous)** | 0.1 | 6 / 2 / 3 | found: p_canary |
| `b56rst_base` | bmc, 6 | **ESTABLISHED** | 0.2 | 2 / 2 / 2 |  |
| `b56rst_ind` | induction, 2 | **ESTABLISHED** | 44.7 | 2 / 2 / 2 |  |
| `ref_4x4k4` | structural | **ESTABLISHED** | (3.1 s elaboration) | - | concrete = abstraction: True; concrete W48 = W56: True; 74 state elements |
| `idnc_4x4k4` | structural | **ESTABLISHED** | (2.1 s elaboration) | - | identical: True; 74 state elements |
| `xc_4x4k4` | structural | **NOT ESTABLISHED** | (1.8 s elaboration) | - | interconnect identical: True; read-out bit-uniform from the right cells: False / False; same per-bit function: True; 16 cells, 4 converters, 119 roots |
| `ghost_4x4k4` | structural | **NOT ESTABLISHED** | (1.0 s elaboration) | - | 87 ghost bits identical; conditions identical: 12 of 16 |
| `xc2_4x4k4` | structural | **ESTABLISHED** | (1.7 s elaboration) | - | interconnect identical: True; read-out bit-uniform from the right cells: True / True; same per-bit function: True; 16 cells, 4 converters, 119 roots |
| `s1c_base_4x4k4` | bmc, 10 | **ESTABLISHED** | 13.5 | 36 / 3 / 3 |  |
| `s1c_ind_4x4k4` | induction, 2 | **ESTABLISHED** | 1.9 | 36 / 3 / 3 |  |
| `s1c_ind_rst_4x4k4` | induction, 2 | **ESTABLISHED** | 1.9 | 36 / 3 / 3 |  |
| `s1c_cover_4x4k4` | cover, 14 | **ESTABLISHED** | 0.2 | 36 / 3 / 3 | covers at steps 5, 6, 6 |
| `s1c_canary_4x4k4` | bmc, 14 | **CANARY FOUND (non-vacuous)** | 0.6 | 37 / 3 / 3 | found: dut.p_canary |
| `jlc_base_4x4k4` | bmc, 8 | **ESTABLISHED** | 0.9 | 60 / 3 / 2 |  |
| `jlc_ind_4x4k4` | induction, 2 | **ESTABLISHED** | 0.4 | 60 / 3 / 2 |  |
| `jlc_ind_rst_4x4k4` | induction, 2 | **ESTABLISHED** | 0.4 | 60 / 3 / 2 |  |
| `ref_8x8k128` | structural | **ESTABLISHED** | (15.4 s elaboration) | - | concrete = abstraction: True; concrete W48 = W56: True; 110 state elements |
| `idnc_8x8k128` | structural | **ESTABLISHED** | (10.2 s elaboration) | - | identical: True; 110 state elements |
| `xc2_8x8k128` | structural | **ESTABLISHED** | (11.2 s elaboration) | - | interconnect identical: True; read-out bit-uniform from the right cells: True / True; same per-bit function: True; 64 cells, 8 converters, 415 roots |
| `ref_16x16k128` | structural | **ESTABLISHED** | (23.8 s elaboration) | - | concrete = abstraction: True; concrete W48 = W56: True; 182 state elements |
| `idnc_16x16k128` | structural | **ESTABLISHED** | (15.8 s elaboration) | - | identical: True; 182 state elements |
| `xc2_16x16k128` | structural | **ESTABLISHED** | (18.8 s elaboration) | - | interconnect identical: True; read-out bit-uniform from the right cells: True / True; same per-bit function: True; 256 cells, 16 converters, 1583 roots |
| `ref_64x64k128` | structural | **ESTABLISHED** | (1239.2 s elaboration) | - | concrete = abstraction: True; concrete W48 = W56: True; 614 state elements |
| `idnc_64x64k128` | structural | **ESTABLISHED** | (1173.1 s elaboration) | - | identical: True; 614 state elements |
| `xc2_64x64k128` | structural | **ESTABLISHED** | (1797.3 s elaboration) | - | interconnect identical: True; read-out bit-uniform from the right cells: True / True; same per-bit function: True; 4096 cells, 64 converters, 24719 roots |
| `s1c_base_8x8k128` | bmc, 6 | **ESTABLISHED** | 0.7 | 36 / 3 / 3 |  |
| `s1c_ind_8x8k128` | induction, 2 | **ESTABLISHED** | 2.3 | 36 / 3 / 3 |  |
| `s1c_ind_rst_8x8k128` | induction, 2 | **ESTABLISHED** | 3.2 | 36 / 3 / 3 |  |
| `s1c_base_16x16k128` | bmc, 4 | **ESTABLISHED** | 0.1 | 36 / 3 / 3 |  |
| `s1c_ind_16x16k128` | induction, 2 | **ESTABLISHED** | 2.8 | 36 / 3 / 3 |  |
| `s1c_ind_rst_16x16k128` | induction, 2 | **ESTABLISHED** | 3.2 | 36 / 3 / 3 |  |
| `jlc_base_16x16k128` | bmc, 4 | **ESTABLISHED** | 1.0 | 804 / 3 / 2 |  |
| `jlc_ind_16x16k128` | induction, 2 | **ESTABLISHED** | 109.6 | 804 / 3 / 2 |  |
| `jlc_ind_rst_16x16k128` | induction, 2 | **ESTABLISHED** | 128.4 | 804 / 3 / 2 |  |
| `s1c_base_64x64k128` | bmc, 3 | **ESTABLISHED** | 1.1 | 36 / 3 / 3 |  |
| `s1c_ind_64x64k128` | induction, 2 | **ESTABLISHED** | 8.1 | 36 / 3 / 3 |  |
| `s1c_ind_rst_64x64k128` | induction, 2 | **ESTABLISHED** | 12.2 | 36 / 3 / 3 |  |
| `jlc_base_64x64k128` | bmc, 3 | **ESTABLISHED** | 66.7 | 12420 / 3 / 2 |  |
| `jlc_ind_64x64k128` | induction, 2 | **TIMEOUT** | 900.0 | 12420 / 3 / 2 |  |

Not established: `xc_4x4k4` (recipe defect, 6a; its corrected form `xc2_*` is established at all four sizes); `ghost_4x4k4` (criterion not met for four of sixteen conditions, 6a; not rerun); **`jlc_ind_64x64k128`: TIMEOUT at 900 s** (12,420 assertions; anticipated in section 3; not rerun).

### 7.2 The read-out selection premise and connectivity (priority 1): ESTABLISHED structurally at 4 x 4, 8 x 8, 16 x 16 and 64 x 64 (KMAX 128 from 8 x 8 up), candidate parameters

`xc2_*`. In the interconnect model, at W = 48 and W = 56: (X-a) every cell's inputs, every converter's flag and `ebase` inputs, `out_data`, `out1_data` and the control outputs are identical functions of the same leaves, inputs, state and memories (at 64 x 64: 24,719 compared roots, 4,096 cells, 64 converters); (X-b) bit i of every converter's accumulator input depends, among accumulator leaves, only on bit i of the cells of that converter's column, of every row; every bit of the vector has the same signature with the index abstracted; and that per-bit signature is the same at both widths. Hence: sign-extended accumulators at the cells give a sign-extended accumulator at every converter, with equal flags and equal `ebase`; and every cell receives the same operands, valid, first, enable and reset at both widths whenever the leaves agree. This was the composition premise with no machine-checked evidence (docs/163 8.6, P4), and the data-wiring half of "connectivity".

### 7.3 Concrete-to-abstract control refinement (priority 2): ESTABLISHED at the four sizes

`ref_*`. The logic and state that can influence the thirteen control and status outputs of the CONCRETE engine (real `mx_cell`, real `win2f32`) is the same expression graph as in the control abstraction, and the same at W = 48 and W = 56 in the concrete engine itself (74, 110, 182 and 614 state elements). The abstraction is therefore not an approximation of the control: for the control outputs and the control state behind them it IS the concrete engine's logic. With CELLCTL (docs/163: the cells' valid / first registers) every signal the interface assertions and the job-length property read is covered. `idnc_*` repeats the W = 48 / W = 56 control identity on the abstraction at the candidate parameters, at the four sizes.

### 7.4 Applicability of the Stage 1 assertions across the required configurations (priority 3)

| configuration (candidate engine parameters: NC 2, NCB 1, CARB 1, NBW 2, TW 8) | base from reset | induction, first-cycle reset | induction, free reset |
|---|---|---|---|
| 4 x 4, KMAX 4 | 10 cycles: ESTABLISHED | ESTABLISHED (1.9 s) | ESTABLISHED |
| 8 x 8, KMAX 128 | 6 cycles: ESTABLISHED | ESTABLISHED (2.3 s) | ESTABLISHED |
| 16 x 16, KMAX 128 | 4 cycles: ESTABLISHED | ESTABLISHED (2.8 s) | ESTABLISHED |
| **64 x 64, KMAX 128 (the candidate's size)** | 3 cycles: ESTABLISHED | **ESTABLISHED (8.1 s)** | **ESTABLISHED (12.2 s)** |

**The sixteen interface assertions are established by induction (AM-1) on the control abstraction at the candidate configuration's own size and parameters**, with the same invariant set as the accepted proof, unchanged. Covers and canary at 4 x 4.

Job-length invariant at the candidate parameters: ESTABLISHED by induction at 4 x 4 (KMAX 4) and at 16 x 16 (KMAX 128), first-cycle and free reset. **At 64 x 64 the base case is ESTABLISHED (3 cycles) and the induction step TIMED OUT at 900 s: the job-length invariant is NOT established at the candidate's size.** (At the default parameters it holds at 4 x 4 and 8 x 8, docs/163.)

### 7.5 Remaining composition assumptions (priority 4)

| assumption of docs/163 8.6 / 8.9 | now |
|---|---|
| read-out selection in context (P4) | ESTABLISHED structurally at four sizes (7.2) |
| data connectivity between cells | ESTABLISHED structurally with it (7.2, X-a) |
| reset in the middle of a job (the cell proofs assumed reset in the first cycle only) | **`cellrst_*`, `b56rst_*`: both cell statements ESTABLISHED by induction with the reset free**; cover and canary |
| the restated sixteen assertions against the harness | PARTLY: all 87 ghost register bits identical to the harness's; 12 of 16 asserted conditions identical; the four that read the ghost queue differ by where the guard sits (start flag against `rst_n`). `ghost_4x4k4` is recorded NOT ESTABLISHED; the identity of those four, and of all sixteen enable conditions, remains by inspection |
| k <= KMAX at acceptance (**IO-K**) | **OPEN; assumed in S1C and JLC; not discharged** (docs/172) |
| job length at 64 x 64 | NOT established (timeout) |
| the composition itself | a written argument (7.6) |

### 7.6 The composed W = 48 / W = 56 argument with the status of every premise (not a claim of establishment)

| # | premise | status | sizes |
|---|---|---|---|
| P1 | control and status outputs and the control state are the same at both widths | ESTABLISHED (IDNC; REF for the concrete engine) | 4, 8, 16, 64 |
| P2 | each cell accepts at most KMAX = 128 terms per job | ESTABLISHED by induction, **conditional on IO-K** | 4 (K4), 16 (K128); default parameters: 4, 8. **Not at 64** |
| P3 | then each W = 56 cell is the sign extension of its W = 48 counterpart, with equal flags and pipeline registers, also across resets | accepted cell proof (AM-1) and CELLRST | size-independent |
| P4 | identical interconnect; bit-uniform read-out from the right cells; equal converter side inputs | ESTABLISHED (XC) | 4, 8, 16, 64 |
| P5 | the converter gives the same word on sign-extended input | `conv_equiv`: ESTABLISHED, differential, whole 48-bit domain | size-independent |
| C | equal result words in the same cycles for every job with K <= KMAX | **every premise now has machine-checked evidence at 4 x 4 and 16 x 16 (candidate parameters), conditional on IO-K; at 64 x 64 premise P2 is missing.** The step from P1 to P5 to C is an induction over cycles written in section 2, not itself machine-checked |

**Whole-engine equivalence W = 48 / W = 56 remains NOT ESTABLISHED as a disposition.** What exists is a compositional argument whose premises are all checked at the reduced sizes and all but one at the product size, under an open interface assumption. Whether that is accepted, and at which sizes, is the owner's decision. It is equivalence of two widths, not correctness of either.

### 7.7 On the owner's three conditions for closing the Stage 1 formal obligation

| condition | evidence now on record |
|---|---|
| abstraction refinement | REF at four sizes (control closure of the concrete engine = abstraction's), CELLCTL; GHOST partial (ghost state identical; four conditions and all guards by inspection) |
| applicability to the required configurations | S1C ESTABLISHED at the candidate parameters at 4 x 4, 8 x 8, 16 x 16 and the candidate's 64 x 64, KMAX 128 |
| relevant assumptions | job shapes at acceptance (IO-K: OPEN); registered `out_ready`; `mx_stream` in isolation: no feeder, no L1, no command stage; two contexts, one converter bank, PART = 1; numerics not addressed |

The Stage 1 records (`f1_bmc`, `f4_reset_bmc`, `f6_induction`: TIMEOUT) and `s1abs_bmc_d20` (TIMEOUT) are unchanged. **This document does not close the Stage 1 formal obligation;** it reports what the three conditions now rest on. Open against closure: the guard and four-condition identity of the restated assertions; IO-K; everything outside the isolated engine.

4,661.9 solver-seconds of the earlier activity and 2,294.1 of this one are unused and are not carried anywhere.

> **Dated pointer, 2026-12-17 (appended; nothing above is changed).** Erratum E-TW, docs/182 section 1: wherever this document says "candidate parameters" for the checks with NC 2, NCB 1, CARB 1, NBW 2, TW 8, read "the candidate configuration's engine parameters except the tag width": the candidate configuration has TW = 10 (`spec/pe1_5/candidate_configuration.yaml`), and TW = 8 is the default of `mx_stream`. Found by the independent static review (docs/181 section 3, F-1). No check was rerun.
