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
