# 252. PE-2 Stage 4: PROPOSED acceptance and dependency matrix

> Status: **PROPOSAL, documentation only** (owner, docs/249 section 9.G). Nothing is approved, built or run. Contract: docs/251. Sequence, verification plan and budgets: docs/253. **Purpose of the four classes below: Stage 3 left it unclear whether a clause of a proof plan was part of an acceptance criterion (docs/250 section 4). Here every mandatory criterion states, in its own row, the evidence that is REQUIRED for it; a proof-plan item is listed apart, with what its failure does and does not change.**

## 1. The four classes and their rules

| class | what it is | rule |
|---|---|---|
| **M mandatory criterion** | a statement that must be true of ENG-P for Stage 4 to be accepted | **met only by the evidence named in its own "required evidence" column, at the configurations named there.** If that evidence does not exist, the criterion is NOT MET; acceptance then needs an explicit, recorded exception by the owner. A criterion never cites a proof-plan item by name |
| **V verification obligation** | evidence that must be ATTEMPTED and REPORTED, beyond the minimum of a criterion: stronger sizes, stronger methods, wider cases | not a condition of acceptance. Not established = a recorded verification limitation with its exact scope; it does not turn a met criterion into an unmet one, and it is never silently dropped |
| **P proof-plan item** | HOW the required evidence is intended to be produced: models, decompositions, cut points, the order of checks | replaceable. A proof-plan item that fails or times out is recorded; the criterion it served is judged only by whether its required evidence exists in the end. A changed plan is a preregistration amendment, committed before execution |
| **S supporting evidence** | evidence that is reported and decides nothing | no threshold |

| rule for every formal result | |
|---|---|
| "established by proof" | means: base case AND inductive step on one model, AND a reached cover, AND a found negative control for that property group, at the stated size. **A group whose cover or negative control did not finish is not established** |
| provenance | engine parameters read back from the elaboration; label and hash recorded; a W 56 model is never called the exact candidate |
| abstraction | a proof on the control abstraction counts for the engine with real cells only together with the structural correspondence of M-11 at that size |
| simulation | never substitutes for a proof that a row REQUIRES; where a row accepts simulation, it says so |

Sizes: "reduced" = 4 x 4 / KMAX 4 and 16 x 16 / KMAX 128 at the candidate engine parameters; "candidate size" = 64 x 64 / KMAX 128. Width W 56 unless stated.

## 2. Mandatory criteria

| id | criterion (docs/251) | **required evidence (all of it)** | acceptance boundary |
|---|---|---|---|
| **M-1** legacy tied-off compatibility (C-1) | ENG-P with all starts SINGLE and no refinement activity is `mx_stream`, cycle for cycle | simulation: the recorded Stage 1 workloads at baseline H, W 48, and the Stage 3 baseline-C set at W 48 and W 56, each run's record EQUAL to the immutable record. Proof: control-output equality with `mx_stream` by product machine, base and step, at the reduced sizes | W 48 and W 56; H and C separately; no timing compared across H and C |
| **M-2** single-job compatibility with accepted Stage 3 (C-2) | with all starts SINGLE, ENG-P is ENG-R, cycle for cycle, references and aborts included | simulation: the Stage 3 directed set (reference configuration cases, reference-enabled profiles) and the auto-reference set, each record equal to the Stage 3 record. Proof: output equality ENG-P (positions tied to SINGLE) against ENG-R by product machine at the reduced sizes, refinement inputs free | results cited at their own configuration only |
| **M-3** product lifecycle (section 3) | initialization, continuation, finalization, retirement, legal reuse as specified; every illegal transition of section 4 impossible | proof at the reduced sizes of the lifecycle invariants (product state against staged / launched / draining work; one drain per product; a non-final block allocates no drain; no row of a LIVE product offered; initialization only by the first block). Simulation: directed lifecycles with waits, stalls and backpressure at every state, at reduced and candidate size | FULL and one partition of SPLIT [U-4] |
| **M-4** K accounting (PO-3) | `ksum` advances only at acceptance; never beyond `ktot`; LAST only at the total; `ktot` within the limit; a refused block changes nothing | proof at the reduced sizes, with KPRODUCT_MAX at its full value in the model (the counters are small). Simulation: boundary cases k = 1, k = KMAX, `ktot` = 1, `ktot` at the limit, one over | KMAX and KPRODUCT_MAX checked separately; **NA-K still assumed** |
| **M-5** persistent accumulator safety (PO-1, PO-2) | no accumulator of a valid product leaves the signed W-bit range: per cell, terms since initialization <= `ksum` <= KPRODUCT_MAX, and magnitude <= terms x 255^2 x 2^24 | proof: the cell bound for the REAL cell with the term count up to KPRODUCT_MAX (cell alone, W 56). Proof: the product term-count invariant on ENG-P at the reduced sizes. Simulation: a monitor on every accumulator in every run (range and term count) | **not claimed at candidate size by proof unless V-2 is established**; arithmetic has no spare bit: a term count above 32,768 is out of contract |
| **M-6** product-wide reference and scale association (S4-SA; SA-1 to SA-6) | every row offered for a product, and for a reference-using SINGLE, is converted with the scale of that product's committed references; the references are unchanged over the product's life; alignment uses the same references | **proof of SA-1, SA-2, SA-5, SA-6 at BOTH reduced sizes (base, step, cover, negative control). SA-3 and SA-4: proof at the reduced sizes or, where the property is one of connectivity, a structural check at the reduced sizes AND at candidate size. At candidate size: SA-1, SA-5 by proof, and SA-2 by proof OR by the structural check that the scale input's cone is exactly the partition's reference registers and the drain pointer. Simulation at candidate size with references above the maxima and blocks from different operand contexts** | includes the single-job case that Stage 3 left unproved (VL-1). **Deadline: inside Stage 4.** NA-A stays outside |
| **M-7** refusal has no effect | every refused start, write, commit, clear leaves K accounting, accumulators, flags, references, marks, configuration state and the product record unchanged; the product stays live | proof at the reduced sizes: one-step relational properties over every register named. Simulation: one directed case per refusal reason, followed by legal continuation with the correct result | pre-acceptance only |
| **M-8** fault and abort invalidate the product (S4-FL) | first-block fault, continuation fault, LAST fault, abort in LIVE and in FINAL: no further row, no completion, state discarded, configuration EMPTY, partition released once, a later block refused; an earlier independent job's completion untouched | **proof at BOTH reduced sizes of the post-fault and post-abort state (base, step, cover, negative control), including the single-job failed-launch transition that Stage 3 left unproved (VL-2).** Simulation: directed faults and aborts at every product state at reduced and candidate size, each followed by a legal product with the correct result | local semantics only; **not integrated fault reporting** (IO-F1 to IO-F5); rows accepted before an abort in FINAL are outside (L-AB) |
| **M-9** no successful result of an invalid or incomplete product | a completion and a final row exist only for a product that reached FINAL legally and drained every row | proof at the reduced sizes: completion implies the legal history (a ghost of the accepted blocks). Simulation: every directed fault, abort and refusal case checks the absence | - |
| **M-10** multi-K numerical conformance, bounded set (PO-5) | every result row of every valid product in the set is bit-identical to the reference function; the result is independent of the block partition, order, waits and stalls tried | simulation only: products of 2 to 16 blocks at reduced and candidate size, the same K extent under at least three different partitions and two stall patterns, special values, references above the maxima; the converter INPUT (integer accumulator, scale) compared for every row; the binary32 result compared for every row inside the 48-bit domain | **CB-1 (docs/251 section 7): rows outside the 48-bit domain are OBSERVED, not claimed. The large campaign (K to 32,768, distributions) is not Stage 4 [U-3]** |
| **M-11** concrete-engine abstraction correspondence | the control on which the proofs of M-1 to M-9 are made is the control of ENG-P with real cells and converters; cell chain and converter-input connectivity as assumed | structural comparison (the recorded recipes) at the reduced sizes AND at candidate size, with a negative control for EACH kind of comparison | structural identity on one tool's netlist; the compared cone is stated |
| **M-12** partition-local behaviour, as far as Stage 4 goes | a product in one partition is unaffected by jobs, refusals, faults and aborts of the other | simulation: cross-partition directed cases. Proof at the reduced sizes: the other partition's registers are unchanged by a fault or abort of this one (one-step relational) | two live products and full non-interference are stage 6 [U-4] |

**Stage 4 acceptance needs M-1 to M-12.** Nothing else is a condition.

## 3. Verification obligations (to be attempted and reported; not conditions)

| id | obligation | if not established |
|---|---|---|
| V-1 | M-3, M-4, M-7, M-8, M-9 by proof at candidate size | recorded limitation: "proved at reduced sizes; candidate size by simulation and structure" |
| V-2 | M-5's product term-count invariant at candidate size (expected to need a per-row decomposition as in Stage 3) | recorded limitation |
| V-3 | free-reset variants of every inductive proof | recorded limitation per group |
| V-4 | stall and wait invariance of the accumulated value by proof at 4 x 4 | simulation stands (M-10) |
| V-5 | the interface assertions of Stage 1 adapted to products, without aborts; and separately WITH aborts | recorded; A-9 of Stage 3 was supporting |
| V-6 | liveness: an aborted or faulted product's partition is eventually released | recorded; safety only is mandatory |
| V-7 | a non-author read-only review of every new harness before execution, and of the composition arguments | recorded with its independence limits |

## 4. Proof-plan items (replaceable; none is a criterion)

| id | plan | serves | if it fails |
|---|---|---|---|
| P-1 | control abstraction of cells and converters (the recorded stubs) | M-1 to M-9 | another abstraction, with M-11 redone for it |
| P-2 | size ladder: every group first at 4 x 4, then 16 x 16, then candidate size; a group's larger size is started only if the smaller one is established | all proofs | the smaller size's result stands |
| P-3 | symbolic row and column index instead of per-index properties | M-6, M-8 | per-index properties at the reduced sizes |
| P-4 | **no property reads a memory that is written at many indices in one cycle through a symbolic index.** (Stage 3's five timeouts shared that feature; the cause was not established.) Where a per-slot scale copy remains, it is addressed by a property per slot and constant index at reduced size, or removed by design option DO-1 | M-6, M-8 | reported; the criterion still needs its required evidence |
| P-5 | cut points as sound over-approximations (row-conflict stall; launch-comparison result where a property does not depend on it), each confirmed in the model | M-3 to M-9 | uncut model at reduced size |
| P-6 | one-step relational properties for "nothing else changes" statements, needing no invariant | M-7, M-8, M-12 | - |
| P-7 | assume-guarantee: lifecycle group proved alone, then assumed by the groups that need it; dependencies explicit in the plan | M-3 to M-9 | - |
| P-8 | per-row decomposition of the product term-count invariant | V-2 | V-2 not established |
| P-9 | DO-1: the scale of a reference-using job formed directly from the reference registers | M-6 | M-6 by the harder plan |

## 5. Supporting evidence

| id | |
|---|---|
| S-1 | structural synthesis attribution of ENG-P against ENG-R (cells, flip-flops, longest topological path; no library, no timing): reported, no threshold, no frequency or area claim |
| S-2 | coverage observations (product lengths, block sizes, waits, backpressure at each state, mode, both baselines) |
| S-3 | slack reports; never a pass or fail condition |
| S-4 | observations of illegal shapes and of rows outside the 48-bit converter domain: never evidence that they are safe or correct |

## 6. Dependencies

| item | depends on | kind |
|---|---|---|
| Stage 4 release | approval of this contract; of the S4-tier architecture clauses as governing numerical text [U-1]; resolution of the decisions of docs/253 section 4 | entry gate |
| M-2 | the accepted Stage 3 engine and its records | reference |
| M-3 to M-9 proofs | M-11 at the same size | a proof on the abstraction does not count for the engine without it |
| M-5 | PO-1 (cell) and PO-2 (engine) and M-4 | composition; none implies another |
| M-6 | M-3 (what "live" and "FINAL" mean), SA-1 before SA-2 | assume-guarantee |
| M-8, M-9 | M-3 | - |
| M-10 conversion claims | the 48-bit converter domain (CB-1) | boundary |
| **anything about conversion outside the 48-bit domain** | **AE-1 full-range W 56 converter correctness: OPEN, its own later activity** | **not in Stage 4** |
| numerical campaign to K = 32,768 | stage 5 of docs/129 | not in Stage 4 [U-3] |
| two live products; non-interference proof | stage 6 of docs/129 | not in Stage 4 [U-4] |
| IO-K, Reference–Operand Binding, IO-F1 to IO-F5, generation-safe reuse, aliasing paths, admission and progress | integration | unchanged, open |

## 7. Acceptance boundaries, in one place

| Stage 4 acceptance would mean | it would NOT mean |
|---|---|
| ENG-P implements one persistent product per partition with the lifecycle, K accounting, reference and scale association, refusal, fault and abort behaviour of docs/251, shown by the required evidence of M-1 to M-12 at the stated configurations | that legal shape is enforced (IO-K); that references are bound to operands; that conversion is correct outside the 48-bit domain; that K up to 32,768 has been exercised numerically; that two live products are isolated; that fault reporting is complete; that the product works under a command sequencer; anything at W 64 / S 32; any timing, area or technology statement; normative adoption of Architecture B |

## 8. Stage 3 obligations and where they land

| from Stage 3 | lands in |
|---|---|
| VL-1 scale snapshot NOT ESTABLISHED -> S4-SA | **M-6** (mandatory, single job included) |
| VL-2 failed-launch lifecycle NOT ESTABLISHED -> S4-FL | **M-8, M-9** (mandatory, single job included) |
| the sixteen interface assertions not established across aborts | V-5 (obligation); abort safety itself is M-8 |
| fault-reporting limitation | L-FR; IO-F1 to IO-F5 unchanged |
| A-8 single job | not reused for products: M-5 is a new obligation |
