# 319. PE-2 contracts revision 3: M2-A1 reconciled with CTN-1 to CTN-5 and CLB-1 to CLB-6, M2-A2 with CLP-8 and CLP-9, and the D-A / DF-1 stale-term argument. PROPOSALS for contract review

> Status: **PROPOSED, for contract review** (owner, docs/317 sections 1 (S48-6) and 3; aix-arch `docs/163` at `ee1295cf`). M2-A1 and M2-A2 are **not effective criterion amendments**; M-2 is unamended and OPEN (CLR-7, CLB-6). D-A and DF-1 are **design proposals**; nothing is implemented beyond the unbuilt D-K′ intermediate.
> - r6 reviewed docs/308 (M2-A1 r1) and docs/307 (SQR). This document reconciles **docs/313 (M2-A1 r2)** and **docs/314 (D-A, DF-1, M2-A2 draft)**, which r6 has not seen, with r6.
> - AQ-1 to AQ-7 (docs/315) are kept for the r7 response; AQ-8 to AQ-10 are added (section 4).

## 1. M2-A1 revision 3: the changes to docs/313

| r6 item | docs/313 text | change in r3 |
|---|---|---|
| CTN-1 | section 2 returned HSR-2 as AQ-1 | **answered by r6:** the equivalence is withdrawn; only `want_n[p] ⇒ fin[p]` holds by text. AQ-1 closes as answered; no PE action |
| CTN-2 | contention = `fin[0] && fin[1]` on ENG-R's run | **kept: `fin` is controlling.** The X-6 restriction is "**ENG-R has no `fin[0] && fin[1]` cycle anywhere in the compared sequence**" |
| CTN-4 | docs/313 section 6 (after R-16 A2) stated X-6 under "no ENG-R `want_n = 2'b11`" | **withdrawn:** CTN-4 forbids stating the X-6 restriction or the exception with `want_n` until (i) or (ii) is established. X-6 is stated with `fin`. **X-6b (new, = CTN-4 (ii))**: on every reachable R-related pair in a cycle with `fin` contention and no `want_n` contention, E3 and ENG-R agree on every output and keep R. Until X-6b exists, such sequences are excepted and identity on them rests on HSR-3 (a), (c) (CTN-3) |
| CTN-3 | (b) said a difference may originate only at an arbitration event | **kept**; and on E3 a row held in HS_q counts in `fin[q]` because `dr[q]` advances only at external acceptance, which depends on X-3 and is part of X-6a |
| CTN-5 | X-6a listed | **kept as required**, with an invariant of X-6 that includes the slot state `fin` reads |
| CLB-1 | (a) to (e) present in docs/313 | (a), (d) met per r6 (on docs/308); **(b), (c), (e) are written in docs/313 sections 3 and 4**; to be re-reviewed against `docs/161` HSR-3 and `docs/163` (r7) |
| CLB-2 | docs/313 section 4 propagation set | **aligned:** the propagation set is exactly CLB-2's list: offer and acceptance cycles; `dr`, `own`, slot retirement; `done`, `abt_done`; `conflict` and the finality cycles of p's later rows; launch and `lc_fail`; `slk_valid`; `a_use`, `b_use`; the configuration transitions at **`end_ref` and `rret`** (rret added); `ready`, `busy`, the acceptance cycle of p's later starts; the same chain for later rows. Values and order of each under CLR-5 |
| CLB-3 | cross-partition: the mode-changing start; shared-port merge shifts as input-relation consequences (AQ-2b) | **mode-change acceptability and TD-1's two chains kept** (CLB-3 permits them). **The shared-port merge item conflicts with CLB-3** ("no other path from p's timing to q's"): a collision on the configuration port or on a shared loader port would let p's timing shift q's presentation. **r3 removes it from the permitted set:** M2-A1 claims no sequence in which, from t₀, the two partitions' shared-port transactions collide in the replay; such sequences remain under cycle identity or are a non-conformance. AQ-2b becomes the question whether the comparator may exclude them (AQ-2b stays open) |
| CLB-4 | docs/313 section 5: cycle identity up to a constant shift under a time-invariant environment | **replaced by CLB-4:** (i) FULL without earlier SPLIT contention: unconditional cycle identity; (ii) in an excepted sequence the FULL part may be offset only by the propagated offset of the mode-change acceptance and by the **cycle-timed** inputs (`out_ready`, `stall`) the offset run meets afterwards; no FULL-internal source; (iii) re-alignment from the first cycle at which the runs are R-related at the same cycle. **AQ-2 is answered by CLB-4** |
| CLB-4 (ii) vs docs/313 (d-2), (d-3) | docs/313 replayed `out_ready` and `stall` transaction-relatively from t₀ | **withdrawn:** CLB-4 (ii) treats `out_ready` and `stall` as cycle-timed inputs shared by both runs. Starts, aborts (d-1), configuration actions and loader writes (d-4, d-5) stay transaction sequences. The abort rule (d-1: an abort presented at the same position relative to p's accepted rows and starts) stays, since CLR-5 needs the same rows accepted before an abort |
| CLB-5 | loader-write order as a comparator premise | **kept, named:** M2-A1 evidence is conditional on C-LDR's destination-ownership guarantee (OB-8, L-1, XOM-35) |
| CLB-6 | status | unchanged: not recorded, X-7 not run, M-2 OPEN |

**Every M2-C output remains classified** as docs/313 section 4, with `rret` added to the configuration-transition row and the `cf_ok` / `cf_refused` row restricted to p's own actions (no cross-partition merge shift).

## 2. M2-A2, reconciled with r6's prepared text (CLP-8, CLP-9)

- **r6's prepared M2-A2 text (`docs/163` section 4) is adopted as the controlling draft**, in place of docs/314 section 3.6. It applies when **the abort squashed every valid slot of p** and `stall[p]` is asserted between that abort and p's cleanup completion.
- **CLP-9 (confinement):** in D-A, **regime F is entered only for work squashed by an abort**, never for a fault cleanup (a faulted product's slot squashed by an acknowledgment). Fault cleanup keeps its own route (DF-1, section 3.5); M2-A2 does not cover it.
- **Additions the PE asks r7 to confirm (AQ-8):** (a) `out_data` / `out1_data` in cycles in which p offers no row may differ after regime F (cleared accumulators against ENG-R's stale ones; R-16 B5); (b) the correspondence R of HSR-3 (c) is taken modulo the accumulator contents of rows no slot owns; (c) a mode-changing start of q whose acceptance follows p's earlier idleness (CLB-3) is in the propagation chain.

## 3. D-A and DF-1: why no stale term can affect later jobs (design proposals)

**Architecture r6 accepted SQR in direction (CLP-3); the owner's docs/311 section 4 prefers decoupled invalidation.** Both remain proposals; the difference is put to r7 as AQ-9. This section states D-A (decoupled invalidation, abort only) and DF-1 (fault cleanup) precisely enough to check the five points docs/317 names.

### 3.1 The cell facts used (`rtl/matrix/mx_cell.v`, unchanged)

- The asynchronous reset clears **every** cell register: `a_q`, `b_q`, `v_q`, `first_q`, `acc`, `f_nan`, `f_pinf`, `f_ninf` (lines 26-27).
- A term with `first_in` **re-initializes** `acc` and the three flags (`acc <= (first_in ? 0 : acc) + term`, lines 31-34). So, even without a reset, the first term of a later job erases whatever a cell held.
- A cell changes `acc` and the flags **only with a valid term** (`v_in`). A B value (`b_in`) without a valid A term has no effect on any register but `b_q` (which only forwards it).

### 3.2 D-A regime F (abort only), with a slot-identity bit on the row chain

- **New state (part of the D-A delta):** one slot-identity bit `xs` per row-chain stage, carried with the token (`{p, slot}` of the job whose term it is). Without it, regime F would have to locate the aborted slot's tokens by the row-index frontier `sel[S]`, which relies on M8-T's `m8t_ts` (not established; R-16 B7). **With `xs` the invalidation is exact and depends on no unproved invariant.**
- **Entry:** in the first cycle in which p has work squashed **by an abort** and `stall[p] = 1`.
- **Actions, in that cycle:**
  1. **Row chain:** clear the valid bit of every row-chain stage of p whose `xs` names an aborted slot.
  2. **Head and column chain:** clear them if they carry an aborted slot's terms (the newest launched job of p is aborted); otherwise they carry a live job's terms and are kept.
  3. **Cells — the local asynchronous reset:** for each row r of p that holds an aborted slot's terms (r ≥ `dr` of that slot and r < its first-term frontier, both known from the slot's registers and `xs`), the cells' reset input is driven low for one cycle by a **registered** per-row clear (`cell_rst_n[r] = rst_n & ~clr_q[r]`, `clr_q` a flop): assertion is glitch-free from a flop, release synchronous to `clk`. `mx_cell` is unchanged; only its reset connection is gated. **Reset-domain review item:** recovery and removal timing of the gated reset against `clk`.
  4. **Discard:** retire each aborted slot (one per cycle), releasing its rows' ownership, pulsing `abt_done[p]` once per slot, releasing the AM-31 protection (`rret`) at the product slot's retirement.

### 3.3 The five points

| point | argument |
|---|---|
| **local asynchronous reset** | only cells of rows that hold aborted terms are reset; the reset is registered (one cycle), the rest of the engine's reset is unchanged; a reset-domain review is required before implementation (AQ-5) |
| **accumulator and flag clearing** | the reset clears `acc` and the flags of those cells (3.1); a later job's first term would re-initialize them in any case (3.1), so a cell that is not reset (a row of p without aborted terms) never carries an aborted contribution into a later job |
| **live new work preserved** | a live job accepted and launched after the abort is not touched: its row-chain tokens carry its own `xs`; its head and column-chain tokens are kept (action 2); its rows are not reset because they hold no aborted terms: a newer job's first term enters a row only after the older slot has drained it (ownership, `m8t_x`; and with `xs` no row-index argument is needed for the chain); the staged job is untouched |
| **row ownership** | an aborted slot owns exactly the rows its first term has entered and it has not drained; the discard releases exactly those; a live job owns only rows the aborted slot had drained; no `own` bit can be set later by an aborted token, because none survives actions 1 to 3 |
| **operand propagation** | A values travel with their terms (cleared with them); B values travel down the cells' `b_q`: an aborted job's B values in a reset row are cleared; one left in the `b_q` of the row just above (the last row the aborted slot had completed) reaches the next row without a valid A term and has no effect (3.1); a live job's B values arrive aligned with its own terms. Column-chain (top skew) registers hold only the newest job's tokens (the older job's last term left the top before the newer one launched: launch needs the older slot's row 0 final) |

**Conclusion (design argument, to be evidenced):** after regime F no aborted term exists in the row chain, the head, the column chain or any cell; no stale accumulator or flag can enter a later job (cleared, and re-initialized by every first term); no ownership or reference read by aborted work remains. **Evidence obligations:** DA-4 as its own check (a ghost "aborted term in row i" never coexists with `own[i]` of later work; no aborted token reads `rra` / `rrb` after `rret`), a cover with a live job launched before regime F, and the reset-domain review.

### 3.4 Regime N (no stall during the cleanup)

Unchanged from docs/314 section 3.2: E3 without D-A runs out the aborted work on its own timing (cycle identity with ENG-R, CUD-3); its `conflict` release rests on M8-T-class ordering (recorded dependency).

### 3.5 DF-1 (fault cleanup), against CLP-5

- **CLP-5 condition:** the faulted product's accumulators, row ownership and record are released only when **no token of that product can still enter or change them**, shown without array progress.
- **DF-1 meets it by the same invalidation as regime F, applied to the faulted product's slot only, at the cleanup request:** its row-chain tokens (by `xs`), its head and column-chain tokens (it is the newest launched job of p, since a faulted block is never launched and its product's earlier blocks are in the product slot), and the cells of its rows (rows below the older slot's drain pointer: the faulted slot owns only rows the older slot has drained). After that cycle no token of the product exists, so releasing its accumulators, ownership and record (E4-64) is immediate. **Older valid work is untouched**: its tokens carry the older slot's `xs`, its rows are not reset.
- **Bound B_F:** 3 engine-enabled cycles from the request (docs/314 section 3.4), independent of `stall[p]`, the consumers, `conflict` and q.
- **(F-a), (F-b)** stay apart: the older rows' finality (p-enabled cycles) and acceptance (PR-1).
- Product sequences are outside M-2's domain; DF-1 needs no M-2 amendment.

## 4. New Architecture questions (added to docs/315 for r7)

| # | question |
|---|---|
| **AQ-8** | M2-A2 additions: `out_data` / `out1_data` in non-offer cycles after regime F; R modulo unowned rows' accumulators; q's mode-changing start in the propagation chain (section 2) |
| **AQ-9** | **SQR (r6 CLP-3) or D-A (decoupled invalidation, owner's docs/311 section 4)** as the DO-A realization: SQR advances frozen aborted work through the array; D-A invalidates it with a slot-identity bit and a gated cell reset. Which does the Architecture require E3 to evidence? |
| **AQ-10** | the `xs` slot-identity bit: is new engine state for D-A and DF-1 within the E3 delta the Architecture expects (it adds a register per row-chain stage)? |
