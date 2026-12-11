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
| module / subsystem | measured NAND2 levels (ltp) | measured longest path: start -> end | class | kind | source modules on the word-level path | word-level estimate (ratio to measured) | estimate by structure (NAND2 levels) | structures on the path | suggested future boundary (not applied) |
|---|---|---|---|---|---|---|---|---|---|
| `mx_stream_8x8` | 366 | `dsl [1]` -> `out1_data [220]` | register-to-output | arithmetic datapath | mx_stream -> win2f32 (cross-module) | 628 (1.72x) | arithmetic 349, multiplexer 209, reduction / compare 43, variable shift 23, bitwise logic 4 | arithmetic: $add a48 b1 y48, $add a11 b7 y12, $sub a12 b6 y12, $gt a12 b9 y1, $sub a12 b11 y12, $sub a; variable shifts: $shl a1 b32 y48; multiplexer chain of 47; reductions / compares: $logic_not a11 y1, $reduce_or a48 y1; highest fanout on the path 17 | a register between the converter input select (drain slot) and win2f32, or at the converter output before the result FIFO |
| `matrix_subsystem_8x8` | 307 | `dut.dsl [1]` -> `u_fwd.mem[1] [53]` | register-to-register | arithmetic datapath | mx_stream -> win2f32 (cross-module) | 628 (2.05x) | arithmetic 349, multiplexer 209, reduction / compare 43, variable shift 23, bitwise logic 4 | arithmetic: $add a48 b1 y48, $add a11 b7 y12, $sub a12 b6 y12, $gt a12 b9 y1, $sub a12 b11 y12, $sub a; variable shifts: $shl a1 b32 y48; multiplexer chain of 47; reductions / compares: $logic_not a11 y1, $reduce_or a48 y1; highest fanout on the path 17 | the same path: engine drain slot -> converter -> result FIFO storage; a registered converter output would end it at the engine boundary |
| `win2f32` | 272 | `acc [1]` -> `y [23]` | input-to-output | arithmetic datapath | win2f32 | 564 (2.07x) | arithmetic 349, multiplexer 171, variable shift 23, reduction / compare 18, bitwise logic 3 | arithmetic: $add a48 b1 y48, $add a11 b7 y12, $sub a12 b6 y12, $gt a12 b9 y1, $sub a12 b11 y12, $sub a; variable shifts: $shl a1 b32 y48; multiplexer chain of 47; reductions / compares: $reduce_or a48 y1; highest fanout on the path 7 | between leading-zero count and the normalising shift, and before rounding |
| `sem_engine` | 240 | `pre_id [11]` -> `f_cnt[7] [1]` | input-to-register | control | sem_engine -> ? (cross-module) | 678 (2.83x) | multiplexer 330, arithmetic 162, reduction / compare 120, variable shift 40, bitwise logic 26 | arithmetic: $lt a16 b8 y1, $add a8 b1 y8, $add a1 b5 y6, $le a8 b8 y1; variable shifts: $shiftx a16 b4 y1; wide multiplexers: $pmux s15; multiplexer chain of 17; highest fanout on the path 33 | split the issue decision (claim scan over the queues) from the counter update |
| `mx_cell` | 162 | `a_in [17]` -> `acc [47]` | input-to-register | arithmetic datapath | mx_cell | 243 (1.5x) | arithmetic 224, variable shift 10, multiplexer 9 | arithmetic: $mul a8 b8 y16, $neg a40 y48, $add a48 b48 y48; variable shifts: $shr a16 b4 y16; highest fanout on the path 2 | between the 8x8 multiply and the align shift, or a carry-save accumulator with a final adder outside the cell |
| `l0_banked_b4x64_w3` | 118 | `wr_addr [5]` -> `b_conf [3]` | input-to-output | arithmetic datapath | l0_banked | 311 (2.64x) | arithmetic 132, multiplexer 75, bitwise logic 54, variable shift 42, reduction / compare 8 | arithmetic: $mul a1 b3 y4, $add a32 b2 y32, $neg a32 y33; variable shifts: $shiftx a40 b32 y2, $shift a1 b33 y10; multiplexer chain of 17; highest fanout on the path 13 | a registered slice between write-lane requests and the per-bank arbiters (the grant is combinational from the request) |
| `l0_dma` | 112 | `w_grant [1]` -> `la[3] [9]` | input-to-register | arithmetic datapath | l0_dma | 203 (1.81x) | arithmetic 172, multiplexer 15, variable shift 9, reduction / compare 4, bitwise logic 3 | arithmetic: $add a1 b1 y2, $add a2 b1 y3, $add a3 b1 y4, $lt a3 b4 y1, $gt a3 b16 y1, $lt a1 b3 y1, $a; variable shifts: $shr a10 b4 y8; highest fanout on the path 7 | between the grant inputs (free-lane count) and the lane address computation |
| `l0_reader` | 81 | `head [2]` -> `rq_addr [18]` | register-to-output | arithmetic datapath | l0_reader | 453 (5.59x) | arithmetic 395, reduction / compare 34, variable shift 13, bitwise logic 8, multiplexer 3 | arithmetic: $add a3 b1 y4, $mod a32 b3 y32; variable shifts: $shiftx a6 b32 y1; highest fanout on the path 13 | between slot selection (head) and the address / request outputs |
| `drain_fwd_c16` | 68 | `rp [1]` -> `o_data [238]` | register-to-register | control | drain_fwd | 84 (1.24x) | reduction / compare 32, arithmetic 32, multiplexer 20 | arithmetic: $add a16 b1 y16; reductions / compares: $eq a8 b8 y1, $reduce_bool a15 y1; highest fanout on the path 4 | the FIFO read multiplexer into the epilogue register |
| `l0_warb_c3_b16` | 55 | `age[0] [5]` -> `age[1] [7]` | register-to-register | arithmetic datapath | l0_warb | 82 (1.49x) *other endpoint* | multiplexer 33, arithmetic 28, variable shift 13, reduction / compare 8 | arithmetic: $gt a8 b8 y1, $neg a2 y33; variable shifts: $shift a1 b33 y3; multiplexer chain of 4; highest fanout on the path 4 | none needed at this depth per bank; the age comparison grows with clients and age bits |
| `l0_wback_c16` | 49 | `base [2]` -> `w_addr [19]` | register-to-output | arithmetic datapath | l0_wback | 72 (1.47x) | arithmetic 63, variable shift 9 | arithmetic: $add a10 b2 y10, $add a8 b6 y8, $add a10 b10 y10; variable shifts: $shr a10 b4 y8; highest fanout on the path 2 | the region mapping of the row address (base + stride) before the lane outputs |
| `l0_ingress_q16_i4` | 38 | `cfg_pw [2]` -> `cnt [4]` | input-to-register | arithmetic datapath | l0_ingress | 47 (1.24x) | arithmetic 44, multiplexer 3 | arithmetic: $sub a5 b5 y5, $lt a3 b5 y1, $add a5 b3 y5, $sub a5 b3 y5; highest fanout on the path 6 | none needed at this depth; the read multiplexer of a larger buffer is what PE-1.2 compares |
| `mx_feed_8x8_staged` | 19 | `g_unit[0].g_stage.st_rem [1]` -> `wb_valid [2]` | register-to-output | control | mx_feed | 20 (1.05x) | arithmetic 9, multiplexer 9, reduction / compare 2 | arithmetic: $gt a3 b2 y1, $lt a1 b3 y1; highest fanout on the path 2 | none: routing |
| `mx_feed_16x16` | 14 | `ld_idx [1]` -> `wb_k [15]` | input-to-output | arithmetic datapath | mx_feed | 16 (1.14x) | arithmetic 16 | arithmetic: $add a8 b1 y8; highest fanout on the path 0 | none: routing |

Tool: Yosys 0.71+post (git sha1 5628c13240f670b97aaaca3d47940c4afb8ff572, Release, AppleClang clang++ 21.0.0.21000401). word-level longest paths after `proc; flatten; opt -full; wreduce; opt -full`; every operator weighted by its own NAND2 depth in the generic flow (synth/critpath.py). Evidence: operator and module depths SYNTHESIZED (generic gates); path composition ANALYTICAL; no technology timing.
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

## PE-1.3: paths of the read side

Generic gates, measured on the mapped netlist between named groups of ports and the registers (`synth/pe1_3.py`); NAND2 levels, not delays.

<!-- GEN:pe13_paths -->
| job | lane grant -> register | register -> lane request | response -> register | link take -> register | register -> link offer | read request -> read grant | read request -> register | register -> response | write request -> write grant | request -> select |
|---|---|---|---|---|---|---|---|---|---|---|
| dmao_ordered_q16_wb64 | 47 | 0 | 13 | 42 | 22 |  |  |  |  |  |
| dmao_tagged_q16_wb64 | 55 | 0 | 26 | 42 | 20 |  |  |  |  |  |
| dmao_ordered_q16_wb64_form_of_l0_dma | 102 | 0 | 13 | 42 | 24 |  |  |  |  |  |
| dmao_tagged_q16_wb64_form_of_l0_dma | 98 | 0 | 27 | 42 | 20 |  |  |  |  |  |
| rarb_R0_c3 |  |  |  |  |  |  |  |  |  | 8 |
| rarb_R0_c4 |  |  |  |  |  |  |  |  |  | 5 |
| rarb_R1_c3 |  |  |  |  |  |  |  |  |  | 11 |
| rarb_R1_c4 |  |  |  |  |  |  |  |  |  | 15 |
| rarb_R2_c3 |  |  |  |  |  |  |  |  |  | 5 |
| rarb_R2_c4 |  |  |  |  |  |  |  |  |  | 5 |
| rarb_R3_c3 |  |  |  |  |  |  |  |  |  | 51 |
| rarb_R3_c4 |  |  |  |  |  |  |  |  |  | 69 |
| l0_rx_b8x64_R0 |  |  |  |  |  | 57 | 71 | 15 | 158 |  |
| l0_rx_b8x64_R1 |  |  |  |  |  | 68 | 85 | 15 | 157 |  |
| l0_rx_b8x64_R2 |  |  |  |  |  | 50 | 58 | 15 | 149 |  |
| l0_rx_b8x64_R3 |  |  |  |  |  | 104 | 118 | 15 | 149 |  |
| l0_rx_b8x64_R3_two_clients |  |  |  |  |  | 81 | 86 | 15 | 154 |  |
| l0_banked_b8x64_imported |  |  |  |  |  | 54 | 61 | 15 | 158 |  |
| dma_in_c_wb64 | 118 | 0 |  |  |  |  |  |  |  |  |
| dma_bidir_ordered_wb64 | 121 | 0 | 13 | 42 | 26 |  |  |  |  |  |
| dma_bidir_tagged_wb64 | 121 | 0 | 26 | 42 | 22 |  |  |  |  |  |
| read_path_R0_ordered_wb8 |  |  |  | 42 | 20 | 77 | 122 | 17 | 156 |  |
| read_path_R2_ordered_wb8 |  |  |  | 42 | 20 | 70 | 114 | 15 | 148 |  |
| read_path_R3_ordered_wb8 |  |  |  | 42 | 20 | 123 | 168 | 17 | 156 |  |
| read_path_R3_tagged_wb8 |  |  |  | 42 | 18 | 118 | 164 | 15 | 139 |  |
<!-- /GEN -->

**What the measurement found, and what was done.** Written the way `l0_dma` (imported) writes its issue logic - one lane after the other,
each deciding whether it takes a word and then computing that word's L0 address - the read-out engine had a longest path of the same
kind and of similar depth as `l0_dma` (the findings of docs/27 give both): from the remaining-length register through the chain of lane decisions and the address translation into a lane's address
register, with this cycle's bank grants entering at the start of the chain. That path crosses the module boundary: bank arbiter -> grant ->
issue chain -> address translation -> lane register. The engine's issue logic was therefore restructured (parameter `ASEL`, default 1; the
`l0_dma` form is kept as `ASEL = 0` for this comparison): everything that does not depend on the grants of the cycle is prepared from
registers - the L0 addresses of the next words, whether a lane's store has a free slot, how many words are left - and the grants only
select. It is the same function (the unit bench runs both forms against the cycle model), not a pipeline stage: no cycle and no storage is
added. The rows `dmao_*` above are the restructured engine; the engine table of docs/27 and the synthesis table of
`results/pe1_3/analysis.md` give its cost.

**What remains.**

- The engine's longest path is now the address translation alone (a variable shift by the region's bank-group size, a multiplication by the
  bank count and an addition), from the address register to a lane register. A registered address stage would cut it at the cost of one
  cycle at the start of a descriptor and one address register per lane; it was not built, because the same translation sits unregistered
  in `l0_dma`, which this phase must not change, so the subsystem's longest path would not move.
- `l0_dma` still has the long form. Applying the same restructuring to it is a candidate for a later phase and needs its own review
  (imported RTL).
- R3's arbiter is the deepest of the four (ages are compared before the grant); R0 and R2 are a few gates. The arbiter's request-to-select
  depth adds to the engine's grant-to-register depth on the cross-module path; the wrapper rows `read_path_*` measure the two together.
- No registered boundary between the arbiters and the read clients was introduced. Whether one is needed is a question for a timing-driven
  flow with a library; the numbers here cannot decide it.
