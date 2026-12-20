# 311. PE-2 Stage 4.8: E2 evidence round, M2-A1 and D-CLEAN reconciliation with Architecture r5, D-K′ P1 (owner's decision on the Stage 4.7 submission)

> Status: **DECISION RECORD** of the owner's decision on the Stage 4.7 submission (docs/310, branch `pe2/stage4.7` at `7ec0ced1`), recorded as directed.
> - Work continues exclusively in `aix-pe`, on branch `pe2/stage4.8` from `7ec0ced1`.
> - **New controlling coordination record:** aix-arch `docs/161` (contract coordination r5: HSR-1 to HSR-6, CUD-1 to CUD-8, STL-1 to STL-3, DKS-1 to DKS-7, IWP-1 to IWP-3, XSU-1 to XSU-8) and `docs/162` (obligation matrix r4), read with `git show` at `44a9dd77`. `docs/161` reviewed the PE at `6b11be31` (Stage 4.6); Stage 4.7 (docs/304 to docs/310) was not before it.
> - **Stage 4 is not accepted. Stage 5 is not authorized.** E2 `b1e0f11` is immutable.
> - Preregistration docs/312; M2-A1 revision 2 docs/313; revised E3 contracts (D-K′ P1 reconciliation, D-CLEAN, the E3 M-5 decomposition, evidence transfer) docs/314; cross-repository handoff docs/315; submission docs/316.

## 1. S47 dispositions

| # | decision |
|---|---|
| S47-1 | **Accepted** within their established assumptions and domains: CR-1 and Q-1 I-l at 4x4 and 16x16. The 64x64 Q-1 base is accepted as **base-only evidence**. **M-5 stays mandatory and OPEN** |
| S47-2 | The RF-1 diagnosis is accepted as a diagnosis, **not closure**. **RF-1b released (72 s)**, followed conditionally by M8-L (94 s) and M8-A (34 s): **200 s from MA-7** |
| S47-3 | The E2 64x64 base-only result is preserved. **No Q-2 or Q-1s on E2 this round.** A sound per-assertion decomposition is prepared for the eventual E3 proof, with its induction hypotheses and a non-circular composition argument |
| S47-4 | **Released, as separate allocations, from the existing earmarked balances:** the RF-2 decomposition (240 s); the XK-0 separate covers and the 64x64 checks (240 s); I-2C2 with its named steps (65 s) |
| S47-5 | M2-A1 accepted **in direction only**, subject to the reconciliation of section 2 |
| S47-6 | Prepare the Architecture handoff |
| S47-7 | **P1 only is released:** 1,000 solver-seconds and 3 elaborations for the D-K′ intermediate |

**Newly released E2 solver time: 745 s** (200 + 240 + 240 + 65). P1 has its own independent allocation. No transfer, no double counting.

## 2. M2-A1 reconciliation with Architecture r5

- HSR-2 states that ENG-R `want_n = 11` is equivalent to CLR-3; docs/308 (R-14 finding A1) found otherwise. **Do not assume the equivalence.** Establish it over reachable states, or keep the all-valid-slot final-row definition. If unresolved, return it to the Architecture.
- Amend M2-A1 to cover all five HSR-3 conditions: (a) prefix identity, (b) causal confinement, (c) re-alignment from related arbitrary states, (d) identical transaction-sequence inputs, (e) finite-prefix and equal-quiescence comparison.
- Resolve CL-1b explicitly, including later FULL execution after SPLIT contention and every remaining affected output. **No general timing waiver.**

## 3. D-K′ P1

- Before execution, reconcile docs/309 with DKS-1 to DKS-7, including KL-0 (exact equality of the engine-local shape predicate with NA-K's), KL-1 (legal-shape cycle identity with E2), KL-2 (refusal and frame for the whole k, m, n fields, both partitions, both modes, every start kind), KL-3 (XK-0 and partition row-index bounds without legal extents assumed), KL-4 (the RF-2 isolation relation without the shape assumption).
- **Partition 1's SPLIT limit is R − H**, not a silently assumed H; check the implementation and the parameter domain.
- An engine-local refusal is not an ISA fault or ISA zero-work outcome. IO-K stays open.
- **Fit the revised plan into P1's allocation. If it does not fit, stop before execution and request a specific amendment.**

## 4. D-CLEAN design reconciliation (documentation only)

- CUD-1 to CUD-8 are controlling. **S-1 is selected in direction:** `stall[p]` is an operand-availability or loader hold, owned by the future C-LDR integration contract; no driver implementation or service bound is established.
- Prefer **decoupled invalidation and discard** of squashed work. Cleanup must not depend on an eventual stall release, converter readiness, another partition's conflict, or frozen work progressing through the array.
- The cleanup bound starts at the abort or fault-cleanup request, not when older rows become offerable.
- State DA-1 to DA-5 and the DO-F obligations separately. Where a timing change is unavoidable, prepare the narrowly scoped **M2-A2** for abort cleanup under an asserted local stall. No broader amendment is authorized.

## 5. Evidence discipline and stop

- Independent obligations preregistered separately; the actual harnesses reviewed before execution; previous failures and timeouts preserved; each failed attempt and its dependents stopped.
- **Not released:** simulation, synthesis, a second solver, additional elaboration; P2 to P7; D-HS and D-CLEAN implementation; the remaining E3 budget.
- Submit: the revised contracts, P1 results, E2 evidence dispositions, the cross-repository handoff, the criterion matrix, the evidence-transfer matrix and the exact ledger. Push with `[skip ci]` and stop for review. No merge, no production-default change.
