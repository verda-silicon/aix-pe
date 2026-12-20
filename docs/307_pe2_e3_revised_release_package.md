# 307. PE-2 E3 corrective release, revised: D-HS, D-K′ and D-CLEAN, reconciled with Architecture CLR, PLS and KXI. PROPOSAL, not authorized

> Status: **PROPOSED revised isolated release** (owner, docs/304 section 3). It supersedes docs/302 where they differ; docs/302 stays as history.
> - Architecture source, read with `git show` at aix-arch `9e49b72f`: `docs/159` CLR-1 to CLR-7, PLS-1 to PLS-7, KXI-1 to KXI-7; `docs/160` XOM-22, XOM-42, XOM-44, XOM-51, XOM-52. BRA-1 to BRA-16 and MTX-1 to MTX-5 (`docs/157` at `ce05a3e0`) are preserved without change.
> - **No E3 implementation exists and none is authorized.** E2 `b1e0f11` is immutable. Nothing was built, simulated, synthesized or solved for this document.
> - The only source file of this package is the **D-K′ intermediate source candidate** (section 3.6), written after the review of its shape domain and refusal semantics (R-14, docs/308 section 6 and section 3.7 here). It is **not built, simulated or formally executed**.
> - The M-2 criterion amendment is docs/308. The evidence-transfer matrix, the verification sequence and the budget are docs/309.

## 1. Release content

**E3** is an isolated copy of E2 with exactly three deltas. Nothing else changes: products, references, the launch check, the interlock, the arithmetic (`mx_cell`, `win2f32` unchanged) and the converter datapath.

| delta | content | status |
|---|---|---|
| **D-K′** | local, overflow-safe validation of the whole legal PE shape (m, k, n) on every engine start; refusal, atomic, the other partition unaffected | **specified and reviewed; intermediate source candidate written, not built** (section 3) |
| **D-HS** | HS-A output path: per-partition holding stage, skid bypass, bounded arbitration, stable row identity and data, ownership and retirement driven by external acceptance | **design proposal** (section 4) |
| **D-CLEAN** | bounded abort and fault cleanup under the Architecture stall contract: DO-A by a squash-only run-through; DO-F reconciled | **design proposal** (section 5); one Architecture question (CL-3) |

**Integration order:** D-K′ alone first (an E2 + D-K′ intermediate, KL-1 to KL-4), then D-HS, then D-CLEAN (docs/309).

## 2. Reconciliation with docs/159

| item | Architecture decision | E3 response | where |
|---|---|---|---|
| CLR-1 | MTX-1 to MTX-5 confirmed | taken as the controlling M-2 reading | docs/308 |
| CLR-2 | cycle identity with ENG-R in FULL and in uncontended SPLIT, failed launches included | retained as M-2 unchanged on those sequences (M2-C); D-HS is designed for it (section 4.3); D-K′ adds no cycle on legal shapes (KXI-5). **D-CLEAN conflicts on one sequence class** (section 5.4) | sections 4.3, 5.4; docs/308 section 3 |
| CLR-3 | contention cycle defined over rows ENG-R also has; X-6 restriction stated with it or shown equivalent | adopted as `fin[0] && fin[1]` over every row of every valid slot (not ENG-R's `want_n = 11`, R-14 A1); "excepted" defined on ENG-R's run; engine independence is the conditional obligation X-6a | docs/308 section 2 |
| CLR-4 | only TD-1, TD-2, timing only | M2-A1 (2) is CLR-4's literal list; further consequences (2a) claimed by nothing, CL-1b | docs/308 section 4 (2), (2a) |
| CLR-5 | numerical and transaction identity never relaxed | M2-A1 (1), every cycle | docs/308 section 4 (1) |
| CLR-6 | PE records a narrow M-2 amendment, non-author reviewed | M2-A1, review R-14 | docs/308 |
| CLR-7 | no amendment by implication | M-2 stays OPEN and unamended until the owner records M2-A1 | docs/308 status |
| PLS-1 | `stall[p]` is partition-local, not SBD-1 | adopted; no engine-wide stall exists in E3 | section 6 |
| PLS-2 | finality in p-enabled cycles; service in engine-enabled cycles | PR-1 / PR-2 (service) and PR-3 (finality) kept apart | section 6 |
| PLS-3 | no waiver of E4-104 by any stall or q's backpressure | D-HS: conversion, capture, offer and acceptance read no `stall`, no `conflict` and no `out_ready[q]` | section 4.2 |
| PLS-4 | abort cleanup depends on `stall[p]` in E2/HS-A: DO-A or G-A required | **DO-A by SQR** (section 5.2) | section 5 |
| PLS-5 | fault cleanup: DO-F or G-F | **DO-F met by SQR**, bound stated from the point the older rows are offerable | section 5.3 |
| PLS-6 | the PE owner names the driver and meaning of `stall[p]` | named (section 5.5), for confirmation | section 5.5 |
| PLS-7 | no unreviewed progress exception; conditional proofs reported as conditional | every progress statement in section 6 is unconditional in `stall` or names its measure | section 6 |
| KXI-1 | IO-K kept upstream, not closed | not claimed | section 3.5 |
| KXI-2 | every start accepted only if `1 ≤ k ≤ KMAX`, whole presented field, no wrap | D-K′ ⊇ KXI-2 (also m and n) | section 3.1 |
| KXI-3 | refusal at presentation, not a fault, no ERROR | D-K′ refusal | section 3.2 |
| KXI-4 | atomicity, other partition unaffected | section 3.3 | section 3.3 |
| KXI-5 | no legal behaviour changes | section 3.4 | section 3.4 |
| KXI-6 | illegal shapes outside the M-2 domain | KL-1 (legal identity) and KL-2 (illegal refusal) evidenced separately | section 3.5 |
| KXI-7 | V-a to V-d | KL-2 (V-a, V-b), KL-1 (V-c), KL-3 (V-d) | section 3.5 |

## 3. D-K′: whole-shape local legality

### 3.1 Shape domain (exact)

A start of partition p, presented with the mode request `mode_req`, has a **legal PE shape** when, on the whole presented fields (m: RW + 1 bits, k: KW + 1 bits, n: CW + 1 bits):

| field | legal range |
|---|---|
| m | `1 ≤ m ≤ M(p, mode_req)`, where **M = R** for p = 0 with `mode_req = 0` (or PART = 0), and **M = H = R / 2** otherwise (p = 0 in SPLIT; p = 1, which is ready only with `mode_req = 1`) |
| k | `1 ≤ k ≤ KMAX` (E2's `klen_ok`, unchanged) |
| n | `1 ≤ n ≤ C` |

- This is **exactly NA-K's domain** (`formal/pe2_s4/fc_top_p.sv` lines 40-41, `a_shape0`, `a_shape1`). So every input satisfying NA-K passes the check, and the check rejects exactly what NA-K excluded.
- **Overflow safety:** each bound is a comparison of the unextended presented field with a constant (`m != 0`, `m <= M`); no addition, subtraction or truncation to the token width. Verilog sizes the comparison to at least 32 bits with zero extension (R, H, C, KMAX are untyped parameters), so a field value above `M` (for example m = 2^(RW+1) − 1) compares as itself. **Representability is made an elaboration-time parameter check of the candidate** (review R-14 finding B2): R ≤ 2^(RW+1) − 1, C ≤ 2^(CW+1) − 1 and KMAX ≤ 2^(KW+1) − 1, refused at elaboration otherwise; it is not asserted as a property of every configuration.
- **Every start:** SINGLE, FIRST, CONT and LAST, with or without references, either partition, either mode. For reference-enabled starts the check is implied by the existing ones (COMMIT bounds `cm` by the current mode's rows; `m == cm`, `n == cn`, `mode_req == mode`; a mode change empties the configuration through `mode_flush`), and it is **kept uniform anyway**: one check on every start (KXI-2 "every engine start").

### 3.2 Refusal semantics

- `shp_ok[p]` is conjoined into `pos_ok[p]` for every position. An illegal shape makes `cfg_ok[p] = 0`.
- **A start presented to a ready partition with an illegal shape is REFUSED:** `st_refused[p]` pulses in that cycle (E2's indication for every other presentation-time refusal); nothing is accepted.
- **A start presented to a partition that is not ready** is neither accepted nor refused: unchanged E2 behaviour (E2 line 237, `st_refused = start & ready & ~cfg_ok`; E4-47), not a KXI-3 statement. KXI-3 is met because the decision is taken at presentation, before acceptance.
- **Not a fault:** no `lc_fail`, no PS_ERROR, no held ERROR, no cleanup; the product state of p is unchanged (a CONT or LAST with an illegal shape leaves a LIVE product LIVE, as E2 does for every other refused CONT/LAST).
- **Abort in the same cycle:** unchanged (`cfg_ok = ~abort & pos_ok`).

### 3.3 Atomicity and the other partition (KXI-4)

From E2's text: a start's fields are read only through `acc` and `st_refused` (E2 lines 207-237, 268-279). With `acc[p] = 0`:
- no staging (`pv`, `pm`, `pk`, `pn`, `ptag`, `pac`, `pbc`, `pu`, `ppos`, `psh`), no head, slot or token;
- **no mode change** (`mode <= mode_req` and `mode_flush` both need `acc`), hence no configuration invalidation by `mode_flush`;
- no configuration effect (`acc[cp] && uref[cp]` blocks or changes `cst` only with `acc`), no reference, K-account (`pka`, `pkt`, `prtag`) or accumulator effect, no row, no completion.
- **The other partition q:** `acc[q]` reads q's own fields, `ready[q]` (which reads `mode_req`, `mode`, `all_idle`, `prod_idle`, not p's fields) and q's state. p's illegal fields reach nothing of q. `mode_req` is shared by both partitions, not one of p's fields; it reaches `ready[q]` through `mode_ok` (E2 lines 207, 213), but that is unchanged E2 behaviour and the same with or without p's refused start. A simultaneous legal start of q is accepted exactly as it would be without p's start, and a mode change then happens only through q's `acc`.

### 3.4 Legal shapes unchanged (KXI-5)

For a legal shape `shp_ok[p] = 1`, so `pos_ok[p]`, `acc`, `st_refused` and everything downstream are E2's. No register, no cycle and no output is added. Cycle identity with E2 on legal shapes is unaffected; identity with ENG-R follows only within whatever M-2 scope E2 has established (M-2 is OPEN), so it is conditional.

### 3.5 Evidence (none authorized)

| # | obligation (Architecture V-item) | kind | assumes |
|---|---|---|---|
| **KL-1** (V-c) | the intermediate against E2, cycle for cycle on all outputs, under NA-K, at 4x4, 16x16, 64x64 | relational product machine (as `e2_pm1`), base and step | NA-K (legal shapes only) |
| **KL-2** (V-a, V-b) | a start with any field outside its range (including values whose low token bits are legal: k = KMAX + 1 + j·2^KW, m = M + 1, n = C + 1, every field value 0, and **partition 0 with `mode_req = 1` and H < m ≤ R**) presented to a ready partition is refused in that cycle; **two-copy form (R-14 finding B6):** the cycle with the refused start is identical, over every register and output of both partitions except `st_refused[p]`, to the same cycle with `start[p] = 0` (timers and drains move in both copies alike); both modes, all four positions, with and without references | two-copy, one step from a free state, equal states assumed, every value of the presented fields | **nothing about the shape** |
| **KL-3** (V-d) | XK-0 (`formal/pe2_s46/s46_props.vh`) on the intermediate with the whole shape bounds removed from the environment (NA-K dropped for m, k, n; the S46_NOK environment extended to m and n) | the XK-0 models, 3 sizes | live legal-index writes (L-1a), not NA-K |
| **KL-4** | the M-11 output component (RF-2, or its decomposition, docs/306 section 2) on the intermediate without NA-K | the RF-2 models | L-1a |

**Kept apart (docs/304 section 4):**
- **Local shape-check evidence (KL-1 to KL-4)** shows that E3's partition isolation does not depend on the issuer presenting legal shapes. It does not assume NA-K's extent bound.
- **Still open upstream, not claimed:** IO-K (XOM-44: that the integrated admission path presents the shapes the compiler meant; a refusal is a defence, not a correct issue) and the **loader legality** obligations (L-1 / OB-8, XOM-35: the live-write indices `a_lw_*` and destination ownership). KL-3 and KL-4 still assume L-1a for the writes.

### 3.6 The intermediate source candidate (written, NOT built)

- File `pe2/stage4.7/dk/mx_stream_pk.v`: a copy of E2 with **only** the D-K′ lines (a `shp_ok` wire and its conjunction into `pos_ok`), and a header naming it the D-K′ intermediate. Module renamed `mx_stream_pk` so that nothing can instantiate it in place of E2.
- `pe2/stage4.7/dk/README.md` and `tests/unit/test_pe2_s47_dk_candidate.py`: a pure-text test that the candidate differs from E2 in exactly the declared lines. **The test reads files only; it does not elaborate, build or simulate.**
- Nothing instantiates the candidate; no top, harness or runner names it.

### 3.7 Review of the shape domain and refusal semantics (R-14)

The same non-author review as M2-A1 (R-14) covered this section against `docs/159` KXI-1 to KXI-7 and E2. **Verdict: the shape domain and refusal semantics are acceptable as the basis for the intermediate source candidate.** Findings: B1 (domain equals NA-K's on every ready start; name the p0, `mode_req = 1`, H < m ≤ R case in KL-2: done), B2 (representability as an elaboration-time check: done), B3 (cite the non-ready case as E2 / E4-47: done), B4 (`mode_req` wording: done), B5 (KXI-5 OK), B6 (KL-2 in two-copy form: done), B7 (no corner case for reference-enabled starts). C1 confirmed the CL-3 conflict; C2 (`sqo` needs a squashed slot) fixed in section 5.2. The candidate was written only after this review.

## 4. D-HS: the HS-A output path (design proposal)

### 4.1 Structure (docs/297 section 2, docs/302 section 2, unchanged in substance)

- **Per-partition holding stage HS_p:** `hsv[p]`, and the captured row: words, row index, tag, last mark, slot.
- **Skid bypass:** p's offer is HS_p if `hsv[p]`, else the converter output of p's row in the cycle p is granted. A row offered by bypass and accepted in the same cycle is never captured.
- **Capture:** at the end of an unaccepted bypass offer, the row is written into HS_p. Capture changes no `dr`, `own`, `sv`, `done`, `pret` (BRA-2, BRA-9 not used).
- **Grant (N = 1 shared converter bank):** among the partitions with a convertible row (`want_n[p] && !hsv[p]`), one per conversion; with two candidates the grant alternates (`rr` updated on two-candidate conversions only). **The grant reads `want_n`, `hsv`, `rr` only** — no `out_ready`, no `stall`, no `conflict`.
- **Ownership and retirement:** `dr[p]` advances, `own` is released, the slot retires and `done` / `pret` / `end_ref` / `rret` fire **only at external acceptance** (`out_valid[p] && out_ready[p]`), or at the discard of a squashed row (`want & sqd`, unchanged).
- **Abort:** `abort[p]` clears `hsv[p]` (not `hsv[q]`). Precedence in a cycle: reset > acceptance > abort clear > capture (an acceptance in the abort cycle counts as accepted; an unaccepted offer is withdrawn).
- **Mode change:** `hsv[p]` implies `sv` of its slot, and `mode_ok` needs `all_idle`; so HS is empty at every mode change (BRA-15).

### 4.2 Bounded arbitration and stable identity

- **PR-1 bound (E4-104):** an offerable, eligible row of p is accepted within **2 engine-enabled cycles**: at most one conversion of q (q captured into HS_q if q's consumer is not ready), then p's bypass offer. If p's row is held in HS_p, it is offered in every cycle until accepted.
- **Isolation (E4-105):** q's consumer not ready for any length of time leaves the bound unchanged: q's row sits in HS_q, q has no convertible row while `hsv[q]`, so q never takes the converter from p.
- **Stable row identity and data (E4-106, BRA-6):** while offered and not accepted, p's offer does not change: HS_p is not rewritten while `hsv[p]`, and the bypass offer of the grant cycle is captured verbatim at its end. The words are those of the conversion cycle (BRA-1, BRA-8: no re-conversion while `hsv[p]`).
- **PLS-3:** conversion, capture, offer and acceptance read no `stall[p]`, `stall[q]`, `conflict` or q's consumer.

### 4.3 Cycle identity where CLR-2 requires it

- **FULL:** one partition. Its row is offered by bypass in the cycle ENG-R would offer it combinationally, with the same words (conversion from the same accumulators and scale in the same cycle). Unaccepted, it is captured and re-offered in every later cycle, as ENG-R keeps offering it while blocked. Ownership is held through acceptance, as in ENG-R. So outputs are cycle-identical (X-6, unrestricted in FULL).
- **SPLIT without a contention cycle (CLR-3):** at most one partition has a final, non-squashed, unaccepted row in any cycle, so there is never a two-candidate conversion or a held row of one partition while the other is final; the grant equals ENG-R's. Cycle-identical (X-6 under the CLR-3 restriction).
- **Failed launches:** D-HS does not touch the launch check or `lc_fail`; included in both.

## 5. D-CLEAN: bounded abort and fault cleanup (design proposal)

### 5.1 The defect (PLS-4, PLS-5; E2 lines 244, 283-292, 464, 472)

After `abort[p]` every valid slot of p is squashed. Its rows are discarded through `want & sqd`, but `want` needs the slot timers (`scd = 0`, `dr ≤ sel`), which count `enp[p] = !stall[p] && !conflict[p]`, and the aborted block's stream (head, row stages, column stages, array half) also advances only with `enp[p]`. So cleanup waits on `stall[p]`.

### 5.2 DO-A by a squash-only run-through (SQR) — the preferred route

**Rule.** Partition p's array half, head feeder, row and column chain stages and slot timers advance with

`enq[p] = !conflict[p] && (!stall[p] || sqo[p])`, where **`sqo[p]`** = **at least one valid slot of p is squashed** and every valid slot of p is squashed or has all its rows final (`sq[s] || (scd[s] = 0 && sel[s] + 1 = sm[s])` for each valid s of p). The "at least one squashed" term (review R-14 finding C2) keeps SQR from advancing p's chains under `stall[p]` outside a cleanup (no valid slot, or only all-final slots).

- **Launch stays gated by `enp[p]`** (the original `!stall[p] && !conflict[p]`): no new, non-squashed job starts while `stall[p]` holds.
- **Why it is safe:** a squashed term needs no operand (its products are discarded). While `sqo[p]`, every token in p's chains belongs to a squashed job or to a job whose rows are all final, i.e. whose terms have all entered its rows. The tokens read operand buffers whose contents may be in reload; the values reach only accumulators whose rows are discarded. Final, unaccepted rows of an older job are protected as in E2: a squashed token's first term entering an owned row raises `conflict[p]` and stops `enq[p]` until the row is accepted (unchanged ownership logic). The cells (`mx_cell`) are unchanged; the stale horizontal tokens left in a row are overwritten by the next job's first term at each cell, exactly as after a normal job.
- **Cycle identity with E2 where `stall[p] = 0`:** then `enq[p] = enp[p]`, so the engine is E2 cycle for cycle. **SQR differs only in cycles with `stall[p] = 1 ∧ sqo[p]`.**
- **Bound (E4-107 (3) as adopted):** from the abort, the squashed slots retire within their M8-A ranks counted in `enq[p]` cycles, and every cycle that is not an `enq[p]` cycle while `sqo[p]` is a `conflict[p]` cycle, in which a squashed row is discarded (`want & sqd` needs no consumer). So the cleanup is bounded in **engine-enabled cycles** by `rank(abort) + 2·M(p)`, depends only on p's own in-flight work, and assumes only SBD-4. The exact bound and its proof are M8-A on E3 (docs/309).

**Alternative DO-A route considered and not preferred: immediate discard with a per-partition chain flush.** Clearing p's head, row and column stages at the abort and discarding one squashed row per cycle regardless of the timers bounds cleanup by `2·M(p)` cycles, but changes the timing of **every** abort (no `stall` needed), so it would break cycle identity with ENG-R on ordinary abort sequences (CLR-2). SQR confines the difference to `stall[p] = 1`.

### 5.3 DO-F reconciled (E4-107 (2))

- A faulted product is squashed by its cleanup request (`ack` sets `cln` and `sq[psl]`; an abort squashes as in 5.2).
- **Older non-squashed rows ahead of the faulted slot** must still become final. That needs their operands, so it counts **p-enabled cycles** (PLS-2 (a)); SQR does not ungate it (`sqo[p]` is false while such a row is not final).
- **From the point at which every older non-squashed row is final (offerable),** `sqo[p]` holds; the faulted slot's run-out, timers and discard then advance in engine-enabled cycles regardless of `stall[p]`, and the older rows' service is PR-1 (reads no stall).
- **So DO-F holds in the form PLS-5 (A) states:** the bound is stated from the point at which the older rows are offerable, with their finality in p's enabled cycles. No premise on `stall[p]` (G-F) is used.

### 5.4 The conflict with CLR-2 / CLR-4, and Architecture question CL-3

- On an input sequence with `stall[p] = 1` in a cycle where `sqo[p]` holds (an abort or a fault cleanup under p's stall), SQR runs out faster than ENG-R, which waits for the stall. The outputs differ **in timing only** (`abt_done`, `ready`, slot retirement, `a_use` / `b_use`, configuration emptying is unchanged in value and order). This includes FULL sequences.
- **CLR-4 lists TD-1 and TD-2 exhaustively; CLR-2 requires cycle identity in FULL.** DO-A as PLS-4 (A) states it — run-out "regardless of `stall[p]`" — cannot be met while keeping cycle identity with ENG-R, whose cleanup waits on `stall[p]`. Every DO-A design differs from ENG-R in exactly the cycles where p's squashed work would otherwise wait on `stall[p]`.
- **CL-3 (to the Architecture):** which applies?
  - **(i)** a third permitted timing difference **TD-3: abort or fault cleanup of p in cycles with `stall[p]` asserted and only squashed or final work in p**, timing only, CLR-5 retained, admitted by an Architecture amendment of CLR-4 and a separately reviewed PE criterion amendment (M2-A2, not drafted: M2-A1 is limited to TD-1 and TD-2 by docs/304); or
  - **(ii)** the G-A / G-F route: E3 keeps E2's cleanup timing (cycle identity kept everywhere) and E4-107 (2), (3) are amended to name the premise that `stall[p]` is released, with its owner (section 5.5); or
  - **(iii)** M-2 / C-2 compares only sequences in which `stall[p]` is not asserted while p has squashed work (a domain restriction, which the Architecture would have to state).
- **PE recommendation:** (i). It keeps E4-107 as adopted, confines the difference to a named, checkable class and changes no value or order. **D-CLEAN stays a design proposal until CL-3 is answered** (docs/304 section 3).

### 5.5 The driver and meaning of `stall[p]` (PLS-6), for confirmation

- **Driver:** the PE's operand sequencing side for partition p (the loader / feeder that fills p's operand buffers, `rtl/mx/mx_feed.v`'s role in the phase-5.2.2 structure), not the engine and not the system.
- **Meaning:** "p's operands for the next terms are not available": a per-partition operand-availability hold. It is not an engine-wide stall (PLS-1), not a backpressure of p's result stream (that is `out_ready[p]`) and not a hold on q.
- **Consequence for OB-8 (`docs/298` section 5):** in FULL, partition 1's column tokens move only with `stall[1]` and keep `b_use` set; the system owner of the loader must know that `stall[1]` in FULL holds B1 contexts in use. Unchanged by E3; recorded for XOM-35.

## 6. Progress statements (PLS-2 measures named)

| # | class | statement for E3 | measure | assumes |
|---|---|---|---|---|
| PR-1 | offerable-row service (E4-103, E4-104) | an offerable row of p, continuously eligible, is accepted within 2 engine-enabled cycles | engine-enabled | p's consumer ready while eligible; SBD-4; **nothing about q, no stall** |
| PR-2 | isolation (E4-105) | PR-1 holds whatever q's consumer, `stall[q]`, `stall[p]` and either partition's conflicts do | engine-enabled | as PR-1 |
| PR-3 | row finality (precondition) | a row of p is final within `k + n − 1 + i` cycles of `enp[p]` after its block's first term (M8-L timing) | **p-enabled** (`enp[p]`), never presented as engine-enabled | p's own stall and conflicts only |
| PR-4 | abort cleanup (E4-107 (3)) | with D-CLEAN: within `rank + 2·M(p)` engine-enabled cycles of the abort | engine-enabled | SBD-4 only (CL-3 pending for the timing) |
| PR-5 | fault cleanup (E4-107 (2)) | with D-CLEAN: within the PR-4 bound from the point every older non-squashed row is offerable; the older rows by PR-3 then PR-1 | engine-enabled from offerability; PR-3 before | as PR-1, PR-3 |
| PR-6 | wall clock (SBD-2) | none promised | — | — |

**Without D-CLEAN** (E3 = D-K′ + D-HS only), PR-4 and PR-5 hold only in p-enabled cycles and would be **conditional on `stall[p]` being released** (PLS-7: reported as conditional).

## 7. Open items

| # | item | owner |
|---|---|---|
| CL-3 | DO-A versus CLR-2 / CLR-4: TD-3, G-A / G-F, or a domain restriction (section 5.4) | Architecture |
| CL-1b | whether CLR-4's "later events that follow from those acceptances" covers the events of M2-A1 (2a) (launch, `lc_fail`, later finality, `abt_done`, `slk_valid`, `a_use` / `b_use`, `end_ref`, the cross-partition mode-change acceptability) and the FULL part of a sequence after an excepted SPLIT part; M2-A1 claims none of them until answered | Architecture |
| PLS-6 | confirmation of the driver and meaning of `stall[p]` (section 5.5) | Architecture, system (loader) |
| M2-A1 | acceptance-criterion decision | PE owner |
| release | D-HS, D-CLEAN implementation and the E3 budget (docs/309) | PE owner |

## 8. Not done

No E3 file exists. The D-K′ candidate is not built, simulated or formally executed. No HS-A or SQR code was written. Nothing was run for this document.
