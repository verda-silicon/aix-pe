# 38. PE-1.4 closure: approved architecture decisions and scope amendments

> Status: RECORD of the architecture owner's approval of 2026-12-14 ("PE-1.4 Closure - Architecture Owner Approval", kept outside
> the repository like the other briefs). It records decisions; it is not evidence that anything is implemented. **The approval is to
> execute the closure. It is not acceptance of PE-1.4.** Where this record and docs/37 differ, this record governs: the owner
> modified several proposals.

## 1. Classification of the implementation at `8e431be`

**FAIL - Correctness Closure Required**, under the status rules of the original plan (`AIX_v2_pe_1p4.md`, section 18), because an
illegal request can access and modify memory outside its permitted range (docs/35 section 3.3; docs/36 AC-14). The classification is
the owner's. All completed engineering work and all historical evidence are preserved.

The checkpoint is kept as the annotated tag `pe1_4-initial` on `8e431be` ("initial PE-1.4 implementation, reviewed, not accepted").
It is a reproducibility checkpoint, not a baseline of an accepted phase, and it approves no architecture decision.

The review documents docs/35, docs/36 and docs/37 (`dc9b84e`) are accepted by the owner.

## 2. Decisions

| # | Subject | Decision | Conditions and corrections by the owner |
|---|---|---|---|
| **D1** | Acceptance basis | **approved, option (a)**: the forty criteria of `AIX_v2_pe_1p4.md` govern | the twenty criteria of docs/29 are retained as the verification record of the Product Architecture Independence addendum. The eighteen seeded-bug categories remain mandatory. The traceability matrix (docs/36) is maintained throughout the closure. An approved waiver is recorded as an owner-approved scope amendment and is never counted as implemented functionality |
| **D2** | Reset contract | **approved, option (a)**: a per-port quiescence / flush handshake, with a hardware-owned epoch as a secondary protection | section 3 |
| **D3** | Commit order | **approved with modifications**: option (a), with corrected semantics | section 4 |
| **D4** | Illegal requests | **approved, option (a)**: explicit refusal at acceptance with no memory side effect, in a new versioned contract | section 5 |
| **D5** | Partial final words in DMA-IN | **approved, option (b)**: byte-preserving masked writes | section 6 |
| **D6** | Region ownership | **approved, option (a)** for the closure: configurable per-port address windows validated at acceptance | section 7 |
| **D7** | Optional optimisation | **approved**: a bounded investigation of O1 and O2 | section 8 |
| **D8** | Scope amendments and waivers | **approved with conditions** | section 9 |

## 3. D2: requirements on the reset contract

1. Independent PE, L1 and port reset behaviour is defined.
2. A surviving L1 safely handles a resetting PE.
3. A surviving PE safely handles an L1 reset.
4. Other L1 ports remain operational during a single-port flush.
5. No new transaction is issued until the relevant flush has completed.
6. Flush completion establishes that no old transaction can afterwards be mistaken for a new one.
7. Epoch wraparound and identifier reuse are safe.
8. Already committed writes remain intact.
9. Uncommitted writes may be cancelled according to the contract.
10. Reset recovery does not depend on a resetting client consuming pending responses or acknowledgments.
11. The flush protocol itself is verified for forward progress under explicit service assumptions.
12. Increasing the epoch width alone is not an acceptable solution.
13. Terminal outcomes are defined for descriptors cancelled by a reset, including how reset-aborted transactions are accounted for
    when their original issuer is itself reset.

## 4. D3: the corrected commit-order semantics

Out-of-order physical write commits across banks are allowed. The required ordering of conflicting accesses and the per-bank ordering
contract are preserved. No global stream-order physical commit is imposed. And:

1. A physically committed word is visible according to the SRAM and memory-ordering contract.
2. Descriptor completion guarantees that all required destination writes have committed.
3. Consumer dependency release occurs only after descriptor completion in this phase.
4. A descriptor is not an atomic memory transaction.
5. A reset during a descriptor preserves already committed writes and cancels uncommitted writes.
6. The destination range is **not** classified as undefined merely because the descriptor was interrupted.
7. Consumers must not access an incomplete destination in violation of the ownership and dependency contract.

**Correction to docs/35 and docs/37.** docs/37 (D3, option (a)) proposed "no visibility before the acknowledgment" and "contents
after a reset inside a request undefined for that request's range". Both wordings are withdrawn. It is not claimed that memory is
physically invisible before the acknowledgment: a committed word is in the bank and a read returns it. What the contract gives is
the distinction between **physical memory visibility** (per word, at the bank write) and **permission for a dependent consumer to
access the memory** (per descriptor, at completion). After an interrupted descriptor each word of its range holds either its old or
its new contents, whole, with every committed word intact.

Partial dependency release, progress tokens and sub-descriptor completion are future extensions and are not part of the closure.

## 5. D4: what an illegal request must not do

Enter a bank execution queue; generate an SRAM access; wrap an address; modify memory; leak credits or reservations; generate a
successful completion; leave a dependent transaction waiting indefinitely. It receives an explicit refusal outcome. Requests are
validated in both the DMA controllers and the L1 port interface, with overflow-safe address-range calculations. Execution-time errors
unrelated to descriptor validation may stay outside the supported hardware scope if the limitation is documented.

## 6. D5: partial final words

Bytes outside the requested transfer range remain unchanged. The imported `l0_dma.v` is preserved; a new DMA-IN write engine (or a
compatible successor) carries the byte mask. Historical configurations keep their original semantics. Mask propagation is verified
from the descriptor through the complete L1-to-L0 path, with adversarial tests in which the unrelated destination bytes are nonzero.

## 7. D6: address windows

Configurable per port, validated at acceptance. No mandatory static half-capacity reservation for the external port. Overlapping
windows are allowed where legal. A window is access containment, not region ownership or dependency enforcement. Reconfiguration is
safe with respect to outstanding transactions, preferably restricted to quiescent ports. Full region ownership, release events and
dependency-aware allocation remain PE-1.5 work.

## 8. D7: thresholds for the optional investigation

Preferred adoption thresholds (not reasons to discard a valid Pareto alternative):

| Measure | Threshold |
|---|---|
| Functional regressions | zero |
| Regressions in applicable established formal properties | zero |
| Sustained throughput degradation | at most 2 % |
| Geometric-mean execution-cycle regression | at most 1 % |
| Individual workload execution-cycle regression | at most 3 % |
| Gain | at least 25 % less generic logic in the block, or at least 20 % less structural critical-path depth |

Candidates with a meaningful area / performance trade-off are kept as separately identified alternatives. Comparisons are at
equivalent functionality, payload capacity, physical interface width and verification obligations, and account for added storage,
pipeline stages and latency. No required function is optimised away and the reference contract is not weakened. Priority: (1)
lane-local or bank-local storage; (2) elimination of generalized multi-position payload multiplexers; (3) decoupling the write
channel's refill from the current bank grant; (4) registered or precomputed lane allocation; (5) lightweight bounded arbitration. No
unbounded optimisation loop. If no candidate gives a meaningful improvement the reference stays and the negative result is
documented.

## 9. D8: owner-approved scope amendments

These are **not implemented and not evaluated**. They are recorded as deferred design points and must never be reported as validated
capabilities or counted towards a criterion.

| Amendment | Original requirement | Approved | Remains |
|---|---|---|---|
| SA-1 | 128-byte L1 bank words (section 8 of the plan) | deferred | documented as unimplemented |
| SA-2 | eight-cycle SRAM read latency (section 8) | deferred | documented as unimplemented |
| SA-3 | blocked and XOR-based bank mappings (sections 8, 13.1) | deferred | documented as unimplemented; the injectivity proof of the interleaved map stays in M4 |
| SA-4 | exhaustive waveform and timeline generation (section 20) | deferred | **representative** FST waveforms, transaction traces and event timelines for critical correctness and performance scenarios are required |

**Not waived:** the independent cycle model. It must cover the closed DMA-IN and DMA-OUT paths, L1 arbitration, bank latency,
outstanding transactions, buffering, credits and destination commits, be calibrated against RTL at explicitly defined observation
boundaries, and keep an independent held-out validation.

Not asked and therefore not amended: read latency 4 (docs/36 W2 proposed to decide after the macro feasibility report; it stays a
requirement until then) and 32-byte bank words.

## 10. Verification clarifications

1. All eighteen original seeded-bug categories are completed.
2. The formal driver's process-management defect is repaired: a timed-out job terminates only its own solver processes.
3. A stand-alone SystemVerilog L1 protocol harness is added beside the C++ unit bench. The integrated C++ / SystemVerilog protocol
   differential testing is retained.
4. Full target-scale workloads need not run in both harnesses unless an original criterion requires it.
5. The mandatory inductive local-safety properties are completed; bounded end-to-end properties are documented apart.
6. No UNKNOWN result is reported as PASS.

## 11. Execution order

1. Record the approved decisions and scope amendments (this document).
2. Preserve the initial PE-1.4 implementation checkpoint (the tag of section 1).
3. Finalize the versioned reset, identity, validation, error and ordering contracts.
4. Implement M1, M2 and M3.
5. Complete M4.
6. The bounded O1 / O2 investigation.
7. Group E on the closed implementation.
8. Final acceptance and CI evidence.

M5 proceeds whenever account billing and Docker allow; mandatory correctness work does not wait for CI. Integrated closure results are
reported beside the original PE-1.4 results, never in their place. Historical baselines are not modified. No further approval is
needed between the approved packages unless a new architectural decision, a correctness conflict or a material scope expansion is
found.

## 12. Standing constraints

- The small-M results are preserved. Flexible matrix partitioning, concurrent independent small GEMMs, GEMV efficiency and multiple
  expert contexts stay P0 research topics for PE-2. The matrix engine is not modified in the closure.
- AC-40 is required: the PE-1.5 experiment plan is prepared after the closure results are available. Preparing it is authorized and
  is not the start of PE-1.5. Neither PE-1.5 nor PE-2 is implemented.
- Nothing is frozen: L1 capacity, bank organisation, physical DMA bandwidth, product architecture.
- At completion: the forty-criterion matrix updated; every approved amendment reported separately; the seeded-bug coverage matrix
  complete; the architecture evidence and Pareto alternatives; actual CI results tied to the implementation commit; the Verilator
  5.020 container revalidated when Docker is available; everything committed and pushed; the final status PASS, CONDITIONAL PASS or
  FAIL; stop for architecture review.

## 13. Progress of the closure

Kept current in docs/36 (the matrix) and in the closure log at the end of docs/37.
