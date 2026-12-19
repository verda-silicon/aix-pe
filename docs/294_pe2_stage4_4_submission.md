# 294. PE-2 Stage 4.4: compositional evidence and design assessment: acceptance submission

> Status: **SUBMISSION, stopped for acceptance review** (owner, docs/290). Branch `pe2/stage4.4` from `11a65f0`. Main `1f3cb3d`, not merged. E2 `b1e0f11` unchanged; no RTL, parameter change, simulation, synthesis, second solver, tool installation or CI. **Stage 4 is NOT fully accepted; no unconditional acceptance is declared.** No Stage 5; Architecture B not adopted.

## 0. Summary

**Execution.** All five released packages were preregistered (docs/291, `fc46b45`) and reviewed by non-authors before execution (R-9, R-9b). Each ran as one command.
- 49 checks ran; 8 were NOT_RUN by prerequisite.
- **384.9 s of the 970 s ceiling**; cumulative 4,104.2 of 10,393 s.
- Classes: 21 PASS, 10 EXPECTED_NEGATIVE (controls found), 15 TIMEOUT, 3 DUT_FAILURE. No VACUOUS and no INFRA.
- Two runner defects refused a preflight before anything started (errata E-8, E-9). They were fixed without any model or plan change and committed before the rerun.

**Newly established on E2 (each within its scope):**

| lemma | sizes | scope |
|---|---|---|
| M8-K: cleanup identity never reused | 4x4 | control found |
| M-2 L1b: write ports and cell inputs equal | 4x4 | cover reached, control found (`e_cin`) |
| M-2 O: both converters select the same row of the same slot | 4x4 | cover reached, control found |
| M6-DP: snapshot-path scale derivation | 16x16 | control found |
| M6-FL: a launch without references is not a continuation | 16x16 and 64x64 | adds nothing beyond `e2_lc2` |
| M6-L2 association | 16x16 | uses the established `g42:m6a` model |
| M-11 ctl and arr components | 4x4, P = 0 and P = 1 | — |
| M-11 mem component | 4x4, P = 0 | — |

**Not established:**
- **M8-T:** the induction step FAILED on the restated ownership line `m8t_own` (base PASS, cover PASS, control found). So the last-contribution lemma **M8-L and the rank lemma M8-A did not run**.
- **M-2 L3:** base TIMEOUT.
- **M6-FS** structural frame: TIMEOUT at 16x16 and 64x64.
- **M-7** 16x16: all four components TIMEOUT.
- **M-11:**
  - the out component FAILED for both partitions;
  - buf TIMEOUT for both partitions, and mem TIMEOUT for P = 1;
  - A-1: step, cover and control TIMEOUT.

No reformulation, retry or diagnostic trace was run after any of these (docs/290).

## 1. Results by package (ledger n 1000 onward)

| package | check | class | cost (s) |
|---|---|---|---|
| **MA-7 M-8** | `s44_m8t_base_4x4k4` / `_cover` / `_canary` | PASS / PASS / EXPECTED_NEGATIVE | 4.6 / 1.2 / 4.4 |
| | `s44_m8t_ind_4x4k4` | **DUT_FAILURE** on `m8t_own` (m8_props.vh:216) | 0.4 |
| | `s44_m8l_*` (4), `s44_m8a_*` (3) | NOT_RUN (prerequisite M8-T) | 0 |
| | `s44_m8k_base` / `_ind` / `_canary` | PASS / PASS / EXPECTED_NEGATIVE | 0.3 / 0.3 / 1.3 |
| **MA-1 M-2** | `s44_m2_l1b_base` / `_ind` / `_cover` / `_canary` | PASS / PASS / PASS / EXPECTED_NEGATIVE (`e_cin`) | 2.5 / 12.0 / 4.4 / 0.6 |
| | `s44_m2_l3_base` / `_cover` / `_canary` | TIMEOUT / TIMEOUT / TIMEOUT | 22.0 / 10.0 / 14.0 |
| | `s44_m2_l3_ind` | NOT_RUN | 0 |
| | `s44_m2_o_base` / `_ind` / `_cover` / `_canary` | PASS / PASS / PASS / EXPECTED_NEGATIVE | 0.4 / 0.4 / 1.1 / 1.5 |
| **MA-6 M-6** | `s44_m6dp_ind_16x16k128` / `_canary_4x4k4` | PASS / EXPECTED_NEGATIVE | 5.8 / 4.0 |
| | `s44_m6fs_ind_16x16k128` / `_64x64k128` / `_canary_4x4k4` | TIMEOUT / TIMEOUT / EXPECTED_NEGATIVE | 8.0 / 10.0 / 2.9 |
| | `s44_m6fl_ind_16x16k128` / `_64x64k128` / `_canary_4x4k4` | PASS / PASS / EXPECTED_NEGATIVE | 0.7 / 5.9 / 0.3 |
| | `s44_m6a_base_16x16k128` / `_ind` | PASS / PASS | 0.6 / 0.8 |
| **MA-3 M-7** | `s44_m7_ctl` / `_mem` / `_arr` / `_out` (16x16) | TIMEOUT ×4 | 25.0 / 20.0 / 20.0 / 20.0 |
| | `s44_m7_canary_4x4k4` | EXPECTED_NEGATIVE (state: `m7_ctl`, `m7_mem`) | 7.7 |
| **MA-8 M-11** | P = 0: ctl / mem / buf / arr / out | PASS / PASS / TIMEOUT / PASS / **DUT_FAILURE** (`u_out`) | 7.8 / 12.9 / 20.0 / 4.1 / 7.2 |
| | P = 0 control | EXPECTED_NEGATIVE (state) | 9.2 |
| | P = 1: ctl / mem / buf / arr / out | PASS / TIMEOUT / TIMEOUT / PASS / **DUT_FAILURE** (`u_out`) | 15.1 / 20.0 / 20.0 / 5.6 / 11.2 |
| | P = 1 control | EXPECTED_NEGATIVE (state) | 12.5 |
| | A-1 base / ind / cover / control | PASS / TIMEOUT / TIMEOUT / TIMEOUT | 0.2 / 6.0 / 10.0 / 10.0 |

**Interpretation of the failures (no trace was preregistered, none was run):**
- **`m8t_own`:** an induction-step failure of the Stage 4.2 ownership line, whose step had never run before. The base case at depth 8 passed, so this is a gap in the induction, not a reachable counterexample. M8-T stays not established. **The exact last-contribution lemma `m8l_last` is formulated and reviewed, but not run.**
- **`u_out` (M-11, both partitions):** the one-step relation from two arbitrary states that agree on P's bits produced different P outputs. That is either a pair of states no run reaches (the relation is checked from free states, with only the lifecycle list and the drain lemma assumed), or a genuine dependence of a compared P output on non-P state. The second would be an isolation finding. **Undiagnosed. A diagnostic trace (about 30 s, MA-8 margin insufficient) needs a decision.** No isolation claim is made.
- The TIMEOUTs follow the docs/290 rule and are not rerun.

## 2. M-5 status (docs/290 section 1, unchanged by this stage)

- Head lemma: accepted at three sizes.
- Per-cell base/step at 4x4 and 16x16: accepted as scoped lemma evidence, with the inconclusive 4x4 control retained.
- 64x64 chain/cell: open. Plan in docs/292 section 1: index induction with sliced ghosts, 515 s proposed from MA-4, not spent.
- Finalization equality: open. Its premise `m8l_last` is not run (M8-T step failed).

## 3. Proof-dependency graph (E2; ✔ established, ✘ not established, ◐ partial)

```
ENV + e2_lc2 ✔(3)  [writes tied; LC-W: not established under live loader writes]
 ├─ s42_dr ✔(3)
 │   ├─ M8-T ✘ (step fails on m8t_own; base ✔ 4x4)
 │   │    ├─ M8-L last contribution ✘ (not run)  ── finalization equality (M-4 timing premise) ✘
 │   │    │                                     └─ VR-1 E4-102 safe retirement (plan, docs/292 §3) ✘
 │   │    └─ M8-A abort-cleanup rank ✘ (not run) ── M-8 progress ✘ (paper; fault cleanup also needs D-2)
 │   ├─ M8-K identity ✔(4x4)
 │   ├─ M6-DP snapshot derivation ✔(16)   M6-L1 reference path ✔(16; 64 ✘)
 │   └─ M-11 part B: ctl ✔ arr ✔ (P0, P1) · mem ✔ P0 / ✘ P1 · buf ✘ · out ✘ (FAIL) ── part B ✘
 ├─ s41_sca ✔(3) ── M6-L2 ✔(16, 64)
 ├─ M6-FL ✔(16, 64) + M6-FS ✘ (TIMEOUT) ── M6-L3 frame ✘ ── temporal association ✘
 ├─ s42_m6sf ✔(16, 64)
 ├─ s42_m5h3 ✔(3) ── s42_m5c ◐ (4x4, 16x16; 64 ✘) ── M-5 ✘
 └─ s41_relm ✔(4x4) ── M-7 16x16 ✘ (TIMEOUT)
e2_pm2m ✔(4x4) ── M2-L1b ✔ ── M2-O ✔ ; M2-L3 ✘ (TIMEOUT) ── M-2 output data ✘ (composition incomplete)
s42_ilk step ✘ (retained) ── ILK-0 (plan) ── I-1 ✘ ; I-2 (plan)
D-2 converter progress: separate blocker; HS-A recommended (docs/293)
```

## 4. Mandatory-criterion matrix (E2, after Stage 4.4)

| criterion | status | change in Stage 4.4 |
|---|---|---|
| M-1, M-3, M-9, M-10, M-12 | MET (accepted) | — |
| M-2 | 4x4 control / launch data accepted; L1b and O at 4x4 ESTABLISHED; **L3 OPEN (TIMEOUT); output data OPEN** | L1b, O |
| M-4 | K account level established; **cell-level equality and finalization OPEN** (M8-L not run) | — |
| M-5 | head lemma (3 sizes) and per-cell at 4x4 / 16x16 accepted as scoped evidence; **64x64 and finalization OPEN** | plan docs/292 |
| M-6 | M6-L0 (3), M6-L2 (16, 64), slot allocation (16, 64), derivation (16: both paths), M6-FL (16, 64); **frame M6-FS OPEN, 64x64 derivation OPEN, temporal association OPEN** | M6-DP, M6-L2 16, M6-FL |
| M-7 | 4x4 accepted; **16x16 OPEN (TIMEOUT)** | — |
| M-8 | safety MET; M8-K ESTABLISHED; **M8-T step FAILED; progress OPEN** | M8-K |
| M-11 | **MANDATORY OPEN**: components ctl and arr established at 4x4; out component FAILED (undiagnosed); buf / mem (P1) TIMEOUT; A-1 not established | components |
| D-3 interlock | **OPEN**; ILK-0 registered (docs/292 section 2) | plan |

## 5. Exact candidate applicability (Stage 4.4)

| item | value |
|---|---|
| design | E2 `mx_stream_p.v` sha256 `aced694c…` in every manifest (unchanged since `b1e0f11`) |
| configurations | 4x4k4 `4e3c3c4a…`, 16x16k128 `cb8784db…`, 64x64k128 `506e7dea…` |
| environment | operand writes tied (fc_top_p, pm2_top, m7_top); **M-11 with live loader writes, under condition LC-W** (not established) |
| abstraction | the control abstraction; data values free (M-2 output data and M-11 data by composition) |
| grant | M-11: E2's wire `g` cut and equal in both copies (external schedule), an over-approximation |
| per check | model sha256, defines and configuration read-back in each ledger line and manifest |

## 6. Execution ledger (immutable)

| allocation | ceiling (docs/290) | used in 4.4 | ledger balance after |
|---|---|---|---|
| MA-7 | 220 | 12.5 | 594.5 |
| MA-1 | 150 | 68.9 | 870.6 |
| MA-6 | 180 | 39.0 | 154.9 |
| MA-3 | 130 | 92.7 | 53.2 |
| MA-8 | 290 | 171.8 | 121.1 |
| **total** | 970 | **384.9** | — |
| **cumulative** | 10,393 | | **4,104.2 used** |

The preflight refusals (E-8, E-9) cost nothing and are recorded as NOT_RUN / PREFLIGHT_REFUSED lines.

## 7. Plans and design assessments delivered (not executed)

- **docs/292:**
  - M-5 64x64 by index induction with sliced ghosts (515 s, MA-4);
  - ILK-0 (registered as a strengthening after the failure; a separate reachability lemma), I-1 and I-2 (280 s, source to be named);
  - VR-1 E4-102 safe retirement (120 s).
- **docs/293:**
  - the converter correction: HS-A (shared converter with per-partition holding stages and skid bypass) is recommended; HS-B and NCB-2 are compared;
  - grant-count, enabled-cycle and wall-clock bounds kept separate;
  - E4-102: a squash mark is not proof of no residual read (the head runs out after an abort), so safe retirement is VR-1;
  - the RPI-A / RPI-B supplement requested from the architecture owner;
  - the subsequent architecture clarification is not yet published.

## 8. Decisions requested

| # | decision |
|---|---|
| S44-1 | Accept the newly established lemmas of section 0 within their scope |
| S44-2 | M8-T: authorize a diagnostic trace of `s44_m8t_ind_4x4k4` and then a reformulation of the ownership line (the last-contribution lemma depends on it) |
| S44-3 | M-11 out component: authorize diagnostic traces (P = 0, 1) to decide between an unreachable state pair and an isolation finding |
| S44-4 | LC-W: re-establish the lifecycle list with live loader writes (a new `fc_top` variant), a prerequisite of any M-11 result |
| S44-5 | Allocations of docs/292 (M-5 64x64, ILK-0 / I-1 / I-2, VR-1) |
| S44-6 | Converter correction: HS-A, and the M-2 single-job timing question (docs/293 section 2) |

## 9. Stop

- Stopped for acceptance review.
- Not done:
  - any merge;
  - any declaration of Stage 4 acceptance;
  - any rerun of a timed-out check;
  - any trace, reformulation, transfer or retry after a failure;
  - any RTL or parameter change;
  - Stage 5.
