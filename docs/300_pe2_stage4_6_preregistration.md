# 300. PE-2 Stage 4.6 preregistration: allocations, models, soundness arguments, prerequisites and the non-author review R-12

> Status: **PREREGISTRATION**, committed before any Stage 4.6 check is started (owner, docs/299).
> - Runner: `tools/pe2_s46_formal.py`. It has its own execution loop and patches nothing.
> - Plan: `results/pe2_s4/plan_formal_s46.json`, 40 checks.
> - Plan test: `tests/unit/test_pe2_s46_plan.py`.
> - New harness: `formal/pe2_s46/` (`s46_props.vh`, `fc_top_lw6.sv`, `m11_top_lw.sv`, `m11o_obs.sv`).
> - E2 `b1e0f11` unchanged.

## 1. Allocations and reconciliation (docs/299 sections 7, 8)

| allocation | ceiling (s) | preregistered limits (s) | checks | source |
|---|---|---|---|---|
| MA-7 | 200 | 200 (M8-T 72, M8-L 94, M8-A 34: the docs/291 limits) | 11 | MA-7 balance 594.5 → at most 394.5 after |
| R46-L | 165 | 165 | 6 | reserve |
| R46-D | 80 | 78 | 4 | reserve |
| R46-X4 | 50 | 45 | 4 | reserve |
| R46-X16 | 70 | 65 | 4 | reserve |
| R46-X64 | 120 | 120 | 4 | reserve |
| R46-O | 88 | 88 (24 + 20 per partition) | 4 | reserve |
| R45-I | 65 | 65 (20 + 15 + 30) | 3 | R45-I balance 238.4; the other 173.4 s stay unusable |
| **total** | **838** | **826** | **40** | reserve 2,558.2 → 1,985.2 s |

**Budget mechanics:**
- For MA-7 and R45-I, the runner's allocation total is the ledger use before Stage 4.6 (196.9 s and 41.6 s) plus the release. So the executor itself refuses any start past the release, and the plan test checks these figures.
- The 12 s preregistered below the ceilings (2 + 5 + 5 in R46-D, R46-X4, R46-X16) is **not** authorization for an extra attempt.
- Each allocation runs as one command.
- A TIMEOUT or DUT_FAILURE is final; only its dependents are NOT_RUN (`tools/pe2_exec.py` policy 2). An INFRA failure, an ineffective control or a VACUOUS cover stops the batch.

## 2. RF-1 (MA-7): M8-T with ILK-0, then M8-L and M8-A

**Models** (`g46:<group>:4x4k4`, tied top `formal/pe2_s4/fc_top_p.sv`):

| model | defines |
|---|---|
| m8t | the docs/291 M8-T defines (`S4_ANY`, `S44_M8T`, `S42_DR_A`) **+ `S45_ILK0_A`** |
| m8l | the docs/291 M8-L defines (+ `S44_M8T_A`, `S42_M5H_A`, `S42_M5C`, named `a_i42` / `a_j42`) + `S45_ILK0_A` |
| m8a | the docs/291 M8-A defines (+ `S44_M8T_A`) + `S45_ILK0_A` |

The controls add `S44_CANARY`, which adds the `[p_canary44]` lines.

**Unchanged from Stage 4.4:**
- The M-8 lines are `formal/pe2_s44/m8_props.vh`, unchanged. At build, the runner compares each model's asserted and covered lines (file:line) with the recorded Stage 4.4 model (`g44:m8t`, `g44:m8l`, `g44:m8a` and their controls). It also checks that the assumed lines differ from Stage 4.4's only by the three ILK-0 lines. All six pass (review R-12 finding 2: the comparison was claimed before it was implemented).
- The only addition is the three ILK-0 lines, assumed: `s45_props.vh` lines 47-49.
- Depths and limits are docs/291's:
  - M8-T: base 8 / 25, step 2 / 20, cover 16 / 15, control 16 / 12;
  - M8-L: 8 / 30, 2 / 30, 16 / 20, 16 / 14;
  - M8-A: 6 / 12, 2 / 12, control 16 / 10.

**Soundness.**
- ILK-0 is established at 4x4, from reset with nothing assumed, on the same tied top (`s45_ilk0_base_4x4k4`, `_ind`). It is an invariant of every reachable state, so assuming it restricts no reachable behaviour. It is a premise, not an environment assumption, and it is a prerequisite of every RF-1 check.
- M8-L and M8-A assume M8-T. M8-T is established, if at all, only jointly with ILK-0 assumed. They therefore assume ILK-0 too, so their premise set is exactly the set on which M8-T rests. This is the one difference from docs/291 for those two groups.

**Prerequisites:**
- M8-T: `e2_lc2` and `s42_dr` at 4x4 (tied), and ILK-0 at 4x4.
- M8-L: those, plus M8-T base and step (new names) and `s42_m5h3` at 4x4.
- M8-A: as M8-T, plus M8-T base and step.

**Not run here:** VR-1 (held until M8-L at each required size).

## 3. LC-W (R46-L)

| check | model | mode / depth / limit |
|---|---|---|
| `s46_lcw_covw_4x4k4` | `g46:lwcw:4x4k4`: `S4_ANY` (the list ASSUMED, established live at 4x4) + `S45_LW`; covers `c_lw_wr`, `c_lw_lb` only | cover 26 / 20 |
| `s46_lcw_covl_4x4k4` | `g46:lwcl:4x4k4`: `S4_LC` + `S4_ANY` (the list asserted, as `S4_LC` requires); the six S4_LC covers only | cover 26 / 20 |
| `s46_lcw_base` / `_ind_16x16k128` | `g46:lw:16x16k128` (S45_LW group) | bmc 4 / 15; induction 2 / 20 |
| `s46_lcw_base` / `_ind_64x64k128` | `g46:lw:64x64k128`, **route T-b** (the conflict stall a free input) | bmc 4 / 30; induction 2 / 60 |

- **Route T-b at 64x64:** the tied analogue `e2_lc2_*_64x64k128`, whose timings docs/298 quoted (4.7 / 11.3 s), was built with it. The cut is a sound over-approximation (AB-1): a list established with a free conflict holds for E2's conflict.
- **The cover split** is the docs/298 plan as approved. It is a new formulation, not a rerun of `s45_lcw_cover_4x4k4` (TIMEOUT, preserved).
- **Recorded expectation (not a prediction of the outcome):**
  - in the tied environment all six S4_LC cover cells were reached at step 10 (`e2_lc2_cover_4x4k4`, 15.0 s);
  - the live cover was still at step 10 when it timed out at 25 s;
  - `s46_lcw_covl_4x4k4` (20 s) is therefore at risk of a TIMEOUT. That risk was in the approved plan.

## 4. The drain prerequisite under the equal-grant cut (R46-D)

**Why the cut.**
- The M-11 models (RF-2) make E2's converter grant `g` a free cut point in both copies and assume the two values equal: the externally controlled grant schedule.
- At every BMC step they also **assume** the lifecycle list and S42_DR in each copy.
- Those assumptions are sound for that model only if the lemmas hold for **every** grant sequence the cut admits, not only for E2's own grant. A cut `g` can withhold the converter from a single wanting partition, or serve either partition when both want.
- The lifecycle list and S42_DR do not mention `g`, `rr` or `out_ready`, but their transitions depend on `row_fire`, which depends on `g`.
- Four of the extra S4_LC lines asserted with them (`m9_row`, `m9_snf`, `lt2_ref`, `m9_done`) read `out_valid`, which reads `g`. They hold for every `g`, because `out_valid[p]` implies `want_n[p]` (review R-12 finding 4).
- So they are proved here with `g` cut, under live writes (L-1a).

**The cut is an over-approximation of E2 and of the M-11 schedule:**
- E2's `g` is one value of the free `g` in every cycle;
- `out_valid = {want_n[1] && g, want_n[0] && !g}` keeps at most one offer per cycle for any value of `g`;
- a lemma established with `g` free therefore holds for E2 and for the M-11 models' equal schedule.

| check | model | mode / depth / limit |
|---|---|---|
| `s46_drc_base` / `_ind_4x4k4` | `g46:drc:4x4k4`: `S4_LC` + `S4_ANY` + `S42_DR`, **jointly asserted** (the list's own live-write proof, LC-W, used E2's grant and does not transfer to the cut); live-write top `fc_top_lw.sv`; cut `g` | bmc 10 / 28; induction 2 / 20 |
| `s46_drc_cover_4x4k4` | `g46:drcv:4x4k4`: the list ASSUMED (established by drc), `S42_DR` asserted, cut `g`; the four S42_DR covers | cover 16 / 15 |
| `s46_drc_canary_4x4k4` | `g46:drcv_c`: + `S42_CANARY` (the `[p_canary]` line "dr + 1 < sm", deliberately false) | bmc 16 / 15; FOUND only if every failed assertion is a `[p_canary]` line of `s42_props.vh` |

**Applicability (the "applicable" prerequisites of docs/299 section 3).** The environment of RF-2 is inside this one:
- live writes satisfying L-1a in each copy (section 7);
- `g` free in each copy, constrained only to be equal;
- `mode_req = 1`;
- the same `a_shape` (with m ≤ H, the SPLIT shapes).

**Registered and direct `out_ready`.** The two-copy top drives `out_ready` directly, where this top registers it from a free input. Every value sequence of the direct input is the registered one shifted by one cycle. The lemmas do not mention `out_ready`, so the reachable state sets agree outside that register, as in Stage 4.4.

## 5. XK-0 (R46-X4, R46-X16, R46-X64)

**Lines** (`formal/pe2_s46/s46_props.vh`, `S46_XK0`), per partition p:
- `pv[p] → pk[p] ≥ 1` `[xk_pv]`;
- `pk[p] ≤ KMAX` `[xk_pk]`;
- `hkl[p] ≤ KMAX` `[xk_hkl]`;
- `hk[p] < KMAX` `[xk_hk]`;
- `hv[p] → hk[p] < hkl[p]` `[xk_hv]`.

Per row: `xk[r] < KMAX` `[xk_row]`. **Row H's own stage register:** `g_row[H].g_stage.sk_ < KMAX` `[xk_sh]`, added after review R-12 finding 1. In SPLIT the cut mux drives `xk[H]` from `hk[1]`, so `[xk_row]` leaves that register unconstrained. `mode_flush` keeps it, so an accepted start that returns to FULL would expose a free value: a counterexample to induction from an unreachable state. Per column: `y0k[j] < KMAX` and `y1k[j] < KMAX` `[xk_y0]`, `[xk_y1]`.

**Counts:** 11 + R + 2C lines (23, 59, 203). All lines are unconditional on validity, as the M-11 trace requires (an invalid token's stale index).

**Environment:**
- `a_reset`, `a_shape0`, `a_shape1` (NA-K);
- L-1a on `fc_top_lw6.sv`, which is `fc_top_lw.sv` line for line without `S46_NOK`;
- **`g` cut** (section 4's reason: RF-2 assumes XK-0 under the cut);
- route T-b added at 64x64.

**No lemma assumed.**

**Why it is expected to be 1-inductive** (review R-11's hand argument, finding 1 fixed):
- acceptance writes `pk = k` with 1 ≤ k ≤ KMAX under NA-K;
- launch writes `hk = 0` and `hkl = pk` ≥ 1 (since `pv`);
- the head increments only while `hk + 1 ≠ hkl` and clears `hv` at `hk + 1 = hkl`;
- launch takes precedence over the head step in the same cycle;
- every row-chain stage register copies its predecessor's index (`xk[gi-1]`), and `mode_flush` and a disabled cycle keep it. The wire `xk[H]` in SPLIT is the head `hk[1]`; the register behind it is bounded by `[xk_sh]`;
- the column chains copy from the heads;
- reset clears everything.

A reachable counterexample would be a design finding, not a reason for a strengthening.

**Covers** (non-vacuity, shallow at every size):
- `c_xk_pk`: a staged block of exactly KMAX elements;
- `c_xk_row`: a valid row-1 token with a nonzero index;
- `c_xk_col`: partition 1's column stage 1 in SPLIT with a nonzero index.

**Discriminating control** (`g46:xk0_c`, define `S46_NOK`):
- the same model with the block-length bounds of `a_shape0/1` removed (m and n bounds kept);
- it is FOUND only if every failed assertion is an XK-0 line. That condition is automatic here, because the model has no other assertions;
- it shows that `xk_pv` and `xk_pk` depend on NA-K, the dependence S45-8 records;
- it does not show that every line is non-vacuous (review R-12 finding 5). Non-vacuity rests on the three covers.

**Limits:**

| size | base | step | cover | control |
|---|---|---|---|---|
| 4x4 | bmc 10 / 10 | induction 2 / 15 | depth 12 / 10 | bmc 6 / 10 |
| 16x16 | bmc 4 / 15 | 20 | 15 | 15 |
| 64x64 | bmc 4 / 30 | 50 | 20 | 20 |

**Order:** each size needs all four checks of the smaller size.

## 6. I-2 (R45-I): the new control and the two unlaunched steps

**Diagnosis of the Stage 4.5 control's timeout** (`s45_i2_canary_4x4k4`, 10 s; static, no solver):
- the control selected the neighbouring element with `(s45_el + 1) % AW` on 32-bit operands;
- the recorded control model has **five `bvurem` terms against four in the plain model** (`build/…/g45_i2_canary_4x4k4/model.smt2` against `g45_i2_4x4k4`). The extra one is the 32-bit remainder;
- **hypothesis H-I2 (not verified):** the solver's cost is in that remainder.

**New control S46_I2C:**
- `S45_I2` unchanged, plus one deliberately false line `[p_canary46]`;
- it compares a targeted A entry with the element `s45_el ^ 1`: the neighbour within its pair, defined because AW = KMAX is a power of two ≥ 2 at every size, and with no division or remainder;
- it is FOUND only if every failed assertion is that line;
- 4x4, bmc 4, 20 s.

**If it is found:**
- `s46_i2_ind_16x16k128` (15 s) and `s46_i2_ind_64x64k128` (30 s) run, on `g46:i2`: the S45_I2 group unchanged;
- these are the docs/296 steps `s45_i2_ind_*` (NOT_RUN in Stage 4.5, preserved), under new names.

## 7. RF-2 (R46-O): the two 4x4 out components with XK-0

**Models** `m11o<P>_out:4x4k4`.

**Unchanged from Stage 4.4:** the Stage 4.4 construction of `m11c<P>_out`, step for step, in `build_m11o`:
- the same classification of P's state, compared at build with the Stage 4.4 ledger values: P = 0 1,440 bits (ctl 223, mem 256, buf 912, arr 49); P = 1 2,117 bits (ctl 225, mem 320, buf 1,520, arr 52). This check was added after review R-12 finding 3;
- the same R_P at cycle 0;
- the same equal-grant cut;
- the **same `u_out` line**: P's outputs, P's **full** cell-input bundles, valid or not, and the converter scale of P's served row, at cycles 0 and 1;
- the same depth, bmc 3.

**Three differences:**
1. **XK-0 assumed in both copies** (`S46_XK0_A`): 2 × 23 lines. A build check counts them.
2. **The top `formal/pe2_s46/m11_top_lw.sv`:** `m11_top.sv` plus L-1a (`a_lw_seg`, `a_lw_cnt`, `a_lw_bk`) for both copies. This puts RF-2 inside the environment of its assumed lemmas (section 4). `a_wrow` was already L-1a's row condition. **L-1b and L-1c are not assumed.**
3. **The observer `formal/pe2_s46/m11o_obs.sv`:** `m11_obs.sv` restricted to the `S44_M11_OUT` line, unchanged.

**Controls** `m11o<P>_out_canary`:
- the top's `S42_CANARY`: P's abort free per copy, so P's inputs differ;
- FOUND only if the failed assertion set is exactly `u_obs.u_out`;
- run **before** the check of its partition.

**Limits** per partition: control 20 s, check 24 s, docs/291's.

**Prerequisites** (docs/299 section 3: "the applicable LC-W, drain and XK-0 prerequisites"):
- the LC-W list (live, E2's grant): `s45_lcw_base` / `_ind_4x4k4`;
- the list and S42_DR under the grant cut: all four R46-D checks;
- XK-0 at 4x4: all four R46-X4 checks;
- the Stage 4.4 set: `e2_lc2`, `s42_dr` at 4x4.

**Not rerun:** the `mem` and `buf` components (docs/299 section 3).

**Not changed:** invalid tokens are not masked. The bundle comparison is the Stage 4.4 line.

**Scope of any result:**
- the equal-grant schedule;
- the B0 union (`b_use[1:0]` is not compared, and `bufB0` is classified as shared);
- 4x4;
- one-step unwinding;
- **no cover is run on RF-2's assumption set.** The Stage 4.4 cover `c_qact` is built but not planned; the control shows only that the relaxed set is satisfiable (review R-12 finding 6).

**A pass of `out` is one component of M-11 part B. It is not partition independence, and isolation is not closure of progress.**

## 8. Dependency graph and execution order

```
ILK-0 4x4 ✔ ─┐
e2_lc2, s42_dr 4x4 ✔ ─┼─ s46_m8t base/ind ── s46_m8l base/ind/cover/canary          (MA-7)
s42_m5h3 4x4 ✔ ───────┘        └──────────── s46_m8a base/ind/canary
s45_lcw base/ind 4x4 ✔ ── s46_lcw covw, covl ; s46_lcw 16 base/ind ── s46_lcw 64 base/ind     (R46-L)
s46_drc base/ind (list + S42_DR, cut g, live) ── s46_drc cover, canary                        (R46-D)
s46_xk0 4x4 (4 checks) ── 16x16 (4) ── 64x64 (4)                                              (R46-X4 / X16 / X64)
{s45_lcw 4x4, R46-D (4), R46-X4 (4), e2_lc2, s42_dr} ── s46_m11_outctl<P> ── s46_m11_out<P>    (R46-O)
s46_i2_canary 4x4 ── s46_i2_ind 16x16 ── s46_i2_ind 64x64                                      (R45-I)
```

**Command order:** MA-7, R46-L, R46-D, R46-X4, R46-X16, R46-X64, R46-O, R45-I.

## 9. Non-author review R-12 of the actual models (before execution)

**What the reviewer had and did:**
- An independent reviewer, who did not write the models, read the actual model sources: E2, the property files, the tops, the runner and the plan.
- The reviewer also read the built artifacts (`build/pe2_s4/formal46/models`, read only) and ran the pure-Python plan test.
- **No solver was run.**

| # | location | class | finding | disposition |
|---|---|---|---|---|
| 1 | `s46_props.vh` XK-0; E2 lines 394-397 | **BLOCKING** | XK-0 not 1-inductive. In SPLIT `xk[H]` is `hk[1]`, so row H's stage register `sk_` is unconstrained. An accepted start that returns to FULL (`mode_flush` keeps `sk_`), or a stall, exposes `xk[H] ≥ KMAX` from an unreachable state. The step would fail at every size, so X16, X64 and R46-O would all be lost | **fixed:** line `[xk_sh]` added (`g_row[H].g_stage.sk_ < KMAX`); counts 23 / 59 / 203; RF-2 assumes 2 × 23. Models rebuilt, audits clean |
| 2 | `build_g46`; section 2 | NON-BLOCKING | "compared at build" with the Stage 4.4 M-8 models was not implemented (an offline check by the reviewer showed equality) | **fixed:** the runner compares the asserted and covered lines and the assumed-line difference. All six M-8 models pass |
| 3 | `build_m11o`; section 7 | NON-BLOCKING | the claimed comparison of P's classification with Stage 4.4 was not implemented | **fixed:** compared with the ledger values; both partitions equal |
| 4 | section 4 | NOTE | four asserted S4_LC lines read `out_valid` (hence `g`); they hold for every `g` | reworded |
| 5 | section 5 | NOTE | the control's "only XK-0 lines" is automatic; it shows the NA-K dependence of `xk_pv` / `xk_pk`, not non-vacuity of every line | reworded |
| 6 | plan R46-O | NOTE | no cover on RF-2's assumption set | stated in section 7's scope |
| 7 | plan R45-I | NOTE | I-2 has no positive 4x4 check and no control at 16x16 / 64x64. The control's earliest failure is the last step of bmc 4 (zero slack) | recorded; carried to docs/303 |
| 8 | `ALLOC46` | NOTE | where limits equal the cap, a timeout recorded 0.1 s over its limit would leave the allocation's last job BUDGET_EXHAUSTED. No such overrun is recorded so far | accepted (the executor's rule, `tools/pe2_exec.py`, is not changed) |

**Confirmed sound by the reviewer:**
- the grant-cut over-approximation and the joint list + S42_DR model;
- ILK-0 as a premise of RF-1;
- the RF-2 environment inclusion, its unmasked `u_out` line and the control's necessary failure;
- the I-2 control's element selection at every size;
- the LC-W counts and cuts;
- the plan's limits, caps, names and prerequisites.
