# 12. Development roadmap (PROPOSED; provisional, subject to architecture review)

Nothing below is implemented or started. PE-0 ends with a review; PE-1 does not begin before it.

| Phase | Subject | Starts from (what exists after PE-0) | First questions |
|---|---|---|---|
| **PE-1** | Production-oriented DMA and memory interface | `l0_dma` (L0 write side), `l0_ingress` (flip-flop buffer), a behavioural link | a real source side (L1 / mesh), the read-out direction, descriptor format, the ingress buffer as a memory rather than flip-flops, ready / valid properties |
| **PE-2** | Integrated streaming matrix PE | `matrix_subsystem_top` driven by a behavioural sequencer | the tile sequencer and operand-context manager as RTL; one top with the streaming engine |
| **PE-3** | Operand context optimization and persistent K-blocking | two contexts per buffer in `mx_stream`, flip-flop operand buffers | context storage cost, reuse across tiles, K longer than KMAX |
| **PE-4** | Programmable matrix epilogue | `drain_fwd` with a fixed register | operation set, where it sits relative to the converter and the FIFO |
| **PE-5** | RVV-compatible general vector unit | `l0_vsyn` (traffic only) | lanes (16 / 32), memory ports, the instruction subset |
| **PE-6** | Matrix-vector direct forwarding and fusion | the tied-off forward port of `drain_fwd` | forwarding without L0, ordering with writeback |
| **PE-7** | Command processor, queues, dependency management | `sem_engine` and queues validated with the phase-4 engine | connecting them to the streaming subsystem; forward-progress properties at the system level |
| **PE-8** | L1 memory subsystem and complete PE workload simulation | nothing (capacity is an assumption) | capacity, ports, the DMA's L1 side; whole-PE workloads |
| **PE-9** | Hierarchical synthesis, timing-risk analysis, FPGA validation | the generic Yosys flow, the Liberty hook, the `l0_bank` macro boundary | a technology library and SRAM macros; critical paths (converter, arbitration, feeder) |
| **PE-10** | Multi-PE mesh integration | nothing in this repository | the NoC port, the PE boundary, shared-link bandwidth |

## Recommended next phase

**PE-1**, with one preparatory step taken from PE-2. Reasons, from what PE-0 found rather than from new analysis:

1. The DMA path is the least hardware-like part of the subsystem: everything upstream of `l0_ingress` is a model, and the ingress
   buffer synthesizes to flip-flops (its storage dominates its gate count, docs/09).
2. The phase-5.2.4e.1 questions that remain open are on that path (physical link width, buffer placement), and aix-arch recommended,
   without freezing, W3, eight banks and a 1 KiB buffer; `config/pe.yaml` and the `pe_point` runs now give that point a build and
   two simulated workloads to start from.
3. The preparatory step: move the behavioural sequencer's interface to the subsystem behind a documented, versioned boundary before
   more RTL is attached to it. Today that interface is the port list of `matrix_subsystem_top`.

This is a recommendation for the review, not a decision.

## Status after PE-1.3

PE-1.1 (memory interface contract), PE-1.2 (DMA ingress organisation) and PE-1.3 (bidirectional DMA against a behavioural L1 model, L0 read
arbitration with three clients) are done; each ends with a recommendation for architecture review (docs/20, docs/22, docs/27). PE-1.4, an L1
implementation and PE-2 are not started.

## Status after PE-1.4

PE-1.4 (a parameterized L1 memory subsystem as RTL on the two DMA links, docs/29 to docs/34) is done and ends with three recommendations
for architecture review (docs/33); nothing is frozen. It was written against a plan the phase itself proposed (docs/29 section 0). Part
of what this roadmap lists under PE-8 (the L1 memory subsystem) now exists as RTL with generic bank models; the "complete PE workload
simulation" of PE-8 does not. PE-1.5 and PE-2 are not started.

## Status after the PE-1.5 conditional closure; PE-2 planning (docs/99)

PE-1.5 is under CONDITIONAL ARCHITECTURAL CLOSURE with verification obligations open (docs/95, docs/96). **The table at the top of this document is
the PROVISIONAL roadmap of PE-0 and is not the scope of PE-2.** The architecture owner defined PE-2 in docs/99: an integrated streaming matrix PE under
an RTL tile sequencer and operand-context manager, INCLUDING command acceptance and completion and PE-local accumulation across K-blocks where required
(which the table places under PE-7 and PE-3), and EXCLUDING a global command processor, a global tiling and K-blocking scheduler, a general-purpose
epilogue engine, the vector unit, the NoC, an HBM controller, UCIe, multi-PE scheduling, the compiler and a technology flow. PE-2 is in PLANNING only
(P0 and P1 submitted at Gate A: docs/100 to docs/104); no PE-2 RTL exists or is authorized.

