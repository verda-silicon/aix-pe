# 246. PE-2 Stage 3: recorded dispositions of docs/243: A-8 closure, the accepted isolated fault-reporting limitation and its integration obligations, abort-coverage reconciliation

> Status: **DISPOSITIONS RECORDED (owner, docs/243) AND ONE RECONCILIATION BY THE IMPLEMENTER** (section 4). Nothing was elaborated, simulated, synthesized or solved to write this document. No RTL is changed.

## 1. Recorded dispositions

| item | disposition (owner, docs/243) |
|---|---|
| Stage 3 | **STAGE 3 IMPLEMENTATION, FUNCTIONAL SIMULATION AND CONCRETE-ENGINE A-8 CLOSURE ACCEPTED WITHIN THE APPROVED SCOPE — RESIDUAL FORMAL OBLIGATIONS OPEN.** Not unconditional acceptance. Stage 4 not started |
| accepted within demonstrated scope | the isolated RTL implementation; historical and actual-candidate compatibility; reference-enabled numerical simulation; the refined-engine abstraction correspondence; the four missing base cases; the reformulated reference-configuration and launch-gate proofs; the abort-specific safety properties; the three source-relocation smoke checks; the non-author static review, subject to its disclosed independence limitations |
| preserved | every historical failure, timeout, missing check and execution record (Stage 3: docs/228; targeted closure: docs/235; final completion: docs/241, including `fl_ind_64x64k128` TIMEOUT and the six checks not run). All earlier unused budgets expired |
| smoke checks | accepted; the declared monitor difference preserved; not campaign reproducibility; not repeated |
| non-author review | accepted within its same-model-family and briefing limitations; not independent toolchain verification, not human sign-off |

## 2. A-8: CLOSED within the approved scope (final disposition)

| | |
|---|---|
| **disposition** | **A-8 CLOSED** (owner, docs/243 section 2): the concrete-engine composition at **4 x 4 and 64 x 64 / KMAX 128, W = 56**, within the approved isolated single-job contract, the legal-shape assumptions and the validated converter domain |
| what is accepted | the controller and row invariants (G0; 64 row groups; the undivided set at 4 x 4); the concrete-engine structural correspondence (`c_ref_*`, `c_xc_*`, `c_inst_jl_*`); the cell bound at W 56 (base and step); the accumulator-to-converter connectivity |
| statement | for a legal job, every accumulator of ENG-R, and hence every converter input, lies in the sign-extended 48-bit domain [-2^47, 2^47) |
| **not extrapolated** | to any other configuration: not 16 x 16 (job length was not run there), not another KMAX, not W 48 (cell bound: see docs/245 section 4), not NCB = 2 |
| **IO-K** | **OPEN.** The closure assumes 1 <= k <= KMAX at an accepted start; the engine does not check it |
| OPEN, unchanged | full-range W 56 converter correctness; persistent accumulation bounds; product-level overflow |
| not to be done | no established row check is rerun; the feasibility and abstraction campaigns are not reopened |

## 3. Isolated fault reporting: limitation ACCEPTED for Stage 3 only

**The current fault indication of the isolated engine** (`lc_fail[p]`; owner's record, docs/243 section 8):

| property of the indication | |
|---|---|
| form | a one-cycle pulse per partition |
| relation to completion | distinct from completion (`done[p]`) |
| job identification | carries no job tag |
| persistence | not held until acknowledged |
| diagnosis | does not identify the failing reference index |
| concurrency | can coincide with completion of an earlier job (and with the "gone" indication of an aborted earlier job) |
| product state | does not establish a persistent product-error state |

**This interface is not complete integrated fault reporting and is not described as such anywhere in the Stage 3 record.** No fault-interface RTL change is made in Stage 3.

### Integration obligations carried into the applicable integrated command-interface contract (mandatory guarantees; new register entries, docs/101 section 23)

| id | guarantee the integrated interface must provide | what the isolated engine offers today |
|---|---|---|
| **IO-F1** | unambiguous command or product association of a fault | none: an untagged pulse; association only by the user remembering the one staged job of the partition |
| **IO-F2** | reliable fault observation | none beyond sampling every cycle |
| **IO-F3** | correct retirement of faulted commands | the engine drops the job and empties the configuration; nothing retires a command |
| **IO-F4** | correct handling of a concurrent earlier completion and a later fault | both pulses can occur in one cycle for different jobs; nothing orders or separates them |
| **IO-F5** | applicable persistent-product invalidation | none: no product state exists in the isolated engine |

Not frozen by this record: any signal encoding, job-tag mechanism, sticky-error mechanism or acknowledgment protocol. Failing-index reporting is an OPTIONAL diagnostic capability unless separately required. Deadline: with the integrated command interface (the stage that implements command admission and sequencing); none of these is a Stage 3 obligation.

## 4. Abort coverage: reconciliation against the original preregistered acceptance matrix

Fact preserved: **the sixteen general interface assertions are NOT established across aborts.** They are established tied off (64 x 64, by transfer) and reference-enabled without aborts (4 x 4 and 64 x 64, directly). The abort-specific safety properties (group AB) are established at 64 x 64 and accepted.

| original criterion (docs/226 section 6) | mandatory? | does it require the sixteen assertions across aborts? | finding |
|---|---|---|---|
| A-1, A-2, A-3 tied-off compatibility and equivalence | yes | no: tied off, no abort is ever presented | - |
| A-4 reference configuration | yes | no. It requires the configuration behaviour of section 3.2, including ABORT, by directed cases (IR-13) and Q-5 | met: four directed runs; Q-5 at three sizes; group AB |
| A-5 conformance for legal jobs | yes | no | - |
| A-6 no row for a stopped job | yes | no. Its text names the refused start and the failed launch check; Q-8 adds squashed slots | F-5 at three sizes with base cases; group AB |
| A-7, A-8 | yes | no; aborts are free in their models | - |
| **A-9 interface assertions** | **no: SUPPORTING** ("Stage acceptance needs A-1 to A-8. A-9 and A-10 are supporting", docs/226 section 6) | **its own text excludes aborts**: "with the ghost adapted to refused starts and failed launch checks, abort excluded by assumption"; docs/227 section 4: "F-2 interface part only: no abort" | met in exactly the preregistered scope |
| A-10 | supporting | no | - |

**Result: no original mandatory acceptance criterion requires additional across-abort evidence. There is no blocker from abort coverage.** The limitation is preserved as a coverage limitation and the Stage 3 scope is not expanded: no interface campaign is rerun, no abort solver allocation exists or is used.

What remains unproved about aborts, stated so that it is not read into the above: the sixteen assertions across an abort; that an aborted job eventually goes (liveness); the other partition's undisturbed operation beyond its configuration state (by simulation: `ir13_abort_other_partition`). **No claim of complete reference-enabled lifecycle correctness is made.**
