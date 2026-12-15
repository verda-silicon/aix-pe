# 63. PE-1.5 review stop 2: the architecture owner's decision; conditional approval of the ownership contract

> Status: RECORD of the architecture owner's instruction of 2026-12-15 ("PE-1.5 Stop 2 Architecture Review and Conditional Ownership Contract
> Approval", kept outside the repository like the other briefs). It records decisions; it is not evidence. The evidence of stages b and c is
> docs/57 to docs/59 at `3c01dcb` and is not changed by this record. **Authorized now: contract amendments, the arena feasibility modelling
> PE-1.5d.0, updated implementation and verification planning. Not authorized: stage-d RTL, F-1 RTL changes, stage e, stage f, PE-2.** The next
> stop is a focused contract-delta review before any ownership RTL (section 11).

## 1. Decision on stages b and c

Checkpoint `3c01dcb` is accepted as the completed Stop 2 modelling and residency deliverable. PE-1.5b and PE-1.5c are **accepted with explicitly
recorded open obligations**.

| criterion | the owner's decision | open obligation or scope |
|---|---|---|
| AC-52 | SATISFIED | AC-52c: the validation of the shared interface by a synthesis experiment stays an obligation of stage f |
| AC-53 | SATISFIED | AC-53a: the final blind set covers 64 x 64 only; no blind validation is claimed for other array scales |
| AC-54 | SATISFIED within the model-attribution scope | the RTL has two counters, not a per-class attribution |
| AC-55 | SATISFIED | a negative policy result is a valid research outcome |
| AC-56 | SATISFIED | |
| AC-57 | **PARTIALLY SATISFIED** | section 3 |
| AC-58 | SATISFIED | |
| AC-59 | SATISFIED | |
| AC-60 | **PENDING** contract amendment and final approval | sections 5 and 6 |

All existing results, manifests, model freezes and historical records are preserved. No acceptance criterion is modified retrospectively to turn a
partial result into full satisfaction. PE-1.4 remains CONDITIONAL PASS. AC-38 and AC-81 remain without CI evidence; no CI or Docker-container
verification is fabricated.

## 2. Modelling framework

The three-layer framework and the reported blind validation are accepted. The mean error of 0.298 % is evidence **within the tested workload and
configuration domain; it is not a universal error bound.** To be kept and shown prominently (docs/58 section 5; README): the 32.7 % maximum blind
error; unsupported vector-dependent workloads; the limits under adversarial second-port traffic; the prediction limits on gated interfaces; the
unvalidated external request latency; the unvalidated shared external link; the matrix-execution abstractions. The frozen H2 results are retained;
H2 is not refitted against while it is called blind; a future model change needs new validation evidence appropriate to what changed.

## 3. AC-57

AC-57 stays PARTIALLY SATISFIED. The 614 violations of rule C6 are waste-rule violations, not memory-safety violations; safety and efficiency
legality continue to be reported apart. Intentionally reuse-unaware baselines may stay in the experiment population; their violations are not
removed and the historical checker results are not changed. **New requirement:** a proposed production-oriented reuse-aware policy passes all
applicable safety and waste rules, or reports explicit exceptions. The L0 planner remains the imported one, unchanged; no new L0 planner is written
only to close AC-57 in this phase; the limitation is carried explicitly into the final acceptance decision and into future PE scheduling research.

## 4. Architecture findings and candidates

Nothing is frozen: L1 capacity, bank organisation, bandwidth, buffer sizes, product architecture.

| L1 capacity | role |
|---|---|
| 256 KiB | exploratory point; needs RTL confirmation |
| 512 KiB | primary working candidate |
| 1 MiB | reuse-heavy comparison candidate |
| 2 MiB | large-working-set sensitivity point |

Static scheduling with unlimited refill-ahead and eager drain stays the performance reference. The evidence does not justify a complex hardware
memory scheduler. **Software** is responsible for placement, residency, refill, eviction and drain scheduling; **hardware** for protection,
transaction execution, resource accounting and protocol correctness.

## 5. Decisions on the seven questions of docs/60

The general direction of docs/60 is approved. The text is NOT approved for RTL implementation until the amendments of this section and of
section 6 are made and reviewed.

| # | decision |
|---|---|
| Q1 | An empty half-open window is valid and is a disabled port: `0 <= window_lo <= window_hi <= CAP`. A disabled window permits no memory request. An empty window outside the physical address domain is invalid |
| Q2 | A port without a previously accepted valid configuration cannot open. A rejected update preserves the previous pending and active configurations |
| Q3 | **A region is not made FREE at once if transactions accepted under its old ownership can still complete.** A RETIRING state (or an equivalent mechanism with formally demonstrated semantics). On a manager reset: permission for new accesses revoked; the protected address range preserved; overlapping acquisition prevented; outstanding requests, descriptors and possible future commits tracked; old transactions complete or are safely cancelled according to the reset contract; FREE only when no old transaction can still modify or access the region. Generation transition and token invalidation consistent with retirement: a generation increment alone does not stop an already accepted old transaction from committing into a newly acquired region. The disjointness invariant includes retiring regions. No ADOPT, no ownership that persists across a manager reset in this phase |
| Q4 | Refusal at acceptance for a consumer without permission. No request slot, credit or memory resource is held while waiting for a region to be sealed. Software retries after the dependency has completed |
| Q5 | Write once per generation, clarified: several legal writes while WRITING; none after SEALED under that generation; rewriting needs a new generation |
| Q6 | ARENA-level ownership is the primary candidate. 2, 4, 8 and 16 entries with the approved port-count sensitivity. Generation width 4 is a starting experiment parameter, not a frozen one. No per-block table of hundreds of entries without separate approval. The arena feasibility study (section 7) comes before the working configuration is chosen |
| Q7 | A separate CFGV mechanism is approved. **M1 is implemented in stage d, not stage f.** Legacy default behaviour preserved when the mechanisms are off. The enabled path rejects invalid windows before activation and uses one physical-capacity definition. The L1 port guard stays the independent last boundary. FD8 and the relevant C4 / FF8 verification run with the implementation |

## 6. Further mandatory corrections of the contract

**6.1 Descriptor-level authorization.** RF-3 and the path from a descriptor to its word requests are reviewed. A descriptor is not reported DENIED
"with no side effects" if any part of it has committed. A descriptor-level authorization, lease or equivalent: full range and permission validation
before acceptance; association with the right region generation; protection against release, seal or reuse while the descriptor's activity is
outstanding; defined behaviour for a reset or flush after acceptance; no new ownership-check failure during the ordinary execution of a valid
authorized descriptor. Descriptor acceptance is distinguished from the acceptance of single memory requests. Outcomes: DENIED (refused before side
effects), OK (completed according to the descriptor contract), ABORTED (an accepted operation terminated; committed effects may remain), PROTOCOL
ERROR (defensive containment of an internal or integration fault). No transactional rollback. If the architecture cannot give descriptor-level
authorization without a material interface change, the conflict and alternatives are reported before implementation.

**6.2 Seal and completion.** Three things are distinguished: completion of all accepted writes; completion of all authorized descriptors;
initialization of all data a dependent consumer may read. SEALED is not proof that every byte of the range was initialized unless that is established
separately; the software responsibility for content completeness is defined. A seal-on-completion descriptor does not seal an arena while another
authorized writer descriptor can still write to it. Atomicity and arbitration among ACQUIRE, RELEASE, SEAL, descriptor acceptance and word-request
acceptance in one cycle are defined.

**6.3 Token lifetime and reset.** Explicit token-lifetime assumptions stay. No claim that a finite generation field prevents arbitrary stale-token
aliasing. Retirement, conservation of outstanding transactions and generation reuse are verified independently. Deterministic power-on and
warm-reset behaviour of the generation state; no reliance on an unspecified power-up register value without a justified initialization and
verification contract.

**6.4 Progress and resource dependencies.** DP-1 to DP-4 are re-evaluated after retirement and descriptor authorization are introduced; "adds no
resource dependency" is not claimed without an analysis of the new state and reference counts. A conditional progress claim names finite
outstanding work, service assumptions, retry behaviour and the absence of newly admitted work that prevents retirement or sealing indefinitely. No
global deadlock-freedom claim.

## 7. PE-1.5d.0: arena feasibility study (before ownership RTL)

The planner, or an analytical representation of it, models arena-level protection; the approved table sizes are evaluated against representative
existing workloads. To quantify: maximum simultaneously active arenas; arena lifetime and occupancy; operand-block packing; whole-arena sealing;
whole-arena eviction and re-fetch; refill / compute overlap; eager result drain; double buffering; result-region sizing; region-control operation
count; additional execution cycles and traffic. Compared with the unrestricted block-level planner at matched capacity and bandwidth. It is not
assumed that arena-level protection keeps the performance of block-level residency. The cycle model is used only inside its established validity
domain; a new exploratory experiment is labelled so. To report: whether 2, 4, 8 or 16 entries support practical schedules without unacceptable
loss. 2 % mean degradation is an engineering target, not an automatic threshold; worst-case regressions and the affected workload families are
reported. If arena-level enforcement materially limits overlap or reuse, simpler alternatives are proposed and their cost quantified. No complex
sub-region scoreboard and no hardware scheduler without approval.

## 8. Amendments to the future stage-f manifest (approved follow-ups; nothing of stage f is authorized by this)

| id | experiment |
|---|---|
| 8.1 | a result-region sizing rule from cumulative result production minus cumulative drain service: the largest gap of the external interface, existing backlog, production rate and burstiness, recovery drain bandwidth, alignment and allocation overhead. The model-only remedy validated on RTL; the benefit of operand reuse separated from the effect of result-region capacity |
| 8.2 | the DMA-OUT physical link width separated from the system-side L1 write-channel width; legacy parameter behaviour preserved when off; the shortlisted asymmetric physical widths under matched workloads and resource budgets; performance, generic logic cost, storage, structural timing. A run-time throttle is not a physically narrower implementation |
| 8.3 | bounded RTL experiments: the exploratory 256 KiB point; `lru_quarter` and the result-region remedy; set K at 512 KiB, 1 MiB and 2 MiB; arena-level scheduling candidates; representative large-result and gated-interface workloads included. The existing population is not replaced; additions and budgets recorded before execution |
| 8.4 | preserved: read latency 4; formal carry-over C1 to C7; `L1ORG = 1` as a labelled comparison point; physical bandwidth comparisons; integrated synthesis; historical regressions; final acceptance reporting |

## 9. Stage e (scope clarification; not authorized)

The parameterized system-side agent stays a required mechanism of stage e. Priority for RTL validation: external request latency; shared
bidirectional bandwidth; external availability; feedback and backpressure; queue and credit conservation. A new dynamic-priority mechanism is not
adopted merely because the original plan proposed it; it is evaluated against the reference, and a negative result is acceptable. A mandatory
mechanism that is not implemented stays explicitly open or gets a separate owner-approved scope amendment.

## 10. Verification amendments

FD1 to FD11 and VD1 to VD3 are retained. Added, as formal and directed-test obligations with seeded bugs: manager reset with another port's accepted
write outstanding; reacquisition of an overlapping range during retirement; old-generation commit after attempted region reuse; descriptor
authorization and ownership-state transitions; mid-descriptor refusal and partial commit; seal-on-completion with another writer descriptor
outstanding; concurrent control and data acceptance; retirement and flush accounting; disabled-window boundary conditions; invalid configuration
preserving unrelated active transactions. The existing formal methodology and the budget of 3,600 s per check. The total stage-d verification
budget is PROPOSED before RTL execution. No inductive composition is claimed from bounded component evidence.

## 11. Documentation, deliverables and the stop

Updated with this record: docs/60 and its machine-readable form (the original proposal stays in the history at `3c01dcb`), docs/61, the experiment
manifest, the verification matrix, acceptance traceability, the README. To produce, commit and push: the revised contract, the arena feasibility
results, the proposed mechanism changes, experiment budgets and the updated verification matrix. **Then stop for a focused contract-delta review
before writing ownership RTL.** Stages b and c are not repeated and their historical results are not modified.
