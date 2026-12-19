# 296. PE-2 Stage 4.5 preregistration: diagnostic traces, LC-W, M-5 index induction, ILK-0 / I-1 / I-2

> Status: **PREREGISTRATION**, committed before any Stage 4.5 check is started (owner, docs/295). E2 `b1e0f11` (`pe2/stage4/rtl/mx_stream_p.v`, sha256 `aced694c…`) is unchanged. The plan file is `results/pe2_s4/plan_formal_s45.json`, written by `tools/pe2_s45_formal.py plan`. The runner refuses to start unless that file and this document are committed and the tools and harness are clean.
>
> **Ledger.** The Stage 4 ledger has 1,140 lines at preregistration. No Stage 4.5 name appears in it. Fail-fast policy 2 (`tools/pe2_exec.py`) applies. No retry: a reformulation is a new name, committed before it is started.

## 1. Allocations and the MA-4 reconciliation

| allocation | source | ceiling (s) | preregistered limits (s) | checks |
|---|---|---|---|---|
| R45-T | unreleased reserve | 90 | 90 | 3 diagnostic traces |
| R45-L | unreleased reserve | 120 | 120 (30 / 40 / 25 / 25) | LC-W base, step, cover, control |
| MA-4 | existing MA-4 (ledger balance 602.9 s) | 515 | **485** | M-5 index induction (23 checks) |
| R45-I | unreleased reserve | 280 | 280 | ILK-0, I-1, I-2 (17 checks) |
| **total** | | **1,005** | **975** | 47 |

The unreleased reserve goes from 3,048.2 s to 2,558.2 s.

**The 515 s against 430 s reconciliation (docs/295 section 4).**
- docs/292 section 1.6 listed check limits that sum to **430 s**, not 515 s:
  - I-0: 120 s;
  - I-r: 145 s;
  - I-l: 145 s;
  - controls: 20 s.
- Its "total 515" row was an arithmetic error by the PE.
- This preregistration restructures the M-5 checks as follows:
  - **The base index is a value of the same symbolic proof.** r* = 0 is the base index; r* = H + 1 in SPLIT has the head as predecessor. The separate I-0 checks (120 s) are dropped.
  - **New checks are added:**
    - structural correspondence at 4x4 and 16x16 (50 s), and at 64x64 (50 s, informative: nothing depends on it; review R-10);
    - two non-vacuity covers (55 s);
    - the necessity control `s45_m5r_nopred_ind_4x4k4` (10 s; review R-10).
  - The decision asks for the reduced-size cross-checks before 64x64.
  - The 4x4 base limits are raised from 10 to 15 s and the cover limits to 25 and 30 s, after review R-10 compared them with the recorded `s42_m5c` 4x4 costs.
  - The total of the limits is **485 s**.
- **The remaining 30 s of the ceiling are not planned.** They are not authorization for extra attempts, a retry, a longer limit or any check not listed here. They are recorded as unspent.

## 2. R45-T: the three diagnostic traces (docs/295 section 2)

| trace | original (preserved, DUT_FAILURE in Stage 4.4) | model, mode, depth | recorded model sha256 |
|---|---|---|---|
| `s44_m8t_ind_4x4k4__trace` | `s44_m8t_ind_4x4k4`, `m8t_own` (m8_props.vh:216) | `g44:m8t:4x4k4`, induction, 2 | `50bb842a…` |
| `s44_m11_out0_4x4k4__trace` | `s44_m11_out0_4x4k4`, `u_obs.u_out` | `m11c0_out:4x4k4`, bmc, 3 | `9c7d40d8…` |
| `s44_m11_out1_4x4k4__trace` | `s44_m11_out1_4x4k4`, `u_obs.u_out` | `m11c1_out:4x4k4`, bmc, 3 | `7660e0d5…` |

- 30 s each. Expected to fail again (expect NEGATIVE); the counterexample is written to `results/pe2_s4/traces/<name>.vcd`.
- **The runner refuses a trace whose rebuilt model differs from the recorded sha.** All three were rebuilt before this preregistration and are identical.
- A trace is a diagnosis, never evidence for a criterion. The original failures stay recorded as DUT_FAILURE.

**Diagnosis protocol (fixed before the traces are seen).** For each trace the submission records:
- **D-a, the failing state:** the values, at the failing step and the step before, of every register the failed line reads.
- **D-b, reachability:** whether that state satisfies every lemma ESTABLISHED at 4x4: the lifecycle list, `s42_dr`, the head lemma, M8-K, `e2_fl`, `s41_gh4`, `e2_k`. A violated lemma shows the state is unreachable, and the line or lemma that excludes it is named. If no established lemma is violated, **reachability is undecided.** It is not assumed either way (docs/295 section 2).
- **D-c, harness constraints:** for the M-11 traces, which environment assumptions bound the two copies. This covers the equal-grant cut, the equal writes for P, R_P at cycle 0, and SPLIT. It also covers whether the differing output depends on state outside R_P that the harness left free.
- **D-d, ownership:** which register the difference or the failure comes from, and to which partition (or to the ghost) it belongs.
- **D-e, architectural observability:** whether the differing signal is a P output an integrator can observe in a reachable state. A difference only in a state shown unreachable is not an isolation finding. A difference in a reachable state, on an observable P output, from Q's activity, would be a design finding and is reported as one.
- **Then,** if the diagnosis supports it, a reformulation is written and reviewed. **It is not executed** (docs/295 section 2).

## 3. R45-L: LC-W, the lifecycle list with legal live loader writes, 4x4 (docs/295 section 3)

**Environment: `formal/pe2_s45/fc_top_lw.sv`.**
- It is `fc_top_p.sv` (the established `e2_lc2` environment) with the operand write ports free in every cycle.
- **Named assumption L-1a (legal write indices):**
  - `a_lw_row`: an A write names a physical row < R;
  - `a_lw_seg`: an A write names segment 0 (AW = KMAX in every configuration);
  - `a_lw_cnt`: valid-element count ≤ AW. This is a count rule of the interface, not an index rule. E2 never indexes by `wa_cnt`, so it bounds only the maximum computation (review R-10);
  - `a_lw_bk`: a B write by port wp names k < KMAX in its own bank, k mod NBW = wp mod NBW.
- **Retained upstream but NOT assumed:**
  - L-1b, destination ownership;
  - L-1c, the active-context interlock.
- **The PE's in-use reports `a_use` / `b_use` are read by nothing.** The model admits writes into contexts that staged, launched or draining work reads. It is therefore a superset of the legal environment, and a PASS covers the legal environment.

**Checks** (model `g45:lw:4x4k4`: group S4_LC asserted, the established `e2_lc2` group, plus S45_LW):

| check | mode, depth | limit (s) | expect | needs |
|---|---|---|---|---|
| `s45_lcw_base_4x4k4` | bmc 10 (as `e2_lc2_base_4x4k4`) | 30 | PASS | — |
| `s45_lcw_ind_4x4k4` | induction 2 | 40 | PASS | base |
| `s45_lcw_cover_4x4k4` | cover 26 | 25 | PASS: all 8 covers reached | — |
| `s45_lcw_canary_4x4k4` | bmc 10 | 25 | NEGATIVE: only `[p_canary45]` fails | — |

- **Covers:**
  - the six S4_LC covers: FINAL with an offer, ERROR with a slot, two LIVE products;
  - `c_lw_wr`: a write into the A context named by a staged reference-using product block;
  - `c_lw_lb`: a launch check fails after a write to row 0 of the context the staged job reads. It shows the sequence, not that the write caused the failure (review R-10).
- **The discriminating control:** "A's block maximum of row 0, context 0 never changes". It is true with the write ports tied (the established environment) and false with live writes. If found, it shows the writes reach the model.
- **What a PASS means:** the 62 lines of the lifecycle list and the 16 S4_LC lines hold at 4x4 with live writes subject only to L-1a.
  - Writes reach the lifecycle logic only through the launch check (`chk_ok`, so `launch_bad`).
  - On the tied top `chk_ok` was already nearly free: references change per configuration, and continuing blocks can name either context.
  - So a PASS mainly confirms that no list line depends on the maxima staying stable. It adds little beyond `e2_lc2` (review R-10). **The 16x16 and 64x64 transfer or proof plan is prepared only after this result** (docs/295 section 3).
- **The audit of inherited proofs whose environment differs** is in docs/298 section 3. It is a static classification of every recorded model by its write environment and by whether its properties read write-reachable state.

## 4. MA-4: M-5 at 64x64 by index induction (docs/295 section 4; docs/292 section 1)

### 4.1 Construction (`formal/pe2_s45/s45_props.vh`, S45_M5R, S45_M5L, S45_M5X)

**The engine is whole.** Only the ghosts are sliced. Every model assumes:
- the lifecycle list;
- the head lemma `S42_M5H_A`, established at 3 sizes by `s42_m5h3`;
- route T-b at 64x64 (the conflict stall cut free), as for `s42_m5h3` and `s42_m5c`.

**I-r (S45_M5R).** A symbolic row r* (anyconst, r* < R).
- **Ghosts:**
  - the ghost presented at a row is the head's (row 0, or row H in SPLIT: the S42_M5C rule) or a register;
  - `s45_gc` / `s45_gcm` is the register of row r*, with the update of `s42_cr[r*]` / `s42_mr[r*]`, fed from the ghost of row r* − 1;
  - `s45_gp` / `s45_gpm` is the register of row r* − 1, fed from the ghost of row r* − 2;
  - the ghost of row r* − 2, when that row is a register stage, is a **free input** (`$anyseq`) constrained only by the assumption below.
- **Asserted, P(r*):**
  - `m5_vf`, `m5_vm`, `m5_cb` at r*;
  - `m5_ch_v`, `m5_ch_b` at the pair (r* − 1, r*), except across the cut in SPLIT (r* = H);
  - `m5_hs0` / `m5_hs1` when row r* − 1 is head-fed.
- **Assumed:** the same six lines at r* − 1 (for r* ≥ 1).

**I-l (S45_M5L).** The symbolic row i = r* and a symbolic position l* < C; the symbolic cell is (i, j = l*).
- **Ghosts:**
  - `s45_qc` is `s42_q[l*]`;
  - `s45_qp` is `s42_q[l*−1]`: for l* = 1, `s42_q[0]` with its self-loop and the row input; otherwise fed from a free input standing for `s42_q[l*−2]`;
  - `s45_n` is `s42_n` of cell (i, l*).
- **Asserted:**
  - at l* = 0: `m5_in_v`, `m5_in_b`;
  - at l* ≥ 1: `m5_q_f`, `m5_q_v`, `m5_q_b` at the pair (l* − 1, l*);
  - `m5_qb` at l*, `m5_n` and `m5_terms` at j = l*.
- **Assumed:**
  - **the six I-r lines at i, established for every row by I-r at the size;**
  - the same position lines at l* − 1 (for l* ≥ 1).

### 4.2 The composition (well-founded; sound predecessor assumption)

**Rows.**
- P(0) is proved with nothing assumed: r* = 0 has no predecessor line, and the assumption block is guarded by r* ≠ 0.
- For v ≥ 1, the solver proves □P(v − 1) → □P(v) at the free index r* = v.
- By induction on v, □P(v) for every v < R. The assumption at v − 1 is discharged by the same proof at the smaller index. Nothing is assumed at v or above, so the proof is not circular.
- **Soundness of the free predecessor ghost:**
  - Take any trace of the engine. Instantiate the free input with the ghost of row r* − 2 in the full model (`s42_cx[r*−2]`, or the head's).
  - Then `s45_gp` and `s45_gc` equal `s42_cr[r*−1]` and `s42_cr[r*]`. They have the same update, reset and mode-change clear.
  - So the assumption becomes P_full(r* − 1), which holds by the induction hypothesis, and the proved assertion becomes P_full(r*).
  - The proof holds for every value of the free input that satisfies the assumption, so it holds for that one.

**Positions.**
- Q(0) is proved with only the established I-r lines at i assumed. Q(l) follows from Q(l − 1) by the same argument.
- `m5_n` and `m5_terms` at every j follow because j = l* is free.

**Exact union.**
- ∪_r P(r) is exactly the row-chain assertion set of S42_M5C: `m5_vf`, `m5_vm`, `m5_cb` for each row; `m5_ch_v`, `m5_ch_b` for each pair except (H − 1, H) in SPLIT; `m5_hs0`, `m5_hs1`.
- ∪_(i,l) of I-l is exactly its symbolic-row and cell set: `m5_qb`, `m5_q_f`, `m5_q_v`, `m5_q_b`, `m5_in_v`, `m5_in_b`, `m5_n`, `m5_terms`.
- **The 64x64 result is therefore the S42_M5C statement at 64x64,** which timed out as a single model.

**SPLIT boundary at row H.**
- In SPLIT the ghost of row H is partition 1's head ghost, and the pair (H − 1, H) is not a chain pair.
- So P(H) in SPLIT is the three row lines on the head ghost, and P(H + 1) includes `m5_hs1`.
- In FULL, row H is a register stage fed from row H − 1 by the enable of half 1, which equals half 0's in FULL. So (H − 1, H) is an ordinary pair.
- The register of row H keeps updating in SPLIT, as `s42_cr[H]` does; its value is unused there.
- A mode change clears the row ghosts (`mode_flush`), exactly as S42_M5C does.
- The cover `c_m5r_split` reaches a continuing pair at r* = H + 1 in SPLIT. `c_m5r_cut` reaches one at r* = H in FULL.

**Correspondence (S45_M5X, 4x4 and 16x16).**
- The full ghost arrays of S42_M5C are copied from s42_props.vh lines 291-296, 301-307, 333-348, with prefix `s45f_` and equivalent renamings (`s42_vh` → `s45_vh`, `s42_fh` → `s45_fh`, `en42` → `s45_en`, the symbolic indices, the loop variables). The renamings are listed in the file. A unit test checks the copied update statements.
- They sit beside the slices. The free inputs are tied to the full ghosts of rows r* − 2 and position l* − 2.
- Asserted: the slices equal the full ghosts at r*, r* − 1, l* and l* − 1.
- This mechanically checks the instantiation step of the soundness argument at the reduced sizes. At 64x64 the argument is the same text.

### 4.3 Checks (MA-4, 400 s)

| check | sizes: mode, depth, limit (s) |
|---|---|
| `s45_m5x_base` / `_ind` | 4x4: bmc 4, 10 / ind 2, 10; 16x16: bmc 4, 15 / ind 2, 15 |
| `s45_m5x_base_64x64k128` / `_ind` | bmc 4, 20 / ind 2, 30 (informative; nothing depends on it) |
| `s45_m5r_base` / `_ind` | 4x4: 15 / 10; 16x16: 15 / 20; 64x64: 30 / 60 |
| `s45_m5l_base` / `_ind` | 4x4: 15 / 10; 16x16: 15 / 20; 64x64: 30 / 60 (each needs I-r at the size) |
| `s45_m5r_cover_4x4k4`, `s45_m5l_cover_4x4k4` | cover 26, 25 / 30 |
| `s45_m5r_canary_4x4k4`, `s45_m5l_canary_4x4k4` | bmc 14, 10 each; NEGATIVE: the off-by-one index line `[p_canary45]` only |
| `s45_m5r_nopred_ind_4x4k4` | ind 2, 10; NEGATIVE: the I-r step with the predecessor assumption removed (`S45_NOPRED`) must fail, on I-r lines only. This shows the assumption is necessary |

**Every 64x64 M-5 check needs every reduced-size check:** both correspondences; I-r and I-l at 4x4 and 16x16, base and step; both covers; and all three controls (review R-10 finding 4 added the 4x4 base and step checks).

**The controls test reachability and necessity, not every guard.** The off-by-one controls show the continuing-pair premise is reachable and the assumptions are consistent up to depth 14. The necessity control shows the predecessor assumption is used. The SPLIT exclusion's necessity is not separately controlled. There is no cover at 16x16 or 64x64, so non-vacuity there rests on the 4x4 covers.

**Finalization equality is not here.** It depends on M8-L (docs/295 section 4).

## 5. R45-I: ILK-0, I-1, I-2 (docs/295 section 5; docs/292 section 2)

**ILK-0 (S45_ILK0).** The lines `ilk0_p`, `ilk0_h`, `ilk0_s`: `pv[1]`, `hv[1]`, `sv[2] ∨ sv[3]` each imply `mode`.
- **A reachability lemma.** Its model assumes **no lifecycle list and no other lemma**, only the environment of `fc_top_p.sv`. It is registered as a strengthening proposed after the earlier failure of `s42_ilk_ind`. Those records are retained.
- **Static reading of the question "can a mode change occur while partition 1 has a draining slot":**
  - E2 changes `mode` only at an accepted start with `mode_ok`. `mode_ok` needs `mode_req == mode` or `all_idle && prod_idle`, and `all_idle` needs `sv = 0` (lines 206, 207, 272, 278).
  - **So no mode change can occur while any slot is valid.** ILK-0's base and step decide it formally.
  - Partition 1's column-chain stages are not cleared by `mode_flush` (lines 427-430). They can survive a change to FULL, where they feed no cell (`b_v[H] = b_o` in FULL) and stay reported by `b_use` (`rd_b1` / `rd_s1`). This is noted. It is not part of ILK-0.
- **Cover `c_ilk0`:** a FULL start is presented, and not accepted (`!ready[0]`), while partition 1 has a valid slot (review R-10).
- **Control:** the mode is still SPLIT two cycles after partition 1's last valid slot. This is false, because the mode can drop then, so it must be found.
- **Design observation (review R-10).** Partition 1's surviving column-chain tokens move only on `enp[1]`, which in FULL depends only on the free `stall[1]`. They can therefore stay frozen indefinitely. They are not reads, but they keep `b_use` reporting a B context in use. That is conservative and safe, but a loader that obeys `b_use` can be held up while `stall[1]` is held. This is recorded for the integration review (OB-8), not as an ILK-0 failure.
- **A reachable counterexample to ILK-0 would be a design or contract finding, not a reason to strengthen** (docs/295 section 5).

**I-1.** The S42_ILK lines (s42_props.vh lines 253-282), asserted with ILK-0 assumed (`S45_ILK0_A`) **and nothing else**, base and step at 3 sizes.
- The lifecycle list is not assumed (review R-10), so I-1 does not depend on the tied-write list.
- Each size needs ILK-0 established at that size.
- **Line-number correction:** the failed lines that docs/292 and docs/294 cite as 275 and 277 are lines 277 (`ilk_stg1`) and 279 (`ilk_hd1`) in today's file. Two lines were inserted at line 104 by `692fc6f` (amendment 13). The recorded failures are those of the file at its recorded revision.

**I-2 (S45_I2).** On the live-write top, with no lifecycle list (a structural fact), at a symbolic entry:
- an A or B buffer entry changes only by a write that targets it;
- a targeted entry receives the written element;
- a row's A block maximum changes only by a write to that row and context;
- a column's B block maximum changes only by a write to that buffer and context.

**Scope:** the frame of the block maxima is asserted, not their new values (restart on `first`, maximum over the counted elements). That is narrower than full write-decode correctness (review R-10). It is a one-step frame property relating consecutive cycles and true for every transition. So an induction step from a free state at depth 2 proves it for every transition, the reachable ones included, without a base case. The control at 4x4 checks the effect line against the neighbouring element, from reset; it must fail on `i2_ea` only.

| check | sizes: mode, depth, limit (s) |
|---|---|
| `s45_ilk0_base` / `_ind` | 4x4: bmc 10, 10 / ind 2, 10; 16x16: bmc 4, 10 / 15; 64x64: 20 / 40 |
| `s45_ilk0_cover_4x4k4` / `_canary_4x4k4` | cover 20, 10 / bmc 20, 10 (NEGATIVE) |
| `s45_i1_base` / `_ind` | 4x4: 5 / 10; 16x16: 10 / 15; 64x64: 20 / 40 |
| `s45_i2_canary_4x4k4`; `s45_i2_ind_16x16k128`; `s45_i2_ind_64x64k128` | bmc 4, 10 (NEGATIVE); ind 2, 15; ind 2, 30 |

**L-1 loader legality** is not a PE proof. L-1a is an assumption of the live-write top. L-1b and L-1c are retained as upstream obligations (aix-arch docs/155 E4-108).

## 6. Execution order and stop rules

1. R45-T: the three traces.
2. R45-L: LC-W.
3. R45-I: ILK-0, then I-1 and I-2.
4. MA-4: reduced sizes, covers and controls, then 64x64.

Rules:
- Each allocation is run once by `python3 tools/pe2_s45_formal.py run <ALLOC>`.
- Policy 2:
  - a DUT_FAILURE or TIMEOUT is final and makes its dependents NOT_RUN; independent checks continue;
  - INFRA, VACUOUS and NEGATIVE_CONTROL_FAILED stop the batch.
- No transfer between allocations, no retry, and no rerun of any timed-out or failed name.

## 7. Independent model review R-10 (before execution)

Two non-author reviews read the actual models. No solver was run and no file was changed by either.

| # | review | finding | class | disposition |
|---|---|---|---|---|
| 1 | M-5 | the index induction is sound: the slices follow `s42_cr` exactly, the assumed lines are the asserted lines at r* − 1 (and l* − 1), the base is well-founded, wraparound at r* = 0, 1 is guarded, the SPLIT boundary matches; no circularity | — | recorded |
| 2 | M-5 | the union over the index is exactly the S42_M5C assertion set | — | recorded |
| 3 | M-5 | the correspondence copy uses further equivalent renamings not listed in its comment; the cited unit test did not exist yet; 64x64 correspondence rests on paper | NB | comment corrected; `tests/unit/test_pe2_s45_plan.py` added; `s45_m5x_*_64x64k128` added (informative) |
| 4 | M-5 | **the 64x64 checks did not need the 4x4 base and step checks**, so a 4x4 failure would not have blocked them | **BLOCKING** | **fixed:** added to every 64x64 M-5 check's `needs`; checked by the unit test |
| 5 | M-5 | the controls show reachability, not necessity of the assumptions | NB | `s45_m5r_nopred_ind_4x4k4` added; the rest recorded in 4.3 |
| 6 | M-5 | 4x4 limits tight compared with the recorded `s42_m5c` costs | NB | base 15 s, covers 25 / 30 s |
| 7 | M-5 | no counterexample to induction found by hand; timeout risk from dynamic indexing at 64x64 | NB | recorded |
| 8 | M-5 | the I-0 fold and the 400 s against 430 s reconciliation must be stated | NB | section 1 |
| 9 | LC-W | the top changes only the write ports; the assumptions are index legality except `a_lw_cnt` (a count rule) | NB | described in section 3 |
| 10 | LC-W | counts correct; the control discriminates; writes reach the list only through `chk_ok`; a PASS adds little beyond `e2_lc2`; `c_lw_lb` is weak; the cover limit may be tight | NB | recorded in section 3. The limit is fixed by the decision (25 s) |
| 11 | ILK-0 | expected 1-inductive with nothing assumed; E2 cannot change mode while partition 1 has a draining slot, staged or head job; partition 1's column tokens survive and can stay frozen in FULL | NB | design observation in section 5 |
| 12 | ILK-0 | the cover showed only a presented start | NB | `!ready[0]` added |
| 13 | I-1 | the failed lines are 277/279 today; the lifecycle list assumed is unnecessary | NB | line correction recorded; `S4_ANY` and the list dependency removed |
| 14 | I-2 | frame and effect match E2 under legality; the step from a free state is sound; the maxima's new values are not asserted; the control is at 4x4 BMC only | NB | scope stated in section 5 |
| 15 | runner | counts, tags and trace entries match; some build artefacts were stale | NB | every Stage 4.5 model rebuilt from clean before the preregistration commit |

**Every model was rebuilt from clean after these changes** and passes the runner's audit (property counts, named assumptions, cut points, configuration read-back). The trace models are byte-identical to the recorded ones.
