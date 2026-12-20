# 317. PE-2 Stage 4.9: the RF-1b diagnostic, P1a, contract reconciliation with Architecture r6 (owner's decision on the Stage 4.8 submission)

> Status: **DECISION RECORD** of the owner's decision on the Stage 4.8 submission (docs/316, branch `pe2/stage4.8` at `2a1f0692`), recorded as directed.
> - Work continues exclusively in `aix-pe`, on branch `pe2/stage4.9` from `2a1f0692`.
> - **Architecture r6:** aix-arch `docs/163` (CTN-1 to CTN-5, CLB-1 to CLB-6, CLP-1 to CLP-10 with the prepared M2-A2 text, DKP-1 to DKP-5, WPH-1, WPH-2) and `docs/164` (obligation matrix r5), read with `git show` at `ee1295cf`. r6 reviewed the PE at `7ec0ced1` (Stage 4.7); Stage 4.8 (docs/311 to docs/316) was not before it.
> - **Stage 4 is not accepted. Stage 5 is not authorized.** E2 `b1e0f11` immutable.
> - Preregistration docs/318; contracts and the D-A / DF-1 stale-term argument docs/319; P1b proposal and record corrections docs/320; submission docs/321.

## 1. S48 dispositions

| # | decision |
|---|---|
| S48-1 | The newly established E2 evidence is accepted within its exact scope. **No mandatory criterion is newly closed** |
| S48-2 | **One 30 s diagnostic trace** of RF-1b's `m8t_pnew` failure, from MA-7: determine whether the state is reachable or only a counterexample to induction. **No reformulation and no proof rerun afterwards; the remaining M-8 progress obligation is carried to E3** |
| S48-3 | **RF-2 proof execution on E2 stops.** `en0` and the four controls are preserved. KL-4 is prepared with realistic per-component limits (model load and the checked step). The 23 timeouts are not repeated at a larger limit |
| S48-4 | The two remaining 16x16 covers and the 64x64 XK-0 obligations are carried into KL-3. **No fourth I-2 control.** I-2 stays open; the structural argument is supporting evidence only |
| S48-5 | AM-P1 approved; **P1a only** released |
| S48-6 | M2-A1 r2 and M2-A2 accepted **for contract review**, not as effective criterion amendments |

## 2. AM-P1: P1a

- **575 solver-seconds; 13 elaborations** = 3 lint / parameter-check + **at most 10 formal-model elaborations**; no simulation or synthesis.
- **Every formal model elaborated counts**, failed attempts and control variants included. Reusing an identical elaborated model for its base and step is not a second elaboration; every solver invocation is recorded separately.
- **P1a = KL-0, KL-1, KL-2 with the preregistered control, at the three planned sizes.**
- The even-R candidate domain with PART enabled, explicitly enforced; exact shape predicates over the whole presented fields and the effective requested mode.
- Legal-shape identity and illegal-start refusal verified separately. Refusal is atomic and is not an ISA zero-work outcome or fault.
- Harnesses written and reviewed, parameter provenance checked and exact per-check limits fixed before execution. No transfer, automatic retry or expansion.
- **Not released:** P1b, KL-3, KL-4, P2 to P7.

## 3. Contracts

- docs/313 reconciled with CTN-1 to CTN-5 and CLB-1 to CLB-6; **`fin` is the controlling contention definition.** AQ-1 to AQ-7 are kept for the Architecture r7 response.
- D-A / DF-1 stay design proposals: address the local asynchronous reset, accumulator and flag clearing, live-new-work preservation, row ownership and operand propagation; show why no stale term can affect subsequent jobs.
- No D-A, D-F or D-HS implementation beyond the existing isolated D-K′ candidate.

## 4. Record corrections

- Correct the status and evidence-transfer records without rewriting historical execution records: **M8-L and M8-A were NOT_RUN; XK-0 at 64x64 was NOT_RUN.** The docs/316 execution ledger controls.
- Prepare the P1b proposal from the actual P1a results and the lessons of R48-O / R48-X.
- Submit: the diagnostic result, the P1a result, the exact ledger, the criterion matrix and the outstanding AQ handoff. Push with `[skip ci]` and stop. No merge, no production-default change.
