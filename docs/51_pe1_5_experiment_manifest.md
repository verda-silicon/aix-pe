# 51. PE-1.5: experiment manifest (approved with amendments; version 3 after review stop 2)

> Status: approved by the architecture owner on 2026-12-15 with the amendments of docs/54 (the proposed version is in the history at `87df7ba`).
> Version 4 (stage d, recorded before the runs it adds): `XD6`, the RTL performance list of stage d (100 runs, the approved cap); `XD1` run at regions 2, 4, 8, 16 x ports 1, 2, 4 x 20 seeds (the
> generation is exercised in every run and is not a separate level); `XD3` run on the 1,200 RTL runs of DV and H2 of stage b in the place of CAL. Results: docs/67.
>
> Version 3 carries the amendments of the owner's decision at review stop 2 (docs/63): `XD00` (the arena feasibility study, executed, docs/64), the
> future experiments `XF9` to `XF12`, the stage-e priorities, and the extended verification of stage d; version 2 is in the history at `3c01dcb`,
> version 1 at `27e7407`.
> Stage a is executed (docs/55); the experiments of stages b and c and `XD0` are authorized; nothing else is. The machine-readable form is `spec/pe1_5/experiment_manifest.yaml` (the approved successor of
> `experiment_manifest_proposed.yaml`); this document explains it. Where the two differ the YAML file governs. The stages are those of
> docs/49 (revision 3); the checks named `F..` are rows of docs/52; the criteria named `AC-..` are those approved in docs/53.

## 1. What the manifest fixes, and when

1. **Now (this proposal):** the experiments of each stage, their factors and levels, the workload sets, the caps on runs and the formal budgets.
2. **When a stage starts:** its concrete run list, every run with configuration and workload hashes, generated from the manifest and committed
   BEFORE the stage runs (the procedure of the closure's `results/pe1_4_closure/e_manifest.json`).
3. **After approval:** a change of the manifest is a change of scope and goes to the owner. A correction of a list before its stage runs is recorded
   in the manifest's history note, as in the closure.

Every run of a list is reported. Points are not dropped because they are unfavourable, and a run that could not be made is listed as "not run" with
its reason.

## 2. Fixed points

| | |
|---|---|
| basis | commit `e58aee8`, tag `pe1_4-closure` |
| default channel organisation | `L1ORG = 0`; `L1ORG = 1` as a labelled comparison candidate in stage f only; `L1ORG = 2`, `3` unadopted and not run |
| closed path | `L1CV = 2, DMAC = 1, DIDQ = 4, DIOQ = 2` |
| working configurations | `config/pe14c_dev.yaml`, `config/pe14c_candidate.yaml` and the hardware points of the closure's Group E manifest; anything else is an experiment |
| scales | reduced; 64 x 64 as a validation target (not a product size) |
| matrix engine | unmodified |
| imported planner, historical results | read-only |
| frozen | nothing |

## 3. Workload sets

| set | role | content | rule |
|---|---|---|---|
| CAL | development and calibration | every workload the closure ran (reduced and target lists, sets H, C, K) | the closure's held-out set H has been seen; from PE-1.5 on it is development data |
| DV | development-validation (stages b, e, f) | at least 20 new workloads at 64 x 64 from a generator with stated ranges and a fixed seed | defined, hashed and committed before any PE-1.5 policy is compared; may guide development; not used to fit parameters |
| H2 | FINAL BLIND TEST (stages b, e, f) | at least 20 further new workloads, a different seed, the same generator ranges | *(owner, docs/54 6.4)* defined, hashed and committed before policy comparisons; evaluated once, after model parameters and candidate policies are frozen; nothing is refitted against it; if it guides a later change it is recorded as no longer blind and replaced by a new independent set |
| RV | revisit workloads (stage c) | grouped and layered weight PROXIES whose live working set exceeds the L0, the L1 at 512 KiB, the L1 at 1 MiB | split into RV-cal and RV-held (at least a third, fixed before the planner is compared) |
| DIR | directed and protocol scenarios | the closure's scenarios plus those of docs/52 for ownership, credits and read latency 4 | each scenario names the contract clause it exercises |

## 4. Metrics

| group | metrics |
|---|---|
| every run | cycles; cycles the matrix waits; content check of L0 and of L1; queue occupancy (largest, mean); link words per direction |
| scheduling | wait cycles by dependency class; overlap fraction; refill-ahead occupancy |
| residency | live working set; address footprint; cumulative transferred bytes; resident bytes over time; evictions; re-fetches (each reported apart) |
| fairness | longest wait per port and channel; share of grants; external throughput |
| cost | logic in gate equivalents without payload; control and metadata flip-flops; depth in NAND2 levels; added cycles; added credits |

A gate count or a level count is a structural proxy. It is not an area, a frequency or a power figure.

## 5. Experiments by stage

### Stage a: formal carry-over

| id | what | method | checks |
|---|---|---|---|
| XA1 | DMA-OUT engine, guard, L1 write channel and destination completion as a composed path | assume-guarantee per boundary with a checked pairing table; symbolic watched word; payload abstracted | FA1 to FA6 |
| XA2 | round trip, single-port banks, read latency 2: the checked delivery (first at cycle 14) | an inductive invariant of the response pipeline, or a symbolic start state under the inductive channel invariants; depth last | FA7 to FA9 |
| XA3 | injectivity of the address map | a combinational lemma over two symbolic addresses; parameter values enumerated | FA10 |
| XA4 | reachability: both DMA directions at once; an aging-based arbitration decision; read reservation window exhausted | covers | FA11 to FA13 |

Budget *(approved, docs/54)*: at most 3,600 s per solver check and 24 h of wall-clock execution for the stage. Aggregate solver time, concurrency,
memory limits, timeouts and tool versions are recorded separately. An overrun is NOT ESTABLISHED; a timed-out check is not restarted to get round
the budget. The composed path of XA1 includes the link controller and the L1 port guard.

### Stage b: dynamic memory scheduling model (no RTL is designed; RTL measurement runs on the existing closed path: XB9)

| id | what | factors and levels | workloads |
|---|---|---|---|
| XB0 *(owner, docs/54 6.1)* | PE-level hierarchical Roofline and traffic model: compute peak, arithmetic intensity per memory boundary, read and write bandwidth limits of L0, L1 and the external interface, reuse and residency, traffic by kind, capacity and refill limits, small-M mapping limits, lower and upper cycle bounds | the hardware points and workloads of the other rows, through the shared interface | CAL, DV |
| XB1 | calibration of the NEW scheduler model (beside `l1cyc.py` and `trace.py`; it makes its own decisions) against the RTL | - | CAL |
| XB2 | refill-ahead depth | 1, 2, 4 blocks, unlimited (a bound) | CAL |
| XB3 | drain policy | eager; lazy at 50 % and at 75 % occupancy; batched 2 and 4 blocks | CAL |
| XB4 | overlap and dependency attribution | one dependency class relaxed at a time: operand arrival, L0 space, result drain, link credit, bank conflict, external availability (a bound, not a design) | CAL |
| XB5 | feedback to the scheduler | none; queue occupancy; credits; both | CAL |
| XB6 | the external side | the closure's physical widths; request latency 0, 16, 64, 256 cycles; steady, gated (period 256 and 4,096), random; L1 of 512 KiB, 1 MiB, 2 MiB | CAL |
| XB7 | validation and ranking | development on DV; then parameters and candidate policies frozen (a commit) and run once | H2 (final blind) |
| XB8 *(owner, docs/54 6.3)* | comparison report: analytical bounds, cycle-model predictions and RTL measurements for the same experiment configuration, from one configuration and workload interface | every configuration that has an RTL measurement | CAL, DV, H2 |
| XB9 *(owner, docs/56)* | RTL measurements for the validation: the DV and H2 workloads on the existing closed-path RTL at the configurations the model is validated on; content checks of L0 and L1 in every run | a fixed configuration list per set, committed with the set's manifest before any run | DV, H2 |

XB0 *(owner, docs/56 4.1)* also reports workload mapping efficiency, shared-port constraints, and for every upper bound the scheduling and service
assumptions that make it valid. Entry points *(docs/56 4.5)*: analytical and Roofline analysis, independent cycle simulation, RTL simulation,
model-to-RTL comparison, bottleneck attribution, architecture parameter sweeps; a model inventory; one end-to-end example on all three layers.

Design: one factor at a time around a centre point, then the full cross of the two or three factors that matter.

### Stage c: capacity-aware residency

| id | what | factors and levels | workloads |
|---|---|---|---|
| XC0 *(owner, docs/56 5.1)* | live-working-set decomposition: resident weights, resident activations, live results, reserved but unfilled storage, in-flight transfers, double-buffering requirement, alignment and allocation overhead, peak simultaneous residency; allocated capacity apart from useful resident data | every workload of the stage | CAL (set K), RV |
| XC1 | new planner against the imported planner where no eviction is needed | - (plans equal or the difference explained; imported files unchanged by hash) | CAL |
| XC2 | capacity with a working set above the L0 | L1 of 512 KiB, 1 MiB, 2 MiB; eviction first-in-first-out, least recently used, farthest next use (an oracle bound) | RV |
| XC3 | capacity with a working set above the L1 | the same | RV |
| XC4 | plans executed on the RTL with the whole L1 simulated | at most 12 workloads x 3 capacities x 2 policies; content checks and plan legality | RV-held |
| XC5 *(owner, docs/56 5.3)* | architecture sensitivity (MODEL, with the RTL runs of XC4 and XB9 beside it): the capacity-performance knee and Pareto comparisons | L1 of 512 KiB, 1 MiB, 2 MiB (and 256 KiB as a model-only exploratory point, reported apart); the bandwidths of XB6; outstanding requests 1, 2, 4; reorder store and receive FIFO of 4, 8, 16 words; policies of XB2, XB3 and XC2; small-M workloads included | RV, DV |

Concrete lists of the executed stages, each committed before its runs: `results/pe1_5b/sets_manifest.json` and `run_manifest.json` (the sets DV, H2, RV
and the runs of DV and H2), `results/pe1_5c/run_manifest.json` (stage c). One list of stage c (xc6: two policies, model only) was added after the
first results and is labelled so there and in docs/59 section 5a.

Policies compared in stage c *(docs/56 5.2)*: static scheduling (the closure's rings), capacity-aware scheduling, reuse-aware residency, double
buffering, prefetch (refill ahead), eviction and re-fetch; identical workloads and resource budgets; a policy with future knowledge is a bound.

### Stage d: memory-region ownership RTL (after the contract is approved)

`XD00` *(owner, docs/63 section 7)*: PE-1.5d.0, the arena feasibility study: arena-level ownership with 2, 4, 8 and 16 table entries against the
block-level planner at matched capacity and bandwidth. MODEL, EXPLORATORY, no RTL. Executed: docs/64, `results/pe1_5d0/`.

`XD0` *(owner, docs/56 sections 3 and 6)*: the ownership-contract SPECIFICATION, human- and machine-readable, with the resolution of finding F-1 and,
per mechanism, the problem it solves, state, interface, software duties, cost, invariants, dependencies and reset consequences. It is the only
item of stage d that is authorized before Stop 2.

| id | what | factors and levels |
|---|---|---|
| XD1 | unit bench against a reference checker written from the contract | regions 2, 4, 8, 16; tokens 1, 2, 4, 8; ports 1, 2, 4; 20 seeds |
| XD2 | protocol scenarios in two harnesses | acquire and release; permission refusal; dependent consumer before and after completion; resets of the PE, the L1 and one port with regions held; region and identifier reuse |
| XD3 | mechanism off | the closure's records reproduced on CAL |
| XD4 | cost of the mechanism | added cycles on the target list of CAL and on H2; logic, flip-flops, depth |
| XD6 | ADDED in manifest version 4 before its runs (stage d): arena plans on the RTL with the mechanisms off and on, the static block-level plan as reference, table sizes 2, 4, 8, 16, weight-cache arenas; part H (two held-out workloads) added and recorded before it ran | 100 runs at 64 x 64 (the cap); 512 KiB; steady and gated interface; list: `results/pe1_5d/run_manifest.json` |
| XD5 | seeded bugs per clause class | use after release; release before completion; double ownership; stale token after reset; permission escalation; token reuse alias; completion for the wrong descriptor |

### Stage e: dynamic priority and credit allocation

| id | what | factors and levels |
|---|---|---|
| XE1 | dependency-aware urgency | static levels; R4 with the urgent bit from dependency tokens; inverted hints; random hints; L0 policy R1, R3, R4 |
| XE2 | the waiting bound of every policy evaluated | FE1 to FE3 |
| XE3 | shared credits against fixed limits | fixed per port; shared pool; shared pool with a reserved minimum per port; symmetric, IN-heavy and OUT-heavy traffic |
| XE4 | fairness of external traffic | external load idle, moderate, saturating; PE port hinted or not |
| XE5 | system-side agent with an explicit request / response protocol (a labelled stand-in) | rate as XB6; bursts of 1, 4, 16, 64 words; request latency 0, 16, 64, 256 cycles; 1, 2, 4, 8 flow-control credits |
| XE6 | resource-dependency graph with ownership and the system port | every cycle with the rule that breaks it, or reported as unbroken; no global deadlock-freedom claim |

Cap: at most 600 RTL runs on the reduced scale and 150 at 64 x 64.

### Stage f: integrated verification and architecture design-space exploration

| id | what | factors and levels | workloads |
|---|---|---|---|
| XF1 | shortlisted mechanisms together, reduced scale | - | CAL (reduced lists), DIR |
| XF2 | shortlisted mechanisms together, 64 x 64 | the reference at `pe1_4-closure` and at most four combinations | H2, RV-held, once per candidate |
| XF2b *(owner, docs/54 Q4)* | `L1ORG = 1` as a labelled comparison candidate against `L1ORG = 0` | matched hardware-resource budgets, bandwidth, capacity and operating conditions; performance, storage, generic logic, structural timing, verification evidence | the workloads of XF2 |
| XF3 | read latency 4 in `l1_bank.v` and the response pipeline (mandatory; no 32-byte bank word: SA-5) | latency 1, 2, 4; 1R1W and 1RW; 1, 4, 8, 16 banks | unit grid, DIR, formal FF1 to FF4 |
| XF4 | registered descriptor validation, registered memory boundary | each combinational or registered | reduced lists and the target list of CAL |
| XF5 | integrated synthesis and scalable path attribution | the L1 at 64-byte words; the integrated subsystem at 8 x 8 and at the largest array the flow completes | - |
| XF6 | final pass | every historical record and every PE-1.5 record produced again on the final files | - |
| XF7 | Pareto comparison and recommendations, with the negative results | - | - |
| XF9 *(owner, docs/63 8.1)* | result-region sizing rule from cumulative result production minus cumulative drain service; the model-only remedy validated on RTL; reuse and result-region capacity separated | largest interface gap, backlog, production rate and burstiness, recovery drain bandwidth, alignment and allocation overhead; proposed budget: at most 120 RTL runs at 64 x 64 | RV, set K |
| XF10 *(owner, docs/63 8.2)* | the system-side L1 write-channel width separated from the DMA-OUT link width | legacy behaviour when off; shortlisted asymmetric physical widths; performance, generic logic, storage, structural timing; proposed budget: at most 8 synthesis jobs and 100 RTL runs | the workloads of XF2 |
| XF11 *(owner, docs/63 8.3)* | RTL confirmation of model-only points | 256 KiB (exploratory); `lru_quarter`; set K at three capacities; arena candidates (docs/64); large-result and gated-interface workloads; proposed budget: at most 430 RTL runs at 64 x 64 | RV, set K |
| XF12 *(owner, docs/63 1)* | the shared configuration interface validated by a synthesis experiment (AC-52c) | - | - |
| XF8 *(owner, docs/56 section 2)* | formal carry-over of stage a: (C1) inductive DMA-OUT stream and completion order; (C2) sound discharge of assumption A3; (C3) composed DMA-OUT safety with compatible inductive guarantees; (C4) finding F-1 resolved and verified, E1 discharged; (C5) invariants at read latency 4; (C6) parameter sensitivity of the round-trip invariants; (C7) partial words and byte masks in the composed paths | staged parameter expansion, watched addresses, data abstraction, composition before brute-force depth | formal FF1 to FF11 |

## 6. Blocked or independent of the stages

| subject | needs | state |
|---|---|---|
| SRAM macro feasibility | memory compiler data | the assumption list of docs/46 section 4 is maintained; no claim |
| frequency, area, power | cell libraries and a timing flow | no claim |
| AC-38: a CI run on `e58aee8` (tag `pe1_4-closure`) | account billing resolved | NO CI RESULT until then; to record: run identifier, commit, conclusion of every job |
| Verilator 5.020 container | Docker | not revalidated |

None of these is a prerequisite of a technology-independent experiment.

## 7. Decided by the owner (docs/54)

1. Formal budgets of stage a: approved (section 5, stage a).
2. The 32-byte bank word of AC-27: deferred beyond PE-1.5 by scope amendment SA-5. NOT implemented; AC-27 is not satisfied by the amendment.
3. `L1ORG = 1`: a labelled comparison candidate in stage f (XF2b); nowhere else.
4. Review stops: after stage a; after stages b and c with the ownership contract ready, before stage d RTL; after stage f.
