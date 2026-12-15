# 54. PE-1.5: the architecture owner's approval of the plan and the acceptance matrix, and the authorization of stage a

> Status: RECORD of the architecture owner's instruction of 2026-12-15 ("PE-1.5 Architecture-Owner Approval and Authorization for Stage A", kept
> outside the repository like the other briefs). It records decisions; it is not evidence. Where this record and the proposals of `87df7ba`
> (docs/49 revision 2, docs/51, docs/52, docs/53 as proposed) differ, this record governs; the proposed versions stay in the history at `87df7ba`.
> **Only PE-1.5a is authorized.** Stages b to f and PE-2 are not started.

## 1. Baseline and scope

- Reference checkpoints: `pe1_4-closure` at `e58aee8` (the immutable implementation reference of stage a) and the planning commit `87df7ba`.
- The staged plan of docs/49 is approved subject to the amendments of this record.
- PE-1.4 remains CONDITIONAL PASS. No unresolved criterion is closed by this approval: AC-23, AC-25, AC-27 and AC-34 stay partially satisfied and
  AC-38 stays not satisfied.
- Approved additions of the proposal: the held-out workloads of the PE-1.4 closure are development and calibration data from now on; a new
  independent held-out set is established; response-pipeline invariants and symbolic-state reasoning are used instead of deeper brute-force BMC; the
  ownership contract needs the owner's approval before ownership RTL; the CI run of AC-38 is pinned to the PE-1.4 closure implementation commit.

## 2. The owner's decisions on the seven questions of docs/53

| # | subject | decision |
|---|---|---|
| Q1 | model accuracy (AC-53) | Mandatory: held-out mean absolute relative error at most **5 %**. Engineering target: at most 3 % (**not** a mandatory threshold). Report mean, median, P95, maximum and signed error. Explain every workload above 10 %. Identify configurations or workload regions above 15 % as unsuitable for model-only architectural ranking. Report errors separately by workload family, configuration, scale and traffic pattern. Compare policy rankings and relative performance differences against RTL. No policy is selected solely from a model prediction when the predicted advantage is comparable to the model's uncertainty |
| Q1 | attribution (AC-54) | Approved: unattributed matrix wait at most **1 %** of the total matrix wait cycles of each target workload. Primary attribution classes are mutually exclusive; secondary causes are reported separately; no double counting; workloads with zero wait cycles are handled explicitly |
| Q1 | formal budgets | Approved: **3,600 s per solver check; 24 h total wall-clock execution for stage a**. Aggregate solver time, concurrency, memory limits, timeouts and tool versions are recorded separately. Budgets are not silently increased, and a timed-out check is not restarted repeatedly to get round the budget |
| Q2 | AC-48 | A complete and sound proof of the checked delivery property satisfies AC-48. An explicit characterisation without a complete proof is an acceptable stopping outcome of stage a, but AC-48 then stays **PARTIALLY SATISFIED**. If the evidence does not establish even the stated partial obligations: **NOT SATISFIED**. The depth-13 result is not presented as proof of a delivery that first occurs at cycle 14. The method must satisfy section 3 |
| Q3 | 32-byte bank word | **Scope amendment SA-5** (section 4) |
| Q4 | `L1ORG = 1` | A labelled comparison candidate in stage f, compared with `L1ORG = 0` under matched hardware-resource budgets, workloads, bandwidth, capacity and operating conditions; performance, storage, generic logic cost, structural timing and verification evidence are reported. Not adopted as the default. Stages a to e are not expanded to optimise it. `L1ORG = 2` and `3` remain unadopted |
| Q5 | CI and phase acceptance | AC-38 and AC-81 remain separate criteria. A billing refusal before job execution is NO CI RESULT: neither a functional failure nor a pass. Missing CI evidence blocks PASS but does not by itself prohibit CONDITIONAL PASS. CONDITIONAL PASS requires successful mandatory local verification, no known unresolved mandatory correctness defect, and the owner's explicit acceptance of the remaining risks. When billing is restored, actual CI results tied to the appropriate implementation commits are obtained. A successful CI run closes only the corresponding CI obligation; it closes no other criterion and upgrades no phase status. The final phase status is the owner's decision |
| Q6 | ownership contract | A mandatory contract review before stage d RTL. Required content: section 5 |
| Q7 | review stops | Three mandatory stops: **Stop 1** after PE-1.5a; **Stop 2** after PE-1.5b and PE-1.5c are complete and the proposed ownership contract of PE-1.5d is ready for approval, before any stage d RTL; **Stop 3** after PE-1.5f final integration and acceptance reporting. At every stop the evidence is committed and pushed, unresolved issues are reported, and work waits for explicit authorization. An earlier stop is made if a correctness defect, a contract conflict or a material scope change is discovered. Approval of the plan is not authorization to pass a stop |

## 3. Strengthened formal methodology for stage a (AC-46 to AC-51, FA1 to FA13)

### 3.1 Composed DMA-OUT verification

The complete path: L0 read capture -> DMA-OUT engine -> transaction guard -> link controller -> L1 port guard -> L1 write channel -> bank commit ->
acknowledgment -> descriptor completion. Source release and destination completion stay distinct. To establish, as applicable: transaction
conservation; correct address, data and byte mask; no lost, duplicated or misassociated transaction; no premature acknowledgment; no premature
descriptor completion; reset and flush isolation; correct source-release semantics. Symbolic watched requests, words and addresses where appropriate.

### 3.2 Assume-guarantee soundness

For every assumption used in a component proof: the exact discharging guarantee; parameter and interface compatibility; temporal semantics and
reset-domain compatibility; transaction identity and lifetime semantics; environmental assumptions stated separately; a sound proof order or a
temporal induction argument.

- A register in a dependency cycle is not, by itself, sufficient evidence of a sound circular proof.
- The pairing-table script is a traceability mechanism, not a substitute for a proof of semantic compatibility.
- The assumptions are asserted at the corresponding boundaries in the composed harness.
- If a required guarantee is only bounded, the limitation propagates to the composed result.
- A composition of bounded checks is not upgraded to an unbounded inductive claim without a sound argument.

### 3.3 Symbolic-state round-trip proof (single-port banks, read latency 2)

- Initialization and preservation of the relevant invariants are proved.
- Every relevant reachable state is shown to satisfy the symbolic-start constraints.
- The property being proved is not assumed.
- Address, request identity, data, mask and epoch associations are preserved.
- The watched committed value corresponds to the actual memory history.
- Delivery correctness holds under arbitrary legal stalls and interleavings within the claimed scope.
- Non-vacuity: covers of the checked delivery.
- Delivery safety, reachability and conditional progress are distinguished; the service and backpressure assumptions of any progress claim are stated.
- A bounded check from a symbolic state supports a stronger conclusion only when the inductive invariants and the proof of coverage of the relevant
  transitions justify it.
- The original depth-16 check is kept as a cross-check.
- A reduced configuration has a sound abstraction argument or is reported as a result for that configuration only.

### 3.4 Address-map lemma

Injectivity and in-range decoding of the interleaved map as implemented in the RTL; whether the address domain is byte-addressed or word-addressed is
stated; the bank counts and word sizes of all claimed working configurations are covered; no coverage of deferred or unimplemented maps and word
sizes is claimed.

### 3.5 Reachability and mutation testing

The three outstanding targets of AC-25: simultaneous DMA-IN and DMA-OUT activity; an arbitration decision caused by aging; exhaustion of the L1 read
reservation window and its subsequent release. The corresponding safety checks are shown not to be vacuous. The seeded-bug checks associated with the
new obligations are run. INDUCTIVE, BOUNDED, COVERED, EXPECTED COUNTEREXAMPLE, TIMEOUT, UNKNOWN and NOT ESTABLISHED are reported separately.
**No global deadlock-freedom claim is authorized.**

## 4. Scope amendment SA-5 (recorded apart from implemented functionality)

| | |
|---|---|
| amendment | **SA-5**: the implementation and verification of 32-byte L1 bank words are deferred beyond PE-1.5 |
| what the original PE-1.4 plan asks | a 32-byte bank word among the values of section 8 (criterion AC-27) |
| rationale (the owner's) | the current evidence does not justify the additional implementation, assembly, routing and verification cost within this phase |
| what it is not | a conclusion that 32-byte bank words have no architectural value. It is a scope and prioritization decision. The option is preserved for future small-M, vector-memory and SRAM-macro investigations |
| state | NOT IMPLEMENTED, deferred by the owner. Not counted as implemented |
| effect on AC-27 | none on its status: **AC-27 is not fully satisfied because SA-5 is approved.** Read latency 4 remains mandatory in stage f |

SA-1 to SA-4 of PE-1.4 (docs/38 section 9) are unchanged.

## 5. Required content of the ownership contract (stage d; planning only now)

Region identity and address-range overlap; read and write ownership compatibility; exclusive writer rules and reader permissions; acquisition and
release semantics; outstanding transactions during release; descriptor completion and dependency-token association; token lifetime, generation,
reuse and wraparound; reset domains, flush and recovery; physical memory visibility versus access permission; refusal, retry and backpressure
semantics; cross-module resource dependencies and progress assumptions.

- Distinct region identifiers are **not** assumed to imply non-overlapping address ranges.
- The contract is provided in human-readable and machine-readable forms.
- No ownership RTL before the owner's explicit approval.

## 6. Modelling framework amendments for stage b (planning only; nothing of this is implemented in stage a)

### 6.1 PE-level hierarchical analytical model

The existing analytical bounds are extended into a parameterized PE-level hierarchical Roofline and traffic model (suggested organisation:
`model/analytical/roofline.py`, `model/analytical/memory_bounds.py`, `model/analytical/traffic.py`). It covers: useful operations and compute peak;
arithmetic intensity at each memory boundary; L0, L1 and external-interface bandwidth; independent read and write bandwidth constraints; operand
reuse and residency; activation, weight and result traffic; capacity and refill limitations; small-M mapping and utilization limitations; explicit
lower and upper execution-cycle bounds. Theoretical peak, achievable mapping bounds and measured performance are distinguished. Cycles and bytes per
cycle are the primary, technology-independent quantities; a frequency-based projection uses explicit assumptions and is not presented as verified
physical timing. No chip-level, NoC, HBM-controller or multi-die simulator in this phase.

### 6.2 Independent scheduling cycle model

`model/cycle/l1cyc.py` and `model/cycle/trace.py` and their historical results are preserved; the new memory scheduler model is developed beside
them. It generates scheduling decisions from: workload dependency graphs; resource availability; L0 and L1 residency; queue occupancy; credits and
outstanding requests; external-interface service; refill, drain, eviction and re-fetch policies. It does not depend on reference RTL traces to supply
the scheduling decisions being evaluated. A calibrated matrix-execution latency abstraction is acceptable; which matrix and L0 behaviours are
abstracted and which are independently simulated is stated explicitly. Reference RTL traces serve calibration and validation, not as an oracle of the
new scheduling policy. The matrix engine is not modified; PE-2 is not begun.

### 6.3 Shared configuration and workload interface

The existing parameter schema and workload format are reused wherever possible. The analytical, cycle and RTL models consume consistent definitions
of: hardware configuration; workload dependencies; addressing and capacity; link widths and latency; resource limits; performance counters and
traffic units. No duplicate manually maintained hardware constants. A comparison report links analytical bounds, cycle predictions and RTL
measurements for the same experiment configuration. Functional-reference and formal evidence stay separately identified.

### 6.4 Held-out methodology

All previously exposed held-out data of the PE-1.4 closure are development data. A development-validation set and a final blind-test set are
established separately. The workload manifests are defined, hashed and committed before policy comparisons. Model parameters and candidate policies
are frozen before the final blind evaluation; nothing is refitted against final blind results. If a final blind set is used to guide subsequent
changes, it is recorded as no longer blind and a new independent final set is established before final held-out accuracy is claimed.

### 6.5 Where these go

The 42 acceptance identifiers AC-41 to AC-82 are kept. The modelling requirements are explicit subclauses of AC-52, AC-53 and AC-55 (docs/53), with
experiment rows (docs/51) and verification rows (docs/52). No existing criterion is silently replaced.

## 7. Documentation

Updated consistently with this record: docs/49 (revision 3), docs/51, docs/52, docs/53 (approved), `spec/pe1_5/experiment_manifest.yaml` (the
approved successor of the proposed file), the README and docs/36. An approved criterion is not reinterpreted or weakened after execution begins. The
approved amendments are committed before stage a is executed.

## 8. Authorization of PE-1.5a only

- PE-1.5a begins after the documents and the manifest are updated and committed.
- `pe1_4-closure` is the immutable implementation reference. Verification-only additions and proof harnesses are preferred.
- If a proof reveals an actual RTL defect or a contract inconsistency: a minimal counterexample is produced, the affected contract and acceptance
  criteria are identified, and the work stops for the owner's review **before the reference implementation is changed**.
- RTL is not modified merely to make a property pass. Assumptions, properties and coverage requirements are not weakened to obtain a solver result.
- Stages b, c, d, e, f and PE-2 are not begun.

## 9. Deliverables of stage a and the stop

A dedicated formal carry-over report with: the status of AC-46 to AC-51; the carry-over status of AC-23 and AC-25; the results of FA1 to FA13; the
assumption-guarantee compatibility matrix; the formal proof-dependency graph; the symbolic-state soundness argument; parameter and abstraction
coverage; reachability and non-vacuity evidence; seeded-bug detection results; solver budgets, runtimes and tool versions; counterexamples and
unresolved proof obligations; reproduction commands; source and experiment hashes; explicit residual risks and a recommendation for the next stage.

A timeout is an unresolved proof obligation: not evidence of correctness and not a functional defect. The evidence is committed and pushed, and the
work stops at Stop 1 for the owner's review and explicit authorization before PE-1.5b.
