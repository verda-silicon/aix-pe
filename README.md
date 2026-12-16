# aix-pe

Implementation, simulation, verification, profiling and synthesis of the AIX v2 Processing Element (PE).
Architecture research stays in `verda-silicon/aix-arch`; this repository starts from its validated RTL.

**Status: PE-1.4 accepted by the architecture owner as CONDITIONAL PASS on 2026-12-15 ([docs/50](docs/50_pe1_4_owner_decision.md); closure commit `e58aee8`, tag `pe1_4-closure`); PE-1.5 plan and acceptance matrix approved by the owner with amendments ([docs/54](docs/54_pe1_5_owner_approval.md)); stage PE-1.5a (the formal carry-over, [docs/55](docs/55_pe1_5a_formal_carryover.md)) is ACCEPTED WITH OPEN OBLIGATIONS by the owner at review stop 1 ([docs/56](docs/56_pe1_5_stop1_owner_decision.md)); stages PE-1.5b (the modelling framework, [docs/57](docs/57_pe1_5b_modelling_framework.md), [docs/58](docs/58_pe1_5b_calibration_and_validation.md)) and PE-1.5c (capacity-aware residency, [docs/59](docs/59_pe1_5c_capacity_and_residency.md)) are executed and the ownership contract of stage d is PROPOSED ([docs/60](docs/60_pe1_5d_ownership_contract_proposed.md), [docs/61](docs/61_pe1_5d_mechanisms_and_formal_plan.md)): accepted by the owner at review stop 2 with open obligations ([docs/63](docs/63_pe1_5_stop2_owner_decision.md): AC-57 partially satisfied, AC-60 pending); the arena feasibility study PE-1.5d.0 is done ([docs/64](docs/64_pe1_5d0_arena_feasibility.md), MODEL only); the ownership contract is APPROVED at the contract-delta review ([docs/65](docs/65_pe1_5d_contract_delta_approval.md); [docs/60](docs/60_pe1_5d_ownership_contract_proposed.md) revision 3) and the stage-d RTL (validated configuration and region ownership, behind parameters that default to the subsystem of the tag) is EXECUTED and STOPPED FOR THE OWNER'S REVIEW (review stop 3: [docs/66](docs/66_pe1_5d_option_b_preflight.md) the Option B preflight, [docs/67](docs/67_pe1_5d_implementation_and_verification.md) implementation, verification, cost and performance, [docs/68](docs/68_pe1_5d_acceptance_risks_and_stage_e_plan.md) acceptance matrix, risks and the stage-e plan) and ACCEPTED WITH OPEN OBLIGATIONS by the owner ([docs/69](docs/69_pe1_5_stop3_owner_decision.md)); the interface refinement PE-1.5d.1 ([docs/71](docs/71_pe1_5d1_interface_refinement.md): provisional integration configuration `L1OWNRC = 1`, `L1OWNPR = 0`, not frozen) and stage PE-1.5e (system-side agent, resource dependencies, urgency, shared credits: [docs/73](docs/73_pe1_5e_agent_and_dependencies.md), [docs/74](docs/74_pe1_5e_results.md), [docs/75](docs/75_pe1_5e_acceptance_risks_and_stage_f_plan.md)) are executed and reviewed by the owner ([docs/76](docs/76_pe1_5_stop4_owner_decision.md): AC-67 to AC-72 conditionally accepted, AC-70 partial); the authorized part of stage PE-1.5f (the registered request boundary, system-port saturation, denial and retry, the agent's forward progress, the model at long latency, the regression of every formal group on the candidate RTL: [docs/77](docs/77_pe1_5f_plan.md), [docs/78](docs/78_pe1_5f_results.md), [docs/79](docs/79_pe1_5f_review.md)) is executed and reviewed ([docs/80](docs/80_pe1_5_stop5_owner_decision.md)); stage PE-1.5f.2 (integrated validation and bounded DSE of the candidate, read latency 4, the `L1ORG = 1` comparison, path attribution, model V2 on holdout, the proof-obligation matrix with compositional proofs: [docs/81](docs/81_pe1_5f2_plan.md), [docs/82](docs/82_pe1_5_proof_obligations.md), [docs/83](docs/83_pe1_5f2_results.md)) is EXECUTED and the consolidated closure review [docs/84](docs/84_pe1_5_closure_review.md) is written and was reviewed by the owner ([docs/85](docs/85_pe1_5_stop6_owner_decision.md): no closure yet; Model V2 approved as the recommended model version); the final stage PE-1.5f.3 (safety and progress closure, formal only, no design logic changed: [docs/86](docs/86_pe1_5f3_plan.md), [docs/87](docs/87_pe1_5f3_results.md), [docs/88](docs/88_pe1_5_candidate_assumptions.md)) is EXECUTED: read-side ownership proposed established by composition (the monolithic two-port induction timed out), end-to-end progress NOT ESTABLISHED (its three layers are machine-checked, the composition is written), two defects of stage f.2's own evidence found and repaired; the closure addendum is [docs/89](docs/89_pe1_5_closure_addendum.md). **Owner's final review ([docs/90](docs/90_pe1_5_stop7_owner_decision.md)): PE-1.5 — CONDITIONAL ARCHITECTURAL CLOSURE; VERIFICATION OBLIGATIONS OPEN** (final closure document [docs/95](docs/95_pe1_5_conditional_closure.md), pinned by the tag `pe1_5-conditional-closure`; not an unconditional verification closure, not a PASS, PE-2 not authorized): OB-3 compositional proof proposed, manual review pending ([docs/91](docs/91_pe1_5_ob3_composition.md)); OB-8 not established, a mandatory PE-2 integration entry gate ([docs/92](docs/92_pe1_5_ob8_missing_invariant.md)); AC-70 amendment text pending approval ([docs/93](docs/93_pe1_5_ac70_amendment.md)). The owner accepted the closure package ([docs/96](docs/96_pe1_5_closure_package_review.md): status unchanged, closure gates reconciled, OB-2 included in the composition review, charter [docs/97](docs/97_pe1_5_composition_review_charter.md)); PE-2 architecture PLANNING may begin as a separate activity and a proposal is submitted for review ([docs/98](docs/98_pe2_planning_proposal.md)); PE-2 RTL implementation is NOT authorized; no PASS of PE-1.5 is declared; nothing is frozen; production defaults unchanged; AC-38 and AC-81 have NO CI RESULT. The blind model error of 0.298 % holds within the tested domain only (maximum blind error 32.7 %; vector-dependent workloads, adversarial second-port traffic, gated interfaces, external request latency and a shared external link are outside or unvalidated: [docs/58](docs/58_pe1_5b_calibration_and_validation.md) section 5)** (of the forty criteria of the original PE-1.4 plan 35 are fully satisfied, 4 partially (AC-23, AC-25, AC-27, AC-34) and 1 not (AC-38: CI has no result, every run was refused for account billing); the conditional pass is not full acceptance of all forty criteria and says nothing about technology feasibility or production readiness; the first result `8e431be`, tag `pe1_4-initial`, was classified FAIL - correctness closure required ([docs/38](docs/38_pe1_4_closure_decisions.md)); the closure ([docs/37](docs/37_pe1_4_closure_plan.md)) ends with [docs/48](docs/48_pe1_4_closure_acceptance.md), evidence in [docs/41](docs/41_pe1_4_closure_verification.md) to [docs/47](docs/47_pe1_4_pareto_and_recommendations.md); [docs/36](docs/36_pe1_4_acceptance_traceability.md) is the traceability matrix; the reference channel organisation stays the sole default and nothing is frozen; PE-1.5 planning: staged plan [docs/49](docs/49_pe1_5_experiment_plan.md), experiment manifest [docs/51](docs/51_pe1_5_experiment_manifest.md), verification and formal-proof matrix [docs/52](docs/52_pe1_5_verification_matrix.md), approved acceptance criteria AC-41 to AC-82 [docs/53](docs/53_pe1_5_acceptance_proposed.md)). The phase built a parameterized L1 memory subsystem as RTL behind the bidirectional DMA ([docs/29](docs/29_pe1_4_plan.md) to
[docs/34](docs/34_pe1_4_acceptance.md), `results/pe1_4/report.html`): banked storage behind a macro boundary, a read and a write channel per
port, N identical ports (port 0 is the PE's two DMA links; nothing is assumed behind the others), every size a parameter; the L1 side of the
link stated as obligations with a monitor, inductive invariants for both channels and the interconnect; small-M GEMM (M = 1 to 32) and three
workload **proxies** (traffic patterns, not implemented capabilities) on the 64 x 64 validation target; three separate recommendations for
architecture review, nothing selected or frozen. The default subsystem (`L1 = 0`) and every earlier result are unchanged. On top of PE-1.3
(bidirectional DMA and L0 read arbitration against a **behavioural** L1 model, [docs/27](docs/27_pe1_3_dse.md),
[docs/28](docs/28_pe1_3_acceptance.md), `results/pe1_3/report.html`, tag `pe1_3-baseline`), PE-1.2 (DMA ingress organisation DSE,
[docs/22](docs/22_pe1_2_ingress_dse.md), tag `pe1_2-baseline`), PE-1.1 (memory interface contract and engineering closure,
[docs/20](docs/20_pe1_1_engineering_closure.md), tag `pe1_1-baseline`) and PE-0 (repository bootstrap and baseline reproduction, tag
`pe0-baseline`). No imported RTL module has been changed. There is no complete PE here: there is the matrix / L0 subsystem of aix-arch
phase 5.2.4e.1 (`rtl/matrix_subsystem_top.sv`), now with an optional L1, and the phase-4 minimum PE (`rtl/pe_top.v`), each validated in
simulation, not integrated with each other. An RTL scheduler, a vector unit, a programmable epilogue, a command processor and a NoC
port do not exist ([docs/11](docs/11_known_limitations.md)).

Imported from <!-- GEN:source_commit -->
`7d3cf502a5919f8ba50bd1537a9d93cef6b45113` (2026-12-09T14:12:21-08:00) of https://github.com/verda-silicon/aix-arch
<!-- /GEN -->, byte for byte ([docs/01](docs/01_source_provenance.md)).

## Quick start

```bash
make build CONFIG=config/baseline.yaml          # C++ simulator: build/baseline/pe_sim   (CMake + Verilator)
gunzip -c tests/workloads/baseline_16x16_full_fresh_binary_d128.json.gz > /tmp/w.json
./build/baseline/pe_sim --config config/baseline.yaml --workload /tmp/w.json --seed 1 --max-cycles 1000000 --profile --out /tmp/run

make test            # provenance, unit tests, differential tests (C++ harness vs SV bench vs models) on the committed workloads
make regress         # 90 RTL runs at 8x8 through both harnesses
make lint            # Verilator lint of both tops for every configuration
make synth           # Yosys smoke jobs        make synth-all: every job
make formal          # arbiter proofs + bounded semaphore check (quick)        make formal-full
make profile         # experiments with the full artifact set -> results/pe0/<experiment>/
make benchmark       # host simulation speed of the two harnesses
make reproduce       # the whole baseline reproduction, target scale included (long)
make protocol        # PE-1.1 contract tests;   make pe1_1: every PE-1.1 step (long);   make pe1_1-quick
make docs            # regenerate the tables of the documents from results/
```

## Tools

<!-- GEN:tool_versions -->
| tool | version |
|---|---|
| Verilator | >= 5.020 (CI: 5.020; results here: Verilator 5.054 2026-11-01 rev vUNKNOWN-built20261101) |
| C++ compiler | C++17 (results here: Apple clang version 14.0.3 (clang-1403.0.22.14.1)) |
| CMake | >= 3.16 (results here: cmake version 4.5.1) |
| Python | >= 3.10 with numpy, pyyaml, pytest (results here: 3.11.4) |
| Yosys | results here: Yosys 0.71+post (git sha1 5628c13240f670b97aaaca3d47940c4afb8ff572, Release, AppleClang clang++ 21.0.0.21000401) |
| Yosys-SMTBMC | the one shipped with that Yosys |
| Z3 | results here: Z3 version 5.5.0 - 64 bit |
<!-- /GEN -->

## What PE-0 established

<!-- GEN:comparisons_table -->
| Comparison | Required result | Result |
|---|---|---|
| Original RTL vs migrated RTL | bit-exact | 16 RTL files byte-identical to the blobs of the source commit (`tools/migrate.py check <aix-arch>`; SHA-256 in `provenance/manifest.json`) |
| Original SV testbench vs migrated SV testbench | equivalent results | benches byte-identical; 18 commands of the unchanged harness: 15 write records equal to the imported ones (host fields apart); 3 differ from a stale record and equal a fresh run of the original repository; 0 unexplained |
| SV testbench vs new C++ harness | bit-exact | 186 of 186 runs (184 with an aix-arch record, 2 on the candidate point of `config/pe.yaml`): event file, per-cycle files, transaction files and every counter identical |
| Original vs migrated cycle counts | exact under equivalent stimulus | 184 of 184 recorded runs in the SV bench, and 184 of 184 in both harnesses, give the cycles aix-arch recorded |
| Performance counters | exact under identical definitions | 291 / 307 / 331 / 355 counters per run compared between the harnesses, all equal in 186 of 186 runs |
| Final memory contents | bit-exact | 0 mismatching L0 words over 186 runs in either harness (each compares every bank word with the expected image); the C++ dump equals the functional reference model on the committed workloads |
<!-- /GEN -->

<!-- GEN:suites_summary -->
| suite | content | runs | hardware points | at 64x64 | held out | SV bench = recorded cycles | C++ harness = SV bench in every output | final memory mismatches | simulated cycles | reproduced |
|---|---|---|---|---|---|---|---|---|---|---|
| baseline | phase-5.2.4e.1 baseline (16x16 and 64x64) | 6 | 2 | 4 | 0 | 6 of 6 | 6 of 6 | 0 | 46,013 | **6 of 6** |
| regress | 8x8 regression: every client, W0 to W3, link models L1 to L3, chains, stalls | 90 | 10 | 0 | 0 | 90 of 90 | 90 of 90 | 0 | 53,396 | **90 of 90** |
| validate | phase-5.2.4e.1 RTL validation suite (target scale and held-out runs included) | 88 | 43 | 16 | 12 | 88 of 88 | 88 of 88 | 0 | 417,204 | **88 of 88** |
| pe_point | candidate point of config/pe.yaml, 64x64 (new stimulus; no aix-arch record) | 2 | 1 | 2 | 0 | no record | 2 of 2 | 0 | 8,613 | **2 of 2** |
<!-- /GEN -->

Details: [docs/10](docs/10_baseline_reproduction.md). Evidence classes are stated with every result and are not mixed:
RTL-SIMULATED, CYCLE-SIMULATED, FUNCTIONAL-SIMULATED, SYNTHESIZED (generic gates - not a technology's area, power or timing),
FORMALLY-VERIFIED (local properties with stated assumptions), ANALYTICAL, ASSUMPTION, PROPOSED.

## Documents

| | |
|---|---|
| [00 Repository scope](docs/00_repository_scope.md) | what this repository is, layout |
| [01 Source provenance](docs/01_source_provenance.md) | the source commit, the file map, how the unchanged harness runs here |
| [02 PE architecture](docs/02_pe_architecture.md) | the intended structure and what of it exists; the two integration boundaries |
| [03 RTL inventory](docs/03_rtl_inventory.md) | every module: status, verification, dependencies, migration decision |
| [04 Configuration](docs/04_configuration.md) | the configuration files, generated definitions, recorded discrepancies |
| [05 Simulation framework](docs/05_simulation_framework.md) | three layers, the C++ harness, the SV flow, differential testing |
| [06 Workload format](docs/06_workload_format.md) | `aix-pe-workload` v1 and the converter |
| [07 Performance counters](docs/07_performance_counters.md) | counter catalog, artifacts, Perfetto tracks |
| [08 Verification strategy](docs/08_verification_strategy.md) | what checks what; formal results; what is not verified |
| [09 Synthesis methodology](docs/09_synthesis_methodology.md) | the generic flow, results, the technology hook |
| [10 Baseline reproduction](docs/10_baseline_reproduction.md) | the reproduction tables |
| [11 Known limitations](docs/11_known_limitations.md) | unimplemented hardware, limits of the evidence |
| [12 Development roadmap](docs/12_development_roadmap.md) | PE-1 to PE-10, proposed |
| [13 PE-0 acceptance review](docs/13_pe0_acceptance_review.md) | the PE-0 criteria and their evidence |
| [14 Memory architecture](docs/14_pe1_1_memory_architecture.md) | PE-1.1: the memory subsystem boundary and the status of each element |
| [15 Memory interface contract](docs/15_memory_interface_contract.md) | addressing, rules, channels, physical link, reset, arbitration and forward progress |
| [16 DMA descriptor and completion](docs/16_dma_descriptor_and_completion.md) | descriptor version 1; acceptance, commit, completion, release |
| [17 Memory ordering and visibility](docs/17_memory_ordering_and_visibility.md) | read / write ordering, collisions, lifetimes, examples |
| [18 Protocol verification](docs/18_protocol_verification.md) | monitors, protocol scenarios in two benches, formal coverage |
| [19 Critical-path analysis](docs/19_critical_path_analysis.md) | attribution of the longest paths, timing-risk register |
| [20 PE-1.1 engineering closure](docs/20_pe1_1_engineering_closure.md) | acceptance, baseline, the three closures, regression |
| [21 PE-1.2 experiment plan](docs/21_pe1_2_experiment_plan.md) | DMA ingress candidates and how they are compared (the plan PE-1.2 followed) |
| [22 PE-1.2 ingress organisation DSE](docs/22_pe1_2_ingress_dse.md) | five organisations as RTL, contract-legal baseline, Pareto comparison, recommendation for review (nothing frozen) |
| [23 PE-1.3 experiment plan](docs/23_pe1_3_experiment_plan.md) | scope, interface questions, staged experiments, acceptance criteria (written before implementation) |
| [24 Ingress architecture decision](docs/24_ingress_architecture_decision.md) | candidate C as the working production candidate; A against C by an inductive equivalence proof |
| [25 Bidirectional DMA](docs/25_bidirectional_dma.md) | read-out engine, contract and descriptor version 2, completion at the destination commit, reset and epochs, the behavioural L1 model |
| [26 L0 read arbitration](docs/26_l0_read_arbitration.md) | policies R0 to R3 with three read clients, what is proved about waiting, measured comparison |
| [27 PE-1.3 design-space exploration](docs/27_pe1_3_dse.md) | screening, reduced- and target-scale RTL, held-out workloads, synthesis, Pareto recommendation for review |
| [28 PE-1.3 acceptance report](docs/28_pe1_3_acceptance.md) | the seventeen criteria, verification evidence by class, open items, limitations, reproduction |
| [29 PE-1.4 plan](docs/29_pe1_4_plan.md) | scope, the nine requirements, formal requirements and acceptance criteria as proposed by the phase (written before implementation; the record held no earlier PE-1.4 plan) |
| [30 L1 memory subsystem](docs/30_l1_memory_subsystem.md) | architecture, the port, parameters, read and write channel, arbitration, integration in the top |
| [31 L1 link obligations](docs/31_l1_link_obligations.md) | what the L1 guarantees its clients, how each point is met and observed, the monitor, open items (`spec/l1_port.yaml`) |
| [32 PE-1.4 verification](docs/32_pe1_4_verification.md) | unit bench with scoreboard, protocol pair on the RTL L1, formal checks (inductive and bounded apart), seeded bugs, audit, regression |
| [33 PE-1.4 design-space results](docs/33_pe1_4_dse.md) | small-M GEMM, workload proxies, L1 points at two scales, the L1 alone, synthesis, three recommendations for review |
| [34 PE-1.4 acceptance](docs/34_pe1_4_acceptance.md) | the twenty criteria, the nine requirements, differences from the plan, open items |
| [35 PE-1.4 architecture review](docs/35_pe1_4_architecture_review.md) | the gaps found by the review of `8e431be`: DMA-IN source controller, transaction and reset safety, memory ordering, channel cost, critical path, physical bandwidth, capacity; the small-M finding; CI status |
| [36 PE-1.4 acceptance traceability](docs/36_pe1_4_acceptance_traceability.md) | the forty criteria and eighteen seeded-bug categories of the original plan against implementation and evidence; the twenty criteria of docs/29 mapped onto them; proposed waivers |
| [37 PE-1.4 closure plan](docs/37_pe1_4_closure_plan.md) | owner decisions, mandatory correctness and interface work, evidence the original criteria require, optional optimisation; not approved, not started |
| [38 PE-1.4 closure decisions](docs/38_pe1_4_closure_decisions.md) | the owner's approval of 2026-12-14: classification FAIL - correctness closure required, decisions D1 to D8 with their conditions, scope amendments SA-1 to SA-4, execution order |
| [39 L1 port contract v2 and DMA contract v3](docs/39_l1_dma_contract_v3.md) | the closure's contract: reset domains and the per-port flush handshake, identity and epoch, validation and refusal, address windows, ordering and visibility, partial final words, terminal outcomes |
| [40 The closed DMA path](docs/40_dma_source_controller.md) | DMA-IN source controller, read-out guard, link controller: what was behavioural and is now hardware; issue disciplines; the link |
| [41 PE-1.4 closure verification](docs/41_pe1_4_closure_verification.md) | GENERATED: what was run on the closed subsystem and what came out (unit bench under contract version 2, the stand-alone SystemVerilog harness, protocol scenarios in two benches, the eighteen seeded-bug categories, formal results with bounded and inductive kept apart) |
| [42 PE-1.4 closure reviews](docs/42_pe1_4_closure_reviews.md) | parameter safety of the PE-1.3 engines, source release against read capture, the resource-dependency graph and forward progress |
| [43 PE-1.4 optimisation investigation](docs/43_pe1_4_optimisation.md) | GENERATED: the bounded investigation of decision D7: a lane-banked read store and lane-local write stores as EXPERIMENTAL alternatives (`L1ORG`), measured against the reference and the thresholds; negative results; nothing adopted |
| [44 PE-1.4 closure experiments](docs/44_pe1_4_closure_dse.md) | GENERATED: Group E on the closed path: physical DMA bandwidth (built widths against throttles, with synthesis), L1 capacity as a staging store with refill and drain traffic and the live working set, the workload classes PE-1.4 had not run, the held-out target set on three candidates, arbitration with the fourth policy |
| [45 PE-1.4 models](docs/45_pe1_4_models.md) | GENERATED: analytical bounds, a cycle model of the L1 and a trace-driven model of the closed path, calibrated against the RTL with held-out parts kept apart; errors, systematic sources, limits of use |
| [46 PE-1.4 synthesis and timing](docs/46_pe1_4_synthesis_and_timing.md) | GENERATED: the synthesis targets, storage and cost accounting with projections, critical paths by port group, memory-macro feasibility and what a compiler must confirm |
| [47 PE-1.4 Pareto and recommendations](docs/47_pe1_4_pareto_and_recommendations.md) | GENERATED: the comparison over the axes of the plan, three recommendations in the plan's form and three by workload class, the eleven questions answered; proposals for review, nothing adopted or frozen |
| [48 PE-1.4 closure acceptance](docs/48_pe1_4_closure_acceptance.md) | GENERATED: the forty criteria at the end of the closure with evidence, unresolved items with their seven fields, scope amendments apart, the seeded-bug matrix, the final pass, risks; a recommended status for the owner to assign |
| [49 PE-1.5 staged plan](docs/49_pe1_5_experiment_plan.md) | revision 3, approved with amendments: the stages PE-1.5a to PE-1.5f (formal carry-over, scheduling model, capacity-aware residency, region ownership, priority and credits, integration with read latency 4), three mandatory review stops; only stage a is authorized |
| [50 PE-1.4 owner decision](docs/50_pe1_4_owner_decision.md) | RECORD of 2026-12-15: the closure accepted as CONDITIONAL PASS, the open criteria carried as they are, configuration decisions with the comparison of the alternative channel organisations, the answers to the five questions of docs/49, the formal carry-over, CI |
| [51 PE-1.5 experiment manifest](docs/51_pe1_5_experiment_manifest.md) | approved with amendments: experiments, factors, workload sets (development, development-validation, final blind), metrics, caps and budgets per stage; machine-readable in `spec/pe1_5/experiment_manifest.yaml` |
| [52 PE-1.5 verification matrix](docs/52_pe1_5_verification_matrix.md) | approved with amendments (a plan; results are in the stage reports): result classes, the assume-guarantee pairing of the composed DMA-OUT path, the planned formal and simulation checks per stage, what is not verified, the carry-over table |
| [53 PE-1.5 acceptance criteria](docs/53_pe1_5_acceptance_proposed.md) | APPROVED 2026-12-15 with amendments: AC-41 to AC-82 with expected evidence and the subclauses of AC-52, AC-53, AC-55; status rules; scope amendment SA-5; the three review stops |
| [54 PE-1.5 owner approval](docs/54_pe1_5_owner_approval.md) | RECORD of 2026-12-15: approval of the plan and the matrix, answers to the seven questions, the strengthened formal methodology of stage a, SA-5 (32-byte bank word deferred), required content of the ownership contract, modelling amendments for stage b, authorization of stage a only |
| [55 PE-1.5a formal carry-over](docs/55_pe1_5a_formal_carryover.md) | GENERATED: stage a of PE-1.5 (review stop 1): the status of AC-46 to AC-51 as evidence, the obligations FA1 to FA13, the assumption-guarantee matrix, the proof-dependency graph, the round trip at read latency 2 proved by induction from an invariant, covers, seeded bugs, budgets, finding F-1 (a window limit beyond the capacity), residual risks |
| [56 PE-1.5 stop 1 owner decision](docs/56_pe1_5_stop1_owner_decision.md) | RECORD of 2026-12-15: stage a accepted with open obligations (AC-46, AC-47 partial; AC-48 full within the checked configuration only); seven formal obligations carried into stage f; finding F-1 decided as REJECT INVALID CONFIGURATION; stages b and c and the ownership-contract specification authorized; Stop 2 deliverables |
| [57 PE-1.5b modelling framework](docs/57_pe1_5b_modelling_framework.md) | GENERATED: the three layers on one configuration and workload interface (analytical Roofline, traffic and bounds; the independent scheduling model; RTL), the model inventory, what is simulated and what is abstracted, one example on all three layers, the attribution of matrix wait, the scheduling experiments XB2 to XB6, entry points |
| [58 PE-1.5b calibration and validation](docs/58_pe1_5b_calibration_and_validation.md) | GENERATED: calibration on the closure's RTL records, the development-validation set, the freeze, the final blind evaluation (AC-53), limitations and uncertainty, the policy ranking of model against RTL, the status of AC-52 to AC-55 as evidence |
| [59 PE-1.5c capacity and residency](docs/59_pe1_5c_capacity_and_residency.md) | GENERATED: the new L1 planner and its independent legality checker, live working sets and actual residency, the scheduling and residency policies, 512 KiB / 1 MiB / 2 MiB, 72 plans executed on the RTL, architecture sensitivity with knee and Pareto, capacity and bandwidth candidates (nothing frozen), the status of AC-56 to AC-59 as evidence |
| [60 PE-1.5d ownership contract (APPROVED, revision 3)](docs/60_pe1_5d_ownership_contract_proposed.md) | APPROVED at the contract-delta review (docs/65); revisions 1 and 2 in the history: regions, acquisition, sealing and release, permissions, tokens, resets, visibility against permission, refusal and retry, dependencies and progress assumptions; the configuration clauses that resolve finding F-1; seven questions for the owner. Machine-readable: `spec/pe1_5/ownership_contract_v1_proposed.yaml` |
| [61 PE-1.5d mechanisms and formal plan](docs/61_pe1_5d_mechanisms_and_formal_plan.md) | PROPOSAL: the five enforcement mechanisms the contract needs, each with problem, state, interface, software duties, cost estimate, invariants, dependencies and reset consequences; what is not proposed and why; the verification obligations of stage d; the updated formal carry-over plan of stage f (obligations C1 to C7) |
| [62 PE-1.5 stop 2 report](docs/62_pe1_5_stop2_report.md) | review stop 2: the thirteen deliverables and where they are, the results in brief, the acceptance matrix with its states, deviations and limits, unresolved risks, the decisions asked of the owner |
| [63 PE-1.5 stop 2 owner decision](docs/63_pe1_5_stop2_owner_decision.md) | RECORD of 2026-12-15: stages b and c accepted with open obligations (AC-57 partial, AC-60 pending); the decisions on the seven contract questions and the further mandatory corrections (retirement, descriptor-level authorization, seal and completion, token lifetime, progress); the arena feasibility study; amendments to stages e and f; verification amendments |
| [64 PE-1.5d.0 arena feasibility](docs/64_pe1_5d0_arena_feasibility.md) | GENERATED, EXPLORATORY, MODEL only: arena-level ownership with 2, 4, 8 and 16 table entries against the block-level planner at matched capacity and bandwidth |
| [65 PE-1.5d contract-delta approval](docs/65_pe1_5d_contract_delta_approval.md) | RECORD of 2026-12-16: the contract approved; Option B for descriptor authorization, conditional on a preflight; asynchronous retirement; deterministic generations; arena-level ownership with 8 entries as the working configuration; sealed-up-to not implemented; M1 in stage d; the implementation sequence D1 to D4; budgets; the stop after stage d |
| [69 PE-1.5 stop 3 owner decision](docs/69_pe1_5_stop3_owner_decision.md) | RECORD: stage d ACCEPTED WITH OPEN OBLIGATIONS (AC-60, 61, 65 satisfied; AC-62, 63, 64 partial; AC-66 within scope); the contract decisions (writer index, manager flush, CT-3); authorization of the refinement PE-1.5d.1 and of stage e |
| [71 PE-1.5d.1 interface refinement](docs/71_pe1_5d1_interface_refinement.md) | GENERATED: registered permission check and registered control operations against the combinational reference: structure (two proxies), performance, verification (95 formal checks as planned), the provisional integration configuration |
| [72 PE-1.5e plan](docs/72_pe1_5e_plan.md) | recorded before execution: E1 to E4, the run lists, the model extension, budgets and traceability |
| [73 PE-1.5e agent and dependencies](docs/73_pe1_5e_agent_and_dependencies.md) | the system-side agent's architecture and protocol (a stand-in; what is RTL and what is a simulation model); the resource-dependency graph with the rule that breaks each cycle, or the statement that it is unbroken |
| [74 PE-1.5e results](docs/74_pe1_5e_results.md) | GENERATED: the agent (unit bench, formal, 48 workload runs), credits and fairness, arbitration and urgency (a negative result), the scheduling model against the RTL agent, structural cost, formal ledger, limits |
| [75 PE-1.5e acceptance, risks, stage-f plan](docs/75_pe1_5e_acceptance_risks_and_stage_f_plan.md) | review stop 4: proposed statuses of AC-67 to AC-72, the risk register, the updated stage-f experiment and formal plan (not authorized), what is asked of the owner |
| [76 PE-1.5 stop 4 owner decision](docs/76_pe1_5_stop4_owner_decision.md) | RECORD: stage e reviewed; stage f authorized with budgets (24 solver-hours in four lines, 60 workload runs); the implementer's reading of its scope (section 10) |
| [77 PE-1.5f plan](docs/77_pe1_5f_plan.md) | recorded before execution: the registered request boundary, the two required experiments with hypotheses and thresholds, the model investigation, the formal plan by budget line |
| [78 PE-1.5f results](docs/78_pe1_5f_results.md) | GENERATED: the boundary (structure in two proxies, cycles, verification), saturation (AC-70), denial and retry, the agent's progress lemmas and the starvation finding, the model at long latency, the formal ledger by budget line with source revisions |
| [79 PE-1.5f review](docs/79_pe1_5f_review.md) | review stop 5: contract and AC status matrix, RTL revisions covered by formal results, trade-offs, outstanding proof obligations, model validity limits, CI and Docker status, the recommended configuration, remaining blockers to closure |
| [80 PE-1.5 stop 5 owner decision](docs/80_pe1_5_stop5_owner_decision.md) | RECORD: stage f reviewed; the candidate configuration; stage f.2 authorized with its budgets (36 solver-hours in six lines, 180 workload runs) |
| [81 PE-1.5f.2 plan](docs/81_pe1_5f2_plan.md) | recorded before execution: read latency 4, integrated validation and bounded DSE, `L1ORG`, path attribution, model V2 (differences, assumptions, holdout matrix, thresholds), the formal closure plan |
| [82 PE-1.5 proof obligations](docs/82_pe1_5_proof_obligations.md) | GENERATED from `spec/pe1_5/proof_obligations.yaml` and the formal records: requirement, candidate, RTL revision by file hash, property, assumptions, method, result, limitation; a status the records do not support is refused |
| [83 PE-1.5f.2 results](docs/83_pe1_5f2_results.md) | GENERATED: AC-73, AC-74, AC-78, AC-76, model V1 against V2, the formal ledger by budget line |
| [84 PE-1.5 closure review](docs/84_pe1_5_closure_review.md) | CONSOLIDATED: complete AC matrix, candidate and rationale, every failed threshold, deviation and blocker, revisions, the recommended freeze configuration, and the recommendation on readiness for closure |
| [85 PE-1.5 stop 6 owner decision](docs/85_pe1_5_stop6_owner_decision.md) | RECORD: stage f.2 reviewed; no closure yet; one final stage f.3 for safety and progress closure, with its budgets (20 solver-hours in five lines, 24 directed runs); Model V2 approved as the recommended model version |
| [86 PE-1.5f.3 plan](docs/86_pe1_5f3_plan.md) | PLAN and PRE-REGISTRATION, with findings by reading (the read linearization point; why two lemmas were not inductive; the flush assumption excluded a legal behaviour) and seven additions, each recorded before its execution |
| [87 PE-1.5f.3 results](docs/87_pe1_5f3_results.md) | GENERATED: the ledger by budget line, every recorded check, the first runs kept, the vacuity audit, the RTL changes (formal only) |
| [88 PE-1.5 candidate assumptions](docs/88_pe1_5_candidate_assumptions.md) | GENERATED from `spec/pe1_5/candidate_assumptions.yaml`: every `assume` of the candidate's formal blocks and harnesses with provenance, justification and discharge |
| [89 PE-1.5 closure addendum](docs/89_pe1_5_closure_addendum.md) | ADDENDUM to docs/84 for the final review: OB-3 and OB-8 dispositions, the AC-70 amendment proposal, three findings about stage f.2's evidence, blockers, the recommendation |
| [90 PE-1.5 stop 7 owner decision](docs/90_pe1_5_stop7_owner_decision.md) | RECORD: the final review. **PE-1.5 — CONDITIONAL ARCHITECTURAL CLOSURE; VERIFICATION OBLIGATIONS OPEN.** No PASS, no PE-2, no further stage |
| [91 PE-1.5 OB-3 composition](docs/91_pe1_5_ob3_composition.md) | FOR INDEPENDENT REVIEW: the read-side ownership proof by composition; every lemma with its quantification and record; the three written steps; machine-checked against manually derived statements |
| [92 PE-1.5 OB-8 missing invariant](docs/92_pe1_5_ob8_missing_invariant.md) | the alignment of the agent's and the L1's word accounting, stated precisely; what is proved on each side; a mandatory PE-2 integration entry gate |
| [93 PE-1.5 AC-70 amendment](docs/93_pe1_5_ac70_amendment.md) | PROPOSED TEXT, not applied: lane-specific arbitration bounds (read NC - 1, write NLW x NC - 1), definitions, scope, records; the original failed threshold preserved |
| [94 verification infrastructure for PE-2](docs/94_pe2_verification_infrastructure_improvements.md) | LIST: improvements motivated by the incidents of PE-1.5; nothing implemented |
| [95 PE-1.5 conditional closure](docs/95_pe1_5_conditional_closure.md) | THE FINAL CLOSURE DOCUMENT: acceptance matrix, obligation matrix, complete candidate configuration and revisions, Model V2, the open obligations with scope, risk, evidence, role and milestone, PE-2 entry gates, CI and Docker instructions |
| [96 PE-1.5 closure package review](docs/96_pe1_5_closure_package_review.md) | RECORD: the package and the tag accepted; status unchanged; OB-2 included in the composition review; AC-70 not applied; the reconciled closure gates; PE-2 planning may begin, RTL implementation not authorized |
| [97 composition review charter](docs/97_pe1_5_composition_review_charter.md) | CHARTER of the independent review of the OB-2 / OB-3 composition: temporal dependencies, shared state, initialization, inductive preservation, abstraction coverage; the review has not taken place |
| [98 PE-2 planning proposal](docs/98_pe2_planning_proposal.md) | PROPOSAL FOR REVIEW: scope, deliverables, dependencies, staged plan with three review stops, decisions requested. Nothing of PE-2 is started |
| [70 PE-1.5d.1 refinement plan](docs/70_pe1_5d1_refinement_plan.md) | recorded before execution: the registered permission check and registered control operations, experiments XR1 to XR5, obligations FR1 to FR13, budgets |
| [67 PE-1.5d implementation and verification](docs/67_pe1_5d_implementation_and_verification.md) | GENERATED: stage d (review stop 3): what was built, the resolution of finding F-1, the reference checker, the protocol scenarios in two harnesses, the formal results by class with the expected counterexamples and the seeded bugs, the mechanisms off, synthesis cost and depth, performance on the RTL with the overheads separated, findings and limits, reproduction |
| [68 PE-1.5d acceptance, risks, stage-e plan](docs/68_pe1_5d_acceptance_risks_and_stage_e_plan.md) | the stage-d acceptance matrix against the evidence and its limits, the unresolved-risk register, the updated stage-e integration plan, what is asked of the owner |
| [66 PE-1.5d Option B preflight](docs/66_pe1_5d_option_b_preflight.md) | ANALYSIS before any RTL change: the seven boundaries of both DMA directions in today's RTL; the read-out engine does not meet the no-side-effect rule today (it can release its source before its L1 request is accepted); how Option B is met without a new interface; the gate is passed |

This repository is private.
