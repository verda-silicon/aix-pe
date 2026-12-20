# 321. PE-2 Stage 4.9 submission: the RF-1b diagnostic, the P1a result, the exact ledger, the criterion matrix and the outstanding Architecture handoff

> Status: **SUBMISSION, stopped for review** (owner, docs/317).
> - Branch `pe2/stage4.9` from `2a1f0692`. Main `1f3cb3d`, not merged. No production default changed.
> - E2 `b1e0f11` unchanged. No E3 implementation; no simulation, synthesis, second solver, retry, resumption or remote CI.
> - **Stage 4 is not accepted. Stage 5 is not authorized.**
> - Preregistration docs/318 (`85f49cd`, with review R-17 before any elaboration); ledger `de300d0`.
> - Contracts r3 docs/319; diagnosis, corrections and P1b docs/320.

## 0. Summary

| item | result |
|---|---|
| **RF-1b diagnostic** (MA-7, 0.5 s) | the identical model fails on `m8t_pnew` again. The step-0 state (an IDLE product with `pslv = 1`) is **excluded by the established head lemma `[m5_idle_noslot]`** (`s42_m5h3`, 4x4, same environment), which the M8-T model does not assume: **an induction counterexample, not a reachable state**. No reformulation, no rerun; M-8 progress carried to E3 (docs/320 section 1) |
| **P1a** (P1A, 0.9 s) | 3 of 3 lint elaborations OK; 1 of 10 model elaborations (`kl2c:4x4k4`). **The KL-2 control failed on `u_out` at cycle 0**, not on the preregistered `u_state`: classified INFRA_FAILURE, **batch stopped**, the nine KL-0 / KL-1 / KL-2 checks **NOT_RUN**. **Nothing of P1a is established.** The control did discriminate (E2's acceptance of the illegal start changes `cf_ok` in the same cycle); the preregistered acceptance criterion was wrong (docs/320 section 3) |
| contracts | M2-A1 r3 against CTN / CLB (`fin` controlling; X-6 restriction with `fin`; X-6b = CTN-4 (ii); `rret`; CLB-3 shared-port item withdrawn; CLB-4 for FULL, `out_ready` / `stall` cycle-timed); M2-A2 = r6's prepared text, regime F confined to abort (CLP-9); D-A with a slot-identity bit `xs` and a registered per-row cell reset, and DF-1 under CLP-5: the stale-term argument (docs/319) |
| records | M8-L, M8-A, XK-0 64x64 and the I-2 steps recorded as NOT_RUN in the present-status records (docs/314, docs/315 corrected in place; docs/320 section 2); historical records unchanged |

## 1. Exact ledger (lines 1,471 to 1,486)

| allocation | check | class | cost (s) |
|---|---|---|---|
| **MA-7** (30) | `s48_m8t_ind_4x4k4__trace` | EXPECTED_NEGATIVE (diagnostic; `m8_props.vh:86`) | 0.5 |
| **P1A** (575; 13 elaborations) | `s49_kl2c_4x4k4` | **INFRA_FAILURE** (failed on `u_out`; `u_state` required) | 0.9 |
| | `s49_kl0_*` (3), `s49_kl1_*` (3), `s49_kl2_*` (3) | NOT_RUN (batch stopped) | 0 |

| allocation | ceiling | used | unused | balance |
|---|---|---|---|---|
| MA-7 | 30 | 0.5 | 29.5 | MA-7 571.6 → **571.1** |
| P1A | 575 s; 3 lint + 10 model elaborations | 0.9 s; **3 lint + 1 model** | 574.1 s; 9 model elaborations (not reused without a decision) | — |
| **cumulative** | 10,393 | | | **4,885.1 used** |

Elaboration ledger: `results/pe2_s4/p1_elaborations.jsonl` (4 begin / 4 end records). No transfer, no retry, no resumption.

## 2. Mandatory-criterion matrix (E2, after Stage 4.9)

| criterion | status | change in Stage 4.9 |
|---|---|---|
| M-1, M-3, M-9, M-10, M-12 | MET (accepted) | — |
| M-2 | OPEN, unamended; M2-A1 r3 and M2-A2 for contract review only (S48-6) | M2-A1 r3 (docs/319) |
| M-4 | account level established; cell-level equality and finalization OPEN | — |
| M-5 | **mandatory OPEN**; I-r 3 sizes; I-l 4x4, 16x16; 64x64 base-only | — |
| M-6, M-7 | as docs/294 | — |
| M-8 | safety MET; M8-K established; **M8-T step fails; the `m8t_pnew` CTI is excluded by the established head lemma** (diagnosis, not closure); M8-L, M8-A **NOT_RUN**; progress **carried to E3** | diagnosis |
| M-11 | **MANDATORY OPEN**; E2 RF-2 execution stopped (S48-3); `en0` and four controls preserved; KL-4 prepared | — |
| D-3 | I-1 established (tied); **I-2 OPEN**; no fourth control; structural argument supporting only | S48-4 |
| XK-0 | 4x4 established; 16x16 base, step, control, `c_xk_pk`; `c_xk_row`, `c_xk_col` and 64x64 **carried into KL-3** | S48-4 |
| D-K′ | domain accepted (DKP-1); **P1a not established** (control criterion error); P1a-R and P1b proposed | P1a |
| NA-K / IO-K | named E2 assumptions; IO-K open upstream (DKP-4) | — |
| D-2 / E3 | HS-A direction accepted; DO-A: SQR accepted in direction by r6, D-A preferred by the owner (AQ-9); DO-F open (CLP-5; DF-1 argued in docs/319) | docs/319 |

## 3. Evidence-transfer matrix

docs/309 section 2 with docs/314 section 4 (now corrected) and these changes: **M-8** — on E3, M8-T should assume the established head lemma besides ILK-0 and the shape lines (docs/320 section 1); **D-K′** — KL-0 to KL-2 not established on the intermediate (P1a), so nothing of D-K′ transfers; **D-CLEAN** — the `xs` bit and the registered per-row cell reset are new D-A state (DA-4 evidence, reset-domain review). Nothing transfers automatically.

## 4. Outstanding Architecture handoff (for r7)

| # | status |
|---|---|
| AQ-1 | **answered by r6 (CTN-1):** HSR-2's equivalence withdrawn; `fin` controlling |
| AQ-2 | **answered by r6 (CLB-4)** |
| AQ-2b | open: whether the comparator may exclude sequences with shared-port collisions after t₀ (docs/319 section 1, CLB-3) |
| AQ-3 | open: odd R (DKP-1 reads R − H = H, i.e. even R) |
| AQ-4 | superseded by r6's prepared M2-A2; additions now AQ-8 |
| AQ-5 | open: the gated cell reset (D-A, DF-1) and its reset-domain review |
| AQ-6 | open: DF-1's out-of-order retirement against E4-64 / BRA-10 (CLP-5 condition argued in docs/319 section 3.5) |
| AQ-7 | open: the abort-cleanup end point when new work exists |
| AQ-8 | new: M2-A2 additions (non-offer `out_data`; R modulo unowned rows; q's mode-changing start) |
| AQ-9 | new: SQR (CLP-3) or D-A as the DO-A realization |
| AQ-10 | new: the `xs` slot-identity bit as new E3 state |

## 5. Decisions requested

| # | decision |
|---|---|
| S49-1 | Accept the RF-1b diagnosis (an induction gap excluded by `[m5_idle_noslot]`), with M-8 progress carried to E3 |
| S49-2 | P1a: release **P1a-R** (a new control name with the corrected acceptance "fails on `u_out` or `u_state` only", the nine KL checks unchanged) from P1A's remaining 574.1 s and 9 model elaborations, or close P1a as not established |
| S49-3 | P1b (KL-3, KL-4): about 1,365 s and 41 elaborations, after P1a-R (docs/320 section 4) |
| S49-4 | M2-A1 r3, M2-A2 and the D-A / DF-1 argument to contract review; AQ-2b, AQ-3, AQ-5 to AQ-10 to the Architecture r7 |

## 6. Stop

Stopped for review. Not done: any merge; any Stage 4 acceptance; any rerun, retry or batch resumption; any further elaboration; any E2 change; any E3 build; P1b; Stage 5.
