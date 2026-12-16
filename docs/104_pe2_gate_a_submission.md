# 104. PE-2 Gate A submission (end of P0 and P1)

> Status: SUBMISSION FOR REVIEW. P0 and P1 are complete as DOCUMENTS. **Stopped at Gate A.** Not started and not authorized: P2 to P5, any simulation,
> formal run, synthesis, DSE, RTL implementation, infrastructure implementation. PE-1.5 remains CONDITIONAL ARCHITECTURAL CLOSURE; VERIFICATION
> OBLIGATIONS OPEN; its production defaults, contract texts and the tag `pe1_5-conditional-closure` are unchanged; `aix-arch` was read, not modified.
> No run of any kind was made for P0 or P1: statements about the existing design are by reading of pinned sources and recorded results.

## 1. What is submitted

| deliverable (docs/99 item 11) | document |
|---|---|
| the owner's authorization, recorded | docs/99 |
| the formal PE-2 Architecture Brief: definition, scope and exclusions, requirements, interfaces, scale assessment, pinned source revisions, discrepancies | docs/100 |
| the inherited-obligation register | docs/101 |
| model specifications: the analytical model; the cycle-model abstraction proposal; the three levels and their evidence classes | docs/102 |
| the workload matrix; the validation methodology; the simulation plan and the proposed validation budget | docs/103 |

## 2. What the planning found that needs the owner's attention

| # | finding | where |
|---|---|---|
| 1 | **PE-local accumulation across K-blocks has no definition in the pinned architecture and no support in the existing engine** (a job is at most `KMAX` deep and its accumulator rows are drained at its end; the result path hands over converted rows). Reported as an architecture GAP (AD-1) with its numerical counterpart (AD-2). Four candidate contracts are listed for comparison, none selected; one of them (accumulator-domain carry) would be a change of existing engine RTL | docs/100 sections 5, 8 |
| 2 | the command interface of a streaming PE is defined nowhere (AD-3); the external-service contract exists only as the stand-in agent's proof assumptions (AD-4); the provisional roadmap places commands and K-blocking in later phases, which docs/99 supersedes (AD-5) | docs/100 section 8 |
| 3 | the existing parameterization appears to support 8, 16, 32 and 64 for the RTL (by reading and existing records); what is missing at reduced scale is WORKLOADS (every residency base is 64 x 64), not, as far as is known, RTL. 128 x 128 is outside the configuration schema. This is unconfirmed until the baseline reproduction | docs/100 section 6 |
| 4 | nothing a sequencer policy, a K-block variant or the command level predicts can be validated before PE-2 RTL exists: those results will be MODEL ONLY at Gate B | docs/102 sections 3, 5; docs/103 section 3 |
| 5 | PE-1.5's records, V2's holdout among them, are proposed as DEVELOPMENT evidence only for the new model; independent validation needs new runs | docs/103 section 3 |
| 6 | the lane-level arbitration bounds are not used by the models as proved at full size (AC-70 open); ownership safety is cited only as qualified or pending (OB-2, OB-3); end-to-end progress is not assumed (OB-8) | docs/101, docs/102 section 2 |

## 3. Decisions requested at Gate A

1. **K-block accumulation (AD-1, AD-2):** which candidates of docs/100 section 5 are admissible; whether "where required" can be met by KA-0 or KA-3;
   the numerical requirement for a multi-K-block result.
2. **Command interface (AD-3):** derive PE2-IF-CMD from the phase-4 instruction model or define it afresh; the command classes in scope.
3. **Models:** the abstraction of docs/102 section 3; the K-block variants and the sequencer policies to carry to Gate B; where model code lives.
4. **Workloads and validation:** the classes and matrix of docs/103; the three kinds of data; the thresholds of docs/103 section 4.5.
5. **Simulation budget:** 96 runs of the existing pinned RTL (16 baseline reproduction, 36 development, 32 independent holdout, 12 contingency), with
   the stop rules of docs/103 section 4; and whether reduced-scale workload and configuration files (no RTL change) may be built in P2 / P3.
6. **Unconfirmed deadlines** of AC-57, AC-75, AC-79, AC-80, C1 to C3, C5, C6, C7 and the top-level check: docs/101 section 3 repeats the proposals;
   two of them are proposed to move earlier for PE-2 (C1 to C3 before integrated RTL implementation, because the sequencer becomes the issuer of DMA-OUT
   descriptors; AC-75 with AC-76 before the physical feasibility review).
7. **Authorization of P2 and P3**, or changes to them.

## 4. State of the gates carried from PE-1.5 (unchanged by P0 and P1)

OB-2 qualified and OB-3 pending manual review: before PE-2 integrated RTL implementation. OB-8 NOT ESTABLISHED: mandatory PE-2 integration entry gate.
AC-70 PARTIALLY SATISFIED, amendment not applied: before the PE-2 scheduler and arbitration contract is final. AC-73: with the PE-2 regression
framework. AC-76: before the PE-2 physical feasibility review. AC-38, AC-81 NO CI RESULT: before unconditional PE-1.5 verification closure. Docker:
before the first formal PE-2 RTL regression. Verification infrastructure (docs/94): before the first formal PE-2 proof campaign. Full register: docs/101.
