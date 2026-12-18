# 218. PE-2 Stage 3: dual-baseline verification matrix, reference configuration (revision 2) and reconciled budget proposal

> Status: **PROPOSED; DOCUMENTATION ONLY** (owner, docs/210 items 7, 8 and 9). **Stage 3 is NOT STARTED and NOT AUTHORIZED; no Stage 3 RTL is implemented; no Stage 3 execution budget is released.** The owner APPROVED, for the proposed isolated Stage 3 contract: write-time checks of locally decidable reference legality; per-index completeness tracking with an explicit configuration commit, or a demonstrably equivalent implementation. This document REPLACES in docs/207: the configuration note of section 7.1 (by the dual-baseline matrix), section 7 (budgets), and adds revision 2 of sections 2 to 4 where the owner's wording adds cases (abort; an invalid write establishes nothing; protection for the required lifetime). Everything else of docs/200 and docs/207 stands. docs/200 and docs/207 are not edited. Prerequisites still NOT MET: numerical architecture approval; clause-level contract approval; final stage-contract approval. Nothing was run for this document.

## 1. Two baselines

| | **Baseline H** (historical) | **Baseline C** (candidate) |
|---|---|---|
| what it is | the configuration the Stage 1 and Stage 2 isolated-engine SIMULATION records were made at | the actual PE-1.5 candidate configuration of the isolated engine |
| engine parameters that differ | TW 10, **CARB 0, NBW 1** | TW 10, **CARB 1, NBW 2** |
| other engine parameters | as read back (docs/208 section 4): NC 2, NCB 1, PART 1, W 48 (or 56 by declaration), S 24, AW = KMAX, NAW 1, SW 1; the sizes of the recorded runs | every applicable parameter at the candidate's value, **verified by read-back** (the formal flow elaborated all seventeen equal to the candidate, docs/211 pass 10; the simulator flow has NOT yet been elaborated at C) |
| provenance label | computed, never written by hand. With CARB and NBW declared as "Baseline H, the historical simulation configuration" the present rule gives `CANDIDATE-REDUCED(CARB, NBW, ...)`; a clearer rule name for a named baseline is proposed for the stage contract, not introduced here | `CANDIDATE`, or `CANDIDATE-REDUCED(<size>)` |
| recorded isolated-engine simulation evidence | **yes: 44 Stage 1 runs (W 48) and the Stage 2 record (the same 44 workloads at W 56, and its differential set). Immutable; reused as REFERENCE, not rerun** | **none** |
| what a pass against it means | **historical behaviour preservation:** the refined engine, tied off, reproduces the recorded behaviour at the configuration it was recorded at | **candidate compatibility:** at the candidate's parameters the refined engine, tied off, equals the unmodified engine |
| what it does not mean | anything about CARB 1 or NBW 2 | anything about the recorded baselines |

Rules of the matrix (owner, docs/210 item 7):

| rule | |
|---|---|
| matched configurations | a differential comparison is made only between two runs whose read-back engine configurations are EQUAL except for the one declared difference under test (the design: `mx_stream` against ENG-R; or W) |
| timing | inside one configuration: cycle- and bit-identity where docs/200 D-1 requires it. **Across H and C: no timing comparison at all.** Converter arbitration and B-row write rate change when rows appear; only the functional result (row data, row order per partition, tags, completion, error indication) is ever related across configurations, and only where a claim needs it |
| reuse | recorded H outputs are the reference for H; the unmodified engine is not simulated again at H |
| no duplication | C is run on a SELECTED subset, fixed at preregistration from the recorded workload list by a stated rule, not on the whole suite; the total stays within the unreleased ceiling of 235 runs |
| not inferred | results at H are not evidence at C, nor the reverse. The full-candidate formal campaign (docs/212, docs/214) is not simulation coverage of C |

## 2. The matrix

| group | purpose | baseline | design under test | reference | workloads | new runs |
|---|---|---|---|---|---|---|
| S-H1 | D-1, historical behaviour preservation at W 48 | H | ENG-R tied off, W 48 | **recorded Stage 1 outputs (reused)** | the 44 | 44 |
| S-H2 | D-1 at W 56 | H | ENG-R tied off, W 56 | **recorded Stage 2 W 56 outputs (reused)** | 16 selected | 16 |
| S-C1 | D-1, candidate compatibility | C | ENG-R tied off, W 48 | the unmodified engine at C, W 48 (**new reference; first isolated-engine simulation at the candidate parameters**) | 14 selected | 28 |
| S-C2 | D-1 at W 56, candidate parameters | C | ENG-R tied off, W 56 | S-C1's results (the W 48 / W 56 result identity has simulation evidence at H only; at C this is a new comparison and is reported as such) | the same 14 | 14 |
| S-B | references equal to the block maxima, through WRITE and COMMIT, W 56: reproduces the tied-off result | H: 20; C: 10 | ENG-R with references | S-H2 / recorded W 56 outputs; S-C2 | 20 of the 44; 10 of the 14 | 30 |
| S-C | references t bits high against the model pe2-n2.0 | H: 12; C: 12 | ENG-R with references | the numerical model (configuration-independent) | as docs/200 | 24 |
| S-D | invalid inputs IR-1 to IR-12 (docs/207 section 6) and the cases of section 4 | C: 20; H: 8 | ENG-R with references | required outcomes | directed | 28 |
| S-E | illegal shape, observation only, no pass criterion | H: 2; C: 2 | ENG-R | none | directed | 4 |
| **planned** | | | | | | **188** |

| selection for C (14 of the 44; the rule: every workload class in which converter arbitration between partitions (CARB) or the B-row write rate (NBW) can change behaviour, plus the three sizes) | |
|---|---|
| proposed | `two_tiles`, `resident_operands`, `split_independent`, `split_shared_weights`, `split_shared_mix`, `split_p1_only`, `mode_transitions`, `backpressure_split_1`, `random_stalls`, `input_stalls`, `reset_split`, `s16_split_shared`, `s64_stream_full`, `s64_split_shared` |
| fixed when | at preregistration, before any run; not changed after a result is seen |

| against docs/207 | |
|---|---|
| S-A1 + S-A2 (88 runs, all at the bench's configuration) | becomes S-H1 + S-H2 + S-C1 + S-C2 = 102 runs over two baselines |
| S-B (44) | becomes 30: the claim is per workload class, not per workload; the 14 runs moved pay for the candidate baseline |
| total planned | **188, unchanged.** Contingency 47 (25 %). **Ceiling 235 runs, unchanged and unreleased** |

| open before a Stage 3 preregistration can use baseline C | |
|---|---|
| the simulation bench at C | the recorded bench was built at CARB 0, NBW 1. Whether it drives the engine correctly at CARB 1 and NBW 2 (its operand feeder is built with one B row per cycle) is NOT known and was not tested: nothing was simulated or elaborated for this document. If it does not, baseline C needs a change of verification code (never of RTL), to be stated in the stage contract |
| read-back in the simulator flow at C | required before the first run labelled C (CP-3); it is an elaboration, inside Stage 3's own authorization when one exists |

## 3. Formal side of the two baselines (structure only; budget in section 6)

| | H | C |
|---|---|---|
| F-1 control network of ENG-R tied off identical to `mx_stream`'s (structural, 0 solver-seconds) | once, at the bench's parameters | once, at the candidate's parameters |
| what transfers if F-1 holds | the recorded Stage 1 scope (S1-F, at its own original configuration) is not affected either way | the results of the full-candidate campaign for the unmodified engine (docs/214) apply to ENG-R TIED OFF. They do not apply to ENG-R with references enabled: F-2 |
| solver checks | none planned at H | all of F-2 to F-6 at C (reduced sizes declared) |

## 4. Reference configuration, revision 2 (approved principles; proposed mechanism text)

docs/207 sections 2 to 5 stand (states EMPTY, OPEN, INVALID, COMMITTED, IN USE; actions WRITE, COMMIT, CLEAR; RC-1 to RC-7; "demonstrably equivalent" rule). Revision 2 fixes the points the owner's wording decides or adds:

| case (owner, docs/210 item 8) | definition (r2) | change against docs/207 |
|---|---|---|
| write-time legality | index range for the partition and mode, value range, duplicate, and state are checked AT THE WRITE. **APPROVED principle** | none |
| **an invalid write must not establish a valid entry** | a refused WRITE stores nothing and sets no WRITTEN indication. For a refused DUPLICATE the entry keeps its first value and stays WRITTEN, and the configuration becomes INVALID: no value is ever replaced by a refused write, and no refused write can make a set complete | made explicit; the alternative "refuse and keep going" of docs/207 is withdrawn, so that a configuration that saw any refused write can never be committed |
| duplicate writes | refused; INVALID; CLEAR and rewrite | the alternative withdrawn |
| missing entries | COMMIT refused (the WRITTEN set is not exactly rows 0 .. m - 1 and columns 0 .. n - 1); a reference-claiming START without a COMMITTED configuration is not launched | none |
| invalid values | refused at the write (range parameterized; not frozen) | none |
| invalid indices | outside the axis range: refused at the write. Inside the axis range but outside the job's m or n: accepted at the write, COMMIT refused | none |
| partial configuration | OPEN without bound; never usable; nothing times out | none |
| completeness and commit | per index, never counted; explicit COMMIT (m, n). **APPROVED principle**, or a demonstrably equivalent implementation (docs/207 section 5) | none |
| dependent execution | a job that claims references is launched only under a configuration that is **complete, legal and COMMITTED** for exactly its (m, n) in its partition (RC-1, RC-2); then the launch check (MV) still applies (RC-6) | none |
| **protection of committed state for its required lifetime** | from COMMIT until the product that uses it ends, no reference value and no WRITTEN indication changes; WRITE, COMMIT and CLEAR are refused while IN USE; while COMMITTED and not yet in use, WRITE and COMMIT are refused and only CLEAR (or reset, mode change) withdraws it, as a whole. Required lifetime: the product, not the job, where a product has several blocks (Stage 4 extends the same rule across blocks) | the COMMITTED-not-in-use case stated; lifetime tied to the product |
| reset | EMPTY in every partition; nothing survives; no error pending | none |
| **abort** | an abort of the live product: IN USE becomes EMPTY; the references are discarded with the product and are not available to the next one. An abort while OPEN, INVALID or COMMITTED (no job live): the configuration becomes EMPTY as by CLEAR. An abort never leaves a configuration COMMITTED | **added as its own case** (docs/207 had it only in the end-of-product row) |
| mode changes | only when nothing is staged, in flight or live; every configuration becomes EMPTY | none |
| reconfiguration | before use: CLEAR, write, COMMIT. While IN USE: refused. After the product: from EMPTY | none |
| START not claiming references while a configuration is OPEN, INVALID or COMMITTED | not launched (the conservative choice of docs/207 is taken as the proposal) | the alternative withdrawn |

| added property | |
|---|---|
| RC-8 | a refused WRITE changes neither a stored value nor a WRITTEN indication, in any state |
| RC-9 | after an abort in any state the configuration of that partition is EMPTY and the other partition's is unchanged |
| invalid-input coverage added to docs/207 section 6 | IR-13: abort in OPEN, INVALID, COMMITTED and IN USE, each followed by a legal job. IR-5 extended: after a refused duplicate the first value is the stored one and COMMIT is refused. Both inside group S-D's 28 runs |

## 5. What the full-candidate campaign changes for Stage 3 (reconciliation, owner docs/210 item 9)

| Stage 3 formal group (docs/200, docs/207) | discharged or reduced by the separate campaign (docs/212, docs/214)? |
|---|---|
| F-TW (300 s in docs/200) | **yes: it WAS that campaign.** Removed; its 300 s and its share of contingency (150 s) leave the Stage 3 proposal and are NOT moved to another group |
| F-1 | no. It concerns ENG-R, which does not exist |
| F-2 | no. The campaign's results are for the unmodified engine; they reach ENG-R tied off only through F-1, and ENG-R with references enabled not at all |
| F-3, F-5, F-6 | no: new properties of new logic |
| F-4 | no. **The 300 s by which docs/207 raised F-4 are withdrawn:** that increase coincided with the removal of F-TW and was not separately justified. F-4 returns to 600 s and is justified on its own below |

## 6. Formal budget, per obligation (a PROPOSAL; nothing released)

| group | obligation | necessity | recorded cost of the nearest counterpart | planned reserve | contingency, and for what |
|---|---|---|---|---|---|
| F-P | configuration read-back and consistency on every model | mandatory (CP-1 to CP-8) | 0 solver-seconds | 0 | 0 |
| F-1 | ENG-R tied off: control network identical to `mx_stream`'s, at H and at C | gate of D-1; makes every existing engine record evidence about the tied-off ENG-R | structural, 0 s (`idnc10_*`, `ref10_*`) | **0** | **900 s:** a bounded check ONLY IF the structural identity fails, to name the first differing signal. Not spent otherwise |
| F-2 | sixteen interface assertions and job-length invariant on ENG-R WITH references enabled; 4 x 4, 16 x 16; job length at 64 x 64 by per-row decomposition | the reference logic adds a launch gate to the control the recorded proofs cover | job-length decomposition at 64 x 64: 1,015.5 s over 131 checks (docs/176); interface assertions at four sizes: 51.8 s over 14 checks (docs/171); at the candidate tag width: docs/214 | **2,400 s** (about twice the recorded total: new control state) | **1,200 s:** one restated invariant set under new names if the first does not close; never a rerun of a timed-out check |
| F-3 | launch-check soundness (ENG-V5): no job launched with a reference below a block maximum; covers and a canary | the mandatory numerical validity barrier; no counterpart exists | none | **1,800 s** (two sizes; base, step, cover, canary: eight checks at up to 225 s each on average) | **900 s:** one strengthened invariant |
| F-4 | reference configuration: RC-1 to RC-5, RC-7 to RC-9 as inductive properties of the configuration state | the approved commit mechanism must be shown to have the properties that make it equivalent to "complete, legal, committed" | control inductions of comparable state: 8 to 12 s at 64 x 64 (`s1c_ind_*`) | **600 s** | **300 s** |
| F-5 | NUM-V, one-job part; RC-6 (both barriers exist) | no invalid product completes or exposes a result | none | **900 s** | **450 s** |
| F-6 | cell with deficit against references, both widths | the arithmetic the references change | cell inductions: under 60 s (docs/171) | **300 s** | **150 s** |
| **total** | | | | **6,000 s planned** | **3,900 s contingency** |

| | docs/200 | docs/207 | this proposal |
|---|---|---|---|
| planned | 7,200 s | 7,200 s | **6,000 s** (F-TW out: 300; F-4 back to 600: 300; F-1's 900 s moved from planned to conditional contingency, where it belongs: it is spent only on a failure) |
| contingency | 3,600 s (flat 50 %) | 3,600 s | **3,900 s, named per obligation** (3,000 s for one reformulation of each solver obligation at half its reserve; 900 s conditional for F-1) |
| **proposed ceiling** | 10,800 s | 10,800 s | **9,900 solver-seconds; maximum individual timeout 900 s** |
| difference | | | **900 s lower than docs/207:** 450 s are F-TW with its contingency; 450 s are the withdrawn F-4 increase with its contingency. Neither is transferred |
| the separate campaign's own budget | - | - | 7,200 s authorized, its use reported in docs/214; whatever is unused EXPIRES with that campaign and is not available to Stage 3 |

## 7. Summary of the proposal

| class | planned | contingency | ceiling | standing |
|---|---|---|---|---|
| simulation | 188 runs, over two baselines | 47 | **235 runs** | unreleased planning ceiling (owner) |
| formal | 6,000 s | 3,900 s | **9,900 s; 900 s per check** | proposal, reconciled; unreleased |
| synthesis | 4 runs | 2 | **6 runs** | unreleased planning ceiling (owner) |
| released | **nothing** | | | |

Unchanged: the tied-off refined engine as first deliverable; NA-K a named assumption with IO-K OPEN; the converter dependency (AE-1, Stage 5); every inherited deadline of docs/200 section 10; the three prerequisites NOT MET.
