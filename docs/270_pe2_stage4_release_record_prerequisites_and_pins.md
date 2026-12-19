# 270. PE-2 Stage 4 release record: the ten release prerequisites, the exact contract pins, and the non-author review of the final reconciliation

> Status: **RELEASE RECORD (owner, docs/267 section 10).** Documentation only up to and including the commit that carries this file; nothing was built, elaborated, simulated, solved, synthesized or installed before it. **Finding of this record: the ten prerequisites are SATISFIED, with one recorded reading (item 4 below). Under docs/267 section 10 ("if these prerequisites are satisfied, proceed directly to Stage 4 implementation under this authorization; no further general release confirmation is required") Stage 4 implementation proceeds from the commit after this one, in the sequence of docs/267 section 11.** This is the implementer's finding against the owner's stated conditions, not a new approval.

## 1. Pins

| | pin |
|---|---|
| architecture-side contract | `aix-arch`, file `docs/139-stage4-isolated-persistent-product-numerical-contract-r3-final.md`, E4 revision 3 (clauses E4-1 to E4-101), **commit `4f6c7f9b39211b629b126df9b581c7b30c86da44`**, git blob `b4fb8df870e08185f4ce5c568464a37252526d38`, sha256 of the file `ca6a9a3bc8fa1ceaffcd98df7bea483c4a547751b9545d79951730f61b944311`; branch `arch/pe2-product-accumulation-adr` (not its main). Declared "final, immutable" by the architecture side (its docs/140 section 1, at `6ca5be4e`). Read with `git show` only; not modified |
| PE contract | **S4C r3** = docs/255 + docs/263 + docs/266 section 2 + docs/268 section 1, at the commit that carries this file |
| acceptance matrix | docs/259 + docs/265 section 1 (MX-1 to MX-10) + docs/269 (MX-11 to MX-16, section 2.1, comparator CK-1 to CK-10) |
| owner's decisions | docs/262, docs/267 |
| immutable Stage 3 engine | `pe2/stage3/rtl/mx_stream_r.v`, sha256 `2cd7c9f35f988603b56e39b691d8c198fa64bcf8e6f542c9c30700fdef51456c`; not edited in Stage 4 |
| unit-test baseline | 335 passed at `7aed78a`, four files excluded (`test_vinfra.py`, `test_pe2_s21_cone.py`, `test_pe1_4_closure.py`, `test_cprov.py`); the excluded tests are not re-established |

## 2. The ten prerequisites

| # | prerequisite (docs/267 section 10) | status | where |
|---|---|---|---|
| 1 | pin the final architecture contract revision containing the approved mode-change and evidence-by-proof-type amendments | **MET.** Revision 3 contains both (E4-66 parts (a) to (e); E4-95) and the two-product SPLIT requirement (E4-65, E4-67) | section 1 |
| 2 | complete clause-by-clause mapping against that immutable revision | **MET.** 101 clauses; none differs. Method stated (revision 2 read in full; revision 3 compared by program, the eight changed clauses read in full); the reviewer read all 101 clauses of revision 3 independently | docs/268 section 2 |
| 3 | preserve and reconcile the complete contradiction and decision matrices | **MET.** CX-1 to CX-20 and J-1 to J-21, every one with a final disposition; the earlier matrices (docs/256, docs/261, docs/264) are unchanged | docs/268 section 3 |
| 4 | resolve every mandatory Stage 4 semantic contradiction | **MET, with one reading recorded.** No clause of E4 revision 3 differs from S4C r3. The reading: for a FAULTED product cleaned up by an ABORT, E4-62 ("a held error is cleared") and E4-64 ("the held ERROR persists until its cleanup has completed") are read together: the error ends when the cleanup the abort requests has completed. This is the S4C r2 text (AM-7, AM-9) to which the architecture side aligned E4-64. Observable consequence: only the duration of the error indication after such an abort. **Submitted with the acceptance package as a named item; it does not stop the implementation** | docs/268 AM-25 |
| 5 | classify deferred mechanisms and named issuer assumptions | **MET** | docs/268 section 4 |
| 6 | all remaining release-critical decisions explicitly approved or resolved by an approved controlling requirement | **MET.** Not addressed by the owner and labelled so, none release-critical: J-18 (baselines and widths: the PE's plan), J-20 (slack figure), J-21 (mode independence as a separate proof). Nothing unaddressed is marked approved | docs/268 section 3.2, 4.3 |
| 7 | final acceptance matrix including the mandatory SPLIT coverage | **MET** | docs/269 sections 1, 2, 2.1 |
| 8 | define the verification-only tuple comparator and its acceptance requirements | **MET** | docs/269 section 3 |
| 9 | non-author static review of the final reconciliation, including the previously unreviewed addendum | **MET**, with its independence limitations | section 3 |
| 10 | commit the final release record with exact architecture and PE contract pins | **MET by the commit that carries this file** | section 1 |

## 3. Non-author static review (read-only; before this commit)

| | |
|---|---|
| reviewer | a separate agent instance that wrote none of the documents; briefed in writing by the author with six tasks (independent mapping of all 101 clauses; conformance with docs/267 sections 2 to 9; internal consistency of S4C r3 and identity with the accepted engine for all-SINGLE operation; the addendum docs/266; the matrix docs/269; the prerequisites) |
| **independence limitations** | **same model family as the author; briefed by the author; reading, text comparison and integer arithmetic only. Not independent toolchain verification. Not human sign-off. Not the owner's review** |
| verified by it | the two architecture revisions differ in exactly eight clause texts; it read all 101 clauses of revision 3; the blob identifier of the pin (by hashing); the arithmetic of the allocations and of the bound; the engine hash; the quotations of docs/266; all-SINGLE readiness, refusal, abort, mode flush and configuration blocking against the engine |
| not checked (its statement) | docs/256, 257, 258, 261 and their derivations; architecture docs/135, 136, 138 beyond text search; the Stage 3 contract texts; `win2f32`; engine lines 263 to 428 beyond a skim; `model/` beyond the existence of two functions; the unit-test baseline; whether the repositories are pushed |

| # | finding (its ranking) | disposition |
|---|---|---|
| F-1 | MAJOR: a product state CLEANUP that I had added (after an abort: not an error; starts and configuration actions refused) was mapped as equal to the architecture text but was a PE-only semantic without an owner decision; for a faulted product cleaned up by abort the architecture text is ambiguous | **FIXED: the state is WITHDRAWN.** S4C r3 keeps the r1 and r2 text (abort of a LIVE or FINAL product: IDLE, the discarded work runs out as an aborted job does in the accepted engine; faulted product: ERROR until the cleanup has completed). The remaining reading is recorded (section 2 item 4) |
| F-2 | MAJOR: one amendment still called the pinned reference function "the arbiter of converted results", against docs/267 section 3 and E4-70 revision 3; what forms the validated tally was not stated | **FIXED:** the clauses are authoritative; the tally is formed from the checker's own converted result; pinned functions are cross-checks |
| F-3 | MAJOR: the mode-change text omitted two conditions of the accepted engine (the starter's own configuration must be EMPTY; a change to FULL only through partition 0), and one mandatory test case was unreachable (a committed unused configuration in EACH partition at a legal change) | **FIXED:** AM-22 states both; MX-12's case is the other partition's committed configuration, plus the refused case |
| F-4 | MAJOR: the contract-level pin named the revision 2 file | **FIXED:** AM-30 and section 1 name docs/139 at `4f6c7f9b` |
| F-5, F-6 | MINOR: clauses not updated for the new state; cleanup completion timing and same-cycle order unspecified | moot for the state (withdrawn); timing and order added to the deferred-mechanism table with their fixed semantics |
| F-7 | MINOR: my rewording of one ordering invariant ("drainable") was false for discarded rows | **FIXED:** "no row can be OFFERED before the successful launch of the LAST" |
| F-8 | MINOR: three things the comparator needs are not in the numerical clauses (operand format and decode; zero contribution of NaN and infinity operands; the definition of the three flag bits) | **FIXED:** their authority is named (the accepted unchanged single-job arithmetic); CK-10 added |
| F-9 | MINOR: a statement over an interval was given a one-step evidence type | **FIXED:** IND for the interval, stated on the other partition's own state |
| F-10 | MINOR: that the SPLIT coverage fits was asserted, not shown; the plan's 600 s steps are not granted | run-to-item statement added; the two 600 s exceptions recorded as NOT approved; the formal fit stays "not known" and the deficit rule stands |
| F-11 | MINOR: "replaces" suggested the original M-11 evidence was dropped | **FIXED:** "extends" |
| F-12 | MINOR: J-18 labelled resolved by a controlling requirement on weak grounds | **FIXED:** not addressed; not release-critical; the PE's plan |
| F-13 | MINOR: the seven-field form was not repeated for items whose disposition changed | the "blocks release" field stated (NO for every item); the other fields remain in docs/264 |
| notes | a wrong note on the slack clause; "nothing else changes the mode" (reset does); the shared operand buffer as a coupling; docs/266 had missed two revision 2 differences (E4-64, E4-98), which revision 3 removed | corrected; recorded |

**For the third time a reader found major defects in text I had just written, one of them a semantic I had introduced without authority.** The implementation reviews ordered by docs/267 section 11 (properties, assumptions and harness before formal execution) are therefore not a formality.

## 4. What is now in force, and what is not

| | |
|---|---|
| authorized | Stage 4 implementation and verification in the sequence of docs/267 section 11; each execution campaign preregistered before its first attempt; a non-author review of properties, assumptions and harness before formal execution |
| budgets in force | 236 simulation attempts; 11,290 solver-seconds (8,890 mandatory in separate allocations, 1,800 supporting, 600 diagnostic); 4 synthesis attempts; 300 s per check by default (docs/269 section 4) |
| not authorized | a second solver; toy-tool runs; Stage 5; full-range W 56 conversion; W 64 RTL or width DSE; any change to `aix-arch`, `aix-isa`, `aix-compiler`, production defaults, the PE-1.5 closure tag, `model/`, the Stage 3 engine or closed Stage 3 execution; CI (NO RESULT — ACCOUNT BILLING REFUSAL; not triggered) |
| preserved, open | IO-K; IO-F1 to IO-F5; OB-2, OB-3, OB-8; AC-70, AC-73, AC-76; G-2; distributed Reference–Operand Binding; AE-1 full-range W 56 converter correctness; the two Stage 3 limitations VL-1 and VL-2 (carried as M-6 and M-8) |
