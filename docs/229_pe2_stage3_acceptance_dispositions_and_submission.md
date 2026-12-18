# 229. PE-2 Stage 3: acceptance dispositions proposed, remaining obligations, submission

> Status: **SUBMISSION; STOPPED FOR THE STAGE 3 ACCEPTANCE REVIEW** (owner, docs/224 section 16). Stage 4 is not started. Architecture B is not adopted; no production default is changed; `aix-arch` was read at `d3c19951` with `git show` only and not modified; the tag `pe1_5-conditional-closure` (`be36f63`) is unaltered; CI was not triggered (NO RESULT — ACCOUNT BILLING REFUSAL). The dispositions below are the implementer's proposal against the preregistered criteria; the disposition is the owner's. **The stage does not meet all of its preregistered acceptance criteria: A-8 is incomplete and two 64 x 64 formal checks timed out. That is stated first.**

## 1. What is not established

| | |
|---|---|
| **A-8, accumulator-domain invariant by proof at 64 x 64** | the job-length invariant on ENG-R is proved for the controller group and rows 0 to 61; **rows 62 and 63 are not proved: three checks were NOT RUN** because obligation F-2 reached its planned 2,400 solver-seconds. Each row check cost about 37 s; I had allocated from the existing engine's 8 s. The cell-level bound (the other half) is proved. No simulation run showed an accumulator outside the domain |
| **A-4 and A-7 formal part at 64 x 64** | `f4_ind_64x64k128` and `f3_ind_64x64k128` TIMED OUT (180 s, 600 s) and are never rerun. The same properties are proved at 4 x 4 (base, step, free reset, cover, canary) and at 16 x 16 (step). The simulation cases all pass |
| **A-9, interface assertions on ENG-R** (supporting) | NOT RUN |
| job-length invariant at 16 x 16 | not planned, not run |
| control refinement of ENG-R (real cells against the abstraction) | not repeated for ENG-R; every control proof of ENG-R is on the abstraction. For the tied-off engine the product machine ties ENG-R to `mx_stream`, for which the refinement is recorded |
| anything across jobs; full-range W 56 converter; association and lifetime of references; legal-shape enforcement | outside the stage (section 4) |

## 2. Proposed dispositions against docs/226 section 6

| id | criterion | evidence | proposed disposition |
|---|---|---|---|
| A-1 | tied-off compatibility at H | S-H1 44 of 44, S-H2 16 of 16: equal to the immutable Stage 1 and Stage 2 records, cycle for cycle | **MET** |
| A-2 | tied-off compatibility at C | S-C1 28 of 28, S-C2 14 of 14: the pinned bench passes unmodified at C; ENG-R equal to the unmodified engine, cycle for cycle, W 48 and W 56 | **MET** |
| A-3 | control equivalence, tied off | F-1: base and inductive step at 4 x 4, 16 x 16 and 64 x 64; cover; canary | **MET, on the control abstraction, under NA-K** |
| A-4 | reference configuration | S-D 28 of 28; F-4 at 4 x 4 and 16 x 16; **64 x 64 TIMEOUT** | **MET BY SIMULATION AND AT REDUCED SIZES; NOT ESTABLISHED BY PROOF AT 64 x 64** |
| A-5 | conformance for legal jobs | S-B 30 of 30 (1,017 jobs); S-C 24 of 24 (278 jobs, slack up to 242): bit-identical to pe2-n2.0 | **MET, conditional on NA-A, inside the 48-bit converter domain** |
| A-6 | no row for a stopped job | S-D cases; F-5 at three sizes | **MET** |
| A-7 | no negative deficit reaches a cell | monitors: 0 in every reference-enabled run; launch gate proved at 4 x 4 and 16 x 16; **64 x 64 TIMEOUT** | **MET BY SIMULATION; gate proved at reduced sizes only. Data-level soundness is not a proof** |
| **A-8** | accumulator-domain invariant | cell bound proved; job length proved at 4 x 4 and for 62 of 64 rows at 64 x 64; monitors 0 | **NOT FULLY ESTABLISHED** |
| A-9 | interface assertions (supporting) | none | **NO RESULT** |
| A-10 | structural attribution (supporting) | docs/228 section 8 | REPORTED; no claim |
| S-E | illegal shape | 4 observations | observation only |

**Proposed overall: NOT A FULL ACCEPTANCE.** A-1, A-2, A-3, A-5, A-6 met within their stated scope; A-4 and A-7 met with the 64 x 64 formal limit; A-8 incomplete by three checks. No defect of ENG-R was found by any run or check: every failure of this stage was a defect of verification code or of my planning (docs/228 section 9).

## 3. Exact remaining obligation, if the owner wants A-8 completed

| | |
|---|---|
| checks | `f2_jd_row62_ind_64x64k128`, `f2_jd_row63_base_64x64k128`, `f2_jd_row63_ind_64x64k128`: names not yet started; the models' base is built |
| cost | by the 125 row checks run: about 80 solver-seconds; their limits sum to 150 s |
| needs | **an authorization: F-2's planned allocation is exhausted and I did not open its contingency, which the contract reserves for corrected or reformulated checks.** The stage's total (3,661.8 of 9,900 s) is not the constraint |
| optional | the eight interface checks (A-9; limits 570 s); a decision whether the 64 x 64 inductions of F-3 and F-4 are pursued in another form (they may need a decomposition like the job-length one), or the reduced-size proofs with simulation are accepted |

## 4. Limitations and assumptions that belong to every result

| | |
|---|---|
| NA-K | legal shape assumed in every proof and every pass criterion. Not an implemented or verified guarantee. IO-K OPEN. The four illegal-shape observations show the engine accepting and completing such jobs |
| NA-A | every numerical result is conditional on the references being the ones for the operands. **The binding chain is not established**; association and upstream lifetime remain integration obligations |
| converter | exercised only on accumulator values in the sign-extended 48-bit domain; **full-range W 56 converter correctness OPEN** |
| one job | nothing here is evidence for persistent multi-K accumulation, product-level overflow or K accounting |
| abstraction | control proofs are on the stub abstraction; data is by simulation against pe2-n2.0 |
| evidence scope | H results are not evidence at C, nor the reverse; no timing was compared across them. Candidate isolated-engine simulation evidence now exists for the tied-off engine on 14 workloads (two at the full candidate size) and for the reference function on the directed and S-B runs at C; it is not a system-level result |
| toolchain and review | one toolchain (Verilator 5.054, Yosys 0.71, z3); no independent review of this stage, human or agent |
| synthesis | generic, no library, no timing: no frequency, area or closure statement; T-1 and AC-76 OPEN |
| design points for the review | the UNUSABLE state of `aix-arch` docs/120 E3-19 is not implemented (release precedence, docs/225 R-1); after a failed launch check the configuration is EMPTY (R-5 c); a reference-using job cannot change the mode; the abort drains aborted work internally and signals when it has gone; cells beyond a job's n columns align against unwritten references (never output) |
| reversibility | ENG-R is one new file that nothing instantiates; removing it and `tb/pe2_s3/`, `formal/pe2_s3/`, the Stage 3 tools restores the tree's function exactly |

## 5. Inherited obligations (none closed)

G-2 and AC-76; target-technology feasibility; full-range W 56 converter (AE-1); product-level overflow; persistent multi-K correctness; Reference–Operand Binding enforcement; generation-safe reuse and all eleven aliasing paths; distributed admission and progress; OB-2, OB-3, OB-8; C1 to C3; IO-K; every other row of docs/101. Deadlines unchanged.

## 6. Submission index (docs/224 section 16)

| # | item | where |
|---|---|---|
| 1 | governing Stage 3 contract | docs/226 |
| 2 | prerequisite reconciliation and approval matrix | docs/225 |
| 3 | committed preregistration | docs/227 (commit `81b0445`; amendments S3-A1 to S3-A5 in its section 10, each committed before the checks it changes) |
| 4 | provenance infrastructure changes and self-test evidence | docs/228 section 1 |
| 5 | candidate-bench readiness assessment | docs/228 section 3 |
| 6 | tied-off refined engine | `pe2/stage3/rtl/mx_stream_r.v` (commit `e7e330d`); docs/228 section 2 |
| 7 | historical and candidate compatibility evidence | docs/228 section 4 |
| 8 | reference-configuration implementation and verification | docs/228 sections 5, 7 (F-4, F-5) |
| 9 | reference-enabled single-job numerical results | docs/228 section 6 |
| 10 | accumulator-domain invariant evidence | docs/228 section 7, last table |
| 11 | formal and synthesis results | docs/228 sections 7, 8 |
| 12 | execution and budget accounting | docs/228 section 10 |
| 13 | acceptance dispositions | section 2 |
| 14 | remaining obligations, limitations, unresolved defects | sections 1, 3, 4, 5. **Unresolved defects of ENG-R: none known** |

## 7. Regression record

| revision | result | scope |
|---|---|---|
| `85e63ed` | 300 passed | three solver-invoking files excluded. Preserved within that scope |
| `d315f5d` | 282 passed | four files excluded (the three, and `test_cprov.py`). **The provenance tests were not re-established at `d315f5d`** |
| `2dee1f1` (Stage 3 infrastructure commit) | `tests/unit/test_cprov.py` alone: 22 passed | the ONE authorized invocation; not run again |
| `899ae92` (the commit that adds this document; clean tree) | **287 passed, 0 failed** (282 at `d315f5d` + 5 of the new record test). Recorded here by the following commit, which changes this row only; the suite was run again on that commit before pushing | the same four files excluded. `test_cprov.py` was NOT run on this tree; its tool `tools/cprov.py` is byte-identical to `2dee1f1`, where it passed |

**No frozen historical test was modified.** Eleven of them (PE-1.5 closure, stage tests, provenance, protected-tag files) require the production `rtl/` tree to be exactly the tag's with nothing added; they failed while the refined engine lay under `rtl/matrix/` and pass unmodified now that it lies in `pe2/stage3/rtl/` (amendment S3-A6).

Three record tests OF MINE from the last three rounds were changed, each in the same way and for the reason disclosed twice before (I wrote them against the working tree instead of against their own submission): `test_pe2_infra_release_record.py` (one range: `4fdbbae..eec92aa`), `test_pe2_provenance_completion_record.py` (two: `eec92aa..85e63ed`), `test_pe2_stage3_readiness_record.py` (three: `85e63ed..d315f5d`). Six lines; each adds the end revision to a `git diff` that had only the base. What they assert about their own submissions is unchanged. This is the fifth such correction; the new record test `test_pe2_stage3_record.py` compares fixed revisions and the tag only.
