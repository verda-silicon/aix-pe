# 279. PE-2 Stage 4.2: runner validation, errata applicability, the MA-3 / SA-1 adjustment and the K-accounting reproof on E2

Under docs/278. Branch `pe2/stage4.2` from `8808da4`. E2 = `b1e0f11` (sha-256 `aced694c…`), unchanged.

## 1. Runner validation (docs/278 section 14), before any Stage 4.2 execution

New tests over the RECORDED Stage 4.1 campaign at the fixed revision `8808da4` (`tests/unit/test_pe2_s42_runner_validation.py`): pure Python, nothing built or run. They sit alongside the 8 runner tests of `tests/unit/test_pe2_s4_formal_runner.py`, which use synthetic and recorded logs.

| item | how established | result |
|---|---|---|
| candidate hash | every Stage 4.1 manifest's ENG-P hash | 123 attempts on E2 `aced694c…`; 1 on E1 (`pm2_ind_4x4k4__trace`, the M-2 diagnostic run before AM-31) |
| property hash | the manifest's property-file hash against the file at the manifest's recorded revision; repository not dirty | all 124 agree; none dirty |
| solver-log association | each kept log's own status line against its check's class (byte-identical logs of different checks are legitimate: a short log holds only timestamps and steps) | all agree except exactly the two E-4 entries |
| base / step classification | synthetic logs, depth >= 2 enforced at plan time (runner tests) | pass |
| negative-control defines | every control model's hash against the plain model of its group and size | all differ except exactly the two E-5 relation controls; preflight now refuses an identical control (amendment 5) |
| cover classification | by cover cell and label, on recorded and synthetic logs (runner tests; erratum E-3) | pass |
| timeout classification | a TIMEOUT's cost equals its limit (killed); partial log and last step kept (runner test with a shell standing in for the solver) | pass |
| batch ordering | `dep_order` (runner test) | pass |
| preflight refusal | after every refused preflight, no job of that batch is attempted before the next accepted preflight | pass, including both E-6 refusals (ledger entries 607 and 643) |
| solver-time accounting | every attempt has exactly one result; cost <= limit; Stage 4.1 totals 2,413.2 s and the class counts of docs/277 | pass |

**No runner defect was found that affects a recorded result beyond E-3 to E-6**, whose affected entries are exactly those listed in docs/276.

## 2. Errata applicability

| erratum | affected evidence | status |
|---|---|---|
| E-4 | `s41_relm_base_4x4k4` and `e2_pm2m_ind_4x4k4`: class TIMEOUT stands. Their `solver_log` fields name the logs of `s41_rel_base_4x4k4` (PASSED) and `e2_pm2_ind_4x4k4__trace` (FAILED) | the log fields are not evidence; nothing depends on them (both checks were superseded by `__r2` names) |
| E-5 | `s41_relm_canary_4x4k4` (TIMEOUT) and `__r2` (TIMEOUT) ran on the PLAIN relation model `c489a86f…` | **not evidence of anything** |
| E-5, corrected control | `s41_relm_canary_4x4k4__r3` (control model `ac76e395…`, EXPECTED_NEGATIVE on `u_obs.e_data`) | **applies exactly to the accepted relation proof** `s41_relm_base_4x4k4__r2` + `s41_relm_ind_4x4k4__r2`. Those ran on the plain model `c489a86f…`; the rebuilt plain model after the define correction is the same `c489a86f…` (docs/276 section 9), so the control differs from the proof's model only by `S4_RELCANARY`. It validates the 4 x 4 relation only. No relation proof exists at 16 x 16 or 64 x 64, so there is nothing further for it to validate |
| E-5, superseded relation | `s41_rel_*` (model `e85ff727…`, memories not compared) | superseded; never had a control; not evidence |
| E-6 | the `s41_scd` 4 x 4 and `s41_scc` 64 x 64 batches | refused by preflight; **no solver execution** (no attempt between the refusal and the next accepted preflight; test above) |
| Stage 4 record test | `tests/unit/test_pe2_stage4_acceptance_record.py` | compares the fixed revision `1f3cb3d` (unchanged) |

### Added assertions (docs/278 section 3): proved invariants, not assumptions

Every strengthening added in Stage 4.1 is an ASSERTION of the group in which it is used. It is proved by the same base case and induction step as the other assertions of that group; none is an assumption. So none can exclude legal behaviour: an assertion false on a reachable run fails the base case or the step.

| assertion | group | established (base and step) |
|---|---|---|
| `p_slot_su` (lifecycle list) | lc: asserted in `e2_lc2`, assumed elsewhere | `e2_lc2` at 3 sizes |
| AM-31 lifecycle lines | lc | `e2_lc2` at 3 sizes |
| `gh_rel_slot`, `gh_rel_pending` (with `g_pq`), `gh_idle_noslot`, `gh_staged_first`, `gh_first_noslot` | gh | `s41_gh4` at 3 sizes |

The lifecycle list is assumed in the other groups only as an established result (assume-guarantee). Each of those groups needs `e2_lc2` at the same size as a prerequisite, so the composition is not circular: the lc model assumes nothing but the environment (reset and shape assumptions).

## 3. The MA-3 / SA-1 adjustment (approved in docs/278 section 4)

| allocation | before | after |
|---|---|---|
| MA-3 | 719.5 | **1,039.5** |
| SA-1 | 1,800 | **1,480** |
| total | 10,393 | 10,393 (unchanged) |

**SA-1 check:** SA-1 is the SUPPORTING allocation of docs/260: route T-a at 64 x 64, free-reset variants, interface assertions with and without aborts, stall invariance (VO-1 to VO-5). Each item extends a mandatory result and is not itself mandatory-criterion evidence. Nothing has been spent from SA-1, and no mandatory criterion's plan uses it. So the reduction removes no necessary evidence.

**Preregistered reproof** (`tools/pe2_s4_formal.py`, `ladder("e2_k", …)`): the unchanged K group of docs/272 (2 x 14 assertions, 2 x 3 covers, a control) on E2. Each check needs the `e2_lc2` lifecycle proof at its size.

| size | base | step | cover | control |
|---|---|---|---|---|
| 4 x 4 | 30 s | 30 s | 60 s | 30 s |
| 16 x 16 | 60 s | 60 s | | |
| 64 x 64 | 100 s | 250 s | | |

The same group cost 30.5 s in all on E1. The never-startable `s41_relm_ind_16x16k128` (its prerequisite timed out) is withdrawn. **MA-3 fit:** 1,034.0 of 1,039.5 s (started checks at actual cost, the K checks at their limits).

## 4. K-accounting reproof results

(section 4 is written after the execution)
