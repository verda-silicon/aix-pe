# 310. PE-2 Stage 4.7 submission: the RF-1 diagnostic, M-5 Q-1 results, the updated criterion matrix, the M2-A1 review and the revised E3 package

> Status: **SUBMISSION, stopped for release review** (owner, docs/304).
> - Branch `pe2/stage4.7` from `6b11be31`. Main `1f3cb3d`, not merged.
> - E2 `b1e0f11` unchanged. No E2 functional change, no E3 implementation, no simulation, synthesis, second solver, retry or remote CI.
> - **Stage 4 is NOT fully accepted. Stage 5 remains closed.**
> - Preregistration docs/305 (`7eb6468`, non-author review R-13) committed before any run; ledger in `6c8e990`.
> - Documents: decision docs/304; diagnosis and plans docs/306; E3 package docs/307; M2-A1 docs/308 (review R-14); evidence transfer, sequence and budget docs/309.

## 0. Summary

**Execution:** 15 checks, **103.1 s of the 220 s** authorized; cumulative 4,600.7 of 10,393 s. Classes: 10 PASS, 4 EXPECTED_NEGATIVE (one of them the diagnostic), 1 TIMEOUT. No DUT_FAILURE, VACUOUS or INFRA; nothing NOT_RUN. Every control was found.

| result | scope |
|---|---|
| **RF-1 diagnosed.** The identical model fails on `m8t_fs_d` again. Partition 1 launches a staged SINGLE with **n = 0**, so `scd = k + n − 1 = 0` makes row 0 final in the launch cycle, before the first term reaches it | the state is a counterexample to induction; unreachable under NA-K by a reviewed text argument (`pv → pn ≥ 1`), **not yet by a check**; reachable on E2 without NA-K (the D-K′ class). RF-1b planned (docs/306 section 1) |
| **Q-1 correspondence CR-1 established** at 4x4 and 16x16 (base and step), with a cell control and a row control found | plus the size-independent justification SJ (docs/305 section 3.2) |
| **Q-1 I-l established at 4x4 and 16x16** (base, step; 4x4 cover reached, control found) | the Stage 4.5 statement, restated over single selections (checked line by line) |
| **Q-1 I-l 64x64 base PASS** (10.6 s; Stage 4.5's base timed out at 30 s) | base only; **the 64x64 step TIMED OUT (60 s)**; M-5 I-l at 64x64 **NOT established** |

## 1. Results by allocation (ledger lines 1,320 to 1,352)

| allocation (ceiling) | check | class | cost (s) |
|---|---|---|---|
| **R47-T** (30) | `s46_m8t_ind_4x4k4__trace` | EXPECTED_NEGATIVE (`m8_props.vh:80`, `m8t_fs_d`; diagnostic, never evidence) | 0.4 |
| **R47-Q** (190) | `s47_m5qx_base` / `_ind_4x4k4` | PASS / PASS | 0.2 / 0.3 |
| | `s47_m5qx_canary_4x4k4` (cell control, induction) | EXPECTED_NEGATIVE (`cr_l`) | 0.3 |
| | `s47_m5qx_canaryr_4x4k4` (row control, induction) | EXPECTED_NEGATIVE (`cr_l`, `cr_l1`, `cr_f0`) | 0.4 |
| | `s47_m5qx_base` / `_ind_16x16k128` | PASS / PASS | 1.0 / 5.1 |
| | `s47_m5q_base` / `_ind_4x4k4` | PASS / PASS | 0.3 / 0.9 |
| | `s47_m5q_cover_4x4k4` | PASS (`c_m5q` reached) | 17.9 |
| | `s47_m5q_canary_4x4k4` | EXPECTED_NEGATIVE (`[p_canary47]`) | 1.7 |
| | `s47_m5q_base` / `_ind_16x16k128` | PASS / PASS | 1.0 / 3.0 |
| | `s47_m5q_base_64x64k128` | PASS | 10.6 |
| | `s47_m5q_ind_64x64k128` | **TIMEOUT** ("Trying induction in step 0") | 60.0 |

- The row control did not fail on `cr_av` (`rv` of the two rows can coincide in its counterexample); it is found because every failed line is a CR-1 line.
- **The timeout is preserved; nothing is rerun.** It was the last check of the chain; 87.3 s of R47-Q are unused and expire. **Q-2 was not run** (not released).
- The trace VCD is kept in the working tree (`results/pe2_s4/traces/`, ignored by git as every earlier trace); docs/306 section 1 records the values the diagnosis uses.

## 2. Diagnostic and plans (docs/306)

- **RF-1 (D-a to D-e, docs/306 section 1):** violating update E2 line 331 with `pn = 0`. No established lemma excludes it; the `[m8l_pn]` line exists only in the unrun M8-L group. **Not classified as unreachable on evidence of a check**: the classification rests on a text argument under NA-K, to be checked by **RF-1b** (M8-T with `pv → pn ≠ 0` and `pv → pk ≠ 0` asserted jointly; 72 s at the docs/291 limits).
- **RF-2:** a complete componentwise decomposition of `u_out` (O-IF, O-E[j], O-A[i], O-B[j], O-EN), with a structural partition test, the same model and assumptions for every component, invalid tokens compared, and 4 controls: 240 s proposed.
- **XK-0 covers:** three separate reachable covers at 16x16 (50 s), then the 64x64 plan (190 s).
- **I-2:** the two control timeouts are explained: their earliest possible counterexample is in the last step of bmc 4 (zero margin). New control I-2C2 as induction depth 3 (two steps of margin), then the two steps: 65 s.
- **M-5 64x64 step:** options Q-2, Q-1s (per-assertion split), or base-only recording.

## 3. Proof-dependency graph (E2; ✔ established, ✘ not established, ◐ partial)

```
ENV(tied) + e2_lc2 ✔(3) ── s42_dr ✔(3, tied)
 ├─ ILK-0 ✔(3) ── I-1 ✔(3, tied) ── D-3 completeness ✔(tied) ; I-2 ✘ (control zero-margin; I-2C2 planned)
 ├─ M8-T ✘ : CTI m8t_own (excluded by ILK-0); CTI m8t_fs_d DIAGNOSED (staged n = 0; RF-1b planned)
 │     └─ M8-L ✘ (not run) ── finalization equality ✘ ; VR-1 (held)     M8-A ✘ (not run) ── M-8 progress ✘
 ├─ M8-K ✔(4x4)
 └─ s42_m5h3 ✔(3) ── I-r ✔(3) ── I-l ✔(4x4, 16x16; Q-1 too) / ◐ 64x64 (Q-1: CR-1 ✔(4, 16) + SJ, base ✔, step ✘ TIMEOUT) ── M-5 ◐
ENV(live, L-1a) ── LC-W list ✔(3; covers ◐)
ENV(live, L-1a, grant cut) ── list + S42_DR ✔(4x4) ── XK-0 ✔(4x4) ◐(16x16: covers planned) ✘(64x64)
                               └─ RF-2 M-11 out ✘ (TIMEOUT; decomposition planned) ── M-11 part B ✘
E3: D-K′ specified, reviewed, candidate written (not built); D-HS, D-CLEAN proposals (docs/307)
```

## 4. Mandatory-criterion matrix (E2, after Stage 4.7)

| criterion | status | change in Stage 4.7 |
|---|---|---|
| M-1, M-3, M-9, M-10, M-12 | MET (accepted) | — |
| M-2 | as docs/294 (L3, output data OPEN). **M2-A1 proposed and reviewed (docs/308, R-14: two blocking findings fixed), not recorded**; M-2 unamended and OPEN | M2-A1 with CLR-3 |
| M-4 | account level established; cell-level equality and finalization OPEN | — |
| **M-5** | I-r (3), I-l (4x4, 16x16); **I-l 64x64: Q-1 base PASS, step TIMEOUT → OPEN**; finalization OPEN (M8-L) | Q-1 |
| M-6, M-7 | as docs/294 | — |
| **M-8** | safety MET; M8-K established; M8-T step fails, **CTI diagnosed** (n = 0, excluded by NA-K by argument); M8-L, M8-A not run; progress OPEN | diagnosis, RF-1b plan |
| **M-11** | **MANDATORY OPEN**; RF-2 out not established; decomposition planned | plan |
| LC-W | list at 3 sizes (accepted S46-1); covers incomplete | — |
| D-3 interlock | I-1 established (tied); I-2 OPEN | I-2C2 plan |
| XK-0 | 4x4 accepted; 16x16 base, step, control accepted; cover OPEN; 64x64 not run | cover plan |
| NA-K / IO-K | named assumptions for E2; NA-K now known to carry the M8-T `n ≥ 1` premise too; D-K′ removes the dependence on E3; IO-K open upstream | diagnosis |
| E4-102 | rulings adopted; VR-1 held | — |
| D-2 converter | HS-A (D-HS) reconciled with CLR / PLS (docs/307) | — |

## 5. M2-A1 and its review (docs/308)

- **Non-author review R-14** (docs/308 section 6): **two blocking findings, both fixed before submission.**
  - A1: the draft's contention definition read only the drain-head row, which is ENG-R's `want_n = 11`, not CLR-3. It is now `fin[0] && fin[1]` over every row of every valid slot.
  - A3: the draft's list of permitted later events went beyond CLR-4. (2) is now CLR-4's literal list. The further consequences (launch, `lc_fail`, later finality, `abt_done`, `slk_valid`, `a_use` / `b_use`, `end_ref`, cross-partition mode-change acceptability, the FULL part after an excepted SPLIT part) are claimed by nothing and go to the Architecture as **CL-1b**.
  - Non-blocking: "excepted" is defined on ENG-R's run; engine independence is the conditional obligation X-6a; CLR-5's closing sentence; the comparator defined.
- M2-A1 now uses the exact CLR-3 definition, permits only TD-1 / TD-2 timing effects as CLR-4 lists them, keeps CLR-5 in every cycle, and **does not close M-2**.
- The same review accepted the **D-K′ shape domain and refusal semantics** as the basis for the candidate (findings B2, B6 fixed in docs/307: representability as an elaboration-time check; KL-2 in two-copy form), and confirmed the CL-3 conflict of D-CLEAN (C2 fixed: `sqo` needs a squashed slot).

## 6. The revised E3 package (docs/307), in one view

- **D-K′:** whole-shape local check (m, k, n) on every start; refusal, atomic, the other partition unaffected; legal shapes unchanged. Reviewed (R-14); **intermediate source candidate written, not built** (`pe2/stage4.7/dk/mx_stream_pk.v`).
- **D-HS:** HS-A with skid bypass, N = 1 grant, ownership and retirement at external acceptance; PR-1 = 2 engine-enabled cycles; cycle identity in FULL and uncontended SPLIT.
- **D-CLEAN:** DO-A by a squash-only run-through (SQR): p's array, chains and timers advance with `!conflict[p] && (!stall[p] || sqo[p])`, launch still gated by `stall[p]`; DO-F met from the point the older rows are offerable. **It necessarily differs in timing from ENG-R when `stall[p]` holds with only squashed work: Architecture question CL-3.**
- **Evidence transfer (docs/309):** per-criterion matrix; nothing transfers automatically; local shape-check evidence kept apart from IO-K and the loader obligations; sequence P0 to P7; **new budget 7,000 solver-s, 120 simulation runs, 6 builds + 2 syntheses** (P1 alone: 1,000 s).

## 7. Allocation ledger (immutable)

| allocation | ceiling | preregistered | used | unused (expires) |
|---|---|---|---|---|
| R47-T | 30 | 30 | 0.4 | 29.6 |
| R47-Q | 190 | 190 | 102.7 | 87.3 |
| **total** | **220** | 220 | **103.1** | — |
| unreleased reserve | 1,985.2 → 1,765.2 | | | |
| **cumulative** | 10,393 | | | **4,600.7 used** |

MA-7 (583.3 s) and R45-I (218.4 s) untouched. No transfer, no retry.

## 8. Decisions requested

| # | decision |
|---|---|
| S47-1 | Accept within scope: CR-1 (4x4, 16x16) with SJ; Q-1 I-l at 4x4 and 16x16; the 64x64 Q-1 base as base-only evidence. M-5 stays OPEN |
| S47-2 | Accept the RF-1 diagnosis (staged n = 0; excluded under NA-K by argument, not by a check) and release RF-1b (72 s from MA-7), then M8-L and M8-A |
| S47-3 | The M-5 64x64 step: Q-2, Q-1s, or base-only |
| S47-4 | RF-2 decomposition (240 s); XK-0 separate covers and 64x64 (240 s); I-2C2 and the two steps (65 s) |
| S47-5 | M2-A1 as an acceptance-criterion change (docs/308) |
| S47-6 | Send CL-3 (D-CLEAN versus CLR-2 / CLR-4), CL-1b (the consequences of M2-A1 (2a) and the FULL part after an excepted SPLIT part) and the PLS-6 naming to the Architecture |
| S47-7 | Release P1 (D-K′ intermediate: build, KL-1 to KL-4; 1,000 s) and decide the E3 budget of docs/309 |

## 9. Stop

Stopped for release review. Not done: any merge; any Stage 4 acceptance; any rerun; any E2 change; any E3 build or implementation beyond the unbuilt D-K′ candidate; Stage 5.
