# 325. PE-2 Stage 4.10: P1a-R results, P1b not released, and a proposal

> Status: **RESULTS of an executed, preregistered batch** (owner, docs/322 S49-2; preregistration docs/323 at `b5fb5fd`, review R-18 before any run); ledger `0e69774`.
> - E2 `b1e0f11` and the D-K′ intermediate unchanged.
> - **P1b was NOT released** (docs/323 section 3): nothing of KL-3 or KL-4 was elaborated or run.
> - The proposal in section 4 is not authorized.

## 1. P1a-R results (allocation P1A; ledger lines 1,487 to 1,505)

| check | class | cost (s) | detail |
|---|---|---|---|
| `s410_kl2c_4x4k4` (control) | **EXPECTED_NEGATIVE** | 1.0 | failed `u_obs.u_out` only. The stored model (sha `b30d55b7…`) was loaded, not rebuilt. **Cause attributed from the trace:** an illegal start is accepted by u0 and not by u1 at partition 0 in step 0 (and again in step 1). The step-0 hit is before the last step, as required |
| `s410_kl0_4x4k4` | **PASS** | 0.1 | model `91917a2c…`, built in 1.9 s |
| `s410_kl0_16x16k128` | **PASS** | 0.1 | model `2b0af669…`, built in 12.3 s |
| `s410_kl0_64x64k128` | **PASS** | 0.1 | model `e1255a4d…`, built in 151.9 s |
| `s410_kl1_4x4k4` | **TIMEOUT** | 20.0 | step 1 checked (passed) in about 2 s; **killed in step 2** at the 20 s limit |
| `s410_kl1_16x16k128`, `s410_kl1_64x64k128` | NOT_RUN | 0 | prerequisite `s410_kl1_4x4k4` TIMEOUT |
| `s410_kl2_4x4k4` | **TIMEOUT** | 20.0 | as KL-1: **killed in step 2** at 20 s |
| `s410_kl2_16x16k128`, `s410_kl2_64x64k128` | NOT_RUN | 0 | prerequisite `s410_kl2_4x4k4` TIMEOUT |

**Accounting:**
- **Solver time:** 41.3 s of P1a-R's 574.1 s. P1A used 42.2 of 575 s in all; **532.8 s are not used and lapse** (no transfer, no retry).
- **Model elaborations:** 5 of the remaining 9 (`kl0` at three sizes, `kl1:4x4k4`, `kl2:4x4k4`, 919 paired register bits each two-copy model). 4 are unused (the 16x16 and 64x64 KL-1 / KL-2 models were never built).
- **The control:** no elaboration; the elaboration ledger has 9 begin / 9 end records in total.
- **Cumulative solver time:** 4,926.4 of 10,393 s.
- **Preserved:** the historical `s49_kl2c_4x4k4` INFRA_FAILURE (ledger line 1,476) is unchanged.

## 2. What is established, and what is not

| obligation | status | scope |
|---|---|---|
| **KL-2 control** | **established as a discriminating control** | E2 accepting an illegal-shape start is visible as an output difference in the cycle of acceptance (u0 accepts, u1 does not, at step 0); it fails on `u_out` and no other assertion |
| **KL-0** | **ESTABLISHED at 4x4, 16x16, 64x64** | `shp_ok[p]` equals the NA-K predicate on the whole presented fields: partition 0 in both modes, partition 1 with `mode_req = 1`; PART = 1, even R; on `formal/pe2_p1/fc_top_pk.sv` (`PD_RST_FREE`, `P1_NOSHAPE`). A combinational equality: it holds at the first step in which it is asserted |
| **KL-1** (legal-shape cycle identity with E2) | **NOT ESTABLISHED** (TIMEOUT at 4x4) | step 1 (outputs in cycle 0, from an equal state) finished within about 2 s without a failure, but that is a partial log, **not evidence** |
| **KL-2** (refusal and frame) | **NOT ESTABLISHED** (TIMEOUT at 4x4) | as KL-1 |
| **D-K′** | **not established** beyond KL-0 | the intermediate's legal-shape identity and its refusal are open |
| **P1b (KL-3, KL-4)** | **NOT RELEASED** (docs/323 section 3: two P1a-R checks are TIMEOUT) | nothing elaborated or run |

## 3. Diagnosis of the two timeouts (from the logs and the harness; no further run)

- **Where they stopped:** both reached step 2 (the `u_state` and `u_out` assertions of cycle 1) after about 2 s, and were killed there at 20 s.
- **What step 2 has to show:** the **next-state** relation of two full engine copies (919 register bits paired), over one transition from an arbitrary equal state with every input free. It is a whole-state miter of the two copies' next-state logic.
- **KL-1 versus E2's own record:** KL-1's copies are structurally almost identical (E2 and E2 + `shp_ok`), but the solver is not told that.
  - The Stage 4 whole-engine relational checks of the same kind were decomposed (M-11's ctl / mem / buf / arr, docs/287) or reformulated before they ended.
  - **The 20 s limit of docs/318 had no measurement behind it.** The comparable two-copy one-step checks were the M-11 ones: in R48-O the components reached step 2 at about 7 s and timed out there, and Stage 4.6's full `u_out` reached step 2 at 24 s (docs/320 section 4). Those were already hard on E2, with lemmas assumed.
- **KL-2:** the same miter with the start masked.
- **Classification:** TIMEOUT is final (policy 2). It indicates no defect of the intermediate and no defect of the harness: the control's model, the same harness, reached a verdict in 1.0 s, but by failure in step 1, not by proving step 2.

## 4. Proposal (not authorized): P1a-D, a decomposed KL-1 / KL-2, and then P1b

**P1a-D:**
- **The checks:** KL-1 and KL-2 decomposed into the `u_out` assertion and the `u_state` assertion restricted to each register class of the Stage 4.4 M-11 classification (ctl, mem, buf, arr, per partition and shared). Each component is its own obligation in the same one-step frame, like R48-O.
- **The model:** the observer is unchanged, apart from restricting its vectors by a construction parameter, and the harness, NA-K text, controls and acceptance are unchanged.
- **Limits:** set from this round's measurement (step 1 at about 2 s for 919 bits) and R48-O's, not unmeasured.
- **Sizes:** 4x4 first.
- **16x16 and 64x64:** only if 4x4 establishes every component.
- **An alternative for KL-1 only:** yosys's structural equivalence passes (`equiv_make`, `equiv_simple`, `equiv_induct`) between E2 and the intermediate, with the NA-K predicate as a constraint. This stays within yosys and z3 (no second solver), but it is a new evidence form and needs its own control.

**P1b:** as drafted in `docs/fragments/325_p1b_draft/` (inert text). That draft holds:
- KL-3: XK-0 and the row-index bounds, with the reconciled arithmetic of 430 + 820 = 1,250 s within the 1,365 s limit, 115 s unallocated and unusable, and 13 + 28 = 41 elaborations;
- KL-4, with its scope condition: the lifecycle list and `S42_DR` are assumed on the intermediate, not established there.

It was prepared while P1a-R ran. It was **not reviewed, not preregistered and never elaborated**, and it would need its own review (R-19) before any use.
