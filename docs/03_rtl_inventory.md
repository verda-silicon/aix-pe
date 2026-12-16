# 03. Inventory

Classes: validated synthesizable RTL; experimental synthesizable RTL; simulation-only behavioral model; testbench infrastructure;
analytical or cycle-level model; proposed but not implemented. "Validated" means: exercised with self-checking simulation and seeded
bugs in aix-arch and re-run here (docs/10). It does not mean timing-clean, synthesized to a technology, or complete.

<!-- GEN:inventory_table -->
| Module | Source path | Implementation status | Verification status | Dependencies | Migration decision |
|---|---|---|---|---|---|
| mx_cell | `rtl/matrix/mx_cell.v` (aix-arch `rtl/mx/mx_cell.v`) | validated synthesizable RTL | RTL-SIMULATED in every engine run (bit-accurate against the reference model); mutation suite of phase 4 | - | migrated unchanged |
| win2f32 | `rtl/matrix/win2f32.v` (aix-arch `rtl/mx/win2f32.v`) | validated synthesizable RTL | RTL-SIMULATED in every engine run | - | migrated unchanged |
| mx_engine | `rtl/matrix/mx_engine.v` (aix-arch `rtl/mx/mx_engine.v`) | validated synthesizable RTL (phase-4 serialized engine) | RTL-SIMULATED: phase-4 benches tb_mx, tb_pe and their mutants (legacy flow) | mx_cell, win2f32 | migrated unchanged; not part of matrix_subsystem_top |
| mx_stream | `rtl/matrix/mx_stream.v` (aix-arch `rtl/mx/mx_stream.v`) | validated synthesizable RTL (partitionable streaming engine, operand contexts, converter) | RTL-SIMULATED: all suites, both harnesses; mutants of phases 5.1 to 5.2.4c (legacy flow) | mx_cell, win2f32 | migrated unchanged |
| mx_feed | `rtl/matrix/mx_feed.v` (aix-arch `rtl/mx/mx_feed.v`) | validated synthesizable RTL (operand feeder) | RTL-SIMULATED: all suites, both harnesses; mutants of phase 5.2.2 | - | migrated unchanged |
| l0_bank | `rtl/memory/l0_bank.v` (aix-arch `rtl/l0/l0_bank.v`) | simulation-only behavioral model of an SRAM bank (written to be replaced by a macro) | RTL-SIMULATED as a memory model; says nothing about a macro | - | migrated unchanged; the SRAM macro boundary |
| l0_banked | `rtl/memory/l0_banked.v` (aix-arch `rtl/l0/l0_banked.v`) | validated synthesizable RTL (bank interconnect, read and write arbitration) | RTL-SIMULATED: all suites; tb_l0; mutants of phases 5.2.3 to 5.2.4e.1 | l0_bank, l0_warb | migrated unchanged |
| l0_warb | `rtl/memory/l0_warb.v` (aix-arch `rtl/l0/l0_warb.v`) | validated synthesizable RTL (per-bank write arbiter, levels, wait bound) | FORMALLY-VERIFIED (BMC + k-induction, local properties); RTL-SIMULATED | - | migrated unchanged |
| l0_reader | `rtl/memory/l0_reader.v` (aix-arch `rtl/l0/l0_reader.v`) | validated synthesizable RTL (beat assembly) | RTL-SIMULATED: all suites; tb_l0 | - | migrated unchanged |
| l0_wback | `rtl/memory/l0_wback.v` (aix-arch `rtl/l0/l0_wback.v`) | validated synthesizable RTL (result writeback) | RTL-SIMULATED: all suites; tb_wb; mutants of phase 5.2.4a | - | migrated unchanged |
| l0_dma | `rtl/dma/l0_dma.v` (aix-arch `rtl/l0/l0_dma.v`) | experimental synthesizable RTL (DMA write side only; no read-out, no L1 side) | RTL-SIMULATED: all suites; tb_dma; mutants of phase 5.2.4b | - | migrated unchanged; not optimized (PE-1) |
| l0_ingress | `rtl/dma/l0_ingress.v` (aix-arch `rtl/l0/l0_ingress.v`) | experimental synthesizable RTL (ingress buffer, flip-flop storage) | RTL-SIMULATED: link suites; seeded bugs of phase 5.2.4e.1 in both harnesses | - | migrated unchanged; not optimized (PE-1) |
| l0_vsyn | `rtl/vector/l0_vsyn.v` (aix-arch `rtl/l0/l0_vsyn.v`) | experimental synthesizable RTL: a synthetic memory client. NOT a vector unit | RTL-SIMULATED: all suites with vector traffic; tb_vs | l0_reader | migrated unchanged; a stand-in until PE-5 |
| drain_fwd | `rtl/epilogue/drain_fwd.v` (aix-arch `rtl/fwd/drain_fwd.v`) | validated synthesizable RTL (result FIFO, fixed epilogue register, forward select) | RTL-SIMULATED: all suites; tb_fwd and mutants (phase 4) | - | migrated unchanged; the forward port is tied off in matrix_subsystem_top |
| sem_engine | `rtl/control/sem_engine.v` (aix-arch `rtl/sem/sem_engine.v`) | validated synthesizable RTL (semaphore engine) | FORMALLY-VERIFIED (bounded, restricted inputs); RTL-SIMULATED: tb_sem, tb_pe | - | migrated unchanged; not part of matrix_subsystem_top |
| pe_top (phase 4) | `rtl/pe_top.v` (aix-arch `rtl/pe/pe_top.v`) | validated synthesizable RTL: mx_engine + drain_fwd + sem_engine + four instruction queues; L0 pads behavioural | RTL-SIMULATED: tb_pe and mutants (legacy flow) | mx_engine, drain_fwd, sem_engine | migrated unchanged; the phase-4 integration, kept apart from the streaming subsystem |
| matrix_subsystem_top | `rtl/matrix_subsystem_top.sv` | experimental synthesizable RTL, NEW here: wiring only | RTL-SIMULATED: equal to the SV bench's own wiring in every output of every run of the three suites | mx_feed, mx_stream, l0_*, drain_fwd | new: the bench's wiring as a module |
| tb_mxs (sequencer, DMA scheduler, link, checker, profiler) | `sim/sv/mx/tb_mxs.sv` (aix-arch `tb/mx/tb_mxs.sv`) | testbench infrastructure (behavioural stand-ins for the PE's control) | the reference flow of aix-arch | all subsystem RTL | migrated unchanged; kept as the reference |
| pe_sim (the same, in C++) | `sim/cpp/pe_sim.cpp` | testbench infrastructure, NEW here | byte-identical outputs to tb_mxs on every run of the three suites | matrix_subsystem_top | new |
| tb_mx, tb_fwd, tb_sem, tb_pe, tb_l0, tb_dma, tb_vs, tb_wb | `sim/sv/*/` | testbench infrastructure (unit benches) | run by the legacy flow | the modules they test | migrated unchanged |
| regression / experiment harness | `tests/regression/aix_arch/*.py` | testbench infrastructure | re-run here against its own records | the SV benches, the models | migrated unchanged; run through legacy/ |
| numerics | `model/reference/numerics.py` (aix-arch `model/aixv2/numerics.py`) | analytical or cycle-level model (bit-accurate functional reference) | FUNCTIONAL-SIMULATED; the RTL equals it on every row of every run | - | migrated unchanged |
| sem_model, fsim (machine, rvv) | `model/reference/sem_model.py, model/reference/fsim/` | analytical or cycle-level model (functional references of the phase-4 benches) | FUNCTIONAL-SIMULATED; the phase-4 RTL equals them in tb_sem and tb_pe (legacy flow) | numerics | migrated unchanged |
| p522_model, p521_model, l0c, l0s | `model/cycle/*.py` | analytical or cycle-level model | CYCLE-SIMULATED; equal to RTL on the compared events of the suites | numerics | migrated unchanged |
| L1 memory | - | proposed but not implemented | - | - | PE-8 |
| DMA engine with an L1 / mesh side, read-out of results | - | proposed but not implemented (only the L0 write side exists) | - | - | PE-1 |
| General vector unit (RVV-compatible) | - | proposed but not implemented (l0_vsyn only imitates its memory traffic) | - | - | PE-5 |
| Programmable matrix epilogue | - | proposed but not implemented (drain_fwd has a fixed epilogue register; cfg_op is tied to 0) | - | - | PE-4 |
| Persistent K-blocking | - | proposed but not implemented | - | - | PE-3 |
| Tile sequencer / operand context manager in RTL | - | proposed but not implemented for the streaming engine (behavioural in both harnesses; pe_top has sequencers for mx_engine only) | - | - | PE-2 |
| Command processor, instruction queues for the streaming subsystem | - | proposed but not implemented (pe_top has four queues for the phase-4 engine) | - | - | PE-7 |
| NoC port / router | - | proposed but not implemented in this repository | - | - | PE-10 |
<!-- /GEN -->

## RTL files

<!-- GEN:rtl_sizes -->
| file | lines |
|---|---|
| `rtl/control/sem_engine.v` | 136 |
| `rtl/dma/dma_link.v` | 37 |
| `rtl/dma/l0_dma.v` | 79 |
| `rtl/dma/l0_dma_in.v` | 217 |
| `rtl/dma/l0_dma_out.v` | 310 |
| `rtl/dma/l0_dma_out_b.v` | 350 |
| `rtl/dma/l0_dma_out_guard.v` | 108 |
| `rtl/dma/l0_dma_out_guard_b.v` | 155 |
| `rtl/dma/l0_ingress.v` | 37 |
| `rtl/dma/l0_ingress_framed.v` | 70 |
| `rtl/dma/l0_ingress_lanes.v` | 121 |
| `rtl/dma/l0_ingress_sel.v` | 25 |
| `rtl/epilogue/drain_fwd.v` | 83 |
| `rtl/interfaces/completion_monitor.sv` | 43 |
| `rtl/interfaces/ct_monitor.sv` | 42 |
| `rtl/interfaces/l1_link_monitor.sv` | 89 |
| `rtl/interfaces/mem_contract_pkg.sv` | 39 |
| `rtl/interfaces/out_completion_monitor.sv` | 39 |
| `rtl/interfaces/rv_monitor.sv` | 32 |
| `rtl/l1/l1_arb4.v` | 60 |
| `rtl/l1/l1_bank.v` | 24 |
| `rtl/l1/l1_cfg.v` | 54 |
| `rtl/l1/l1_front.v` | 168 |
| `rtl/l1/l1_guard.v` | 157 |
| `rtl/l1/l1_own.v` | 424 |
| `rtl/l1/l1_rd.v` | 192 |
| `rtl/l1/l1_rd_lb.v` | 197 |
| `rtl/l1/l1_top.v` | 116 |
| `rtl/l1/l1_wr.v` | 161 |
| `rtl/l1/l1_wr_ll.v` | 194 |
| `rtl/l1/l1_xbar.v` | 114 |
| `rtl/matrix/mx_cell.v` | 37 |
| `rtl/matrix/mx_engine.v` | 180 |
| `rtl/matrix/mx_feed.v` | 135 |
| `rtl/matrix/mx_stream.v` | 381 |
| `rtl/matrix/win2f32.v` | 46 |
| `rtl/matrix_subsystem_top.sv` | 750 |
| `rtl/memory/l0_bank.v` | 26 |
| `rtl/memory/l0_banked.v` | 165 |
| `rtl/memory/l0_banked_rx.v` | 150 |
| `rtl/memory/l0_rarb.v` | 81 |
| `rtl/memory/l0_reader.v` | 78 |
| `rtl/memory/l0_warb.v` | 79 |
| `rtl/memory/l0_wback.v` | 91 |
| `rtl/pe_top.v` | 171 |
| `rtl/sys/sys_agent.v` | 378 |
| `rtl/vector/l0_vsyn.v` | 147 |

Total: 6,768 lines of RTL.
<!-- /GEN -->

## External dependencies

None is used by anything in this repository (docs/01, "Dependencies outside this repository"). In particular there is no dependency
on `aix-rtl`: the only references to it are inside the job list of the imported `synth/aix_arch_synth.py`, which is not run here.
