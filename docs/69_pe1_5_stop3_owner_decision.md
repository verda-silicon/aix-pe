# 69. PE-1.5 review stop 3: the architecture owner's decision on stage d; authorization of the interface refinement PE-1.5d.1 and of stage e

> Status: RECORD of the architecture owner's instruction "PE-1.5d Architecture Review and Authorization for Interface Refinement and Stage E" (kept outside the
> repository like the other briefs). It records decisions; it is not evidence. **Authorized: the limited interface refinement PE-1.5d.1, the writer-index
> correction of the contract, stage e and its approved experiments. Not authorized: stage f implementation or the final DSE, PE-2, sealed-up-to or fine-grained
> hardware caching, a product-configuration freeze. No final PE-1.5 PASS.** The next stop is the architecture-owner review after stage e.

## 1. Decision on checkpoint `df7ac65`

Stage d: **ACCEPTED WITH OPEN OBLIGATIONS.**

| criterion | decision | note |
|---|---|---|
| AC-60 | SATISFIED | |
| AC-61 | SATISFIED | |
| AC-62 | PARTIALLY SATISFIED | the composed "no unauthorized bank access" is bounded to 12 cycles in a reduced configuration; carried to stage f (section 8) |
| AC-63 | PARTIALLY SATISFIED | inductive at the table under assumptions E-a to E-c; E-b not discharged inductively; the composition bounded |
| AC-64 | **PARTIALLY SATISFIED, with the discrepancy documented** | the owner's decision: satisfied within the approved reset-recovery and token-lifetime contract with its environmental assumptions; partially satisfied if the original criterion requires unconditional stale-token exclusion. The text of AC-64 (docs/53) says "no stale token is honoured", without condition. A token of generation zero kept across an L1 reset, or any token kept across 2^GW generations, IS honoured again (two expected counterexamples; clause TK-2 makes discarding it the holder's duty). The criterion as written is therefore not met unconditionally; everything else of it is met |
| AC-65 | SATISFIED | |
| AC-66 | SATISFIED within the approved experiment scope | two held-out workloads; generic-mapping depth |
| AC-57 | remains PARTIALLY SATISFIED | |

PE-1.4 remains CONDITIONAL PASS. Historical results, source hashes, formal ledgers, expected counterexamples and manifests are preserved. **The three formal
timeouts remain NOT ESTABLISHED**; reduced bounded compositions are not generalized into inductive or product-scale proofs.

## 2. Stage-d implementation

Option B is accepted as implemented; the early source release and the original L0-facing protocol are preserved; the parameterized ownership and
validated-configuration mechanisms are retained. The measured ownership hardware overhead is acceptable within the tested configurations. The arena-planning overhead
on gated interfaces remains an open architecture trade-off. Nothing is frozen: no L1 capacity, table size, generation width, bandwidth or product configuration.

## 3. Contract decisions (recorded in docs/60 revision 4 and its YAML)

| point | decision |
|---|---|
| 3.1 invalid writer index | AQ-1 requires `0 <= writer < NP`. An ACQUIRE naming a nonexistent writer port is refused with an existing code, allocates nothing, changes no state, advances no generation, returns no valid token. Contract, checker, RTL and verification definitions updated; tests at port counts that are not powers of two; a seeded bug |
| 3.2 manager flush | RS-3 retained: a manager's flush retires all its regions, also when the flush is to change its window. No ownership persists across a manager's flush or reset. Software's recovery and re-acquisition duties are recorded. Non-destructive window reconfiguration: a future candidate only on workload evidence |
| 3.3 CT-3 | the safety semantics are preserved: a SEAL never succeeds while an accepted writer can still modify the region; not weakened for depth. A registered SEAL response and a registered control interface may be investigated; the revised timing is defined in the contract BEFORE any changed externally visible response timing is implemented; the combinational implementation stays the reference |

## 4. PE-1.5d.1: timing-oriented interface refinement (ahead of stage e)

A limited interface refinement, not more ownership function. Registered permission checking (with revalidation at final authorization; reservation-based
alternatives evaluated where appropriate), a registered SEAL / control response, and their combination, against the combinational reference: no
time-of-check to time-of-use race; the exact authorization boundary; every pending request and outstanding transaction accounted for; DENIED without side effects,
Option B, the early source release, retirement, reuse and seal safety, reset and flush, and the legacy behaviour all preserved. No separate lease table and no
material change towards the L0 without reporting to the owner. Measured: acceptance depth, request-to-register depth, write-request-to-SEAL-response depth,
flip-flops and logic, authorization latency, sustained request throughput, short-descriptor latency, source-buffer holding time, matrix wait and total cycles, on
matched configurations, with the eight-entry table and the relevant table-size and port-count sensitivity. Generic depth is a proxy, not timing closure; a registered
implementation is not selected because one isolated path is shorter; every new critical path or dependency is reported.

Verification obligations (section 4.4 of the instruction): a permission check that succeeded followed by RELEASE before final admission; followed by a manager
reset; region reuse while a request is pending; a generation change during a pending request; cancellation of a pending request on flush; credit and reservation
conservation; SEAL pending while new writes arrive; concurrent SEAL, RELEASE and writer completion; response backpressure; the invalid writer index. Reference
checking, directed simulation, formal invariants, seeded bugs. The three timeout records are preserved. The experiment list and budgets are committed before
execution: 3,600 s per check, 12 h of formal wall clock for the refinement. If it needs a material interface change, leaves a safety problem or adds a
dependency cycle: stop and report. Otherwise a PROVISIONAL integration configuration is selected on the evidence (not frozen, not the product default) and stage e
proceeds.

## 5. Arena scheduling

The arena-level mechanism is accepted as the INITIAL ownership architecture; this is not acceptance of the gated-interface loss for the final product. Retained as
measured: +0.33 % (steady), +8.6 % mean and +24.2 % worst (gated), with hardware overhead and planning overhead kept apart. Priority: better software arena planning
and workload-specific arena sizing; result-region sizing and lifetime optimization go to stage f. Not to be implemented: sealed-up-to, per-block ownership tables,
subregion scoreboards, complex hardware residency schedulers (separately reviewable future candidates). Ownership protection is not bypassed to recover performance.

## 6. Stage e (after the refinement), in the order of docs/68

| step | content |
|---|---|
| E1 system-side agent | parameterized request and response agent including the ownership control channel: external request latency, shared bidirectional bandwidth, service availability, request and response queues, backpressure, outstanding requests, credit limits, control-operation latency and arbitration, configuration, reset and reopen sequences, denial and software retry. Synthesizable RTL kept apart from simulation-only external service models. Not a NoC, an HBM controller or an external memory controller |
| E2 resource dependencies | the updated graph BEFORE scheduling policies: both DMA directions, pending authorization, the L1 channels, the shared external service, queues, credits and reservations, outstanding counts, RETIRING regions, control arbitration, reset and flush; architectural against policy-induced dependencies; conservation and bounded progress scenarios; no global deadlock-freedom claim; the assumptions of every progress claim stated |
| E3 arbitration and urgency | round robin and the approved static policy as references; retirement-aware urgency as a candidate that never changes authorization, safety or correctness; identical workloads and budgets; total cycles, matrix utilization, request-wait distribution, retirement latency, reuse delays, control contention, starvation, cost and depth; the control arbiter's waiting bound under stated assumptions; no adoption without demonstrated benefit; a negative result is acceptable |
| E4 shared credits and fairness | the approved shared-credit mechanism, accounting for pending authorization and registered stages; conservation across authorization, DENIED, completion, ABORTED, reset, flush, backpressure; a denied request leaks no credit and holds nothing; refused apart from eligible-and-not-served; fairness per request, per port and per descriptor, not interchangeable |

Modelling (section 7): the independent cycle model is extended for the new interface behaviour (registered permission latency, control-operation latency, external
request latency, shared bandwidth, service gaps, credit limits, the arbitration policies); no RTL scheduling decision is given to it; the frozen H2 results are
preserved; new validation evidence for the new behaviour; agreement reported by workload family and interface configuration; no model-only ranking outside the
validity domain. Formal carry-over to stage f (section 8): C1 to C7 retained, with explicit traceability added for the composed AC-62 safety, the AC-63 composition,
the bound `RQF = RQ + 2`, assumption E-b and its inductive discharge, the three unresolved two-port checks, the registered-interface invariants, read latency 4, and
the DMA-OUT stream and completion order; decomposition by inductive channel-counting and conservation invariants is preferred; the timed-out checks are not restarted
with longer budgets and keep their NOT ESTABLISHED status; new proofs may establish the same properties by another sound method.

Budgets (section 9): the stage-e scope and run caps as approved; before execution the updated manifest, exact configurations and workloads, the total and per-check
formal budgets (3,600 s per check; up to 24 h of stage-e formal wall clock), the simulation and synthesis caps and the acceptance traceability are recorded. Anything
beyond the scope is labelled and justified first. Unfavourable results are preserved; no acceptance criterion changes retrospectively.

## 7. Deliverables and stop

(1) this record; (2) the updated contract and its machine-readable form; (3) the timing-refinement implementation and verification report; (4) the combinational
against registered comparison; (5) the system-side agent architecture and protocol specification; (6) the resource-dependency graph; (7) credit conservation and
fairness evidence; (8) the arbitration and urgency DSE; (9) the updated cycle model and its RTL calibration; (10) structural cost and performance; (11) the updated
acceptance matrix; (12) the unresolved-risk register; (13) the updated stage-f experiment and formal plan; (14) reproduction commands and manifests. Commit and push;
**stop for the architecture-owner review after stage e.** AC-38 and AC-81 remain NO CI RESULT; no Docker-container validation is claimed unless performed.
