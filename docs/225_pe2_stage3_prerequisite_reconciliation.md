# 225. PE-2 Stage 3: final prerequisite reconciliation and approval matrix

> Status: **RECONCILIATION RECORD** (owner, docs/224 section 2). Each item of docs/223 section 3 is reconciled against the governing inputs: the release decision docs/224 (controlling), the architecture's isolated Stage 3 numerical contract `aix-arch` `docs/120-final-isolated-stage3-numerical-contract-b56.md` clauses E3-1 to E3-61 at revision `d3c19951` (read with `git show` only; `aix-arch` not modified), and `aix-pe` at `d315f5d`. An item is marked MET only where a decision or an approved text settles it; "implementation is authorized" is never the reason. Written before any tool change, bench change, RTL or execution of the stage. Nothing was run for this document.

## 1. Numerical items

| id | requirement (docs/223) | settled by | disposition |
|---|---|---|---|
| U-N1 | adoption of B, or explicit authorization of Stage 3 as isolated, reversible design work | docs/224 section 1: "B56/S24 is approved for isolated, reversible Stage 3 implementation only"; normative adoption NOT authorized | **MET by the second alternative.** Architecture A stays normative; W 48 stays the production default |
| U-N2 | the one-job semantics with references | docs/224 section 3 (W 56, S 24, KMAX 128); E3-33 to E3-45 | **MET.** E3-35 to E3-43 are the arithmetic of the existing cell and converter with the references in the place of the block maxima; docs/200 section 4 agrees clause by clause |
| U-N3 | legal reference value range | docs/224 section 3; E3-5 to E3-7: integers 1 to 254 | **MET; fixed for this contract** (a different domain is a contract revision). Operand classes keep their own semantics: zero, subnormal, infinity and NaN have effective exponent 1 by E3-3 and their results by E3-42, E3-43, not by the range |
| U-N4 | the checker | E3-56, E3-59: the reference function evaluated with the same references; in `aix-pe` the model pe2-n2.0 (`model/pe2/numerics_n2.py`, unchanged since `65e5e26`-era records; its sha256 goes into every manifest) | **MET** |
| U-N5 | atomic refusal against the numerical contract (N-R1 to N-R3) | section 3 below | **MET, with ONE conflict between the governing inputs resolved by the stated precedence** |
| U-N6 | product-error outcome at an isolated engine | E3-20, E3-34, E3-44; docs/224 section 6 | **MET:** not launched, no output row, nothing accumulated, an error indication. Refusal before acceptance and failure after acceptance are distinct (section 3, R-5) |

## 2. Clause-level items

| id | clauses | governing text now | disposition |
|---|---|---|---|
| U-C1 | conventions; K extents; legal shape | E3-1, E3-2; docs/224 section 4.1 | **APPROVED as a NAMED HARNESS ASSUMPTION (NA-K).** Not an implemented or verified guarantee; IO-K OPEN |
| U-C2 | one-job lifecycle | E3-1, E3-20, E3-29, E3-44 | **APPROVED** for one job. Product-level lifecycle is not Stage 3 |
| U-C3 | reference consumption, validity, missing, invalid, NUM-V (docs/183 PA-R1 to PA-R10) | E3-5 to E3-25, E3-33 to E3-48 replace them for this stage | **APPROVED in the E3 wording**, with section 3 for PA-R3, PA-R6, PA-R7 |
| U-C4 | reference lifetime in the engine | E3-26 to E3-29; docs/217 RC-L1, RC-L2 | **APPROVED** |
| U-C5 | reference configuration | docs/224 section 5 (revision 2 approved, with controlling atomic-refusal semantics); E3-13 to E3-32 | **APPROVED**; the remaining choice is settled by E3-50: a job that uses no references is launched only with the configuration EMPTY |
| U-C6 | outcome classes at an isolated engine; single-job converter compatibility | E3-49 to E3-58; docs/224 section 4.3 | **APPROVED**, restricted to the sign-extended 48-bit converter domain; full-range W 56 converter OPEN |
| U-C7 | references are harness inputs; no producer assumed | E3-12, E3-33, E3-47; docs/224 section 4.2 | **APPROVED.** Every isolated result is conditional on correct association; the binding chain is not established by this stage |

## 3. Atomic refusal: reconciliation of the governing inputs

| # | question | docs/120 (written against `aix-pe` `85e63ed`, before the owner's atomic-refusal decision) | docs/224 section 5 (controlling) | resolution used |
|---|---|---|---|---|
| **R-1** | does a refused write make the configuration unusable? | **E3-19: yes** ("a configuration in which any write was refused is UNUSABLE ... No sequence that contains a refused write yields a committed configuration"); E3-4 and E3-24 name that state | **no:** "a refused operation does not implicitly advance configuration state"; "an invalid overwrite preserves the existing legal value and completeness state"; "a refused write does not modify committed or staging reference state" | **CONFLICT between two governing inputs; resolved by the precedence the release states** ("the explicit decisions and restrictions in this release as controlling requirements"). **E3-19, the UNUSABLE state of E3-4, and the second half of E3-24 are NOT implemented: a refusal leaves the configuration state unchanged.** Not a new semantics: it is the release's own text. Flagged for the acceptance review, because the architecture text and the release differ and `aix-arch` is not mine to change |
| R-2 (N-R1) | is presenting an illegal reference merely refused? | E3-16: establishes nothing | "an invalid write to an empty index leaves that index invalid" | refused; the index stays unwritten; the environment may write it legally afterwards. The product is not invalidated by the attempt |
| R-3 (N-R2) | wrong-length vector | E3-14 (index outside the axis range: refused write); E3-18 (the written set must be exactly the job's: refused commit); E3-20 (no launch without commit: product error) | "a refused commit establishes no new committed validity" | too long: a refused write (outside the axis range) or a refused commit (inside the range, beyond the job). Too short: a refused commit. **The engine observation that corresponds to the model's INVALID_REF_FORMAT is: no committed configuration exists, and a reference-using start is refused with the error indication, no row.** A refused commit is a refusal, not a protocol fault |
| R-4 (N-R3) | duplicate write | E3-14: refused "with the same or another value"; E3-16: the first value stays | "define duplicate-write behavior explicitly" | **a second write to an index already written since the configuration was last EMPTY is REFUSED whatever its value; the first value and the written indication stay; the state stays OPEN; the set can still be completed and committed.** No protocol fault is specified |
| R-5 | refusal, fault, invalidation | E3-23 to E3-25; E3-34 | section 6: an illegal block detected before acceptance is refused without changing product state; a violation after acceptance follows fault semantics; no corrupted product publishes | three distinct engine outcomes: (a) REFUSED configuration action: no effect; (b) REFUSED start (wrong configuration state or shape of the configuration): not staged, error indication, no effect on configuration, mode or any live job; (c) LAUNCH-CHECK FAILURE of an accepted reference-using job: not launched, no row, nothing accumulated, error indication, and the job's references are discarded with it (the configuration returns to EMPTY: the job has ended in error, E3-29 read with E3-34). **(c) is the implementer's reading of two clauses together; flagged** |
| R-6 | no protocol fault | - | "distinguish atomic refusal from separately specified protocol faults" | none is specified by any governing input; none is implemented |

No other difference between docs/120 and docs/224 was found. **No substantive numerical or contract decision remains unresolved for the isolated stage**; R-1 and R-5 (c) are reported with the submission.

## 4. Stage-contract items and the three prerequisites

| id | requirement | disposition |
|---|---|---|
| U-S1 | one final stage-contract text | **docs/226**, assembled in this commit |
| U-S2 | preregistration before execution | **docs/227**, committed with the plan file before any applicable implementation or execution |
| U-S3 | budget release | **RELEASED by docs/224 section 7:** 188 + 47 = 235 simulation runs; 9,900 solver-seconds at 900 s per check; 6 synthesis runs |
| U-S4 | first infrastructure tasks | authorized (docs/224 sections 8, 9): map annotation with ONE invocation of `test_cprov.py`; candidate-bench readiness assessment and adaptation |

| prerequisite (docs/192) | disposition | basis |
|---|---|---|
| **P-1** numerical architecture | **MET for isolated, reversible Stage 3 work only** | U-N1. Not adoption of Architecture B |
| **P-2** (with P-3) clause approval | **MET for the Stage 3-applicable clauses**, in the E3 wording and with section 3 | U-C1 to U-C7; U-N5 |
| **P-5** stage contract, preregistration, budget | **MET on the commit of docs/226 and docs/227** | U-S1 to U-S3 |
| P-4, P-6 to P-9 | MET as before (P-7 to P-9 within scope) | docs/223 |

## 5. Regression records, as instructed

| revision | result | scope |
|---|---|---|
| `85e63ed` | 300 passed | three solver-invoking files excluded; preserved within that scope |
| `d315f5d` | 282 passed | four files excluded: the three solver-invoking files and `test_cprov.py`. **The provenance tests were NOT re-established at `d315f5d`** |
