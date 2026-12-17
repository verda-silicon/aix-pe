# 153. PE-2 Stage 2.1: corrected control-cone evidence check (preregistration, then the result)

> Status: sections 1 to 5 are the PREREGISTRATION, committed BEFORE the corrected check is evaluated on any design artifact. Section 6 (result) is added afterwards. Authorization: docs/149 item 4. A separately recorded activity, limited to the control-cone checking-tool defects. The recorded Stage 2 result of `control_cone` (ledger id 167, **NOT ESTABLISHED**) is preserved and is not changed, relabelled or superseded by anything here. No RTL simulation, no solver run, no synthesis run, no Yosys run: post-processing of existing artifacts only. Exactly ONE execution.

## 1. The two defects (docs/146 section 2) and their correction

| defect | in `tools/pe2_s2.py` `cone()` | correction (`tools/pe2_s21_cone.py`) |
|---|---|---|
| 1 | a wire was called public if its `select -list` line contained no `$`; the line begins with the module name, which for the parameterized flattened engine is `$paramod$<hash>\mx_stream`; every wire was therefore non-public, the count was 0 and the sanity condition (more than 20) failed | `wire_names()`: the module prefix (up to the first `/`) is removed before a name is classified; `is_public()` then looks at the name alone |
| 2 | the data selection `@cone w:*acc* w:*a_sel* w:*out_data* w:*out1_data* %u %i` unites only the top two selections of Yosys's selection stack, so the stored list was not "data signals in the cone" | `data_named()`: a name is data-named if it matches ANY of the patterns; the intersection with the cone is computed in the tool. A pattern matches a hierarchical name component (`x.u_cell.acc`, `acc[3]`), not a substring (`accept`) |

The function `cone()` of `tools/pe2_s2.py` is left as it was when it produced the recorded result (it is the procedure of that record); it is not run again. Its saved outputs are read by the corrected functions.

## 2. Artifacts evaluated (all existing; sha256 of each is written into the result)

| part | artifact | produced by |
|---|---|---|
| S | `build/pe2_s2/cone/wires_48.txt`, `wires_56.txt` (the complete wire list of the fan-in cone of the control outputs, `select -list`), `cells_48.txt`, `cells_56.txt` (Yosys `stat` of the same selection): engine at R = C = 4, KMAX = 4, after `proc; flatten; opt_clean` | the recorded `control_cone` run of Stage 2 |
| N | `build/pe2_s2/synth/eng8_w48`, `eng8_w56`, `eng16_w48`, `eng16_w56` `/netlist.json`: the mapped NAND / inverter / flip-flop netlists of the engine at 8 x 8 and 16 x 16, KMAX = 128 | the Stage 2 synthesis runs (ledger) |

If any of these files is missing or unreadable the activity stops: regenerating one would be a new design run, which is not authorized.

## 3. Method

**Part S.** The saved wire lists are read with the corrected functions. Nothing is recomputed about the cone itself: it is the cone Yosys selected in the recorded run (`o:<control outputs> %ci*`).

**Part N.** The cone is computed here, on the netlist graph, without relying on the earlier selection: from every bit of every control output port, backwards through every cell with an output (combinational cells and flip-flops alike), following ALL inputs of a cell, including a flip-flop's clock, enable and reset. The traversal does not use names. Names classify what was reached: a flip-flop is an accumulator flip-flop if one of the names of its output net has the component `acc`. As a positive control, the same traversal from the DATA output ports must reach accumulator flip-flops.

Control outputs (docs/139): `ready, busy, done, mode, out_valid, out_row, out_last, out_tag, out1_row, out1_last, out1_tag, a_use, b_use`. Data patterns (docs/139): `acc, a_sel, out_data, out1_data`.

## 4. Criteria, fixed now (all must hold for ESTABLISHED)

| | criterion |
|---|---|
| S1 | at each width the number of wires and of public wires read equals Yosys's own `stat` of the selection |
| S2 | the cone is not trivial: more than 20 public wires, and all thirteen control outputs are in the list |
| S3 | no public wire of the cone is data-named, at either width |
| S4 | the lists of public wires at W = 48 and W = 56 are identical |
| S5 | the cell-type counts of the selection are identical at both widths |
| N1 | every control and data output port exists in each netlist |
| N2 | the cone is not trivial: more than 20 flip-flops |
| N3 | no accumulator flip-flop is in the cone, at either width |
| N4 | no data-named net is in the cone, at either width |
| N5 | the check is not blind: accumulator flip-flops exist (more at W = 56 than at W = 48) and the traversal from the data outputs reaches them |
| N6 | the flip-flops of the cone are the same at both widths: identical lists of public names, equal counts, equal counts of flip-flops without a public name |
| N7 | the primary inputs in the cone are the same at both widths |

N1 to N7 are evaluated for the 8 x 8 pair and for the 16 x 16 pair separately. Outcome: ESTABLISHED (within the stated scope) only if every criterion holds in part S and in both pairs of part N; otherwise NOT ESTABLISHED, with the failing criteria reported. One criterion failing is reported as a failure; the check is not adjusted and run again.

## 5. Checker tests (run before this record was committed, on constructed inputs only)

`tests/unit/test_pe2_s21_cone.py`, seven tests, no design artifact read: a clean pair passes (positive); a control output that depends on the accumulator through logic, and one that depends on it only through a flip-flop's enable pin, are detected, also when both widths carry the same fault; a control state element present only at W = 56 (a genuine control difference without any accumulator) is detected; a missing port, an unrecognizable accumulator (blind check) and a doubly driven net are detected; the two defects have regression tests with the original inputs' form; the selection part has its own positive and negative cases.

**Scope and limits, stated in advance.** A structural statement: which state elements and inputs the control outputs can depend on, at three elaborated sizes (4 x 4 with KMAX = 4; 8 x 8 and 16 x 16 with KMAX = 128), and that this set is the same at both widths. It is not a proof that the control outputs have the same VALUES at the two widths (identical cones with identical names do not by themselves prove identical logic functions; part S additionally compares cell-type counts before mapping, part N does not compare gate counts because the mapper is free to differ). It says nothing about data, nothing about 64 x 64 (no netlist was kept), and nothing about the correctness of the baseline. **Control-cone equivalence is not whole-engine functional equivalence**, which stays NOT ESTABLISHED.

## 6. RESULT (added after the one execution; sections 1 to 5 unchanged)

**Corrected control-cone evidence check: every criterion holds. Outcome: ESTABLISHED, within the scope stated in section 5.** One execution (`python3 tools/pe2_s21_cone.py run`, 59.5 s, post-processing only; the tool refuses a second execution). Record: `results/pe2_s21/control_cone.json`, with the sha256 of the eight input files. **The Stage 2 record of `control_cone` remains NOT ESTABLISHED**; this is a separate, later result obtained with a corrected method.

| part | size | criteria | figures at W = 48 / W = 56 |
|---|---|---|---|
| S (saved selection of the recorded run) | 4 x 4, KMAX = 4 | S1 to S5 all hold | 543 / 543 wires, 117 / 117 public (equal to Yosys's own `stat`), identical lists, no data-named wire; 544 / 544 cells with identical type counts |
| N (mapped netlist) | 8 x 8, KMAX = 128 | N1 to N7 all hold | 43 control output bits; cone of 417 / 417 flip-flops out of 123,573 / 124,085, the same 647 public names, none without a public name; 0 / 0 accumulator flip-flops in the cone out of 3,072 / 3,584; the same primary inputs; positive control: the cone of the data outputs contains all 3,072 / 3,584 accumulator flip-flops |
| N (mapped netlist) | 16 x 16, KMAX = 128 | N1 to N7 all hold | 45 control output bits; cone of 627 / 627 flip-flops out of 258,331 / 260,379, the same 1,093 public names; 0 / 0 accumulator flip-flops in the cone out of 12,288 / 14,336; the same primary inputs; positive control 12,288 / 14,336 |

Notes on the figures. The lists of names contain every alias of a net (the flattened hierarchy gives a net several names), so a list is longer than the count of flip-flops; the lists are compared as wholes. The primary-input list likewise contains the per-cell aliases of `clk` and `rst_n`. The number of mapped gates inside the cone differs slightly between the widths (8 x 8: 4,302 / 4,296; 16 x 16: 5,763 / 5,767): the mapper is free to map the same logic differently, which is why gate counts are not a criterion (section 5).

**What this establishes.** At three elaborated sizes, no control output of the engine can depend, through any path of logic and state, on any accumulator bit or on any signal named as read-out selection or result data; and the set of state elements and inputs the control outputs can depend on is the same, by name and number, at W = 48 and W = 56.

**What it does not establish.** That the control outputs take the same values at both widths (same support is not same function; at 4 x 4 the pre-mapping cell-type counts of the cone are also identical, which is supporting evidence and not a proof of identical logic). Anything about data. Anything at 64 x 64, for which no netlist was kept. Anything about the baseline's correctness. **Whole-engine functional equivalence stays NOT ESTABLISHED**; the three miter checks remain TIMEOUT and were not run again. A way to turn this structural result into a control-equality proof without a monolithic miter is proposed in docs/152 (step D-3), not executed.

Resource record of Stage 2.1: 1 of 1 evidence-check execution; 0 simulation runs; 0 solver runs; 0 synthesis runs; 0 Yosys runs.
