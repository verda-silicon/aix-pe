# 132. PE-2: verification infrastructure (readiness) and Stage 1 preregistration

> Status: PREREGISTRATION, committed BEFORE any Stage 1 study run; the matrices are `results/pe2_s1/plan.json`. Stage 1 = the existing-engine
> compatibility BASELINE of the pinned, UNMODIFIED streaming matrix engine. No functional RTL is written or changed in this stage. Budgets (owner,
> docs/131): 64 simulation runs, 8 solver-hours, 0 synthesis runs, 3,600 s per solver check. Development runs made before this commit are declared in
> section 6 and counted.

## 1. Infrastructure (`tools/vinfra.py`; self-tests `tests/unit/test_vinfra.py` on a toy module, no project design)

| required (docs/131 item 3) | implemented as | self-test |
|---|---|---|
| immutable source snapshots | `snapshot()`: the git worktree `build/pin_pe1_5` must be at the tag `pe1_5-conditional-closure` and clean, checked for every manifest; source directories read-only; builds go outside it | manifest test |
| automatic source and configuration manifests | `manifest()`: sha256 of every source file, snapshot and repository revisions (with any uncommitted path named), tool versions, parameters, the exact command; a key over sources + configuration + command; one JSON per run in `results/<stage>/manifests/` | the key changes with a source byte and with a parameter |
| expected and elaborated property counts | `formal_check()` elaborates with Yosys, lowers the formal cells, lists asserts / assumes / covers BY NAME and compares their numbers with the check's declared expectation before any solver runs | a wrong expectation is refused (AUDIT FAILED) |
| formal-block activation checks | zero elaborated properties where some are expected = FORMAL BLOCK INACTIVE (the precedent: five vacuous stage f.2 records whose declaration lacked a define) | the toy without its define is refused |
| assumption provenance | every elaborated assumption must be declared with its source in the check's specification, and every declared one must be elaborated | an undeclared and a missing assumption are both refused |
| non-vacuity checks | cover mode: every cover must be reached under the same assumptions; canary mode: a deliberately false assertion must be FOUND | a contradictory assumption makes the cover unreachable and the canary unfound: both reported as VACUITY |
| automatic run ledgers; failed and incomplete runs preserved | `Ledger`: a line before every run, a line after; a planned line without a result is INCOMPLETE and stays, counted at its full reserve; nothing is ever removed | ledger test |
| budgets | a run whose reserve would exceed the budget is refused BEFORE it starts; a TIMEOUT is a result and its key is never run again | ledger test |
| reproducible execution commands | recorded in every manifest and ledger line | - |
| stage-specific acceptance reports | `tools/pe2_s1_report.py` generates docs/133 from the ledger; a unit test checks the document against the records | at the Stage 1 review |
| Docker and CI prerequisites | a CI job for the infrastructure self-tests is added to `.github/workflows/ci.yml`. **Status: NO CI RESULT exists for this repository's recent commits, and Docker was never run (the daemon is not started, by standing instruction).** Under the accepted plan (docs/129 section 0) Docker and CI bind at their established milestones; Stage 1's local results are labelled NO CI RESULT. This is reported as an open prerequisite, not bypassed |

Limits of the infrastructure, stated: provenance is a declared text per assumption, not a proof that the environment meets it; the property audit
counts and names cells, it does not judge their content; solver cost is wall-clock seconds of `yosys-smtbmc` with z3 on this machine.

## 2. What Stage 1 establishes, and its boundary

The baseline of `rtl/matrix/mx_stream.v` with `mx_cell.v`, `win2f32.v`, `mx_feed.v` at the tag (configuration `full_streaming`: two operand contexts,
the engine PE-2 would refine): numerical behaviour, job lifecycle, reset behaviour, FULL / SPLIT behaviour, and interface guarantees at the engine's
ports. **Deviation from docs/129 stage 1, by the owner's instruction "do not modify functional engine RTL": no tied-off copy of the engine (ENG-R) is
created in this stage; the baseline is recorded on the existing module itself. The copy and its equivalence belong to the stage that first changes
anything (Stage 2).**

**Isolation (owner, docs/131 item 7: the module list is necessary, not sufficient).**

| question | answer for Stage 1 |
|---|---|
| instantiated modules | simulation: the snapshot's engine bench `tb_mxs` with `mx_stream`, `mx_feed`, `mx_cell`, `win2f32`, the bench's L0 model sources and `drain_fwd` (the bench of aix-arch phase 5.1, as imported). Formal: `mx_stream`, `mx_cell`, `win2f32` under the observer `formal/pe2_s1/mxs_fv.sv`. Nothing of `rtl/l1`, `rtl/sys`, no DMA engine, no descriptor issuer, no ownership table |
| does correctness of what is established depend on unresolved L1 ownership (OB-2, OB-3)? | no: there is no L1 and no region in either set-up; operands come from the bench's vector files or are arbitrary (formal) |
| on external-service accounting or progress (OB-8)? | no: no external side exists in either set-up |
| on arbitration (AC-70)? | no L1 arbitration. The bench's L0 read / write arbitration is part of the imported bench, not an obligation under review |
| on descriptor-issuer guarantees (C1 to C3)? | no: no descriptors; the bench drives `start` and the load ports directly |
| environmental assumptions the results DO rest on | E-1 legal job shapes (formal assumptions `a_shape0`, `a_shape1`; the generator asserts them in simulation); E-2 reset before use; E-3 `out_ready` driven from registered state (the engine's stated requirement; the observer registers it); E-4 in simulation, the bench's own sequencing of loads and starts (a context is not loaded while a job reads it): the engine's guarantees are established UNDER that driver, which is exactly what a future sequencer must reproduce (S-G9); E-5 formal: operand write ports tied off, operand data arbitrary: the formal results are about job control only |

## 3. Simulation matrix (44 runs; 20 in reserve for development, failures and reruns)

| block | runs | what | source |
|---|---|---|---|
| S1-A | 30 | the bench's own regression suite (`regress_suite()` of the snapshot): two tiles, long sequence, residency, weight and activation reuse, k = 1, 1 x 1 x 1, irregular shapes with wide exponents, special values, SPLIT independent / shared weights / shared resident / irregular / shared mix / partition 1 only, mode transitions, six backpressure runs, random stalls, stalls with residency, input stalls, one-entry FIFO, **reset in mid run (FULL then SPLIT; SPLIT with weights)**, a 4 x 4 array with special values, an 8 x 16 array | unchanged from the pin |
| S1-B | 8 | 16 x 16, KMAX = 128: stream FULL; SPLIT shared weights; special values with irregular shapes; mode transitions; stalls and backpressure; reset in mid run; resident weights; wide exponents | new run definitions for the same bench (`tools/pe2_s1.py extra_runs`) |
| S1-C | 6 | 64 x 64, KMAX = 128: the first six of S1-B | the same |

Every run: configuration `full_streaming`; the bench compares every result row bit for bit with the imported reference model and checks its own
protocol assertions; recorded per run: PASS / FAIL, error lines, the bench's counters, and sha256 of the event file, the per-cycle file and the
vector file (the cycle-identity record later stages compare against).

**Hypothesis HS-1 / threshold:** all 44 runs PASS with no error line. Any FAIL is a baseline failure: it is preserved, reported, and Stage 1 stops for
review (it would mean the pinned engine does not meet its own bench).

## 4. Formal matrix (6 checks at R = C = 4, KMAX = 4; reserve 6 x 3,600 s of the 28,800 s)

Observer `formal/pe2_s1/mxs_fv.sv` over the engine's ports, with a ghost queue of accepted jobs per partition. Assumptions: `a_reset`, `a_shape0`,
`a_shape1` (provenance in `plan.json`).

| guarantee (asserted) | meaning |
|---|---|
| `g_reset` | in the first cycle out of ANY reset: not busy, no `done`, no `out_valid`, no accepted job outstanding |
| `g_onehot` | at most one partition offers a row on the shared result bus |
| `g_bound0/1` | at most three accepted, uncompleted jobs per partition (one staged, two in slots) |
| `g_tag0/1` | a row that is taken carries the tag of the OLDEST accepted, uncompleted job of its partition (jobs complete in acceptance order) |
| `g_last0/1` | `out_last` is set exactly on the m-th row of that job |
| `g_done0/1` | `done` pulses exactly in the cycle after the job's last row was taken, and never otherwise |
| `g_busy0/1`, `g_quiet0/1` | `busy` is exactly "an accepted job is uncompleted"; no row is offered by an idle partition |
| `g_mode` | `mode` changes only in the cycle after a start was accepted |
| `g_ready1` | partition 1 accepts only when SPLIT is requested |

| check | mode, depth | expectation (elaborated counts: asserts / assumes / covers) | passes when |
|---|---|---|---|
| f1_bmc | bounded, 20 cycles from reset | 16 / 3 / 5 | no assertion fails |
| f2_cover | cover, 20 | 16 / 3 / 5 | all five covers reached: a FULL job of more than R/2 rows completes; a partition-1 job completes; two jobs outstanding; the mode changes after a completed job; a row taken after backpressure |
| f3_canary | bounded, 20, with the false assertion "partition 0 never completes" | 17 / 3 / 5 | the canary IS found (the assertions are live under the assumptions) |
| f4_reset_bmc | bounded, 16, reset free at any time | 16 / 3 / 6 | no assertion fails |
| f5_reset_cover | cover, 16, reset free | 16 / 3 / 6 | all six reached, including a reset that hits a busy engine |
| f6_induction | 8-induction | 16 / 3 / 5 | REPORTED either way: the observer invariants are not expected to be inductive without strengthening over the engine's internal state; a failure here is the first evidence of what a later proof must add, not a Stage 1 failure |

**Hypotheses.** HF-1: f1 and f4 hold to their depths. HF-2: f2, f5 reach every cover; f3 finds the canary. HF-3 (expectation, not a criterion): f6 is
not established. **Class of evidence:** BOUNDED from reset at a reduced size; not inductive; says nothing about 64 x 64 beyond what simulation shows.
A timeout is a result and is not rerun.

## 5. Acceptance of Stage 1 (docs/129 stage 1, restated for the scope of section 2; nothing weakened)

HS-1 (44 of 44); HF-1 and HF-2; every run and check has its manifest and ledger lines; the snapshot is clean before and after; budgets not exceeded;
failed and incomplete runs preserved and reported. The equivalence part of docs/129 stage 1 (ENG-C1 for a refined module) is NOT claimed: no refined
module exists; it moves with the copy to Stage 2 and is stated as such.

## 6. Development work before this preregistration (declared; counted)

| what | ledger | outcome |
|---|---|---|
| simulation `two_tiles` (development) | `results/pe2_s1/ledger.jsonl` | ERROR: the build directory's parent did not exist (a defect of the runner; fixed: it creates the directory). Counted: 1 run |
| simulation `two_tiles` (development), again | the same | PASS. Counted: 1 run |
| formal `f1_bmc` at depth 6, 300 s limit (development) | the same | elaborated 16 / 3 / 5 as expected; no assertion fails to depth 6; 2.3 s. Counted: 2.3 s |

No study run has been made. Simulation used: 2 of 64. Solver time used: 2.3 s of 28,800 s.

## Addition 1 (recorded BEFORE execution; contingency use of the solver budget)

**What happened.** `f1_bmc` (bounded, 20 cycles) reached its 3,600 s limit: TIMEOUT. It is a result and is not run again. `f2_cover` reached all five
covers in 116.5 s, `f3_canary` found the canary in 38.1 s, `f5_reset_cover` reached all six covers in 200.3 s. At the time of this addition
`f6_induction` is running and `f4_reset_bmc` (16 cycles) has not started. So far no bounded depth beyond the development check (6 cycles) is established.

**Contingency checks** (`results/pe2_s1/plan_contingency.json`): the SAME properties and assumptions at a SHALLOWER bound; a weaker claim, not a rerun.

| check | mode, depth | limit | run when |
|---|---|---|---|
| `cf1_bmc_d12` | bounded, 12 cycles from reset | 3,600 s | after the preregistered checks |
| `cf2_reset_bmc_d10` | bounded, 10 cycles, reset free | 3,600 s | ONLY if `f4_reset_bmc` does not establish its 16 cycles |

Why these depths: a bound must at least contain a completed job to be worth stating; whether 12 and 10 cycles do is checked from the cover results
(the step at which each cover is reached is in the solver output and will be reported). Budget: at most 7,200 s more; with every remaining
preregistered check at its limit the total stays below 28,800 s. If a contingency check also times out, that is the result. No further depth will be tried.

## Addition 2 (recorded BEFORE execution; still before any contingency check has run)

Addition 1 said the step at which each cover is reached "will be reported". The infrastructure did not keep the solver's output for `f2_cover` and
`f5_reset_cover` (a gap of the infrastructure, now closed: the solver log is stored beside the model and the cover steps go into the ledger). Those
two checks are NOT run again. Instead two cover checks AT THE CONTINGENCY DEPTHS are added, which show directly which behaviours the shallower bounds
contain: `cf3_cover_d12` (cover, 12 cycles) and `cf4_reset_cover_d10` (cover, 10 cycles, reset free; only if `cf2` is run). A cover that is NOT
reached at the shallower depth is reported as such: it limits what the corresponding bounded check says, it is not a failure of the engine.
