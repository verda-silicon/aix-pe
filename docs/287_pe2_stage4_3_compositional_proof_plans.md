# 287. PE-2 Stage 4.3: M-11 proof decomposition and revised compositional plans for M-2, M-6, M-7, M-8 and the loader interlock (PROPOSED, NOT RUN)

> Status: **PLAN for review; nothing in it is executed or authorized** (owner, docs/285 sections 4, 5 and 8). Every allocation below is a proposal within the existing allocation ledger and the cumulative ceiling of 10,393 s. None of it moves solver time between allocations. Each new model needs an independent review before its first execution and a preregistration naming its checks. No timed-out formulation of Stage 4.2 is repeated with a longer limit: each one below is restructured, and the restructuring is stated. Candidate E2 `b1e0f11`, unchanged.

## 0. Common diagnosis of the Stage 4.2 timeouts

The Stage 4.2 timeouts were `s42_m11u0/1`, `s42_m7_one`, `s42_m2s` base, `s42_m8` base, `s42_m6d` and `s42_m6f` at 64x64. They share one structure: **a single check asserts the whole relation (or the whole group) at once**. Every compared bit, every memory entry and every output enters one SMT problem. The BMC from a free state then has to refute all of them together.

The revisions below use four techniques, each a change of formulation and not of limit:
1. **Component split.** Assume the full relation at cycle t. Assert ONE component at t + 1 per check. Yosys removes logic that drives no asserted property, so each check carries only that component's cone. The conjunction of the components is the relation. The induction is still over the full relation, because every component check assumes all of it.
2. **Established lemmas assumed, not re-proved.** A group assumes only lemmas already established at its size, as `needs` (assume-guarantee, as in Stage 4.1/4.2). Examples: `e2_lc2`, `s42_dr`, `e2_pm2m` at 4x4, and `s42_m6a` at 64x64.
3. **Row/column slices of the deep buffers with a symbolic index**, in place of whole-memory comparison at 16x16 and 64x64. This is only where section 1.3 shows that a slice determines its own transition.
4. **Per-obligation groups** in place of one group with every strengthening.

## 1. M-11: proof decomposition (docs/285 section 4)

### 1.1 What stays

- **Part B: fault, abort and cleanup isolation under arbitrary legal timing.** Two copies of E2 in SPLIT agree on P's state. Q is entirely free per copy: product, abort, fault, acknowledgment, configuration, retirement, backpressure and stall. P's inputs are equal, and P's grant schedule is held equal. After one transition P's state and P's outputs are equal. Induction over cycles gives part B.
- **Part A: normal transaction non-interference at equivalent logical boundaries.** This is reduced to part B plus grant-timing insensitivity (section 1.5).
- Environment assumptions are explicit (section 1.4). There is no assumption that Q stops submitting work.

### 1.2 The induction relation, explicitly

For partition P ∈ {0, 1}, R_P(s1, s2) is the conjunction of:

| component | content | entries |
|---|---|---|
| **R-ctl** | every control register classified as P's by the runner (`part_of`): staging, head, slot, countdown, drain pointer, product state, accounts `pka` / `pkt`, configuration state, protection flags `rpr` / `cln`, tags | all, flat |
| **R-small** | P's entries of the small memories: `ea_max` (P's half rows, both contexts), `eb_max0`, `eb_max1` (as P reads them), `sea` / `seb` (P's slots), `rra` / `rrb` (P's rows and columns) | all, flat (R + C entries per memory and context) |
| **R-buf** | P's entries of the deep buffers: `bufA` rows of P's half (both contexts, all k); `bufB1` (P = 1) and `bufB0` (P = 0; and P = 1 when it may read B0) | all at 4x4; one row slice / one column slice at a symbolic index at 16x16 and 64x64 (section 1.3) |
| **R-arr** | P's array and chain state: the A row chains of P's half, the B column chains from P's entry row (row 0 for P = 0, the cut row H for P = 1), and P's cells | all at 4x4; the slice of the symbolic row r and column c at larger sizes |
| **R-shared** | `mode` (constant, assumed) and the arbiter pointer `rr`. `rr` is shared, so it is equal by assumption of the fixed grant schedule, not by proof (section 1.6) | — |

**Classification of bits not in R_P:**
- Q's bits and the unused cut-row stage are left free and independent per copy.
- `sea` rows outside P's half are copied from Q's half at a launch and never read in SPLIT. They are classified "none" (review R-7). This classification is itself a proof obligation, discharged by the same check: a bit classified "none" must not occur in the cone of any asserted component.

### 1.3 Arbitrary-index memories: is equality at the selected entry sufficient? (docs/285 section 4)

The owner's question is answered per memory, from E2's read and write ports (`mx_stream_p.v`, line numbers at `b1e0f11`).

| memory | write (next value of an entry) | reads | is entry-e equality enough for e's transition? | consequence |
|---|---|---|---|---|
| `bufA[(ctx·R + row)·KMAX + k]` | loader at (lc, lrow, seg); data from the port only (133) | array row `gi` at (xc[gi], gi, xk[gi]) (407): row-local, with dynamic ctx and k | **no** for k: a row reads a dynamic k. **Yes** for the row: no read crosses rows | the slice must be the whole row (both contexts, all k); a single (row, k) entry is insufficient |
| `bufB0/1[(ctx·KMAX + k)·C + col]` | loader (144) | column chain tops at (y0c/y1c, k, gj) (435-437): column-local; B0 is read by both partitions when `psh` | as for bufA, per column | whole column slice; B0 belongs to P for both partitions |
| `ea_max[ctx·R + row]` | read-modify-write of the same entry with port data (130, 136) | snapshot `sea[slot,r] <= ea_max[pac·R + r]` (352): **cross-memory at a dynamic context**; launch check over **all rows of P's half** (525); array rows without references (407) | **no**: P's launch decision (`chk_ok`) reads every row of P's half | kept **flat and complete** in R-small at every size |
| `eb_max0/1` | read-modify-write (149-162) | snapshot (354), launch check over all columns (529), chain tops | **no** (launch check reads all columns) | flat and complete |
| `sea[slot·R + row]`, `seb[slot·C + col]` | at launch, from `ea_max` / `eb_max*` of the same row or column (352-354) | drain at the **dynamic** `slot_g`, row `r` selected by the drain row (488, 491, 506, 508) | the transition: yes, row-local (from the same row of ea_max). The output: **no**, because it reads the entry at the dynamic drain row | flat and complete in R-small; the output component is conditional (below) |
| `rra[p·R + row]`, `rrb[p·C + col]` | configuration write at (cp, cf_idx) (563) | array (407, 435-437), drain (488-508), launch check over all of P's rows and columns (525-530) | **no** (launch check) | flat and complete |

**Conclusions:**
1. **The relation's hypothesis is never pointwise.** Every small memory is in R-small, complete and flat, at every size. This covers the launch check, which reads all of P's rows and columns, and the snapshot copy, which reads a dynamic context. Only the deep operand buffers are sliced, and only along an axis that no read crosses (row for A, column for B). The slice is the whole row or column (both contexts, all k), because the k and ctx read indices are dynamic.
2. **The conclusion at a symbolic index (r, c) is universally quantified.** r and c are free constants (assumed stable), so a PASS covers every value. A component whose read index is dynamic is concluded conditionally: "if the drain row is r then P's offered data at column c is equal". Over all (r, c), that gives equality of the output.
3. **A pointwise observation alone is not a proof of full-state equality.** It is used only with the slice relation as the hypothesis, and only where conclusion 1 shows that the slice determines its own transition. Full-state equality of P is the conjunction R-ctl ∧ R-small ∧ (∀ r, c: R-buf(r, c) ∧ R-arr(r, c)). At 4x4 the slices are not used: every entry is flat.
4. **Cross-entry dependencies that remain outside P are assumptions, not conclusions:** the loader's destination (a write to P's buffers comes only from P's sequence) and the row range (`a_wrow`, section 1.4).

### 1.4 Shared-buffer assumptions (explicit; docs/282 section 8, docs/285 section 6)

| assumption | why | owner (D-3) |
|---|---|---|
| a_pwa / a_pwb: writes into P's A rows, into B1 (P = 1) and into B0 are equal in the two copies | B0 is read by both partitions; destination selection is upstream | loader and issuer |
| **a_wrow: every A write has `wa_row` < R** | E2 does not range-check `wa_row`: a row ≥ R writes `bufA` / `ea_max` of the other context (`(lc·R + lrow)` overflows into the next context) | loader legality, a separate obligation (section 6) |
| mode constant | a mode change is a boundary of both partitions (E4-66) | — |
| NA-K shapes | the approved legal-K domain | issuer |
| P's out_valid / grant schedule equal | part B holds the grant fixed; progress is D-2 | — (not a fairness claim; section 1.6) |

### 1.5 Part A without inferring it from part B alone

Part A is the composition of:
- (i) part B;
- (ii) **M-7 at the size**: refused and not-ready inputs change no state;
- (iii) a new **stutter lemma A-1**;
- (iv) M-5 per-cell accounting and the drain-timing premise (M-4).

**Stutter lemma A-1** (single copy, one step, from a free state with the lifecycle list assumed): in a cycle in which P's offered row is not accepted, the only registers of P that change are the enabled-cycle countdowns, the array/chain state of enabled stages, and stall-held state. The lemma asserts the frame: the staging, product state, accounts, references, snapshots and drain pointer are unchanged. With `s42_cell` (cell stall invariance, established) and M-5, a delayed grant changes WHEN P's rows drain, not WHAT they contain. That last step also needs the drain-timing premise: a row drains only after its last term has passed every cell of the row. The premise is not established (M-4). **Part A therefore stays conditional on M-4, and this dependency is drawn in the proof graph (docs/289 section 3).**

### 1.6 Grant-schedule equality is not progress

- Part B holds P's grant schedule EQUAL in the two copies. That is a safety statement: what Q does cannot change P's state except through when P is granted.
- It says nothing about whether P is ever granted. Under CARB = 1, P can be starved (D-2, docs/284 section 1).
- **No fairness and no cross-partition progress is inferred from part B.** Progress is M-8 plus a grant-ranking lemma on a corrected arbiter (docs/288 section 1).

### 1.7 Next proof allocation (PROPOSED for review; not executed)

Allocation MA-8 (M-11 and the D-3 interlock): approved 420 s, used 127.1 s, balance 292.9 s. Proposal, 4x4 only:

| check (per partition P = 0, 1) | content | depth | limit |
|---|---|---|---|
| `s43_m11_ctl_P` | assume R_P (all components) at cycle 0; assert R-ctl ∧ R-small at cycle 1 | bmc 3 (E-7) | 25 |
| `s43_m11_buf_P` | assume R_P; assert R-buf | bmc 3 | 25 |
| `s43_m11_arr_P` | assume R_P; assert R-arr | bmc 3 | 25 |
| `s43_m11_out_P` | assume R_P; assert P's outputs (rows, tags, status; data at the drained row) | bmc 3 | 25 |
| `s43_m11_canary_P` (control) | copy B's P is given Q's abort (harness mutation). It must fail on a STATE component; failure on outputs only is refused as INFRA (the Stage 4.2 M-7 rule) | bmc 3 | 30 |
| **per partition** | | | **130** |
| `s43_a1_4x4k4` + `s43_a1_canary_4x4k4` | stutter lemma A-1 and its control (the frame broken on one register) | bmc 3 | 15 + 15 |
| **total** | | | **290 (≤ 292.9)** |

- **Prerequisites:** `e2_lc2` and `s42_dr` at 4x4 (both established). The existing reachability covers `s42_m11c` (PASS) show that the relation's antecedent states are reachable with Q active. A vacuity check of the assumptions (cover of R_P with Q differing) is included in each `ctl` check as a cover line.
- **Stop rules:** policy 2. A control that fails on outputs only is INFRA and stops the batch. A TIMEOUT of a component stops the larger-size proposal, but not the other components, because they are independent obligations.
- **Larger sizes:** the docs/284 section 5 campaign (840 s) is withdrawn as formulated. A slice-based version at 16x16 and 64x64 (sections 1.2 and 1.3) is proposed only after the 4x4 components pass. It will be sized then.

## 2. M-2: output-data correspondence

**Stage 4.2:** `s42_m2s` base TIMED OUT at 4x4 (30 s, depth 6): the whole G-ctl equality, the write-port equality and the cell inputs in one group.

**Revision:**

| step | content | change from Stage 4.2 | evidence form |
|---|---|---|---|
| M2-L1a control equality | at 4x4: **`e2_pm2m`, accepted** (Stage 4.1); at 16x16 and 64x64: component split as in section 1 (control, small memories, outputs) | not re-proved at 4x4; split at larger sizes | IND per component |
| M2-L1b write ports and cell inputs (`e_wport`, `e_cin`) | combinational consequences of M2-L1a with the shared memories | assume M2-L1a (established at the size), assert only `e_wport` ∧ `e_cin`: a combinational induction step | IND step only (free state; PD_RST_FREE as for M6-L1) |
| M2-L3 snapshot refinement and converter scale | `s42_m2d` as preregistered (needs M2-L1a and M2-L1b) | prerequisites change | IND |
| **M2-O observable output data** | `out_data` equal for every offered row and column. The column is selected (`< sn`). The converter is the pinned `win2f32` in both engines, with inputs (accumulator of the drained row, scale, flags) equal by: the accumulator from M2-L1b + cell determinism from equal reset (instance correspondence, 3 sizes) + `s42_cell`; the scale from M2-L3 | new explicit step; the data is not left to prose | a CMB check per size: assume M2-L1a, M2-L1b, M2-L3 (established), assert `out_data` equal (the observer already holds both buses) |

- **Non-circular:** the order is L1a, then L1b, then L3, then O. Each assumes only completed lemmas. The cell state's equality is not assumed by any of them. It follows from the equal cell inputs (L1b) by the pinned module's determinism, a structural fact (instance correspondence).
- **Proposal:** MA-1 (approved 1,005 s, used 65.5 s): 4x4 L1b + L3 + O + controls ≈ 150 s; 16x16 and 64x64 after review, sized from 4x4.

## 3. M-6: the remaining parts (temporal association and snapshot frame)

| part | Stage 4.2 | revision |
|---|---|---|
| M6-L1 derivation (per column) | 16x16 PASS; **64x64 TIMEOUT** (150 s; 64 assertions in one step) | a symbolic column (free stable index, one assertion) in place of 64 per-column lines. The per-column form was chosen in r3 to avoid the selected-column construction. The symbolic form is admissible here because the property is combinational and column-local (section 1.3 analysis: the scale of column c reads `rrb` / `seb` / `eb_max` at column c and the slot at the drain). The review must confirm that no cross-column read exists in the derivation cone |
| M6-L3 snapshot frame conditions | **TIMEOUT at 16x16 and 64x64** (four conditions in one step) | one check per condition, and a symbolic (slot, row) or (slot, column) entry per condition: an entry of `sea` / `seb` changes only at a launch into its slot. Section 1.3 shows the transition of an entry reads only the same row or column, so the entry-local frame is sound as a per-entry statement; the full frame is the conjunction over the free index |
| **temporal association** (M6-C over time) | composition only (paper) | stated as a chain with each link established at the size: the ghost at acceptance = the stored references while IN USE (M6-L2: 64x64 established; 16x16 to be run); the snapshot captured at launch is unchanged until the slot's last row drains (M6-L3 frame + free-slot allocation `s42_m6sf`, established at 16x16 and 64x64: a slot is not re-launched while valid); the scale at drain = f(snapshot, references) (M6-L1). The composition is per slot and row, temporal across launch → drain |

**Proposal:** MA-6 (approved 510 s, used 316.1 s, balance 193.9 s): M6-L1 symbolic at 64x64 (60 s), M6-L3 four conditions at 16x16 (4 × 20 s), M6-L2 at 16x16 (40 s): 180 s.

## 4. M-7 at larger sizes: state equality versus the response to a masked input

**Stage 4.2:** `s42_m7_one` TIMED OUT at 30, 60 and 250 s. The 4x4 control was classified INFRA because it failed on an output (`cf_ok`) and not on state.

**The distinction (docs/285 section 5):** copy B has every refused or not-ready input removed (masked). The **response** to that input then differs by construction, in the very cycle: `st_refused`, `cf_refused` and the refused-acknowledgment indication are 1 in copy A and 0 in copy B. These are not state differences, and the relation must not compare them.

| class | compared? | rule |
|---|---|---|
| state (every register, every memory entry) | yes: the relation | equal after the transition |
| outputs that are functions of state (ready, out_valid, out_row / tag / data, done, lc_fail, abt_done, cfg_state) | yes | equal in both cycles |
| **responses to the masked input** (`st_refused`, `cf_refused`, refused acknowledgment) | **no** | they differ by construction; recorded as inherent |
| acceptance responses (`cf_ok`) | yes in the proof (a masked input is never accepted, so `cf_ok` is equal) | in the control, removing ACCEPTED actions makes `cf_ok` differ at once. So the control compares state only, and must fail on state (rule NEG_MUST) |

**Tractability:** the same component split and slices as M-11 (section 1). Relations: R-ctl ∧ R-small at cycle 1; R-buf, R-arr per slice; outputs.
- The 4x4 relation is already established (`s41_relm__r2`, Stage 4.1) and is not re-run.

**Proposal:** MA-3 (balance 145.9 s after Stage 4.2): 16x16 components (4 × 25 s) + control (30 s) = 130 s. 64x64 only after 16x16 passes.

## 5. M-8: cleanup progress per obligation

**Stage 4.2:** `s42_m8` base TIMED OUT at 4x4 (30 s). The group held 2 × 17 + 2r + 4 assertions: drain timing, ownership, rank and strengthenings, all at once.

**Revision:** one group per cleanup obligation. Each assumes only established lemmas.

| group | obligation | asserted | assumes |
|---|---|---|---|
| M8-T drain timing | — (shared safety) | a final row has been passed by its slot's first term; the newer wavefront never overtakes the older slot's final rows; ownership bits = union of the slots' owned rows | `e2_lc2`, `s42_dr` |
| M8-A abort cleanup | every squashed slot of an aborted product is released | rank (countdown + undrained + not-final rows of S and of the slot ahead) never increases, and strictly decreases in each enabled cycle while the slots ahead are squashed. Retirement clears `rpr` (lifecycle) | M8-T |
| M8-F fault cleanup | the faulted product's slot is released and ERROR ends after the acknowledgment | the rank as above, plus: a non-squashed older slot ahead decreases its rank with each accepted row | M8-T; **conditional on the grant (D-2)** |
| M8-K acknowledgment and protection | `cln` / `rpr` end exactly at retirement; no identity reuse (`psl` unchanged while pending) | lifecycle lines | `e2_lc2` |

- **Progress (paper, per obligation, well-founded on each rank):**
  - M8-A needs EA-1 only (stall low infinitely often).
  - M8-F needs EA-1, EA-3 (`out_ready` infinitely often) and a grant-ranking lemma, which E2 under CARB = 1 does not satisfy (D-2).
- No whole-partition quiescence is claimed. No cover is counted as a proof.

**Proposal:** MA-7 (approved 650 s, Stage 4.2 spent 43.0 s, balance 607.0 s): M8-T at 4x4 (base 30 + step 30 + cover + control 40), then M8-A and M8-K at 4x4 (60 each): about 220 s; larger sizes after review.

## 6. Loader legality versus PE interlock completeness (separately)

| obligation | side | plan |
|---|---|---|
| **L-1 loader legality** | environment (loader and issuer): `wa_row` < R; context ∉ `a_use` / `b_use` at write time; destination = the loader's partition; B0 writes respect the union `b_use[1:0]` | stated as named assumptions in every model that needs them; not provable in the PE; carried to integration (OB-8). **The out-of-range `wa_row` case is a retained guarantee requirement**, not a PE proof |
| **I-1 interlock completeness** | PE: every context being read in a cycle is reported in `a_use` / `b_use` in that cycle | `s42_ilk` step FAILED at 4x4 and 16x16 for want of "partition 1 stages only in SPLIT". Revision: a separate lemma **ILK-0** (`pv[1] → mode`, `hv[1] → mode`, partition 1's slots valid → mode), established by itself (base and step, 3 sizes), then `s42_ilk` assuming ILK-0. **This is a strengthening after a failure: it needs the owner's decision before preregistration** (docs/285 section 3 forbids it only for the M-5 release, but the same discipline is applied) |
| **I-2 local decode correctness** | PE: a write to (ctx, row) changes only that entry and its block maximum | a one-step single-copy frame check over the small memories and a symbolic buffer slice (section 1.3) |
| **I-3 no unintended state update** | PE: Q's lifecycle does not reach P's state | M-11 part B (section 1) |

**Proposal:** MA-8 is used by section 1.7. I-1 with ILK-0 (≈ 120 s at 3 sizes) and I-2 (≈ 40 s) need a further allocation decision. They are not taken from MA-8's balance.

## 7. Summary of proposals (none executed)

| item | allocation | proposed (s) | balance before | prerequisite |
|---|---|---|---|---|
| M-11 4x4 components + A-1 | MA-8 | 290 | 292.9 | review |
| M-2 L1b + L3 + O at 4x4 | MA-1 | ~150 | 939.5 | review |
| M-6 symbolic M6-L1, M6-L3 split, M6-L2 16x16 | MA-6 | 180 | 193.9 | review |
| M-7 16x16 components | MA-3 | 130 | 145.9 | review |
| M-8 per-obligation groups at 4x4 | MA-7 | ~220 | 607.0 | review |
| ILK-0 + I-1 + I-2 | none (decision) | ~160 | — | owner decision (strengthening after failure) |
