# 304. PE-2 Stage 4.7: diagnostic, M-5 Q-1 and the E3 corrective-release package (owner's decision on the Stage 4.6 submission)

> Status: **DECISION RECORD** of the owner's decision on the Stage 4.6 submission (docs/303, branch `pe2/stage4.6` at `6b11be31`), recorded as directed.
> - Work continues exclusively in `aix-pe`, on branch `pe2/stage4.7` from `6b11be31`.
> - Architecture input, read with `git show` at aix-arch `9e49b72f`: `docs/159` (contract coordination r4: CLR-1 to CLR-7, PLS-1 to PLS-7, KXI-1 to KXI-7, XST-1 to XST-18) and `docs/160` (obligation matrix r3, XOM-42, XOM-51, XOM-52, XOM-54).
> - E2 (`b1e0f11`, `pe2/stage4/rtl/mx_stream_p.v`) is **immutable**. **Stage 4 is not fully accepted. Stage 5 remains closed.**
> - The preregistration is docs/305. The diagnostic and the plans are docs/306. The revised E3 package is docs/307, the M2-A1 criterion amendment docs/308, the evidence-transfer matrix, verification sequence and budget docs/309, the submission docs/310.

## 1. S46 decisions

| # | decision |
|---|---|
| S46-1 | **Accepted within scope:** LC-W at 16x16 and 64x64 (base and step); the 4x4 grant-cut drain prerequisite (`s46_drc`); XK-0 at 4x4; the 16x16 XK-0 base, step and negative control. The incomplete covers and every environment restriction are preserved |
| S46-2 | **Exactly one 30 s diagnostic trace** of `s46_m8t_ind_4x4k4`: the identical audited failed model, a new diagnostic identifier. `m8t_fs_d` is diagnosed before a reformulation is proposed. The state is not classified as unreachable without evidence |
| S46-3 | RF-2 remains **not established**. Propose a componentwise output-bundle decomposition that preserves complete data, identity, ordering and timing correspondence. No masking, no larger-limit rerun |
| S46-4 | Prepare separate, reachable XK-0 cover obligations at 16x16, then the 64x64 plan. The cover prerequisite is not removed |
| S46-5 | I-2 stays open. Prepare a control with a meaningful search-depth margin. A structural argument may support, not replace, the required verification |

## 2. M-5 at 64x64

- **docs/301 Q-1 only is authorized, ceiling 190 s.** Q-2's 125 s are not released.
- Before the candidate-size checks: the reduced-size CR-1 correspondence, its controls, and a **size-independent justification** of the 64x64 selection equivalence.
- Index induction, reset semantics, NA-K and every existing property statement are preserved. Finalization equality stays dependent on M8-L.
- If Q-1 fails or times out, the result is preserved and the allocation stops.

**Total new solver authorization: 220 s** = the 30 s diagnostic + the 190 s Q-1 group. No transfer, no retry, no further solver execution.

## 3. E3 corrective release: the priority work package

- Reconcile docs/302 with Architecture CLR-1 to CLR-7, PLS-1 to PLS-7 and KXI-1 to KXI-7.
- A revised isolated E3 release with three deltas:
  - **D-HS:** HS-A, skid bypass, bounded arbitration, stable row identity and data, external-acceptance-driven ownership and retirement;
  - **D-K′:** overflow-safe local validation of the entire legal PE shape on every engine start, including a non-reference SINGLE, in either partition and mode; the refusal atomic, the other partition unaltered;
  - **D-CLEAN:** a design route for bounded abort and fault cleanup under the Architecture stall contract; DO-A preferred, DO-F reconciled explicitly.
- Cycle identity retained in FULL and in uncontended SPLIT, failed launches included.
- **M2-A1** recorded only with the exact CLR-3 contention definition, restricted to TD-1 and TD-2 timing effects; CLR-5 numerical and transaction identity mandatory. Non-author review of the criterion amendment. **It does not close M-2.**
- An isolated **D-K′ intermediate source candidate**, only after its shape domain and refusal semantics have been reviewed against the architecture contract. It is **not built, simulated or formally executed** under this release.
- D-HS and D-CLEAN stay design proposals pending the reconciled contract and a release budget.

## 4. Evidence transfer

- A per-criterion E2-to-E3 applicability matrix, accounting explicitly for M-2, M-4, M-5, M-6, M-7, M-8, M-11, VR-1, I-1 / I-2, XK-0, live writes and each newly introduced behaviour.
- Local shape-check evidence without NA-K's extent assumption is kept apart from the still-open upstream IO-K and loader obligations.
- The exact E3 verification sequence and a new budget are proposed. Expired E2 allocations are not reused; no evidence transfers automatically.

## 5. Stop

- Submit: the diagnostic, the Q-1 results, the updated criterion matrix, the M2-A1 review and the revised E3 package.
- **Not authorized:** an E2 functional change, a full E3 implementation, simulation, synthesis, a second solver, remote CI, a merge to main, Stage 5 entry.
- Every historical failure and timeout is preserved. Push with `[skip ci]` and stop for release review.
