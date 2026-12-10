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
_not run yet_
<!-- /GEN -->
