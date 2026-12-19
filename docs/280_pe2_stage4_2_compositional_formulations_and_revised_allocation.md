# 280. PE-2 Stage 4.2: compositional formulations for M-2, M-5, M-6, M-7, M-8, M-11 and the revised per-job allocation (PROPOSED; NOT EXECUTED)

**Revision 1, as submitted to the non-author review R-6.** R-6 found two blocking and several major defects in this revision. They are dispositioned, and the formulations and allocation are revised, in docs/281. **This revision is superseded by docs/281 sections 2 and 3, and is kept unchanged as the reviewed text.**

Under docs/278 sections 5 to 13. **Nothing in this document has been run.** Execution needs the owner's approval of section 8 (docs/278 section 15). E2 = `b1e0f11` is the functional candidate; no RTL change is proposed. Each formulation states the items docs/278 section 13 asks for: theorem, controlling clauses, assumptions, proved invariants, base, step, local-to-global composition, structural correspondence, reachability, controls, applicability.

## 0. Common method and the rule against circularity

**Model.** Every proof runs on the control abstraction `formal/pe2_pd/stubs.sv`. Cell data are free; the pinned `mx_cell` is used where arithmetic matters (M-5). The 64 x 64 route T-b cut point is used where listed. Correspondence of the abstraction to E2 is STR 9 of 9 (`e2_st_*`, docs/276).

**Two techniques make the large sizes tractable without longer timeouts:**
- **(a) Symbolic index.** One free, time-constant index selects the row, column, cell or memory entry a lemma talks about. Because the index is unconstrained, the lemma holds for every index.
- **(b) Cone extraction and cut points.** A lemma is proved on the cone of influence of its signals, with the listed internal signals cut into free inputs. The cut is justified by another lemma, never by the lemma itself. Each cut set is checked structurally: an STR check confirms that every path from the cut signals into the lemma's cone goes through the cut.

**Assume-guarantee is used only as temporal induction on a conjunction:**
- Let G = G1 ∧ … ∧ Gn be the invariant. Each model i ASSUMES every Gj at cycle t (its induction hypothesis) and ASSERTS its own Gi at t + 1.
- Together with a base case for G, this is exactly an induction step for G, split by conjunct. No model assumes any Gj at the cycle at which it asserts Gi.
- Lemmas that are already established (the lifecycle list `e2_lc2`, `s41_sca`, `e2_k`, `s41_gh4`, `e2_fl`) are ASSUMED only at sizes where they are established. The assuming check names them as prerequisites (`needs`), as today.

**Strengthening.** Every strengthening is an ASSERTION of the model that uses it, proved with it (docs/279 section 2). None is an assumption.

**Legal-input constraints** are the shape assumptions, reset in the first cycle, and the environment assumptions listed per formulation. They are kept apart from the proved invariants and are the only `assume` statements besides the established lemmas.

## 1. M-2: ENG-R / ENG-P correspondence at 16 x 16 and 64 x 64

**Accepted:** `e2_pm2m` at 4 x 4. The 16 x 16 step timed out at 300 s inside step 0. The cause is the monolithic model: two engines, every control register, and the five data memories compared in full (`ea_max`, `rra`, `rrb`, `sea`, `seb`).

**Theorem M2-T.** Run ENG-R and ENG-P (product inputs zero, refinement inputs shared) from reset with equal arbitrary initial data. Then in every cycle:
- (i) all control and refinement registers and outputs are equal (G-ctl);
- (ii) every entry of every launch-comparison memory is equal (G-mem).

**Controlling clauses:** C-2, G-3; E4-94 (docs/269).

**Decomposition:**

| lemma | proves | assumes (cycle t) | asserts (cycle t + 1) | size dependence |
|---|---|---|---|---|
| M2-L1 control relation (`s42_m2_ctl`) | G-ctl | G-ctl, plus: the memory read data of the two engines are EQUAL. This is a cut: every read port of the five memories becomes one shared free value per port | G-ctl | no memory state at all: the model is the pm1-sized control product. pm1 reached 64 x 64 in 373.2 s |
| M2-L2 memory relation (`s42_m2_mem`) | G-mem at a symbolic entry `e` of each memory | G-ctl (write enables, addresses and write data are functions of control state and shared inputs), and the two memories equal at entry `e` | entry `e` equal | one entry per memory, not R or C entries |
| M2-S cut completeness (`s42_m2_cut_str`, STR) | every read of the five memories in the control cone passes through the M2-L1 cut | - | - | structural, 0 s |

**Composition.**
- Base: reset, plus the cycle-0 equality of the data (`a_init_data`, a legal-input constraint), so G-ctl and G-mem hold at cycle 0.
- Step: if G-ctl and G-mem hold at t, M2-L2 at every entry (the symbolic `e` stands for all entries) gives G-mem at t + 1. G-mem at t makes the reads at t equal, which discharges the M2-L1 cut; M2-L1 then gives G-ctl at t + 1.
- M2-S makes sure the cut covers every memory read the control depends on.
- **No lemma assumes whole-array equivalence:** M2-L1 assumes only equal read values, and M2-L2 only one entry.

**Local arithmetic correspondence.** Both engines instantiate the identical pinned `mx_cell` and `win2f32` (STR `e2_st_inst`). Their array data equality follows from G-ctl (equal feeder control) and the cell instance identity. No solver work is needed for it.

**Application to 16 x 16 and 64 x 64.** M2-L1 and M2-L2 are run at each size: concrete-size results, no parameterized claim. M2-S is run at each size.

**Remaining obligation if M2-L1 times out at 64 x 64:** decompose G-ctl by partition, with the other partition's registers cut. This needs the M-11 cone isolation (section 6) to justify the cut, so it is preregistered only after M-11's STR lemma.

**Controls and reachability:**
- the M2-L1 control drops the equality of one cut read port: it must fail on G-ctl;
- the M2-L2 control writes entry `e` in engine B only: it must fail;
- reachability: the `c_done` and `c_split` covers of pm2 at 4 x 4.

**Applicability:** E2 only.

## 2. M-5: accumulation overflow safety. Premise-closure matrix

**Approved bound (docs/278 section 8).** Each aligned contribution satisfies |t| ≤ 65025 × 2^24, and the number of terms n at a cell since its initialization satisfies n ≤ 32768. Then every partial sum satisfies |acc| ≤ n × 65025 × 2^24 ≤ 2^55 − 511 × 2^39, strictly inside the signed 56-bit range. This is a pure arithmetic fact (docs/257). The cell-level induction `cb_base__r2` / `cb_ind__r2` (pinned `mx_cell` at W = 56) proves it for ANY operand bundle, ASSUMING premise B-4 (`a_terms`).

| # | premise | evidence on E2 | status |
|---|---|---|---|
| P1 | accumulator initialization: `first` restarts the sum with the first term | `cb_*`: `n = 1` at `first`, bound inductive from there | ESTABLISHED (cell; engine-independent) |
| P2 | per-contribution magnitude ≤ 65025 × 2^24 | `cb_*`, for any operand bundle: the term is two 8-bit significands aligned by a non-negative shift. It does not depend on the launch check or on references | ESTABLISHED (cell) |
| P3 | exact applicable K accounting at account level (accepted ≤ declared ≤ 32768; finalization at equality) | `e2_k` at 3 sizes (docs/279 section 4) | ESTABLISHED |
| P4 | **B-4: terms at a cell since its `first` ≤ accepted K of the owning product (≤ k for a single job)** | none yet | **OPEN: T-K1** |
| P5 | no duplicate contribution: each term of a launched block reaches each cell once | none yet | **OPEN: part of T-K1 (T-K1a)** |
| P6 | no stale contribution: a cell's `first` arrives with the product's FIRST (or SINGLE) block and never with CONT or LAST | none yet | **OPEN: T-K1b** |
| P7 | product association: a CONT / LAST block accumulates into the product slot's cells (`psl`) | `gh_sl` (the ghost slot is the product's slot), lifecycle list | slot level ESTABLISHED; the cell-bank mapping is **OPEN: T-P1** (STR: the slot index selects the cell bank) |
| P8 | reference and scale association | not a premise of the magnitude bound (P2 holds for any bundle); a premise of value correctness only (M-6) | NOT REQUIRED for M-5; covered by M-6 |
| P9 | bound at every intermediate partial sum | `cb_ind__r2`: the bound is an invariant of every cycle, not only of the final sum | ESTABLISHED given P4 |
| P10 | fault and abort isolation: a block whose launch check failed contributes no term; an aborted product's partial sums never reach a result and are re-initialized by the next `first` | dropped block: `e2_fl` (`pv` cleared, no launch). No row of an invalidated product: `gh_no_row_invalid`. "No term of a dropped block reaches a cell" | **OPEN: T-F1** (follows from T-K1a, because only launched blocks feed the head) |
| P11 | structural correspondence: every cell of E2 at 4 x 4, 16 x 16, 64 x 64 is the pinned `mx_cell` at W = 56, S = 24 | `e2_st_inst` at 4 x 4 and 64 x 64 | 4 x 4 and 64 x 64 ESTABLISHED; **16 x 16 OPEN: `s42_m5_inst_16`** (STR, 0 s) |
| - | W56 converter correctness | not part of M-5 (docs/278 section 8) | Stage 5 |

**T-K1 decomposition** (Stage 3 route T-d, applied to ENG-P):

- **(a) `s42_m5_feed`, feeder level (IND, control abstraction).** The partition's head feeder emits exactly `k` valid terms per launched block (`hk` counts to `hkl`). It emits `first` only for a block launched without `pcl` (FIRST or SINGLE). A launched-K ghost per partition (reset by the FIRST's launch, increased by each launched block's `k`) stays ≤ `pka`.
- **(b) `s42_m5_delay`, array level (IND, symbolic cell (i, j)).** The cell's `v_in` and `first_in` at cycle t are the head feeder's valid and first for row i and column j, delayed by the cell's systolic distance. Proved per symbolic cell, with the cut points of route T-b at 64 x 64. Structural part: the delay chain is the pinned `cell_ctl.vh` pipeline.

**Composition for P4.**
- terms at cell (i, j) since its `first` = terms emitted by the head since the matching `first`, from (b);
- = launched K of the product, or k of a single job, from (a);
- ≤ `pka` ≤ `pkt` ≤ 32768, from (a) and `e2_k`.

That is B-4. With P1, P2, P9 and P11, `cb` gives the bound at every cell. P5 and P6 follow from (a) and (b). P10 follows, because a dropped block is never launched.

**Limitation.** T-K1 is the obligation that took Stage 3 a 125-check decomposition for the job-length invariant. The allocation (section 8) is a ceiling. If (b) times out at 64 x 64, M-5 stays OPEN at that size and the remaining obligation is stated per row.

## 3. M-6: reference derivation and association at 64 x 64

**Preserved:**
- (a) lifetime and write-only change (`s41_sca`) at 3 sizes;
- (e) isolation (`e2_lc2` AM-31 lines, `gh_am31*`) at 3 sizes;
- (b) and (c) at 4 x 4 and 16 x 16;
- (d) at 4 x 4.

**Timed out:** the steps of (b) and (c) at 64 x 64, and of (d) at 16 x 16.

**Theorem M6-T.** While a reference-using row of an accepted product is offered, its converter scale is formed from the references stored at that row and column, and these equal the references at the product's acceptance:
- `s4_ebx = vr + vc − 268 − 24`, with `vr`, `vc` the stored values (derivation, b);
- `vr = g_vr` and `vc = g_vc`, the values captured at acceptance (association, c).

The snapshot used for reference-free work changes only at its launch (d).

**Controlling clauses:** R-3 to R-8, LT-1 to LT-6; E4-20, E4-31 to E4-38, E4-78 to E4-83.

| lemma | content | form |
|---|---|---|
| M6-L1 derivation (`s42_m6_der`) | (b) as a CONSEQUENCE OF THE TRANSITION-FREE LOGIC: the converter scale selection is a combinational function of `dr`, `dsl`, `su`, `sn` and the reference registers. Proved on the extracted cone of `s4_ebx` from a FREE state. No induction and no hypothesis; the established invariants it needs (`dr < sm` of the draining slot, the slot's `su`; lifecycle list `e2_lc2`) are assumed at the cycle | depth-1 check from a free state, at 16 x 16 (sanity) and 64 x 64 |
| M6-L2 association (`s42_m6_assoc`) | (c) `vr = g_vr`, `vc = g_vc` while the configuration is IN USE. ASSUMES the established `s41_sca` lines (`sc_hold_r`, `sc_hold_c`: the references are unchanged while IN USE or held, at 64 x 64) instead of re-proving them. The step then has only the capture at acceptance and the hold to check | IND at 64 x 64 |
| M6-C composition (no solver) | `sc_assoc` follows from `sc_scale` (M6-L1) and `sc_ghost` (M6-L2) by substitution: s4_ebx = f(vr, vc) and vr = g_vr, vc = g_vc imply s4_ebx = f(g_vr, g_vc) | logic |
| M6-L3 snapshots (`s42_m6_snap`) | (d) the frame conditions `sc_snap_a`, `sc_snap_b`, `sc_snap_ca`, `sc_snap_cb` and `sc_slot_free`. The first four are properties of the TRANSITION FUNCTION (a snapshot register changes only at its launch), true from every state. Proved from a free state on the extracted cone of each snapshot register. `sc_slot_free` needs the lifecycle list (assumed, established) | depth-1 free-state checks at 16 x 16 and 64 x 64 |

**Correspondence chain (docs/278 section 9):**
- accepted product → its slot (`gh_sl`, lifecycle);
- slot → reference-using flag `su` (`p_slot_su`);
- row and column index → stored references (`sc_write_r` / `sc_write_c`: changed only by an accepted WRITE to that index);
- stored references → acceptance-time references (M6-L2);
- references → scale (M6-L1);
- scale → accumulator contribution: the scale is applied at conversion, not in the accumulator. The contribution is the cell's sum, whose bound is M-5;
- fault and cleanup state: AM-31 isolation (e).

No universal exponent slack is assumed. The launch check (`launch_bad`) remains the only guard, and no production reference generation or operand pre-scan is introduced.

**Controls:** the existing scale canary (line 210) on each new model; for M6-L2, a model in which the capture uses the next cycle's references (must fail when a WRITE follows the acceptance). **Reachability:** `c_sc_row`, `c_sca`, `c_scd` (already reached at 4 x 4); at 64 x 64, a depth-bounded cover of a reference-using row on the cut model.

## 4. M-7: refusal non-interference at 16 x 16 and 64 x 64

**Accepted:** `s41_relm` at 4 x 4. This is the cycle-aligned two-run with every register and memory compared, and an effective control.

**Theorem M7-T.** Run A gets legal inputs that contain refused operations: refused or not-ready starts, refused configuration actions, refused acknowledgments. Run B gets the same inputs with those operations removed. Then the protected architectural state of A and B is equal in every cycle. The refusal diagnostics (`cf_refused`, `st_refused`, `ack_refused`, `cf_ok`) are excluded.

**Controlling clauses:** X-1, X-2, K-10; E4-47.

**Why cycle-aligned is enough for E2.** A refused operation has no state effect and does not stall anything. That is exactly M7-L1 below, so the two runs never drift apart and no stuttering alignment is needed. If M7-L1 failed only on timing, the transaction-aligned form of section 6 would be used instead.

| lemma | content | form |
|---|---|---|
| M7-L1 one-transition non-interference (`s42_m7_one`) | from ANY state s satisfying the established lifecycle list, and for any legal input x with refused operations, δ(s, x) = δ(s, x′), where x′ is x with those operations removed. Two copies of ENG-P start in the SAME free state (a cycle-0 equality of every register and memory, legal because both copies are the same state). One step is taken and every register compared | depth-1 check, no hypothesis beyond the shared state and the established lifecycle list |
| M7-C composition | M7-T follows by induction over cycles: equal at reset; M7-L1 at every reachable state, because reachable states satisfy the lifecycle list | logic |

**Scaling.** M7-L1 is one transition of two copies, not a depth-2 induction of two diverging runs. Registers outside the cone of `start`, `cf_op` and `ack` are identical functions of identical state and inputs, and yosys removes them as equal.

**Controls:**
- the copy-B mask also removes an ACCEPTED action (the E-5-corrected control, built through both read passes and refused by preflight if identical to the plain model); it must fail on state;
- per refusal class, a cover that a refused operation of that class occurs at that size (start refused, not-ready, configuration refused, acknowledgment refused).

**No legal refused-operation scenario is excluded:** the inputs are free under the shape constraints only.

**Applicability:** M7-L1 is run at 4 x 4 (agreement with the accepted 4 x 4 result), 16 x 16 and 64 x 64.

## 5. M-8: conditional cleanup progress. Assessment

**Preserved:** safety at 3 sizes (`e2_fl`, `s41_gh4`). Progress is not proved.

**Facts from the RTL** (`pe2/stage4/rtl/mx_stream_p.v` lines 244, 283–292, 461–472):
- **F1.** The rows of a SQUASHED slot fire without being offered: `row_fire = (out_valid & out_ready) | (want & sqd)`. Their draining needs neither output acceptance nor the converter grant.
- **F2.** A slot's rows become drainable after its countdown `scd` reaches 0. The countdown advances only in enabled cycles of the partition: `enp = !stall && !conflict`.
- **F3.** `conflict` of a partition is local: one of its own rows is still owned by an earlier, undrained row.
- **F4.** An abort squashes EVERY valid slot of the partition (lines 321–322). An acknowledged fault squashes only the product's slot (line 310).
- **F5.** With the candidate's ONE converter bank (NCB = 1, `spec/pe1_5/candidate_configuration.yaml`), the round-robin pointer `rr` changes only when a row is accepted (line 468). If both partitions want the bank and the granted partition's output is never ready, the other partition is never granted.

**Theorem M8-T (conditional progress), proposed.**
- **Abort:** if the partition's `stall` input is low infinitely often, every squashed slot drains and `rpr` clears.
- **Fault:** if the acknowledgment is eventually given and the conditions below hold, the ERROR ends with IDLE.

| environment assumption | needed for | note |
|---|---|---|
| EA-1 the partition's `stall` input is low infinitely often | abort and fault cleanup (F2) | external |
| EA-2 the acknowledgment of a held ERROR is eventually given | fault cleanup | external response; the contract holds ERROR until acknowledged (X-6) |
| EA-3 the partition's `out_ready` is high infinitely often whenever its own earlier NON-squashed rows block its rows (F3) | fault cleanup only (F4: after an abort no non-squashed rows remain) | output acceptance |
| EA-4 the converter bank is granted to the partition infinitely often while it wants it | fault cleanup only, same case as EA-3 | **with NCB = 1 this is NOT a property of E2 alone** (F5): it holds if the OTHER partition's `out_ready` is also high infinitely often |

**Proof plan (safety lemmas plus a ranking argument).** There is no liveness checker and no fixed latency. Ghost rank ρ = the rows remaining in the partition's squashed slots, plus the countdown remaining:
- **M8-L1** ρ never increases while a cleanup is pending: no new launch in ERROR or while `rpr` is set (established `fl_no_start`, AM-31 lines).
- **M8-L2** in an enabled cycle (`enp`), ρ strictly decreases.
- **M8-L3** ρ = 0 implies, in the next cycle, `rpr` cleared and (fault) IDLE.
- **M8-L4** the arbiter: with NCB = 1, if both want and the granted partition's row is accepted, the grant alternates (CARB) at the next acceptance.

These lemmas are IND safety properties at 3 sizes (`s42_m8_rank`). M8-T then follows on paper by well-founded induction on ρ under EA-1 to EA-4. **A cover is not used as a proof.** Covers: one per lemma (the decreasing step reached; the cleanup completed at 4 x 4).

**Material ambiguity, for an owner decision (D-3, document 281).** Under F5, permanent output backpressure on one partition can block the other partition's NORMAL drain indefinitely. It can also block the other partition's FAULT cleanup when that partition has an earlier non-squashed row. Abort cleanup is not affected (F1, F4). The contract (r3) does not say whether this cross-partition progress dependency is acceptable shared-resource timing interference, or must be excluded (which would need an arbiter that can preempt a stalled grant: an RTL change, outside Stage 4.2).

## 6. M-11: SPLIT partition independence

**Theorem M11-T.** For the observed partition p in SPLIT mode, fix p's legal transaction sequence: its starts with their positions, K and tags; its configuration actions, aborts, acknowledgments; its stall and output-ready behaviour relative to its own rows. Then for ANY legal activity of the other partition q (product execution, reference mutation, abort, fault, cleanup, retirement, backpressure), the following are equal at corresponding transaction boundaries of p:
- the product identity (tag, position) and declared, accepted and accumulated K;
- the configuration and reference state and its association;
- the accumulator contents of p's cells;
- the finalized results (row data, row order, tags);
- the fault state, retirement and cleanup state (`pst`, `cln`, `rpr`, `sq`, `sv` of p's slots).

Timing may differ.

**Controlling clauses:** P-1; E4-65, E4-67, E4-68.

| lemma | content | form |
|---|---|---|
| M11-L1 cone isolation (`s42_m11_cone`) | the transitive cone of every per-partition register of p, and of p's outputs, contains no register or input of q, except the shared elements: the mode (`mode`, `mode_flush`), the converter grant (`g`, `rr`), and the cell enables through `conflict` of p's own rows. Stage 4 established this structurally on E1 (docs/273 M-11 STR); repeated on E2 | STR at 3 sizes, 0 s |
| M11-L2 mode | the mode changes only with both products IDLE (`fl_mode`, established at 3 sizes) and only by a mode request, which is part of BOTH partitions' sequences. A mode change is a transaction boundary of p | established |
| M11-L3 schedule independence (`s42_m11_sched`) | two copies of ONLY p's cone (q's state removed by M11-L1). The shared grant is a FREE input in each copy, independent between the copies: any q behaviour induces some grant schedule, and every schedule is allowed. p's transactions come from a shared list of rigid symbolic transactions (`anyconst`, N entries); each copy presents its own next transaction until accepted. Transaction-indexed ghosts record p's protected state at each boundary j < N in each copy and ASSERT equality when both copies have passed boundary j | IND (two-run, transaction-aligned) |

**AM-31 interaction.**
- `rpr` and `c_blocked` are per partition: `c_blocked` reads `rpr[cp]` only.
- M11-L1 includes `rpr[p]` in p's cone and checks that `rpr[q]` is not in it.
- M11-L3 includes p's aborts in p's sequence, so the protection's effect on p is compared.
- Simulation already run: `life_abort_live_split_p1_8_c`, `ps_abort_p1_8_c__e2`, `ps_fault_p1_abort_64_c__e2`.

**No global idle** is assumed or required. The only global condition is the mode change (M11-L2), which the contract requires.

**Non-vacuity:**
- covers in M11-L3: p completes a product while the two copies' grant schedules differ; p's transaction boundary j = N − 1 reached in both copies;
- environment assumptions (legal inputs only): the grant is eventually given while p wants it, in each copy (EA-4 of section 5). Without it, p could be blocked forever in one copy, and the relation would hold vacuously.

**Local-to-global argument.**
- By M11-L1, p's next state depends on q only through the shared elements.
- The grant is free in M11-L3, so M11-L3 covers every q behaviour.
- The mode is a boundary of both by M11-L2.
- So for every q behaviour, p's boundary states equal those of the run with q idle.

**Bounded N.** M11-L3 compares N transactions, proposed N = 4: a FIRST, a CONT, a LAST, and one more start or abort. The extension to unbounded sequences is by product-boundary induction. At p's IDLE boundary the protected state is the configuration and reference state plus IDLE control, which M11-L3 compares. A run of products is a sequence of N-bounded segments that each start from equal IDLE states. This is an argument on paper, recorded for review (D-4).

**Controls:**
- M11-L3 with one copy's p transaction j altered: must fail;
- M11-L1 STR control: a mutated netlist with one q register wired into p's cone must be found.

## 7. M-4 (relation and K accounting): applicability

**E2 results:**
- the K group `e2_k` at 3 sizes (docs/279);
- the relation `s41_relm` at 4 x 4.

**Superseded on E2 and kept as E1 records:** the Stage 4 `k_*` checks (the E1 → E2 change is in their cone; docs/276 section 14).

**Proposed:** the larger-size relation is M7-L1 (section 4), which covers M-4's refusal part. The cell-level accumulated-K items are T-K1 of section 2.

**Not claimed:** E2 closure from the small size of AM-31.

## 8. Revised per-job allocation (PROPOSED: needs approval before execution)

**Default:** 300 s per check; no exception is proposed. **Remaining capacity** (per allocation, after Stage 4.1 and the K reproof): MA-1 1,014.6; MA-2 576.3; MA-3 588.9; MA-4 958.3; MA-5 340.7; MA-6 514.8; MA-7 1,298.6; MA-8 570.0; SA-1 1,480.0; DG 600.0. These sum to 7,942.2 s, against a cumulative 10,393 − 2,449.8 = 7,943.2 s; the per-allocation remainders of docs/275 sum to 10,392, which accounts for the 1.0 s.

**Common to every row:** "4 x 4: base / step / cover / control" are a depth-2 base, a depth-2 step, a cover at depth ≤ 26 and a control at depth ≤ 14. "Free-state" checks are depth 1 from a free state. Every check needs its established prerequisites at the same size.

**M-2, MA-1 (970 of 1,014.6):**

| check | sizes | limits (s) | total |
|---|---|---|---|
| `s42_m2_ctl` | 4 x 4 (base, step, cover, control); 16 x 16 (base, step); 64 x 64 (base, step) | 30, 30, 30, 30; 60, 60; 100, 300 | 640 |
| `s42_m2_mem` | 4 x 4 (base, step, control); 16 x 16 (base, step); 64 x 64 (base, step) | 30, 30, 30; 30, 60; 60, 90 | 330 |
| `s42_m2_cut_str` | 3 sizes, STR | 0 | 0 |

**M-5, MA-4 (950 of 958.3):**

| check | sizes | limits (s) | total |
|---|---|---|---|
| `s42_m5_feed` | 4 x 4 (base, step, cover, control); 16 x 16 (base, step); 64 x 64 (base, step) | 30, 30, 60, 30; 60, 60; 100, 280 | 650 |
| `s42_m5_delay` | 4 x 4 (base, step, control); 16 x 16 (step); 64 x 64 (step) | 20, 30, 20; 60; 170 | 300 |
| `s42_m5_inst_16` | 16 x 16, STR | 0 | 0 |

**M-6, MA-5 (290 of 340.7) and MA-6 (510 of 514.8):**

| check | alloc | sizes | limits (s) | total |
|---|---|---|---|---|
| `s42_m6_assoc` | MA-5 | 64 x 64 (base, step); 4 x 4 control | 60, 200; 30 | 290 |
| `s42_m6_der` | MA-6 | 4 x 4 control; 16 x 16 free-state; 64 x 64 free-state | 30; 60; 170 | 260 |
| `s42_m6_snap` | MA-6 | 16 x 16 (free-state, `sc_slot_free` step); 64 x 64 (free-state, step) | 30, 60; 60, 100 | 250 |

**M-7 and M-4 relation, MA-3 (490 of 588.9):**

| check | sizes | limits (s) | total |
|---|---|---|---|
| `s42_m7_one` | 4 x 4, 16 x 16, 64 x 64 free-state | 30, 60, 250 | 340 |
| `s42_m7_one` control | 4 x 4, 64 x 64 | 30, 60 | 90 |
| `s42_m7_one` covers | 16 x 16, per refusal class | 60 | 60 |

**M-8, MA-7 (650 of 1,298.6):**

| check | sizes | limits (s) | total |
|---|---|---|---|
| `s42_m8_rank` | 4 x 4 (base, step, cover, control); 16 x 16 (base, step); 64 x 64 (base, step) | 30, 30, 60, 30; 60, 60; 100, 280 | 650 |

**M-11, MA-8 (360 of 570.0) and a transfer request:**

| check | sizes | limits (s) | total |
|---|---|---|---|
| `s42_m11_cone` | 3 sizes, STR | 0 | 0 |
| `s42_m11_sched`, p = 0 and p = 1 | 4 x 4 (base, step, cover, control) each | 30, 60, 60, 30 | 360 |

**Transfer request (D-2): SA-1 → MA-8, + 1,160 s, for `s42_m11_sched` at 16 x 16 and 64 x 64.** Per partition the limits are 16 x 16 (60, 120) and 64 x 64 (100, 300), for both partitions. SA-1 would become 320, and nothing mandatory depends on SA-1 (docs/279 section 3).

**Totals:**

| | s |
|---|---|
| proposed within the current allocations | 4,220 |
| with the transfer | 5,380 |
| unallocated, from the 7,942.2 | 2,562.2 |

**Order (dependency-aware):**
1. STR checks (`s42_*_cut_str`, `s42_m5_inst_16`, `s42_m11_cone`);
2. the 4 x 4 rungs of every lemma with their controls;
3. the 16 x 16 rungs;
4. the 64 x 64 rungs.

**Stop rules:**
- a lemma's timeout or failure stops that lemma's ladder only (obligation-scoped);
- a failure that is a functional counterexample stops all execution: it is preserved and a separate corrective release is requested (docs/278 section 5);
- no automatic retry.

**Simulation:** none planned; the remaining 14 attempts are a reserve.

**Review:** every new model passes a non-author review of its properties, assumptions, cuts and ghosts BEFORE its first solver attempt (docs/278 section 3). This document itself was reviewed in document 281.
