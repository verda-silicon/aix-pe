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

### E-3 (version 1): three covers classified VACUOUS by the Stage 4.1 counting

`e2_pm1_cover_4x4k4`, `e2_pm2_cover_4x4k4`, `s41_rel_cover_4x4k4` (recorded class VACUOUS, kept; their seconds charged): the solver logs (`results/pe2_s4/solver_logs/<name>.log`) show every cover reached and "Status: PASSED". The E-1 correction counted covers by cell, and a LABELLED cover is logged by name with no cell, so none was counted. My T0 validation tested unlabelled covers only. Corrected (a cover is keyed by its cell when the log gives one, by its name otherwise); tested on the three recorded logs; the covers are run again as `__r2`.

## 2. Reference lifetime after abort or fault (docs/274 section 5): contract mapping

Implementation: AM-31 (docs/275 section 3), RTL `b1e0f11` (ENG-P sha256 `aced694c132cbb3af3b1acea15439eaf982d4b4595eeaf7f43f49e5b4061500d`). Internal bookkeeping `rpr` per partition; no externally visible state; the refusal is the existing configuration-action refusal indication.

| owner's requirement (docs/274 section 5) | where it is met | architecture revision 3 clause it maps to |
|---|---|---|
| the reference configuration of an ABORTED product stays protected until every consumer has been retired or squashed | after an abort of a LIVE or FINAL product with a launched slot, `rpr` is set; while it is set, WRITE, COMMIT and CLEAR of that partition are refused; it is cleared in the cycle the product's squashed slot releases its last row | **E4-64** ("persistent state is reused only after safe retirement of outstanding work"); **E4-35** (reuse of the reference storage never changes what earlier work is converted with); **E4-37** (no reference of an ended product is usable, none of the next product's scale comes from elsewhere) |
| ... of a FAULTED product | the held ERROR lasts until the cleanup has completed, i.e. until the faulted product's squashed slot has gone (S4C r2 AM-7, AM-9, r3 AM-25; established by the fl group at 3 sizes on E1); in ERROR every configuration action is refused | **E4-89**, **E4-64** r3 ("the held ERROR persists until its cleanup has COMPLETED") |
| no new reference writes, commits or product initialization while unsafe consumers remain | configuration actions refused (above); a product initialization needs a COMMITTED configuration, which cannot be reached while they are refused; a reference-using standalone job likewise | E4-18 (a refused action changes nothing), E4-47 (a FIRST refused on the configuration state) |
| suppress successful completion and stale effects of invalidated work | squashed slots offer no row and give no completion (Stage 3 abort semantics; abt_done instead of done) | E4-54, E4-62 |
| acknowledgment, abort and cleanup progress stay available; acknowledgment is not cleanup completion | an acknowledgment is accepted in ERROR and requests the cleanup; ERROR ends only when the slot has gone; an abort is always accepted; the squashed slot releases its rows without output backpressure (discarded rows need no acceptance) | E4-91, E4-62, E4-64 |
| simultaneous acknowledgment, abort, fault and final retirement | the retirement decides in its cycle (E1 correction); `rpr` is not set by an abort in the cycle the product's slot retires; set and clear cannot coincide (a product slot cannot exist while `rpr` is set: no FIRST can be accepted) | E4-99 (one outcome; release exactly once at cleanup) |
| the five distinctions (invalidation, acknowledgment, cleanup, safe mutation, reuse eligibility) | invalidation: at the fault or the abort; acknowledgment: accepted in ERROR; cleanup: the squashed slot running out; safe mutation: when `rpr` is clear and no ERROR is held; reuse eligibility: product state IDLE with no ERROR, and for a reference-using product a new commit, which needs safe mutation | E4-88 to E4-91, E4-64 |
| no global idleness; SPLIT independence | `rpr` is per partition; the other partition's configuration actions and starts are not affected | E4-67, E4-68 |
| no unauthorized externally visible cleanup state | none added: the configuration state reads EMPTY, the product state IDLE (after an abort) as before | E4-62 (EMPTY at once), X-6 |
| a standalone job | unchanged (accepted Stage 3 abort behaviour): `rpr` is set only for a persistent product | E4-2, E4-92 |

**Contradiction check:** no clause of revision 3 requires a configuration action to be ACCEPTED after an abort while the aborted product's work runs out; E4-62's "the configuration is EMPTY at once" is kept as the observable state. **No normative contradiction found; no clarification request is submitted.** The PE text: S4C annex S-1 to S-3 (restated Stage 3 acceptance of WRITE, COMMIT, CLEAR) gains, for a partition whose persistent product was aborted, the condition "and no squashed slot of that product remains" (AM-31).

## 3. Evidence applicability matrix (version 1, for E2 = `b1e0f11`; recomputed by `tools/pe2_s41_applicability.py` -> `results/pe2_s4/applicability.json`)

Engines: **E0** first ENG-P `b2047b0` (`661e1eea`); **E1** corrected `d3c2d56` (`33928168`); **E2** AM-31 `b1e0f11` (`aced694c`). Both changes (E0 -> E1, E1 -> E2) sit only in the abort and acknowledgment branches of the product-state logic and in the configuration-action refusal (`rpr`, zero unless set by such an abort): neither is enabled without an abort or acknowledgment while a persistent product exists.

| category (docs/274 section 2) | simulation attempts | formal attempts |
|---|---|---|
| earlier-engine evidence, UNAFFECTED with justified correspondence (no abort, no acknowledgment in the script) | 90 (E0) + 2 (E1) | 5: the cell bound (engine-independent) |
| earlier-engine evidence, CONDITIONALLY REUSABLE (no product input: tied-off and single-job runs; both changes unreachable) | 82 (E0) + 3 (E1); **condition: pm1 and pm2 established on E2** | - |
| corrected-engine (E1) evidence, conditionally reusable for E2 | 14 (abort / acknowledgment present; affected by E1 -> E2 only where a configuration action follows such an abort while the slot remains); re-establishment on E2 planned (S41-LIFE) | **44 established on E1 (lifecycle, K, failed launch, pm1, structural): the E1 -> E2 change is in their control cone: re-establishment on E2 REQUIRED (T9)** |
| AFFECTED, re-establishment required | 40 (E0, abort or acknowledgment present) | - |
| superseded or open (not passing) | 4 (E0) + 1 (E1), each with its own disposition | 7 |
| diagnostic, never evidence | 1 (E0: `px_abort_wait_then_start_8_c`) is among the passing E0 runs above; counted there as a diagnostic | 1 (`pm2_ind_4x4k4__trace`) |
| unresolved applicability | none | none |

**Not transferred automatically:** the M-10 differential claim for E2 rests on the 92 unaffected runs plus the E2 re-runs; the 40 affected E0 runs are not counted for E2.

## 4. Review records

### R-1: non-author static review of the Stage 4.1 harness (before any solver attempt on E2)

| | |
|---|---|
| method | a separate agent instance that wrote none of the harness, briefed in writing by the author with six tasks (every new or changed assertion: truth, inductiveness, counter-traces; the relation; the product machines; property counts; cover reachability; conformance with docs/274); reading, read-only git, text inspection; it also read the solver front end's source to confirm how induction and covers are evaluated |
| **limitations** | same model family as the author; briefed by the author; no tool run; cover steps are hand estimates; not checked: elaboration naming, `cell_ctl.vh`, the K, cell-bound and structural checks, solver feasibility at 16 x 16 and 64 x 64, the simulation evidence. Not human sign-off |

| # | finding | disposition |
|---|---|---|
| B1 | BLOCKING: an AM-31 lifecycle line was false on two legal paths (a start without references after the abort; an abort in FINAL, whose slot is offerable); assumed elsewhere it would have excluded legal behaviour | FIXED: the two false conjuncts removed |
| B2 | BLOCKING: the relation compared the refusal indications, which differ by construction | FIXED: the refusal indications and the acceptance pulse are not compared (docs/274 section 9); their effect is in the compared state |
| M1-M3 | release, invalid-row and history ghosts true but not inductive | FIXED: strengthening lines (ghost slot = product slot; release counted once; ERROR only with a faulted block; LIVE / FINAL never invalidated; a product exists only after its FIRST) |
| M4 | three scale-derivation lines not inductive and not needed | REMOVED; the derivation property is combinational |
| M5 | no property stated the AM-31 protection itself | ADDED: an independent ghost of "an aborted LIVE / FINAL product's squashed slot remains"; asserted: then the protection flag is set and no configuration action is accepted |
| M6 | the relation's negative control could fail on an output only | FIXED: it counts as found only when a STATE equality fails |
| m1 | relation covers partition 0 only; a not-ready cover on the vector | cover corrected to partition 0's ready; **limitation recorded: no cover per refusal class beyond start, configuration action, acknowledgment, not-ready (ERROR, AM-31 and K-legality refusals are exercised in the relation's state space but not covered)** |
| m2 | the environment's legal-shape assumption keeps illegal-length refusals (AM-3) out of the relation | **limitation recorded**; AM-3 refusals are evidenced by simulation (P-K) only |
| m3 | a ghost assertion implied by assumed lines | removed |
| m4 | stale comments, a misplaced tag | corrected |
| m5 | "exactly one release per terminated product" and "no stale association" not formalized; one T5 sentence contradicts the engine (an acknowledgment is accepted in ERROR whatever the cleanup flag) | at most one release is formalized, exactly-one is not (progress); stale association rests on M-6 (scale association) and AM-31; the T5 sentence is withdrawn |
| m6 | the relation does not cover accumulators, flags, KC or output data (the abstraction frees them) | **limitation recorded**: X-1 coverage of the relation is control, configuration, references, marks, product registers and data registers |
| also found by the author afterwards | a ghost clear ordered after its set | corrected (the set wins) |

The changes after the review were not reviewed again.

## 5. M-2: diagnosis of the product-machine data-equality failure (docs/274 section 4; plan T1)

| | |
|---|---|
| failed checks | `pm2_ind_4x4k4` (depth 1: no hypothesis, E-2) and `pm2_ind_4x4k4__r2` (depth 2), assertion `u_obs.e_data` |
| counterexample | NOT kept by the original runs (no trace was written; the depth-1 log was overwritten). Regenerated by ONE counted diagnostic attempt on the identical model and depth: `pm2_ind_4x4k4__trace` (MA-1, 0.7 s, failed again on `e_data` as expected); trace `results/pe2_s4/traces/pm2_ind_4x4k4__trace.vcd` |
| what the trace shows | the induction window has 7 sample points; **reset is asserted in its first step** (`rst_n` 0, 0, then 1); **24 of the 68 compared data bits (block maxima `ea_max`, `eb_max0`) differ between ENG-R and ENG-P from the first step on and never change** (the operand write ports are tied off in the product machine, so these registers are never written); every compared control register and every reference register equal; the observer's cycle-0 flag `init` is 0 throughout the window |
| first divergent transition | **none.** The data never diverge in the trace: they are unequal in the window's first state. `e_data` is checked only when `rst_n` is 1, so in a hypothesis step with reset asserted it constrains nothing, and the first checked step reports the inequality |
| reachability | the window's first state is **unreachable**: every run starts at cycle 0 with equal data (assumption `a_init_data`, cycle 0 only); the data registers have no reset (a later reset leaves them as they were); they are written only by the write ports (tied off) and, for the references, by accepted configuration writes, whose enable depends on the shared inputs and on control state that is at its reset value in both engines during a reset and equal outside it |
| cause (docs/274 section 4) | **missing reachable-state invariant in the property: the equality of the unreset data registers holds in EVERY cycle but was asserted only outside reset**, so the step's hypothesis omitted it. Not an RTL defect; not a correspondence-mapping error (the data group is right); not an assumption that excludes legal behaviour |
| correction | the data-equality assertion is stated in every cycle (unguarded by reset), with the same observer otherwise. Initialization: `a_init_data` at cycle 0. Preservation: argued above; to be established by the solver as `pm2_*` under new names. No assumption added. ENG-P unchanged by this diagnosis |
| dependent claims | none was made while the counterexample was unexplained |

## 6. Stage 4.1 simulation on the final engine E2 (first batch: AM-31 and the monitor pair)

| run | result | reading |
|---|---|---|
| `life_abort_live_8_c`, `_16_c`, `_64_c`; `life_abort_final_8_c`; `life_abort_live_split_p1_8_c` | PASS | after the abort of a LIVE or FINAL product with a launched slot, WRITE and CLEAR are refused while its slot remains and accepted once it has gone; the next product's tuples correct; in SPLIT the other partition completes its product meanwhile |
| `life_abort_staged_8_c` | PASS | abort of a product whose FIRST was only staged: no protection; configuration actions accepted at once |
| `life_fault_ack_abort_8_c` | PASS | faulted product, acknowledged, then aborted during its cleanup: ERROR until the slot has gone, then IDLE; reuse correct |
| `life_fault_ack_abort_8_h` | **FAILED (DUT_FAILURE, class kept)** | **scenario defect, engine conforming:** the squashed slot finished in the cycle of the abort (`ABTDONE` at cycle 53), so the cleanup had completed and the partition was IDLE when the WRITE came (cycle 54); acceptance is the contracted behaviour. The oracle expected refusal until the scenario's explicit wait. The following product completed with every tuple correct. This run also exercised a near-simultaneous abort and final retirement without deadlock. Not rerun: the `_8_c` variant covers the path |
| `mon_abort_then_start_8_c` (E2) | PASS, **monitor 0** | the script that reconfigures right after the abort: the writes are refused while the aborted product's slot remains; no term aligned below its operand |
| `mon_abort_then_start_8_c__e0` (the SAME script on the first engine `b2047b0`) | **control FOUND: monitor 9** | on the engine without AM-31 the writes are accepted while the run-out continues, and the monitor fires |

**Monitor diagnosis (docs/274 section 6).** The flagged terms are run-out terms of the aborted product, whose reference configuration was mutated (by an accepted WRITE) while those terms were still being aligned: a reference-lifetime gap of the first engine (and of E1), not a monitor misalignment and not contamination of any OUTPUT (the run-out is discarded; every tuple matched). The discriminating pair shows that the monitor, UNCHANGED, still detects the mutation when the protection is absent, and that AM-31 removes it. The monitor was not modified. Architectural state (configuration, product state, results), discarded internal work (the squashed slot's terms) and monitor observation (the alignment check of every reference-using term, discarded or not) are reported separately above.

## 7. Diagnoses of the three failed E2 steps (traces `results/pe2_s4/traces/*__trace.vcd`, one counted attempt each)

| check | first divergent state | cause | correction (new names) |
|---|---|---|---|
| `e2_lc_ind_4x4k4` (the AM-31 lifecycle line) | none: the window starts in partition 1 with a product slot that is squashed and NOT reference-using, the protection flag being set at the next step | **missing reachable-state invariant**: a product's slot is always reference-using (a FIRST needs references; a slot's flag cannot change while the slot is occupied); the list did not say so for a squashed slot | lifecycle line `p_slot_su`; `e2_lc2_*` |
| `e2_pm2_ind_4x4k4` (ENG-R / ENG-P product machine) | none: the block-maximum store `ea_max` and the reference stores `rra`, `rrb` differ between the two engines from the first step; the launch comparison then diverges and the control state with it | **harness defect: these stores are MEMORIES in the model, and the register classification of the product machine sees flip-flops only**, so they were neither compared nor caught by the completeness check; the "data group" held the two column-maximum arrays only (128 bits). The Stage 4 product machines and the Stage 3 recipe had the same blind spot; pm1 (tied off) is not affected: there the references are never read and the block maxima reach only data the abstraction frees | the three memories mapped to registers and compared in every cycle (320 data bits); `e2_pm2m_*` |
| `s41_rel_ind_4x4k4` (two-run relation) | as pm2 | as pm2 | the same memories and the scale snapshots `sea`, `seb` mapped and compared (576 data bits); `s41_relm_*` |

Not an RTL defect in any of the three. The superseded 4 x 4 checks stay in the ledger with their classes; their seconds count against their allocations.

### R-2: focused non-author review of the two changes of section 7 (before any solver attempt on them)

Same method and limitations as R-1 (same model family, briefed by the author, reading only, no tool run, not human sign-off). Scope: the lifecycle line `p_slot_su` and the memory mapping of the product machine and the relation. Findings: nothing blocking or major. It argues `p_slot_su` true (the only writer of a slot's reference flag is a launch into a FREE slot; a FIRST always uses references) and that, with it, the AM-31 line is inductive at depth 2; that the memories left unmapped (operand buffers; in pm2 the scale snapshots) reach only data the abstraction leaves free, every read in both engines checked; that the mapped words match the classification and the widths are as expected (pm2 320 bits, rel 576); that their equality is inductive. MINOR: the completeness check still saw flip-flops only, so an unexpected memory would again be silently uncompared: **adopted** (the build now refuses unless the unmapped memories are exactly the expected list). NOTE: a misplaced comment tag: corrected. Not checked: the built netlist, 16 x 16 and 64 x 64, the other lifecycle lines.


## 8. E2 formal round 2 (corrected models; batch `build/pe2_s4/formal42.out`, ledger entries 432–592) and amendment 4

Read from the solver logs and the ledger, not from the batch summary (docs/274 section 13). "Established at a size" = base and step PASS at that size.

| group (allocation) | 4 x 4 | 16 x 16 | 64 x 64 | cover / control (4 x 4) |
|---|---|---|---|---|
| `e2_lc2` lifecycle incl. AM-31 lines and `p_slot_su` (MA-2) | established | established | established (step 11.3 s) | cover PASS; control found (line 111) |
| `e2_fl` failed launch (MA-7) | established | established | established | cover PASS; control found |
| `s41_gh` release-once / cleanup ghosts (MA-7) | base PASS, **step FAILED on `gh_release_once`** | NOT RUN (prerequisite) | NOT RUN | cover PASS (all 3 named covers); control found |
| `s41_sca` LT-1 hold / write-only change (MA-5) | established | established | established | cover PASS; control found |
| `s41_scc` ghost equality + association (MA-5) | established | established | **base TIMEOUT 40 s** | **cover TIMEOUT 60 s**; control found |
| `s41_scb` direct derivation (MA-6) | established | established | base PASS, **step TIMEOUT 130 s** | cover PASS; control found |
| `s41_scd` snapshot of reference-free work (MA-6) | **base TIMEOUT 30 s**; step NOT RUN | NOT RUN | NOT RUN | cover PASS; **control TIMEOUT 30 s** |
| `s41_relm` two-run relation, memories compared (MA-3) | **base TIMEOUT 30 s**; step NOT RUN | NOT RUN | NOT RUN | cover PASS (6 covers by step 6); **control TIMEOUT 30 s** |
| `e2_pm2m` ENG-R / ENG-P, memories compared (MA-1) | base PASS (depth 6); **step TIMEOUT 30 s** | NOT RUN (preflight refused: prerequisite) | NOT RUN | cover PASS; control found (`p_canary`, step 6) |

Nothing else was started. The 16 x 16 and 64 x 64 batches of `s41_gh`, `e2_pm2m`, `s41_relm` and `s41_scd` were refused by preflight (their 4 x 4 prerequisite not established): nothing started, no cost.

### E-4 (version 1): the kept log of two TIMEOUT checks is another check's log (runner defect)

On a timeout the solver wrapper (`tools/vinfra.py`, frozen) returns before writing a log, but the Stage 4.1 runner then copied the model directory's log, which was that of the EARLIER check of the same model. Affected (found by comparing the kept logs' sha-256 with every other result's): `s41_relm_base_4x4k4` (its kept log is that of `s41_rel_base_4x4k4`, PASSED) and `e2_pm2m_ind_4x4k4` (that of `e2_pm2_ind_4x4k4__trace`, FAILED). The ledger CLASSES are right (both were killed at their limit: cost 30.0 s); the `solver_log` and `solver_log_sha256` fields of these two entries are wrong and are not evidence of anything. The entries and the files stay as recorded. The other ten TIMEOUT entries carry no log. Correction (runner, before any further attempt): `solve_kept`/`smtbmc_kept` in `tools/pe2_s4_formal.py` delete any earlier log, write the check's OWN output to its log (unbuffered, so the partial output of a killed job survives, ending with a "killed at the limit" line), and record the last step started (`last_step`) for a timeout; same command line, process-group handling and parsing as `vinfra.smtbmc`. Validated by unit tests with a shell standing in for the solver (stale log not kept; partial output and last step kept on a kill), no solver run.

### Amendment 4 (committed before any of its checks is started)

No assumption, assertion, harness or engine line changes. Each reformulation is a NEW name (`__r2`, or `__trace` for a diagnostic); the started checks keep their classes and costs; the superseded never-started entries are not scheduled (`superseded_by_r`), and a prerequisite on a superseded check now names its reformulation.

| new check | alloc | depth / limit s | discriminating reason |
|---|---|---|---|
| `s41_gh_ind_4x4k4__trace` | MA-7 | 2 / 30 | DIAGNOSTIC of the failed ghost step: identical model and depth, counterexample written; never evidence |
| `s41_relm_base_4x4k4__r2` | MA-3 | 3 / 40 | depth 6 timed out; a depth-2 step's base needs depth 3 at most (precedent `cb_base__r2`); the log now records the step reached |
| `s41_relm_ind_4x4k4__r2` | MA-3 | 2 / 150 | never started; limit raised before its start because the analogous memory-compared step `e2_pm2m` did not finish in 30 s |
| `s41_relm_canary_4x4k4__r2` | MA-3 | 8 / 40 | depth 14 timed out; all relation covers are reached by step 6, so depth 8 holds a divergence caused by an action accepted in run A only |
| `e2_pm2m_ind_4x4k4__r2` | MA-1 | 2 / 240 | the step has never completed with the memories compared; one attempt whose log records where the solver is (stalled in an early step versus a slow final solve) |
| `s41_scd_base_4x4k4__r2` | MA-6 | 3 / 60 | depth 10 timed out; depth 3 suffices for a depth-2 step's base |
| `s41_scd_canary_4x4k4__r2` | MA-6 | 10 / 90 | depth 26 timed out; the same false assertion fails at step 8 in the sca, scb and scc models |
| `s41_scc_cover_4x4k4__r2` | MA-5 | 20 / 240 | timed out at 60 s with no progress record; one attempt with its progress recorded (`c_sc_row` needs a FINAL product's row) |
| `s41_scc_base_64x64k128__r2` | MA-5 | 3 / 150 | depth 4 timed out; depth 3 suffices |

Never-started limits changed before their start: `s41_scd_ind_4x4k4` 30 → 60, `s41_scc_ind_64x64k128` 50 → 150, `s41_relm_base_16x16k128` 60 → 40, `s41_relm_base_64x64k128` 80 → 60, `s41_relm_ind_64x64k128` 300 → 240. **Not repeated:** `s41_scb_ind_64x64k128` (TIMEOUT 130 s): no discriminating reformulation within the plan; it stays TIMEOUT and the 64 x 64 direct-derivation step is NOT ESTABLISHED (docs/274 section 8). Fit (started checks at actual cost, the rest at limit, against the docs/274 remainders): MA-1 1,471.5 / 1,959.3; MA-3 717.1 / 719.5; MA-5 697.0 / 760.0; MA-6 761.8 / 930.0; MA-7 575.1 / 1,412.3. No adjustment is needed.

## 9. Amendment 4 results (batch `build/pe2_s4/formal43.out`), errata E-5 and E-6, ghost-step diagnosis, amendment 5

| check | class | cost s | solver log (own, erratum E-4 corrected) |
|---|---|---|---|
| `s41_gh_ind_4x4k4__trace` | EXPECTED_NEGATIVE (diagnostic, not evidence) | 0.4 | fails on `gh_release_once`; trace `results/pe2_s4/traces/s41_gh_ind_4x4k4__trace.vcd` |
| `s41_relm_base_4x4k4__r2` | PASS | 4.5 | steps 0–2 |
| `s41_relm_ind_4x4k4__r2` | **PASS** | 87.8 | **the two-run relation's step with every register and the memories compared holds at 4 x 4** |
| `s41_relm_canary_4x4k4__r2` | TIMEOUT | 40.0 | killed in step 5; **ran on the plain relation model: erratum E-5** |
| `e2_pm2m_ind_4x4k4__r2` | **PASS** | 66.9 | **the ENG-R / ENG-P product-machine step with the memories compared holds at 4 x 4 (M-2)** |
| `s41_scc_cover_4x4k4__r2` | PASS | 92.6 | both `c_sc_row` cells reached (steps 10, 11): the association model is non-vacuous at 4 x 4 |
| `e2_pm2m_base_16x16k128` | PASS | 5.6 | |
| `e2_pm2m_ind_16x16k128` | TIMEOUT | 60.0 | killed inside step 0 |
| `s41_relm_base_16x16k128` | TIMEOUT | 40.0 | killed before the solver began step 0 |
| the `s41_scd` 4 x 4 batch and `s41_scc` 64 x 64 batch | refused by preflight, nothing started | 0 | erratum E-6 |

### E-5 (version 1): every relation negative control so far ran on the plain relation model (harness-builder defect)

`S4_RELCANARY` is used in `formal/pe2_s4/rel_top.sv`, which the builder reads in its FIRST pass; the defines were given only to the second pass (the observer `pm_obs.sv`, where `S4_CANARY` of the product machines lives). The model of `s41_relm_canary_4x4k4` and of `s41_relm_canary_4x4k4__r2` has the sha-256 of the plain relation model (`c489a86f…`). Their TIMEOUT classes stand; **they are not a negative control of anything**, and no relation result has had an effective control. (`s41_rel_canary_4x4k4`, on the superseded model, was never started.) Correction: the first pass gets `S4_RELCANARY`; the product machines' `S4_CANARY` stays in the second pass (their models and the recorded ones are byte-identical: `pm2_canary:4x4k4` = `c6b51695…`, as recorded); the relation's control model is now `ac76e395…`. **New preflight guard:** a batch is refused if any `*_canary` model's sha-256 equals its plain model's.

### E-6 (version 1): batch order (runner defect, no cost)

A reformulation appended to the plan after the ladder checks that now need it (`s41_scd_base_4x4k4__r2` before `s41_scd_ind_4x4k4`; `s41_scc_base_64x64k128__r2` before `s41_scc_ind_64x64k128`) put the prerequisite after its dependent in the batch, and preflight refused both batches: nothing started. Correction: each batch is ordered by its prerequisites (`dep_order`, stable), unit-tested.

### Ghost step: diagnosis from the trace

In partition 1, the window's first state has `g_rel = 1`, `pslv = 0`, no FIRST accepted; the next state has `g_rel = 2` with `pslv` still 0. The release count's update reads `$past(pslv)`, and so does the strengthening `gh_rel_pending`, but yosys makes ONE flip-flop PER `$past` occurrence: in the step's unconstrained first state the update's copy was 1 and the assertion's copy 0, so the hypothesis did not constrain the update. **Cause: ghost formulation defect (an unreachable start state that the strengthening could not exclude), not an engine defect.** Correction: one register `g_pq <= pslv[s4p]` read by both. It has the same reset-less initial value 0 as the `$past` registers it replaces, so it equals `$past(pslv[s4p])` in every run from the initial state. It was placed at the start of an existing line so that no source line moves. The rebuilt `lc`, `fl` (incl. its control), `sca`, `scb`, `scc` and `scd` models at 4 x 4, and `lc`, `fl` at 16 x 16 and 64 x 64, are byte-identical to the recorded ones; only the `gh` model changes (`6fe75967…`).

### Amendment 5 (committed before any of its checks is started; after review R-3)

| new or changed | alloc | depth / limit s | reason |
|---|---|---|---|
| ladder `s41_gh2` (gh model with `g_pq`) at 4 x 4 (30, 30, 60, 30), 16 x 16 (60, 60), 64 x 64 (100, 280) | MA-7 | | replaces `s41_gh`; the never-started `s41_gh` 16 x 16 and 64 x 64 checks are withdrawn |
| `s41_relm_canary_4x4k4__r3` | MA-3 | 8 / 60 | the first effective relation control (E-5) |
| `s41_relm_base_16x16k128__r2` | MA-3 | 2 / 150 | killed before step 0 at 40 s: one attempt that separates set-up cost from a hard base case |
| `s41_relm_ind_16x16k128` (never started) | MA-3 | 2 / 60 → 200 | the 4 x 4 step needed 87.8 s |
| `s41_relm_base_64x64k128`, `s41_relm_ind_64x64k128` (never started) | MA-3 | withdrawn | they do not fit MA-3 after the corrections: **the relation at 64 x 64 is NOT ESTABLISHED** |
| `e2_pm2m_ind_16x16k128__r2` | MA-1 | 2 / 300 | killed inside step 0 at 60 s; the 4 x 4 step needed 66.9 s |
| `e2_pm2m_ind_64x64k128` (never started) | MA-1 | 2 / 300 → 600 | the 600 s maximum, justified: the same property kind on pm1 needed 373.2 s on E2 (487.5 s on E1), and pm2m also compares the memories |

The `s41_scd` 4 x 4 checks and the `s41_scc` 64 x 64 checks of amendment 4 are run as preregistered there (never started; E-6). Fit (started at actual cost, the rest at limit): MA-1 1,844.0 / 1,959.3; MA-3 669.4 / 719.5; MA-5 549.6 / 760.0; MA-6 761.8 / 930.0; MA-7 695.5 / 1,412.3.

### R-3: non-author static review of the two harness corrections of section 9 (before any solver attempt on them)

Same method and limitations as R-1/R-2: same model family, briefed by the author, reading only (the diff and the sources; no yosys, solver or test run; generated netlists not inspected), not human sign-off. Findings: **nothing blocking or major.**
- `g_pq` is equivalent to the `$past` registers it replaces in every reachable run, also with a free reset: every use is guarded by `s4_live`, which is 0 initially. It removes the diagnosed counterexample: with one register, the increment condition is exactly what `gh_rel_pending` excludes. No legal behaviour is excluded and no assertion is weakened.
- The define fix is complete for the current sources: the only first-pass `ifdef` is `S4_RELCANARY` in `rel_top.sv`.
- The relation's control can fail only on STATE: an accepted WRITE diverges `sea`/`seb` (`e_data`), and COMMIT or CLEAR diverges `cst`/`cm`/`cn` (`e_ref`).

Minors and their dispositions:
1. **Applied:** every define now reaches both build passes, so a future define cannot be lost silently. The product-machine control models stay byte-identical to the recorded ones: `pm1_canary` `c88fc729…`, `pm2_canary` `c6b51695…`.
2. **Applied:** the findings of the plain build made for the guard now count.
3. **Recorded, not applied:** the `g_first` clear still reads its own `$past(ps)`. No assertion pairs a second copy with it, and the reviewer expects it cannot make the step fail (it is recommended, not required). The guard's extra plain-model builds are yosys elaborations; docs/274 does not count them, and they are recorded in `builds.jsonl`.

## 10. Stage 4.1 simulation batch 2 on E2 (`build/pe2_s4/sim41b.out`)

16 of 16 PASS: S41-K `pk_refusals_8_c__e2`, `pk_refusals_16_c__e2`, `px_fault_first_8_c__e2`, `px_fault_last_8_c__e2`, `px_refusal_no_effect_8_c__e2`, `pk_unequal_64_c__e2`; S41-SPLIT `ps_fault_p0_8_c__e2`, `ps_abort_p1_8_c__e2`, `ps_random_8_c__e2`, `ps_nested_8_c__e2`, `ps_backpressure_8_c__e2`, `ps_mode_8_c__e2`, `ps_random_64_c_bp__e2`, `ps_fault_p1_abort_64_c__e2`; S41-MON correspondence samples `ph1_two_tiles__e2`, `pr_sd_ir13_abort_in_use__e2`. Stage 4.1 attempts: 26 of 40 (LIFE 8/12, SPLIT 8/8, K 6/8, MON 4/6, M2 0/6); Stage 4 unchanged at 236/236. The runner's closing line "attempts started so far: 262 of ceiling 236" counts both stages against the Stage 4 ceiling: a display defect only. The preflight enforces the two ceilings separately (`tools/pe2_s4.py` lines 168–169).

## 11. Amendment 5 results (batch `build/pe2_s4/formal44.out`) and amendment 6

| check | class | cost s | reading |
|---|---|---|---|
| `s41_gh2_base_4x4k4` | PASS | 3.8 | |
| `s41_gh2_ind_4x4k4` | **DUT_FAILURE** | 0.5 | fails on `gh_rel_slot` (line 240): with the release counted, the product holds a slot again in the step's last state. The `gh_release_once` failure of `s41_gh` is gone |
| `s41_gh2_cover_4x4k4` | PASS | 10.4 | all three named covers reached |
| `s41_gh2_canary_4x4k4` | EXPECTED_NEGATIVE | 4.1 | |
| `s41_relm_canary_4x4k4__r3` | **EXPECTED_NEGATIVE** | 4.6 | **the first effective control of the relation: it fails on `u_obs.e_data`** (state). This makes `s41_relm_ind_4x4k4__r2` a controlled result |
| `s41_scd_base_4x4k4__r2`, `s41_scd_ind_4x4k4` | PASS, PASS | 0.2, 1.2 | snapshot properties established at 4 x 4 |
| `s41_scd_canary_4x4k4__r2` | EXPECTED_NEGATIVE | 71.0 | |
| `s41_scd_base_16x16k128` | PASS | 1.0 | |
| `s41_scd_ind_16x16k128` | TIMEOUT | 60.0 | killed in step 0 |
| `s41_relm_base_16x16k128__r2` | TIMEOUT | 150.0 | killed before step 0. **The relation at 16 x 16 is NOT ESTABLISHED** |
| `e2_pm2m_ind_16x16k128__r2` | TIMEOUT | 300.0 | killed in step 0. **M-2's product machine with the memories compared is established at 4 x 4 only** |
| `s41_scc_base_64x64k128__r2` | PASS | 19.7 | |
| `s41_scc_ind_64x64k128` | TIMEOUT | 150.0 | killed in step 1 |

No further reformulation of the timed-out checks is preregistered. The only available form is the unchanged formulation at a longer limit, and that is no discriminating objective (docs/274 sections 8 and 14). They stay TIMEOUT, and their properties are NOT ESTABLISHED at those sizes. Their never-started dependents stay NOT RUN.

**Amendment 6 (committed before it is started):** `s41_gh2_ind_4x4k4__trace`, MA-7, depth 2, limit 30 s. It is the identical model and depth with the counterexample written: a diagnostic only, never evidence. MA-7 fit: 594.3 of 1,412.3 s, with the remaining `s41_gh2` 16 x 16 and 64 x 64 checks at their limits.

## 12. Second ghost-step diagnosis (amendment 6 trace), review R-4 and amendment 7

`s41_gh2_ind_4x4k4__trace`: EXPECTED_NEGATIVE, 0.4 s. It fails on `gh_rel_slot` again, and the trace is `results/pe2_s4/traces/s41_gh2_ind_4x4k4__trace.vcd`. In partition 1:
- **Step 0:** the product is LIVE with `g_first = 1`, `g_rel = 0` and `pslv = 0`, but `g_pq = 1`. So the product's slot flag fell at the edge into the window while the product stayed LIVE, and a FIRST launches in step 0.
- **Step 1:** `pslv = 1` and the ghost had counted the fall (`g_rel = 1`), so `gh_rel_slot` fails.

**My first reading was wrong.** I read the pre-state as legal back-to-back operation: the previous product's slot released at the edge at which the new FIRST was accepted. Review R-4 showed it cannot be reached. A FIRST is accepted only from IDLE, and every path into IDLE clears the slot flag at the same edge or needs it already clear. So IDLE implies no product slot on every reachable path, but the lemma set did not state it.

**Cause: missing strengthening of the ghost group (an unreachable start state), not an engine defect.**

### R-4: non-author static review of the timing correction (before any solver attempt on it)

Same method and limitations as R-1 to R-3: reading only, no tool run. Its hand inductions over `mx_stream_p.v` were not checked by a tool. Not human sign-off. Findings:
- **Nothing blocking.**
- **The timing correction is sound and weakens nothing:** `g_rel` now resets one cycle after a FIRST's acceptance (`g_fq`), with one driver. A block is never accepted and launched in the same cycle, and two FIRSTs are never accepted in consecutive cycles of one partition. So a release seen in the `g_fq` cycle is never the new product's own.
- **MAJOR 1:** the counterexample's pre-state is unreachable, and the record must not call it legal. Proposed strengthening: `ps != IDLE || !pslv`.
- **MAJOR 2:** a further unexcluded unreachable start state would fail the step: a staged FIRST with `g_rel = 1`. Proposed strengthening: `!(pv && pp == FIRST && !g_fq) || g_rel == 0`.
- **MINOR:** the comment of `g_rel` is now inexact; the count can briefly include the previous product's release.

### Amendment 7 (committed before its first check)

**Engine and other models:** the timing correction stays. The two strengthenings proposed by R-4 are added as **assertions** of the ghost group (`gh_idle_noslot`, `gh_staged_first`), proved in the same induction. Assertions exclude no behaviour; they only add proof obligations. They are not added to the lifecycle list, which would change every model that assumes it. The gh model now has 2 x 19 assertions. Both edits were placed on existing lines, so no source line moves. `lc` and `fl` at 4 x 4 are byte-identical to the recorded models; the `gh` model is now `2aba953a…`.

**Checks:**
- the ladder `s41_gh3` (gh model), with limits 4 x 4 (30, 30, 60, 30), 16 x 16 (60, 60) and 64 x 64 (100, 280);
- the never-started `s41_gh2` 16 x 16 and 64 x 64 checks are withdrawn.

MA-7 fit: 714.7 of 1,412.3 s.

## 13. Amendment 7 results and amendment 8

`s41_gh3`: base 4 x 4 PASS (3.7 s); **step 4 x 4 DUT_FAILURE (0.5 s) on `gh_rel_slot`** (line 240, columns 111–147); cover PASS (11.8 s, three named covers); control EXPECTED_NEGATIVE (3.8 s). The 16 x 16 and 64 x 64 batches were refused by preflight (prerequisite): nothing started.

**Amendment 8 (committed before it is started):** `s41_gh3_ind_4x4k4__trace`, MA-7, depth 2, 30 s: a diagnostic only. It is the last ghost diagnostic of Stage 4.1. If its trace does not show the missing invariant plainly, no further ghost formulation is attempted, and the ghost obligations stay NOT ESTABLISHED by induction.

### Amendment 8 result, amendment 9 and review R-5

`s41_gh3_ind_4x4k4__trace`: EXPECTED_NEGATIVE, 0.5 s. It fails on `gh_rel_slot`, and the trace is `results/pe2_s4/traces/s41_gh3_ind_4x4k4__trace.vcd`. In partition 1 at step 0:
- the product is LIVE and a FIRST is staged and launching;
- but `g_pq = 1` and `pslv = 0`. The window starts with a product slot "just released" beside a staged FIRST, and that release is counted when the FIRST creates the slot.

This state cannot be reached. The missing invariant is plain from the trace: **a staged FIRST has no product slot, now or in the previous cycle.**

**Amendment 9 (committed before its first check):**
- the assertion `gh_first_noslot`, `!(pv && pp == P_FIRST) || (!g_pq && !pslv)`, in the ghost group (2 x 20 assertions), placed on an existing line;
- the ladder `s41_gh4`, with the limits of `s41_gh3`;
- the never-started `s41_gh3` 16 x 16 and 64 x 64 checks are withdrawn.

MA-7 fit: 735.0 of 1,412.3 s. After this, no further ghost formulation is attempted in Stage 4.1.

**R-5: non-author static review of `gh_first_noslot`** (reading only, same limitations). **Nothing blocking:**
- the claim holds on every reachable run;
- with free reset too (`async2sync`: in a reset cycle the slot flag reads 0, so `g_pq` is 0 after any reset cycle);
- the assertion is 1-inductive given `gh_idle_noslot` and the lifecycle list.

The ghost group's result depends on the lifecycle list, which is ASSUMED in the gh model. It is therefore sound only together with the established `e2_lc2` proof at the same size. The ladder already has that proof as a prerequisite (`needs`). No other `g_pq` / `g_fq` start state was found that could fail the step: `g_fq` without a staged FIRST is not excluded, but it is harmless (it only resets the count).

### Amendment 9 results

`s41_gh4`: 4 x 4 base PASS (3.0 s), step PASS (0.4 s), cover PASS (9.0 s, all three named covers), control EXPECTED_NEGATIVE (4.0 s); 16 x 16 base PASS (0.6 s), step PASS (1.2 s); 64 x 64 base PASS (3.5 s), step PASS (7.0 s). **The ghost group is established at 4 x 4, 16 x 16 and 64 x 64.** It covers release-once, the release attribution, the AM-31 protection by an independent ghost, no row of an invalidated product, no lost acknowledgment, the cleanup kept until IDLE, and the completion history. This rests on the lifecycle list being established at the same size (`e2_lc2`; see R-5).

## 14. Evidence applicability matrix, version 2 (E2 = `b1e0f11` is the final candidate: no RTL change after it; `tools/pe2_s41_applicability.py` -> `results/pe2_s4/applicability.json`)

Version 1 classed every formal attempt as E1 and did not recognise the Stage 4.1 runs. Version 2 identifies the engine from the check names (`e2_*`, `s41_*` = E2) and from the plan's `engine_rev`. It evaluates the single-job reuse condition from the ledger instead of stating it.

| evidence | category | count |
|---|---|---|
| simulation on E2 (Stage 4.1) | FINAL-ENGINE EVIDENCE | 24 |
| simulation on E2 | open: `life_fault_ack_abort_8_h` (scenario defect, section 6) | 1 |
| simulation on E0 (Stage 4.1 monitor control) | NEGATIVE CONTROL: discrepancy found as expected | 1 |
| simulation, single job (E0 / E1) | REUSABLE ON E2: no product input; condition met (pm1 established on E2 at three sizes) | 82 + 3 |
| simulation without abort or acknowledgment (E0 / E1) | UNAFFECTED WITH JUSTIFIED CORRESPONDENCE | 90 + 2 |
| simulation with abort or acknowledgment on E0 | AFFECTED (re-established on E1 / E2 where listed) | 40 |
| simulation with abort or acknowledgment on E1 | CONDITIONALLY REUSABLE; the AM-31 behaviour re-established on E2 (S41-LIFE) | 14 |
| simulation not passing (E0 / E1) | SUPERSEDED or OPEN, by its own disposition | 4 + 1 |
| formal on E2 | FINAL-ENGINE EVIDENCE (PASS or control found) | 93 |
| formal on E2 | SUPERSEDED or OPEN (failed, timed out or vacuous) | 24 |
| formal on E2 | DIAGNOSTIC (traces), never evidence | 6 |
| formal Stage 4 on E0 / E1 (including the K group) | ON E1: the E1 -> E2 change is in the control cone; NOT transferred to E2 | 44 |
| formal Stage 4 not established | SUPERSEDED or OPEN | 7 + 1 diagnostic |
| cell-level bound `cb_*` | UNAFFECTED: pinned cell, engine-independent | 5 |
