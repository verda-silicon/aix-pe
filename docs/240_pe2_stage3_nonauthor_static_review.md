# 240. PE-2 Stage 3: non-author static review of the proof harnesses: findings and what was done with them

> Status: **RECORD OF A READ-ONLY REVIEW** required by docs/237 section 11, made BEFORE the final-completion checks were committed or run, on the executed targeted closure (docs/234, docs/235) and on the not-yet-executed final-completion harness (docs/238, docs/239 as drafted). **This is not independent toolchain verification and not human sign-off** (section 1). The reviewer ran no elaboration, simulation, synthesis or solver.

## 1. The reviewer and the limits of its independence

| | |
|---|---|
| who | a separate agent instance, started with a written brief and no access to this session's reasoning; it authored none of the harnesses, tools or documents under review |
| **same model family as the author** | yes. Errors that the family shares (a misreading of Verilog or Yosys semantics, a blind spot in the argument) are not excluded by this review |
| briefed by the author | yes: the author chose the questions (the eleven of docs/237 section 11, expanded to thirteen) and the list of files. The reviewer was told to be skeptical and to look for false properties first |
| toolchain | none used on the design. It read files, the committed ledgers and manifests, and existing solver logs under `build/`. Nothing here is a second tool's result |
| not a human | no human has reviewed Stage 3 or its closure |
| what it did not read (its own statement) | the real `mx_cell` and `win2f32` sources; `tools/pe2_fr.py` (the per-row model builder); `tools/cprov.py` internals; the pinned bench and its Python; `tests/unit/test_pe2_s3f_plan.py`; docs/236, docs/237; docs/226 and docs/227 only at the cited lines; it did not compare `results/pe2_s3c/plan.json` with the runner |
| what it could not verify by reading | whether Yosys accepts the new constructs; solver times; byte-identity of rebuilt models; whether the tied-off build compiles with the current monitors |

## 2. Verdicts on the questions of docs/237 section 11

| question | reviewer's verdict | substance |
|---|---|---|
| base-case and inductive-step correspondence | OK, one record gap | base and step share one model in every group of the closure and of the completion; the four base cases use the builder call of the recorded steps. **Gap found: the cell bound at W 48 has a step and no base case** |
| original acceptance-property coverage | OK | groups L, IX, LG compared line by line with the F-4 and F-3 sections of `formal/pe2_s3/engr_props.vh`: nothing dropped or weakened; the differences (free reset, cuts) only add behaviours |
| symbolic-index coverage | OK | index width equals the configuration index and shape widths (8 bits at 64 x 64), no truncation or wrap; partition 1's physical-row mapping in the new group matches the capture and the readout; no cross-partition write is possible |
| free-input over-approximation | OK | both cuts are supersets of behaviour; group L was proved on a model with the same cuts, reset mode, size and engine bytes as the model that assumes it; with registered assumptions the step is the intended one; no circularity |
| concrete-engine abstraction correspondence | OK with scope concerns | the structural code would neither crash nor pass vacuously as read; the negative control changes a real control function. **The 22-output cone does not contain the scale snapshots, `ebase`, the chain flags or the cells' valid / first registers: my text claimed more than the check compares** |
| A-8 composition | OK | chain sound and non-circular; `jl_terms` and `a_terms` have the same recurrence, enable, valid and first; counter widths differ (10 against 9 bits) harmlessly; 128 x 65,025 = 8,323,200 < 2^23 |
| scale-snapshot semantics | OK | group SS states capture, protection, stall-independence and readout. Not covered: the converter's use of the scale (abstracted), NCB = 2, squashed jobs, a drain pointer at or beyond m, **the alignment path, which reads the live references and not the snapshot**, sizes other than 64 x 64 |
| failed-launch semantics | OK | group FL with F-5 gives every approved outcome, on the abstraction. The fault-reporting limitation of docs/238 section 2 is accurate; `lc_fail` can also coincide with `abt_done` |
| abort exclusions | OK, one loose attribution | the A-9 exclusion is as preregistered. I had attributed the abort requirement to A-6; it comes from the contract's section 3.2 (through A-4) and Q-8 |
| non-vacuity and negative controls | CONCERN on time | cover depths are sufficient (its traces: 5 to 8 cycles). Controls are complements of covered events. **Two limits were too tight for the model that keeps the engine's comparison** (the comparable executed cover took 92.3 s of 100) |
| provenance and configuration scope | minor over-claims only | 64 x 64 models are labelled `CANDIDATE-REDUCED(W)` throughout; steps are called steps. Over-claims: the scope of `c_ref` / `c_inst_jl`; the W 48 cell bound; "last row" in `ab_gone` |
| (added) truth of each new property against the RTL | **no false property found** | every property of SS, FL, AB checked against the always-blocks, including simultaneous events; SS judged one-step inductive given L |
| (added) reproducibility executions | **DEFECT** | see finding 1 |

## 3. Findings and dispositions

| # | severity (reviewer) | finding | disposition |
|---|---|---|---|
| 1 | **BLOCKING** | the first reproducibility execution would have reported a difference whatever the simulation did: the monitors were corrected after every tied-off run of Stage 3, and my comparison required their hash to be equal. As drafted the failure would also have stopped the other two executions | **FIXED before commit:** the monitor change is a DECLARED difference with both hashes recorded (docs/239 section 5); the three executions have separate allocations |
| 2 | MAJOR | `$past` of variable-index array reads in the failed-launch group: sampling depends on front-end ordering the reviewer could not confirm by reading; a wrong sampling would give a false, final failure | **FIXED:** slot indices are constants; every value compared with its previous cycle is read through a wire (the pattern of the executed group IX) |
| 3 | MAJOR | limits of `fl_cover`, `fl_canary` too tight | **FIXED:** rebalanced inside allocation B (60 / 240 / 60 / 240 / 100 / 100 / 250 / 150 = 1,200) |
| 4 | MAJOR | allocation B ran SS first; a failure of SS would have forfeited FL, which assumes nothing | **FIXED:** FL's proofs first; the slowest non-vacuity checks last |
| 5 | MINOR | `c_ref`, `c_inst_jl` scope over-stated | **TEXT NARROWED** (docs/239 section 1). No root was added: the check stays the recorded recipe |
| 6 | MINOR | `ab_gone` did not assert "last row" | **FIXED:** the property now requires the last row |
| 7 | MINOR | cell bound at W 48: step only | **RECORDED, NOT RUN** (docs/238 section 3; docs/239 section 2): the owner's list names four base cases; none is added. A-8 at W 56 does not depend on it |
| 8 | MINOR | a negative control was not required to fail on its own false assertion | **FIXED** in the runner: any other failing assertion in a control model is an infrastructure failure |
| 9 | MINOR | the prerequisite check for group L did not tie its proof to today's bytes | **FIXED:** preflight compares the engine, environment, abstraction and property-list hashes of the recorded proof's manifest with the current files |
| 10 | MINOR | abort requirement attributed to A-6 | **TEXT CORRECTED** (docs/238 section 6) |
| 11 | MINOR | the reproducibility simulations' manifests record the Stage 3 command string | **RECORDED** (docs/239 section 5; in each result line). The recipe functions are not edited |
| 12 | NOTE | `fl_head` allows the element index to advance by one, which cannot happen in a launch cycle | property left as is (wider than needed, still true); text corrected |
| 13 | NOTE | the base cases of SS, FL, AB reach little beyond reset exit | **RECORDED** (docs/239 section 3). Sound for one-hypothesis steps |
| 14 | NOTE | covers of L, IX, SS, AB are covers of cut models; `fl_cover`'s block maxima are arbitrary constants | already stated for the closure (docs/234 section 2.6); added for `fl_cover` |
| 15 | NOTE | `lc_fail` with `abt_done` in one cycle | added to docs/238 section 2 |
| 16 | NOTE | job-length counter 10 bits, cell-bound counter 9 | recorded here; both are proved at most 128 |
| - | concern (not ranked) | `c_xc` and `c_inst_jl` have no negative control of their own | **RECORDED as a limitation**; none added |

Nothing in the executed targeted closure (docs/235) was found wrong. Two statements about it are qualified by this review: the cell bound at W 48 is a step only; and its covers are covers of cut models.

## 4. What this review does not provide

| | |
|---|---|
| a second toolchain | no. One toolchain produced every result |
| a human reading | no |
| a check of what was not read | section 1 |
| confirmation of solver results | the reviewer reasoned about the properties; the solver results stand on their own |
