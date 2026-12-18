# 226. PE-2 Stage 3: the governing stage contract (isolated engine refinement ENG-R, B56/S24)

> Status: **GOVERNING STAGE CONTRACT, assembled once** (owner, docs/224 section 2; U-S1) from docs/200, docs/207, docs/218, docs/222 and the reconciliation docs/225, under the approved numerical contract `aix-arch` docs/120 E3-1 to E3-61 at `d3c19951` and the controlling decisions of docs/224. Where this document and an earlier `aix-pe` proposal differ, this document governs for Stage 3. The preregistration with exact runs and checks is docs/227. **Stage 3 is isolated, reversible design work: it is not adoption of Architecture B, changes no production default, instantiates nothing in the subsystem top, and does not begin Stage 4.**

## 1. Scope

| | |
|---|---|
| deliverable | a refined streaming engine **ENG-R**: a NEW module `mx_stream_r` in a NEW file `rtl/matrix/mx_stream_r.v`. `rtl/matrix/mx_stream.v`, `mx_cell.v`, `win2f32.v`, `mx_feed.v` and `matrix_subsystem_top.sv` are NOT modified; nothing instantiates ENG-R outside verification |
| function added | a per-partition reference configuration (write, commit, clear), reference-using jobs with a launch check, a job abort, error and slack indications. Arithmetic at W = 56, S = 24, KMAX = 128, reference domain 1 to 254 |
| reused unchanged | `mx_cell` (its alignment already accepts any deficit; a reference only enlarges deficits) and `win2f32` |
| instantiated modules of the stage | `mx_stream_r`, `mx_cell`, `win2f32`; in simulation also `mx_feed` and the bench's sink `drain_fwd`, both unmodified |
| not implemented (docs/224 section 13) | persistent multi-K accumulation and product-level K accounting; full-range W 56 converter work; W 64 / S 32; command admission or sequencing; a reference producer; a system manager; any L1 or region change |

## 2. Named assumptions and limits (docs/224 section 4)

| id | assumption or limit | standing |
|---|---|---|
| **NA-K** | legal shape at `start`: 1 <= k <= KMAX, 1 <= m <= R (R / 2 in SPLIT and for partition 1), 1 <= n <= C. The engine compares nothing with KMAX | harness assumption in every proof and every pass criterion. **Not an implemented or verified system guarantee. IO-K OPEN** |
| **NA-A** | the reference set supplied is the one derived for the operands supplied (association), and the operands do not change between derivation and consumption (upstream lifetime) | not visible to the engine (E3-12). **Every result of the stage is conditional on it. The binding chain is NOT established** |
| **NA-L** | the operand-load protocol of the existing engine: a job's operands are loaded, with their block maxima complete, before the job is launched; a context named by a job is not rewritten while `a_use` / `b_use` report it | as for the existing engine; kept by the benches |
| **L-CV** | converter evidence is restricted to accumulator values in the sign-extended 48-bit domain. The stage must ESTABLISH that every reachable accumulator value of a legal job is in that domain (section 6, AD); it is not assumed from KMAX = 128 | if a legal reachable state outside the domain is found: stop the affected claim and report. Full-range W 56 converter correctness OPEN |
| registered `out_ready`; clock-aligned reset | as the existing engine's header requires | harness |

## 3. Behaviour of ENG-R (what, not how; no encoding, port list or timing is frozen by this contract)

### 3.1 Tied off

With no configuration action, no reference-using start and no abort ever presented, ENG-R is the existing engine: same result words, row order, tags, completion, readiness, context-use outputs, **cycle for cycle** (E3-49; cycle identity is this contract's criterion), at W = 48 and W = 56, at configuration H and at configuration C.

### 3.2 Reference configuration (per partition)

States: EMPTY, OPEN, COMMITTED, IN USE. (The UNUSABLE state of docs/120 E3-19 is not implemented: docs/225 R-1.)

| action | accepted when | effect | otherwise |
|---|---|---|---|
| WRITE (partition, axis, index, value) | state EMPTY or OPEN; the partition exists in the current mode; index inside the axis range of the partition in the current mode (rows: R in FULL for partition 0, R / 2 in SPLIT and for partition 1; columns: C); 1 <= value <= 254; that index not written since the configuration was last EMPTY | stores the value, marks the index written, EMPTY becomes OPEN | **REFUSED: nothing changes**: no value, no written mark, no state (docs/225 R-1, R-4) |
| COMMIT (partition, m, n) | state OPEN; 1 <= m <= row range, 1 <= n <= C; the written set is EXACTLY rows 0 to m - 1 and columns 0 to n - 1 | COMMITTED for (m, n) | REFUSED: nothing changes |
| CLEAR (partition) | state EMPTY, OPEN or COMMITTED | EMPTY; all written marks cleared | REFUSED in IN USE: nothing changes |
| start, using references | state COMMITTED; the start's (m, n) equal the committed (m, n); the start does not change the mode; no abort of the partition in the same cycle; the engine is ready for the partition | the job is accepted; IN USE | **REFUSED start:** not accepted, error indication, nothing changes (configuration, mode, live jobs) |
| start, not using references | state EMPTY (E3-50); ready | accepted as today | REFUSED start, as above |
| launch check, at the engine's internal launch of an accepted reference-using job | every row reference i < m is at least the block maximum of that row of the A operand the job reads, and every column reference j < n at least the block maximum of that column of its B operand, on the data loaded | the job is launched; its alignment and its output scale use the references | **not launched:** the job is dropped, no row, nothing accumulated, error indication; the configuration returns to EMPTY (docs/225 R-5 (c)) |
| end of a reference-using job (its last row accepted) | - | EMPTY; references never carried over (E3-29) | - |
| ABORT (partition) | any time | configuration EMPTY at once; a staged job is dropped; every job of the partition in flight exposes no further row and no completion; the other partition is unaffected (E3-31). In-flight work is drained internally; an indication tells when it has gone | - |
| mode change | only by an accepted start without references when nothing is staged or in flight (as today) | every configuration EMPTY (E3-32) | - |
| reset | - | every configuration EMPTY; nothing pending (E3-30) | - |

Completeness is per index; no count of writes exists in the design. Simultaneous events are ordered so that no action is partly applied: an abort wins over everything of its partition in that cycle; a start accepted with references wins over a CLEAR of the same cycle; any configuration action in a cycle in which the mode changes is refused.

**Limitation that follows from E3-14 and E3-32, stated:** writes are validated against the CURRENT mode and a mode change empties every configuration, so a reference-using job can never be the job that changes the mode; the mode is changed by a job without references. Whether that is acceptable for later stages is not decided here.

### 3.3 Arithmetic of a reference-using job

E3-33 to E3-45 as written. In the design: a term's alignment deficit is formed against the reference of its row and of its column instead of the block maximum; the cell is unchanged; the conversion scale `ea + eb - 268 - S` is formed from the references. Slack (largest row slack, largest column slack of the job) is observable and is never a pass or fail condition. Mandatory validity (domain, completeness, no underestimate) is checked by the engine; association and upstream lifetime are not (NA-A). Numerical quality (slack, truncation error, cancellation sensitivity, output accuracy) is reported where measured and decides nothing: **no slack threshold and no total-slack ceiling exists; a legal conservative reference is never invalid for being conservative.**

Signed zero (docs/224 section 6): an accumulated value of exactly zero gives +0; a non-zero accumulated value whose conversion rounds to zero gives a zero of its sign (E3-42). Architecture A's existing behaviour for jobs without references is not changed.

## 4. Configurations and provenance

| | H (historical) | C (candidate) |
|---|---|---|
| engine | TW 10, CARB 0, NBW 1; NC 2, NCB 1, PART 1, S 24, AW = KMAX, NAW 1, SW 1 | TW 10, **CARB 1, NBW 2**; the rest as the candidate file through the parameter map |
| bench feeder (not engine parameters) | BWR 1, PF 1 | BWR 2, PF 2 (the feeder must deliver two B rows per cycle); BW at its default (the size's maximum), which at 64 x 64 is the candidate's 128 |
| W | 48 or 56 by declaration | 48 or 56 by declaration |
| sizes | those of the recorded workloads: 8 x 8 KMAX 16 and smaller, 16 x 16 and 64 x 64 KMAX 128 | the same, as declared reductions; 64 x 64 KMAX 128 is the candidate size |
| label | computed; CARB and NBW declared as "Baseline H" | computed: `CANDIDATE` or `CANDIDATE-REDUCED(...)` |

Provenance (CP-1 to CP-8, mandatory): every simulation build and every formal model has its engine parameters READ BACK from its own elaboration and compared with the candidate before its results are used; the label and configuration hash go into the ledger line. `mx_stream_r` is added to the parameter map with the same seventeen parameters. Evidence is cited at its read-back configuration only (E3-61): H is not evidence for C, nor the reverse. No timing is compared across H and C.

## 5. Deliverables and order (docs/224 section 11)

| step | content | gate |
|---|---|---|
| I-1 | this contract; the preregistration docs/227 | before everything below |
| I-2 | parameter-map annotation (CC-1; `mx_stream_r`), ONE invocation of `test_cprov.py` | infrastructure allowance, outside the simulation budget |
| I-3 | candidate-bench readiness assessment (section 7); bench adaptation where needed, in commits separate from RTL | before any run labelled C |
| D-1 | ENG-R with the complete interface, verified TIED OFF: S-H1, S-H2, S-C1, S-C2; F-1 | **no reference-enabled acceptance while a material tied-off defect is open** |
| D-2 | reference configuration verified: S-D; F-4 | |
| D-3 | reference-enabled single-job arithmetic verified: S-B, S-C; F-3, F-5; accumulator-domain invariant AD (F-6 with F-2) | |
| D-4 | formal residue F-2; synthesis Y-1 to Y-4 (structural attribution only) | |
| D-5 | submission; stop | no Stage 4 |

ENG-R is written once with its full interface; "tied off" is a way of driving it, so D-1 verifies the same RTL that D-2 and D-3 verify.

## 6. Acceptance criteria

| id | criterion | evidence |
|---|---|---|
| **A-1** tied-off compatibility, H | on the 44 recorded Stage 1 workloads at W 48, and on 16 selected workloads at W 56: the bench passes and the run's result record (counters, event record hash, per-cycle record hash, vector hash) EQUALS the immutable Stage 1 / Stage 2 record of the same workload | S-H1, S-H2 |
| **A-2** tied-off compatibility, C | on the 14 selected workloads at W 48: the unmodified engine at C passes the bench (this is also the bench-readiness evidence), and ENG-R tied off at C gives the equal result record, cycle for cycle; at W 56 ENG-R gives the equal result record again | S-C1, S-C2 |
| **A-3** control equivalence, tied off | the control outputs of ENG-R tied off and of `mx_stream` are equal in every cycle from reset, by induction on a product machine, at 4 x 4 and 16 x 16 at candidate engine parameters (64 x 64 if it completes within its limit; otherwise reported as not established at that size) | F-1 |
| **A-4** reference configuration | RC-1 to RC-9 of docs/207 and docs/218 in the atomic-refusal form of section 3.2, as inductive properties; and every directed case IR-1 to IR-13 gives its required outcome | F-4; S-D |
| **A-5** conformance for legal jobs (E3-59) | every result row of every reference-using job is bit-identical to pe2-n2.0 evaluated with the same references, W 56, S 24; with references equal to the block maxima the bench's own model (the job without references) is reproduced | S-B, S-C |
| **A-6** no row for a stopped job | a refused start and a failed launch check produce no row, no completion, nothing accumulated into a later result | S-D; F-5 |
| **A-7** no negative deficit reaches a cell | in every reference-enabled simulation a monitor asserts, at every term of a reference-using job, that the reference is at least the element's effective exponent; the launch gate itself is proved | monitor in S-B, S-C, S-D; F-3. **Data-level soundness is by simulation and argument, not by proof** |
| **A-8 accumulator-domain invariant (AD)** | for a legal job under NA-K: every accumulator value is in [-2^47, 2^47). Established by composition of (i) a cell-level inductive bound, magnitude at most (terms since `first`) x 255^2 x 2^24 for ANY deficits, and (ii) the job-length invariant on ENG-R, at most KMAX terms between two `first` in every cell. Also monitored in every simulation | F-6; F-2 (job length); monitors |
| **A-9** interface assertions on ENG-R (supporting) | the sixteen Stage 1 interface assertions, with the ghost adapted to refused starts and failed launch checks, abort excluded by assumption | F-2 (interface part) |
| **A-10** structural attribution | cell counts and longest topological path of ENG-R against `mx_stream`, generic flow, reported with NO threshold | Y-1 to Y-4. **No frequency, area or closure claim** |
| illegal shape (S-E) | observation only; no criterion; never evidence that illegal shapes are safe | S-E |

Stage acceptance needs A-1 to A-8. A-9 and A-10 are supporting. Anything not established is reported as not established.

## 7. Candidate-bench readiness assessment (first task before any run labelled C)

| aspect (docs/224 section 9) | how it is assessed |
|---|---|
| stimulus generation; B-row delivery | by reading the bench and its feeder parameters (BWR, PF) and by the bench's own protocol checks in S-C1's runs of the UNMODIFIED engine at C (B rows through the right bank port; no row written that no beat carried; no write into a context in use) |
| arbitration | observed: counts of cycles in which both partitions have a final row, and the grant sequence, from the engine's signals in SPLIT workloads |
| handshake; scoreboard | every result row compared by the bench with its imported reference model; pass of the unmodified engine at C |
| expected timing | none imposed across H and C; inside C the unmodified engine is the timing reference |
| reset and retirement | `reset_split`, `reset_mid_run`: the bench's own checks; completion counts |
| outcome | recorded before ENG-R results at C are used. If the unmodified engine does not pass the bench at C, baseline C is declared NOT AVAILABLE for the affected workloads and the bench is adapted (verification code only, separate commit), within the run budget |

## 8. Budgets, allocation, contingency, stop

| class | planned | contingency | limit |
|---|---|---|---|
| simulation | 188 runs: S-H1 44, S-H2 16, S-C1 28, S-C2 14, S-B 30, S-C 24, S-D 28, S-E 4 | 47 | **235** |
| formal | 6,000 s: F-1 0 (structural attempt) , F-2 2,400, F-3 1,800, F-4 600, F-5 900, F-6 300 | 3,900 s: F-1 900 (the inductive product-machine check, used if the structural identity does not hold), F-2 1,200, F-3 900, F-4 300, F-5 450, F-6 150 | **9,900 s; 900 s per check** |
| synthesis | 4 runs | 2 | **6** |
| infrastructure allowance | one invocation of `test_cprov.py` | - | separate; not a simulation run |

| rule | |
|---|---|
| counting | every started run or check counts, also one that fails for an infrastructure reason; a retry is a new counted run under a new name |
| contingency | used only for: a rerun after a defect of verification code or of ENG-R has been corrected (the failed run stays in the ledger); a reformulated check under a new name. **It is not a second campaign and is not spent to enlarge coverage** except to close a coverage gap found by observation, within the 235 |
| no transfer | a group's unused planned runs or seconds are not moved to another group; unused budget expires with the stage |
| a timed-out check | is never run again |
| ordering | essential checks (A-1 to A-8) before supporting ones (A-9, A-10) |
| **stop conditions** | (1) a legal reachable accumulator state outside the 48-bit domain: stop A-5 and A-8 claims, report. (2) a tied-off difference that is not understood: no reference-enabled acceptance. (3) a conflict between governing inputs not resolved by docs/225: stop the affected work, report. (4) a budget limit reached: stop that class, report what is not established. (5) baseline C not available: report; H-side work continues |

## 9. Inherited obligations and deadlines (unchanged; none closed by this stage)

G-2 and AC-76; target-technology feasibility (T-1); full-range W 56 converter (AE-1); product-level overflow; persistent multi-K correctness; Reference–Operand Binding enforcement; generation-safe reuse (IO-G) and all eleven aliasing paths; distributed admission and progress; OB-2, OB-3, OB-8; C1 to C3; IO-K; every other row of docs/101. Later-stage contract directions (docs/222; docs/224 section 12) constrain integration and authorize nothing here.
