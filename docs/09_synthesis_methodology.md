# 09. Synthesis methodology

`synth/run.py` synthesizes the jobs of `synth/modules.yaml` (single modules and integrated subsystems) with Yosys and writes
`results/pe0/synthesis/synth.json` and `synthesis_summary.csv`.

## Generic flow (the method of aix-arch, reused so that the counts are comparable)

```tcl
read_verilog -sv <sources>
hierarchy -top <module>
proc
flatten
synth -top <module>
abc -g NAND
opt_clean
ltp -noff
stat
```

The script calls `run()` of `synth/aix_arch_synth.py` (imported unchanged) for this, so parameters are applied the same way
(rewritten defaults) and cells are counted the same way.

Collected per job: NAND2 count, inverter count, flip-flop count, other logic cells, the gate-equivalent range, the longest
combinational topological path in NAND2 levels, the number and bits of memories Yosys infers before mapping, interface widths (input
and output bits of the top), synthesis runtime, tool version.

**Gate equivalents** (the assumptions of aix-arch, preserved): `ge_high` = NAND2 x 1 + inverter x 0.67 + other cells by weight +
flip-flop x 5.5; `ge_low` = combinational / 1.6 + flip-flop x 4.5.

## What these numbers are not

Evidence class **SYNTHESIZED to generic gates**. They are not TSMC N4 - or any technology's - area, power or timing: no cell library,
no SRAM macro, no wires, no clock tree, no hold fixing, no timing closure. "NAND2 levels on the longest path" is a structural count,
not a delay. Nothing here supports a statement about 1.5 GHz.

## Storage is kept apart

Flip-flops that stand for memory are reported in bits, separately from logic:

- **SRAM**: the L0 banks behind the `l0_bank` interface. In the jobs that contain banks they are reduced to a few words so that the
  interconnect and arbitration can be counted; the bits are subtracted and reported (`storage_bits.sram`).
- **Register files**: operand buffers of the engine, FIFO payload, the ingress buffer's storage (`storage_bits.register_file`).
- Everything else: `ff_logic`, `ge_low_logic` - `ge_high_logic`.

## Results

<!-- GEN:synth_table -->
| job | what | NAND2 | inverters | flip-flops | other cells | NAND2 levels on the longest path | GE range | storage bits SRAM / register file | GE range without storage | interface bits in / out | runtime s | against the aix-arch record |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `l0_warb_c3` | one bank's write arbiter, three clients, no bound | 133 | 124 | 24 | 0 | 28 | 243 - 348 | 0 / 0 | 243 - 348 | 12 / 27 | 0.2 | identical |
| `l0_warb_c3_b16` | one bank's write arbiter, three clients, wait bound 16 (W3) | 310 | 214 | 24 | 0 | 55 | 391 - 585 | 0 / 0 | 391 - 585 | 12 / 27 | 0.2 | identical |
| `l0_warb_c3_b16_a5` | the same with 5-bit ages | 239 | 158 | 15 | 0 | 52 | 283 - 427 | 0 / 0 | 283 - 427 | 12 / 18 | 0.3 | identical |
| `l0_warb_c4` | four clients, no bound | 189 | 173 | 32 | 0 | 36 | 335 - 481 | 0 / 0 | 335 - 481 | 15 / 36 | 0.3 | identical |
| `l0_warb_c4_b16` | four clients, wait bound 16 | 456 | 288 | 32 | 0 | 75 | 550 - 825 | 0 / 0 | 550 - 825 | 15 / 36 | 0.5 | identical |
| `l0_warb_c4_b16_a5` | four clients, wait bound 16, 5-bit ages | 324 | 188 | 20 | 0 | 65 | 371 - 560 | 0 / 0 | 371 - 560 | 15 / 24 | 0.3 | identical |
| `l0_ingress_q16_i4` | ingress buffer, 16 words of 64 bytes (1 KiB), input 4 words per cycle | 137,562 | 15,131 | 8,205 | 0 | 38 | 129,235 - 192,827 | 0 / 8,192 | 92,371 - 147,771 | 2,059 / 2,064 | 6.2 | identical |
| `l0_ingress_q16_i1` | ingress buffer, 16 words, input 1 word per cycle | 63,628 | 7,498 | 8,205 | 0 | 23 | 79,830 - 113,779 | 0 / 8,192 | 42,966 - 68,723 | 519 / 2,062 | 5.1 | identical |
| `l0_banked_b4x64_w0` | banked L0 interconnect, 4 banks, fixed-priority write arbitration (banks reduced to 4 words; their storage is reported apart) | 162,423 | 40,090 | 10,332 | 0 | 75 | 164,796 - 246,109 | 8,192 / 0 | 127,932 - 201,053 | 7,061 / 5,230 | 103.4 | identical |
| `l0_banked_b4x64_w3` | the same with priority levels and a wait bound of 16 (W3) | 164,254 | 51,083 | 10,428 | 0 | 118 | 170,976 - 255,834 | 8,192 / 0 | 134,112 - 210,778 | 7,061 / 5,230 | 105.9 | identical |
| `mx_cell` | one matrix compute cell (48-bit window) | 1,716 | 640 | 91 | 0 | 162 | 1,750 - 2,645 | 0 / 0 | 1,750 - 2,645 | 43 / 91 | 0.5 |  |
| `win2f32` | accumulator window to binary32 converter | 2,093 | 810 | 0 | 0 | 272 | 1,647 - 2,636 | 0 / 0 | 1,647 - 2,636 | 62 / 32 | 1.0 |  |
| `drain_fwd_c16` | result FIFO of 4 rows of 16 binary32 + epilogue register | 8,689 | 5,559 | 2,606 | 0 | 68 | 19,485 - 26,747 | 0 / 2,048 | 10,269 - 15,483 | 1,050 / 527 | 1.4 |  |
| `l0_reader` | L0 reader of the 16x16 point: 5 lanes, 64-byte beats, 6 assembly slots | 98,785 | 26,903 | 4,480 | 0 | 81 | 93,166 - 141,450 | 0 / 0 | 93,166 - 141,450 | 761 / 618 | 13.0 |  |
| `l0_wback_c16` | result writer of the 16x16 point | 2,383 | 1,076 | 772 | 0 | 49 | 5,414 - 7,350 | 0 / 0 | 5,414 - 7,350 | 587 / 627 | 1.4 |  |
| `l0_dma` | DMA write engine of the 16x16 point | 4,169 | 843 | 675 | 0 | 112 | 5,996 - 8,446 | 0 / 0 | 5,996 - 8,446 | 560 / 626 | 1.7 |  |
| `l0_vsyn` | synthetic vector-unit memory client of the 16x16 point (a traffic generator) |  |  |  |  |  |  |  |  |  | FAILED: ERROR: Module `\l0_reader' referenced in module `\l0_vsyn' in cell `\u_rd' is not part of the design. |  |

Tool: Yosys 0.71+post (git sha1 5628c13240f670b97aaaca3d47940c4afb8ff572, Release, AppleClang clang++ 21.0.0.21000401). Method: `read_verilog -sv; hierarchy -top; proc; flatten; synth -top; abc -g NAND; opt_clean; ltp -noff; stat  (synth/aix_arch_synth.py run())`. ge_high: NAND2 1, inverter 0.67, flip-flop 5.5; ge_low: combinational / 1.6, flip-flop 4.5.
Evidence class: SYNTHESIZED to generic gates. Not an area, power or timing of any technology.
<!-- /GEN -->

The jobs of group `reproduce` repeat records of aix-arch phase 5.2.4e.1 with the same tool; the last column says whether every count
is identical. With another Yosys version (CI) the counts are reported and not compared.

## Interface for a technology flow (prepared, not used)

- `python3 synth/run.py --liberty <file.lib> <job>` runs the same front end and maps to a Liberty library (`dfflibmap`, `abc -liberty`,
  `stat -liberty`). No technology library is in this repository and none is required. The path is exercised with
  `synth/lib/generic_test.lib`, a six-cell file whose "areas" are the gate-equivalent weights above; its output means nothing beyond
  showing that the path works.
- SRAM macros: `rtl/memory/l0_bank.v` is the macro boundary (its header says so): one file, the interface of a compiled 1R1W macro
  (read enable, addresses, write enable, mask, registered read of latency 1 or 2). A technology flow replaces that file with a wrapper
  around a macro, or blackboxes the module; nothing else in the RTL knows what a bank is made of.
