# 303. PE-2 Stage 4.6: evidence campaign results, diagnostics, criterion matrix, dependency graph, allocation ledger and the E3 release proposal

> Status: **SUBMISSION, stopped for acceptance review** (owner, docs/299).
> - Branch `pe2/stage4.6` from `7cd5f0fe`. Main `1f3cb3d`, not merged.
> - E2 `b1e0f11` unchanged.
> - No RTL, simulation, synthesis, second solver, retry or remote CI.
> - **Stage 4 is NOT fully accepted. No unconditional acceptance is declared.** Stage 5 is not started.
> - The preregistration docs/300 (`6cb1154`, with the non-author review R-12) was committed before any check. The ledger is in `c671b3a`.
> - The E3 release proposal is docs/302. The M-5 64x64 plan is docs/301.

## 0. Summary

**Execution.**
- 27 checks ran; 13 were NOT_RUN (9 by prerequisite, 4 refused at preflight).
- **196.3 s of the 838 s ceiling**; cumulative 4,497.6 of 10,393 s.
- Classes: 15 PASS, 6 EXPECTED_NEGATIVE, 5 TIMEOUT, 1 DUT_FAILURE. No VACUOUS, no INFRA.
- Every negative control that ran was found as required, except the I-2 control, which timed out.

**Newly established on E2 (each within its scope):**

| lemma | sizes | environment and scope |
|---|---|---|
| **LC-W**: the lifecycle list and the 16 S4_LC lines, with legal live writes (L-1a) | **16x16, 64x64** (with 4x4 from Stage 4.5) | live writes, legal indices only; E2's own grant; route T-b at 64x64. Base and step at each size. Non-vacuity: section 1.2 |
| **Drain prerequisite under the grant cut**: the lifecycle list, the S4_LC lines and S42_DR, jointly | 4x4 | live writes (L-1a); **E2's converter grant a free cut point**, so the result holds for every grant schedule, including E2's and the M-11 models' equal schedule. Cover (4 S42_DR cells) PASS; control found |
| **XK-0**: every staged, head, row-chain (including row H's own register) and column-chain element index is inside the block | 4x4 (base, step, cover, control); 16x16 (base, step, control; **cover TIMEOUT**) | no lemma assumed; NA-K and L-1a; grant cut. The control shows `xk_pv` / `xk_pk` depend on NA-K's k bounds |

**Not established:**

| item | result | consequence |
|---|---|---|
| **RF-1 (M8-T with ILK-0)** | the step **FAILED again**, now on `m8t_fs_d` (`m8_props.vh:80`), not on `m8t_own` | M8-L and M8-A were not run, so M-8 progress and the M-5 finalization premise stay open, and VR-1 stays held. The new counterexample is **not diagnosed**: no trace was authorized (section 2.1) |
| **RF-2 (M-11 out, 4x4, XK-0 assumed)** | both partitions' checks **TIMED OUT** at 24 s (P = 0 in step 2, P = 1 in step 1). Both controls were found | Stage 4.4's quick counterexamples did not recur within the limit, but no pass. **M-11 part B stays not established** |
| **XK-0 16x16 cover** | TIMEOUT 15 s; `c_xk_pk` reached at step 3, the row and column covers not by step 6 | by policy 2 the four 64x64 XK-0 checks were refused at preflight |
| **LC-W S4_LC covers at 4x4** (`s46_lcw_covl`) | TIMEOUT 20 s at step 10; 5 of 6 cells reached (`c_final` both partitions, `c_two` both, `c_error` one) | non-vacuity of the live-write list not formally completed (section 1.2) |
| **I-2 new control** | TIMEOUT 20 s, in step 3: the last step of bmc 4, the review's zero-slack point | the 16x16 and 64x64 steps were NOT_RUN. Hypothesis H-I2 (the 32-bit remainder) is **not supported**: the control without it timed out too |

## 1. Results by allocation (ledger lines 1,239 to 1,319)

| allocation (ceiling) | check | class | cost (s) |
|---|---|---|---|
| **MA-7** (200) | `s46_m8t_base_4x4k4` / `_ind` | PASS / **DUT_FAILURE** (`m8t_fs_d`) | 5.3 / 0.4 |
| | `s46_m8t_cover_4x4k4` / `_canary` | PASS (step 7) / EXPECTED_NEGATIVE (`[p_canary44]`) | 1.6 / 3.9 |
| | `s46_m8l_*` (4), `s46_m8a_*` (3) | NOT_RUN (prerequisite) | 0 |
| **R46-L** (165) | `s46_lcw_covw_4x4k4` (write covers, list assumed) | PASS | 1.9 |
| | `s46_lcw_covl_4x4k4` (S4_LC covers) | **TIMEOUT** (5 of 6 cells) | 20.0 |
| | `s46_lcw_base` / `_ind_16x16k128` | PASS / PASS | 1.0 / 3.0 |
| | `s46_lcw_base` / `_ind_64x64k128` | PASS / PASS | 4.0 / 10.0 |
| **R46-D** (80) | `s46_drc_base` / `_ind_4x4k4` | PASS / PASS | 25.8 / 2.5 |
| | `s46_drc_cover_4x4k4` / `_canary` | PASS (step 6) / EXPECTED_NEGATIVE (`[p_canary]`) | 2.3 / 0.7 |
| **R46-X4** (50) | `s46_xk0_base` / `_ind` / `_cover` / `_canary_4x4k4` | PASS / PASS / PASS (steps 3, 6, 6) / EXPECTED_NEGATIVE (`xk_pk`) | 0.8 / 0.3 / 1.4 / 0.4 |
| **R46-X16** (70) | `s46_xk0_base` / `_ind_16x16k128` | PASS / PASS | 0.9 / 2.0 |
| | `s46_xk0_cover_16x16k128` | **TIMEOUT** | 15.0 |
| | `s46_xk0_canary_16x16k128` | EXPECTED_NEGATIVE (`xk_pk`) | 4.2 |
| **R46-X64** (120) | the four 64x64 checks | NOT_RUN (preflight refused: prerequisite `s46_xk0_cover_16x16k128` not established) | 0 |
| **R46-O** (88) | `s46_m11_outctl0_4x4k4` / `s46_m11_out0_4x4k4` | EXPECTED_NEGATIVE (`u_out`) / **TIMEOUT** | 8.0 / 24.0 |
| | `s46_m11_outctl1_4x4k4` / `s46_m11_out1_4x4k4` | EXPECTED_NEGATIVE (`u_out`) / **TIMEOUT** | 12.9 / 24.0 |
| **R45-I** (65) | `s46_i2_canary_4x4k4` | **TIMEOUT** | 20.0 |
| | `s46_i2_ind_16x16k128`, `_64x64k128` | NOT_RUN (prerequisite) | 0 |

**No failed, timed-out or not-run check is rerun. Their names are preserved.**

### 1.1 Applicability

| item | value |
|---|---|
| design | E2 sha256 `aced694c…` in every manifest |
| configurations | 4x4k4 `4e3c3c4a…`, 16x16k128 `cb8784db…`, 64x64k128 `506e7dea…` |
| abstraction | control abstraction (cells' data free) |
| route T-b | LC-W 64x64 only |
| grant cut `g` | drain (R46-D), XK-0, RF-2 |

### 1.2 LC-W non-vacuity (paper observation, not a reclassification)

The live-write covers are now split. Together with the Stage 4.5 cover they reached:
- the two write covers (`s46_lcw_covw` PASS, and Stage 4.5's run);
- `c_final` and `c_two` for both partitions;
- `c_error` for one partition in this run;
- `c_final` for one partition and `c_error` for both in Stage 4.5's run.

Every cell has been reached in some live-write run, but **no single check completed**.

The tied environment is a sub-environment, and its cover `e2_lc2_cover_4x4k4` passed all six cells. So non-vacuity is implied, as docs/298 section 3 recorded. **The class stays TIMEOUT.** At 16x16 and 64x64 no live cover was planned.

## 2. Diagnostics

### 2.1 RF-1: the M8-T step fails on `m8t_fs_d`

**The failing line** (`m8_props.vh:80`): "a final row has been passed by the slot's first term": `sv[sD] ∧ scd[sD] = 0 → fpD ≥ sel[sD] + 1`.

**What the result shows, and what it does not:**
- With ILK-0 assumed, the counterexample to induction violates `m8t_fs_d` and **no longer violates `m8t_own`**. This is consistent with ILK-0 excluding the DT-1 state.
- It does **not** show that every `m8t_own` counterexample is excluded: the solver reports one counterexample.
- The base case at depth 8 PASSED, the cover was reached, and the control was found.

**Not diagnosed.** No trace was written. A trace needs an authorized diagnostic allocation, and this release had none for RF-1.

**What a diagnosis must decide (protocol D-a to D-e of docs/296 section 2):**
- whether the free state is reachable;
- in particular, how the ghost `fp` relates to the countdown `scd` of the same slot before finality. `m8t_fs_d` and `m8t_fs_o` constrain `fp` only once `scd = 0`. Nothing in the assumed set states the complementary relation that holds while `scd ≠ 0` (a reading of the line set, not a diagnosis; a hypothesis only).

**Do not assume that the failed induction state is unreachable** (docs/295).

**Proposed:** one 30 s diagnostic trace of `s46_m8t_ind_4x4k4` (identical model, sha recorded, counterexample written), as in Stage 4.5's R45-T. **Not run.**

### 2.2 RF-2: the out components time out with XK-0 assumed

**What this run showed:**
- In Stage 4.4 both out checks failed quickly: their traces took 7.3 and 11.3 s. The counterexample was an invalid token's out-of-range index (docs/298 section 2.2).
- With XK-0 assumed in both copies, **neither check found a counterexample within 24 s**: P = 0 was checking step 2, P = 1 step 1.
- The controls (P's abort free per copy) were found in 8.0 and 12.9 s. The models are therefore not over-constrained into vacuity at the steps the controls reach.

**What it does not show:**
- **This is not evidence that the out component holds.**
- It is consistent with XK-0 excluding the DT-2 / DT-3 state.
- It does not exclude another counterexample beyond the limit.

**The full bundle comparison was kept: no masking.**

**Scope** (as preregistered):
- the equal grant;
- B0 union;
- 4x4;
- one-step unwinding;
- no cover on RF-2's assumption set.

### 2.3 I-2 control and the XK-0 16x16 cover

- **I-2 control.** It timed out in the last step of its bmc depth. The new control has no remainder operation, so **H-I2 is not supported**. The cost lies elsewhere in the I-2 model on the live-write top, and is not diagnosed. The earliest possible failure is that last step (review R-12 finding 7), so a depth-4 control leaves the solver no slack.
- **XK-0 16x16 cover.** `c_xk_pk` was reached at step 3. The row and column covers need a launched job's tokens two stages down, which takes 6 steps at 4x4. The search was in step 6 when the limit ended it. The 4x4 cover reached all three. At 16x16 the base and step PASSED and the control was found, so **XK-0 at 16x16 lacks only its cover.**

## 3. Proof-dependency graph (E2; ✔ established, ✘ not established, ◐ partial)

```
ENV(tied) + e2_lc2 ✔(3) ── s42_dr ✔(3, tied)
 ├─ ILK-0 ✔(3) ── I-1 ✔(3, tied) ── D-3 completeness ✔(tied) ; I-2 ✘ (two controls TIMEOUT)
 ├─ M8-T ✘ : Stage 4.4 CTI on m8t_own (excluded by ILK-0); Stage 4.6 RF-1 CTI on m8t_fs_d (undiagnosed)
 │     └─ M8-L ✘ (not run) ── finalization equality ✘ ; VR-1 (held)     M8-A ✘ (not run) ── M-8 progress ✘
 ├─ M8-K ✔(4x4)
 └─ s42_m5h3 ✔(3) ── M-5 I-r ✔(3) ── I-l ✔(4x4, 16x16) / ✘ 64x64 (plan docs/301) ── M-5 ◐
ENV(live, L-1a) ── LC-W list ✔(4x4, 16x16, 64x64; covers ◐)
ENV(live, L-1a, grant cut) ── list + S42_DR ✔(4x4, cover, control) ── XK-0 ✔(4x4) ◐(16x16: cover TIMEOUT) ✘(64x64: not run)
                               └─ RF-2 M-11 out ✘ (TIMEOUT, P = 0 and P = 1) ── M-11 part B ✘ (ctl ✔ arr ✔; mem P1 ✘, buf ✘, out ✘)
D-K (local k check) / E3: proposed (docs/302), not implemented
```

## 4. Mandatory-criterion matrix (E2, after Stage 4.6)

| criterion | status | change in Stage 4.6 |
|---|---|---|
| M-1, M-3, M-9, M-10, M-12 | MET (accepted) | — |
| M-2 | as docs/294; L3 and output data OPEN. **M2-A1 proposed** (docs/302 section 3.2), not recorded | proposal |
| M-4 | as docs/294; cell-level equality and finalization OPEN | — |
| **M-5** | I-r (3 sizes), I-l (4x4, 16x16); I-l 64x64 OPEN with the reformulation plan docs/301; finalization OPEN (M8-L not run) | plan |
| M-6, M-7 | as docs/294 | — |
| **M-8** | safety MET; M8-K established; **M8-T step fails (RF-1), new CTI undiagnosed**; M8-L, M8-A not run; progress OPEN | RF-1 result |
| **M-11** | **MANDATORY OPEN**; RF-2 out TIMEOUT (both partitions); prerequisites under the grant cut established at 4x4; partition independence NOT claimed | drain, XK-0 4x4 |
| **LC-W** | list established live at 4x4, 16x16, 64x64; covers not completed | 16x16, 64x64 |
| **D-3 interlock** | completeness (I-1) established, tied writes; I-2 OPEN | — |
| **NA-K / IO-K** | kept as named assumptions for E2 evidence; XK-0 shows the dependence (control); D-K proposed for E3 | XK-0 control |
| E4-102 | rulings adopted; VR-1 held | — |
| D-2 converter | HS-A confirmed; E3 release proposed (docs/302); CL-1, CL-2 revised for the architecture | docs/302 |

## 5. E3 release proposal (docs/302), in one view

**Two deltas:**
- **D-HS:** HS-A with skid bypass, N = 1, and row ownership retained through external acceptance;
- **D-K:** a local, overflow-safe `1 ≤ k ≤ KMAX` check for every start, with refusal as the handling.

**HS-A against the architecture:**
- every element is mapped to BRA-1 to BRA-16 of aix-arch docs/157 at `ce05a3e0`;
- cycle identity is kept in FULL and in SPLIT without contention (contention defined exactly as ENG-R's `want_n = 11` cycles);
- **M2-A1** is the explicit amendment for SPLIT under contention. It covers timing only and keeps numerical and transaction equivalence;
- CL-1 and CL-2 are revised for the architecture's final reconciliation.

**Progress classes PR-1 to PR-6 are kept apart:**
- offerable-row service is in engine-enabled cycles, independent of both stalls and of q;
- pre-finality and abort cleanup are in p-enabled cycles, named so;
- `stall[q]` never appears in a bound of p.

**D-K evidence and transfer:**
- D-K is invisible under NA-K (KL-1). Its evidence is KL-1 to KL-4.
- The evidence-transfer table covers every established lemma.

**Finding beside the decision's scope (D-K′):** E2 does not check m or n locally for a SINGLE without references either. A SPLIT partition-0 start with m0 > H would drain and offer partition 1's rows. The proposal is to extend the local check to the whole shape. That is for the owner's decision.

## 6. Allocation ledger (immutable)

| allocation | ceiling | preregistered | used | unused (not usable without a decision) |
|---|---|---|---|---|
| MA-7 | 200 | 200 | 11.2 | 188.8; MA-7 balance 594.5 → 583.3 |
| R46-L | 165 | 165 | 39.9 | 125.1 |
| R46-D | 80 | 78 | 31.3 | 48.7 |
| R46-X4 | 50 | 45 | 2.9 | 47.1 |
| R46-X16 | 70 | 65 | 22.1 | 47.9 |
| R46-X64 | 120 | 120 | 0 | 120 |
| R46-O | 88 | 88 | 68.9 | 19.1 |
| R45-I | 65 | 65 | 20.0 | 45.0; R45-I balance 238.4 → 218.4 |
| **total** | **838** | 826 | **196.3** | — |
| unreleased reserve | 2,558.2 → 1,985.2 after the releases | | | |
| **cumulative** | 10,393 | | | **4,497.6 used** |

**No transfer and no retry.**

## 7. Decisions requested

| # | decision |
|---|---|
| S46-1 | Accept within scope: LC-W at 16x16 and 64x64 (base and step); the list and S42_DR under the grant cut at 4x4; XK-0 at 4x4, and at 16x16 without its cover |
| S46-2 | RF-1: authorize one 30 s diagnostic trace of `s46_m8t_ind_4x4k4` (section 2.1). No reformulation before its diagnosis |
| S46-3 | RF-2: the out components timed out with XK-0 assumed. A decision on a reformulation, for example the one-step unwinding split per output group, or a larger limit (explicitly not requested here) |
| S46-4 | XK-0 16x16 cover: a deeper or split cover formulation. Then the 64x64 checks |
| S46-5 | I-2: a control with slack (bmc depth 5 or more, or a cover-style formulation), or record I-2 as a structural argument only |
| S46-6 | M-5 I-l at 64x64: the plan docs/301 (Q-1 first, 190 s; Q-2 only on its timeout) |
| S46-7 | E3 (docs/302): M2-A1 as an acceptance-criterion change; CL-1 and CL-2 to the architecture; D-K′ (whole-shape check) |

## 8. Stop

Stopped for acceptance review. **Not done:**
- any merge;
- any declaration of Stage 4 acceptance;
- any rerun of a failed or timed-out check;
- any trace (none was authorized);
- any RTL or parameter change;
- any E3 implementation;
- Stage 5.
