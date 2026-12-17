# 138. PE-1.5 Docker regression: scope and commands (recorded BEFORE execution), then the result

> Status: sections 1 to 4 are the PRE-EXECUTION RECORD, committed before any invocation. Section 5 (result) is added afterwards. Authorization: docs/137 item 3 (one complete invocation of the established fixed regression, at most one retry for a documented infrastructure failure). This is a reproducibility activity of PE-1.5; it is not a PE-2 stage, has its own ledger (`results/pe1_5_docker/ledger.jsonl`), and nothing of it is charged to Stage 2.

## 1. What "the established PE-1.5 Docker regression" is

The three commands of docs/95 section 10 (the final closure document, pinned by the tag), unchanged:

```
docker build -t aix-pe-verilator-5.020 -f tools/docker/verilator-5.020.Dockerfile tools/docker
docker run --rm -v "$PWD":/w -w /w aix-pe-verilator-5.020 make lint unit
docker run --rm -v "$PWD":/w -w /w aix-pe-verilator-5.020 make pe1_5d-reports
```

`$PWD` is an immutable snapshot of the tag: a clone of this repository checked out at `pe1_5-conditional-closure` = `be36f63fb3f98ea52f68995a88927186bb12b0ee` (tree `94ed82f88b1822c96c74bc00935fd54e2cf628da`) at `build/docker_pe1_5/snap`, clean before the run; revision and `git status` are recorded before and after. A clone, not the worktree used by Stages 1 and 2: a worktree's git metadata points to a host path that does not exist inside the container. The `docker build` is run from the current repository: the Dockerfile is byte-identical to the tag's (checked by the protected-file test). Criterion, unchanged: every command exits with status 0.

## 2. Design-run scope (enumerated by reading the tag's Makefile, `tools/lint.py`, `tests/unit/`, the eight report tools; nothing was executed for this)

| command | what it executes | design simulation | solver | synthesis |
|---|---|---|---|---|
| `make lint` | `tools/lint.py`: Verilator `--lint-only` elaborations of `matrix_subsystem_top` for every `config/*.yaml` in up to four build variants, the alternative channel organisations and the PE-1.5d parameter sets on the closed-path configurations, and the phase-4 `pe_top`. Lint elaborations only: no model is built, nothing is simulated | none | none | none |
| `make unit` | `pytest tests/unit` at the tag (18 test files): Python tests of models, tools and records; two tests call Verilator `--lint-only`; seven test files call `git` to compare with earlier commits and tags | none (no Verilated model is built or run) | none (one test starts and kills `sleep` processes to test a timeout helper) | none |
| `make pe1_5d-reports` | eight report generators with `--check`: each regenerates a document from the committed records and compares; three of them call `git show` | none | none | none |

**No unbounded or unauthorized campaign is invoked.** The regression contains zero design simulation runs, zero solver calls and zero synthesis runs; its content is lint elaboration under the CI's simulator version (Verilator 5.020 against the 5.054 of the local results) and the consistency of documents with records. That is also its limit: it does NOT re-run any PE-1.5 simulation regression under Verilator 5.020, and a pass says nothing about cross-version SIMULATION behaviour.

## 3. Known before execution (by inspection, not by running the regression)

| observation | consequence |
|---|---|
| the established image has no `git` (`docker run --rm aix-pe-verilator-5.020 which git` prints nothing); seven unit-test files and three report tools of the tag call `git` | invocation 1, exactly as established, is EXPECTED TO FAIL in those tests for a reason of the image, not of the design. It is run anyway, as established, so that the record shows what the established commands do |
| an image named `aix-pe-verilator-5.020` already exists on this machine (created 6 days ago; not by this activity) | the `docker build` command is run regardless; Docker may reuse cached layers. The image id is recorded |
| the daemon runs on `linux/aarch64` (Docker Desktop on Apple silicon); CI is `ubuntu-24.04` on x86-64 | the container reproduces the CI's distribution packages and simulator VERSION, not its processor architecture. Stated with the result |
| the daemon was running; it was not started by this work | - |

## 4. The one retry, fixed now

A retry is made ONLY if invocation 1 fails AND every failure is an infrastructure failure documented from its log (expected: `git` not found). Then, once: the same two `make` commands on the same snapshot in the image `aix-pe-verilator-5.020-git` (`tools/docker/verilator-5.020-git.Dockerfile`: `FROM aix-pe-verilator-5.020`, plus the `git` package and git's `safe.directory` setting for the mounted path; nothing else). The regression's commands, targets and criterion are unchanged. If invocation 1 fails for any reason that is not infrastructure (a lint message, a test assertion about the design or the records), there is NO retry: the failure is the result. If the retry fails, that is the result; there is no third invocation. If any command turns out to start a simulation, solver or synthesis campaign contrary to section 2, the activity stops and the scope is submitted.

Runner: `python3 tools/pe1_5_docker.py run established`, then, only under the condition above, `python3 tools/pe1_5_docker.py run retry`. Full logs: `results/pe1_5_docker/logs/`.

## 5. RESULT (added after execution; sections 1 to 4 are unchanged since commit `d00d692`)

**PE-1.5 Docker regression: FAILED in both authorized invocations. No failure is a lint message or a statement about the design; the authorization (one invocation, one retry) is exhausted. Docker validation is therefore NOT ESTABLISHED and stays an open prerequisite.** Record: `results/pe1_5_docker/ledger.jsonl`, full logs in `results/pe1_5_docker/logs/`. The snapshot was at `be36f63` and clean before and after each invocation.

| invocation | image | `docker build` | `make lint unit` | `make pe1_5d-reports` | outcome |
|---|---|---|---|---|---|
| 1, as established | `aix-pe-verilator-5.020` (Verilator 5.020, Python 3.12.3, no git; linux/aarch64) | exit 0 | exit 2 after 596 s: lint 59 of 59 configurations clean; unit tests 181 passed, 19 failed | exit 2: `git` not found | **FAIL** |
| 2, the one retry | `aix-pe-verilator-5.020-git` (the same plus git 2.43) | exit 0 | exit 2 after 600 s: lint 59 of 59 clean; unit tests 198 passed, 2 failed | exit 2: `docs/87: DIFFERS from the results` | **FAIL** |

**What passed under the CI's simulator version.** `make lint` in both invocations: every one of the 59 lint elaborations (all configurations and build variants, the alternative channel organisations, the PE-1.5d parameter sets, the phase-4 top) is clean under Verilator 5.020. This is the cross-version content of the regression, and it holds. It is a lint result, not a simulation result.

**Failures of invocation 1 (19 tests and the report target): all one cause.** `FileNotFoundError: 'git'`: 15 tests call git directly, 4 call a tool that calls git (verified per test from the log). An infrastructure failure of the established image, as foreseen in section 3; the retry condition of section 4 was met.

**Failures of invocation 2 (2 tests and the report target): two causes, neither foreseen.**

| failure | cause | class |
|---|---|---|
| `tests/unit/test_pe1_5a.py::test_the_record_is_consistent` | `tools/pe1_5a_report.py --check` calls `yosys -V` to print the tool line of its document; the image has no Yosys (the established Dockerfile installs none) | infrastructure: the established image cannot run this test |
| `tests/unit/test_pe1_5f3.py::test_reports_and_matrices_are_generated_from_the_records` and `make pe1_5d-reports` (`pe1_5f3_report.py --check`) | docs/87 regenerated inside the container differs from the committed document in ONE cell: the solver-seconds total of the group `own` in the regression table, `271` in the document, `272` in the container. The tool sums floating-point seconds and rounds; Python 3.12 (the image) sums floats with compensated summation, Python 3.11 (where the document was generated) does not, and this total lies on a rounding boundary | a REPRODUCIBILITY DEFECT of a report generator of the tag: its output depends on the Python minor version. Not a difference in any design, record or verdict; but a genuine failure of "the documents are what the records say" outside the generating environment |

The second cause was identified by one diagnostic command after the retry, and confirmed on the host under Python 3.11 on a scratch copy of the snapshot (with exact float summation, `math.fsum`, the same cell becomes `272`: the committed `271` is the less accurate total). The diagnostic was (the report tool's `build()` run on a copy of the snapshot inside the retry image, printing the difference). It is a diagnosis of a recorded failure, not a regression invocation, and is not counted as one; an earlier attempt of the same diagnostic on a read-only mount stopped at once because the tool rewrites `results/pe1_5f3/formal/revisions.json` even with `--check` (same content; a second small defect: a check that writes).

**What a pass would need (not done: no third invocation is authorized, and two of the three changes touch files of the tag or the regression's environment).** (a) An image with git and Yosys (and z3, if the Yosys line is to match), i.e. a changed established Dockerfile. (b) `pe1_5f3_report.py` made independent of the Python version (integer or decimal accumulation of the seconds, or `math.fsum`, which would also change the committed `271` if the exact total rounds to 272), i.e. a change to a tool and possibly to a document of the tag, which the closure protects. (c) Alternatively a Python 3.11 image, which would no longer be the CI's Ubuntu 24.04 environment. Each is the owner's decision.

**Limits of what was run.** linux/aarch64, not the CI's x86-64. No design simulation, no solver, no synthesis (as enumerated in section 2; nothing else was invoked). The regression never exercised cross-version SIMULATION behaviour, by its definition.

**Budget record (separate from every PE-2 stage).** Invocations authorized 2 (1 + 1 retry); used 2. Design simulation runs 0; solver calls 0; synthesis runs 0. Diagnostic container commands outside the regression: 2 (one aborted on the read-only mount, one completed).

**Consequence for Stage 2.** The Docker prerequisite of the Stage 2 release (docs/137 items 3 and 5) is not met and is not waived. No Stage 2 run was started (docs/142).
