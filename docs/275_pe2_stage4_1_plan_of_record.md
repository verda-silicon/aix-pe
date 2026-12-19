# 275. PE-2 Stage 4.1 verification closure: plan of record

> Status: **PLAN OF RECORD, committed before any Stage 4.1 execution** (editorial correction of the MA-3 row of section 4.1 made before any execution; first version `a2322f4`) (owner, docs/274 section 3). Branch `pe2/stage4.1` from `1f3cb3d`. Contract S4C r3 (docs/268) with the amendment AM-31 proposed here (section 3); architecture pin `aix-arch` docs/139 at `4f6c7f9b` (read only). Ledgers continue: `results/pe2_s4/sim_ledger.jsonl` (the Stage 4.1 attempts are added with allocations `S41-*`) and `results/pe2_s4/formal_ledger.jsonl`. Every new check is preregistered by name in `tools/pe2_s4_formal.py` / `tools/pe2_s4_plan.py` and committed before its first attempt. **No new acceptance criterion is weakened; the twelve criteria and their required evidence types are those of docs/259, docs/265 section 1 and docs/269.**

## 1. The twelve criteria: what is missing, what controls it, what is planned

| criterion | established (docs/273) | missing obligation | controlling clauses | required type | task |
|---|---|---|---|---|---|
| M-1 | DIF; product machine at 3 sizes (corrected engine `d3c2d56`) | re-establishment on the FINAL engine if it changes | C-1; E4-94 | IND, DIF | T9 |
| **M-2** | DIF (first engine) | **product machine against ENG-R: the step FAILED on `e_data`; cause unexplained** | C-2, G-3; E4-94 | IND, DIF | **T1** (first), T9 |
| M-3 | lifecycle group at 3 sizes | re-establishment on the final engine; the new reference-protection bookkeeping (T2) added to the group | L-clauses; E4-8 to E4-11, E4-64 | IND | T2, T9 |
| **M-4** | acceptance CMB, KA chain at 3 sizes | REL two-run (refused / not-ready start); KC ghost and KI-1 to KI-6 | K-1 to K-11; E4-12 to E4-17, E4-73, E4-100 | IND, REL | T4, T6 |
| **M-5** | cell bound B-1; ARI | term count at a cell <= KA (B-4) and the other premises; the composition | A-6, annex B; E4-39, E4-101 | IND, CMP | T6 |
| **M-6** | none by proof (3 timeouts at 4 x 4) | lifetime, derivation, association, isolation, applicability | R-3 to R-8, LT-1 to LT-6; E4-20, E4-31 to E4-38, E4-78 to E4-83 | IND, CMB, STR | T7 |
| **M-7** | DIF | REL two-run per refusal class | X-1, X-2, K-10; E4-47 | REL | T4 |
| **M-8** | failed-launch and held-error group at 3 sizes | release-once and cleanup accounting ghosts; simultaneous events; no lost acknowledgment | X-3 to X-14; E4-48 to E4-57, E4-88 to E4-92, E4-62 to E4-64 | IND, REL | T2, T5 |
| **M-9** | rows and completion only in FINAL; FINAL only at KA = KT from a launched LAST | ghost history; no stale result or reference association for a later product | X-11, K-8, L-7; E4-15, E4-54, E4-55 | IND | T5 |
| M-10 | DIF (first engine; one 64 x 64 sample repeated) | applicability to the final engine | V-2 to V-4; E4-69, E4-86 | DIF | T8 (sample) and applicability matrix |
| **M-11** | DIF; STR closure | REL or compositional noninterference | P-1; E4-65, E4-67, E4-68 | REL / CMP | T8 |
| M-12 | STR 9 of 9 (corrected engine) | recheck on the final engine | - | STR | T9 |

## 2. Ordered tasks (dependency-aware; a task stops when its stop condition holds)

| task | content | depends on | stop condition |
|---|---|---|---|
| **T0** runner validation | pure-Python tests of the formal runner on RECORDED logs and synthetic logs: induction depth >= 2 enforced in the plan (a depth-1 step is refused at plan time); base / step / cover / control / timeout / solver error / infrastructure classification; covers counted by cover cell and checked against the solver's status line; attempt accounting against allocations. Evidence erratum E-1 for `lc_cover_4x4k4` (docs/276) | - | any test failing: no formal execution |
| **T1** M-2 diagnosis | (a) ONE diagnostic attempt: the identical model and depth of `pm2_ind_4x4k4__r2` with the counterexample written (`--dump-vcd`); (b) identify the first divergent transition; (c) classify the cause from the list of docs/274 section 4; (d) the smallest correction of the cause (RTL, property, mapping or invariant), as a new name | T0 | the cause is not identified from the trace: M-2 stays NOT MET, dependent compatibility claims are not made |
| **T2** reference protection after abort (docs/274 section 5) | the smallest RTL change implementing AM-31 (section 3): partition-local internal bookkeeping; then the applicability assessment (section 5) | T0 | a normative contradiction with E4 revision 3 found: stop, submit the clarification request |
| **T3** monitor discrepancy | analysis of `px_abort_then_start_8_c` with the recorded script on the first engine, by reasoning from the script and the log; a discriminating monitor (it separates terms of discarded work from terms of live work, and still flags a live term aligned below its operand); a negative-control scenario in which a LIVE term is deliberately aligned below its operand (references written below the data, launch check cut by the bench is NOT possible: instead the monitor's own self-test by a mutated comparison, section 4) | T2 | - |
| **T4** M-7 and M-4 REL | two-run harness: copy A gets the inputs, copy B the same inputs with every REFUSED start, configuration action and acknowledgment of copy A removed (masked to "nothing presented"); assert every register of the two engines equal in every cycle, data registers included, equal at cycle 0 (assumption) and unguarded by reset; per refusal class a cover that the class occurs; a negative control (copy B masks an ACCEPTED action) | T0, T1 (the data-equality cause) | - |
| **T5** M-8, M-9 ghosts | release ghost per partition (count of product slot releases since the product's FIRST: at most one; exactly one per terminated product when its slot has gone); acknowledgment ghost (an accepted acknowledgment is followed by IDLE without a second acknowledgment, safety form: no acknowledgment accepted while a cleanup request is outstanding, and the cleanup completes when the slot retires); simultaneous-event covers (acknowledgment, abort and slot retirement in one cycle); history ghost for M-9 (a completion of the product only if FIRST accepted, every block launched without fault, LAST at KA = KT); no stale association: after a terminal outcome the next product's ghost references are its own | T2 | - |
| **T6** M-4 KC, M-5 term count | ghost per symbolic cell: terms received since the cell was initialized by a FIRST or SINGLE; IND: the count <= KA of the owning product (product rows), <= k (single job), and the count of the LAST's completion = KT; the composition CMP (docs/277): cell bound (established) + term count + ownership (lifecycle) => |acc| <= KT x T <= 32,768 x T. Decomposition per symbolic cell and per row if the monolithic form times out (route T-d, as the Stage 3 job-length proof) | T2 | timeout at 4 x 4: M-5 NOT MET by proof |
| **T7** M-6 | decomposition: (a) lifetime: references and marks unchanged while IN USE (IND); (b) derivation: the converter scale of a reference-using row = stored references (CMB, no ghost); (c) association: the ghost references at acceptance = the stored references while IN USE (IND, single ghost at the symbolic index, captured from a WIRE); (d) output position: the converted row is the drain pointer's row of the partition's slot (CMB); (e) isolation after fault and abort: with AM-31, no reference write until the consumers have gone (IND); (f) applicability: STR (T9). **The timed-out formulation is not repeated.** Discriminating objective of the decomposition: the timed-out model combined a 2-symbolic-index ghost, the scale selection over all rows and the lifecycle assumptions in one model; each part is now separate | T2 | a part times out at 4 x 4: that part NOT MET |
| **T8** M-11 | compositional noninterference: (a) STR: the transitive cone of every per-partition register of partition q (product record, accounts, references, marks, configuration state, staging, head, slots, row-chain and column-chain stages of q's rows) contains no register or input of partition p except the listed shared elements (mode; the converter grant; the row-conflict stall of q's own rows); (b) IND: the listed shared elements change q's state only by delaying (the grant enables a row transfer of q, never changes a value) and the mode does not change while either product is not IDLE (established, fl group); (c) DIF on the final engine: the P-S cases with the 8 simulation attempts of the S41-SPLIT allocation | T2 | - |
| **T9** re-establishment on the final engine | pm1 and pm2 (MA-1), lifecycle (MA-2), K (MA-3), failed launch (MA-7) at 4 x 4, 16 x 16, 64 x 64; structural MA-9 at the three sizes; corrected-engine simulation sample (S41-CORR) | T1 to T8 | - |
| **T10** submission | docs/278 | all | - |

## 3. Proposed contract amendment AM-31 (implements docs/274 section 5; mapped in docs/276 section 2)

**A partition whose persistent product was aborted while it was LIVE or FINAL, or faulted, keeps its reference storage protected until every squashed slot of that product has been released:** while such a slot remains, WRITE, COMMIT and CLEAR of the partition are REFUSED and change nothing, and no reference-using start of the partition can be accepted (the configuration is EMPTY and stays so). The configuration state is EMPTY at once (E4-62 unchanged); the product state of an aborted LIVE or FINAL product is IDLE at once (X-6 unchanged); starts WITHOUT references of the partition are accepted as before (they do not use the reference storage). For a faulted product the held ERROR (until the cleanup has completed) already gives this protection. A standalone job is not a persistent product: its Stage 3 abort behaviour is unchanged. Partition-local; the other partition is not affected. No externally visible state is added: the refusal is the existing refusal indication.

## 4. Allocations

### 4.1 Solver-seconds (released remainder; boundaries preserved; 300 s default, 600 s maximum with a preregistered justification)

| allocation | released remainder | planned in Stage 4.1 | content |
|---|---|---|---|
| MA-1 (M-1, M-2) | 1,960.0 | 1,680 | T1 diagnostic 30; pm2 corrected 4 x 4 (base 30, step 30, cover 30, control 30), 16 x 16 (60, 60), 64 x 64 (300, 300); pm1 on the final engine 4 x 4 (30, 30), 16 x 16 (60, 60), 64 x 64 (60, 600: the 600 s exception of docs/272 section 3, justified by the completed 487.5 s) |
| MA-2 (M-3, M-9) | 682.6 | 610 | lifecycle re-established with the AM-31 bookkeeping and the M-9 history ghost: 4 x 4 (30, 30, 60, 30), 16 x 16 (60, 60), 64 x 64 (100, 240) |
| MA-3 (M-4, M-7) | 719.5 | 700 | REL two-run (T4) 4 x 4 (30, 30, 60, 30), 16 x 16 (60, 60), 64 x 64 (130, 300). The K group of docs/272 is NOT re-run in MA-3 (no room); its applicability to the final engine is assessed (docs/276 section 3) |
| MA-4 (M-5) | 958.3 | 950 | term-count ghost 4 x 4 (30, 30, 60, 30), 16 x 16 (100, 100), 64 x 64 (300, 300) |
| MA-5 (M-6 lifetime) | 760.0 | 740 | T7 (a), (c), (e): 4 x 4 (30, 30, 60, 30), 16 x 16 (60, 60), 64 x 64 (170, 300) |
| MA-6 (M-6 scale) | 930.0 | 900 | T7 (b), (d): 4 x 4 (30, 30, 60, 30), 16 x 16 (60, 60), 64 x 64 (300, 300) |
| MA-7 (M-8) | 1,412.3 | 1,250 | failed-launch group re-established with the release and acknowledgment ghosts: 4 x 4 (30, 30, 60, 30), 16 x 16 (60, 60), 64 x 64 (100, 280); the simultaneous-event covers 4 x 4 (60) |
| MA-8 (M-11) | 570.0 | 560 | T8 (b) 4 x 4 (30, 30, 60, 30), 16 x 16 (60, 60), 64 x 64 (100, 190) |
| MA-9 | structural | 0 | T8 (a) and T9 at three sizes |
| SA-1, DG | 1,800 / 600 | 0 / up to 300 | DG only under docs/260 section 2.4, by a committed amendment after a timeout |

The K-accounting group of docs/272 (established at three sizes on the corrected engine) is not re-run in Stage 4.1: MA-3's remainder is needed for the M-7 relation. Its applicability to the final engine is assessed in docs/276 section 3; if the final engine changes the K-accounting cone, **the exact requested adjustment (MA-3 + 320 s from SA-1) is submitted and the re-run is not executed without it.**

### 4.2 Simulation attempts (at most 40; ceilings, not targets)

| allocation | ceiling | planned use |
|---|---|---|
| S41-M2 | 6 | only if the M-2 diagnosis needs a simulation reproduction (none planned) |
| S41-LIFE | 12 | AM-31 on the final engine: abort of LIVE and of FINAL with immediate reconfiguration attempted (refused until the slot has gone); abort with the FIRST staged; faulted product with acknowledgment, abort and slot retirement in one cycle; the same in partition 1 in SPLIT; reuse after each (8 planned) |
| S41-K | 8 | K accounting and invalid-result suppression on the final engine: the four P-K refusal runs and two P-X fault runs (6 planned) |
| S41-SPLIT | 8 | the P-S cases fault, abort, random, nested, backpressure, mode and the two 64 x 64 cases (8 planned) |
| S41-MON | 6 | the monitor diagnostic: the recorded abort-then-start script on the final engine (refusals now expected), the discriminating monitor's negative control, two corrected-engine correspondence samples (P-H, P-R) (4 planned) |

No synthesis. No second solver. No retry: a rerun is a new name in a committed amendment.

## 5. Concrete applicability, controls, stop conditions

Every property group: base and step (depth >= 2) at 4 x 4, 16 x 16, 64 x 64 (64 x 64 on the cut model, route T-b, witnesses the 4 x 4 cover and the final-engine 64 x 64 simulations); one cover per group (non-vacuity) and one negative control (a deliberately false assertion) per model; the REL harness also a negative control of the relation (copy B masks an accepted action). Structural correspondence (MA-9) on the final engine at three sizes before any 64 x 64 claim. **Stop:** a material contradiction with E4 revision 3; an allocation exhausted; a dependent failure that is not explained; a runner test failing.

## 6. Review

A non-author static review of every new or materially changed property, assumption, relational harness and ghost, before the first solver attempt of that group; recorded with its method and limitations in docs/276.

## 7. Amendment 1 (committed before the first Stage 4.1 solver attempt on the final engine)

| item | change |
|---|---|
| preregistered names | `tools/pe2_s4_formal.py plan41()`: 89 checks on E2 (`e2_*`: re-establishment of lifecycle, failed launch, pm1, pm2 with the corrected data property, structural; `s41_*`: ghosts `gh`, the four scale-association models `sca`, `scb`, `scc`, `scd`, the relation `rel`). Limits per allocation within the released remainders: MA-1 1,740 of 1,959.3; MA-2 610 of 682.6; MA-3 700 of 719.5; MA-5 760 of 760.0; MA-6 840 of 930.0; MA-7 1,260 of 1,412.3 |
| superseded, never started | `sc_ind_4x4k4` and the sc 16 x 16 and 64 x 64 checks; the pm2 16 x 16 and 64 x 64 checks of docs/272: not scheduled |
| **requested adjustment (not executed without approval)** | **the K-accounting group on E2 (`k` at 4 x 4, 16 x 16, 64 x 64): MA-3 has no room after the relation (19.5 s left). Requested: MA-3 + 320 s from SA-1.** The E1 -> E2 change is in the K group's cone (configuration-action refusal); until approved, M-4's K-accounting evidence stays on E1 and is assessed as not applicable to E2 |
| **not planned in Stage 4.1** | the cell-level term-count link of M-5 (B-4: terms at a cell <= KA): its inductive strengthening is the per-row delay relation that took Stage 3 a 125-check decomposition; I do not preregister a formulation I expect to be false. A launched-K ghost was considered and is not a substitute. **M-5 stays NOT MET by proof.** The M-11 relation (two-run with one partition's activity removed and stuttering-aligned comparison) is not planned either: **M-11 stays NOT MET by its required type** |
| M-11 partial | none beyond the Stage 4 structural closure and the E2 two-product simulations |

