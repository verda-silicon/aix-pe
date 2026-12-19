# 260. PE-2 Stage 4: proposed implementation sequence; revised verification plan and execution budget (r1); review plan

> Status: **PROPOSAL r1, documentation only** (owner, docs/254 sections 14, 15). It supersedes docs/253 sections 1 to 3. **The earlier figures (220 simulations, 14,100 solver-seconds, four synthesis runs) are NOT RELEASED; these revised figures are a proposal and are not released either. No execution is authorized.** Contract docs/255; acceptance matrix docs/259.

## 1. Proposed implementation sequence

| step | content | gate |
|---|---|---|
| I-0 | joint decisions of docs/261 section 3 taken; the contradictions of docs/256 section 3 resolved; contract S4C approved; **review RV-1 done** | before anything else |
| I-1 | governing stage contract and preregistration: exact runs and checks, `needs` relationships, limits, routes per criterion (docs/259 section 3), stop conditions | committed before any RTL, harness or execution |
| I-2 | infrastructure: runners on the shared policy (policy 2); preflight builds; parameter map entry; the reference checker (integer accumulator, flags, scale per element; block partition; D48 classification) | mock-process self-tests only |
| D-1 | ENG-P with the full interface, every start SINGLE: compatibility FIRST | M-1, M-2. **A single-job difference that is not understood stops the stage** |
| D-2 | product state machine, local legality, K accounting | M-3 (lifecycle group), M-4, M-7 |
| D-3 | persistent accumulation: initialization only by FIRST, ownership across blocks, no drain before LAST, finalization | M-5 premises; M-9 |
| D-4 | reference lifetime over the product; scale path (mechanism as decided); launch check for every block | **M-6, before any multi-K numerical result is cited; review RV-2 before the formal execution** |
| D-5 | fault, held error, acknowledgment, abort | M-8, M-11 |
| D-6 | bounded multi-K differential set; long-K accounting on a reduced engine | M-10, M-4 |
| D-7 | concrete-engine applicability at the three configurations; verification obligations; supporting synthesis attribution | M-12; VO results |
| D-8 | **review RV-3**; submission; stop | no following stage is started |

ENG-P is written once with its full interface; D-1 to D-5 are orders of verification. Functional RTL commits are separate from verification-code commits.

## 2. Revised verification plan

### 2.1 Simulation (unit: runs)

| group | content | serves | class | proposed runs |
|---|---|---|---|---|
| P-H | pinned bench, ENG-P all SINGLE: 16 recorded workloads at H at W 48 and 8 of them at W 56; 14 at C at W 48 and at W 56 | M-1 | mandatory | 52 |
| P-R | Stage 3 directed, reference-enabled and auto-reference runs on ENG-P, all SINGLE | M-2 | mandatory | 30 |
| P-L | directed product lifecycles; legal reuse; both baselines; three configurations | M-3 | mandatory | 28 |
| P-K | K accounting: unequal lengths, exact completion, overrun, premature finalization, FIRST not shorter than the total; **KT = 32,768 on reduced engines** (4 x 4 / KMAX 4; and 4 x 4 with the candidate KMAX = 128), **tuple-compared, with data attaining both signed extremes**; the converter boundary KT = 129 / 130 | M-4, M-5 | mandatory | 18 |
| P-X | refusal per reason; fault on FIRST, CONT, LAST; held error, acknowledgment; abort in LIVE, FINAL, ERROR; concurrent earlier completion; cross-partition | M-7, M-8, M-9, M-11 | mandatory | 36 |
| P-N | bounded multi-K differential set (docs/259 M-10) | M-10, M-6 | mandatory | 30 |
| | | | **mandatory planned** | **194** |
| P-E | observation: illegal shapes; products leaving D48 | VO-6, S-4 | supporting | 6 |
| contingency | for MANDATORY groups only: a rerun under a new name after a corrected defect, or to close a coverage gap found by observation. Never for supporting runs | - | mandatory class | 36 |
| | | | **proposed limit** | **236** |

### 2.2 Formal: separate allocations (solver-seconds); dependency-aware stopping; no retry

Default maximum per check: **300 s.** Exceptions up to 600 s are listed with their justification.

| allocation | property group (docs/259 PP-2) | serves | checks (types) and `needs` | proposed |
|---|---|---|---|---|
| **MA-1** | compatibility: two product machines (against the existing engine; against ENG-R) | M-1, M-2 | per machine and configuration: base -> step; cover; control. 16 x 16 needs 4 x 4's step; 64 x 64 needs 16 x 16's | 2,520 |
| **MA-2** | (a) product lifecycle | M-3, M-9 | IND per configuration; the 64 x 64 route (T-b) needs 16 x 16 | 760 |
| **MA-3** | (b) accepted and accumulated K accounting; refusal | M-4, M-7 | IND (ghost KC), REL, CMB; needs MA-2's step at the same configuration | 750 |
| **MA-4** | (c) persistent arithmetic bound: cell IND to the limit; term-count IND | M-5 | cell: base -> step, cover, control. Term count at a SYMBOLIC cell index (not per row): needs MA-2, MA-3 | 1,040 |
| **MA-5** | (d) reference lifetime | M-6 | IND; needs MA-2 | 760 |
| **MA-6** | (e) scale association: ghost comparison (REL / IND), scale CMB, selector | M-6 | needs MA-5's step | 1,050 |
| **MA-7** | (f) failed launch and product invalidation; held error; abort | M-8 | REL from any state (no base); IND for ERROR and for release-once; needs MA-2 | 1,440 |
| **MA-8** | (g) partition independence | M-11 | REL (two-run form) | 570 |
| **MA-9** | (h) concrete-engine applicability | M-12 | STR, no solver: one negative control per kind, then the three configurations | 0 |
| | | | **mandatory total** | **8,890** |
| **SA-1** | supporting: route T-a at 64 x 64; free-reset variants; interface assertions with and without aborts; stall invariance | VO-1 to VO-5 | each needs the mandatory result it extends | 1,800 |
| **DG** | diagnostic reserve (section 2.4) | - | - | 600 |
| | | | **proposed total** | **11,290** |

How the mandatory figures are made up (sums of per-check LIMITS; a limit is a ceiling, not an expected cost; 4 x 4 checks 30 s, 16 x 16 checks 60 s unless stated, 64 x 64 checks 300 s unless stated):

| allocation | 4 x 4 | 16 x 16 | 64 x 64 route | sum |
|---|---|---|---|---|
| MA-1 | 8 x 30 | 8 x 60 | 2 x (base 300 + step 600) | 2,520 |
| MA-2 | 4 x 30 | 4 x 60 | base 100 + step 300 | 760 |
| MA-3 | 5 x 30 | 5 x 60 | 2 x 150 | 750 |
| MA-4 | cell 4 x 30; term count 4 x 30 | 4 x 100 | base 100 + step 300 | 1,040 |
| MA-5 | 4 x 30 | 4 x 60 | base 100 + step 300 | 760 |
| MA-6 | 5 x 30 | 5 x 60 | 2 x 300 | 1,050 |
| MA-7 | 6 x 30 | 6 x 60 | 3 x 300 | 1,440 |
| MA-8 | 3 x 30 | 3 x 60 | 1 x 300 | 570 |

Whether these allocations SUFFICE is not known: Stage 3's per-row decomposition of the simpler job-length invariant cost 2,305.0 s for 125 checks, which is why the term count is planned differently here; if the planned route does not complete, M-5's term-count part is NOT MET at 64 x 64 by proof and that is what will be reported.

Rules: a supporting or diagnostic check never draws on a mandatory allocation, and the reverse; nothing is transferred; unused seconds expire; one batch per allocation; every dependency is a `needs` entry; a timeout or failure stops the attempt and its dependents only; an infrastructure failure, a failed negative control or an unreached cover stops the batch; a timed-out name is final.

| exception to 300 s per check (to be approved individually) | justification from the record |
|---|---|
| the two product-machine steps at 64 x 64 in MA-1: 600 s each | the same kind of check took 396.8 s on ENG-R at 64 x 64 (docs/228) |
| none other. (My draft also asked 600 s for a monolithic 64 x 64 term-count check and justified it with a record of the analogous check NOT completing; the non-author review pointed out that this is no justification. It is withdrawn: the term count is planned at a symbolic cell index on a cut model, 300 s) | every other 64 x 64 check of Stage 3 that completed took under 100 s on a cut model |

### 2.3 Synthesis

Supporting only (S-1): 2 runs proposed, 2 contingency; **proposed limit 4.** No mandatory criterion depends on synthesis.

### 2.4 Diagnostic reserve (at most 600 s; proposed, with its purpose and stop rule)

| | |
|---|---|
| purpose | to LOCATE the source of a timeout of a mandatory check, because Stage 3 ended with five unexplained timeouts and one refuted guess |
| what may be run | only checks preregistered in a committed amendment AFTER the timeout, each a STRICT SUB-PROBLEM of the timed-out check at the configuration where it timed out (the smaller configurations will normally have passed already): one property of the group alone; the group without one named state element |
| what may NOT be run | the timed-out check again under any name; the same property set on the same model with a longer limit; anything whose purpose is to establish a criterion |
| stop rule | at most three diagnostic checks per timed-out mandatory check; at most 100 s each; the reserve ends when 600 s are used or when one diagnostic check completes and names a candidate; its result is reported as a diagnosis, never as evidence for a criterion |
| what follows a diagnosis | a reformulated mandatory check is a NEW name in a committed amendment and uses what is left of ITS mandatory allocation; if nothing is left the criterion is reported NOT MET |

### 2.5 What is accounted, explicitly

| activity | counted how | charged to |
|---|---|---|
| infrastructure self-tests (pure Python, mock processes) | number of tests and result, per commit | nothing; no design tool runs |
| model construction and elaboration (formal models, structural elaborations, simulation benches, parameter read-back) | every build recorded: model, hash, wall time, outcome; a failed build is a recorded preflight refusal | not solver budget; **reported as a count and as wall time.** Estimate from Stage 3: a 64 x 64 abstract model about 140 s, a 64 x 64 structural elaboration with real cells 70 to 330 s, a 64 x 64 bench build about 30 s; in the order of 60 builds |
| solver attempts | every started check, with its cost; a timed-out check at its limit; an attempt without a result at its full limit | its allocation |
| simulation runs | every started run, also one that fails for an infrastructure reason | the run limit |
| synthesis runs | every started run | the run limit |
| toy-tool runs | **none unless separately authorized** | - |

These figures are estimates from Stage 3's records; nothing was measured for Stage 4.

## 3. Stop conditions (proposed)

| # | condition | action |
|---|---|---|
| 1 | a single-job or tied-off difference not understood | stop the stage |
| 2 | a design defect of ENG-P | stop the affected work; report; correction as a new functional commit with the affected compatibility evidence repeated |
| 3 | an accumulator outside the range of docs/257, or a term count above KA, for any product | stop M-5 and M-10 claims |
| 4 | a row or completion of an invalid, faulted or incomplete product | stop M-8, M-9 claims |
| 5 | a required-evidence item that cannot be produced within its allocation | the criterion is NOT MET; no substitution; no automatic use of the diagnostic reserve |
| 6 | a conflict between the contract and an approved Stage 3 semantic not marked as an amendment | stop the affected work; report |
| 7 | a budget limit | stop that class or allocation |

## 4. Second toolchain: where it would materially help (identification only; **nothing is installed or run**)

| critical obligation | what a second tool would add | value |
|---|---|---|
| M-5, the cell-level bound to 32,768 terms | a second SMT solver behind the same front end checks the one small proof the whole overflow argument rests on | **high for its cost:** a small model, a decisive claim |
| M-6 and M-8 (the two obligations that timed out in Stage 3) | a different solver (bit-vector / array oriented) on the same models: the Stage 3 timeouts were all on one solver, and the cause was never established; a second solver could separate "hard problem" from "solver-specific" | **potentially high; unknown.** It is a diagnostic value, not independence of the proof |
| M-12 structural correspondence | a second SYNTHESIS front end would test that the netlist identity is not an artefact of one elaborator | moderate; the comparison code itself would need porting |
| M-10 differential simulation | a second simulator for a subset of the bounded set | moderate: the reference function is already an independent implementation of the arithmetic |
| everything else | - | low |

Whether any of this is authorized, and which tools, is the owner's decision (docs/261 J-11). Which solvers or simulators are installed on the machine was NOT checked in this round.

## 5. Review plan (proposed)

| review | when | scope | by whom |
|---|---|---|---|
| **RV-1 contract and arithmetic bound** | before the implementation release | S4C (docs/255) for internal consistency and for consistency with accepted Stage 3 semantics; the clause mapping and its contradictions (docs/256); **the signed W 56 derivation and its premises, and the K <= 129 derivation (docs/257)**; the K accounting semantics, lifetime conditions and error lifecycle (docs/258); the acceptance matrix for criteria without their own required evidence (docs/259) | a reviewer who did not write them |
| **RV-2 properties and assumptions** | before any formal execution | every property file against the RTL and against the clause it serves; every assumption and cut point; the `needs` graph; base / step correspondence; non-vacuity and negative controls; that no property is false of the design (a false property cannot be rerun) | non-author |
| **RV-3 evidence and concrete-engine correspondence** | before the acceptance submission | every criterion against its required evidence as actually produced; routes to 64 x 64; the structural correspondence; compositions and their non-circularity; unsupported claims | non-author |

| independence limitations, to be disclosed with every review | |
|---|---|
| reviews available to this work so far | separate agent instances of the SAME MODEL FAMILY as the author, briefed by the author, reading only (docs/240, docs/245 section 7). They found real defects; they share the family's blind spots |
| not provided by them | independent toolchain verification; human sign-off |
| RV-1 in this round | **an RV-1 of the documents of this round was made before this commit and is recorded in docs/261 section 5; it is of the kind just described and is not the owner's review** |
| what would be stronger | a human reading of docs/257 (short, checkable by hand) and of the X-clauses; a differently sourced reviewer; the second-solver check of section 4 |

Decisions that only the project owner can take are listed in docs/261 section 3.
