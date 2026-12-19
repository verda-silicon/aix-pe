# 298. PE-2 Stage 4.5: evidence campaign results, counterexample diagnoses and acceptance submission

> Status: **SUBMISSION, stopped for acceptance review** (owner, docs/295).
> - Branch `pe2/stage4.5` from `318a3c15`. Main `1f3cb3d`, not merged.
> - E2 `b1e0f11` unchanged. No RTL, simulation, synthesis, second solver, retry or remote CI.
> - **Stage 4 is NOT fully accepted. No unconditional acceptance is declared.** Stage 5 is not started.
> - The preregistration docs/296 (`cca0bac`, with review R-10) was committed before any check. The ledger is in `2d17496`.
> - The separately proposed HS-A corrective release is docs/297.

## 0. Summary

**Execution.**
- 43 checks ran and 4 were NOT_RUN by prerequisite.
- **197.1 s of the 1,005 s ceiling**; cumulative 4,301.3 of 10,393 s.
- Classes: 31 PASS, 8 EXPECTED_NEGATIVE (3 of them diagnostic traces), 4 TIMEOUT. No DUT_FAILURE, no VACUOUS, no INFRA.
- Each allocation ran as one command. No preflight was refused.

**Newly established on E2 (each within its scope):**

| lemma | sizes | environment and scope |
|---|---|---|
| **ILK-0**: partition 1 holds staged, head or slot work only in SPLIT | 4x4, 16x16, 64x64 | from reset, **nothing assumed** (no lifecycle list, no lemma), write ports tied. Cover reached (a FULL start refused while partition 1 drains); control found |
| **I-1**: every buffer context read is reported in use by `a_use` / `b_use` in the same cycle (the S42_ILK lines) | 4x4, 16x16, 64x64 | ILK-0 assumed and nothing else; write ports tied |
| **M-5 I-r**: the row-chain term-index properties of S42_M5C at every row | 4x4, 16x16, **64x64** | lifecycle list and head lemma assumed; route T-b at 64x64. Reduced-size correspondence (4x4, 16x16), cover, off-by-one control and necessity control all as required |
| **M-5 I-l**: the symbolic-row and cell properties (cell count = index of the last term, ≤ 32,768) | 4x4, 16x16 | as I-r, with I-r assumed at the row |
| **LC-W, reduced size**: the lifecycle list (62 lines) and the 16 S4_LC lines | 4x4 | **live write ports, legal indices only (L-1a)**; no interlock or ownership assumed; `a_use` / `b_use` not read. Base and step PASS; discriminating control found. **The cover check TIMED OUT** (7 of 8 cover cells reached; section 3) |

**Not established:**
- **M-5 I-l at 64x64:** the base TIMED OUT at 30 s, and the step was not run. So M-5 at 64x64 is established for the row chain only; the symbolic-row/cell half is open.
- **I-2 (write decode):** the 4x4 control TIMED OUT, and both steps were not run.
- **LC-W non-vacuity:** the cover check TIMED OUT.
- **The informative 64x64 correspondence:** its base TIMED OUT. Nothing depends on it.

**Diagnoses (section 2).**
- **The M8-T failure** is a counterexample to induction **in a state that ILK-0, now established, excludes**: FULL mode with a draining partition-1 slot.
- **Both M-11 output failures** compare the operand bundle of an **invalid** row-chain token whose stale element index is ≥ KMAX, so its buffer read leaves the row. E2 cannot reach that state, but no established lemma excludes it yet. The data of an invalid token is never accumulated, so it is not architecturally observable.
- **None of the three is a design finding under the contract's assumptions.** The M-11 diagnosis exposed an isolation dependence on the upstream block-length guarantee NA-K (S45-8). Reformulations are prepared and reviewed (R-11), **not executed**.

## 1. Results by allocation (ledger lines 1,141 to 1,238)

| allocation | check | class | cost (s) |
|---|---|---|---|
| **R45-T** (90) | `s44_m8t_ind_4x4k4__trace` | EXPECTED_NEGATIVE (fails on `m8t_own` again) | 0.4 |
| | `s44_m11_out0_4x4k4__trace` / `out1` | EXPECTED_NEGATIVE / EXPECTED_NEGATIVE (`u_out`) | 7.3 / 11.3 |
| **R45-L** (120) | `s45_lcw_base_4x4k4` / `_ind` | PASS / PASS | 11.1 / 1.0 |
| | `s45_lcw_cover_4x4k4` | **TIMEOUT** (7 of 8 cover cells reached) | 25.0 |
| | `s45_lcw_canary_4x4k4` | EXPECTED_NEGATIVE (`[p_canary45]` only) | 0.4 |
| **R45-I** (280) | `s45_ilk0_base` / `_ind` 4x4, 16x16, 64x64 | PASS × 6 | 0.4 / 0.2, 0.5 / 0.8, 3.1 / 6.2 |
| | `s45_ilk0_cover_4x4k4` / `_canary_4x4k4` | PASS / EXPECTED_NEGATIVE | 0.3 / 0.7 |
| | `s45_i1_base` / `_ind` 4x4, 16x16, 64x64 | PASS × 6 | 0.2 / 0.3, 0.7 / 0.9, 5.3 / 12.0 |
| | `s45_i2_canary_4x4k4` | **TIMEOUT** | 10.0 |
| | `s45_i2_ind_16x16k128`, `_64x64k128` | NOT_RUN (prerequisite) | 0 |
| **MA-4** (515) | `s45_m5x_base` / `_ind` 4x4, 16x16 | PASS × 4 | 0.3 / 0.4, 1.5 / 2.0 |
| | `s45_m5r_base` / `_ind` 4x4, 16x16, 64x64 | PASS × 6 | 0.3 / 0.6, 0.7 / 1.2, **4.8 / 7.1** |
| | `s45_m5l_base` / `_ind` 4x4, 16x16 | PASS × 4 | 0.3 / 0.8, 4.0 / 4.0 |
| | `s45_m5r_cover_4x4k4` / `s45_m5l_cover_4x4k4` | PASS / PASS | 0.7 / 17.5 |
| | `s45_m5r_canary_4x4k4` / `s45_m5l_canary_4x4k4` | EXPECTED_NEGATIVE / EXPECTED_NEGATIVE (`[p_canary45]` only) | 0.8 / 1.6 |
| | `s45_m5r_nopred_ind_4x4k4` | EXPECTED_NEGATIVE (fails on `m5r_vf`, `m5r_vm`, `m5r_cb`, `m5r_chv`: the predecessor assumption is necessary) | 0.4 |
| | `s45_m5l_base_64x64k128` | **TIMEOUT** | 30.0 |
| | `s45_m5l_ind_64x64k128` | NOT_RUN (prerequisite) | 0 |
| | `s45_m5x_base_64x64k128` | **TIMEOUT** (informative) | 20.0 |
| | `s45_m5x_ind_64x64k128` | NOT_RUN (prerequisite) | 0 |

No timed-out or failed check is rerun. Their names are preserved.

## 2. Counterexample diagnoses (docs/295 section 2; protocol D-a to D-e of docs/296 section 2)

### 2.1 DT-1: M8-T ownership (`s44_m8t_ind_4x4k4`, `m8t_own`, m8_props.vh:216)

**D-a, the failing state** (trace `results/pe2_s4/traces/s44_m8t_ind_4x4k4__trace.vcd`; induction steps 0, 1, 2):
- `mode = 0` (FULL), read from the trace's own row map: row 2's partition `rp = mode && r ≥ H` is 0.
- `sv = 0110`: slot 1 (partition 0) and **slot 2 (partition 1)** are valid. Slot 2 is squashed (`sq[2] = 1`), so its row is discarded through `want & sqd`, not offered. `dsl[0] = 1`, `dsl[1] = 0`. Partition 0's draining slot 1 has `sm = 3`, `dr[0] = 0` and first-term progress `fpD = 3`. `own = 0111`: rows 0, 1 and 2 are owned, consistent with the ownership line at step 0.
- **Step 0:** `row_fire[1] = 1`. Partition 1's slot 2 (`sm = 1`, `dr[1] = 0`) discards its row: `prow1 = H + dr[1] = 2`. E2 line 344 clears `own[2]`.
- **Step 1:** `own = 0011`, but the line requires row 2 owned by partition 0's slot (`dr ≤ 2 < fpD = 3`, `2 < sm`). The line fails at row 2.

**D-b, reachability.**
- **Within the lemmas this model assumes** (the lifecycle list and `s42_dr`), nothing excludes the state:
  - the lifecycle list's `l_split` constrains only partition 1's configuration state, not its slots;
  - `s42_dr` bounds `sm` by H for partition 1 in either mode;
  - the group's own `m8t_fc` is guarded by `s44z < 2 || mode`.
  
  No other established 4x4 lemma was found that excludes it (review R-11).
- **ILK-0 (`ilk0_s`: `sv[2] ∨ sv[3]` implies `mode`), established in this stage at 4x4 from reset with nothing assumed, excludes it.**
- **The state is unreachable.** The failure is an induction gap, not a reachable counterexample.

**D-c, harness:** none involved. It is a single-engine model on `fc_top_p.sv`.

**D-d, ownership:** the faulty update is `own[2]`, partition 0's row in FULL. The cause is partition 1's drain (`prow1`), which in a reachable state exists only in SPLIT.

**D-e, observability:** in this unreachable state partition 1's discard would release a row partition 0 still owns. That would be a real hazard if it were reachable; ILK-0 shows it is not.

The trace contains further free-state inconsistencies:
- `hk[1] = 13`, `hkl[1] = 8` with `hv[1] = 0`;
- `hv[0] = 1` with `hm[0] = 0`;
- a row-stage `xm` of 8;
- `scd[3] = 135`.

None feeds `m8t_own` once partition 1 has no slot in FULL (review R-11). Whether RF-1 needs more than ILK-0 cannot be predicted from this trace.

**Reformulation RF-1 (prepared, reviewed, NOT executed).**
- M8-T unchanged, with ILK-0 assumed: defines `S44_M8T`, `S42_DR_A`, `S45_ILK0_A`, and a new group name.
- Prerequisites: `s45_ilk0_base_4x4k4` and `s45_ilk0_ind_4x4k4` (established), the lifecycle list, `s42_dr`.
- Checks:
  - base bmc 8;
  - step induction 2;
  - cover 16;
  - control 16 (the existing `[p_canary44]` line);
  - then M8-L and M8-A as preregistered in docs/291, under new names.
- Nothing else changes. Using an established reachability lemma is not a new environment assumption.
- **RF-1 is expected, not shown, to remove this counterexample to induction.** A further one would be diagnosed before any further change.

### 2.2 DT-2 and DT-3: M-11 output component (`s44_m11_out0_4x4k4`, `s44_m11_out1_4x4k4`, `u_obs.u_out`)

**D-a, the failing state** (traces `…_out0_…__trace.vcd`, `…_out1_…__trace.vcd`; BMC from a free state, steps 0 to 2):
- In both copies P's outputs are **equal** at every step (`oa = ob`), and `va = vb = 0`: no row of P is offered.
- **The difference is in the cell-input vector `ia` / `ib`.**
- **P = 0:** bits 20-29 of `ia` are row 1's row-input bundle `a_h[1][0]`: the zero, infinity, exponent-difference and mantissa fields. At step 0 (the cycle in which R_P is assumed):
  - row stage 1 holds an **invalid** token (`xv[1] = 0`) with **`xk[1] = 7` ≥ KMAX = 4**, `xc[1] = 1`, `xu[1] = 1`;
  - the bundle reads `bufA[(xc·R + 1)·KMAX + xk[KW−1:0]] = bufA[27]`, which is **context 1, row 2: partition 1's buffer row**, outside R_P;
  - the two copies' values differ there.
- **P = 1:** bits 23-28 and 37 are row 3's bundle `a_h[3][0]`. Row stage 3 holds an invalid token with **`xk[3] = 7`**.
  - The read `bufA[(1·4 + 3)·4 + 7] = bufA[35]` **wraps modulo 32 to `bufA[3]`: context 0, row 0, partition 0's (Q's) buffer**.
  - The bundles are 263154 in one copy and 18 in the other: `bufA[3]` = 262400 against 0.
  - The difference persists at steps 1 and 2, because `en[1] = 1` keeps copying `hk[1] = 7` into row 3.
  - (Correction by review R-11: this state was first described as an out-of-range undefined read.)
- **Column chains:** they also hold out-of-range indices, including VALID tokens. In `out0`, `y0v[1] = 1` with `y0k[1] = 8`. In `out1`, `y1v[3] = 1` with `y1k[3] = 4`, so `bufB1` aliases. These did not produce a difference only because `bufB0` is classified as shared state (both partitions) and `bufB1` belongs to P = 1.

**D-b, reachability.**
- No lemma established at 4x4 excludes `xk ≥ KMAX` at a row stage. The M-11 models assume only the lifecycle list and `s42_dr`, and the head lemma bounds only the head (`m5_hk`).
- **By the RTL, under the named environment assumption NA-K, the state is unreachable.**
  - NA-K (`a_shape*`: an accepted start has 1 ≤ k ≤ KMAX) is needed. E2 checks the block length only for reference-enabled starts (`klen_ok`). A SINGLE start without references with k > KMAX is accepted.
  - Such a start would make **valid** tokens with `xk[KW−1:0]` past KMAX. In SPLIT, row 1 of P = 0 would then read and **accumulate** partition 1's buffer row.
  - That is outside the contract: an upstream guarantee (IO-K open, S4C AM-3). It is recorded as an isolation dependence on NA-K (review R-11).
  - Under NA-K the argument is:
  - `pk ≤ KMAX` and `pk ≥ 1` at every acceptance, and `hkl = pk`;
  - the head index `hk` restarts at 0 and stops at `hkl − 1`;
  - every row stage only copies its predecessor or the head (`xk` from `hk`), and reset clears it.
- That argument is not yet a proved lemma. **Reachability is therefore not claimed as decided;** the lemma XK-0 below decides it.

**D-c, harness constraints.**
- R_P equates every register of P at cycle 0, including the stale stage registers of P's rows and P's buffer rows. It does not equate the other partition's buffer rows.
- An index overflow of P's stale token reaches Q's buffer (P = 0) or no buffer at all (P = 1). The harness admits that because the stage index is unconstrained.
- The equal-grant cut, SPLIT and the write equalities are not involved: the grant is equal (`ga = gb`: 0 in `out0`, 1 in `out1`), and `mode = 1` in both copies.

**D-d, ownership:** in both traces the differing value is **the other partition's buffer entry** (P = 0: partition 1's row 2; P = 1: partition 0's row 0). It is read through P's own stale stage register by index overflow.

**D-e, architectural observability.**
- The compared signal is the operand bundle presented to a cell with `v_in = 0`.
- The pinned cell (`mx_cell.v` lines 28-34) forwards `a_in` but changes `acc` and the special flags only `if (v_in)`. An invalid token's operand therefore never enters any result, flag, status or output.
- **Not an isolation finding under NA-K:**
  - the differing value is unobservable even in the free state;
  - the state itself is unreachable under NA-K by the argument above.
- **Without NA-K** the same overflow on a valid token would be an observable cross-partition read (D-b). Partition isolation therefore depends on the upstream block-length guarantee for SINGLE starts without references. This is recorded for the owner (S45-8).
- M-11 part B remains **not established**: the out component has not passed.

**Reformulation RF-2 (prepared, reviewed, NOT executed).**
- **XK-0, a separate reachability lemma, proved by itself.** Base, step, cover and control at 4x4, 16x16 and 64x64. No lemma is assumed; the environment assumptions `a_reset` and `a_shape0/1` (NA-K) are. The lines:
  - `pv[p]` implies `pk[p] ≥ 1` (added after review R-11: without it a launch with `pk = 0` breaks the head line, a counterexample to induction);
  - `pk[p] ≤ KMAX`;
  - `hkl[p] ≤ KMAX`;
  - `hk[p] < KMAX`;
  - `hv[p]` implies `hk[p] < hkl[p]`;
  - every row-stage `xk < KMAX`;
  - every column-chain stage `y0k`, `y1k < KMAX`.
- With the `pk ≥ 1` line, review R-11 found the set 1-inductive by hand: launch, acceptance under `a_shape`, row stages including row H in both modes, `mode_flush`, and the column chains. A reachable counterexample would be a design finding.
- **The M-11 component models re-run with XK-0 assumed in both copies**, under new names: `ctl`, `mem`, `buf`, `arr`, `out` for P = 0 and P = 1, and the controls. The comparison of all cell-input bundles is kept, valid or not. The observation is not weakened.
- **The alternative not proposed:** comparing only valid bundles. It would be justified by D-e, but it changes what is observed, so it is not the first choice.
- **Still conditional on LC-W at 4x4,** whose cover is unresolved (section 3).
- **RF-2 addresses only the out component.** The `buf` (P = 0, P = 1) and `mem` (P = 1) components TIMED OUT in Stage 4.4 for reasons this diagnosis does not touch. RF-2 does not propose to re-run them.

### 2.3 Review R-11 of the diagnoses and reformulations

| # | finding (non-author review of sections 2.1, 2.2 against the traces and E2) | class | disposition |
|---|---|---|---|
| 1 | XK-0 as first listed was not 1-inductive (`pv` with `pk = 0` then a launch gives `hkl = 0` with `hv`) | **BLOCKING** | **fixed:** the line `pv → pk ≥ 1` added; "nothing assumed" corrected to "no lemma; `a_reset`, `a_shape0/1` assumed" |
| 2 | "unreachable by the RTL" overclaims: it holds only under NA-K; E2 does not check k for a SINGLE start without references, and a valid overflowing token would read and accumulate the other partition's buffer | NB | stated in D-b and D-e; recorded as an isolation dependence on NA-K (S45-8) |
| 3 | P = 1: `bufA[35]` wraps to partition 0's `bufA[3]`, not undefined; `ga = gb = 1` in `out1`; the difference persists at step 1 | NB | corrected |
| 4 | P = 0 confirmed; the column chains also hold out-of-range indices on valid tokens, so XK-0's column conjuncts are required | NB | stated |
| 5 | RF-2 plausibly makes the out component pass; it does not address the `buf` / `mem` timeouts | NB | stated |
| 6 | DT-1 confirmed; slot 2 is squashed (a discard); "no lemma excludes it" holds only for the lemmas the model assumes | NB | corrected |
| 7 | RF-1 is plausible, not shown sufficient; other free-state junk listed | NB | stated |
| 8 | the observability argument is correct for the pinned cell | — | recorded |
| 9 | section 2.3 was a placeholder; "expected 1-inductive" contradicted finding 1 | **BLOCKING (process)** | **fixed:** this table; RF-2 text revised |

## 3. LC-W (docs/295 section 3)

**Result at 4x4 with live writes (L-1a only):**
- **Established:** the lifecycle list (62 lines) and the 16 S4_LC lines. Base bmc 10 PASS; step PASS.
- **Discriminating control found:** a block maximum changes, so the writes reach the model.
- **Cover:** TIMEOUT at 25 s, at step 10. **Reached:**
  - both write covers (`c_lw_wr` at step 6, `c_lw_lb` at step 7);
  - `c_error` for both partitions;
  - `c_two` for both partitions;
  - `c_final` for one partition.
  
  **`c_final` for the other partition was not reached** before the limit.
- **The class stays TIMEOUT.** A paper observation, not a reclassification:
  - the tied environment is a sub-environment of the live-write one: `wa_valid = wb_valid = 0` satisfies every L-1a assumption;
  - so every cover reached by `e2_lc2_cover_4x4k4` (PASS, both `c_final` cells) is reachable in this model;
  - non-vacuity of the inherited covers is therefore implied; the formal check did not complete.

**Audit of inherited proofs whose environment differs (docs/295 section 3).** Classified by each harness top's write environment (read from the files) and by whether the properties read write-reachable state.
- **Write-reachable state:** `bufA`, `bufB0`, `bufB1`, `ea_max`, `eb_max0`, `eb_max1`.
- **Under the control abstraction it reaches only:**
  - the launch check (`chk_ok`, so `launch_ok` / `launch_bad` / `lc_fail` and the slack outputs);
  - the snapshots `sea` / `seb` at a launch without references;
  - the cell-input bundles (free in the cells);
  - the converter scale through the snapshots.

| environment | recorded models | write-reachable state in their cone | status under live writes |
|---|---|---|---|
| **tied** (`fc_top_p.sv`) | `e2_lc2` (3 sizes), `e2_k`, `e2_fl`, `s41_gh4`, `s41_sca` / `scb` / `scc` / `scd`, `s42_dr`, `s42_m5h3`, `s42_m5c`, `s42_m6a` / `m6d` / `m6f` / `m6sf`, `s42_ilk`, `s42_m11c`, the g44 groups (`m8t`, `m8k`, `m6dp`, `m6fs`, `m6fl`, `a1`), and Stage 4.5's ILK-0, I-1 and M-5 | **the launch outcome only**, through `chk_ok`, for every group; additionally **the snapshot values** for `s41_scd`, `s42_m6f`, `m6fs` (frame: changes only at a launch, a statement independent of the values) and for `s41_scb` / `m6dp` (derivation from the snapshot) | **4x4 lifecycle list: re-established live (this stage).** Every other model: established for the tied environment only. A model whose proof does not use constancy of the maxima transfers, but that is a proof-level claim and is **not made**; each needs a live re-run, staged by the plan below |
| **tied** (`pm1_top`, `pm2_top`, `rel_top`, `rel1_top`, `m7_top`) | `e2_pm1`, `e2_pm2m`, `s41_relm`, M-2 L1b / O, M-7 | `pm2` / `rel` compare `ea_max` and `rra` across two engines; M-2 L1b compares write ports and cell inputs | tied only. A live-write version needs equal writes in both copies (as `m11_top` does); not planned yet |
| **live, equal per partition** (`m11u_top`, `m11_top`) | Stage 4.2 `m11u`, Stage 4.4 M-11 components | everything of P | **conditional on LC-W** (they assume the list); now 4x4 base and step established live, cover unresolved |
| **live, legal indices** (`fc_top_lw.sv`) | LC-W, I-2 (this stage) | — | new |
| **live** (`ctl_top_p.sv`) | the structural control-refinement checks (MA-9) | structural only (no solver property) | unaffected |

**Larger-size plan (prepared only now, after the reduced-size result, as docs/295 section 3 requires; NOT authorized).**
- LW-16 and LW-64: the same model at 16x16 and 64x64, base bmc 4 and step 2. The tied analogues took 0.6 / 2.1 s and 4.7 / 11.3 s. Proposed limits: 15 / 20 s and 30 / 60 s.
- LW-COV: a split cover at 4x4 (the write covers alone, and the S4_LC covers alone), 20 s each. This is a new formulation, not a rerun of the timed-out name.
- Then live re-runs of the models the M-11 reformulation assumes: `s42_dr`, and XK-0 at 4x4.
- Total proposal: 165 s.

## 4. M-5 at 64x64 (docs/295 section 4)

- **The MA-4 reconciliation** is in docs/296 section 1. docs/292 listed 430 s of limits (its 515 s "total" was an arithmetic error). 485 s were preregistered, 99.0 s were used, and the 30 s unplanned remainder was not used.
- **Established at 64x64: the row-chain half.** I-r, base and step, gives □P(r) for every row r: term index, rows ghost and the bound per row, the chain pairs, and the head links. It was proved with:
  - the predecessor ghost free and constrained only by the property at r − 1 (soundness: docs/296 section 4.2);
  - a well-founded base at r* = 0;
  - the SPLIT boundary at row H handled by the head-fed row rule and the excluded pair (H − 1, H);
  - the reduced-size cross-checks (correspondence at 4x4 and 16x16 with the full S42_M5C ghosts) and the discriminating controls, all completed before the 64x64 checks.
- **Open at 64x64: the symbolic-row and cell half** (I-l): base TIMEOUT at 30 s, step not run. It holds at 4x4 and 16x16.
- The review's timeout risk (dynamic indexing into the R·(C+1)-bit cell-valid vectors) is the leading hypothesis. **It is not verified.**
- **A reformulation is NOT prepared or run here.** Its direction for a later decision: select the symbolic row's cell signals once per cycle through a registered row index instead of five dynamic reads.
- **M-5 is therefore not closed.**
- Finalization equality remains separate and depends on M8-L (section 2.1, RF-1).

## 5. Loader interlock (docs/295 section 5)

- **ILK-0 is established** at 3 sizes as a reachability lemma, from reset, with nothing assumed. It was registered as a strengthening after the failure of `s42_ilk_ind`. Those failure records are retained.
- **Answer to "can mode changes occur while partition 1 has a draining slot":** **No.**
  - E2 changes `mode` only at an accepted start with `all_idle` (no staged, head or slot work), and partition 1 cannot be refilled in FULL.
  - Proved by ILK-0, whose cover reached the refused FULL start while partition 1 drains.
- **Observation for integration (OB-8), not a failure:**
  - partition 1's column-chain tokens are not flushed at a mode change;
  - in FULL they move only with `stall[1]`;
  - `b_use` keeps reporting their B context. This is conservative, but it can hold up a loader that obeys `b_use` while `stall[1]` is held.
- **I-1 is established** at 3 sizes with ILK-0 assumed: the in-use report is complete against every buffer context read. This is the engine's E4-108 evidence obligation.
  - **Scope: tied write ports.** `a_use` / `b_use` and ILK-0 read no write-port state, and I-1 is a same-cycle consequence. So a live-write re-run is expected to transfer. It is **not claimed** until run.
- **I-2 is not established:** the control TIMED OUT, and the steps were not run.
- **D-3 status:** interlock completeness ESTABLISHED for the tied environment. Live-write confirmation and local decode (I-2) are open. L-1 loader legality remains an upstream obligation.

## 6. E4-102 and architecture decisions (docs/295 section 6)

- **aix-arch `docs/155` is re-pinned at `2bb1e175`.** Adopted:
  - RPI-A: a term is squashed for E4-102 only when nothing of it can still read the references;
  - RPI-B: refusal of reference WRITE, COMMIT and CLEAR is permitted up to the affected slot's retirement, and an acknowledgment alone cannot end the window;
  - the final E4-103 to E4-108, with SBD-1 to SBD-4.
- **AM-31** (protection until the squashed slot retires, `rret`) is the permitted conservative lifetime. A squash mark alone is not treated as the end of residual reads.
- **VR-1:** the direction is approved. Its 120 s execution allocation is **held until M8-L is established at each required size**.
- **Ledger reconciliation for its later release:** docs/292 section 3 cited the MA-7 balance as about 389 s. **The ledger balance of MA-7 is 594.5 s**, unchanged by Stage 4.5, and that is the figure for the release.
- **E4-108:** the in-use report completeness, a PE evidence obligation, is now established for the tied environment (section 5).

## 7. Converter correction (docs/295 section 7)

The separately proposed HS-A corrective release is **docs/297** (not authorized; no RTL). It:
- separates internal conversion and capture from external acceptance;
- covers contents, order, identity, stability, slot/tag lifetime, completion, abort priority, fault isolation, reset and mode change;
- releases rows at external acceptance, so FULL standalone single-job timing stays cycle-identical;
- **identifies the exact arbitration timing difference** (TD-1: CARB = 1 sticky grant against N = 1 alternation; TD-2: a blocked grant under q's backpressure), which arises only in cycles with convertible rows in both partitions;
- asks CL-1 (cycle identity or stream equivalence for SPLIT single jobs under contention) and CL-2 (whether `stall[p]` is engine-wide);
- bounds progress in engine-enabled cycles with nothing assumed of the other consumer;
- compares the evidence transfer against NCB-2.

## 8. Proof-dependency graph (E2; ✔ established, ✘ not established, ◐ partial)

```
ENV(tied) + e2_lc2 ✔(3)            ENV(live, L-1a) + LC-W list ✔(4x4 base/step; cover TIMEOUT)
 ├─ s42_dr ✔(3)
 │   ├─ M8-T ✘ (diagnosed: CTI excluded by ILK-0) ── RF-1 (prepared) ── M8-L ✘ (not run) ── finalization equality ✘ ; VR-1 (held)
 │   │                                                              └─ M8-A ✘ (not run) ── M-8 progress ✘
 │   ├─ M8-K ✔(4x4)
 │   └─ M-11 part B: ctl ✔ arr ✔ (P0, P1) · mem ✔ P0 / ✘ P1 · buf ✘ · out ✘ (diagnosed: invalid-token index overflow; RF-2 with XK-0, prepared) ── part B ✘
 ├─ s42_m5h3 ✔(3) ── M-5 I-r ✔(3, incl. 64x64) ── M-5 I-l ✔(4x4, 16x16) / ✘ 64x64 (TIMEOUT) ── M-5 ◐
 ├─ (as docs/294 for M-6, M-7, M-2)
ILK-0 ✔(3, nothing assumed) ── I-1 ✔(3) ── D-3 completeness ✔ (tied) ; I-2 ✘ (control TIMEOUT)
XK-0 (prepared, not run) ── RF-2 M-11 re-run
D-2 converter: HS-A selected; corrective release proposed (docs/297); CL-1, CL-2 open
```

## 9. Mandatory-criterion matrix (E2, after Stage 4.5)

| criterion | status | change in Stage 4.5 |
|---|---|---|
| M-1, M-3, M-9, M-10, M-12 | MET (accepted) | — |
| M-2 | as docs/294; L3 and output data OPEN | — |
| M-4 | as docs/294; cell-level equality and finalization OPEN | — |
| **M-5** | head lemma (3 sizes); per-cell 4x4 / 16x16 (scoped, control limitation retained); **row chain ESTABLISHED at 64x64 (I-r)**; symbolic-row/cell at 64x64 OPEN (I-l TIMEOUT); finalization OPEN | I-r 3 sizes; I-l 4x4 / 16x16 |
| M-6, M-7 | as docs/294 | — |
| **M-8** | safety MET; M8-K established; **M8-T failure diagnosed (unreachable given ILK-0)**; RF-1 prepared; progress OPEN | diagnosis |
| **M-11** | **MANDATORY OPEN**; out failures diagnosed (unobservable invalid-token data in an unreachable state); RF-2 prepared; LC-W at 4x4 base/step established, cover unresolved; partition independence NOT claimed | diagnosis, LC-W |
| **D-3 interlock** | completeness (I-1) ESTABLISHED at 3 sizes, tied writes, with ILK-0 established; I-2 OPEN | ILK-0, I-1 |
| E4-102 | rulings adopted; VR-1 held until M8-L | re-pin |
| D-2 converter | HS-A selected; corrective release proposed, not authorized | docs/297 |

## 10. Exact candidate applicability (Stage 4.5)

| item | value |
|---|---|
| design | E2 `mx_stream_p.v` sha256 `aced694c…` in every manifest (unchanged since `b1e0f11`) |
| configurations | 4x4k4 `4e3c3c4a…`, 16x16k128 `cb8784db…`, 64x64k128 `506e7dea…` |
| environments | tied write ports (`fc_top_p.sv`): ILK-0, I-1, M-5; live legal-index writes (`fc_top_lw.sv`): LC-W, I-2; traces: their Stage 4.4 models, byte-identical |
| abstraction | the control abstraction; route T-b at 64x64 for ILK-0, I-1 and M-5 |
| per check | model sha256, defines, top and configuration read-back in each ledger line and manifest |

## 11. Allocation ledger (immutable)

| allocation | ceiling (docs/295) | preregistered | used | balance after |
|---|---|---|---|---|
| R45-T (reserve) | 90 | 90 | 19.0 | 71.0 |
| R45-L (reserve) | 120 | 120 | 37.5 | 82.5 |
| MA-4 | 515 | 485 | 99.0 | 503.9 (ledger) |
| R45-I (reserve) | 280 | 280 | 41.6 | 238.4 |
| **total** | **1,005** | 975 | **197.1** | — |
| unreleased reserve | 3,048.2 → 2,558.2 after the releases | | | |
| **cumulative** | 10,393 | | | **4,301.3 used** |

**No transfer and no retry.** The unused seconds of the four releases are not usable without a new decision.

## 12. Decisions requested

| # | decision |
|---|---|
| S45-1 | Accept the newly established lemmas of section 0 within their scope: ILK-0 and I-1 at 3 sizes; M-5 I-r at 3 sizes and I-l at 4x4 / 16x16; LC-W at 4x4 base and step |
| S45-2 | Accept the three diagnoses (section 2), and authorize RF-1 (M8-T with ILK-0; then M8-L, M8-A) |
| S45-3 | Authorize XK-0 and then RF-2 (the M-11 components with XK-0 assumed) |
| S45-4 | LC-W: the larger-size plan and the split cover (section 3, 165 s proposed) |
| S45-5 | M-5 I-l at 64x64: a reformulation direction (section 4) |
| S45-6 | I-2: a new control formulation (the 4x4 control timed out) |
| S45-7 | HS-A corrective release (docs/297): CL-1 and CL-2 to the architecture owner; release decision later |
| S45-8 | Isolation dependence on NA-K: E2 accepts a SINGLE start without references with k > KMAX, and such a start would read and accumulate the other partition's buffer through index overflow. Keep this as an upstream guarantee (IO-K), or require a local check in a later release |

## 13. Stop

- Stopped for acceptance review.
- Not done:
  - any merge;
  - any declaration of Stage 4 acceptance;
  - any rerun of a failed or timed-out check;
  - any execution of a reformulation;
  - any RTL or parameter change;
  - Stage 5.
