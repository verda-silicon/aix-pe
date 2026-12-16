# 05. Simulation framework

## Three layers, one workload description

```text
                           tests/workloads/*.json.gz, build/workloads/<suite>/*.json     (format aix-pe-workload v1, docs/06)
                                                   |
        +------------------------------------------+-------------------------------------------+
        |                                          |                                           |
 Layer 1 FUNCTIONAL REFERENCE              Layer 2 CYCLE-LEVEL MODEL                  Layer 3 VERILATED RTL
 model/reference/pe_ref.py                 model/cycle/pe_cycle.py                    two harnesses, same RTL
 + numerics.py (unchanged)                 + p522_model.py ... (unchanged)
 numerical results, memory contents        tile latency, arbitration, DMA             +- sim/cpp/pe_sim.cpp        (C++, primary)
 no time                                   scheduling, stalls; no data                |    rtl/matrix_subsystem_top.sv
        |                                          |                                  +- sim/sv/mx/tb_mxs.sv       (SV, reference)
        |  expected rows, final memory             |  cycles, per-tile completion     |    the same modules, wired in the bench
        +---------------------> differential tests (tests/integration, tools/reproduce.py) <-----------+
```

- **Layer 1** recomputes every tile's result rows from its operand blocks with the bit-accurate datapath model (48-bit fixed window,
  one rounding to binary32; the accumulation and rounding semantics are those of aix-arch, untouched) and replays the workload into the
  final L0 contents. It does not define the final memory for a looping list of vector operations (how often it repeats depends on
  timing); that case is reported, not guessed.
- **Layer 2** is the Python cycle model of aix-arch. It works on the description a workload was generated from (architecture point and
  scenario, named in the workload's `source`); a hand-written workload without one cannot be run through it in PE-0. It is not
  rewritten in C++.
- **Layer 3** is the RTL under Verilator.

## The C++ harness

`sim/cpp/pe_sim.cpp` owns the clock, the reset, every input and the end of the run:

| Controlled from C++ | How |
|---|---|
| Clock, reset | one `eval` per clock phase; reset held while the memory image is written through the backdoor, then four more edges |
| Command injection | the tile sequencer: `start`, dimensions, operand contexts, tags; result destinations (`wd_*`) |
| Ready / valid handshakes | beat descriptors to the L0 readers only when a slot is free; DMA and vector descriptors only into a free queue; violations are errors |
| Memory initialization | the workload's image, word by word, before the run; read back and compared after it |
| DMA traffic, external memory response | the DMA scheduler (which transfer, when its region is free) and the refill link: abstract credit link, steady ready / valid, gated, or bursty upstream with credits and return latency |
| Backpressure | injected engine stalls from a seeded LFSR (`stall`), the link models, the write arbitration itself |
| Termination | every tile committed and the subsystem idle, or `--max-cycles` (an error) |
| Performance counters | counted in the harness from RTL signals (docs/07) |
| Waveforms | `--trace file.fst` on a build with tracing (`make build TRACE=1`); off by default, the default build has no tracing code |

It is a port of the SV bench for the configuration `matrix_subsystem_top` covers, section by section and name by name, so that the
two can be read side by side. Bench options that exist only with the bench's ideal operand source or ideal sink (`srcmb`, `srcp`,
`srclat`, `ldskip`, `uncon`, `sinkmode`, `rst`) are refused by `pe_sim`, not ignored.

### Timing convention (why the two harnesses see the same cycles)

A cycle is identified by the number of rising clock edges since the end of reset. At each edge the harness first looks at the outputs
of the cycle that just ended (the values before the edge), then decides the inputs of the next cycle; the RTL takes the edge with the
old inputs, and only then do the new inputs appear. In the SV bench this is a clocked block with non-blocking assignments; in C++ it
is `step()` (reads the ports, writes `nx`), then `edge()` (`clk = 1; eval; inputs = nx; clk = 0; eval`).

### Build

`make build CONFIG=config/baseline.yaml` (CMake, `verilate()`); the executable is `build/<name>/pe_sim`. The equivalent single command:

<!-- GEN:cpp_command -->
```bash
verilator --cc --exe --build --trace-fst --top-module matrix_subsystem_top -DPE_SIM_PROBES --unroll-count 4096 --unroll-stmts 1000000 -GR=16 -GC=16 -GKMAX=128 -GNC=2 -GF=4 -GNP=1 -GBW=32 -GPF=2 -GBWR=2 -GTOPO=0 -GDENSE=0 -GL0NB=4 -GL0WB=16 -GL0DEPTH=256 -GL0RLAT=1 -GL0TP=1 -GL0MAP=0 -GL0RB=6 -GL0ARB=0 -GL0ACC=1 -GL0FIX=0 -GL0MASKG=1 -GL0RDW=0 -GL0RARB=0 -GL0RBND=8 -GL0WARB=0 -GL0WBND=0 -GL0WFIX=0 -GNCB=1 -GCARB=0 -GDMA=1 -GGVU=1 -GINGQ=0 -GINGNI=16 -GINGORG=0 -GL0RX=0 -GL0RPOL=0 -GDMAO=0 -GDOISS=0 -GDONL=4 -GDORW=16 -GDOEGQ=0 -GDONO=4 -GDMADQ=2 -GDODQ=2 -GDOCQ=4 -GL1=0 -GL1NB=8 -GL1DEPTH=512 -GL1MASKG=1 -GL1TP=1 -GL1RLAT=1 -GL1NP=1 -GL1NLR=4 -GL1NLW=4 -GL1RQ=4 -GL1WQ=4 -GL1RB=16 -GL1WF=16 -GL1POL=1 -GL1BND=16 -GL1CV=1 -GL1ORG=0 -GDMAC=0 -GDIDQ=4 -GDIOQ=1 -GL1CFGV=0 -GL1OWN=0 -GL1OWNR=8 -GL1OWNGW=4 -GL1OWNPR=0 -GL1OWNRC=0 -GL1OWNRB=0 -GSYSA=0 -GSAOPQ=4 -GSARSQ=4 -GSAFW=2 -GSAFR=2 -GSACR=4 -GSACRM=1 -GSARSRR=0 -GDOBYP=0 -GRW=5 -GCW=5 -GKW=8 -GFW=3 -GTW=10 -f rtl/files.f sim/cpp/pe_sim.cpp -CFLAGS '-std=c++17 -Isim/include -I<gen>' -o pe_sim
```
<!-- /GEN -->

(`<gen>` is `build/<name>/gen`, written by `tools/gen_params.py`; without `--trace-fst` for the default build.) Generated Verilator C++
and executables live under `build/` and are not committed.

### Command line

```bash
gunzip -c tests/workloads/baseline_16x16_full_fresh_binary_d128.json.gz > /tmp/w.json
./build/baseline/pe_sim \
    --config config/baseline.yaml \
    --workload /tmp/w.json \
    --seed 1 \
    --max-cycles 1000000 \
    --profile \
    --out results_prefix            # results_prefix.ev .cx .cyc .txn .wtx .dtx .gtx .l0final
# with a tracing build (make build TRACE=1):  ./build/baseline_trace/pe_sim ... --trace wave.fst
```

`--opt NAME=VALUE` overrides one run option (the plusarg names of the SV bench: `ldord`, `ldpol`, `ldgap`, `stall`, `dmamb`,
`dmalanes`, `dmacap`, `dmaper`, `dmaon`, `lkmode`, `lkpw`, `lkper`, `lkon`, `lkburst`, `lkuq`, `lkcl`, `lkover`, `prw`, `pdm`, `pgc`,
`pgi`, `wurg`, `gvuvl`, `gvugap`, `cvpol`, `cvgap`, `resglg`, `resg0`, `resbf`, `wrmb` ... `wrlanes`, `prof`, `cyc`). Output on stdout:
`ERROR:` lines, `CNT name value` counters, `RESULT: PASS|FAIL`, `HOST` timing. Exit code 0 only for a passing run.

A run is deterministic: no time, no address and no host randomness enters it; the only randomness is the LFSR seeded by `--seed`
(`tests/integration/test_differential.py::test_runs_are_deterministic_and_the_seed_matters`).

### Drivers

```bash
python3 tools/pe_run.py run   <workload>          # builds what the workload's hardware needs, runs pe_sim
python3 tools/pe_run.py diff  <workload> ...      # C++ harness against the SV bench: every output file, every counter
python3 tools/pe_run.py suite baseline|regress|validate|pe_point
python3 tools/experiment.py <name> <workload> [--waves]      # the artifact set of docs/07
```

## The SystemVerilog flow (reference, preserved)

Unchanged, two ways in:

- the aix-arch harness itself: `python3 legacy/tb/p524e1.py baseline|validate|regress|mutants|progress`, `python3 legacy/tb/p5*.py regress|mutants`, `python3 legacy/tb/regress.py`
  (Verilator `--binary --timing`, as in aix-arch);
- `tools/pe_run.py` builds the same bench from a configuration file (`build/<name>/sv/sim`) and runs it on a workload file, which is
  how the two harnesses are given identical stimulus.

The SV bench is not replaced: it stays the reference, covers configurations the C++ harness does not (phase-4 engine, ideal source and
sink, mid-run reset) and runs the seeded-bug suites of every earlier phase.

## Differential testing

| Between | Compared | Where |
|---|---|---|
| C++ harness and SV bench | event file, per-cycle files (`.cx`, `.cyc`), transaction files (`.txn .wtx .dtx .gtx`) byte for byte; every counter; pass / fail | `tools/pe_run.py diff`, `tests/integration`, `tools/reproduce.py suites` |
| RTL and cycle model | total cycles, every tile's completion cycle | `tests/integration/test_differential.py::test_three_layers_agree`; the unchanged aix-arch harness compares more (its own flow) |
| RTL and functional reference | every result row at the engine output, at the FIFO output and as written (in the harness); the final memory, word for word | harness checks; `test_three_layers_agree` |
| Both harnesses on faulty RTL | both must fail | `test_seeded_rtl_bugs_fail_in_both_harnesses` |

Results: docs/10.
