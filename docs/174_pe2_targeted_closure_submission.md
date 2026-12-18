# 174. PE-2 targeted closure: submission

> Status: SUBMISSION for the next review, under the owner's decision docs/170 ("PE-2 Final Feasibility Review Disposition and Targeted Closure"). **Stage 2 remains conditionally accepted, not PASS.** Architecture A remains normative; W48 remains the production default; B56/S24 is the preferred candidate for the D17 implementation-direction review and B64/S32 a numerical reserve; Architecture B is not adopted. Stage 3 is not started. No production default, normative contract, protected source, historical record or the tag `pe1_5-conditional-closure` (`be36f63`) was changed; `aix-arch` was read only (and only the reference copy already extracted). No unused prior budget was used. All historical proof failures, timeouts, amendments and original dispositions are preserved.

## 1. Targeted formal results (docs/171)

Budget **1,305.9 of 3,600 solver-seconds; longest check 900 s (a timeout)**; 42 checks (28 solver, 14 structural). One amendment recorded before the check it concerns. Not run: the depth-20 bounded check, the whole-engine miters.

A finding first: the checks of docs/163 were at the engine's default parameters. **The candidate configuration differs (converter arbitration CARB = 1, two B rows written per cycle, 8-bit tags).** Everything below is at the candidate's engine parameters.

| priority | result |
|---|---|
| read-out selection premise | **ESTABLISHED structurally at 4 x 4, 8 x 8, 16 x 16 and 64 x 64 (KMAX 128):** identical interconnect at W = 48 and W = 56 (every cell input, every converter side input, the result and control outputs); the converter's accumulator input is a bit-uniform selection from the cells of its own column with the same per-bit function at both widths. First attempt failed on the check's leaf naming (preserved; amended) |
| concrete-to-abstract control refinement | **ESTABLISHED at the four sizes:** the control closure of the concrete engine (real cell and converter) equals the abstraction's, and is the same at both widths |
| applicability of the Stage 1 assertions | **the sixteen interface assertions ESTABLISHED by induction at the candidate parameters at 4 x 4, 8 x 8, 16 x 16 and the candidate's own 64 x 64 / KMAX 128** (8 s; with free reset 12 s), same invariant set as accepted |
| remaining composition assumptions | cell equivalence and one-cell capacity ESTABLISHED with the reset FREE (mid-job reset covered); job-length invariant at candidate parameters ESTABLISHED at 4 x 4 and 16 x 16; **at 64 x 64 its induction TIMED OUT (900 s), base case established: NOT established at the product size**; ghost bookkeeping of the restated assertions machine-checked identical to the harness's, but four of the sixteen conditions and all guards remain identical by inspection only (`ghost_4x4k4` NOT ESTABLISHED as preregistered) |

**Whole-engine equivalence remains NOT ESTABLISHED.** The compositional argument now has machine-checked evidence for every premise at 4 x 4 and 16 x 16 and for all but the job-length invariant at 64 x 64, conditional on IO-K. **The Stage 1 formal obligation is not closed by this submission:** refinement and applicability are now on record at the required configuration; open against closure are the guard and four-condition identity of the restated assertions, IO-K, and the scope (the engine in isolation).

## 2. IO-K contract proposal (docs/172)

IO-K stays OPEN. Proposed: legal job construction and descriptor consistency belong to the ISSUER; local K-extent legality belongs to PE COMMAND ADMISSION; the engine stays an executor. K-1: an illegal K extent never produces a successful accepted result. K-2: what the command itself reveals is refused at acceptance (no effect, no completion). K-3: nothing illegal reaches the engine's `start`. K-4: a violation detectable only after acceptance ends the product with a defined invalid outcome, never a success. K-5: normal progress, refusal, fault, abort and retirement are distinct outcomes. K-6: IO-K is discharged only by verification on an implemented admission path. KMAX (one engine job, a build parameter, 128 in the candidate) and KPRODUCT_MAX (one logical product under B, 32,768, a candidate) are kept apart. No encoding fixed, nothing implemented, no proof harness assumption counted as evidence.

## 3. AE-14 corrections and regression evidence (docs/173)

`model/pe2/numerics_n2.py`, version pe2-n2.0: the PE's own model (it does not call the reference); pe2-n1.0 unchanged. Corrections: single-block result under A (negative underflow gives -0); semantic outcomes `INVALID_REF_MISSING`, `INVALID_REF_FORMAT`, `INVALID_REF_UNDERESTIMATE`, `INVALID_K_EXTENT`; no result for an invalid product. Outcomes are semantic names, not hardware encodings. **20 of 24 configuration executions, all AGREE:** 16 directed regressions on the operand families of docs/165 (1,350 products: outcome names equal for all; 79 invalid on both sides with no result; 6,265 result elements bit-identical in binary32 and BF16; no result returned where the reference has none); the independent oracle confirms the sign of zero in 60 of 60 single-block underflow cases (pe2-n1.0: 27); two R1 sites recomputed and identical to the stored R1 results (156,160 results). No download, capture or full R1 rerun. AE-14 remains partial pending review of the corrections.

## 4. T-1A and W64/S32 dispositions (recorded in docs/101 section 12; no new run)

**T-1A: PROXY-LEVEL STRUCTURAL AND TIMING FEASIBILITY SUPPORTED — TARGET-TECHNOLOGY FEASIBILITY OPEN.** W56 increases the accumulator feedback delay; the feedback path is not the critical path in the evaluated mappings. The reduced-engine minimum-period figures are not production frequency improvements. The area-oriented engine timing results are retained as unusable with their limitations. T-1 target-technology feasibility and AC-76 remain open. W64/S32: execution stopped at the hard-coded S = 24 dependency; the two routes are preserved, neither authorized; `mx_cell` untouched; numerical reserve; no width exploration.

## 5. Architecture handoff: pinned read-only evidence for the architecture owner

Repository `aix-pe`, branch `main`, at the commit that carries this document (docs/167 and the final feasibility documents are unchanged since `65e5e26`).

| document | content | class of statement |
|---|---|---|
| `docs/167_pe_working_set_and_region_granularity_handoff.md` | storage classes, WS-1 to WS-12, authorization-region semantics, AR-1 facts, answers | each line carries its class: APPROVED ownership requirements (docs/60 revision 5); IMPLEMENTED mechanisms (committed RTL parameters and the recorded configuration); PROPOSED PE-2 mechanisms (docs/112, 115, 122, 125, 128: no RTL); NOT SPECIFIED system-level responsibilities |
| `docs/163`, `docs/171` | formal evidence | machine-checked results with their sizes and assumptions |
| `docs/165`, `docs/173` | model agreement with reference 2.0 | sampled and directed software evidence |
| `docs/166` | proxy-library mapped timing | ASAP7 proxy; not target technology |
| `docs/164` | R1 disposition and candidates | sampled numerical evidence within its coverage |
| `docs/172` | IO-K contract proposal | PROPOSAL |
| `docs/101` sections 10 to 12 | obligation register | all OPEN unless stated |

**Not claimed:** that the eight-entry authorization table supports any modelled schedule (the mapping AR-1 is not established); any change of L1 capacity or region-table capacity (none). Preserved: region-mapping, generation-safety, issuer and forward-progress obligations.

## 6. Reporting and CI

The deterministic aggregation migration stands as accepted. **CI: NO RESULT — ACCOUNT BILLING REFUSAL; nothing triggered.** Commits pushed without CI since docs/169 (all `[skip ci]`): `6389966`, `b6ebd56`, `4d8dd9a`, `90eb288`, `1b6a564`, and the commit carrying this document. Nothing will be triggered until billing restoration is confirmed and a named revision and workflow are explicitly released.

## 7. Execution accounting (independent; nothing carried from any earlier budget)

| activity | authorized | used |
|---|---|---|
| final targeted formal activity | 3,600 solver-s; 900 s per check | 1,305.9 s; longest 900.0 s (one timeout, preserved); 28 solver checks, 14 structural checks (Yosys elaboration, no solver) |
| AE-14 corrections | 24 software configuration executions | 20 (16 regression + 1 oracle + 2 compatibility + 1 development); 0 failures |
| mapped synthesis, STA, placement, timing sweeps | none | none |
| RTL simulation, generic synthesis, RTL changes, `mx_cell` modification | none | none |
| model download, activation capture, full R1 rerun, numerical exploration | none | none |
| Docker regression, CI, storage cleanup | none | none |
| depth-20 bounded check; whole-engine miters | not to be run | not run |

## 8. Updated obligation register

docs/101 section 12: S1-F OPEN with refinement and applicability on record; AE-4 OPEN (whole-engine equivalence not established; premises listed); AE-6 / T-1 with the owner's proxy-level disposition; AE-14 PARTIAL with corrections submitted; IO-K OPEN with the contract proposal; AR-1 and the progress and generation obligations preserved.

## 9. Decisions requested

1. Whether refinement (REF), applicability at the candidate configuration (S1C at 64 x 64) and the stated assumptions suffice to close the Stage 1 formal obligation, given the residual identity-by-inspection of four conditions and the guards; or whether that residue is to be closed first.
2. Whether the compositional W = 48 / W = 56 argument is accepted at the reduced sizes, and what is required at 64 x 64 for the job-length invariant (its induction timed out at 900 s; a decomposition per row or per column is the obvious route, not attempted).
3. The IO-K contract proposal (K-1 to K-6) and its place in the contract amendment.
4. Review of pe2-n2.0 and the standing of AE-14.
5. CI: billing; then a named revision and workflow.
6. Still open from earlier reviews: T-1 target-technology feasibility and AC-76; AE-1 (Stage 5); AR-1; independent review of the OB-2 / OB-3 composition; the AC-70 amendment; OB-8.
