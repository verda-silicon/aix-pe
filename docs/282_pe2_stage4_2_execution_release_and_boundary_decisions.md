# 282. Owner's decision: PE Stage 4.2 Execution Release and Architecture Boundary Decisions (record)

Recorded before any work under it. Repository ownership: `verda-silicon/aix-pe` only; every sibling repository is read-only.

Starting revisions: main `1f3cb3d`; Stage 4.2 submission `2be0c0f`; functional candidate E2 `b1e0f11`. Evidence and plans: docs/279, docs/280, docs/281.

## 1. Acceptance disposition
- **Accepted:** the E2 counter-level K-accounting reproof at 4x4, 16x16 and 64x64; the six reached covers and the discriminating negative control, within their demonstrated scope; the corrected relation negative-control applicability to the established 4x4 relation proof.
- **Keep distinct:** controller-level accepted K accounting; per-cell accumulated contribution accounting; global logical operand-slice identity. Per-cell accounting is not claimed from the counter-level proof.
- **M-5 and M-11 remain mandatory and open. Stage 4 remains not fully accepted.**

## 2. Revised execution allocation
- **Approved:** the 4,895 solver-seconds of docs/281 section 3, subject to the contract decisions below.
- **Each new model needs an independent review before its first execution.** A model inconsistent with these decisions is revised and preregistered before execution.
- **Ceilings:** cumulative 10,393 s; consumed 2,449.8 s; remaining before this release 7,942.2 s; approved 4,895 s; **unallocated reserve 3,048.2 s** (not released). At most 300 s per check.
- **No** automatic retry, transfer or expansion of allocations.
- **No new simulation** under this release; the remaining simulation allocation is preserved separately.
- **No** synthesis, second solver or remote CI.

## 3. R-6 findings
- docs/280 is preserved as the historical rejected formulation; all R-6 findings and dispositions are preserved.
- Do not assume equality of implementation-specific snapshot memories that ENG-R and ENG-P populate differently.
- Do not align asynchronous aborts by wall-clock cycle when the executions are at different logical product states.
- Each strengthened induction assertion is independently established or justified by the approved interface contract.

## 4. Shared converter progress (D-2)
- The sticky-converter starvation is classified as a **separate conditional-progress blocker**.
- Shared-resource timing interference is allowed. **Indefinite starvation of a continuously eligible request solely because the other partition remains active is not accepted as the default SPLIT contract.** Do not assume the other partition eventually stops submitting work.
- **Distinguish:** normal output service; fault-cleanup service; abort cleanup; external output backpressure; internal arbitration; request eligibility.
- Preserve the static evidence. Submit the smallest architecture clarification and corrective implementation proposal. **No production RTL change in this release.** Do not freeze a specific arbitration algorithm. The blocker is not closed by an M-11 safety proof.

## 5. Shared B0 and loader ownership (D-3)
- **Responsibility matrix required.** The system resource manager and issuer own global physical authorization. The loader owns authorized destination selection and write footprints. The PE owns correct local partition decoding and prevention of unintended cross-partition state updates.
- For conflicting writes to locally observable active-reader state: identify the applicable local guard or an explicitly established interface interlock. Where the PE lacks the information, identify the precise upstream guarantee and its owner.
- Do not silently assume all loader accesses are safe. **Separate:** valid environment assumptions; local RTL enforcement; proved invariants; future integration obligations.
- No claim of unconditional system isolation from an assumption-dependent PE proof. Preserve the existing system resource-manager boundary. **No new runtime ABI and no synchronous resource-manager query requirement.** Additional local enforcement, if necessary, is a separate corrective request.

## 6. M-2 correspondence scope (D-5)
- **M-2 requires observable output-data correspondence**, not control correspondence alone. The existing control and launch-data results are partial evidence.
- A **non-circular compositional argument** covers: acceptance and refusal; operand association; reference and scale association; local arithmetic; applicable contribution accounting; final accumulator state; finalization; observable result data; fault and completion status.
- Not required: equality of implementation-specific snapshot storage; cycle-by-cycle equivalence where legitimate timing differences exist. A complete compositional argument may replace a monolithic output miter.
- Keep distinct: accumulator tuple correctness; established converter-domain correspondence; Stage 5 full-width converter obligations. Stage 4 is not expanded into Stage 5.

## 7. M-5 accumulation safety
- Mandatory. The approved exact W56 bound is used.
- Establish every applicable premise on E2: per-cell contribution accounting, initialization, magnitude, product association, absence of duplicate or stale contributions, structural correspondence. Controller counters do not substitute for cell-level accounting.
- No permanent overflow checker; no change of accumulator width.

## 8. M-11 partition independence (D-4)
- Open at larger sizes until the segment-by-segment induction is formulated, reviewed and preregistered.
- **Two parts:** A. normal transaction non-interference at equivalent logical transaction boundaries (the observed partition's legal transaction sequence held fixed while the other partition's activity varies); B. abort and fault isolation under arbitrary legal event timing (affected lifecycle events cannot contaminate the other partition's protected architectural state). Identical aborted-product state is not required when aborts occur at different logical progress points.
- Preserve the reference-protection, accumulator, result, fault and retirement obligations. Include the shared-buffer ownership assumptions explicitly.
- No permanent blocking for vacuous safety; progression covers are not universal fairness proofs. Shared-converter progress is separate from architectural-state non-interference.
- **Unformulated larger-size jobs are not authorized merely by the aggregate solver allocation.**

## 9. M-8 conditional progress (D-6)
- Progress is defined per cleanup obligation: eventual safe draining or retirement of the applicable squashed slots under explicit environment and arbitration assumptions; reference protection clears when the retirement and lifecycle conditions permit; no stale architectural effects and no duplicate release.
- **Not required:** the whole partition becoming quiescent while unrelated legal work keeps arriving; a global bound on new acceptances.
- Establish that new work cannot indefinitely extend an earlier product's cleanup obligation through incorrect accounting or identity reuse. Preserve explicit quiescence requirements for operations that need quiescence. Identify shared-converter fairness as an unresolved premise where it applies.

## 10. Evidence integrity
Preserve the runner validation, errata E-4 to E-6, historical logs and non-author reviews. Exact candidate, model, property and negative-control correspondence. Full logs and time accounting. Stop affected jobs on runner defects. Timeouts, covers or unsupported assumptions are never proofs.

## 11. Submission
Revised contract-decision record; reviewed model inventory; execution ledger; E2 evidence-applicability matrix; M-2 output-correspondence closure status; M-5 arithmetic-premise matrix; M-8 conditional-progress status; M-11 safety and isolation results; larger-size induction proposal; shared-converter progress blocker; shared-buffer ownership responsibility matrix; any required separate corrective RTL release; updated mandatory-criterion matrix.

Keep E2 unchanged. Commit and push the Stage 4.2 review branch. **Stop for acceptance review.** No merge into main; Stage 4 not declared accepted; no Stage 5 or Architecture B adoption.
