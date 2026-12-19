# 265. PE-2 Stage 4 final joint-release package: acceptance matrix (final), proposed execution allocations, second-solver proposal, release blockers, submission

> Status: **SUBMISSION; STOPPED FOR THE FINAL STAGE 4 IMPLEMENTATION RELEASE** (owner, docs/262 section 14). Documentation only. **No functional RTL, build, elaboration, simulation, solver execution, synthesis, toy execution, tool installation or DSE; no tool, harness or model changed.** Stage 4 implementation is not yet authorized. Stage 3 execution is CLOSED. Contract: S4C r2 (docs/255 + docs/263). Reconciliation: docs/264. `aix-arch` read only (at `f59d8d75`), not modified; tag `pe1_5-conditional-closure` (`be36f63`) unaltered; no production default changed; Architecture B not adopted; CI not triggered (NO RESULT — ACCOUNT BILLING REFUSAL).

## 1. Final acceptance matrix

The matrix of docs/259 is accepted in principle (docs/262 section 10) and is the final matrix with the versioned amendments below. Its classes (M, VO, PP, S), evidence types (IND, REL, CMB, STR, CMP, ARI, DIF), configuration roles (4 x 4 detailed; 16 x 16 intermediate and transfer; 64 x 64 mandatory applicability) and routes to 64 x 64 (T-a direct proof; T-b sound abstraction by cut points with an uncut witness; T-c defined structural comparison; T-d non-circular composition) are unchanged. **All twelve mandatory criteria are preserved.** A monolithic 64 x 64 solver proof is not required where a route applies. Labels: a W 56 model is `CANDIDATE-REDUCED(W)`, never the exact candidate.

| criterion | final statement (clauses of S4C r2) | amendment to docs/259 | required evidence, as amended |
|---|---|---|---|
| M-1 legacy tied-off compatibility | C-1 | none | docs/259 |
| M-2 single-job compatibility with accepted Stage 3 | C-2, AM-6: cycle identity with the accepted engine for legal shapes, **failed launches included** (a standalone single job has no held state) | **MX-1:** the exception "after a fault" that the architecture side had proposed for the single-job comparison (its JR-3, E4-94) is not needed and none exists. One approved difference: a reference-enabled SINGLE with an ILLEGAL block length is refused (AM-3); it is outside "legal shapes" and is tested as a refusal case under M-7 | docs/259; data equality for a reference-using SINGLE still depends on M-6 |
| M-3 product lifecycle | L-clauses; AM-7 | **MX-2:** add to the invariants: while any partition is in ERROR the mode does not change and no start of that partition is accepted, the legacy standalone path included | IND, DIF as docs/259 |
| M-4 K accounting and local legality | K-clauses; AM-2 to AM-5 | **MX-3:** the chain is 0 <= KC <= KA <= KT <= 32,768 (the word "limit" of docs/259 M-4 is deleted: there is no separate limit). Acceptance conditions (CMB): 2 <= KT <= 32,768; 1 <= k <= KMAX for reference-enabled SINGLE, FIRST, CONT, LAST; k < KT for FIRST; KA + k < KT for CONT; KA + k = KT for LAST; tag, successor index and shape equal (the index representable and compared without wraparound). **Counter representability (32,768 representable; no wraparound before a legality check) as a CMB property over the whole presented field ranges.** The six ordering invariants KI-1 to KI-6 as IND: **if they are not established the one-counter mechanism is not accepted and the criterion is NOT MET for it** | IND, REL, CMB, DIF as docs/259 with these conditions |
| M-5 product-level accumulator overflow safety | A-6; AM-14 | **MX-4:** each of the nine premises B-1 to B-9 is listed with its own evidence and all nine are required; the ARI derivation alone meets nothing. Magnitude safety (any operand bundles) and correctness (valid references) are reported as two results. **The tuple-compared differential runs of this criterion depend on RB-1** | ARI + cell IND + term-count IND + CMP + DIF as docs/259 |
| **M-6** reference lifetime and scale association (carried S4-SA; single job included) | R-3, R-5, R-6; AM-10 | **MX-5:** the mechanism is decided: direct derivation for reference-enabled execution, snapshot retained otherwise. Required: IND for LT-1 (references unchanged from acceptance to the last accepted row), IND for LT-2 (IN USE left only at an accepted last row, abort, fault, reset), IND for LT-3 (at most one reference-using non-discarded job or product per partition; a discarded row is never offered); IND with a ghost register (references at every offered row, launch check and alignment use equal those at acceptance); CMB for the scale of a reference-using slot; **IND for the retained snapshot of a slot WITHOUT references** (it equals the block maxima captured at its launch), stated per slot at a constant slot index; STR for the alignment and scale paths and the partition selection. **Direct wiring (STR, CMB) without the three IND results does not meet the criterion** | as listed; routes as docs/259 |
| M-7 refusal and not-ready have no effect | X-1, X-2, G-7; AM-3, AM-8 | **MX-6:** refusal reasons extended: illegal block length; configuration action in ERROR; any start in ERROR | REL (two-run form), DIF |
| **M-8** failed launch, product invalidation, abort (carried S4-FL; single job included) | X-3 to X-14; AM-6 to AM-9 | **MX-7:** for a standalone SINGLE the post-failure state is exactly the accepted Stage 3 state (no ERROR); for product blocks ERROR. In ERROR: WRITE, COMMIT, CLEAR refused; every start not accepted; mode unchanged. Cleanup: the product state becomes IDLE only when no staged block, no term in flight and no owned row remains (IND), and never by an acknowledgment alone | REL, IND, DIF as docs/259 |
| M-9 no successful result of an invalid or incomplete product | X-11, K-8, L-7; AM-5 | **MX-8:** the four conditions of AM-5 named in the ghost history | IND, DIF |
| M-10 bounded multi-K differential verification | A-4, A-5, A-7, V-2 to V-4; AM-12, AM-13 | **MX-9:** the scoreboard has two separate tallies, VALIDATED CONVERSION and OBSERVED-ONLY CONVERSION; a pass on conversion is formed from the first only; the second is reported with its count. KT = 129 with extreme operands: every element is in the converter domain by the sufficient condition, so it counts as VALIDATED conversion. KT = 130 with extreme operands: classified per element from the actual final accumulator; **no outcome is predicted for it** | DIF; **depends on RB-1** |
| M-11 partition independence, Stage 4 extent | P-1 | **MX-10:** add: a partition in ERROR keeps the other from changing the mode and changes nothing else of it | REL, DIF, STR |
| M-12 concrete-engine applicability | - | none | STR, required at 64 x 64 |

The two obligations carried from Stage 3 remain mandatory, single-job case included: M-6, and M-8 with M-9. VO-1 to VO-7, PP-1 to PP-9 and S-1 to S-4 of docs/259 are unchanged, except PP-8, which is now decided (AM-10) and no longer a plan option.

## 2. Applicability of each criterion at 64 x 64 (docs/262 section 10)

| criterion | route(s) proposed |
|---|---|
| M-1, M-2 | DIF at 64 x 64; product machines by T-a (the one justified 600 s exception) or T-b |
| M-3, M-7, M-8, M-9, M-11 | T-b, with the uncut witness at 16 x 16; DIF at 64 x 64 |
| M-4 | acceptance conditions and KA: T-c; KC invariants: T-b or T-d |
| M-5 | ARI is size-independent; cell IND is the cell; term count: T-b at a symbolic cell index, or T-d |
| M-6 | lifetime IND by T-a or T-b; CMB by T-b or T-c; STR directly at 64 x 64; DIF at 64 x 64 |
| M-10 | DIF at 64 x 64 and, for the longest products, on engines with the candidate KMAX and small R x C |
| M-12 | STR directly at 64 x 64 |

## 3. Final proposed execution allocations (planning ceilings accepted by docs/262 section 11; **NOT RELEASED; no execution is authorized**)

| class | ceiling | make-up |
|---|---|---|
| simulation | **236 runs** | 194 mandatory planned (P-H 52, P-R 30, P-L 28, P-K 18, P-X 36, P-N 30); 6 supporting (P-E); 36 contingency for mandatory groups only |
| formal | **11,290 solver-seconds** | **8,890 mandatory** in nine separate allocations (MA-1 2,520; MA-2 760; MA-3 750; MA-4 1,040; MA-5 760; MA-6 1,050; MA-7 1,440; MA-8 570; MA-9 0, structural); **1,800 supporting** (SA-1); **600 diagnostic** (DG) |
| synthesis | **4 runs** | supporting only |

| rule | |
|---|---|
| per check | default maximum 300 s. **Proposed exceptions (not approved; each needs its own approval):** (1) the product-machine step of ENG-P against the existing engine at 64 x 64, 600 s: a completed check of that same property kind (ENG-R against the existing engine) took 396.8 s (docs/228). (2) the product-machine step of ENG-P against ENG-R at 64 x 64, 600 s: a DIFFERENT property (two refined engines, refinement inputs free), for which no completed precedent exists; the justification offered is only that its model contains two engines of that size, as (1) does, and it may be judged insufficient. **No limit is justified by a historical non-completion** |
| separation | mandatory, supporting and diagnostic allocations never draw on each other; nothing is transferred; unused amounts expire |
| dependencies | explicit `needs`; dependency-aware stopping (policy 2); shared fail-fast for infrastructure failures, failed negative controls and unreached covers; one batch per allocation |
| retry | none; a timed-out name is final; **the diagnostic reserve is not retry budget** (docs/260 section 2.4: strict sub-problems only, at most three per timed-out mandatory check, 100 s each) |
| accounted separately | infrastructure self-tests; model construction and elaboration (count and wall time; not solver budget); solver attempts; simulation and synthesis runs |
| second solver | section 4: inside SA-1 and DG; the totals do not change |

Details: docs/260 sections 2.1 to 2.5, unchanged except for the exception DX-1 of section 4 below, if approved. The tuple-compared runs of group P-K depend on RB-1.

## 4. Second-solver proposal (direction approved by docs/262 section 12; **nothing is installed or executed**)

| item | proposal |
|---|---|
| **solver and version** | **Yices 2, version 2.6.5** (SRI International), the SMT solver that `yosys-smtbmc` names as its default. The version actually installed is recorded with every result; a different version is a change to be stated |
| **availability** | **NOT INSTALLED on this machine.** Checked by a path lookup only (`which` for yices, bitwuzla, boolector, cvc5, cvc4, mathsat: none found); nothing was executed. `yosys-smtbmc` (Yosys 0.71, installed) lists yices, boolector, bitwuzla, cvc4, cvc5, mathsat as selectable back ends |
| installation requirement | installation of the solver binary, and nothing else, by the package manager or from source. **Requires the owner's authorization**; not done |
| **front end and model sharing** | the SAME model file: Yosys elaborates the design and the harness once and writes one SMT-LIB model; `yosys-smtbmc` then drives either solver over that file. Recorded per check: model hash, solver name and version |
| **what kind of diversity this is** | **SOLVER-LEVEL only.** The front end (Yosys), the model generator, the harness, the properties, the assumptions, the cut points and the unrolling driver are shared. An error in any of them is common to both solvers. It is **not** independent front-end, harness or toolchain verification, and is not described as such |
| **cell-bound cross-check** | the cell-level check of M-5 (the real cell, W 56, magnitude at most n x T for n up to 32,768): its base case and its inductive step, each run a second time with the second solver on the identical model. Two attempts, 30 s each, entered as supporting obligation **VO-8** (second-solver cross-check of the cell-level bound). It is the one small proof the whole overflow argument rests on |
| **diagnostic use** | only on a NEW Stage 4 check of M-6 (scale association) or M-8 (failed launch and invalidation) that has TIMED OUT with the primary solver: ONE run of the identical model with the second solver, limit 100 s. Purpose: to tell "hard for this solver" from "hard problem". **This is an explicit, versioned EXCEPTION (DX-1) to docs/260 section 2.4,** which otherwise allows strict sub-problems only and forbids running a timed-out check again under any name: one identical-model run per timed-out NEW M-6 or M-8 check, with the second solver only, 100 s, counted within the three diagnostic attempts for that check. Its result is never evidence for a criterion, and its completion triggers no rerun of anything. If DX-1 is not approved, the second solver has no diagnostic use and only the cell-bound cross-check remains |
| not done | **no Stage 3 check is run with it** (the Stage 3 timed-out proofs are not reopened); no second run of the whole Stage 4 campaign; no use on checks that completed, apart from the two cell-bound attempts |
| **status of a second-solver result** | the cell-bound cross-check is SUPPORTING evidence: the criterion is met by the primary solver's result. A diagnostic completion is a DIAGNOSIS, not evidence for a criterion. Whether a completed second-solver proof may ever stand as required evidence for a mandatory criterion is NOT proposed here and would be the owner's decision at that time |
| **disagreement handling** | if the two solvers return different verdicts on the same model (one proves, one refutes): both results are recorded; the check is classed NOT ESTABLISHED; the batch stops as for an infrastructure failure; no further check on that model is started; the counterexample is kept and reported. Nothing is retried and neither solver is preferred. A timeout of one solver with a verdict of the other is not a disagreement |
| **accounting** | cell-bound cross-check (VO-8): 60 s, charged to the supporting allocation SA-1 (within its 1,800 s). Diagnostic runs: charged to DG (within its 600 s). **The proposed total of 11,290 solver-seconds does not change.** Every second-solver attempt is a counted attempt with its own name; a second-solver timeout is final |

## 5. Exact remaining implementation-release blockers

### 5.1 Unresolved mandatory semantic or acceptance questions (release blockers)

| id | blocker | why it blocks | what resolves it |
|---|---|---|---|
| **RB-1** | **the reference source of the converter-input tuple** (integer accumulator, flags, scale per element, for a product given as a division into blocks). The reference function pe2-n2.0 does not expose the integer accumulator and takes neither a block division nor a declared total; `model/` is frozen; the architecture side states that a checker in verification code is not its reference function and that a new model version needs authorization (its JR-10, E4-70; listed there for decision before the Stage 4 release) | M-10, and the differential parts of M-5 and M-6, have no agreed comparator. The RTL could be written without it; **its acceptance evidence could not be preregistered** | a joint decision: (a) an authorized new model version; or (b) acceptance of a verification-code checker as the Stage 4 comparator, with its own cross-check against pe2-n2.0 on the cases pe2-n2.0 can express |
| **RB-2** | **mode change while a configuration is not EMPTY:** the architecture text (E4-66) forbids it; the accepted Stage 3 engine performs it when idle and empties every configuration (as the architecture side's own approved Stage 3 clauses E3-27, E3-32 describe), and S4C r2 keeps that (AM-15) | a mandatory lifecycle semantic on which the two texts differ, with no decision. Not resolved by precedence | a joint decision: the architecture text aligned with the accepted behaviour (or read as a rule for the environment), or an explicit Stage 4 amendment of the accepted behaviour |
| **RB-3** | **two simultaneously live persistent products in SPLIT:** S4C r1 L-1 permits them; the architecture text covers a product in FULL and in one partition and defers a product in each partition (E4-65); the acceptance matrix does not verify two products (M-11) | a lifecycle capability that would be reachable and unverified, and on which the texts differ; not addressed by the owner's review | a joint decision: AM-18's proposal (Stage 4 refuses a FIRST while the other partition's product is not IDLE), or two products allowed as a named, unverified capability, or their verification added to Stage 4 |

### 5.2 Freeze conditions (semantics decided by the owner; the architecture text is still to be amended; not something this repository can do)

| id | architecture text | to agree with |
|---|---|---|
| PA-1 | E4-4, E4-16 | local block-length checks (docs/262 section 4) |
| PA-2 | E4-2, E4-3, E4-12, E4-14, E4-88, E4-89, E4-92 | standalone single job: accepted Stage 3 behaviour, no declared total, no held state, no bypass of ERROR (section 5) |
| PA-3 | E4-95, E4-84 | evidence by proof type; applicability at 64 x 64 by proof, sound abstraction, structural correspondence or non-circular composition (section 10) |
| PA-4 | E4-42, E4-90 and editorial points | KPRODUCT_MAX approved for isolated Stage 4; configuration actions refused in ERROR; no programmable limit; no attainability witness claimed |

### 5.3 Confirmed only by the freeze (not addressed by the owner's review; the two texts agree or the architecture side has no objection)

AM-7's form (a ready start to a partition in ERROR is refused); AM-11 (tag, successor index, shape); AM-17 (a reference-using start requesting a mode change is not ready while busy and refused when idle, as in the accepted engine); J-6 (a continuation block that would complete the total is refused); J-12 (new source file); J-14 (no engine-detected fault after the LAST has launched); J-15 (rows accepted before an abort); J-16 (discard mechanism); J-18 (baselines and widths).

Not blockers: the deferred mechanisms (acknowledgment encoding and cleanup state machine; tag and index widths; discard mechanism; one counter, conditional on its invariants); J-20 (product-wide slack); J-21 (mode independence); the second solver; the budgets (a release decision, not a contradiction).

## 6. Limitations of this package

| | |
|---|---|
| no evidence | every statement about the Stage 4 engine is a requirement; none is a result |
| the bound | arithmetic on the cell's text; its nine premises are obligations |
| K = 130 | not claimed to leave the converter domain (AM-12) |
| the reconciliation | the architecture text at `f59d8d75` predates S4C r1 and docs/262; the mapping was made by reading; four amendments on that side are pending |
| review of this round | a non-author, read-only review of docs/263, docs/264 and this document was made before this commit (section 9). **Same model family as the author; briefed by the author; reading and integer arithmetic only; not independent toolchain verification; not human sign-off.** The earlier record RV-1 (docs/261 section 5) is preserved unchanged. A review of the FROZEN text before the release remains proposed (docs/260 section 5) |
| inherited obligations | all preserved, none closed: IO-K; full-range W 56 converter correctness; product-level overflow (a Stage 4 obligation, not yet evidence); persistent multi-K correctness; Reference–Operand Binding; IO-F1 to IO-F5; G-2 and AC-76; target-technology feasibility; generation-safe reuse; distributed admission and progress; the eleven aliasing paths; OB-2, OB-3, OB-8; C1 to C3. Deadlines unchanged |

## 7. Submission index (docs/262 section 14)

| # | item | where |
|---|---|---|
| 1 | versioned amendments to the revised Stage 4 contract | docs/263 (S4C r2: AM-1 to AM-19) |
| 2 | final architecture-to-PE clause mapping | docs/264 section 1 |
| 3 | seventeen-item contradiction disposition (and two found now) | docs/264 section 2 |
| 4 | twenty-one-item decision disposition | docs/264 section 3 |
| 5 | final acceptance matrix | section 1 (docs/259 with MX-1 to MX-10; VO-8 added) and section 2 |
| 6 | final proposed execution allocations | section 3 |
| 7 | second-solver proposal | section 4 |
| 8 | exact remaining implementation-release blockers | section 5: blockers RB-1, RB-2, RB-3; freeze conditions PA-1 to PA-4; items confirmed only by the freeze |
| - | record of the owner's decision | docs/262, commit `98d061a`, before everything |

## 8. Preserved records

| record | status |
|---|---|
| non-author review RV-1 and its independence limitations | docs/261 section 5, unchanged |
| unit tests | **330 passed at `e1864f0` and `58009c8`, four tool-invoking files excluded (`test_vinfra.py`, `test_pe2_s21_cone.py`, `test_pe1_4_closure.py`, `test_cprov.py`): preserved. The excluded tests are not re-established** |
| `bf1580f` (the commit that adds this document; clean tree) | **334 passed, 0 failed** (330 + 4 of the record test of this round), the same four files excluded; recorded by the following commit, which changes this row only. Pure Python; no design tool is run by these tests; **the excluded tests are not re-established** |
| Stage 3 record | docs/250, unchanged; execution closed |

## 9. Non-author review of this round (read-only; made before this commit)

| | |
|---|---|
| reviewer | a separate agent instance that wrote none of these documents; briefed in writing by the author (five tasks: conformance with docs/262 section by section; the seven fields of every disposition row; the architecture text at `f59d8d75`; internal consistency of S4C r2; the blocker list) |
| **independence limitations** | **same model family as the author; briefed by the author; reading and integer arithmetic only. Not independent toolchain verification. Not human sign-off. Not the owner's review** |
| not checked (its statement) | the derivations of docs/257 and docs/258 beyond text search; docs/261 outside its section 3; the architecture documents outside the cited parts; the engine outside lines 150 to 200 and 453 to 490; that the proposed solver version exists; the "not installed" statement; the unit-test record |

| # | finding (its ranking) | disposition |
|---|---|---|
| 1 | **BLOCKING:** the outcome of a start presented to a partition in ERROR was contradictory (refused in one amendment, not ready in two unchanged clauses, cleanup interval undefined) | **FIXED:** AM-7 rewritten with the engine's order of evaluation; X-5's last sentence replaced; the form marked "to be confirmed by the freeze" because the owner's section 5 decides the no-bypass, not the form |
| 2 | **BLOCKING:** two decisions (SPLIT verification scope; baselines and widths) marked decided although docs/262 does not decide them | **FIXED:** both NOT ADDRESSED; the summary recounted (nine decided) |
| 3 | **BLOCKING:** the "blocks release" status of the pending architecture amendments was inconsistent across the three documents | **FIXED:** one three-valued field (NO / YES (RB-n) / FREEZE CONDITION (PA-n)); blockers and freeze conditions under separate headings |
| 4 | MAJOR: a real difference missed: the architecture text limits claims to the size proved (E4-84), against the transfer routes the owner permits | **FIXED:** mapped as differing; added to PA-3 |
| 5 | MAJOR: the one-block product differs between the texts (it declares a total there, none here), and I had called it consistent | **FIXED:** mapping row, J-6 and PA-2 corrected |
| 6 | MAJOR: the PE contract permits two live products in SPLIT, which the architecture text excludes from the stage and the matrix does not verify | **RECORDED as CX-20 and release blocker RB-3; AM-18 states the open point and a proposal** |
| 7 | MAJOR: three unchanged clauses contradicted the accepted engine for a reference-using start that requests a mode change (not ready while busy, refused only when idle) | **FIXED:** AM-17 |
| 8 | MAJOR: the list of unchanged clauses was wrong; G-5 still mentioned a run-time limit; annex S not qualified | **FIXED:** list corrected; G-5 amended (AM-2); AM-19 |
| 9 | MAJOR: the second solver's diagnostic use contradicted the diagnostic rule (no rerun of a timed-out check under any name) | **FIXED:** stated as an explicit exception DX-1 for the owner to approve or refuse |
| 10 | MINOR (fourteen): the K = 130 wording still implied a boundary; "limit" left in M-4; dependencies on RB-1 not all stated; the six invariants only cited; index representability; attainability still asserted in docs/257 and on the architecture side; range-checker wording; empty cells; RB-1 and RB-2 citations; the second 600 s exception has no precedent of its own kind; the alternative solver had no version; this review not recorded; a circular phrase in the cleanup clause; the summary counts | **FIXED** or recorded: MX-9, MX-3, MX-4; AM-5; AM-11; AM-12 and PA-4; AM-13; cells filled; citations added; the second exception stated as unprecedented; the alternative solver removed; this section; AM-9; summaries recounted |
| 11 | NOTES: an ambiguity on the architecture side (one terminal outcome for a product that faults and is then aborted); same-cycle ordering of a cleanup completion with a configuration action or start not specified; whether the planned check counts cover the properties MX-5 adds is not shown | NOT FIXED: recorded here. The second and third belong to the preregistration; the first is the architecture owner's |

**Three blocking defects were again found by a reader in text I had just written.** The frozen text should be read once more by someone who did not write it before it is released.
