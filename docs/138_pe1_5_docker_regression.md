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
