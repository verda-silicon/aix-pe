# 33. PE-1.4 design-space results and recommendations for architecture review

> Every table and every numbered finding below is generated from `results/pe1_4/` by `tools/pe1_4_report.py`. Evidence classes:
> RTL-SIMULATED (Verilator; the L1 is the RTL of docs/30 unless a row says "behavioural model"), SYNTHESIZED-GENERIC (Yosys gates; not
> an area, a frequency or a power), PROXY (a traffic pattern standing for a workload class). **Nothing here is selected or frozen.**
> The recommendations are three, they are per workload class, and each is for architecture review.

## What was run

Stages as in docs/29 section 6; lists fixed in `results/pe1_4/manifest.json` before the stages ran (counts in docs/32).

- **S1**, the L1 alone in the unit bench: one factor or one pair at a time around a centre (eight 1R1W banks, two ports, four lanes,
  a link of four words, 16-word store and FIFO, four outstanding requests, round robin), fourteen traffic families on port 0. Sizes
  are in words of the validation target (a 128 x 64 BF16 operand is 256 words of 64 bytes; M rows of 128 BF16 values are 4 M words;
  M result rows are 4 M words). `cycles` is what port 0 needs for its requests.
- **S2 / S3**, the whole subsystem in the C++ harness with the L1 RTL on the DMA links, at 16 x 16 and at the 64 x 64 validation
  target: the PE-1.3 workloads (behavioural model against RTL), the small-M set, the proxies; eight L1 hardware points at reduced
  scale, four at the target.
- **Held out**: other seeds and shapes, run once.

The 64 x 64 BF16 engine is the validation target of these runs. It is not a product decision, and the L1 RTL does not depend on it.

## Findings

<!-- GEN:pe14_findings -->
1. **Small M leaves the array idle, whatever the memory does** (RTL-SIMULATED, 64 x 64, 12 tiles of M x 128 x 64, centre L1). Total cycles go from 2448 at M = 1 to 2700 at M = 64 (1.10 times) while the useful work grows 64 times: matrix utilisation is 0.0098 at M = 1, 0.03902 at M = 4, 0.15311 at M = 16, 0.2986 at M = 32 and 0.56889 at M = 64. A tile's time is set by K and by per-tile overhead, not by M.
2. **Memory traffic per unit of work rises steeply as M falls when the K x N operand is new per tile, and stays moderate when it is resident.** Fresh: 2062.5 L1 bytes per 1,000 useful MAC at M = 1 against 93.75 at M = 64 (22 times). Resident: 229.17 at M = 1 against 65.1 at M = 64 (3.5 times). Operand reuse (words the tiles use per word fetched from L1) is 1.0 for every fresh case and 10.263 at M = 1 down to 1.846 at M = 64 with the resident operand.
3. **At small M the DMA and the link are far from their limit.** Ingress link utilisation (4 words per cycle) is 0.3186 at M = 1 fresh and 0.031 at M = 1 resident; the DMA is busy in 0.3456 and 0.0498 of the cycles. At M = 64 fresh the link is used at 0.5689. Words per descriptor fall from 256.0 (M = 64 fresh) to 23.38 (M = 1 resident): small-M traffic is many short transfers.
4. **The link width matters for full tiles and little for small ones** (64 x 64, fresh operands). One word per cycle instead of four: 2.52 times the cycles at M = 64, 1.45 at M = 4. Two words: 1.34 and 1.03. Two L1 lanes per channel instead of four cost the same as a two-word link (1.34 and 1.03): the lanes bound the rate exactly as the link does.
5. **Without traffic on a second port, single-port banks cost the PE nothing measurable at eight banks.** 1RW against 1R1W, eight banks: total cycles 1.00 to 1.00 of the centre on 17 target-scale runs and 1.00 to 1.00 on 13 reduced-scale runs; four 1RW banks: 1.00 to 1.00. The PE's read and write streams rarely meet in a bank, because the PE reads operands and writes results at different times and the L1 is not the limit.
6. **What does cost cycles at reduced scale is anything that narrows the path** (16 x 16, 13 workloads each): two banks 1.02 to 1.35 of the centre (geometric mean 1.053), two lanes 1.02 to 1.35 (1.053), 4-word buffers with one outstanding request 1.04 to 2.04 (1.215); read latency 2 1.00 to 1.00.
7. **The reorder store has a size below which the read stream cannot fill the link** (RTL-SIMULATED, L1 bench, link of four words, read latency 1). Cycles against the 16-word centre on the GEMM stream: 2.89 with 4 words, 1.47 with 8, 1.00 with 32 and 1.00 with 64. A place is held from the grant until the word is taken, three cycles at read latency 1; the measured points agree with that (4 and 8 words throttle, 16 and more do not; 12 words were not run), and more than 16 buys nothing under a consumer that always takes. Under a consumer that takes 8 of 32 cycles the 4-word store costs 10.28 and the 32-word store 3.98, the latter equal to the 16-word store under the same consumer (3.98).
8. **The receive FIFO matters only when it is as small as the link** (L1 bench): 4 words cost 1.55 on small-M resident traffic and 1.53 on short descriptors, 1.05 on the GEMM stream; 8, 32 and 64 words are indistinguishable from 16 (1.00 to 1.00).
9. **Outstanding requests matter for short transfers and not for long ones** (L1 bench). One request per direction instead of four: 3.60 times the cycles on short descriptors, 1.56 on small-M resident, 1.06 on the GEMM stream. Eight instead of four: 0.84 on short descriptors, 1.00 on the GEMM stream. A channel serves one request at a time on its lanes, so every request costs at least one cycle of its own.
10. **Banks, lanes and link width bound the rate in the same way** (L1 bench, GEMM stream): one / two banks 3.98 / 1.99, one / two lanes 3.98 / 1.99, a link of one / two words 3.98 / 1.99; 16 banks, 8 lanes or an 8-word link with 8 lanes: 1.00, 1.00, 1.00. The centre is limited by its four-word consumer; widening only the L1 side buys nothing.
11. **Traffic on a second port is where the port organisation and the bank count decide** (L1 bench; port 1 issues long reads and short appended writes without pause; PROXY). PE-side cycles against the centre without that traffic, GEMM stream / small-M resident / attention-like PROXY: eight 1R1W banks 1.00 / 1.00 / 1.00; eight 1RW banks 1.19 / 1.49 / 1.08; four 1RW banks 2.20 / 2.93 / 2.15; two 1RW banks 4.38 / 5.84 / 4.28; two 1R1W banks 3.41 / 3.81 / 3.96.
12. **With single-port banks and a busy second port, levels with a bound protect the PE; a fixed order does not** (L1 bench, eight banks, the same second-port traffic, small-M resident traffic on port 0; cycles against the centre without that traffic). 1RW: R1 round robin 1.49; R2 fixed order 1.51 (its order is every read channel before every write channel, so the PE's writes wait behind the second port's reads); R3 with port 0 on the first level and bound 4 / 16: 1.33 / 1.10. The price is the second port's wait: its longest read takes 189 / 187 cycles under R3 against 149 under R1. With 1R1W banks the policy does not show: 1.00, 1.00, 1.00, 1.00. R0 and R2 give no bound on waiting to every channel (FORMAL: counterexamples, docs/32).
13. **In the integrated runs the second port costs the PE little, because the PE is not memory-bound there** (28 runs with the behavioural traffic source on port 1, both scales): total cycles 1.00 to 1.02 of the same run without it, while port 1 read 106516 words (each compared, 0 errors) and wrote 32928. The large factors of the L1 bench are for a PE side that asks for words in every cycle.
14. **The RTL L1 behaves close to the behavioural model of PE-1.3 on the PE-1.3 workloads**: 19 pairs, total cycles -0.8 % to +4.8 % against the model at its default latencies; the largest difference is on r8_irregular_red_b4 (export tiles: 250 against 262 cycles), a base of short transfers, where each request costs the channel a cycle of its own.
15. **The channels' stores are the cost, and they are flip-flops in this flow** (SYNTHESIZED-GENERIC, 64-byte words; not an area). Read channel without payload: 53337 GE with a 4-word store, 100717 with 8, 210255 with 16, 415121 with 32: the multiplexers of a store with four read and four write positions grow with words times width. Write channel: 53115 / 106260 / 221429 / 401035 GE at 4 / 8 / 16 / 32 words. The interconnect for two ports and eight banks: 286358 GE (1R1W), 295761 (1RW).
16. **The write channel has the deepest path of the new modules** (generic NAND2 levels, register to register): write channel 104 (8-byte words) and 104 overall at 64 bytes, read channel 63 and 68, interconnect 42 / 42. The write channel refills a lane in the cycle of its grant (grant, free lane, words to dispatch, FIFO read, lane register); that is the path a registered boundary would cut, at the cost of one lane-cycle per word. No timing statement follows from these levels.
17. **The arbiter with levels and a bound deepens with the number of channels on a bank** (generic NAND2 levels of one bank's arbiter): R1 round robin 4 / 22 / 30 at two / four / six channels, R3 25 / 75 / 123. With 1R1W banks two ports put two channels on an arbiter; with 1RW banks four. The interconnect for two ports and eight banks: 42 levels (1R1W, R1), 55 (1RW, R1), 109 (1RW, R3).
18. **Integrated at 8 x 8, the L1 control logic is comparable to the subsystem it serves**: 562094 GE without payload for the PE-1.3 subsystem, 737060 with the two-port L1 (1R1W) and 738572 with 1RW banks; longest path 311 against 301 NAND2 levels. The comparison is at 8-byte words and a small array: at 64-byte words the L1's stores weigh more.
<!-- /GEN -->

## Small-M GEMM (set W-M)

FULL tiles of M x 128 x 64 on the 64 x 64 array, twelve tiles, one read-out per tile. "Fresh": both operands new per tile. "Resident":
the 128 x 64 operand is loaded once and stays in L0; a new M x 128 operand per tile. The four measures of docs/29: matrix utilisation;
operand reuse; memory traffic (L1 words per tile, L1 bytes per 1,000 useful multiply-accumulates); DMA efficiency (descriptors, words
per descriptor, words per cycle, link utilisation, words per busy cycle).

<!-- GEN:pe14_target_small_m -->
| M | residency | L1 hardware point | total cycles (12 tiles) | matrix utilisation (useful MAC per cell and cycle) | operand reuse (words used by tiles / words from L1) | L1 words read per tile | written per tile | L1 bytes per 1,000 useful MAC | DMA-in descriptors | words per descriptor | DMA-in words per cycle | ingress link utilisation | words per busy DMA cycle | DMA-in busy fraction | passed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | fresh | 8 banks 1R1W (centre) | 2448 | 0.0098 | 1.0 | 260.0 | 4.0 | 2062.5 | 24 | 130.0 | 1.2745 | 0.3186 | 3.688 | 0.3456 | yes |
| 2 | fresh | 8 banks 1R1W (centre) | 2452 | 0.01958 | 1.0 | 264.0 | 8.0 | 1062.5 | 24 | 132.0 | 1.292 | 0.323 | 3.692 | 0.3499 | yes |
| 4 | fresh | 8 banks 1R1W (centre) | 2460 | 0.03902 | 1.0 | 272.0 | 16.0 | 562.5 | 24 | 136.0 | 1.3268 | 0.3317 | 3.701 | 0.3585 | yes |
| 8 | fresh | 8 banks 1R1W (centre) | 2476 | 0.07754 | 1.0 | 288.0 | 32.0 | 312.5 | 24 | 144.0 | 1.3958 | 0.3489 | 3.716 | 0.3756 | yes |
| 16 | fresh | 8 banks 1R1W (centre) | 2508 | 0.15311 | 1.0 | 320.0 | 64.0 | 187.5 | 24 | 160.0 | 1.5311 | 0.3828 | 3.743 | 0.4091 | yes |
| 32 | fresh | 8 banks 1R1W (centre) | 2572 | 0.2986 | 1.0 | 384.0 | 128.0 | 125.0 | 24 | 192.0 | 1.7916 | 0.4479 | 3.783 | 0.4736 | yes |
| 64 | fresh | 8 banks 1R1W (centre) | 2700 | 0.56889 | 1.0 | 512.0 | 256.0 | 93.75 | 24 | 256.0 | 2.2756 | 0.5689 | 3.793 | 0.6 | yes |
| 1 | resident K x N operand | 8 banks 1R1W (centre) | 2448 | 0.0098 | 10.263 | 25.33 | 4.0 | 229.17 | 13 | 23.38 | 0.1242 | 0.031 | 2.492 | 0.0498 | yes |
| 2 | resident K x N operand | 8 banks 1R1W (centre) | 2452 | 0.01958 | 9.0 | 29.33 | 8.0 | 145.83 | 13 | 27.08 | 0.1436 | 0.0359 | 2.647 | 0.0542 | yes |
| 4 | resident K x N operand | 8 banks 1R1W (centre) | 2460 | 0.03902 | 7.286 | 37.33 | 16.0 | 104.17 | 13 | 34.46 | 0.1821 | 0.0455 | 2.854 | 0.0638 | yes |
| 8 | resident K x N operand | 8 banks 1R1W (centre) | 2476 | 0.07754 | 5.4 | 53.33 | 32.0 | 83.33 | 13 | 49.23 | 0.2585 | 0.0646 | 3.122 | 0.0828 | yes |
| 16 | resident K x N operand | 8 banks 1R1W (centre) | 2508 | 0.15311 | 3.75 | 85.33 | 64.0 | 72.92 | 13 | 78.77 | 0.4083 | 0.1021 | 3.402 | 0.12 | yes |
| 32 | resident K x N operand | 8 banks 1R1W (centre) | 2572 | 0.2986 | 2.571 | 149.33 | 128.0 | 67.71 | 13 | 137.85 | 0.6967 | 0.1742 | 3.635 | 0.1917 | yes |
| 64 | resident K x N operand | 8 banks 1R1W (centre) | 2700 | 0.56889 | 1.846 | 277.33 | 256.0 | 65.1 | 13 | 256.0 | 1.2326 | 0.3081 | 3.79 | 0.3252 | yes |
<!-- /GEN -->

Other L1 points and link widths on two of these workloads, and the whole set on single-port banks:

<!-- GEN:pe14_target_hw -->
| workload (64 x 64) | L1 hardware point | link words per cycle | total cycles | against the centre run | matrix utilisation | ingress link utilisation | tile cycles waiting for the DMA | PE read lanes: cycles waiting for a bank | PE write lanes | passed |
|---|---|---|---|---|---|---|---|---|---|---|
| t64_m1_fresh | 8 banks 1RW | 4 | 2448 | 1.0 | 0.0098 | 0.3186 | 76 | 0 | 0 | yes |
| t64_m1_resident | 8 banks 1RW | 4 | 2448 | 1.0 | 0.0098 | 0.031 | 72 | 0 | 0 | yes |
| t64_m2_fresh | 8 banks 1RW | 4 | 2452 | 1.0 | 0.01958 | 0.323 | 77 | 0 | 0 | yes |
| t64_m2_resident | 8 banks 1RW | 4 | 2452 | 1.0 | 0.01958 | 0.0359 | 73 | 0 | 0 | yes |
| t64_m4_fresh | 8 banks 1R1W (centre) | 4 | 2460 | 1.0 | 0.03902 | 0.3317 | 79 | 0 | 0 | yes |
| t64_m4_fresh | 8 banks 1RW | 4 | 2460 | 1.0 | 0.03902 | 0.3317 | 79 | 0 | 0 | yes |
| t64_m4_resident | 8 banks 1RW | 4 | 2460 | 1.0 | 0.03902 | 0.0455 | 75 | 0 | 0 | yes |
| t64_m8_fresh | 8 banks 1RW | 4 | 2476 | 1.0 | 0.07754 | 0.3489 | 83 | 0 | 0 | yes |
| t64_m8_resident | 8 banks 1RW | 4 | 2476 | 1.0 | 0.07754 | 0.0646 | 79 | 0 | 0 | yes |
| t64_m16_fresh | 8 banks 1RW | 4 | 2508 | 1.0 | 0.15311 | 0.3828 | 91 | 0 | 0 | yes |
| t64_m16_resident | 8 banks 1RW | 4 | 2508 | 1.0 | 0.15311 | 0.1021 | 87 | 0 | 0 | yes |
| t64_m32_fresh | 8 banks 1RW | 4 | 2572 | 1.0 | 0.2986 | 0.4479 | 107 | 0 | 0 | yes |
| t64_m32_resident | 8 banks 1RW | 4 | 2572 | 1.0 | 0.2986 | 0.1742 | 103 | 0 | 0 | yes |
| t64_m64_fresh | 8 banks 1R1W (centre) | 4 | 2700 | 1.0 | 0.56889 | 0.5689 | 139 | 0 | 0 | yes |
| t64_m64_fresh | 8 banks 1RW | 4 | 2700 | 1.0 | 0.56889 | 0.5689 | 139 | 0 | 0 | yes |
| t64_m64_resident | 8 banks 1RW | 4 | 2700 | 1.0 | 0.56889 | 0.3081 | 135 | 6 | 0 | yes |
| t64_m4_fresh | 4 banks 1RW | 4 | 2460 | 1.0 | 0.03902 | 0.3317 | 79 | 0 | 0 | yes |
| t64_m4_fresh | 8 banks 1R1W, 2 lanes | 4 | 2531 | 1.029 | 0.03793 | 0.3224 | 354 | 0 | 0 | yes |
| t64_m4_fresh | 8 banks 1R1W (centre) | 1 | 3566 | 1.45 | 0.02692 | 0.9153 | 2478 | 0 | 0 | yes |
| t64_m4_fresh | 8 banks 1R1W (centre) | 2 | 2531 | 1.029 | 0.03793 | 0.6448 | 354 | 0 | 0 | yes |
| t64_m64_fresh | 4 banks 1RW | 4 | 2700 | 1.0 | 0.56889 | 0.5689 | 139 | 88 | 88 | yes |
| t64_m64_fresh | 8 banks 1R1W, 2 lanes | 4 | 3606 | 1.336 | 0.42596 | 0.426 | 1626 | 0 | 0 | yes |
| t64_m64_fresh | 8 banks 1R1W (centre) | 1 | 6806 | 2.521 | 0.22568 | 0.9027 | 4698 | 0 | 0 | yes |
| t64_m64_fresh | 8 banks 1R1W (centre) | 2 | 3606 | 1.336 | 0.42596 | 0.8519 | 1626 | 0 | 0 | yes |
<!-- /GEN -->

Planned target runs that did not pass:

<!-- GEN:pe14_target_failed -->
| planned run | what came out |
|---|---|
| t4_t64_split_post_b8_pe1_3_base_export_tiles_c | t4_t64_split_post_b8_pe1_3_base_export_tiles_c: the workload uses 1179648 bytes of L1; the lower half of this L1 is 1048576 |
<!-- /GEN -->

## Workload proxies (set W-P)

**A proxy is a memory-traffic pattern. It is not an implemented capability.** The hardware in these runs is the matrix engine, the L0
subsystem, the two DMA engines and the L1 of this phase; the tiles are ordinary GEMM tiles. The names say which workload class a
pattern stands for:

| Proxy | The pattern (what is run) | What a workload of that name would need and this repository does not have |
|---|---|---|
| grouped expert GEMM | several 128 x 64 operand blocks used in groups of tiles; a block that is not in L0 is fetched from L1; M = 4; results exported per tile | a router that selects experts per token; top-k gating; batching of tokens by expert; any statistics of a real model's routing (the groups here are a fixed sequence) |
| weight-resident FFN | two 128 x 64 operand blocks, each loaded once and used by eight tiles with a new 4 x 128 operand per tile; results exported | a second layer fed by the first; an activation function; biases; a real layer's dimensions (far larger than one tile); quantization |
| attention-like | the 4 x 128 operand resident; a new 128 x 64 operand per tile from L1; results exported; on L1 port 1, long reads and short appended writes from a behavioural source | a softmax; a key / value cache with its addressing; variable sequence length; any attention kernel |

<!-- GEN:pe14_target_proxy -->
| PROXY | traffic source on port 1 | L1 hardware point | total cycles | matrix utilisation | operand reuse | L1 words read per tile | written per tile | L1 bytes per 1,000 useful MAC | ingress link utilisation | words read on port 1 | written on port 1 | port 1 errors | PE read lanes: cycles waiting for a bank | PE write lanes | passed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| grouped expert GEMM | no | 8 banks 1R1W (centre) | 3033 | 0.03956 | 2.684 | 101.33 | 16.0 | 229.17 | 0.1253 | 0 | 0 | 0 | 0 | 0 | yes |
| grouped expert GEMM | yes | 8 banks 1R1W (centre) | 3039 | 0.03949 | 2.684 | 101.33 | 16.0 | 229.17 | 0.125 | 9940 | 2704 | 0 | 16 | 2 | yes |
| grouped expert GEMM | no | 8 banks 1RW | 3033 | 0.03956 | 2.684 | 101.33 | 16.0 | 229.17 | 0.1253 | 0 | 0 | 0 | 0 | 3 | yes |
| grouped expert GEMM | yes | 8 banks 1RW | 3043 | 0.03943 | 2.684 | 101.33 | 16.0 | 229.17 | 0.1249 | 9148 | 2696 | 0 | 54 | 7 | yes |
| weight-resident FFN | no | 8 banks 1R1W (centre) | 3224 | 0.0397 | 5.667 | 48.0 | 16.0 | 125.0 | 0.0596 | 0 | 0 | 0 | 0 | 0 | yes |
| weight-resident FFN | yes | 8 banks 1R1W (centre) | 3231 | 0.03962 | 5.667 | 48.0 | 16.0 | 125.0 | 0.0594 | 10568 | 2872 | 0 | 9 | 3 | yes |
| weight-resident FFN | no | 8 banks 1RW | 3224 | 0.0397 | 5.667 | 48.0 | 16.0 | 125.0 | 0.0596 | 0 | 0 | 0 | 1 | 1 | yes |
| weight-resident FFN | yes | 8 banks 1RW | 3233 | 0.03959 | 5.667 | 48.0 | 16.0 | 125.0 | 0.0594 | 9748 | 2872 | 0 | 27 | 7 | yes |
| attention-like | no | 8 banks 1R1W (centre) | 2460 | 0.03902 | 1.057 | 257.33 | 16.0 | 533.85 | 0.3138 | 0 | 0 | 0 | 0 | 0 | yes |
| attention-like | yes | 8 banks 1R1W (centre) | 2466 | 0.03893 | 1.057 | 257.33 | 16.0 | 533.85 | 0.3131 | 8056 | 2192 | 0 | 30 | 2 | yes |
| attention-like | no | 8 banks 1RW | 2460 | 0.03902 | 1.057 | 257.33 | 16.0 | 533.85 | 0.3138 | 0 | 0 | 0 | 1 | 0 | yes |
| attention-like | yes | 8 banks 1RW | 2470 | 0.03887 | 1.057 | 257.33 | 16.0 | 533.85 | 0.3126 | 7420 | 2184 | 0 | 104 | 6 | yes |
<!-- /GEN -->

## L1 hardware points at reduced scale

Thirteen workloads at 16 x 16 (ten small-M, three PROXY) on each of the eight L1 points:

<!-- GEN:pe14_reduced_hw -->
| L1 hardware point | runs (small-M and PROXY, 16 x 16) | pass | total cycles against the centre: geometric mean | worst (workload) | best |
|---|---|---|---|---|---|
| 8 banks 1R1W (centre) | 13 | 13 | 1.0 | 1.0 (r16_m1_fresh) | 1.0 |
| 8 banks 1RW | 13 | 13 | 1.0 | 1.0 (r16_m1_fresh) | 1.0 |
| 4 banks 1RW | 13 | 13 | 1.0 | 1.002 (r16_m16_fresh) | 1.0 |
| 2 banks 1R1W | 13 | 13 | 1.053 | 1.346 (r16_m16_fresh) | 1.021 |
| 8 banks 1R1W, read latency 2 | 13 | 13 | 1.001 | 1.001 (r16_proxy_grouped_expert) | 1.001 |
| 8 banks 1R1W, 2 lanes | 13 | 13 | 1.053 | 1.346 (r16_m16_fresh) | 1.021 |
| 8 banks 1R1W, 4-word buffers, 1 outstanding | 13 | 13 | 1.215 | 2.037 (r16_m16_fresh) | 1.042 |
| 8 banks 1RW, R3 bound 8 | 13 | 13 | 1.0 | 1.0 (r16_m1_fresh) | 1.0 |
<!-- /GEN -->

One factor at a time on the centre, and the behavioural traffic source on port 1:

<!-- GEN:pe14_reduced_factors -->
| workload (16 x 16) | experiment | L1 hardware point | total cycles | against the centre run | words read on port 1 | written on port 1 | port 1 errors | PE read lanes: cycles waiting for a bank | PE write lanes | passed |
|---|---|---|---|---|---|---|---|---|---|---|
| r16_proxy_grouped_expert | proxy with system port traffic | 8 banks 1R1W (centre) | 779 | 1.003 | 2452 | 696 | 0 | 7 | 3 | yes |
| r16_proxy_grouped_expert | proxy with system port traffic | 8 banks 1RW | 779 | 1.003 | 2260 | 688 | 0 | 20 | 9 | yes |
| r16_proxy_grouped_expert | proxy with system port traffic | 4 banks 1RW | 796 | 1.024 | 1632 | 600 | 0 | 170 | 86 | yes |
| r16_proxy_grouped_expert | proxy with system port traffic | 8 banks 1RW, R3 bound 8 | 777 | 1.0 | 2388 | 624 | 0 | 3 | 23 | yes |
| r16_proxy_weight_resident_ffn | proxy with system port traffic | 8 banks 1R1W (centre) | 826 | 1.002 | 2600 | 736 | 0 | 6 | 3 | yes |
| r16_proxy_weight_resident_ffn | proxy with system port traffic | 8 banks 1RW | 825 | 1.001 | 2392 | 728 | 0 | 14 | 7 | yes |
| r16_proxy_weight_resident_ffn | proxy with system port traffic | 4 banks 1RW | 843 | 1.023 | 1856 | 648 | 0 | 106 | 70 | yes |
| r16_proxy_weight_resident_ffn | proxy with system port traffic | 8 banks 1RW, R3 bound 8 | 824 | 1.0 | 2572 | 668 | 0 | 1 | 18 | yes |
| r16_proxy_attention_like | proxy with system port traffic | 8 banks 1R1W (centre) | 826 | 1.002 | 2604 | 736 | 0 | 12 | 2 | yes |
| r16_proxy_attention_like | proxy with system port traffic | 8 banks 1RW | 825 | 1.001 | 2408 | 728 | 0 | 34 | 6 | yes |
| r16_proxy_attention_like | proxy with system port traffic | 4 banks 1RW | 843 | 1.023 | 1392 | 592 | 0 | 373 | 111 | yes |
| r16_proxy_attention_like | proxy with system port traffic | 8 banks 1RW, R3 bound 8 | 824 | 1.0 | 2512 | 608 | 0 | 3 | 6 | yes |
| r16_m1_fresh | link width 1 | 8 banks 1R1W (centre) | 1180 | 1.453 | 0 | 0 | 0 | 0 | 0 | yes |
| r16_m1_fresh | link width 2 | 8 banks 1R1W (centre) | 829 | 1.021 | 0 | 0 | 0 | 0 | 0 | yes |
| r16_m1_fresh | export rows | 8 banks 1R1W (centre) | 812 | 1.0 | 0 | 0 | 0 | 0 | 0 | yes |
| r16_m1_fresh | small m with system port traffic | 8 banks 1R1W (centre) | 813 | 1.001 | 2540 | 928 | 0 | 9 | 0 | yes |
| r16_m1_fresh | small m with system port traffic | 8 banks 1RW | 815 | 1.004 | 2316 | 924 | 0 | 41 | 5 | yes |
| r16_m4_fresh | link width 1 | 8 banks 1R1W (centre) | 1390 | 1.687 | 0 | 0 | 0 | 0 | 0 | yes |
| r16_m4_fresh | link width 2 | 8 banks 1R1W (centre) | 847 | 1.028 | 0 | 0 | 0 | 0 | 0 | yes |
| r16_m4_fresh | export rows | 8 banks 1R1W (centre) | 827 | 1.004 | 0 | 0 | 0 | 0 | 0 | yes |
| r16_m4_fresh | small m with system port traffic | 8 banks 1R1W (centre) | 825 | 1.001 | 2608 | 944 | 0 | 13 | 0 | yes |
| r16_m4_fresh | small m with system port traffic | 8 banks 1RW | 825 | 1.001 | 2360 | 936 | 0 | 49 | 9 | yes |
| r16_m16_fresh | link width 1 | 8 banks 1R1W (centre) | 2230 | 2.557 | 0 | 0 | 0 | 0 | 0 | yes |
| r16_m16_fresh | link width 2 | 8 banks 1R1W (centre) | 1174 | 1.346 | 0 | 0 | 0 | 0 | 0 | yes |
| r16_m16_fresh | export rows | 8 banks 1R1W (centre) | 933 | 1.07 | 0 | 0 | 0 | 0 | 0 | yes |
| r16_m16_fresh | small m with system port traffic | 8 banks 1R1W (centre) | 876 | 1.005 | 2792 | 1000 | 0 | 20 | 21 | yes |
| r16_m16_fresh | small m with system port traffic | 8 banks 1RW | 878 | 1.007 | 2300 | 972 | 0 | 150 | 110 | yes |
| r16_m4_resident | link width 1 | 8 banks 1R1W (centre) | 895 | 1.086 | 0 | 0 | 0 | 0 | 0 | yes |
| r16_m4_resident | link width 2 | 8 banks 1R1W (centre) | 847 | 1.028 | 0 | 0 | 0 | 0 | 0 | yes |
| r16_m4_resident | export rows | 8 banks 1R1W (centre) | 827 | 1.004 | 0 | 0 | 0 | 0 | 0 | yes |
| r16_m4_resident | small m with system port traffic | 8 banks 1R1W (centre) | 825 | 1.001 | 2616 | 936 | 0 | 6 | 0 | yes |
| r16_m4_resident | small m with system port traffic | 8 banks 1RW | 826 | 1.002 | 2348 | 940 | 0 | 8 | 7 | yes |
| r16_proxy_grouped_expert | link width 1 | 8 banks 1R1W (centre) | 848 | 1.091 | 0 | 0 | 0 | 0 | 0 | yes |
| r16_proxy_grouped_expert | link width 2 | 8 banks 1R1W (centre) | 800 | 1.03 | 0 | 0 | 0 | 0 | 0 | yes |
| r16_proxy_grouped_expert | export rows | 8 banks 1R1W (centre) | 780 | 1.004 | 0 | 0 | 0 | 0 | 0 | yes |
| r16_proxy_grouped_expert | proxy with heavy system port traffic | 8 banks 1R1W (centre) | 778 | 1.001 | 2468 | 888 | 0 | 6 | 0 | yes |
| r16_proxy_grouped_expert | proxy with heavy system port traffic | 8 banks 1RW | 778 | 1.001 | 2220 | 888 | 0 | 24 | 8 | yes |
<!-- /GEN -->

## The PE-1.3 workloads: behavioural model against RTL L1

The same derived workload, once with the behavioural L1 model at its default latencies (as in PE-1.3) and once with the RTL L1. In
every RTL run the L0 and the L1 image equal the functional reference and no monitor reports a violation.

<!-- GEN:pe14_model_rtl -->
| base (PE-1.3) | read-out | L1 hardware point | total cycles, behavioural model | total cycles, RTL L1 | difference |
|---|---|---|---|---|---|
| r8_fresh_post_b4 | tiles | 8 banks 1R1W (centre) | 572 | 576 | +0.7 % |
| r8_fresh_post_b4 | tiles | 8 banks 1RW | 572 | 576 | +0.7 % |
| r8_split_post2_b4 | tiles | 8 banks 1R1W (centre) | 625 | 629 | +0.6 % |
| r8_split_post2_b4 | tiles | 8 banks 1RW | 625 | 629 | +0.6 % |
| r8_irregular_red_b4 | tiles | 8 banks 1R1W (centre) | 250 | 262 | +4.8 % |
| r8_irregular_red_b4 | tiles | 8 banks 1RW | 250 | 262 | +4.8 % |
| r8_chain_b4 | tiles | 8 banks 1R1W (centre) | 716 | 720 | +0.6 % |
| r8_chain_b4 | tiles | 8 banks 1RW | 716 | 720 | +0.6 % |
| r16_b8_w3 | tiles | 8 banks 1R1W (centre) | 1890 | 1894 | +0.2 % |
| r16_b8_w3 | tiles | 8 banks 1RW | 1890 | 1894 | +0.2 % |
| r16_b4_w3 | tiles | 8 banks 1R1W (centre) | 2637 | 2684 | +1.8 % |
| r16_b4_w3 | tiles | 8 banks 1RW | 2637 | 2685 | +1.8 % |
| r8_fresh_post_b4 | rows partial | 8 banks 1R1W (centre) | 591 | 586 | -0.8 % |
| r8_fresh_post_b4 | rows partial | 8 banks 1RW | 591 | 586 | -0.8 % |
| r8_irregular_red_b4 | rows partial | 8 banks 1R1W (centre) | 252 | 263 | +4.4 % |
| r8_irregular_red_b4 | rows partial | 8 banks 1RW | 252 | 263 | +4.4 % |
| t64_fresh_post2_b8 | tiles | 8 banks 1R1W (centre) | 3562 | 3566 | +0.1 % |
| t64_fresh_post2_b8 | tiles | 8 banks 1R1W, 8,192 words per bank | 3562 | 3566 | +0.1 % |
| t64_split_post_b8 | tiles | 8 banks 1R1W, 8,192 words per bank | 5053 | 5057 | +0.1 % |
<!-- /GEN -->

## Held out

<!-- GEN:pe14_heldout -->
| workload (held out) | set | L1 hardware point | total cycles | matrix utilisation | operand reuse | L1 bytes per 1,000 useful MAC | ingress link utilisation | L0 image = reference | L1 image = reference | passed |
|---|---|---|---|---|---|---|---|---|---|---|
| t64_m4_fresh_heldout | W-M | 8 banks 1R1W (centre) | 2078 | 0.0385 | 1.0 | 562.5 | 0.3272 | yes | yes | yes |
| t64_m4_fresh_heldout | W-M | 8 banks 1RW | 2078 | 0.0385 | 1.0 | 562.5 | 0.3272 | yes | yes | yes |
| t64_m24_resident_heldout | W-M | 8 banks 1R1W (centre) | 1646 | 0.16403 | 2.292 | 122.22 | 0.175 | yes | yes | yes |
| t64_m24_resident_heldout | W-M | 8 banks 1RW | 1646 | 0.16403 | 2.292 | 122.22 | 0.175 | yes | yes | yes |
| r16_m3_fresh_heldout | W-M | 8 banks 1R1W (centre) | 550 | 0.08591 | 0.95 | 1333.33 | 0.3818 | yes | yes | yes |
| r16_m3_fresh_heldout | W-M | 8 banks 1RW | 550 | 0.08591 | 0.95 | 1333.33 | 0.3818 | yes | yes | yes |
| r16_m6_resident_heldout | W-M | 8 banks 1R1W (centre) | 738 | 0.22764 | 3.08 | 273.81 | 0.1355 | yes | yes | yes |
| r16_m6_resident_heldout | W-M | 8 banks 1RW | 738 | 0.22764 | 3.08 | 273.81 | 0.1355 | yes | yes | yes |
| r16_proxy_grouped_expert_heldout | W-P (grouped expert GEMM PROXY) | 8 banks 1R1W (centre) | 722 | 0.07756 | 1.8 | 750.0 | 0.1939 | yes | yes | yes |
| r16_proxy_grouped_expert_heldout | W-P (grouped expert GEMM PROXY) | 8 banks 1RW | 722 | 0.07756 | 1.8 | 750.0 | 0.1939 | yes | yes | yes |
| t64_proxy_attention_like_heldout | W-P (attention-like PROXY) | 8 banks 1R1W (centre) | 2070 | 0.01932 | 1.028 | 1034.38 | 0.3101 | yes | yes | yes |
| t64_proxy_attention_like_heldout | W-P (attention-like PROXY) | 8 banks 1RW | 2070 | 0.01932 | 1.028 | 1034.38 | 0.3101 | yes | yes | yes |
<!-- /GEN -->

## The L1 alone (stage S1)

The centre on every traffic family:

<!-- GEN:pe14_screen_centre -->
| traffic | what | cycles | words per cycle (both streams) | link utilisation | request to first word: min / mean / max | write request to acknowledgment: mean / max | last word to acknowledgment: max | store max (of 16) | FIFO max (of 16) |
|---|---|---|---|---|---|---|---|---|---|
| GEMM stream | high-throughput GEMM: per tile two 256-word operand reads and one 256-word result write | 1352 | 5.6805 | 0.7101 | 4 / 173.3 / 193 | 67.0 / 67 | 3 | 8 | 4 |
| M 1 fresh | small-M GEMM, M = 1, every operand new: reads of 4 and 256 words, a write of 4 words per tile | 789 | 4.0152 | 0.5019 | 4 / 87.17 / 129 | 4.0 / 4 | 3 | 8 | 4 |
| M 4 fresh | small-M GEMM, M = 4, every operand new: reads of 16 and 256 words, a write of 16 words per tile | 828 | 4.1739 | 0.5217 | 4 / 91.42 / 132 | 7.0 / 7 | 3 | 8 | 4 |
| M 16 fresh | small-M GEMM, M = 16, every operand new: reads of 64 and 256 words, a write of 64 words per tile | 984 | 4.6829 | 0.5854 | 4 / 108.42 / 144 | 19.0 / 19 | 3 | 8 | 4 |
| M 1 resident | small-M GEMM, M = 1, the 256-word operand read once: a read and a write of 4 words per tile | 103 | 4.3495 | 0.5437 | 4 / 11.56 / 67 | 4.0 / 4 | 3 | 8 | 4 |
| M 4 resident | small-M GEMM, M = 4, the 256-word operand read once: a read and a write of 16 words per tile | 172 | 5.9535 | 0.7442 | 4 / 18.64 / 73 | 7.0 / 7 | 3 | 8 | 4 |
| M 16 resident | small-M GEMM, M = 16, the 256-word operand read once: a read and a write of 64 words per tile | 472 | 7.0508 | 0.8814 | 4 / 50.32 / 97 | 19.0 / 19 | 3 | 8 | 4 |
| M 4 fresh, 140 cycles apart | small-M GEMM, M = 4, every operand new: reads of 16 and 256 words, a write of 16 words per tile | 1642 | 2.1048 | 0.2631 | 4 / 5.5 / 7 | 7.0 / 7 | 3 | 8 | 4 |
| M 4 resident, 140 cycles apart | small-M GEMM, M = 4, the 256-word operand read once: a read and a write of 16 words per tile | 3400 | 0.3012 | 0.0376 | 4 / 4.0 / 4 | 7.0 / 7 | 3 | 8 | 4 |
| PROXY grouped expert | PROXY grouped expert GEMM: per group one 256-word read, then three tiles with a 16-word read and a 16-word write | 468 | 4.5128 | 0.5641 | 4 / 56.42 / 73 | 7.0 / 7 | 3 | 8 | 4 |
| PROXY weight-resident FFN | PROXY weight-resident FFN: two 256-word reads in all; per tile a 16-word read and a 16-word write | 220 | 5.2364 | 0.6545 | 4 / 27.73 / 73 | 7.0 / 7 | 3 | 8 | 4 |
| PROXY attention-like | PROXY attention-like: per tile a 256-word read and a 16-word write | 780 | 4.1846 | 0.5231 | 4 / 160.83 / 193 | 7.0 / 7 | 3 | 8 | 4 |
| short descriptors | short descriptors: 48 tiles with a 4-word read and a 4-word write | 68 | 5.6471 | 0.7059 | 4 / 4.0 / 4 | 4.0 / 4 | 3 | 8 | 4 |
| one bank | adversarial: one-word requests that all name bank 0 | 83 | 1.5422 | 0.1928 | 4 / 4.0 / 4 | 4.0 / 4 | 3 | 2 | 1 |
<!-- /GEN -->

Cycles of port 0 relative to the centre on the same family (1.00 = the centre):

<!-- GEN:pe14_screen_factors -->
| factor | point | GEMM stream | M 1 fresh | M 4 fresh | M 16 fresh | M 4 resident | M 4 fresh, 140 cycles apart | PROXY grouped expert | PROXY weight-resident FFN | PROXY attention-like | short descriptors | one bank | geometric mean (14 families) | worst | pass | runs |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| banks | 1 banks | 3.98 | 3.97 | 3.97 | 3.98 | 3.86 | 2.0 | 3.95 | 3.89 | 3.97 | 3.0 | 1.0 | 3.01 | 3.98 | 14 | 14 |
| banks | 2 banks | 1.99 | 1.99 | 1.99 | 1.99 | 1.95 | 1.04 | 1.98 | 1.96 | 1.99 | 1.56 | 1.0 | 1.68 | 1.99 | 14 | 14 |
| banks | 4 banks | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 14 | 14 |
| banks | 16 banks | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 14 | 14 |
| port organisation | 1RW | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.1 | 1.58 | 1.04 | 1.58 | 14 | 14 |
| read latency | latency 2 | 1.0 | 1.0 | 1.0 | 1.0 | 1.01 | 1.0 | 1.0 | 1.0 | 1.0 | 1.18 | 1.19 | 1.03 | 1.19 | 14 | 14 |
| lanes | 1 lanes | 3.98 | 3.97 | 3.97 | 3.98 | 3.86 | 2.0 | 3.95 | 3.89 | 3.97 | 3.0 | 1.0 | 3.01 | 3.98 | 14 | 14 |
| lanes | 2 lanes | 1.99 | 1.99 | 1.99 | 1.99 | 1.95 | 1.04 | 1.98 | 1.96 | 1.99 | 1.56 | 1.0 | 1.68 | 1.99 | 14 | 14 |
| lanes | 8 lanes | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 14 | 14 |
| link width | 1 word(s) per cycle | 3.98 | 3.97 | 3.97 | 3.98 | 3.86 | 2.0 | 3.95 | 3.89 | 3.97 | 3.0 | 1.0 | 3.01 | 3.98 | 14 | 14 |
| link width | 2 word(s) per cycle | 1.99 | 1.99 | 1.99 | 1.99 | 1.95 | 1.04 | 1.98 | 1.96 | 1.99 | 1.56 | 1.0 | 1.68 | 1.99 | 14 | 14 |
| link width | 8 words per cycle, 8 lanes | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 14 | 14 |
| reorder store | 4 words | 2.89 | 2.97 | 2.97 | 2.95 | 2.85 | 1.5 | 2.94 | 2.88 | 2.97 | 2.22 | 1.0 | 2.33 | 2.97 | 14 | 14 |
| reorder store | 8 words | 1.47 | 1.49 | 1.49 | 1.49 | 1.46 | 1.02 | 1.49 | 1.47 | 1.49 | 1.18 | 1.0 | 1.33 | 1.49 | 14 | 14 |
| reorder store | 32 words | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 14 | 14 |
| reorder store | 64 words | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 14 | 14 |
| receive FIFO | 4 words | 1.05 | 1.0 | 1.0 | 1.02 | 1.55 | 1.0 | 1.02 | 1.18 | 1.0 | 1.53 | 1.0 | 1.14 | 1.81 | 14 | 14 |
| receive FIFO | 8 words | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 14 | 14 |
| receive FIFO | 32 words | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 14 | 14 |
| receive FIFO | 64 words | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 14 | 14 |
| outstanding requests | 1 per direction | 1.06 | 1.12 | 1.11 | 1.09 | 1.56 | 1.05 | 1.2 | 1.38 | 1.06 | 3.6 | 3.86 | 1.41 | 3.86 | 14 | 14 |
| outstanding requests | 2 per direction | 1.0 | 1.04 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.85 | 1.94 | 1.12 | 1.94 | 14 | 14 |
| outstanding requests | 8 per direction | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 0.84 | 0.82 | 0.97 | 1.0 | 14 | 14 |
| ports | one port | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 14 | 14 |
| link behaviour | gated 8 of 32 | 3.98 | 3.98 | 3.99 | 3.98 | 3.93 | 2.01 | 3.97 | 3.95 | 3.98 | 3.4 | 3.53 | 3.35 | 3.99 | 14 | 14 |
| link behaviour | random 50% | 2.02 | 2.01 | 2.02 | 2.01 | 2.23 | 1.05 | 2.07 | 2.14 | 2.01 | 1.62 | 1.35 | 1.77 | 2.23 | 14 | 14 |
| system port traffic | long reads, short writes | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.58 | 1.03 | 1.58 | 14 | 14 |
| system port traffic | one bank | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.01 | 1.36 | 1.02 | 1.36 | 14 | 14 |
| arbitration x system traffic | R1 round robin, 1R1W | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.58 | 1.03 | 1.58 | 14 | 14 |
| arbitration x system traffic | R2 fixed order (all read channels before all write channels), 1R1W | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 14 | 14 |
| arbitration x system traffic | R3 PE first, bound 4, 1R1W | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 14 | 14 |
| arbitration x system traffic | R3 PE first, bound 16, 1R1W | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 14 | 14 |
| arbitration x system traffic | R1 round robin, 1RW | 1.19 | 1.06 | 1.07 | 1.13 | 1.49 | 1.0 | 1.15 | 1.35 | 1.08 | 1.5 | 2.83 | 1.29 | 2.83 | 14 | 14 |
| arbitration x system traffic | R2 fixed order (all read channels before all write channels), 1RW | 1.19 | 1.02 | 1.05 | 1.09 | 1.51 | 1.0 | 1.13 | 1.32 | 1.05 | 1.54 | 2.53 | 1.26 | 2.53 | 14 | 14 |
| arbitration x system traffic | R3 PE first, bound 4, 1RW | 1.0 | 1.0 | 1.0 | 1.0 | 1.33 | 1.0 | 1.0 | 1.11 | 1.0 | 1.03 | 2.33 | 1.12 | 2.33 | 14 | 14 |
| arbitration x system traffic | R3 PE first, bound 16, 1RW | 1.0 | 1.0 | 1.0 | 1.0 | 1.1 | 1.0 | 1.0 | 1.03 | 1.0 | 1.06 | 1.86 | 1.07 | 1.86 | 14 | 14 |
| port organisation x banks | 1RW, 1 banks | 5.69 | 4.03 | 4.18 | 4.69 | 5.97 | 2.11 | 4.52 | 5.25 | 4.19 | 5.69 | 1.58 | 3.85 | 7.06 | 14 | 14 |
| port organisation x banks | 1RW, 2 banks | 2.85 | 2.02 | 2.1 | 2.35 | 2.99 | 1.06 | 2.26 | 2.63 | 2.1 | 2.87 | 1.58 | 2.13 | 3.53 | 14 | 14 |
| port organisation x banks | 1RW, 4 banks | 1.43 | 1.01 | 1.05 | 1.18 | 1.51 | 1.0 | 1.13 | 1.32 | 1.06 | 1.49 | 1.58 | 1.24 | 1.77 | 14 | 14 |
| port organisation x banks | 1RW, 16 banks | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.1 | 1.0 | 1.01 | 1.1 | 14 | 14 |
| port organisation x banks | 1R1W, 1 banks | 3.98 | 3.97 | 3.97 | 3.98 | 3.86 | 2.0 | 3.95 | 3.89 | 3.97 | 3.0 | 1.0 | 3.01 | 3.98 | 14 | 14 |
| port organisation x banks | 1R1W, 2 banks | 1.99 | 1.99 | 1.99 | 1.99 | 1.95 | 1.04 | 1.98 | 1.96 | 1.99 | 1.56 | 1.0 | 1.68 | 1.99 | 14 | 14 |
| port organisation x system traffic | 1RW, 2 banks | 4.38 | 4.2 | 4.27 | 4.46 | 5.84 | 2.15 | 4.57 | 5.29 | 4.28 | 5.76 | 3.11 | 3.99 | 5.84 | 14 | 14 |
| port organisation x system traffic | 1RW, 4 banks | 2.2 | 2.1 | 2.14 | 2.23 | 2.93 | 1.08 | 2.29 | 2.65 | 2.15 | 2.91 | 3.11 | 2.21 | 3.11 | 14 | 14 |
| port organisation x system traffic | 1RW, 8 banks | 1.19 | 1.06 | 1.07 | 1.13 | 1.49 | 1.0 | 1.15 | 1.35 | 1.08 | 1.5 | 2.83 | 1.29 | 2.83 | 14 | 14 |
| port organisation x system traffic | 1R1W, 2 banks | 3.41 | 3.97 | 3.96 | 3.94 | 3.81 | 2.0 | 3.93 | 3.85 | 3.96 | 2.97 | 1.58 | 3.05 | 3.97 | 14 | 14 |
| port organisation x system traffic | 1R1W, 4 banks | 1.71 | 1.99 | 1.98 | 1.97 | 1.92 | 1.04 | 1.97 | 1.94 | 1.98 | 1.53 | 1.58 | 1.7 | 1.99 | 14 | 14 |
| port organisation x system traffic | 1R1W, 8 banks | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.58 | 1.03 | 1.58 | 14 | 14 |
| reorder store x link behaviour | 4 words, gated 8 of 32 | 10.28 | 10.55 | 10.52 | 10.48 | 10.07 | 5.31 | 10.41 | 10.2 | 10.51 | 7.62 | 3.53 | 7.53 | 10.55 | 14 | 14 |
| reorder store x link behaviour | 4 words, random 50% | 3.91 | 3.97 | 3.98 | 3.98 | 3.94 | 2.01 | 3.96 | 3.89 | 3.97 | 2.97 | 1.35 | 3.08 | 3.98 | 14 | 14 |
| reorder store x link behaviour | 8 words, gated 8 of 32 | 5.24 | 5.28 | 5.3 | 5.28 | 5.08 | 2.67 | 5.27 | 5.13 | 5.3 | 3.9 | 3.53 | 4.19 | 5.3 | 14 | 14 |
| reorder store x link behaviour | 8 words, random 50% | 2.31 | 2.34 | 2.35 | 2.34 | 2.47 | 1.19 | 2.33 | 2.46 | 2.34 | 1.85 | 1.35 | 1.98 | 2.47 | 14 | 14 |
| reorder store x link behaviour | 32 words, gated 8 of 32 | 3.98 | 3.98 | 3.99 | 3.98 | 3.93 | 2.01 | 3.97 | 3.95 | 3.98 | 3.4 | 3.53 | 3.35 | 3.99 | 14 | 14 |
| reorder store x link behaviour | 32 words, random 50% | 2.02 | 2.01 | 2.02 | 2.01 | 2.23 | 1.05 | 2.07 | 2.14 | 2.01 | 1.62 | 1.35 | 1.77 | 2.23 | 14 | 14 |
| receive FIFO x link behaviour | 4 words, gated 8 of 32 | 4.1 | 3.98 | 3.99 | 4.01 | 5.23 | 2.01 | 3.99 | 4.27 | 3.99 | 4.76 | 3.53 | 3.66 | 5.91 | 14 | 14 |
| receive FIFO x link behaviour | 4 words, random 50% | 2.04 | 2.01 | 2.02 | 2.01 | 2.24 | 1.05 | 2.08 | 2.19 | 2.01 | 1.88 | 1.35 | 1.82 | 2.38 | 14 | 14 |
| receive FIFO x link behaviour | 8 words, gated 8 of 32 | 3.98 | 3.98 | 3.99 | 3.98 | 3.93 | 2.01 | 3.97 | 3.95 | 3.98 | 3.4 | 3.53 | 3.35 | 3.99 | 14 | 14 |
| receive FIFO x link behaviour | 8 words, random 50% | 2.02 | 2.01 | 2.02 | 2.01 | 2.23 | 1.05 | 2.07 | 2.14 | 2.01 | 1.62 | 1.35 | 1.77 | 2.23 | 14 | 14 |
| receive FIFO x link behaviour | 32 words, gated 8 of 32 | 3.98 | 3.98 | 3.99 | 3.98 | 3.93 | 2.01 | 3.97 | 3.95 | 3.98 | 3.4 | 3.53 | 3.35 | 3.99 | 14 | 14 |
| receive FIFO x link behaviour | 32 words, random 50% | 2.02 | 2.01 | 2.02 | 2.01 | 2.23 | 1.05 | 2.07 | 2.14 | 2.01 | 1.62 | 1.35 | 1.77 | 2.23 | 14 | 14 |
| lanes x banks | 4 lanes, 2 banks | 1.99 | 1.99 | 1.99 | 1.99 | 1.95 | 1.04 | 1.98 | 1.96 | 1.99 | 1.56 | 1.0 | 1.68 | 1.99 | 14 | 14 |
| lanes x banks | 4 lanes, 4 banks | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 14 | 14 |
| lanes x banks | 8 lanes, 2 banks | 2.2 | 2.2 | 2.19 | 2.19 | 2.04 | 1.11 | 2.16 | 2.1 | 2.21 | 1.56 | 1.0 | 1.79 | 2.21 | 14 | 14 |
| lanes x banks | 8 lanes, 4 banks | 1.0 | 1.0 | 1.0 | 1.0 | 1.01 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.01 | 14 | 14 |
<!-- /GEN -->

Latencies, for traffic with 140 cycles between tiles (the L1 is not the limit) and for short descriptors:

<!-- GEN:pe14_screen_latency -->
| factor | point | traffic | request to first word: min / mean / max (cycles) | request to last word: mean / max | write request to acknowledgment: mean / max | cycles a read lane waited for a bank | a write lane |
|---|---|---|---|---|---|---|---|
| centre | centre | M 4 resident, 140 cycles apart | 4 / 4.0 / 4 | 9.4 / 67 | 7.0 / 7 | 0 | 0 |
| centre | centre | M 4 fresh, 140 cycles apart | 4 / 5.5 / 7 | 38.5 / 70 | 7.0 / 7 | 0 | 0 |
| centre | centre | short descriptors | 4 / 4.0 / 4 | 4.0 / 4 | 4.0 / 4 | 0 | 0 |
| port organisation | 1RW | M 4 resident, 140 cycles apart | 4 / 4.0 / 4 | 9.4 / 67 | 7.0 / 7 | 0 | 0 |
| port organisation | 1RW | M 4 fresh, 140 cycles apart | 4 / 5.5 / 7 | 38.5 / 70 | 7.0 / 7 | 0 | 0 |
| port organisation | 1RW | short descriptors | 4 / 4.56 / 5 | 4.56 / 5 | 4.0 / 4 | 9 | 0 |
| read latency | latency 2 | M 4 resident, 140 cycles apart | 5 / 5.0 / 5 | 10.4 / 68 | 7.0 / 7 | 0 | 0 |
| read latency | latency 2 | M 4 fresh, 140 cycles apart | 5 / 6.5 / 8 | 39.5 / 71 | 7.0 / 7 | 0 | 0 |
| read latency | latency 2 | short descriptors | 5 / 5.0 / 5 | 5.0 / 5 | 4.0 / 4 | 0 | 0 |
| lanes | 2 lanes | M 4 resident, 140 cycles apart | 4 / 4.0 / 4 | 15.8 / 131 | 11.0 / 11 | 0 | 0 |
| lanes | 2 lanes | M 4 fresh, 140 cycles apart | 4 / 7.5 / 11 | 74.5 / 138 | 11.0 / 11 | 0 | 0 |
| lanes | 2 lanes | short descriptors | 4 / 5.96 / 7 | 6.96 / 8 | 5.0 / 5 | 0 | 0 |
| reorder store | 8 words | M 4 resident, 140 cycles apart | 4 / 4.0 / 4 | 11.6 / 98 | 7.0 / 7 | 0 | 0 |
| reorder store | 8 words | M 4 fresh, 140 cycles apart | 4 / 6.5 / 9 | 55.5 / 103 | 7.0 / 7 | 0 | 0 |
| reorder store | 8 words | short descriptors | 4 / 4.96 / 5 | 4.96 / 5 | 4.0 / 4 | 0 | 0 |
| outstanding requests | 1 per direction | M 4 resident, 140 cycles apart | 4 / 4.0 / 4 | 9.4 / 67 | 7.0 / 7 | 0 | 0 |
| outstanding requests | 1 per direction | M 4 fresh, 140 cycles apart | 4 / 4.0 / 4 | 37.0 / 67 | 7.0 / 7 | 0 | 0 |
| outstanding requests | 1 per direction | short descriptors | 4 / 4.0 / 4 | 4.0 / 4 | 4.0 / 4 | 0 | 0 |
| outstanding requests | 8 per direction | M 4 resident, 140 cycles apart | 4 / 4.0 / 4 | 9.4 / 67 | 7.0 / 7 | 0 | 0 |
| outstanding requests | 8 per direction | M 4 fresh, 140 cycles apart | 4 / 5.5 / 7 | 38.5 / 70 | 7.0 / 7 | 0 | 0 |
| outstanding requests | 8 per direction | short descriptors | 4 / 4.0 / 4 | 4.0 / 4 | 4.0 / 4 | 0 | 0 |
| system port traffic | long reads, short writes | M 4 resident, 140 cycles apart | 4 / 4.0 / 4 | 9.4 / 67 | 7.0 / 7 | 0 | 0 |
| system port traffic | long reads, short writes | M 4 fresh, 140 cycles apart | 4 / 5.5 / 7 | 38.5 / 70 | 7.0 / 7 | 0 | 0 |
| system port traffic | long reads, short writes | short descriptors | 4 / 4.0 / 4 | 4.0 / 4 | 4.0 / 4 | 0 | 0 |
| port organisation x system traffic | 1RW, 8 banks | M 4 resident, 140 cycles apart | 4 / 4.0 / 4 | 10.64 / 98 | 7.0 / 7 | 31 | 0 |
| port organisation x system traffic | 1RW, 8 banks | M 4 fresh, 140 cycles apart | 4 / 5.58 / 9 | 39.92 / 103 | 7.17 / 9 | 33 | 2 |
| port organisation x system traffic | 1RW, 8 banks | short descriptors | 4 / 6.71 / 7 | 6.71 / 7 | 5.83 / 6 | 45 | 45 |
| port organisation x system traffic | 1RW, 4 banks | M 4 resident, 140 cycles apart | 4 / 6.04 / 55 | 17.56 / 193 | 8.12 / 13 | 155 | 27 |
| port organisation x system traffic | 1RW, 4 banks | M 4 fresh, 140 cycles apart | 4 / 66.88 / 86 | 137.46 / 215 | 13.17 / 18 | 939 | 74 |
| port organisation x system traffic | 1RW, 4 banks | short descriptors | 4 / 14.29 / 15 | 14.29 / 15 | 7.88 / 8 | 139 | 141 |
| arbitration x system traffic | R3 PE first, bound 4, 1RW | M 4 resident, 140 cycles apart | 4 / 4.0 / 4 | 9.4 / 67 | 7.0 / 7 | 0 | 0 |
| arbitration x system traffic | R3 PE first, bound 4, 1RW | M 4 fresh, 140 cycles apart | 4 / 5.5 / 7 | 38.5 / 70 | 7.0 / 7 | 0 | 0 |
| arbitration x system traffic | R3 PE first, bound 4, 1RW | short descriptors | 4 / 4.0 / 4 | 4.0 / 4 | 4.12 / 6 | 0 | 3 |
<!-- /GEN -->

No latency bound follows from these distributions (docs/31, open item L1-LAT).

## Synthesis

Generic gates. Payload storage is reported apart: the stores of the channels are flip-flops in this flow whatever an implementation
would use; the banks are a macro boundary, modelled with four words each, and their bits are never counted as logic (the bank models'
output registers and four-word read multiplexers are inside the interconnect's and the subsystem's figures; a macro would replace
them). Path depths by port group are measured on the mapped netlist up to a size bound.

<!-- GEN:pe14_synth_rd -->
| job | what | payload bits (registers here) | payload bits (bank macro) | control and metadata flip-flops | GE without payload | GE with payload as flip-flops | NAND2 levels, longest path | register to register | three longest by port group |
|---|---|---|---|---|---|---|---|---|---|
| l1_rd_centre_wb8 | read channel: 4 lanes, reorder store 16 words, 4 requests, link 4 words, 8-byte words | 1024 | 0 | 379 | 34807 | 40439 | 63 | 63 | registers -> registers: 63; limits -> registers: 54; link_take -> registers: 42 |
| l1_rd_centre_wb64 | read channel: 4 lanes, reorder store 16 words, 4 requests, link 4 words, 64-byte words | 8192 | 0 | 442 | 210255 | 255311 | 68 | 68 | registers -> registers: 68; limits -> registers: 59; link_take -> registers: 43 |
| l1_rd_store4_wb64 | read channel: 4 lanes, reorder store 4 words, 4 requests, link 4 words, 64-byte words | 2048 | 0 | 318 | 53337 | 64601 | 61 | 61 | registers -> registers: 61; limits -> registers: 57; link_take -> registers: 45 |
| l1_rd_store8_wb64 | read channel: 4 lanes, reorder store 8 words, 4 requests, link 4 words, 64-byte words | 4096 | 0 | 360 | 100717 | 123245 | 65 | 65 | registers -> registers: 65; limits -> registers: 55; link_take -> registers: 43 |
| l1_rd_store32_wb64 | read channel: 4 lanes, reorder store 32 words, 4 requests, link 4 words, 64-byte words | 16384 | 0 | 604 | 415121 | 505233 | 69 | 69 | registers -> registers: 69; limits -> registers: 57; link_take -> registers: 45 |
| l1_rd_store4_wb8 | read channel: 4 lanes, reorder store 4 words, 4 requests, link 4 words, 8-byte words | 256 | 0 | 291 | 12062 | 13470 | 65 | 65 | registers -> registers: 65; limits -> registers: 59; link_take -> registers: 43 |
| l1_rd_store8_wb8 | read channel: 4 lanes, reorder store 8 words, 4 requests, link 4 words, 8-byte words | 512 | 0 | 321 | 19958 | 22774 | 64 | 64 | registers -> registers: 64; limits -> registers: 56; link_take -> registers: 46 |
| l1_rd_store32_wb8 | read channel: 4 lanes, reorder store 32 words, 4 requests, link 4 words, 8-byte words | 2048 | 0 | 493 | 63947 | 75211 | 68 | 68 | registers -> registers: 68; limits -> registers: 57; link_take -> registers: 43 |
| l1_rd_store64_wb8 | read channel: 4 lanes, reorder store 64 words, 4 requests, link 4 words, 8-byte words | 4096 | 0 | 719 | 121963 | 144491 | 69 | 69 | registers -> registers: 69; limits -> registers: 53; registers -> link_offer: 43 |
| l1_rd_2lanes_wb64 | read channel: 2 lanes, reorder store 16 words, 4 requests, link 4 words, 64-byte words | 8192 | 0 | 412 | 155826 | 200882 | 68 | 68 | registers -> registers: 68; limits -> registers: 59; link_take -> registers: 43 |
| l1_rd_8lanes_link8_wb64 | read channel: 8 lanes, reorder store 16 words, 4 requests, link 8 words, 64-byte words | 8192 | 0 | 498 | 422529 | 467585 | 89 |  | not measured (netlist above the size the path analysis walks) |
| l1_rd_1request_wb64 | read channel: 4 lanes, reorder store 16 words, 1 requests, link 4 words, 64-byte words | 8192 | 0 | 323 | 209679 | 254735 | 66 |  | not measured (netlist above the size the path analysis walks) |
| l1_rd_8requests_wb64 | read channel: 4 lanes, reorder store 16 words, 8 requests, link 4 words, 64-byte words | 8192 | 0 | 597 | 205082 | 250138 | 70 |  | not measured (netlist above the size the path analysis walks) |
<!-- /GEN -->

<!-- GEN:pe14_synth_wr -->
| job | what | payload bits (registers here) | payload bits (bank macro) | control and metadata flip-flops | GE without payload | GE with payload as flip-flops | NAND2 levels, longest path | register to register | three longest by port group |
|---|---|---|---|---|---|---|---|---|---|
| l1_wr_centre_wb8 | write channel: 4 lanes, receive FIFO 16 words, 4 requests, link 4 words, 8-byte words | 1280 | 0 | 421 | 36804 | 43844 | 104 | 104 | registers -> registers: 104; link_offer -> registers: 75; limits -> registers: 74 |
| l1_wr_centre_wb64 | write channel: 4 lanes, receive FIFO 16 words, 4 requests, link 4 words, 64-byte words | 10240 | 0 | 657 | 221429 | 277749 | 104 | 104 | registers -> registers: 104; limits -> registers: 76; link_offer -> registers: 75 |
| l1_wr_fifo4_wb64 | write channel: 4 lanes, receive FIFO 4 words, 4 requests, link 4 words, 64-byte words | 4096 | 0 | 651 | 53115 | 75643 | 106 | 106 | registers -> registers: 106; link_offer -> registers: 71; limits -> registers: 71 |
| l1_wr_fifo8_wb64 | write channel: 4 lanes, receive FIFO 8 words, 4 requests, link 4 words, 64-byte words | 6144 | 0 | 654 | 106260 | 140052 | 102 | 102 | registers -> registers: 102; limits -> registers: 71; link_offer -> registers: 70 |
| l1_wr_fifo32_wb64 | write channel: 4 lanes, receive FIFO 32 words, 4 requests, link 4 words, 64-byte words | 18432 | 0 | 660 | 401035 | 502411 | 110 |  | not measured (netlist above the size the path analysis walks) |
| l1_wr_fifo4_wb8 | write channel: 4 lanes, receive FIFO 4 words, 4 requests, link 4 words, 8-byte words | 512 | 0 | 415 | 12142 | 14958 | 107 | 107 | registers -> registers: 107; link_offer -> registers: 77; limits -> registers: 76 |
| l1_wr_fifo8_wb8 | write channel: 4 lanes, receive FIFO 8 words, 4 requests, link 4 words, 8-byte words | 768 | 0 | 418 | 17659 | 21883 | 107 | 107 | registers -> registers: 107; link_offer -> registers: 76; limits -> registers: 75 |
| l1_wr_fifo32_wb8 | write channel: 4 lanes, receive FIFO 32 words, 4 requests, link 4 words, 8-byte words | 2304 | 0 | 424 | 57586 | 70258 | 107 | 107 | registers -> registers: 107; limits -> registers: 72; link_offer -> registers: 69 |
| l1_wr_fifo64_wb8 | write channel: 4 lanes, receive FIFO 64 words, 4 requests, link 4 words, 8-byte words | 4352 | 0 | 427 | 110095 | 134031 | 107 | 107 | registers -> registers: 107; limits -> registers: 72; link_offer -> registers: 71 |
| l1_wr_2lanes_wb64 | write channel: 2 lanes, receive FIFO 16 words, 4 requests, link 4 words, 64-byte words | 9216 | 0 | 492 | 166177 | 216865 | 108 | 108 | registers -> registers: 108; link_offer -> registers: 74; limits -> registers: 74 |
| l1_wr_8lanes_link8_wb64 | write channel: 8 lanes, receive FIFO 16 words, 4 requests, link 8 words, 64-byte words | 12288 | 0 | 986 | 478590 | 546174 | 117 |  | not measured (netlist above the size the path analysis walks) |
| l1_wr_1request_wb64 | write channel: 4 lanes, receive FIFO 16 words, 1 requests, link 4 words, 64-byte words | 10240 | 0 | 447 | 249791 | 306111 | 102 |  | not measured (netlist above the size the path analysis walks) |
| l1_wr_8requests_wb64 | write channel: 4 lanes, receive FIFO 16 words, 8 requests, link 4 words, 64-byte words | 10240 | 0 | 925 | 234057 | 290377 | 112 |  | not measured (netlist above the size the path analysis walks) |
<!-- /GEN -->

<!-- GEN:pe14_synth_xbar -->
| job | what | payload bits (registers here) | payload bits (bank macro) | control and metadata flip-flops | GE without payload | GE with payload as flip-flops | NAND2 levels, longest path | register to register | three longest by port group |
|---|---|---|---|---|---|---|---|---|---|
| l1_xbar_centre_wb8 | interconnect: 8 banks (1R1W, read latency 1) of 4 words of 8 bytes, 2 port(s) of 4 + 4 lanes, policy R1 | 0 | 2048 | 592 | 38860 | 50124 | 42 | 31 | write_request -> registers: 42; read_request -> registers: 33; write_request -> write_grant: 32 |
| l1_xbar_centre_wb64 | interconnect: 8 banks (1R1W, read latency 1) of 4 words of 64 bytes, 2 port(s) of 4 + 4 lanes, policy R1 | 0 | 16384 | 4176 | 286358 | 376470 | 42 |  | not measured (netlist above the size the path analysis walks) |
| l1_xbar_2banks_wb64 | interconnect: 2 banks (1R1W, read latency 1) of 4 words of 64 bytes, 2 port(s) of 4 + 4 lanes, policy R1 | 0 | 4096 | 1076 | 63100 | 85628 | 36 | 31 | write_request -> registers: 36; registers -> registers: 31; read_request -> registers: 27 |
| l1_xbar_4banks_wb64 | interconnect: 4 banks (1R1W, read latency 1) of 4 words of 64 bytes, 2 port(s) of 4 + 4 lanes, policy R1 | 0 | 8192 | 2112 | 136867 | 181923 | 37 | 28 | write_request -> registers: 37; read_request -> registers: 29; registers -> registers: 28 |
| l1_xbar_16banks_wb64 | interconnect: 16 banks (1R1W, read latency 1) of 4 words of 64 bytes, 2 port(s) of 4 + 4 lanes, policy R1 | 0 | 32768 | 8296 | 598020 | 778244 | 50 |  | not measured (netlist above the size the path analysis walks) |
| l1_xbar_1rw_wb64 | interconnect: 8 banks (1RW, read latency 1) of 4 words of 64 bytes, 2 port(s) of 4 + 4 lanes, policy R1 | 0 | 16384 | 4176 | 295761 | 385873 | 55 |  | not measured (netlist above the size the path analysis walks) |
| l1_xbar_1rw_r3_wb64 | interconnect: 8 banks (1RW, read latency 1) of 4 words of 64 bytes, 2 port(s) of 4 + 4 lanes, policy R3 | 0 | 16384 | 4416 | 293814 | 383926 | 109 |  | not measured (netlist above the size the path analysis walks) |
| l1_xbar_1port_wb64 | interconnect: 8 banks (1R1W, read latency 1) of 4 words of 64 bytes, 1 port(s) of 4 + 4 lanes, policy R1 | 0 | 16384 | 4128 | 195913 | 286025 | 32 |  | not measured (netlist above the size the path analysis walks) |
| l1_xbar_3ports_1rw_wb64 | interconnect: 8 banks (1RW, read latency 1) of 4 words of 64 bytes, 3 port(s) of 4 + 4 lanes, policy R1 | 0 | 16384 | 4216 | 383245 | 473357 | 60 |  | not measured (netlist above the size the path analysis walks) |
| l1_xbar_latency2_wb64 | interconnect: 8 banks (1R1W, read latency 2) of 4 words of 64 bytes, 2 port(s) of 4 + 4 lanes, policy R1 | 0 | 16384 | 8336 | 309203 | 399315 | 43 |  | not measured (netlist above the size the path analysis walks) |
| l1_xbar_2lanes_wb64 | interconnect: 8 banks (1R1W, read latency 1) of 4 words of 64 bytes, 2 port(s) of 2 + 2 lanes, policy R1 | 0 | 16384 | 4144 | 191974 | 282086 | 28 |  | not measured (netlist above the size the path analysis walks) |
<!-- /GEN -->

<!-- GEN:pe14_synth_top -->
| job | what | payload bits (registers here) | payload bits (bank macro) | control and metadata flip-flops | GE without payload | GE with payload as flip-flops | NAND2 levels, longest path | register to register | three longest by port group |
|---|---|---|---|---|---|---|---|---|---|
| l1_top_1port_1r1w_wb64 | L1 subsystem: 1 port(s), 8 banks (1R1W) of 4 words of 64 bytes (the bank depth does not enter the logic), centre channel sizes, policy R1 | 18432 | 16384 | 5096 | 690034 | 881522 | 106 |  | not measured (netlist above the size the path analysis walks) |
| l1_top_2ports_1r1w_wb64 | L1 subsystem: 2 port(s), 8 banks (1R1W) of 4 words of 64 bytes (the bank depth does not enter the logic), centre channel sizes, policy R1 | 36864 | 16384 | 6112 | 1278450 | 1571314 | 112 |  | not measured (netlist above the size the path analysis walks) |
| l1_top_2ports_1rw_wb64 | L1 subsystem: 2 port(s), 8 banks (1RW) of 4 words of 64 bytes (the bank depth does not enter the logic), centre channel sizes, policy R1 | 36864 | 16384 | 6112 | 1202380 | 1495244 | 138 |  | not measured (netlist above the size the path analysis walks) |
| l1_top_2ports_1rw_r3_wb64 | L1 subsystem: 2 port(s), 8 banks (1RW) of 4 words of 64 bytes (the bank depth does not enter the logic), centre channel sizes, policy R3 | 36864 | 16384 | 6352 | 1244139 | 1537003 | 188 |  | not measured (netlist above the size the path analysis walks) |
| l1_top_2ports_1r1w_wb8 | L1 subsystem: 2 port(s), 8 banks (1R1W) of 4 words of 8 bytes (the bank depth does not enter the logic), centre channel sizes, policy R1 | 4608 | 2048 | 1930 | 177482 | 214090 | 108 | 108 | registers -> registers: 108; limits -> registers: 78; link_in -> registers: 77 |
| l1_top_2ports_4banks_1rw_wb64 | L1 subsystem: 2 port(s), 4 banks (1RW) of 4 words of 64 bytes (the bank depth does not enter the logic), centre channel sizes, policy R1 | 36864 | 8192 | 4022 | 1017034 | 1264842 | 136 |  | not measured (netlist above the size the path analysis walks) |
<!-- /GEN -->

<!-- GEN:pe14_synth_arb -->
| job | what | payload bits (registers here) | payload bits (bank macro) | control and metadata flip-flops | GE without payload | GE with payload as flip-flops | NAND2 levels, longest path | register to register | three longest by port group |
|---|---|---|---|---|---|---|---|---|---|
| l1_arb_R1_c2 | arbiter of one L1 bank, policy R1, 2 channels | 0 | 0 | 1 | 16 | 16 | 4 | 3 | request -> registers: 4; registers -> select: 4; request -> select: 3 |
| l1_arb_R1_c4 | arbiter of one L1 bank, policy R1, 4 channels | 0 | 0 | 2 | 100 | 100 | 22 | 22 | registers -> registers: 22; request -> registers: 21; registers -> select: 16 |
| l1_arb_R1_c6 | arbiter of one L1 bank, policy R1, 6 channels | 0 | 0 | 3 | 213 | 213 | 30 | 30 | registers -> registers: 30; request -> registers: 27; registers -> select: 23 |
| l1_arb_R3_c2 | arbiter of one L1 bank, policy R3, 2 channels, bound 16 | 0 | 0 | 16 | 280 | 280 | 25 | 25 | request -> registers: 25; registers -> registers: 25; request -> select: 20 |
| l1_arb_R3_c4 | arbiter of one L1 bank, policy R3, 4 channels, bound 16 | 0 | 0 | 32 | 825 | 825 | 75 | 75 | registers -> registers: 75; request -> registers: 74; registers -> select: 70 |
| l1_arb_R3_c6 | arbiter of one L1 bank, policy R3, 6 channels, bound 16 | 0 | 0 | 48 | 1346 | 1346 | 123 | 123 | registers -> registers: 123; request -> registers: 122; registers -> select: 118 |
<!-- /GEN -->

<!-- GEN:pe14_synth_integrated -->
| job | what | payload bits (registers here) | payload bits (bank macro) | control and metadata flip-flops | GE without payload | GE with payload as flip-flops | NAND2 levels, longest path | register to register | three longest by port group |
|---|---|---|---|---|---|---|---|---|---|
| matrix_subsystem_8x8_pe1_3_reference | the integrated matrix / L0 subsystem at 8x8 with both DMA directions (the PE-1.3 point), L1 = 0: the reference for the next rows | 16640 | 2048 | 15322 | 562094 | 664878 | 311 |  | not measured (netlist above the size the path analysis walks) |
| matrix_subsystem_8x8_pe1_4_l1_1r1w | the same with the L1 memory subsystem (two ports, eight 1R1W banks of 4 words, centre channel sizes) on the two DMA links: the integrated PE memory subsystem | 21248 | 4096 | 17220 | 737060 | 876452 | 301 |  | not measured (netlist above the size the path analysis walks) |
| matrix_subsystem_8x8_pe1_4_l1_1rw | the same with the L1 memory subsystem (two ports, eight 1RW banks of 4 words, centre channel sizes) on the two DMA links: the integrated PE memory subsystem | 21248 | 4096 | 17220 | 738572 | 877964 | 301 |  | not measured (netlist above the size the path analysis walks) |
<!-- /GEN -->

## Recommendations

Three, apart, each for architecture review. Each names L1 parameters, not a product. The finding numbers are those of the list above.

### High-throughput GEMM

Long transfers, full tiles, the link in use most of the time.

- **Lanes equal to the link width, and at least as many banks as lanes.** Banks, lanes and link width bound the rate in the same
  way; widening only the L1 side buys nothing (the finding on banks, lanes and link width).
- **A reorder store of about (read latency + 2) link widths**, and no more. A place is held for that many cycles, and the measured
  points agree (the smaller stores throttle, the centre's and the larger ones do not, at both read latencies); the rule is derived
  from the hold time, not measured at every size. Above it nothing is gained under a consumer that takes, and the store's cost grows
  with words times width (the findings on the reorder store and on the stores' cost).
- **A receive FIFO of two link widths or more**; the size beyond that is not visible.
- **Two outstanding requests per direction are enough** for long transfers.
- **Single-port banks are sufficient while the PE is the only client** and there are eight banks.

What speaks against it: the limit in every integrated run is the PE's side of the link (four words per cycle), so the L1 was never
the bottleneck there and its headroom is not measured at the integrated level; nothing wider than four words per cycle was run with
the whole subsystem. A 16-word store of 64-byte words is the largest block of logic in the channel in generic gates, and the write
channel has the deepest path; neither has a technology result. Two banks or two lanes halve the rate.

### Small-batch inference

Small M, short transfers, the latency of a request rather than the rate.

- **The memory path can be narrower than for full tiles**: at small M the link and the DMA are used at a small fraction, and two
  lanes or a two-word link cost little (the findings on small M and on the link width).
- **Outstanding requests matter here**: one per direction costs most on short transfers, and more than four still helps on the
  shortest (the finding on outstanding requests). A small-M configuration wants more request slots and smaller data buffers, the
  opposite trade of the full-tile one.
- **Keep the K x N operand resident where the schedule allows it.** That is a scheduling property, not an L1 parameter, and it is
  the largest lever on traffic in the whole set (the finding on memory traffic per unit of work).
- **Single-port banks are sufficient** without a second client, with one reservation below.

What speaks against it: on short transfers issued back to back the L1 bench shows a cost of single-port banks (the row "port
organisation" of the factor table), which the integrated runs do not show because their transfers are not back to back. With the
K x N operand new per tile, a small-M tile moves as many words as a full one for a fraction of the
work, and the link width matters again. The array is idle most of the time at small M whatever the L1 is: that is a property of a
64 x 64 engine fed with M rows, which no L1 parameter changes and which is outside this phase. The channel's one-request-at-a-time
lanes are a property of this RTL, not of an L1 as such; the latency table is from the L1 bench, not from a workload.

### Memory-intensive workloads

Traffic that exceeds what stays in L0 (the proxies), and a second port in use.

- **At least as many banks as the lanes of the ports that are busy at once (eight for two ports of four lanes), and 1R1W banks if a
  second port carries sustained traffic.** In the L1 bench the bank count and the port organisation decide once a second port is
  busy; without it they do not (the findings on the second port and on single-port banks).
- **An arbitration policy with a bound.** With 1R1W banks the policy does not show. With single-port banks, levels with a bound and
  the PE on the first level (R3) protect the PE, and the bound sets the price the second port pays in latency; the fixed order R2 is
  not a PE-first order (it puts every read channel before every write channel) and gives no bound (the finding on the policies).
- **Four or more outstanding requests; the store and FIFO sizes of the high-throughput case.**
- **The capacity sized from the workload**: it is an assumption here, and one PE-1.3 base does not fit the half of the candidate's
  capacity that is left to the PE when the other half is reserved for a second port.

- **Levels with a bound (R3) cost arbiter depth as channels are added**, most with single-port banks, where every channel of every
  port shares one arbiter (the finding on the arbiter's depth).

What speaks against it: in the integrated runs the second port costs the PE almost nothing even on four single-port banks, because
the PE is not memory-bound there; the large factors are for a PE side that asks for words in every cycle (the finding on the second
port in the integrated runs). The second port's traffic is one synthetic pattern and the proxies are patterns: no statement about a
real expert-routing, feed-forward or attention workload follows. A 1R1W bank is a larger macro than a 1RW one and this repository
has no technology data to weigh that. There is no ordering between ports beyond the bank grants.

### Where the three disagree, and what is common

They disagree on the lane count and link width (four against two), the data buffers (16 words against 8), the outstanding requests
(two are enough against more than four help) and the port organisation (1RW against 1R1W). That disagreement is the result: one fixed
L1 point is a compromise between the classes, and the parameters exist so that the choice can be made per integration.

Common to all three: an arbitration policy with a bound; a receive FIFO of at least two link widths; a reorder store of at least
(read latency + 2) link widths; at least as many banks as lanes.

`config/pe14_candidate.yaml` is the centre of these experiments, kept as a working configuration for further phases. It is not one of
the three recommendations and not a frozen design.

## Open

- No technology: no macro, no area, no frequency, no power. The depth figures are generic NAND2 levels.
- The L1 was the limit only in the L1 bench. With the whole subsystem the PE's link width, its lanes and its per-tile time limit.
- Capacity, latency bounds, error answers, cross-port ordering: docs/31.
- Rows wider than a link word, true dual-port banks and a blocked address map were not built.
- The issuer of descriptors and read requests is the behavioural harness; an RTL scheduler could change request timing.
