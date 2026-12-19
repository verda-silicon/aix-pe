# 283. PE-2 Stage 4.2 execution release: revised contract-decision record, formulations revision 3, model inventory and preregistration

Under the owner's decision docs/282 (execution release of the docs/281 section 3 allocation, subject to the contract decisions D-2 to D-6 as decided there). Candidate E2 = `b1e0f11` (`pe2/stage4/rtl/mx_stream_p.v`), unchanged. **This document is committed before any check it names is started**; each model was reviewed by a non-author reviewer before its first execution (section 7).

## 1. Revised contract-decision record

| decision (docs/282) | consequence for the Stage 4.2 plan |
|---|---|
| section 1: counter-level K accepted; per-cell accounting not claimed from it | M-5 gets its own per-cell lemma (2.2); the three accounting levels stay distinct in every matrix |
| section 2: 4,895 s approved; review before each first execution; reformulated models preregistered | this document; per-allocation caps in the runner = recorded use + approved seconds (section 5) |
| section 3: no equality of implementation-specific snapshots; no wall-clock alignment of aborts; strengthenings proved | M-2 relates the snapshots by a refinement mapping (2.1); M-11 needs no abort alignment (2.6); every strengthening is an assertion of the model that uses it |
| section 4 (D-2): sticky-converter starvation is a separate conditional-progress blocker | stated in docs/284 with the architecture clarification and a corrective proposal; not closed by any proof here; it is a named premise of M-8 fault cleanup |
| section 5 (D-3): responsibility matrix; assumptions separated from enforcement | docs/284; the M-11 model states the loader's destination ownership as its one environment assumption about writes (2.6) |
| section 6 (D-5): M-2 requires observable output-data correspondence | M-2 reformulated as a compositional output argument (2.1); the control-only plan of docs/281 is superseded |
| section 7: M-5 premises on E2, per-cell accounting | 2.2 |
| section 8 (D-4): M-11 parts A and B; larger sizes need a reviewed preregistered formulation | 2.6: one-step unwinding at 4 x 4 (part B; the reduction of part A); larger sizes PROPOSED only (docs/284), not run |
| section 9 (D-6): progress per cleanup obligation, no global quiescence | 2.5 |

## 2. Formulations, revision 3 (supersede docs/281 section 2 where they differ)

**Common.** Control abstraction `formal/pe2_pd/stubs.sv` (cells' data and the converter output free; the valid / first pipeline exact). The Stage 4 environment `formal/pe2_s4/fc_top_p.sv` (shape assumption NA-K; registered `out_ready`; operand write ports tied off; reset in cycle 0, free afterwards). Established lemmas are assumed only at sizes where they are established, named in `needs`: the lifecycle list (`e2_lc2`), the drain lemma (`s42_dr`), the head lemma (`s42_m5h`), the hold lines (`s41_sca`), M2-L1 (`s42_m2s`). New properties: `formal/pe2_s42/s42_props.vh`, included AFTER `engp_props.vh` in a second instrumented copy, so that no line of `engp_props.vh` moves. The 64 x 64 route T-b cut (`conflict` free) is kept where a property holds for any conflict, and NOT used for M-8 (which is about the conflict).

### 2.1 M-2: output-data correspondence (compositional)

**Theorem (single jobs; ENG-P with its product inputs at zero, against ENG-R; the same arbitrary initial operand data, references and block maxima).** In every cycle the two engines present the same acceptance / refusal decisions, status and fault outputs, the same rows in the same order with the same tags, and the same result data.

| step | content | evidence |
|---|---|---|
| G-ctl (M2-L1) | every control, status, refinement and output register / net equal | `s42_m2s` (new, 3 sizes); `e2_pm2m` at 4 x 4 (accepted) |
| G-mem | ea_max, rra, rrb, bufA, bufB0, bufB1 equal | BY CONSTRUCTION in `s42_m2s` / `s42_m2d`: u1 reads u0's copy; u1's rra / rrb write ports are removed and ASSERTED equal to u0's (`e_wport`); the other four have only constant-0 write enables in both engines (write-port audit at build) |
| operand association | the bundles and enables entering the array equal: a_h[i][0], v_h[i][0], f_h[i][0] of every row, b_v[0][j] and cut_w[j] of every column, en | `e_cin` in `s42_m2s` |
| local arithmetic, final accumulator state | both engines instantiate the pinned mx_cell; equal inputs and enables from the same reset state give equal cell state in every cycle (determinism of one module) | STR `e2_st_inst` (ENG-P, 4 x 4 / 64 x 64), `s42_m5_inst_16x16k128` (16 x 16, new); Stage 3 instance checks (ENG-R) |
| reference and scale association (M2-L3) | snapshot refinement mapping at a symbolic slot, row and column (a slot without references: ENG-R snapshot = ENG-P snapshot; a live reference-using slot: ENG-R snapshot = the references ENG-P reads live); for an offered row the converter scale of the column equal | `s42_m2d` (new, 3 sizes), G-ctl assumed |
| finalization, observable data | out_data = (column < sn) ? win2f32(acc of the offered row, scale, flags) : 0; the converter is the pinned win2f32 in both; its inputs are equal by the steps above | composition (no solver) |
| fault and completion status | lc_fail, abt_done, done, cfg_state, ready, st_refused, cf_ok / cf_refused: outputs of G-ctl | `s42_m2s` |
| contribution accounting | per-cell term count = index of the term within its job (M-5 lemma) | `s42_m5c` |

**Not required (docs/282 section 6):** equality of the snapshot memories (they are related, not equal); cycle-by-cycle equality of anything ENG-R does not have (products). **Distinctions kept:** accumulator tuple correctness (M-5 / M-4 cell level), established converter-domain correspondence (the W48 converter domain, Stage 3), Stage 5 full-width converter obligations (not touched).

### 2.2 M-5: per-cell accounting (premise B-4 of the approved W56 bound)

**Theorem.** For every cell (i, j) of E2, its term count since `first` (the counter of `cell_bound_p.sv`, defined on the cell's own enable, valid and first) equals the index, within its job's term sequence, of the last term it accumulated, and is at most 32,768. Hence premise B-4 (`a_terms` of `cb_base__r2` / `cb_ind__r2`) holds, and the bound |acc| ≤ 2^55 − 511 × 2^39 holds at every cell in every cycle.

- **`s42_m5h` (head, IND, per partition).** Ghosts: launched K of the current job (`g_lk`), the continuation offset of a CONT / LAST block (`g_off`), the last emitted index (`h_last`), the rows of the last launched job (`hgm`). Asserted: the head's term index = g_off + hk + 1; a block ends at g_lk; g_lk + staged K = accepted K while LIVE / FINAL; accepted K ≤ declared K ≤ 32,768 (restated); a CONT / LAST continues its product's index; g_lk ≤ 32,768; strengthenings from review R-7: a staged SINGLE only beside an IDLE product, and the rows ghost of a live product equals its committed shape.
- **`s42_m5c` (chain and cell, IND, symbolic cell; assumes `s42_m5h`).** Ghosts: per row-chain stage the index of its token (a bubble carries the last index before it) and the rows of the token's job; per position of the symbolic row the index of the token the cell processed last; the cell's term count. Asserted: a first term has index 1; consecutive positions differ by one for a valid non-first token and are equal across a bubble; the row input against position 0 (a job not covering the row is filtered out by the rows ghost); count = index of the last accumulated term; the B-4 implication `en && v_in && !first → count < 32768`. A mode change empties the chain (`mode_flush`): the ghosts are reset with it (verification-only assignments).
- **Premise matrix:** docs/284 section 3.
- **Not established here:** that a row is drained only after its last term has passed every cell of the row (exact accumulated K = accepted K at finalization). That is the M-4 cell-level equality; it remains open.

### 2.3 M-6 at the larger sizes

- **M6-L0 `s42_dr` (IND, 3 sizes).** dr < sm of the draining slot, sel < sm, 1 ≤ sm ≤ the partition's rows, pm within the rows, dr = 0 while counting down or not offerable, dr ≤ sel + 1, and the drain order of the two slots (the newer slot is valid only behind the draining one; the allocation pointer).
- **M6-L1 `s42_m6d`.** The derivation stated per converter column (one assertion per column instead of a selected symbolic column); a combinational property, proved by an induction step (free state, PD_RST_FREE: the reset state is reachable from any state, so no base case is needed); 16 x 16 and 64 x 64; control at 4 x 4 (offset 25 instead of 24).
- **M6-L2 `s42_m6a`.** The ghost copy equals the references while IN USE, with the established `s41_sca` hold lines ASSUMED at 64 x 64; control at 4 x 4: the ghost captures a DIFFERENT row's reference (R-6 finding 10).
- **M6-C** (composition, no solver): sc_assoc = sc_scale ∘ sc_ghost.
- **M6-L3 `s42_m6f` / `s42_m6sf`.** The four snapshot frame conditions (induction steps, 16 x 16 and 64 x 64) and the free-slot allocation (base and step).

### 2.4 M-7 at the larger sizes

**`s42_m7_one` (M7-L1).** Two copies of ENG-P in the SAME arbitrary state (no reset; the lifecycle list assumed in each), copy B with every refused or not-ready start, refused configuration action and refused acknowledgment removed (the masks of `rel_top.sv`, unchanged): after one transition every register is equal; the compared outputs are equal in both cycles. BMC over cycles 0 and 1 from the free state. With equal reset states this gives the two-run relation at that size by induction over cycles. Controls (4 x 4, 64 x 64): copy B also loses accepted configuration actions; it must fail on STATE. Refusal-class covers from reset at 16 x 16 on the Stage 4.1 relation model.

### 2.5 M-8: conditional progress per cleanup obligation (D-6)

**`s42_m8` (IND, 3 sizes; assumes `s42_dr`; never with the T-b cut).** Ghosts: per slot the rows its first term has passed (`fp`); per row-chain stage the slot of the token's job. Asserted:
- **drain timing:** a final row has been passed by its slot's first term; the newer wavefront never overtakes the older slot's final rows; the newer job owns only rows the older one has drained;
- **first terms and ownership:** a first term at a row is the first term of a valid slot whose wavefront is at that row; the ownership bit of every row is exactly the union of the two slots' owned rows;
- **strengthenings from review R-7:** a valid slot whose wavefront has not left its rows has its first term at the wavefront row (the converse of the first-term line); a live product's slot is never the older of two valid slots, with the staged-SINGLE line restated in this group (review R-7 confirmation round);
- **rank** of each squashed slot S = countdown + undrained rows + rows not yet final, of S and of the slot ahead of it: never increases; strictly decreases in every enabled cycle while the slots ahead are squashed; strictly decreases with every drained row;
- **a conflict never coincides with a squashed draining slot** (review R-7 finding 3: the conflicting row is final, and a squashed final row drains in that cycle without the grant, so the conflict condition is never raised against it; the assertion is kept as a safety line and the cover is replaced by a reachable conflict against a non-squashed slot and a squashed drain beside a newer slot);
- **no identity reuse:** the product slot pointer is unchanged while a cleanup (rpr or cln) is pending.

**Progress argument (paper, well-founded on the rank).** Abort cleanup: every slot ahead is squashed (an abort squashes all valid slots; later launches go behind S), so every cycle with `stall` low is an enabled cycle (no conflict can be raised against a squashed draining slot) and decreases the rank: EA-1 alone. Retirement clears `rpr` (lifecycle). Fault cleanup: a non-squashed older slot ahead needs `out_ready` (EA-3) and the converter grant: **under CARB = 1 the grant is the D-2 blocker** (docs/284 section 1). New work cannot extend the obligation: launches go behind S, slots are allocated only when free, the pointer is not reused. Not claimed: whole-partition quiescence; a latency bound; any cover as a proof.

### 2.6 M-11: partition independence (D-4)

**Part B and the reduction of part A: `s42_m11u0` / `s42_m11u1` (one-step unwinding, 4 x 4).** Two copies of ENG-P in SPLIT from two arbitrary states that agree on partition P's state (every register bit classified by the runner as P's, Q's, shared — mode, arbiter pointer — or the unused cut-row stage; the build is refused if any bit is unclassified; the B0 buffer counts as P's for both partitions because P = 1 may share it). P's inputs equal; a configuration action FOR P equal; writes into P's resources equal (A rows of P's half; B0; for P = 1 also B1); everything of Q free and independent per copy (product, abort, fault, acknowledgment, configuration, retirement, backpressure, stall); mode request 1; **P's out_valid assumed equal (P's grant schedule held fixed)**. Asserted: P's state equal after the transition and P's outputs equal (including the row index and tag of P's served row; P's out_valid is assumed equal, so its comparison is trivial; the converter scale of P's served row is not compared as an output, it is a function of P's compared state: snapshots, references, slot, drain pointer; B0 use `b_use[1:0]` is the union of both partitions and is not compared for P = 0). Review R-7 corrections: a slot's snapshot rows outside its partition's half are classified as unused (they are copied from the other half's block maxima at a launch and never read in SPLIT), and the loader writes rows of the array only (`a_wrow`: E2 does not range-check `wa_row`; a row ≥ R would write the other context; recorded as a contract note). The lifecycle list and `s42_dr` are assumed in each copy.

By induction over cycles: two executions with the same P input sequence and the same P grant schedule have equal P state and outputs forever, whatever Q does. That is part B (no lifecycle event of Q — abort, fault, acknowledgment, cleanup, retirement, reference mutation — reaches P's protected state; the only channel is the timing of P's converter grant), and it reduces part A to the single-partition question of grant-timing insensitivity.

**Part A (normal transaction non-interference at logical boundaries).** With the unwinding, P's boundary states under two activities of Q differ only through P's grant schedule. Grant timing changes when P's rows drain, never what P accumulates or emits: P's accounts change only by acceptance (`e2_k`), references only by accepted actions (`s41_sca`), the product state only at acceptance / launch / retirement (lifecycle), the row order and tags are fixed at launch, the per-cell terms are the job's terms by index (`s42_m5c`), and a stalled cell holds (`s42_cell`). This composition is recorded as an argument, **not as a solver result**; the bounded from-reset two-run `s42_m11_sched` of docs/281 was not built (deviation, section 6).

**Environment assumptions, explicit:** the loader writes P's resources only as part of P's sequence (destination ownership, D-3: loader / issuer); mode constant (a mode change is a boundary of both partitions); NA-K shapes. **Not used:** any assumption that Q stops submitting work; permanent blocking (the grant is held EQUAL, not withheld; no assumption restricts how often P is served). Converter progress is separate (docs/284 section 1).

**Larger sizes:** PROPOSED only (docs/284 section 5); no M-11 check at 16 x 16 or 64 x 64 is preregistered here.

### 2.7 Cell stall invariance (SA-1)

**`s42_cell`.** Two pinned mx_cell at W = 56 in the same arbitrary state (no reset). A takes the term x in cycle 0 and is disabled in cycle 1; B is disabled in cycle 0 and takes the same x in cycle 1. Asserted: a disabled cycle changes no register (from the arbitrary state); after the two cycles A and B are in the same state. With the cell's determinism this gives, by induction over enabled cycles, that schedules presenting the same enabled inputs leave the cell in the same state.

## 3. Model inventory (as reviewed, section 7)

| model | files | defines | named assumptions | asserts / covers at 4 x 4 | note |
|---|---|---|---|---|---|
| g42:dr | fc_top_p.sv, instrumented ENG-P (engp_props.vh + s42_props.vh), stubs.sv | S4_ANY PD_RST_FREE S42_DR | a_reset a_shape0 a_shape1 a_ixr a_ixc | 28 / 4 | lifecycle list assumed (62) |
| g42:m5h | same | ... S42_M5H | same | 28 / 4 | |
| g42:m5c | same | ... S42_M5C S42_M5H_A | + a_i42 a_j42 | 37 / 1 | head lemma assumed (28) |
| g42:m8 | same | ... S42_M8 S42_DR_A | same as dr | 46 / 6 | no cut at 64 x 64; drain lemma assumed (28) |
| g42:m6a | same | ... S42_M6A | same | 2 / 2 | hold lines assumed (4) |
| g42:m6d | same | ... S42_M6D S42_DR_A | same | 8 / 2 | per column |
| g42:m6f, g42:m6sf | same | ... S42_M6F / S42_M6SF | same | 8 / 0, 2 / 2 | |
| g42:m11c | same | ... S42_M11C | same | 0 / 6 | reachability only |
| g42:ilk | same | ... S42_ILK | same | r + 3c + 5 / 1 | D-3 interlock completeness; inductive (base and step) |
| rel1 | rel1_top.sv, obs1.sv, 2 instrumented ENG-P | S4_ANY | a_shape0 a_shape1, a_seq, a_ixr / a_ixc per copy | 2 / 0 | every register bit compared (classification, refusal on any unclassified bit) |
| m11u0, m11u1 | m11u_top.sv, m11u_obs.sv, 2 instrumented ENG-P | S4_ANY S42_DR_A | a_shape*, a_split, a_pin, a_pcf, a_pwa, a_pwb, a_wrow, a_peq, a_grant, a_ixr / a_ixc per copy | 2 / 1 | P state 1,440 / 2,117 bits at 4 x 4 |
| m2s | pm2_top.sv, pm2s_obs.sv, ENG-R, instrumented ENG-P | S4_ANY | a_reset a_shape0 a_shape1 a_init_data, a_ixr a_ixc | 11 / 2 | shared memories; write-port audit |
| m2d | same | S4_ANY S42_PM2D | + the 11 M2-L1 lines assumed, a_r a_c | 3 / 1 | snapshot reads inserted at symbolic addresses |
| cell42 | cell_stall.sv, pinned mx_cell | - | a_rst a_eq a_sched | 3 / 1 | |

Controls (each a model differing from its plain model, refused at preflight if identical): `S42_CANARY` adds the group's false assertion (dr, m5h, m5c, m8, cell), replaces the derivation offset (m6d), makes the ghost capture another row (m6a), removes accepted configuration actions from copy B (rel1), claims the OTHER context in use (ilk), frees P's abort in one copy (m11u), adds a false snapshot equality (m2d) or a false completion assertion (m2s). A control is FOUND only if every failed assertion is the control's own (and, for rel1, includes the state equality).

## 4. Allocation (revision 3) and preregistered checks

All 87 checks (with amendment E-7) are in `results/pe2_s4/plan_formal_s42.json` (generated by `tools/pe2_s42_formal.py plan`). Per allocation:

| allocation | approved (docs/282) | planned here | checks |
|---|---|---|---|
| MA-1 | 1,005 | 1,005 | s42_m2s (8), s42_m2d (7) |
| MA-2 | 350 | 350 | s42_dr (8) |
| MA-3 | 490 | 490 | s42_m7_one (3), controls (2), refusal cover (1) |
| MA-4 | 940 | 870 | s42_m5h (8), s42_m5c (8); s42_m5_inst_16x16k128 is MA-9 |
| MA-5 | 290 | 290 | s42_m6a (3) |
| MA-6 | 510 | 510 | s42_m6d (3), s42_m6f (2), s42_m6sf (4) |
| MA-7 | 650 | 650 | s42_m8 (8) |
| MA-8 | 420 | 320 | s42_m11u0/1 (2 + 2 controls), s42_m11c (1), s42_ilk (base and step at 3 sizes, control, cover) |
| SA-1 | 240 | 240 | s42_cell (bmc, control, cover; two reformulations, section 8) |
| MA-9 | 0 | 0 | s42_st_inst42 (3 sizes), s42_m5_inst_16x16k128 |
| **total** | **4,895** | **4,725** | |

The 170 approved seconds not planned (MA-4 70, MA-8 100) are not used by this release. Nothing is planned against the unallocated reserve (3,048.2 s). 300 s per check at most; the runner's caps are the recorded use at preregistration plus the approved seconds per allocation.

**Order:** structural checks; the drain lemma and the head lemma (prerequisites); every 4 x 4 rung with its control; 16 x 16; 64 x 64. **Stop rules (policy 2, obligation-scoped):** a check's timeout or functional failure stops only the checks that need it; an infrastructure failure, a control that is not found or a vacuous cover stops the batch; **a functional counterexample on E2 stops all further execution: it is preserved and a separate corrective release is requested**; no automatic retry; a reformulation is a new name committed before it starts.

## 5. Applicability

Every new check runs on E2 (`b1e0f11`, sha `aced694c…`). The two-copy models instantiate the instrumented copy of E2 in both copies (M-7, M-11) or against ENG-R (M-2). The candidate parameters are read back from each model's own elaboration and checked against the candidate through the Stage 3 parameter map before the solver starts (as for every Stage 4 model).

## 6. Deviations recorded before execution

1. **Unledgered structural invocation.** While developing `s42_st_inst42`, its comparison function was invoked once outside the runner (no solver; not in the ledger). It showed a difference caused by naming only (a register renamed after an alias wire of the new property file). The check was changed before preregistration to remove the formal cells before comparing (the comparison then shows that nothing of the property files drives the engine). The ledgered result is the only result.
2. **`s42_m11_sched` not built.** The bounded from-reset two-run of docs/281 is replaced by the one-step unwinding (unbounded, both partitions, every Q behaviour) and the composition of 2.6. The seconds stay unused in MA-8.
3. **`s42_m2_mem` / `s42_m2_snap` of docs/281 replaced** by the shared-memory construction (G-mem by construction, write ports compared) and `s42_m2d` (the snapshot refinement mapping with the converter-scale target), as D-5 requires.

## 7. Non-author review of the models before their first execution

Review R-7 (a model reviewer briefed by the author; read only; nothing executed; not human sign-off): 13 findings, three BLOCKING (two false M-11 counterexamples, one vacuous M-8 cover), four MAJOR strengthenings or claim corrections, five MINOR, one NOTE. All dispositions were applied before any check started; the full record is docs/284 section 7. The disposition changes were checked by the reviewer before execution: 12 confirmed; one objection (the M-8 product-slot line needs the staged-SINGLE line in the same model) was fixed by restating that line in the M-8 group.

## 8. Amendment E-7 (committed after the first checks, before any check it changes)

**Erratum E-7 (author's harness defect).** A clocked immediate assertion (`always @(posedge clk) ... assert`) is checked by the solver one step AFTER the cycle whose values it reads (the cell control, written for cycle 1, failed in solver step 2). Consequences:
- `s42_cell_bmc` (depth 3, PASS) checked `s_hold` (cycle 1) but NOT `s_shift` / `s_acc` (cycle 2, read in step 3): it establishes the hold lemma only. `s42_cell_cover` (depth 3) was correctly classified VACUOUS for the same reason and stopped the SA-1 batch.
- The two-copy checks that assert in cycle 1 (`s42_m7_*`, `s42_m11u*`) would have checked only cycle 0 at depth 2. None had started: their depth is changed to 3 before their start.
- The single-engine groups are not affected (uniform k-induction; their base depths ≥ 4; the earlier Stage 4 groups have the same form).

**Reformulations (new names):** `s42_cell_bmc__r2` (depth 4, 30 s, needs the control) and `s42_cell_cover__r2` (depth 4, 30 s), within SA-1 (240 approved; 240 planned with these). The plan grows to 87 checks, 4,725 s.

## 9. Amendment 10: diagnostic of the head-lemma step

`s42_m5h_ind_4x4k4` FAILED on `m5_hgm_cm` (the review R-7 strengthening; base case PASS at depth 10). Preregistered: `s42_m5h_ind_4x4k4__trace` (MA-4, 30 s), the identical model and depth with the counterexample written (`expect` NEGATIVE). A diagnosis, never evidence. A reformulation, if the trace shows a missing strengthening, is a new name committed before it starts.

## 10. Amendment 11: head lemma reformulated

**Trace diagnosis (`s42_m5h_ind_4x4k4__trace`, 0.4 s):** the step started from an unreachable state in which partition 0's product is IDLE while it still records a (squashed) product slot; a FIRST accepted from there makes the product LIVE with that stale slot, so the rows ghost need not equal the committed shape. The lifecycle list does not exclude IDLE with a product slot; the ghost group of Stage 4.1 does (`gh_idle_noslot`, established at three sizes by `s41_gh4`).

**Reformulation:** the line `ps != IDLE || !pslv` is restated in the head group and ASSERTED there (`m5_idle_noslot`). New ladder `s42_m5h2` (base, step, cover, control at 4 x 4; base and step at 16 x 16 and 64 x 64; the limits of `s42_m5h`). The four started `s42_m5h` checks stay as records of the earlier model (`s42_m5h_ind_4x4k4` FAILED as an induction step: an unreachable-state gap, not a reachable counterexample: its base case at depth 10 PASSED); its four larger-size checks never started and are withdrawn. `s42_m5c` now needs `s42_m5h2` and assumes the head group with the new line. MA-4 then plans 32.7 s spent + 870 s = 902.7 s of 940.

## 11. Amendment 12: diagnostic of the reformulated head-lemma step

`s42_m5h2_ind_4x4k4` FAILED on `m5_acct` (base PASS at depth 10; cover reached; control found). Preregistered: `s42_m5h2_ind_4x4k4__trace` (MA-4, 30 s), identical model and depth with the counterexample written; never evidence.
