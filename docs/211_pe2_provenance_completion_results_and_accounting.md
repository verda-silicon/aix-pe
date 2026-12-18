# 211. PE-2 configuration provenance: completion of the work package, results and execution accounting

> Status: **RESULTS OF AN AUTHORIZED ACTIVITY (owner, docs/210 item 2).** The four additional elaboration-only passes were made, each once, after the five pre-execution validations the owner required. **All four ended as declared beforehand. The work package now MEETS its acceptance criteria (docs/201 section 4; docs/203 item 7), ten of ten counted passes used.** The six passes of docs/208, the four failures among them, are preserved unchanged. No solver ran on a project design, nothing was simulated or synthesized, no functional RTL was modified. This document supersedes the verdict of docs/208 section 5 ("ACCEPTANCE CRITERIA NOT MET") from this date on; docs/208 is not edited and stays the record of the first attempt.

## 1. The five validations made BEFORE any pass (docs/210 item 2)

| required | what was done | evidence |
|---|---|---|
| validate the corrected clocked-process toy case | the toy of the self-tests (a clocked process and a memory) passes ST-1 to ST-9 with the corrected script. In addition a SECOND toy was written with the features of the engine models, because the first failure was a toy that was too simple: clocked processes with asynchronous reset, memories, nested generate blocks, an included instrumentation file with labelled assertions, a cover and `$past`, a parameterized submodule, a harness that passes some parameters and leaves others at the module default, among them a default that is an expression of another parameter | `tests/unit/test_cprov.py`, tests `test_rehearsal_*`; no project design, no solver |
| confirm the proc / read-back flow preserves actual parameter evidence | on the second toy: with `proc` before the JSON is written, every declared parameter of every module is read back, none more, with the ELABORATED value (a default expression `AW = KMAX` is read back as the number; a parameter the harness does not pass shows the module default; a submodule's parameter follows its instance). The three parameter recipes of the recorded checks were rehearsed: parameters set on a harness top; the engine itself as the top; defaults changed on the engine module and then the harness's own parameters. Two variants of one module in one model are BOTH reported | the same tests |
| establish fail-fast behaviour on the first unexpected failure | `tools/cprov.py` (version cprov-1.1): once a pass of the current authorization has failed, or its outcome was marked as not the declared expectation, `record_pass()` refuses every further pass and elaborates nothing. The runner declares the expected outcome of each pass in a file committed BEFORE the passes (`results/pe2_cprov/expect_r2.json`, commit `d94181c`) and stops at the first pass that differs from it | test `test_rehearsal_fail_fast_and_cumulative_limit`; `expect_r2.json` |
| review parameter-map completeness against all applicable candidate engine parameters | by reading, section 2 | section 2 |
| confirm evidence labels are derived from actual elaborated parameters | the label function takes only the per-parameter record built from the READ-BACK. Rehearsed: the same plan claim ("candidate") with three different elaborations (TW 8, NBW 1, CARB 0) is refused each time and labelled `CUSTOM(<that parameter>)`; a claimed-candidate value that was elaborated differently is classified `override`, not `candidate` | test `test_rehearsal_labels_come_from_the_read_back_not_from_what_the_plan_passed` |

The validations and the declared expectations were committed (`d94181c`) before the first pass.

## 2. Parameter-map review (by reading; no tool run on a design)

| module | declared parameters (pinned source) | in the map | finding |
|---|---|---|---|
| `mx_stream` | 17: R, C, KMAX, W, S, RW, CW, KW, PART, NC, TW, AW, NAW, NBW, SW, NCB, CARB | 17 | complete. The working-tree file and the pinned snapshot file are byte-identical |
| `mx_cell` | 2: W, S | 2 | complete |
| `win2f32` | 1: W | 1 | complete |
| `mx_feed` | 17 | 17 | complete; **not part of the isolated engine**: no check of the campaign elaborates it, and nothing is claimed for it |

| candidate value of each engine parameter, and where it comes from | |
|---|---|
| from a key of the candidate file | R 64, C 64, KMAX 128, NC 2, NCB 1, CARB 1, NBW 2 (key `BWR`), TW 10 |
| derived as the candidate build derives them | RW 7, CW 7, KW 8 (`tools/gen_params.py` line 104: log2 + 1); AW 128, SW 1, NAW 1 (`rtl/matrix_subsystem_top.sv` lines 71 to 75, from BW 128, KMAX 128, TOPO 0) |
| fixed by the candidate build (the subsystem top does not pass them) | W 48, S 24, PART 1 |

| observation | consequence |
|---|---|
| **the candidate file lists RW '4', CW '4', KW '5' under "not named by the run so at the rtl default".** Those are the default TEXTS of the subsystem top. The build never uses them: `generics()` always overwrites the three widths from R, C, KMAX (7, 7, 8 at the candidate size), and the simulator read-back of docs/208 shows 7, 7, 8 | the map derives the three widths and does not read those keys. **The candidate file's own description of these three entries is inaccurate.** `spec/` is pinned and was not edited; reported here for the owner |
| TW: `generics()` sets TW = 10 explicitly; the subsystem top's default is also 10; the engine MODULE's default is 8 | the origin of erratum E-TW, unchanged |
| the subsystem top passes AW, NAW, NBW, SW, NCB, CARB to the engine; the formal harness tops pass NBW, NCB, CARB and leave AW, NAW, SW at the module defaults | at KMAX 128 the defaults equal the candidate's values (128, 1, 1); at the reduced size KMAX 4 the default AW is 4: a DECLARED difference of that size, not an oversight (section 3) |
| version and scope | the map is `pmap-1.1`, the tool `cprov-1.1` for the passes (now `cprov-1.2`: one function split out for the campaign runner, no change of behaviour). Both state their scope: verification executed after commit `eec92aa`; earlier records are PRE-CP and are not relabelled. No parameter entry changed between map versions (checked by a test against the committed 1.0 text) |

## 3. The four passes (each once; `results/pe2_cprov/attempts_r2.jsonl`, `pass_r2_*.json`, `dryrun_r2.json`)

Model of every pass: the harness top `fc_top` with the instrumented engine copy and the control abstraction, as the recorded `s1c_*` checks build it; elaboration only (`read_verilog; chparam; hierarchy; proc; write_json`).

| # | pass | what the plan passed | read back from the elaboration (`mx_stream`) | consistency | label (computed) | configuration hash | declared expectation |
|---|---|---|---|---|---|---|---|
| 7 | `r2_tw8_4x4k4` (negative control) | 4 x 4, KMAX 4; **TW 8 typed in, as the earlier tools did**; the rest through the map | R 4, C 4, KMAX 4, RW 3, CW 3, KW 3, **TW 8**, NC 2, NCB 1, CARB 1, NBW 2, AW 4, NAW 1, SW 1, W 48, S 24, PART 1 | **REFUSED**: "mx_stream.TW: elaborated 8 (override: typed into the runner ...), candidate 10 ...: UNDECLARED DIFFERENCE". It is the ONLY undeclared difference | `CUSTOM(AW, C, CW, KMAX, KW, R, RW, TW)` | `13f3959f6de690a6` | met |
| 8 | `r2_cand_4x4k4` | 4 x 4, KMAX 4; every other value through the map | as above with **TW 10** | ACCEPTED | `CANDIDATE-REDUCED(AW, C, CW, KMAX, KW, R, RW)` | `8d317652b6ff0b42` | met |
| 9 | `r2_cand_16x16k128` | 16 x 16, KMAX 128 | R 16, C 16, KMAX 128, RW 5, CW 5, KW 8, TW 10, NC 2, NCB 1, CARB 1, NBW 2, AW 128, NAW 1, SW 1, W 48, S 24, PART 1 | ACCEPTED | `CANDIDATE-REDUCED(C, CW, R, RW)` | `09a319dc8e6f03d6` | met |
| 10 | `r2_cand_64x64k128` | 64 x 64, KMAX 128 | **R 64, C 64, KMAX 128, RW 7, CW 7, KW 8, TW 10, NC 2, NCB 1, CARB 1, NBW 2, AW 128, NAW 1, SW 1, W 48, S 24, PART 1: all seventeen EQUAL to the candidate** | ACCEPTED | **`CANDIDATE`** | `b6744d0b93cbee95` | met |

In every pass the abstraction's `mx_cell` (W 48, S 24) and `win2f32` (W 48) were read back as well: ACCEPTED, `CANDIDATE` (hashes `ea2595522ffd7012`, `600acf2c15e021a4`). No parameterized module other than the harness top and these three appeared.

**The E-TW negative control is thereby demonstrated on an actual elaboration of the engine in the formal flow:** a model built with the tag width the earlier tools typed is refused before anything could be verified under a candidate label, on the value the tool ELABORATED, with the parameter, both values and both sources named. Self-test ST-2 on the engine, skipped in docs/208, now runs on this recorded read-back and passes.

## 4. Acceptance of the work package (docs/201 section 4; docs/203 item 7; docs/210 item 2)

| criterion | docs/208 | now |
|---|---|---|
| nine components | implemented | implemented; C-3, C-4, C-6 are now CALLED by a campaign runner (`tools/pe2_cc.py`): configuration hash, label and model hash in every ledger line (the open point (b) of docs/208 section 6) |
| nine directed self-tests | ST-2 on the engine NOT RUN | **all pass, ST-2 on the engine included** (21 tests in `tests/unit/test_cprov.py`, toy elaborations only) |
| actual elaborated-parameter consistency, not a hashed manifest | simulator flow only | **both flows on the engine** |
| TW = 8 against TW = 10 negative control before a candidate-labelled execution | not demonstrated | **demonstrated** (pass 7) |
| dry run: configuration records and labels for the three sizes, without executing a check | not produced | **produced** (passes 8 to 10; `dryrun_r2.json`) |
| existing infrastructure self-tests | 6 passed | `tools/vinfra.py` is byte-identical to the file those tests passed on; **they were NOT run again: no toy solver budget is released (docs/210 item 2)** |
| limits | 6 of 6 | **10 of 10 cumulative.** Project simulation 0; project solver 0; synthesis 0; functional RTL modification 0 |
| attempts preserved | six lines | `attempts.jsonl` (six lines, byte-identical to commit `eec92aa`) and `attempts_r2.jsonl` (four lines) |
| **verdict** | NOT MET | **ACCEPTANCE CRITERIA MET.** The condition of the campaign's release (docs/203 item 8; docs/210 item 3) is satisfied as far as the work package is concerned; the sufficiency review and preregistration are docs/212 |

## 5. What the read-backs say about the existing evidence (input to docs/213)

| | |
|---|---|
| a model built by the formal harness top with the earlier tools' values | differs from the candidate's isolated-engine parameters in **TW only** (pass 7 replays that recipe at 4 x 4: one undeclared difference). The recorded checks of docs/171 and docs/176 themselves have no read-back (they are PRE-CP); that they elaborated the same values is by reading of their tools, which typed the same five values |
| the simulation bench (docs/208) | TW 10, **CARB 0, NBW 1**: two undeclared differences |
| the full candidate isolated-engine parameters | elaborated for the first time in pass 10, in the formal flow, elaboration only. **No verification result existed at them before the campaign of docs/212** |

## 6. Execution accounting of the provenance completion

| class | authorized (docs/210 item 2) | executed |
|---|---|---|
| elaboration-only passes of project designs | 4 (cumulative 10) | **4, all OK; cumulative 10 of 10: 4 failed (docs/208), 6 OK** |
| toy elaborations (self-tests; no solver) | permitted | the self-test file, several times during development |
| toy solver time | none released | **0** (the solver-invoking test files were not run) |
| project solver execution | 0 | 0 |
| project simulation | 0 | 0 |
| synthesis | 0 | 0 |
| functional RTL modification | 0 | 0 |
| wall time of the four passes | - | 2 min 46 s, of which the 64 x 64 pass 2 min 35 s |
