# 147. Read-only storage audit for the real-tensor phase R1, and a proposed cleanup allowlist (NOTHING deleted)

> Status: AUDIT AND PROPOSAL (docs/143 item 7). Read-only: nothing was deleted, moved, renamed or overwritten, and no repository tool, build or test was run for the audit (`ls`, `du`, `find`, `git` queries, `docker system df` only). The allowlist below is a PROPOSAL; removing anything needs the owner's explicit approval of named entries. Qwen3-8B was NOT downloaded; the R1 model, matrix and limits (docs/141) are unchanged. Audit date 2026-12-17.

## Summary

| | |
|---|---|
| free space on the data volume | 14 GiB of 926 GiB (99 % used) at the time of the audit. No external volume is attached (`/Volumes`: system volumes only) |
| R1 requirement (docs/141) | download 16.40 GB; real working need about 22 GB (model, cache, activation captures, results); owner's limit 60 GB. With swap and the Stage 2 work on the same volume, about 30 GB of additional free space is the target |
| `aix-pe/build` | 59.3 GB, of which about 46.9 GB are compiled simulator artefacts (Verilator C++, precompiled headers, objects, executables), about 12.2 GB generated workloads, about 0.1 GB logs, formal models and run outputs |
| **proposed allowlist (tier 1)** | **39.58 GB**: five classes of compiled simulator build trees in which EVERY file was enumerated and is compiler output; no log, trace, counterexample, manifest or result inside; each is rebuilt on demand by the tool that uses it. A1 + A2 alone: 37.27 GB |
| resulting free space | about 53 GiB with tier 1 (about 51 GiB with A1 + A2 only): sufficient for R1's real need of about 22 GB with margin; below the owner's 60 GB ceiling, which is a limit and not a requirement |
| not proposed | every workload directory (about 12 GB; generated inputs, byte-identical regeneration NOT verified, several cited by path); the pinned worktree and the Docker snapshot; all logs, formal models, counterexample and bug records, run outputs; the configurations `build/auto/` that make tier 1 rebuildable |
| caution | `make clean` of this repository is `rm -rf build ...` and must NOT be used: it would destroy the pinned worktree, the Docker snapshot and every unique log |
| cost of the proposal | simulator points that are run again are recompiled (cmake + Verilator, minutes per hardware point). No record stores a hash of a simulator executable, so "byte-identical rebuilt simulator" is neither required by any record nor verified. 24 of the trees in A1 are named as the executable path in recorded command lines (the path would exist again after a rebuild); a variant keeping those 24 costs 0.75 GB |
| effect on current work | none of the allowlist paths is used by the Stage 2 runs (`build/pin_pe1_5`, `build/pe2_s2`, `build/pe2_s1`) or by the Docker regression (`build/docker_pe1_5`) |
| alternatives outside the repository (owner's data; sizes only) | Docker: 3.6 GB of reclaimable images (two superseded regression images are evidence environments of docs/138; `kindest/node` 1.48 GB is unrelated); `~/Library/Caches` 8.7 GB (pip 1.6, Homebrew 0.8, browsers); `~/Downloads` 309 GB; `aix-arch` holds 34.6 GB of git-ignored simulator object directories, another party's working tree, measured only and not proposed |

Sizes are `du -sk`; GB = KiB / 1,048,576. The audit was made by a delegated read-only pass and its tables are reproduced below as delivered; "not determined" entries are listed in section 5.

## 0. Size by file type in build/ (excluding pin_pe1_5 and docker_pe1_5), decimal GB of allocated blocks

| class | extensions | GB |
|---|---|---|
| compiled artefacts | .cpp 19.61 (Verilator output), .gch 16.36 (precompiled headers), .o 3.17, executables/stamps (no extension) 2.28, .d 1.56, .make 1.53, .internal 1.38, .h 0.53, .a 0.47, .mk/.cmake 0.05 | about 46.9 |
| generated workloads and their legacy-format expansions | .json 11.75 (almost all workload files), .vec 0.26, .dma 0.17, .sched/.l0img/.resmap/.gvu 0.02 | about 12.2 |
| logs / run outputs / formal | .log 0.036, .txt 0.026, .smt2 0.015, .stim 0.009, .ev/.cx/.cyc/.txn ... 0.02, one .fst | about 0.1 |

## 1. Table

| path | size GB (K) | content class | reproducible (how) | referenced by evidence | unique logs / counterexamples / manifests / results inside | cleanup candidate |
|---|---|---|---|---|---|---|
| `build/auto_<10 hex>` (344 dirs, no suffix) | 26.81 (28,114,592) | CMake + Verilator build trees of `pe_sim` (and `sv/sim` in 82 of them): CMakeFiles 21.6 GB, sv 6.0 GB | YES: `tools/pe_run.py` `build_cpp()` / `build_sv()` (cmake -S . -B build/auto_<h> -DPE_CONFIG=build/auto/<h>/config.yaml), rebuilt on demand by every tool that runs a workload; all 399 hashes have their `build/auto/<h>/config.yaml` | 24 of them are named only as the executable in recorded command lines (`build/auto_<h>/pe_sim --workload ...`) in results/pe1_2/traces/*/manifest.json, results/pe1_3/traces/*/manifest.json and others (70 mentions); no document cites one as the location of a log or trace | NO. Every file was enumerated: only Makefile, CMakeCache.txt, cmake_install.cmake, CMakeFiles/**, gen/{config.json,pe_params.*,params.vc,sv_bench.vc}, pe_sim, sv/{*.cpp,*.h,*.o,*.d,*.gch,*.a,*.mk,*__verFiles.dat,stamp,sim}. Zero .log/.vcd/.fst/.csv/.stim/.ev/.cyc | YES |
| `build/auto_<h>_ownproto*` (38), `_bidir` (6), `_v3` (4), `_bug_*` (3), `_mon_*` (3), `_trace` (1) | 2.28 (2,394,776): 1.41 / 0.37 / 0.25 / 0.20 / 0.04 / 0.02 | same kind of build tree, built with an overlay (seeded bug / protocol bench) or with tracing | compiled objects only (same enumeration); rebuilt by the protocol / bug tools from an overlay directory. Determinism of the overlay generators was not verified | not cited by path | NO (same enumeration) | YES, second tier (not needed for the target) |
| `build/auto/` (371 `config.yaml`) | 0.001 (1,484) | generated hardware-point configurations | yes (pe_run.config_for) but it is what makes the auto_ trees rebuildable | cited about 2,000 times in results (`--config build/auto/<h>/config.yaml`) | manifests in the sense of the records | NO - KEEP |
| `build/l1_unit/<PARAM..>` (606 dirs) | 10.46 (10,966,768) | Verilator --Mdir trees of the L1 unit bench (`l1_sim`, .cpp/.o/.d/.h/.gch/.a/.mk, stamp, *__verFiles.dat) | YES: `tools/l1_unit.py build()` (verilator --cc --exe --build ... --Mdir build/l1_unit/<name>), rebuilt when exe/stamp are missing | no (only `build/final/unit_v1.json` output path is cited) | NO | YES |
| `build/l1_unit/stim`, `build/l1_unit/stim_v2`, `build/l1_unit/mut` | 0.006 (2,684 + 3,996 + 0) | 1,651 stimulus .txt files (seeded SplitMix64; sha256 recorded by the tool as `stimulus_sha256`) | probably, not verified | no | generated inputs of recorded runs | NO - KEEP (tiny) |
| `build/dmao_unit/*` (52 dirs) | 1.66 (1,741,384) | Verilator trees of the DMA-out unit bench (`dmao_sim`) | YES: `tools/dmao_unit.py` | no | NO (enumerated) | YES |
| `build/l1_sv/<PARAM..>` (40 dirs) | 0.54 (562,496) | Verilator trees of the SV L1 bench (`sim`) | YES: `tools/l1_sv.py` | no | NO (enumerated) | YES |
| `build/l1_sv/work` | 0.001 (840) | 210 stimulus .txt and .sv.log run logs | not shown | no | YES (run logs) | NO - KEEP |
| `build/own_unit`, `build/ing_unit`, `build/agent_unit` | 0.11 (79,124 + 25,872 + 12,276) | Verilator trees of unit benches (`Vl1_own`, `ing_sim`, `Vsys_agent`) | YES: tools/own_unit.py, ingress_unit.py, agent_unit.py | no | NO (enumerated) | YES |
| `build/pe`, `build/baseline_target`, `build/baseline` | 0.73 (337,400 + 334,200 + 89,884) | CMake/Verilator trees of the named configurations config/pe.yaml etc. (`make build CONFIG=...`) | YES: `make build` / pe_run.py build | `build/pe/pe_sim`, `build/baseline/pe_sim` appear as executables in recorded commands (results/pe1_1, pe1_2) | NO by file type (cpp/d/o/h/cmake/gen) | YES, second tier |
| `build/proto_*proto` (10), `build/pe13_dev_bidir`, `build/pe14c_dev`, `build/pe14c_dev_v3*` (11) | 0.87 (629,352 + 63,288 + 218,048) | CMake/Verilator trees of protocol benches and dev / seeded-bug configurations | compiled only by file type; generators not traced individually | `build/proto_proto/proto_sim` in 3 recorded commands | NO by file type | YES, second tier |
| `build/pe1_5/workloads_d` | 4.91 (5,145,416) | 482 generated workload JSON (stage d arena plans) | generated by `tools/pe1_5d.py arena_workload()` from the flat workloads; canonical digest (`workload_sha256`, 16 hex) of a sampled file IS in results/pe1_5d/perf.csv, so a regeneration can be checked against the record. Byte-identical regeneration NOT verified (no tool was run); needs the aix-arch generator through legacy/ | results cite workload paths | generated inputs of recorded runs; the tracked tree has only the digest, not the files | NOT PROPOSED (third tier, only if the owner accepts regeneration risk) |
| `build/pe1_5/flat` | 2.05 (2,148,616) | 280 flat (intermediate) workloads, `tools/pe1_5b.py` / `pe1_5c.py` `D.derive(...)` | generated; digest of the sampled file NOT found in results | read by tools/pe1_5d.py, pe1_5d0.py | intermediate inputs with no recorded digest found | NO - KEEP |
| `build/pe1_5/workloads` | 1.35 (1,418,120) | 1,254 workloads of stages b/c | generated; sampled digest found in results/pe1_5b/{analytic,rtl_DV,val_DV}.csv; regeneration not verified | `results/pe1_5b/example.json` cites two files here by path | inputs cited by path | NO - KEEP |
| `build/pe1_5/runs*` (5) | 0 | empty directories | - | - | - | irrelevant |
| `build/pin_pe1_5` (git worktree, be36f63 = tag pe1_5-conditional-closure, clean) | 3.89 (4,075,292); inner `build/` about 3.8 | pinned baseline of PE-2. Inner build: `pe1_5/` 1.47 GB (workloads_pe2 0.67, flat_pe2 0.54, workloads_d 0.19, flat 0.07), `legacy_work` 0.62, `workloads` 0.58, 25 `auto_*` trees 1.15 GB (compiled), `auto/` configs | auto_* are compiled and would be rebuilt by tools/pe2_run.py (child process in the snapshot); the workload directories are the inputs of the PE-2 runs | heavily: `build/pin_pe1_5/build/...` 198 mentions; results/pe2/dse_bases.json cites `build/pin_pe1_5/build/pe1_5/workloads_pe2/*.json` by absolute path; tools/pe2_analytical.py reads `.../pe1_5/workloads_d` | YES (PE-2 inputs; active baseline for Stage 2) | NO - KEEP whole (only the 25 inner auto_* trees, 1.15 GB, are regenerable objects; not proposed) |
| `build/pe1_4c` | 1.83 (1,918,476): workloads 1.09, workloads_flat 0.73, traces 0.006 | generated workloads of the PE-1.4 closure; `traces` = raw event files of the closure reference runs | workloads: sampled digest found in results/pe1_4_closure/e_e1r.csv; workloads_flat: digest not found; traces: run outputs | results/pe1_5b/matrix_abstraction.json cites `build/pe1_4c/traces` as its evidence | YES (traces); protected closure | NO - KEEP |
| `build/pe2_s1` | 0.42 (440,340): obj 0.40, formal 0.014, sim 0.008 | obj = 6 Verilator trees (compiled only); formal = 11 jobs x {model.smt2, run.ys, assert/assume/cover.txt} + 4 logs; sim = 45 vectors with .ev/.cyc outputs | obj: by tools/pe2_s1.py / vinfra.py; formal and sim: not hashed in results (sha256 of the f1_bmc files not found under results/) | results/pe2_s1/ledger.jsonl cites `build/pe2_s1/formal/<job>/model.smt2` in every solver command (incl. the TIMEOUT records) | YES (formal models of open obligation HF-1, sim outputs) | PARTIAL: only `build/pe2_s1/obj` (0.40) is regenerable; not proposed (latest stage, small) |
| `build/legacy_work` | 0.42 (439,348) | legacy-format expansions of workloads (.vec .sched .resmap .l0img .dma .gvu .json), per suite | generated by tools/suites.py prepare; not verified | no direct citation | generated inputs | NO - KEEP |
| `build/workloads` | 0.39 (412,008) | 332 suite workloads (baseline, regress, validate, pe_point, pe1_4, pe1_4c, pe1_5) | generated by tools/suites.py (aix-arch generator); sampled digest not found in results | `build/workloads/pe_point/r_*.json` cited in results/pe1_1 manifests | inputs cited by path | NO - KEEP |
| `build/pe1_4` | 0.39 (412,120): workloads_closed 0.30, workloads 0.09, dev, logs | generated workloads + dev run outputs + synth/formal logs | workloads: sampled digest found in results/pe1_4/heldout.csv | - | YES (logs, dev outputs) | NO - KEEP |
| `build/docker_pe1_5` | 0.14 (147,068) | snapshot clone for the Docker regression | - | docs/138 | protected | NO - KEEP |
| `build/pe1_2`, `pe1_3`, `pe2_runs`, `experiment`, `final`, `closure_regress`, `pe1_4c_waves`, `pe1_4c_bugs`, `ownproto`, `ownproto_bugs`, `bidir`, `v3`, `protocol`, `v3_proto_try`, `mutcheck`, `pe1_4_*`, `pe1_4c_*`, `pe2_s2`, `pe2_infra_selftest`, `overlay`, `test_bidir`, ... | about 0.07 in total (each < 11 MB) | run logs, stimuli, raw event files, bug overlays (.v), JSON results, one .fst | not shown | `build/experiment/<name>`, `build/pe1_2/workloads`, `build/pe1_3/workloads`, `build/final/f4`, `build/final/unit_v1.json`, `build/closure_regress`, `build/pe2_s2/src` are cited in results/docs | YES | NO - KEEP |
| about 200 loose files in `build/` (`*.log`, `*.json`, `*.csv`, `*.sh`, `*.out`) | about 0.002 | formal / synth / regression logs of PE-1.4c, PE-1.5, PE-2 runs | no | not individually compared with results/ | YES (treated as unique) | NO - KEEP |

## 2. Proposed cleanup allowlist (first tier: positively identified compiled objects, every file enumerated, nothing but compiler output inside)

| # | path pattern (relative to aix-pe) | GB | regeneration |
|---|---|---|---|
| A1 | `build/auto_[0-9a-f]{10}` exactly (344 directories, NO suffix; not `build/auto`, not `build/auto_<h>_*`) | 26.81 | recompiled on demand by tools/pe_run.py build_cpp/build_sv from `build/auto/<h>/config.yaml` (cmake + Verilator; minutes per hardware point, only for points that are run again) |
| A2 | `build/l1_unit/*` except `build/l1_unit/stim`, `build/l1_unit/stim_v2`, `build/l1_unit/mut` (606 directories) | 10.46 | recompiled on demand by tools/l1_unit.py build() |
| A3 | `build/dmao_unit/*` (52 directories) | 1.66 | tools/dmao_unit.py |
| A4 | `build/l1_sv/*` except `build/l1_sv/work` (40 directories) | 0.54 | tools/l1_sv.py |
| A5 | `build/own_unit/*`, `build/ing_unit/*`, `build/agent_unit/*` | 0.11 | tools/own_unit.py, ingress_unit.py, agent_unit.py |
| | **Total first tier** | **39.58** | |

A1 + A2 alone give 37.27 GB, above the 30 GB target. Variant: leaving out the 24 auto trees whose executable is named in recorded command lines (auto_20ada76fe3 290a650fef 2b72cd753f 2cfb91383c 33498bc09d 45a93337b1 5213ba0dd8 53c88053ef 6827a59f3a 69a5208cf2 734cb85fc4 73cf730434 9fd68bc446 a485e5e374 aab04da1e3 ac47d514e7 c40c4b0097 ca50010485 cf82721765 db0a6dcbfb e28ddf866f f68ec4c3ab fcff2586e1 fe762bfb77; 0.75 GB together) costs 0.75 GB: first tier 38.83 GB.

Second tier (compiled objects by file type, not needed for the target, generators not individually traced): `build/auto_<h>_{ownproto*,bidir,v3,bug_*,mon_*,trace}` 2.28; `build/pe`, `build/baseline_target`, `build/baseline` 0.73; `build/proto_*proto`, `build/pe13_dev_bidir`, `build/pe14c_dev*` 0.87; `build/pe2_s1/obj` 0.40. Total 4.28 GB.

Not proposed: any workload directory (`build/pe1_5/*`, `build/pe1_4c/*`, `build/pe1_4/*`, `build/workloads`, `build/legacy_work`), although they are generated inputs (12 GB): byte-identical regeneration was not verified and several are cited by path.

## 3. KEEP list

- `build/pin_pe1_5` (whole, including its inner build/): protected tag worktree, PE-2 baseline and inputs, cited by results/pe2.
- `build/docker_pe1_5`: snapshot of the protected tag (docs/138).
- `build/auto/`: the configurations that make A1 rebuildable; cited in recorded commands.
- `build/pe1_5/{workloads_d,flat,workloads}`, `build/pe1_4c`, `build/pe1_4`, `build/workloads`, `build/legacy_work`, `build/pe1_2`, `build/pe1_3`: workloads (inputs of recorded runs, some cited by path), closure traces.
- `build/pe2_s1/{formal,sim}`, `build/pe2_s2`, `build/pe2_runs`, `build/pe2_infra_selftest`: PE-2 Stage 1 formal models / logs (open obligation), simulation outputs, Stage 2 preparation.
- `build/final`, `build/closure_regress`, `build/experiment`, `build/pe1_4c_waves` (.fst), `build/pe1_4c_bugs`, `build/pe1_4c_cex`, `build/ownproto`, `build/ownproto_bugs`, `build/bidir`, `build/v3`, `build/protocol`, `build/v3_proto_try`, `build/mutcheck`, `build/overlay`, `build/l1_unit/stim*`, `build/l1_sv/work` and every loose file directly in `build/`: logs, stimuli, counterexample / bug records, JSON results; not shown to be copied under results/.

## 4. Outside the repository (sizes only)

| item | size | note |
|---|---|---|
| ~/Downloads | 309.3 GB (324,302,652 K) | largest: one folder of 73.0 GB (76,597,992 K); then many video files of 0.6 - 2.4 GB each. Personal data; owner's decision |
| aix-arch (other party's work in progress; measured only) | 62.6 GB (65,688,912 K) | tb/obj_* 529 dirs 34.6 GB (git-ignored Verilator object dirs), tb/*_work 10 dirs 12.1 GB, research/memory-centric 11.8 GB, research/moe-expert-accelerator 2.6 GB, .git 0.94 GB |
| ~/Library/Containers/com.docker.docker | 7.70 GB (8,078,804 K); Docker.raw 7.64 GB on disk (sparse, 926 GiB apparent) | `docker system df`: images 5.09 GB, 3.61 GB reclaimable; volumes 1.64 GB (in use); build cache 20 kB. Images: aix-pe-verilator-5.020-git 918 MB (4 h), aix-pe-verilator-5.020 889 MB (6 d), ubuntu:24.04 139 MB, kindest/node 1.48 GB (15 months old). A `docker build -t aix-pe-pe1_5-repro` was running; not touched |
| ~/Library/Caches | 8.71 GB (9,128,108 K) | Google 3.69, pip 1.59, Microsoft Edge 1.26, Homebrew 0.82, com.openai.chat 0.34, zoom 0.17, Lark 0.12, go-build 0.10, GeoServices 0.09, Steam 0.08 |
| pip cache (~/Library/Caches/pip) | 1.59 GB | included above |
| Homebrew cache (~/Library/Caches/Homebrew) | 0.82 GB | included above |
| ~/miniconda3 | 3.95 GB | pkgs 1.43 GB, envs 1.68 GB |
| ~/.cache | 1.58 GB | codex-runtimes 1.56 GB; ~/.cache/huggingface does not exist |
| ~/Documents/workspace/traces | 3.22 GB | not inspected |
| Pictures 41.7 GB, Movies 6.9 GB, Music 4.7 GB | | personal |
| other aix-* siblings | aix-rtl 0.15 GB, tcta 0.03, aix-compiler 0.01; none has a build directory | |
| Xcode DerivedData / CoreSimulator | not present | |
| ~/.Trash | not determined | "Operation not permitted" |

## 5. Not determined

- Whether a regenerated workload file is byte-identical to the one in build/ (no tool was run). Only shown: the tools record a canonical digest and sampled digests of pe1_5/workloads_d, pe1_5/workloads, pe1_4c/workloads, pe1_4/workloads, pe1_2/workloads are present in tracked results; sampled digests of pe1_5/flat, pe1_4c/workloads_flat, workloads/baseline are not.
- Whether rebuilt simulators are byte-identical (no record stores a hash of an executable: tools/experiment.py records the executable path, the command and the sha256 of the configuration only). Rebuild time per hardware point was not measured.
- Determinism of the overlay / seeded-bug generators behind the second-tier trees.
- Whether the loose logs in build/ duplicate information in results/ (not compared; kept).
- Size of ~/.Trash.
- What changed build/ by about 113 MB during the audit.
- Whether the Docker regression or any running job reads a first-tier directory (the running process seen was only `docker build ... tools/docker`; the Docker regression uses its own snapshot at build/docker_pe1_5/snap).

## 7. Addition after the audit: the per-user temporary directory (measured 2026-12-17; nothing deleted)

The delegated audit covered `aix-pe/build`, Docker and `~/Library/Caches`; it did not look at the per-user temporary directory (`$TMPDIR`, under `/private/var/folders/`), which is where Python's `tempfile` writes. Measured read-only (`du`, `ls`):

| location | size | content |
|---|---|---|
| `/private/tmp` | 0.35 GB | session scratch files; not a candidate |
| `$TMPDIR/tmp*` (5,643 directories; 227 dated 12-13, 1,901 12-14, 2,150 12-15, 1,255 12-16, 110 12-17) | **17.9 GB** | the one directory opened holds copies of RTL sources and a mapped netlist `g.json` (0.63 GB). `tempfile.mkdtemp()` without removal is called in `synth/aix_arch_synth.py`, `synth/run.py`, `synth/ingress.py`, `synth/critpath.py`, `synth/pe1_5d.py`, `synth/pe1_5f2.py`, `tools/fwd_versions.py` (protected tools, not changed) |
| `$TMPDIR` other entries | about 0.3 GB | an installer package, `pe1_5d_formal_*`, `pe1_4c_formal_*` directories and others; not proposed |
| `$TMPDIR/../X` | 6.1 GB | browser code-sign clones managed by the system; not proposed |
| swap (`/System/Volumes/VM`) | 9.0 GB at the time | grows with the 64 x 64 synthesis runs; returns after them |

**Proposed entry A0 (17.9 GB), subject to one more read-only step.** The `tmp*` directories have random names, so no record can cite them by path, and the results of the runs that made them are in the repository's records. NOT YET DONE: an enumeration showing that every one of the 5,643 directories is of this kind (only one was opened), and a check that none belongs to another program that also uses `tmp*` names. Until that enumeration exists A0 is a candidate, not an allowlist entry. With A0 and A1 + A2 the recovered space would be about 55 GB. The directories named `pe1_5d_formal_*` and `pe1_4c_formal_*` may hold solver models or traces of recorded proofs and are NOT proposed.

**Effect on the stage.** The free space on the volume, 14 GiB at the audit, fell to about 9 GiB while `eng64_w48` ran and that run failed without a message (docs/145 A-3); a connection is suspected, not established.
