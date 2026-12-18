# 201. PE-2 configuration provenance: tooling implementation specification and bounded infrastructure work-package proposal

> Status: **SPECIFICATION AND WORK-PACKAGE PROPOSAL; DOCUMENTATION ONLY** (owner, docs/194 item 9). The requirements CP-1 to CP-8 of docs/189 are **APPROVED by the owner as MANDATORY for future candidate verification.** This document says how they would be implemented and proposes a bounded work package. **Nothing is implemented and nothing was executed under this authorization:** no file under `tools/`, `tests/` (other than the record test of this submission), `spec/` or `config/` is added or changed for it. The work package needs its own authorization. Recorded results are not relabelled (docs/189 section 4 stands).

## 1. What must exist at the end

| required by the owner | requirement | delivered by |
|---|---|---|
| complete resolved parameter manifests | CP-1 | component C-1 |
| parameter-source provenance | CP-2 | C-2 |
| candidate consistency checks | CP-3 | C-3 |
| configuration hashes | CP-4 | C-4 |
| rule-derived evidence labels | CP-5 | C-5 |
| (also approved with docs/189) model-build binding; complete source list; no silent relabelling | CP-6, CP-7, CP-8 | C-6, C-7, C-8 |

## 2. Components (specification)

All inside the existing infrastructure module `tools/vinfra.py` and its callers; the infrastructure still "runs no design by itself" beyond elaboration for read-back.

| # | component | specification | where |
|---|---|---|---|
| **C-0** | the candidate reader and the name map | a function that reads `spec/pe1_5/candidate_configuration.yaml` at its recorded sha256 and returns its engine-relevant keys; a NEW committed table `spec/pe2/parameter_map.yaml` that states, per design module and parameter, the candidate key it comes from or the rule that derives it (for example the engine's `NBW` from the file's `BWR`; `AW` from `KMAX`; `RW`, `CW`, `KW` from sizes), or "no candidate key" with the value the candidate build uses and the file and line that fix it (for example `TW` in the generator). The table is data, reviewed, hashed in every manifest. **It must cover EVERY parameter in the module's declaration; a parameter absent from the table fails C-3** | `tools/vinfra.py`; `spec/pe2/parameter_map.yaml` (new) |
| **C-1** | resolved-parameter read-back | FORMAL and STRUCTURAL and SYNTHESIS runs: after elaboration (`hierarchy`, parameters applied) the infrastructure writes the design as JSON and reads, for every instance of a parameterized module of the design under verification, the parameter values the tool actually elaborated; it does not copy what the runner intended. SIMULATION runs: the same values read from the simulator's elaboration of the same sources (its structured elaboration output), or, where that is not available for a bench, from an elaboration-only pass of the engine instance with the bench's overrides; a run for which no read-back can be produced is refused. Derived widths that determine structure are recorded as resolved values | `tools/vinfra.py`: `resolved_parameters()` |
| **C-2** | source classification | each resolved value is classified by comparing the plan with the read-back: `candidate` (equal to the mapped candidate value AND the plan took it through C-0); `default` (not overridden by anything; equal to the module's declared default, read from the source); `harness` (fixed by the harness top, with the reason field of the plan); `override` (set by the plan, with its plan entry). A value typed into a tool and passed as a parameter is `override` whatever it equals. The classification is recorded per parameter | `tools/vinfra.py`: `classify()` |
| **C-3** | pre-execution consistency check | a ledgered record of kind `config`, written before the first check of every distinct configuration: per parameter EQUAL, DIFFERENT BY DECLARATION (the preregistered plan names parameter, value, reason), or DIFFERENT UNDECLARED. **Any UNDECLARED difference, any unmapped parameter, or a candidate-file hash different from the one the plan was preregistered with, refuses every check of that configuration before any solver or simulator starts.** The refusal is itself a ledger line | `Ledger`; `formal_check()` and the simulation runner call it first |
| **C-4** | configuration hash | sha256 over the canonical serialization of: the resolved parameters with their sources (C-1, C-2), the candidate file's hash, the name map's hash. Written into the manifest, the planned and the result ledger lines, and every generated results table. The manifest key (which identifies a run) includes it | `manifest()`, `Ledger`, the report helpers |
| **C-5** | labels by rule | a pure function of the C-3 record: `CANDIDATE` (no difference); `CANDIDATE-REDUCED(p1, ...)` (only declared differences, listed); `DEFAULT(p1, ...)` (every parameter at the module default except those listed); `CUSTOM(p1, ...)` otherwise. Generated documents print it; no tool or document writes a label by hand | `tools/vinfra.py`: `label()` |
| **C-6** | model-build binding | the manifest records the sha256 of the model file the solver or simulator actually read; model caches are keyed by the hashes of every source, of the building tool file, and the configuration hash; a marker file is no longer a cache key | `formal_check()`; the stage runners' caches |
| **C-7** | complete source list | the source list of a manifest is taken from the elaboration (every file read, included files as well), not from a hand-kept list | `manifest()` |
| **C-8** | document check | a unit-level check over generated and hand-written result documents: every cited check name resolves to a ledger line; where that line has a configuration hash, a label in the citing text agrees with C-5; records made before this infrastructure are cited as `PRE-CP` with their stated parameters | a test under `tests/unit` |

## 3. Self-tests required (each on a deliberately broken example; docs/94's rule for every infrastructure item)

| test | broken example | expected |
|---|---|---|
| ST-1 | a toy module with a parameter left at its default while the plan says "candidate" | C-2 classifies `default`; C-3 reports DIFFERENT UNDECLARED; nothing runs |
| ST-2 | **the E-TW case itself:** the engine's parameter list with TW = 8 passed and the candidate file saying 10 | refused before any check; the refusal names TW, 8, 10 and both sources |
| ST-3 | a declared reduction (R = C = 4) | passes; label `CANDIDATE-REDUCED(R, C, KMAX, RW, CW, KW)` |
| ST-4 | a parameter present in the module and absent from the name map | refused |
| ST-5 | two runs differing in one resolved parameter | different configuration hashes; different manifest keys |
| ST-6 | a cached model whose source changed | not reused |
| ST-7 | a change in an included file | the manifest key changes |
| ST-8 | a document citing a result under a label the infrastructure did not compute | the document check fails |
| ST-9 | the candidate file edited after preregistration | refused (hash mismatch) |

The self-tests use the toy module of the existing infrastructure tests wherever possible. ST-2 and ST-3 need the engine's parameter LIST and one elaboration-only read-back of the unmodified engine; they prove nothing about the engine.

## 4. Work package (PROPOSED; needs its own authorization; nothing started)

| WP | content | deliverable | bound |
|---|---|---|---|
| WP-1 | C-0: candidate reader; the name map for `mx_stream`, `mx_cell`, `win2f32`, `mx_feed`, written by reading the module declarations, the generator `tools/gen_params.py` and the subsystem top, and reviewed against them | `spec/pe2/parameter_map.yaml`; reader with unit tests | documentation and Python only; no tool run |
| WP-2 | C-1, C-2 for formal, structural and synthesis runs | read-back and classification with ST-1, ST-4 | elaboration of the toy module; **at most 4 elaboration-only passes of the unmodified engine** (no solver) |
| WP-3 | C-3, C-4, C-5 | consistency record, hash, labels; ST-2, ST-3, ST-5, ST-9 | no design run |
| WP-4 | C-6, C-7 | cache keys, model hash, source discovery; ST-6, ST-7 | toy module |
| WP-5 | C-1 for simulation runs | read-back from the simulator's elaboration for the engine bench | **at most 2 elaboration-only builds of the engine bench; no simulation run** |
| WP-6 | C-8 and the migration note | document check; ST-8; a table mapping every existing ledger to its `PRE-CP` label (docs/189 section 4), generated by reading existing manifests | no run |

| limit proposed for the whole package | value |
|---|---|
| solver time | the toy-module self-tests only, as the existing infrastructure tests: 120 seconds in total, 30 seconds per check |
| simulations of a project design | zero |
| elaboration-only passes of project designs | 6 (4 formal-flow, 2 simulator), each recorded |
| synthesis runs | zero |
| changes to `rtl/`, `formal/` harnesses, recorded results, ledgers or manifests | zero. Existing stage runners (`tools/pe2_fc.py`, `tools/pe2_fr.py` and earlier) are NOT edited: their hashes are in recorded manifests; new campaigns use new runner files |
| acceptance of the package | ST-1 to ST-9 pass; the existing infrastructure self-tests still pass; a dry run of the consistency check on the plan of docs/188 section 4 produces, WITHOUT executing any check, the `config` records and labels for its three sizes at TW = 10 |
| stop condition | a read-back that cannot be made complete for some module or bench: stop and report which parameters are not recoverable, instead of falling back to the plan's values |

## 5. Order of use (owner, docs/194 item 9)

| step | content | status |
|---|---|---|
| 1 | this work package | PROPOSED; not authorized |
| 2 | the targeted TW = 10 campaign (docs/188 section 4: 13 structural and 8 solver checks), preregistered with configuration records from step 1 | planning baseline accepted by the owner; subject to preregistration and explicit budget release; **in the first applicable formal budget, after step 1** (proposed inside the Stage 3 formal budget as group F-TW, docs/200 section 7.2, or as its own small budget if Stage 3 is not authorized first) |
| 3 | every later candidate verification (Stage 3 onward) | mandatory use of CP-1 to CP-8 |

## 6. Open reading that needs no tool (listed in docs/193; still not done)

A parameter-by-parameter comparison of the recorded simulation baselines' configurations with the candidate file, from existing manifests and runner files. By reading so far: the simulation bench declares TW = 10; the formal checks used 8 (docs/189 section 4). **The distinction stands: simulation evidence at TW = 10, formal evidence at TW = 8.** WP-6's migration table would complete this reading as a generated artifact.
