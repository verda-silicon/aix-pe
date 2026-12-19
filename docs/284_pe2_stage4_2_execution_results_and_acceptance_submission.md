# 284. PE-2 Stage 4.2 execution results, blockers, responsibility matrix and acceptance submission (SUBMISSION)

Under docs/282 (execution release) and the preregistration docs/283 (with amendments E-7, 10 to 12 committed before the checks they changed). Candidate E2 = `b1e0f11`, **unchanged**. **No functional counterexample on E2 was found.** Stage 4 is not declared accepted; nothing is merged into main; no Stage 5 or Architecture B work. **Stopped for acceptance review.**

## 0. Summary

- **Executed:** 62 Stage 4.2 checks (32 PASS, 12 EXPECTED_NEGATIVE, 12 TIMEOUT, 4 DUT_FAILURE of induction steps, 1 VACUOUS, 1 INFRA_FAILURE); 31 not run as dependents or after a batch stop. **Solver use 993.9 s of the 4,895 s approved** (cumulative Stage 4.1 + 4.2: 3,443.7 of 10,393 s). No simulation, synthesis, second solver or remote CI.
- **Newly established on E2:** M6-L0 drain lemma at 3 sizes; M6-L2 association at 64 x 64; M6-L1 derivation at 16 x 16; slot allocation (M6-L3 part) at 16 x 16 and 64 x 64; the 16 x 16 cell-instance correspondence (M-5 P11); the instrumented copy reads only (3 sizes); the cell stall-invariance lemma; M-11 reachability covers.
- **Not established (timeouts or failed induction steps):** M-5 per-cell accounting (head-lemma step failed twice on unreachable-state gaps; the third reformulation, amendment 13, was **blocked by the session's permission control and NOT run**: section 8); M-8 rank (base timed out at 4 x 4); M-7 one-step relation (timed out at every size); M-11 unwinding (timed out at 4 x 4); M-2 output-data relation (M2-L1 base timed out at 4 x 4); M6-L1 at 64 x 64 and the snapshot frame conditions (timed out); the D-3 interlock completeness step (failed on a missing strengthening).
- **Process findings:** erratum E-7 (clocked assertions are read one solver step later: two-copy depths corrected before their start; the depth-3 cell check established only the hold lemma); the M-7 control was classified INFRA_FAILURE because it failed on outputs before state (harness design: copy B's `cf_ok` output differs by construction once an accepted action is removed).

## 1. Shared-converter progress blocker (D-2; docs/282 section 4)

**Classification:** a SEPARATE conditional-progress blocker of SPLIT. Not closed by any safety proof of this release (the M-11 unwinding holds P's grant schedule FIXED; it says nothing about whether P is ever granted).

**Static evidence (E2, unchanged; `pe2/stage4/rtl/mx_stream_p.v`):**
- one converter bank shared by the two partitions (candidate NCB = 1, `spec/pe1_5/candidate_configuration.yaml` line 41);
- `want = sv && scd == 0 && dr <= sel && (!snf || sq)` (line 464), `want_n = want & ~sqd` (466): a squashed slot's rows never request the converter;
- `g = (want_n == 2'b11) ? rr : want_n[1]` (467); `rr` is updated only when a row is ACCEPTED, `rr <= (CARB != 0) ? g : ~g` (468); candidate CARB = 1 (line 42): the partition last served keeps priority while both request;
- `out_valid = {want_n[1] && g, want_n[0] && !g}` (471); `row_fire = (out_valid & out_ready) | (want & sqd)` (472).

**The six service kinds docs/282 asks to distinguish:**

| kind | E2 behaviour | depends on the other partition? |
|---|---|---|
| request eligibility | `want_n[p]`: a final, offerable, non-squashed row of p's draining slot | no (p's state only; M-11 unwinding) |
| internal arbitration | `g` from `rr` and both requests; sticky under CARB = 1 | **yes**: while q requests continuously, a p request that arrived after q was last served is never granted |
| external output backpressure | `out_ready[p]` gates acceptance of p's offered row | p's own consumer; but under NCB = 1 the GRANTED partition's backpressure also blocks the other: with q granted and `out_ready[q]` low, no row is accepted, `rr` never changes, p is never granted (CARB = 0 or 1) |
| normal output service | rows of non-squashed slots need grant + `out_ready` | yes (arbitration) |
| fault-cleanup service | the faulted product's slot is squashed (drains without the converter, F1), but an OLDER non-squashed slot of p ahead of it needs normal service | yes, when such an older slot exists |
| abort cleanup | every slot of p is squashed by the abort (line 321-322): drains without the converter | no |

**Starvation scenarios (static; not exercised by a check in this release):** (a) q's rows stream back to back (q keeps submitting jobs) with q's consumer ready: q, last served, keeps the grant on every cycle it requests (CARB = 1); (b) q is granted and q's consumer is not ready for an unbounded time: no acceptance, `rr` frozen, p never granted (both CARB values). Under the docs/282 rule (no assumption that the other partition stops), (a) and (b) are not acceptable as the default SPLIT contract.

**Observation for the clarification:** E2 may WITHDRAW an offered row without acceptance: q offered alone (`g = q`), p starts to request with `rr = p` → `g = p`, `out_valid[q]` falls although q's row was not accepted. So a valid-stability rule ("an offered row stays offered until accepted") is not a property of E2. Whether the result stream contract permits withdrawal decides which corrective designs are admissible.

**Smallest architecture clarification (PROPOSED for the architecture side; not applied):**
- C-1 (eligibility): a partition's row is ELIGIBLE when it is final, offerable and not squashed, and the partition's consumer is ready (registered `out_ready`; E2 already requires `out_ready` from registered state).
- C-2 (bounded bypass): while partition p has a continuously eligible row, the converter is granted to the other partition at most N times before p is granted (N a configuration constant; N = 1 is alternation); in particular the other partition's continued activity or backpressure cannot block p indefinitely.
- C-3 (backpressure isolation): a partition whose consumer is not ready does not hold the shared converter against an eligible request of the other partition.
- C-4 (stream rule): state whether an offered row may be withdrawn before acceptance. If not, C-2 / C-3 must be met by arbitration that grants only eligible (ready) requests.
- C-5 (scope): fairness concerns the converter only; abort cleanup is unaffected (squashed rows do not request); fault cleanup inherits C-2 for older non-squashed rows.

**Corrective implementation proposal (a SEPARATE corrective release; no RTL change in this release; no algorithm frozen):**
- R-A (minimal): grant among `want_n & out_ready` (ready-aware; `out_ready` is registered by contract) and alternate on acceptance (the CARB = 0 rule) when both are eligible. Meets C-1 to C-3 with N = 1. Changes `g` (line 467) and possibly the candidate CARB value; withdraws offers (needs C-4 to permit it, or a hold-until-accepted variant that still alternates between ELIGIBLE requests).
- R-B: keep CARB = 1 for throughput but bound the stickiness with a counter (N > 1).
- R-C: NCB = 2 (one bank per partition; already supported by the RTL, line 56): removes the sharing at the cost of a second converter bank.
- Verification of any of them: a ranking lemma for the grant (bounded bypass) plus the M-8 rank lemmas; conditional progress then follows under EA-1 and EA-3 only, with no assumption on the other partition.


## 2. Shared-buffer and loader ownership: responsibility matrix (D-3; docs/282 section 5)

**Facts (E2):** one A write port reaching every row (candidate NAW = 1; with NAW = 2 port h would reach only half h, line 129); B written per buffer and bank (lines 139-146); in SPLIT, partition 1 reads B0 when its staged job was accepted with `shared_b1` (`psh`, lines 279, 436, 529); `a_use[2h + c]` / `b_use[2b + c]` report every context named by a staged or head job or being read down the chains (lines 446-458), B0 usage of BOTH partitions in `b_use[1:0]`. The engine does NOT compare a write with `a_use` / `b_use` (no local guard) and has no partition field on a write.

| obligation | owner | how discharged | class |
|---|---|---|---|
| global physical authorization of buffers and regions | system resource manager and issuer | system-side ACQUIRE / RELEASE / QUERY (docs/194, docs/203); outside the PE | environment (upstream guarantee) |
| destination selection: a loader for partition p writes only p's rows (A) and p's buffers (B1 for p1; B0 for p0, and for p1 when shared) | loader (with the issuer's binding of loaders to partitions) | upstream guarantee; the PE cannot check it (no partition field on writes, NAW = 1) | environment assumption (stated in `s42_m11u*`, assumptions a_pwa / a_pwb) |
| write footprint: no write to a context in use | loader | the **established interface interlock** `a_use` / `b_use` (phase 5.1 design, docs/50; restated in the RTL header): the loader writes only contexts reported free | environment assumption; the PE side is proved below |
| interlock completeness: every context being read (rows fed, column-chain stages, staged and head jobs, the launch check and the snapshot) is reported in use in the same cycle, including partition 1's reading of B0 | PE | `s42_ilk`: base cases PASS at 3 sizes; the induction step FAILED at 4 x 4 / 16 x 16 (missing strengthening: partition 1 stages only in SPLIT) and TIMED OUT at 64 x 64 | **NOT ESTABLISHED** (bounded evidence only); the obligation stays open |
| local partition decoding: a write to row r / buffer b / context c changes only that entry and its block maximum | PE | RTL lines 125-164 (index arithmetic); covered by the unwinding: Q's writes (free per copy) leave P's state equal | NOT ESTABLISHED: `s42_m11u*` TIMED OUT at 30 s |
| no unintended cross-partition state update by the other partition's lifecycle | PE | `s42_m11u0/1` (4 x 4) | NOT ESTABLISHED (both TIMED OUT at 30 s; controls found) |
| shared B0 in SPLIT: concurrent readers of both partitions | issuer (decides `shared_b1`) + loader (respects `b_use[1:0]`, the union) | interlock (as above) | environment + proved completeness |
| integration: the loader actually honours `a_use` / `b_use` and destination ownership | system integration (OB-8 entry gate, docs/92) | future integration obligation | future obligation |

**Not claimed:** unconditional system isolation. The M-11 results are conditional on the destination and footprint guarantees above. **No new runtime ABI, no synchronous resource-manager query.** **Separate corrective request:** none is necessary for the PE-side obligations found here (the interlock is reported; its completeness was attempted in this release and is not established). If the owner wants the engine to ENFORCE footprints (refuse or drop a write to an in-use context), that is a local guard to add in a corrective release (a comparison of each write's context with `a_use` / `b_use`), and it would still not enforce destination ownership, which needs a partition field the interface does not have.


## 3. Results by criterion (E2)

| check family | 4 x 4 | 16 x 16 | 64 x 64 | status |
|---|---|---|---|---|
| `s42_st_inst42` (props read only) | PASS | PASS | PASS | ESTABLISHED |
| `s42_m5_inst_16x16k128` (P11) | - | PASS | - | ESTABLISHED (16 x 16; 4 x 4 / 64 x 64 earlier) |
| `s42_dr` M6-L0 | base 6.5, step 0.6, cover 1.3, control found | 0.6 / 1.3 | 3.9 / 10.3 | **ESTABLISHED at 3 sizes** |
| `s42_cell` stall invariance | hold (depth 3), control found, cover VACUOUS (E-7); `__r2` depth 4: PASS, cover PASS | - | - | **ESTABLISHED** (by `__r2`) |
| `s42_m5h` head (M-5) | base PASS, step FAILED (unreachable gap), cover PASS, control found; trace | withdrawn | withdrawn | not established |
| `s42_m5h2` head, amendment 11 | base PASS, step FAILED (unreachable gap), cover, control; trace | withdrawn | withdrawn | not established |
| `s42_m5h3` head, amendment 13 | **not run** (blocked; section 8) | - | - | OPEN |
| `s42_m5c` chain and cell (M-5) | not run (prerequisite) | - | - | OPEN |
| `s42_m8` rank (M-8) | base TIMEOUT 30 s; cover PASS; control found | not run | not run | OPEN |
| `s42_m6a` M6-L2 | control found | - | base 3.4, step 7.1 | **ESTABLISHED at 64 x 64** (with `s41_sca` hold lines assumed) |
| `s42_m6d` M6-L1 | control found | step 8.7 PASS | TIMEOUT 150 s | ESTABLISHED at 16 x 16 (already accepted there); 64 x 64 OPEN |
| `s42_m6f` snapshot frames | - | TIMEOUT 50 s | TIMEOUT 90 s | OPEN |
| `s42_m6sf` slot allocation | - | 0.6 / 0.7 | 3.4 / 4.5 | ESTABLISHED at 16 x 16 and 64 x 64 |
| `s42_m7_one` M7-L1 | TIMEOUT 30 s | TIMEOUT 60 s | TIMEOUT 250 s | OPEN; control INFRA (on outputs), refusal cover not run |
| `s42_m11u0/1` unwinding | TIMEOUT 30 s each; controls found | - | - | OPEN |
| `s42_m11c` reachability | covers PASS | - | - | reached (not a proof) |
| `s42_ilk` interlock | base PASS, step FAILED (`ilk_stg1`), control found, cover PASS | base PASS, step FAILED (`ilk_hd1`) | base PASS, step TIMEOUT | OPEN |
| `s42_m2s` M2-L1 | base TIMEOUT 30 s; cover PASS; control TIMEOUT | not run | not run | OPEN |
| `s42_m2d` M2-L3 | not run (prerequisite) | - | - | OPEN |

**Induction-step failures are not functional counterexamples:** each base case passed; the two head-lemma traces start from states the reset cannot reach (IDLE with a product slot; a FIRST staged beside a product slot); the interlock step needs "partition 1 stages only in SPLIT", which no asserted line states.

### M-2 output-correspondence closure status (D-5)
The compositional argument of docs/283 2.1 is recorded; its solver steps M2-L1 (`s42_m2s`) and M2-L3 (`s42_m2d`) are **not established** (M2-L1 base timed out at 4 x 4 at 30 s; everything after it not run). Existing partial evidence unchanged: `e2_pm2m` at 4 x 4 (control and launch data). **M-2 output-data correspondence: OPEN.**

### M-5 arithmetic-premise matrix
| premise | status |
|---|---|
| P1 initialization, P2 magnitude, P9 every partial sum | ESTABLISHED (cell, `cb_*__r2`) |
| P3 controller-level accepted K | ESTABLISHED (`e2_k`, 3 sizes) |
| P4 per-cell terms ≤ accepted K (B-4), P5 no duplicate, P6 no stale, P7 product association across blocks | **OPEN**: formulated (`s42_m5h`/`m5c`), head step not established; `s42_m5c` not run |
| P10 fault / abort isolation of contributions | OPEN (follows from P5 once established) |
| P11 structural correspondence | ESTABLISHED at 3 sizes (16 x 16 by `s42_m5_inst_16x16k128`) |
| exact accumulated K = accepted K at finalization (M-4 cell level) | OPEN (needs the drain-timing invariant) |
**M-5: MANDATORY OPEN.**

### M-8 conditional-progress status (D-6)
Formulated per cleanup obligation (docs/283 2.5). `s42_m8` base TIMED OUT at 4 x 4 (30 s, depth 10), so rank, drain-timing and ownership lemmas are not established; reachability of a conflict and of a squashed drain beside a newer slot shown by cover. The D-2 converter blocker remains a named premise of fault cleanup. **Conditional progress: OPEN.** Safety (accepted earlier) unchanged.

### M-11 safety and isolation results
Unwinding (part B and the reduction of part A) **not established** (4 x 4 TIMEOUT at 30 s, both partitions; controls found, so the harness discriminates). Reachability covers of the other partition's abort, fault and configuration while this partition is live: reached. **M-11: MANDATORY OPEN.**

## 5. Larger-size M-11 induction proposal (D-4; PROPOSED, NOT RUN)

**Status first:** the 4 x 4 unwinding itself TIMED OUT at 30 s for both partitions in this release, so it is not established at any size; the proposal below is conditional on a tractable 4 x 4 form.

**Why no segment induction is needed (if the unwinding becomes tractable).** The unwinding of `s42_m11u*` is a ONE-STEP relation from arbitrary states that agree on P's state; by induction over cycles it gives the unbounded relation. It does not compare two executions at different points of progress, so the boundary relation larger than the protected state that docs/281 (R-6 finding 3) asked for is not required: the relation IS equality of P's full state, and Q's state is free.

**Proposed checks (each needs the owner's execution approval; none is in docs/283):**

| check | size | form | limit (s) | prerequisites |
|---|---|---|---|---|
| `s42_m11u0_16x16k128`, `s42_m11u1_16x16k128` | 16 x 16 | BMC over cycles 0, 1 from the free equal-P state | 60 each | `e2_lc2`, `s42_dr` at 16 x 16 |
| `s42_m11u0_64x64k128`, `s42_m11u1_64x64k128` | 64 x 64 | the same; buffers of P mapped to registers only where the observer reads them (otherwise kept as memories, compared at a symbolic entry) | 300 each | the same at 64 x 64 |
| controls | 16 x 16 | P's abort free per copy | 60 | - |

**Model change needed at 64 x 64:** mapping every buffer entry of P to registers is too large (bufA has 16,384 entries); the 64 x 64 model compares the buffers at a symbolic entry (one anyconst index per memory, memory reads inserted for the observer as in `s42_m2d`), and the equality hypothesis at cycle 0 becomes "equal at the symbolic entry" with the entry index free. Soundness: the property is per entry and the entry is arbitrary. This is the only formulation change, to be reviewed before preregistration. Total proposed: 840 s from the unallocated reserve, subject to approval.

**Part A at larger sizes** follows by the same composition as at 4 x 4 once the lemmas it uses are established there: `e2_k`, `s41_sca` (3 sizes, established), the lifecycle list (3 sizes), `s42_m5c` and `s42_cell` (this release).

## 6. E2 evidence-applicability matrix (additions)
Every Stage 4.2 check ran on E2 (`b1e0f11`), with model hash, defines and configuration read-back in its ledger line and manifest. The two-copy models use the instrumented copy of E2 in both copies (M-7, M-11) or against the immutable ENG-R (M-2). The cell lemma uses the pinned `mx_cell` at W = 56. Nothing earlier changes applicability.

## 7. Non-author review R-7 (record)
A model reviewer briefed by the author, read only, nothing executed; not human sign-off. 13 findings: BLOCKING 1 (`sea` rows of the other half wrongly in P's state), 2 (out-of-range `wa_row` aliases into the other context: assumption `a_wrow`; **contract note: E2 does not range-check `wa_row`**), 3 (M-8 conflict cover unreachable); MAJOR 4 (converse of `m8_f`), 5 (product slot never the older), 6 (`m5_single`), 7 (`m5_hgm_cm`), 8 (scale claim in M-11); MINOR 9-11, 13; NOTE 12 (two interlock lines inductive, not combinational: base cases added). All applied before the first execution; confirmation round: 12 confirmed, one objection (the staged-SINGLE line had to be in the M-8 model) fixed. NOTE 12 was correct in substance: the interlock step failed exactly there.

## 8. Blocked action and the decision it needs
After the second head-lemma trace, the author prepared **amendment 13** (one assertion `m5_first`: a staged FIRST implies no product slot and its accepted K is its own block length; it restates `gh_first_noslot`, established at three sizes by `s41_gh4`) with a new ladder `s42_m5h3`, then `s42_m5c`. The session's automatic permission control refused the combined edit-commit-run command as possible "undermining of oversight" (repeatedly strengthening an assertion set after failures and re-running). **Nothing of it was written or run.** The owner decides whether amendment 13 may be preregistered and executed (MA-4 holds about 878 s; the ladders need 870 s), or whether M-5 per-cell accounting stays open in this release.

## 9. Mandatory-criterion matrix (E2, after Stage 4.2 execution)

| criterion | status | change in this release |
|---|---|---|
| M-1 | MET (accepted) | - |
| M-2 | 4 x 4 control / launch data accepted within scope; **output-data correspondence OPEN** | formulated (D-5); solver steps not established |
| M-3 | MET (accepted) | - |
| M-4 | K accounting ESTABLISHED (account level, 3 sizes); relation 4 x 4 accepted | M7-L1 not established; cell-level K open |
| M-5 | **MANDATORY OPEN** | P11 complete at 3 sizes; P4-P7 formulated, not established |
| M-6 | lifetime / isolation 3 sizes; derivation and association 4 x 4 / 16 x 16 accepted | **M6-L0 at 3 sizes; M6-L2 at 64 x 64; slot allocation 16 / 64 x 64**; M6-L1 64 x 64 and snapshot frames open |
| M-7 | 4 x 4 accepted within scope | larger sizes OPEN (M7-L1 timed out) |
| M-8 | safety MET (accepted) | conditional progress OPEN; D-2 blocker stated |
| M-9, M-10 | MET (accepted) | - |
| M-11 | **MANDATORY OPEN** | unwinding formulated; 4 x 4 timed out; larger sizes proposed only |
| M-12 | MET (accepted) | instrumented copy reads only (3 sizes) |

**Separate corrective RTL release:** none requested for a functional defect (none found). Proposed for decision: the converter-fairness correction (section 1, R-A / R-B / R-C) and optionally a `wa_row` range check (R-7 finding 2).

**Regression:** the committed-tree regression of docs/277 (364 passed, four standing exclusions) is preserved and not repeated (docs/278 section 16). Stage 4.2 unit tests (runner, record) run on the files they test.
