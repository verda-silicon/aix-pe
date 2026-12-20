# 312. PE-2 Stage 4.8 preregistration: RF-1b with M8-L and M8-A, the RF-2 decomposition, the XK-0 covers and 64x64 checks, I-2C2

> Status: **PREREGISTRATION**, committed before any Stage 4.8 solver run (owner, docs/311 sections 1, 5). E2 `b1e0f11` unchanged.
> - Runner `tools/pe2_s48_formal.py` (own loop, patches nothing); plan `results/pe2_s4/plan_formal_s48.json` (51 checks); test `tests/unit/test_pe2_s48_plan.py`; harness `formal/pe2_s48/s48_props.vh`. The RF-2 component models reuse `formal/pe2_s46/m11_top_lw.sv` and `m11o_obs.sv` unchanged.
> - Ledger before Stage 4.8: 1,352 lines; 4,600.7 of 10,393 s used.
> - **P1 (D-K′) is not part of this preregistration:** it is stopped before execution (docs/314 section 1.5).
> - **Elaborations:** the formal model builds below belong to the released solver checks, as in every earlier stage; no other elaboration (lint, synthesis, provenance) is done.

## 1. Allocations (745 s, four separate allocations, no transfer)

| allocation | ceiling (s) | source | balance before → after at most |
|---|---|---|---|
| **MA-7** | 200 | its own balance (earmarked for RF-1 / M8-L / M8-A / VR-1) | 583.3 → 383.3 (VR-1 held) |
| **R48-O** | 240 | unreleased reserve (earmarked by docs/306 section 2) | reserve 1,765.2 → 1,285.2 with R48-X |
| **R48-X** | 240 | unreleased reserve (earmarked by docs/306 section 3) | as above |
| **R45-I** | 65 | its own balance (earmarked for I-2) | 218.4 → 153.4 |

## 2. MA-7: RF-1b, then M8-L and M8-A (docs/306 section 1)

- **RF-1b:** M8-T unchanged with the two shape lines asserted **jointly** (`S48_SHP`: `[shp_pn]` `!pv[p] || pn[p] != 0`, the `[m8l_pn]` statement; `[shp_pk]` `!pv[p] || pk[p] != 0`). The model is the Stage 4.6 RF-1 model plus exactly these four assertions (checked at build against the Stage 4.4 model: the M-8 lines, plus ILK-0 assumed, plus the shape lines).
- **M8-L and M8-A:** the Stage 4.6 groups with the shape lines **assumed** (`S48_SHP_A`), as established by RF-1b; each needs RF-1b's base and step. M8-L and M8-A are independent of each other (a failure of one does not stop the other).

| name | mode, depth | limit (s) | needs (besides e2_lc2, s42_dr, ILK-0 at 4x4) |
|---|---|---|---|
| `s48_m8t_base_4x4k4` | bmc 8 | 25 | — |
| `s48_m8t_ind_4x4k4` | induction 2 | 20 | base |
| `s48_m8t_cover_4x4k4` | cover 16 | 15 | — |
| `s48_m8t_canary_4x4k4` | bmc 16 | 12 | — (NEGATIVE, `[p_canary44]`) |
| `s48_m8l_base` / `_ind` / `_cover` / `_canary_4x4k4` | bmc 8 / ind 2 / cover 16 / bmc 16 | 30 / 30 / 20 / 14 | RF-1b base, step and control, m5h3 |
| `s48_m8a_base` / `_ind` / `_canary_4x4k4` | bmc 6 / ind 2 / bmc 16 | 12 / 12 / 10 | RF-1b base, step and control |

Under `S48_SHP_A`, M8-L's own `[m8l_pn]` (`m8_props.vh:147`) is implied by the assumption; it is recorded as established by RF-1b, not by M8-L.

The docs/291 limits (72 / 94 / 34 s). If RF-1b's step fails, the trace is **not** run (none authorized); the failure is preserved and reported.

## 3. R48-O: the RF-2 componentwise decomposition (docs/306 section 2)

- **Models `m11d<P>_<component>:4x4k4`:** the Stage 4.6 RF-2 model, built step for step as `build_m11o` (two copies on the L-1a top, the grant cut, R_P, the equal grant schedule, the lifecycle list, `S42_DR` and XK-0 assumed in both copies), with the observer `m11o_obs.sv` **unchanged** (assertion `u_obs.u_out`) and its comparison vectors `oa/ob`, `ia/ib`, `ea/eb` **restricted to one component**.
- **Components** (12 per partition at 4x4): `oif` (all of `oa`); `e0` … `e3` (the 11 scale bits of column j); `a0`, `a1` (the `a_h`, `v_h`, `f_h` input of each of P's rows); `b0` … `b3` (P's B entry input of column j); `en` (`en[P]`).
- **Completeness:** every build checks that the twelve components' bit lists partition `oa`, `ia` and `ea` of the Stage 4.6 `u_out` exactly (each bit once); the plan test checks the partition function on a synthetic bundle, including detection of a missing bit. **Nothing is masked:** invalid tokens' bundles are compared, as in Stage 4.6.
- **Soundness:** every component is checked in the same model construction with the same assumptions; none is assumed in another's proof; the conjunction of the twelve bounded results is the bounded `u_out` result of Stage 4.6.
- **Controls** (per partition, first): `S42_CANARY` (P's abort free per copy) on `oif` and on `a0`; each must fail on `u_out`. **The a0 control's earliest possible difference is in the last step of bmc 3** (abort enters the row input only through `launch_ok` at cycle 1, visible at step 2 under E-7): zero depth margin, recorded; the depth is not raised because that would change the obligation (cycle 2 would be compared).
- **Each component is its own obligation:** it needs the RF-2 prerequisites (LC-W 4x4, `s46_drc` group, XK-0 4x4) and **one** control of its partition: `oif`, `e0` … `e3`, `en` the oif control; `a0`, `a1`, `b0` … `b3` (the cell-input datapath) the a0 control (review R-15 finding 1). Not the other components.
- **Pinned models:** the component models are rebuilt at preflight (no cache); each check records the reviewed model's sha, and the preflight refuses a rebuild that differs (rebuilds are deterministic: checked on `m11d0_en`).

| checks | mode, depth | limit (s) |
|---|---|---|
| `s48_m11d_ctloif<P>_4x4k4` | bmc 3 | 16 (Stage 4.6's `s46_m11_outctl1` took 12.9 s; R-15 finding 2) |
| `s48_m11d_ctla0<P>_4x4k4` | bmc 3 | 20 |
| `s48_m11d_<component><P>_4x4k4` (24) | bmc 3 | 7 each |

## 4. R48-X: XK-0 separate covers, then 64x64 (docs/306 section 3)

- **Single-cover models** `xkc0`, `xkc1`, `xkc2`: XK-0 **assumed** (established at the size by its base and step) and **one** cover, the statement of `s46_props.vh` line 49, 50 or 51 unchanged (checked by the plan test and at build).
- The 64x64 base, step and control are the Stage 4.6 `xk0` / `xk0_c` groups (route T-b and the grant cut), **elaborated anew** through this stage's engine copy (which also includes the M-8 and Stage 4.8 property files, unused by these groups): sha `45990d13…`, not the Stage 4.6 build `d3e6c308…`. The 64x64 cover models need the 64x64 base and step (XK-0 assumed there).
- **The cover prerequisite is kept:** every 64x64 check needs all three 16x16 covers and the 16x16 base, step and control (Stage 4.6).

| name | mode, depth | limit (s) |
|---|---|---|
| `s48_xkc0_cover_16x16k128` / `xkc1` / `xkc2` | cover 6 / 10 / 10 | 10 / 20 / 20 |
| `s48_xk0_base_64x64k128` | bmc 4 | 30 |
| `s48_xk0_ind_64x64k128` | induction 2 | 50 |
| `s48_xkc0_cover_64x64k128` / `xkc1` / `xkc2` | cover 6 / 10 / 10 | 30 each |
| `s48_xk0_canary_64x64k128` | bmc 6 | 20 (NEGATIVE, XK-0 lines) |

With `-t N` a cover checks steps 0 .. N − 1, so the depths leave 2 steps (`xkc0`) and 3 steps (`xkc1`, `xkc2`) beyond the 4x4 reach steps (3, 6, 6). At 16x16 step 6 already took more than 9 s in Stage 4.6.

## 5. R45-I: I-2C2 and the two steps (docs/306 section 4)

| name | model | mode, depth | limit (s) | needs |
|---|---|---|---|---|
| `s48_i2_canary_4x4k4` | `g46:i2_c:4x4k4` (the Stage 4.6 control model, unchanged) | **induction 3** | 20 | — (NEGATIVE, `[p_canary46]`) |
| `s48_i2_ind_16x16k128` | `g46:i2:16x16k128` | induction 2 | 15 | the control |
| `s48_i2_ind_64x64k128` | `g46:i2:64x64k128` | induction 2 | 30 | the control, the 16x16 step |

**Margin:** `-i -t 3` uses steps 0 .. 3 and checks step 3; the counterexample needs a targeted write in step 1 and the comparison read at step 3 (E-7), so **one spare step** (the Stage 4.5 and 4.6 bmc 4 controls had none). **Scope of an induction control:** it discriminates the proof mode of the plain I-2 checks (a wrong comparison is caught by the step); it does not show that a targeted write is reachable from reset, as a bmc control would. The plain I-2 lines have never been run at any size; they are one-step frame properties.

`s48_i2_ind_64x64k128` needs the 16x16 step: a size-escalation dependency (the Stage 4.6 convention), declared as such under docs/311 section 5.

## 6. Stop rules

- Policy 2: a DUT_FAILURE or TIMEOUT is final; its dependents are NOT_RUN; independent obligations continue. Nothing is retried; no trace is run.
- A control that does not fail, or fails on another line, is a failed control: its dependents are NOT_RUN.

## 7. Non-author review R-15 (of the built models, before execution)

A reviewer who did not write the files read the harness, runner, plan, test and the built models (14 `g48`, 28 `m11d`, the I-2 models). No solver was run.

| # | finding | class | disposition |
|---|---|---|---|
| 1 | every component was gated on both controls; the a0 control has zero depth margin and reads the buffer datapath, so its timeout would stop all twelve components, including those that never read that path | **BLOCKING** | **fixed:** oif / e / en gated by the oif control only, a / b by the a0 control only; controls 16 and 20 s, components 7 s; the zero margin recorded |
| 2 | the oif control limit (12 s) was below the Stage 4.6 equivalent's cost (12.9 s) | NB | 16 s |
| 3 | the decomposition is correct (empty vectors tie to `1'0`, the `va` mask applies uniformly, nothing dropped); the test's missing-bit case only tripped the scale check | NB | a missing-row-net case added |
| 4 | RF-1b sound (the shape lines are 1-inductive; the audit verified against the built models); `[m8l_pn]` tautological under the assumption; M8-L / M8-A should need RF-1b's control | note | recorded; control added to their needs |
| 5 | XK-0 single-cover models legitimate; margins overstated (2 and 3 steps); 64x64 models are new elaborations | note | corrected and stated |
| 6 | I-2C2 model identical; plain lines cannot fail in the step; margin is one step, not two; an induction control cannot show reachability | note | corrected; scope stated |
| 7 | the 64x64 I-2 step is chained on the 16x16 step | note | declared |
| 8 | the preflight would refuse on the uncommitted D-K′ candidate change; the component models are rebuilt at every run and not pinned | note | the candidate change is committed with the preregistration; the reviewed shas are pinned in the plan |

No blocking finding remains open.
