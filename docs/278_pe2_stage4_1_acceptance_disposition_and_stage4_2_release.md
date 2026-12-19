# 278. Owner's decision: PE Stage 4.1 Acceptance Disposition and Stage 4.2 Compositional Closure (record)

Recorded before any Stage 4.2 work. Repository ownership: `verda-silicon/aix-pe` only. aix-arch, aix-isa, aix-compiler, aix-rtl and aix-sim are read-only.

Starting revisions: main `1f3cb3d`; Stage 4.1 submission `8808da4`; final engine candidate E2 `b1e0f11`. Controlling contract: approved Stage 4 revision r3. Stage 4.1 evidence: docs/276, docs/277.

## 1. Acceptance disposition
- **Stage 4.1 evidence** is accepted within its demonstrated scope. **Stage 4 remains NOT FULLY ACCEPTED.**
- **Accepted as met:** M-1, M-3, M-9, M-10, M-12, subject to final evidence applicability.
- **M-8:** safety is accepted at the three demonstrated sizes; conditional progress closure stays open.
- **M-2, M-4, M-6, M-7:** the 4x4 and listed 16x16 results are accepted only within their established scope.
- **M-5 and M-11 remain mandatory open criteria.** Mandatory criteria are not downgraded to optional follow-up.
- No merge into main, no Stage 5, no Architecture B adoption.

## 2. AM-31
The repair direction is accepted.
- **Keep distinct:** product invalidation; abort acknowledgement; squashed-slot draining; outstanding-consumer retirement; reference mutation eligibility.
- **Preserve:** the original monitor discrepancy and the 9-versus-0 discriminating comparison.
- **Scope:** protection stays effective until the affected outstanding consumers are safely retired or squashed. No global-idle requirement where partition-local protection suffices. Verify the interaction with SPLIT partition independence. Do not broaden AM-31 into a lifecycle redesign.

## 3. Historical evidence and tooling errata
- **Preserve:** docs/276, docs/277, the five non-author reviews, and the corrected classification of the unreachable ghost states, including the earlier incorrect "legal back-to-back" characterization.
- **Added assertions:** for each, establish that it is a proved invariant or a justified consequence of the controlling contract, not an assumption that excludes legal behaviour.
- **E-4:** keep the timeout classification and identify the wrong saved-log association.
- **E-5:** the earlier incorrectly built control is not valid evidence. Establish the exact applicability of the corrected control to the accepted relation formulation and proof configurations; where it does not validate an earlier configuration, classify that evidence as conditional or unresolved.
- **E-6:** keep the preflight refusals and confirm that no solver execution occurred.
- Preserve the Stage 4 record-test correction and its fixed revision. Do not erase or silently replace historical evidence.

## 4. K-group adjustment
**Approved:** MA-3 +320 solver-s, SA-1 −320 solver-s; the total is unchanged.
- Before execution, confirm that the reduced SA-1 removes no evidence needed for another mandatory criterion.
- Execute the preregistered K-accounting reproof on E2 within the adjusted allocation.
- **Establish:**
  - accepted K ≤ declared K;
  - accumulated K ≤ accepted K;
  - each accepted contribution accumulated exactly once when required;
  - no stale contribution across product boundaries;
  - abort and fault cleanup preserve the accounting semantics;
  - successful finalization requires complete applicable K accounting.
- Keep declared logical slice identity distinct from locally enforceable K accounting. Do not claim that local counters prove globally unique logical operand slices.

## 5. Stage 4.2 objective
A bounded compositional-proof closure assessment: close the remaining mandatory criteria without larger monolithic models or arbitrary timeout increases.
- E2 stays the functional candidate. **No additional production RTL changes.**
- A new functional defect: preserve the counterexample and request a separate corrective release.

## 6. M-2 (ENG-R / ENG-P correspondence)
- **Building blocks:** a compositional formulation for the larger sizes from local arithmetic correspondence, the product-machine control relation, operand and reference association, accumulator update correspondence, array structural correspondence, and inductive composition.
- **Rules:** keep legal-input constraints distinct from proved invariants. Do not assume whole-array equivalence as a local premise. Do not repeat the 16x16 model with a longer timeout.
- **Deliverables:** an explicit argument for how the local results apply to 16x16 and 64x64, and the remaining concrete obligation where structural correspondence is insufficient.

## 7. M-4 (relation and K accounting)
- Re-establish the K invariants on E2, combined with the approved adjustment and the proposed larger-size relation.
- Identify which earlier-engine results remain applicable and which are superseded.
- Do not claim E2 closure from the small size of AM-31.

## 8. M-5 (accumulation overflow safety, mandatory)
**Approved exact bound (W56):**
- maximum aligned contribution magnitude 65025 × 2^24;
- maximum declared product K 32768;
- maximum bounded partial-sum magnitude 2^55 − 511 × 2^39.

**Establish every premise for E2:**
- initialization;
- per-contribution bound;
- exact applicable K accounting;
- no duplicate or stale contribution;
- product association;
- reference and scale association;
- the bound preserved at every intermediate partial sum;
- fault and abort isolation;
- structural correspondence across cells and sizes.

**Strategy:** the mathematical bound plus sound inductive invariants plus complete structural correspondence is acceptable; no monolithic 64x64, K = 32768 proof is required if the compositional obligations are discharged.

**Not allowed:** a permanent production range checker, a change to the accumulator width, or conflating W56 accumulation safety with full-width W56 converter correctness. Stage 5 converter obligations remain open.

## 9. M-6 (reference derivation and association)
- **Preserve:** lifetime and isolation at all three sizes; derivation and association at 4x4 and 16x16.
- **Deliverable:** the smallest compositional argument for 64x64, establishing correspondence among operand identity, reference index, reference snapshot, scale derivation, accepted product, accumulator contribution, and fault and cleanup state.
- **Not allowed:** universal exponent slack, production reference generation, or mandatory operand pre-scanning.

## 10. M-7 (refusal non-interference)
- Preserve the 4x4 result.
- **Formulation for larger sizes:** a transaction-aligned two-run formulation comparing a legal execution containing a refused operation against the execution without it.
- **Allowed differences:** diagnostic and timing differences; no cycle-by-cycle equality where backpressure or stuttering differs. Protected architectural state must be preserved.
- Include reachability and negative controls. Do not exclude legal refused-operation scenarios.

## 11. M-8 (conditional cleanup progress)
- Preserve safety. Distinguish safety, reachability and conditional progress.
- **Assess** whether finite outstanding-work accounting and local progress invariants establish cleanup completion under explicit environment assumptions on external responses, output acceptance, arbitration fairness and outstanding-work retirement.
- **Not allowed:** unconditional progress under arbitrary permanent backpressure; an invented cleanup latency; a cover classified as a liveness proof.
- If a material architectural progress ambiguity remains, submit the exact owner decision required.

## 12. M-11 (SPLIT partition independence, mandatory, not deferred to Stage 5)
**Formulation:** transaction-aligned two-run non-interference. The observed partition's legal sequence is fixed; legal activity in the other partition varies across product execution, reference mutation, abort, fault, cleanup, retirement and backpressure.

**Compare, at corresponding transaction boundaries,** the observed partition's protected state:
- product identity;
- declared, accepted and accumulated K;
- reference association;
- accumulator contents;
- finalized results;
- fault state;
- retirement and cleanup state.

**Rules:**
- Shared-resource timing interference is allowed; cross-partition state contamination is not.
- Verify the AM-31 interaction.
- No global idle for partition-local operations unless the contract requires it.
- No vacuous safety by permanently blocking legal progress.
- Include progression covers and explicit environment assumptions.

## 13. Proof methodology
**Document, per proof:**
- exact theorem;
- controlling clauses;
- assumptions;
- proved invariants;
- base;
- step;
- local-to-global composition;
- structural correspondence;
- reachability;
- discriminating negative controls;
- final-candidate applicability.

**Rules:**
- No circular reasoning. A strengthening assertion must itself be established or justified by the approved environment contract.
- An induction timeout is not a PASS, and a cover is not a universal proof.
- No generalization of a concrete-size result without a parameterized or structural argument.

## 14. Runner and evidence integrity
**Before the next campaign, establish runner correctness for:**
- candidate and property hashes;
- solver-log association;
- base and step classification;
- negative-control defines;
- cover classification;
- timeout classification;
- batch ordering;
- preflight refusal;
- solver-time accounting.

**Rules:** preserve complete logs; no automatic retry; if a runner defect affects a result, identify all affected evidence before continuing.

## 15. Execution authorization and ceilings
**Cumulative ceilings preserved:**

| | ceiling | used | remaining |
|---|---|---|---|
| solver-s | 10,393 | 2,413.2 | 7,979.8 |
| simulation attempts | 40 | 26 | 14 |

These are ceilings, not blanket authorization.
- **Authorized now:** the MA-3 / SA-1 adjustment and the K-accounting reproof.
- **Every other new Stage 4.2 formulation:** a revised allocation plan, approved before running.
- **Limits:** 300 s per check by default; any exception needs an explicit preregistered allocation and justification. No automatic budget transfer.
- **Not allowed:** a second solver, synthesis, remote CI, or external repository changes.

## 16. Regression and candidate integrity
- Preserve the reported 364-test committed-tree regression and its four exclusions; do not repeat it solely to collect another pass.
- Preserve E2 unless a separately authorized correction is required.
- Keep Stage 3 and the historical Stage 4 engines unchanged. No change to architecture defaults, tags or adoption status.

## 17. Submission
**Submit:**
1. the Stage 4.1 acceptance disposition;
2. the adjustment record;
3. the E2 K-accounting results;
4. the updated criterion matrix;
5. the M-2 compositional formulation;
6. the M-5 premise-closure matrix;
7. the M-6 larger-size association formulation;
8. the M-7 refusal non-interference formulation;
9. the M-8 conditional progress assessment;
10. the M-11 SPLIT non-interference formulation;
11. the runner validation and errata applicability record;
12. the revised per-job execution allocation;
13. a non-author review;
14. the remaining blockers and owner decisions.

**Process:** a dedicated `pe2/stage4.2` branch; commit and push without remote CI. Stop for review of the revised execution plan. No merge into main, no Stage 4 acceptance, no Stage 5.
