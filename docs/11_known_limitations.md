# 11. Known limitations and unimplemented hardware

## Hardware that does not exist in this repository

| Not implemented | What stands in its place |
|---|---|
| L1 memory | nothing; its capacity is an ASSUMPTION in `config/pe.yaml` |
| A DMA engine with an L1 or mesh side; reading results out of L0 | `l0_dma` writes words it is handed into L0; the source stream and the schedule come from the harness |
| The refill link, anything upstream of the ingress buffer | a behavioural link model in the harness (credits, production queue, return latency) |
| A general vector unit (RVV or otherwise) | `l0_vsyn`, a synthetic memory client: it reads and writes L0 words in the pattern of an operation and computes XOR / NOT / a fill. It executes no vector instruction and has no lanes |
| A programmable matrix epilogue | `drain_fwd` has a fixed epilogue register; `cfg_op` is tied to 0 in `matrix_subsystem_top` |
| Matrix-to-vector forwarding | the forward port of `drain_fwd` is tied off (`cfg_fwd = 0`); a row on it is an error in the harness |
| The tile sequencer and operand-context manager of the streaming engine | behavioural, in C++ (`pe_sim`) and in SV (`tb_mxs`) |
| A command processor; instruction queues and semaphores for the streaming subsystem | none. `sem_engine` and four queues exist only in the phase-4 `pe_top`, with the phase-4 engine |
| Persistent K-blocking | none |
| NoC port, router | none |
| SRAM macros | `l0_bank` is a behavioural memory; operand buffers and the ingress buffer are flip-flops |

**There is no complete PE.** `matrix_subsystem_top` is the matrix / L0 subsystem; `pe_top` is the phase-4 minimum PE around the older
engine. They are not integrated with each other, deliberately (PE-2, PE-7).

## Limits of what was verified

- "Validated" means self-checking RTL simulation with seeded bugs. No block has been through timing analysis, a technology
  synthesis, DFT, or power analysis. Nothing supports 1.5 GHz.
- Simulation assertions hold for the runs simulated. The only proofs are local: one bank's write arbiter (inductive, under the
  assumption that the bank writes whenever asked) and the semaphore engine (bounded, restricted inputs). No deadlock freedom or
  liveness of the subsystem is claimed.
- Ready / valid stability and the read arbitration's bound have no formal property.
- The C++ harness covers the configuration of `matrix_subsystem_top`: streaming engine, banked L0, result writeback. It refuses the
  bench options of the ideal operand source and sink and mid-run reset; the phase-4 engine, runs without writeback and reset recovery
  are covered only by the SV bench (legacy flow).
- Equivalence of the two harnesses is shown on the runs of the suites (every output identical) and on three seeded bugs (both fail).
  The error messages of failing runs are not compared.
- `matrix_subsystem_top` is new wiring. Its evidence is that equivalence; it has not been reviewed by a second flow such as
  logic-equivalence checking against the bench's elaborated netlist.
- The final memory of the SV bench is not dumped (the bench is unchanged): each harness compares its banks with its own expected
  image, the write streams of the two are identical, and the C++ dump equals the functional reference on the committed workloads
  whose result the reference defines (not for looping vector lists).
- The cycle-model adapter runs only workloads that carry the description they were generated from.
- The functional reference recomputes rows with the accumulation window of the RTL (48 bits, sized for an inner dimension of 128),
  which does not follow the `KMAX` parameter of reduced-scale builds.
- `config/pe.yaml` is simulated by two workloads only (suite `pe_point`); it is a candidate point, never a validated design point of
  aix-arch.
- Lint is run with the warning classes that the simulation builds of aix-arch switch off (width, unused, unoptimizable-flat and
  others; `tools/lint.py`). The imported RTL was not cleaned to a stricter lint: that would be a source change.

## Limits of the imported flow in this repository

- `tb/p524e1.py earlier` (the wrapper that re-checks earlier phases in aix-arch) is not usable here: it reads records with
  `git show HEAD:results/phase5_2_4e/...`, and it restores records with `git checkout` on aix-arch paths. Its twelve commands are run
  directly instead (docs/10); its last part, re-simulating twelve sample runs of phases 5.2.4a to 5.2.4e against their committed
  per-run summaries, is not repeated (those per-run directories were not imported).
- The report generators of aix-arch (`*_report.py`) are imported only where the harness imports them; the aix-arch reports themselves
  are not regenerated here.
- Result records of aix-arch that are older than the code they describe stay as they are in `results/aix_arch/` (docs/10 lists the
  ones a re-run differs from). They are expected values only where a re-run reproduces them.
- The phase-4 bench `tb_fwd` gives other test statistics under Verilator 5.020 (CI) than under 5.054 (the records): the same 300 tests
  pass with 0 errors and every seeded bug is detected, but the numbers of rows and of stall cycles differ. The bench draws its
  stimulus from a pseudo-random function with a side effect (`rnd()` advances a shared state) that it calls inside short-circuit
  and conditional expressions; how often such a call is evaluated is the likely simulator-dependent part. This was not confirmed by
  experiment (5.020 is not installed where the records were made). The bench is imported unchanged, so CI requires the phase-4
  suites to pass and prints the comparison with the records without requiring equality; under 5.054 the records are reproduced
  exactly (docs/10). The other benches, and both harnesses of the streaming subsystem, give identical results under both versions.
- Verilator 5.020 (CI) needs `--unroll-count` raised for the 64-row configurations (it rejects non-blocking array writes in loops it
  does not unroll); the builds and the lint pass it. Routine CI builds 8x8 and 16x16 only; the 64x64 runs are a manual workflow.

## Quirks kept for identity with the reference

- The cycle-wide `load_cycles`, `load_*_cycles` and `flag_load_port_busy` are 0 with the banked L0 (docs/07). Per-partition counters are exact.
- Event and transaction files pad two columns with blanks exactly as the SV bench prints them; readers strip them.
- The ideal-source counters (`wait_feeder_cycles_*`, `port*_hold_cycles`, ...) exist and are 0.

## Reproducibility limits

- Host timing (benchmark, `summary.json` `host`, `*_host.json`) is not reproducible and is excluded from every comparison.
- Gate counts depend on the Yosys version; they are compared with the aix-arch records only under the same version.
- Large artifacts are not committed: generated Verilator C++, executables, waveforms, the raw per-cycle files, the workloads of the
  full suites (regenerated from seeds), and the Perfetto traces of target-scale runs (`python3 tools/profile_set.py --target`).
- CI runs the reduced-scale regression and the committed workloads; target-scale runs are a manual workflow and `make reproduce`.

## Carried over from aix-arch, unresolved here

- One seeded bug of phase 5.2.4e is unobservable ("silent"); the pushed phase-5.2.4e files of aix-arch still count it as found
  (erratum in its phase-5.2.4e.1 record).
- The discrepancies between the historical analytical record and newer decisions (L1 capacity, DMA bandwidth, read bandwidth): docs/04.

## PE-1.3

- **L1 is a behavioural model** (`sim/models/l1_model.sv`). Latencies, bandwidths, FIFO capacities, credits and backpressure are parameters
  of a model, not properties of an L1 implementation; every DMA throughput here depends on them.
- The workload harness with both DMA directions exists in C++ only: the SV subsystem bench is imported and is not edited. The SV coverage of
  the new parts is the protocol pair (engine idle) and the unchanged SV bench on the historical workloads.
- The workload harness cannot reset in the middle of a run; reset during transfers is exercised by the protocol pair and by the bounded
  formal harness only. Workloads without matrix tiles (DMA only) run in the protocol pair and the unit bench, not in the workload harness.
- The read-out engine handles one descriptor at a time; one read-out per tile (or per row) is what the workloads issue. Two-dimensional
  transfers, strides, scatter / gather and L0-to-L0 transfers are not implemented.
- The DMA write engine (`l0_dma`, imported) still has no error signal and no identifier; only the read-out engine refuses illegal descriptors.
- The version-2 descriptor record is packed and unpacked in Python only.
- Ordered issue relies on one read latency for all banks (docs/25).
- The lane-address path of `l0_dma` (imported) has the depth the read-out engine had before its restructuring (docs/19); `l0_dma` is unchanged.

## PE-1.4

- **The L1 exists as RTL with generic bank models, not as a memory.** `rtl/l1/l1_bank.v` stands where a compiled macro would; no macro, technology,
  timing, area or power result exists. Capacity is an assumption. The PE-1.3 statement "L1 is a behavioural model" still holds for every
  PE-1.3 result, and the model stays in the repository as their reference.
- The issuer of DMA descriptors and of L1 read requests is still the behavioural harness: no RTL scheduler exists, and request timing is the
  harness's.
- A second L1 port is driven only by simulation sources (the unit bench's programs; `sim/models/l1_sys_traffic.sv`, a labelled PROXY). No
  interconnect adapter exists, and nothing is known about what a real client of that port would send.
- A channel serves one request at a time on its lanes: a request costs at least one cycle of its own, which is visible on short transfers
  (docs/33). The reorder store and the receive FIFO are flip-flops with several read and write positions; their multiplexers grow with words
  times width.
- Words of one write request for different banks can be written in either order (stream order holds per bank only); nothing is promised
  about a request before its acknowledgment (docs/31).
- The L1 flags illegal requests (no words, misaligned, out of range) and serves them with the address wrapped; it has no error answer.
  There is no ordering between ports, no integrity check and no latency bound.
- Not built: bank rows wider than a link word, true dual-port banks, a blocked address map, a second clock.
- The workload proxies (grouped expert GEMM, weight-resident FFN, attention-like) are memory-traffic patterns. No hardware here implements
  expert routing, a feed-forward network, attention, a softmax or a key / value cache.
- Formal results are at reduced sizes; the read stream's data, the write address and mask and the write-then-read round trip are bounded
  checks, and no liveness is proved (docs/32).

