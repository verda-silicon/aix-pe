# 14. PE-1.1: memory subsystem architecture

PE-1.1 defines the boundary and the contract of the memory subsystem and closes three engineering items of PE-0. It changes no RTL
module, optimizes nothing, and does not start the DMA ingress work of PE-1.2. Baseline: tag `pe0-baseline` (docs/20).

## Intended long-term boundary, and what of it exists

```text
             NoC / External Memory              SPEC ONLY    an address space in the contract (docs/15); no RTL, no model
                       |
                L1 SRAM Subsystem               SPEC ONLY    channels l1_request / l1_response defined; capacity an assumption, not frozen
                       |
                DMA Read / Write                PARTLY RTL   l0_dma: descriptors -> L0 words (write side, experimental RTL)
                       |                                     no L1 side, no read-out of L0 (channel dma_egress: spec only)
             DMA Ingress / Egress               PARTLY RTL   l0_ingress (experimental RTL, flip-flop storage); egress: spec only
                       |                                     the link and everything upstream: BEHAVIORAL (harness)
                Banked L0 SRAM                  RTL + MODEL  l0_banked, l0_warb, l0_reader: validated RTL; the banks: behavioural l0_bank
                 /     |      \
          Feeder      GVU    Writeback          RTL / STAND-IN / RTL   mx_feed, l0_wback validated RTL; l0_vsyn only imitates a vector unit's traffic
             |                  ^
      Operand Contexts          |               RTL          storage and ownership bits in mx_stream; their MANAGER is behavioural
             |                  |
        Matrix Engine ---- Converter            RTL          mx_stream, mx_cell, win2f32, drain_fwd (result FIFO)
```

**This diagram is not implemented hardware as a whole.** Status of every element by class:

| Class | Elements |
|---|---|
| Existing validated RTL | `mx_cell`, `mx_stream`, `mx_feed`, `win2f32`, `drain_fwd`, `l0_banked`, `l0_warb`, `l0_reader`, `l0_wback` |
| Experimental RTL | `l0_dma` (L0 write side only), `l0_ingress` (flip-flop buffer), `l0_vsyn` (synthetic traffic, not a vector unit), `matrix_subsystem_top` (wiring) |
| Behavioral memory models | `l0_bank` (stands for a 1R1W SRAM macro); in the harness: the refill link, the upstream queue and credits, the DMA scheduler, the tile sequencer and operand-context manager |
| Newly defined interface contracts (PE-1.1) | `spec/memory_contract.yaml`, `spec/dma_descriptor.yaml`; monitors in `rtl/interfaces/`; reference `model/reference/memory_contract.py` |
| Future implementation | L1, the DMA's L1 side and read-out direction, the egress path, a vector unit, an RTL sequencer, a completion channel with identifiers |

## What the subsystem must eventually do concurrently, and where each stands

| Traffic | Today |
|---|---|
| L1-to-L0 refill | the L0 half exists (link -> ingress -> DMA -> banks), RTL-SIMULATED in every run with a DMA; the L1 half is a behavioural word stream |
| L0-to-L1 writeback | not implemented: no read-out path. Specified as channel `dma_egress` |
| Matrix operand reads | RTL: `l0_reader` -> `mx_feed`, validated |
| Matrix result writes | RTL: `drain_fwd` -> `l0_wback`, validated |
| GVU reads and writes | the memory traffic only, by `l0_vsyn` (read client and write client of `l0_banked`) |
| External or NoC-driven transfers | not implemented; the contract reserves the address space and the descriptor fields |

All of these share `l0_banked`: every word request names one bank and waits for that bank (one read and one write per bank and cycle).
Concurrency is therefore a matter of bank arbitration (docs/15, "Arbitration and forward progress"), not of a multi-port memory.

## Compatibility with direct matrix-to-vector forwarding

`drain_fwd` already has a forward port beside its L0 port (tied off in `matrix_subsystem_top`). The contract keeps forwarding possible
by making **tile commit** (`wk_cvalid`: the last result word granted by its bank) the only event that makes a result visible *in
memory*; a forwarded row never becomes visible through L0, so it needs no memory-ordering rule, only a result-visibility rule of its
own in a later phase (PE-6). Nothing in the contract requires that a result pass through L0.

## Parameter classes

The contract depends on none of the candidate values (bank count, DMA width, L1 capacity): every rule is stated in the parameters.

| Class | Parameters | Where |
|---|---|---|
| Compile-time hardware parameters | array size, `KMAX`, operand contexts, result FIFO rows, feeder width, L0 banks / word bytes / depth / ports / read latency, arbitration variants and wait bound, converter banks, DMA and vector client presence, ingress words and port width | `config/*.yaml` `rtl:` |
| Runtime configuration | write-priority levels of the clients (W0 to W3), FIFO urgency threshold, physical link width in use (`cfg_pw` <= port width), result region and format, vector length of the synthetic client | ports `cfg_*` of the top; run options of a workload |
| Workload parameters | tiles, operand blocks, L0 layout and schedule, DMA transfers, dependencies, vector operations | workload file (docs/06) |
| Simulation-only parameters | seed, stall injection, link model and its timing, maximum cycles, profiling level | `sim` section of a workload; stimulus file of a protocol scenario |
| Architectural constants | accumulation window (48 bits), BF16 operands, binary32 results, descriptor version and layout, contract rules | RTL constants; `spec/*.yaml` |
| Recorded, not implemented | L1 capacity, GVU lanes, target frequency | `config/pe.yaml` `architecture:` (ASSUMPTION / PROPOSED) |

Historical configurations are unchanged (docs/20). L1 capacity is not frozen and no SRAM macro is selected.
