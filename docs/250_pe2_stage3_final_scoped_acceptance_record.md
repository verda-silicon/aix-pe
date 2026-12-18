# 250. PE-2 Stage 3: FINAL SCOPED-ACCEPTANCE RECORD

> Status: **FINAL RECORD of Stage 3** under the owner's decision docs/249. The disposition, the acceptances and the two limitations are the owner's; the reconciliation of section 4 is the implementer's determination, made as docs/249 section 3 instructs. Nothing was elaborated, simulated, solved or synthesized to write this record. **Stage 3 execution is closed.** No original acceptance criterion and no preregistration is rewritten.

## 1. Disposition

**STAGE 3 ACCEPTED WITHIN THE APPROVED ISOLATED SINGLE-JOB CONTRACT AND EXPLICIT ASSUMPTIONS, WITH TWO RECORDED FORMAL VERIFICATION LIMITATIONS.**

Stage 3 scoped acceptance is APPROVED (owner, docs/249 section 1). **Unconditional verification closure is not claimed.** Architecture A remains normative. W 48 remains the production default. B56/S24 remains the selected implementation direction; B64/S32 the numerical reserve. Normative adoption of Architecture B is not authorized.

## 2. What is accepted, each within its demonstrated scope

| accepted | evidence | scope and conditions that belong to it |
|---|---|---|
| isolated refined-engine RTL | `pe2/stage3/rtl/mx_stream_r.v`, sha256 `2cd7c9f3...1456c`, unchanged since its commit `e7e330d` (relocated, docs/232) | one file nothing instantiates outside verification; no production default changed |
| historical tied-off compatibility | 60 runs equal to the immutable Stage 1 and Stage 2 records, cycle for cycle (docs/228) | configuration H; W 48 and W 56 |
| actual-candidate tied-off compatibility | 42 runs; the pinned bench supports the candidate configuration unmodified | configuration C; four runs at the exact `CANDIDATE` label |
| reference-configuration simulation | 28 directed cases | 8 x 8; W 56 |
| reference-enabled numerical simulation | 1,295 jobs bit-identical to pe2-n2.0 | conditional on NA-A; accumulator values inside the 48-bit converter domain |
| tied-off control equivalence | product machine, base and step at 4 x 4, 16 x 16, 64 x 64 | on the control abstraction |
| concrete-engine abstraction correspondence | `c_ref_*`, `c_xc_*`, `c_inst_jl_*` (docs/241 section 3) | structural, one tool's netlist; the compared cone excludes the scale snapshots, `ebase`, the chain flags and the cells' own registers |
| A-8 concrete-engine composition | section 5 | 4 x 4 and 64 x 64, W 56, single job, NA-K |
| W 48 cell bound | base (docs/247) and step (docs/228) | the cell alone |
| reference-configuration and launch-gate properties | Q-1 to Q-7 inductive at 4 x 4, 16 x 16, 64 x 64 (64 x 64 by reformulation; the monolithic inductions TIMEOUT, preserved) | control abstraction; two cut points at 64 x 64; `CANDIDATE-REDUCED(W)` |
| abort-specific safety properties | group AB at 64 x 64; Q-5; F-5 | section 7 |
| scoped source-relocation reproducibility | three smoke executions equal to their historical records | not campaign reproducibility; one declared monitor difference |
| execution-infrastructure corrections | fail-fast policy (docs/231), dependency-aware stopping (docs/244), 19 mock-process self-tests | within what the self-tests show |
| non-author reviews | docs/240; docs/245 section 7 | same model family; briefed by the author; reading only; **not independent toolchain verification, not human sign-off** |

**Assumptions and restrictions preserved with every item:** legal shape at start (NA-K; **IO-K OPEN**); correct association of references with operands (NA-A; **the binding chain is not established**); the operand-load protocol (NA-L); converter evidence only in the sign-extended 48-bit domain; one job per accumulation; W 56 formal models labelled `CANDIDATE-REDUCED(W)`, never the exact candidate; one toolchain.

## 3. The two recorded formal verification limitations

| id | obligation | status | what exists | what does not |
|---|---|---|---|---|
| **VL-1** | **scale snapshot**: the output scale of a reference-using job is formed from the committed references captured for that job | **NOT ESTABLISHED** | property written and reviewed twice; base case ESTABLISHED within reset scope (`ss_base_64x64k128`) | inductive step TIMEOUT; cover TIMEOUT; negative control TIMEOUT. **No formal non-vacuity is established.** Simulation conformance (1,295 jobs) exists and **is not a substitute** |
| **VL-2** | **failed-launch lifecycle**: after a failed launch check the configuration is EMPTY, marks cleared, no slot, no head activity, no scale captured | **NOT ESTABLISHED** | both base cases ESTABLISHED (`fl_base`, `fl2_base`); nothing staged, no slot became valid, no head activity started (F-5 `q8_bad`, base and step at three sizes); the indication (`q7_fail`); five directed simulation cases | both inductive steps TIMEOUT (`fl_ind` 240 s, `fl2_ind` 300 s); no cover, no negative control for the group. **The complete failed-launch transition is not formally established** |

| about the timeouts | |
|---|---|
| cause | **NOT ESTABLISHED** for any of them |
| the launch-comparison hypothesis (docs/241) | **not supported**: the reformulated attempt with the comparison cut timed out again |
| symbolic-index reads of the scale memories | an **observed common feature** of the timed-out checks; **not an established root cause** |
| further Stage 3 solver execution | none authorized; all unused budgets expired |

The approved post-acceptance fault semantics stand as the REQUIREMENT (docs/237 section 2; docs/249 section 4): drop the failed job before arithmetic; affected configuration to EMPTY; validity and completeness state cleared; no arithmetic side effect attributable to the failed job; no successful result publication attributable to it; a new legal committed configuration before the next reference-enabled execution; an earlier independent job may legitimately complete. Pre-acceptance refusal (no effect) stays distinct from post-acceptance fault.

## 4. Reconciliation: the original acceptance criterion and the preregistered proof-plan item (scale snapshot)

Texts as committed; neither is changed.

| source | text | what it is |
|---|---|---|
| docs/226 section 6, criterion **A-7** | "no negative deficit reaches a cell: in every reference-enabled simulation a monitor asserts, at every term of a reference-using job, that the reference is at least the element's effective exponent; **the launch gate itself is proved**"; evidence column: "monitor in S-B, S-C, S-D; **F-3**. Data-level soundness is by simulation and argument, not by proof" | a MANDATORY criterion ("Stage acceptance needs A-1 to A-8") |
| docs/226 section 6, criterion A-5 | conformance of every result row with pe2-n2.0 for the same references; evidence S-B, S-C | mandatory; **by simulation**; this is where the output scale of a reference-using job is exercised |
| docs/227 section 4, row 4, obligation **F-3** | "a reference-using job is launched only in a cycle in which every compared reference is at least its block maximum; **its slot's scale snapshot equals the references**; cover; canary"; what "established" means: "the proved part of A-7" | the PROOF PLAN of the preregistration |
| docs/227 section 5, the property list | Q-7 (F-3): the launch comparison. **No property for the snapshot is listed** | the properties actually registered |
| docs/226 section 3.2 / 3.3 | "the conversion scale `ea + eb - 268 - S` is formed from the references" | the functional REQUIREMENT of the contract |

| question (docs/249 section 3) | determination |
|---|---|
| does a mandatory criterion DIRECTLY incorporate completion of the scale-snapshot proof? | **No.** A-7's own sentence names the monitor and "the launch gate itself"; its subject is alignment (no negative deficit). No criterion's text names the snapshot. The functional requirement behind the snapshot (the scale is formed from the references) is the subject of A-5, whose preregistered evidence is simulation, and A-5 is met |
| does a mandatory criterion INDIRECTLY incorporate it? | **Yes, by reference, and only so:** A-7 cites the obligation "F-3" as evidence, and the preregistration defines F-3 with two clauses, of which the snapshot is the second. F-3 as preregistered was therefore delivered in part: the gate and the comparison are proved at three sizes; the snapshot clause is not |
| what kind of item is it? | a **proof-plan item** written into the preregistered description of F-3, which I did not turn into a registered property (section 5 of docs/227 has none) and did not run in Stage 3. It is not an independent acceptance criterion |
| consequence, recorded both ways so that nothing rests on the finer reading | (a) **Incomplete verification obligation VL-1** (section 3): the preregistered proof-plan item F-3, second clause, is NOT ESTABLISHED. (b) **Approved Stage 3 acceptance exception AX-1:** in so far as criterion A-7 incorporates obligation F-3 by reference, Stage 3 is accepted with F-3's second clause unestablished. Authority: docs/249 section 3, "The Stage 3 acceptance decision permits this recorded verification limitation" |
| what is NOT concluded | that the requirement is unimportant or met by proof. **The functional scale-association requirement remains mandatory** and is carried into the Stage 4 contract as obligation S4-SA (section 8; docs/251 section 5), with a deadline inside Stage 4 |

Failed launch (VL-2): the behaviour was approved after the preregistration (docs/237); no original criterion names it. It is a recorded isolated verification limitation, not an exception to an original criterion. It is carried into Stage 4 as obligation S4-FL.

**The lesson for Stage 4 (docs/252):** every acceptance criterion there names its own required evidence in its own row, and a proof-plan item is listed separately with what its failure does and does not change.

## 5. A-8: CLOSED within its approved scope

| | |
|---|---|
| scope of the closure | concrete refined engine; 4 x 4 and 64 x 64; W = 56; single job; legal-shape assumptions; validated sign-extended W 48 converter domain |
| IO-K | **OPEN** |
| W 48 cell bound | base and step established, within their own scope (the cell alone) |
| not extended to | persistent multi-K accumulation; any configuration without corresponding evidence (16 x 16, another KMAX, NCB = 2); full-range W 56 conversion |
| OPEN, preserved | product-level overflow; full-range W 56 converter correctness |
| not to be rerun | any established A-8 or W 48 check |

In the register the word is written in lower case (docs/101 sections 23, 24) because a frozen historical test of the register admits the capitalised word only in two earlier rows; **that workaround does not change the approved disposition**, which is the owner's: CLOSED.

## 6. Fault reporting (accepted limitation, Stage 3 only)

The one-cycle per-partition fault pulse is **not complete integrated fault reporting**: distinct from completion; no job tag; not held; no failing index; can coincide with completion of an earlier job; no persistent product-error state. IO-F1 to IO-F5 are retained with their deadline (the integrated command-interface contract). No fault-interface RTL change.

## 7. Abort coverage

Accepted: the abort-specific safety evidence. Accepted (owner, docs/249 section 6): the reconciliation that no original mandatory Stage 3 criterion requires the sixteen general interface assertions across aborts (docs/246 section 4). **Retained limitation: those sixteen assertions are not established across aborts.** No further Stage 3 abort campaign.

## 8. What Stage 3 hands to Stage 4 (new register entries, docs/101 section 24)

| id | obligation | origin | deadline |
|---|---|---|---|
| **S4-SA** | **scale association:** evidence that the final conversion uses the reference-derived scale associated with the actual persistent accumulator and product, covering continuation, stalls, context reuse, finalization, abort, reset and fault; the original single-job requirement included | VL-1; docs/249 section 3 | **inside Stage 4** (a mandatory acceptance criterion of the Stage 4 contract, docs/252 M-6); **not deferred to general integrated verification** |
| **S4-FL** | **failed launch and fault invalidation in the product lifecycle:** refusal before acceptance; fault on the first block, on a continuation block, at finalization where applicable; explicit abort; concurrent completion of an earlier independent job; no successful publication of a corrupted or incomplete product | VL-2; docs/249 section 4 | inside Stage 4 (docs/252 M-7, M-8) |

## 9. The complete Stage 3 execution record (preserved; nothing rewritten)

| campaign | ledger | attempts | outcome | budget used |
|---|---|---|---|---|
| Stage 3 simulation (docs/228) | `results/pe2_s3` | 233 runs of 235 | 188 of 188 planned runs passed; 45 lost to verification-code defects (43 ERROR in one batch, 1 FAIL, 1 INCOMPLETE) | 233 runs |
| Stage 3 formal (docs/228) | `results/pe2_s3` | per obligation F-1 to F-6 | established as recorded; `f4_ind_64x64k128`, `f3_ind_64x64k128` TIMEOUT; three row checks and eight interface checks NOT RUN then | 3,661.8 of 9,900 s |
| Stage 3 synthesis | `results/pe2_s3` | 6 | 4 reported, 2 script errors | 6 of 6 |
| targeted closure (docs/235) | `results/pe2_s3c` | 21 | 18 established, 3 negative controls found; no failure or timeout | 279.2 of 2,700 s |
| final completion (docs/241) | `results/pe2_s3f` | 22 of 28 | 19 passed (incl. 3 reproducibility executions), 2 negative controls found, **`fl_ind_64x64k128` TIMEOUT**, 6 NOT RUN | 271.1 of 3,600 s; 2 simulations, 1 synthesis |
| residual completion (docs/247) | `results/pe2_s3g` | **7** | **3 established, 4 TIMEOUT** (`fl2_ind`, `ss_ind`, `ss_cover`, `ss_canary`, 300 s each) | **1,204.7** of 1,920 s; no retry, infrastructure failure, simulation, synthesis or functional RTL change |
| solver-seconds in all | | | | 5,416.8 |

| other records preserved | |
|---|---|
| preregistration amendments | S3-A1 to S3-A6 (docs/227 section 10); none in docs/234, docs/239, docs/245 |
| authorization deviation | the Yosys / z3 toy rehearsal of the targeted-closure round (docs/238 section 1); no toy run since |
| runner defect of the relocation edit | docs/232 |
| unit tests | 287 at `cb2eeb2`; 304 at `8b49eb8`; 311 at `438ab5d`; **`c0b6a7e`: 322 passed, 1 FAILED** (the frozen register test; my new row used a capitalised word it does not admit); **`14ba93d`: 323 passed** after the row was reworded. Always four tool-invoking files excluded (`test_vinfra.py`, `test_pe2_s21_cone.py`, `test_pe1_4_closure.py`, `test_cprov.py`): **the excluded tests are not re-established.** No frozen historical test was ever modified. 22 provenance tests at `2dee1f1` in the one authorized invocation |
| unit tests at the commit of this record (`4e6d130`, clean tree) | 326 passed, 0 failed (323 + 3 of the record test of this round), the same four files excluded; recorded by the following commit, which adds this row only. Pure Python; no tool of the design flow is run by these tests |
| CI | NO RESULT — ACCOUNT BILLING REFUSAL; never triggered |

## 10. Stage 3 execution is closed

| | |
|---|---|
| authorized from here | **zero** simulation, solver-seconds, synthesis, elaboration, toy-tool execution, functional RTL changes |
| the runners | `pe2_s3`, `pe2_s3c`, `pe2_s3f`: refused by the execution policy (closed stages). `pe2_s3g`: every one of its seven names has an attempt line, and a name with an attempt is refused at preflight; it can start nothing. **No tool was changed in this round** |
| not to be started | another Stage 3 feasibility, proof-decomposition or verification-completion campaign |

## 11. Exact unsupported claims (none of these may be made from the Stage 3 record)

That the scale of a reference-using job is proved to be the references'. That the failed-launch transition is formally established. That fault reporting is complete. That legal shape is enforced. That references are bound to operands. That the W 56 converter is correct outside the 48-bit domain. That anything holds for persistent accumulation or product-level overflow. That A-8 holds at configurations other than those named. That the sixteen interface assertions hold across aborts. That reference-enabled lifecycle correctness is complete. That a W 56 formal model is the exact candidate. That the Stage 3 campaign is reproducible beyond three smoke executions. That any review was independent of the author's model family or toolchain, or human. That isolated evidence is integrated PE correctness.
