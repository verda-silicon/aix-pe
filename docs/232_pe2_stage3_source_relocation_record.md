# 232. PE-2 Stage 3: source-relocation record of the refined engine, version 1

> Status: **RELOCATION RECORD r1** (owner, docs/230 section 8, "RTL location"). Static assessment only: **no elaboration, simulation or synthesis was run for the relocation.** The original execution manifests are not rewritten. **Byte identity of the source is established; build reproducibility at the new path is NOT claimed from it** (section 4).

## 1. The record

| | |
|---|---|
| module | `mx_stream_r` (ENG-R), one file, 490 lines |
| old path | `rtl/matrix/mx_stream_r.v`, added by commit `e7e330d` (the functional RTL commit of Stage 3, that one file) |
| new path | `pe2/stage3/rtl/mx_stream_r.v`, by `git mv` in commit `899ae92` (rename, similarity 100 %, 0 lines changed) |
| sha256 | `2cd7c9f35f988603b56e39b691d8c198fa64bcf8e6f542c9c30700fdef51456c` at both paths |
| git blob | `e521ebd16632bbdbb4e1218f455e3128b7518175` at `e7e330d:rtl/matrix/mx_stream_r.v` and at `HEAD:pe2/stage3/rtl/mx_stream_r.v` |
| when | after every Stage 3 simulation run, formal check and synthesis run (amendment S3-A6, docs/227 section 10) |
| why | eleven frozen historical tests require the production `rtl/` tree to be exactly the tag's with nothing added; the file moved instead of the tests being edited |
| owner's disposition | `pe2/stage3/rtl/mx_stream_r.v` ACCEPTED as the isolated Stage 3 source location (docs/230 section 8) |
| recorded manifests | 379 of the 411 manifests under `results/pe2_s3/manifests/` name `rtl/matrix/mx_stream_r.v` with the sha256 above; none names the new path. **They are not rewritten**: read them with this record |
| production tree | `rtl/` is identical to the tag `pe1_5-conditional-closure` (`be36f63`); nothing under `rtl/`, `sim/`, `synth/`, `config/` names `mx_stream_r` |

## 2. Static assessment

| aspect | finding |
|---|---|
| include resolution | the file contains no `` `include ``. The instrumented copies used by formal checks are GENERATED files under `build/` (one include line inserted before `endmodule`); their include targets are written relative to the repository root, from which every tool is run. Neither the copies' location nor the targets depend on the engine's directory. The bench includes (`tb/pe2_s3/engr_mon.vh`, `autoref.vh`) are spliced into generated copies by text, not by `` `include `` |
| source ordering | every recipe lists its sources explicitly (no library directory search, no `-y`): simulation `[bench, generated engine copy, pinned mx_cell, pinned win2f32, ...]`, formal `[harness top, engine or its copy, stubs]`, synthesis `[generated top copy, mx_cell, win2f32]`. Only the path string of the engine changed; its position in each list did not |
| module selection | `mx_stream_r` is defined in this file only. The tied-off simulation variant renames it to `mx_stream` in a generated copy that REPLACES the pinned `mx_stream.v` in the source list, so no design has two modules of one name. `mx_cell` and `win2f32` come from the pinned snapshot `build/pin_pe1_5` in every recipe, before and after |
| defines | the file contains no `` `define ``, `` `ifdef `` or `` `ifndef ``; its behaviour does not depend on a define. Recipes pass defines only to harness and monitor text |
| parameters | unchanged text, so the seventeen parameters and their defaults are unchanged; the parameter map `tools/cprov_parameter_map_s3.yaml` names the module, not the path |
| build recipe: the tools | four tools name the path through one constant each (`tools/pe2_s3.py`, `pe2_s3_formal.py`, and through them `pe2_s3_directed.py`, `pe2_s3_synth.py`). **The S3-A6 edit of two of these lines was defective:** it appended the explanatory comment in the middle of a line of several definitions, so that `STUBS` (formal) and `MON`, `AUTO` (simulation) were left INSIDE the comment and undefined. The runners as committed at `899ae92` and `cb2eeb2` would have raised `NameError` on any build. Found now by reading; corrected (one line each, docs/231 section 3); a static test now checks that every name a runner uses is defined |
| build recipe: keys | a manifest's key hashes the source PATHS with their contents, so a rebuild at the new path has a different manifest key than the recorded one; model caches are keyed by content hashes only and are unaffected |
| consequence for the recorded results | **none:** the move and the defective edit were made after every run and check; every ledger line and manifest was written by the tools as they were at the old path |

## 3. Execution evidence at the new path, as far as it exists

| recipe | executed at the new path? |
|---|---|
| formal models (instrumented copy of ENG-R, control abstraction) | **yes, in the targeted closure only** (docs/235): the models of the closure are elaborated from `pe2/stage3/rtl/mx_stream_r.v`, with the parameter read-back and the count audit. The three A-8 checks use a model base built at the old path from the same bytes |
| product machine (F-1), cell bound (F-6) | no |
| simulation benches (all groups) | **no.** Zero simulation is authorized |
| synthesis | **no.** Zero synthesis is authorized |

## 4. What is and is not claimed

| claim | status |
|---|---|
| the bytes at the new path are the bytes every Stage 3 run and check used | **ESTABLISHED** (sha256, git blob, rename with 0 changed lines; also asserted by `tests/unit/test_pe2_stage3_record.py`) |
| nothing in the source depends on its directory | established by reading (no include, no define) |
| the Stage 3 simulation and synthesis results can be REPRODUCED from the tree as committed | **NOT ESTABLISHED.** Not executed at the new path; and the one defect found in the relocation edit shows that byte identity of the source says nothing about the recipe around it. The corrected constants are covered by a static test only |
| the recorded manifests describe the tree as committed | no: they describe the tree at the time of each run, with the old path. That is what they are for |

## 5. Version history of this record

| version | date | change |
|---|---|---|
| r1 | 2026-12-18 | first issue |
