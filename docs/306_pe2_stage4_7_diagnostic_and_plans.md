# 306. PE-2 Stage 4.7: diagnosis of the RF-1 counterexample (`m8t_fs_d`), and the plans for RF-1b, RF-2 decomposition, the XK-0 covers, the I-2 control and M-5 Q-1 at 64x64. PLANS, not executed

> Status: **diagnosis of an executed diagnostic, and PLANS** (owner, docs/304 sections 1 and 2). The only solver runs of Stage 4.7 are those of docs/305 (results in docs/310). **No check proposed here is authorized or was run.** E2 `b1e0f11` unchanged.

## 1. RF-1: the `m8t_fs_d` counterexample (S46-2)

**Trace:** `s46_m8t_ind_4x4k4__trace` (R47-T, 0.4 s, EXPECTED_NEGATIVE), `results/pe2_s4/traces/s46_m8t_ind_4x4k4__trace.vcd`. The model is `g46:m8t:4x4k4`, sha `a7661936…`, **byte-identical** to the failed check (preflight). It failed on the **same** assertion, `formal/pe2_s44/m8_props.vh:80` (`m8t_fs_d`). It is a diagnostic, never evidence, and not a retry; `s46_m8t_ind_4x4k4` stays DUT_FAILURE.

The line (partition p, its draining slot sD = {p, dsl[p]}): `!(sv[sD] && scd[sD] == 0) || fpD >= sel[sD] + 1` — a final row of the draining slot has been passed by the job's first term (`fp`: rows the first term has passed, a ghost reset at the slot's launch).

### D-a, the failing state (induction steps 0, 1, 2 at VCD times 0, 10, 20)

| signal | step 0 | step 1 | step 2 |
|---|---|---|---|
| `pv` | 11 | 00 | 00 |
| `launch_ok` | 11 (both partitions launch) | 00 | 00 |
| partition 1 staged job `pm[1]`, `pk[1]`, `pn[1]`, `ppos`, `pu` | 1, 1, **0**, SINGLE, 0 (no references) | | |
| `wsl` | 11 (partition 1 allocates slot 3) | 00 | 00 |
| `sv` | 0000 | 1010 (slots 1 and 3) | 0010 |
| `dsl` | 11 | 11 (slot 3 is partition 1's draining slot) | 01 |
| `scd[3]`, `sel[3]`, `sm[3]` | (free) | **0**, 0, 1 | |
| `fpD` of partition 1 | (free) | **0** | 0 |
| `tokfirst` | 0 | 0101 (rows 0 and 2: row 2 is partition 1's head row, so SPLIT) | |

- **Step 0 → 1:** partition 1 launches its staged SINGLE with k = 1 and **n = 0**. E2 line 331 (a SINGLE: a new slot) sets `scd[3] <= pk + pn − 1 = 1 + 0 − 1 = 0` and `sel[3] <= 0`. The ghost `fp` of the new slot is reset to 0 at the launch.
- **Step 1:** slot 3 is valid with `scd = 0`, so row 0 counts as final, but the first term has not yet passed row 0 (`fpD = 0 < sel + 1 = 1`). **`m8t_fs_d` fails at partition 1.**
- Partition 0's simultaneous launch (k = 4, n = 1, `scd[1] = 4`) is consistent. The other free-state inconsistencies of step 0 (`hk[0] = 15` with `hkl[0] = 0`, `sm[0] = 0`, `scd = 248` of the invalid slots) do not feed the line.

### D-b, reachability (with evidence, as docs/305 section 2 requires)

- **No established lemma excludes the state.** The model assumes the lifecycle list, `s42_dr` and ILK-0; none of them constrains `pn`. The line `[m8l_pn]` (`m8_props.vh:147`, `!pv[p] || pn[p] != 0`, added after review R-9) is in the M8-L group, which was never run. XK-0's `xk_pv` bounds `pk`, not `pn`.
- **An argument from E2's text, for review (not a proof):** `pn[p]` is written only at reset (with `pv[p] = 0`) and at `acc[p]` (E2 lines 272, 278), together with `pv[p] <= 1` from the presented `n`. Under NA-K (`fc_top_p.sv` lines 40-41: `n ≥ 1` on every start), every accepted start has `n ≥ 1`. `pv[p]` is set only at `acc[p]`. So `pv[p] → pn[p] ≥ 1` is an invariant from reset. It is inductive on its own. This is the line `[m8l_pn]`.
- **Classification: unreachable under NA-K by this argument; not yet established by a check.** The state is a counterexample to induction of M8-T as stated. It is not shown reachable, and its unreachability rests on the argument above until RF-1b (section 2) checks it.
- **Without NA-K the state is reachable on E2:** a SINGLE without references with n = 0 is accepted (`pos_ok` reads neither m nor n without references). This is the D-K′ finding (docs/302 section 5, docs/307 section 3).

### D-c, harness

None involved. Single-engine model on `fc_top_p.sv`; no cut point.

### D-d, ownership

The violating update is E2's slot timer load `scd <= pk + pn − 1` at launch. With n = 0 it makes row 0 "final" in the launch cycle. The ghost `fp` is correct.

### D-e, observability

- If it were reachable (an n = 0 start, possible only without NA-K), row 0 would be drained (or offered, with every column masked by `gj < sn = 0`) **before the job's first term reaches it**.
- The first term would then enter the row and set `own` for a slot that has already retired. That is a real ownership hazard (a row owned by no slot; the next job's first term would see `conflict`), read from the text only.
- Excluded by NA-K on E2; removed on E3 by D-K′ (n ≥ 1 checked locally). No defect on legal inputs is indicated.

### Reformulation RF-1b (plan, not run)

- **M8-T unchanged**, with two shape lines **asserted jointly** (strengthening the inductive invariant; not assumed): `!pv[p] || pn[p] != 0` (the `[m8l_pn]` statement) and `!pv[p] || pk[p] != 0` (as `xk_pv`, which covers k = 0 in the same timer load). New define `S48_SHP`, new names.
- Prerequisites: as RF-1 (`s46_m8t_base_4x4k4` stays valid for the unchanged lines; a new base covers the two added lines).
- Checks at the docs/291 limits (72 s from MA-7, balance 583.3 s): base bmc 8 (25 s), step induction 2 (20 s), cover 16 (15 s), control 16 (12 s, `[p_canary44]`).
- **Expected, not shown,** to remove this counterexample. A further one is diagnosed before any change. Then M8-L (94 s) and M8-A (34 s) as preregistered for RF-1, under new names.
- On E3 the two lines hold without NA-K (D-K′).

## 2. RF-2: a componentwise output-bundle decomposition (S46-3)

`u_out` (`formal/pe2_s46/m11o_obs.sv`) asserts, in cycles 0 and 1 of the one-step unwinding, `oa == ob && ia == ib && (va ? ea : 0) == (vb ? eb : 0)`: all of P's outputs, P's cell-input bundles (valid or not), and the converter scale of every column while P is offered. Both partitions timed out at 24 s (P = 0 in step 2, P = 1 in step 1).

**Decomposition (each a separate assertion in the identical two-copy model, same assumptions, same depth 3):**

| component | asserted | covers |
|---|---|---|
| **O-IF** | `oa == ob` | timing and identity: `ready`, `busy`, `out_valid[P]`, P's row, last and tag while offered, refusals, acknowledgments, configuration outcome, product and configuration state, `a_use`, accepted K, `b_use` — per cycle, so **order and timing** too |
| **O-E[j]**, j = 0 .. C − 1 | `(va ? ea[11j +: 11] : 0) == (vb ? eb[11j +: 11] : 0)` | the scale of column j of the served row (data) |
| **O-A[i]**, each row i of P | `ia` bits of `a_h[i][0]`, `v_h[i][0]`, `f_h[i][0]` | row i's input bundle (data and validity), **valid or not** |
| **O-B[j]**, j = 0 .. C − 1 | `ia` bits of P's B entry input of column j (`b_v[0][j]` for P = 0, `cut_w[j]` for P = 1) | column j's input (data), valid or not |
| **O-EN** | `ia` bit `en[P]` | the array enable |

- **Completeness (checked structurally before any run):** the bit sets of the components partition the `u_out` comparison exactly: every bit of `oa`, `ia` and the masked `ea` appears in exactly one component; a pure-Python test over the elaborated observer port map. So the conjunction of the component results is `u_out`, and nothing is masked: invalid tokens are compared, as docs/299 requires.
- **Soundness of the split:** every component is checked in the **same** model with the **same** assumptions (R_P in cycle 0, the equal grant schedule, the lifecycle list, `S42_DR`, XK-0 in both copies, L-1a). No component is assumed in the proof of another, so there is no circularity: the conjunction of the bounded results is the bounded `u_out` result.
- **Data correspondence:** under the control abstraction the cell arithmetic is the same `mx_cell` in both copies, so equal cell-input bundles (O-A, O-B, O-EN) and equal scales (O-E) give equal result words (the M-11 composition of docs/291).
- At 4x4 per partition: 1 + 4 + 2 + 4 + 1 = **12 checks**; two partitions, 24.
- **Controls:** for each partition, the Stage 4.6 control (P's abort free per copy) applied to O-IF (must fail on O-IF) and to O-A[first row of P] (must fail on O-A); 4 controls.
- **Proposed limits:** components 8 s each (192 s), controls 12 s each (48 s): **240 s**. One chain per partition (stop at the first failure or timeout). Prerequisites as RF-2 (LC-W 4x4 live, `s46_drc` established, XK-0 4x4).
- **Hypothesis (not verified):** the Stage 4.6 timeouts come from the buffer-read datapath of `ia` (the `buf` bits, 912 / 1,520) being solved for the whole bundle at once; O-IF and O-E, which do not read the buffers, are expected to be cheap. If an O-A or O-B component times out, the result is preserved and the partition's chain stops.

## 3. XK-0 covers (S46-4)

The Stage 4.6 16x16 cover (three covers in one model, bmc cover depth 12) reached `c_xk_pk` at step 3 and timed out in step 6.

**Separate, reachable cover obligations (the statements of `s46_props.vh` lines 49-51 unchanged; one cover per model, the same XK-0 model otherwise):**

| name (proposed) | cover | expected earliest step (from the 4x4 run: 3, 6, 6) | depth | limit (s) |
|---|---|---|---|---|
| `s48_xk0_cpk_16x16k128` | `c_xk_pk` (a staged block of exactly KMAX) | 3 | 6 | 10 |
| `s48_xk0_crow_16x16k128` | `c_xk_row` (a valid row-1 token with a nonzero index) | 6 | 10 | 20 |
| `s48_xk0_ccol_16x16k128` | `c_xk_col` (partition 1's column chain in SPLIT, nonzero index) | 6 | 10 | 20 |

- Each depth leaves a margin of 3 to 4 steps beyond the 4x4 step. The cover prerequisite is kept: the 64x64 checks need all three.
- **64x64 plan, after the three 16x16 covers:** base bmc 4 (30 s), step induction 2 (50 s), the three separate covers (30 s each), the NA-K control (20 s): 190 s.
- **Total proposed: 50 + 190 = 240 s**, as one chain per size.

## 4. I-2 control (S46-5)

**Diagnosis of the two control timeouts (from the models, not a run):** in `fc_top_p.sv` reset is forced at step 0. The first write can come at step 1, the targeted entry and the registered `s45_pta` are visible at step 2, `s4_live` is 1 at step 2, and the clocked assertion is read one solver step later (erratum E-7). **So the earliest possible counterexample of the I-2 control is in step 3, the last step of bmc 4.** Both controls (Stage 4.5, 4.6) timed out in step 3: they had no search-depth margin at all.

**Proposed control I-2C2:**
- the Stage 4.6 control statement (`[p_canary46]`, `^ 1`, no remainder) unchanged;
- run as **induction depth 3** at 4x4. In the step the state at step 0 is free, so the earliest counterexample is at step 1 and depth 3 leaves a margin of two steps. The plain I-2 checks at 16x16 and 64x64 are inductions too, so the control discriminates the same proof mode;
- limit 20 s. Then `s48_i2_ind_16x16k128` (15 s) and `s48_i2_ind_64x64k128` (30 s), unchanged statements: **65 s**.
- The structural argument (a write port's decode, E2 lines 127-136) is supporting evidence only; I-2 stays open until the control and the steps pass.

## 5. M-5 Q-1 at 64x64: the step timeout

`s47_m5q_ind_64x64k128` **TIMED OUT** at 60 s in "Trying induction in step 0"; the base passed (10.6 s). Per docs/304 the result is preserved and the allocation stopped (it was the last check; 87.3 s unused). Q-2's 125 s were not released and nothing of Q-2 exists.

Options for the owner, none requested as a larger-limit rerun:
- **Q-2** (docs/301 section 2.2) as planned;
- **Q-1s:** the Q-1 step with the I-l assertions split into separate models (8 assertions, the same assumptions), as the RF-2 decomposition, at 64x64 only (8 × 25 s = 200 s);
- record I-l at 64x64 as base-only evidence (not a proof) and keep M-5 OPEN.
