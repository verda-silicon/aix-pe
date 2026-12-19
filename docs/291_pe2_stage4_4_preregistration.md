# 291. PE-2 Stage 4.4: preregistration of the compositional verification packages

> Status: **PREREGISTRATION, committed and pushed before any execution under it** (owner, docs/290 section 2). Branch `pe2/stage4.4` from `11a65f0`. Candidate E2 `pe2/stage4/rtl/mx_stream_p.v` at `b1e0f11`, unchanged (sha256 `aced694c…`). Runner `tools/pe2_s44_formal.py` with one module per package (`tools/pe2_s44_m8.py`, `_m2.py`, `_m6.py`, `_m7.py`, `_m11.py`). Harness files are under `formal/pe2_s44/`, and the plan is `results/pe2_s4/plan_formal_s44.json`. Each model was reviewed by an independent non-author reviewer before its first execution (section 8). No timed-out check is rerun. No simulation, synthesis, second solver, tool installation, parameter change or CI.

## 1. Allocation and order

| allocation | package | ceiling (docs/290) | preregistered limits | ledger balance before |
|---|---|---|---|---|
| MA-7 | M-8 4x4 groups (M8-T, M8-L, M8-A, M8-K) | 220 | 218 | 607.0 |
| MA-1 | M-2 4x4 L1b, L3, O | 150 | 146 | 939.5 |
| MA-6 | M-6 snapshot-path derivation, frame (structural + lifecycle), association 16x16 | 180 | 135 | 193.9 |
| MA-3 | M-7 16x16 components | 130 | 105 | 145.9 |
| MA-8 | M-11 4x4 components + stutter lemma A-1 | 290 | 288 | 292.9 |
| **total** | | **970** | **892** | |

**Cumulative ceiling and charging.** The cumulative ceiling (10,393 s) is unchanged: 3,719.3 s are used, so at most 4,611.3 s will be used after this stage. Each package is charged only to its allocation.

**Run guard.** Before it starts anything, `run44` checks that the Stage 4.4 recorded cost plus the pending limits stays within the package ceiling, and that the ledger balance covers the pending limits plus a 2 s margin.

**Execution order (docs/290: foundational drain timing and accounting first):**
1. MA-7 (M-8);
2. MA-1 (M-2);
3. MA-6 (M-6);
4. MA-3 (M-7);
5. MA-8 (M-11).

Each allocation runs as one separate command, `python3 tools/pe2_s44_formal.py run <ALLOC>`.

**Stop rules (policy 2, scoped per obligation):**
- A check whose prerequisite is not PASS / EXPECTED_NEGATIVE is NOT_RUN. A failed prerequisite blocks only its dependents, never another allocation.
- VACUOUS, INFRA_FAILURE or NEGATIVE_CONTROL_FAILED stops the batch of that allocation.
- No retry, no larger limit, no transfer. No reformulation after a failed check without a further decision.

## 2. M-8 (MA-7): per-obligation groups and the last-contribution lemma

**Groups** (`formal/pe2_s44/m8_props.vh`; the lifecycle list and `S42_DR` are assumed, both established at 4x4):

| group | asserted | assumes | role |
|---|---|---|---|
| **M8-T** drain timing and ownership | the S42_M8 safety lines (`m8t_fp_*`, `m8t_fs_*`, `m8t_ts`, `m8t_x`, `m8t_hjs`, `m8t_single`, `m8t_pnew`) and the per-row first-term and ownership lines (`m8t_f`, `m8t_own`, `m8t_fc`; review R-9 B1): 2 × 9 + 2R + 4 | S42_DR | foundational |
| **M8-L** last contribution | section 2.1; with S42_M5C asserted in the same model (it has no assume mode) | M8-T, S42_DR, S42_M5H (17 lines, `s42_m5h3` established) | the drain-timing premise |
| **M8-A** abort-cleanup rank | `m8a_r1_*`, `m8a_r2_*`, `m8a_r3_*`, `m8a_c` (as S42_M8) | M8-T, S42_DR | progress measure, abort cleanup |
| **M8-K** cleanup identity | `m8k_psl` | S42_DR | no identity reuse |

### 2.1 The exact lemma (docs/290 section 2, M8-T)

**[m8l_last].**
- **Hypothesis:** for the draining slot S of partition p, row lr is final and not yet drained (`scd[S] = 0`, `lr ≤ sel[S]`, `dr[p] ≤ lr < sm[S]`).
- **Conclusion:** for every position l < `sn[S]` of that row, the cell has processed the token whose index is `kE[S]`, and its slot tag is S's current generation.
- **`kE[S]`** is the end index of S's current block. That equals S42_M5H's `g_lk` at the block's launch, which is the product's cumulative launched K.
- **With S42_M5C's `m5_n`** (count = index of the last term processed), the cell's term count equals `kE[S]` when the row becomes available.
- This is the last contribution, not the first-term arrival. M8-T's `m8t_fs` (first term) is kept separately.

**Supporting lines:**
- the end index: `m8l_kg`, `m8l_chd`, `m8l_hl`;
- the exact countdown while emitting, and the bound after it: `m8l_emit`, `m8l_done`. At a launch `scd = K + N − 1`; it decrements once per enabled cycle, then `sel` advances;
- block shape against slot shape: `m8l_shape`, `m8l_pshape`;
- block width: `m8l_pn`;
- mode-change validity: `m8l_v`;
- a live product's slot is the head's job's slot: `m8l_nw`;
- the newer slot's first-term progress: `m8l_ft`;
- the row chain behind the last term: `m8l_row`, with tags `s44_sr`;
- the symbolic row's cells behind the last term: `m8l_cell`, with tags `s44_sq` and a generation bit per slot.

**Exact timing (reviewed).** Let age = enabled cycles since the last term was emitted.
- The last term is presented at local row age + 1.
- Cell (lr, l) has processed it once age ≥ lr + l.
- Row lr becomes final at age = N − 1 + lr.

So finality coincides exactly with the last term's passage through column N − 1 (no slack).

**What it gives, and what it does not.**
- With `m5_acct` (accepted K = launched K + staged block) and the FINAL accounting (`k_last_stg`, `e2_k`), the count at availability equals the product's accepted K. That composition is written in the submission, not proved by solver.
- The accumulated VALUE equality (M-4 cell level) additionally needs the value-level argument. This lemma supplies its timing premise.

### 2.2 Checks

| check | depth | limit | needs |
|---|---|---|---|
| `s44_m8t_base` / `_ind` / `_cover` / `_canary` (4x4) | 8 / 2 / 16 / 16 | 25 / 20 / 15 / 12 | e2_lc2, s42_dr |
| `s44_m8l_base` / `_ind` / `_cover` / `_canary` | 8 / 2 / 16 / 16 | 30 / 30 / 20 / 14 | + M8-T, s42_m5h3 |
| `s44_m8a_base` / `_ind` / `_canary` | 6 / 2 / 16 | 12 / 12 / 10 | + M8-T |
| `s44_m8k_base` / `_ind` / `_canary` | 6 / 2 / 16 | 6 / 6 / 6 | e2_lc2, s42_dr |

**Progress (paper, per obligation):**
- abort cleanup: by the M8-A rank under EA-1 (array enabled infinitely often);
- fault cleanup: as abort cleanup, plus normal service of older rows, which needs the grant (D-2: not met by E2; docs/293);
- no whole-partition quiescence is claimed.

## 3. M-2 (MA-1): output-data correspondence at 4x4

Design by the package author; record in the scratch design note, reproduced in substance here.

**L1a (assumed): the accepted Stage 4.1 `e2_pm2m` (`e2_pm2m_base_4x4k4`, `e2_pm2m_ind_4x4k4__r2`, model `pm2:4x4k4` sha `069b4c03…`).**
- It establishes `e_data` (the small memories compared), `e_out` (without `out_data`), `e_scalar`, `e_job`, `e_row`, `e_col`, `e_cell` (valid/first only), `e_ref` and `e_tied`.
- It does NOT establish `e_wport`, `e_cin`, the snapshot or scale relation, or `out_data`. Those are asserted here.
- The L1a lines are assumed in the shared-memory machine. **Run correspondence, both directions** (review R-9 (c)):
  - every shared-machine run is an `e2_pm2m` run, with u1's memory copies equal by `e_data`'s induction;
  - conversely, a result proved on the shared machine transfers to the real pair, by the same induction.
  - **Hypothesis:** both engines start with equal operand buffers and the loader ports are tied off (as in `pm2_top`). **M-2 at this scope does not cover the load paths.**
- Provenance: `e2_lc2` ran with `engp_props.vh` `2c20972b`. The current file `08485882` differs only in the ghost group; the lifecycle list is unchanged.

**The steps:**
- **L1b** asserts `e_wport` and `e_cin`. Its control unshares `bufA` and must fail on `e_cin` only.
- **L3** asserts `l3_plain`, `l3_ref` and `l3_scale` at a symbolic slot, row and column, assuming L1b.
- **O** asserts that for an offered row both converters read the same physical row (`prow`) of the same slot (`slot_g`).
- L3 and O run only after the L1b control is FOUND and the L1b cover is reached (review R-9).

**Observable output data (construction (b), paper).** `out_data` is free under the control abstraction, so equality comes by composition:
- equal `sn` (L1a), equal `slot_g` and `prow` (O), equal scale (L3);
- equal accumulator and flags of the selected cell, from:
  - (i) reset at cycle 0 (the pinned `mx_cell` resets every register asynchronously; review R-9 (a) corrected the author's note);
  - (ii) equal enables, equal boundary inputs (`e_cin`) and equal `mode` for the cut multiplexer, cycle by cycle;
  - (iii) the deterministic pinned cell (structural instance correspondence);
- the identical pinned `win2f32`.

**Scope** (review R-9 (b)):
- equality on cycles with a valid row offered;
- `out1_data = out_data` under NCB = 1;
- a row ≥ R gives `+0`.

**Paper steps that remain:**
- the run correspondence;
- the stub-to-concrete transfer;
- cell-array equality by reset and induction;
- the per-column assembly.

**Checks:**

| step | base | step | cover | control |
|---|---|---|---|---|
| L1b | 4 / 12 s | 2 / 12 s | 14 / 12 s | 6 / 8 s |
| L3 | 6 / 22 s | 2 / 22 s | 14 / 10 s | 14 / 14 s |
| O | 4 / 8 s | 2 / 10 s | 14 / 8 s | 12 / 8 s |

## 4. M-6 (MA-6)

| group | content | sizes | check |
|---|---|---|---|
| **M6-DP** (new; review R-9 B3) | the snapshot path of M6-L1: an offered row without references has scale `sea[slot, physical row] + seb[slot, column] − 292` at the symbolic row and column. A combinational induction step | 16x16 (20 s); control 4x4 offset 25 (15 s) | — |
| **M6-FS** structural frame, **without the lifecycle list** | a snapshot entry at the symbolic row or column changes only after a launch without references into its slot; a slot's `su` changes only at a new launch into it. True in every state (E2 lines 347-355 are the only writer) | 16x16 (8 s), 64x64 (10 s); control 4x4 (5 s) | — |
| **M6-FL** lifecycle part | a launch without references is not a continuation. A combinational consequence of the assumed `p_stg_live` (review R-9: it adds no evidence beyond `e2_lc2`; kept as the explicit link) | 16x16 (12 s), 64x64 (15 s); control 4x4 (5 s) | — |
| **M6-L2** association | the established Stage 4.2 model `g42:m6a` at 16x16 | base 15 s, step 30 s | needs `s41_sca` at 16x16 |

- **Withdrawn (review R-9 B1, B2): the symbolic-column reference-path derivation (S44_M6DS).** It is word for word Stage 4.1's `sc_scale`, which timed out at 64x64. It is kept in the file for the record, and no check uses it. **M6-L1 at 64x64 stays open.**
- **Temporal association (composition, paper).** The scale at drain is derived from what was captured at launch:
  - reference path: M6-L2 (ghost = references while IN USE) with `l_inuse` / `p_error_slot`, then M6-L1 (S42_M6D per column, established at 16x16);
  - snapshot path: M6-FS + M6-FL (frame) + `s42_m6sf` (a slot is not relaunched while valid) + M6-DP;
  - `su` stable while valid (M6-FS).
  - Established at 16x16 only, if every check passes. At 64x64 the reference-path derivation is open.

## 5. M-7 (MA-3): 16x16 components

The Stage 4.2 masked-input relation (copy B with every refused or not-ready input removed), with its masks unchanged (`formal/pe2_s44/m7_top.sv`, `m7_obs.sv`).

**State and outputs:**
- Each check assumes the state components ctl, mem and arr equal in cycle 0 and asserts ONE in cycle 1.
- `out` is asserted in cycle 0 at an arbitrary equal state. With state equality in every cycle, this gives output equality in every cycle.
- **Not compared, as inherent responses to the masked input:** `st_refused`, `cf_refused`, `ack_refused`. `cf_ok` IS compared, because a masked input is never accepted.
- **The operand write ports are tied to zero in both copies** (review R-9 F1). That matches the target relation M7-T and the lifecycle proof `e2_lc2`, which assumed the list only with tied writes. The buffers are therefore never written, and the buffer component is withdrawn.

**The control (4x4):**
- Copy B also loses ACCEPTED configuration actions, and only the state components ctl and mem are asserted, so a found control is a state failure.
- It shows the harness detects state loss. It does not show non-vacuity of the 16x16 models, which have no cover (review R-9 F2).

**Checks:** ctl 25, mem 20, arr 20, out 20, control 20 (depth 3, E-7).

## 6. M-11 (MA-8): 4x4 components and A-1

**Relation and grant:**
- Two copies of E2 in SPLIT. R_P (ctl / mem / buf / arr, every P bit in exactly one) is assumed in cycle 0. One component, or the outputs, is asserted per check.
- **The grant is an external schedule:** E2's arbitration wire `g` is cut in both copies, and the cut values are assumed equal (`a_gsched`).
- **P's offer (`out_valid[P]`), row, tag, last, status and converter scale are PROVED** in the out component, not assumed. So is P's cell-input boundary (`a_h`, `v_h`, `f_h` of P's rows, the B entry, `en[P]`).
- Data values are free under the abstraction; data equality is the M-2-style composition.
- **Grant-schedule equality is not progress** (D-2).

**Disclosures** (review R-9):
- (i) **B0 scope for P = 1.** `a_pwb` makes B0 writes equal, including when partition 1 does not share B0, so Q's legal B0 loads with different data are not covered for P = 1.
- (ii) The data composition needs two runs from the same initial state (memories without reset).
- (iii) **`e2_lc2` and `s42_dr` are assumed under the grant cut.** Sound on paper: neither mentions `rr` or `g`.
- (iv) **Condition LC-W (from the M-7 review, applies here).** The M-11 models keep live loader writes, because the loader writing P's resources and Q's resources is part of part B. The assumed lifecycle list was established only with the write ports tied (`fc_top_p.sv`). Two list lines (`l_gate`, `l_fail`) read launch outcomes, which depend on loader-written block maxima. **Any M-11 result is therefore conditional on the lifecycle list holding under live loader writes, which is NOT established.** Re-establishing `e2_lc2` with live writes is proposed as the first item of the next allocation (docs/294).

**A-1 stutter lemma** (`formal/pe2_s44/m11_a1.vh`): when P's offered row is not accepted, P's staging, product state, accounts, references, snapshots and drain pointer are unchanged unless an excluded event occurs (`acc`, P's accepted configuration action, `ack_ok`, `abort`, `launch`). The reviewer found it true in every state. The offered-row fields are not in it (review note).

**Checks:**
- per partition: ctl 24, mem 20, buf 20, arr 20, out 24, control 20 (ctl + mem only, a state failure);
- A-1: base 6, step 6, cover 10, control 10.

**Part B at 4x4** is established only if all five components of a partition pass, for that partition.

## 7. Exact candidate applicability

| item | value |
|---|---|
| design | E2 `mx_stream_p.v` sha256 `aced694c…` (git blob `5c97d2fc`, unchanged since `b1e0f11`) |
| configuration | 4x4k4 `4e3c3c4ad3d4d163`; 16x16k128 `cb8784db64cc7f38`; 64x64k128 `506e7deaab1d0b3a` (candidate-reduced labels recorded per check) |
| abstraction | the control abstraction (`formal/pe2_pd/stubs.sv`, `cell_ctl.vh`); M-6 64x64 groups without the conflict cut (`cut=False`) |
| pinned snapshot | `be36f63`, tag `pe1_5-conditional-closure` (unmoved) |
| per check | model sha256, defines and the configuration read-back in each ledger line and manifest |

## 8. Non-author review R-9 (before execution)

Five independent reviewers (none wrote the models) read the actual models and built artifacts. Nothing was run.

| package | verdict | blocking findings and dispositions | non-blocking (recorded above) |
|---|---|---|---|
| M-8 | 4 blocking | B1: per-row ownership lines missing from M8-T (CTI on `m8t_x`): **added**. B2: `m8l_hl` false after a mode change (reachable trace): **guarded by `s44_v`**. B3: CTI with N = 0: **`m8l_emit` asserts N ≠ 0; `m8l_pn` added**. B4: CTI on shape at CONT/LAST: **`m8l_pshape` added**. Recommended lemmas `m8l_v`, `m8l_nw`: **added** | the line tags of multi-line asserts; no cover check for M8-A / M8-K (their controls show reachability) |
| M-2 | no blocking defect | — | (a) the cell-reset fact corrected; (b) scope (valid cycles, `out1_data`, row ≥ R); (c) the converse run correspondence and the tied-loader hypothesis; provenance of `engp_props.vh`; L3 / O gated on the L1b control and cover: **applied** |
| M-6 | 3 blocking | B1: the symbolic-column derivation repeats a timed-out formulation: **withdrawn**. B2: control limit too tight: **withdrawn with it**. B3: snapshot-path derivation missing: **M6-DP added; `su` frame lines added** | M6-FL adds no evidence beyond `e2_lc2` |
| M-7 | no blocking defect | — | F1: live writes not covered by the established lifecycle list: **writes tied; buffer component withdrawn**. F2: the control does not show non-vacuity at 16x16. F3: `wa_row` ≥ R wraps (L-1) |
| M-11 | no blocking defect | — | the B0 scope for P = 1; the base case; the lemmas under the cut; a cover on `va` (not added); offered-row fields in A-1 (not added) |

**Confirmation round R-9b, on the revised models, before execution: no blocking defect in any package.**

- **M-8:**
  - The restated row lines are line-for-line copies.
  - The B2 to B4 fixes and `m8l_v` / `m8l_nw` are true and inductive by the reviewer's reasoning. `m8l_v`: a mode change requires every slot invalid (E2 lines 207 and 211).
  - Risks (outcomes, not defects): the M8-T base carries most of S42_M8, whose Stage 4.2 base timed out. The M8-T step is the first test of the row lines' inductiveness. M8-L and M8-A depend on M8-T.
- **M-6:**
  - M6-DP is correct for both partitions in SPLIT and FULL, and the `su` lines are true in every state.
  - Paper steps that remain in the temporal association:
    - (a) a launch without references writes the snapshot into the slot on the same edge as it sets `su = 0` and `sv`;
    - (b) `sv` continuity from launch to drain;
    - (c) `out_valid ∧ su → IN USE` (from established lines, not asserted);
    - (d) block maxima are constant in the model (loader writes tied), so "captured at launch" is an index and slot correspondence.
  - M6-L1 is established only at 16x16 on both paths. 64x64 is open.
- **M-7:**
  - The tie-off is complete and character for character the Stage 4.2 one. The memory audit holds.
  - The stale 16x16 directories built with live writes are not reused: every M-7 build starts from an empty directory.
  - F3 no longer applies.

## 9. Erratum E-8 (runner defect; committed before any check started)

**What happened.** The first `run MA-7` (ledger n 985) was REFUSED by the preflight with "results/pe2_s4/plan_formal_s44.json is not committed". The file was committed (`fc46b45`), so that message was wrong. **No check started**, and the 14 MA-7 checks were recorded NOT_RUN (PREFLIGHT_REFUSED, n 986 to 999).

**Cause.** `run44` patches the Stage 4.2 module's `plan42` with the Stage 4.4 plan before it calls the Stage 4.2 `run`. The preflight's `plan44()` then compared the Stage 4.4 names with the patched `plan42`, found every name overlapping, and failed. The failure was reported as an uncommitted plan.

**Fix.** The original `plan42` is captured at import (`_PLAN42`). Nothing in any model, plan entry, limit or allocation changes, and the plan file is unchanged. Precedent: erratum E-6 (docs/279).

**Rerun.** The same MA-7 batch runs once; a refused preflight starts nothing, and `Batch.started()` counts attempts only.

## 10. Erratum E-9 (runner defect of the same class; committed before any MA-6 check started)

**What happened.** The first `run MA-6` was REFUSED by the preflight: "model g42:m6a:16x16k128: BUILD FAILED: RecursionError". **No check started.**

**Cause.** `build44` falls back to the Stage 4.2 builder for `g42:` models (M6-L2 reuses `g42:m6a`). Inside `run44`, `T.build` is patched to `build44`, so the fallback called itself. `negative_ok44`'s fallback to the Stage 4.2 control rule had the same latent defect (unused so far).

**Fix.** The original Stage 4.2 builder and control rule are captured at import (`_BUILD42`, `_NEG42`). No model, plan entry, limit or allocation changes. MA-7 and MA-1 had already run correctly: they use only Stage 4.4 builders.
