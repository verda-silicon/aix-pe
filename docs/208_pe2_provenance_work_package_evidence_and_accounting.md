# 208. PE-2 configuration-provenance work package: implementation, self-test evidence, execution accounting; the TW = 10 campaign was NOT released

> Status: **RESULTS OF AN AUTHORIZED WORK PACKAGE (owner, docs/203 item 7), WITH AN UNFAVOURABLE OUTCOME, PRESERVED.** The nine components are implemented and the nine directed self-tests pass on the toy module. **The work package did NOT meet its acceptance criteria within its limits: all four counted formal-flow elaboration passes of the engine FAILED on a defect of the read-back script, and the six-pass limit was thereby exhausted before the TW = 8 against TW = 10 negative control could be demonstrated on an actual elaboration of the engine. Under the owner's conditions (docs/203 items 7 and 8) the work stopped there and the targeted TW = 10 verification campaign was NOT run.** No solver check of a project design, no project RTL simulation, no synthesis and no functional RTL modification was made. Every attempt, the failed ones included, is in `results/pe2_cprov/attempts.jsonl`. TW = 10 candidate equivalence remains NOT ESTABLISHED.

## 1. What was implemented

| component (docs/201) | where | state |
|---|---|---|
| C-0 candidate reader and parameter map | `tools/cprov.py` `candidate()`, `declared_parameters()`; `tools/cprov_parameter_map.yaml` (48 lines: every declared parameter of `mx_stream`, `mx_cell`, `win2f32`, `mx_feed`, with the candidate key, the derivation or the fixing line) | implemented; checked against the four module declarations by a self-test |
| C-1 resolved-parameter read-back | `resolved_yosys()` (formal, structural, synthesis flows), `resolved_verilator()` and `parse_verilator_tree()` (the simulator's elaboration, `--json-only`) | implemented. **Simulator flow: DEMONSTRATED on the engine (2 passes). Formal flow: demonstrated on the toy module only; on the engine all 4 counted passes FAILED** (section 3) |
| C-2 source classification | `classify()` | implemented; toy self-tests |
| C-3 consistency check with refusal | `consistency()`, exception `Refused` carrying the per-parameter record | implemented; toy self-tests; exercised on the engine's parameter list as read back by the simulator (section 4) |
| C-4 configuration hash | `config_hash()`, `combine()` | implemented; toy self-test |
| C-5 labels by rule | `label()` | implemented; toy self-tests; engine labels in section 4 |
| C-6 model binding and cache keys | `model_binding()`, `cache_key()` | implemented; toy self-test. Not yet used by a campaign (none ran) |
| C-7 source closure with included files | `sources_closure()` | implemented; toy self-test. It scans `` `include `` directives recursively; it does not take the file list from the elaborator itself (a deviation from docs/201's wording, stated) |
| C-8 document check | `doc_check()` | implemented; self-test on constructed text. No campaign document exists to check |

**Deviations from docs/201, each deliberate and stated.** (1) The code is a NEW module `tools/cprov.py`, not an edit of `tools/vinfra.py`: recorded manifests and earlier tests depend on that file, and a new campaign can call both. (2) The parameter map is `tools/cprov_parameter_map.yaml`, not `spec/pe2/parameter_map.yaml`: a historical record test requires `spec/` to stay byte-identical, and the map is tool data. (3) C-7 as above. (4) The ledger and manifest integration of C-3, C-4 and C-6 (docs/201: called first by the check functions; hash in every ledger line) exists as functions; the runner that would call them for a campaign was not written, because the campaign was not released.

## 2. The nine directed self-tests (toy module; `tests/unit/test_cprov.py`)

| test | broken example | result |
|---|---|---|
| ST-1 | a parameter left at its module default while the plan claims "candidate" | classified `override` (a claim does not make it candidate) or `default`; consistency REFUSED, naming the parameter, both values and both sources. PASS |
| ST-2 (toy form) | tag width 8 passed where the candidate says 10 | REFUSED before anything else; the candidate configuration passes with label CANDIDATE. PASS |
| **ST-2 (on the engine's own elaboration)** | the E-TW case on a read-back of the real engine in the formal flow | **NOT RUN: SKIPPED.** It replays the recorded read-back of counted pass 1, which failed (section 3). The test is present and skips with that reason |
| ST-3 | a declared reduction | accepted; label `CANDIDATE-REDUCED(D, LW, W)` computed. PASS |
| ST-4 | a parameter absent from the map; a module absent from the map | REFUSED. PASS |
| ST-5 | two runs differing in one resolved parameter; and in the SOURCE of one value | different configuration hashes. PASS |
| ST-6, ST-7 | a changed source; a changed included file; a missing include | different cache keys; the included file is found from the source; the missing include is refused. PASS |
| ST-8 | a document citing a label or hash the infrastructure did not compute; a pre-provenance record cited with a label | findings reported. PASS |
| ST-9 | the candidate file changed after preregistration | REFUSED. PASS |
| map coverage | the real map against the four module declarations; the candidate tag width | every declared parameter mapped; candidate TW = 10; the module default is 8. PASS |

Run on the committed tree: section 6. The toy module was extended after the failure of section 3 with a clocked process and a memory; with the original script that toy now fails in the same way (verified once, on the toy), which is what the first version of the self-tests lacked.

## 3. The counted elaboration-only passes (limit: six) and the failure

| # | time | pass | tool | result |
|---|---|---|---|---|
| 1 | 21:32:30 | `tw8_4x4k4`: the harness top `fc_top` at 4 x 4 with TW = 8 as the earlier tools typed it (the negative control) | Yosys | **FAILED**: "Module ... mx_stream contains processes, which are not supported by JSON backend (run `proc` first)" |
| 2 | 21:32:31 | `tw10_4x4k4` | Yosys | **FAILED**, the same error |
| 3 | 21:32:35 | `tw10_16x16k128` | Yosys | **FAILED**, the same error |
| 4 | 21:34:03 | `tw10_64x64k128` | Yosys | **FAILED**, the same error |
| 5 | 21:34:03 | `sim_8x8k16`: the Stage 1 / Stage 2 simulation bench exactly as `tools/pe2_s1.py` builds it, elaboration only | Verilator `--json-only` | OK |
| 6 | 21:34:06 | `sim_64x64k128` | Verilator `--json-only` | OK |

| | |
|---|---|
| the defect | the read-back script was `read_verilog; chparam; hierarchy; write_json`. Yosys's JSON writer refuses a module that still contains processes; the engine has clocked processes, so `proc` is needed before `write_json`. One missing word |
| why the self-tests did not catch it | the toy module of the first self-tests had only continuous assignments. **A test design error of the implementer** |
| why four passes were spent on one defect | the pass runner continued with the next pass after a failure instead of stopping at the first. **A second error of the implementer.** The runner now stops at the first failed formal-flow pass; that change was made after the counted run and is marked in the file |
| what was changed afterwards, on the toy only | `proc` added to the read-back script; the toy given a clocked process and a memory. **No project design was elaborated again:** the limit of six is exhausted and was respected |
| consequence | no resolved parameters of the engine exist from the formal flow, at TW = 8 or at TW = 10; the acceptance dry run has no configuration record for any of the three sizes |

## 4. What the two successful passes established (the simulator's elaboration of the real engine)

The Stage 1 and Stage 2 isolated-engine simulation bench, built as recorded (`legacy/tb/p51.py`, configuration `full_streaming`, sizes passed by `-G`), elaborates `mx_stream` with exactly its seventeen declared parameters as follows (read back from the elaboration tree; nothing simulated):

| parameter | 8 x 8, KMAX 16 | 64 x 64, KMAX 128 | candidate | consistency at 64 x 64 |
|---|---|---|---|---|
| R, C, KMAX | 8, 8, 16 | 64, 64, 128 | 64, 64, 128 | EQUAL |
| RW, CW, KW | 4, 4, 5 | 7, 7, 8 | 7, 7, 8 | EQUAL |
| **TW** | **10** | **10** | **10** | **EQUAL** |
| NC, NCB | 2, 1 | 2, 1 | 2, 1 | EQUAL |
| **CARB** | **0** | **0** | **1** | **DIFFERENT UNDECLARED** |
| **NBW** | **1** | **1** | **2** | **DIFFERENT UNDECLARED** |
| AW, NAW, SW | 16, 1, 1 | 128, 1, 1 | 128, 1, 1 | EQUAL |
| W, S, PART | 48, 24, 1 | 48, 24, 1 | 48, 24, 1 | EQUAL |

| outcome of the consistency check (recorded in `results/pe2_cprov/dryrun.json`) | |
|---|---|
| `sim_64x64k128` | **REFUSED AS CANDIDATE**; label computed: `DEFAULT(C, CW, KMAX, KW, R, RW)`; configuration hash `04f59ef52dfc7cb1` |
| `sim_8x8k16` | **REFUSED AS CANDIDATE**; label `CUSTOM(AW, C, CARB, CW, KMAX, KW, NBW, R, RW)`; hash `c9e64cf1e1cf54fa` |
| reasons, both | "mx_stream.CARB: elaborated 0 (default: module default `0`), candidate 1 ... UNDECLARED DIFFERENCE"; "mx_stream.NBW: elaborated 1 (default: module default `1`), candidate 2 ... UNDECLARED DIFFERENCE" |
| also read back | `mx_cell` W 48, S 24; `win2f32` W 48; `mx_feed` with its seventeen parameters (BWR = 1, PF = 1, NP = 1 in the bench against the candidate's BWR = 2, PF = 2); the bench `tb_mxs` itself: TW 10, NCB 1, CARB 0, BWR 1 |
| limit of the classification shown | values the bench fixes are reported with source `default` in this record, because the plan passed to the check named only the sizes; the bench's own choices were not entered as `harness`. The VALUES and the comparison are unaffected |

**So the provenance check did what it was built for, on the real engine, in the simulator flow: it refused to label a configuration "candidate" on actual elaborated parameters, for two parameters nobody had compared.** It is a different mismatch from TW 8 against 10, and it is in the simulation evidence, not the formal evidence.

**Consequence for how the existing evidence is described (no result changes; nothing is relabelled silently):**

| evidence | tag width | CARB | NBW | standing against the candidate (TW 10, CARB 1, NBW 2) |
|---|---|---|---|---|
| Stage 1 and Stage 2 isolated-engine SIMULATION baselines (44 and 52 runs) | 10 | 0 | 1 | **not the candidate configuration: two parameters differ.** They were recorded as the baseline of the pinned engine in configuration `full_streaming`, and stay exactly that |
| FORMAL results of docs/171 and docs/176 called "candidate" | 8 | 1 | 2 | not the candidate configuration: tag width differs (erratum E-TW) |
| the equivalence disposition | 8 | 1 | 2 | "WITH TW=8" as recorded by the owner; unchanged |
| any isolated-engine evidence at the full candidate engine parameters | - | - | - | **none exists in either flow.** The PE-1.5 candidate itself was simulated through the subsystem top, which is a different body of evidence and was not re-examined here |

The owner's distinction "TW = 10 simulation evidence against TW = 8 formal evidence" stands and is now sharper: the two bodies of evidence differ in THREE engine parameters, not one, and neither is at the candidate's.

## 5. Acceptance of the work package, criterion by criterion (docs/201 section 4; docs/203 item 7)

| criterion | met? |
|---|---|
| nine components implemented | yes (section 1), with the stated deviations |
| nine directed self-tests | ST-1, ST-3 to ST-9 and the toy form of ST-2: PASS. **ST-2 on the engine's formal-flow elaboration: NOT RUN** |
| "actual elaborated-parameter consistency, not merely hashing a supplied manifest" | demonstrated for the SIMULATOR flow on the engine; for the FORMAL flow on the toy only |
| **"the TW=8 versus TW=10 negative control to detect the mismatch before a candidate-labelled verification execution"** | **NOT DEMONSTRATED on an actual elaboration of the engine.** Demonstrated on the toy form only |
| the dry run: configuration records and labels for the three sizes at TW = 10, without executing a check | **NOT PRODUCED** (no read-back) |
| existing infrastructure self-tests still pass | yes: `tests/unit/test_vinfra.py`, 6 passed |
| limits | six elaboration passes: 6 used (4 failed). Toy solver time: the existing infrastructure self-tests, 2.4 s wall for the whole file, of 120 s. Project RTL simulation: zero. Synthesis: zero. Functional RTL modification: zero |
| attempts and failures preserved | `results/pe2_cprov/attempts.jsonl` (six lines); `pass_sim_*.json`; `dryrun.json` |
| **verdict** | **ACCEPTANCE CRITERIA NOT MET. The work package could not establish the required provenance guarantees for the formal flow within its limits. STOPPED, as instructed** |

## 6. The TW = 10 campaign: NOT RELEASED, NOT RUN

The owner released the campaign "after the provenance work package is complete and its acceptance criteria are met". They are not met. Therefore: no preregistration was written, no check of the 13 structural and 8 solver checks was executed, 0 of the 7,200 solver-seconds were used, and no retry or substitute was attempted.

| exact remaining obligation | |
|---|---|
| for the work package | (a) a formal-flow read-back of the engine with the corrected script: the negative control (TW = 8, refused) and the three sizes at the candidate's tag width; (b) the runner that puts the consistency record, configuration hash and model hash into manifests and ledger lines |
| what (a) needs | **four elaboration-only passes of the unmodified engine beyond the exhausted limit: a new authorization.** No solver, no simulation. The corrected script is in `tools/cprov.py`; it has been exercised on the toy only |
| for the campaign | everything: preregistration, the 13 structural and 8 solver checks, the tag-width-independence check for the job-length model |
| unchanged meanwhile | **TW = 10 candidate equivalence: NOT ESTABLISHED.** The disposition "WITH TW=8" stands. IO-K and the converter-domain restrictions stand |

## 7. Complete execution accounting of this round

| class | authorized | executed |
|---|---|---|
| elaboration-only passes of project designs (work package) | 6 | **6: 4 Yosys FAILED, 2 Verilator OK** |
| toy-module elaborations (self-tests; unlimited by the authorization, no solver) | - | the self-test file, run several times during development and once on the committed tree; one extra toy elaboration to confirm the old script fails on the new toy |
| solver time on the toy module | 120 s | the existing infrastructure self-tests once: 2.4 s wall for the file (solver time below that) |
| solver time on a project design | 0 (work package); 7,200 s (campaign, conditional) | **0; campaign not released** |
| project RTL simulation | 0 | 0 (the Verilator passes built no model and ran nothing) |
| synthesis, STA | 0 | 0 |
| functional RTL modification | 0 | 0 |
| reading of existing artifacts without a tool run | - | the two stored elaboration trees were parsed again to separate declared from local parameters |
| CI | not triggered | not triggered |

## 8. Files

| | |
|---|---|
| added | `tools/cprov.py`; `tools/cprov_parameter_map.yaml`; `tools/pe2_cprov_run.py`; `tests/unit/test_cprov.py`; `results/pe2_cprov/attempts.jsonl`, `pass_sim_8x8k16.json`, `pass_sim_64x64k128.json`, `dryrun.json` |
| not changed | `tools/vinfra.py` and every recorded runner; every ledger and manifest of earlier stages; `rtl/`, `formal/`, `spec/`, `config/`, `model/` |
| not in the repository | the two elaboration trees (7 MB and 76 MB) under `build/`, which is not tracked; their parameter content is in the `pass_sim_*.json` files |
