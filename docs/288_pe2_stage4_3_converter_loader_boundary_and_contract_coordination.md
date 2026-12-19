# 288. PE-2 Stage 4.3: SPLIT converter and loader boundary, corrective-design comparison, and contract coordination (E4-102, content versions)

> Status: **ANALYSIS AND PROPOSALS for review** (owner, docs/285 sections 6 and 7). E2 `b1e0f11` and the candidate parameter set are unchanged. No RTL is written and nothing is run. `aix-arch` is read only, at the branch heads named in section 3.

## 1. D-2: the converter progress blocker stays separate

**Architecture boundary decision.** No new Stage 4 boundary decision for the SPLIT converter or the loader has been published in `aix-arch`:
- `main` is at `279919eb`.
- Only three Stage-4-related review branches exist. `arch/stage4-abort-reference-protection-review` (`a33a06ab`, docs/142) and `arch/content-version-granularity-assessment` (`ecfc3c1f`, docs/144) are reviews or assessments. `arch/reset-recovery-boundary-assessment` (`e2d27278`) is an assessment of reset and recovery.
- None of them decides converter arbitration or loader ownership.

So the comparison below is against the owner's criteria (docs/285 section 6) and the clarifications C-1 to C-5 proposed in docs/284 section 1. It will be re-checked when the decision is published.

**D-2 status:** a separate conditional-progress blocker. It is not closed by any safety proof, including M-11 part B, which holds the grant schedule fixed (docs/287 section 1.6).

### 1.1 Candidates

- **E2:**
  - grant `g = (want_n == 11) ? rr : want_n[1]`;
  - `rr` updated on acceptance only, sticky under CARB = 1;
  - `out_valid = {want_n[1] ∧ g, want_n[0] ∧ ¬g}`;
  - one converter bank (NCB = 1).
- **R-A, ready-aware alternation:** grant among the ELIGIBLE requests `want_n ∧ out_ready_r` (`out_ready` registered by contract), and alternate on acceptance when both are eligible.
  - **R-A1** recomputes the grant every cycle (it may withdraw an offer).
  - **R-A2** holds an offer until it is accepted or squashed, and alternates only between eligible requests at each new offer.
- **R-B, bounded stickiness:** E2's sticky rule, plus a bypass counter. After N consecutive grants to one partition while the other has an eligible request, the grant moves. R-B is also made ready-aware (as R-A) so that backpressure does not hold the bank.
- **R-C, NCB = 2:** one converter bank per partition, already implemented by the parameter (`mx_stream_p.v` lines 56, 461, 471, 497-515): `out_valid = want_n`, and partition 1 has its own bus `out1_*`.

### 1.2 Comparison

| criterion (docs/285 section 6) | E2 (CARB = 1, NCB = 1) | R-A1 | R-A2 | R-B (ready-aware) | R-C (NCB = 2) |
|---|---|---|---|---|---|
| **bounded bypass** (C-2) | **no**: a continuously requesting q keeps the bank forever | yes, N = 1 | yes, N = 1 | yes, N configurable | yes, trivially (no sharing) |
| **readiness and backpressure isolation** (C-1, C-3) | **no**: a granted q with `out_ready[q]` low blocks p for all time (both CARB values) | yes: a partition that is not ready is not eligible | yes for a new offer. An offer already held by a partition whose consumer then stops blocks the other until accepted. So **isolation holds only if held offers are bounded**: it needs a contract bound on consumer stall, or a timeout that converts R-A2 into R-A1 | as R-A1 or R-A2, according to the offer rule chosen | yes: each bank waits only for its own consumer |
| **stable or withdrawable offers** (C-4) | withdraws: q's offer falls when p requests with `rr = p` (docs/284 section 1). E2 already withdraws | withdraws (requires C-4 to permit withdrawal) | stable until accepted or squashed | either | stable: `want_n` falls only when the row is accepted or its slot is squashed |
| **normal output service** | conditional on the other partition | progress under EA-3 (own consumer ready infinitely often) | as R-A1, plus the bounded-offer premise | as R-A, with latency ≤ N grants | progress under EA-3 alone |
| **fault-cleanup service** (an older non-squashed slot ahead of the faulted one needs normal service) | **conditional on the other partition** (D-2) | inherits normal service | inherits | inherits | inherits; independent of the other partition |
| **abort cleanup preserved** (squashed rows drain without the bank: `row_fire = … ∣ (want ∧ sqd)`) | yes | yes: the squash path is outside the grant (unchanged) | yes | yes | yes |
| **area impact** (structural, no synthesis run) | — | grant logic: 2 AND gates on the requests, the same `rr` flip-flop, CARB rule fixed to alternate | R-A1 plus an offer-hold flip-flop per partition | R-A plus a ⌈log2(N + 1)⌉-bit counter and a comparator | a **second bank of C converters** (`win2f32` and scale selection per column: C = 64 instances at 64x64) and a second data path of C × 32 bits. The largest by far; physical cost not evaluated (no synthesis authorized) |
| **interface impact** | — | none (the same ports); the contract must permit withdrawal (C-4) | none; contract: held offers bounded | none | none at the RTL interface: `out1_*` already exist and are copies under NCB = 1. **The consumer side must accept two concurrent streams.** That is a system integration change |
| **candidate-parameter change** | — | the CARB value (to 0 semantics, made ready-aware) | the same | a new parameter N | NCB from 1 to 2 |
| **proof obligations it brings** | — | grant ranking lemma (each eligible request granted within one acceptance of the other); M-8 ranks | as R-A1 plus a bounded-hold lemma (under the contract's bound) | ranking with the counter as the measure | none for fairness; M-2 / M-11 re-checked for the second bus |

### 1.3 Assessment (no algorithm frozen; docs/282 section 4)

- **R-C** is the only option with progress under EA-3 alone and a stable offer stream, without contract changes on withdrawal. It costs a second converter bank and a two-stream consumer.
- **R-A1** is the smallest change. It depends on C-4 permitting withdrawal, which E2 already does in practice, so C-4 must be decided in any case.
- **R-A2** is the smallest change if the contract requires stable offers. Its backpressure isolation needs a bound on how long a held offer waits.
- **R-B** buys throughput over R-A only if back-to-back service of one partition matters. The model data of docs/56 (phase 5.2.4c) would be needed to justify it.

**Recommendation for the architecture decision:**
- Decide C-4 first.
- If withdrawal is permitted, R-A1 is the minimal corrective design.
- If withdrawal is not permitted, choose between R-A2 (with a held-offer bound in the contract) and R-C (area).

Any choice is a separate corrective release. E2 is unchanged here.

## 2. D-3: guarantees retained and proof obligations kept open

| item | class | status |
|---|---|---|
| **legal write index: `wa_row` < R** for every A write. E2 does not range-check it; `(lc·R + lrow)` with lrow ≥ R writes the other context's `bufA` row and `ea_max` | **retained guarantee** of the loader (environment), assumption `a_wrow` in every model that needs it | open at integration (OB-8); not provable in the PE |
| **destination guarantee**: a loader for partition p writes only p's rows, B1 (p = 1), and B0 (p = 0; p = 1 when shared) | retained guarantee (loader and issuer); assumptions a_pwa / a_pwb | open at integration |
| **footprint**: no write to a context reported in use (`a_use` / `b_use`) | retained guarantee (loader) | open at integration |
| **PE interlock completeness**: every context being read is reported in use, in the same cycle | **PE proof obligation** | NOT ESTABLISHED (`s42_ilk` step failed at 4x4 and 16x16, timed out at 64x64); plan in docs/287 section 6 (ILK-0, needs a decision) |
| **local decode correctness**: a write changes only its addressed entry and its block maximum | PE proof obligation | NOT ESTABLISHED; plan docs/287 section 6 (I-2) |
| **prevention of unintended state updates** (the other partition's lifecycle) | PE proof obligation | NOT ESTABLISHED (`s42_m11u*` timed out); plan docs/287 section 1 |

No new runtime ABI and no synchronous resource-manager query are introduced. A PE-side footprint guard, refusing a write to an in-use context, remains an option for a corrective release (docs/284 section 2). It would not enforce destination ownership.

## 3. E4-102 (`aix-arch` docs/142, Clarification 1, PROPOSED) against AM-31

**Sources:**
- `aix-arch` branch `arch/stage4-abort-reference-protection-review` at `a33a06ab`, docs/142 section 5. Its status: "not in force until approved". Revision 3 (`docs/139` at `4f6c7f9b`) is immutable.
- AM-31: docs/275 section 3, mapped in docs/276 section 2, implemented in E2 `b1e0f11`.

**Rule kept:** revision 3's text is not reinterpreted. E4-102 is not treated as in force. Where E4-102 and AM-31 differ, the difference is stated, and the decision is left to the owners.

| aspect | E4-102 (proposed) | AM-31 (E2) | relation |
|---|---|---|---|
| trigger | a persistent product is aborted (E4-62) | a persistent product aborted while LIVE or FINAL, **or faulted** | AM-31 ⊇ E4-102 in trigger. For a faulted product, E4-102 states it adds nothing (protected by E4-89 / E4-64 via the held ERROR); AM-31 likewise relies on the held ERROR there |
| what is refused | reference WRITE, COMMIT and CLEAR of that partition | WRITE, COMMIT and CLEAR of the partition; no reference-using start can be accepted (configuration EMPTY) | the same three actions. The start rule follows from EMPTY in both (E4-37) |
| window start | the abort | the abort | equal |
| **window end** | when no work of the aborted product that could still read the reference configuration remains: "a term of one of its accepted blocks neither accumulated nor squashed" | when every **squashed slot** of the product has been released (drained, `rpr` cleared) | **possibly different.** A squashed slot is released only after its run-out has drained. Whether E4-102's "squashed term" means a term discarded without reading references, or any term of a squashed slot, decides the comparison. Under the first reading E2's window ends no earlier than E4-102's. It may end later: the slot's rows still drain after its last term has passed the cells. Under the second reading, E4-102's window would end at the abort itself, and E4-102 would not protect the run-out terms it was written for (docs/142 section 1). **Open interpretation question RPI-A to the architecture owner** |
| refusal after E4-102's window but before AM-31's | — | refused | if the windows differ, E2 refuses a configuration action that E4 r3 + Clarification 1 might require to be accepted. Whether r3 requires acceptance in that interval is a question about r3's own clauses (E4-62 with E4-18). **It is not answered here by reinterpretation**: open question RPI-B |
| indication | no new state or indication; the end is observable through the existing indication that aborted work has gone | no externally visible state added; refusal is the existing indication | consistent |
| SPLIT | per partition; the other partition unaffected | partition-local | equal |
| standalone single jobs | unchanged (Stage 3 behaviour; E4-92 / E4-94) | unchanged | equal |
| evidence on E2 | — | AM-31 lifecycle lines (`e2_lc2`, 3 sizes), the independent ghost `gh_am31*` (`s41_gh4`, 3 sizes), Stage 4.1 simulation S41-LIFE | applies to AM-31 as implemented. It is evidence for E4-102 conformance only for the part of the windows that coincides |

**Conclusion:**
- E2 meets E4-102's refusal requirement over E4-102's window under the reading "squashed term = discarded without reading references", because AM-31's window contains it.
- Conformance at the end of the window, and the treatment of the interval between the two window ends, are open (RPI-A, RPI-B).
- Nothing in E2 or in AM-31 is changed. E4-102 is recorded as proposed, not in force.

## 4. Content versions (`aix-arch` docs/144 CVH-P2)

**Confirmed for E2 and the Stage 4, 4.1, 4.2 and 4.3 evidence:**

| PE identifier | what it is | used as a tensor content version? |
|---|---|---|
| operand-buffer context (`pac`, `pbc`, `lc_`, `xc`, `y0c`, `y1c`: one bit per buffer) | which of two physical buffer contexts a job reads or a loader writes | **no**. It selects storage. The interlock `a_use` / `b_use` reports it in use. No check compares it across time as a content identity |
| job tag `ptag` / `stag`, product tag `prtag` | output ordering and the product's local tag on the result stream | no. They label results, not operand contents |
| slot index (`wsl`, `dsl`, `psl`) | the result slot of a job | no |
| snapshot `sea` / `seb` | a copy of the block maxima at launch | no. A copy of values, not a version |
| L1 generation and entry | not present in E2 or in any Stage 4 model. The PE-1.5 L1 ownership RTL (`rtl/`, pinned, not part of the Stage 4 candidate) has a generation field (docs/184 section 1) | no. docs/184 itself records that the generation "wraps inside a product; not usable for reference identity" (its section 4 comparison table). No Stage 4 mechanism, model or check reads it |

- No Stage 4 or later evidence depends on content-version granularity.
- The reference binding of Stage 4 is a per-partition configuration (WRITE / COMMIT / CLEAR, protected while in use). It is not a version check.
- No reference producer, runtime ABI or physical authorization implementation is introduced (docs/285 section 7).
