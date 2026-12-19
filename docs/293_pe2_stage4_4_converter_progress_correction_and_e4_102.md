# 293. PE-2 Stage 4.4: converter progress correction (design assessment) and E4-102 correspondence

> Status: **DESIGN ASSESSMENT for review** (owner, docs/290 sections 4 and 5). No RTL is written, no parameter is changed, nothing is synthesized and nothing is run. E2 `b1e0f11` is unchanged. Architecture source: `aix-arch` docs/152 at `4bfe18a4` (branch `arch/stage4-split-progress-and-abort-protection`). It approves E4-102 and proposes Clarification 2 (E4-103 to E4-108). **The subsequent clarification named by the owner has not been published:** the branch head is still `4bfe18a4`. This assessment will be re-checked when it appears. The structural counts below are at 64x64 (C = 64, RW = 6, TW = 10) and are not synthesis results.

## 1. The contract direction

**Stable ready/valid (E4-106 as written, SPC-D1).**
- An offered row stays offered, with unchanged content, until accepted.
- It is withdrawn only by an abort or reset of its own partition.

**The other clauses:**
- **Eligibility (E4-103):** the partition has an offerable row and its own consumer is ready.
- **Bounded bypass (E4-104):** N ≥ 1 rows of the other partition at most.
- **Backpressure isolation (E4-105):** a partition whose consumer is not ready holds no shared resource against the other partition.
- **Three service obligations (E4-107):** normal output, fault cleanup and abort cleanup, each separate.

Backpressure isolation must not be achieved by requiring the other consumer to become ready (docs/290 section 4). E2 meets none of these: SPC-1 and SPC-3 of docs/152, and docs/284 section 1.

**Why a holding stage is needed with a shared converter.**
- Suppose q's converted row is offered and q's consumer is not ready. Isolation requires the shared converter to serve p, and stability requires q's offer to stay unchanged.
- In E2 the offered data is combinational from the converter, so serving p changes q's offered data.
- Some state must therefore hold q's converted row. docs/152 section 3.3 states the same.

## 2. Designs compared

**HS-A: shared converter with per-partition output holding stages (preferred).**
- Each partition p has a holding stage HS_p: valid, `C × 32` bits of data, row, tag, last, slot.
- The converter (unchanged: one bank of C `win2f32`) converts a row of p only when HS_p can take it: HS_p is empty, or its row is being accepted this cycle.
- Arbitration is among partitions with a final, non-squashed row and room in their own holding stage, alternating (N = 1) when both qualify.
- The external offer of p is HS_p (valid, data and tags straight from registers), so it is stable until p's consumer accepts it.
- **Skid variant:** when HS_p is empty, the converted row may also be presented combinationally in the same cycle (bypass). If it is not accepted, it is captured into HS_p at the end of that cycle, with the same content. Bypass adds no latency and keeps stability.

**HS-B: bounded sticky arbitration with equivalent holding capacity.**
- The same holding stages as HS-A.
- The grant stays with the last served partition for up to N consecutive conversions while the other qualifies; a ⌈log2(N + 1)⌉-bit counter enforces the bound.

**NCB-2: dedicated conversion.**
- One converter bank per partition (`NCB = 2`, already implemented in E2: `out_valid = want_n`, partition 1 on `out1_*`).
- **This is a candidate-parameter change, which this release does not make.** It is compared only.

| criterion | HS-A (preferred) | HS-B | NCB-2 |
|---|---|---|---|
| **added state** | 2 × (1 + 2,048 + 6 + 10 + 1 + 1) = **4,134 flip-flops**; arbiter: the existing `rr` bit | 4,134 + ⌈log2(N + 1)⌉ (N = 4: 3 bits) | none for holding. A second bank of 64 converters (`win2f32` + scale selection) and a second 2,048-bit result bus (combinational) |
| **storage choice** | post-conversion (32 bits per column). Pre-conversion would be W56 + 11-bit scale + 3 flags = 70 bits per column, 2.2 times more | same | — |
| **latency** | +0 with the skid bypass; +1 cycle if HS is registered only | same | +0 |
| **throughput** | one row per cycle in total (as E2 under NCB = 1); one row per cycle per partition when the other is idle | same | up to two rows per cycle |
| **stable offer (E4-106)** | yes, by construction (registered HS; skid capture keeps content) | yes | yes for `out_valid`: `want_n` falls only at acceptance or squash. **Data stability is an obligation:** the offered data is combinational from the cells of the draining row, so it needs "a final undrained row's cells do not change". M8-L plus `m8_x` give the term side; the value side is M-4 |
| **bounded bypass (E4-104)** | **grant-count bound:** while p qualifies continuously, at most N = 1 conversion of q precedes p's | at most N conversions of q | trivially 0 (no sharing) |
| **backpressure isolation (E4-105)** | yes. q's consumer not ready leaves HS_q full, so q does not qualify and the converter serves p. **No requirement on q's consumer** | yes | yes |
| **normal service (E4-107 (1))** | p's row is converted within N + 1 conversion opportunities after p qualifies, and accepted when p's own consumer is ready | within N + 1 | under p's own consumer only |
| **fault-cleanup service (E4-107 (2))** | older non-squashed rows ahead of the faulted slot are normal service, so they inherit the bound | inherits | inherits |
| **abort cleanup (E4-107 (3)) and flush** | unchanged: squashed rows drain without the converter. **An abort of p also clears HS_p** (the approved local withdrawal, E4-106). An abort of q leaves HS_p alone. A mode change requires HS empty (nothing in flight, E4-66) | same | unchanged |
| **stall** | conversion does not depend on the array enable (`want` reads no stall). The holding stage releases the drained row earlier (the row's ownership bit clears at conversion), which can only reduce row conflicts | same | unchanged |
| **interface impact** | none on ports. The result stream becomes stable (the contract change E4-106 asks for) | none | a consumer of two concurrent result streams (`out1_*`) |
| **proof impact** | **M-2:** standalone single jobs in FULL see an unchanged sequence with skid bypass and no other partition. Cycle equality with ENG-R holds if the bypass is taken whenever HS is empty and the consumer is ready, and otherwise holds as stream equivalence: a contract question for E4-92 / E4-94. **M-11:** HS_p is P-owned state, and the converter is stateless apart from `rr`, which helps part B. **M-8:** the grant-ranking lemma is a one-bit alternation. **New obligations:** HS correctness (content = conversion at capture), stability, the clear on abort | as HS-A, with the counter as ranking measure | M-2 unchanged for FULL. Converter isolation is trivial. Data stability of the offered row needs proof. Parameter change and area |
| **E4-102 interaction** | references are read at conversion (the scale). For squashed rows there is no conversion and no read; for a normal row the read happens before the HS capture. The protection window ends at the slot's last row (`rret`), unaffected | same | same |

**Three bounds, kept separate (docs/290 section 4):**

| bound | HS-A | HS-B | NCB-2 |
|---|---|---|---|
| **grant-count** (conversions of the other partition while p qualifies) | ≤ 1 | ≤ N | 0 |
| **enabled-cycle** (array-enabled cycles) | not involved: conversion and output do not depend on the array enable. The row becoming final does: E2's countdown counts enabled cycles (`scd`, `sel`), so finality is bounded in **enabled cycles of p** | same | same |
| **wall-clock assumption** | p's progress assumes only p's own consumer is ready infinitely often (EA-3 for p) and p's array enabled infinitely often (EA-1 for p). **Nothing about q** | same | same |

**Recommendation.**
- **HS-A with skid bypass** satisfies E4-103 to E4-107 with N = 1. It keeps one converter bank and needs no parameter change.
- **HS-B** adds a counter with no throughput benefit in E2: switching partitions costs nothing, because the converter is combinational.
- **NCB-2** avoids the holding stages, but doubles the converters and needs a two-stream consumer.

**Required for HS-A** (a corrective release, separately authorized):
- RTL for the holding stages, the qualify-and-alternate grant and the clear on abort;
- E4-103's "consumer ready" mapped to "room in HS_p" at the engine boundary;
- the M-2 single-job timing question decided;
- proofs:
  - HS content and stability;
  - the grant ranking (N = 1);
  - E4-107 (1)/(2) via M-8 ranks with EA-1 and EA-3 of p only;
  - M-11 re-run with HS_p in P's state.

## 3. E4-102 correspondence (docs/152 approves E4-102)

**Request to the architecture owner:** the explicit interpretation supplement for RPI-A and RPI-B (docs/288 section 3).
- **RPI-A:** whether a "squashed" term means one discarded without reading references, or any term of a squashed slot.
- **RPI-B:** whether a reference action between E4-102's window end and AM-31's window end must be accepted.

docs/152 section 4 reads AM-31 as conservative: its window ends "not earlier than the last term that could read the references". That is a static reading. **It is not evidence, and this assessment does not treat it as evidence.**

**A squash mark is not proof of no residual read.**
- E2 sets `sq` on the aborted product's slot at the abort.
- The head is not stopped (`hv` is not cleared by an abort). The remaining terms of the aborted block keep entering the row chain, and each reads `rra` / `rrb` at the row input when its job uses references (`xu`, mx_stream_p.v line 407).
- The column-chain tops read `rrb` similarly (lines 435 to 437).
- So residual reference reads do occur after the squash mark. They end when the last term of the block has entered the last row of the job (and the last column top).

**Safe retirement, as an obligation.**
- AM-31 clears `rpr` at `rret`: the last row of the squashed slot fires, which is after that row is final (`want` needs `scd = 0` and `dr ≤ sel`).
- By the M8-L lemma, a final row has had the block's last term pass every one of its cells, so every row input of that term was read earlier.
- Hence `rret` comes after the last residual read. That is the property to verify. It is **VR-1** (docs/292 section 3): while any row-chain stage or column top holds a valid reference-using token of the aborted slot, `rpr` is set.
- VR-1 depends on M8-L (this release, 4x4) and is planned, not run.

**Preserved:**
- AM-31 unchanged;
- standalone jobs unchanged (RPX-9: nothing adopted);
- faulted products protected by the held ERROR;
- E4-102 per partition.

E2 is not changed.
