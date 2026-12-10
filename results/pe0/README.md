# results/pe0

What PE-0 produced. Everything here is written by a tool from a run; `make docs` copies the numbers into the documents.

| Path | Content | Written by |
|---|---|---|
| `<experiment>/` | artifact set of one RTL simulation (docs/07): config, manifest, summary, counters, tile metrics, events, Perfetto trace, log | `tools/experiment.py`, `make profile` |
| `experiments.json` | the experiments above in one table | `tools/profile_set.py` |
| `reproduction/` | per-run tables of the suites in both harnesses, the unchanged aix-arch flow against its records, summary | `tools/reproduce.py`, `make reproduce` |
| `benchmark/` | host simulation speed of the two harnesses | `tools/benchmark.py`, `make benchmark` |
| `synthesis/` | generic-gate synthesis results | `synth/run.py`, `make synth-all` |
| `formal/` | formal results | `formal/run.py`, `make formal-full` |

Evidence classes: experiments and reproduction RTL-SIMULATED; synthesis SYNTHESIZED (generic gates, not a technology); formal
FORMALLY-VERIFIED where stated. `results/aix_arch/` (one level up) holds the imported records of aix-arch, the expected values.

## Experiments

<!-- GEN:experiments_table -->
| experiment | result | cycles | recorded by aix-arch | tiles | useful MACs | matrix utilization | mean tile latency (cycles) | L0 read bytes | L0 write bytes | DMA bytes / cycle | result FIFO max rows |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `results/pe0/full_fresh_unary_w1/` | PASS | 517 | 517 | 14 | 14,336 | 0.43327 | 35.214 | 10,752 | 14,336 | 13.8646 | 1 |
| `results/pe0/split_independent_binary_w2/` | PASS | 715 | 715 | 20 | 10,240 | 0.22378 | 31 | 12,800 | 12,800 | 10.74126 | 1 |
| `results/pe0/split_shared_operand_w3/` | PASS | 310 | 310 | 20 | 9,600 | 0.48387 | 33.65 | 5,600 | 8,192 | 9.90968 | 1 |
| `results/pe0/full_resident_fill_w3/` | PASS | 395 | 395 | 16 | 14,336 | 0.56709 | 45.25 | 4,320 | 11,744 | 10.93671 | 4 |
| `results/pe0/full_resident_a_eight_banks_w2/` | PASS | 318 | 318 | 14 | 10,752 | 0.5283 | 37.357 | 4,416 | 7,296 | 9.25786 | 1 |
| `results/pe0/dependency_chain_w3/` | PASS | 612 | 612 | 10 | 5,120 | 0.13072 | 27 | 3,568 | 3,824 | 0.62745 | 1 |
| `results/pe0/dependency_chain_read_latency_2_link/` | PASS | 689 | 689 | 10 | 5,120 | 0.11611 | 27 | 4,720 | 4,976 | 2.22932 | 1 |
| `results/pe0/full_fresh_injected_stalls_w3/` | PASS | 550 | 550 | 14 | 14,336 | 0.40727 | 47.143 | 10,752 | 14,336 | 13.03273 | 2 |
| `results/pe0/full_fresh_width_limited_link_w2/` | PASS | 541 | 541 | 14 | 14,336 | 0.41405 | 35 | 10,752 | 14,336 | 13.24954 | 1 |
| `results/pe0/split_bursty_link_credits_w2/` | PASS | 1,148 | 1,148 | 20 | 10,240 | 0.13937 | 31 | 12,800 | 12,800 | 6.6899 | 1 |
| `results/pe0/irregular_tiles_gated_link_w3/` | PASS | 802 | 802 | 12 | 1,648 | 0.03211 | 18.667 | 5,296 | 4,184 | 3.83042 | 1 |
| `results/pe0/special_values_w2/` | PASS | 343 | 343 | 12 | 2,918 | 0.13293 | 22.083 | 6,504 | 8,472 | 10.54227 | 1 |
| `results/pe0/full_fresh_bursty_link_w0/` | PASS | 659 | 659 | 14 | 14,336 | 0.33991 | 35.857 | 7,168 | 15,872 | 10.87709 | 1 |
| `results/pe0/baseline_16x16_full_fresh_binary_d128/` | PASS | 4,385 | 4,385 | 48 | 393,216 | 0.35029 | 67 | 196,608 | 196,608 | 22.41824 | 1 |
| `results/pe0/baseline_16x16_full_fresh_binary_d256/` | PASS | 6,227 | 6,227 | 48 | 393,216 | 0.24667 | 67.333 | 196,608 | 196,608 | 15.78674 | 1 |

Evidence class: RTL-SIMULATED (C++ harness). Each directory holds config.yaml, manifest.json, summary.json, counters.json, tile_metrics.csv, events.jsonl.gz, perfetto.json and simulation.log.
<!-- /GEN -->
