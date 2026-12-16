# 75. PE-1.5 stage e and refinement PE-1.5d.1: acceptance matrix, unresolved-risk register, updated stage-f experiment and formal plan (review stop 4)

Hand-written. Evidence: docs/71 (refinement), docs/73 (agent specification, dependency graph), docs/74 (stage-e results), both generated reports reproducible
from `results/pe1_5d1/` and `results/pe1_5e/`. Owner decisions this responds to: docs/69. **Nothing is frozen. No PASS of PE-1.5 is declared. PE-1.4 remains
CONDITIONAL PASS. Stage f and PE-2 are not started.** The statuses below are PROPOSALS for the owner; the criteria of docs/53 are unchanged.

## 1. Acceptance matrix

### 1.1 The refinement PE-1.5d.1 and the writer-index correction (docs/69 sections 3 and 4)

| item of docs/69 | evidence | what it supports | what it does not |
|---|---|---|---|
| 3.1 writer index: `0 <= writer_index < NP`, refused with an existing code, no side effect, tests at non-power-of-two port counts, a seeded bug | AQ-1 of docs/60 revision 4 (code OWNER); contract test; unit bench at 3 ports; the table INDUCTIVE at 1, 2 and 3 ports with the assertion restored; `bug_own_writer_index_not_checked` refuted | done as decided | - |
| 3.2 RS-3 retained; software's recovery duties recorded | docs/60 section 18; docs/73 section 1.3 (the sequence "changing the window") | recorded | - |
| 3.3 CT-3's safety kept; registered control investigated with every item of the list defined BEFORE the RTL | docs/60 section 18 clauses RC-1 to RC-7, committed (`bc7d34c`) before the implementation (`c2d5000`); the combinational implementation is the default and the reference | acceptance, linearization point, pending state, writes while a SEAL is pending, response validity (no backpressure: RC-5), concurrent RELEASE / reset / flush / completion, conservation: each defined and checked (docs/71 section 4) | a control interface WITH response backpressure was not built |
| 4 registered permission check without a TOCTOU window | R1 of the table INDUCTIVE in every registered mode; the revalidation alternative built, the reservation alternative argued and not built (it would be a lease) | no window between check and admission, by proof on the table and bounded in the compositions | the proof rests on wiring assumptions E-d and E-e, exercised but not proved in composition |
| 4 comparison with the combinational reference, every metric of the list | docs/71 sections 2 and 3 (two structural proxies, 44 RTL runs, request-level scenario) | reported, including the unfavourable first variant and the proxy's noise | timing: none claimed |
| 4 verification obligations (ten situations) | docs/71 section 4: FR1 to FR13 | 95 formal checks as planned, 0 timeouts; 320 of 320 unit runs; 120 protocol runs identical in both benches; 17 of 17 seeded bugs in simulation | compositions bounded |
| 4 budgets recorded before execution; 12 h | docs/70 (`bc7d34c`); 3.40 h used | kept | four development solver runs of the writer-index correction (about 40 s) are in no ledger (docs/71 section 1) |
| 4 selection of a provisional configuration | `L1OWNRC = 1`, `L1OWNPR = 0`, by the rule written in docs/70 before measuring | provisional, not frozen | - |

### 1.2 Stage e (criteria of docs/53)

| criterion | text (short) | evidence | proposed status | what the evidence does not support |
|---|---|---|---|---|
| AC-67 | dependency-aware urgency evaluated against static levels, including wrong hints; wrong hints break no safety property | docs/74 section 3: 40 RTL runs, 5 policies, steady and gated; 16 runs with inverted and random hints pass every check; FE5 (section 6) | **SATISFIED as an evaluation, with a NEGATIVE result**: no benefit, not adopted | one hint (retirement-aware); single-port banks; FE5 is bounded to 12 cycles in a reduced configuration |
| AC-68 | a waiting bound per arbitration policy under stated assumptions, or the starvation counterexample | docs/74 section 3: control arbiter INDUCTIVE (new); round robin and R4 proved in PE-1.4 on unchanged files, with R4's starvation counterexample for a non-urgent channel | **SATISFIED** | the PE-1.4 proofs were cited, not run again; no bound for a credit (needs the external service's bound) |
| AC-69 | shared credits evaluated against fixed limits; conservation proved inductively | docs/74 section 2: 27 RTL runs (18 listed + 9 additional, recorded before execution); `agent_*` INDUCTIVE in 3 modes with every input free; 3 seeded bugs refuted | **SATISFIED** | no mode adopted; the reserve was separable from the others only in the additional list |
| AC-70 | fairness of external traffic measured under a hinted PE port and under a saturating external port, compared with the proved bounds | docs/74 sections 2 and 3: per request, per port, per operation; static levels (the PE first) against the system port; credit modes under IN-heavy and OUT-heavy traffic | **PARTIALLY SATISFIED** | no run with a SATURATING system port against a hinted PE (the workloads' system traffic is the plan's, never saturating); the comparison with the bounds is by argument, not a measured worst case |
| AC-71 | the agent: parameterized, explicit request / response protocol with flow control, does not know the plan, labelled a stand-in; no NoC, routing fabric or command processor | `rtl/sys/sys_agent.v`; docs/73 section 1; unit bench 120 of 120; `agent_*` INDUCTIVE; 48 workload runs through it | **SATISFIED** | denial and retry through the agent at workload level (unit bench only); pass-through data paths (docs/74 section 5) |
| AC-72 | cross-module resource dependencies documented with the rule that breaks each cycle or the statement that it is unbroken; no global claim | docs/73 section 2, written before the policy experiments; conservation by induction | **SATISFIED** (the criterion asks for the documentation and forbids a global claim) | three cycles are stated as unbroken (DP-5; software that stops taking responses; a cyclic plan); the graph is an analysis, not a proof; **the agent's bounded progress check TIMED OUT (2 checks, NOT ESTABLISHED)**, only a 16-cycle bound holds |
| AC-62, AC-63 | (stage d) | unchanged: PARTIALLY SATISFIED (owner, docs/69). Stage e adds no inductive composition | unchanged | - |
| AC-64 | (stage d) | SATISFIED within the approved reset-recovery and token-lifetime contract (owner, docs/69) | unchanged | - |
| AC-57 | planner | untouched | **PARTIALLY SATISFIED** (unchanged) | - |
| AC-38, AC-81 | CI | none | **NO CI RESULT** (billing); no Docker-container validation was performed | - |
| AC-73 to AC-82 | stage f and the final report | not started, not authorized | - | - |

Deliverables of docs/69 section 10 and where they are: (1) stage-d owner decision record: docs/69; (2) updated contract and machine-readable specification:
docs/60 revision 4, `spec/pe1_5/ownership_contract_v1_proposed.yaml`; (3) (4) refinement implementation, verification and comparison: docs/71; (5) agent
architecture and protocol: docs/73 section 1; (6) resource-dependency graph: docs/73 section 2; (7) credit conservation and fairness: docs/74 section 2;
(8) arbitration and urgency: docs/74 section 3; (9) cycle model and calibration: docs/74 section 4, `model/cycle/sched_e.py`; (10) structural cost and
performance: docs/71 section 2, docs/74 sections 1 and 5; (11) acceptance matrix: this section; (12) risk register: section 2; (13) stage-f experiment and
formal plan: section 3; (14) reproduction commands and manifests: docs/71 section 6, docs/74 section 8, `spec/pe1_5/experiment_manifest.yaml`,
`results/pe1_5e/run_manifest.json`.

## 2. Unresolved-risk register (updates docs/68 section 2)

| # | risk | state after the refinement and stage e | who or what resolves it |
|---|---|---|---|
| R1 | depth of the acceptance path with the permission check | **open, better located.** The registered permission check alone does not shorten the port's longest path group: the port guard's own range arithmetic (37 levels with the mechanisms off) is the floor. 73 levels combinational, 63 with registered control | stage f, XF4: register the guard's checks TOGETHER with the table's; a real timing flow |
| R2 | the path from a write request into a SEAL's answer | **removed in the provisional configuration** (registered control: no such path); still there in the default (combinational reference) | the owner's choice of the default |
| R3 | arena-granularity scheduling loss on a gated interface | unchanged (+7 % to +78 % against the steady interface through the agent, as in stage d); sealed-up-to and finer mechanisms are not authorized | owner; plans with residency slack |
| R4 | every composition bounded; three two-port checks TIMED OUT in stage d | unchanged: NOT ESTABLISHED, not run again. The refinement and stage e add bounded compositions only | stage f, section 3.2 |
| R4a (new) | the agent's bounded progress under cooperation: two checks TIMED OUT at bound 30 | NOT ESTABLISHED, not run again; a bound-16 check holds with covers missing; the unit bench's end condition is the evidence | stage f: an inductive progress argument (a ranking over the stages of the oldest operation) in the place of a deep bounded check |
| R5 | assumption E-b (RQF = RQ + 2) not inductive | unchanged | stage f |
| R6 | token aliasing beyond TK-3 and across an L1 reset left to the holder | by contract (owner, docs/69) | - |
| R7 | writer index | **closed** (AQ-1 revision 4) | - |
| R8 | a manager cannot change its window without losing its regions | by contract (RS-3 retained); the software sequence is recorded | - |
| R9 | one manager; the control channel never contended in a workload | **partly closed**: the control arbiter's bound is inductive; in workloads the wait is still 0 cycles (one manager) | a second manager, if the system has one |
| R10 | one capacity, few workloads, 64 x 64 | unchanged | stage f |
| R11 | 66 flip-flops per entry | unchanged; registered control adds 59 in all | - |
| R12 | DP-5: a reader that never consumes | **stated as an unbroken cycle** of the dependency graph; through the agent it also holds a credit | a timeout policy at the agent or in software; none built |
| R13 | no CI evidence | NO CI RESULT | billing |
| R14 | F-1 closed with `L1CFGV = 1` only | unchanged | the owner's choice of the default |
| R15 (new) | registered control changes who wins the race between a SEAL and a write of the same cycle (RC-4): the write is held and refused, where the reference refuses the SEAL | by contract revision 4; both safe | software must not rely on either order |
| R16 (new) | registered control answers have no backpressure; a valid -> ready dependency exists at the port in the registered modes | by contract (RC-5); the PE and the agent comply | any new client of the port |
| R17 (new) | the agent holds an L1 outstanding slot from authorization while it waits for a credit and for the external service: the price of "no external effect before authorization" | measured: harmless at the latencies tried up to 64 cycles; at 256 cycles the in-flight limit, not the L1 slot, binds first | the real external service's latency; larger in-flight limits |
| R18 (new) | the agent passes data combinationally between the external link and the L1's word interface | MEASURED (8 to 15 levels) | a register or FIFO in a real external interface |
| R19 (new) | urgency by retirement has no effect; static priority for the PE can cost 12 % | MEASURED negative results | none needed; no priority mechanism is adopted |
| R20 (new) | the scheduling model is outside its validated domain at long external latencies (256 cycles: 55 % to 75 % error) and has no validated row for single-port banks under contention | open | a model of the agent's queueing ahead of need, if such latencies matter; not refitted here |
| R21 (new) | the generic area-oriented structural proxy is too noisy for differences below about 20 levels | found in the refinement; a depth-oriented proxy added | a technology flow (blocked: no library) |
| R22 (new) | denial and retry through the agent not exercised at workload level | open | a software model that issues early; stage f if wanted |

## 3. Updated stage-f plan (NOT AUTHORIZED; a proposal that updates docs/61 section 5 and docs/68 section 3)

### 3.1 Experiments

| id | experiment | change against the earlier plan |
|---|---|---|
| XF1, XF2 | the shortlisted mechanisms together at reduced scale and at 64 x 64 | the integration configuration is now concrete and provisional: `L1CFGV = 1`, `L1OWN = 1`, `L1OWNRC = 1`, `L1OWNPR = 0`, Option B, the RTL agent with SHARED WITH A RESERVE credits as the candidate and round robin at the banks. No urgency mechanism (negative result) |
| XF3 | read latency 4 (AC-74) | unchanged |
| XF4 | registered descriptor validation and registered memory-interface boundaries (AC-75) | **re-scoped by the refinement's finding:** the port guard's checks and the table's check registered together (the table's alone does not pay); the agent's data pass-through registered; cost in cycles and credits |
| XF5 | cost and structural timing with module-level path attribution (AC-76) | use the depth-oriented proxy beside the area-oriented one; report both; no technology claim |
| new, optional | a workload-level software that issues early and retries on DENIED; a saturating system port against the PE (the open half of AC-70) | to close R22 and AC-70, if the owner wants them inside PE-1.5 |

### 3.2 Formal carry-over: C1 to C7 retained, with the traceability items of docs/69 section 8

| # | obligation | state now | plan for stage f |
|---|---|---|---|
| C1 | DMA-OUT stream order and completion order, inductive (FF5) | bounded; variant B's guard is inductive relative to its interface assumptions | unchanged: an invariant of the engine with its guard |
| C2 | assumption A3 discharged (FF6) | bounded | follows from C1 |
| C3 | composed DMA-OUT safety from compatible inductive guarantees (FF7) | bounded (`ownpath`, `pathcfg`) | assume-guarantee; now includes the registered control answer (RC-3) as an interface guarantee of the table |
| C4 | F-1 and E1 (FF8) | done in stage d (bounded composition, inductive parts) | keep the records; repeat on the final files |
| C5 | read latency 4 (FF1 to FF4) | not started (needs the RTL of AC-74) | unchanged |
| C6 | parameter sensitivity (FF9) | one small configuration | unchanged |
| C7 | partial words and byte masks in the composed paths (FF10) | whole words | unchanged |
| T1 (docs/69) | **AC-62 composed safety**: no access to an incomplete destination at the bank accesses | BOUNDED to 12 cycles; table part inductive | an inductive invariant linking the table's outstanding counts to the L1 channels' queues (the missing piece is the same as R5) |
| T2 | **AC-63 composition**: one writer, nothing after release, no alias, at the banks | BOUNDED to 12 | as T1 |
| T3 | **RQF = RQ + 2**: the read-end tracker never overflows | argued, bounded, flagged in simulation (`st_ovf` never set in any run) | an invariant over the read channel's request queue and reorder store, composed with the front |
| T4 | **assumption E-b** of the table | assumed in the table's induction | discharged by T3 |
| T5 | **the three unresolved two-port checks** (`own_l1_1r1w`, `own_l1_1rw_latency_2`, `own_l1_l1_reset` at bounds 16 and 18) | TIMEOUT, NOT ESTABLISHED; not run again | NOT by a longer budget. Replace by the inductive route of T1 to T3; if that fails, they stay unresolved and are reported so |
| T6 | **registered-interface invariants** | R1, R2 INDUCTIVE on the table alone under E-d, E-e; bounded in composition | E-d and E-e as proved properties of the front (small, combinational); then R1 and R2 hold in composition by construction |
| T7 | **read latency 4** | as C5 | as C5 |
| T8 | **DMA-OUT stream and completion order** | as C1 | as C1 |
| new | the agent's progress under cooperation | two TIMEOUTS at bound 30 (NOT ESTABLISHED); bound 16 holds | not by a longer budget: a ranking function over the oldest operation's stage, proved by induction |
| new | the agent: conservation inductive (done); the agent composed with the front | not attempted | a bounded composition of the agent with the front and table (authorization before external effect at the port), if the agent stays in the integration |

Budgets, for the owner to set with the authorization of stage f: 3,600 s per solver check as before; a stage total; a timeout is an unresolved obligation and
is not restarted with a longer budget.

## 4. What is asked of the owner at this stop

1. The proposed statuses of section 1 (AC-67 to AC-72; AC-70 proposed PARTIALLY SATISFIED).
2. The provisional integration configuration (`L1OWNRC = 1`, `L1OWNPR = 0`): confirm as the basis of stage f, or change it.
3. Urgency: accept the negative result and drop the hint (the RTL is behind `L1URG = 0`), or name the scenario in which it should be tried again.
4. Credits: no mode is adopted; SHARED WITH A RESERVE is the candidate. Confirm, or leave open until an external service exists.
5. The re-scoping of XF4 and the two optional experiments of section 3.1.
6. Authorization of stage f, with its formal budget. Nothing of stage f was started.
