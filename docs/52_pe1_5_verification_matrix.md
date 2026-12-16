# 52. PE-1.5: verification and formal-proof matrix (approved with amendments; stages a, b and c executed and decided; before the contract-delta review)

> Status: approved by the architecture owner on 2026-12-15 with the amendments of docs/54 (the proposed version is in the history at `87df7ba`).
> It states what PE-1.5 verifies, by which method, and what each result may and may not be called. It is a PLAN: results are in the stage reports
> (stage a: the formal carry-over report), not here. The rows of section 2 are executed (docs/55), those of sections 3 and 4 too (docs/57, docs/58, docs/59; summary below each table); the others are not authorized. Stages as in docs/49 (revision 2), experiments
> as in docs/51, criteria as approved in docs/53. Names of existing checks are those of `results/pe1_4_closure/formal/properties.csv` at `e58aee8`.

## 1. Rules for every result

| result | meaning | may be reported as |
|---|---|---|
| INDUCTIVE | base case and induction step pass; the property holds for every reachable state of the model, at the stated parameter values | proved, for that model and those parameters |
| BOUNDED (k) | no violation in the first k cycles after reset (or after the stated symbolic start) | bounded to k; a claim about cycle k + 1 is not made |
| COVERED | a trace reaching the target exists within the bound | reachable; the properties over that state are not vacuous |
| EXPECTED COUNTEREXAMPLE | a property that must fail does fail (an unfair policy, a seeded bug) | detected |
| TIMEOUT | the solver ended without an answer within the budget fixed beforehand | **NOT ESTABLISHED**; never a pass |
| UNKNOWN | the solver gave no answer | **NOT ESTABLISHED**; never a pass |
| NOT RUN | the check was not started | not run, with the reason |

Further rules:

1. A budget is fixed before a run and recorded with the result. *(owner, docs/54)* Stage a: 3,600 s per solver check and 24 h of wall-clock execution
   in total; aggregate solver time, concurrency, memory limits, timeouts and tool versions are recorded separately; a budget is not silently
   increased and a timed-out check is not restarted repeatedly to get round it. A timeout is an unresolved proof obligation: not evidence of
   correctness and not a functional defect.
2. Inductive and bounded results are listed in separate columns everywhere.
3. A bounded result is accompanied by the first cycle at which the checked event can occur. If that cycle is beyond the bound, the result says
   nothing about the event. (The depth-13 round trip with single-port banks and read latency 2 is the standing example: the checked delivery first
   occurs at cycle 14.)
4. Every abstraction and every reduced configuration is listed with the argument why it is sound for its property, or with the statement that the
   result holds for that configuration only.
5. Every new property has at least one seeded bug it detects.
6. **No global deadlock-freedom claim is made.** Bounded-progress results are local and carry their assumptions.
7. *(owner, docs/54 section 3.2)* Assume-guarantee: every assumption has an exact discharging guarantee, with parameter and interface, temporal,
   reset-domain, identity and lifetime compatibility argued in writing, environmental assumptions listed apart, and a sound proof order or temporal
   induction argument. A register in a dependency cycle is not by itself a sound circular proof. The pairing script is traceability only. The
   assumptions are asserted at the boundaries of the composed harness. A bounded guarantee makes the composed result bounded; a composition of
   bounded checks is not called inductive.
8. *(owner, docs/54 section 3.3)* A proof from a symbolic start state: the start constraints are proved invariants (base and step), so that every
   reachable state satisfies them; the property proved is not among the constraints; the watched committed value is tied to the actual memory
   history; the checked event is covered. Delivery safety, reachability and conditional progress are reported apart, with the service and
   backpressure assumptions of any progress statement.

## 2. Stage a: formal carry-over (AC-23, AC-25 of the original plan)

### 2.1 The composed DMA-OUT path by assume-guarantee

The path: the read-out engine (`rtl/dma/l0_dma_out.v`), its transaction guard (`rtl/dma/l0_dma_out_guard.v`), the link controller
(`rtl/dma/dma_link.v`), the L1 port guard (`rtl/l1/l1_guard.v`), the L1 write channel (`rtl/l1/l1_wr.v`) with the interconnect and the banks
(`rtl/l1/l1_xbar.v`, `rtl/l1/l1_bank.v`), and back: the write acknowledgment, the outcome in the guard, the destination completion and the source
release.

The boundaries and the pairing that must be shown (the table is kept as a file and checked by a script: every assumption names the proof that
discharges it, and the order of the argument has no cycle that is not broken by a register):

| boundary | assumed by the upstream side | guaranteed by the downstream side | assumed by the downstream side | guaranteed by the upstream side |
|---|---|---|---|---|
| B1 engine -> read-out guard | a request is accepted or refused in the cycle it is offered; an outcome carries the identifier of an outstanding request | guard invariant (existing: `dma_out_guard_invariant`, inductive) | requests are stable until accepted; words follow their request in order | engine property (new, FA1) |
| B2 read-out guard -> link -> L1 port guard | the L1 port accepts or refuses under contract version 2; no acknowledgment without an accepted request | L1 guard invariant (existing: `guard_invariant`, inductive); link safety (existing: `link_safety_*`) | identifiers of outstanding writes are unique; no request during a flush | read-out guard invariant (existing) and FA2 |
| B3 L1 port guard -> write channel | every accepted word is written once, to its address, under its mask; the acknowledgment follows the last commit | write channel contract (existing: `wr_contract`, bounded; FA3 raises the part needed here to an inductive statement) | the request is legal: inside the window, count and mask consistent | L1 guard (existing) |
| B4 write channel -> interconnect -> bank | a granted lane's word is committed to the decoded bank address in the grant's cycle; one access per bank port | interconnect grants and data (existing: `xbar_grants_*` inductive, `xbar_data_*` bounded) and the injectivity lemma FA10 | a lane offers a word only once | write channel invariant (existing: `wr_invariant`, inductive) |
| B5 acknowledgment -> completion -> source release | - | - | an acknowledgment arrives only after every word of the request has committed | B3; then FA4 (completion) and the existing `dma_out_source_release_*` |

| row | check | property | method | target result | seeded bug that must be found |
|---|---|---|---|---|---|
| FA1 | engine issues well-formed requests | requests stable until accepted; words of a request in order; no word without a request | the engine alone, guard side abstracted to the guarantee of B1 | INDUCTIVE, else BOUNDED with the first cycle of the event | word issued before its request |
| FA2 | read-out guard forwards and matches | an outcome is forwarded only for an outstanding identifier; identifiers outstanding at the L1 are unique | existing invariant extended; link abstracted to its safety property | INDUCTIVE | identifier reused while outstanding |
| FA3 | write channel: acknowledgment after the last commit | for a symbolic watched request: the acknowledgment is not given before its word count has been committed | counting invariant (existing `wr_invariant`) plus one watched request | INDUCTIVE | acknowledgment before the commit (category 12 of PE-1.4) |
| FA4 | destination completion | completion of a descriptor is signalled only after the acknowledgments of all its requests | engine and guard, the L1 abstracted to B2 and B3 | INDUCTIVE, else BOUNDED | completion with one request outstanding |
| FA5 | composed data integrity | a symbolic watched word read from the L0 is the word committed at its destination address, under its mask | the composition of FA1 to FA4 and B4 by the pairing table; in addition ONE harness around engine, guards and L1 with the payload reduced to the watched word, in a small configuration | pairing table complete; the harness BOUNDED with the first cycle of the commit inside the bound | destination address corrupted; mask corrupted |
| FA6 | compatibility of the boundaries | every assumption used in FA1 to FA5 is a proved guarantee of the other side; no circular argument | a script over the pairing table and the property files; each assumption also asserted in the harness of FA5 (an assumption violated there is a failure) | check passes | an assumption without a discharging proof must be reported by the script |

### 2.2 The round trip with single-port banks and read latency 2

| row | check | property | method | target result |
|---|---|---|---|---|
| FA7 | response pipeline invariant at latency 2 | a reserved tag in the pipeline refers to the bank word read for it; a read granted at cycle t delivers at t + 2 to the place its tag names | an invariant over the pipeline registers of `l1_xbar.v` and `l1_rd.v` with single-port banks | INDUCTIVE |
| FA8 | checked delivery from a symbolic start | from any state satisfying the inductive invariants of the read channel, the write channel, the interconnect and FA7, a watched word that was committed is delivered unchanged to its request | symbolic start state constrained by the invariants; a few cycles of BMC | BOUNDED from a symbolic state, which together with the inductive invariants covers every reachable start; the delivery must be COVERED inside the bound |
| FA9 | the existing deep check, as a cross-check only | `top2_roundtrip_1rw_latency_2_deep` to depth 16 from reset | unchanged harness, a smaller justified configuration (fewer banks and lanes, narrower words), budget fixed | BOUNDED (16) or NOT ESTABLISHED; never the primary evidence |

If FA7 or FA8 cannot be established, the obligation is CHARACTERISED: which invariants hold, which step fails, the counterexample to induction if
there is one, and the residual risk. The depth-13 result stays what it is.

### 2.3 Address-map injectivity

| row | check | property | method | target result |
|---|---|---|---|---|
| FA10 | injectivity of the interleaved map | two different linear addresses inside the capacity never decode to the same bank and bank address; every bank address produced is inside the bank | a combinational lemma over two symbolic addresses on the decode function as it is instantiated in the RTL, for every bank count of the schema (1, 2, 4, 8, 16) and the bank-word sizes used | PROVED (combinational, exhaustive over the symbolic addresses) per parameter value; the list of values is part of the result |

The lemma is then usable in B4. It says nothing about blocked or XOR maps, which do not exist (scope amendment SA-3).

### 2.4 The three reachability targets

*(owner, docs/54 section 3.5)* Each cover is placed in a harness whose safety checks it shows to be non-vacuous, and the seeded bugs of the new
obligations are run.

| row | target | where the cover goes | target result |
|---|---|---|---|
| FA11 | DMA-IN and DMA-OUT active in the same cycle (a DMA-IN word committed to the L0 while a read-out word is in flight) | a model holding both engines with the L1 abstracted to its port contract | COVERED |
| FA12 | an aging-based arbitration decision (policy R3: a grant given because the age bound was reached, against the level order) | the harness of `arb_wait_4_R3_bound_4` and `arb_wait_4_R3_bound_16` | COVERED |
| FA13 | the L1 read reservation window exhausted (a request held back because no place can be reserved) and its subsequent release | the harnesses of `rd_invariant` and `rd_stream` | COVERED |

## 3. Stage b: the scheduling model

| row | what | method | pass condition |
|---|---|---|---|
| VB1 | the model reproduces the RTL on the calibration set | cycles of the model against the closure's Group E runs | error reported per stage (mean, largest); no threshold on calibration |
| VB2 | the model on the held-out sets | development-validation set during development; the final blind set once, after parameters and candidate policies are frozen | *(owner, docs/54)* mandatory: mean absolute relative error at most 5 % (target 3 %, not mandatory); mean, median, P95, maximum and signed error; every workload above 10 % explained; regions above 15 % named unsuitable for model-only ranking; errors by workload family, configuration, scale and traffic pattern |
| VB3 | attribution is complete | wait cycles by class against total wait cycles | *(owner, docs/54)* unattributed wait at most 1 % of the total matrix wait cycles of each target workload; primary classes mutually exclusive (their sum equals the attributed wait: no double counting); secondary causes in separate columns; workloads with zero wait cycles reported as such and excluded from the ratio |
| VB4 | the model's bounds enclose the RTL | analytical lower and upper bounds against every RTL run used | every run inside its bounds |
| VB5 | no selection by model alone | the shortlist of stage b confirmed in RTL in stage f (XF2); rankings and relative differences of the model against RTL | the RTL ranking reported beside the model's, with disagreements; a predicted advantage comparable to the model's uncertainty selects nothing |
| VB6 *(owner, docs/54 6.2)* | the scheduler model decides by itself | review and a test: the model run without any RTL trace as input to its decisions; `model/cycle/l1cyc.py`, `trace.py` and their results unchanged by hash | decisions come from dependency graphs, resources, residency, occupancy, credits, external service and policies; the abstracted matrix and L0 behaviours listed |
| VB7 *(owner, docs/54 6.3)* | one configuration and workload interface | a test that the analytical, cycle and RTL models read the same definitions for the same experiment; a search for duplicated hardware constants | consistent; the comparison report (XB8) per experiment configuration |
| VB8 *(owner, docs/54 6.4)* | held-out discipline | commit order: manifests of the development-validation and final blind sets before policy comparisons; freeze commit before the blind evaluation | order shown from the history; a blind set that guided a change is recorded as no longer blind |

**Results of stage b (evidence; docs/57, docs/58).** VB1: the calibration set reported per stage. VB2: the blind set evaluated once after the freeze; the
mandatory threshold is met (docs/58 section 4). VB3: no unattributed wait in any target run. VB4: every RTL run inside its bounds (docs/57 section 4).
VB5: rankings compared with the RTL on the same plans (docs/58 section 6); the confirmation in the integrated RTL of stage f (XF2) is open. VB6, VB7:
unit tests (`tests/unit/test_pe1_5bc.py`). VB8: the commit order is in docs/58 section 1.

## 4. Stage c: the capacity-aware planner

| row | what | method | pass condition |
|---|---|---|---|
| VC1 | imported planner untouched | hashes of the imported files; historical results reproduced | identical |
| VC2 | plan legality | an independent checker, not sharing code with the planner: capacity never exceeded in L0 or L1, no use of a block that is not resident, every result drained, every re-fetch preceded by an eviction or a first fetch | every plan of every run legal |
| VC3 | planner unit tests | eviction, re-fetch, repeated operand use, placement at the capacity limit, a working set that cannot fit (must be refused with a reason) | all pass |
| VC4 | execution | plans of XC4 on the RTL, content checks of L0 and L1 | all pass |
| VC5 | the four quantities | live working set, address footprint, cumulative transferred bytes, actual residency computed by the checker, not by the planner | reported apart for every run |

**Results of stage c (evidence; docs/59).** VC1: the imported files identical by hash, the new planner's static policy identical to the closure's plans.
VC2: every plan checked; no plan breaks a safety rule; the plans of the three reuse-unaware policies break rule C6 (a re-fetch without a cause) on
revisit workloads by construction, which is reported and not waived (docs/59 section 1). VC3: unit tests. VC4: 72 of 72 RTL runs pass. VC5: the four
quantities for every run.

## 5. Stage d: memory-region ownership

**Retained by the owner at review stop 2 (docs/63 section 10): FD1 to FD11 and VD1 to VD3** (FD8 to FD11 as docs/61 section 4 defines them: configuration
validity with mechanism M1 in stage d; conservation of the outstanding counts; DENIED ends one descriptor only; the mechanism off reproduces the tag).

**Added by the owner (docs/63 section 10); each a formal obligation and a directed test in both harnesses, each with a seeded bug; defined in docs/61
section 4 against the amended contract (docs/60 revision 2):**

| row | obligation | target result |
|---|---|---|
| FD12 | manager reset with another port's accepted write outstanding: RETIRING until it is acknowledged | INDUCTIVE, COVERED |
| FD13 | reacquisition of an overlapping range during retirement: refused | INDUCTIVE, COVERED |
| FD14 | no old-generation commit or read in a range after its reuse, with arbitrary tokens | INDUCTIVE |
| FD15 | descriptor authorization: no side effect before the request is accepted; no refusal after it | INDUCTIVE on the L1 side; composed BOUNDED until the engine guarantees of C1 are inductive |
| FD16 | no DENIED after a partial commit | INDUCTIVE on the L1 side; composed BOUNDED |
| FD17 | disabled-window boundary conditions | INDUCTIVE, COVERED |
| FD18 | seal-on-completion with another writer descriptor outstanding: not sealed | INDUCTIVE, COVERED |
| FD19 | concurrent control and data acceptance | INDUCTIVE, COVERED |
| FD20 | retirement and flush accounting | INDUCTIVE |
| FD21 | an invalid configuration preserves unrelated active transactions | INDUCTIVE |

Budget: 3,600 s per solver check; the stage total is PROPOSED in docs/61 section 4 (24 h) and needs the owner's approval before RTL execution. No
inductive composition is claimed from bounded component evidence.


Contract first (numbered clauses, approved by the owner before RTL). Then:

| row | check | property | method | target result | seeded bug class |
|---|---|---|---|---|---|
| FD1 | exclusive write ownership | a region has at most one writer at any time | invariant of the ownership table | INDUCTIVE | double ownership |
| FD2 | permission at acceptance | an access to a region without the matching permission is refused at acceptance, with no memory side effect | guard property with a symbolic request | INDUCTIVE | permission escalation |
| FD3 | dependent consumer | a read through a dependency token is accepted only after the completion of the descriptor that writes the region | token invariant plus a watched descriptor | INDUCTIVE for the token state; BOUNDED end to end | release before completion; completion for the wrong descriptor |
| FD4 | release | after release no access under the old ownership is accepted; a release with transactions outstanding is refused or deferred as the contract says | invariant | INDUCTIVE | use after release |
| FD5 | reuse without aliasing | a token or region identifier taken again cannot match a transaction of its earlier use | invariant with the epoch | INDUCTIVE | token reuse alias |
| FD6 | reset recovery | after a reset of the PE, of the L1 or of one port the ownership state is the one the contract names; committed words stay; no stale token is honoured | BMC with a reset in any cycle | BOUNDED, with covers for a reset with regions held | stale token after reset |
| FD7 | visibility is not permission | the contract and the checker state both notions; a test shows a committed but incomplete destination is physically readable by an owner with permission and refused to a dependent consumer | directed tests in both harnesses | pass | - |
| VD1 | unit bench | XD1 against the reference checker | simulation | all pass | all classes, in simulation as well |
| VD2 | protocol scenarios in two harnesses | XD2; logs of the two harnesses identical | simulation | all pass, logs identical | - |
| VD3 | mechanism off | XD3 | simulation | records of `pe1_4-closure` reproduced | - |

## 6. Stage e: priority and credits

| row | check | property | method | target result | seeded bug |
|---|---|---|---|---|---|
| FE1 | arbitration safety of every policy evaluated | at most one grant per bank port; no grant without a request | as `arb_safety_*`, `arb4_safety_4` | INDUCTIVE | two grants |
| FE2 | waiting bound | for a policy claimed bounded: a requesting channel is granted within the stated number of cycles under the stated service assumption | as `arb_wait_*`, `arb4_urgent_wait_*`, with the urgent bit driven dynamically | INDUCTIVE, with a cover of the bound being met | broken aging; urgent bit stuck |
| FE3 | policies without a bound | the counterexample is produced and reported | as `arb_nobound_*`, `arb4_no_bound_for_a_channel_that_is_not_urgent` | EXPECTED COUNTEREXAMPLE | - |
| FE4 | shared credits | credits in use plus credits free equals the pool; no credit counted twice; none lost over a flush or a reset of one side | invariant | INDUCTIVE | credit returned twice; credit lost at flush |
| FE5 | wrong hints are safe | with arbitrary urgent bits every safety property and the bound for non-starved channels (where one is claimed) still hold | the urgent inputs left free | INDUCTIVE or EXPECTED COUNTEREXAMPLE, as the policy's claim says | - |
| FE6 | system-side agent protocol | the agent's request / response protocol against its own clauses: no response without a request, flow control never exceeded | monitor in simulation; the L1 side is covered by the port contract's existing checks | simulation pass; the agent itself is a stand-in and is not formally verified | request without credit |
| VE1 | fairness measured | XE4: longest wait and share of grants per port and channel | simulation | reported; compared with the proved bounds |
| VE2 | resource-dependency graph | XE6 | review plus adversarial simulation of every cycle of the graph | every cycle listed with the rule that breaks it or reported as unbroken; no global claim |

## 7. Stage f: integration and read latency 4

| row | check | property | method | target result |
|---|---|---|---|---|
| FF1 | read channel at latency 4 | the invariant of `rd_invariant` with the reservation window sized for latency 4 | as the existing check | INDUCTIVE |
| FF2 | interconnect at latency 4 | grants and data as `xbar_grants_*`, `xbar_data_*` | as the existing checks | INDUCTIVE (grants), BOUNDED (data) with the first delivery inside the bound |
| FF3 | read stream at latency 4 with resets | as `rd_stream_latency_2_resets` | as the existing check | BOUNDED with the first delivery inside the bound |
| FF4 | round trip at latency 4 | as FA7 and FA8, generalised over the latency | invariant plus symbolic start | INDUCTIVE (pipeline), BOUNDED from a symbolic start (delivery) |
| FF5 *(owner, docs/56 C1)* | DMA-OUT stream order and completion order | the engine offers the words of its descriptors in order and completes descriptors in order of acceptance, for every reachable state | an inductive invariant of `rtl/dma/l0_dma_out.v` with its guard (staged over outstanding descriptors and descriptor length) | INDUCTIVE |
| FF6 *(owner, docs/56 C2)* | assumption A3 discharged | the guarantee the composed path uses in place of A3 is the inductive result of FF5, with interface, temporal, reset-domain, identity and lifetime compatibility argued | pairing table and the boundary assertion in the composed harness | INDUCTIVE on both sides; the table has no bounded guarantee left |
| FF7 *(owner, docs/56 C3)* | composed DMA-OUT safety | the claims X1 to X3 and D1 to D5 of stage a from compatible inductive guarantees | assume-guarantee with a sound proof order; watched address; payload abstracted | INDUCTIVE, or BOUNDED with the reason and the bound |
| FF8 *(owner, docs/56 C4)* | finding F-1 | a window that violates `0 <= lo < hi <= capacity` never becomes active; no descriptor is accepted under an invalid window; a failed update leaves the previous configuration; E1 becomes a proved guarantee of the configuration mechanism | invariant of the configuration register and its check; the stage-a path checks again without E1 | INDUCTIVE; seeded bugs: activation before the check, clipping instead of error |
| FF9 *(owner, docs/56 C6)* | parameter sensitivity of the round-trip invariants | the invariants of FA7 and FA8 at staged larger parameters: banks, bank depth, lanes, outstanding requests, request length, word width | the same harnesses, one parameter raised at a time; each point a result of its own | INDUCTIVE per point, or the first point that is not, named |
| FF10 *(owner, docs/56 C7)* | partial words and byte masks | a watched BYTE: a partial final word commits exactly its valid bytes and leaves the others; the round trip returns them | watched byte with a symbolic mask in the composed write path and the round trip | INDUCTIVE or BOUNDED, named |
| FF11 *(owner, docs/56)* | coverage statement | a table of every configuration: proved (inductive), bounded, covered by simulation only | from the results | complete; no configuration listed above its evidence |
| VF1 | unit grid at latency 4; latency 1 and 2 unchanged | XF3 | simulation | all pass; latency 1 and 2 cycle-identical to their records |
| VF2 | registered boundaries | XF4: function unchanged, cycles and credits added are measured | simulation, plus the affected invariants again | all pass; overhead reported |
| VF3 | integrated runs | XF1, XF2 with content checks of L0 and L1 | simulation | all pass |
| VF4 | seeded bugs | every category of PE-1.4 (18) again on the final files, plus the classes of stages d and e | simulation and formal | every category detected in both |
| VF5 | final pass | XF6: every historical and every PE-1.5 record produced again on the final files, sources identical in every step | as `tools/pe1_4c_final.py` | all as planned; a step that is not is named |
| VF6 | synthesis and path attribution | XF5 | generic synthesis; a path walk that scales | longest paths by module and port group with start and end flip-flops and fan-out; level counts only, no timing claim |

## 8. What is not verified in PE-1.5

- Global deadlock freedom of the subsystem.
- Anything about a NoC, a command processor or a vector unit; their stand-ins are labelled and only their interfaces to the subsystem are checked.
- Timing, area, power or SRAM macro behaviour in a technology.
- Blocked or XOR address maps, 128-byte bank words, read latency 8 (scope amendments SA-1 to SA-3 of PE-1.4).
- The matrix engine beyond the regressions that show it unchanged.

## 9. Carry-over table (maintained through the phase)

| item of PE-1.4 | rows here | state now |
|---|---|---|
| AC-23 (a) composed DMA-OUT path | FA1 to FA6; carried: FF5 to FF8 (the F-1 part, C4, runs first with mechanism M1 in stage d: FD8) | stage a executed: docs/55 sections 1.1, 2, 3 and 10 (the PE-1.4 status is not changed by that report). Owner, docs/56: AC-46 and AC-47 PARTIALLY SATISFIED; the inductive order proof, the discharge of A3, the inductive composition and finding F-1 are carried into stage f |
| AC-23 (b) round trip, single-port banks, latency 2 | FA7 to FA9; carried: FF4, FF9, FF10 | stage a executed: docs/55 sections 1.1 and 5. The bounded check from reset: depth 13 bounded, depth 16 NOT ESTABLISHED (unchanged, not rerun; no rerun required). Owner, docs/56: AC-48 FULLY SATISFIED within the checked configuration and proof scope only; latency 4, parameter sensitivity and byte masks are carried into stage f |
| AC-23 (c) injectivity lemma | FA10 | stage a executed: docs/55 sections 1.1 and 2 |
| AC-25 three reachability targets | FA11 to FA13 | stage a executed: docs/55 sections 1.1 and 7 |
| AC-27 read latency 4 | FF1 to FF4, VF1 | open; the plan for the invariants at latency 4 is docs/61 section 5 (C5) |
| AC-27 32-byte bank word | none | deferred beyond PE-1.5 by scope amendment SA-5 (docs/54 section 4); NOT implemented; AC-27 is not satisfied by the amendment |
| AC-34 path attribution | VF6 | open (structural part); timing blocked |
| AC-38 CI | none (not a verification row; docs/49 section 9) | open: NO CI RESULT |

## 11. Stage d: where the results are (review stop 3)

The rows FD1 to FD21 and VD1 to VD3 of this matrix are a plan. Their results, by class and never merged (INDUCTIVE, BOUNDED, COVERED, EXPECTED COUNTEREXAMPLE,
TIMEOUT, NOT ESTABLISHED), every check with its configuration and its seconds, the two expected counterexamples of FD5 and every seeded bug: docs/67 sections 2 to 6.
The mapping of rows to check groups and the limits of each kind of evidence: docs/68 section 1. No inductive composition is claimed: the modules are inductive each
alone, every composition is bounded.

## 12. Refinement PE-1.5d.1 and stage e: where the results are (review stop 4)

Rows FR1 to FR13 (docs/70): docs/71 section 4, records in `results/pe1_5d1/`. Rows FE1, FE4, FE5, FE6 and the bounded progress check (docs/72): docs/74 section 6,
records in `results/pe1_5e/formal/`; FE2 and FE3 (the bank arbiters' bounds) are the proofs of PE-1.4 on files unchanged since the tag `pe1_4-closure`, cited and
not run again (docs/74 section 3). VE1 (fairness): docs/74 sections 2 and 3; VE2 (dependencies): docs/73 section 2. The classes are never merged; every
composition is bounded; the three checks that timed out in stage d remain NOT ESTABLISHED and were not run.

## 13. Stage f: where the results are (review stop 5)

Boundary checks FB1 to FB4 and its seeded bugs, the agent's lemmas G1 to G7 and the stall covers, the decomposition attempt, and the regression of every group
of sections 11 and 12 on the candidate RTL: docs/78 section 6, records in `results/pe1_5f/formal/`, by budget line, each with the hashes of the files it read
(`revisions.json`). Classes are never merged. The three two-port checks of stage d and the two progress checks of stage e that timed out were not run and
remain NOT ESTABLISHED.

## 14. Stage f.2: where the results are (review stop 6)

The proof-obligation matrix of the candidate, requirement by requirement with the RTL files and hashes of every lemma: docs/82. The ledger by budget line,
every group's classes and the checks not as planned: docs/83 section 6, records in `results/pe1_5f2/formal/`. The five timed-out checks of stages d and e
were not run; what a compositional proof now establishes of their content, and what it does not, is docs/82 (OB-2, OB-3, OB-8).

## 15. Stage f.3: where the results are (review stop 7)

Results and ledger by budget line: docs/87 (records in `results/pe1_5f3/formal/`). The proof-obligation matrix, rewritten for OB-2, OB-3, OB-7, OB-8 and
OB-10 on the stage's records: docs/82. Every assumption of every formal block and harness the candidate's obligations read, with provenance, justification
and discharge: docs/88 (`spec/pe1_5/candidate_assumptions.yaml`; stage a's historical matrix is unchanged). The vacuity audit of every recorded check of
stages d to f.3: docs/87 section 3. The five timed-out checks of stages d and e were not run; `rdown_2_ports` of this stage is a sixth timeout record.

## 16. After the final review (docs/90)

OB-3 is recorded as COMPOSITIONAL PROOF PROPOSED — MANUAL REVIEW PENDING; its presentation for review, with every lemma's quantification and record, is
docs/91. OB-8 stays NOT ESTABLISHED; the missing cross-component invariant is docs/92 (a mandatory PE-2 integration entry gate). No formal run was made
after stage f.3. Six timeout records are preserved (docs/95 section 2). Improvements of the verification infrastructure for PE-2: docs/94.

