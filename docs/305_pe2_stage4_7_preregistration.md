# 305. PE-2 Stage 4.7 preregistration: the RF-1 diagnostic trace and M-5 Q-1 at 64x64

> Status: **PREREGISTRATION**, committed before any Stage 4.7 solver run (owner, docs/304 section 2). E2 `b1e0f11` is unchanged.
> - Runner `tools/pe2_s47_formal.py` (own execution loop, patches nothing); plan `results/pe2_s4/plan_formal_s47.json`; test `tests/unit/test_pe2_s47_plan.py`.
> - Harness: `formal/pe2_s47/s47_pre.vh` (define prelude), `formal/pe2_s47/s47_props.vh` (Q-1, CR-1, controls). No earlier file changes.
> - Ledger before Stage 4.7: 1,319 lines; 4,497.6 of 10,393 s used.

## 1. Allocations (220 s, no transfer)

| allocation | ceiling (s) | content | source |
|---|---|---|---|
| **R47-T** | 30 | exactly one diagnostic trace of `s46_m8t_ind_4x4k4` | unreleased reserve |
| **R47-Q** | 190 | docs/301 Q-1 | unreleased reserve |

- Reserve: 1,985.2 s → **1,765.2 s**. MA-7 (583.3 s), R45-I (218.4 s) and every other earlier allocation are untouched: no expired E2 allocation is reused.
- Q-2's 125 s are not released and no Q-2 model exists.

## 2. R47-T: the diagnostic (S46-2)

| name | model | mode, depth | limit | expected |
|---|---|---|---|---|
| `s46_m8t_ind_4x4k4__trace` | `g46:m8t:4x4k4`, **sha `a7661936…`** (the model of `s46_m8t_ind_4x4k4`, ledger line 1242) | induction, 2 | 30 s | NEGATIVE (a counterexample to induction, VCD written) |

- The preflight rebuilds the model with the unchanged Stage 4.6 builder and **refuses the batch if its sha differs** from the recorded one. The model was rebuilt during preparation: byte-identical.
- It is a diagnostic, **never evidence**. It establishes nothing and is not a retry: the original result (DUT_FAILURE) stands.

**Diagnosis protocol (as docs/296 section 2):**
- **D-a, failing state:** the values of the step-0 and step-1 states that `m8t_fs_d` reads (`sv`, `scd`, `sel`, `sm`, `dsl`, the ghost `fp`, the launch and slot-timer inputs), read from the VCD.
- **D-b, reachability:** an assertion that the state is unreachable is made **only with evidence**: an established lemma that excludes it (named, with its scope), or a short argument from E2's text that a reviewer can check. Otherwise the state is reported as **reachability not determined**. No reformulation is assumed to be justified by the trace alone.
- **D-c, harness:** whether a harness element (top, stub, cut) is involved.
- **D-d, ownership:** which engine update or ghost update produces the violation.
- **D-e, observability:** whether the state, if reachable, would be a real defect.
- **A reformulation is proposed only after D-a to D-e**, as a plan, not run (docs/304: no further solver execution).

## 3. R47-Q: Q-1 (docs/301 section 2.1)

### 3.1 The models

| group | defines | what it is |
|---|---|---|
| `m5qx` | `S47_M5QX` | **CR-1:** the Q-1 selections beside the original dynamic reads of `s45_props.vh` (S45_Q_ON) at the same r*, l*. Four equalities (`cr_l`, `cr_l1`, `cr_f0`, `cr_av`), unguarded. Nothing assumed but the environment and the two one-hot ties |
| `m5qx_c` | + `S47_CANARY` | **CR-1 cell control:** `s47_vl` is selected at l* − 1. CR-1 must fail, on `cr_l` only |
| `m5qx_r` | + `S47_CANARYR` | **CR-1 row control** (R-13 finding 7): `ro` tied to the row after r*. CR-1 must fail, on CR-1 lines only |
| `m5q` | `S4_ANY`, `S42_M5H_A`, `S47_M5Q` | **Q-1 I-l:** the Stage 4.5 I-l block restated over the Q-1 reads; the lifecycle list, the head lemma and the I-r lines at r* assumed, as `S45_M5L`; the l* − 1 lines assumed (index induction) |
| `m5q_c` | + `S47_CANARY` | **Q-1 control:** the off-by-one index line `[p_canary47]` (as `[p_canary45]`) |

- Top `formal/pe2_s4/fc_top_p.sv` (tied write ports, **NA-K** `a_shape0/1` unchanged), route T-b (`conflict` cut) at 64x64 only, as `S45_M5L`.
- **Elaborated** (preparation builds, no solver): CR-1 4 asserts / 9 assumes; Q-1 8 asserts, 117 assumes (Stage 4.5's 115 + `q_ro`, `q_lo`), 1 cover; the Q-1 models contain **no** Stage 4.5 assertion or cover and exactly the six I-r assumptions of `s45_props.vh`.
- **Statement preservation** (checked by `test_q1_restates_the_stage45_block`): the Q-1 block is `s45_props.vh` lines 198-244 with five read definitions and `s45_avi` replaced, and every other token renamed `s45_` → `s47_` only. The ghost update (async reset, `mode_flush` not involved, `en` of the row's half), the eight I-l assertions, the six l* − 1 assumptions, the cover and the control are the Stage 4.5 text.

### 3.2 Size-independent justification of the selection equivalence (SJ)

For any R ≥ 1, C ≥ 1 and any state:
1. **The ties add no constraint.** `s47_ro` and `s47_lo` are `anyconst` and are constrained only by `q_ro` (`$onehot(ro) ∧ ro[r*]`) and `q_lo` (`$onehot(lo) ∧ lo[l*]`). For every r* < R and l* < C exactly one pair satisfies them: `ro = e(r*)`, `lo = e(l*)`. So the set of runs over the original symbols (r*, l*, the engine, the environment) is unchanged. No run is excluded (no vacuity), and none is added.
2. **Row selection.** `vrow = OR over g of ({C+1}{ro[g]} & row g of s45_vh)`. With `ro = e(r*)` every term with g ≠ r* is zero, so `vrow = s45_vh[r*·(C+1) +: C+1]`, and likewise `frow`.
3. **Cell selection.** `|(lo & vrow) = vrow[l*] = s45_vh[r*·(C+1) + l*] = s45_vl`, by the packing `s45_vh[g·(C+1) + h] = v_h[g][h]` (s45_props.vh, the generate `s45_rw`). Likewise `fl`.
4. **Predecessor.** `lo >> 1 = e(l* − 1)` for l* ≥ 1, so `vl1 = s45_vl1` and `fl1 = s45_fl1` there. At l* = 0 `lo >> 1 = 0`; every use of `vl1` / `fl1` is inside the block guarded by `s47_l != 0` (as in Stage 4.5), and `cr_l1` is guarded the same way. (At l* = 0 the Stage 4.5 `s45_l1` is all ones, so `s45_vl1` reads a bit of a later row, or out of range at 4x4; it is never used either.)
5. **f0 and avr.** `frow[0] = s45_fh[r*·(C+1)] = s45_f0i`; `|(ro & rv) = rv[r*] = s45_avi`.
6. **Range.** r* < R and l* < C give `r*·(C+1) + l* < R·(C+1)`: the original reads are in range at every size, so no out-of-range read semantics differ.

In the Q-1 models l* is a fresh `anyconst s47_l` with `a_l47: assume (s47_l < C)`, the identical declaration and assumption as `s45_l` / `a_l45`; in CR-1 it is `s45_l` itself.

Each step uses only the one-hot identity and the packing definition, never the values of R or C. **CR-1 at 4x4 and 16x16 checks that the HDL text realizes SJ** (packing, generate, widths), and its control shows that CR-1 detects a wrong selection. CR-1 is not run at 64x64 (`s45_m5x_base_64x64k128`, the full-ghost correspondence, TIMEOUT, preserved); SJ carries the 64x64 equivalence.

**Temporal correspondence:** none needed. The selection is combinational in the same cycle; no register is added. **Reset:** unchanged (no new register; `ro`, `lo` constants). **Index induction:** unchanged (l* − 1 assumptions; base l* = 0).

### 3.3 The checks (one chain: each needs every earlier check of R47-Q)

| # | name | mode, depth | limit (s) | extra prerequisites |
|---|---|---|---|---|
| 1 | `s47_m5qx_base_4x4k4` | bmc 2 | 3 | — |
| 2 | `s47_m5qx_ind_4x4k4` | induction 2 | 3 | — |
| 3 | `s47_m5qx_canary_4x4k4` | **induction 2** | 4 | — (NEGATIVE, on `cr_l`) |
| 3a | `s47_m5qx_canaryr_4x4k4` | induction 2 | 3 | — (NEGATIVE, on CR-1 lines) |
| 4 | `s47_m5qx_base_16x16k128` | bmc 2 | 5 | — |
| 5 | `s47_m5qx_ind_16x16k128` | induction 2 | 7 | — |
| 6 | `s47_m5q_base_4x4k4` | bmc 4 | 5 | I-r, e2_lc2, m5h3 at 4x4 |
| 7 | `s47_m5q_ind_4x4k4` | induction 2 | 5 | as 6 |
| 8 | `s47_m5q_cover_4x4k4` | cover 26 | 30 | as 6 |
| 9 | `s47_m5q_canary_4x4k4` | bmc 14 | 10 | as 6 (NEGATIVE) |
| 10 | `s47_m5q_base_16x16k128` | bmc 4 | 10 | I-r, e2_lc2, m5h3 at 16x16 |
| 11 | `s47_m5q_ind_16x16k128` | induction 2 | 15 | as 10 |
| 12 | `s47_m5q_base_64x64k128` | bmc 4 | 30 | I-r, e2_lc2, m5h3 at 64x64 |
| 13 | `s47_m5q_ind_64x64k128` | induction 2 | 60 | as 12 |

- **Total 190 s.** The 64x64 limits (30 + 60) are those of docs/301.
- **Redistribution within the ceiling, declared:** docs/301 had no CR-1 control. To add the two controls, the CR-1 limits are lowered (4x4 3 + 3 + 4 + 3 in place of 5 + 5; 16x16 5 + 7 in place of 10 + 15) and the 4x4 cover is raised from 20 to 30 s (the Stage 4.5 cover of the same statement took 17.5 s).
- **Stop rule (docs/304):** policy 2; because the checks form one chain, **the first failure, timeout, vacuous cover or ineffective control stops the allocation**; every later check is NOT_RUN. A result is never rerun.
- **Every 64x64 check needs every reduced-size check and control** of Q-1, I-r at 64x64 (established in Stage 4.5) and the 64x64 lifecycle list and head lemma.

### 3.4 What a pass would and would not establish

- **Would establish:** M-5 I-l at 64x64 under the stated environment (tied write ports, NA-K, the lifecycle list and the head lemma assumed), via SJ and CR-1; with I-r at 64x64 (Stage 4.5) the 64x64 per-cell term-index chain.
- **Would not establish:** finalization equality (depends on M8-L, not run); M-5 under live writes; M-5 closure.
- **Scope of the individual checks (R-13 findings 2, 10):** every bmc base here (CR-1 depth 2, Q-1 depth 4) starts from the forced reset and sees almost only reset-like states (for CR-1 at depth 2 `v_h` and `f_h` are zero, so the base equality is trivially true). **The induction steps carry the results** (a free state at step 0). There is **no 64x64 cover**: reachability of the cover state is shown at 4x4 only (`s47_m5q_cover_4x4k4`).

## 4. Diagnostic rules added by R-13 (finding 9)

- **No check depends on a `__trace` name** (checked by the plan test). A diagnostic's EXPECTED_NEGATIVE class is never a prerequisite or evidence.
- If the trace fails on an assertion other than `m8_props.vh:80` (`m8t_fs_d`), that difference is recorded **before** D-a, and the diagnosis covers what the trace shows, not the Stage 4.6 failure by assumption.

## 5. Non-author review R-13 (before execution, of the built models)

A reviewer who did not write the files read the harness, the runner, the test, the plan and the built models (`build/pe2_s4/formal47/models/*`) against docs/301, docs/304 and `s45_props.vh`. No solver was run.

| # | finding | class | disposition |
|---|---|---|---|
| 1 | the CR-1 control at bmc depth 2 cannot fail: every register it reads is reset-cleared and the chain to row 0 takes three cycles, so `v_h = 0` in every checked cycle; it would PASS (NEGATIVE_CONTROL_FAILED) and stop the batch | **BLOCKING** | **fixed:** the control runs as induction depth 2 (a free state) |
| 2 | the CR-1 bases see only reset states; the step carries CR-1 | NB | recorded (section 3.4) |
| 3 | the Q-1 reads are correct; 64x64 model has no `s45_props.vh` 199-218 lines, 6 Stage 4.5 assumptions, 117 assumes, the `conflict` cut | note | — |
| 4 | the one-hot ties and erratum E-7: no vacuity (as `a_r45` / `a_l45`) | note | — |
| 5 | SJ step 4: at l* = 0 the Stage 4.5 read is not "past the row" but in a later row or out of range | NB | corrected |
| 6 | statement preservation passes; line-range comments disagree (198-242 vs 198-244); SJ should state that `s47_l` is the identical declaration | NB | corrected |
| 7 | the cell control's accepted tags too wide; no row-selection control | NB | **fixed:** cell control accepts `cr_l` only; row control `s47_m5qx_canaryr_4x4k4` added (3 s, from the 16x16 CR-1 step 10 → 7 s) |
| 8 | the Q-1 control and the chain are sound | note | — |
| 9 | the diagnostic is identical; preregister that no check depends on a `__trace` name and how a different failing assertion is handled | note | section 4 |
| 10 | §3.4 should state the base-depth scope and the absence of a 64x64 cover | note | section 3.4 |

**Models after the fixes** (rebuilt, no solver): all eight elaborate with the audited counts and no findings; the plan test passes (7 tests). No blocking finding remains.
