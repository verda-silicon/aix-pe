# 20. PE-1.1 engineering closure

Entry point: `make pe1_1` (`python3 tools/pe1_1.py all`); every step runs tests or simulations and writes `results/pe1_1/`.
Results at a glance: `results/pe1_1/analysis.md`, `report.html`, `summary.json`.

## Acceptance

<!-- GEN:pe11_acceptance -->
| # | Criterion | Evidence | Status |
|---|---|---|---|
| 1 | The PE-0 baseline is preserved and identifiable | annotated tag pe0-baseline -> 0ef323f9bb40; PE-0 results, imported RTL and historical configurations unchanged since the tag | **met** |
| 2 | The operand feeder synthesis failure is resolved and independently regression-tested | 4 of 4 feeder jobs synthesize; cause: synthesis parameter rewriting, no RTL change; 21 other jobs give the counts of PE-0 | **met** |
| 3 | The Verilator stimulus discrepancy is investigated and a deterministic stimulus mechanism is established | cause confirmed by experiment under both versions; tb_fwd_det.sv identical under both, same applied-stimulus hash | **met** |
| 4 | Remaining cross-version verification limitations are explicitly documented | docs/20, docs/18 | **met** |
| 5 | Memory addressing and bank mapping are precisely specified and executable | spec/memory_contract.yaml; Python, C++ and SystemVerilog agree on common vectors (tests/protocol/test_address_mapping.py) | **met** |
| 6 | DMA descriptor, transaction, and completion semantics are documented | spec/dma_descriptor.yaml, docs/16 | **met** |
| 7 | Ready/valid and memory visibility contracts are executable | monitors in rtl/interfaces bound in the simulation top; reference checker model/reference/memory_contract.py | **met** |
| 8 | Representative protocol tests pass | proto: 16 of 16 scenarios, 16 with identical C++ and SV logs; proto_b8: 16 of 16 scenarios, 16 with identical C++ and SV logs | **met** |
| 9 | Required formal properties pass under documented assumptions | 13 of 13 checks pass bounded model checking; induction: 8 established, 2 not established (the two new harnesses); 15 of 15 seeded bugs detected | **met** |
| 10 | Existing mandatory functional regressions pass | baseline 6 of 6; regress 90 of 90; validate 88 of 88; pe_point 2 of 2 | **met** |
| 11 | Historical cycle behavior is preserved under equivalent stimulus, or differences are fully explained | 186 of 186 runs have the cycles of PE-0; 0 unexplained differences | **met** |
| 12 | Critical-path attribution results are generated from actual synthesis | 14 modules and subsystems analysed | **met** |
| 13 | Raw profiling artifacts are generated from actual simulation | 10 experiments under results/pe1_1/ | **met** |
| 14 | Required CI jobs pass | CI run 48686455292 on commit `93aeec10a944`: success; 6 of 6 jobs passed (1 manual job skipped) | **met** |
| 15 | PE-1.2 has a concrete, bounded experimental plan | docs/21 | **met** |
<!-- /GEN -->

## The baseline every comparison refers to

<!-- GEN:pe11_baseline -->
| Item | Value |
|---|---|
| Tag | `pe0-baseline` (tag object) -> `0ef323f9bb40dfaa3c26fea5b1be406af7a636c7` |
| Source of the imported files | https://github.com/verda-silicon/aix-arch `7d3cf502a591`, 177 files |
| C++ versus SV differential runs (PE-0) | 186 of 186 |
| Recorded cycle counts reproduced (PE-0) | 184 of 184 |
| Target-scale 64x64 runs (PE-0) | 22 |
| Experiments with raw profiling artifacts (PE-0) | 15 under `results/pe0/` |
| PE-0 tools | verilator: Verilator 5.054 2026-11-01 rev vUNKNOWN-built20261101; cxx: Apple clang version 14.0.3 (clang-1403.0.22.14.1); cmake: cmake version 4.5.1; python: 3.11.4 |
| PE-0 CI | CI run 48653791398 on commit `208df9d75cc4`: success; 5 of 5 jobs passed (1 manual job skipped) |
| PE-0 evidence (`results/pe0`, `results/aix_arch`) since the tag | unchanged |
| Imported RTL and benches since the tag | unchanged |
| Configurations that existed at the tag | unchanged: `baseline.yaml` `6f86db5550`, `baseline_target.yaml` `a47209b483`, `dev.yaml` `ab2fdfc65e`, `pe.yaml` `5c042eea5d`, `schema.yaml` `37c8ad65aa` |
| Workload hashes | 15 committed workloads, SHA-256 in `results/pe1_1/baseline.json` and `tests/workloads/index.json` |
<!-- /GEN -->

Since the tag, no imported RTL module, no imported bench, no historical configuration and nothing under `results/pe0` or
`results/aix_arch` has changed (`results/pe1_1/baseline.json` lists every changed path by category). `rtl/matrix_subsystem_top.sv`
gained the monitor block under `PE_PROTOCOL_MONITORS` (simulation only; a build without the define is the PE-0 module).
`aix-arch` was not modified.

## Closure A: operand feeder synthesis

**Root cause: synthesis parameter rewriting. Not the RTL, not unsupported syntax, not elaboration.** PE-0's synthesis script applied
a job's parameters the way aix-arch does, by rewriting parameter defaults in a copy of the source with a regular expression that
replaces only the *first token* of a default. `mx_feed.v` declares `parameter AW = (BW < KMAX) ? BW : KMAX`; with `AW: 16` the copy
read `parameter AW = 16 < KMAX) ? BW : KMAX` - the reported "unexpected '?'" at line 33. The failure was reproduced before anything
was changed.

**Correction (in `synth/run.py`, no RTL change):** parameters are applied by replacing the *whole* default expression, up to the
comma or parenthesis that ends the declaration; a parameter that no source of the job declares is now an error. That second check
found one more defect of the same family: the YAML key `NO` of the ingress jobs was read as the boolean *false* and silently never
applied (harmless there: the default has the same value). The flow itself is still `run()` of aix-arch.

Was anything else silently mis-parameterised by the old rewriting (a default such as `A + 1` would have become `16 + 1` without an
error)? Every job of PE-0 was re-run with the corrected handling: the counts are identical (last column of the synthesis table below).

<!-- GEN:pe11_feeder -->
| job | configuration | PE-0 status | PE-1.1 status | NAND2 | inverters | flip-flops | NAND2 levels | GE range | storage bits (register file) | runtime s |
|---|---|---|---|---|---|---|---|---|---|---|
| `mx_feed_8x8` | operand feeder at 8x8, KMAX 16 | failed: x_feed.v:33: ERROR: syntax error, unexpected '?', expecting '(' or ';' | ok | 21 | 20 | 0 | 8 | 21 - 34 | 0 | 0.1 |
| `mx_feed_8x8_staged` | operand feeder at 8x8 with B-row staging (four rows per beat, two written per cycle): a phase-5.2.2 configuration, not one of the validated L0 points, which have no staging | not in PE-0 | ok | 863 | 67 | 266 | 19 | 1,764 - 2,371 | 256 | 0.3 |
| `mx_feed_16x16` | operand feeder of the 16x16 baseline point (KMAX 128, 64 B/cycle) | not in PE-0 | ok | 30 | 29 | 0 | 14 | 31 - 49 | 0 | 0.1 |
| `mx_feed_64x64` | operand feeder at the target: 64x64, KMAX 128, 256 B/cycle | not in PE-0 | ok | 30 | 29 | 0 | 14 | 31 - 49 | 0 | 0.2 |
<!-- /GEN -->

In the validated configurations (`PF = BWR`: no B-row staging) the feeder is routing: its operand data are wires from the load port to
the buffer write ports, and what is left is the write-enable and index logic - a few dozen gates, no flip-flops, at every array size.
A phase-5.2.2 configuration with staging (`mx_feed_8x8_staged`) is included to show the module with its registers. Remaining
scalability limits are those of the flow, not of the feeder: the engine and the subsystem are synthesized at 8x8 only (docs/19).

Validation of the correction: lint unchanged and clean; feeder regression of phase 5.2.2 and every later suite pass through the
unchanged harness (PE-0 record) and the 186-run regression of this phase (below) - the RTL was not touched, so these confirm only
that nothing else moved; the independent Yosys synthesis is the table above.

## Closure B: deterministic test stimulus

**Reproduced under both versions** (5.054 on the host, 5.020 - the CI version - in a container, `tools/docker/verilator-5.020.Dockerfile`),
and **the cause was found by experiment; the suspicion recorded in PE-0 was wrong.**

<!-- GEN:pe11_fwd -->
| Metric | Original 5.020 | Original 5.054 | Corrected 5.020 | Corrected 5.054 |
|---|---|---|---|---|
| Tests passed | 300 (PASS) | 300 (PASS) | 300 (PASS) | 300 (PASS) |
| Errors | 0 | 0 | 0 | 0 |
| Processed rows | 3,431 | 3,407 | 3,451 | 3,451 |
| Stall cycles | 12,301 | 11,887 | 10,679 | 10,679 |
| Cycles | 16,858 | 16,434 | 15,269 | 15,269 |
| Seeded bugs detected | 4 of 4 | 4 of 4 | 4 of 4 | 4 of 4 |
| Stimulus hash | n/a: drawn by a function with a side effect; differs with the simulator | n/a: drawn by a function with a side effect; differs with the simulator | `1f8688e53f8691cd` (stream `0a53d5b112e9`) | `1f8688e53f8691cd` (stream `0a53d5b112e9`) |

Diagnostic copies of the original bench (rows / stall cycles / calls of the random function):

| variant | Verilator 5.020 | Verilator 5.054 |
|---|---|---|
| tb_fwd.sv unchanged, calls of `rnd()` counted | 3,431 / 12,301 / 317,895 | 3,407 / 11,887 / 90,729 |
| `rnd()` calls in `&&` / `?:` operands made explicit, short-circuit as IEEE 1800 says | 3,431 / 12,301 / 317,895 | 3,407 / 11,887 / 90,729 |
| the same, every operand evaluated | 3,489 / 13,441 / 384,503 | 3,300 / 10,966 / 136,690 |
| only the expression of `case (rnd() % 12)` evaluated once, into a variable | 3,407 / 11,887 / 90,729 | 3,407 / 11,887 / 90,729 |

Original differs between the versions: True. Corrected identical between the versions (FIFO of 4 and of 16): True. `case_once` identical between the versions: True.
<!-- /GEN -->

Reading of the diagnostic table:

- `lrm` equals the unchanged bench under **both** versions: the calls of `rnd()` inside `&&` and `?:` operands are evaluated exactly as
  IEEE 1800 short-circuit semantics say by both. They are **not** the cause (PE-0 suspected them).
- Under 5.020 the random function is called several times as often as under 5.054. With only the expression of
  `case (rnd() % 12)` in `rnd_row()` evaluated once into a variable (`case_once`), 5.020 gives exactly the 5.054 numbers.
  **Verilator 5.020 evaluates a case expression with a side effect once per case item it is compared with; 5.054 evaluates it once.**
  The 5.054 behaviour is the one the standard prescribes; the phase-4 records were made with it.

Correction: the original `sim/sv/fwd/tb_fwd.sv` is **kept unchanged** as historical evidence (its statistics under 5.054 are the
aix-arch record and stay so; under 5.020 it passes with other statistics, as in PE-0's CI). `sim/sv/fwd/tb_fwd_det.sv` is new:

| Requirement | How |
|---|---|
| Identical stimulus for identical workload and seed | the stream is generated by `tools/fwd_stimulus.py` and read from files |
| Explicit generator state | SplitMix64 implemented in the tool (no library generator: no dependence on a Python or numpy version) |
| Stable transaction ordering, reproducible backpressure | exactly one draw is consumed per clock cycle, whatever the DUT does; rows are indexed by test, stream and row number |
| No dependence on simulator-specific expression evaluation | no function with a side effect is called anywhere in the bench; every decision is a plain expression of the draw |
| Machine-readable stimulus hashes | SHA-256 of each stream file and of the stream in `stimulus.json`; the bench prints a hash of every input value it applied in every cycle |

The corrected bench is a **new stimulus**: its row and stall counts are not comparable with those of `tb_fwd.sv` and replace none of
them. Both benches detect all four seeded bugs of the phase-4 regression under both versions.

Remaining cross-version limitations:

- `tb_fwd.sv` itself still differs between the versions and will with any simulator that evaluates that case expression differently.
  CI (5.020) therefore still requires the phase-4 suites to pass without requiring equality with the 5.054 records.
- Only `tb_fwd.sv` has this construct among the imported benches (the others draw from functions with side effects too, but not inside
  a case expression); they give identical results under both versions (PE-0 CI). They were not rewritten.
- A third simulator was not tried. The 5.020 runs are in a Linux container on the same host, not on separate hardware.

## Closure C: critical-path attribution

Tool, method, results and the timing-risk register: docs/19. No pipeline stage was inserted.

## Regression against the baseline

Equivalent stimulus: the workloads are regenerated from the same seeds by the unchanged generator (the committed workload hashes are
in the baseline record). Both harnesses, contract monitors on.

<!-- GEN:pe11_regression -->
| suite | runs | cycles equal to PE-0 (both harnesses) | C++ = SV in every output | final memory mismatches | transfers seen by the contract monitors | monitor violations | runs where the only violation is the historical gated sender (CT4) | unexplained differences |
|---|---|---|---|---|---|---|---|---|
| baseline | 6 | 6 of 6 | 6 of 6 | 0 | 389,136 | 0 | 0 | 0 |
| regress | 90 | 90 of 90 | 90 of 90 | 0 | 390,163 | 293 | 8 | 0 |
| validate | 88 | 88 of 88 | 88 of 88 | 0 | 4,124,647 | 820 | 7 | 0 |
| pe_point | 2 | 2 of 2 | 2 of 2 | 0 | 202,008 | 0 | 0 | 0 |

Per run: `results/pe1_1/regression.csv` (before = `results/pe0/reproduction/*.csv` at the tag; the stimulus is unchanged). Evidence: RTL-SIMULATED.
<!-- /GEN -->

No cycle count, counter or memory content changed; nothing in this phase touches the simulated hardware. One contract finding is
reported rather than hidden: the historical gated sender (docs/15). One tooling defect of the imported generator was found and worked
around outside it: prepared from scratch, two experiment suites cannot be generated in one process (the generator keeps state between
families); each suite is now prepared in a process of its own.

## Synthesis

<!-- GEN:pe11_synth -->
| job | PE-0 | PE-1.1 | NAND2 | inverters | flip-flops | NAND2 levels | GE range | payload storage bits SRAM / register file | control flip-flops | GE without storage | inferred memory bits | interface bits in / out | runtime s | counts as in PE-0 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `l0_warb_c3` | ok | ok | 133 | 124 | 24 | 28 | 243 - 348 | 0 / 0 | 24 | 243 - 348 | 0 | 12 / 27 | 0.2 | yes |
| `l0_warb_c3_b16` | ok | ok | 310 | 214 | 24 | 55 | 391 - 585 | 0 / 0 | 24 | 391 - 585 | 0 | 12 / 27 | 0.2 | yes |
| `l0_warb_c3_b16_a5` | ok | ok | 239 | 158 | 15 | 52 | 283 - 427 | 0 / 0 | 15 | 283 - 427 | 0 | 12 / 18 | 0.2 | yes |
| `l0_warb_c4` | ok | ok | 189 | 173 | 32 | 36 | 335 - 481 | 0 / 0 | 32 | 335 - 481 | 0 | 15 / 36 | 0.2 | yes |
| `l0_warb_c4_b16` | ok | ok | 456 | 288 | 32 | 75 | 550 - 825 | 0 / 0 | 32 | 550 - 825 | 0 | 15 / 36 | 0.3 | yes |
| `l0_warb_c4_b16_a5` | ok | ok | 324 | 188 | 20 | 65 | 371 - 560 | 0 / 0 | 20 | 371 - 560 | 0 | 15 / 24 | 0.3 | yes |
| `l0_ingress_q16_i4` | ok | ok | 137,562 | 15,131 | 8,205 | 38 | 129,235 - 192,827 | 0 / 8,192 | 13 | 92,371 - 147,771 | 8,192 | 2,059 / 2,064 | 6.2 | yes |
| `l0_ingress_q16_i1` | ok | ok | 63,628 | 7,498 | 8,205 | 23 | 79,830 - 113,779 | 0 / 8,192 | 13 | 42,966 - 68,723 | 8,192 | 519 / 2,062 | 4.7 | yes |
| `l0_banked_b4x64_w0` | ok | ok | 162,423 | 40,090 | 10,332 | 75 | 164,796 - 246,109 | 8,192 / 0 | 2,140 | 127,932 - 201,053 | 8,192 | 7,061 / 5,230 | 100.6 | yes |
| `l0_banked_b4x64_w3` | ok | ok | 164,254 | 51,083 | 10,428 | 118 | 170,976 - 255,834 | 8,192 / 0 | 2,236 | 134,112 - 210,778 | 8,192 | 7,061 / 5,230 | 100.4 | yes |
| `mx_cell` | ok | ok | 1,716 | 640 | 91 | 162 | 1,750 - 2,645 | 0 / 0 | 91 | 1,750 - 2,645 | 0 | 43 / 91 | 0.5 | yes |
| `win2f32` | ok | ok | 2,093 | 810 | 0 | 272 | 1,647 - 2,636 | 0 / 0 | 0 | 1,647 - 2,636 | 0 | 62 / 32 | 1.0 | yes |
| `drain_fwd_c16` | ok | ok | 8,689 | 5,559 | 2,606 | 68 | 19,485 - 26,747 | 0 / 2,048 | 558 | 10,269 - 15,483 | 0 | 1,050 / 527 | 1.6 | yes |
| `l0_reader` | ok | ok | 98,785 | 26,903 | 4,480 | 81 | 93,166 - 141,450 | 0 / 0 | 4,480 | 93,166 - 141,450 | 4,374 | 761 / 618 | 11.8 | yes |
| `l0_wback_c16` | ok | ok | 2,383 | 1,076 | 772 | 49 | 5,414 - 7,350 | 0 / 0 | 772 | 5,414 - 7,350 | 0 | 587 / 627 | 0.8 | yes |
| `l0_dma` | ok | ok | 4,169 | 843 | 675 | 112 | 5,996 - 8,446 | 0 / 0 | 675 | 5,996 - 8,446 | 0 | 560 / 626 | 0.9 | yes |
| `l0_vsyn` | ok | ok | 106,871 | 28,355 | 5,677 | 81 | 104,215 - 157,092 | 0 / 0 | 5,677 | 104,215 - 157,092 | 4,230 | 770 / 733 | 13.8 | yes |
| `sem_engine` | ok | ok | 23,752 | 10,145 | 358 | 240 | 20,704 - 32,518 | 0 / 0 | 358 | 20,704 - 32,518 | 0 | 253 / 28 | 647.6 | yes |
| `mx_feed_8x8` | failed: x_feed.v:33: ERROR: syntax error | ok | 21 | 20 | 0 | 8 | 21 - 34 | 0 / 0 | 0 | 21 - 34 | 0 | 277 / 817 | 0.1 | - |
| `mx_feed_8x8_staged` | not in PE-0 | ok | 863 | 67 | 266 | 19 | 1,764 - 2,371 | 0 / 256 | 10 | 612 - 963 | 0 | 534 / 817 | 0.3 | - |
| `mx_feed_16x16` | not in PE-0 | ok | 30 | 29 | 0 | 14 | 31 - 49 | 0 / 0 | 0 | 31 - 49 | 0 | 540 / 1,602 | 0.1 | - |
| `mx_feed_64x64` | not in PE-0 | ok | 30 | 29 | 0 | 14 | 31 - 49 | 0 / 0 | 0 | 31 - 49 | 0 | 2,075 / 6,211 | 0.2 | - |
| `mx_stream_8x8` | ok | ok | 217,518 | 81,448 | 21,336 | 366 | 266,067 - 389,436 | 0 / 14,592 | 6,744 | 200,403 - 309,180 | 15,232 | 604 / 555 | 48.3 | yes |
| `mx_stream_8x8_phase51` | ok | ok | 215,521 | 78,578 | 21,318 | 364 | 263,536 - 385,417 | 0 / 14,592 | 6,726 | 197,872 - 305,161 | 15,488 | 334 / 286 | 48.9 | yes |
| `matrix_subsystem_8x8` | ok | ok | 386,019 | 126,979 | 32,391 | 307 | 440,194 - 649,245 | 2,048 / 15,616 | 14,727 | 360,706 - 552,093 | 22,702 | 1,143 / 2,680 | 179.3 | yes |

Evidence: SYNTHESIZED to generic gates. Not an area, a power or a timing of any technology. The contract monitors are in no job.
<!-- /GEN -->

## Raw profiling artifacts

<!-- GEN:pe11_experiments -->
| experiment | what | kind | result | cycles | cycles in PE-0 | DMA descriptors | monitor violations |
|---|---|---|---|---|---|---|---|
| `results/pe1_1/trace1_continuous_dma_transfer/` | 1. Continuous DMA transfer | protocol scenario | PASS | 23 | - | 1 of 1 | 0 |
| `results/pe1_1/trace2_width_limited_burst_with_backpressure/` | 2. Width-limited burst with backpressure (a gated link into a small ingress buffer) | workload | PASS | 802 | 802 | 24 | 24 (link_to_ingress_producer: the historical gated sender, docs/15) |
| `results/pe1_1/trace3_concurrent_refill_and_matrix_execution/` | 3. Concurrent DMA refill and matrix execution | workload | PASS | 541 | 541 | 28 | 0 |
| `results/pe1_1/trace4_concurrent_refill_and_result_writeback/` | 4. Concurrent refill and result writeback (and vector fill traffic) | workload | PASS | 659 | 659 | 28 | 0 |
| `results/pe1_1/trace5_dependent_operation_waiting_for_dma/` | 5. Dependent matrix operations waiting for DMA completion | workload | PASS | 1,148 | 1,148 | 40 | 0 |
| `results/pe1_1/trace5b_dependent_consumer_release_protocol/` | 5b. The same dependency at the protocol level (a consumer released by the completion) | protocol scenario | PASS | 72 | - | 2 of 2 | 0 |
| `results/pe1_1/trace6_w3_arbitration_sustained_contention/` | 6. W3 arbitration under sustained contention | workload | PASS | 395 | 395 | 17 | 0 |
| `results/pe1_1/trace7_reset_recovery/` | 7. Reset during an active transfer, and recovery | protocol scenario | PASS | 45 | - | 2 of 4 | 0 |
| `results/pe1_1/baseline_16x16_d256/` | The 16x16 baseline workload of phase 5.2.4e.1 (abstract link; historical reproduction) | workload | PASS | 6,227 | 6,227 | 96 | 0 |
| `results/pe1_1/target_64x64_pe_point_split/` | Target scale: 64x64 SPLIT with unary post-processing on config/pe.yaml (eight banks, W3) | workload | PASS | 3,522 | - | 64 | 0 |

Each directory: manifest.json, config.yaml, summary.json, counters.json, transactions.jsonl.gz, events.jsonl.gz, tile_metrics.csv, perfetto.json, simulation.log; waveform.fst for the reset and dependency scenarios when generated locally (not committed).
<!-- /GEN -->

Perfetto tracks added in this phase (docs/07 lists the PE-0 ones): DMA descriptor acceptance, descriptor waiting for the engine, beat
acceptance, destination write commit, descriptor completion, dependency release, backpressure (link, DMA lanes, result path, result
FIFO), and the contract monitors' violation count. Protocol scenarios have their own trace built from the transaction log
(acceptance, request to last commit, per-bank grants, ingress occupancy, completion, reset, collisions). Nothing is drawn that the
simulation did not observe; the "protocol violations" track of a clean run is a single zero.

## What remains open

- Induction for the two new formal harnesses; formal coverage of the writer, the readers and the interconnect (docs/18).
- No error signalling on any memory interface; no completion identifiers (docs/15, 16).
- L1, the egress direction and the external address space are specification only.
- The dependency-release logic is behavioural; its rule is checked in simulation only.
- Critical-path attribution is at reduced scale and on generic gates (docs/19).
