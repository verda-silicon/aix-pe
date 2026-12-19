# 289. PE-2 Stage 4.3: targeted evidence closure: results and acceptance submission

> Status: **SUBMISSION, stopped for acceptance review** (owner, docs/285). Branch `pe2/stage4.3` from `44dc539`. Main `1f3cb3d`, not merged. E2 `b1e0f11`, unchanged; no RTL, simulation, synthesis, second solver, tool installation or CI. **Stage 4 is NOT fully accepted; no unconditional acceptance is declared.** No Stage 5 work; Architecture B not adopted.

## 0. Summary

**Executed: only the conditional MA-4 release of docs/285 section 3.**
- Preregistered and reviewed in docs/286, committed and pushed at `692fc6f` before execution.
- One command; 15 checks; **275.6 s of the 870 s cap**.
- Cumulative solver time is now 3,719.3 of 10,393 s.

**Newly established on E2:**
- **M-5 head lemma** (`s42_m5h3`) at 4x4, 16x16 and 64x64 (64x64 by route T-b, the `conflict` cut). The cover was reached and the control found.
- **M-5 chain/cell lemma** (`s42_m5c`): per-cell term count equals the term's index within its job and stays ≤ 32,768, so premise B-4 of the approved W56 cell bound holds. Established at 4x4 and 16x16. Qualifications:
  - The 4x4 negative control TIMED OUT (not found).
  - The 64x64 base case TIMED OUT, so the 64x64 step was NOT RUN.

**M-5 is therefore not met at the mandatory 64x64 size.** It stays OPEN.

**Not executed (plans for review):**
- the M-11 decomposition (docs/287 section 1);
- revised plans for M-2, M-6, M-7, M-8 and the loader interlock (docs/287);
- the D-2 corrective-design comparison, the D-3 retained guarantees, the E4-102 / AM-31 review and the content-version confirmation (docs/288).

**Evidence integrity:**
- Every Stage 4.2 failure, timeout, trace, vacuity result and classification stands as recorded, including the permission-control refusal of docs/284 section 8. The refused command was not retried.
- The Amendment 13 execution was a separate, preregistered, reviewed command (docs/286 section 9).

## 1. Amendment 13 results (MA-4; ledger n 953 to 984)

| check | class | cost (s) | note |
|---|---|---|---|
| `s42_m5h3_base_4x4k4` (depth 10) | PASS | 11.2 | |
| `s42_m5h3_ind_4x4k4` (k = 2) | PASS | 1.0 | the step that failed in `s42_m5h` and `s42_m5h2` |
| `s42_m5h3_cover_4x4k4` | PASS | 6.0 | both covers reached at step 10 |
| `s42_m5h3_canary_4x4k4` | EXPECTED_NEGATIVE | 9.1 | only `p_canary` (line 110) |
| `s42_m5h3_base_16x16k128` / `_ind_` | PASS / PASS | 0.6 / 1.9 | |
| `s42_m5h3_base_64x64k128` / `_ind_` | PASS / PASS | 7.0 / 9.0 | T-b (`conflict` cut) |
| `s42_m5c_base_4x4k4` / `_ind_` | PASS / PASS | 28.2 / 1.2 | |
| `s42_m5c_cover_4x4k4` | PASS | 24.1 | `c_m5_cell` (a cell accumulates a term beyond one block) reached at step 12 |
| `s42_m5c_canary_4x4k4` (depth 26) | **TIMEOUT** | 30.0 | control **not found** (see below) |
| `s42_m5c_base_16x16k128` / `_ind_` | PASS / PASS | 8.0 / 38.3 | uncut |
| `s42_m5c_base_64x64k128` (depth 4) | **TIMEOUT** | 100.0 | |
| `s42_m5c_ind_64x64k128` | NOT_RUN (prerequisite) | 0 | |
| **total** | 11 PASS, 2 EXPECTED_NEGATIVE / control, 2 TIMEOUT, 1 NOT_RUN | **275.6** | MA-4 balance after: 602.9 s (not released) |

**The `s42_m5c` 4x4 control timeout.**
- The control model adds the false line `s42_n <= KMAX`. Its BMC did not finish within 30 s, so the control did not demonstrate that the model detects a violation. This is recorded as a TIMEOUT, not as a found control, and is not retried.
- Supporting fact, not counted as a control: the PLAIN model's cover `c_m5_cell` (`s42_n > KMAX` with a term being accumulated) was reached at step 12. So the canary's negation is reachable within the control's depth.
- The base-and-step PASS at 4x4 and 16x16 is sound regardless of the control. The control guards against harness defects such as vacuous assumptions. The 4x4 cover reaching the multi-block cell state argues against vacuity, but a cover is not a proof (docs/282 section 9).
- **The owner may decide whether the M-5 chain/cell result at 4x4 and 16x16 is accepted with the control inconclusive.**

**The 64x64 base timeout.** No stop rule was exceeded, and no reformulation or retry was attempted (docs/285 section 3). M-5 at 64x64 needs a further decision. Possible directions, NOT formulated or preregistered:
- a symbolic-cell slice of the chain ghosts at 64x64, in the manner of docs/287 section 1.3;
- T-d (docs/265).

## 2. M-5: status against the required result (docs/285 section 3)

| required element | 4x4 | 16x16 | 64x64 |
|---|---|---|---|
| product association (term index relative to its own job's launched K; CONT / LAST continue the product; rows ghost travels with the token) | ESTABLISHED (head + chain) | ESTABLISHED | head ESTABLISHED (T-b); chain NOT ESTABLISHED |
| initialization (first term index 1; count since the cell's own `first`) | ESTABLISHED | ESTABLISHED | NOT ESTABLISHED |
| term count (count = index of the last accumulated term; ≤ 32,768) | ESTABLISHED | ESTABLISHED | NOT ESTABLISHED |
| stale / duplicate exclusion, at the term-index level | ESTABLISHED | ESTABLISHED | NOT ESTABLISHED |
| composition with the approved W56 bound (B-4 → \|acc\| ≤ 2^55 − 511 × 2^39 via `cb_base__r2` / `cb_ind__r2`) | holds by composition | holds by composition | **NOT ESTABLISHED** |
| negative control of the chain/cell model | TIMEOUT (not found) | — (by design, 4x4 only) | — |
| accumulated K = accepted K at finalization | **NOT CLAIMED**: needs the drain-timing premise (M-4), not established | not claimed | not claimed |
| value-level exclusion of an aborted product's run-out terms | not claimed (M-4) | not claimed | not claimed |

**Domain:** E2 on the control abstraction, with the cell control from `cell_ctl.vh`, control-equivalent to the pinned `mx_cell`. Under NA-K shapes and the lifecycle list (`e2_lc2`, established at the size). Covers at 4x4 only.

## 3. Proof-dependency graph (E2; ✔ established at the sizes shown, ✘ not established, ◐ partial)

```
ENV (reset, NA-K shapes)
 └─ e2_lc2 lifecycle list ✔(3)
     ├─ e2_k counter-level K ✔(3) ── M-4 account level ✔
     ├─ s42_dr drain lemma M6-L0 ✔(3)
     │    ├─ M8-T drain timing ✘ (s42_m8 base TIMEOUT 4x4; plan docs/287 §5)
     │    │    ├─ M8-A abort cleanup progress ✘ (plan) ── EA-1
     │    │    └─ M8-F fault cleanup progress ✘ (plan) ── EA-1, EA-3, grant ranking ✘ (D-2 blocker)
     │    ├─ M6-L1 derivation ◐ (16x16 ✔; 64x64 TIMEOUT) ─┐
     │    └─ M-11 part B unwinding ✘ (4x4 TIMEOUT; decomposition docs/287 §1)
     ├─ s41_gh4 ghost group ✔(3) ── (correspondence for m5_first)
     ├─ s42_m5h3 head lemma ✔(3; 64x64 T-b)
     │    └─ s42_m5c chain/cell ◐ (4x4 ✔, 16x16 ✔, 64x64 ✘; control TIMEOUT)
     │         └─ B-4 → cb_base__r2 / cb_ind__r2 ✔ → W56 cell bound ◐ (4x4, 16x16)
     │              └─ M-5 ✘ (64x64 missing)
     ├─ s41_sca hold lines ✔ ── M6-L2 association ✔(64x64) ─┐
     ├─ s42_m6sf free-slot allocation ✔(16, 64)            ├─ M6-C temporal association ✘ (needs M6-L3)
     ├─ M6-L3 snapshot frames ✘ (TIMEOUT 16, 64; plan docs/287 §3) ─┘
     ├─ s42_ilk interlock completeness ✘ (step needs ILK-0; decision) ── D-3 PE side
     └─ s41_relm 4x4 relation ✔ ── M-7 4x4 ✔; larger ✘ (plan docs/287 §4)
s42_cell stall invariance ✔ ─┐
instance correspondence ✔(3) ├─ M-2 output data ✘ (L1a ✔ at 4x4 via e2_pm2m; L1b, L3, O plan docs/287 §2)
M-11 part A ✘ = part B + M-7 + stutter A-1 + M-5 + drain timing (M-4) ──┘
D-2 converter progress: separate blocker (docs/288 §1); not implied by any safety result
```

## 4. Mandatory-criterion matrix (E2, after Stage 4.3)

| criterion | status | change in Stage 4.3 |
|---|---|---|
| M-1 | MET (accepted) | — |
| M-2 | 4x4 control / launch data accepted within scope; **output-data correspondence OPEN** | revised plan with an explicit output-data step (docs/287 §2) |
| M-3 | MET (accepted) | — |
| M-4 | K account level ESTABLISHED (3 sizes); 4x4 relation accepted; **cell-level equality OPEN** (drain-timing premise) | — |
| M-5 | **MANDATORY OPEN**: head lemma at 3 sizes; per-cell accounting at 4x4 and 16x16 (control inconclusive at 4x4); **64x64 not established** | Amendment 13 executed |
| M-6 | M6-L0 (3 sizes), M6-L2 (64x64), slot allocation (16, 64), derivation 16x16 accepted; **M6-L1 64x64, snapshot frames, temporal association OPEN** | plan docs/287 §3 |
| M-7 | 4x4 accepted; **larger sizes OPEN** | state vs response distinction and plan (docs/287 §4) |
| M-8 | safety MET; **conditional progress OPEN** | per-obligation plan (docs/287 §5); D-2 kept separate |
| M-9, M-10, M-12 | MET (accepted) | — |
| M-11 | **MANDATORY OPEN** | explicit relation, memory analysis, 4x4 component plan (docs/287 §1); 840 s campaign withdrawn as formulated |
| D-3 interlock completeness | **OPEN** | ILK-0 lemma proposed (needs decision) |

## 5. Exact candidate evidence-applicability matrix (Stage 4.3 additions)

| evidence | candidate file (sha256 prefix) | configuration hash | sizes | route | model / cut | applies to |
|---|---|---|---|---|---|---|
| `s42_m5h3_*` | `mx_stream_p.v` `aced694c…` (E2 `b1e0f11`) | 4e3c3c4a… / cb8784db… / 506e7dea… | 4x4k4, 16x16k128, 64x64k128 | IND (k = 2) + BMC base; T-b at 64x64 | `g42:m5h`, defines `S4_ANY PD_RST_FREE S42_M5H`; `conflict` cut at 64x64 | E2 at the candidate configuration (NCB = 1, CARB = 1, NAW = 1; W56/S24 reduced as recorded) |
| `s42_m5c_*` (PASS) | same | 4e3c3c4a… / cb8784db… | 4x4k4, 16x16k128 | IND + BMC base | `g42:m5c`, `S42_M5C S42_M5H_A`, symbolic cell `a_i42`, `a_j42`; uncut | E2, 4x4 and 16x16 only |
| `s42_m5c_base_64x64k128` | same | 506e7dea… | 64x64k128 | — | TIMEOUT | nothing |
| `s41_gh4` (correspondence only) | same `aced694c…` | same three | 3 | IND | `gh` | supports `m5_first` expectation; not a premise (docs/286 §3) |

Every check's manifest records the sources' sha256, the model sha256, the defines and the configuration read-back. The pinned PE-1.5 snapshot (`be36f63`, tag `pe1_5-conditional-closure`, unmoved) is the same in all of them.

## 6. Execution ledger

| allocation | approved | used before 4.3 | used in 4.3 | balance |
|---|---|---|---|---|
| MA-4 | 940 (+ 81.7 earlier) | 143.2 | **275.6** | 602.9 (not released) |
| every other allocation | unchanged (docs/284) | — | 0 | unchanged (docs/287 §7 lists the balances) |
| **cumulative** | ceiling 10,393 | 3,443.7 | 275.6 | **3,719.3 used** |

- No simulation run (the remaining simulation allocation is preserved, docs/282).
- No elaboration or tool run outside the release.
- Unit tests only: `tests/unit/test_pe2_s42_runner.py`, `tests/unit/test_pe2_s43_amendment13.py`, `tests/unit/test_pe2_stage4_2_execution_record.py`, and the Stage 4.3 record test.

## 7. Corrective-design proposals

Proposals in docs/288 section 1:
- **D-2 converter progress:** compare R-A1, R-A2, R-B and R-C. Recommendation: decide C-4 (withdrawable offers) first. If withdrawal is permitted, R-A1 is minimal. If it is not, choose between R-A2 with a held-offer bound and R-C (NCB = 2).
- **D-3:** an optional PE-side footprint guard.

E2 and the candidate parameters are unchanged.

## 8. Decisions requested of the owner

| # | decision |
|---|---|
| S43-1 | Accept the M-5 head lemma at three sizes and the per-cell accounting at 4x4 and 16x16 within their domain, given the inconclusive (TIMEOUT) 4x4 control of `s42_m5c` |
| S43-2 | Direction for M-5 at 64x64 (symbolic-cell slice, T-d, or another), to be formulated, reviewed and preregistered |
| S43-3 | Review of the M-11 4x4 component plan (290 s, MA-8) and of the other plans and allocations of docs/287 section 7 |
| S43-4 | ILK-0 as a separate lemma for interlock completeness (a strengthening after a failure) |
| S43-5 | D-2: the stream rule C-4 and the choice of corrective design (docs/288 §1); D-3 footprint guard optional |
| S43-6 | E4-102 / AM-31: the interpretation questions RPI-A (meaning of a "squashed" term) and RPI-B (configuration actions between the two window ends) for the architecture owner (docs/288 §3) |

## 9. Stop

- Stopped for acceptance review.
- Not done: any merge into main; any declaration of Stage 4 acceptance; any solver run beyond the MA-4 release; any retry; any reformulation after the timeouts; any change to E2, the candidate parameters, frozen files or earlier documents' bodies; Stage 5; Architecture B.
