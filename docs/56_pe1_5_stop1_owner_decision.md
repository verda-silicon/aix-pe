# 56. PE-1.5 review stop 1: the architecture owner's decision, the F-1 decision, and the authorization of stages b and c

> Status: RECORD of the architecture owner's instruction of 2026-12-15 ("PE-1.5 Stop 1 Architecture Review and Authorization for Stages B and C",
> kept outside the repository like the other briefs). It records decisions; it is not evidence. The evidence of stage a is docs/55 at `27e7407`
> and is not changed by this record. **Authorized: PE-1.5b, PE-1.5c, and the ownership-contract SPECIFICATION of PE-1.5d. Not authorized: stage d
> RTL, stage e, stage f, PE-2.** The next mandatory stop is Stop 2 (section 8).

## 1. Decision on stage a

**STAGE A ACCEPTED WITH OPEN OBLIGATIONS.** The checkpoint `27e7407` is accepted as the completed Stop 1 deliverable. This is authorization to
proceed beyond Stop 1; it is not a declaration that all formal obligations are closed.

| criterion | the owner's decision | scope of the decision |
|---|---|---|
| AC-46 | PARTIALLY SATISFIED | the composed DMA-OUT path is bounded (depth 16; 14 with resets); stream order and completion order of the engine have no inductive proof |
| AC-47 | PARTIALLY SATISFIED | one guarantee (A3) is bounded; one boundary claim needs the environmental assumption E1 |
| AC-48 | FULLY SATISFIED **within the explicitly checked configuration and the approved proof scope** | two banks of two one-byte words, two lanes, two outstanding requests each way, requests of at most three words, whole words. It is NOT generalized to product-scale configurations, arbitrary byte masks, arbitrary port counts or parameter combinations that were not proved |
| AC-49 | FULLY SATISFIED | the 90 parameter points of docs/55 |
| AC-50 | FULLY SATISFIED | |
| AC-51 | FULLY SATISFIED | |

- The inductive round-trip proof methodology and its non-vacuity evidence are accepted.
- The unreduced depth-16 check remains NOT ESTABLISHED. No rerun is required merely to obtain a successful result.
- The two non-refuted mutations and the two stopped development runs remain in the historical record (docs/55, `results/pe1_5a/ledger.jsonl`).
- The 142 checks of stage a are NOT 142 inductive proofs: by class they are inductive, bounded, covered and expected-counterexample results, as
  docs/55 lists them.
- PE-1.4 remains CONDITIONAL PASS; its acceptance record (docs/48, docs/50) is preserved. AC-23, AC-25, AC-27 and AC-34 of PE-1.4 stay partially
  satisfied and AC-38 not satisfied.

## 2. Formal obligations carried into stage f

They are entered in the experiment manifest (stage f, `XF8`) and in the verification matrix (docs/52 section 7, rows FF5 to FF11). The stage-a
results are historical and are not changed when later evidence becomes available.

| # | obligation | row |
|---|---|---|
| C1 | inductive proof of the DMA-OUT stream order and completion order | FF5 |
| C2 | sound discharge of assumption A3 | FF6 |
| C3 | the composed DMA-OUT safety argument with compatible inductive guarantees | FF7 |
| C4 | resolution and verification of finding F-1 (section 3) | FF8 |
| C5 | generalization of the response-pipeline and round-trip invariants to read latency 4 | FF1 to FF4 (already planned) |
| C6 | parameter-sensitivity evidence for the round-trip invariants | FF9 |
| C7 | partial-word and byte-mask correctness in the relevant composed paths | FF10 |

Method, in the owner's order of preference: staged parameter expansion, watched-address reasoning, data abstraction and compositional proofs, before
brute-force product-scale bounded model checking. Configurations actually proved are reported apart from configurations covered only by simulation
or by bounded checks (FF11). No global deadlock-freedom claim is authorized. A progress claim names its environmental service and backpressure
assumptions.

## 3. Architecture decision on finding F-1: REJECT INVALID CONFIGURATION

Finding F-1 (docs/55): a port window configured beyond the physical capacity lets the DMA controllers accept a destination that the L1 port guard
then refuses, and the link error aborts every outstanding descriptor. The owner's decision: **an invalid configuration is rejected before it becomes
active.** For a nonempty half-open window

    0 <= window_lo < window_hi <= physical_capacity

The ownership contract defines separately whether an EMPTY window is a disabled region or an invalid configuration.

| # | requirement |
|---|---|
| F1-1 | an invalid configuration is rejected before activation |
| F1-2 | an explicit configuration error is returned |
| F1-3 | the requested window is not silently clipped as normal configuration behaviour |
| F1-4 | no descriptor is accepted under an invalid active window |
| F1-5 | an invalid configuration update does not abort unrelated valid transactions as a normal operating mechanism |
| F1-6 | configuration updates are atomic, and the handling of outstanding transactions is defined |
| F1-7 | whether a failed configuration update preserves the previous valid configuration is defined |
| F1-8 | capacity and address domain are interpreted consistently by DMA-IN, DMA-OUT, the ownership logic and the L1 port guards |
| F1-9 | the L1 port guard stays as an independent final protection boundary |
| F1-10 | late refusal and link abort stay as defensive fault containment where appropriate, not as the expected handling of an ordinary invalid configuration |

The contract distinguishes five things: **configuration error, descriptor refusal, ownership violation, internal protocol error, link abort.**

- The decision is recorded now. **No F-1 RTL change is made in stages b or c.**
- The proposed contract revision is part of the stage-d ownership specification submitted at Stop 2.
- The environmental assumption E1 (`cfg_whi <= capacity`) of the stage-a checks stays explicitly recorded until it is discharged by the implemented
  configuration mechanism or by a soundly established upstream guarantee (carry-over C4).

## 4. Authorization of PE-1.5b

The approved stage-b plan with the modelling amendments of docs/54 section 6. Goal: a reusable PE-level modelling framework that supports
architecture exploration independently of RTL scheduling traces.

**4.1 Hierarchical analytical and Roofline model.** Useful operations and theoretical compute peak; workload mapping efficiency; L0, L1 and
external-interface traffic; separate read and write bandwidth constraints; shared-port constraints where applicable; operand reuse and residency;
activation, weight and result traffic; capacity and refill bounds; small-M mapping limitations; analytical lower bounds on execution cycles. An upper
bound is reported with the scheduling and service assumptions that make it valid. Theoretical bounds, estimated performance and measured
performance are kept apart. Primary units: cycles, bytes, bytes per cycle, useful operations. A frequency-based projection names its assumed
frequency. No physical timing closure is claimed.

**4.2 Independent memory scheduling cycle model.** Beside the trace-driven model, which is kept for calibration, debugging and historical
reproduction. Its scheduling decisions come from workload dependencies, memory residency, available L0 and L1 resources, queue occupancy,
outstanding transactions and credits, bank contention, DMA service, external-interface service, and refill, drain, eviction and prefetch decisions.
The decisions being evaluated are not supplied by reference RTL traces. A calibrated matrix-execution abstraction is acceptable. What is simulated
independently and what is abstracted is documented. No new matrix datapath; no PE-2.

**4.3 Shared configuration and workload interface.** The existing schema and workload format wherever possible; consistent hardware parameters,
workload definitions, units and counter semantics across the analytical models, the independent cycle model, the trace-driven model, RTL simulation
and synthesis experiments; no manually duplicated architecture constants; every comparison names the exact configuration, workload and source
hashes.

**4.4 Calibration and validation.** AC-53 as approved: mandatory held-out mean absolute relative error at most 5 %; engineering target at most 3 %;
mean, median, P95, maximum and signed error; absolute relative errors above 10 % explained; regions above 15 % named unsuitable for model-only
ranking; accuracy by workload family and configuration; relative policy rankings compared with RTL evidence. AC-54 for the attribution of matrix
wait: mutually exclusive primary categories, secondary causes apart, no double counting. No parameter is fitted to the final blind set. The
independent workload manifests are defined, hashed and committed before policy comparisons. Parameters and candidate policies are frozen before the
blind evaluation. A blind set that guides further development is retired from blind status explicitly and replaced by a new independent set.

**4.5 Deliverables.** Reproducible entry points for (1) analytical and Roofline analysis, (2) independent cycle simulation, (3) RTL simulation,
(4) model-to-RTL comparison, (5) bottleneck attribution, (6) architecture parameter sweeps; existing tools reused where appropriate. A model
inventory: location, inputs, outputs, abstraction level and validation status of every model. At least one end-to-end example with the same
workload and configuration across the analytical, cycle and RTL layers.

## 5. Authorization of PE-1.5c

After stage b; no owner stop between b and c unless a material correctness, model-validity or scope problem is found.

**5.1 Capacity and working set.** Measured LIVE working sets: resident weights, resident activations, live results, storage reserved but not yet
filled, in-flight transfers, double-buffering requirements, alignment and allocation overhead, peak simultaneous residency. The cumulative address
footprint is not a substitute for the live working set. Total allocated capacity and useful resident data are kept apart.

**5.2 Policies.** Those of the approved manifest; where applicable static scheduling, capacity-aware scheduling, reuse-aware residency, double
buffering, prefetch, eviction and re-fetch, on identical workloads and resource budgets. A policy with future knowledge is an analytical upper-bound
reference, not an implementable scheduler. Software scheduling decisions are kept apart from hardware-enforced ownership and protection.

**5.3 Sensitivity.** The approved capacity, bandwidth, outstanding-request and buffer configurations, with representative small-M workloads inside
the approved scope. Measured: total execution cycles; useful matrix utilization; L0 and L1 traffic; external-interface traffic; refill and eviction
counts; capacity pressure; queue and credit pressure; bank conflicts; stall attribution; peak and average residency. The capacity-performance KNEE is
identified rather than the largest memory recommended. 512 KiB, 1 MiB and 2 MiB are compared where the manifest includes them; a smaller
model-only exploratory point may be reported apart, and the mandatory RTL scope is not widened without approval. Pareto comparisons account for
storage capacity, performance, traffic and implementation evidence. L1 capacity, bank organisation, physical bandwidth and product architecture are
not frozen.

**5.4 Model uncertainty.** A small predicted difference comparable to the model error is not decisive evidence. RTL shortlist validation is used
where the approved plan requires it. A candidate on which model and RTL disagree about the DIRECTION of an improvement is reported. Negative results
are not hidden and unfavourable workloads are not removed from the reported population.

## 6. Preparation of the stage-d ownership contract (specification only)

After stages b and c. The contract incorporates the F-1 decision and the ownership requirements of docs/54 section 5, and uses the stage-c results to
justify the hardware mechanisms actually needed. For each proposed mechanism: the scheduling problem it solves; the hardware state it needs; the
interface and transaction semantics; the software responsibilities; the expected implementation cost; the safety invariants; the resource
dependencies and progress assumptions; the consequences of reset, flush and token reuse. A complex hardware scheduler is avoided where software
scheduling with simpler hardware enforcement achieves equivalent behaviour. **No ownership RTL before the Stop 2 approval.**

## 7. Historical preservation and documentation

- This record is the decision document. Updated consistently with it: docs/49 (revision 4), docs/36, docs/51 and
  `spec/pe1_5/experiment_manifest.yaml` (version 2), docs/52, docs/53 and the README.
- All original acceptance identifiers and historical results are preserved. The stage-f carry-over obligations are recorded without changing the
  stage-a evidence.
- SA-1 to SA-5 remain separate scope amendments.
- AC-38 and AC-81 remain subject to actual CI execution. A billing refusal remains NO CI RESULT. No CI evidence is fabricated and no Docker-based
  verification is claimed that was not performed.
- This decision and the manifest amendments are committed before stage b begins.

**Manifest amendments made with this record** (version 2 of the manifest; none widens the mandatory RTL scope):

| amendment | what | why |
|---|---|---|
| stage f, `XF8` | the seven carry-over obligations of section 2 | section 2 of the instruction |
| stage b, `XB0` | the listed contents of section 4.1 | section 4.1 |
| stage b, `XB9` | RTL measurement runs of the DV and H2 workloads at the configurations the model is validated on (existing closed-path RTL, no new RTL) | sections 4.4 and 4.5 need RTL measurements of the new sets; the proposal's "rtl: none" meant that stage b adds no RTL DESIGN, which stays true |
| stage c, `XC0` | the live-working-set decomposition of section 5.1 | section 5.1 |
| stage c, `XC5` | sensitivity of capacity, bandwidth, outstanding requests and buffers; knee and Pareto; a model-only exploratory capacity below 512 KiB, reported apart | section 5.3 |
| stage d, `XD0` | the ownership-contract specification with the F-1 resolution, for Stop 2 | sections 3 and 6 |

## 8. Stop 2

Deliverables: (1) the stage-b modelling framework report; (2) the model inventory and reproduction commands; (3) the analytical versus cycle versus
RTL comparison; (4) the calibration and held-out methodology report; (5) model limitations and uncertainty; (6) the stage-c capacity and
live-working-set report; (7) the scheduling and residency policy comparison; (8) architecture sensitivity and Pareto results; (9) recommended L1
capacity and bandwidth candidates, without freezing them; (10) the proposed ownership contract, including the F-1 resolution; (11) the proposed
stage-d hardware mechanisms and verification obligations; (12) the updated acceptance matrix and unresolved risks; (13) the updated stage-f formal
carry-over plan.

The results are committed and pushed, and the work stops at Stop 2, after stages b and c are complete and the ownership contract is ready for
review, and waits for explicit authorization before any stage-d RTL. PE-1.5e, PE-1.5f and PE-2 are not begun.
