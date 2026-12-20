# 322. PE-2 Stage 4.10: the owner's decision on the Stage 4.9 submission (record)

> Status: **DECISION RECORD** (owner; on docs/321 at `1cf044d`). Branch `pe2/stage4.10` from `1cf044d`. **Stage 4 remains unaccepted. Stage 5 is not authorized.**

## 1. S49-1, the RF-1b diagnosis

- **Accepted within its established 4x4 environment.** The failing induction state is excluded by the established lemma `[m5_idle_noslot]`.
- **The original failure is retained** (`s48_m8t_ind_4x4k4` DUT_FAILURE). The diagnosis is **not an M-8 progress proof**.
- **M8-T, M8-L and M8-A are carried into E3.** On E3 the relevant lemma must be re-established, or valid correspondence evidence provided, **before it is assumed**.

## 2. S49-2, P1a-R

- **Authorized within:** 574.1 remaining solver-seconds; 9 remaining model elaborations.
- **Control:**
  - It gets a new name.
  - The existing negative-control model may be reused only after byte-identical correspondence is confirmed.
  - The corrected control must fail on `u_out` or `u_state`, and on no unrelated assertion.
  - The property attribution and the injected illegal-acceptance cause must both be verified.
- **Preserved:** the historical INFRA_FAILURE classification and the original ledger entry.
- **The nine KL-0, KL-1 and KL-2 checks remain unchanged.**
- No further retry or automatic budget expansion.

## 3. S49-3, the conditional P1b release

- **Condition:** if P1a-R satisfies every preregistered acceptance criterion, proceed directly to P1b without another owner round.
- **Plan:** docs/320 section 4, after the allocation arithmetic is reconciled before execution.
- **Hard upper limits:** 1,365 solver-seconds; 41 model elaborations.
- **Arithmetic:** the listed KL-3 per-check caps sum to 430 s, not the approximate 545 s subtotal; the discrepancy must be resolved explicitly. **Unallocated slack is not an automatic retry allowance.**
- **Structure:**
  - The 16x16 cover prerequisites of the 64x64 KL-3 checks are preserved.
  - KL-3 and KL-4 stay separate; a failure affects its actual dependencies, not independent obligations.
  - The stopped E2 RF-2 campaign is not repeated.

## 4. S49-4, the Architecture handoff

- Send docs/319 and docs/321 section 4 to the Architecture owner, requesting dispositions for AQ-2b, AQ-3, AQ-5, AQ-6, AQ-7, AQ-8, AQ-9 and AQ-10.
- M2-A1 r3, M2-A2 and D-A / DF-1 **remain proposals**.
- No E3 design that presupposes their approval is implemented.
- The contract review may proceed in parallel with P1a-R and P1b.

## 5. Acceptance and scope

- **No declarations beyond the evidence:** M-5, M-11, D-K′ and Stage 4 are not declared closed beyond the actual evidence.
- **Preserved:** NA-K, IO-K and the upstream legality obligations.
- **Not authorized:** functional E2 changes, E3 implementation, simulation, synthesis, a second solver, Stage 5 and remote CI.
- **Submission:** results, with revised proof-dependency, criterion and applicability matrices.
