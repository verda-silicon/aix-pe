# 53. PE-1.5: proposed acceptance matrix, AC-41 onward (PROPOSAL, for the architecture owner's approval)

> Status: **PROPOSED, NOT APPROVED.** The owner asked for numbered acceptance criteria, starting at AC-41, to be proposed for approval before PE-1.5
> implementation begins (docs/50 section 4, Q5). This document is that proposal. Until the owner has reviewed it, changed what needs changing and
> approved it, **no PE-1.5 implementation is started**. After approval the approved text governs, the owner's version replaces this one, and the
> implementer does not rewrite a criterion; a criterion that turns out to be unreachable is reported with evidence and stays as written.
>
> Numbering continues the forty criteria of the original PE-1.4 plan (AC-01 to AC-40). Stages as in docs/49 (revision 2), experiments `X..` as in
> docs/51, checks `F..` and `V..` as in docs/52. Numbers marked *(proposed value)* are thresholds the owner is asked to set.

## 1. Status rules (proposed, following the PE-1.4 plan)

- A criterion is FULLY SATISFIED, PARTIALLY SATISFIED or NOT SATISFIED, with its evidence. A partially satisfied criterion carries the seven fields
  used in docs/48 section 3.
- A formal result that is TIMEOUT, UNKNOWN or NOT ESTABLISHED never satisfies a criterion that asks for a proof. A criterion of stage a may be
  satisfied by an explicit CHARACTERISATION only where its text says so, and is then reported as "characterised", not as "proved".
- A negative result (a mechanism shows no benefit) satisfies a criterion that asks for an evaluation, if the evidence is complete.
- A scope amendment is approved by the owner, recorded apart, and never counted as implemented.
- The phase status (PASS, CONDITIONAL PASS, FAIL) is assigned by the owner. A correctness defect that lets an access violate the ownership or the
  port contract without being refused is a FAIL whatever else is satisfied.

## 2. The criteria

### General and preservation

| # | criterion | evidence expected |
|---|---|---|
| AC-41 | All historical baselines and records (PE-0 to PE-1.3, the initial PE-1.4 results, the PE-1.4 closure) are reproduced unchanged on the final PE-1.5 files where their configurations are unchanged; none is rewritten | final pass (VF5); `git` state of the historical result directories |
| AC-42 | The matrix engine is unmodified, and nothing of PE-2, of persistent-K arithmetic, of a complete command processor, of a real vector unit or of a NoC is implemented | file hashes of the engine against `pe1_4-closure`; review of the added files |
| AC-43 | The reference channel organisation (`L1ORG = 0`) is the sole default; no PE-1.5 result depends on an alternative organisation unless it is a labelled comparison point | configurations of every run in the manifests |
| AC-44 | Every new mechanism is selected by a parameter with a schema entry, validation and a default that reproduces the behaviour at `pe1_4-closure`; no size is hard-coded and no product, die or topology is assumed | schema, generator checks, VD3, lint of the extreme parameter values |
| AC-45 | The open criteria of PE-1.4 (AC-23, AC-25, AC-27, AC-34, AC-38) are reported with their exact state at the end of PE-1.5; none is counted as satisfied without the evidence its own text asks for | carry-over table (docs/52 section 9) in the final report |

### Stage a: formal carry-over

| # | criterion | evidence expected |
|---|---|---|
| AC-46 | The DMA-OUT engine, the transaction guard, the L1 write channel and the destination completion are verified as a composed path: data integrity of a symbolic watched word from the L0 read to the committed destination word, acknowledgment only after the last commit, completion only after all acknowledgments | FA1 to FA5 |
| AC-47 | The assumptions and guarantees at every module boundary of that composition are compatible: every assumption used is a proved guarantee of the other side, checked mechanically, with no circular argument | FA6 and the pairing table |
| AC-48 | The round-trip property with single-port banks and read latency 2 is established for the checked delivery itself (which first occurs at cycle 14) by a method that reaches it, or is explicitly characterised as NOT ESTABLISHED with what is proved and the residual risk. The depth-13 result is not presented as proof of the delivery | FA7, FA8 (FA9 as a cross-check) |
| AC-49 | An address-map injectivity lemma is proved for every bank count and bank-word size of the working configurations, and the parameter values it covers are listed | FA10 |
| AC-50 | Formal covers are reached for simultaneous DMA-IN and DMA-OUT, for an aging-based arbitration decision and for exhaustion of the L1 read reservation window | FA11 to FA13 |
| AC-51 | In every report inductive, bounded, covered, TIMEOUT and NOT ESTABLISHED results are distinct; every abstraction and reduced configuration has its soundness argument or its restriction stated; budgets were fixed before the runs; no global deadlock-freedom claim is made | docs/52 section 1 applied; the formal tables of the stage report |

### Stage b: dynamic memory scheduling model

| # | criterion | evidence expected |
|---|---|---|
| AC-52 | A scheduler model of the existing L0 / L1 hierarchy exists and covers refill-ahead depth, eager, lazy and batched drain, load / compute / store overlap, queue and credit feedback, and external bandwidth, latency and availability patterns | XB2 to XB6 |
| AC-53 | The model is calibrated against the existing RTL and validated on an independent held-out set that was defined, hashed and committed before any policy was compared; the held-out error is reported with its largest deviations. *(proposed value: mean absolute error at most 5 %; every run above 15 % explained)* | VB1, VB2, VB4; commit order of the manifest |
| AC-54 | Every cycle the matrix waits in the target workloads is attributed to a named dependency class. *(proposed value: unattributed wait at most 1 %)* | VB3, XB4 |
| AC-55 | The policies are ranked on the held-out set or shown to be indistinguishable, with the model error beside the ranking; no policy is selected on the model alone | XB7, VB5 |

### Stage c: capacity-aware residency

| # | criterion | evidence expected |
|---|---|---|
| AC-56 | A new planner exists beside the imported historical planner; the imported planner's files are byte-identical and its historical results are unchanged | VC1 |
| AC-57 | The new planner supports eviction, re-fetch, repeated operand use and capacity-aware placement; every plan it produces passes an independent legality checker | VC2, VC3 |
| AC-58 | L1 capacities of 512 KiB, 1 MiB and 2 MiB are compared under the new planner on workloads whose working set exceeds the L0 and, separately, the L1, with plans executed on the RTL for the reported subset | XC2 to XC4, VC4 |
| AC-59 | Live working set, address footprint, cumulative transferred bytes and actual residency are reported as four separate quantities for every run | VC5 |

### Stage d: memory-region ownership RTL

| # | criterion | evidence expected |
|---|---|---|
| AC-60 | A versioned ownership contract with numbered clauses is documented and approved by the owner before the RTL: acquisition, release, read and write permissions, dependency tokens, descriptor completion, reset recovery, region reuse. It keeps physical memory visibility and permission to access a region distinct and does not claim that memory is invisible before completion | the contract document and its machine-readable form; the approval; FD7 |
| AC-61 | The contract is implemented in parameterized RTL and tested against a reference checker written from the contract, in two harnesses on the shared RTL | VD1, VD2 |
| AC-62 | A dependent consumer cannot access an incomplete destination: the access is refused at acceptance with no memory side effect, enforced in hardware and formally checked | FD2, FD3 |
| AC-63 | Ownership safety is proved: at most one writer per region; no access accepted after release; a reused region or token cannot alias its earlier use | FD1, FD4, FD5 (inductive) |
| AC-64 | Reset recovery follows the contract for a reset of the PE, of the L1 and of a single port with regions held: committed words stay, no stale token is honoured, the surviving side continues | FD6 with covers; XD2 |
| AC-65 | Every seeded-bug class of the ownership mechanism (use after release, release before completion, double ownership, stale token after reset, permission escalation, token reuse alias, completion for the wrong descriptor) is detected in simulation and formally | XD5 |
| AC-66 | The cost of the mechanism is reported: added cycles on the target and held-out workloads, logic, control state and depth | XD4 |

### Stage e: dynamic priority and credit allocation

| # | criterion | evidence expected |
|---|---|---|
| AC-67 | Dependency-aware urgency is evaluated against static levels, including hints that are wrong on purpose; wrong hints do not break any safety property | XE1, FE5 |
| AC-68 | For every arbitration policy evaluated the waiting bound is proved under stated assumptions, or the starvation counterexample is reported | FE1 to FE3 |
| AC-69 | A shared-credit mechanism is evaluated against fixed limits, and its conservation invariant (no credit counted twice, none lost over a flush or a reset of one side) is proved inductively | XE3, FE4 |
| AC-70 | Fairness of external traffic is measured under a hinted PE port and under a saturating external port, and compared with the proved bounds | XE4, VE1 |
| AC-71 | The system-side agent is parameterized, uses an explicit request / response protocol with flow control, does not know the plan, and is labelled a stand-in; no NoC, routing fabric or command processor is implemented | XE5, FE6 |
| AC-72 | The cross-module resource dependencies, including ownership and the system port, are documented with the rule that breaks each cycle or the statement that it is unbroken; no global deadlock-freedom claim is made | XE6, VE2 |

### Stage f: integrated verification and architecture design-space exploration

| # | criterion | evidence expected |
|---|---|---|
| AC-73 | The shortlisted mechanisms are validated together at reduced scale and at the 64 x 64 validation target, with independent content checks of L0 and L1 on every run | XF1, XF2, VF3 |
| AC-74 | Read latency 4 is supported in `l1_bank.v` and the response pipeline and verified by the unit grid, the protocol scenarios and the formal set at that latency; latency 1 and 2 are cycle-identical to their records | XF3, FF1 to FF4, VF1 |
| AC-75 | Registered descriptor validation and registered memory-interface boundaries are investigated, with their overhead in cycles and credits quantified | XF4, VF2 |
| AC-76 | Generic logic cost and structural timing risks are reported with a module-level path attribution that scales to the L1 at 64-byte words and to the integrated subsystem, including start and end flip-flops and fan-out | XF5, VF6 |
| AC-77 | No technology-specific frequency, area, power or SRAM feasibility is claimed; technology-dependent work is listed as blocked with the input it needs, and no technology-independent experiment was held up by it | the final report; docs/49 section 5 |
| AC-78 | The final report covers performance, correctness, memory capacity, traffic, queue occupancy, fairness, logic cost and structural timing risk; it retains the negative results and the Pareto alternatives, labels proxies as proxies, gives the recommendations in the three separate forms, and freezes nothing | XF7 |
| AC-79 | All seeded-bug categories are detected on the final files: the eighteen of PE-1.4 and the classes added by stages a, d and e | VF4 |
| AC-80 | Every experiment has a manifest committed before its runs; raw results, tool versions, configuration and workload hashes and reproduction commands are committed; a final pass reproduces every record on the final files with identical sources | manifests' commit order; VF5 |
| AC-81 | A CI result exists for the final PE-1.5 commit, with every required job passing. A refusal for account billing is recorded as NO CI RESULT, neither a pass nor a failure, and the criterion is then not satisfied | the CI run record |
| AC-82 | The final engineering report identifies every unresolved correctness, performance, timing, macro-feasibility and integration risk, and states what PE-1.5 assumed about components that do not exist (docs/49 section 6) | the final report |

## 3. Traceability to the owner's review of 2026-12-15

| section of the review | criteria |
|---|---|
| 1 acceptance decision; preservation of baselines | AC-41, AC-45 |
| 2 answers Q1 to Q5 | Q1: the stage structure of this matrix; Q2: AC-43; Q3: AC-71; Q4: AC-56; Q5: this document |
| 3 formal verification carry-over | AC-46 to AC-51 |
| 4 configuration decisions; nothing frozen | AC-43, AC-44, AC-78 |
| 5 PE-1.5a | AC-46 to AC-51 |
| 5 PE-1.5b | AC-52 to AC-55 |
| 5 PE-1.5c | AC-56 to AC-59 |
| 5 PE-1.5d | AC-60 to AC-66 |
| 5 PE-1.5e | AC-67 to AC-72 |
| 5 PE-1.5f | AC-73 to AC-79 |
| 6 timing and macro feasibility | AC-75, AC-76, AC-77 |
| 7 scope boundaries | AC-42 |
| 8 CI and reproducibility | AC-80, AC-81; AC-38 of PE-1.4 stays its own open criterion (AC-45) |

## 4. Questions for the owner with this proposal

1. **Thresholds.** The values marked *(proposed value)* in AC-53 and AC-54, and the caps and formal budgets of docs/51.
2. **AC-48.** Whether an explicit characterisation is an acceptable end for the round-trip property (as the review's "close or explicitly characterize"
   suggests), and whether it then counts as fully or as partially satisfied.
3. **The 32-byte bank word of AC-27.** The review assigns read latency 4 to PE-1.5f but not the 32-byte bank word. Options: add it to AC-74 and XF3,
   cover it by a scope amendment, or leave it open.
4. **`L1ORG = 1`.** Whether it should appear as a labelled comparison point in stage f (to inform the separate decision on it) or not at all.
5. **AC-81.** Whether a CI result is required for a PASS of PE-1.5 while billing is unresolved, as it was for PE-1.4.
6. **The ownership contract (AC-60).** It is proposed that the contract is a separate review step inside the phase: stage d's RTL does not start before
   the owner has approved the contract text.
7. **Stops.** It is proposed that the phase stops for review after stage a (the formal carry-over changes the state of AC-23 and AC-25), after the
   ownership contract, and after stage f. The earlier practice was one stop per phase.
