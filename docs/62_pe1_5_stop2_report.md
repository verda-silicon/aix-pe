# 62. PE-1.5 review stop 2: report to the architecture owner

> Status: REPORT at the mandatory review stop 2 (docs/54 Q7, docs/56 section 8). Stages PE-1.5b and PE-1.5c are executed; the ownership contract of
> PE-1.5d is PROPOSED. **The work is stopped here. No stage-d RTL, no F-1 RTL change, no stage e, no stage f and no PE-2 work exists or is begun.**
> A status in this document is a statement of evidence; every decision is the owner's. The RTL is that of the tag `pe1_4-closure`, unchanged.

## 1. The thirteen deliverables of docs/56 section 8

| # | deliverable | where |
|---|---|---|
| 1 | stage-b modelling framework report | docs/57 |
| 2 | model inventory and reproduction commands | docs/57 sections 2 and 8; `make pe1_5b`, `make pe1_5c` |
| 3 | analytical versus cycle versus RTL comparison | docs/57 sections 4 and 5; per run in `results/pe1_5b/val_DV.csv`, `val_H2.csv`, `analytic.csv` (bound, prediction and measurement with workload and configuration hashes) |
| 4 | model calibration and held-out methodology report | docs/58 sections 1 to 4 |
| 5 | model limitations and uncertainty assessment | docs/58 section 5 |
| 6 | stage-c capacity and live-working-set report | docs/59 section 3 |
| 7 | scheduling and residency policy comparison | docs/59 sections 4 to 6; for the stage-b policies docs/58 section 6 and docs/57 section 7 |
| 8 | architecture sensitivity and Pareto results | docs/59 section 7 |
| 9 | recommended L1 capacity and bandwidth candidates, without freezing them | docs/59 section 8 |
| 10 | proposed ownership contract, including the F-1 resolution | docs/60; `spec/pe1_5/ownership_contract_v1_proposed.yaml` |
| 11 | proposed stage-d hardware mechanisms and verification obligations | docs/61 sections 1 to 4 |
| 12 | updated acceptance matrix and unresolved risks | this document, sections 3 and 5; docs/53 section 7 |
| 13 | updated stage-f formal carry-over plan | docs/61 section 5 |

## 2. Results in brief

**Stage b (docs/57, docs/58).**

- A modelling framework in three layers on one configuration and workload interface: analytical (Roofline, traffic, cycle bounds), an independent
  scheduling cycle model that reads no RTL trace, and the RTL. Six entry points, a model inventory, one example on all three layers.
- **Blind validation.** The sets were hashed and committed before any run (`30e1c27`), the model frozen (`97fef25`), the blind set H2 run and
  evaluated once (`e49a020`): **mean absolute relative error 0.298 %** over 586 RTL runs (median 0.114 %, P95 1.011 %, maximum 32.7 %, one run above
  10 %), against the mandatory 5 % and the 3 % target. On the development-validation set 0.434 % over 594 runs; on the closure's records 0.52 % over
  646 matrix runs.
- All 1,928 RTL runs lie inside the analytical bounds and below the Roofline. The first version of the Roofline did not hold (RTL runs exceeded it);
  it was corrected before the freeze (docs/58 section 5).
- Matrix wait is attributed completely in the model (no unattributed cycle in 1,598 target runs). The RTL has only two counters to compare with.
- **Policies.** Of eight candidate scheduling policies none beats static scheduling (unlimited refill-ahead, eager drain) by more than the model's
  error, in the model or in the RTL. Limiting the refill-ahead depth to 1 or 2 blocks costs 7 % to 44 %; depth 4 costs nothing on a steady interface.
  Model and RTL agree on the direction of every decided pair on H2.

**Stage c (docs/59).**

- A new L1 planner beside the imported one and an independent legality checker; 2,980 plans checked, none breaks a safety rule; 72 plans executed
  on the RTL at 512 KiB, 1 MiB and 2 MiB, all with correct contents; the model within 0.19 % of the RTL on average on those runs (maximum 3.4 %), with
  no disagreement on the direction of any difference.
- **A footprint is not a working set**: the closure's capacity workloads have live working sets of 18 KiB to 48 KiB; the revisit workloads 104 KiB to
  1,412 KiB.
- **Under static scheduling a larger L1 gave no benefit in any run of stage c.** With reuse-aware residency a larger L1 pays under stated conditions:
  the external interface limits the run (64 bytes per cycle here; at 128 or 256 the matrix is the limit and only the traffic changes), the workload
  uses data again, and the data used again exceeds the smaller L1. RTL: at 512 KiB the reuse-aware policy needs 8 %, 10 % and 19 % fewer cycles than
  static scheduling on the three working-set classes; 1 MiB adds 8 % on the class whose cyclic set fits it; 2 MiB adds 10 % on the class whose set
  fits only there.
- **A result the plan did not foresee, found by the RTL:** the reuse-aware policies as first defined were 46 % SLOWER than static scheduling on an
  interface that is unavailable for long, because they also shrank the result region. A follow-up list (model only, added after the first results and
  labelled so) shows that keeping the result region removes the loss. How the L1 is divided between results and operands should follow the longest gap
  of the interface.
- The eviction rule with future knowledge is a bound on fetches, not on cycles, and is reported as that.

**Stage d, specification only (docs/60, docs/61).** A proposed ownership contract of 48 clauses and nine invariants, with the configuration clauses that
implement the decision on finding F-1, seven questions for the owner, five enforcement mechanisms with cost estimates, and the verification
obligations FD1 to FD11 and VD1 to VD3. The updated plan for the seven formal obligations carried into stage f.

## 3. Acceptance matrix AC-41 to AC-82 at this stop

Texts of the criteria: docs/53 (unchanged). "Evidence status" is computed or argued from the results named; the owner's decision is recorded only
where docs/56 records it.

| criteria | state at stop 2 |
|---|---|
| AC-41 (historical baselines reproduced on the final files) | not due before the final pass of stage f. Interim evidence: the historical result directories, the imported files, `rtl/`, `sim/` and the closure's models are identical to the tag `pe1_4-closure` (`results/pe1_5c/xc1.json`) |
| AC-42 (matrix engine unmodified; no PE-2, NoC, command processor, vector unit) | holds at this stop: no RTL file differs from the tag; stages b and c added models, a planner, a checker, tools and documents only |
| AC-43 (`L1ORG = 0` the sole default) | holds: every RTL run of stages b and c uses the reference organisation |
| AC-44 (every new mechanism behind a parameter) | nothing to judge yet: no hardware mechanism was added. The proposed contract names its parameters (docs/60 section 13) |
| AC-45 (the open PE-1.4 criteria reported with their exact state) | AC-23, AC-25: partially satisfied, unchanged (docs/56). AC-27: partially (read latency 4 in stage f; 32-byte words deferred by SA-5, not counted). AC-34: partially. AC-38: NOT satisfied, NO CI RESULT |
| AC-46, AC-47 | PARTIALLY SATISFIED (owner, docs/56); carried: docs/61 section 5, C1 to C4 |
| AC-48 | FULLY SATISFIED within the checked configuration and proof scope only (owner, docs/56); carried: C5, C6, C7 |
| AC-49, AC-50, AC-51 | FULLY SATISFIED (owner, docs/56) |
| AC-52, AC-52a, AC-52b, AC-52c | evidence status FULLY SATISFIED (docs/58 section 7; note on AC-52c: no synthesis experiment ran through the shared interface in this stage) |
| AC-53 | evidence status FULLY SATISFIED: blind-set mean absolute relative error 0.298 % against the mandatory 5 % |
| AC-53a | evidence status FULLY SATISFIED for family, configuration and traffic pattern; by SCALE the blind set has one scale only (64 x 64), by its definition |
| AC-53b, AC-54, AC-55, AC-55a | evidence status FULLY SATISFIED (docs/58 section 7; AC-54 as a model result; AC-55 with a negative outcome: no candidate policy beats static scheduling) |
| AC-56 | evidence status FULLY SATISFIED (docs/59 section 9) |
| AC-57 | evidence status PARTIALLY SATISFIED as written (docs/59 section 9): see section 4, items D1 and D2 |
| AC-58, AC-59 | evidence status FULLY SATISFIED (docs/59 section 9) |
| AC-60 | NOT SATISFIED: the contract is proposed (docs/60) and needs the owner's approval |
| AC-61 to AC-80, AC-82 | not started; not authorized |
| AC-81 | not due (the final commit of PE-1.5); no CI run exists for any PE-1.5 commit: NO CI RESULT |

## 4. Deviations, limits and things the owner should weigh

| # | item | detail |
|---|---|---|
| D1 | **Rule C6 of the checker is broken by the reuse-unaware policies.** | 614 of the 2,980 plans of stage c (the policies `static`, `fit`, `static_double` on revisit workloads) fetch from outside a content that is still resident. Row VC2 of docs/52 asks that every re-fetch have a cause. I did not waive or weaken the rule: the checker now reports `safe` (every rule but C6) beside `legal` (every rule), and the reports give both counts. No plan breaks a safety rule. Whether a baseline that re-fetches on purpose should count against AC-57 is the owner's reading |
| D2 | **The new planner does not plan the L0.** | The L0 slots and transfers are the imported planner's in every workload, because a block's operand schedule is tied to its slot. Eviction and re-fetch at the L0 are what the imported plan already does; the new planner decides the L1 above it. AC-57 does not say which level; I report it as a limit |
| D3 | **Two policies were added after the first results** (list xc6). | They were needed to separate reuse from result-region sizing after the RTL contradicted the expectation. They are in a list of their own, model only (the RTL cap of XC4, 72 runs, was already used), labelled in the manifest's history and in docs/59 section 5a. The run manifest was rewritten once for it, before that list ran; my first history note in it was inaccurate about which lists had already run and was corrected in the next commit (`3a15b90`) |
| D4 | **The revisit workloads are made by copying content.** | The imported generator gives every visit a block of its own; `tools/pe1_5_wl.py` copies the first visit's weight content into later visits and recomputes the expected results with the functional reference. The RTL's own content checks pass on all of them |
| D5 | **The capacity runs of DV and H2 use an L1 of 64 KiB**, so that ten-tile workloads fill it. | This is a parameter value of the existing RTL, used for model validation only. The 512 KiB to 2 MiB range has RTL evidence in stage c |
| D6 | **Stage b ran RTL.** | The proposal said "no RTL" for stage b; the model cannot be validated on new sets without RTL measurements. Recorded as manifest amendment XB9 in docs/56 section 7 before the runs. No RTL was designed or changed |
| D7 | **Model-only parameters.** | The request latency of the external interface, one shared budget for both directions with its feedback rules, and random availability have no counterpart in the harness. Results that depend on them (XB5, parts of XB6, the latency column of stage c) have no RTL check |
| D8 | **The blind set has one scale.** | DV and H2 are 64 x 64 by their definition in the manifest; errors by scale exist for the calibration set only |
| D9 | **One mechanism smoke test before the manifests.** | Three plans were run on the RTL on one RV-cal workload to check that the harness accepts a transfer reading a refill made for another block of the same content. Stated in the commit that added the manifests |
| D10 | **A stage-a document depends on a file kept for it.** | docs/55 records the hash of the experiment manifest as it was in stage a; version 1 of the manifest is kept in `spec/pe1_5/history/` so that the stage-a report is unchanged byte for byte |

## 5. Unresolved risks

| class | risk | state |
|---|---|---|
| correctness | No known correctness defect in the RTL of the tag. Finding F-1 is decided and NOT yet implemented: until M1 exists, a window beyond the capacity still leads to a late refusal and a link abort, and the composed formal checks still assume E1 | open by decision; docs/60 section 3, docs/61 C4 |
| correctness | An illegal plan is executed silently by today's hardware; only the software checker stands between a planner fault and corrupted memory | open until stage d; docs/61 section 1 |
| formal | AC-46, AC-47 partial; AC-48 proved for one small configuration; no progress result; no latency-4 result; whole words only | carried: docs/61 section 5 |
| model validity | The model is not valid for workloads that wait for the vector client, and is 14 % to 17 % pessimistic for level-based L1 policies under adversarial second-port traffic. On gated interfaces single-workload results can be off by a whole off-interval | docs/58 section 5 (L1 to L3); no selection rests on those regions |
| model validity | Results that depend on the request latency, on a shared external link or on its feedback rules are unvalidated (D7) | to be validated in stage e, where the system-side agent is built |
| performance | Small M leaves the array idle whatever the memory does: on these workloads the mapping bound is the binding roof in most runs (docs/57 section 4). Stage c's gains are memory-side gains on small-M workloads; they do not change that | a PE-2 topic, unchanged |
| performance | The division of the L1 between results and operands was shown to matter and no rule for it was run | proposal for stage f |
| architecture | The measured demand for regions at block granularity (45 to 309) is far above the table sizes of the manifest (2 to 16). With arenas the eviction granularity changes, and its cost is not measured | docs/61 section 2; docs/60 question 6 |
| architecture | The built width of the L1's write channels is one parameter for every port, so a narrow DMA-OUT link also throttles the system side's refills | proposal for stage f |
| timing | The permission check of the proposed contract is on the acceptance path; its depth is unknown. No timing claim of any kind is made | XD4, stage d |
| macro feasibility | Unchanged: no memory compiler data; the assumption list of docs/46 section 4 stands | blocked on technology inputs |
| integration | No NoC, no command processor, no real vector unit: who issues tokens, retries refused accesses and holds the plan is a stand-in in every experiment | docs/49 section 6 |
| reproducibility | AC-38 and AC-81: NO CI RESULT. No CI run exists for `pe1_4-closure` or for any PE-1.5 commit; every run was refused for account billing before a job started. Docker is not available on this machine: the Verilator 5.020 container was not revalidated. Everything reported here was run locally with Verilator 5.054 | open |

## 6. Decisions asked of the owner

1. **The status of AC-52 to AC-59** (evidence statuses in section 3), in particular the reading of AC-57 (D1, D2) and of AC-53a for scale (D8).
2. **The ownership contract** (docs/60): approval, amendment or rejection, and its seven questions: the empty window; a port without a valid
   configuration; what the manager's reset does to its regions; refusal or waiting for a dependent consumer; write once per generation; the table
   sizes and the region granularity (blocks or arenas); and whether the configuration clauses are adopted under a parameter of their own.
3. **Where mechanism M1 (finding F-1) is built**: with the ownership RTL of stage d, or in stage f with its verification (FF8). It is separable.
4. **Whether to carry into stage f** (each is a proposal, none is begun): a rule that sizes the result region from the longest gap of the external
   interface; a width parameter for the L1's write channels that is separate from the DMA-OUT link's; arena-granularity eviction in the planner; an RTL
   confirmation of the model-only points this report names (256 KiB; `lru_quarter`; set K at three capacities).
5. **The stage-d verification obligations** (docs/61 section 4) and their formal budgets.
6. **Authorization of the next step.** Nothing beyond this stop is authorized.

## 7. What was verified at this checkpoint, and what was not

| check | result |
|---|---|
| RTL against the tag `pe1_4-closure` | no difference in `rtl/`, `sim/`, `legacy/`, `provenance/`, `model/cycle/l1cyc.py`, `model/cycle/trace.py` or any historical result directory (`git diff`); the 177 imported files identical by hash (`tools/migrate.py check`) |
| stage-a record | docs/55 and `results/pe1_5a/` identical to `27e7407`; `tools/pe1_5a_report.py --check` up to date |
| RTL simulation, stage b | DV: 600 runs listed, 594 run, 594 pass, 6 not applicable. H2: 600 listed, 586 run, 586 pass, 14 not applicable. Every run with the harness's L0 and L1 content checks and protocol monitors |
| RTL simulation, stage c | 72 of 72 pass, run twice (the second time on the final files, with the same cycles) |
| plans | 2,980 plans of stage c and 892 of stage b checked by the independent checker: none breaks a safety rule; 614 break rule C6 only (D1) |
| blind-set discipline | `tools/pe1_5b.py frozen_ok()`: the frozen model files, constants, policies and run list are unchanged since the freeze commit |
| unit tests | `pytest tests/unit`: 143 pass (17 of them new: the models, the planner, nine seeded illegal plans, the shared interface, the closure models unchanged) |
| generated documents | `tools/report.py --check`, `tools/pe1_5b_report.py --check`, `tools/pe1_5c_report.py --check`: up to date |
| lint | `tools/lint.py`: every configuration clean (the RTL is unchanged) |
| machine-readable files | the experiment manifest and the proposed contract parse as YAML |

**Not run at this checkpoint:** the protocol and integration test directories, the historical regressions, the formal sets and the synthesis jobs
(nothing they cover was changed; the final pass of stage f runs them all, AC-41); any CI job (NO CI RESULT); anything in the Verilator 5.020
container (Docker is not available).

## 8. Not started

Stage d RTL (ownership; the configuration clauses of finding F-1), the reference checker of the contract, stage e (dynamic priority and credits, the
system-side agent), stage f (read latency 4, registered boundaries, the formal carry-over C1 to C7, integration, `L1ORG = 1` as a comparison
candidate, the final pass), and PE-2.
