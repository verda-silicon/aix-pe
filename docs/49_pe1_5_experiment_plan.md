# 49. PE-1.5 staged implementation plan: the integrated memory hierarchy (revision 6, approved with amendments; after the decision at review stop 2)

> Status: APPROVED by the architecture owner on 2026-12-15 subject to the amendments of docs/54, which revision 3 incorporates (revision 2 is in the
> history at `87df7ba`, the first version at `e58aee8`, revision 3 at `27e7407`). Revision 4 records the owner's decision at review stop 1
> (docs/56): stage a is ACCEPTED WITH OPEN OBLIGATIONS; **stages b and c and the ownership-contract SPECIFICATION of stage d are authorized; stage d
> RTL, stage e, stage f and PE-2 are not** (section 4a). Approval of the plan is not authorization to pass a review stop (section 4). The plan
> names no product, no die, no interconnect topology and no technology as given. PE-2 (the matrix engine) is not part of it.
>
> **Revision 5: stages b and c are executed and the ownership contract is proposed; the work is STOPPED at review stop 2 (section 4b, docs/62).**
>
> Companion documents: docs/50 (the owner's decision on PE-1.4), docs/54 (the owner's approval of this plan), docs/56 (the owner's decision at
> stop 1), docs/51 (experiment manifest), docs/52 (verification and formal-proof matrix), docs/53 (approved acceptance criteria AC-41 to AC-82),
> docs/55 (the stage-a report).

## 1. Why PE-1.5 exists

PE-1.4 and its closure built the pieces of the PE's memory hierarchy and verified each at its own boundary: the banked L0 with its clients, the DMA-IN
source controller, the read-out path, the L1 with its port contract, and a system-side port. They did not treat the hierarchy as ONE scheduled
resource. The schedule of every experiment so far is given from outside (a static list of transfers and read-outs with dependencies that a generator
or a harness computed), the system side is a behavioural agent that knows the plan, and nobody in hardware owns a region of memory. PE-1.5 engineers,
measures and verifies those three things.

| What the closure found | Where | What it means for PE-1.5 |
|---|---|---|
| The L1 is a staging store: every operand block passes it once on the way to the L0, every result once on the way out; reuse happens in the L0 | docs/44 section 2 | capacity questions are scheduling questions (stages b, c) |
| A capacity changes a run only if the external interface is unavailable for long stretches while its average rate is sufficient | docs/44 section 2 | the benefit of a larger L1 depends on the system side's behaviour (stages b, c, e) |
| A narrower DMA-OUT link costs little except on result-heavy tiles; a narrower DMA-IN link costs where operands are fresh and large | docs/44 section 1 | bandwidth and credits should be allocated per direction and per phase of a workload (stage e) |
| Overlap of transfers with computation hides most of a longer transfer | docs/45 section 4 | the schedule decides most of the cost, and the present schedule is not optimised (stage b) |
| With small M the array is idle most of the time whatever the memory does | docs/33, docs/35 | a P0 topic of PE-2; PE-1.5 is not judged by matrix utilisation alone |
| The bounds on waiting are formal properties of the arbiters only | docs/41, docs/44 section 5 | bounded waiting across modules is not shown; no deadlock freedom is proved or claimed (stages a, e) |
| Regions are protected by per-port windows that are static while a port is open | docs/39 | ownership does not exist in hardware (stage d) |
| AC-23, AC-25, AC-27, AC-34 partially satisfied; AC-38 not satisfied | docs/48 section 3, docs/50 section 2 | carried: stage a (AC-23, AC-25), stage f (AC-27 latency 4, AC-34), section 9 (AC-38) |

## 2. Fixed points set by the owner (docs/50)

- The reference channel organisation (`L1ORG = 0`) is the sole default throughout PE-1.5. `L1ORG = 1` is a labelled comparison candidate in stage f
  only, under matched resources and conditions; stages a to e are not expanded for it. `L1ORG = 2` and `3` remain unadopted.
- The 32-byte bank word is deferred beyond PE-1.5 (scope amendment SA-5, docs/54 section 4); AC-27 of PE-1.4 is not satisfied by that. Read latency 4
  stays mandatory in stage f.
- `pe1_4-closure` is the immutable implementation reference of stage a. If a proof reveals an RTL defect or a contract inconsistency, a minimal
  counterexample is produced and the work stops before the reference implementation is changed.
- The imported planner and every historical result are read-only. The new planner is a separate component.
- The system-side agent may speak an explicit request / response protocol with flow control. No NoC, no routing fabric.
- The matrix engine is not modified. Not implemented: PE-2, changes to persistent-K arithmetic, a complete command processor, a real vector unit.
- Nothing is frozen: L1 capacity, bank count, port organisation, SRAM latency, physical DMA bandwidth, buffer capacities, product architecture.
- No technology-specific frequency, area, power or SRAM feasibility claim without libraries and compiler data. Unavailable foundry data is not a
  prerequisite of any technology-independent experiment.
- No global deadlock-freedom claim.

## 3. Entry conditions

1. PE-1.4 accepted by the owner: done (CONDITIONAL PASS, docs/50).
2. The owner's answers to the five questions of the first version: done (docs/50 section 4).
3. The acceptance matrix of docs/53 reviewed and approved by the owner: done (2026-12-15, docs/54), with amendments. Stage a is authorized; no other stage is.
4. CI: not an entry condition (AC-38 stays open and is pursued independently, section 9).

## 4. The stages

Order: a first (it is bounded and independent of the others); b and c are software and may overlap; d needs its contract approved before RTL; e builds
on d's dependency tokens and b's model; f integrates. Each stage ends with a report and its rows of the acceptance matrix.

**Mandatory review stops (docs/54):** Stop 1 after stage a. Stop 2 after stages b and c are complete and the proposed ownership contract of stage d is
ready for approval, before any stage d RTL. Stop 3 after stage f. At every stop the evidence is committed and pushed, unresolved issues are
reported, and work waits for explicit authorization. An earlier stop is made on a correctness defect, a contract conflict or a material scope change.

### PE-1.5a. Formal carry-over (work package 0)

- **Purpose.** Close, or characterise explicitly, what AC-23 and AC-25 left open. It is a bounded follow-up, not another closure of PE-1.4.
- **Obligations.**
  1. The DMA-OUT engine, the transaction guard, the L1 write channel and the destination completion as a composed path.
  2. The round trip with single-port banks and read latency 2, whose checked read delivers from cycle 14.
  3. A lemma that the address map (linear address to bank and bank address) is injective.
  4. Covers for: DMA-IN and DMA-OUT active at once; an aging-based arbitration decision; exhaustion of the L1 read reservation window.
- **Method**, in this order of preference:
  1. Compositional assume-guarantee: each module is proved against a boundary contract; a boundary's assumption on one side is discharged as a
     guarantee of the other, and the pairing is recorded in a table that a script checks (every assumption has a discharging proof; no proof assumes
     what it is used to discharge without a stated induction order).
  2. Symbolic watched words: one arbitrary word, address or identifier followed end to end; the data path otherwise abstracted.
  3. Control / data abstraction: payload reduced to the watched word and a tag; each abstraction comes with the argument why it is sound for the property.
  4. Smaller formal configurations (fewer banks, lanes, identifiers; narrower words), each with the argument why the property does not depend on the
     reduced size, or with the statement that it is established for that size only.
  5. Only then a larger bound or budget, with the budget fixed before the run.
- **For obligation 2 in particular.** The planned route is not depth: (i) an inductive invariant of the response pipeline at latency 2 that relates a
  reserved tag to the word it will deliver, so that the delivery follows from the invariant in one step; or (ii) a start from a symbolic state
  constrained by the already inductive channel invariants (the delivery cycle is then within a few steps of the start). The depth-13 result is
  never presented as proof of the delivery. If neither route gives a result the property is reported as NOT ESTABLISHED, with what is proved.
- **Strengthened method (docs/54 section 3).** The composed path includes the link controller and the L1 port guard and keeps source release and
  destination completion apart. Every assumption has an exact discharging guarantee with parameter, interface, temporal, reset-domain, identity and
  lifetime compatibility argued in writing; a register in a dependency cycle is not by itself a sound circular proof; assumptions are asserted at the
  boundaries of the composed harness; a bounded guarantee makes the composed result bounded. For the symbolic-start proof: the invariants are proved
  (base and step), the start constraints are exactly proved invariants (so every reachable state satisfies them), the property is not assumed, the
  watched committed value is tied to the actual memory history, and the delivery is covered. Safety, reachability and conditional progress are
  reported apart. The depth-16 check stays as a cross-check.
- **Exit.** Each of the four obligations is ESTABLISHED (inductive, or bounded with the bound and its sufficiency argument) or CHARACTERISED (what
  holds, what does not, why, and the residual risk; for AC-48 a characterisation is PARTIALLY SATISFIED). Budget: 3,600 s per solver check and 24 h
  of wall-clock execution for the stage, not extended without the owner. Then **Stop 1**.
- **Evidence classes.** FORMALLY PROVED (inductive), BOUNDED, COVERED, NOT ESTABLISHED, each named.

### PE-1.5b. Dynamic memory scheduling model

- **Question.** Given a tile sequence and the capacities of L0 and L1, in what order and when should operand blocks be refilled into the L1, moved to
  the L0, and results moved out and drained, so that the matrix waits least; and what stops each transfer from running earlier?
- **Today.** A static plan made before the run; rings with first-in-first-out reuse; no feedback from the run to the plan.
- **What is built.** A scheduler MODEL of the existing L0 / L1 hierarchy on top of the trace-driven model of docs/45 (no RTL in this stage):
  - refill-ahead depth (1, 2, N blocks; unlimited as a bound);
  - drain policy: eager, lazy (at a watermark), batched;
  - overlap of load, compute and store, with the dependency class that ends each overlap;
  - dependency attribution: every cycle the matrix waits is charged to one named dependency class;
  - feedback from queue occupancy and credits to the scheduler;
  - the external side as parameters: bandwidth, latency of a request for data, availability pattern.
- **Calibration and validation.** Calibrated against the existing RTL (the closure's Group E runs are the calibration set). A NEW held-out workload
  set is defined, hashed and committed before any policy is compared (docs/51 section 3); the closure's held-out set has been seen and counts as
  calibration from now on. No selection rests on the model alone: the two or three policies the model separates are confirmed in RTL in stage f.
- **Amendments of the owner (docs/54 section 6; planning only until stage b is authorized).**
  - A parameterized PE-level hierarchical Roofline and traffic model extends the analytical bounds (suggested: `model/analytical/roofline.py`,
    `memory_bounds.py`, `traffic.py`): compute peak, arithmetic intensity per memory boundary, L0 / L1 / external bandwidth with independent read
    and write constraints, reuse and residency, activation / weight / result traffic, capacity and refill limits, small-M mapping limits, lower and
    upper cycle bounds. Theoretical peak, achievable mapping bound and measured performance are kept apart; cycles and bytes per cycle are primary.
  - The scheduler model is NEW, beside `model/cycle/l1cyc.py` and `model/cycle/trace.py` (unchanged). It generates its own scheduling decisions from
    dependency graphs, resources, residency, queue occupancy, credits, external service and the policies; RTL traces calibrate and validate it and
    are not the oracle of the policy under evaluation. What is abstracted (a calibrated matrix-execution latency is acceptable) is stated.
  - One shared configuration and workload interface for the analytical, cycle and RTL models; no duplicate hand-kept hardware constants; a comparison
    report per experiment configuration.
  - Held-out method: the closure's held-out data are development data; a development-validation set and a final blind-test set are separate,
    hashed and committed before comparisons; parameters and candidate policies are frozen before the blind evaluation; no refit against it.
- **Exit.** The policies are ranked on the held-out set or shown to be indistinguishable; the model's error on the held-out set is reported (mandatory
  mean absolute relative error at most 5 %, target 3 %; mean, median, P95, maximum, signed; by family, configuration, scale and traffic pattern);
  the attribution covers the target workloads with at most 1 % unattributed wait.
- **Evidence.** MODEL (calibrated), with the calibration error stated wherever a number is used.

### PE-1.5c. Capacity-aware residency

- **Question.** With a limited L0 and L1, which blocks should stay where, and when is it right to evict a block and fetch it again?
- **Today.** The imported planner refuses to transfer a block twice; residency is decided before the run.
- **What is built.** A NEW planner (software) beside the imported one: eviction, re-fetch, repeated operand use, capacity-aware placement. Its plans
  are checked by an independent legality checker (no capacity exceeded at any time, no use of a block that is not resident, every result drained) and
  then executed (model first; RTL on the existing closed path where the existing descriptors suffice).
- **Experiments.** 512 KiB, 1 MiB and 2 MiB of L1, with workloads whose working set exceeds the L0 and, separately, the L1 (revisits: grouped and
  layered weights, labelled as proxies). Reported apart for every run: LIVE WORKING SET, ADDRESS FOOTPRINT, CUMULATIVE TRANSFERRED BYTES and ACTUAL
  RESIDENCY (bytes resident over time).
- **Unchanged.** The imported planner's files (checked by hash) and all historical results.
- **Exit.** The three capacities are compared under a schedule that can use capacity as a cache. Either a benefit of a larger L1 is measured with the
  conditions under which it appears, or it is shown absent for the workloads run. Both are valid ends.

### PE-1.5d. Memory-region ownership RTL

- **Question.** Who may read or write a region, from when to when, and what enforces it?
- **Today.** A static window per port (docs/39 PW-1 to PW-4); release is a rule of the harness; "a consumer must not access an incomplete destination"
  (decision D3, point 7) is a duty of the issuer.
- **Order of work.** (1) The versioned ownership contract, with numbered clauses, as a document and a machine-readable specification; it is submitted
  to the owner BEFORE any RTL (a new contract is an architectural decision). (2) A reference checker written from the contract. (3) RTL. (4)
  Verification as in docs/52.
- **What the contract covers.** Region acquisition and release; read and write permissions; dependency tokens (a consumer's permission to read a
  destination is released by the completion of the descriptor that writes it); descriptor completion with identity; reset recovery (of the PE, of the
  L1, of one port) and what happens to regions held at that moment; reuse of a region and of its identifier without aliasing.
- **Two notions kept apart.** PHYSICAL VISIBILITY: a committed word is in the memory and readable according to the SRAM and ordering contract.
  PERMISSION: whether a client is allowed to access the region. The contract does not claim that memory is invisible before completion; it states that
  an access without permission is refused at acceptance, without side effects.
- **Compatibility.** A parameter selects the mechanism; with it off the subsystem behaves as at `pe1_4-closure` (records reproduced).
- **Required content of the contract (docs/54 section 5).** Region identity and address-range overlap (distinct identifiers do not imply disjoint
  ranges); read / write ownership compatibility; exclusive writer rules and reader permissions; acquisition and release; outstanding transactions
  during release; completion and token association; token lifetime, generation, reuse and wraparound; reset domains, flush and recovery; visibility
  versus permission; refusal, retry and backpressure; cross-module resource dependencies and progress assumptions. Human- and machine-readable.
  The contract is prepared for **Stop 2**; no ownership RTL before the owner's explicit approval.
- **Exit.** The contract is approved, implemented and verified to docs/52; the cost of the mechanism in cycles, logic and state is reported.

### PE-1.5e. Dynamic priority and credit allocation

- **Question.** Does urgency that follows the matrix's dependencies buy cycles, how should link words, bank accesses and outstanding-request slots be
  shared among DMA-IN, DMA-OUT and the system port, and what remains provable?
- **Today.** Levels per port and channel set by configuration; policies R1, R3, R4 (R4's urgent bit is set by nothing dynamic); fixed widths per
  direction; runtime limits per port.
- **What is built.**
  - Dependency-aware urgency: the urgent bit of R4 driven from the dependency tokens of stage d or from the scheduler; hints that are wrong on purpose.
  - Bounded arbitration: for every policy evaluated, the waiting bound that is proved, or the counterexample.
  - Shared credits across directions and ports, with an invariant (no credit counted twice, none lost over a flush or a reset of one side).
  - Fairness of external traffic under a hinted PE port, and of the PE under a saturating external port.
  - The resource-dependency graph of docs/42 extended by ownership and the system port: every cycle of the graph listed with the rule that breaks it,
    or reported as unbroken.
  - A parameterized SYSTEM-SIDE AGENT with an explicit request / response protocol and flow control (rate, burst, request latency, credits). It is a
    labelled stand-in: it does not know the plan, and it is neither a NoC nor a command processor.
- **Not claimed.** Global deadlock freedom. Local bounded-progress results are reported with their assumptions.
- **Exit.** Each mechanism is either shortlisted for stage f with its proved guarantee, or dropped with the measurement that shows why.

### PE-1.5f. Integrated verification and architecture design-space exploration

- **What is done.**
  1. The shortlisted mechanisms of stages b to e together, at reduced scale and at the 64 x 64 validation target, with content checks of L0 and L1.
  2. **Read latency 4** in `rtl/l1/l1_bank.v` and the response pipeline, with the unit grid, the protocol scenarios and the formal set at that latency
     (the latency gap of AC-27; it also makes a registered SRAM boundary possible). Latency 1 and 2 stay cycle-identical to their records.
  3. Registered descriptor validation and registered memory-interface boundaries as variants, with their cost in cycles and in credits (section 5).
  4. A path attribution that scales: for the L1 at 64-byte words and for the integrated subsystem, the longest paths by module and port group with
     start and end flip-flops and fan-out (the structural part of AC-34).
  5. The report: performance, correctness, memory capacity, traffic, queue occupancy, fairness, generic logic cost, structural timing risks.
  6. `L1ORG = 1` as a labelled comparison candidate against `L1ORG = 0` under matched hardware-resource budgets, workloads, bandwidth, capacity and
     operating conditions: performance, storage, generic logic cost, structural timing, verification evidence. It is not adopted by this.
- **Kept.** Negative results and Pareto alternatives; the three separate recommendation forms; proxies labelled as proxies; nothing frozen.
- **Exit.** The acceptance matrix of docs/53 filled with evidence; **Stop 3**. The phase status is the owner's decision; missing CI evidence blocks
  PASS but not by itself CONDITIONAL PASS (docs/54, Q5).

## 4a. State after review stop 1 (docs/56)

| stage | state | what the owner's decision of stop 1 adds |
|---|---|---|
| a | executed (docs/55, `27e7407`); ACCEPTED WITH OPEN OBLIGATIONS: AC-46, AC-47 partially satisfied; AC-48 fully satisfied within the checked configuration and proof scope only; AC-49 to AC-51 fully satisfied | seven formal obligations are carried into stage f (docs/56 section 2; docs/52 rows FF5 to FF11; manifest `XF8`). The stage-a results are historical |
| b | authorized | the contents of docs/56 section 4: the hierarchical analytical and Roofline model, the independent scheduling model, the shared interface, calibration and blind validation, six reproducible entry points, a model inventory, one end-to-end example. RTL MEASUREMENT runs of the new workload sets on the existing closed path are part of it (`XB9`); no RTL is designed |
| c | authorized, after b, without a stop in between | docs/56 section 5: the live-working-set decomposition (`XC0`), the policy comparison on identical workloads and budgets, the sensitivity study with knee and Pareto (`XC5`), the treatment of model uncertainty |
| d | SPECIFICATION ONLY is authorized: the proposed ownership contract for Stop 2 (`XD0`) | the contract incorporates the decision on finding F-1, REJECT INVALID CONFIGURATION (docs/56 section 3), and justifies each mechanism from the stage-c results. No ownership RTL and no F-1 RTL change before the Stop 2 approval |
| e, f | not authorized | - |

**Finding F-1 (docs/55) is decided:** an invalid window configuration is rejected before it becomes active, with an explicit configuration error; the
L1 port guard stays as the independent last boundary; late refusal and link abort stay as fault containment. The environmental assumption E1 of the
stage-a checks stays recorded until the implemented mechanism or an upstream guarantee discharges it.

## 4b. State at review stop 2 (docs/62)

| stage | state | where |
|---|---|---|
| a | accepted with open obligations (docs/56); its seven formal obligations are planned for stage f | docs/55; docs/61 section 5 |
| b | executed | docs/57 (the framework, the inventory, the three-layer comparison, attribution, the scheduling experiments), docs/58 (calibration, the blind evaluation, limits, ranking); `results/pe1_5b/` |
| c | executed | docs/59 (planner and checker, live working sets, policies, capacities, the RTL execution, sensitivity, candidates); `results/pe1_5c/` |
| d | the contract is PROPOSED and waits for the owner; nothing else of stage d exists | docs/60, `spec/pe1_5/ownership_contract_v1_proposed.yaml`, docs/61 (mechanisms, verification obligations) |
| e, f | not authorized, not started | - |

What stages b and c change in the later stages, as proposals for the owner (docs/62 section 6): the refill-ahead depth is the one scheduling parameter
that matters and should not be bounded below four blocks; no candidate drain policy improves on eager drain; a larger L1 pays only where the external
interface limits the run AND the workload revisits more distinct data than the smaller L1 holds; the hardware proposed for stage d enforces and
does not schedule.

## 4c. State after the owner's decision at review stop 2 (docs/63)

| stage | state |
|---|---|
| a | accepted with open obligations (docs/56) |
| b, c | **accepted with open obligations (docs/63)**: AC-52 to AC-56, AC-58 and AC-59 satisfied (AC-54 within the model-attribution scope; AC-53 for 64 x 64 and the tested domain); **AC-57 partially satisfied**; the synthesis-interface validation of AC-52c is an obligation of stage f. Their results are historical and are not repeated or changed |
| d | the contract's direction is approved; **AC-60 is pending**. Done under the authorization of docs/63: the amended contract (docs/60 revision 2), the arena feasibility study PE-1.5d.0 (docs/64), the revised mechanisms, verification obligations and budgets (docs/61 revision 2). **Stopped for a contract-delta review. No ownership RTL and no F-1 RTL exists** |
| e | not authorized. The system-side agent stays required; dynamic priority is adopted only on evidence (docs/63 section 9) |
| f | not authorized. Its manifest gains the result-region sizing rule, independent write-channel widths, the RTL confirmation of model-only points and the synthesis validation of the shared interface (XF9 to XF12) |

Capacity candidates (nothing frozen): 512 KiB the primary working candidate; 1 MiB the reuse-heavy comparison; 2 MiB the large-working-set
sensitivity point; 256 KiB exploratory until it has RTL evidence. Static scheduling with unlimited refill-ahead and eager drain is the performance
reference. Software schedules; hardware protects, executes, accounts and keeps the protocol.

## 5. Timing and macro feasibility

| subject | in PE-1.5 | blocked until |
|---|---|---|
| registered descriptor validation (the path from the request inputs through the guard into the channels; the DMA-IN controller's validation path) | built as a variant in stage f; cost in cycles and credits measured; depth in NAND2 levels | - |
| registered memory-interface boundary (address / data registered before the bank, read data registered after it) | built as a variant in stage f together with read latency 4 | - |
| structural path attribution of the L1 and the integrated subsystem | stage f | - |
| SRAM macro feasibility (ports, widths, depths, enables, latency, collision behaviour, wrappers) | the list of assumptions of docs/46 section 4 is maintained; nothing is claimed | memory compiler data (former work package 9) |
| frequency, area, power | nothing is claimed; generic gate counts and level counts only | cell libraries and a timing flow (former work packages 10, 11) |

A blocked row stays blocked in the final report with the input it needs. It does not hold up any other row.

## 6. What PE-1.5 assumes about things that do not exist yet

| Assumption carried | Depends on | Stand-in | What must be confirmed later |
|---|---|---|---|
| The system port is a request / response client of the L1 port contract with flow control | NoC, command processor | the parameterized agent of stage e, labelled | that a real client can meet the contract's flush and quiescence rules |
| An external interface has a width, a request latency and an availability pattern | NoC | parameters | the real distribution; correlation across PEs |
| Dependencies between descriptors are known to whoever issues them | command processor | the planner of stage c and the tokens of stage d | who resolves dependencies, and with what latency |
| The vector client's traffic is a set of synthetic operations | vector unit | `rtl/l0/l0_vsyn.v` | the real access pattern and its criticality |
| One PE's L1 is private apart from the system port | product architecture | one PE, two ports | sharing among PEs, if any; another port count |
| Read latency 1, 2 or (stage f) 4; byte write enables; read-old on a 1R1W collision | SRAM compiler | `rtl/l1/l1_bank.v` | docs/46 section 4, item by item |

## 7. Verification approach

- Contracts first: a new mechanism gets numbered clauses in a versioned contract before RTL.
- A reference checker written from the contract; two harnesses on the shared RTL; seeded bugs per clause class; formal with inductive and bounded
  results apart, and with TIMEOUT and NOT ESTABLISHED apart from PASS. Details in docs/52.
- Models are screening tools, calibrated on a named set and validated on a held-out set fixed in advance; no selection rests on a model alone.
- Historical baselines (PE-0 to PE-1.4 and the closure) stay byte-identical where their configurations are unchanged; the final pass of PE-1.5 runs
  them again.
- Manifests are written and committed before the runs they describe (docs/51).

## 8. Bounds of the phase

- Each stage has a fixed list of experiments (docs/51) and a fixed formal budget (docs/52). A stage does not grow a new mechanism because an
  experiment suggests one; the suggestion goes into the stage report as a proposal.
- A new contract (stage d), a change of a default, a result that contradicts an accepted PE-1.4 statement, or work outside docs/51 is brought to the
  owner before it is done.

## 9. CI and reproducibility (AC-38)

Independent of the stages, whenever billing and Docker permit: one CI run on the PE-1.4 closure implementation commit (`e58aee8`, tag
`pe1_4-closure`; the workflow has a manual trigger), recorded with run identifier, commit and the conclusion of every job; the Verilator 5.020
container revalidated. Until then the record says NO CI RESULT. A refusal for billing is neither a failure nor a pass, and a local run of the same
gates is not a CI result.

## 10. What this plan does not claim

It does not claim that any stage will show a benefit. Several are expected to end with "no measurable difference" (the closure's capacity result is of
that kind for steady interfaces), and a negative result with its evidence is a valid end of a stage.

## 4d. State at review stop 3 (stage d executed; docs/67, docs/68)

| stage | state |
|---|---|
| a, b, c | as section 4c; their records, frozen models and blind results are unchanged (the stage-a report now derives its statement about the tag from the hashes it recorded: the RTL of the working tree is no longer the tag's) |
| d | **executed under docs/65 and stopped for the owner's review.** D1: the contract-delta record, the Option B preflight (gate passed), contract revision 3, the reference checker, committed before any RTL. D2: validated configuration (finding F-1). D3: the region table, permission checks, retirement, generations, outstanding accounting, descriptor authorization (engine and guard variants B), seal by completion, control arbitration; no hardware scheduler; no sealed-up-to mark. D4: the unit bench against the checker, protocol scenarios in two harnesses, formal obligations FD1 to FD21 with seeded bugs, the mechanisms off against the stage-b records, synthesis cost, 100 RTL workload runs. Everything behind parameters that default to the tag's subsystem |
| e, f | not started, not authorized. docs/68 section 3 updates the stage-e integration plan |

Nothing is frozen; no PASS of PE-1.5 is declared; PE-1.4 stays CONDITIONAL PASS; AC-57 stays PARTIALLY SATISFIED; AC-38 and AC-81 have NO CI RESULT.

## 4e. State at review stop 4 (refinement PE-1.5d.1 and stage e executed; docs/71, docs/73, docs/74, docs/75)

| stage | state |
|---|---|
| a to d | as section 4d; stage d ACCEPTED WITH OPEN OBLIGATIONS by the owner (docs/69). Their records are unchanged (`results/pe1_5d/` is the closed record of stage d) |
| d.1 | executed (docs/70 plan, docs/71 report, `results/pe1_5d1/`): both registered interfaces built behind parameters that default to the combinational reference; provisional integration configuration `L1OWNRC = 1`, `L1OWNPR = 0`; not frozen |
| e | executed (docs/72 plan, docs/73, docs/74, `results/pe1_5e/`): E1 the system-side agent, E2 the dependency graph, E3 urgency (negative result, not adopted), E4 shared credits (no mode adopted). One additional list (XE3B, 9 runs) recorded with its reason before its runs. STOPPED for the owner's review |
| f, PE-2 | not started; not authorized |

## 4f. State at review stop 5 (the authorized part of stage f executed; docs/76 to docs/79)

| stage | state |
|---|---|
| a to e | as section 4e; stage e reviewed by the owner (docs/76). The urgency hint is removed from the RTL (reproducible at `d9e4d31`) |
| f, authorized part | executed (`results/pe1_5f/`): the registered request boundary (built, verified, NOT proposed), system-port saturation, denial and retry at workload level, the agent's progress lemmas (a starvation defect found and fixed behind `SARSRR`), the model investigation at long latency (serialization; no refit), the regression of every formal group on the candidate RTL. 57 of 60 workload runs; 3.8 of 24 solver-hours; no timeout. STOPPED for the owner's review |
| f, not budgeted by docs/76 | AC-73, AC-74, AC-76 at subsystem scale, AC-78, the final reproduction pass and report: NOT STARTED |
| PE-2 | not started; not authorized |

## 4g. State at review stop 6 (stage f.2 executed; docs/80 to docs/84)

| stage | state |
|---|---|
| a to f | as section 4f; stage f reviewed by the owner (docs/80): AC-70, AC-75, AC-79 partially satisfied; the candidate configuration named |
| f.2 | executed (`results/pe1_5f2/`): read latency 3 and 4 in the L1 (latency 1 and 2 unchanged against their records); integrated validation and bounded DSE of the candidate; `L1ORG = 1` (cycle-identical, not adopted); path attribution (L1 at 64-byte words, subsystem at 8 x 8; the 64 x 64 top did not complete); model V2 on holdout (not adopted); proof-obligation matrix: writes at the banks established by composition, the agent's progress bound machine-checked, reads NOT ESTABLISHED. 130 of 180 workload runs. STOPPED for the owner's closure review (docs/84) |
| PE-2 | not started; not authorized |

## 4h. State at review stop 7 (stage f.3 executed; docs/85 to docs/89)

| stage | state |
|---|---|
| a to f.2 | as section 4g; stage f.2 reviewed by the owner (docs/85): positive results accepted; OB-3, OB-8, AC-70, AC-73, AC-76, AC-38, AC-81 kept open; no closure, conditional or not; Model V2 approved as the recommended model version |
| f.3 | executed (`results/pe1_5f3/`), formal only, no design logic changed, no workload run: the read-side ownership proof by a joint invariant (OB-3: proposed established by composition; the monolithic two-port induction timed out); the audit of the flush assumption (it excluded a legal behaviour; corrected and proved of the guard); a vacuity audit (five vacuous records of stage f.2 found and the checks run correctly); the agent's progress bound with nonzero delays, the L1's service lemmas and the lane-grant bounds (OB-8: layers machine-checked, composition written, NOT ESTABLISHED end to end); the AC-70 amendment proposal; the candidate's assumption matrix (docs/88). **Stopped for the owner's final review (docs/89)** |
| PE-2 | not started; not authorized |

## 4i. State after the owner's final review (docs/90 to docs/95)

| stage | state |
|---|---|
| a to f.3 | reviewed. **PE-1.5 — CONDITIONAL ARCHITECTURAL CLOSURE; VERIFICATION OBLIGATIONS OPEN** (owner, docs/90). Not an unconditional verification closure, not a PASS. No stage f.4. The closure document is docs/95, pinned by the tag `pe1_5-conditional-closure` (a reproducibility pin, not a freeze) |
| open | OB-3 (compositional proof proposed, manual review pending: docs/91); OB-8 (not established; mandatory PE-2 integration entry gate: docs/92); AC-70 (amendment text pending approval: docs/93); AC-73; AC-76; AC-38 and AC-81 (no CI result); Docker validation; the carried partial criteria and C obligations (docs/95 section 9) |
| PE-2 | not started; not authorized |

## 4j. After the closure package review (docs/96)

| item | state |
|---|---|
| PE-1.5 | **CONDITIONAL ARCHITECTURAL CLOSURE; VERIFICATION OBLIGATIONS OPEN**, unchanged. Package `be36f63` and tag `pe1_5-conditional-closure` accepted and preserved. No stage f.4; nothing run |
| gates | docs/96 section 2: OB-2 and OB-3 before PE-2 integrated RTL implementation; OB-8 mandatory PE-2 integration entry gate; AC-70 before the PE-2 scheduler and arbitration contract is final; AC-73 with the PE-2 regression framework; AC-76 before the PE-2 physical feasibility review; AC-38 and AC-81 before unconditional PE-1.5 verification closure; Docker before the first formal PE-2 RTL regression; the infrastructure improvements before the first formal PE-2 proof campaign |
| PE-2 | architecture PLANNING may begin as a separate activity; a proposal is submitted (docs/98) and awaits review. **RTL implementation not authorized; nothing of PE-2 is started** |

