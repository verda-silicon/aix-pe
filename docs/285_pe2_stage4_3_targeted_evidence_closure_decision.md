# 285. Owner's decision: PE-2 Stage 4.3 Targeted Evidence Closure (record)

Recorded before any work under it. Repository ownership: `verda-silicon/aix-pe` only; every sibling repository is read-only.

Reviewed submission: branch `pe2/stage4.2`, head `44dc539`; execution submission `7d9f8bc`; unchanged functional candidate E2 `b1e0f11`; docs/282, docs/283, docs/284 and register section 31 of docs/101. Main remains `1f3cb3d`.

## 1. Acceptance disposition
- **Accepted within their exact demonstrated domains and assumptions:** M6-L0 (drain lemma) at all three sizes; M6-L2 at 64x64 under its established hold premises; the slot-allocation results; the 16x16 cell-instance correspondence; cell stall invariance; the read-only instrumentation correspondence.
- These results are **not** promoted into closure of their dependent obligations.
- **Stage 4 is NOT fully accepted.** Open: M-2 output-data correspondence, M-4 cell-level equality, M-5, the remaining M-6, larger-size M-7, M-8 progress, M-11 and the D-3 interlock-completeness obligation.

## 2. Evidence integrity and Amendment 13
- Preserve every failure, timeout, diagnostic trace, vacuity result and runner classification, and the permission-control refusal recorded in docs/284 section 8.
- Do not retry the refused combined command. Do not circumvent any approval or permission control.
- Prepare Amendment 13 as a separately reviewable preregistration:
  - identify the exact previously established `gh_first_noslot` property;
  - demonstrate candidate, size, reset, configuration and antecedent correspondence;
  - establish every additional conjunct independently;
  - do not replace a disputed assertion by an unproved assumption;
  - document the relationship to the two failed head-lemma formulations;
  - obtain a non-author review.
- Submit the preregistration and its exact ledger allocation before execution.

## 3. Targeted M-5 execution boundary (the only execution release)
- Subject to the reviewed preregistration and to the applicable execution permission, only the proposed M-5 head ladder and chain/cell ladder are authorized, within MA-4.
- Limits:
  - at most 870 solver seconds in aggregate;
  - no expansion of MA-4 and no transfer into it;
  - at most 300 seconds per check.
- Order and stopping:
  - execute prerequisites before dependents;
  - stop the dependent ladder if a prerequisite fails or times out.
- Verify the exact remaining MA-4 ledger balance before starting. If it is below the requested allocation, stop and report.
- After a failed check in this release, no further strengthening or reformulation without a further decision.
- Required result: per-cell contribution accounting, including product association, initialization, term count, exclusion of stale and duplicate terms, and valid composition with the approved W56 bound.
- Do not claim that accumulated K equals accepted K at finalization unless the drain-timing premise is separately established.
- If the session's controls refuse execution, stop and submit the blocked state without trying another route.

## 4. M-11 proof decomposition
- Do not execute the proposed 840-second larger-size campaign yet.
- First reformulate the 4x4 proof so that its induction relation is explicit and tractable.
- Preserve both parts of M-11:
  - A: normal transaction non-interference at equivalent logical boundaries;
  - B: fault, abort and cleanup isolation under arbitrary legal timing.
- For an arbitrary-index memory proof, review whether equality at the selected entry alone is sufficient to determine the transition at that entry. Account for cross-entry reads, dynamic indices and every relevant shared-memory dependency.
- A pointwise observation alone is not a proof of full-state equality.
- Keep grant-schedule equality distinct from cross-partition progress. Do not infer fairness from a fixed-grant safety proof.
- Prepare the next proof allocation, prerequisites and controls for review. Do not execute them.

## 5. Other formal obligations
Revised compositional proof plans are required for M-2, the remaining M-6, M-7, M-8 and loader interlock completeness:
- M-2 must include observable output data.
- M-6 must cover temporal scale association and the snapshot frame conditions.
- M-7 must distinguish state equality from the response differences inherent in a masked-input experiment.
- M-8 must prove cleanup progress per obligation, not whole-partition quiescence.
- Loader legality and PE interlock completeness must be established separately.
- Timed-out formulations are not to be repeated with merely longer limits.

## 6. SPLIT converter and loader boundary
- Read the architecture's new Stage 4 boundary decision when published.
- Preserve D-2 as a separate progress blocker.
- Compare the proposed corrective designs against:
  - bounded bypass;
  - readiness and backpressure isolation;
  - stable or withdrawable output offers, as the contract requires;
  - normal and fault-cleanup service;
  - preserved abort cleanup;
  - area and interface impact.
- Do not change E2 or the candidate parameter set.
- D-3:
  - explicitly retain the legal write-index and destination guarantees, including the out-of-range `wa_row` issue;
  - PE interlock completeness, local decode correctness and prevention of unintended state updates remain proof obligations.

## 7. Contract coordination
- Review the architecture's E4-102 clarification against AM-31. Do not silently reinterpret the immutable revision 3 text.
- No reference producer, runtime ABI or physical authorization implementation is requested.
- Confirm that no L1 generation and no PE context identifier is treated as a tensor content version.

## 8. Execution limits and submission
- Only the conditional 870-second MA-4 release of section 3 is proposed for execution. Every other new solver allocation requires review.
- The cumulative ceiling of 10,393 seconds and its allocation ledger remain unchanged.
- No simulation, production RTL change, synthesis, second solver, tool installation or CI.
- Produce:
  - an updated mandatory-criterion matrix;
  - a proof-dependency graph;
  - an exact candidate evidence-applicability matrix;
  - the execution ledger;
  - the corrective-design proposals.
- Commit and push a separate Stage 4.3 review branch with `[skip ci]`. Stop for acceptance review.
- Do not merge into main. Do not declare unconditional Stage 4 acceptance. Do not begin Stage 5 or adopt Architecture B.
