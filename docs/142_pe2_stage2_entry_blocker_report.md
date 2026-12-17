# 142. PE-2 Stage 2 entry: BLOCKER REPORT and status of everything the Stage 2 review asked for

> Status: SUBMISSION for the owner's review (decision: docs/137). **Stopped before Stage 2: no Stage 2 run was started.** The PE-1.5 Docker regression, the prerequisite of the Stage 2 release, FAILED in both authorized invocations (docs/138); the prerequisite is not met and not waived. The real-tensor evaluation is stopped by a storage blocker (docs/141). Stage 3 is not started. Architecture A remains normative; Architecture B is recommended and unapproved; no production default, contract or `aix-arch` file was changed; the closure tag is at `be36f63`. All inherited integration gates remain in force.

## 0. In one paragraph

Three things were authorized and one of them gates another. (1) The Docker regression ran exactly as established, then once more with git added to the image: under the CI's Verilator 5.020 all 59 lint configurations are clean and 198 of 200 unit tests pass, but the regression's criterion (every command exits 0) is not met, for two reasons that are not about the design: the established image has no Yosys, which one report check calls, and one generated document of the tag differs in one number between Python 3.11 and 3.12. (2) Stage 2 was released subject to that prerequisite; it is fully preregistered and tooled (docs/139) and has consumed nothing. (3) The Qwen3-8B evaluation is preregistered with a confirmed revision and licence, and blocked by disk space. The architecture handoff is final (docs/140).

## 1. What the Stage 2 review asked for (docs/137 item 11)

| item | state | where |
|---|---|---|
| updated Stage 1 disposition and carried formal obligation | recorded | section 2 |
| Docker regression status and evidence | **FAILED twice; NOT ESTABLISHED; authorization exhausted** | docs/138 section 5; `results/pe1_5_docker/` |
| CI status | NO RESULT — ACCOUNT BILLING REFUSAL | section 4 |
| exact Stage 2 source manifests | NOT PRODUCED (no run). The sources and the one mechanical derivation are fixed in `results/pe2_s2/plan.json` (sha256 of the pinned `mx_stream.v` `89c2bc9e…` and of the W = 56 copy `8670ef79…`, one differing line) | docs/139 |
| numerical and protocol differential results | NONE (not run) | - |
| formal evidence and limitations | NONE for Stage 2 (not run); three harnesses written, never elaborated in a counted run | `formal/pe2_s2/` |
| matched synthesis comparisons | NONE (not run) | - |
| structural feasibility recommendation | NONE possible: no evidence | section 5 |
| unresolved physical timing and area questions | all open; the physical targets are NOT EVALUATED | docs/140 section 4 |
| real-tensor evaluation results or blockers | BLOCKED: storage (16 GiB free; 16.4 GB download) | docs/141 |
| architecture handoff status | final package prepared; not delivered into `aix-arch` | docs/140 |
| complete independent budget records | section 6 | |

## 2. Stage 1: disposition and carried obligation

**STAGE 1 — SIMULATION BASELINE ACCEPTED; FORMAL OBLIGATION OPEN; LIMITED STAGE 2 ENTRY AUTHORIZED** (owner, docs/137). Not a PASS.

| | status |
|---|---|
| 44 preregistered simulation runs | ACCEPTED as the existing-engine numerical regression baseline |
| 16 interface assertions, 12 cycles from reset and 10 cycles reset-free, 4 x 4, KMAX = 4 | ACCEPTED within that demonstrated scope only |
| the original 20-cycle check, 16-cycle reset-free check, induction | NOT ESTABLISHED; the three TIMEOUT records stand in `results/pe2_s1/ledger.jsonl`; the contingency depths do not satisfy the original criterion; nothing is generalized to all reachable states or other scales |
| further Stage 1 solver work | none authorized; none done |
| **carried obligation S1-F** | the interface guarantees of the existing engine beyond the bounded depths. Before Stage 3 changes job-control semantics, a targeted PROOF-DECOMPOSITION AND CLOSURE PLAN is submitted (not a repeat of the timed-out monolithic checks). Not started; owed before Stage 3 entry. Stage 2's equivalence checks, had they run, would not discharge it: equivalence to the existing engine is not its correctness |

Runner defect of Stage 1 (owner's item 2): the runner did not create the parent of the simulator build directory; one development run ended ERROR (ledger id 0, counted); corrected in `tools/pe2_s1.py` (`_child` creates the directory) before any study run; the two other infrastructure findings and their corrections are in docs/133 section 4.4.

## 3. Infrastructure and test integrity

| | local | CI |
|---|---|---|
| verification infrastructure (snapshot, manifests, ledgers with budgets, property-count audit, activation check, assumption provenance, canaries, no rerun after timeout) | READY: 6 self-tests on a toy module pass; used on one real design (Stage 1). One optional hook was added for Stage 2 (extra Yosys commands before model export, recorded in the manifest when used; unused so far) | **NOT VALIDATED: the job `verification-infrastructure` has never executed (billing refusal)** |
| Stage 2 tooling (`tools/pe2_s2.py`) | written; the synthesis and path-analysis functions were exercised on the toy module only (the path tool's longest path equals `ltp`'s); never run on a design | not in CI |
| protected-file integrity | see below | never executed |

**Review of the narrowed closure test (owner's item 2).** The narrowing (`--diff-filter=MD` in `tests/unit/test_pe1_5_closure.py`) kept detecting modifications and deletions but had a gap: `git diff` detects renames by default, so a protected file that was renamed (or deleted while a similar file was added) would have been reported as a rename and filtered out. No such change exists in the repository. The protection is now stated directly in `tests/unit/test_protected_tag_files.py`, without a diff filter: every one of the more than 1,300 files of the tag under `rtl`, `sim`, `synth`, `config`, `spec`, `legacy`, `provenance`, `formal`, `model`, `results`, the contract documents (docs/30, 39, 60, 93, 95), the `Makefile` and the established Dockerfile must have exactly the tag's blob, in the working tree and in the commit; a self-check shows the comparison flags a modified and a missing file. Two files differ from the tag and are pinned instead to the commit of the owner-directed change (docs/96, `795486f`): `spec/pe1_5/proof_obligations.yaml` (OB-2 qualified) and docs/95 (one erratum block). Additions are allowed only under `formal/pe2_*`, `model/pe2/`, `results/pe2*` and `results/pe1_5_docker/` (the record of docs/138); none under `rtl`, `sim`, `synth`, `config`, `spec`, `legacy`, `provenance` or the existing model directories. Production defaults (the eight subsystem parameters at 0; accumulator `W = 48` in the three engine files) and the tag position are asserted.

## 4. CI

**NO RESULT — ACCOUNT BILLING REFUSAL.** Exact annotation on every job (latest run 49992442545, for commit `0df8b44`; all eleven jobs ended within 4 s, the manual one skipped): "The job was not started because recent account payments have failed or your spending limit needs to be increased. Please check the 'Billing & plans' section in your settings". Required action, by the administrator of the GitHub account that owns the repository: in Settings, Billing and plans, settle the failed payment or raise the Actions spending limit; then `gh workflow run ci.yml --ref main`. To avoid triggering refused runs, the commits of this submission carry `[skip ci]`; no run was triggered since `0df8b44`. Local tests are not CI evidence. AC-38 and AC-81: unchanged, no CI result.

## 5. Stage 2

**NOT STARTED. Budgets untouched: 0 of 64 simulation runs, 0 of 14,400 solver seconds, 0 of 12 synthesis runs.** Prepared and committed before any run: the preregistration (docs/139), the exact matrices (`results/pe2_s2/plan.json`: 52 simulation runs; 13 solver checks and one structural lemma, 13,200 s reserved; 12 synthesis jobs with fixed time and memory limits), the runner, three formal harnesses on the unmodified pinned modules. No structural feasibility recommendation can be made: there is no evidence. One thing is known from preparation only and is not a result: the pinned bench does not pass `W`, so simulation at W = 56 needs a generated one-line derivative of `mx_stream.v` (described in docs/139); whether the unmodified sources elaborate and run at W = 56 is untested.

Why everything is held and not only the simulation part: the release is "subject to the applicable infrastructure and Docker prerequisites", and the instruction for a blocked Docker validation is to stop the affected work and not to waive. The Docker regression concerns the simulator version; whether the formal and synthesis parts of Stage 2 (Yosys, no Verilator) count as affected is the owner's reading to make, so none was started.

## 6. Budget records (independent of each other)

| activity | authorized | used |
|---|---|---|
| Docker regression (docs/138) | 1 invocation + at most 1 retry | 2 invocations, both FAIL; 0 design simulations, 0 solver calls, 0 synthesis runs; 2 diagnostic container commands outside the regression |
| Stage 2 (docs/139) | 64 runs / 4 solver-hours / 12 synthesis runs | 0 / 0 / 0 |
| Stage 1 (closed) | 64 / 8 h / 0 | 46 / 12,235 s / 0; nothing carried over |
| real-tensor phase 1 (docs/141) | 25 GB download, 60 GB storage, 4 GPU-hours, 96 configurations, 250,000 dot products | 0 of each; two metadata requests |
| tooling self-tests | permitted | toy module only |

## 7. Decisions requested

1. **Docker.** Choose how the prerequisite is to be met, since each route changes something the closure protects or the regression's environment (docs/138 section 5): (a) authorize an image with git and Yosys and a version-independent `pe1_5f3_report.py` (a tool of the tag; its document's cell `271` would become `272`), then one more invocation; or (b) accept the regression's result as it stands for the purpose of the gate: lint clean under Verilator 5.020 (59 of 59), 198 of 200 tests, two documented environment failures; or (c) keep the gate closed.
2. **Stage 2.** After 1: release as preregistered; or release the formal and synthesis parts (no Verilator involved) independently of the Docker gate.
3. **Real tensors.** Provide about 30 GB of free storage (or permit removing named parts of `build/`, or an external volume), or defer the phase.
4. **CI.** The billing action of section 4.
5. **Architecture handoff.** Delivery of docs/140 with docs/125 and docs/126 to the `aix-arch` owner; the slack recommendation goes with it.

Nothing is running. Stage 2 is not started; Stage 3 is not started.
