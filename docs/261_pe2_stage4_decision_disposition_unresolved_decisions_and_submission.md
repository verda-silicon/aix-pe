# 261. PE-2 Stage 4: disposition of the eighteen decision items, exact unresolved joint decisions, review record, submission

> Status: **SUBMISSION; STOPPED FOR THE JOINT STAGE 4 CONTRACT AND IMPLEMENTATION-RELEASE REVIEW** (owner, docs/254 section 16). Documentation only: no Stage 4 RTL, build, elaboration, simulation, solver run, synthesis, toy execution or DSE; no tool, harness, model or functional RTL changed. Stage 4 implementation is NOT AUTHORIZED. Stage 3 execution is CLOSED. `aix-arch` read only at `d3c19951`; tag `pe1_5-conditional-closure` (`be36f63`) unaltered; no production default changed; Architecture B not adopted; CI not triggered (NO RESULT — ACCOUNT BILLING REFUSAL).

## 1. Recorded dispositions of docs/254 (owner)

| item | disposition |
|---|---|
| Stage 3 final record docs/250 | ACCEPTED. Stage 3 remains accepted within the approved isolated single-job contract and explicit assumptions, with two recorded formal verification limitations; the criterion-versus-proof-plan reconciliation and acceptance exception AX-1 accepted; the scale-snapshot and failed-launch obligations are MANDATORY carried-forward Stage 4 obligations. Stage 3 execution CLOSED |
| Stage 4 direction | accepted IN PRINCIPLE. Implementation NOT AUTHORIZED. KPRODUCT_MAX = 32,768 provisional pending the exact bound review (docs/257) |
| bounded multi-K differential verification | APPROVED as a mandatory Stage 4 acceptance component (docs/259 M-10 and the items mapped in its section 4); the long-K numerical-quality campaign may stay in the following stage |
| local legality; issuer assumptions | REQUIRED as listed (docs/255 L-1, K-1 to K-5, L-4, L-5, L-9, R-1, R-4; N-1 to N-8) |
| accepted versus accumulated K | REQUIRED to be distinguished; mechanism not selected (docs/255 K-6 to K-9; docs/258 section 1) |
| direct scale derivation | APPROVED CONDITIONALLY as the preferred direction; mechanism not frozen (docs/255 R-7; docs/258 section 2) |
| faulted product | HELD product-error disposition SELECTED; automatic silent retirement not selected (docs/255 X-4, X-5; docs/258 section 3) |
| converter | full-range implementation RETAINED in the following stage; Stage 4 establishes accumulator state and converter-input tuple over the legal domain, converted results in the validated domain only (docs/255 V-1 to V-4; docs/257 section 7) |
| budgets | the figures of docs/253 NOT RELEASED; revised proposal docs/260, not released |
| unit tests | 326 passed at `4e6d130` and `00495bf`, four tool-invoking files excluded (`test_vinfra.py`, `test_pe2_s21_cone.py`, `test_pe1_4_closure.py`, `test_cprov.py`): preserved. **The excluded tests are not re-established** |

## 2. Disposition of the eighteen items of docs/253 section 4

"DECIDED" = the owner's review decides it. "DIRECTION" = decided in direction, with a detail still open. **"NOT ADDRESSED" = the review does not speak to it: it is NOT marked approved and stays open.**

| id | item | disposition after docs/254 | now where |
|---|---|---|---|
| U-1 | architecture S4-tier clauses as the governing numerical contract, in self-contained form | **DIRECTION (section 3):** a self-contained, versioned PE contract with explicit clause correspondence is required; contradictions to be resolved before release. Produced as S4C r1 with the mapping; **its approval, and the resolution of the contradictions CX-3, CX-5 to CX-12, CX-14, remain open** | docs/255, docs/256; J-8 |
| U-2 | ENG-P as a new file beside the unchanged ENG-R | **NOT ADDRESSED.** (Section 7: "do not freeze the final RTL mechanism in this documentation round".) Open | J-12 |
| U-3 | Stage 4 includes a bounded multi-K numerical set; the large campaign later | **DECIDED (section 4): approved, mandatory** | docs/259 M-10 |
| U-4 | SPLIT: Stage 4 verifies FULL and one partition; two live products later | **NOT ADDRESSED as a verification-scope question.** Section 11 preserves one live product per independent partition and asks for independent behaviour to be DEFINED (done: docs/255 P-1); how much of SPLIT Stage 4 must VERIFY is open | J-13 |
| U-5 | KPRODUCT_MAX provisional; a run-time product limit | **DIRECTION (sections 2, 9):** provisional pending the exact bound review; the derivation shows the bound holds. **The run-time limit is NOT ADDRESSED** | docs/257; J-5 |
| U-6 | which product-identity and declared-total checks are engine-local | **DECIDED in substance (section 5):** the local-enforcement list and the issuer-assumption list. Open detail: the form of local continuation association (tag) | docs/255 L-5, N-2; J-7 |
| U-7 | design option: scale directly from the reference registers | **DECIDED CONDITIONALLY (section 7):** preferred direction; conditions to be established; mechanism not frozen | docs/255 R-7; docs/258 section 2; J-4 |
| U-8 | no fault during finalization after LAST has launched | **NOT ADDRESSED.** Open (S4C r1 keeps it: X-3 names the launch check as the only engine-detected fault) | J-14 |
| U-9 | abort in FINAL: rows already accepted cannot be withdrawn | **NOT ADDRESSED.** Open (docs/255 X-12, N-9) | J-15 |
| U-10 | fault indication and retirement of a faulted product: automatic or held | **DECIDED (section 8): HELD until explicit acknowledgment, abort or reset. My proposal (automatic retirement) is REJECTED** | docs/255 X-4, X-5; J-2, J-3, J-10 for details |
| U-11 | converter boundary CB-1 | **DECIDED (section 10): approved,** with the derivation and the observation boundary required | docs/257 section 7; docs/255 V-clauses |
| U-12 | reference-function extension (block partition, declared total, integer accumulator) | **NOT ADDRESSED.** Open; needed by M-10 | J-9 |
| U-13 | the partition-local discard of a live product as a new engine mechanism | **NOT ADDRESSED explicitly.** Section 11 forbids L1, region-table and system-manager changes, which it is not. Open | J-16 |
| U-14 | 600 s per check at candidate size; diagnostic reserve | **DECIDED (section 14):** default 300 s; separately justified exceptions up to 600 s; at most 600 s of diagnostic reserve with a specific purpose and stop rule. My 900 s reserve and blanket 600 s are REJECTED | docs/260 sections 2.2, 2.4 |
| U-15 | which sizes are mandatory by proof | **DECIDED (sections 12, 13):** 4 x 4 detailed, 16 x 16 intermediate and transfer, 64 x 64 mandatory applicability target by proof, structure or compositional transfer; evidence by proof type | docs/259 sections 2, 3 |
| U-16 | form of review; second toolchain | **DIRECTION (section 15):** non-author static review at three points, limits disclosed; a second toolchain to be IDENTIFIED, not installed or run | docs/260 sections 4, 5; J-11 |
| U-17 | toy-tool rehearsal for Stage 4 | **NOT ADDRESSED for Stage 4.** (None is authorized in this round.) Open; default: none | J-17 |
| U-18 | baselines H and C; W 48 for M-1 only | **NOT ADDRESSED.** Open | J-18 |

Count: decided or decided in direction: U-1, U-3, U-5 (bound), U-6, U-7, U-10, U-11, U-14, U-15, U-16. Not addressed, still open: U-2, U-4, U-5 (run-time limit), U-8, U-9, U-12, U-13, U-17, U-18.

## 3. Exact unresolved decisions requiring joint approval

Numerical and lifecycle decisions that only the project owner (with the architecture owner where marked AO) can take:

| id | decision | proposal in S4C r1 | kind |
|---|---|---|---|
| **J-1** | local block-length check K-2: for product blocks only, or for EVERY start including SINGLE jobs? For SINGLE it changes what the engine does with an illegal shape (today: accepts it) without changing any legal behaviour; it does not close IO-K | every start, in ENG-P; compatibility claims are for legal shapes | numerical / legality (AO: CX-3) |
| **J-2** | a reference-using SINGLE that fails its launch check: accepted Stage 3 behaviour (no held state), or held like a product? More generally (CX-14): is a one-block product exempt from the product lifecycle clauses (declared total, held error, terminal outcome)? Holding a SINGLE is an amendment of accepted Stage 3 semantics | unchanged for SINGLE | lifecycle; **[S4-AMENDMENT] if changed** (AO: CX-14) |
| **J-3** | configuration actions (WRITE, COMMIT, CLEAR) while the partition is in ERROR: refused until cleanup, or allowed | refused | lifecycle |
| **J-4** | is overlap between the drain of one reference-using product and the configuration and start of the next in the SAME partition required? The accepted engine does not have it. If required: a retained snapshot or a second reference bank; direct derivation alone cannot give it | not required in Stage 4 | concurrency / mechanism |
| **J-5** | KPRODUCT_MAX: confirm 32,768 after the bound review (it holds; the arithmetic limit is 33,025); and whether a run-time product limit below it is part of the isolated engine | 32,768; run-time limit as a field of FIRST, default the maximum | numerical (AO: CX-1) |
| **J-6** | K-1 and K-5: the declared total of a product is at least 2 and its FIRST is shorter than the total (a one-block product is always a SINGLE); a CONT that would complete the total is REFUSED (the completing block must be the LAST) | as written | lifecycle |
| **J-7** | form of local continuation association (L-5): a local tag equal on every block, plus position sequence and shape; no block index in the engine | as written | lifecycle (AO: CX-5) |
| **J-8** | approval of S4C r1 as the Stage 4 contract, and resolution of the contradictions CX-3, CX-5 to CX-12 and CX-14 of docs/256, including the pending amendments for E3-19 and for the failed launch | - | contract (AO) |
| **J-9** | reference function for M-10: a new version beside pe2-n2.0 that takes a block partition and the declared total and exposes the integer accumulator, flags and scale (TX-2), or the extension kept in verification code with `model/` frozen | verification code, unless a model version is authorized | tooling / model (AO: CX-11) |
| **J-10** | acknowledgment of a held error: a distinct action, or abort only; and what the observable disposition must carry at the isolated engine (nothing is frozen; IO-F1 to IO-F5 unchanged) | a distinct acknowledgment is permitted, abort always suffices | lifecycle |
| **J-11** | second toolchain: authorize a second solver for the cell-level bound and as a diagnostic on M-6 / M-8, or none | the owner's call | verification |
| J-12 | ENG-P as a new file `pe2/stage4/rtl/mx_stream_p.v`, ENG-R unchanged (was U-2) | new file | implementation |
| J-13 | how much of SPLIT Stage 4 must verify (was U-4) | FULL and one partition with the other running jobs; M-11's extent | scope |
| J-14 | no engine-detected fault after LAST has launched (was U-8) | accept | lifecycle |
| J-15 | rows accepted before an abort in FINAL are the integrated result path's to discard (was U-9) | accept as boundary N-9 | boundary |
| J-16 | the partition-local discard of a live or faulted product is a Stage 4 engine mechanism (was U-13) | in scope | implementation |
| J-17 | toy-tool rehearsal for Stage 4 (was U-17) | none unless authorized | infrastructure |
| J-18 | baselines and widths for compatibility (was U-18) | H and C; W 48 and W 56 for M-1, W 56 elsewhere | scope |
| J-19 | the revised budget proposal (docs/260): 236 simulation runs (194 mandatory planned, 6 supporting, 36 contingency for mandatory groups), 11,290 solver-seconds (8,890 mandatory in nine allocations, 1,800 supporting, 600 diagnostic), 4 synthesis runs; the one listed exception to 300 s (two product-machine steps at 64 x 64, 600 s each) | - | budget |
| J-21 | does a product's result have to be shown independent of the partition MODE (FULL / SPLIT) in Stage 4 (PN-6; CX-2)? | not in Stage 4 beyond what M-11 covers | scope (AO) |
| J-20 | product-level result metadata at the isolated engine (K extent, block count, product-wide slack): Stage 4 or integration (CX-9) | product-wide slack reported; the rest integration | scope (AO) |

## 4. Remaining limitations of this submission

| | |
|---|---|
| nothing is evidence | every statement about ENG-P is a requirement or a condition; no Stage 4 result exists |
| the bound derivation | is arithmetic on the text of the cell, machine-checked integers; its premises B-1 to B-9 are unverified obligations |
| the lifetime analysis | reads the accepted engine; LT-1 to LT-3 are to be proved, not established |
| the two carried Stage 3 obligations | remain NOT ESTABLISHED until Stage 4 produces M-6 and M-8 |
| the contradictions with the architecture text | listed, not resolved |
| review | section 5 |
| inherited obligations | all preserved, none closed: IO-K; full-range W 56 converter correctness; product-level overflow (a Stage 4 obligation, M-5, not yet evidence); persistent multi-K correctness; Reference–Operand Binding; IO-F1 to IO-F5; G-2 and AC-76; target-technology feasibility; generation-safe reuse; distributed admission and progress; the eleven aliasing paths; OB-2, OB-3, OB-8; C1 to C3. Deadlines unchanged |

## 5. Review RV-1 of this round (non-author, read-only; made before this commit)

| | |
|---|---|
| reviewer | a separate agent instance; it wrote none of the documents; briefed in writing by the author (six tasks: arithmetic, contract consistency, conformance with docs/254, the analyses, the mapping, the acceptance matrix) |
| **independence limitations** | **same model family as the author; briefed by the author; reading and integer arithmetic only. Not independent toolchain verification. Not human sign-off. Not the owner's review** |
| what it did not check (its own statement) | this document beyond the J-list; docs/251 to docs/253; the architecture documents other than `aix-arch` docs/115; the converter and the D48 evidence claim; the citations of docs/230, docs/237, docs/243; the unit-test record |

| task | its verdict | substance |
|---|---|---|
| arithmetic (docs/257) | **OK** | every integer and claim re-derived from the cell and confirmed: term range, both shift branches harmless, negation exact, the recurrence, both signed endpoints and their margins, 33,025, the p = 65,536 illustration, K <= 129 and its margins, attainability of the maximum by legal operands, range independent of reference validity (it noted the feeder premise is not even needed). Premises B-1 to B-9 sufficient; three wording points |
| contract consistency (docs/255) | **DEFECT** | two blocking defects and several undefined situations (below) |
| conformance with docs/254 | CONCERN | every listed item present and the budget sums right; self-containment and "whole legal domain" over-claimed |
| analyses (docs/258) | OK with concern | every cited line of the engine correct; the "no overlap" conclusion needed the qualifier "non-aborted"; the single-counter invariant set lacked order preservation |
| mapping (docs/256) | CONCERN | the named rows check out; differences missing from the contradiction list |
| acceptance matrix (docs/259) | CONCERN | all eleven items of docs/254 section 4 mapped; evidence types or routes misapplied in several rows |

| # | finding (its ranking) | disposition |
|---|---|---|
| 1 | **BLOCKING:** a FIRST with k equal to the declared total (a total of 1 included) was acceptable, after which no CONT and no LAST could ever be accepted: a product that can only be aborted | **FIXED:** K-1: total at least 2 and FIRST shorter than the total; a one-block product is always a SINGLE. Carried to J-6, CX-14 |
| 2 | **BLOCKING:** "refused" was used where the accepted engine is NOT READY (staging occupied; a mode change while busy), contradicting single-job cycle identity and PO-2 | **FIXED:** clause G-7 (not-ready is backpressure, none of the four outcomes); L-2, L-10 corrected; a CONT or LAST waits while its predecessor is staged |
| 3 | MAJOR: R-3 contradicted X-3 (marks unchanged "until cleanup" against cleared at the fault) and stated the J-3 proposal as contract | **FIXED** |
| 4 | MAJOR: undefined reachable situations: abort while an earlier job drains; a continuation fault while earlier blocks are still in flight; an acknowledgment outside ERROR; same-cycle ordering for product events | **FIXED:** X-5, X-6, X-10 reworded; X-14 added |
| 5 | MAJOR: "self-contained" over-claimed (Stage 3 semantics, the bound's premises and the lifetime conditions only cited) | **FIXED:** annexes S, B, LT restate them; G-2 states the configurations; the header says exactly what is restated and what stays a derivation |
| 6 | MAJOR: "over the whole legal product domain" claimed for the converter-input tuple with evidence that was samples up to 16 blocks | **FIXED:** V-2 is the requirement; evidence is a composition for every legal K (M-5) plus tuple-compared runs at the longest legal product with both signed extremes at the candidate KMAX and at the converter boundary (M-10, group P-K) |
| 7 | MAJOR: M-2's dependency on M-6 missing (data equality of a reference-using SINGLE under direct derivation is exactly the unproved Stage 3 obligation) | **FIXED:** stated in M-2 and in the dependencies |
| 8 | MAJOR: M-6 mixed evidence types and depended on the mechanism; "a SINGLE is LIVE or FINAL" was wrong | **FIXED:** IND with a ghost; evidence stated for BOTH mechanisms; "configuration IN USE" |
| 9 | MAJOR: M-8's invariant "in ERROR no row, no completion" was FALSE as worded (an earlier job may complete); "released once" is not one-step | **FIXED:** "of the faulted product"; release-once as IND with a ghost count |
| 10 | MAJOR: M-4 at 64 x 64 by structural transfer is not sound for the accumulated-K invariant | **FIXED:** routes split |
| 11 | MAJOR: the allocation for the term-count invariant was not shown sufficient, and a 600 s exception was "justified" by a record of non-completion | **FIXED as far as it can be on paper:** per-check make-up of every allocation; the exception withdrawn; the term count planned at a symbolic cell index; sufficiency stated as unknown |
| 12 | MINOR (ten items): order preservation missing from the single-counter invariants; "non-aborted" qualifier; premise wording B-4, B-7, B-8; REL needs the two-run form; a cover on a cut model is not non-vacuity for the uncut one; route T-c needs a defined comparison; six omissions in the mapping; P-1 over-claimed with shared resources; H at W 56 missing from the plan; identifier collisions; slack clause missing; "offered" not "converted"; contingency unclassified | **FIXED:** KI-6; qualifiers; premises; REL definition; routes T-b, T-c; CX-13 to CX-17 and the CX-2, CX-5 additions; P-1; P-H; identifiers renamed (CX-, VO-, PP-, RV-, KI-); R-10; K-8; contingency classified |
| 13 | NOTES | budget sums recomputed after the changes; the diagnostic reserve now allows sub-problems at the configuration of the timeout |

What the review does not provide: section 5 head. **Two blocking defects in a contract I had just written were found by a reader, not by me; the same may be true of what remains.**

## 6. Submission index (docs/254 section 16)

| # | item | where |
|---|---|---|
| 1 | revised self-contained Stage 4 contract | docs/255 (S4C r1, with annexes S, B, LT) |
| 2 | architecture-to-PE clause mapping | docs/256 (correspondence; additions; contradictions CX-1 to CX-17) |
| 3 | exact signed W 56 product-bound derivation | docs/257 sections 1 to 6 |
| 4 | accepted-versus-accumulated K semantics | docs/255 K-clauses; docs/258 section 1 |
| 5 | direct-scale-derivation lifetime analysis | docs/258 section 2; docs/255 R-7, annex LT |
| 6 | held product-error lifecycle | docs/255 X-clauses; docs/258 section 3 |
| 7 | converter-boundary derivation and acceptance scope | docs/257 section 7; docs/255 V-clauses |
| 8 | revised mandatory acceptance matrix | docs/259 |
| 9 | proposed implementation sequence | docs/260 section 1 |
| 10 | revised verification and execution budget | docs/260 sections 2, 3 (NOT RELEASED) |
| 11 | review plan | docs/260 sections 4, 5; RV-1 of this round: section 5 above |
| 12 | complete eighteen-item decision disposition | section 2 |
| 13 | exact unresolved joint decisions | section 3 (J-1 to J-21) |
| - | record of the owner's decision | docs/254, commit `ac63747`, before everything |

## 7. Regression record

| revision | result | scope |
|---|---|---|
| `4e6d130`, `00495bf` | 326 passed | four tool-invoking files excluded. Preserved. The excluded tests are not re-established |
| `e1864f0` (the commit that adds this document; clean tree) | **330 passed, 0 failed** (326 + 4 of the record test of this round). Recorded by the following commit, which changes this row only | the same four excluded; pure Python; no design tool is run by these tests; **the excluded tests are not re-established** |
