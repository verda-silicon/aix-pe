# 299. PE-2 Stage 4.6: evidence campaign (owner's decision on the Stage 4.5 submission)

> Status: **DECISION RECORD** of the owner's decision on the Stage 4.5 submission (docs/298, branch `pe2/stage4.5` at `7cd5f0fe`), recorded as directed.
> - Work continues exclusively in `aix-pe`, on branch `pe2/stage4.6` from `7cd5f0fe`.
> - E2 (`b1e0f11`, `pe2/stage4/rtl/mx_stream_p.v`, sha256 `aced694c…`) stays unchanged during the evidence campaign.
> - **Stage 4 is not fully accepted. Stage 5 is not authorized.**
> - The preregistration is docs/300. The M-5 64x64 plan is docs/301. The E3 corrective-release proposal is docs/302. The submission is docs/303.

## 1. S45-1: the scoped evidence is accepted

| accepted | scope |
|---|---|
| ILK-0 | 4x4, 16x16, 64x64; tied write ports |
| I-1 | 4x4, 16x16, 64x64; tied write ports; ILK-0 assumed |
| M-5 I-r | 4x4, 16x16, 64x64 |
| M-5 I-l | 4x4, 16x16 |
| LC-W base and step | 4x4; live legal-index writes (L-1a) |

- All incomplete negative-control and coverage results are preserved. **The LC-W cover remains TIMEOUT.**
- **M-5, M-8, M-11 and D-3 are not closed.**

## 2. S45-2: the diagnoses are accepted and RF-1 is released

- **DT-1** is accepted as an induction gap that the established ILK-0 lemma excludes.
- **DT-2 and DT-3** are accepted as diagnoses of unobservable invalid-token data under the recorded assumptions. Their reachability argument remains **conditional on NA-K and on the proposed XK-0 lemma**.
- **RF-1 is authorized at 4x4**, with ILK-0 as an independently established premise. M8-L and M8-A follow, each only after its prerequisites pass.
- **MA-7 releases 200 s**, with the original docs/291 limits: M8-T 72 s, M8-L 94 s, M8-A 34 s. Every model and check takes a new, preregistered name.

## 3. S45-3 and S45-4: XK-0, LC-W and RF-2

**LC-W.** The 165 s plan of docs/298 section 3 is approved, including:
- the separate 4x4 cover reformulations;
- the 16x16 and 64x64 base and step checks.

**XK-0.** Authorized as an independent reachability lemma, under NA-K and legal live-write indices, with no lifecycle lemma assumed.
- Ceiling 240 s from the unreleased reserve, split across the sizes: 4x4 50 s, 16x16 70 s, 64x64 120 s.
- The base, induction, cover and discriminating-control limits are preregistered within each size's allocation.

**Drain prerequisite.** A separate 80 s allocation establishes the applicable live-write drain prerequisite (`s42_dr`) at 4x4, **including its correspondence under the equal-grant cut**.

**RF-2.**
- RF-2 may open only when the applicable LC-W, drain and XK-0 prerequisites are established.
- 88 s are released for the two 4x4 output-component checks and their controls. They take new names and the original limits of 24 s (check) and 20 s (control) per partition.
- The unrelated `mem` and `buf` components that timed out are **not** rerun under RF-2.
- The full operand-bundle comparison is kept. **Invalid tokens are not masked merely to obtain a pass.**
- All results retain the equal-grant and B0 scope limitations. **Isolation is not closure of progress.**

## 4. S45-5 and S45-6: remaining compositional work

**S45-5: M-5 I-l at 64x64.**
- The registered-row / single-selection reformulation direction is approved.
- Prepare its exact structural and temporal correspondence, including any extra-cycle effect and reset behaviour.
- Submit its new plan before execution. **No larger-limit rerun is authorized.**

**S45-6: I-2.**
- A new I-2 control formulation is authorized: at most 20 s, at 4x4.
- If it discriminates correctly, the two previously unlaunched steps are released at 16x16 (15 s) and 64x64 (30 s), their original limits.
- Total 65 s, from the remaining R45-I allocation.

## 5. S45-8: legal K and partition isolation

- **NA-K and IO-K are kept as named assumptions for E2 evidence.**
- An upstream guarantee alone is not sufficient for the final engine. **A local, overflow-safe `1 <= k <= KMAX` check is required for every start**, including a standalone SINGLE without references.
- It is designed as a separate corrective delta:
  - refusal and fault handling are reconciled with the contract;
  - unchanged behaviour is established on every legal input.
- E2 is not modified, and IO-K closure is not claimed.

## 6. S45-7: HS-A and architecture

**Architecture pin.**
- aix-arch `docs/157` is re-pinned at `ce05a3e0`, including BRA-1 to BRA-16 and MTX-1 to MTX-5.

**Preferred design confirmed.**
- HS-A with skid bypass and N = 1 remains the preferred design.
- Row ownership is retained through external acceptance.

**Timing and M-2.**
- Cycle identity applies in FULL, and in SPLIT without contention.
- An explicit M-2 amendment is prepared. It is limited to SPLIT arbitration-related timing under contention, and preserves bit-exact numerical and transaction equivalence.
- CL-1 and CL-2 go to the architecture for final reconciliation.

**Progress.**
- Partition-local stalls must not be treated as global stalls in order to waive the other partition's progress.
- Offerable-row service is kept separate from pre-finality progress and from abort-cleanup progress.

**E3.**
- The E3 corrective release and its evidence-transfer plan are prepared, including the local K legality delta.
- **No implementation of HS-A or of the K check is authorized yet.**

## 7. Execution control

**Ceilings.** Active solver ceilings total 838 s, without transfer:

| allocation | ceiling (s) | source |
|---|---|---|
| RF-1 | 200 | MA-7 |
| LC-W | 165 | unreleased reserve |
| XK-0 | 240 | unreleased reserve |
| drain | 80 | unreleased reserve |
| RF-2 | 88 | unreleased reserve |
| I-2 | 65 | R45-I |

**Held.** VR-1 remains held until M8-L is established at each relevant size.

**Not authorized:**
- retry or larger-limit rerun;
- simulation, synthesis or a second solver;
- RTL change;
- main merge or remote CI.

**Procedure.**
- Every allocation is preregistered, and the actual models get a non-author review before execution.
- All historical records are preserved.
- Submit the updated criterion matrix, dependency graph, diagnostics and the exact E3 release proposal.
- Push with `[skip ci]` and stop.

## 8. Allocation names (recorded at preregistration)

| allocation | ceiling (s) | source |
|---|---|---|
| MA-7 | 200 | its balance of 594.5 s; 394.5 s remain after this release, from which VR-1's held 120 s will later come |
| R46-L | 165 | unreleased reserve |
| R46-D | 80 | unreleased reserve |
| R46-X4 / R46-X16 / R46-X64 | 50 / 70 / 120 | unreleased reserve |
| R46-O | 88 | unreleased reserve |
| R45-I | 65 | its Stage 4.5 balance of 238.4 s; the other 173.4 s stay unusable |
| **total** | **838** | |

- **Unreleased reserve:** 2,558.2 s before this decision; 573 s released; **1,985.2 s after**.
- **Cumulative ceiling (10,393 s):** 4,301.3 s used before Stage 4.6.
