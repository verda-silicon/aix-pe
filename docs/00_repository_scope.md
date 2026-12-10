# 00. Repository scope

`aix-pe` is the implementation, simulation, verification, profiling and synthesis repository of the AIX v2 Processing Element (PE).

| Repository | Role |
|---|---|
| `verda-silicon/aix-arch` | architecture research: specifications, analytical models, system-level design space exploration, workload analysis, architecture decisions. It stays the place where architecture is decided. Nothing here modifies it. |
| `verda-silicon/aix-pe` (this) | the PE as hardware: RTL, its simulation harnesses, the reference and cycle models needed to check it, formal checks, synthesis, reproducible results. |

## What phase PE-0 is

Infrastructure and baseline reproduction. The validated RTL of aix-arch phase 5.2.4e.1 was imported without change, a standalone C++
simulation harness was built beside the existing SystemVerilog flow, and the existing results were reproduced in both. PE-0 changes no
microarchitecture, optimizes nothing, and decides no architecture parameter.

PE-0 does **not** contain recursive self-improvement, autonomous optimization loops, multi-agent orchestration or AI-driven design
search, and no infrastructure for them.

## Source of everything imported

<!-- GEN:source_commit -->
`7d3cf502a5919f8ba50bd1537a9d93cef6b45113` (2026-12-09T14:12:21-08:00) of https://github.com/verda-silicon/aix-arch
<!-- /GEN -->

## Layout

```text
config/            the one place hardware parameters live: baseline.yaml, baseline_target.yaml, dev.yaml, pe.yaml, schema.yaml
rtl/               synthesizable RTL (and the behavioural SRAM bank model)
  matrix_subsystem_top.sv   NEW: the matrix / L0 subsystem as one module (wiring only)
  pe_top.v                  the phase-4 minimum PE (serialized engine + semaphore engine + queues), unchanged
  matrix/  memory/  dma/  vector/  epilogue/  control/        imported modules, unchanged
  files.f  files_p4.f       source lists of the two tops
sim/
  cpp/pe_sim.cpp   NEW: the C++ Verilator harness (primary simulation flow)
  include/         bit access to Verilator ports, a JSON reader
  sv/              the SystemVerilog benches of aix-arch, unchanged (reference flow)
  profiling/       counter catalog, artifact generation (Perfetto, tile metrics, events)
model/
  reference/       numerics.py (bit-accurate datapath model, unchanged) + pe_ref.py (functional reference for a workload)
  cycle/           the cycle models of aix-arch, unchanged + pe_cycle.py (adapter)
tests/
  unit/  integration/      pytest
  regression/aix_arch/     the regression and experiment harness of aix-arch, unchanged
  workloads/               fifteen committed workloads (format aix-pe-workload v1)
formal/            the two formal scripts of aix-arch, unchanged + run.py
synth/             Yosys framework: run.py, modules.yaml; aix_arch_synth.py (the generic flow of aix-arch, unchanged)
tools/             migrate.py, gen_params.py, workload.py, suites.py, pe_run.py, experiment.py, reproduce.py, benchmark.py, report.py, lint.py
provenance/        manifest.json: every imported file with its source path and SHA-256
legacy/            a view of this repository under the aix-arch paths (symbolic links only), through which the unchanged harness runs
results/aix_arch/  result records of aix-arch (the expected values); results/pe0/ what PE-0 produced
docs/              these documents
```

`rtl/noc/` and `rtl/common/` of the proposed layout do not exist: there is no NoC RTL and no shared package to put there, and empty
placeholders are not created. `benchmarks/` is `tools/benchmark.py` with its output in `results/pe0/benchmark/`; `sim/memory/` is the
behavioural bank `rtl/memory/l0_bank.v` (it is instantiated by synthesizable RTL, so it stays with it).

## Evidence classes

Every result in this repository carries one of: **RTL-SIMULATED**, **CYCLE-SIMULATED**, **FUNCTIONAL-SIMULATED**, **SYNTHESIZED**
(method named), **FORMALLY-VERIFIED** (proof and assumptions named), **ANALYTICAL**, **ASSUMPTION**, **PROPOSED**. They are not
combined: a cycle count from RTL is not extended by a model, a gate count is not called an area.
