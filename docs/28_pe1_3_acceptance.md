# 28. PE-1.3 engineering acceptance report

Phase PE-1.3: bidirectional DMA and L0 read arbitration (brief `AIX_v2_pe_1p3.md`, plan docs/23). This is the report the phase stops with.
**No microarchitecture, arbitration policy or buffer capacity is frozen**, and PE-1.4, an L1 implementation and PE-2 are not started.

## Acceptance criteria

Evaluated by `tools/pe1_3.py summary` from the result files (`results/pe1_3/summary.json`). A criterion that is not met is an open item, and
the phase is then not reported as passed.

<!-- GEN:pe13_acceptance -->
| # | criterion | evidence | status |
|---|---|---|---|
| 1 | The PE-1.2 baseline is preserved | tag pe1_2-baseline -> f5c925f90a55; historical result files changed: 0; imported files unchanged: True; historical configurations changed: 0 | met |
| 2 | The candidate C working configuration is documented | docs/24_ingress_architecture_decision.md, config/pe13_candidate.yaml; A against C: inductive equivalence established for 16_4, 16_4_w8, 32_4, 8_2 | met |
| 3 | Both DMA directions are implemented in RTL | rtl/dma/l0_dma.v (into L0, imported, unchanged) and rtl/dma/l0_dma_out.v (out of L0, new); unit bench 731 of 731 runs identical to the cycle model | met |
| 4 | Concurrent execution is demonstrated | 244 passing workload runs have cycles in which a transfer into L0, the matrix engine and a read-out are all active; protocol scenarios concurrent_in_and_out and everything_at_once on 5 hardware points | met |
| 5 | Versioned interface and descriptor semantics are documented and tested | spec/*.yaml version 2, docs/25; tests/protocol/test_bidir.py, tests/protocol/test_dma_descriptor.py | met |
| 6 | Destination completion semantics are correct | completion only on the acknowledgment of the last commit: reference checker on 100 protocol runs, harness check in 265 workload runs, formal monitor (bounded), seeded bugs 'early completion' and 'duplicate completion' refuted | met |
| 7 | Response reservation prevents overflow | stored + reserved <= capacity: inductive for dmao_invariants_ordered, dmao_invariants_ordered_4x4, dmao_invariants_tagged, dmao_invariants_tagged_8, dmao_invariants_ordered_fifo; largest stored + reserved in any workload run: 32 | met |
| 8 | All required legal workloads pass functional memory checking | 245 of 245 reduced- and target-scale runs pass; 13232968 L1 bytes compared with the functional reference, 0 wrong; 0 L0 words wrong; legal protocol scenarios 90 of 90; classes without matrix and reset: protocol pair only (docs/27) | met |
| 9 | C++ and SV differential tests pass | 100 of 100 protocol runs give identical logs in the two benches; the workload harness exists in C++ only for the new parts (the SV subsystem bench is imported) | met |
| 10 | All historical regression suites remain reproducible | 186 of 186 historical runs identical to PE-1.2 (cycles as PE-0: 186); PE-1.2 experiments again: unit True, reduced subset True, protocol 160 of 160; formal sets at CI depth: PE-1.1 2 of 2 checks pass, 8 of 8 seeded bugs detected, PE-1.2 8 of 8 checks pass, 16 of 16 seeded bugs detected; interconnect equivalence 12 of 12 | met |
| 11 | No unexplained protocol violations remain | contract monitors in 265 workload runs: 0 violations; legal protocol runs with violations: 0; the two scenarios with expected findings are declared illegal | met |
| 12 | Read arbitration policies are quantitatively compared | screening 1670 model points; 12 hardware points at reduced scale, 4 at target scale; pareto.csv 12 rows | met |
| 13 | Formal results and remaining limitations are documented | 33 of 33 checks as expected; inductive 24, bounded only 7, counterexamples shown 2; seeded bugs refuted 10 of 10; docs/18, docs/28 | met |
| 14 | Target-scale 64x64 validation is completed | 26 of 26 runs at 64x64 with 64-byte words, four and eight banks, 4 hardware points | met |
| 15 | Integrated synthesis and critical-path reports are available | 44 synthesis jobs, 0 failed; results/pe1_3/synthesis.csv, docs/19 | met |
| 16 | Raw performance data and reproducible experiment manifests are committed | screening.csv, reduced.csv, target.csv, heldout.csv, *_counters.json.gz, traces/, manifest.json, reproduce.sh | met |
| 17 | Required CI jobs pass | CI run 48820235769 on commit `d84ce9f18cfa`: success; 8 of 8 jobs passed (1 manual job skipped) | met |
<!-- /GEN -->

## What was built

| Deliverable | Where |
|---|---|
| Experiment plan (written first) | docs/23 |
| Ingress architecture decision, candidate configuration | docs/24, `config/pe13_candidate.yaml` (`config/pe13_dev.yaml`: the reduced-scale development point) |
| Bidirectional DMA architecture, contract and descriptor version 2 | docs/25, `spec/memory_contract_v2.yaml`, `spec/dma_descriptor_v2.yaml` |
| Read arbitration | docs/26 |
| Synthesizable RTL | `rtl/dma/l0_dma_out.v` (read-out engine), `rtl/memory/l0_rarb.v` (read arbiter), `rtl/memory/l0_banked_rx.v` (extended interconnect), `rtl/matrix_subsystem_top.sv` (optional parameters; every default is the subsystem as it was) |
| Behavioural L1 model (not hardware) | `sim/models/l1_model.sv`; synthetic read traffic `sim/models/rd_traffic.sv` |
| Harnesses | C++: `sim/cpp/pe_sim.cpp` (workloads), `sim/cpp/bidir_sim.cpp` (protocol), `sim/cpp/dmao_sim.cpp` (unit). SystemVerilog: `sim/sv/protocol/tb_bidir.sv` |
| Reference models | cycle: `model/cycle/dmao_model.py`; functional: `model/reference/bidir_ref.py`; contract: `model/reference/bidir_contract.py`, `model/reference/dma_descriptor_v2.py` |
| Monitors | `rtl/interfaces/out_completion_monitor.sv`; ready / valid and count / take monitors on the new channels |
| Formal | `formal/pe1_3.py`, `formal/pe1_3/ingress_miter.sv`, `formal/pe1_3/dmao_contract.sv`, invariants inside `l0_dma_out.v` and `l0_rarb.v` |
| Workloads, experiments | `tools/pe1_3_dse.py` (derivation from the PE-1.2 bases, stages, held-out list), `tools/bidir.py` (protocol scenarios), `tools/dmao_unit.py` |
| Synthesis | `synth/pe1_3.py`, wrappers `synth/tops/` |
| Orchestration, reports | `tools/pe1_3.py` (`make pe1_3`, `make pe1_3-quick`), `tools/pe1_3_report.py`, `results/pe1_3/` (`report.html`, `analysis.md`, `summary.json`, `pareto.csv`, `manifest.json`, CSV and counter files, `traces/`, `reproduce.sh`) |

## Evidence by class

| Class | What it covers | Where |
|---|---|---|
| Inductive proof | A and C equivalent at the sizes named in docs/18; the reservation rule and control invariants of both issue organisations with arbitrary responses; arbiter safety; bounded waiting of R1, R3, R0 with two clients, R2's first client | docs/18, docs/26 |
| Bounded proof | A against C with resets in any cycle; the read-out contract (order, data, refusal, write request, completion, stale responses) | docs/18 |
| Counterexample shown | no bound on waiting for R2's lower clients and for R0's middle client | docs/26 |
| Simulation | unit bench against the cycle model; protocol pair in two benches against the reference checker; workloads at 8x8, 16x16 and 64x64 against the functional references of L0 and L1; interconnect equivalence; historical regression | docs/18, docs/26, docs/27 |
| Synthesis (generic) | cost and gate-level depth of every new block and of the integration | docs/27, docs/19 |
| Analytical assumption | data independence of the ingress organisations for words wider than those proved; equal read latency of all banks (ordered issue); the two assumptions of every waiting bound | docs/18, docs/25, docs/26 |

## Findings

<!-- GEN:pe13_findings -->
- **Correctness.** 265 of 265 workload runs pass (reduced 219 of 219, target 26 of 26, held out 20 of 20); 13232968 L1 bytes compared with the functional reference, 0 wrong; 0 L0 words wrong; 0 contract-monitor violations. Unit bench 731 of 731 runs identical to the cycle model; protocol pair 100 of 100 pass with identical C++ and SV logs in 100.
- **Read policy and the matrix.** Relative to R0 on the same reduced-scale experiments, the mean matrix cycle count is 1.003 with R1, 0.9784 with R2 and 0.9788 with R3 at bound 16 (worst single experiment: 1.0466, 1.0321, 1.0321). Matrix-first policies help because a tile that waits for an operand word delays everything behind it, while a read-out that waits delays only its own stream.
- **Fairness.** Longest wait of a request for a bank in any reduced-scale run (matrix / vector / read-out, cycles): R0 1 / 9 / 1; R1 2 / 2 / 2; R2 0 / 16 / 32; R3 bound 16: 1 / 16 / 17. Only R1 and R3 have a proved bound; with R2 the workloads happened not to starve the read-out, and the screening's adversarial traffic does: 8 model points do not finish, all of them R2.
- **The bound of R3.** bound 4: matrix cycles 0.9882 of R0, longest read-out wait 5; bound 8: matrix cycles 0.9854 of R0, longest read-out wait 9; bound 16: matrix cycles 0.9788 of R0, longest read-out wait 17; bound 32: matrix cycles 0.9784 of R0, longest read-out wait 32. A small bound moves R3 towards round robin (the read-out is promoted often); from 16 on the matrix sees what it sees with static priority.
- **Ordered against tagged issue.** 13 of 14 reduced-scale experiments have the same total cycle count with either; mean total cycles relative to R0: ordered 0.9816, tagged 0.9824. Logic without payload at 64-byte words: ordered 98753 GE, tagged 159909 GE; control and metadata flip-flops 546 against 563. Strict stream order at the output means a word that arrives early waits in either organisation; the reorder buffer only moves where it waits.
- **Capacity of the response store.** Total cycles relative to R0, mean (worst): 8 words 1.0574 (1.39); 16 words 0.9816 (1.0281); 32 words 0.9799 (1.0281); 16 words and an egress FIFO of 16: 0.9818 (1.0298). The worst cases of the small store are the experiments with destination backpressure: the store is what keeps reading L0 while the destination is away.
- **Release of a result buffer.** Matrix cycles with release by completion against release by source release, candidate point: r16_b4_w3: 2611 against 2449 (tiles waited 721 against 542 cycles); r16_b8_w3: 1874 against 1874 (tiles waited 0 against 0 cycles); r8_fresh_post_b4: 548 against 548 (tiles waited 1 against 0 cycles).
- **Matrix first or read-out first is not a one-way question.** The levels of R3 are run-time inputs; with the same hardware, matrix cycles (matrix cycles waiting for L0; longest operand-read wait; cycles tiles waited for the read-out of the result buffer they reuse): r16_b4_w3: matrix first 2611 (189; 1; 721), matrix first with release by source 2449 (187; 1; 542), read-out first 2581 (236; 16; 0), read-out first with release by source 2581 (236; 16; 0); r16_b8_w3: matrix first 1874 (192; 0; 0), matrix first with release by source 1874 (192; 0; 0), read-out first 2101 (314; 8; 0), read-out first with release by source 2101 (314; 8; 0); r8_fresh_post_b4: matrix first 548 (44; 1; 1), matrix first with release by source 548 (44; 1; 0), read-out first 606 (125; 9; 0), read-out first with release by source 606 (125; 9; 0). Serving the read-out first makes the operand reader wait up to the bound, and can still finish the matrix sooner when tiles are waiting for a result buffer to be read out. Which level order is better depends on whether the store or the operand supply is the tile's critical dependency; this phase does not settle it.
- **Link widths.** Total cycles at 1, 2 and 4 words per cycle in both directions, candidate point: r16_b8_w3: 6275 / 3187 / 1890; r8_fresh_post_b4: 996 / 572 / 542. Narrowing only the egress link (into L0 at 4 words): r16_b8_w3: 2179 / 1898 / 1890; r8_fresh_post_b4: 580 / 548 / 542; only the ingress link: r16_b8_w3: 6251 / 3179 / 1890; r8_fresh_post_b4: 979 / 565 / 542.
- **L1 latency (model).** Total cycles at latencies of 1, 4, 8, 16, 32 cycles, candidate point: r16_b8_w3: 1890 / 1899 / 1911 / 1935 / 2237; r8_fresh_post_b4: 565 / 574 / 591 / 643 / 842.
- **Target scale (64x64, 64-byte words).** Mean matrix cycles relative to R0 on the four bases: R0 (existing policy), ordered 16: 1.0; R2 matrix first, ordered 16: 0.9712; R3 bound 16, ordered 16: 0.9719; R3 bound 16, tagged 16: 0.9719. Candidate point, `export_tiles`: t64_fresh_post2_b8: 3522 matrix cycles, 223.29 B/cycle into L0, 73.59 B/cycle out, longest read wait matrix / read-out 0 / 16; t64_split_post_b8: 4917 matrix cycles, 159.94 B/cycle into L0, 77.82 B/cycle out, longest read wait matrix / read-out 0 / 5; t64_b4_a: 5329 matrix cycles, 147.58 B/cycle into L0, 48.55 B/cycle out, longest read wait matrix / read-out 2 / 17; t64_b4_b: 7734 matrix cycles, 101.69 B/cycle into L0, 49.57 B/cycle out, longest read wait matrix / read-out 2 / 17.
- **Held-out workloads: the candidate is not better everywhere.** 20 of 20 runs pass. Candidate against R0, matrix cycles: mean 0.989; faster on 6 of 10 bases (best 0.8925), equal on 2, **slower on 2**: h64_split_post_b4 1.051 (9958 cycles against 9475); h16_resident_post_b4 1.1602 (8125 cycles against 7003). In both slower bases tiles wait for vector operations whose descriptors mark them as independent (not critical).
- **Diagnostic runs on the two slower held-out bases** (declared as diagnosis; nothing was chosen from them): h16_resident_post_b4, vector independent above read out: 7257 cycles; h16_resident_post_b4, all levels equal except matrix: 7257 cycles; h64_split_post_b4, vector independent above read out: 9958 cycles; h64_split_post_b4, all levels equal except matrix: 9958 cycles. Raising the independent vector level above the read-out recovers part of the difference on one base and nothing on the other. The rest is NOT explained by these runs. A likely cause, not verified: R0 lets the vector client go ahead of the matrix readers on every second contested grant, which no matrix-first order does, and in these bases the tiles wait for the vector client. R3 can only use a criticality hint that is set; these workloads do not set it for the operations their tiles wait for.
- **Timing risk (generic gate levels, not delays).** The read-out engine written in the form of `l0_dma` has a longest path of 110 NAND2 levels (bank grant to register: 102); `l0_dma` itself at the same size: 120. Restructured (the implementation): 62 levels, bank grant to register 47; logic without payload 101393 GE before and 98753 GE after. One bank's arbiter, request to select: R0 8, R1 11, R2 5, R3 51 levels (docs/19).
- **Formal.** 33 of 33 checks came out as expected: 24 with an inductive proof, 7 bounded only, 2 counterexamples shown on purpose. A against C by induction: established for 16_4, 16_4_w8, 32_4, 8_2. Seeded bugs: 10 of 10 refuted by a formal check, 9 detected by simulation (illegal response acceptance after reset: no simulation vehicle, formal only).
<!-- /GEN -->

## Historical regression

<!-- GEN:pe13_regression -->
| suite | runs | cycles as PE-0 | identical to PE-1.2 | harnesses identical | final-memory mismatches | monitor violations (historical gated sender only) | unexplained differences |
|---|---|---|---|---|---|---|---|
| baseline | 6 | 6 | 6 | 6 | 0 | 0 | 0 |
| regress | 90 | 90 | 90 | 90 | 0 | 293 | 0 |
| validate | 88 | 88 | 88 | 88 | 0 | 820 | 0 |
| pe_point | 2 | 2 | 2 | 2 | 0 | 0 | 0 |
<!-- /GEN -->

<!-- GEN:pe13_pe1_2_again -->
| PE-1.2 experiment, run again with its own tool | result |
|---|---|
| unit bench (tools/ingress_unit.py) | 340 unit runs (5 organisations, 6 geometries): 340 identical to the reference model with correct data, 0 not |
| CI subset of the reduced-scale points against the committed table (tools/ingress_dse.py ci) | 120 points, 0 differ from results/pe1_2/reduced.csv or fail [] |
| protocol scenarios on every organisation, rows identical to results/pe1_2/protocol.csv | 160 of 160 |
| formal set of PE-1.1 at the depth CI runs (formal/contracts.py --quick) | 2 of 2 checks pass, 8 of 8 seeded bugs detected |
| formal set of PE-1.2 at the depth CI runs (formal/contracts.py --set pe1_2 --quick) | 8 of 8 checks pass, 16 of 16 seeded bugs detected |
<!-- /GEN -->

The files under `results/pe0`, `results/pe1_1`, `results/pe1_2` and `results/aix_arch` are not changed by this phase
(`results/pe1_3/baseline.json`), no imported file is changed (provenance check), and no historical configuration or default is changed: the
new parameters are optional and default to the subsystem as it was.

## Differences from the plan (docs/23)

- **Illegal read-out descriptors are refused at acceptance** instead of completing in order with an error flag (docs/25 says why).
- **Workload classes 1 to 3 and 14** (no matrix; reset) run in the protocol pair, the unit bench and the formal harness, not in the workload
  harness, which needs tiles and cannot reset mid-run. Class 5 (matrix and read-out without transfers into L0) is not run apart.
- **Bounded depths are smaller than planned.** The direct A / C comparison and the read-out contract harness are expensive for the solver;
  the depths reached are in docs/18. The equivalence was instead proved by a compositional induction, and the reservation rule by induction.
- **The issue logic of the read-out engine was restructured** after its synthesis showed the depth of `l0_dma`'s form (docs/19). Both forms
  are in the RTL (`ASEL`); the implementation is the restructured one.
- **Experiments added after first results** (declared in `tools/pe1_3_dse.py`): the level-order runs on the candidate point, after a trace
  experiment with the levels turned round finished sooner than expected; and four diagnostic runs on two held-out bases
  (`heldout_diagnostic.csv`), to explain why the candidate is slower there. Nothing was chosen from the held-out or diagnostic runs.
- **A held-out base whose link was wider than the candidate's port** runs at the port width (four words per cycle).
- **Defects found in existing code:** the PE-1.2 lane buffer wrapped its one-bit lane pointers wrongly with exactly one lane (never built in
  PE-1.2; fixed, PE-1.2 results unchanged). Nothing else in historical code was touched.

## Open items and unresolved risks

See docs/27 ("unresolved risks") and docs/11. In short: L1 is a model; no timing result; the matrix workloads with the read-out engine run
in C++ only; order and completion are not proved for all states; the A / C equivalence is proved for narrow words; `l0_dma` keeps its long
issue path; the manual 64x64 CI job has still never been run on CI (64x64 runs are local).

## Reproduction and CI

Waveforms: the trace step writes FST waveforms for two workload experiments and one protocol scenario
(`results/pe1_3/traces/*/waveform.fst`, `traces/protocol_reset_during_transfers.fst`). As in the earlier phases, `*.fst` files are not
committed (`.gitignore`); `python3 tools/pe1_3.py traces` regenerates them, and the Perfetto timelines, counters and per-cycle files of
every trace experiment are committed.

`results/pe1_3/reproduce.sh` or `make pe1_3` (long: formal checks with solver budgets of up to 25 minutes each, 64x64 builds, the 186
historical runs). `make pe1_3-quick` is what CI runs in its job "PE-1.3 bidirectional DMA"; the formal quick set and a synthesis smoke run in
the job "synthesis smoke and formal checks". The CI result of the results commit is recorded in `results/pe1_3/ci_status.json` by a
follow-up commit (criterion 17).
