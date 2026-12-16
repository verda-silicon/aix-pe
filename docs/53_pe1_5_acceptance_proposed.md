# 53. PE-1.5: acceptance matrix, AC-41 to AC-82 (APPROVED by the architecture owner on 2026-12-15, with amendments)

> Status: **APPROVED.** Proposed at `87df7ba` (that version stays in the history; the file keeps its name so that references hold) and approved by
> the architecture owner on 2026-12-15 with the amendments recorded in docs/54. The 42 identifiers AC-41 to AC-82 are kept; amendments are marked
> *(owner, docs/54)*, and the modelling requirements are subclauses of AC-52, AC-53 and AC-55. **An approved criterion is not reinterpreted or
> weakened after execution begins**; a criterion that turns out to be unreachable is reported with evidence and stays as written.
> Stages a, b and c (AC-46 to AC-59) are executed and decided (section 7; docs/56, docs/63). The contract of AC-60 is approved (docs/65).
> **Authorized: the stage-d RTL (AC-61 to AC-66), subject to the Option B preflight (docs/66). Not authorized: stages e and f, PE-2.** Approval of the matrix is not authorization to pass a review stop (section 5).
>
> Numbering continues the forty criteria of the original PE-1.4 plan (AC-01 to AC-40). Stages as in docs/49 (revision 3), experiments `X..` as in
> docs/51, checks `F..` and `V..` as in docs/52.

## 1. Status rules

- A criterion is FULLY SATISFIED, PARTIALLY SATISFIED or NOT SATISFIED, with its evidence. A partially satisfied criterion carries the seven fields
  used in docs/48 section 3.
- A formal result that is TIMEOUT, UNKNOWN or NOT ESTABLISHED never satisfies a criterion that asks for a proof. A criterion of stage a may be
  satisfied by an explicit CHARACTERISATION only where its text says so, and is then reported as "characterised", not as "proved".
- A negative result (a mechanism shows no benefit) satisfies a criterion that asks for an evaluation, if the evidence is complete.
- A scope amendment is approved by the owner, recorded apart, and never counted as implemented.
- The phase status (PASS, CONDITIONAL PASS, FAIL) is assigned by the owner. A correctness defect that lets an access violate the ownership or the
  port contract without being refused is a FAIL whatever else is satisfied.
- *(owner, docs/54)* Missing CI evidence blocks PASS but does not by itself prohibit CONDITIONAL PASS. CONDITIONAL PASS requires successful mandatory
  local verification, no known unresolved mandatory correctness defect, and the owner's explicit acceptance of the remaining risks. A successful CI
  run closes only the corresponding CI obligation; it closes no other criterion and upgrades no phase status.
- *(owner, docs/54)* A timeout is an unresolved proof obligation: not evidence of correctness and not a functional defect.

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
| AC-46 | The DMA-OUT engine, the transaction guard, the L1 write channel and the destination completion are verified as a composed path: data integrity of a symbolic watched word from the L0 read to the committed destination word, acknowledgment only after the last commit, completion only after all acknowledgments. *(owner, docs/54 section 3.1)* The path is L0 read capture, engine, transaction guard, link controller, L1 port guard, L1 write channel, bank commit, acknowledgment, descriptor completion; source release and destination completion stay distinct; established as applicable: transaction conservation, correct address, data and byte mask, no lost, duplicated or misassociated transaction, no premature acknowledgment or completion, reset and flush isolation, correct source-release semantics | FA1 to FA5 |
| AC-47 | The assumptions and guarantees at every module boundary of that composition are compatible: every assumption used is a proved guarantee of the other side, checked mechanically, with no circular argument. *(owner, docs/54 section 3.2)* For every assumption: the exact discharging guarantee; parameter, interface, temporal, reset-domain, identity and lifetime compatibility; environmental assumptions apart; a sound proof order or temporal induction argument (a register in a dependency cycle is not sufficient by itself). The assumptions are asserted at the boundaries of the composed harness. A bounded guarantee makes the composed result bounded. The pairing script is traceability, not proof | FA6, the pairing table and the written compatibility argument |
| AC-48 | The round-trip property with single-port banks and read latency 2 is established for the checked delivery itself (which first occurs at cycle 14) by a method that reaches it, or is explicitly characterised as NOT ESTABLISHED with what is proved and the residual risk. The depth-13 result is not presented as proof of the delivery. *(owner, docs/54)* Status rule: a complete and sound proof of the checked delivery property, by a method that satisfies docs/54 section 3.3, is FULLY SATISFIED; an explicit characterisation without a complete proof is an acceptable end of stage a but is PARTIALLY SATISFIED; evidence that does not establish even the stated partial obligations is NOT SATISFIED | FA7, FA8 (FA9 as a cross-check) |
| AC-49 | An address-map injectivity lemma is proved for every bank count and bank-word size of the working configurations, and the parameter values it covers are listed. *(owner, docs/54 section 3.4)* Injectivity and in-range decoding of the interleaved map as implemented in the RTL; the address domain (byte- or word-addressed) is stated; nothing is claimed for deferred or unimplemented maps and word sizes | FA10 |
| AC-50 | Formal covers are reached for simultaneous DMA-IN and DMA-OUT, for an aging-based arbitration decision and for exhaustion of the L1 read reservation window. *(owner, docs/54 section 3.5)* The exhaustion is covered together with its subsequent release; the corresponding safety checks are shown not to be vacuous; the seeded-bug checks of the new obligations are run | FA11 to FA13 |
| AC-51 | *(owner, docs/54)* Budgets: 3,600 s per solver check and 24 h total wall-clock execution for stage a; aggregate solver time, concurrency, memory limits, timeouts and tool versions recorded separately; no silent increase and no repeated restart of a timed-out check. EXPECTED COUNTEREXAMPLE and UNKNOWN are reported as classes of their own. In every report inductive, bounded, covered, TIMEOUT and NOT ESTABLISHED results are distinct; every abstraction and reduced configuration has its soundness argument or its restriction stated; budgets were fixed before the runs; no global deadlock-freedom claim is made | docs/52 section 1 applied; the formal tables of the stage report |

### Stage b: dynamic memory scheduling model

| # | criterion | evidence expected |
|---|---|---|
| AC-52 | A scheduler model of the existing L0 / L1 hierarchy exists and covers refill-ahead depth, eager, lazy and batched drain, load / compute / store overlap, queue and credit feedback, and external bandwidth, latency and availability patterns | XB2 to XB6 |
| AC-52a *(owner, docs/54 6.1)* | A parameterized PE-level hierarchical Roofline and traffic model extends the existing analytical bounds: useful operations and compute peak; arithmetic intensity at each memory boundary; L0, L1 and external-interface bandwidth; independent read and write bandwidth constraints; operand reuse and residency; activation, weight and result traffic; capacity and refill limits; small-M mapping and utilization limits; explicit lower and upper execution-cycle bounds. Theoretical peak, achievable mapping bounds and measured performance are distinguished; cycles and bytes per cycle are the primary quantities; a frequency projection states its assumptions and is not verified timing. No chip-level, NoC, HBM-controller or multi-die simulator | XB0, VB4 |
| AC-52b *(owner, docs/54 6.2)* | The scheduler model is a new model beside `model/cycle/l1cyc.py` and `model/cycle/trace.py`, which stay unchanged with their historical results. It generates its scheduling decisions from workload dependency graphs, resource availability, L0 and L1 residency, queue occupancy, credits and outstanding requests, external-interface service and the refill, drain, eviction and re-fetch policies; it does not take the decisions being evaluated from reference RTL traces. The abstracted and the independently simulated matrix and L0 behaviours are stated | XB1, VB6 |
| AC-52c *(owner, docs/54 6.3)* | The analytical, cycle and RTL models consume consistent definitions of hardware configuration, workload dependencies, addressing and capacity, link widths and latency, resource limits, performance counters and traffic units, from the existing schema and workload format wherever possible, without duplicate manually maintained hardware constants. A comparison report links analytical bounds, cycle predictions and RTL measurements for the same experiment configuration; functional-reference and formal evidence stay separately identified | XB8, VB7 |
| AC-53 | The model is calibrated against the existing RTL and validated on an independent held-out set that was defined, hashed and committed before any policy was compared; the held-out error is reported with its largest deviations. *(owner, docs/54)* **Mandatory: held-out mean absolute relative error at most 5 %.** Engineering target at most 3 % (not a mandatory threshold) | VB1, VB2, VB4; commit order of the manifest |
| AC-53a *(owner, docs/54)* | The error report gives mean, median, P95, maximum and signed error; explains every workload above 10 % absolute relative error; identifies configurations or workload regions above 15 % as unsuitable for model-only architectural ranking; and reports errors separately by workload family, configuration, scale and traffic pattern | VB2 |
| AC-53b *(owner, docs/54 6.4)* | All held-out data of the PE-1.4 closure are development data. A development-validation set and a final blind-test set are separate; their manifests are defined, hashed and committed before policy comparisons; model parameters and candidate policies are frozen before the final blind evaluation; nothing is refitted against final blind results; a blind set that has guided changes is recorded as no longer blind and replaced by a new independent set before final held-out accuracy is claimed | VB8; commit order of the manifests |
| AC-54 | Every cycle the matrix waits in the target workloads is attributed to a named dependency class. *(owner, docs/54)* **Unattributed matrix wait at most 1 % of the total matrix wait cycles of each target workload.** The primary attribution classes are mutually exclusive; secondary causes are reported separately; nothing is counted twice; workloads with zero wait cycles are handled explicitly | VB3, XB4 |
| AC-55 | The policies are ranked on the held-out set or shown to be indistinguishable, with the model error beside the ranking; no policy is selected on the model alone | XB7, VB5 |
| AC-55a *(owner, docs/54)* | Policy rankings and relative performance differences of the model are compared against RTL. No policy is selected solely from a model prediction when the predicted advantage is comparable to the model's uncertainty | VB5 |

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
| AC-60 | A versioned ownership contract with numbered clauses is documented and approved by the owner before the RTL: acquisition, release, read and write permissions, dependency tokens, descriptor completion, reset recovery, region reuse. It keeps physical memory visibility and permission to access a region distinct and does not claim that memory is invisible before completion. *(owner, docs/54 section 5)* The contract, in human-readable and machine-readable forms, defines: region identity and address-range overlap (distinct region identifiers are not assumed to imply non-overlapping ranges); read and write ownership compatibility; exclusive writer rules and reader permissions; acquisition and release; outstanding transactions during release; descriptor completion and dependency-token association; token lifetime, generation, reuse and wraparound; reset domains, flush and recovery; visibility versus permission; refusal, retry and backpressure; cross-module resource dependencies and progress assumptions. Its review is a mandatory gate (Stop 2) | the contract document and its machine-readable form; the approval; FD7 |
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
| AC-74 | Read latency 4 is supported in `l1_bank.v` and the response pipeline and verified by the unit grid, the protocol scenarios and the formal set at that latency; latency 1 and 2 are cycle-identical to their records. *(owner, docs/54)* Mandatory; the 32-byte bank word is not part of it (SA-5, section 4) | XF3, FF1 to FF4, VF1 |
| AC-75 | Registered descriptor validation and registered memory-interface boundaries are investigated, with their overhead in cycles and credits quantified | XF4, VF2 |
| AC-76 | Generic logic cost and structural timing risks are reported with a module-level path attribution that scales to the L1 at 64-byte words and to the integrated subsystem, including start and end flip-flops and fan-out | XF5, VF6 |
| AC-77 | No technology-specific frequency, area, power or SRAM feasibility is claimed; technology-dependent work is listed as blocked with the input it needs, and no technology-independent experiment was held up by it | the final report; docs/49 section 5 |
| AC-78 | *(owner, docs/54)* `L1ORG = 1` is included as a labelled comparison candidate against `L1ORG = 0` under matched hardware-resource budgets, workloads, bandwidth, capacity and operating conditions, with performance, storage, generic logic cost, structural timing and verification evidence; it is not adopted as the default, and `L1ORG = 2` and `3` remain unadopted. The final report covers performance, correctness, memory capacity, traffic, queue occupancy, fairness, logic cost and structural timing risk; it retains the negative results and the Pareto alternatives, labels proxies as proxies, gives the recommendations in the three separate forms, and freezes nothing | XF7 |
| AC-79 | All seeded-bug categories are detected on the final files: the eighteen of PE-1.4 and the classes added by stages a, d and e | VF4 |
| AC-80 | Every experiment has a manifest committed before its runs; raw results, tool versions, configuration and workload hashes and reproduction commands are committed; a final pass reproduces every record on the final files with identical sources | manifests' commit order; VF5 |
| AC-81 | A CI result exists for the final PE-1.5 commit, with every required job passing. A refusal for account billing is recorded as NO CI RESULT, neither a pass nor a failure, and the criterion is then not satisfied. *(owner, docs/54)* AC-81 and AC-38 of PE-1.4 are separate criteria; a successful run closes only its own CI obligation | the CI run record |
| AC-82 | The final engineering report identifies every unresolved correctness, performance, timing, macro-feasibility and integration risk, and states what PE-1.5 assumed about components that do not exist (docs/49 section 6) | the final report |

## 3. Traceability to the owner's review of 2026-12-15

| section of the review | criteria |
|---|---|
| 1 acceptance decision; preservation of baselines | AC-41, AC-45 |
| 2 answers Q1 to Q5 | Q1: the stage structure of this matrix; Q2: AC-43; Q3: AC-71; Q4: AC-56; Q5: this document |
| 3 formal verification carry-over | AC-46 to AC-51 |
| 4 configuration decisions; nothing frozen | AC-43, AC-44, AC-78 |
| 5 PE-1.5a | AC-46 to AC-51 |
| 5 PE-1.5b | AC-52 to AC-55 (with the subclauses AC-52a to c, AC-53a, b, AC-55a) |
| 5 PE-1.5c | AC-56 to AC-59 |
| 5 PE-1.5d | AC-60 to AC-66 |
| 5 PE-1.5e | AC-67 to AC-72 |
| 5 PE-1.5f | AC-73 to AC-79 |
| 6 timing and macro feasibility | AC-75, AC-76, AC-77 |
| 7 scope boundaries | AC-42 |
| 8 CI and reproducibility | AC-80, AC-81; AC-38 of PE-1.4 stays its own open criterion (AC-45) |

## 4. Scope amendments (reported apart; NOT counted as implemented)

| amendment | what is deferred | state | effect |
|---|---|---|---|
| SA-5 *(owner, 2026-12-15, docs/54 section 4)* | implementation and verification of 32-byte L1 bank words, beyond PE-1.5 | NOT IMPLEMENTED, deferred by the owner. A scope and prioritization decision: the current evidence does not justify the additional implementation, assembly, routing and verification cost within this phase. It is not a conclusion that 32-byte bank words have no architectural value; the option is preserved for future small-M, vector-memory and SRAM-macro investigations | AC-27 of PE-1.4 is NOT fully satisfied because SA-5 is approved. Read latency 4 remains mandatory in stage f (AC-74) |

SA-1 to SA-4 of PE-1.4 are unchanged (docs/38 section 9, docs/48 section 4).

## 5. Mandatory review stops *(owner, docs/54)*

| stop | when | what happens |
|---|---|---|
| Stop 1 | after PE-1.5a (formal carry-over) | evidence committed and pushed; unresolved issues reported; wait for explicit authorization |
| Stop 2 | after PE-1.5b and PE-1.5c are complete and the proposed ownership contract of PE-1.5d is ready for approval; before any stage d RTL | the same; the contract review is a mandatory gate |
| Stop 3 | after PE-1.5f final integration and acceptance reporting | the same; the phase status is the owner's decision |

An earlier stop is made if a correctness defect, a contract conflict or a material scope change is discovered. If a proof reveals an RTL defect or a
contract inconsistency, a minimal counterexample is produced, the affected contract and criteria are identified, and the work stops before the
reference implementation is changed.

## 6. The owner's answers to the questions of the proposal

The seven questions of the proposed version (thresholds; AC-48; the 32-byte bank word; `L1ORG = 1`; AC-81; the ownership contract review; the
stops) are answered in docs/54 section 2 and are incorporated above: Q1 in AC-51, AC-53, AC-53a and AC-54; Q2 in AC-48; Q3 as SA-5; Q4 in AC-78;
Q5 in section 1 and AC-81; Q6 in AC-60; Q7 in section 5.

## 7. Status of the criteria

| criteria | state |
|---|---|
| AC-46 | **PARTIALLY SATISFIED** (owner, docs/56). Evidence: docs/55. Open: inductive stream and completion order (carried to stage f, FF5, FF7) |
| AC-47 | **PARTIALLY SATISFIED** (owner, docs/56). Open: assumption A3 only bounded (FF6); environmental assumption E1 until finding F-1 is implemented and verified (FF8) |
| AC-48 | **FULLY SATISFIED within the explicitly checked configuration and the approved proof scope** (owner, docs/56). Not generalized to product-scale configurations, arbitrary byte masks, arbitrary port counts or unproved parameter combinations (FF4, FF9, FF10 carry those). The unreduced depth-16 check stays NOT ESTABLISHED |
| AC-49, AC-50, AC-51 | **FULLY SATISFIED** (owner, docs/56) |
| AC-52 (with AC-52a, b, c) | **SATISFIED** (owner, docs/63). Open obligation of AC-52c: the shared interface validated by a synthesis experiment in stage f |
| AC-53 (with AC-53a, b) | **SATISFIED** (owner, docs/63). AC-53a: the final blind set covers 64 x 64 only; no blind validation is claimed for other array scales. The result holds within the tested workload and configuration domain; it is not a universal error bound (maximum blind error 32.7 %; limits in docs/58 section 5) |
| AC-54 | **SATISFIED within the model-attribution scope** (owner, docs/63) |
| AC-55 (with AC-55a) | **SATISFIED** (owner, docs/63): a negative policy result is a valid outcome |
| AC-56, AC-58, AC-59 | **SATISFIED** (owner, docs/63) |
| AC-57 | **PARTIALLY SATISFIED** (owner, docs/63): 614 plans of the reuse-unaware baseline policies break the waste rule C6 (no safety rule); the L0 planner is the imported one and is not re-planned in this phase. Carried into the final acceptance decision. Added requirement: a production-oriented reuse-aware policy passes every applicable safety and waste rule or reports explicit exceptions |
| AC-60 | **APPROVED** by the owner at the contract-delta review (docs/65), on the condition that the final amendments are recorded consistently in the human-readable and machine-readable specification: recorded as docs/60 revision 3 and its YAML form at step D1 of stage d. The contract is approved; its implementation and verification are AC-61 to AC-66 |
| AC-60, AC-61, AC-65 | **SATISFIED** (owner, docs/69) |
| AC-62, AC-63 | **PARTIALLY SATISFIED** (owner, docs/69): the composed safety at the banks is bounded and reduced, three checks NOT ESTABLISHED (timeouts); assumption E-b not discharged inductively. Carried to stage f |
| AC-64 | **PARTIALLY SATISFIED** (docs/69 section 1): satisfied within the approved reset-recovery and token-lifetime contract; the criterion's text asks that no stale token be honoured without condition, and two expected counterexamples show tokens kept against clause TK-2 being honoured |
| AC-66 | **SATISFIED within the approved experiment scope** (owner, docs/69) |
| stage d | ACCEPTED WITH OPEN OBLIGATIONS (docs/69). The refinement PE-1.5d.1 and stage e are authorized |
| AC-67 to AC-72 | conditionally ACCEPTED by the owner as proposed in docs/75 (docs/76): AC-67 (negative result), 68, 69, 71, 72 satisfied; AC-70 PARTIALLY SATISFIED. After stage f: AC-70 PROPOSED satisfied (docs/79), awaiting the owner |
| AC-70, AC-75, AC-79 | PARTIALLY SATISFIED (owner, docs/80) |
| AC-73, AC-74, AC-76, AC-78, AC-80, AC-82 | stage f.2 EXECUTED, at review stop 6; statuses PROPOSED in docs/84 section 1: AC-74 and AC-78 satisfied; AC-73, AC-76, AC-80 partially; AC-82 offered. AC-81 NO CI RESULT |
| after stage f.3 (docs/85, docs/89) | NO criterion text is changed and none is upgraded. Owner (docs/85): AC-70 PARTIALLY SATISFIED (the amendment of docs/89 section 4 is a PROPOSAL); AC-73 and AC-76 partial, not reopened; AC-38 and AC-81 NO CI RESULT. PROPOSED for the final review: AC-62 and AC-63 re-read against docs/82 OB-2 and OB-3 (write side and read side established by composition, assumption E-b asserted); AC-74 unchanged in status, with its guard lemmas now actually proved (five stage-f.2 records were vacuous: docs/87 section 3) |
| after the final review (docs/90, docs/95) | **PE-1.5 — CONDITIONAL ARCHITECTURAL CLOSURE; VERIFICATION OBLIGATIONS OPEN.** No criterion text is changed. AC-62, AC-63: PARTIALLY SATISFIED, the read half pending the manual review of the composition (docs/91). AC-70: PARTIALLY SATISFIED; amendment approved in principle, exact text pending (docs/93); on approval SATISFIED UNDER AMENDED CONTRACT, not satisfaction of the original criterion. AC-73, AC-76: partial, open. AC-38, AC-81: NO CI RESULT. The consolidated matrix is docs/95 section 1 |
| (superseded line, kept) AC-73 to AC-82 | the authorized part of stage f EXECUTED (docs/76 to docs/79), at review stop 5: AC-75 and AC-79 PROPOSED partially satisfied; AC-73, AC-74, AC-76, AC-78, AC-82 not started (not budgeted by docs/76); AC-81 NO CI RESULT |

The 142 checks of stage a are not 142 inductive proofs (docs/55 lists them by class). The texts of the criteria above are unchanged by docs/56.
Finding F-1 is decided as REJECT INVALID CONFIGURATION (docs/56 section 3); it enters AC-60 through the contract and stage f through FF8.
