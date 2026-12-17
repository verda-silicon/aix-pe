# 155. Storage cleanup of the audited entries A1 to A5: safety check, manifest, recovered capacity

> Status: RECORD of an executed cleanup (docs/149 item 7; audit docs/147). Deleted: only directories of the five audited entries that passed the final safety check, each named in the manifest. NOT deleted: `build/` as a whole; anything of entry A0 (the temporary directory: not approved); any workload, log, counterexample, manifest, result or protected artifact; 31 trees of A1 withheld by the safety check (section 3). Tool: `tools/storage_cleanup.py`. Records: `results/storage_cleanup/check.json` (the safety check, committed BEFORE the deletion in commit `37fbddb`), `manifest.jsonl` (what was deleted), `a1_withheld.json`, `gen_regeneration.json`.

## 1. Result

| entry | scope as deleted | directories | files | size measured before (GiB) | free space gained (GiB) |
|---|---|---|---|---|---|
| A1 | `build/auto_[0-9a-f]{10}` exactly, minus 31 withheld trees | 313 of 344 | 68,272 | 23.91 | 23.95 |
| A2 | `build/l1_unit/*` except `stim`, `stim_v2`, `mut` | 606 | 21,069 | 10.45 | 10.46 |
| A3 | `build/dmao_unit/*` | 52 | 2,211 | 1.66 | 1.66 |
| A4 | `build/l1_sv/*` except `work` | 40 | 1,304 | 0.54 | 0.54 |
| A5 | `build/own_unit/*`, `build/ing_unit/*`, `build/agent_unit/*` | 85 | 2,107 | 0.11 | 0.11 |
| **total** | | **1,096** | **94,963** | **36.67** | **36.72** |

Free space on the volume: 27.62 GiB before, **64.34 GiB after** (2026-12-17 10:04). `build/` went from about 65 GB to 33 GB. Every deleted directory, with its size, file count and newest modification time, is listed in `results/storage_cleanup/check.json`; the deletion record with the free space before and after each entry is `results/storage_cleanup/manifest.jsonl`. The target of about 30 GB additional free space is met; A0 was not needed and was not enumerated.

## 2. The final safety check, per entry (all seven points of the authorization)

| point | how it was checked | result |
|---|---|---|
| exact path and scope | the directories are selected by the audited pattern only; each must be a real directory whose resolved path is itself, inside `aix-pe/build`, and not under a protected name (`pin_pe1_5`, `docker_pe1_5`, `auto`, `pe2_s1`, `pe2_s2`, `pe2_infra_selftest`); at deletion each path is matched again against a fixed expression | all 1,096 pass; the kept siblings (`build/l1_unit/stim`, `stim_v2`, `mut`; `build/l1_sv/work`; `build/auto/`) are present after the deletion |
| rebuildability from pinned sources and configurations | A1: the configuration `build/auto/<h>/config.yaml` exists for every tree; the tree's generated parameter set was regenerated with the present `tools/gen_params.py` and compared key by key (section 3); one tree was rebuilt into a scratch directory with the recorded procedure (`cmake -S . -B <dir> -DPE_CONFIG=build/auto/00e941d947/config.yaml`, then `cmake --build`): configure and build exit 0, `pe_sim` produced; nothing was run. A2 to A5: the rebuild tool exists and is unmodified against HEAD (`tools/l1_unit.py`, `dmao_unit.py`, `l1_sv.py`, `own_unit.py`, `ingress_unit.py`, `agent_unit.py`); each rebuilds a tree when its executable or stamp is missing; the stamp file in a tree is the tool's own Verilator command line | pass, with the A1 exceptions of section 3 |
| no active process dependency | `lsof` over all processes: no open file under any listed directory (the only open files under `build/` belonged to the Docker daemon's mount of `build/docker_pe1_5`, which is in no entry) | pass |
| no unique experimental evidence; no unique logs, counterexamples, manifests or failed-run records | every file of every listed directory was classified by kind. Allowed: compiler and build-system output (`.cpp .h .o .d .gch .a .mk .cmake .make .internal .dat ...`, executables, CMake's own directory and cache), the generator's parameter files under `gen/`, the unit tools' `stamp`. Any log, trace, counterexample, result, stimulus, workload, source or unclassified file outside CMake's bookkeeping fails the entry | 0 evidence-kind files, 0 unclassified files in the deleted scope |
| no protected closure artifacts | by path (first point); the tag `pe1_5-conditional-closure` = `be36f63`, the pinned worktree and the Docker snapshot are untouched and verified after the deletion | pass |
| no unintended symbolic-link traversal | a listed path that is a link fails; inside a tree links are never followed (and would be removed as links) | 0 links found in any entry |

## 3. A1: what the check found, and the 31 trees withheld

The first run of the check did not pass A1 as audited, for two reasons, and the scope was NARROWED instead of the check relaxed:

1. **24 trees are named as the executable path in recorded command lines** (docs/147 section 2). A rebuild restores the path but not the same binary; no record stores a hash of a simulator. They were withheld (16 of the 24 names exist as plain trees).
2. **Parameter sets that the present generator does not reproduce.** Each tree holds `gen/` (parameter files written by `tools/gen_params.py` from the configuration). Regenerating all 344 with the present generator: 26 byte-identical; 303 identical in every key the tree has, the present generator adding keys of later features at their defaults (the trees were built from earlier revisions of the sources); **15 not regenerable as they are** (12 contain keys the present schema no longer has; for 3 the generator fails on the kept configuration). These 15 were withheld: `037549e34a 05b37419a2 3340f52b72 4cdfe89ef0 5ec0f3e990 7dabfbbafc acb81effcc b27482c701 d9b0201396 db241e7ae9 e7b8fb1db3 e9e2503602 ed4349f197 ef5ff31d04 f562130425`.

Consequence to be clear about: for the 303 trees, and in general, "rebuildable" means a simulator of the PRESENT sources at the same configuration values, not the historical binary. The audit said so (docs/147: no record requires or verifies a byte-identical simulator). The simulation RESULTS of those builds are in `results/` and are untouched.

Still on disk and not proposed here: the 31 withheld A1 trees and the tier-2 trees with suffixes (about 5.1 GiB of `build/auto_*` together), all workloads, logs and evidence.

## 4. Not done

A0 (17.9 GB of `tmp*` directories in the per-user temporary directory): not approved for deletion and not touched. Its read-only enumeration was authorized only if more capacity were needed; it was not needed. Docker images, caches and anything outside `aix-pe/build` were not touched.
