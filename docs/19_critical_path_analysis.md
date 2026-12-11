# 19. Critical-path attribution and timing risk

`synth/critpath.py` (`python3 tools/pe1_1.py critpath`) -> `results/pe1_1/critical_paths.json`.

## Method, and what it can and cannot say

Two views of each module, kept apart:

1. **Measured (SYNTHESIZED, generic gates).** The generic flow of docs/09 on the flattened module; `ltp` gives the longest
   topological path: its length in NAND2 levels, its first net and its last net or flip-flop. This is the number PE-0 reported, now with
   its endpoints.
2. **Attributed (ANALYTICAL composition of SYNTHESIZED operator depths).** The same module kept at word level
   (`proc; flatten; opt -full; wreduce; opt -full`: adders, comparators, multiplexers, shifts, reductions, flip-flops, with hierarchical
   names and source lines). Longest paths are found there per endpoint and class; each operator is weighted by the NAND2 depth the same
   generic flow gives for that operator alone at its widths (measured, cached in `operator_depths.json`). The endpoint of the measured
   path is analysed first, so the attribution is of the path that was measured.

The word-level sum **over-estimates** the measured depth (the mapper shares and simplifies across operators; ripple adders alone are
deep, and a negate feeding an add collapses); the ratio is printed for every module. Where it is large (the L0 reader, the banked
interconnect) the *composition* is still informative, the *magnitude* is not.

**None of this is timing.** NAND2 levels of an unconstrained generic netlist are not picoseconds in N4. The target of 1.5 GHz
(about 667 ps) cannot be judged from them, and no claim about it is made in either direction. What the analysis supports is a
*ranking of structural risk* and *where a register boundary would cut the measured longest path*.

Prepared for a later Liberty flow: `synth/run.py --liberty` maps the same front end to a library; the start and end registers named
here are what an STA report of that netlist should be compared with. No proprietary library is needed or present.

## Results

<!-- GEN:pe11_critpath -->
<!-- /GEN -->

Path classes: register-to-register, input-to-register, register-to-output, input-to-output (a module analysed alone has ports; the
same path inside the subsystem is register-to-register when both neighbours register). "Kind": arithmetic datapath when arithmetic and
shift operators are at least half of the estimated depth, otherwise control.

## Timing-risk register

Ranked by measured depth of the standalone module. A suggestion names where a pipeline register would cut the measured longest path;
**no stage was inserted and no latency changed in PE-1.1.**

| Rank | Risk | Evidence | Suggested future boundary | Cost to weigh later |
|---|---|---|---|---|
| 1 | **Converter path of the engine**: drain-slot register -> row select -> `win2f32` (normalise, round) -> result FIFO storage. The longest path of the streaming engine and of the integrated subsystem, crossing `mx_stream` and `win2f32` | measured path of `mx_stream_8x8` and `matrix_subsystem_8x8` (table); `win2f32` alone is deep and purely combinational | register the converter input (selected accumulator row) or its output before the FIFO; pipeline inside `win2f32` between leading-zero count, shift and rounding | one or two cycles of drain latency per row; the drain / launch timing of the engine assumes the current latency |
| 2 | **Semaphore engine issue logic**: Pre fields of all queues -> claim scan -> counter and FIFO update, input-to-register | measured path of `sem_engine` | separate the issue decision from the update; register the queue heads | a cycle of issue latency; not in the streaming subsystem today |
| 3 | **Matrix cell**: multiply -> align shift -> negate -> 48-bit accumulate, in one cycle | measured path of `mx_cell`; arithmetic datapath | carry-save accumulation, or a register between multiply and accumulate | 4,096 cells at the target: a register per cell is the largest area item of any suggestion; changes the wavefront timing |
| 4 | **L0 interconnect**: write-lane address -> bank select -> per-bank arbitration (levels, ages) -> grant / conflict outputs | measured path of `l0_banked_b4x64_w3`; the bounded-wait arbiter is deeper than the fixed-priority one (docs/09) | a registered slice between lane requests and arbiters (the contract's request / grant lanes allow it: RV rules) | a cycle of write latency for every client; the DMA's same-cycle refill of a granted lane would need a skid register |
| 5 | **DMA lane fill**: grants -> free-lane count -> source take -> lane address (region mapping) | measured path of `l0_dma`, starts at an input (the grants) | register the take decision; precompute lane addresses | couples to item 4: both are on the grant path |
| 6 | **L0 reader**: slot head -> request address / beat assembly | measured path of `l0_reader` | register slot selection | a cycle of operand latency |
| 7 | **Result FIFO and writer, ingress buffer, per-bank arbiter alone** | shallow in comparison (table) | none indicated | - |

Cross-module combinational paths found: converter (engine -> `win2f32` -> FIFO), and - by the contract's own description - the grant
path banks -> DMA -> ingress read pointer (docs/15, "Combinational dependencies"). The second does not appear as the *longest* path of
the 8x8 subsystem but is the one PE-1.2 will change.

High-fanout nets, widest multiplexers and the operator census per module are in `critical_paths.json` (`high_fanout_nets`,
`widest_multiplexers`, `arithmetic_operators`, `word_level.operators`).

## Limits

- 8x8 and reduced widths for the engine and the subsystem (the generic flow does not finish a 64x64 engine in useful time); depth of
  arithmetic paths grows with width, depth of selection paths with rows and banks. The feeder is analysed at 16x16 too.
- Unconstrained mapping: a timing-driven flow restructures adders and multiplexer trees; rank order can change.
- Storage is flip-flops here; read paths of real SRAM and register files differ.
- Word-level cells without a source attribute (created by the optimiser) appear as module `?`.
