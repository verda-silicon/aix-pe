# 320. PE-2 Stage 4.9: diagnosis of RF-1b's `m8t_pnew` counterexample, record corrections, and the P1b proposal

> Status: **diagnosis of an executed diagnostic; record corrections; PROPOSAL** (owner, docs/317 sections 1 and 4). E2 `b1e0f11` unchanged. Nothing proposed here is authorized or was run.

## 1. RF-1b: the `m8t_pnew` counterexample (S48-2)

**Trace:** `s48_m8t_ind_4x4k4__trace` (MA-7, 0.5 s, EXPECTED_NEGATIVE), `results/pe2_s4/traces/s48_m8t_ind_4x4k4__trace.vcd` (kept in the working tree; git-ignored like every trace). The model is `g48:m8t:4x4k4`, sha `78e46c88…`, used from its memo (byte-identical to the failed check; no new elaboration). It failed on the **same** line, `formal/pe2_s44/m8_props.vh:86` (`m8t_pnew`: `!(ps != PS_IDLE && pslv[p] && sv[sO]) || psl[p] == ~dsl[p]`, a live product's slot is never the older of two valid slots). It is a diagnostic, never evidence; `s48_m8t_ind_4x4k4` stays DUT_FAILURE.

### D-a, the failing state (partition 0; induction steps 0, 1, 2 at VCD times 0, 10, 20)

| signal | step 0 | step 1 | step 2 |
|---|---|---|---|
| partition 0 product state (`prod_state[1:0]`) | **IDLE** | **LIVE** | IDLE |
| `pslv[0]`, `psl[0]` | **1**, 1 | 1, 1 | 0 |
| `sv` (slots 0, 1 of partition 0) | 0011 | 0011 | 0101 |
| `dsl[0]` (draining slot) | 1 | 1 | 0 |
| `start[0]`, `ready[0]`, `acc[0]`, `pos0`, `uref[0]` | 1, 1, **1**, **FIRST**, 1 | — | — |

- **Step 0:** partition 0's product is IDLE, yet `pslv[0] = 1` with `psl[0] = 1`: a product slot is marked valid for an idle product. A FIRST is presented to the ready partition and accepted (`acc[0] = 1`).
- **Step 0 → 1:** E2 sets the product LIVE at the FIRST's acceptance (line 270). `pslv[0]` stays 1, so the "product slot" is slot 1, which is the draining (older) slot (`dsl[0] = 1`) while slot 0 is valid.
- **Step 1:** `ps = LIVE`, `pslv[0] = 1`, `sv[sO] = 1`, `psl[0] = 1 ≠ ~dsl[0] = 0`: **`m8t_pnew` fails.**

### D-b, reachability: an induction counterexample, excluded by an established lemma

- **The step-0 state is excluded by an ESTABLISHED lemma:** `[m5_idle_noslot]` (`formal/pe2_s42/s42_props.vh:102`: `ps != PS_IDLE || !pslv[p]`, amendment 11) is a line of the head-lemma group `S42_M5H`, **established at 4x4** by `s42_m5h3_base_4x4k4` and `s42_m5h3_ind_4x4k4` (PASS; defines `S4_ANY`, `PD_RST_FREE`, `S42_M5H`; the same tied top `fc_top_p.sv` and NA-K as the M8-T model). The step-0 state has `ps = IDLE` and `pslv = 1`, which violates it. The M8-T model does not assume `S42_M5H_A`, so the induction step may start there. `[m5_first]` (line 104) would also exclude the step-1 state (a staged FIRST with `pslv = 1`).
- **Consistent with E2's text:** `pslv` is set only at the launch of a FIRST (line 333), when the product is LIVE; every transition of the product state to IDLE clears `pslv` in the same cycle or happens with `pslv = 0` (lines 299-301, 309-311, 318-319).
- **Classification: not a reachable state** (excluded by an established reachability lemma on the same environment). The failure is an induction gap of M8-T as stated, like DT-1 (`m8t_own`, excluded by ILK-0).

### D-c to D-e

- **D-c, harness:** none involved (single engine, tied top, no cut).
- **D-d, ownership:** the line's antecedent becomes true through E2's acceptance of a FIRST (pst ← LIVE); the stale `pslv` is the free state's.
- **D-e, observability:** in the unreachable state a product would treat an older draining slot as its own; not reachable on legal inputs (the head lemma), so no defect is indicated.

**Disposition (docs/317 S48-2):** no reformulation and no rerun. **The remaining M-8 progress obligation is carried to E3**, where M8-T is re-run (class R, docs/309) and should assume the established head lemma (`S42_M5H_A`) besides ILK-0 and the shape lines; that is a plan item for E3, not a claim.

## 2. Record corrections (docs/317 section 4)

The **docs/316 execution ledger controls.** The following present-status statements written before the Stage 4.8 runs were corrected in place, each marked "Corrected in Stage 4.9 (docs/320)": docs/315 section 3 (XOM-24, XOM-54, XOM-23) and docs/314 section 4 (M-8, M-11, XK-0, I-2). **Historical execution records (ledger, docs/316, record tests) are not rewritten.**

| item | correct status |
|---|---|
| M8-L, M8-A (Stage 4.8) | **NOT_RUN** (prerequisite `s48_m8t_ind_4x4k4` DUT_FAILURE) |
| XK-0 at 64x64 (Stage 4.8) | **NOT_RUN** (cover prerequisite: `c_xk_row`, `c_xk_col` TIMEOUT at 16x16) |
| I-2 steps (Stage 4.8) | NOT_RUN (I-2C2 TIMEOUT) |
| RF-2 decomposition (Stage 4.8) | `en0` PASS, 4 controls found, 23 components TIMEOUT; E2 RF-2 execution stopped (S48-3) |

## 3. P1a results

| item | result |
|---|---|
| lint / parameter-check elaborations | **3 of 3 used, all OK**: `lint:4x4k4` (8.7 s wall), `lint:16x16k128` (51.7 s), `lint:64x64k128` (694.6 s): the intermediate elaborated in all four P1a configurations, every parameter read back against the candidate (PART = 1, even R), registers paired in the three two-copy configurations, no memory left after `memory_map` |
| formal-model elaborations | **1 of 10 used:** `kl2c:4x4k4` (sha `b30d55b7…`, 919 paired register bits, no finding) |
| `s49_kl2c_4x4k4` (the KL-2 control, bmc 3) | **failed on `u_obs.u_out` at solver step 1 (cycle 0)**, not on `u_state`. The preregistered acceptance (after review R-17 finding 4) required `u_state` among the failures, so the runner classified it **ERROR → INFRA_FAILURE**, and policy 2 **stopped the batch** (0.9 s) |
| `s49_kl0_*`, `s49_kl1_*`, `s49_kl2_*` (9 checks) | **NOT_RUN** (batch stopped) |
| solver time | 0.9 of 575 s; nothing retried; the batch is not resumed |

**Diagnosis of the control result (from E2's text and the log; no further run):**
- With E2 in both copies, `u0` sees the illegal start and `u1` does not. E2 **accepts** it (`acc[p] = 1` in `u0` only).
- Two outputs read `acc` **combinationally in the same cycle**: `cf_ok` / `cf_refused` through `c_blocked` (`acc[cp] && uref[cp]`, E2 line 546) and through `mode_flush` (`acc[0] || acc[1]`, line 211). So the outputs of the two copies differ already in cycle 0 and `u_out` fails at step 1, before `u_state` (cycle 1, step 2) is checked.
- **The control did discriminate:** an illegal start that E2 accepts is visible as an output difference in the cycle of acceptance. The defect is in the **preregistered criterion**, not in the harness: R-17 finding 4 assumed that only `u_ref` could fail first; it did not consider these combinational outputs. The criterion should have accepted `u_out` or `u_state`.
- **Consequence:** P1a established nothing. KL-0, KL-1, KL-2 remain **not established**. The models built so far: 1; 9 model elaborations and 574.1 s of P1A remain unused and are **not reused without a decision** (no automatic retry, docs/317 section 2).

## 4. The P1b proposal, and P1a-R

**Lessons applied:**
- **From P1a:** a control's acceptance must be stated over every observable consequence of the defect it injects, derived from the engine's text (here: `u_out` in cycle 0 or `u_state` in cycle 1). Stating it after a review finding without that derivation stopped the batch.
- **From R48-O:** a two-copy 4x4 model of the M-11 kind needed about 5 s to load and timed out in step 2 at 7 s; Stage 4.6's full `u_out` reached step 2 at 24 s. Per-component limits for KL-4 must cover model load plus the checked step.
- **From R48-X:** at 16x16 the row and column XK-0 covers did not reach step 6 within 20 s; at 4x4 they are reached at steps 6 and 6.

**P1a-R (needed before P1b; a decision, not requested as a retry):** re-run P1a with the control acceptance corrected to "fails on `u_out` or `u_state`, and on nothing else" (`u_ref` not elaborated in the control), the nine KL checks unchanged; it needs a new control name and its own decision, since the batch rule forbids resuming. It fits in P1A's remaining 574.1 s and 9 model elaborations (the control model can be reused: identical model, so no new elaboration).

**P1b (KL-3, KL-4), proposed after P1a-R:**

| obligation | models | per-check limits | elaborations |
|---|---|---|---|
| KL-3: XK-0 and the partition row-index bounds on the intermediate without NA-K's shape bounds (m, k, n free), live writes L-1a | base / step model per size (3); single-cover models `c_xk_pk`, `c_xk_row`, `c_xk_col` per size (9); control (E2 in the same environment must fail on an XK-0 line) at 4x4 (1) | 4x4: base 10, step 10, covers 5 / 10 / 10, control 10; 16x16: base 15, step 20, covers 10 / **45** / **45**; 64x64: base 30, step 60, covers 30 / 60 / 60 | 13 |
| KL-4: the RF-2 isolation relation without NA-K, decomposed (docs/306 section 2) | 24 components + 4 controls at 4x4 | controls 25 s; components **30 s** each (load ≈ 5 s, step 2 reached at 7 s in R48-O, full bundle at 24 s in Stage 4.6) | 28 |
| **total** | | **KL-3 ≈ 545 s; KL-4 ≈ 820 s; about 1,365 s** | **41** |

- Every 64x64 KL-3 check needs every 16x16 KL-3 cover (the cover prerequisite kept, S48-4); the two remaining Stage 4.8 16x16 covers are carried here (S48-4).
- The E2 RF-2 timeouts are **not** repeated (S48-3); KL-4 runs on the intermediate.
