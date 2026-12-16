# 98. PE-2: PROPOSED scope, deliverables, dependencies and staged execution plan (for review)

> Status: **PROPOSAL FOR REVIEW. Nothing of PE-2 is started.** The owner allowed PE-2 ARCHITECTURE PLANNING to begin as a separate activity and asked for
> this proposal before any implementation (docs/96 item 6). **PE-2 RTL implementation is NOT authorized.** This document decides nothing; every scope
> statement in it is a proposal, and section 9 lists what the owner would have to decide. PE-1.5's production defaults and contract texts are unchanged by
> it and by anything it plans. No brief for PE-2 exists yet; what is known of PE-2 is one line of the provisional roadmap (section 1), so the scope below
> is the implementer's reading and may be wrong.

## 1. Basis: what PE-2 is said to be, and what exists

- **The roadmap (the PE brief, section 20; this repository's docs/12; both "provisional, subject to architectural review"):** "PE-2: Integrated streaming
  matrix PE." docs/12: it starts from `matrix_subsystem_top` driven by a BEHAVIOURAL sequencer; first questions: "the tile sequencer and operand-context
  manager as RTL; one top with the streaming engine". Later phases, not PE-2 in that roadmap: operand-context optimization and persistent K-blocking
  (PE-3), the matrix epilogue (PE-4), the vector unit (PE-5), forwarding and fusion (PE-6), the command processor, queues and dependency management (PE-7),
  hierarchical synthesis and FPGA (PE-9), the mesh (PE-10).
- **What exists after PE-1.5 (conditional architectural closure, docs/95):** as RTL, the streaming matrix engine, the banked L0, DMA in and out, the L1
  with ports, guards, channels, interconnect, validated configuration and region ownership, and a system-side agent that is a STAND-IN. NOT as RTL: the
  sequencer (the schedule is produced by a planner in Python and driven by the C++ harness), the operand-context manager, the command processor, a NoC port,
  any real system side. Two tops exist and are not merged (`matrix_subsystem_top`; the phase-4 `pe_top` around the older engine).
- **What PE-1.5 hands over:** the recommended candidate configuration (`spec/pe1_5/candidate_configuration.yaml`); Model V2 with its domain and the two
  performance cliffs recorded as inputs to system-level modelling (docs/95 section 4); the open obligations and their gates (docs/96 section 2); the
  verification-infrastructure list (docs/94).

## 2. Proposed scope of PE-2 PLANNING (the activity that may begin)

The seven subjects the owner names, each with the questions the planning would answer. Planning produces documents and models; it produces no RTL.

| # | subject | questions the planning answers |
|---|---|---|
| S1 | **system architecture specification** | what "integrated streaming matrix PE" contains: the block list and the one top; the tile sequencer and operand-context manager (function, state, interfaces); who issues descriptors and region-control operations in place of today's planner and harness; where the system side attaches in place of the stand-in agent; the boundary to what is NOT in PE-2 (a versioned interface, so that a command processor can attach later); reset, flush and abort behaviour of the whole |
| S2 | **workload and performance requirements** | the workload classes PE-2 must run (from the PE-1.5 sets and their domain limits: 64 x 64, the four shapes; which reduced and larger scales are added); the figures of merit (cycles per workload, engine utilization, waiting for operands, memory traffic) and the targets, stated before any design choice; what is explicitly not a requirement |
| S3 | **analytical and roofline modelling** | upper bounds per workload from the engine's rate, the memory hierarchy's bandwidths and the external link; which resource bounds which workload class; where the candidate sits against its bounds; sensitivity to the two cliffs (external latency, credit capacity) |
| S4 | **cycle-level modelling** | a model of the INTEGRATED PE: V2's memory side plus the sequencer's decisions, which today are an input. A new, separately versioned model; V1 and V2 unchanged. Validation plan with pre-registered thresholds and independent holdout, as for V2; its stated domain |
| S5 | **memory hierarchy and interconnect requirements** | L0 and L1 capacity, banks, lanes, ports, read latency, the arbitration contract and the link, derived from S2 to S4 instead of inherited; which PE-1.5 parameters are requirements and which are free; the lane-level arbitration bounds as functions of the parameters (the AC-70 direction, with evidence valid at full size) |
| S6 | **cross-component correctness invariants** | the invariants that hold ACROSS blocks, stated before the blocks are written: accounting alignment for every producer / consumer pair (the agent / L1 alignment of docs/92 is the first instance; sequencer / DMA, DMA / L1, sequencer / engine are others), ownership and token lifetime end to end, credit and operation conservation, ordering, and conditional progress with its assumptions; for each, the proof architecture (which components, which abstraction, parameterized or compositional) and the obligation graph |
| S7 | **verification strategy and integration entry gates** | the verification plan for an integrated PE: what is proved, what is simulated, at which scales; the scalable regression framework (with reduced-scale workloads: AC-73); the infrastructure requirements from docs/94 turned into acceptance conditions for the tooling; CI and container; the entry gates of integration and how each PE-1.5 obligation is closed at its gate |

**Proposed to be OUT of scope of PE-2** (to be confirmed, section 9): the command processor, queues and dependency management as RTL (roadmap PE-7);
operand-context optimization and persistent K-blocking beyond what a first sequencer needs (PE-3); the epilogue, the vector unit, forwarding (PE-4 to
PE-6); a NoC port and multi-PE integration (PE-10); a technology flow (PE-9), except that PE-2 owes a physical FEASIBILITY review (AC-76's gate).

## 3. Proposed deliverables of the planning

| id | deliverable | content | subject |
|---|---|---|---|
| D1 | PE-2 planning charter and source audit | the authorized scope as decided on this proposal; the inventory of what exists, by file and evidence class; the list of inherited obligations with their gates | all |
| D2 | workload and performance requirements | workload classes, scales, figures of merit, targets, non-requirements; traceable identifiers | S2 |
| D3 | system architecture specification, version 0 | blocks, the one top, interfaces with versions, the sequencer and operand-context manager at specification level, reset / flush / abort, the boundary to later phases | S1 |
| D4 | analytical and roofline model with its report | the bounds, the binding resource per workload class, sensitivities; code and data reproducible | S3 |
| D5 | cycle-level model of the integrated PE, separately versioned, with a validation plan | the model; assumptions; pre-registered validation matrix and thresholds; what existing RTL results it can be validated against and what it cannot be validated against until RTL exists | S4 |
| D6 | memory hierarchy and interconnect requirements | parameter requirements with their derivation; the arbitration contract PROPOSAL for PE-2 (not a change of a PE-1.5 text) | S5 |
| D7 | cross-component invariant catalogue and proof architecture | every invariant with components, abstraction, assumptions, intended proof method, the obligation graph; reviewed BEFORE lemmas are run (docs/94 item 10) | S6 |
| D8 | verification strategy, regression framework design, infrastructure requirements | docs/94 as requirements with acceptance conditions; scales; CI and container; budgets | S7 |
| D9 | integration entry gates and closure plan of inherited obligations | per gate of docs/96 section 2: the evidence, the role, how it is checked | S7 |
| D10 | PE-2 implementation plan and proposed acceptance criteria | stages, review stops, budgets, criteria with thresholds set before execution; submitted for authorization. **Implementation starts only on the owner's approval of D10** | all |

## 4. Dependencies and gates

| dependency | on what | effect on the plan |
|---|---|---|
| the owner's decisions on this proposal (section 9) | scope, exclusions, authority to run existing RTL for model validation, budgets | blocks stage P1 |
| OB-2, OB-3: independent review of the composition (docs/91, docs/97) | a reviewer named by the owner | gate: before PE-2 integrated RTL implementation. Does not block planning. D7 plans its own compositions with the lessons of that review |
| OB-8: the accounting alignment (docs/92) | a machine-checked or reviewed proof | **mandatory PE-2 integration entry gate.** D7 generalizes the invariant; D9 states how the gate is checked. Not discharged by planning |
| AC-70: lane-level arbitration bounds | evidence valid at the full configuration (parameterized or justified compositional proof); then the owner's approval of the text | gate: before the PE-2 scheduler and arbitration contract is finalized. D6 proposes that contract; D7 plans the parameterized proof |
| AC-73: reduced-scale workloads | a planner decision; the regression framework | gate: during establishment of the PE-2 scalable regression framework (D8) |
| AC-76: full-scale path attribution | a flow that completes on the 64 x 64 top | gate: before the PE-2 physical feasibility review. D8 names the flow and its budget |
| AC-38, AC-81: CI | the repository account's billing | gate: before unconditional PE-1.5 verification closure. Planning assumes NO CI until it exists and says so in every result |
| Docker validation | a running daemon; authorization to start it | gate: before the first formal PE-2 RTL regression |
| verification-infrastructure improvements (docs/94) | implementation work, to be authorized | gate: before the first formal PE-2 proof campaign. D8 turns the list into requirements; building it is part of D10's plan, not of planning |
| architecture research (`aix-arch`, read-only for this repository) | requirements that originate there (the engine's contract, the link, the system side) | D1 lists which documents are inputs and at which revisions; nothing is modified there |
| Model V2 and the PE-1.5 candidate | docs/95 | inputs, unchanged; D5 is a new model beside V2 |

## 5. Proposed staged execution plan (planning only; three review stops)

| stage | work | deliverables | exit / review |
|---|---|---|---|
| P0 | this proposal | docs/98 | **review now**: the owner decides scope and section 9 |
| P1 | charter and source audit; workload and performance requirements; architecture specification version 0 | D1, D2, D3 | **review stop A**: requirements and architecture before any model is built on them |
| P2 | analytical and roofline model; cycle-level model with its validation PLAN (thresholds and matrix recorded before any validation run) | D4, D5 | internal check; results enter stop B |
| P3 | memory hierarchy and interconnect requirements from P1 and P2 | D6 | **review stop B**: requirements and models; the arbitration contract proposal |
| P4 | cross-component invariants and proof architecture | D7 | reviewed with stop C, before any lemma is written |
| P5 | verification strategy, regression framework design, infrastructure requirements, gates | D8, D9 | with stop C |
| P6 | implementation plan and proposed acceptance criteria | D10 | **review stop C**: the request for authorization of PE-2 implementation. Nothing is implemented before the owner's answer |

Rules proposed for the planning, taken from what PE-1.5 learned: every plan, threshold and budget recorded before the run it concerns; evidence classes
never merged (model, analytical bound, simulation, bounded formal, inductive formal, manual argument); unfavourable results kept; a model is validated on
data it was not built on; no figure for frequency, area or power without a technology flow; a manual argument is labelled as one.

## 6. What the planning would run, and what it would not

- **Would run:** analytical calculations and models in Python; the existing cycle models; and, ONLY IF the owner allows it (section 9, question 4),
  simulations of the EXISTING PE-1.5 RTL at its pinned revision to obtain validation data for D5.
- **Would not run or change:** any new RTL; any change to existing RTL, harness, contract text or production default; formal runs (none is needed for
  planning; the inherited obligations are closed at their gates, not here); synthesis.

## 7. Budgets (proposed; to be set by the owner)

Planning has no solver budget. If question 4 is answered yes: a workload-run budget for model validation, to be fixed at stop A with the validation
matrix (order of magnitude of stage f.2's: 30 to 60 runs of existing RTL), every run counted and pre-registered. Review effort: three stops.

## 8. Risks of the plan itself

| risk | mitigation in the plan |
|---|---|
| the scope reading of section 2 is wrong (no brief exists) | P0 review; nothing starts before it |
| the sequencer's model cannot be validated before the sequencer exists | D5 states exactly which part is validated against existing RTL (the memory side, as V2) and which part is prediction; the latter is labelled MODEL ONLY until RTL exists |
| requirements inherit PE-1.5 parameters without derivation | D6 separates "required because" from "inherited" |
| invariants are found only at integration, as in PE-1.5 (OB-8) | D7 before any block; the alignment invariant of docs/92 as the template |
| compositional proofs presented after the fact (OB-3) | obligation graph and abstractions reviewed at stop C, before lemmas (docs/94 item 10) |
| planning drifts into implementation | no RTL in any planning stage; D10 is a request, not a start |
| the open PE-1.5 obligations are treated as settled | D9 carries each to its gate; every planning result states which obligations it rests on |

## 9. Decisions requested from the owner

1. **Scope.** Is PE-2 the integration of the streaming matrix subsystem under an RTL tile sequencer and operand-context manager in one top, as section 2
   reads the roadmap? Or does it include more (a command interface, the system side, the NoC boundary) or less?
2. **Exclusions.** Are the items listed as out of scope at the end of section 2 out of scope?
3. **The system side.** Does PE-2 keep the stand-in agent (with OB-8 as its entry gate), replace it, or specify only the boundary?
4. **Validation data.** May the planning run simulations of the EXISTING RTL at the pinned revision to validate the cycle-level model, within a run
   budget set at stop A? (Without it D5 is validated only against the records that exist.)
5. **Scales.** Which scales beyond 64 x 64 and which reduced scales are requirements (this also fixes what AC-73's closure needs)?
6. **Stops.** Are three review stops (A, B, C) the wanted cadence, and is a brief for PE-2 to be expected before P1?
7. **Where the work lives.** In this repository (documents under `docs/`, models under `model/`), as proposed, with `aix-arch` read-only?
