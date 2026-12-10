# aix-pe

Implementation, simulation, verification, profiling and synthesis of the AIX v2 Processing Element (PE).
Architecture research stays in `verda-silicon/aix-arch`; this repository starts from its validated RTL.

**Status: phase PE-0** - repository bootstrap and baseline reproduction. No microarchitecture was changed. There is no complete PE
here: there is the matrix / L0 subsystem of aix-arch phase 5.2.4e.1 (`rtl/matrix_subsystem_top.sv`) and the phase-4 minimum PE
(`rtl/pe_top.v`), each validated in simulation, not integrated with each other. L1, a vector unit, a programmable epilogue, a command
processor and a NoC port do not exist ([docs/11](docs/11_known_limitations.md)).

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
make docs            # regenerate the tables of the documents from results/
```

## Tools

<!-- GEN:tool_versions -->
| tool | version |
|---|---|
| Verilator | >= 5.020 (CI: 5.020; results here: ?) |
| C++ compiler | C++17 (results here: ?) |
| CMake | >= 3.16 (results here: ?) |
| Python | >= 3.10 with numpy, pyyaml, pytest (results here: ?) |
| Yosys | results here: Yosys 0.71+post (git sha1 5628c13240f670b97aaaca3d47940c4afb8ff572, Release, AppleClang clang++ 21.0.0.21000401) |
| Yosys-SMTBMC | the one shipped with that Yosys |
| Z3 | results here: Z3 version 5.5.0 - 64 bit |
<!-- /GEN -->

## What PE-0 established

<!-- GEN:comparisons_table -->
_not run yet_
<!-- /GEN -->

<!-- GEN:suites_summary -->
_not run yet_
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

This repository is private.
