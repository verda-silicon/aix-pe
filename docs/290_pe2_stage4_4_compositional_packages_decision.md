# 290. Owner's decision: PE-2 Stage 4.4 compositional verification packages, plans and converter correction (record)

Recorded before any work under it. Work only in `aix-pe`, from `pe2/stage4.3` at `11a65f03`. E2 `b1e0f11` unchanged. **Stage 4 remains not fully accepted.** No Stage 5.

## 1. Evidence disposition
- **Accepted:** the Amendment 13 head lemma at all three sizes.
- **Accepted as scoped lemma evidence:** the 4x4 and 16x16 per-cell base/step results. The inconclusive 4x4 negative control is explicitly retained.
- **Not declared:** complete M-5 acceptance.
- **Open:** the 64x64 chain/cell obligation and finalization equality.
- **No timed-out check is rerun.**

## 2. Released compositional verification packages (from docs/287)
Each package is subject to model review and explicit preregistration.

| allocation | package | ceiling (s) |
|---|---|---|
| MA-8 | M-11 4x4 components and A-1 | 290 |
| MA-1 | M-2 4x4 L1b / L3 / O | 150 |
| MA-6 | M-6 selected derivation, frame and association checks | 180 |
| MA-3 | M-7 16x16 | 130 |
| MA-7 | M-8 4x4 groups | 220 |
| **total** | | **970**, charged only to the named existing allocations |

**Limits and order:**
- No transfers and no automatic retries.
- An independent non-author review of each actual model is required before execution.
- Prioritize the foundational drain-timing and accounting dependencies.
- A failed prerequisite blocks its dependent checks, not unrelated allocations.

**Specific requirements:**
- **M-11:**
  - Do not assume equality of an output that is itself part of the desired conclusion.
  - Distinguish externally controlled grant schedules from proved offer and data equality.
- **M8-T:**
  - Identify the exact lemma connecting the last required contribution to final row availability.
  - A first-term arrival statement alone is not sufficient for final accumulated-K equality.

## 3. Plans formulated, not executed
- **64x64 M-5:**
  - Develop a symbolic-cell or row/column compositional route.
  - Address cross-entry reads, ghost correspondence, stale terms, reset, abort and every accepted block transition.
- **ILK-0:**
  - It is approved as a direction for a separate reachability lemma, not as a new environment assumption.
  - Register it as a strengthening proposed after the earlier failure. Prove it independently before using it.
  - Retain all failed interlock records.
- **Allocations:** prepare exact allocations for ILK-0, I-1, I-2 and the M-5 64x64 reformulation for subsequent authorization. Do not spend them now.

## 4. Converter progress correction
- Read Architecture docs/152 at `4bfe18a4` and the subsequent clarification.
- **Required interface direction:** stable ready/valid. No withdrawal and no data change of an unaccepted offer, except in the approved local abort and reset cases.
- Backpressure isolation must not be solved by requiring the other consumer to become ready.
- **Designs to compare:**
  - a ready-aware shared converter with per-partition output holding stages;
  - bounded sticky arbitration with equivalent holding capacity;
  - NCB = 2 dedicated conversion.
- Prefer the shared-converter buffered design if it satisfies the contract.
- **Comparisons to provide:** state, storage, latency, throughput, flush/abort, stall and proof impact.
- No functional RTL change and no synthesis.
- Keep grant-count bounds, enabled-cycle bounds and wall-clock assumptions separate.

## 5. E4-102 correspondence
- Use Architecture docs/152, which approves E4-102. Request the explicit RPI-A / RPI-B interpretation supplement.
- A slot's squash mark alone is not proof that no residual reference read can occur.
- Preserve AM-31, and verify reference protection through safe retirement.
- Standalone jobs remain unchanged.

## 6. Submission
- **Update:** the criterion matrix, the dependency graph, the candidate applicability matrix and the immutable execution ledger.
- **Not allowed:** simulation, synthesis, second solver, tool installation, parameter change, merge, remote CI or Stage 5.
- **Then:** commit and push the scoped Stage 4.4 evidence and design assessment, and stop for acceptance.
