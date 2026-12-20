# 342. PE-2 Stage 4.14 Route C preregistration: direct reproof of KL-4's premises on the D-K′ intermediate (4x4)

> Status: **PREREGISTRATION** (owner, docs/340 section 5; docs/330 Route C ceiling). Committed before any Route C elaboration, after non-author review R-24 (section 6).
> - **Files:** runner `tools/pe2_s414_c.py`; plan `results/pe2_s4/plan_formal_s414c.json`; test `tests/unit/test_pe2_s414_c.py`.
> - **Harness** `formal/pe2_p1/fc_top_lwk.sv`: the docs/325 inert draft, **byte for byte** (preflight check). It is `formal/pe2_s45/fc_top_lw.sv` with the engine replaced by the intermediate and NA-K's `a_shape0` / `a_shape1` removed (`S412.env_text_ok`, test).
> - **An independent unit:** it needs no A1 result. **It establishes neither KL-1, KL-2, theorem S, theorem T nor M-11, and it does not release KL-4.**

## 1. What KL-4 consumes, and what is proved

**What KL-4 consumes.** Its draft (`docs/fragments/325_p1b_draft`) models RF-2 on two copies of the intermediate:
- defines `S4_ANY`, `S42_DR_A`, `S46_XK0_A`;
- the grant cut `cutpoint w:u0.g w:u1.g`.

It **assumes** in both copies:
- the lifecycle list: the 31 `` `S4_L `` lines of `engp_props.vh`, an assumption when `S4_LC` is not defined;
- `S42_DR`: the 14 `` `S42_DRL `` lines of `s42_props.vh`, an assumption under `S42_DR_A`.

(XK-0 is KL-3's, not part of Route C.)

**What Route C proves:** **the same lines asserted.** `S4_LC` switches `` `S4_L `` to `assert` and `S42_DR` switches `` `S42_DRL `` to `assert` (the text of both macros, test), on one copy of the intermediate, with `g` a free cut point.

**Its environment:** E2's established environment for the same premises (`s46_drc_*`) with **only** NA-K removed:
- `PD_RST_FREE` (`a_reset`: reset in the first cycle, free afterwards; as E2's `drc`);
- L-1a (`a_lw_row`, `a_lw_seg`, `a_lw_cnt`, `a_lw_bk`);
- the symbolic indices `a_ixr` / `a_ixc`;
- live writes;
- the props files of E2's Stage 4.6 instrumentation (`inst46("single")`: `engp_props.vh`, `s42_props.vh`, `m8_props.vh`, `s45_props.vh`, `s46_props.vh`).

**Why proving them here supports assuming them in KL-4:**
- a property established for every reachable state of the intermediate in this environment holds in every state those inputs reach;
- KL-4's RF-2 environment (two copies, L-1a in both, shapes free, `g` cut) lies inside this one in each copy. That is the Stage 4.6 argument (docs/300), with the engine changed in both places and NA-K removed in both places.

**Precisely** (R-24 C-6):
- `PD_RST_FREE` (reset in cycle 0, free afterwards) contains the default `a_reset`, so the lines are proved over a larger reachable set.
- KL-4's model ties `rst_n` to 1 and starts from an arbitrary related state. The premises are usable there only as invariants of the states reachable in this environment. **Restricting the related start to such states is RF-2's own premise, not something Route C shows.**
- Per copy, KL-4's restrictions (`a_split`, `a_pin`, `a_pcf`, `a_pwa`, `a_pwb`, `a_gsched`, L-1a) and the registered `out_ready` lie inside this environment.

**A premise carried to KL-4, named** (R-24 C-7): "correspond exactly" holds at **source-line level**. The models differ:

| | Route C's model | KL-4's model |
|---|---|---|
| flow | vinfra: per-module `prep`, then flatten | proc, flatten, `memory_map`, then `prep` with `rst_n = 1` visible |
| includes | engp, s42, m8, s45, s46 | engp, s42, s46 |

By docs/338 sections 3 and 4, the x-exploiting rewrites may differ between the two flows. Assuming in KL-4 what Route C proves therefore needs **definedness of the cones the 31 + 14 lines read, or identical refinement** (docs/343, class L). This does not affect Route C's own proof.

## 2. Groups and checks

**The groups** mirror E2's `GROUPS46` exactly in defines and property counts (test):

| group | defines (after `PD_RST_FREE`) | asserts / unnamed assumes / covers | mirrors |
|---|---|---|---|
| `c:drc` | `S4_LC`, `S4_ANY`, `S42_DR` | 106 / 0 / 10 | `g46:drc` |
| `c:drcv` | `S4_ANY`, `S42_DR`, `S45_LW` (list assumed) | 28 / 62 / 6 | `g46:drcv` **plus** `g46:lwcw`: E2's two live-write covers `c_lw_wr`, `c_lw_lb` (R-24 C-3) |
| `c:drcv_c` | `S4_ANY`, `S42_DR`, `S42_CANARY` | 30 / 62 / 4 | `g46:drcv_c` |
| `c:lwc` | `S4_LC`, `S4_ANY`, `S45_LW`, `S45_CANARY` | 79 / 0 / 8 | **`g45:lw_canary` exactly** (its control `[p_canary45]`, `s45_props.vh:32`, false with live writes; E2 found it at step 3), here with the grant cut (R-24 C-2, C-3) |

**Grant cut:** E2's `lwcw` and `lw_canary` had no cut. Here every model cuts `g` as KL-4 does. A free grant only adds behaviours, so a reached cover stays reachable and a found control stays findable.

**Named assumptions** (exactly, every model): `a_reset`, `a_lw_row`, `a_lw_seg`, `a_lw_cnt`, `a_lw_bk`, `dut.a_ixr`, `dut.a_ixc`. That is E2's nine without `a_shape0` / `a_shape1`.

**Cut point made:** exactly `g`. **Read-back:** the intermediate only, in the D-K′ domain (`S49.provenance`).

**The checks** (allocation `S414-C`):

| order | check | model | mode, depth | limit (s) | needs | E2's (used / limit) |
|---|---|---|---|---|---|---|
| 1 | `s414c_drc_base_4x4k4` | `c:drc` | bmc 10 | 50 | — | `s46_drc_base_4x4k4` 25.8 / 28 |
| 2 | `s414c_drc_ind_4x4k4` | `c:drc` | induction 2 | 35 | 1 | `s46_drc_ind_4x4k4` 2.5 / 20 |
| 3 | `s414c_drc_cover_4x4k4` | `c:drcv` | cover 16 (6 covers) | 25 | 1, 2 | `s46_drc_cover_4x4k4` 2.3 / 15; `s46_lcw_covw_4x4k4` 1.9 / 20 (steps 6, 7) |
| 4 | `s414c_drc_canary_4x4k4` | `c:drcv_c` | bmc 16, NEGATIVE | 15 | 1, 2 | `s46_drc_canary_4x4k4` 0.7 / 15 |
| 5 | `s414c_lw_canary_4x4k4` | `c:lwc` | bmc 10, NEGATIVE | 15 | 1, 2 (R-24 C-5) | `s45_lcw_canary_4x4k4` 0.4 / 25, found at step 3 |

**Totals:** 140 of 140 s; **4 of 4 elaborations.** The limits are higher than E2's because NA-K is removed (more behaviours). There is no margin.

**The obligations preserved:**
- E2's established base, step, cover and negative controls for these premises.
- **The S4_LC covers in the live-write environment are an obligation still OPEN** (R-24 C-4):
  - on E2 they were established in the tied environment (`e2_lc2_cover_4x4k4`, `lc_cover_4x4k4__r2`);
  - in the live-write environment they timed out (`s45_lcw_cover_4x4k4`, `s46_lcw_covl_4x4k4`, both at step 10);
  - they are not attempted here and remain open, and KL-4 inherits that, as E2's RF-2 did;
  - the drc model elaborates them but no cover check is run on it.

## 3. Classification

| outcome | class |
|---|---|
| base and step PASS | the list and `S42_DR` established on the intermediate at 4x4 in this environment |
| cover: every one of the 4 covers reached | PASS; any unreached is VACUOUS (stop) |
| a canary: FAIL with **only** its own line (`s42_props.vh:67` or `engp_props.vh:111`) | EXPECTED_NEGATIVE; otherwise INFRA or NEGATIVE_CONTROL_FAILED (stop) |
| a build finding (counts, named assumptions, cut, read-back) | INFRA (stop) |
| base or step DUT_FAILURE or TIMEOUT | final; dependents NOT_RUN. **The unit stops and reports;** no fallback |

## 4. Independence

- **No A1 result and no audited structural transfer (docs/343) is a premise.**
- The proofs are on the control-abstraction model of the intermediate, as E2's were. Carrying them to the concrete engine is not claimed.

## 5. Not done

- No KL-3 or KL-4 run.
- No Route B.
- No 16x16 or 64x64.

## 6. Non-author review R-24

The reviewer read docs/340, this record, the runner, the test, the harness, E2's runners, the retained E2 build records and the solver logs. It ran only `plan`, the unit test and read-only host scripts.

| # | finding | disposition |
|---|---|---|
| C-1 | **BLOCKING:** the build-time control-line check matched `formal/…` paths, but `vinfra` strips them (`s42_props.vh:67$assert$…`), so both controls would have been INFRA | **fixed:** basename match; a test against E2's retained `built.json` names |
| C-2 | **BLOCKING:** the `S4_CANARY` control fails only at step 10 on E2, unreachable at bmc 10 | **fixed** by C-3 (the canary replaced) |
| C-3 | **BLOCKING:** `lwc` was not E2's `lw_canary`, and E2's live-write covers and negative control were not preserved (no `S45_LW`) | **fixed:** `drcv` gets `S45_LW` (6 covers = E2's drcv ∪ lwcw); `lwc` = E2's `lw_canary` (`S45_CANARY`, `s45_props.vh:32`) |
| C-4 | "not an obligation" overstated the cover position | **fixed:** an open obligation (section 2) |
| C-5 | the list canary had no `needs` | **fixed:** needs base and step |
| C-6 | the environment / reset argument incomplete | **fixed** (section 1) |
| C-7 | "exact" correspondence is at source level; the flows differ | **recorded** as a named premise carried to KL-4 (section 1; docs/343 class L) |

**Confirmed correct by the reviewer:**
- the harness, byte for byte;
- the proved lines equal the consumed ones;
- the drc / drcv / drcv_c counts equal E2's retained counts;
- each canary is active only at its own line;
- `negative_ok`'s format matches the solver log;
- the 7 named assumptions;
- the plan, 5 checks / 140 s / 4 models.

**Follow-up (the same reviewer, after the fixes):** every blocking finding is resolved (C-1, C-2, C-3, A-1, A-2), and no new blocking defect was found. Checked against E2's retained build records: `lwc` 79 / 7 / 8, `drcv` 28 / 62 / 6, the controls' elaborated names, and that `S45_LW` / `S45_CANARY` activate nothing else under these defines.

**Residuals (non-blocking):**
- there is no margin in the 140 s;
- `c_lw_lb` has not been reached on the intermediate before, so a VACUOUS stop on the cover is possible but not expected.
