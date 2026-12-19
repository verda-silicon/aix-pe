# 277. PE-2 Stage 4.1: verification closure record and Stage 4 acceptance submission

Under the owner's decision docs/274 ("PE-2 Stage 4 Acceptance Disposition and Stage 4.1 Verification Closure Release"). Branch `pe2/stage4.1`, from `1f3cb3d`. Plan of record docs/275. Evidence record, errata and reviews docs/276. The plan named the submission docs/278 and a composition record docs/277. The composition was not planned (docs/275 section 7: M-5 term count), so no composition record exists and this submission takes number 277.

**Proposed disposition (section 9): NOT A FULL ACCEPTANCE.** Stage 4 is not accepted by this document. Nothing proceeds to Stage 5. Architecture A remains normative; B56/S24 remains experimental. Nothing is merged to `main`.

## 1. Final candidate

| item | value |
|---|---|
| engine E2 (final candidate) | `pe2/stage4/rtl/mx_stream_p.v` at `b1e0f11`, sha-256 `aced694c132cbb3af3b1acea15439eaf982d4b4595eeaf7f43f49e5b4061500d`; unchanged after `b1e0f11` |
| change E1 -> E2 | AM-31 (docs/275 section 3), the only RTL change of Stage 4.1. Internal per-partition flag `rpr`. It is set by the abort of a LIVE or FINAL product with a launched slot, and cleared when that squashed slot's last row has gone. While it is set, WRITE, COMMIT and CLEAR of that partition are refused. The configuration state and the product state go to EMPTY and IDLE at once, as before. Standalone jobs are unchanged. No externally visible state is added. |
| preserved | ENG-R `pe2/stage3/rtl/mx_stream_r.v` sha `2cd7c9f3…`; arch r3 pin `4f6c7f9b`; S4C r3; docs/268, docs/270, docs/273; every ledger entry; tag `pe1_5-conditional-closure` = `be36f63`. aix-arch and every other repository were read only. |
| contract mapping of AM-31 | docs/276 section 2: E4-64, E4-35, E4-37, E4-89, E4-91, E4-62, E4-67/68, E4-99. **No normative contradiction found**, so no clarification request was needed. |

## 2. Diagnoses (docs/274 sections 4 and 6)

| item | first divergent transition | cause | correction |
|---|---|---|---|
| **M-2** pm2 data-equality step | (1) the window began in a reset step, where data were not asserted; (2) then the block-maximum and reference stores, which are memories, differed from the first step | (1) property defect; (2) harness defect: memories were not compared. **Not an RTL defect** | data equality asserted every cycle; memories mapped and compared, with a build guard on the unmapped list; `e2_pm2m` (docs/276 sections 5, 7) |
| monitor discrepancy | run-out terms of an aborted product aligned against references mutated by an accepted WRITE after the abort | **reference-lifetime gap of E0 / E1** (the monitor was right) | AM-31 (E2). Discriminating pair: the same script gives monitor 0 on E2 and monitor 9 on E0, as expected (docs/276 section 6) |
| lifecycle step on E2 | an unreachable state with a non-reference-using product slot | missing reachable-state invariant | `p_slot_su` in the lifecycle list (docs/276 section 7) |
| ghost step (three traces) | unreachable start states: two independent `$past` copies; a release counted against the next product; a just-released slot beside a staged FIRST | ghost formulation defects and missing strengthening. **Not an engine defect** | one shared previous-state register, an aligned reset of the release count, and three strengthening assertions (docs/276 sections 9, 12, 13) |

## 3. The twelve criteria on E2

Types as in docs/269: IND induction, CMB combinational, REL relational, CMP composition, STR structural, DIF differential simulation. "3 sizes" means 4 x 4, 16 x 16 and 64 x 64, with base and step at depth 2 established at each, a cover reached at 4 x 4 and a negative control found at 4 x 4.

| criterion | evidence on E2 | status |
|---|---|---|
| M-1 | `e2_pm1` (ENG-P tied off = ENG-R): 3 sizes (64 x 64 step 373.2 s); cover; control. Single-job DIF reusable (condition met) | **MET** |
| M-2 | `e2_pm2m` (ENG-R / ENG-P, memories compared): 4 x 4 base, step (66.9 s), cover, control; 16 x 16 base PASS, **step TIMEOUT at 300 s in step 0**; 64 x 64 NOT RUN | **PARTLY MET: established at 4 x 4 only** |
| M-3 | `e2_lc2` lifecycle list including the AM-31 lines and `p_slot_su`: 3 sizes; cover; control | **MET (listed properties)** |
| M-4 | REL refusal part: `s41_relm` 4 x 4 base and step (87.8 s), cover, **effective control** (fails on `e_data`); 16 x 16 base TIMEOUT 150 s; 64 x 64 withdrawn (no room in MA-3). K accounting: only on E1 (Stage 4 `k` group, 3 sizes), **not transferred to E2**. Its re-run needs the requested adjustment (section 8), which was not executed | **PARTLY MET** |
| M-5 | cell bound B-1 (`cb_*`, engine-independent); the term-count link was not planned (docs/275 section 7) | **NOT MET by proof** |
| M-6 | decomposed as follows (the timed-out monolithic formulation was not repeated): | **PARTLY MET** |
| | (a) lifetime and write-only change (`s41_sca`): 3 sizes | |
| | (b) direct derivation (`s41_scb`): 4 x 4 and 16 x 16; 64 x 64 base PASS, step TIMEOUT 130 s | |
| | (c) ghost association (`s41_scc`): 4 x 4 and 16 x 16, cover reached (92.6 s); 64 x 64 base PASS, step TIMEOUT 150 s | |
| | (d) snapshot of reference-free work (`s41_scd`): 4 x 4; 16 x 16 base PASS, step TIMEOUT 60 s; 64 x 64 NOT RUN | |
| | (e) isolation after abort or fault: AM-31 lifecycle lines and `gh_am31*`, 3 sizes | |
| | (f) STR | |
| M-7 | `s41_relm` two-run relation (refused / not-ready actions removed; every register and memory compared): 4 x 4 established with an effective control; 16 x 16 and 64 x 64 NOT ESTABLISHED | **PARTLY MET: 4 x 4 only** |
| M-8 | failed launch and held error (`e2_fl`): 3 sizes. Ghosts (`s41_gh4`), 3 sizes: release once, no lost acknowledgment, cleanup kept until IDLE, AM-31 protection, no row of an invalidated product. Simultaneous ack / abort / retirement covers reached. **Progress** (no deadlock, cleanup eventually completes): covers and simulation only, not proved | **MET for safety at 3 sizes; progress NOT ESTABLISHED by proof** |
| M-9 | `gh_history` (completion only after an accepted FIRST, no faulted block, not invalidated); rows and completion only in FINAL (`e2_lc2`): 3 sizes | **MET (listed properties)** |
| M-10 | DIF on E2: 24 of 25 Stage 4.1 runs PASS (the other is a scenario defect, section 6 of docs/276); applicability matrix v2 for the reused runs | **MET** |
| M-11 | two-product SPLIT DIF on E2 8/8 PASS; Stage 4 structural closure. The REL / CMP noninterference proof was not planned | **NOT MET by required type** |
| M-12 | STR 9 of 9 on E2 plus the repeated instance checks | **MET** |

**Summary: met M-1, M-3, M-9, M-10, M-12, and M-8 for safety. Partly met M-2, M-4, M-6, M-7. Not met by required type M-5, M-11.** Compared with docs/273: M-2 and M-7 moved from not met to partly met (4 x 4); M-6 moved from not met to partly met; M-8 and M-9 moved from partly met to met for safety at 3 sizes.

## 4. Runner integrity (docs/274 section 13)

The runner was validated by 8 pure-Python unit tests (`tests/unit/test_pe2_s4_formal_runner.py`) covering: depth >= 2 enforced at plan time; cover counting by cell and by label; classification; accounting against the ledger at a fixed revision; the check's own log being kept, partial on a kill, with the last step recorded; supersession and prerequisites; batch order. Solver logs are kept per check (`results/pe2_s4/solver_logs/`), and the classes were read from them, not from summaries.

Runner and harness defects found during the campaign, each recorded as a versioned erratum (docs/276):

| erratum | defect | effect |
|---|---|---|
| E-1 | vacuity misclassification | the original log was overwritten |
| E-3 | labelled covers not counted | |
| E-4 | the kept log of two TIMEOUT checks was an earlier check's | **classes right, log fields wrong** |
| E-5 | the relation's controls ran on the plain model | **no relation result had a control until `s41_relm_canary_4x4k4__r3`** |
| E-6 | batch order | two refused batches, no cost |
| - | the Stage 4 record test read the live tree; it now compares `1f3cb3d` | |

The 4 unledgered structural comparisons of Stage 4 stay disclosed and uncounted. No unledgered acceptance comparison was made in Stage 4.1: every model-identity check after an edit was a yosys build, recorded in `builds.jsonl` and compared with recorded hashes. Every failed attempt is counted.

## 5. Proof limitations

- **Size coverage:** a 64 x 64 claim stands only where listed in section 3. The relation, pm2m, scb, scc and scd steps at the larger sizes timed out or were not run. For those, only the 4 x 4 (and, where listed, 16 x 16) results hold.
- **Abstraction:** every proof is on the control abstraction `formal/pe2_pd/stubs.sv`, with the 64 x 64 cut point of route T-b. Correspondence is STR on E2 (9 of 9).
- **Assume-guarantee:** the ghost and scale groups assume the lifecycle list, which is established separately at each size (R-5).
- **Reviews:** the non-author reviews R-1 to R-5 are model reviews by reading, not human sign-off.
- **Progress:** M-8 progress and every liveness property are not proved.

## 6. Simulation on E2

Stage 4.1 attempts: 26 of 40.

| allocation | used | result |
|---|---|---|
| LIFE | 8 of 12 | 7 PASS, 1 scenario defect |
| MON | 4 of 6 | E2 monitor 0; E0 control found; two correspondence samples PASS |
| K | 6 of 8 | 6 PASS |
| SPLIT | 8 of 8 | 8 PASS |
| M2 | 0 of 6 | |

The Stage 4 campaign stays at 236 of 236. No longest-product simulation was used as a substitute for a proof, and there is no permanent range checker.

## 7. Budget consumption

| resource | used | of | detail |
|---|---|---|---|
| solver-s (Stage 4.1) | **2,413.2** | 10,393 released | 124 attempts (78 PASS, 22 EXPECTED_NEGATIVE, 15 TIMEOUT, 6 DUT_FAILURE, 3 VACUOUS); longest 373.2 s; one 300 s check, none above 300 s except `e2_pm1_ind_64x64k128`; per allocation in the table below; SA-1 and DG unused |
| simulation | 26 | 40 | |
| synthesis, second solver, CI | 0 | - | `[skip ci]` on every commit |

| allocation | used s | of s |
|---|---|---|
| MA-1 | 944.7 | 1,959.3 |
| MA-2 | 106.3 | 682.6 |
| MA-3 | 414.0 | 719.5 |
| MA-4 | 0 | 958.3 |
| MA-5 | 419.3 | 760.0 |
| MA-6 | 415.2 | 930.0 |
| MA-7 | 113.7 | 1,412.3 |
| MA-8 | 0 | 570.0 |

## 8. Unresolved obligations and requests

1. **M-2 at 16 x 16 and 64 x 64.** The memory-compared product-machine step does not complete at 300 s in step 0. A further attempt needs a discriminating reformulation, for example decomposition of the memory equality per index. Not preregistered.
2. **M-4 K accounting on E2.** **Requested adjustment, not executed: MA-3 + 320 s from SA-1** (docs/275 amendment 1).
3. **M-5** term count and composition. Not planned.
4. **M-6** at 64 x 64 for (b), (c) and (d), and (d) at 16 x 16.
5. **M-7** at 16 x 16 and 64 x 64.
6. **M-8 progress.**
7. **M-11** REL / CMP noninterference.
8. **Unchanged:** IO-K, IO-F1 to IO-F5, OB-2, OB-3, OB-8, the AC obligations, and S4-SA (now partly established; see M-6) and S4-FL (established for the listed properties) in docs/101.

## 9. Regression and proposed disposition

Regression: the unit suite on the committed tree passes, with the four standing exclusions (`test_vinfra.py`, `test_pe2_s21_cone.py`, `test_pe1_4_closure.py`, `test_cprov.py`).

**Proposed disposition:**
- Stage 4 remains NOT ACCEPTED IN FULL.
- E2 is recorded as the final Stage 4 candidate, with the evidence of section 3: met M-1, M-3, M-9, M-10, M-12, and M-8 for safety; partly met M-2, M-4, M-6, M-7 at the listed sizes; not met M-5, M-11.

Decisions requested from the owner:
1. whether the 4 x 4 (and listed 16 x 16) relational and product-machine results are accepted within that scope, or a further closure round is released for items 1, 4 and 5 of section 8;
2. the K-group adjustment (item 2);
3. the treatment of M-5 and M-11.

Stopped for the Stage 4 acceptance review. Not merged to `main`.
