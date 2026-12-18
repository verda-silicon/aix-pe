# 245. PE-2 Stage 3 residual formal completion: PREREGISTRATION

> Status: **PREREGISTRATION, committed before any residual check is built or executed** (owner, docs/243 sections 4 to 7). Plan as data: `results/pe2_s3g/plan.json` (`python3 tools/pe2_s3g.py plan`; builds and runs nothing). The runner refuses to start unless that file, this document, the tools and the harness are committed and the engine, every harness file and every model-building tool are unchanged since the reviewed submission `438ab5d`. **Exactly seven formal checks; 1,920 solver-seconds in three separate allocations; zero simulation; zero synthesis; zero functional RTL change; no new harness file.** Execution policy 2 (docs/244, commit `c6f6da5`). No toy run. Nothing of the project has been elaborated or solved since `438ab5d`.

## 1. The seven checks, their dependencies and order

| order | check | allocation | model | mode | limit | expectation | **needs** |
|---|---|---|---|---|---|---|---|
| 1 | `f6_cell_base_w48` | W48 (120 s; one attempt) | cell bound at W 48: the model of the recorded step `f6_cell_ind_w48` | bounded, 6 | 120 s | established | - |
| 2 | `fl2_base_64x64k128` | FL (600 s; 300 per check) | FL2 (new model, section 3) | bounded, 4 | 100 s | established | - |
| 3 | `fl2_ind_64x64k128` | FL | FL2 | induction, k = 2 | 300 s | established | 2 |
| 4 | `ss_base_64x64k128` | SS (1,200 s; 300 per check) | SS (prepared) | bounded, 4 | 100 s | established | - |
| 5 | `ss_ind_64x64k128` | SS | SS | induction, k = 2 | 300 s | established | 4 |
| 6 | `ss_cover_64x64k128` | SS | SS | cover, 16 | 300 s | two covers reached | - |
| 7 | `ss_canary_64x64k128` | SS | SS + false assertion (prepared) | bounded, 16 | 300 s | **negative control: must FAIL on `p_canary` alone** | - |

Sum of limits: W48 120 of 120; FL 400 of 600; SS 1,000 of 1,200. **Three batches, one per allocation, in the order W48, FL, SS**, each with its own preflight: the events that stop a whole batch (infrastructure failure, a control not found, a cover not reached) are thereby confined to the obligation they occur in. (Changed after the narrow non-author review, section 7: in my draft all seven were one batch with SS before FL, and an SS harness problem could again have cost the failed-launch checks.)

| dependency | why |
|---|---|
| 3 needs 2; 5 needs 4 | a step without its base case is not a proof and is not run if the base case is not established |
| 6 and 7 need nothing | a cover and a negative control say whether the model can exhibit the event; they do not use the proof |
| no check of one allocation needs a check of another | the three obligations are independent |
| recorded prerequisites (checked in preflight, not rerun) | SS assumes group L: `rc_life_base_64x64k128`, `rc_life_ind_64x64k128` established on today's bytes of engine, environment, abstraction and property list. `f6_cell_base_w48` completes the recorded step `f6_cell_ind_w48` (ESTABLISHED) |

| event (policy 2) | consequence here |
|---|---|
| a check times out or fails | final; its dependents (the table above) are NOT RUN; **every other check still runs** |
| unexpected infrastructure failure; a negative control not found; a cover not reached | that allocation's batch stops; the other two allocations are separate batches and are not affected |
| a preflight finding (a model that does not build, does not pass the audit, or is not the model recorded below) | nothing is started. A corrected build is a manual step after a committed amendment (section 6); no solver check is started twice |
| budget | cannot be exhausted by this plan (limits fit); nothing is transferred; unused seconds expire |
| retry | none |

## 2. Allocation SS: the four prepared scale-snapshot checks

Unchanged from docs/239 section 3: group SS of `formal/pe2_s3f/engr_props_f.vh` (`ss_shape`, `ss_row`, `ss_col`, `ss_out`), cut points `conflict` and `chk_ok`, group L assumed, symbolic row and column, reset free, 64 x 64 at the candidate engine parameters, W 56 (`CANDIDATE-REDUCED(W)`). The property semantics are those preregistered there and reviewed in docs/240; **no correction was found necessary and none is made.** The acceptance statement and the stated non-coverage of docs/239 section 3 stand.

| applicability check (in preflight; a mismatch refuses the batch) | recorded value |
|---|---|
| the models are the ones built and audited in the preflight of the final completion | `ss`: sha256 `caed8db9...9297cfc`; `ss_canary`: `5b2152bc...9d941336` (full values in `plan.json`). The model cache key covers every source, tool and option; the files on disk are reused only if key and hash agree, otherwise rebuilt, and a rebuilt model must have the same hash |
| source hashes | engine, harness and model-building tools identical to `438ab5d` (git) |
| assumptions | 33: three environment, two index ranges, 28 of group L (counted by the audit) |
| property counts | 14 / 33 / 2; control model 15 / 33 / 2 |
| resolved configuration | read back; label and hash recorded in each line |

Limits differ from docs/239 (100 / 300 / 300 / 300 instead of 60 / 240 / 100 / 100): the allocation now holds only these four. Simulation is not offered for any of the four.

## 3. Allocation FL: one reformulated inductive step and its matching base case

| | historical (preserved) | reformulated |
|---|---|---|
| names | `fl_base_64x64k128` ESTABLISHED; `fl_ind_64x64k128` **TIMEOUT**; `fl_cover`, `fl_canary` NOT RUN | `fl2_base_64x64k128`, `fl2_ind_64x64k128` |
| properties | group FL: `fl_need`, `fl_empty`, `fl_marks`, `fl_ind`, `fl_drop`, `fl_slot`, `fl_slotreg`, `fl_head`, `fl_hsh`, `fl_scale` | **the same text, the same file, the same defines** (S3F_FL): 19 asserted |
| assumptions | environment and the two index ranges; nothing else | the same |
| cut points | `conflict` | `conflict` **and `chk_ok`** (the result of the launch comparison a free input) |

**Why the additional cut is a sound over-approximation for these properties.** `chk_ok[p]` is read in exactly two places: `launch_ok` = launch and no abort and (not reference-using or `chk_ok`), `launch_bad` = launch and no abort and reference-using and not `chk_ok` (lines 198, 199). Making it free lets ANY launch of a reference-using job pass or fail. Every run of the engine is a run of the cut model (the free value can equal the comparison's result), so a property proved for every run of the cut model holds for every run of the engine. Nine of the ten properties are conditional on `launch_bad` having been 1 in the previous cycle: they say what follows a failure and are proved for every cycle in which the model's `launch_bad` is 1, which includes every cycle in which the engine's is. `fl_need` does not involve the comparison.

| requirement of docs/243 section 5 | how it is met |
|---|---|
| do not assume the fault outcome | no assumption beyond the environment and the index ranges. The outcome (EMPTY, marks, no slot, no head, no scale) is ASSERTED |
| do not cut fault propagation, state clearing, arithmetic side-effect suppression, result suppression | the cut replaces only the comparison's 2-bit result. `launch_bad`, the indication register, the configuration and mark registers, the staging register, the slot allocator, the head feeder and the scale memories are the engine's logic, uncut. `conflict` (cut in the historical model too) only adds or removes stalls of a partition |
| partition-local semantics | every property is per partition (the generate loop); nothing constrains the other partition |
| earlier job's completion versus the failed job's | **`done[p]` is not asserted to be 0.** The failed job has no slot (`fl_slot`: no slot became valid, the allocator did not move; `fl_slotreg`: no slot took its shape, tag or kind); a row or a completion exists only for a valid slot (F-5, base and step at every size). An earlier job's slot is untouched and may complete in the same cycle |
| no global prohibition on concurrent completion | none is stated |

**Base case.** The reformulated model differs from the model of `fl_base_64x64k128` by the second cut. Applicability of the historical base case can be argued (each model contains the engine's behaviours, so a base case on one and a step on the other are both statements about the engine), but that pairing is weaker than a base case and step on one model. **The one matching base case is therefore executed (`fl2_base_64x64k128`).**

**Scope inherited from every control proof of the stage:** the model is the engine on the control abstraction (`formal/pe2_pd/stubs.sv`): the cells' data outputs, the accumulators and the converters are free. "No arithmetic side effect" is therefore shown at the level of control: no head activity is started, no slot is allocated, no scale is captured, so no element of the failed job is fed to the array. It is not a statement about accumulator values. And every statement holds within the harness environment (operand write ports tied off, legal shapes, registered `out_ready`).

**Not obtained by this allocation, stated in advance:** no cover and no negative control for group FL (only a step and a base case are authorized). Non-vacuity rests on: the executed cover of group L at 64 x 64, which reaches a failed launch check (`c_fail0`, `c_fail1`) in a model with the same two cut points and environment (group L's model, not the FL2 model); the five directed simulation cases; and the reading of the non-author review. **The cause of the original timeout is not established by whatever these two checks do.**

Expected counts: 19 / 5 / 2 (two cover cells are elaborated and not solved).

## 4. Allocation W48: the missing base case of the cell bound at W 48

| | |
|---|---|
| recorded step | `f6_cell_ind_w48`: ESTABLISHED (Stage 3), induction k = 2, model sha256 `661e4f90...68efb367`, configuration hash `d2e4b24232e8e13f`, label `CANDIDATE` (W 48 is the candidate's width) |
| check | `f6_cell_base_w48`: bounded, 6 (the depth of the recorded `f6_cell_base_w56`), one attempt, 120 s |
| exact correspondence, enforced in preflight | the model is built by the builder of the step (`b_f6`, `formal/pe2_s3/cell_bound.sv`, the pinned `mx_cell`, W = 48, no define); **its model hash, configuration hash and label must EQUAL the step's recorded ones, otherwise nothing is started.** Same properties (`b_n`, `b_mag`, `b_dom`), same assumptions (`a_reset`: reset in the first cycle, free afterwards; `a_terms`), same initialization |
| if not established | the limitation "cell bound at W 48: step only" stays. Relevance: the original criterion A-8 is stated for the stage's arithmetic, W 56, where base and step exist; the W 48 result supports only the remark that the bound holds at the production width too. **The W 56 A-8 closure does not depend on it** |
| not done | the step is not rerun; no other W 48 or W 56 check |

## 5. Provenance

As docs/239 section 6. Engine parameters of every model read back from its own elaboration and compared with the candidate; label and hash in each ledger line; 64 x 64 models at W 56 are `CANDIDATE-REDUCED(W)`. Cut points and defines are recorded beside the label.

## 6. Preflight (per batch; one finding: nothing of the batch is started)

Tools present; plan, this document, tools and harness committed; engine, harness and model-building tools unchanged since `438ab5d` (git commands fail closed); the pinned snapshot clean; every manifest source present; no name used in any earlier campaign; SS only: group L established on today's bytes; W48 only: the recorded step ESTABLISHED; then, only if all of that holds, the batch's models built or found, audited and compared with the recorded hashes.

## 7. Narrow non-author review before this commit (docs/243 section 10)

A separate read-only agent instance (same model family as the author; briefed by the author; it ran nothing; **not independent toolchain verification, not human sign-off**) reviewed exactly: the failed-launch reformulation, the residual base-case correspondence, the dependency-aware policy.

| verdict | substance |
|---|---|
| reformulation: OK | `chk_ok` is read only by `launch_ok` and `launch_bad`; the slack values are not cut; nothing downstream of `launch_bad` is altered; group FL includes no assumed property; all 19 assertions judged one-step true from an arbitrary state, including both partitions failing together and the other partition launching, completing, aborting or flushing in the same cycle; no property assumes the outcome or constrains `done`. The cited cover evidence exists in the ledger |
| base-case correspondence: OK with concerns | the W 48 constants equal the recorded step's ledger line; identical model bytes imply identical properties, assumptions and initialization; depth 6 suffices; the four SS checks are the prepared ones (ids, modes, depths, dependencies; only limits differ) and the files on disk have the recorded hashes; none of the seven names was ever started |
| policy: CONCERN | logic correct path by path; one ordering risk in my use of it |

| # | finding (its ranking) | disposition |
|---|---|---|
| 1 | MAJOR: one batch with SS before FL: an SS cover or control problem would stop the batch and leave FL not run | **FIXED:** one batch per allocation; order W48, FL, SS |
| 2 | MINOR: the git checks in preflight passed on a failing git command | **FIXED:** fail closed |
| 3 | MINOR: the pinned snapshot and the manifest sources were first touched inside a job | **FIXED:** checked in preflight |
| 4 | MINOR: the name-reuse check was narrower than stated; the group-L prerequisite gated all three allocations | **FIXED:** all four earlier campaigns; group L for SS only |
| 5 | MINOR: a prerequisite that failed in an earlier batch refuses the whole new batch; not documented, not tested | **DOCUMENTED and TESTED** (docs/244); behaviour kept |
| 6 to 8 | MINOR: three wording points in section 3 (inherited abstraction; "only adds stalls"; "the same cut model") | **TEXT CORRECTED** |
| 9 | MINOR: test gaps (unreached cover; results satisfying `needs`; dependent before prerequisite); "process group killed" not asserted | one mock test ADDED (19 in all); wording corrected |
| 10 | MINOR: a control model in which other assertions fail was raised as infrastructure at cost 0 | **FIXED:** reported as an error with the solver seconds charged and the assertions named; the batch still stops |
| 11 to 14 | NOTES | 12 fixed (nothing is built when the batch is refused anyway); 14 added to section 3; the others need no change |

Not verified by the reviewer (its statement): anything needing elaboration or solving; the SS property semantics (reviewed in docs/240); the "passed" counts of the self-tests.

## 8. Amendments (appended; each committed before what it changes)

| id | date | amendment | why | what was already run |
|---|---|---|---|---|
