# 259. PE-2 Stage 4: mandatory acceptance matrix, revision 1 (PROPOSED)

> Status: **PROPOSAL r1, documentation only** (owner, docs/254 sections 4, 12, 13). It supersedes docs/252 as the text under review. Contract: S4C r1, docs/255. Nothing is approved, built or run. **Each mandatory criterion states its own required evidence, by evidence TYPE; the four parts of an inductive check are no longer demanded of properties that are not inductive.**

## 1. Classes

| class | rule |
|---|---|
| **M mandatory criterion** | met only by the evidence in its own row, at the configurations in its own row. Missing evidence = NOT MET; acceptance then needs an explicit recorded exception |
| **VO verification obligation** | must be attempted and reported; not a condition; a failure is a recorded limitation with its scope |
| **PP proof-plan item** | how evidence is intended to be produced; replaceable by a committed amendment; never cited by a criterion |
| **S supporting evidence** | reported; decides nothing |

## 2. Evidence types and what each requires

| type | used for | REQUIRED parts |
|---|---|---|
| **IND** inductive invariant | state invariants (lifecycle, K accounting, ownership, reference lifetime) | base case and inductive step on ONE model; non-vacuity: a reached cover of the states the invariant is about; harness validation: one negative control per model |
| **REL** one-step relational | the state one cycle after an event E (post-fault, post-abort state), and NON-INTERFERENCE: "the next state is the next state the engine would have had without the presented action" (refusal; the other partition). A running engine changes anyway, so "nothing changes" is always stated in this two-run form, never as "registers hold" | the property proved from an arbitrary state (a step; a base case adds nothing and is not required); non-vacuity: a reached cover of E; harness validation: one negative control. **A statement that needs an invariant to be true, or that counts over time ("exactly once"), is IND, not REL** |
| **CMB** combinational | a relation among signals of one cycle (the launch comparison; a selector) | the property proved from an arbitrary state; a negative control; no cover required beyond reachability of its antecedent shown once |
| **STR** structural | connectivity; identity of a cone in two elaborations; applicability of an abstraction | the comparison at the stated configurations; ONE negative control per KIND of comparison (not per size) |
| **CMP** compositional | a claim obtained from other results | each premise established by its own type; the abstraction correspondence (STR) at the configuration claimed; a written non-circularity argument; the claim reviewed by a non-author |
| **ARI** arithmetic | a numeric bound | a written derivation with every integer machine-checked; the premises listed and each discharged by its own type; a cell-level check where a cell property is used |
| **DIF** differential simulation | conformance with the reference function or with a recorded engine | the runs listed, each compared in full; preflight build per bench; monitors active; never a substitute where another type is required |

Abstraction: a result on the control abstraction counts for the engine with real cells only with M-12 at that configuration.

## 3. Configuration coverage (docs/254 section 13)

| configuration | role | label |
|---|---|---|
| **4 x 4, KMAX 4** | detailed functional and inductive verification: every IND, REL, CMB property | `CANDIDATE-REDUCED(...)`, declared |
| **16 x 16, KMAX 128** | intermediate size and TRANSFER check: every property again, showing it is not an artefact of the smallest size, at the candidate KMAX | `CANDIDATE-REDUCED(...)` |
| **64 x 64, KMAX 128** | **mandatory primary-configuration APPLICABILITY target** | `CANDIDATE-REDUCED(W)` at W 56; `CANDIDATE` only for W 48 elaborations |

Applicability at 64 x 64 may be shown, per criterion, by ONE of:

| route | what it is |
|---|---|
| T-a | the property proved directly on the 64 x 64 model |
| T-b | the property proved on the 64 x 64 model reduced by SOUND cut points (free inputs replacing nets the property does not depend on), each cut confirmed in the model. A cover reached on a cut model shows non-vacuity of the cut model only: the route additionally needs a witness on an UNCUT model (the cover at 16 x 16) or a simulation witness at 64 x 64 |
| T-c | a parameter-independent argument: the cone of the property is shown STRUCTURALLY to be the same at 16 x 16 and 64 x 64 by a DEFINED comparison (the recorded signature comparison of the cone's expression graph, index-relabelled where a per-index family is compared), with a negative control of that comparison, and with the proof at 16 x 16. Without that comparison it is extrapolation and is not accepted |
| T-d | compositional transfer: premises at 64 x 64 by T-a / T-b / STR, composition written and reviewed |

**A reduced-size result is never cited at 64 x 64 without one of these routes. A monolithic 64 x 64 solver proof is not required where a route applies.** Long-K lifecycle runs may use reduced engines, where the K accounting logic is the same and M-12 / T-c show it.

## 4. Mandatory criteria

| id and criterion (clauses of docs/255) | required evidence | 4 x 4 | 16 x 16 | 64 x 64 |
|---|---|---|---|---|
| **M-1** legacy tied-off compatibility (C-1) | DIF: recorded workloads, records equal to the immutable records (H at W 48 and W 56; C at W 48 and W 56). IND: control-output equality with the existing engine by product machine | DIF, IND | IND | DIF; applicability T-a or T-b |
| **M-2** single-job compatibility with accepted Stage 3 (C-2, G-3) | DIF: the Stage 3 directed, reference-enabled and auto-reference sets, records equal to the Stage 3 records (this is where DATA equality is shown). IND: equality of every control, status and refinement output with ENG-R (all starts SINGLE), refinement inputs free, on the control abstraction. **Data equality for a reference-using SINGLE under direct scale derivation additionally depends on M-6** | DIF, IND | IND | DIF; T-a or T-b |
| **M-3** product lifecycle (L-1 to L-11) | IND: product-state invariants (legal transitions only; one live product; no row of a LIVE product; initialization only by FIRST; one drain per product). DIF: directed lifecycles with waits, stalls, backpressure at every state; legal persistent-state reuse after retirement, abort and error cleanup | IND, DIF | IND | DIF; T-b |
| **M-4** K accounting and local legality (K-1 to K-11) | IND: 0 <= KC <= KA <= KT <= limit, with KC as a ghost (the ghost invariant set KI-1 to KI-6 of docs/258). IND: KA changes only by an accepted block. REL (two-run form): a refused or not-ready start leaves the next state as without it. CMB: the acceptance conditions (declared total at least 2, block length, block shorter than the total for FIRST, overrun, exact completion). DIF: unequal block lengths; exact declared-K completion; K overrun and premature finalization attempts; **maximum legal K accounting (KT = 32,768) on a reduced engine** | IND, REL, CMB, DIF | IND, REL, CMB (the first configuration with the candidate KMAX and field widths) | acceptance CMB and KA: T-c (that logic does not depend on R, C); **the KC invariant depends on rows and drain and goes by T-b or T-d**; DIF at 64 x 64 for moderate KT |
| **M-5** product-level accumulator overflow safety (A-6) | **ARI: docs/257, with premises B-1 to B-9 each discharged:** B-1 by a cell-level IND (|acc| <= n x T, n up to the limit, real cell, W 56); B-2, B-3, B-8 by M-3; B-4, B-5, B-6, B-9 by M-4 and an IND term-count invariant (terms at a cell <= KA); B-7 by M-8. CMP: "the accumulator of every cell of a product holds the exact integer sum of its accepted, launched blocks' terms, for every legal K", from the unchanged cell, the term-count invariant and ownership. DIF: a monitor on every accumulator in every run (range; term count); **tuple-compared runs at the longest legal product (KT = 32,768) with data attaining both signed extremes, on an engine with KMAX = 128 and small R x C** | cell IND; term-count IND | term-count IND | term-count by T-b, T-c or a per-row decomposition (T-d); ARI is size-independent |
| **M-6** reference lifetime and scale association (R-3, R-5, R-6; carried S4-SA, single job included) | IND: reference lifetime (no reference, mark or committed shape changes while the configuration is IN USE; IN USE from acceptance to the accepted last row: LT-1, LT-2). IND with a ghost register: the references at every offered row, at every launch check and at every alignment use equal those at acceptance. **Scale at the converter = row reference + column reference - 268 - S for reference-using work, and the slot's own snapshot otherwise (LT-3): under direct derivation a CMB property; under a retained per-slot copy an IND property that the copy equals the ghost, stated per slot at a constant slot index. The criterion is the same under either mechanism; which evidence applies follows the mechanism built.** STR: the alignment path and the scale path read the same reference registers; partition selection (LT-4). DIF at 64 x 64 with references above the maxima and blocks from different operand contexts. CMP: R-5 from these, written and reviewed | IND, REL, CMB | IND, REL, CMB | STR at 64 x 64; lifetime by T-a or T-b; CMB by T-b or T-c; DIF |
| **M-7** refusal has no effect (X-1, X-2, K-10) | REL over every register named in X-1, for every refusal reason. DIF: one directed case per reason followed by legal continuation with the correct result | REL, DIF | REL | T-b; DIF |
| **M-8** failed launch, product invalidation, abort (X-3 to X-12; carried S4-FL, single job included) | REL: the state after a failed launch check (block dropped, no term, no ownership taken, configuration EMPTY and marks cleared, product ERROR for product blocks; for SINGLE the accepted Stage 3 state). IND: while in ERROR **no row and no completion OF THE FAULTED PRODUCT** (an earlier job's legitimate completion is allowed and must not be excluded), no start accepted, ownership held; ERROR left only by acknowledgment, abort, reset. REL: the state after an abort and after an acknowledgment. IND with a ghost count: the partition is released exactly once per product. DIF: fault on FIRST, on CONT, on LAST; abort in LIVE, FINAL, ERROR; each followed by a legal product with the correct result; a legitimate earlier completion in the fault cycle | REL, IND, DIF | REL, IND | T-b; DIF |
| **M-9** no successful result of an invalid or incomplete product (X-11, K-8, L-7) | IND with a ghost history: a completion implies FIRST accepted, every accepted block launched successfully, LAST accepted at KA = KT, every row drained with KC = KA = KT, never ERROR. DIF: absence checked in every fault, abort and refusal case | IND, DIF | IND | T-b; DIF |
| **M-10** bounded multi-K differential verification (A-4, A-5, A-7, V-2 to V-4 of the contract) | DIF only (a SAMPLE; the statement for every legal K is M-5's CMP): products of 2 to 16 blocks; products at the converter boundary (KT = 129 and 130 with extreme data); unequal block lengths; the same K extent under at least three partitions and two stall patterns; special values; references above the maxima; first-block and continuation semantics; **for every offered element the converter-input tuple (accumulator, flags, scale) equal to the reference function's; the binary32 result equal for every element in D48; elements outside D48 recorded as OBSERVED and counted separately** | DIF | DIF | DIF |
| **M-11** partition independence, Stage 4 extent (contract P-1) | REL in the two-run form: with a refusal, fault, error, acknowledgment or abort presented to one partition, the other partition's next state is as without it (drain timing through the shared converter bank and the mode excepted, as the contract states). DIF: cross-partition directed cases. STR: per-partition state has no shared element except the listed shared resources (converter bank, mode) | REL, DIF | REL | STR; T-b |
| **M-12** concrete-engine applicability | STR: control closure of ENG-P with real cells and converters equal to that of the abstraction, and W 56 equal to W 48; cell chain and converter-input connectivity; the instrumented copies leave the closure unchanged; one negative control per kind | STR | STR | **STR (required at 64 x 64)** |

**Stage 4 acceptance needs M-1 to M-12.** The two obligations carried from Stage 3 are M-6 and M-8 (with M-9), single-job case included.

Mapping of docs/254 section 4's list: single-job compatibility M-2; first-block and continuation semantics M-3, M-10; unequal block lengths M-4, M-10; partitioning independence M-10; exact declared-K completion, K overrun prevention, premature finalization prevention, maximum legal K accounting M-4; continuation fault behaviour M-8; legal persistent-state reuse M-3; product-level accumulator overflow safety M-5.

## 5. Verification obligations

| id | obligation | if not established |
|---|---|---|
| VO-1 | direct 64 x 64 proofs (route T-a) where the criterion was met by T-b, T-c or T-d | limitation: "applicability by the stated route" |
| VO-2 | free-reset variants of every IND | limitation per group |
| VO-3 | stall and wait invariance of the accumulated value by proof at 4 x 4 | DIF stands |
| VO-4 | the Stage 1 interface assertions adapted to products, without aborts; and with aborts | recorded |
| VO-5 | liveness of cleanup (an acknowledged or aborted product's partition is eventually released) | safety only is mandatory |
| VO-6 | observation of products whose accumulators leave D48 (count, K, values); never conformance evidence | recorded |
| VO-7 | the three non-author reviews of docs/260 section 5 | recorded with their limits |

## 6. Proof-plan items (replaceable)

| id | plan | serves |
|---|---|---|
| PP-1 | control abstraction of cells and converters | M-1 to M-9, M-11 |
| PP-2 | property-specific decomposition: SEPARATE property groups and models for (a) product lifecycle, (b) accepted and accumulated K accounting, (c) persistent arithmetic bound, (d) reference lifetime, (e) scale association, (f) failed launch and product invalidation, (g) partition independence, (h) concrete-engine applicability; dependencies between groups explicit | all |
| PP-3 | size ladder 4 x 4 -> 16 x 16 -> 64 x 64 route; a larger step is started only if the smaller is established | all proofs |
| PP-4 | symbolic row / column index for per-index statements | M-5, M-6 |
| PP-5 | ghosts held in single registers (a reference value at a symbolic index captured at acceptance; KC; a history bit vector); **no property reads, at a symbolic index, a memory that is written at many indices in one cycle** | M-4, M-6, M-9 |
| PP-6 | sound cut points, each confirmed in the model | route T-b |
| PP-7 | assume-guarantee with the lifecycle group proved first and alone | M-4 to M-9 |
| PP-8 | direct scale derivation (docs/255 R-7), if approved for implementation | M-6 |
| PP-9 | **the Stage 3 monolithic scale-memory formulation (groups SS and FL as run in docs/241, docs/247) is NOT reused and not retried** | - |

## 7. Supporting evidence

S-1 structural synthesis attribution of ENG-P against ENG-R (no threshold, no timing or area claim). S-2 coverage observations. S-3 slack reports. S-4 illegal-shape observations.

## 8. Dependencies and acceptance boundaries

| item | depends on |
|---|---|
| any proof on the abstraction | M-12 at the same configuration |
| M-4 to M-9 | M-3's lifecycle group (assume-guarantee; non-circular: M-3 uses none of them) |
| M-2 data equality for a reference-using SINGLE, if the scale is derived directly | M-6 |
| M-5 | docs/257 premises: M-3, M-4, M-8, cell IND |
| M-6 scale association | reference lifetime before the ghost comparison; M-3 |
| M-10 converted results | D48 (docs/255 V-3) |
| **converted results outside D48; general numerical conformance of products** | **full-range W 56 converter correctness: following stage; mandatory downstream dependency; OPEN** |
| long-K numerical-quality campaign | following stage |
| IO-K (integrated admission), Reference–Operand Binding, IO-F1 to IO-F5, generation-safe reuse, aliasing paths, distributed admission and progress, OB-2, OB-3, OB-8, C1 to C3, G-2, AC-76, target technology | integration; open; unchanged |

| Stage 4 acceptance would mean | it would NOT mean |
|---|---|
| ENG-P implements S4C r1 for one persistent product per partition, shown by M-1 to M-12 at the stated configurations and routes: persistent accumulator state and converter-input tuple over the whole legal product domain; converted results in D48 | integrated admission (local legality is not the admission chain); binding of references or operands; converted results outside D48; long-K numerical quality; two live products in SPLIT beyond M-11's extent; complete fault reporting; any timing, area or technology statement; W 64 / S 32; normative adoption of Architecture B |
