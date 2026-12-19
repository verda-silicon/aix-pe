# 272. PE-2 Stage 4: preregistration of the formal and structural campaign

> Status: **PREREGISTRATION, committed before the first solver attempt and before the first recorded structural check of Stage 4** (owner, docs/267 sections 8, 11). Contract S4C r3 (docs/268); matrix docs/269; simulation record docs/271 and `results/pe2_s4/sim_ledger.jsonl`. Engine ENG-P sha256 `661e1eea...39ded5a` (commit `b2047b0`, unchanged since). **The plan is data: `tools/pe2_s4_formal.py plan` -> `results/pe2_s4/plan_formal.json` (61 checks).** Harness: `formal/pe2_s4/` (`fc_top_p.sv`, `engp_props.vh`, `cell_bound_p.sv`, `ctl_top_p.sv`, `pm1_top.sv`, `pm2_top.sv`, `pm_obs.sv`) and the unchanged Stage 3 abstraction `formal/pe2_pd/stubs.sv`, `cell_ctl.vh`, `formal/pe2_fc/stubs_leaf.sv`. **A non-author review of properties, assumptions and harness is required before the first solver attempt (docs/267 section 11); its record and the changes it causes are committed as an amendment of this document before execution.**

## 1. Deviation recorded before execution

While writing the model builders I executed the four 4 x 4 STRUCTURAL comparisons (negative control, abstraction correspondence, converter connectivity, instrumented copy) by calling the comparison function directly, outside the ledger. No solver was involved. Results: the negative control found its difference (`dut.rr`); the other three equal. **These executions are not evidence and are not counted as results; the preregistered names `st_*` are run under the ledger.** No other check was executed. Model builds (Yosys elaborations) were made for every 4 x 4 model and are recorded in `results/pe2_s4/builds.jsonl`.

## 2. Checks, allocations, routes

| allocation (solver-s) | group, criterion | checks |
|---|---|---|
| MA-1 (2,520; planned 1,980) | product machines: **pm1** ENG-P with every refinement and product input at zero against the pinned existing engine (M-1); **pm2** ENG-P with product inputs at zero against ENG-R, refinement inputs free and shared (M-2) | per machine: base, step, cover, negative control at 4 x 4; base and step at 16 x 16 and at 64 x 64 (route T-a: direct) |
| MA-2 (760; 650) | **lc** lifecycle: reference configuration against work and slots; product state against staging and slots; legal transitions; no row of the product and no completion before FINAL; a reference-using row only while protected (M-3, M-9 partly, LT-2, LT-3) | base, step, cover, control at 4 x 4; base, step at 16 x 16; base, step at 64 x 64 |
| MA-3 (750; 650) | **k** K accounting: the acceptance conditions restated in 32-bit arithmetic for FIRST, CONT, LAST, SINGLE; the chain 1 <= KA <= KT <= 32,768; KA = KT exactly when FINAL; KA, KT and the tag move only at acceptance (M-4 partly, B-5, B-6, B-9) | as lc; needs lc's step at the same size |
| MA-4 (1,040; 120) | **cb** the cell bound to 32,768 terms at W 56 on the pinned cell (M-5 premise B-1) | base, step, cover, control |
| MA-6 (1,050; 650) | **sc** reference lifetime and scale association: reference values unchanged while protected or while an error is held, marks unchanged while protected; a reference changes only by its own accepted WRITE; the snapshot of a slot changes only at a launch of work without references into that slot, which must be free; a ghost of the references at acceptance equals them while protected; the scale of an offered reference-using row equals stored reference + stored reference - 268 - S, and equals the ghost's (M-6) | as lc; needs lc's step |
| MA-7 (1,440; 650) | **fl** failed launch and held error: nothing accepted in ERROR; the mode changes only with every product IDLE; acknowledgment accepted exactly in ERROR; the state after a failed launch (configuration EMPTY, marks cleared, block dropped, indication; ERROR for a product block; unchanged product state for a standalone job); no slot or head activity created; ERROR left only to IDLE and only by a completed cleanup; without a cleanup request it is held; a cleanup request squashes the product's slot (M-8 partly) | as lc; needs lc's step |
| MA-9 (structural, cost 0) | **st** abstraction correspondence of ENG-P: negative control; control closure of real cells and converters equal to that of the abstraction and W 56 equal to W 48 (ref); converter inputs from their column's accumulators only, cell chain, W 48 = W 56 (xc); the instrumented copy leaves the closure unchanged (inst) (M-12) | neg at 4 x 4; ref and xc at 4 x 4, 16 x 16, 64 x 64; inst at 4 x 4 and 64 x 64 |
| SA-1, DG | not planned now; the diagnostic reserve is used only under docs/260 section 2.4 by a committed amendment after a timeout | - |

Order: MA-4, MA-9, MA-2, then MA-3, MA-6, MA-7, then MA-1. One batch per allocation. Size ladder: a 16 x 16 check needs the 4 x 4 step; a 64 x 64 check needs the 16 x 16 step (`needs` in the plan).

## 3. Limits and the one exception

Default 300 s per check; every check of the plan is at or below 300 s except **`pm1_ind_64x64k128`, 600 s.** Property-specific justification: it is the same property kind as the Stage 3 check `f1_eq_ind_64x64k128` (product machine of the existing engine against a refined engine tied off, same abstraction, same comparison recipe, same size), which COMPLETED in 396.8 s; the model here is that machine with ENG-P in place of ENG-R and about 150 more register bits held at zero. `pm2_ind_64x64k128` has no completed precedent of its kind and stays at 300 s.

## 4. Assumptions, abstraction and soundness

| item | where | standing |
|---|---|---|
| a_reset | every model | reset in the first cycle; free afterwards (PD_RST_FREE) in the property models |
| a_shape0, a_shape1 | every engine model | legal shapes at a start: NA-K, IO-K OPEN. With it, the illegal-length refusal of AM-3 is outside these models (it is covered by simulation, P-K) |
| a_ixr, a_ixc | property models | the symbolic row and column index in range |
| a_init_data | pm2 (in pm1 present and trivial: both data groups are empty) | the two engines start from the same arbitrary data in the block-maximum and reference registers (cycle 0 only); equality afterwards is ASSERTED (e_data), not assumed |
| lifecycle list (56 lines, `S4_L`) | asserted in lc; ASSUMED in k, sc, fl at the same size and cut | assume-guarantee: used only after lc's base and step are established at that size (`needs`); lc itself assumes nothing but the environment |
| cell and converter abstraction | property models, pm1, pm2 | `stubs.sv`: valid / first pipeline kept, data free; correspondence to the real cells and converters is MA-9 (STR) at the same size |
| cut point `conflict` | property models at 64 x 64 (route T-b) | a free input replacing the row-conflict stall: an over-approximation (the engine with the stall is one behaviour of the cut model); non-vacuity of the cut model is not shown by a cut-model cover; the uncut witness is the 4 x 4 cover and the 64 x 64 simulation runs of docs/271 |
| cell bound a_terms | cb | at most 32,768 terms between two `first`: premise B-4, an engine obligation, ASSUMED here |

## 5. What this campaign does NOT plan, stated before it runs (docs/267 section 8: the exact deficit)

| required evidence (docs/259, docs/269) | criterion | consequence |
|---|---|---|
| REL two-run: a refused or not-ready start leaves the next state as without it | M-4, **M-7** | not planned: M-7 is supported by simulation only and will be reported NOT MET by its required type |
| KC as a ghost; KI-1 to KI-6 as IND | M-4 | not planned: the one-counter mechanism's conditions are not proved; M-4 partly met |
| term count at a cell <= KA (IND) and the composition | **M-5** | not planned: only premise B-1 (cell) and the K-chain premises B-5, B-6, B-9; M-5 will be reported NOT MET |
| ghost count: released exactly once per product | M-8 | not planned |
| ghost history of a completion | M-9 | partly: no row and no completion of the product before FINAL; FINAL only with KA = KT and from a launched LAST |
| REL two-run partition independence | **M-11** | not planned: STR (per-partition state) through MA-9 is partial; DIF (P-S, P-X) only; M-11 will be reported NOT MET by its required type |
| cover at 16 x 16 | routes T-b | not planned; the 4 x 4 covers and the 64 x 64 simulation runs are the witnesses |

Planned solver limits: 4,700 of the 8,890 mandatory solver-seconds; nothing is moved between allocations.

## 6. Pass criterion of a check

As the shared policy (`tools/pe2_exec.py` policy 2): base and step PASS; a cover PASSES only with every cover reached; a negative control PASSES only when the solver fails exactly the deliberately false assertion (tag `[p_canary]`); a structural check PASSES when the compared closures are equal and well formed, its negative control when they differ. A timeout or a failure is final for that name; a reformulation is a new name in a committed amendment.

## 7. Amendment 1: non-author review of properties, assumptions and harness (before any solver attempt), and what it changed

| | |
|---|---|
| reviewer | a separate agent instance that wrote none of the harness; briefed by the author; reading only. **Same model family as the author; not independent toolchain verification; not human sign-off** |
| not checked (its statement) | the structural closure tools; result parsing in the runner and policy; the read-back; Yosys naming of the product registers against the classification patterns; whether depth 10 covers step 10; solver runtimes; the real cell and converter numerics beyond the cell bound |

| # | finding (its ranking) | disposition |
|---|---|---|
| 1 | **BLOCKING: an RTL defect of ENG-P.** An acknowledgment or abort presented in the cycle in which the faulted product's squashed slot retires set the cleanup flag again: the product state went to IDLE with the flag set (or stayed in ERROR with it set and no slot), after which acknowledgments were accepted and had no effect. A second path: an abort of a LIVE or FINAL product left the product-slot flag set on the aborted slot. The lifecycle property `p_cleanup` is false of that engine, and `fl_squash` too | **FIXED in the RTL** by a separate functional commit (`d3c2d56`; ENG-P sha256 `339281682e9b94afa6abedeb60dfe64004628cbb431f0168802ab828e785ba57`): in the retirement cycle the retirement decides; an abort out of LIVE or FINAL releases the product's slot. **Every result of the simulation campaign is on the EARLIER engine (`661e1eea...`)**; the repetition within the remaining contingency is the amendment of docs/271 committed with this one. No simulation case had exercised the same-cycle race (none failed on it) |
| 2 | BLOCKING: the scale properties compared a truncated row index and nothing bounded the drain pointer: not inductive | FIXED: full-width index, the row must exist in the partition; three strengthening lines (rows of a slot within the partition and the row-final counter below them; the drain pointer below the slot's rows, zero when the slot is empty). The sc model now has 16 assertions per partition |
| 3 | BLOCKING: the product-machine cover `d0 && d1` is unreachable with one converter bank | FIXED: `d0` |
| 4 | MAJOR: the plan let a group's base checks run before the lifecycle list they assume was established | FIXED: every check of k, sc, fl needs `lc_base` and `lc_ind` at its size |
| 5 | MINOR: `$past` of indexed memory reads | FIXED: read through wires |
| 6 | MINOR: two K assertions were tautologies of the assumed list | REMOVED (14 per partition) |
| 7 | NOTE: under a_shape the block-length conjuncts are implied by the environment | recorded: no evidence for AM-3 comes from these models (section 4) |
| 8 | NOTE: a redundant conjunct | removed |
| 9 | NOTE: two wordings of this document | corrected (sections 2, 4) |
| 10, 11 | NOTES: the stale slot flag (the second path of finding 1); the scale property reads bank A only, correct for one converter bank (the candidate) | 10 fixed with 1; 11 recorded |

All models of the 4 x 4 rung rebuilt and audited after these changes (counts: lc 72 / 5 / 6; k 28 / 61 / 6; sc 32 / 61 / 4; fl 22 / 61 / 4; product machines 9 / 4 / 2). **The review found a real design defect before any solver time was spent; the harness changes after it have not been reviewed again.**


## 8. Amendment 2 (after the first batches; committed before any further attempt)

First results (ledger `results/pe2_s4/formal_ledger.jsonl`): structural correspondence, 9 of 9 as required (the negative control found its difference; abstraction, converter connectivity and instrumented copy equal at 4 x 4, 16 x 16 and 64 x 64); lifecycle base and step ESTABLISHED at 4 x 4; cell-bound cover reached and its negative control found; product-machine bases PASS at 4 x 4 and negative controls found. Then:

| result | cause | amendment |
|---|---|---|
| `lc_cover_4x4k4` classified **VACUOUS**, which stopped the MA-2 batch | **runner defect:** reached covers were counted by source line; the two partitions' covers share the line, so 3 names were counted against 6 covers. The solver's own log (kept beside the model) shows all six reached and "Status: PASSED". **The recorded class stays VACUOUS** | covers are now counted by cover cell; the cover is run again as `lc_cover_4x4k4__r2` |
| MA-3, MA-6, MA-7: preflight refused each batch, nothing started | their 16 x 16 and 64 x 64 checks need lifecycle results that the stopped batch had not produced | batches are now ONE PER ALLOCATION AND SIZE RUNG, so that the 4 x 4 checks are not held by the larger rungs |
| `pm1_ind_4x4k4`, `pm2_ind_4x4k4` **FAILED** (DUT_FAILURE) | the step was preregistered at depth 1, which gives the induction no hypothesis: **the same mistake was recorded in Stage 3 (amendment S3-A1) and I repeated it; the non-author review did not catch it either.** The failure says nothing about equality | `pm*_ind_4x4k4__r2` at depth 2; the not-yet-started 16 x 16 and 64 x 64 steps at depth 2 |
| `cb_base` **TIMEOUT** at 30 s (depth 6) | not established; the step was also preregistered at depth 1 | `cb_base__r2` at depth 2 (the base case a depth-2 step needs), 100 s; `cb_ind__r2` at depth 2, 100 s. **This is a reformulation after a timeout; the limit is not justified by the timeout but by the depth change** |

No property text, assumption or acceptance criterion is changed by this amendment. The failed and timed-out names stay as classified.

## 9. Amendment 3 (committed before the attempts it governs)

The MA-1 batches at 16 x 16 and 64 x 64 held the checks of BOTH product machines; the preflight refused each whole batch because pm2's 4 x 4 step had FAILED (`pm2_ind_4x4k4__r2`, assertion `e_data`). Batches of MA-1 are now one per size rung AND machine, so that pm1's remaining checks (`pm1_base_16x16k128`, `pm1_ind_16x16k128`, `pm1_base_64x64k128`, `pm1_ind_64x64k128` at its preregistered 600 s) can run. Nothing else changes. **No reformulation of the timed-out scale-association checks (`sc_base_4x4k4`, `sc_cover_4x4k4`, `sc_canary_4x4k4`) and none of the failed pm2 step is made in this campaign: neither cause has been analysed, and a reformulation chosen without analysis is what cost Stage 3 its timeouts.**

