# 295. Owner's decision: PE-2 Stage 4.5 diagnostic traces, LC-W, M-5 at 64x64, loader interlock, E4-102 and converter correction (record)

Recorded before any work under it. Work only in `aix-pe`, from the Stage 4.4 submission at `318a3c15`. E2 `b1e0f11` is unchanged during the evidence campaign. **Stage 4 is not fully accepted. Stage 5 is not authorized.**

## 1. Evidence disposition
- **Accepted only within their recorded size, environment and property scopes:** the newly established lemmas of docs/294.
- **Accepted as scoped lemma evidence:** the M-5 4x4 and 16x16 base/step results. The inconclusive 4x4 negative control remains an explicit limitation. This is not full M-5 closure.
- **Conditional:** the M-11 components that rely on a lifecycle list not established under live writes. Partition independence is not to be called established.

## 2. Diagnostic traces
- Exactly three, from the unreleased reserve (90 s):
  - the M8-T ownership failure, 30 s;
  - the M-11 output failure for P = 0, 30 s;
  - the M-11 output failure for P = 1, 30 s.
- The original failures are preserved.
- Diagnose reachability, harness constraints, ownership and actual architectural observability. Do not assume that a failed induction state is unreachable.
- A reformulation may be prepared and reviewed after diagnosis. This allocation does not authorize its execution.

## 3. LC-W
- A first 4x4 lifecycle campaign with legal live loader writes: 120 s from the unreleased reserve.
- Preregister one base, one inductive step, one non-vacuity cover and one discriminating negative control, capped at 30, 40, 25 and 25 s.
- Audit every inherited proof whose environment differs from the new one.
- Preserve upstream loader legality as a named assumption. Do not assume completeness of the PE in-use reports.
- Prepare larger-size transfer or proof plans only after the reduced-size result.

## 4. M-5 at 64x64
- The symbolic-index compositional direction of docs/292 section 1 is approved, with a ceiling of 515 s from MA-4.
- Before execution, reconcile the stated 515 s total with the listed 430 s of check limits. The difference is not authorization for extra attempts.
- Required:
  - exact structural correspondence;
  - sound predecessor-ghost assumptions;
  - a well-founded index proof;
  - explicit treatment of the SPLIT boundary at row H.
- Complete the reduced-size cross-checks and discriminating controls before opening the 64x64 checks.
- Finalization equality remains separate and depends on M8-L.

## 5. Loader interlock
- ILK-0, I-1 and I-2 of docs/292 section 2 are approved within 280 s from the unreleased reserve.
- ILK-0 must be independently established as a reachability lemma, not added as an environmental assumption.
- A reachable counterexample is a design or contract finding, not permission for another strengthening.
- In particular, examine whether mode changes can occur while partition 1 has a draining slot.

## 6. E4-102 and architecture decisions
- Re-pin aix-arch docs/155 at `2bb1e175`. Adopt the recorded RPI-A and RPI-B interpretations and E4-103 to E4-108.
- AM-31's conservative protection through affected-slot retirement is permitted. A squash mark alone does not establish that residual reference reads have ended.
- The VR-1 proof direction is approved. Its 120 s execution allocation is held until M8-L is established at each required size. Reconcile the ledger balance before its later release.

## 7. Converter correction
- HS-A with skid bypass and finite bypass constant N = 1 is selected as the preferred corrective design.
- Prepare a separate corrective-release plan. It must:
  - explicitly distinguish internal conversion/capture from external acceptance;
  - cover holding-stage contents, order, identity, stability, slot/tag lifetime, completion, abort priority, fault isolation, reset and mode change;
  - not equate holding-stage availability with external readiness, or converter grants with external result acceptance;
  - retain the existing FULL standalone single-job timing requirements, not silently weaken M-2 for SPLIT, and identify the exact arbitration-related timing difference that requires architecture clarification;
  - prove progress using engine-enabled cycles, with no assumption that the other partition's consumer eventually becomes ready;
  - compare the HS-A evidence-transfer impact against NCB-2. The structural area estimate is not physical evidence.
- No converter RTL implementation is authorized yet.

## 8. Execution control
- New active solver ceiling: 1,005 s, separately allocated as 90 + 120 + 515 + 280 s. No transfer outside these allocations.
- Review every new model before execution. Preserve failed and timed-out names.
- No retry, simulation, synthesis, second solver, new RTL, remote CI or main merge.
- Submit:
  - the updated dependency graph;
  - the counterexample diagnoses;
  - the criterion matrix;
  - the allocation ledger;
  - the separately proposed HS-A corrective release.
- Push with `[skip ci]` and stop.

## 9. How this record is applied (the PE owner's reading; nothing here widens the decision)
- **Allocation names.** The three reserve releases are recorded in the ledger as R45-T (traces, 90 s), R45-L (LC-W, 120 s) and R45-I (interlock, 280 s). The prefix R45- was checked against `docs/` and `tools/` before use. The M-5 checks are charged to MA-4 under a Stage 4.5 cap of 515 s. The unreleased reserve goes from 3,048.2 s to 2,558.2 s.
- **Runner.** Stage 4.5 has its own runner, `tools/pe2_s45_formal.py`. It patches no earlier runner. Errata E-8 and E-9 (docs/291) came from patching.
- **Preregistration and review.** docs/296, with the non-author reviews of every new model recorded there before execution.
- **The HS-A corrective release** is a separate document, docs/297. The submission is docs/298.
