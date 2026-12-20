# 327. PE-2 Stage 4.11: the owner's decision on the Stage 4.10 submission (record)

> Status: **DECISION RECORD** (owner; on docs/326 at `60b5ac6`). Branch `pe2/stage4.11` from `e6758d1` (the Stage 4.10 record test on top of `60b5ac6`). **Stage 4 remains unaccepted. Stage 5 is not authorized.**

## 1. S410-1, evidence acceptance

- **Accepted:**
  - KL-0 at 4x4, 16x16 and 64x64, within its recorded parameter domain and environment;
  - the corrected KL-2 negative control (`s410_kl2c_4x4k4`), as discriminating evidence.
- **Preserved:** the original INFRA_FAILURE (`s49_kl2c_4x4k4`) and both Stage 4.10 TIMEOUT results.
- **KL-1 and KL-2 remain NOT ESTABLISHED.** P1b was not released.
- **The lapsed 532.8 s and four unused elaborations remain expired.**

## 2. S410-2, a structural-first compositional proof

- **No repetition of the monolithic checks:** the monolithic KL-1 / KL-2 checks are not repeated with longer limits.
- **Strategy:** a structural-first correspondence. Register-class decomposition is only a fallback for unresolved local cones.
- **First step:** establish the exact source and elaborated-structure delta between E2 and the intermediate.
- **KL-1:**
  - use KL-0;
  - prove the legal-shape admission-control relation;
  - establish the correspondence of the remaining state-transition and compared-output logic, by structural matching or constrained local equivalence;
  - send only genuinely unresolved cones to the solver.
- **KL-2:**
  - compare with the intended masked-start execution;
  - prove refusal of the original illegal-shape condition;
  - show that all state transitions and compared outputs match the masked-start execution, except the permitted refusal indication;
  - account for every path by which start, acceptance, configuration legality and shape legality influence state or outputs.
- **No unestablished premises:** acceptance equality, equal next states or the frame property are not assumed. Every composition premise is itself established.

## 3. Evidence acceptance conditions

**What must be established:** the original KL-1 and KL-2 statements, not a weaker replacement.

**Required:**
- complete register correspondence, including memories and shared state;
- complete compared-output correspondence;
- reset, enables, arbitration and free inputs;
- the exact mapping of the tied-write environment;
- the `out_data` / `out1_data` exclusions;
- no unclassified state or output cone;
- why the local results compose into the original one-step relation.

**Conditions on the method:**
- **Tool summaries:** a yosys equivalence summary alone is not sufficient. Assumptions, cut points, matched cells, unresolved cells, reset behaviour and the precise property proved must be audited.
- **Arbitrary equal states:** the requirement is preserved. A reset-reachable claim is not substituted without an explicit transfer theorem.
- **Controls:** the existing discriminating control is retained where applicable. New negative controls are added, including an injected admission or next-state delta that the construction must detect.

## 4. Budget and execution

| size | formal execution ceiling | new model elaborations |
|---|---|---|
| 4x4 | 180 s | 6 |
| 16x16 | 240 s | 6 |
| 64x64 | 480 s | 6 |
| total | 900 s | 18 |

**Accounting:**
- SMT and SAT-based equivalence execution count against the allocation. Structural-pass and elaboration wall time are recorded separately.
- **Per-check limits:** 120 s by default; at most 180 s for a justified 64x64 check.
- **The figures are hard ceilings,** not automatic allocations.

**Before execution:** commit the exact model list, proof partition, limits, controls, dependency graph and composition argument, and obtain a non-author review.

**Execution:**
- Run 4x4 first.
- The larger sizes are released without another owner round only when the smaller size establishes every required component and the structural correspondence stays applicable.
- **Not authorized:** an unchanged-model retry, an automatic expansion, or a fallback to another full-engine miter.
- **If structural normalization fails:** classify the unmatched cones first, then run only a preregistered local decomposition within the remaining allocation.

## 5. S410-3, P1b split into its actual proof dependencies

- The existing inert draft and its corrected arithmetic are preserved.
- **KL-3 is conditionally released** if KL-1 and KL-2 are fully established at the required sizes:
  - 430 s and 13 elaborations;
  - the size escalation and cover prerequisites;
  - review R-19 and a committed preregistration and harnesses before execution.
- **KL-4 is not released.**
  - First, prepare the exact proof-transfer assessment for the lifecycle list and `S42_DR` on the intermediate, with live writes and without NA-K. It must determine whether they can be established through the new structural correspondence, an independently justified live-write extension, or direct reproof.
  - **The tied-write KL-1 / KL-2 results do not establish these live-write premises.**
  - Prepare a bounded proposal for any needed proofs.
  - The 820 s and 28 elaborations stay unreleased, and the 115 s stays unusable.

## 6. Architecture handoff

- docs/324 stays the controlling handoff: decisions on AQ-2b, AQ-3 and AQ-5 to AQ-10 are requested.
- Contract review may proceed in parallel.
- M2-A1 r3, M2-A2 and D-A / DF-1 remain proposals.

## 7. Scope and submission

- **Not authorized:** functional changes to E2 or the intermediate, an E3 implementation, simulation, synthesis, a second solver, Stage 5 and remote CI.
- **No declarations beyond the results:** M-5, M-11, D-K′ and Stage 4 are not declared closed.
- **Submission:** the structural correspondence map, the proof-composition argument, the ledger, failed or unmatched cones, and the updated criterion and applicability matrices.
- All pushes use `[skip ci]`.
