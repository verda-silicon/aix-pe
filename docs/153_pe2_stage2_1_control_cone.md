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
