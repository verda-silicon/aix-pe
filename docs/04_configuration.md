# 04. Configuration

One machine-readable file per hardware point, in `config/`. `config/schema.yaml` defines every parameter; `tools/gen_params.py`
validates a file and derives the definitions of every consumer from it:

```text
config/<name>.yaml --gen_params.py--> build/<name>/gen/params.vc        Verilator -G arguments of rtl/matrix_subsystem_top.sv
                                      build/<name>/gen/sv_bench.vc      the same point as parameters of the SV bench tb_mxs
                                      build/<name>/gen/pe_params.h      C++ (namespace P), with the hash of the configuration file
                                      build/<name>/gen/pe_params.svh    SystemVerilog `define PE_<NAME>
                                      build/<name>/gen/pe_params.py     Python
                                      build/<name>/gen/config.json      everything, resolved
```

Nothing else holds a copy of a hardware parameter: the C++ harness takes them from the generated header, the Verilator builds from
the generated argument files, the synthesis jobs name their own parameters explicitly per job (`synth/modules.yaml`), and a workload
file names the hardware it was generated for. `pe_sim` refuses a workload whose hardware section differs from the build, and refuses a
`--config` file that is not the one it was built from. Derived widths (`RW`, `CW`, `KW`, `FW`) are computed by the generator exactly
as aix-arch computes them.

Two sections per file: `rtl` (parameters of the RTL in this repository; all mandatory) and `architecture` (parameters of the PE that
no RTL here implements; recorded and type-checked, they reach no simulation).

## The configurations

1. **`baseline.yaml`, `baseline_target.yaml`** - historical baseline reproduction: the two hardware points of the phase-5.2.4e.1
   baseline, with the exact values the source experiments were built with (`tests/unit/test_config.py` compares them with what the
   unchanged aix-arch generator prepares).
2. **`dev.yaml`** - reduced-scale development and regression (16x16, the candidate memory organisation).
3. **`pe.yaml`** - target-scale PE development: the candidate table of the PE-0 brief.

The other hardware points of the suites (the 8x8 regression, the rest of the validation suite) are generated from the workloads'
hardware sections into `build/auto/<hash>/config.yaml`; they are test points, not configurations anybody should develop on.

<!-- GEN:config_table -->
| parameter | meaning | `baseline` | `baseline_target` | `dev` | `pe` | `pe13_candidate` | `pe13_dev` | `pe14_candidate` | `pe14_dev` | `pe14c_candidate` | `pe14c_dev` | `proto` | `proto_b8` |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `R` | matrix array rows (accumulator rows); FULL uses all, SPLIT cuts at R / 2 | 16 | 64 | 16 | 64 | 64 | 8 | 64 | 8 | 64 | 8 | 8 | 8 |
| `C` | matrix array columns | 16 | 64 | 16 | 64 | 64 | 8 | 64 | 8 | 64 | 8 | 8 | 8 |
| `KMAX` | longest inner dimension of a tile (operand buffer depth) | 128 | 128 | 128 | 128 | 128 | 16 | 128 | 16 | 128 | 16 | 16 | 16 |
| `NC` | operand contexts per operand buffer (2 = double buffered: load - compute - drain overlap) | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 |
| `F` | result FIFO rows (drain_fwd) | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 |
| `NP` | physical operand load ports of the feeder | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| `BW` | feeder beat width in 16-bit elements (bytes per cycle = 2 * BW; 0 = max(KMAX, C)) | 32 | 128 | 32 | 128 | 128 | 16 | 128 | 16 | 128 | 16 | 16 | 16 |
| `PF` | B rows per feeder beat, at most | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 |
| `BWR` | B rows written per cycle into an operand buffer | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 |
| `TOPO` | feeder topology: 0 one shared port, 1 an A and a B port, 2 one port per partition | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `DENSE` | B rows packed without padding | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `L0NB` | L0 banks | 4 | 4 | 8 | 8 | 8 | 4 | 8 | 4 | 8 | 4 | 4 | 8 |
| `L0WB` | bytes per L0 bank word | 16 | 64 | 16 | 64 | 64 | 8 | 64 | 8 | 64 | 8 | 8 | 8 |
| `L0DEPTH` | words per L0 bank (capacity = L0NB * L0WB * L0DEPTH bytes) | 256 | 1024 | 128 | 512 | 512 | 64 | 512 | 64 | 512 | 64 | 64 | 32 |
| `L0RLAT` | L0 read latency in cycles (4: with the extended read interconnect L0RX only) | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| `L0TP` | bank ports: 1 = 1R1W, 0 = single port | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| `L0MAP` | word address to bank: 0 interleaved, 1 blocked | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `L0RB` | beat assembly slots of an L0 reader | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 6 |
| `L0ARB` | read lane arbitration variant of l0_banked | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `L0ACC` | accesses per bank and cycle (1 for an SRAM) | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| `L0FIX` | fixed read-lane to bank wiring | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `L0MASKG` | bytes per write-mask bit | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| `L0RDW` | read during write of the same word returns 0 old, 1 new data | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `L0RARB` | read / read arbitration: 0 alternate, 1 feeder first, 2 vector client first, 3 feeder first with a bound | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `L0RBND` | bound of L0RARB = 3 in cycles | 8 | 8 | 8 | 8 | 16 | 8 | 16 | 8 | 16 | 8 | 8 | 8 |
| `L0WARB` | write / write arbitration; 4 = priority levels per client (W0 ... W3 by the level inputs) | 0 | 0 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 |
| `L0WBND` | bounded-wait threshold of L0WARB = 4 in cycles (0 = none) | 0 | 0 | 16 | 16 | 16 | 4 | 16 | 4 | 16 | 4 | 4 | 4 |
| `L0WFIX` | fixed write-lane to bank wiring | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `NCB` | converter banks (1 = one converter shared by the partitions) | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| `CARB` | shared converter: 0 alternate row by row, 1 sticky (stay with the partition last served) | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `DMA` | DMA write engine l0_dma present | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| `GVU` | synthetic vector-unit memory client l0_vsyn present | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| `INGQ` | DMA ingress buffer in L0 words (0 = no buffer RTL, the abstract credit link of phase 5.2.4e) | 0 | 0 | 64 | 16 | 16 | 16 | 16 | 16 | 16 | 16 | 16 | 16 |
| `INGNI` | widest input of the ingress buffer in words per cycle (the physical DMA interface width, at most) | 16 | 16 | 16 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 |
| `INGORG` | organisation of the DMA ingress buffer (PE-1.2): 0 A generalized FIFO (reference), 1 B fixed-lane FIFO, 2 C banked circular, 3 D per-lane skid, 4 E limited rotation. Optional: a configuration without it is the reference | 0 | 0 | 0 | 0 | 2 | 2 | 2 | 2 | 2 | 2 | 0 | 0 |
| `L0RX` | L0 interconnect: 0 l0_banked (imported), 1 l0_banked_rx with the read policy L0RPOL, a third read client and read latency 4 | 0 | 0 | 0 | 0 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 0 |
| `L0RPOL` | read policy of L0RX = 1: 0 R0 (as l0_banked RARB 0), 1 R1 round robin, 2 R2 matrix first, 3 R3 levels with the bound L0RBND | 0 | 0 | 0 | 0 | 3 | 3 | 3 | 3 | 3 | 3 | 0 | 0 |
| `DMAO` | DMA read-out engine l0_dma_out present (needs L0RX = 1) | 0 | 0 | 0 | 0 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 0 |
| `DOISS` | read-out issue organisation: 0 ordered (lane stores), 1 tagged (reorder buffer) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `DONL` | read lanes of the read-out engine | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 |
| `DORW` | response store of the read-out engine in L0 words (the reservation capacity) | 16 | 16 | 16 | 16 | 16 | 16 | 16 | 16 | 16 | 16 | 16 | 16 |
| `DOEGQ` | ordered egress FIFO behind the response store in L0 words (candidate C); 0 = none | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `DONO` | egress port in words per cycle (the physical width of the egress link, at most) | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 |
| `DMADQ` | descriptor queue of the DMA write engine (2: the historical value) | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 |
| `DODQ` | descriptor queue of the read-out engine | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 |
| `DOCQ` | read-out descriptors started and not complete, at most | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 |
| `L1` | L1 memory subsystem l1_top present; its port 0 is wired to the two DMA links (needs DMA = 1 and INGQ > 0) | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 1 | 1 | 0 | 0 |
| `L1NB` | L1 banks (a power of two) | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 |
| `L1DEPTH` | words per L1 bank, a power of two (capacity = L1NB * L1DEPTH * L0WB bytes; an L1 word is an L0 word) | 512 | 512 | 512 | 512 | 512 | 512 | 4096 | 2048 | 4096 | 2048 | 512 | 512 |
| `L1MASKG` | bytes per write-mask bit of an L1 bank | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| `L1TP` | L1 bank ports: 0 = 1RW (one access per cycle), 1 = 1R1W | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| `L1RLAT` | L1 bank read latency in cycles | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| `L1NP` | ports of the L1 (port 0: this PE; the others are the xs_* ports of the top) | 1 | 1 | 1 | 1 | 1 | 1 | 2 | 2 | 2 | 2 | 1 | 1 |
| `L1NLR` | read lanes of an L1 read channel (bank reads per cycle) | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 |
| `L1NLW` | write lanes of an L1 write channel (bank writes per cycle) | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 |
| `L1RQ` | read requests accepted and not completely sent, per port, at most | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 |
| `L1WQ` | write requests accepted and not acknowledged, per port, at most | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 |
| `L1RB` | reorder store of an L1 read channel in words (at least L1NLR and INGNI) | 16 | 16 | 16 | 16 | 16 | 16 | 16 | 16 | 16 | 16 | 16 | 16 |
| `L1WF` | receive FIFO of an L1 write channel in words (at least L1NLW and DONO) | 16 | 16 | 16 | 16 | 16 | 16 | 16 | 16 | 16 | 16 | 16 | 16 |
| `L1POL` | L1 bank arbitration over the channels: 4 R4 urgent bit (level 0) and round robin (rtl/l1/l1_arb4.v; PE-1.4 closure, experimental); 0 R0, 1 R1 round robin, 2 R2 static order, 3 R3 levels with the bound L1BND | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| `L1BND` | bound of L1POL = 3 in cycles | 16 | 16 | 16 | 16 | 16 | 16 | 16 | 16 | 16 | 16 | 16 | 16 |
| `L1CV` | L1 port contract: 1 version 1 (docs/31); 2 version 2 (docs/39): refusal of illegal requests, a window, a flush handshake and an epoch per port, a reset of its own | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 2 | 2 | 1 | 1 |
| `L1ORG` | organisation of the L1 channels' stores (docs/43; experimental alternatives, the reference is 0): bit 0 lane-banked read store, bit 1 lane-local write stores (needs L1CV = 2) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `DMAC` | DMA contract: 0 versions 1 / 2; 1 version 3 (docs/39): the DMA-IN source controller, the read-out guard and the link controller (needs L1 = 1, L1CV = 2, DMAO = 1) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 0 | 0 |
| `DIDQ` | version 3, DMA-IN: descriptors accepted and not reported, at most | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 |
| `DIOQ` | version 3, DMA-IN: descriptors issued to the L1 and not written completely, at most (1: one at a time; more: pipelined request generation) | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 2 | 2 | 1 | 1 |
|  | **L0 capacity** | 16 KiB | 256 KiB | 16 KiB | 256 KiB | 256 KiB | 2 KiB | 256 KiB | 2 KiB | 256 KiB | 2 KiB | 2 KiB | 2 KiB |
|  | **matrix feeder width** | 64 B/cycle | 256 B/cycle | 64 B/cycle | 256 B/cycle | 256 B/cycle | 32 B/cycle | 256 B/cycle | 32 B/cycle | 256 B/cycle | 32 B/cycle | 32 B/cycle | 32 B/cycle |
|  | **ingress buffer** | none (abstract link) | none (abstract link) | 1024 B | 1024 B | 1024 B | 128 B | 1024 B | 128 B | 1024 B | 128 B | 128 B | 128 B |
<!-- /GEN -->

<!-- GEN:architecture_table -->
| architecture parameter (no RTL) | value in `config/pe.yaml` | evidence class and note |
|---|---|---|
| `target_clock_ghz` | 1.5 | ASSUMPTION: no timing closure exists for any block |
| `l1_capacity_bytes` | 1048576 | ASSUMPTION, provisional; no L1 RTL |
| `gvu_lanes` | 16 | PROPOSED: 16 or 32; no vector unit RTL |
| `programmable_epilogue` | future | PROPOSED |
| `persistent_k_blocking` | future | PROPOSED |
| `write_policy` | W3 | RTL-SIMULATED candidate (run levels prw 0, pgc 1, pdm 2, pgi 3) |
| `dma_link_bytes_per_cycle` | 256 | ANALYTICAL: a width, not a sustained rate (aix-arch docs/59) |
<!-- /GEN -->

**These are candidates, not frozen production specifications.** aix-arch's decision register (docs/38 there) freezes none of them.

## Write policy is run-time, not a parameter

With `L0WARB = 4` the arbiter takes a two-bit priority level per client. The policies of phase 5.2.4e.1 are settings of the four
level inputs (`cfg_prw`, `cfg_pdm`, `cfg_pgc`, `cfg_pgi`; run options `prw`, `pdm`, `pgc`, `pgi`): W0 = result 0, DMA 1, vector 2;
W2 = result 0, critical vector 1, DMA 2, independent vector 3; W3 = W2 with `L0WBND` nonzero. Likewise the physical width of the
refill link (`lkpw` words per cycle, at most `INGNI`) and the DMA rate are run options of a workload.

## Discrepancies that are recorded, not resolved

The configuration does not settle these; each is listed so that nobody mistakes one number for another.

| Parameter | Value in one place | Value in another | Status here |
|---|---|---|---|
| L1 capacity | 2 MiB: `l1_kb = 2048` in the analytical PE record (aix-arch `model/aixv2/hardware.py`) | 1 MiB: decision D4 of aix-arch docs/38 (`results/val_l1.md`), and the PE-0 brief ("provisional") | `architecture.l1_capacity_bytes = 1 MiB`, class ASSUMPTION. No L1 RTL; no simulation in this repository depends on it |
| DMA bandwidth into L0 | 64 B/cycle: `dma_bytes_per_cycle = 64` in the same analytical record | 128 / 192 / 256 B/cycle swept in phases 5.2.4b to 5.2.4e.1; 256 B/cycle named "a width, not a sustained rate" (aix-arch docs/59); the brief: "configurable up to 256 B/cycle" | run option of a workload (`dmamb`, `lkpw`); `pe.yaml` sizes the interface for 256 B/cycle (`INGNI` x `L0WB`). The analytical record was not changed |
| L0 read bandwidth / feeder | 512 B/cycle: `l0_read_bytes_per_cycle = 512` in the analytical record | 256 B/cycle feeder candidate since phase 5.2.2 | `rtl.BW` (elements per beat); 256 B/cycle in the target configurations |
| Rates at reduced scale | the experiments name rates at the target (e.g. "d128" = 128 B/cycle) | a 16x16 run is built with a quarter of every byte quantity (16-byte words, `dmamb = 32000` for "d128") | workloads carry the values the run was built with; names keep the target-equivalent figure of aix-arch |
| Ingress buffer in the baseline | "q1024" in the baseline's configuration names | no buffer RTL in those runs: a credit cap of an abstract link (`INGQ = 0`) | `baseline*.yaml` have `INGQ: 0`; the RTL buffer (`l0_ingress`) appears in the link runs and in `dev.yaml`, `pe.yaml` |
| Converter arbitration | brief: "single sticky converter" | the baseline and most of the validation suite ran alternating (`CARB = 0`); sticky was a candidate of phase 5.2.4c | `baseline*.yaml`: `CARB: 0` (as run); `pe.yaml`: `CARB: 1` (as the brief). The two `pe_point` runs exercise it (docs/10) |
| L0 bank count | 4 in the baseline | 8 recommended as default by phase 5.2.4e.1 | both are configurations; neither is frozen |
| KMAX at reduced scale | 16 in the 8x8 regression | the datapath's accumulation window is fixed (48 bits, sized for an inner dimension of 128) and does not follow `KMAX` | the reference model is called with the window of the RTL (docs/05, layer 1) |
| Width of the ingress buffer's input port | 16 words in every aix-arch run, limited to 4 at run time | 4 words in `pe.yaml` | a structural difference only; `pe_point` runs it at 4 |
