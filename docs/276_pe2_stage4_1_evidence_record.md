# 276. PE-2 Stage 4.1: evidence errata, reference-lifetime contract mapping, applicability matrix, review records

> Status: **RECORD, kept current through Stage 4.1** (owner, docs/274 sections 2, 3, 5). The original execution record (ledgers, docs/271 to docs/273) is not rewritten; corrections are versioned here.

## 1. Evidence errata

### E-1 (version 1): `lc_cover_4x4k4` classified VACUOUS by a runner defect

| | |
|---|---|
| record | `results/pe2_s4/formal_ledger.jsonl`, result of `lc_cover_4x4k4` (cost 16.2 s, class VACUOUS) — **not changed** |
| what the runner did | it compared the number of distinct cover NAMES reached (3) with the number of elaborated covers (6). The covers inside the per-partition generate share source-line names, so the two partitions' covers were merged |
| what the solver reported | six "Reached cover statement" lines with six distinct cover cells (`...:104$cover$29231`, `$29234`, `$29560`, `$29237`, `$29557`, `$29554`), steps 9 and 10, and "Status: PASSED" (lines read from the model directory's log at the time and quoted in docs/272 amendment 2) |
| the original log file | **overwritten** at 18:45:06 by `lc_cover_4x4k4__r2`, which used the identical model and the same model directory: a second runner defect (logs kept per model, not per check). The file now holds the r2 run: the same six cover cells, "Status: PASSED", other timestamps. Copy as found: `results/pe2_s4/solver_logs/as_found_2026-12-18/lc_4x4k4__smtbmc_cover.log` (sha256 `b45872f0...79e23f`) |
| corrected reading | the cover of the lifecycle model at 4 x 4 was REACHED in that attempt; the established non-vacuity evidence is `lc_cover_4x4k4__r2` (PASS, 15.2 s, counted by cell). The class recorded for the first attempt stays VACUOUS and its 16.2 s stay charged |
| corrections | covers are counted by cover cell (`cover_cells`); the solver's status line is compared with the runner's verdict and a disagreement is an infrastructure failure (`log_status`); every check's solver log is copied to `results/pe2_s4/solver_logs/<name>.log` with its hash in the ledger; all logs found in the model directories on 2026-12-18 are versioned in `results/pe2_s4/solver_logs/as_found_2026-12-18/` (37 files). Tests: `tests/unit/test_pe2_s4_formal_runner.py` |

### E-2 (version 1): the depth-1 product-machine steps

`pm1_ind_4x4k4`, `pm2_ind_4x4k4` (DUT_FAILURE) were run at depth 1, which gives the induction no hypothesis. Their class stays as recorded; they are no evidence about equality either way. The plan now refuses a depth-1 step at plan time (`check_plan_depths`). The depth-1 log of `pm2_ind_4x4k4` was overwritten by `pm2_ind_4x4k4__r2` (same model directory; defect of E-1); its ledger line records the failed assertions.

## 2. Reference lifetime after abort or fault (docs/274 section 5): contract mapping

(to be completed with T2)

## 3. Evidence applicability matrix

(to be completed with T2 and kept current for every functional RTL change)

## 4. Review records

(to be completed before the first solver attempt of each new or changed group)
