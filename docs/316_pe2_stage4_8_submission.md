# 316. PE-2 Stage 4.8 submission: E2 evidence results, the revised contracts, the cross-repository handoff, the criterion and evidence-transfer matrices and the exact ledger

> Status: **SUBMISSION, stopped for review** (owner, docs/311).
> - Branch `pe2/stage4.8` from `7ec0ced1`. Main `1f3cb3d`, not merged. No production default changed.
> - E2 `b1e0f11` unchanged. No E3 implementation; no simulation, synthesis, second solver, additional elaboration, retry or remote CI.
> - **Stage 4 is not accepted. Stage 5 is not authorized.**
> - Preregistration docs/312 (committed with review R-15 before any run, `b25dec4`); ledger `06920cb`.
> - Contracts: M2-A1 r2 docs/313; E3 contracts r2 docs/314 (D-K′ P1, D-A / DF-1, M2-A2, the E3 M-5 decomposition, evidence transfer); handoff docs/315. Review R-16 covered all three.

## 0. Summary

**Execution (E2 only):** 51 checks preregistered in four allocations; **36 ran, 15 NOT_RUN** (prerequisite). **283.0 of 745 s**; cumulative **4,883.7 of 10,393 s**. Classes: 4 PASS, 5 EXPECTED_NEGATIVE, 26 TIMEOUT, 1 DUT_FAILURE. Every control that ran was found, except I-2C2, which timed out.

**P1 (D-K′) was not executed:** the revised obligations need about 1,150 s against 1,000 s released, and the elaboration unit is undefined (docs/314 section 1.5). Amendment AM-P1 requested.

| result | consequence |
|---|---|
| **RF-1b:** base PASS, cover PASS, control found; **the step FAILS on `m8t_pnew`** (`m8_props.vh:86`: a live product's slot is never the older of two valid slots), not on `m8t_fs_d` | a further counterexample to induction, **undiagnosed** (no trace authorized). Whether `m8t_fs_d` is now inductive is not shown (the solver reports the line its counterexample violates). M8-L, M8-A NOT_RUN; VR-1 held |
| **RF-2 decomposition:** all four controls found; **`en0` PASS**; the other 23 components **TIMEOUT at 7 s**, 21 of them in step 2 and 2 in step 1 | the per-component limit did not cover model load plus steps 0 to 2. **Hypothesis of docs/306 (the buffer datapath) not supported:** `oif` and `e*`, which read no buffer, timed out like `a*`, `b*`. M-11 part B stays not established |
| **XK-0 16x16 covers:** `c_xk_pk` reached (step 3, 5.8 s); `c_xk_row` and `c_xk_col` **TIMEOUT in step 6** (20 s each) | the 64x64 checks NOT_RUN (cover prerequisite kept). XK-0 64x64 not established |
| **I-2C2** (induction 3): **TIMEOUT 20 s**, in the last induction step ("Trying induction in step 0") | the two steps NOT_RUN; I-2 stays open. The control's harness cost, not its margin, is the limit |

## 1. Results by allocation (ledger lines 1,353 to 1,470)

| allocation (ceiling) | check | class | cost (s) |
|---|---|---|---|
| **MA-7** (200) | `s48_m8t_base_4x4k4` | PASS | 5.6 |
| | `s48_m8t_ind_4x4k4` | **DUT_FAILURE** (`m8t_pnew`) | 0.6 |
| | `s48_m8t_cover_4x4k4` / `_canary` | PASS / EXPECTED_NEGATIVE (`[p_canary44]`) | 1.3 / 4.2 |
| | `s48_m8l_*` (4), `s48_m8a_*` (3) | NOT_RUN | 0 |
| **R48-O** (240) | `s48_m11d_ctloif0` / `ctla00` / `ctloif1` / `ctla01` | EXPECTED_NEGATIVE (`u_out`) ×4 | 5.5 / 11.3 / 8.0 / 13.8 |
| | `s48_m11d_en0_4x4k4` | PASS | 5.9 |
| | the other 23 components (`oif`, `e0`–`e3`, `a0`, `a1`, `b0`–`b3` of both partitions; `en1`) | **TIMEOUT** 7.0 each (step 2; `b11`, `b21` step 1) | 161.0 |
| **R48-X** (240) | `s48_xkc0_cover_16x16k128` | PASS (step 3) | 5.8 |
| | `s48_xkc1_cover_16x16k128` / `s48_xkc2_…` | **TIMEOUT** (step 6) | 20.0 / 20.0 |
| | the seven 64x64 checks | NOT_RUN | 0 |
| **R45-I** (65) | `s48_i2_canary_4x4k4` | **TIMEOUT** | 20.0 |
| | `s48_i2_ind_16x16k128`, `_64x64k128` | NOT_RUN | 0 |

No failed, timed-out or not-run check is rerun; names preserved.

## 2. E2 evidence dispositions

| item | disposition (for the owner) |
|---|---|
| CR-1, Q-1 I-l 4x4 / 16x16; 64x64 base-only | accepted (S47-1); unchanged |
| RF-1 diagnosis (staged n = 0) | accepted as a diagnosis (S47-2). RF-1b did not establish M8-T; the new CTI on `m8t_pnew` is undiagnosed |
| RF-2 | not established; the decomposition's components are each under 7 s per limit; the timeouts are uniform across components |
| XK-0 | 4x4 established; 16x16 base, step, control, and now `c_xk_pk`; `c_xk_row`, `c_xk_col` not reached; 64x64 not run |
| I-2 | open; three controls have now timed out (two bmc, one induction) |
| LC-W | unchanged (3 sizes, covers incomplete) |

## 3. Proof-dependency graph (E2)

```
ENV(tied) + e2_lc2 ✔(3) ── s42_dr ✔(3)
 ├─ ILK-0 ✔(3) ── I-1 ✔(3, tied) ; I-2 ✘ (control TIMEOUT ×3)
 ├─ M8-T ✘ : CTI m8t_own (ILK-0); m8t_fs_d (staged n = 0, diagnosed); RF-1b CTI m8t_pnew (undiagnosed)
 │     └─ M8-L ✘ (not run) ── finalization ✘ ; VR-1 held      M8-A ✘ (not run)
 ├─ M8-K ✔(4x4)
 └─ m5h3 ✔(3) ── I-r ✔(3) ── I-l ✔(4x4, 16x16) ◐(64x64 base only) ── M-5 ◐
ENV(live, L-1a) ── LC-W ✔(3; covers ◐)
ENV(live, grant cut) ── list + S42_DR ✔(4x4) ── XK-0 ✔(4x4) ◐(16x16: 1 of 3 covers) ✘(64x64)
                       └─ RF-2 ✘ (u_out TIMEOUT; 1 of 24 components PASS) ── M-11 part B ✘
E3: proposals only (docs/313, docs/314); D-K′ candidate unbuilt; P1 stopped
```

## 4. Mandatory-criterion matrix (E2, after Stage 4.8)

| criterion | status | change in Stage 4.8 |
|---|---|---|
| M-1, M-3, M-9, M-10, M-12 | MET (accepted) | — |
| M-2 | OPEN, unamended; M2-A1 r2 reviewed (R-16, three blocking fixed), not recorded; the HSR-2 equivalence returned (AQ-1) | M2-A1 r2 |
| M-4 | account level established; cell-level equality and finalization OPEN | — |
| M-5 | **mandatory OPEN**: I-r 3 sizes; I-l 4x4, 16x16; 64x64 base-only; finalization OPEN | E3 decomposition prepared |
| M-6, M-7 | as docs/294 | — |
| M-8 | safety MET; M8-K established; **M8-T step fails (third CTI, `m8t_pnew`)**; progress OPEN | RF-1b result |
| M-11 | **MANDATORY OPEN**; RF-2 decomposition: 1 of 24 components PASS | R48-O |
| LC-W | as before | — |
| D-3 | I-1 established (tied); I-2 OPEN | I-2C2 TIMEOUT |
| XK-0 | 16x16 `c_xk_pk` reached; two covers OPEN; 64x64 not run | R48-X |
| NA-K / IO-K | named E2 assumptions; D-K′ (R − H, KL-0) proposed; IO-K open upstream | docs/314 |
| D-2 / E3 | HS-A direction accepted (HSR-1); D-A / DF-1 proposed under CUD; S-1 selected; M2-A2 drafted | docs/314 |

## 5. Evidence-transfer matrix

docs/309 section 2, with the changed rows of **docs/314 section 4** (M-2, M-5, M-8, M-11, XK-0, D-K′, D-CLEAN, I-2). Nothing transfers automatically; local shape-check evidence is kept apart from IO-K and the loader obligations.

## 6. Cross-repository handoff

docs/315: AQ-1 (HSR-2 equivalence), AQ-2 / AQ-2b (FULL after contention; shared inputs), AQ-3 (odd R), AQ-4 (M2-A2), AQ-5 (cell-pipeline clear), AQ-6 (DF-1 order), AQ-7 (cleanup end point with new work); the PE statements requested by r5 (S-1, D-A, DF-1, DKS-3/4/5, HSR-3).

## 7. Exact ledger

| allocation | ceiling | preregistered | used | unused (expires) | balance after |
|---|---|---|---|---|---|
| MA-7 | 200 | 200 | 11.7 | 188.3 | MA-7 583.3 → **571.6** |
| R48-O | 240 | 240 | 205.5 | 34.5 | — |
| R48-X | 240 | 240 | 45.8 | 194.2 | — |
| R45-I | 65 | 65 | 20.0 | 45.0 | R45-I 218.4 → **198.4** |
| **total** | **745** | 745 | **283.0** | 462.0 | — |
| P1 | 1,000 + 3 elaborations | not preregistered | **0** | not started | — |
| unreleased reserve | 1,765.2 → 1,285.2 after the R48-O / R48-X releases | | | | |
| **cumulative** | 10,393 | | | | **4,883.7 used** |

Ledger 1,352 → 1,470 lines. No transfer, no retry, no trace.

## 8. Decisions requested

| # | decision |
|---|---|
| S48-1 | Record the Stage 4.8 E2 results within scope (section 2) |
| S48-2 | RF-1b's new CTI (`m8t_pnew`): one diagnostic trace (30 s) before any reformulation, or stop M-8 progress on E2 and carry it to E3 |
| S48-3 | RF-2: the decomposition times out uniformly; a per-component limit covering model load and step 2 (Stage 4.6 reached step 2 at 24 s), or a different reformulation (no larger-limit rerun is requested here) |
| S48-4 | XK-0 `c_xk_row` / `c_xk_col` at 16x16; I-2: a decision whether a fourth control is useful, or I-2 recorded as open with the structural argument as support |
| S48-5 | AM-P1: define the elaboration unit and release P1 (1,150 s, or P1a then P1b) |
| S48-6 | M2-A1 r2 and M2-A2 as acceptance-criterion proposals; send AQ-1 to AQ-7 to the Architecture |

## 9. Stop

Stopped for review. Not done: any merge; any Stage 4 acceptance; any rerun; any trace; any E2 change; any E3 build; P1; Stage 5.
