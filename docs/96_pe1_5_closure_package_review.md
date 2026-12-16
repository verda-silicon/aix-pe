# 96. PE-1.5: the owner's review of the conditional closure package; reconciled gates

> Status: RECORD of the architecture owner's instruction "PE-1.5 Conditional Closure Package Review" (kept outside the repository like the other briefs),
> and the reconciliation of its milestones with docs/95 section 9. It records decisions; it is not evidence.
> **The recorded status remains: PE-1.5 — CONDITIONAL ARCHITECTURAL CLOSURE; VERIFICATION OBLIGATIONS OPEN.** Not an overall PASS. Not an unconditional
> verification freeze. The package at `be36f63` and the tag `pe1_5-conditional-closure` are ACCEPTED and preserved; this record and what it changes are
> later commits on `main`; the tag is not moved. No formal run, workload experiment, synthesis run, contract change or RTL change is authorized, and none
> was made. PE-1.5 production defaults and contract texts are unchanged. No stage f.4.

## 1. Decisions

| # | decision |
|---|---|
| 1 OB-2, OB-3 | OB-3 stays **COMPOSITIONAL PROOF PROPOSED — MANUAL REVIEW PENDING**. The two manually derived abstract-port statements and the non-circularity argument need INDEPENDENT review. **Absence of same-cycle signal dependencies alone is NOT sufficient for a sound assume-guarantee composition: the review must also examine temporal dependencies, shared state, initialization, inductive preservation and abstraction coverage.** OB-2 is included in the review wherever its proof relies on the same abstraction. Independently established write-side results are preserved; every conclusion that depends on the unreviewed composition is explicitly qualified. Neither obligation is upgraded on the basis of the package |
| 2 AC-70 | the technical direction of the lane-specific arbitration bounds is accepted; **the amendment is NOT applied**. The reduced-size formal results are not to be represented as proof at the full candidate configuration. The eventual closure evidence may be a parameterized proof or a justified compositional proof instead of a monolithic full-size check. AC-70 stays **PARTIALLY SATISFIED**. The original failed threshold and the exact proposed amendment (docs/93) are preserved |
| 3 OB-8 | stays **NOT ESTABLISHED**. The invariant of docs/92 is a PROPOSED proof obligation, not an established property. It remains a mandatory PE-2 integration entry gate |
| 4 milestones | section 2 |
| 5 package | the errata, the candidate configuration manifest, the verification-infrastructure recommendations (docs/94) and the reproducibility pin are accepted. The tag and all historical evidence are preserved. PE-1.5 architecture exploration is not reopened |
| 6 next step | **PE-2 ARCHITECTURE PLANNING may begin as a separate activity**: system architecture specification; workload and performance requirements; analytical and roofline modelling; cycle-level modelling; memory hierarchy and interconnect requirements; cross-component correctness invariants; verification strategy and integration entry gates. **PE-2 RTL implementation is NOT authorized.** A proposed PE-2 scope, deliverables, dependencies and staged execution plan is prepared for review before any implementation (docs/98) |

## 2. Closure gates, reconciled with docs/95 section 9

The owner's deadlines are "the proposed project gates"; **they are not waivers and not upgrades of any acceptance criterion.** Where docs/95 section 9
had proposed another milestone, the owner's replaces it; docs/95 itself is unchanged apart from one marked pointer to this table.

| obligation | docs/95 section 9 (proposed by the implementer) | gate now (owner, this review) | what changed |
|---|---|---|---|
| OB-2, OB-3: independent review of the composition (docs/91, charter docs/97) | OB-3: before PE-2 is authorized; OB-2 not listed (it was recorded as accepted) | **before PE-2 integrated RTL implementation** | OB-2 added to the review; the gate is at integrated RTL implementation, so PE-2 planning is not blocked by it |
| OB-8: the accounting alignment (docs/92) | mandatory PE-2 integration entry gate (owner, docs/90) | **mandatory PE-2 integration entry gate** | unchanged |
| AC-70: the amendment text and its closure evidence | PE-2 entry gate | **before finalizing the PE-2 scheduler and arbitration contract** | later gate; and the evidence required is now explicit: a proof valid at the full configuration (parameterized or justified compositional), not the reduced-size results alone |
| AC-73: reduced-scale workload coverage | before the first PE-2 integrated validation | **during establishment of the PE-2 scalable regression framework** | tied to the framework rather than to a validation date |
| AC-76: full-scale path attribution | before any PE-2 timing or physical-design decision | **before the PE-2 physical feasibility review** | named review |
| AC-38, AC-81: CI | PE-2 entry gate | **before unconditional PE-1.5 verification closure** | no longer a PE-2 entry gate; still NO CI RESULT |
| Docker validation | with the CI result | **before the first formal PE-2 RTL regression** | own gate |
| verification-infrastructure improvements (docs/94) | "to plan for PE-2" | **before the first formal PE-2 proof campaign** | now a gate |
| AC-57, AC-75, AC-79, AC-80; C1 to C3, C5, C6, C7; the top level without a formal check | before an unconditional verification closure of PE-1.5 (proposed) | not addressed by this review: the proposal of docs/95 stands, unconfirmed | none |

## 3. What this review changed in the repository

- `spec/pe1_5/proof_obligations.yaml`, docs/82 (generated): OB-2 carries an explicit QUALIFICATION: what of it is independently established, and that its
  two-port environment step and its written steps are under the same review as OB-3. Its independently established lemmas of stage f.2 (the two-port JW
  inductions) are listed again beside the stage-f.3 ones. Nothing is upgraded.
- docs/97: the charter of the independent review, organized by the five aspects the owner names, with OB-2's dependence on the abstraction.
- docs/98: the proposed PE-2 scope, deliverables, dependencies and staged plan, for review.
- docs/95: one marked line in section 9 pointing here. docs/93 (the exact proposed amendment) and every contract document: unchanged.
