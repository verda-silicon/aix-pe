# 223. PE-2 isolated Stage 3: final readiness package (what is settled, what exactly is still unresolved) and submission

> Status: **SUBMISSION; STOPPED FOR THE JOINT STAGE 3 RELEASE DECISION** (owner, docs/220 item 10). Documentation only: **no elaboration, simulation, solver execution, synthesis, STA, DSE or functional RTL implementation was made in this round; no bench was executed or modified; no tool or map was changed; no test that elaborates anything was run** (section 5). `aix-arch` was not read or modified in this round; the tag `pe1_5-conditional-closure` (`be36f63`) is unaltered; production defaults unchanged; Architecture B is not adopted; CI: NO RESULT — ACCOUNT BILLING REFUSAL, not triggered. This is not a feasibility proposal: it lists what an isolated Stage 3 release still needs, item by item.

## 1. This round's delta

| owner's item (docs/220) | where recorded |
|---|---|
| 1, 2 provenance COMPLETE; equivalence disposition CONFIRMED with its preserved limits; budgets expired | docs/221 section 1; register section 19 |
| 3 clarification CC-1 of RW, CW, KW; the anomaly; the cover interpretation; the ordering rule | docs/221 sections 2, 3 |
| 4 admission by protected manager-issued authorization evidence with local validation | docs/222 section 1 |
| 5 safe RELEASE: Q2 behaviour preferred, Q1 if equivalent, Q3 fallback; two invariants | docs/222 section 2 |
| 6 four identities for Reference–Operand Binding | docs/222 section 3 |
| 7 baseline C workloads reconciled (14, one swapped); first infrastructure tasks | docs/222 section 4 |
| 8 reference configuration: atomic refusal (revision 3 of the invalid-write behaviour) | docs/222 section 5 |
| 9 planning ceilings accepted in principle, unreleased | docs/222 section 6 |

## 2. Settled for an isolated Stage 3 (nothing below needs further work before a release decision)

| | standing |
|---|---|
| configuration provenance | COMPLETE and mandatory (P-6 MET) |
| baselines the stage is checked against | Stage 1 and Stage 2 simulation records at configuration H; conditional compositional equivalence at the resolved candidate parameters, formal; **no candidate isolated-engine simulation evidence**: baseline C would create the first (P-7 MET WITHIN SCOPE) |
| verification infrastructure; software reference pe2-n2.0 | MET WITHIN SCOPE (P-8, P-9) |
| IO-K reading for isolated stages | DECIDED: named legal-shape harness assumption NA-K; IO-K itself OPEN with its integrated-stage deadline (P-4) |
| scope, deliverables D-1 to D-4, isolation, stop conditions | docs/200, as proposed |
| dual-baseline matrix; 188 planned runs; the 14 workloads | accepted in principle; docs/218, docs/222 section 4 |
| reference configuration mechanism | accepted in principle: revision 2 with atomic refusal |
| planning ceilings | 235 runs; 9,900 solver-seconds at 900 s per check; 6 synthesis runs; accepted in principle; NOT released |

## 3. Exactly what is unresolved for an isolated Stage 3 release

### 3.1 Numerical (prerequisite P-1 and its consequences)

| id | requirement | what is needed | owner of the decision |
|---|---|---|---|
| **U-N1** | the numerical architecture | EITHER normative adoption of product-wide accumulation (Architecture B), OR the owner's explicit authorization of Stage 3 as isolated, reversible design work ahead of adoption, as was done for Stage 2. Architecture A is normative today; B56/S24 is a design direction only | architecture owner; JOINT |
| **U-N2** | the one-job semantics with references that the stage implements and is checked against | approval of docs/200 section 4 as the stage's numerical definition: deficit alignment d = (ea - ee(a)) + (eb - ee(b)) at bit S - d with S = 24, truncation toward zero per product, W = 56, one conversion with the scale formed from the references, sticky special values, references absent = today's behaviour bit for bit | JOINT |
| **U-N3** | the legal reference value range | the working assumption 1 .. 254 is the architecture's (`aix-arch` docs/61 MD-1) and is frozen nowhere. The stage needs it fixed AS A STAGE PARAMETER (the check is parameterized), without freezing the metadata contract | architecture owner |
| **U-N4** | the checker | confirmation that the versioned model pe2-n2.0 is the pass criterion of S-C and of the invalid-format case, at a pinned version | owner |
| **U-N5** | atomic refusal against the numerical contract | the three questions of docs/222 section 5: N-R1 (is presenting an illegal reference merely refused, or does it invalidate the product), N-R2 (which engine observation corresponds to the model's invalid-format outcome for a wrong-length vector; is a refused COMMIT a refusal or a protocol fault), N-R3 (a conflicting duplicate) | JOINT |
| **U-N6** | the product-error outcome visible at an isolated engine | NUM-V's one-job part: what the engine shows when a launch check fails (no launch, no row, an error indication) is specified in docs/200; its relation to the outcome classes of docs/183 section 6 must be approved with them | JOINT |
| not required for this stage | full-range W 56 converter correctness (AE-1, Stage 5); persistent multi-K accumulation (Stage 4); slack policy (reported, never a pass condition) | - | - |

### 3.2 Clause level (prerequisites P-2, P-3)

| id | clauses the stage implements, NOT approved | note |
|---|---|---|
| **U-C1** | docs/183 section 0 (conventions) and section 1 (K extents), with PA-K2 and PA-K9 as the legal-shape contract that NA-K assumes | under review since docs/183 |
| **U-C2** | docs/183 section 2 (product lifecycle), restricted to one job | |
| **U-C3** | docs/183 section 3, PA-R1 to PA-R10: consumption, write-once, legal values, no underestimate enters a cell, completeness of the check, missing, invalid, NUM-V, no invalid product completes. **PA-R3, PA-R6 and PA-R7 must be re-read with atomic refusal (U-N5)** | the core of Stage 3 |
| **U-C4** | reference lifetime in the engine: docs/196 PA-R14 r1, PA-C4 r1 as far as one job shows them; docs/217 RC-L1, RC-L2 | |
| **U-C5** | the reference configuration: docs/207 sections 2 to 5 as revised by docs/218 section 4 and docs/222 section 5: RC-1 to RC-7, RC-8 r1, RC-9; and the one remaining choice: a START that claims no references while a configuration is OPEN or COMMITTED is not launched (proposed) | accepted in principle; clause approval outstanding |
| **U-C6** | docs/183 section 6 outcome classes, as far as an isolated engine shows them; PA-V7 single-job converter compatibility | |
| **U-C7** | reference consumer assumptions (P-3): references are HARNESS INPUTS; representation (value range, vector length, axis) stated as an assumption; no producer assumed | approved with U-C3 |
| not required for this stage | admission evidence (docs/222 section 1), SR-1 and SR-2, the four identities and the upstream binding guarantees, the PE reports, IO-G, the aliasing paths: all are integrated-stage requirements (Stages 7, 8) and stay OPEN with their gates | - |

### 3.3 Stage contract and release (prerequisite P-5)

| id | requirement |
|---|---|
| **U-S1** | ONE final stage-contract text, assembled from docs/200 (scope, deliverables, semantics, stop conditions), docs/207 (reference configuration, invalid-input groups), docs/218 (dual baseline, budget) and docs/222 (workloads, atomic refusal, first tasks), reviewed and approved. It does not exist as one document; writing it is the first step AFTER U-N and U-C are decided, so that it is written once |
| **U-S2** | the preregistration from it, before any execution: exact configurations H and C with their provenance labels; the 188 runs by group; coverage observations for arbitration and B-row loading at C; formal checks per obligation F-1 to F-6 **with essential checks ordered before supporting ones** (docs/221 section 3); acceptance; stop rule |
| **U-S3** | release of an execution budget within the accepted ceilings |
| **U-S4** | first infrastructure tasks inside that release, before any Stage 3 result: T-0a candidate-bench compatibility assessment (testbench adaptation reported separately from RTL; baseline C declared unavailable rather than approximated if the bench cannot drive it); T-0b the provenance annotation of CC-1 (map pmap-1.2) with its self-tests |

### 3.4 Count

Prerequisites of docs/192: P-4, P-6, P-7, P-8, P-9 MET (P-7 to P-9 within scope). **P-1, P-2 (with P-3), P-5 NOT MET: items U-N1 to U-N6, U-C1 to U-C7, U-S1 to U-S4 above are their complete content as far as I can identify it.** Stage 3 is NOT STARTED and NOT AUTHORIZED.

## 4. Preserved

| | |
|---|---|
| committed-tree regression result | **300 passed at `4070ba0` / `85e63ed`, with the three solver-invoking files excluded** (docs/219 section 7). Preserved as recorded; not re-established in this round (section 5) |
| every inherited integration gate and deadline | docs/101; docs/200 section 10 |
| the ten provenance passes, the campaign ledger, every earlier ledger and manifest | unchanged |
| `rtl/`, `formal/`, `model/`, `spec/`, `config/`, `legacy/`, `tools/` | **no file changed in this round** |

## 5. Tests in this round

No elaboration is authorized, and `tests/unit/test_cprov.py` elaborates toy modules with Yosys. **It was therefore NOT run in this round, in addition to the three solver-invoking files.** Run on the committed tree with those four files excluded: section 6. The tool and test files it covers are byte-identical to `85e63ed`, where its 21 tests passed.

One new record test: `tests/unit/test_pe2_stage3_readiness_record.py` (text, arithmetic and read-only git; fixed base `85e63ed` for protected paths, open-ended pattern for new documents). No existing test was modified.

## 6. Committed-tree result

On the tree of the commit that adds this document (clean): **282 passed, 0 failed**, with four files excluded: the three solver-invoking files as before and `test_cprov.py` (21 tests, toy elaborations) for the reason of section 5. 300 - 21 + 3 new record tests = 282. The suite was run before the commit and again on the committed tree before pushing.

## 7. Decisions for the joint Stage 3 release

| # | decision |
|---|---|
| 1 | U-N1: adoption of Architecture B, or explicit authorization of Stage 3 as isolated, reversible design work |
| 2 | U-N2 to U-N6: the stage's numerical definition, reference range as a stage parameter, the checker, and the three atomic-refusal questions |
| 3 | U-C1 to U-C7: clause-level approval of the listed clauses |
| 4 | then: authorization to write the single stage contract and preregistration (U-S1, U-S2), and the budget release (U-S3) |
| 5 | CI: billing, then which revision and workflow |
