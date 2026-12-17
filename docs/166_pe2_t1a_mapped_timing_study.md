# 166. PE-2 T-1A: isolated technology-mapped timing and area study of the accumulator width (prerequisites, preregistration, then results)

> Status: sections 1 to 6 are the PREREQUISITE CONFIRMATION and PREREGISTRATION, committed BEFORE any study execution. Section 7 (results) is added afterwards. Authorization: docs/161 item 5 (at most 24 mapped-synthesis / STA executions; the 88-run proposal of docs/154 is NOT executed). **PROXY LIBRARY: ASAP7 is a predictive academic kit, not a foundry process. No N4P timing or area statement follows from any number in this document.** T-1 and AC-76 stay OPEN whatever the results; closing either needs applicable evidence separately reviewed and accepted. No frequency is inferred from generic logic depth. No placement, routing, wire model, RTL change or full-scale implementation.

## 1. Prerequisites confirmed (owner's list)

| item | confirmed |
|---|---|
| synthesis tool | Yosys 0.71+post (git `5628c13240f670b97aaaca3d47940c4afb8ff572`), with its ABC ("UC Berkeley, ABC 1.01", compiled 2026-11-12); the host installation used throughout PE-2 |
| STA tool | OpenSTA (Parallax Software), version 3.2.0 as printed by the tool, run from the container image `openroad/opensta@sha256:e24696d1d6b33af148f1be0c8d4e2fb9bcd66e2b728cbb041b38d24474c7efd8` (linux/amd64, emulated on this machine: speed only). OpenSTA cannot be built natively here without installing system packages (docs/154), so the pinned image is used. The Docker daemon was already running; this is not a Docker REGRESSION invocation (none is made) |
| target-technology library | NOT AVAILABLE: no N4P or other foundry library is legally accessible to this repository |
| library used | **ASAP7** 7.5-track standard cells, RVT, NLDM, typical corner **TT, 0.7 V, 25 C** (`nom_process 1`, `nom_voltage 0.7`, `nom_temperature 25`; library `revision "1.0"`, date field 2020-11-27; platform package "Version 1.7"). Five files (SIMPLE, INVBUF, AO, OA, SEQ) from `github.com/The-OpenROAD-Project/OpenROAD-flow-scripts`, `flow/platforms/asap7/lib/NLDM`, commit `c803ad6d0034267747b28f3bdcf41dca2471da12`; sha256 of each in `results/pe2_t1a/environment.json`. Units: ps, fF |
| licence | BSD 3-Clause (Arizona State University; the text is the header of every library file). The files are kept under `build/pe2_t1a/lib`, not version-controlled |
| corners | ONE: typical. The slow and fast corners are not used: with 24 executions the budget goes to widths, sizes and profiles. A single-corner result is stated as such |
| mapping compatibility | checked on two toy designs that are not study designs (`build/pe2_t1a/toy`; not counted as executions, nothing of the engine involved): asynchronous-reset enable flip-flops map to `DFFASRHQNx1`, plain enable flip-flops to `DFFHQx4`, tie cells are inserted, the mapped Verilog links in OpenSTA without unresolved cells, flattened generate-block register names (`g_row[i].g_col[j].u_cell.acc_...`) are selectable by pattern, and the timing-profile ABC script with constraints is the one Yosys documents (`... &nf {D}; &put; buffer; upsize {D}; dnsize {D}`) |
| identical comparison constraints | one clock, period 2,000 ps (only the reference for slack: minimum period = 2,000 - worst slack); ideal clock; input and output delays 0; no wire-load model; the same script text for both widths in each profile; the same library files |
| feedback-path endpoints | the accumulator flip-flops, selected by instance name: after `autoname` every flip-flop carries the name of the register bit it implements (`acc_...` in the cell; `*u_cell.acc_*` in the engine). The count of selected cells is recorded and must equal W (cell) or R x C x W (engine) |
| converter and read-out coverage | engine designs only: paths from the accumulator flip-flops to the `out_data` ports (read-out selection and `win2f32`), and from any start to `out_data`. The isolated cell contains neither |
| area and timing metrics | per execution: total cell area and flip-flop area from the library (ASAP7 area units; a predictive kit's area is not a product area), cell counts, flip-flop count and types; per path group: arrival time, setup time, slack, minimum period, start and end point, number of cells on the path |
| clock assumptions | ideal clock, zero skew and uncertainty, no clock tree |
| storage, run time | libraries 47 MB; image 0.7 GB; netlists and logs: megabytes (cell) to a few hundred megabytes (16 x 16); 49 GiB free. Expected: seconds (cell), minutes (8 x 8), tens of minutes (16 x 16) per execution; limits 5,400 s for the mapping and 3,600 s for the timing analysis of one execution, 20 GB |
| reproducible commands | `python3 tools/pe2_t1a.py env`, `list`, `run <name>`; each execution's Yosys script, constraint file, timing script, logs and mapped netlist are kept in `build/pe2_t1a/runs/<name>/`, their hashes in the ledger |

## 2. W = 64 / S = 32: BLOCKED by the stop rule; not executed

The authorization names W48/S24, W56/S24 and W64/S32, "using existing parameterized RTL or an isolated feasibility harness", and says: "If W64 requires functional RTL modifications, stop and submit a separate proposal."

**Finding.** `W` is a true parameter of `mx_cell`, `mx_stream` and `win2f32`. `S` is NOT: `rtl/matrix/mx_cell.v` declares `parameter S = 24` but hard-codes the value in its arithmetic (lines 19, 20, 22: `{24'b0, p} << (7'd24 - d)`, `d - 7'd24`, `d <= 7'd24`, and the 40-bit term magnitude = 16 + 24); only `mx_stream`'s `ebase` uses `S`. Setting S = 32 by parameter would change the converter's scale and not the cell's alignment: a wrong design. **A W = 64 / S = 32 cell therefore requires a functional modification of `mx_cell` (the alignment shifter and the term width), which is not authorized. That part of the study is STOPPED and no W = 64 execution is made.**

Proposal for a separate decision (nothing of it is done here): (a) a feasibility-only cell with `S` made a real parameter (shift amounts `S - d`, term width 16 + S), in a harness directory, shown bit-identical to the pinned cell at S = 24 by a formal check before it is mapped at S = 32; or (b) W = 64 at S = 24 by parameter alone, as a proxy for the 64-bit FEEDBACK adder only (it would not contain S = 32's wider alignment shifter and 48-bit term, so it would understate the cell). Six executions (three designs, two profiles) remain unallocated for it within the 24.

## 3. Designs, profiles and executions (12 planned; `results/pe2_t1a/plan.json`)

| design | sources (pinned, unmodified, at `be36f63`) | parameters | executions |
|---|---|---|---|
| `cell` | `mx_cell.v` | W = 48, 56; S = 24 | `cell_w48_A`, `cell_w48_T`, `cell_w56_A`, `cell_w56_T` |
| `eng8` | `mx_stream.v`, `mx_cell.v`, `win2f32.v` | R = C = 8, KMAX = 16 (the module's default size), two contexts; W = 48, 56 | four |
| `eng16` | the same | R = C = 16, KMAX = 16; W = 48, 56 | four |

KMAX = 16 keeps the operand buffers (flip-flops in this flow; memory macros in a product) from dominating a reduced engine; the accumulate, read-out and converter logic does not depend on KMAX.

| profile | Yosys script (identical for both widths) |
|---|---|
| **A, area-oriented** | `synth -top <top> -flatten` (including its generic ABC restructuring); `autoname`; `dfflibmap -liberty SEQ`; `abc -liberty SIMPLE -liberty INVBUF -liberty AO -liberty OA` (no delay target, no constraints); `opt_clean -purge`; `hilomap`; `stat -liberty`; `write_verilog` |
| **T, timing-oriented** | `synth -top <top> -flatten -noabc` (the adder and multiplier structures of the technology-independent mapping are not restructured for area); `autoname`; `dfflibmap`; `abc -liberty ... -D 1 -constr` (delay target 1 ps: unreachable, so the mapper minimizes delay in ONE mapping; driving cell `BUFx2`, load 3.898 fF; buffering and gate sizing enabled); then as A |

One execution is one mapping and one timing analysis. No period sweep, no iteration, no choice among several mappings inside an execution. Every started execution is a ledger line and counts, including failures; a failed or incomplete execution may be repeated ONCE under a new name from the six contingency executions, only for a documented tool failure.

Timing analysis (OpenSTA): `report_checks -path_delay max` for the groups: `worst` (the design's longest path, with its start and end point: critical-path attribution); `acc_to_acc` (accumulator flip-flop to accumulator flip-flop: the feedback path of T-1); `any_to_acc` (longest path ending in an accumulator flip-flop: operand register, multiplier, alignment, adder); `acc_to_any`; and for the engines `acc_to_out_data`, `any_to_out_data` (read-out and converter) and `nonacc_to_nonacc` (the rest of the engine).

## 4. What is reported

Per execution: the table of section 1's metrics. Per pair (W = 48, W = 56) and profile: differences and ratios of the feedback-path delay, of the longest path into the accumulator, of the read-out and converter path, of the design's minimum period, of total and flip-flop area, of register count; whether the feedback path is the design's critical path at either width; whether the critical path's class changes.

## 5. Reading rules, fixed now (for the proxy only)

| observation at cell level, profile T | reading |
|---|---|
| minimum period of W = 56 within 5 % of W = 48 AND the accumulator feedback path is not the worst path at either width | at proxy level the generic +13.6 % of T-1 does not carry over to a timing-driven mapping |
| between 5 % and 10 % | inside the owner's reassessment band, at proxy level |
| above 10 %, or the feedback path becomes the worst path only at W = 56 | T-1 confirmed as a risk at proxy level |
| profiles A and T disagree in direction | reported as mapper-dependent; no profile is chosen after the fact |

The engine executions are read the same way for the design's minimum period and for the read-out path. **In every case T-1 stays OPEN and the physical targets NOT EVALUATED for the target technology; the reading is an input to the owner's review, not a disposition.**

## 6. Limitations stated in advance

Predictive library, one corner, one threshold flavour; pre-layout, no wires (which matter for an array and for the read-out selection far more than inside one cell); ideal clock; Yosys and ABC are not a production flow (weaker arithmetic architectures and timing optimization than a commercial tool: both widths may look slower than they would be, the ratio is the object); operand buffers as flip-flops; reduced sizes only (one cell, 8 x 8, 16 x 16 at KMAX = 16; nothing at 64 x 64); no power. The W = 64 / S = 32 comparison is missing (section 2).

## 6a. Amendment T1A-A1, recorded before any further execution (sections 1 to 6 unchanged)

**What happened (all preserved in `results/pe2_t1a/ledger.jsonl`; 12 of 24 executions used).** The four cell executions completed. **All eight engine executions ended as ERROR in the Yosys script, 4 to 11 s after start, before any synthesis or mapping**: "Module `mx_stream' not found!". Cause, a defect of the runner's script and not of the design or the tools: after `hierarchy -top mx_stream` with non-default parameters the top module carries a derived name, and the following `synth -top mx_stream` no longer finds a module of the plain name. The cell executions were not affected (the cell is not re-derived). No engine netlist exists; nothing about the engine was evaluated.

**A defect of the result record of the four cell executions (no rerun).** The parser took the first timing block of each report group. For the groups that are not restricted to accumulator start points, OpenSTA lists the recovery check of the asynchronous reset before the clock group, so the ledger fields `worst` and `any_to_acc` of the four cell records hold that check (arrival 0, "minimum period" -11.45 ps) instead of the longest data path. The `acc_to_acc` fields are correct. The records are kept as written; the path groups were re-read from the saved, hash-checked OpenSTA logs with the corrected parser into `results/pe2_t1a/paths.json` (`python3 tools/pe2_t1a.py post`, post-processing only), and the report uses that file.

**Corrections, fixed now.** The script renames the derived top back to `mx_stream` and lets `synth` use the current top (checked on a parameterized toy design, not a study design, not an execution). The parser reads the clock group only. **Each of the eight failed engine executions is repeated ONCE, under the name `<name>_r`**, as section 3 allows for a documented tool failure. Nothing else changes: same sources, parameters, profiles, libraries, constraints, limits.

**Budget accounting, stated plainly.** Every attempt counts: 4 cell + 8 failed engine + 8 repetitions = 20 of the 24 authorized. The authorization's allocation is 6 per design group and 6 for development, failures and contingency. Eight failed executions are more than the six of that last group: six are charged to it and one each to the 8 x 8 and 16 x 16 groups, which then hold 1 failed + 4 repetitions = 5 of 6 each. No group exceeds its six; four executions remain (two cell, one per engine group), none of them planned. If a repetition fails it is not repeated again.


## 7. RESULTS (added after execution; sections 1 to 6a unchanged)

**20 of 24 executions used: 4 cell (done), 8 engine (failed in the runner's script before any mapping, 6a), 8 engine repetitions (all done). W = 64 / S = 32: NOT EXECUTED (section 2).** OpenSTA 3.2.0; every accumulator flip-flop was found by name (48 / 56 in the cell; 3,072 / 3,584 at 8 x 8; 12,288 / 14,336 at 16 x 16 = R x C x W). Ledger `results/pe2_t1a/ledger.jsonl`; path groups `results/pe2_t1a/paths.json` (re-read from the saved timing logs). **Everything below is a PROXY-LIBRARY result: ASAP7, predictive, one typical corner, no wires, ideal clock. None of it is an N4P timing or area figure.**

### 7.1 Every execution (20 of 24 used)

| execution | outcome | mapping s | timing s | cells (comb.) | flip-flops | accumulator flip-flops found | total area | flip-flop area |
|---|---|---|---|---|---|---|---|---|
| `cell_w48_A` | DONE | 1.0 | 2.6 | 1260 | 91 | 48 | 140.1 | 34.5 |
| `cell_w56_A` | DONE | 1.0 | 2.6 | 1331 | 99 | 56 | 149.0 | 37.5 |
| `cell_w48_T` | DONE | 1.0 | 2.6 | 1323 | 91 | 48 | 146.5 | 34.5 |
| `cell_w56_T` | DONE | 0.9 | 2.7 | 1385 | 99 | 56 | 153.7 | 37.5 |
| `eng8_w48_A` | ERROR: ERROR: Module `mx_stream' not found! | 4.4 | - | - | - | - | - | - |
| `eng8_w56_A` | ERROR: ERROR: Module `mx_stream' not found! | 4.3 | - | - | - | - | - | - |
| `eng8_w48_T` | ERROR: ERROR: Module `mx_stream' not found! | 4.4 | - | - | - | - | - | - |
| `eng8_w56_T` | ERROR: ERROR: Module `mx_stream' not found! | 4.2 | - | - | - | - | - | - |
| `eng16_w48_A` | ERROR: ERROR: Module `mx_stream' not found! | 10.8 | - | - | - | - | - | - |
| `eng16_w56_A` | ERROR: ERROR: Module `mx_stream' not found! | 10.3 | - | - | - | - | - | - |
| `eng16_w48_T` | ERROR: ERROR: Module `mx_stream' not found! | 10.2 | - | - | - | - | - | - |
| `eng16_w56_T` | ERROR: ERROR: Module `mx_stream' not found! | 10.1 | - | - | - | - | - | - |
| `eng8_w48_A_r` | DONE | 102.1 | 18.3 | 153493 | 21336 | 3072 | 20126.2 | 7866.9 |
| `eng8_w56_A_r` | DONE | 108.6 | 19.6 | 159684 | 21848 | 3584 | 20863.8 | 8060.0 |
| `eng8_w48_T_r` | DONE | 110.1 | 19.7 | 173565 | 21336 | 3072 | 21332.8 | 7866.9 |
| `eng8_w56_T_r` | DONE | 112.5 | 19.0 | 178888 | 21848 | 3584 | 22043.4 | 8060.0 |
| `eng16_w48_A_r` | DONE | 570.4 | 37.9 | 452526 | 53878 | 12288 | 57182.0 | 19981.7 |
| `eng16_w56_A_r` | DONE | 407.0 | 34.8 | 471451 | 55926 | 14336 | 59658.3 | 20760.0 |
| `eng16_w48_T_r` | DONE | 385.7 | 33.5 | 501498 | 53878 | 12288 | 60088.2 | 19981.7 |
| `eng16_w56_T_r` | DONE | 412.8 | 36.6 | 523119 | 55926 | 14336 | 62871.6 | 20760.0 |

### 7.2 Timing, W = 48 against W = 56 (ps; ASAP7 TT 0.7 V 25 C; no wires; ideal clock)

| design | profile | path group | arrival W = 48 | arrival W = 56 | change | minimum period 48 -> 56 | cells on path 48 / 56 | W = 48 worst path: start -> end |
|---|---|---|---|---|---|---|---|---|
| cell | A | accumulator -> accumulator (feedback) | 1098 | 1257 | +14.4 % | 1125 -> 1282 (+14.0 %) | 33 / 37 |  |
| cell | A | longest path into an accumulator | 1765 | 1954 | +10.7 % | 1791 -> 1980 (+10.5 %) | 43 / 51 |  |
| cell | A | DESIGN WORST PATH | 1765 | 1954 | +10.7 % | 1791 -> 1980 (+10.5 %) | 43 / 51 | input port: `a_in[4]` -> `acc` |
| cell | T | accumulator -> accumulator (feedback) | 995 | 1120 | +12.5 % | 1022 -> 1148 (+12.3 %) | 34 / 36 |  |
| cell | T | longest path into an accumulator | 1551 | 1700 | +9.6 % | 1578 -> 1728 (+9.5 %) | 51 / 53 |  |
| cell | T | DESIGN WORST PATH | 1551 | 1700 | +9.6 % | 1578 -> 1728 (+9.5 %) | 51 / 53 | input port: `a_in[14]` -> `acc` |
| eng8 | A | accumulator -> accumulator (feedback) | 1658 | 2038 | +22.9 % | 1711 -> 2065 (+20.7 %) | 62 / 58 |  |
| eng8 | A | longest path into an accumulator | 14451 | 30568 | +111.5 % | 14483 -> 30594 (+111.2 %) | 11 / 13 |  |
| eng8 | A | accumulator -> `out_data` (read-out, converter) | 4111 | 4189 | +1.9 % | 4111 -> 4189 (+1.9 %) | 81 / 79 |  |
| eng8 | A | longest path to `out_data` | 8466 | 9208 | +8.8 % | 8466 -> 9208 (+8.8 %) | 88 / 86 |  |
| eng8 | A | longest path not touching an accumulator | 16005 | 30474 | +90.4 % | 16055 -> 30506 (+90.0 %) | 12 / 12 |  |
| eng8 | A | DESIGN WORST PATH | 16005 | 30568 | +91.0 % | 16055 -> 30594 (+90.6 %) | 12 / 13 | register: `g_row[5].g_stage.sk_` -> `scd[0]` |
| eng8 | T | accumulator -> accumulator (feedback) | 1588 | 1754 | +10.5 % | 1614 -> 1780 (+10.3 %) | 59 / 61 |  |
| eng8 | T | longest path into an accumulator | 2775 | 2858 | +3.0 % | 2803 -> 2885 (+3.0 %) | 84 / 92 |  |
| eng8 | T | accumulator -> `out_data` (read-out, converter) | 2912 | 2896 | -0.6 % | 2912 -> 2896 (-0.6 %) | 80 / 79 |  |
| eng8 | T | longest path to `out_data` | 3280 | 3244 | -1.1 % | 3280 -> 3244 (-1.1 %) | 90 / 90 |  |
| eng8 | T | longest path not touching an accumulator | 3178 | 3103 | -2.4 % | 3195 -> 3121 (-2.3 %) | 97 / 94 |  |
| eng8 | T | DESIGN WORST PATH | 3280 | 3244 | -1.1 % | 3280 -> 3244 (-1.1 %) | 90 / 90 | register: `scd[2]` -> `out1_data[170]` |
| eng16 | A | accumulator -> accumulator (feedback) | 1680 | 2274 | +35.3 % | 1820 -> 2312 (+27.0 %) | 60 / 65 |  |
| eng16 | A | longest path into an accumulator | 62566 | 63637 | +1.7 % | 62604 -> 63674 (+1.7 %) | 13 / 15 |  |
| eng16 | A | accumulator -> `out_data` (read-out, converter) | 4209 | 4780 | +13.6 % | 4209 -> 4780 (+13.6 %) | 80 / 76 |  |
| eng16 | A | longest path to `out_data` | 13321 | 16574 | +24.4 % | 13321 -> 16574 (+24.4 %) | 84 / 83 |  |
| eng16 | A | longest path not touching an accumulator | 65077 | 63503 | -2.4 % | 65142 -> 63559 (-2.4 %) | 14 / 14 |  |
| eng16 | A | DESIGN WORST PATH | 65077 | 63637 | -2.2 % | 65142 -> 63674 (-2.3 %) | 14 / 15 | register: `mode` -> `scd[0]` |
| eng16 | T | accumulator -> accumulator (feedback) | 1589 | 1737 | +9.3 % | 1617 -> 1764 (+9.1 %) | 57 / 63 |  |
| eng16 | T | longest path into an accumulator | 2825 | 2795 | -1.1 % | 2845 -> 2822 (-0.8 %) | 90 / 90 |  |
| eng16 | T | accumulator -> `out_data` (read-out, converter) | 3011 | 2936 | -2.5 % | 3011 -> 2936 (-2.5 %) | 79 / 80 |  |
| eng16 | T | longest path to `out_data` | 3412 | 3324 | -2.6 % | 3412 -> 3324 (-2.6 %) | 94 / 91 |  |
| eng16 | T | longest path not touching an accumulator | 3296 | 3177 | -3.6 % | 3314 -> 3195 (-3.6 %) | 95 / 94 |  |
| eng16 | T | DESIGN WORST PATH | 3412 | 3324 | -2.6 % | 3412 -> 3324 (-2.6 %) | 94 / 91 | register: `dsl` -> `out1_data[229]` |

### 7.3 Area and registers (library area units of a predictive kit: ratios only)

| design | profile | flip-flops | flip-flop area | combinational cells | total area | area other than flip-flops |
|---|---|---|---|---|---|---|
| cell | A | 91 -> 99 (+8) | 34.5 -> 37.5 (+8.8 %) | 1260 -> 1331 (+5.6 %) | 140.1 -> 149.0 (+6.3 %) | 105.6 -> 111.4 (+5.5 %) |
| cell | T | 91 -> 99 (+8) | 34.5 -> 37.5 (+8.8 %) | 1323 -> 1385 (+4.7 %) | 146.5 -> 153.7 (+4.9 %) | 112.0 -> 116.1 (+3.7 %) |
| eng8 | A | 21336 -> 21848 (+512) | 7866.9 -> 8060.0 (+2.5 %) | 153493 -> 159684 (+4.0 %) | 20126.2 -> 20863.8 (+3.7 %) | 12259.3 -> 12803.8 (+4.4 %) |
| eng8 | T | 21336 -> 21848 (+512) | 7866.9 -> 8060.0 (+2.5 %) | 173565 -> 178888 (+3.1 %) | 21332.8 -> 22043.4 (+3.3 %) | 13465.9 -> 13983.4 (+3.8 %) |
| eng16 | A | 53878 -> 55926 (+2048) | 19981.7 -> 20760.0 (+3.9 %) | 452526 -> 471451 (+4.2 %) | 57182.0 -> 59658.3 (+4.3 %) | 37200.3 -> 38898.3 (+4.6 %) |
| eng16 | T | 53878 -> 55926 (+2048) | 19981.7 -> 20760.0 (+3.9 %) | 501498 -> 523119 (+4.3 %) | 60088.2 -> 62871.6 (+4.6 %) | 40106.5 -> 42111.6 (+5.0 %) |

### 7.4 Reading, by the rules fixed in section 5

**A finding about the profiles first: profile A is unusable at engine level.** With no buffering or sizing, the area-oriented mapping leaves the engine's high-fan-out control nets (the per-half enable, `mode`, the row-chain index) driving thousands of loads through single small cells: the reported "worst paths" are 12 to 15 cells long and 16,000 to 65,000 ps, i.e. load-dominated artefacts of an unbuffered netlist, and they differ between the widths by which net happens to be worst (+91 % at 8 x 8, -2 % at 16 x 16). The accumulator feedback figure of profile A in the engine is inflated by the same effect (the accumulator bits also drive the unbuffered read-out selection). **The engine-level profile A timing numbers are reported and are not used for any width comparison.** Profile A remains meaningful for the isolated cell (no high-fan-out net) and for area.

| level | profile | accumulator feedback path | longest path into an accumulator | design minimum period | is the feedback path the design's worst path? |
|---|---|---|---|---|---|
| cell | T (timing-oriented) | 995 -> 1,120 ps, **+12.5 %** | 1,551 -> 1,700 ps, +9.6 % (from the operand inputs through the multiplier) | 1,578 -> 1,728 ps, **+9.5 %** | no, at either width |
| cell | A (area-oriented) | 1,098 -> 1,257 ps, **+14.4 %** | 1,765 -> 1,954 ps, +10.7 % | 1,791 -> 1,980 ps, **+10.5 %** | no |
| engine 8 x 8 | T | 1,588 -> 1,754 ps, **+10.5 %** | 2,775 -> 2,858 ps, +3.0 % | 3,280 -> 3,244 ps, **-1.1 %** | no: the worst path runs from the drain control to `out_data` (read-out selection and converter) |
| engine 16 x 16 | T | 1,589 -> 1,737 ps, **+9.3 %** | 2,825 -> 2,795 ps, -1.1 % | 3,412 -> 3,324 ps, **-2.6 %** | no: the same class |

1. **The accumulator feedback path is slower at W = 56 in every mapping: +9 to +14 %.** A timing-driven mapping does not make the increase go away: it is +12.5 % in the cell and about +10 % in the engines under profile T, against +13.6 % in generic logic depth. The mapper does not build an adder whose delay is nearly flat in the width. So the generic observation of T-1 DOES carry over to a mapped netlist on this proxy, for that path.
2. **That path is not the critical path anywhere.** In the isolated cell the longest path is from the operand inputs through the multiplier and alignment into the accumulator, and it also contains the wider adder: the cell's minimum period grows by 9.5 % (T) and 10.5 % (A). By the rule of section 5: profile T is **inside the 5 to 10 % reassessment band**; profile A is **just above 10 %**, i.e. "T-1 confirmed as a risk at proxy level" for the cell under that profile. The two profiles agree in direction.
3. **In the reduced engines under profile T the design's minimum period does not grow** (-1.1 %, -2.6 %: within the mapper's noise, a few percent either way as every W-independent group shows). There the worst path is the read-out and converter path driven from the drain control, about 3.3 ns, and the longest path into an accumulator (2.8 ns, starting in the operand feed registers) is shorter than it and changes by +3.0 % and -1.1 %. The accumulator-to-`out_data` path does not grow (-0.6 %, -2.5 %), although the converter is 8 bits wider.
4. Points 2 and 3 differ because the isolated cell's operand path starts at primary inputs with no buffer read in front, while in the engine it starts at the feed registers and is not the limiting path. Which of the two describes a product depends on what else limits the clock, which a proxy without wires and without memory macros cannot say.

**Area and registers.** Flip-flops: +8 per cell exactly (91 -> 99; +512 = 8 x 64; +2,048 = 8 x 256). Total mapped area: cell +4.9 % (T) / +6.3 % (A); engine 8 x 8 +3.3 % / +3.7 %; engine 16 x 16 +4.6 % / +4.3 %. The engines at KMAX = 16 carry small operand buffers; with the product's KMAX = 128 (buffers eight times larger, as flip-flops here, as memory macros in a product) the relative growth of the whole engine would be smaller, and the cell figure is the undiluted one. Area by hierarchy is not available from a flattened mapping.

### 7.5 W48 / W56 / W64 comparison as far as it exists

| | W = 48 / S = 24 | W = 56 / S = 24 | W = 64 / S = 32 |
|---|---|---|---|
| obtainable by parameter | yes (default) | yes | **no** (S hard-coded in the cell) |
| mapped feedback path, cell, profile T (proxy) | 995 ps | 1,120 ps (+12.5 %) | not executed |
| mapped cell minimum period, profile T (proxy) | 1,578 ps | 1,728 ps (+9.5 %) | not executed |
| mapped engine minimum period, 8 x 8 / 16 x 16, profile T (proxy) | 3,280 / 3,412 ps | 3,244 / 3,324 ps (-1.1 % / -2.6 %) | not executed |
| mapped cell area, profile T (proxy units) | 146.5 | 153.7 (+4.9 %) | not executed |
| flip-flops per cell | 91 | 99 | not executed (16 more accumulator bits than W = 48 by construction; the rest unknown) |
| R1 binary32, exact references (software) | A: 24.7 % correctly rounded | 99.976 % | 100 % |
| R1 binary32, one bit of slack | - | 99.857 %, worst 553 ulp | all but 1 of 249,856 |
| R1 BF16 mismatches | A: 18 | 1 (the floor) | 1 (the floor) |

### 7.6 Standing

**T-1 stays OPEN. AC-76 stays open. The physical targets stay NOT EVALUATED for the target technology.** What this study adds for the owner's review: on a predictive 7 nm proxy, without wires, the feedback path of the 56-bit accumulator is about 10 to 12 % slower than the 48-bit one under a timing-driven open-source mapping and is not the critical path of the cell or of the reduced engines; the isolated cell's minimum period grows by about 9.5 % (inside the reassessment band; 10.5 % under the area profile); the reduced engines' minimum period does not grow. It does not show what a production flow or the target process would do, says nothing with wires, nothing at 64 x 64, and nothing about W = 64. Unused: four executions (not carried anywhere).
