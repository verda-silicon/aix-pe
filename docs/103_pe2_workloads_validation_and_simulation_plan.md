# 103. PE-2 workloads, validation methodology, simulation plan and budget request (P1)

> Status: **SPECIFICATION AND REQUEST, P1. Submitted at Gate A. NOTHING IN THIS DOCUMENT HAS BEEN RUN.** No simulation is authorized before Gate A
> (owner, docs/99 item 5); sections 4 to 6 are the proposal the owner asked for: exact source revisions, baseline reproduction plan, development run
> matrix, independent holdout validation matrix, acceptance thresholds, run and compute budgets, reproducibility requirements. Every number in sections 4
> to 6 is a PROPOSED budget or threshold, not a result. The pinned PE-1.5 RTL is never modified.

## 1. Workload classes

A class is defined by the property that makes it bind a different limit of docs/102 section 2, not by a file. "Exists" refers to workload definitions
in the repository at the pin.

| class | definition | binds mainly | exists today | new for PE-2 |
|---|---|---|---|---|
| W-STREAM | independent tiles, fresh operands every tile, results drained | compute, then L1 and external bandwidth | `kx64_stream` (64 x 64); matrix-only sets at 16 x 16 | instances at 8, 16, 32 with the L1 |
| W-WEIGHT | one operand resident across many tiles (weights), the other fresh | compute; context reuse | `h264_07_weight`; the "weight" residency cases of stage b | as above |
| W-RESULT | result-heavy: output traffic comparable to or above operand traffic | drain path, DMA-OUT, L1 write side | `kx64_result_heavy` | as above |
| W-RESID | layered or grouped graphs whose working set exceeds the L1: eviction and re-fetch | storage capacity, then external bandwidth and latency hiding | `rv_i_layered_g8_m8`, `rv_ii_layered_g36_m4`, `rv_iii_layered_g72_m4`, `rv_iii_grouped_g84_m4`, `h264_03_fresh` (64 x 64 only) | **reduced-scale instances do not exist** (AC-73): their construction is part of this plan |
| W-EXT | any of the above under a slow, gated or saturating external service | external bandwidth and latency hiding; credits | the external settings of stages e to f.2 (latency 0 to 512, gated, saturating) | the same settings at other scales |
| **W-KBLK** | products whose inner dimension exceeds one job's `KMAX`: several K-blocks per output tile | compute and the accumulation path (docs/100 section 5) | **none** | new definitions; MODEL ONLY until RTL exists |
| **W-CMD** | sequences of several commands with dependencies between them (a result of one is an operand of another) at the command interface | sequencing, ownership lifetime, completion | none as commands (the layered graphs are their planned form) | new definitions at the PE2-IF-CMD level; MODEL ONLY until RTL exists |

## 2. Workload matrix by scale

R = required by the owner's scale targets; O = optional; A = analytical only; - = not planned. "RTL now" = can existing pinned RTL be simulated
for it (for validating the model's `replay` mode), by what is known from reading and records (docs/100 section 6); to be confirmed by section 4.

| class | 8 x 8 | 16 x 16 | 32 x 32 | 64 x 64 | 128 x 128 | RTL now (existing subsystem) |
|---|---|---|---|---|---|---|
| W-STREAM | R | R | R (models; RTL O) | R | A | yes at 64; at 8 and 16 once reduced-scale workloads are built |
| W-WEIGHT | R | R | R (models) | R | A | as above |
| W-RESULT | R | R | R (models) | R | A | as above |
| W-RESID | R | R | R (models) | R | A | 64 only today |
| W-EXT | R | R | O | R | - | as its base class |
| W-KBLK | models only | models only | models only | models only | A | **no**: no RTL accumulates across K-blocks |
| W-CMD | models only | models only | models only | models only | - | **no**: no command interface exists |

Instances per cell and their generator parameters are fixed in the run manifests of section 4 before any run. Reduced-scale instances are scaled
DEFINITIONS (tile shapes, graph sizes, capacities scaled with the array), not the 64 x 64 files shrunk; whether a reduced-scale result says anything about
64 x 64 is never assumed and is itself a reported comparison.

## 3. Validation methodology

**Three kinds of data, never mixed:**

| kind | what it is | may be used for | may NOT be used for |
|---|---|---|---|
| **E: existing evidence** | the committed RTL records of PE-1.5 at their pins: stage b (DV and H2 sets, 64 x 64 and the 16 x 16 matrix runs; docs/58), stages e and f, stage f.2 (XG1 to XG4, among them V2's 32 holdout runs; docs/83) | checks of the analytical model (bounds must hold on every record); development and debugging of the cycle model's `replay` mode; model-to-model consistency with V2 | independent validation of the new model: these records are known, and V2's holdout was already evaluated once |
| **D: development data** | NEW runs of the pinned RTL made after Gate A under the development matrix (section 4.3) | developing the cycle model at the scales and settings E does not cover | validation |
| **H: independent holdout** | NEW runs of the pinned RTL under the holdout matrix (section 4.4): instances and configuration points fixed and hashed BEFORE the model is run on them, generated with seeds and points not used in D, evaluated ONCE after the model version is tagged | the validation result | development: no change of the model after H is opened counts as validated by it |

**Rules** (those of V2's validation, kept): thresholds and matrices recorded before the runs; the model version is identified and frozen before H is
evaluated; aggregate, per-class, per-scale and worst-case errors are all reported; no refit to improve an aggregate; a class or scale that fails is
reported as outside the model's domain, not repaired by a constant; results of different scales are never pooled.

**What can be validated before PE-2 RTL exists, and what cannot:**

| part of the model | validation possible now | status of its predictions |
|---|---|---|
| analytical bounds (level 1) | every bound must hold on every E, D and H record (a bound above a measured cycle count is an error of the model) | ANALYTICAL |
| cycle model in `replay` policy (memory side, engine occupancy, external side) | against D and H at 8, 16 and 64 (32 optional) | MODEL, validated in the domain H covers |
| sequencer policies other than `replay`; K-block variants; the command level | **none**: no RTL makes these decisions | MODEL ONLY until level 3 |

## 4. Simulation plan (PROPOSED; nothing runs before the owner's approval at Gate A)

**4.1 Exact source revisions.** RTL, harness, planner and tools: the tag `pe1_5-conditional-closure` (`be36f63`), checked out in a separate worktree
that is never edited; design logic of the candidate `ae2210c`. Configuration: `spec/pe1_5/candidate_configuration.yaml` and, per scale, a configuration
file committed with the manifest. New files needed for reduced scales are WORKLOAD and CONFIGURATION files and planner inputs only; **if any reduced-scale
configuration cannot be built without changing RTL, the run is not made: the limitation, the required change and its cost are documented instead**
(owner, docs/99 item 6). Tools: the versions recorded in every result (Verilator, Python); models at their own tagged versions.

**4.2 Baseline reproduction (before any new data).** Purpose: show that the environment reproduces the pinned records before anything is measured.

| step | what | pass condition |
|---|---|---|
| B1 | the unit and protocol benches of the pin (not counted as workload runs; they are the repository's tests) | as recorded |
| B2 | 8 runs: one steady candidate run per 64 x 64 base of stage f.2 (XG1) | cycle counts and content checks IDENTICAL to `results/pe1_5f2/xg1.csv` |
| B3 | 4 runs: one row of each configuration class of V2's holdout (XG4) | identical to `results/pe1_5f2/xg4.csv` |
| B4 | 4 runs: the 16 x 16 matrix-only points of stage b, one per family available | identical to the stage-b records |

A difference in B2 to B4 stops the plan: it is reported before any D or H run.

**4.3 Development run matrix (D).** Candidate configuration unless a factor says otherwise.

| block | scales | classes | external settings | runs |
|---|---|---|---|---|
| D-a reduced-scale bring-up | 8, 16 | W-STREAM, W-WEIGHT, W-RESULT, W-RESID | steady, latency 0 | 8 |
| D-b external interaction | 8, 16, 64 | W-STREAM, W-RESID | latency 128; latency 128 with 2 credits; gated | 18 |
| D-c bank organisation and in-flight limit | 16, 64 | W-STREAM, W-RESULT | single-port banks; 4 in flight with 8 credits | 8 |
| D-d 32 x 32 (optional scale) | 32 | W-STREAM, W-RESID | steady | 2 |
| **total D** | | | | **36** |

**4.4 Independent holdout matrix (H).** Other instances (other generator seeds and graph parameters) and other configuration points than D.

| block | scales | classes | settings (none used in D) | runs |
|---|---|---|---|---|
| H-a | 8, 16, 64 | W-STREAM, W-WEIGHT, W-RESULT, W-RESID | steady, new instances | 12 |
| H-b | 8, 16, 64 | W-STREAM, W-RESID | latency 64 and 256; 4 credits and 8 credits | 12 |
| H-c | 16, 64 | W-RESULT, W-WEIGHT | single-port banks, latency 64 | 4 |
| H-d | 64 | W-RESID | gated interface | 4 |
| **total H** | | | | **32** |

H's manifest (instances, hashes, configuration points) is committed before the model version that will be evaluated on it is tagged; H is evaluated once.

**4.5 Acceptance thresholds (proposed, to be recorded as binding at Gate A).**

| quantity | threshold |
|---|---|
| analytical bound against every record (E, D, H) | bound <= measured cycles on EVERY run; one violation fails the analytical model for that limit |
| cycle model, `replay`, on H: per run | absolute error of total cycles <= 10 % (the criterion V2 was held to) |
| cycle model, `replay`, on H: per scale and per class | mean absolute error <= 3 %; reported separately for 8, 16, 64; no pooling |
| model-to-model, 64 x 64, inside V2's domain | within 1 % of V2 on V2's own holdout configurations (a consistency check on E, not a validation) |
| stall attribution | on H, the cause with the largest modelled share is the cause with the largest measured share in at least 80 % of the runs where the harness reports per-cause counters; reported, with the misses listed |
| a class or scale that misses a threshold | declared OUTSIDE the validated domain; no refit after H is opened |

**4.6 Budgets (proposed).**

| line | runs |
|---|---|
| baseline reproduction (B2 to B4) | 16 |
| development (D) | 36 |
| independent holdout (H) | 32 |
| contingency, each use documented before execution | 12 |
| **total simulation runs of existing pinned RTL** | **96** |

Compute: no timing was measured for this document. Proposed cap: the wall-clock of each run and the total are recorded; if the baseline reproduction
shows that the 64 x 64 runs of the plan would exceed 24 machine-hours in total on the development machine, the plan stops and the figure is reported
before D starts. Model runs (Python) are not counted as simulation runs; they are recorded with their model version. No formal run, no synthesis run
and no RTL change is part of this plan. Development runs outside the matrices count against the contingency.

**4.7 Reproducibility requirements.** A manifest per block committed before its runs (instances with hashes, configuration, model version to be
evaluated, thresholds); runs from the read-only worktree of the pin; raw results, tool versions and hashes committed; a stage-specific ledger of every
run including failed and aborted ones; a report generated from the records and checked against them; the three data kinds stored in separate
directories that say which they are. Where docs/94's infrastructure is not built yet (no implementation is authorized), the corresponding rule is
followed by procedure and said so.

## 5. Dependencies of this plan

| dependency | effect |
|---|---|
| approval at Gate A | nothing of section 4 runs before it |
| reduced-scale residency workloads (planner inputs at 8 and 16) | needed for D-a and for every W-RESID cell below 64; this is also the first step toward AC-73, which stays open until the candidate is validated at reduced scale with content checks |
| AC-57 (the planner's waste-rule exceptions) | the `replay` plans are produced by the planner as it is; its known exceptions are listed with every plan used |
| OB-2, OB-3, OB-8 | no result of this plan is a statement about them; the runs use the pinned RTL whose ownership proofs are qualified or pending and whose end-to-end progress is not established |
| CI | NO CI RESULT; every run is local and says so |

## 6. What is requested at Gate A

1. Approval, change or rejection of the workload classes and the matrix (sections 1, 2).
2. Approval of the validation methodology (section 3), in particular that PE-1.5's existing records are development evidence only for the new model.
3. Approval of the simulation plan and its budgets (section 4): 96 runs of the existing pinned RTL in four lines, the thresholds of 4.5, the stop rules.
4. Whether building reduced-scale workload and configuration files (no RTL change) is authorized as part of P2 / P3.
