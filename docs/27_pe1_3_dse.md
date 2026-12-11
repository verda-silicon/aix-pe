# 27. PE-1.3 design-space exploration: read-out organisation, capacities, read arbitration

> Recommendation for architecture review. **Nothing is frozen**: not the issue organisation, not the arbitration policy, not a capacity.
> Every number is generated from `results/pe1_3/` (`tools/pe1_3.py summary`, `make docs`). The L1 side of every experiment is the
> behavioural model of docs/25: throughputs and latencies depend on its parameters and are not properties of an L1 implementation.

## Method

Staged, with fixed lists (docs/23; `results/pe1_3/manifest.json` holds every list). No stage feeds another automatically: the points of a
stage were written down after reading the stage before it.

| Stage | Vehicle | Size |
|---|---|---|
| S0 unit | read-out path RTL against the cycle model | docs/18 |
| S1 screening | the cycle model with synthetic traffic of the two other read clients: one factor or one pair at a time around the candidate's read side | `screening.csv` |
| S2 reduced RTL | full workloads at 8x8 and 16x16, four and eight banks, in the C++ harness: twelve hardware points on the same fourteen experiments, then one factor at a time on the candidate point | `reduced.csv` |
| S3 target RTL | 64x64 with 64-byte words, four and eight banks: four hardware points, then factors on the candidate | `target.csv` |
| Held out | workloads never used to choose anything, on the reference and the candidate point | `heldout.csv` |

Identical workload data, seeds, availability schedules and destination service for every hardware point of a comparison; each point's own
backpressure decides its timeline. A workload is a base of PE-1.2 (the same tiles, operands, transfers into L0 and vector operations) with
the L1 model as the source of the transfers and with read-out descriptors added: one per tile after the tile's commit (or one per result
row), to a region of L1 of its own. The bases reuse their result regions (two result buffers that alternate), so a tile whose rows overlap a
region that is being read out waits for that read-out: this is the store side of double buffering, and it is what makes the read-out
visible in the matrix's cycle count.

### Workload classes of the brief, and where each runs

| # | Class | Vehicle |
|---|---|---|
| 1, 2, 3 | DMA into L0 only; out of L0 only; both | protocol pair (`dma_in_only`, `dma_out_only`, `concurrent_in_and_out`), unit bench. The workload harness needs tiles |
| 4 | matrix + DMA into L0 | `matrix_and_dma_in` (the read-out engine present and idle) |
| 5 | matrix + DMA out of L0 | not run apart: every base refills its operands by DMA while it computes; class 6 contains it |
| 6 | matrix + both directions | `export_tiles` on `r16_b4_w3` (no vector operations) |
| 7 | matrix + vector + both | `export_tiles` on the other bases |
| 8 | result export after tile commit | every `export_*` experiment |
| 9 | double-buffered GEMM, load / compute / store overlap | `export_tiles`, `release_by_source` on the FULL fresh-operand bases; overlap cycles are counted |
| 10 | adversarial bank conflicts | screening family `matrix_two_banks`; protocol scenario `bank_conflicts` |
| 11 | short and long descriptors | `export_rows_partial` (one descriptor per row), irregular tiles; protocol `short_and_long`, `queue_backpressure` |
| 12 | partial final beats and words | `export_rows_partial`; protocol `partial_final_word` |
| 13 | sustained destination backpressure | `destination_backpressure`; protocol `destination_backpressure`, `destination_random` |
| 14 | reset during transfers and outstanding responses | protocol `reset_during_transfers`, `reset_stale_acknowledgment`; bounded formal harness. Not in the workload harness (it cannot reset mid-run) |
| 15 | dependency chains | `export_tiles` on `r8_chain_b4` (each tile's result is rewritten in place by a vector operation and is the next tile's operand; the read-out takes it after the vector operation); protocol `producer_consumer_chain` |

## Results

### Pareto comparison

<!-- GEN:pe13_pareto -->
| hardware point | runs pass | matrix cycles / reference (mean, worst) | total cycles / reference (mean, worst) | read-out B per busy cycle | longest read wait matrix / vector / read-out | bound on waiting (formal) | payload bits (64 B words) | engine GE without payload | arbiters GE (8 banks) | engine: grant -> register (NAND2) | arbiter: request -> select (NAND2) | Pareto front | dominated by |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R0 (existing policy), ordered 16 | 14 of 14 | 1.0, 1.0 | 1.0, 1.0 | 15.62 | 1 / 9 / 1 | none for the vector client (counterexample) | 8192 | 98753 | 216 | 47 | 8 | yes |  |
| R1 round robin, ordered 16 | 14 of 14 | 1.003, 1.0466 | 1.0044, 1.0467 | 14.06 | 2 / 2 / 2 | 2 cycles, inductive | 8192 | 98753 | 488 | 47 | 11 | yes |  |
| R2 matrix first, ordered 16 | 14 of 14 | 0.9784, 1.0321 | 0.9836, 1.0281 | 11.84 | 0 / 16 / 32 | none for vector client and read-out (counterexample) | 8192 | 98753 | 48 | 47 | 5 | yes |  |
| R3 bound 4, ordered 16 | 14 of 14 | 0.9882, 1.0366 | 0.989, 1.0362 | 12.45 | 2 / 4 / 5 | 6 cycles, inductive | 8192 | 98753 | 4696 | 47 | 51 | yes |  |
| R3 bound 8, ordered 16 | 14 of 14 | 0.9854, 1.0372 | 0.9872, 1.0331 | 12.28 | 2 / 8 / 9 | 10 cycles, inductive | 8192 | 98753 | 4696 | 47 | 51 | yes |  |
| R3 bound 16, ordered 16 | 65 of 65 | 0.9788, 1.0321 | 0.9816, 1.0281 | 11.99 | 1 / 16 / 17 | 18 cycles, inductive | 8192 | 98753 | 4696 | 47 | 51 | yes |  |
| R3 bound 32, ordered 16 | 14 of 14 | 0.9784, 1.0321 | 0.9813, 1.0281 | 11.95 | 0 / 18 / 32 | 34 cycles, inductive | 8192 | 98753 | 4696 | 47 | 51 | yes |  |
| R3 bound 16, tagged 16 | 14 of 14 | 0.9796, 1.0321 | 0.9824, 1.033 | 11.71 | 1 / 16 / 17 | 18 cycles, inductive | 8192 | 159909 | 4696 | 55 | 51 | no | R3 bound 16, ordered 16 |
| R3 bound 16, tagged 8 + FIFO 8 | 14 of 14 | 1.0119, 1.2303 | 1.0208, 1.2342 | 9.72 | 1 / 16 / 17 | 18 cycles, inductive | 8192 | 121607 | 4696 | 53 | 51 | no | R0 (existing policy), ordered 16; R3 bound 16, ordered 16 |
| R3 bound 16, ordered 8 | 14 of 14 | 1.0451, 1.3658 | 1.0574, 1.39 | 9.45 | 1 / 16 / 17 | 18 cycles, inductive | 4096 | 49199 | 4696 | 51 | 51 | yes |  |
| R3 bound 16, ordered 32 | 14 of 14 | 0.9777, 1.0321 | 0.9799, 1.0281 | 12.03 | 1 / 16 / 17 | 18 cycles, inductive | 16384 | 197361 | 4696 | 53 | 51 | yes |  |
| R3 bound 16, ordered 16 + FIFO 16 | 14 of 14 | 0.9783, 1.0321 | 0.9818, 1.0298 | 11.71 | 1 / 16 / 17 | 18 cycles, inductive | 16384 | 152402 | 4696 | 51 | 51 | yes |  |
<!-- /GEN -->

### Screening (cycle model)

One factor at a time around the centre:

<!-- GEN:pe13_screen_factors -->
| factor | point | model runs | read-out words / cycle (mean) | lowest | matrix rate relative (mean) | stored + reserved (max) | egress FIFO (max) | issue waits for a slot (sum) | destination backpressure cycles (sum) | longest read-out wait |
|---|---|---|---|---|---|---|---|---|---|---|
| read latency | ordered latency 1 | 10 | 1.695 | 0.308 | 0.991 | 12 | 0 | 0 | 0 | 16 |
| read latency | ordered latency 2 | 10 | 1.602 | 0.308 | 0.997 | 16 | 0 | 30 | 0 | 16 |
| read latency | ordered latency 4 | 10 | 1.348 | 0.307 | 0.996 | 16 | 0 | 189 | 0 | 16 |
| read latency | tagged latency 1 | 10 | 1.761 | 0.324 | 0.995 | 16 | 0 | 158 | 0 | 47 |
| read latency | tagged latency 2 | 10 | 1.615 | 0.324 | 0.998 | 16 | 0 | 228 | 0 | 47 |
| read latency | tagged latency 4 | 10 | 1.357 | 0.323 | 0.996 | 16 | 0 | 407 | 0 | 47 |
| read-out width | ordered 1 word(s)/cycle | 10 | 0.675 | 0.245 | 0.992 | 3 | 0 | 0 | 0 | 16 |
| read-out width | ordered 2 word(s)/cycle | 10 | 1.161 | 0.288 | 0.996 | 6 | 0 | 0 | 0 | 16 |
| read-out width | ordered 4 word(s)/cycle | 10 | 1.695 | 0.308 | 0.991 | 12 | 0 | 0 | 0 | 16 |
| read-out width | tagged 1 word(s)/cycle | 10 | 0.675 | 0.245 | 0.992 | 3 | 0 | 0 | 0 | 16 |
| read-out width | tagged 2 word(s)/cycle | 10 | 1.161 | 0.288 | 0.996 | 7 | 0 | 0 | 0 | 16 |
| read-out width | tagged 4 word(s)/cycle | 10 | 1.761 | 0.324 | 0.995 | 16 | 0 | 158 | 0 | 47 |
| response capacity | ordered 4 words | 10 | 0.774 | 0.267 | 0.998 | 4 | 0 | 1741 | 0 | 16 |
| response capacity | ordered 8 words | 10 | 1.357 | 0.308 | 0.991 | 8 | 0 | 448 | 0 | 16 |
| response capacity | ordered 16 words | 10 | 1.695 | 0.308 | 0.991 | 12 | 0 | 0 | 0 | 16 |
| response capacity | ordered 32 words | 10 | 1.695 | 0.308 | 0.991 | 12 | 0 | 0 | 0 | 16 |
| response capacity | ordered 64 words | 10 | 1.695 | 0.308 | 0.991 | 12 | 0 | 0 | 0 | 16 |
| response capacity | tagged 4 words | 10 | 0.774 | 0.267 | 0.998 | 4 | 0 | 2727 | 0 | 16 |
| response capacity | tagged 8 words | 10 | 1.363 | 0.314 | 0.997 | 8 | 0 | 904 | 0 | 16 |
| response capacity | tagged 16 words | 10 | 1.761 | 0.324 | 0.995 | 16 | 0 | 158 | 0 | 47 |
| response capacity | tagged 32 words | 10 | 1.796 | 0.324 | 0.995 | 32 | 0 | 68 | 0 | 81 |
| response capacity | tagged 64 words | 10 | 1.796 | 0.324 | 0.994 | 60 | 0 | 0 | 0 | 132 |
| egress FIFO | ordered store 8 + FIFO 0 | 10 | 1.357 | 0.308 | 0.991 | 8 | 0 | 448 | 0 | 16 |
| egress FIFO | ordered store 8 + FIFO 8 | 10 | 1.33 | 0.308 | 0.993 | 8 | 4 | 423 | 0 | 16 |
| egress FIFO | ordered store 8 + FIFO 16 | 10 | 1.33 | 0.308 | 0.993 | 8 | 4 | 423 | 0 | 16 |
| egress FIFO | ordered store 8 + FIFO 32 | 10 | 1.33 | 0.308 | 0.993 | 8 | 4 | 423 | 0 | 16 |
| egress FIFO | ordered store 8 + FIFO 64 | 10 | 1.33 | 0.308 | 0.993 | 8 | 4 | 423 | 0 | 16 |
| egress FIFO | ordered store 16 + FIFO 0 | 10 | 1.695 | 0.308 | 0.991 | 12 | 0 | 0 | 0 | 16 |
| egress FIFO | ordered store 16 + FIFO 8 | 10 | 1.66 | 0.308 | 0.992 | 12 | 4 | 0 | 0 | 16 |
| egress FIFO | ordered store 16 + FIFO 16 | 10 | 1.66 | 0.308 | 0.992 | 12 | 4 | 0 | 0 | 16 |
| egress FIFO | ordered store 16 + FIFO 32 | 10 | 1.66 | 0.308 | 0.992 | 12 | 4 | 0 | 0 | 16 |
| egress FIFO | ordered store 16 + FIFO 64 | 10 | 1.66 | 0.308 | 0.992 | 12 | 4 | 0 | 0 | 16 |
| egress FIFO | tagged store 8 + FIFO 0 | 10 | 1.363 | 0.314 | 0.997 | 8 | 0 | 904 | 0 | 16 |
| egress FIFO | tagged store 8 + FIFO 8 | 10 | 1.33 | 0.313 | 0.999 | 8 | 4 | 873 | 0 | 16 |
| egress FIFO | tagged store 8 + FIFO 16 | 10 | 1.33 | 0.313 | 0.999 | 8 | 4 | 873 | 0 | 16 |
| egress FIFO | tagged store 8 + FIFO 32 | 10 | 1.33 | 0.313 | 0.999 | 8 | 4 | 873 | 0 | 16 |
| egress FIFO | tagged store 8 + FIFO 64 | 10 | 1.33 | 0.313 | 0.999 | 8 | 4 | 873 | 0 | 16 |
| egress FIFO | tagged store 16 + FIFO 0 | 10 | 1.761 | 0.324 | 0.995 | 16 | 0 | 158 | 0 | 47 |
| egress FIFO | tagged store 16 + FIFO 8 | 10 | 1.714 | 0.324 | 0.993 | 16 | 4 | 158 | 0 | 47 |
| egress FIFO | tagged store 16 + FIFO 16 | 10 | 1.714 | 0.324 | 0.993 | 16 | 4 | 158 | 0 | 47 |
| egress FIFO | tagged store 16 + FIFO 32 | 10 | 1.714 | 0.324 | 0.993 | 16 | 4 | 158 | 0 | 47 |
| egress FIFO | tagged store 16 + FIFO 64 | 10 | 1.714 | 0.324 | 0.993 | 16 | 4 | 158 | 0 | 47 |
| L1 latency | latency 1, 1 outstanding | 10 | 1.62 | 0.311 | 0.992 | 16 | 0 | 11 | 247 | 16 |
| L1 latency | latency 1, 4 outstanding | 10 | 1.872 | 0.311 | 0.992 | 12 | 0 | 0 | 0 | 16 |
| L1 latency | latency 4, 1 outstanding | 10 | 1.141 | 0.308 | 0.99 | 16 | 0 | 87 | 1071 | 16 |
| L1 latency | latency 4, 4 outstanding | 10 | 1.695 | 0.308 | 0.991 | 12 | 0 | 0 | 0 | 16 |
| L1 latency | latency 8, 1 outstanding | 10 | 0.87 | 0.304 | 0.995 | 16 | 0 | 182 | 2158 | 16 |
| L1 latency | latency 8, 4 outstanding | 10 | 1.434 | 0.304 | 0.993 | 12 | 0 | 0 | 0 | 16 |
| L1 latency | latency 16, 1 outstanding | 10 | 0.6 | 0.168 | 0.996 | 16 | 0 | 376 | 4873 | 16 |
| L1 latency | latency 16, 4 outstanding | 10 | 1.142 | 0.297 | 0.992 | 12 | 0 | 0 | 0 | 16 |
| L1 latency | latency 32, 1 outstanding | 10 | 0.376 | 0.088 | 0.998 | 16 | 0 | 856 | 10318 | 16 |
| L1 latency | latency 32, 4 outstanding | 10 | 0.738 | 0.256 | 0.992 | 16 | 0 | 145 | 193 | 16 |
| banks | 4 banks | 10 | 1.521 | 0.169 | 0.989 | 12 | 0 | 0 | 0 | 16 |
| banks | 8 banks | 10 | 1.695 | 0.308 | 0.991 | 12 | 0 | 0 | 0 | 16 |
<!-- /GEN -->

Capacity against destination backpressure:

<!-- GEN:pe13_screen_capacity -->
| response store, egress FIFO, destination | model runs | read-out words / cycle (mean) | cycles (sum) | issue waits for a slot (sum) | stored + reserved (max) | egress FIFO (max) |
|---|---|---|---|---|---|---|
| ordered store 8 + FIFO 0, destination always | 10 | 1.357 | 2382 | 448 | 8 | 0 |
| ordered store 8 + FIFO 0, destination 3 of 11 | 10 | 0.628 | 3894 | 1931 | 8 | 0 |
| ordered store 8 + FIFO 0, destination 8 of 32 | 10 | 0.423 | 5585 | 3717 | 8 | 0 |
| ordered store 8 + FIFO 0, destination random 50% | 10 | 1.04 | 2787 | 816 | 8 | 0 |
| ordered store 8 + FIFO 0, destination stall 400 | 10 | 0.375 | 6361 | 4436 | 8 | 0 |
| ordered store 8 + FIFO 0, destination commit 1/cycle | 10 | 0.825 | 3173 | 1496 | 8 | 0 |
| ordered store 16 + FIFO 0, destination always | 10 | 1.695 | 2146 | 0 | 12 | 0 |
| ordered store 16 + FIFO 0, destination 3 of 11 | 10 | 0.869 | 3012 | 608 | 16 | 0 |
| ordered store 16 + FIFO 0, destination 8 of 32 | 10 | 0.663 | 3676 | 1371 | 16 | 0 |
| ordered store 16 + FIFO 0, destination random 50% | 10 | 1.314 | 2375 | 173 | 16 | 0 |
| ordered store 16 + FIFO 0, destination stall 400 | 10 | 0.395 | 6065 | 3923 | 16 | 0 |
| ordered store 16 + FIFO 0, destination commit 1/cycle | 10 | 0.829 | 3114 | 905 | 16 | 0 |
| ordered store 32 + FIFO 0, destination always | 10 | 1.695 | 2146 | 0 | 12 | 0 |
| ordered store 32 + FIFO 0, destination 3 of 11 | 10 | 0.869 | 3012 | 511 | 32 | 0 |
| ordered store 32 + FIFO 0, destination 8 of 32 | 10 | 0.737 | 3368 | 577 | 32 | 0 |
| ordered store 32 + FIFO 0, destination random 50% | 10 | 1.316 | 2373 | 131 | 32 | 0 |
| ordered store 32 + FIFO 0, destination stall 400 | 10 | 0.398 | 6000 | 1903 | 32 | 0 |
| ordered store 32 + FIFO 0, destination commit 1/cycle | 10 | 0.829 | 3114 | 814 | 31 | 0 |
| ordered store 64 + FIFO 0, destination always | 10 | 1.695 | 2146 | 0 | 12 | 0 |
| ordered store 64 + FIFO 0, destination 3 of 11 | 10 | 0.869 | 3012 | 381 | 64 | 0 |
| ordered store 64 + FIFO 0, destination 8 of 32 | 10 | 0.737 | 3368 | 449 | 64 | 0 |
| ordered store 64 + FIFO 0, destination random 50% | 10 | 1.316 | 2373 | 57 | 64 | 0 |
| ordered store 64 + FIFO 0, destination stall 400 | 10 | 0.404 | 5897 | 1786 | 64 | 0 |
| ordered store 64 + FIFO 0, destination commit 1/cycle | 10 | 0.829 | 3114 | 619 | 63 | 0 |
| ordered store 8 + FIFO 8, destination always | 10 | 1.33 | 2408 | 423 | 8 | 4 |
| ordered store 8 + FIFO 8, destination 3 of 11 | 10 | 0.845 | 3121 | 847 | 8 | 8 |
| ordered store 8 + FIFO 8, destination 8 of 32 | 10 | 0.549 | 4301 | 2047 | 8 | 8 |
| ordered store 8 + FIFO 8, destination random 50% | 10 | 1.144 | 2608 | 516 | 8 | 8 |
| ordered store 8 + FIFO 8, destination stall 400 | 10 | 0.375 | 6337 | 4351 | 8 | 8 |
| ordered store 8 + FIFO 8, destination commit 1/cycle | 10 | 0.821 | 3183 | 1013 | 8 | 8 |
| ordered store 8 + FIFO 24, destination always | 10 | 1.33 | 2408 | 423 | 8 | 4 |
| ordered store 8 + FIFO 24, destination 3 of 11 | 10 | 0.845 | 3121 | 691 | 8 | 24 |
| ordered store 8 + FIFO 24, destination 8 of 32 | 10 | 0.733 | 3431 | 859 | 8 | 24 |
| ordered store 8 + FIFO 24, destination random 50% | 10 | 1.221 | 2531 | 436 | 8 | 20 |
| ordered store 8 + FIFO 24, destination stall 400 | 10 | 0.38 | 6251 | 2320 | 8 | 24 |
| ordered store 8 + FIFO 24, destination commit 1/cycle | 10 | 0.821 | 3183 | 918 | 8 | 23 |
| ordered store 16 + FIFO 16, destination always | 10 | 1.66 | 2172 | 0 | 12 | 4 |
| ordered store 16 + FIFO 16, destination 3 of 11 | 10 | 0.849 | 3055 | 507 | 16 | 16 |
| ordered store 16 + FIFO 16, destination 8 of 32 | 10 | 0.735 | 3396 | 595 | 16 | 16 |
| ordered store 16 + FIFO 16, destination random 50% | 10 | 1.271 | 2428 | 140 | 16 | 16 |
| ordered store 16 + FIFO 16, destination stall 400 | 10 | 0.395 | 6058 | 1930 | 16 | 16 |
| ordered store 16 + FIFO 16, destination commit 1/cycle | 10 | 0.825 | 3124 | 816 | 16 | 16 |
| tagged store 8 + FIFO 0, destination always | 10 | 1.363 | 2365 | 904 | 8 | 0 |
| tagged store 8 + FIFO 0, destination 3 of 11 | 10 | 0.629 | 3873 | 2444 | 8 | 0 |
| tagged store 8 + FIFO 0, destination 8 of 32 | 10 | 0.424 | 5581 | 4172 | 8 | 0 |
| tagged store 8 + FIFO 0, destination random 50% | 10 | 1.045 | 2761 | 1301 | 8 | 0 |
| tagged store 8 + FIFO 0, destination stall 400 | 10 | 0.375 | 6350 | 4884 | 8 | 0 |
| tagged store 8 + FIFO 0, destination commit 1/cycle | 10 | 0.825 | 3162 | 1944 | 8 | 0 |
| tagged store 16 + FIFO 0, destination always | 10 | 1.761 | 2071 | 158 | 16 | 0 |
| tagged store 16 + FIFO 0, destination 3 of 11 | 10 | 0.871 | 2979 | 823 | 16 | 0 |
| tagged store 16 + FIFO 0, destination 8 of 32 | 10 | 0.675 | 3617 | 1668 | 16 | 0 |
| tagged store 16 + FIFO 0, destination random 50% | 10 | 1.318 | 2337 | 386 | 16 | 0 |
| tagged store 16 + FIFO 0, destination stall 400 | 10 | 0.398 | 6009 | 4089 | 16 | 0 |
| tagged store 16 + FIFO 0, destination commit 1/cycle | 10 | 0.831 | 3076 | 1070 | 16 | 0 |
| tagged store 32 + FIFO 0, destination always | 10 | 1.796 | 2048 | 68 | 32 | 0 |
| tagged store 32 + FIFO 0, destination 3 of 11 | 10 | 0.871 | 2978 | 628 | 32 | 0 |
| tagged store 32 + FIFO 0, destination 8 of 32 | 10 | 0.735 | 3397 | 747 | 32 | 0 |
| tagged store 32 + FIFO 0, destination random 50% | 10 | 1.322 | 2324 | 251 | 32 | 0 |
| tagged store 32 + FIFO 0, destination stall 400 | 10 | 0.403 | 5932 | 2000 | 32 | 0 |
| tagged store 32 + FIFO 0, destination commit 1/cycle | 10 | 0.831 | 3072 | 905 | 32 | 0 |
| tagged store 64 + FIFO 0, destination always | 10 | 1.796 | 2046 | 0 | 60 | 0 |
| tagged store 64 + FIFO 0, destination 3 of 11 | 10 | 0.87 | 2991 | 418 | 64 | 0 |
| tagged store 64 + FIFO 0, destination 8 of 32 | 10 | 0.737 | 3367 | 502 | 64 | 0 |
| tagged store 64 + FIFO 0, destination random 50% | 10 | 1.322 | 2328 | 91 | 64 | 0 |
| tagged store 64 + FIFO 0, destination stall 400 | 10 | 0.406 | 5852 | 1841 | 64 | 0 |
| tagged store 64 + FIFO 0, destination commit 1/cycle | 10 | 0.829 | 3100 | 638 | 63 | 0 |
| tagged store 8 + FIFO 8, destination always | 10 | 1.33 | 2397 | 873 | 8 | 4 |
| tagged store 8 + FIFO 8, destination 3 of 11 | 10 | 0.845 | 3110 | 1326 | 8 | 8 |
| tagged store 8 + FIFO 8, destination 8 of 32 | 10 | 0.549 | 4298 | 2527 | 8 | 8 |
| tagged store 8 + FIFO 8, destination random 50% | 10 | 1.147 | 2592 | 970 | 8 | 8 |
| tagged store 8 + FIFO 8, destination stall 400 | 10 | 0.375 | 6328 | 4805 | 8 | 8 |
| tagged store 8 + FIFO 8, destination commit 1/cycle | 10 | 0.822 | 3172 | 1459 | 8 | 8 |
| tagged store 8 + FIFO 24, destination always | 10 | 1.33 | 2397 | 873 | 8 | 4 |
| tagged store 8 + FIFO 24, destination 3 of 11 | 10 | 0.845 | 3110 | 1165 | 8 | 24 |
| tagged store 8 + FIFO 24, destination 8 of 32 | 10 | 0.733 | 3428 | 1315 | 8 | 24 |
| tagged store 8 + FIFO 24, destination random 50% | 10 | 1.224 | 2515 | 892 | 8 | 20 |
| tagged store 8 + FIFO 24, destination stall 400 | 10 | 0.38 | 6243 | 2770 | 8 | 24 |
| tagged store 8 + FIFO 24, destination commit 1/cycle | 10 | 0.822 | 3172 | 1365 | 8 | 23 |
| tagged store 16 + FIFO 16, destination always | 10 | 1.714 | 2109 | 158 | 16 | 4 |
| tagged store 16 + FIFO 16, destination 3 of 11 | 10 | 0.851 | 3022 | 686 | 16 | 16 |
| tagged store 16 + FIFO 16, destination 8 of 32 | 10 | 0.738 | 3336 | 773 | 16 | 16 |
| tagged store 16 + FIFO 16, destination random 50% | 10 | 1.28 | 2378 | 326 | 16 | 16 |
| tagged store 16 + FIFO 16, destination stall 400 | 10 | 0.398 | 5996 | 2093 | 16 | 16 |
| tagged store 16 + FIFO 16, destination commit 1/cycle | 10 | 0.827 | 3086 | 964 | 16 | 16 |
<!-- /GEN -->

The policy comparison of the screening is in docs/26.

### Reduced-scale RTL

The twelve hardware points on the same experiments are in docs/26. The candidate point, run by run:

<!-- GEN:pe13_reduced_candidate -->
| experiment | base | hardware | pass | matrix cycles | total cycles | matrix utilization | matrix cycles waiting for L0 | into L0 (B/cycle) | out of L0 (B/cycle) | both (B/cycle) | longest read wait matrix / vector / read-out | issue waits for a slot | egress backpressure cycles | tiles waiting for a read-out (cycles) | load + compute + store cycles | stored + reserved (max) | L1 bytes checked / wrong |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| export_tiles | r8_fresh_post_b4 | R3 bound 16, ordered 16 | yes | 548 | 565 | 0.7664 | 44 | 13.08 | 6.34 | 19.03 | 1 / 16 / 17 | 0 | 0 | 1 | 247 | 12 | 3584 / 0 |
| export_tiles | r8_split_post2_b4 | R3 bound 16, ordered 16 | yes | 611 | 622 | 0.8216 | 60 | 12.57 | 4.12 | 16.46 | 0 / 12 / 14 | 0 | 0 | 0 | 297 | 12 | 2560 / 0 |
| export_tiles | r8_irregular_red_b4 | R3 bound 16, ordered 16 | yes | 235 | 244 | 0.6128 | 36 | 13.07 | 7.08 | 19.67 | 0 / 16 / 16 | 0 | 0 | 0 | 63 | 12 | 1728 / 0 |
| export_tiles | r8_chain_b4 | R3 bound 16, ordered 16 | yes | 690 | 707 | 0.3188 | 40 | 2.23 | 3.62 | 5.79 | 0 / 0 / 10 | 10 | 0 | 0 | 40 | 16 | 2560 / 0 |
| export_tiles | r16_b8_w3 | R3 bound 16, ordered 16 | yes | 1874 | 1890 | 0.9669 | 192 | 52.46 | 17.34 | 69.35 | 0 / 0 / 8 | 0 | 0 | 0 | 1320 | 12 | 32768 / 0 |
| export_tiles | r16_b4_w3 | R3 bound 16, ordered 16 | yes | 2611 | 2634 | 0.9701 | 189 | 37.65 | 18.66 | 55.98 | 1 / 0 / 16 | 0 | 0 | 721 | 1993 | 12 | 49152 / 0 |
| matrix_and_dma_in | r8_fresh_post_b4 | R3 bound 16, ordered 16 | yes | 547 | 547 | 0.7678 | 42 | 13.1 | 0.0 | 13.1 | 0 / 16 / 0 | 0 | 0 | 0 | 0 | 0 |  /  |
| export_rows_partial | r8_fresh_post_b4 | R3 bound 16, ordered 16 | yes | 565 | 593 | 0.7434 | 51 | 12.69 | 6.04 | 18.13 | 1 / 16 / 17 | 0 | 0 | 133 | 353 | 8 | 3024 / 0 |
| export_rows_partial | r8_irregular_red_b4 | R3 bound 16, ordered 16 | yes | 235 | 252 | 0.6128 | 36 | 13.07 | 4.41 | 16.6 | 0 / 12 / 15 | 0 | 0 | 0 | 77 | 8 | 950 / 0 |
| release_by_source | r8_fresh_post_b4 | R3 bound 16, ordered 16 | yes | 548 | 565 | 0.7664 | 44 | 13.08 | 6.34 | 19.03 | 1 / 16 / 17 | 0 | 0 | 0 | 247 | 12 | 3584 / 0 |
| release_by_source | r16_b4_w3 | R3 bound 16, ordered 16 | yes | 2449 | 2472 | 0.9682 | 187 | 40.14 | 19.88 | 59.65 | 1 / 0 / 16 | 0 | 0 | 542 | 2027 | 12 | 49152 / 0 |
| destination_backpressure | r8_fresh_post_b4 | R3 bound 16, ordered 16 | yes | 950 | 992 | 0.4358 | 46 | 7.55 | 3.61 | 10.84 | 1 / 16 / 17 | 498 | 675 | 516 | 344 | 16 | 3584 / 0 |
| destination_backpressure | r16_b8_w3 | R3 bound 16, ordered 16 | yes | 2312 | 2401 | 0.8279 | 192 | 42.52 | 13.65 | 54.59 | 0 / 0 / 8 | 1566 | 1758 | 2496 | 1641 | 16 | 32768 / 0 |
| l1_latency_32_one_outstanding | r16_b8_w3 | R3 bound 16, ordered 16 | yes | 5849 | 5927 | 0.5909 | 192 | 16.81 | 5.53 | 22.11 | 0 / 0 / 8 | 0 | 0 | 0 | 3348 | 12 | 32768 / 0 |
| release_by_source | r16_b8_w3 | R3 bound 16, ordered 16 | yes | 1874 | 1890 | 0.9669 | 192 | 52.46 | 17.34 | 69.35 | 0 / 0 / 8 | 0 | 0 | 0 | 1320 | 12 | 32768 / 0 |
<!-- /GEN -->

One factor at a time on the candidate point (link widths in words per cycle: at the target word size 1, 2, 4 words are 64, 128, 256 B/cycle):

<!-- GEN:pe13_reduced_factors -->
| factor (candidate hardware, one at a time) | base | pass | matrix cycles | total cycles | into L0 (B/cycle) | out of L0 (B/cycle) | matrix cycles waiting for L0 | ingress level (max) | stored + reserved (max) | commit latency (max) | completion after last commit (max) | descriptor latency (max) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| export_tiles (the centre) | r16_b4_w3 | yes | 2611 | 2634 | 37.65 | 18.66 | 189 | 16 | 12 | 1 | 1 | 54 |
| levels_read_out_first | r16_b4_w3 | yes | 2581 | 2604 | 38.09 | 18.88 | 236 | 16 | 12 | 1 | 1 | 22 |
| levels_read_out_first_release_by_source | r16_b4_w3 | yes | 2581 | 2604 | 38.09 | 18.88 | 236 | 16 | 12 | 1 | 1 | 22 |
| release_by_source | r16_b4_w3 | yes | 2449 | 2472 | 40.14 | 19.88 | 187 | 16 | 12 | 1 | 1 | 56 |
| export_tiles (the centre) | r16_b8_w3 | yes | 1874 | 1890 | 52.46 | 17.34 | 192 | 16 | 12 | 1 | 1 | 22 |
| ingress_32 | r16_b8_w3 | yes | 1874 | 1890 | 52.46 | 17.34 | 192 | 32 | 12 | 1 | 1 | 22 |
| ingress_64 | r16_b8_w3 | yes | 1874 | 1890 | 52.46 | 17.34 | 192 | 64 | 12 | 1 | 1 | 22 |
| ingress_8 | r16_b8_w3 | yes | 1874 | 1890 | 52.46 | 17.34 | 192 | 8 | 12 | 1 | 1 | 22 |
| ingress_credits | r16_b8_w3 | yes | 2393 | 2409 | 41.08 | 13.6 | 192 | 4 | 12 | 1 | 1 | 21 |
| l0_read_latency_2 | r16_b8_w3 | yes | 1815 | 1834 | 54.16 | 17.87 | 256 | 16 | 16 | 1 | 1 | 25 |
| l0_read_latency_4 | r16_b8_w3 | yes | 1817 | 1839 | 54.1 | 17.82 | 384 | 16 | 16 | 1 | 1 | 29 |
| l1_latency_1 | r16_b8_w3 | yes | 1874 | 1890 | 52.46 | 17.34 | 192 | 16 | 12 | 1 | 1 | 22 |
| l1_latency_16 | r16_b8_w3 | yes | 1889 | 1935 | 52.04 | 16.93 | 192 | 16 | 12 | 16 | 16 | 52 |
| l1_latency_32 | r16_b8_w3 | yes | 2159 | 2237 | 45.53 | 14.65 | 192 | 12 | 12 | 32 | 32 | 80 |
| l1_latency_32_one_outstanding | r16_b8_w3 | yes | 5849 | 5927 | 16.81 | 5.53 | 192 | 4 | 12 | 32 | 32 | 84 |
| l1_latency_4 | r16_b8_w3 | yes | 1877 | 1899 | 52.37 | 17.26 | 192 | 16 | 12 | 4 | 4 | 28 |
| l1_latency_8 | r16_b8_w3 | yes | 1881 | 1911 | 52.26 | 17.15 | 192 | 16 | 12 | 8 | 8 | 36 |
| levels_read_out_first | r16_b8_w3 | yes | 2101 | 2116 | 46.79 | 15.49 | 314 | 16 | 12 | 1 | 1 | 14 |
| levels_read_out_first_release_by_source | r16_b8_w3 | yes | 2101 | 2116 | 46.79 | 15.49 | 314 | 16 | 12 | 1 | 1 | 14 |
| release_by_source | r16_b8_w3 | yes | 1874 | 1890 | 52.46 | 17.34 | 192 | 16 | 12 | 1 | 1 | 22 |
| shared_link_2 | r16_b8_w3 | yes | 4155 | 4179 | 23.66 | 7.84 | 192 | 4 | 16 | 1 | 1 | 45 |
| shared_link_4 | r16_b8_w3 | yes | 2118 | 2134 | 46.41 | 15.36 | 192 | 16 | 16 | 1 | 1 | 30 |
| width_in1_out1 | r16_b8_w3 | yes | 6235 | 6275 | 15.77 | 5.22 | 192 | 2 | 15 | 1 | 1 | 39 |
| width_in1_out2 | r16_b8_w3 | yes | 6235 | 6259 | 15.77 | 5.24 | 192 | 2 | 14 | 1 | 1 | 23 |
| width_in1_out4 | r16_b8_w3 | yes | 6235 | 6251 | 15.77 | 5.24 | 192 | 2 | 12 | 1 | 1 | 16 |
| width_in2_out1 | r16_b8_w3 | yes | 3163 | 3203 | 31.08 | 10.23 | 192 | 4 | 15 | 1 | 1 | 39 |
| width_in2_out2 | r16_b8_w3 | yes | 3163 | 3187 | 31.08 | 10.28 | 192 | 4 | 14 | 1 | 1 | 23 |
| width_in2_out4 | r16_b8_w3 | yes | 3163 | 3179 | 31.08 | 10.31 | 192 | 4 | 12 | 1 | 1 | 16 |
| width_in4_out1 | r16_b8_w3 | yes | 2074 | 2179 | 47.4 | 15.04 | 192 | 16 | 15 | 1 | 1 | 104 |
| width_in4_out2 | r16_b8_w3 | yes | 1874 | 1898 | 52.46 | 17.26 | 192 | 16 | 14 | 1 | 1 | 30 |
| width_in4_out4 | r16_b8_w3 | yes | 1874 | 1890 | 52.46 | 17.34 | 192 | 16 | 12 | 1 | 1 | 22 |
| export_tiles (the centre) | r8_fresh_post_b4 | yes | 548 | 565 | 13.08 | 6.34 | 44 | 16 | 12 | 1 | 1 | 38 |
| ingress_32 | r8_fresh_post_b4 | yes | 549 | 566 | 13.06 | 6.33 | 42 | 20 | 12 | 1 | 1 | 38 |
| ingress_64 | r8_fresh_post_b4 | yes | 549 | 566 | 13.06 | 6.33 | 42 | 20 | 12 | 1 | 1 | 38 |
| ingress_8 | r8_fresh_post_b4 | yes | 571 | 594 | 12.55 | 6.03 | 43 | 8 | 12 | 1 | 1 | 37 |
| ingress_credits | r8_fresh_post_b4 | yes | 571 | 594 | 12.55 | 6.03 | 43 | 16 | 12 | 1 | 1 | 37 |
| l0_read_latency_2 | r8_fresh_post_b4 | yes | 558 | 578 | 12.85 | 6.2 | 57 | 16 | 16 | 1 | 1 | 39 |
| l0_read_latency_4 | r8_fresh_post_b4 | yes | 585 | 609 | 12.25 | 5.89 | 86 | 16 | 16 | 1 | 1 | 40 |
| l1_latency_1 | r8_fresh_post_b4 | yes | 548 | 565 | 13.08 | 6.34 | 44 | 16 | 12 | 1 | 1 | 38 |
| l1_latency_16 | r8_fresh_post_b4 | yes | 590 | 643 | 12.15 | 5.57 | 42 | 16 | 8 | 16 | 16 | 54 |
| l1_latency_32 | r8_fresh_post_b4 | yes | 757 | 842 | 9.47 | 4.26 | 43 | 10 | 8 | 32 | 32 | 100 |
| l1_latency_4 | r8_fresh_post_b4 | yes | 551 | 574 | 13.01 | 6.24 | 44 | 16 | 12 | 4 | 4 | 44 |
| l1_latency_8 | r8_fresh_post_b4 | yes | 560 | 591 | 12.8 | 6.06 | 42 | 16 | 12 | 8 | 8 | 52 |
| levels_read_out_first | r8_fresh_post_b4 | yes | 606 | 621 | 11.83 | 5.77 | 125 | 16 | 12 | 1 | 1 | 14 |
| levels_read_out_first_release_by_source | r8_fresh_post_b4 | yes | 606 | 621 | 11.83 | 5.77 | 125 | 16 | 12 | 1 | 1 | 14 |
| release_by_source | r8_fresh_post_b4 | yes | 548 | 565 | 13.08 | 6.34 | 44 | 16 | 12 | 1 | 1 | 38 |
| shared_link_2 | r8_fresh_post_b4 | yes | 695 | 719 | 10.31 | 4.98 | 44 | 16 | 16 | 1 | 1 | 58 |
| shared_link_4 | r8_fresh_post_b4 | yes | 617 | 640 | 11.62 | 5.6 | 43 | 16 | 16 | 1 | 1 | 39 |
| width_in1_out1 | r8_fresh_post_b4 | yes | 956 | 996 | 7.5 | 3.6 | 55 | 6 | 15 | 1 | 1 | 50 |
| width_in1_out2 | r8_fresh_post_b4 | yes | 956 | 980 | 7.5 | 3.66 | 55 | 6 | 10 | 1 | 1 | 39 |
| width_in1_out4 | r8_fresh_post_b4 | yes | 956 | 979 | 7.5 | 3.66 | 55 | 6 | 8 | 1 | 1 | 38 |
| width_in2_out1 | r8_fresh_post_b4 | yes | 553 | 597 | 12.96 | 6.0 | 51 | 16 | 15 | 1 | 1 | 53 |
| width_in2_out2 | r8_fresh_post_b4 | yes | 549 | 572 | 13.06 | 6.27 | 43 | 16 | 14 | 1 | 1 | 39 |
| width_in2_out4 | r8_fresh_post_b4 | yes | 548 | 565 | 13.08 | 6.34 | 44 | 16 | 12 | 1 | 1 | 38 |
| width_in4_out1 | r8_fresh_post_b4 | yes | 536 | 580 | 13.37 | 6.18 | 52 | 16 | 15 | 1 | 1 | 69 |
| width_in4_out2 | r8_fresh_post_b4 | yes | 525 | 548 | 13.65 | 6.54 | 42 | 16 | 14 | 1 | 1 | 34 |
| width_in4_out4 | r8_fresh_post_b4 | yes | 525 | 542 | 13.65 | 6.61 | 42 | 16 | 12 | 1 | 1 | 32 |
<!-- /GEN -->

### Target scale: 64x64, 64-byte words

<!-- GEN:pe13_target_runs -->
| experiment | base | hardware | pass | matrix cycles | total cycles | matrix utilization | matrix cycles waiting for L0 | into L0 (B/cycle) | out of L0 (B/cycle) | both (B/cycle) | longest read wait matrix / vector / read-out | issue waits for a slot | egress backpressure cycles | tiles waiting for a read-out (cycles) | load + compute + store cycles | stored + reserved (max) | L1 bytes checked / wrong |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| export_tiles | t64_fresh_post2_b8 | R0 (existing policy), ordered 16 | yes | 3558 | 3597 | 0.9421 | 97 | 221.03 | 72.88 | 291.51 | 1 / 32 / 1 | 0 | 0 | 0 | 1065 | 12 | 262144 / 0 |
| export_tiles | t64_split_post_b8 | R0 (existing policy), ordered 16 | yes | 5309 | 5397 | 0.9491 | 143 | 148.13 | 72.86 | 218.57 | 1 / 65 / 1 | 0 | 0 | 0 | 1450 | 12 | 393216 / 0 |
| export_tiles | t64_b4_a | R0 (existing policy), ordered 16 | yes | 5357 | 5428 | 0.9615 | 299 | 146.8 | 48.29 | 193.18 | 1 / 65 / 1 | 0 | 0 | 0 | 2017 | 12 | 262144 / 0 |
| export_tiles | t64_b4_b | R0 (existing policy), ordered 16 | yes | 7919 | 8050 | 0.7539 | 244 | 99.31 | 48.85 | 146.54 | 1 / 114 / 1 | 0 | 0 | 0 | 1538 | 12 | 393216 / 0 |
| export_tiles | t64_fresh_post2_b8 | R2 matrix first, ordered 16 | yes | 3522 | 3562 | 0.9415 | 96 | 223.29 | 73.59 | 294.38 | 0 / 0 / 32 | 0 | 0 | 0 | 1960 | 12 | 262144 / 0 |
| export_tiles | t64_split_post_b8 | R2 matrix first, ordered 16 | yes | 4917 | 5053 | 0.9451 | 72 | 159.94 | 77.82 | 233.45 | 0 / 1 / 5 | 0 | 0 | 39 | 2794 | 12 | 393216 / 0 |
| export_tiles | t64_b4_a | R2 matrix first, ordered 16 | yes | 5322 | 5393 | 0.944 | 96 | 147.77 | 48.61 | 194.43 | 0 / 60 / 128 | 0 | 0 | 0 | 4482 | 12 | 262144 / 0 |
| export_tiles | t64_b4_b | R2 matrix first, ordered 16 | yes | 7722 | 7921 | 0.7731 | 72 | 101.84 | 49.64 | 148.93 | 0 / 128 / 256 | 0 | 0 | 3745 | 4177 | 12 | 393216 / 0 |
| export_tiles | t64_fresh_post2_b8 | R3 bound 16, ordered 16 | yes | 3522 | 3562 | 0.9415 | 96 | 223.29 | 73.59 | 294.38 | 0 / 2 / 16 | 0 | 0 | 0 | 1960 | 12 | 262144 / 0 |
| export_tiles | t64_split_post_b8 | R3 bound 16, ordered 16 | yes | 4917 | 5053 | 0.9451 | 72 | 159.94 | 77.82 | 233.45 | 0 / 1 / 5 | 0 | 0 | 39 | 2794 | 12 | 393216 / 0 |
| export_tiles | t64_b4_a | R3 bound 16, ordered 16 | yes | 5329 | 5400 | 0.9456 | 167 | 147.58 | 48.55 | 194.18 | 2 / 16 / 17 | 0 | 0 | 0 | 4445 | 12 | 262144 / 0 |
| export_tiles | t64_b4_b | R3 bound 16, ordered 16 | yes | 7734 | 7933 | 0.7719 | 155 | 101.69 | 49.57 | 148.7 | 2 / 16 / 17 | 0 | 0 | 3495 | 4138 | 12 | 393216 / 0 |
| export_tiles | t64_fresh_post2_b8 | R3 bound 16, tagged 16 | yes | 3522 | 3562 | 0.9415 | 96 | 223.29 | 73.59 | 294.38 | 0 / 2 / 16 | 0 | 0 | 0 | 1960 | 12 | 262144 / 0 |
| export_tiles | t64_split_post_b8 | R3 bound 16, tagged 16 | yes | 4917 | 5053 | 0.9451 | 72 | 159.94 | 77.82 | 233.45 | 0 / 1 / 5 | 0 | 0 | 39 | 2794 | 12 | 393216 / 0 |
| export_tiles | t64_b4_a | R3 bound 16, tagged 16 | yes | 5329 | 5400 | 0.9456 | 167 | 147.58 | 48.55 | 194.18 | 2 / 16 / 17 | 0 | 0 | 0 | 4445 | 12 | 262144 / 0 |
| export_tiles | t64_b4_b | R3 bound 16, tagged 16 | yes | 7734 | 7933 | 0.7719 | 155 | 101.69 | 49.57 | 148.7 | 2 / 16 / 17 | 0 | 0 | 3495 | 4138 | 12 | 393216 / 0 |
| width_in1_out1 | t64_fresh_post2_b8 | R3 bound 16, ordered 16 | yes | 12619 | 12755 | 0.563 | 96 | 62.32 | 20.55 | 82.21 | 0 / 0 / 1 | 3552 | 4064 | 0 | 0 | 15 | 262144 / 0 |
| width_in2_out2 | t64_fresh_post2_b8 | R3 bound 16, ordered 16 | yes | 6475 | 6547 | 0.9535 | 96 | 121.46 | 40.04 | 160.16 | 0 / 0 / 1 | 1252 | 2016 | 0 | 2115 | 14 | 262144 / 0 |
| destination_backpressure | t64_fresh_post2_b8 | R3 bound 16, ordered 16 | yes | 4047 | 4424 | 0.9491 | 96 | 194.32 | 59.25 | 237.02 | 0 / 2 / 16 | 2522 | 2830 | 3629 | 2761 | 16 | 262144 / 0 |
| release_by_source | t64_fresh_post2_b8 | R3 bound 16, ordered 16 | yes | 3522 | 3562 | 0.9415 | 96 | 223.29 | 73.59 | 294.38 | 0 / 2 / 16 | 0 | 0 | 0 | 1960 | 12 | 262144 / 0 |
| matrix_and_dma_in | t64_fresh_post2_b8 | R3 bound 16, ordered 16 | yes | 3522 | 3522 | 0.9415 | 96 | 223.29 | 0.0 | 223.29 | 0 / 0 / 0 | 0 | 0 | 0 | 0 | 0 |  /  |
| width_in1_out1 | t64_split_post_b8 | R3 bound 16, ordered 16 | yes | 12683 | 12948 | 0.4806 | 72 | 62.01 | 30.37 | 91.11 | 0 / 1 / 5 | 5409 | 6120 | 0 | 264 | 15 | 393216 / 0 |
| width_in2_out2 | t64_split_post_b8 | R3 bound 16, ordered 16 | yes | 6539 | 6676 | 0.9323 | 72 | 120.27 | 58.9 | 176.7 | 0 / 1 / 2 | 0 | 1536 | 0 | 3081 | 10 | 393216 / 0 |
| destination_backpressure | t64_split_post_b8 | R3 bound 16, ordered 16 | yes | 5862 | 6175 | 0.9516 | 72 | 134.16 | 63.68 | 191.04 | 0 / 1 / 5 | 2725 | 4102 | 2151 | 3445 | 16 | 393216 / 0 |
| release_by_source | t64_split_post_b8 | R3 bound 16, ordered 16 | yes | 4917 | 5053 | 0.9451 | 72 | 159.94 | 77.82 | 233.45 | 0 / 1 / 5 | 0 | 0 | 0 | 2789 | 12 | 393216 / 0 |
| matrix_and_dma_in | t64_split_post_b8 | R3 bound 16, ordered 16 | yes | 4917 | 4917 | 0.9451 | 72 | 159.94 | 0.0 | 159.94 | 0 / 1 / 0 | 0 | 0 | 0 | 0 | 0 |  /  |
<!-- /GEN -->

### Held-out workloads

<!-- GEN:pe13_heldout_runs -->
| experiment | base | hardware | pass | matrix cycles | total cycles | matrix utilization | matrix cycles waiting for L0 | into L0 (B/cycle) | out of L0 (B/cycle) | both (B/cycle) | longest read wait matrix / vector / read-out | issue waits for a slot | egress backpressure cycles | tiles waiting for a read-out (cycles) | load + compute + store cycles | stored + reserved (max) | L1 bytes checked / wrong |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| export_tiles | h16_full_resident_b4 | R0 (existing policy), ordered 16 | yes | 4251 | 4274 | 0.9301 | 192 | 15.66 | 15.33 | 30.91 | 0 / 0 / 0 | 0 | 0 | 0 | 1364 | 12 | 65536 / 0 |
| export_tiles | h16_full_resident_b4 | R3 bound 16, ordered 16 | yes | 4251 | 4274 | 0.9301 | 192 | 15.66 | 15.33 | 30.91 | 0 / 0 / 0 | 0 | 0 | 0 | 1364 | 12 | 65536 / 0 |
| export_tiles | h16_chain_mvm_b8 | R0 (existing policy), ordered 16 | yes | 2465 | 2488 | 0.4479 | 83 | 5.4 | 9.88 | 15.23 | 1 / 0 / 1 | 0 | 0 | 0 | 0 | 12 | 24576 / 0 |
| export_tiles | h16_chain_mvm_b8 | R3 bound 16, ordered 16 | yes | 2454 | 2477 | 0.4499 | 72 | 5.42 | 9.92 | 15.3 | 0 / 0 / 1 | 0 | 0 | 0 | 0 | 12 | 24576 / 0 |
| export_tiles | h16_fresh_reads_b8 | R0 (existing policy), ordered 16 | yes | 3179 | 3202 | 0.9361 | 237 | 30.92 | 15.35 | 46.05 | 1 / 1 / 1 | 0 | 0 | 0 | 1072 | 12 | 49152 / 0 |
| export_tiles | h16_fresh_reads_b8 | R3 bound 16, ordered 16 | yes | 3179 | 3202 | 0.9361 | 144 | 30.92 | 15.35 | 46.05 | 0 / 1 / 0 | 0 | 0 | 0 | 1012 | 12 | 49152 / 0 |
| export_tiles | h16_resident_post_b4 | R0 (existing policy), ordered 16 | yes | 7003 | 7030 | 0.5623 | 384 | 9.5 | 9.32 | 18.79 | 1 / 32 / 1 | 0 | 0 | 0 | 20 | 12 | 65536 / 0 |
| export_tiles | h16_resident_post_b4 | R3 bound 16, ordered 16 | yes | 8125 | 8148 | 0.4847 | 192 | 8.19 | 8.04 | 16.21 | 0 / 16 / 0 | 0 | 0 | 0 | 20 | 12 | 65536 / 0 |
| export_tiles | h8_weight_post_b4 | R0 (existing policy), ordered 16 | yes | 521 | 544 | 0.7869 | 141 | 8.29 | 7.53 | 15.47 | 1 / 16 / 1 | 0 | 0 | 0 | 124 | 12 | 4096 / 0 |
| export_tiles | h8_weight_post_b4 | R3 bound 16, ordered 16 | yes | 465 | 488 | 0.8903 | 48 | 9.29 | 8.39 | 17.25 | 0 / 8 / 16 | 0 | 0 | 10 | 202 | 12 | 4096 / 0 |
| export_tiles | h8_act_post_b4 | R0 (existing policy), ordered 16 | yes | 415 | 438 | 0.8265 | 107 | 7.09 | 8.18 | 14.9 | 1 / 13 / 1 | 0 | 0 | 0 | 84 | 12 | 3584 / 0 |
| export_tiles | h8_act_post_b4 | R3 bound 16, ordered 16 | yes | 386 | 409 | 0.8472 | 42 | 7.63 | 8.76 | 15.96 | 0 / 6 / 14 | 0 | 0 | 43 | 134 | 12 | 3584 / 0 |
| export_tiles | h8_n5_red_b4 | R0 (existing policy), ordered 16 | yes | 382 | 400 | 0.7513 | 86 | 15.08 | 7.68 | 22.08 | 1 / 17 / 1 | 0 | 0 | 2 | 160 | 12 | 3072 / 0 |
| export_tiles | h8_n5_red_b4 | R3 bound 16, ordered 16 | yes | 350 | 365 | 0.7943 | 40 | 16.46 | 8.42 | 24.2 | 1 / 16 / 16 | 0 | 0 | 63 | 177 | 12 | 3072 / 0 |
| export_tiles | h8_split_weight_stall_b4 | R0 (existing policy), ordered 16 | yes | 396 | 407 | 0.7879 | 93 | 7.76 | 6.29 | 13.84 | 1 / 8 / 1 | 0 | 0 | 0 | 67 | 12 | 2560 / 0 |
| export_tiles | h8_split_weight_stall_b4 | R3 bound 16, ordered 16 | yes | 386 | 401 | 0.8005 | 60 | 7.96 | 6.38 | 14.04 | 0 / 4 / 5 | 0 | 0 | 2 | 83 | 12 | 2560 / 0 |
| export_tiles | h64_full_fresh_b4 | R0 (existing policy), ordered 16 | yes | 5151 | 5222 | 0.9476 | 190 | 152.68 | 75.3 | 225.9 | 1 / 0 / 1 | 0 | 0 | 57 | 2638 | 12 | 393216 / 0 |
| export_tiles | h64_full_fresh_b4 | R3 bound 16, ordered 16 | yes | 4993 | 5064 | 0.9459 | 120 | 157.51 | 77.65 | 232.95 | 1 / 0 / 16 | 0 | 0 | 1241 | 3453 | 12 | 393216 / 0 |
| export_tiles | h64_split_post_b4 | R0 (existing policy), ordered 16 | yes | 9475 | 9521 | 0.6972 | 193 | 83.0 | 27.53 | 110.13 | 1 / 65 / 1 | 0 | 0 | 0 | 296 | 12 | 262144 / 0 |
| export_tiles | h64_split_post_b4 | R3 bound 16, ordered 16 | yes | 9958 | 10008 | 0.6621 | 177 | 78.97 | 26.19 | 104.77 | 2 / 16 / 17 | 0 | 0 | 0 | 800 | 12 | 262144 / 0 |
<!-- /GEN -->

### Synthesis (generic gates)

Read-out engine. Payload bits are the response store (and the egress FIFO where present); everything else - lane registers, tags, valid and
in-flight bits, pointers, descriptor queue, the list of started descriptors - is control and metadata.

<!-- GEN:pe13_synth_engine -->
| job | what | payload bits | control and metadata flip-flops | GE with payload as flip-flops | GE without payload | longest path (NAND2 levels) | register to register | longest paths between port groups |
|---|---|---|---|---|---|---|---|---|
| dmao_ordered_q16_wb8 | read-out engine, ordered issue, 4 lanes, response store 16 words, 8-byte words | 1024 | 537 | 24775 | 19143 | 62 | 62 | registers -> registers: 62; lane_grant -> registers: 47; registers -> status: 43 |
| dmao_tagged_q16_wb8 | read-out engine, tagged issue, 4 lanes, response store 16 words, 8-byte words | 1024 | 554 | 33584 | 27952 | 64 | 64 | registers -> registers: 64; lane_grant -> registers: 51; registers -> status: 43 |
| dmao_ordered_q16_wb64 | read-out engine, ordered issue, 4 lanes, response store 16 words, 64-byte words | 8192 | 546 | 143809 | 98753 | 62 | 62 | registers -> registers: 62; lane_grant -> registers: 47; registers -> status: 43 |
| dmao_tagged_q16_wb64 | read-out engine, tagged issue, 4 lanes, response store 16 words, 64-byte words | 8192 | 563 | 204965 | 159909 | 66 | 66 | registers -> registers: 66; lane_grant -> registers: 55; registers -> status: 43 |
| dmao_ordered_q8_wb64 | read-out engine, ordered issue, 4 lanes, response store 8 words, 64-byte words | 4096 | 534 | 71727 | 49199 | 66 | 66 | registers -> registers: 66; lane_grant -> registers: 51; registers -> status: 43 |
| dmao_tagged_q8_wb64 | read-out engine, tagged issue, 4 lanes, response store 8 words, 64-byte words | 4096 | 540 | 102172 | 79644 | 68 | 68 | registers -> registers: 68; lane_grant -> registers: 53; registers -> status: 43 |
| dmao_ordered_q32_wb64 | read-out engine, ordered issue, 4 lanes, response store 32 words, 64-byte words | 16384 | 558 | 287473 | 197361 | 66 | 66 | registers -> registers: 66; lane_grant -> registers: 53; registers -> status: 43 |
| dmao_tagged_q32_wb64 | read-out engine, tagged issue, 4 lanes, response store 32 words, 64-byte words | 16384 | 602 | 412353 | 322241 | 68 | 68 | registers -> registers: 68; lane_grant -> registers: 55; registers -> status: 43 |
| dmao_ordered_q64_wb64 | read-out engine, ordered issue, 4 lanes, response store 64 words, 64-byte words | 32768 | 570 | 574856 | 394632 | 62 | 62 | registers -> registers: 62; lane_grant -> registers: 49; registers -> status: 43 |
| dmao_tagged_q64_wb64 | read-out engine, tagged issue, 4 lanes, response store 64 words, 64-byte words | 32768 | 673 | 816693 | 636469 | 72 | 68 | registers -> registers: 68; lane_grant -> registers: 55; registers -> status: 43 |
| dmao_tagged_q8_fifo8_wb64 | read-out engine, tagged issue, 4 lanes, response store 8 words, egress FIFO 8 words, 64-byte words | 8192 | 556 | 166663 | 121607 | 66 | 66 | registers -> registers: 66; lane_grant -> registers: 53; registers -> status: 43 |
| dmao_ordered_q16_fifo16_wb64 | read-out engine, ordered issue, 4 lanes, response store 16 words, egress FIFO 16 words, 64-byte words | 16384 | 571 | 242514 | 152402 | 66 | 66 | registers -> registers: 66; lane_grant -> registers: 51; registers -> status: 43 |
| dmao_tagged_q16_fifo16_wb64 | read-out engine, tagged issue, 4 lanes, response store 16 words, egress FIFO 16 words, 64-byte words | 16384 | 588 | 303315 | 213203 | 66 | 66 | registers -> registers: 66; lane_grant -> registers: 55; registers -> status: 43 |
| dmao_ordered_q8_2lanes_wb64 | read-out engine, ordered issue, 2 lanes, response store 8 words, 64-byte words | 4096 | 498 | 49839 | 27311 | 64 | 64 | registers -> registers: 64; lane_grant -> registers: 44; registers -> status: 43 |
| dmao_tagged_q8_2lanes_wb64 | read-out engine, tagged issue, 2 lanes, response store 8 words, 64-byte words | 4096 | 508 | 63374 | 40846 | 60 | 60 | registers -> registers: 60; registers -> status: 43; link_take -> registers: 42 |
| dmao_ordered_q4_1lane_wb64 | read-out engine, ordered issue, 1 lanes, response store 4 words, 64-byte words | 2048 | 473 | 20829 | 9565 | 53 | 53 | registers -> registers: 53; registers -> status: 43; descriptor -> registers: 42 |
| dmao_ordered_q16_wb64_form_of_l0_dma | read-out engine, ordered issue, 4 lanes, response store 16 words, 64-byte words; issue logic written as l0_dma writes it (ASEL = 0) | 8192 | 546 | 146449 | 101393 | 110 | 110 | registers -> registers: 110; lane_grant -> registers: 102; registers -> status: 43 |
| dmao_tagged_q16_wb64_form_of_l0_dma | read-out engine, tagged issue, 4 lanes, response store 16 words, 64-byte words; issue logic written as l0_dma writes it (ASEL = 0) | 8192 | 563 | 208822 | 163766 | 112 | 112 | registers -> registers: 112; lane_grant -> registers: 98; registers -> status: 43 |
<!-- /GEN -->

Candidate C as the egress FIFO, alone (what an egress FIFO behind the response store adds):

<!-- GEN:pe13_synth_fifo -->
| job | what | payload bits | control and metadata flip-flops | GE with payload as flip-flops | GE without payload | longest path (NAND2 levels) | register to register | longest paths between port groups |
|---|---|---|---|---|---|---|---|---|
| egress_fifo_c_q16_wb64 | candidate C as ordered egress FIFO: 16 words of 64 bytes, 4 words in and out (the PE-1.2 buffer) | 8192 | 25 | 96100 | 51044 | 37 | 34 | link_in -> registers: 37; registers -> registers: 34; link_in -> link_take: 20 |
| egress_fifo_c_q8_wb64 | candidate C as ordered egress FIFO: 8 words of 64 bytes | 4096 | 16 | 63198 | 40670 | 33 | 29 | link_in -> registers: 33; registers -> registers: 29; link_in -> link_take: 18 |
<!-- /GEN -->

Interconnect (arbiters, response routing, shallow banks so that the routing and not the memory is measured):

<!-- GEN:pe13_synth_interconnect -->
| job | what | payload bits | control and metadata flip-flops | GE with payload as flip-flops | GE without payload | longest path (NAND2 levels) | register to register | longest paths between port groups |
|---|---|---|---|---|---|---|---|---|
| l0_rx_b8x64_R0 | extended interconnect, 8 banks of 4 words of 64 bytes, 2 clients of 5 lanes + read-out of 4 lanes, read policy R0, W3 write arbitration | 16384 | 4528 | 672687 | 582575 | 173 | 142 | write_request -> write_grant: 158; write_request -> registers: 153; registers -> write_grant: 147 |
| l0_rx_b8x64_R1 | extended interconnect, 8 banks of 4 words of 64 bytes, 2 clients of 5 lanes + read-out of 4 lanes, read policy R1, W3 write arbitration | 16384 | 4536 | 681588 | 591476 | 174 | 140 | write_request -> write_grant: 157; write_request -> registers: 151; registers -> write_grant: 146 |
| l0_rx_b8x64_R2 | extended interconnect, 8 banks of 4 words of 64 bytes, 2 clients of 5 lanes + read-out of 4 lanes, read policy R2, W3 write arbitration | 16384 | 4520 | 670203 | 580091 | 166 | 138 | write_request -> write_grant: 149; write_request -> registers: 149; registers -> write_grant: 139 |
| l0_rx_b8x64_R3 | extended interconnect, 8 banks of 4 words of 64 bytes, 2 clients of 5 lanes + read-out of 4 lanes, read policy R3, W3 write arbitration | 16384 | 4712 | 683498 | 593386 | 166 | 139 | write_request -> registers: 150; write_request -> write_grant: 149; registers -> write_grant: 140 |
| l0_rx_b8x64_R3_two_clients | the same without the read-out client (what the third client's lanes and routing cost) | 16384 | 4616 | 641741 | 551629 | 173 | 138 | write_request -> write_grant: 154; write_request -> registers: 149; registers -> write_grant: 143 |
| l0_banked_b8x64_imported | the imported interconnect l0_banked at the same size (two read clients): the reference for the extended one | 16384 | 4496 | 632509 | 542397 | 175 | 136 | write_request -> write_grant: 158; registers -> write_grant: 147; write_request -> registers: 146 |
<!-- /GEN -->

Integration:

<!-- GEN:pe13_synth_integrated -->
| job | what | payload bits | control and metadata flip-flops | GE with payload as flip-flops | GE without payload | longest path (NAND2 levels) | register to register | longest paths between port groups |
|---|---|---|---|---|---|---|---|---|
| dma_in_c_wb64 | candidate C ingress (16 words) and the DMA write engine (4 lane registers of 64 bytes), wired as in the top | 10240 | 202 | 118488 | 62168 | 120 | 120 | registers -> registers: 120; lane_grant -> registers: 118; link_offer -> registers: 38 |
| dma_bidir_ordered_wb64 | both DMA directions without the memory: C ingress + write engine + read-out engine (ordered issue, 16 words) | 18432 | 748 | 265577 | 164201 | 123 | 123 | registers -> registers: 123; lane_grant -> registers: 121; registers -> status: 43 |
| dma_bidir_tagged_wb64 | both DMA directions without the memory: C ingress + write engine + read-out engine (tagged issue, 16 words) | 18432 | 765 | 328752 | 227376 | 123 | 123 | registers -> registers: 123; lane_grant -> registers: 121; registers -> status: 43 |
| read_path_R0_ordered_wb8 | interconnect (R0) with the read-out engine (ordered) as its third client, 8-byte words: the paths that cross the boundary | 3072 | 1407 | 124129 | 107233 | 156 | 143 | write_request -> write_grant: 156; registers -> write_grant: 150; write_request -> registers: 149 |
| read_path_R2_ordered_wb8 | interconnect (R2) with the read-out engine (ordered) as its third client, 8-byte words: the paths that cross the boundary | 3072 | 1399 | 123341 | 106445 | 148 | 133 | write_request -> write_grant: 148; write_request -> registers: 141; registers -> write_grant: 140 |
| read_path_R3_ordered_wb8 | interconnect (R3) with the read-out engine (ordered) as its third client, 8-byte words: the paths that cross the boundary | 3072 | 1591 | 129229 | 112333 | 168 | 157 | read_request -> registers: 168; registers -> registers: 157; write_request -> write_grant: 156 |
| read_path_R3_tagged_wb8 | interconnect (R3) with the read-out engine (tagged) as its third client, 8-byte words: the paths that cross the boundary | 3072 | 1624 | 138634 | 121738 | 164 | 155 | read_request -> registers: 164; registers -> registers: 155; levels -> registers: 151 |
| matrix_subsystem_8x8_pe1_2 | the integrated matrix / L0 subsystem at 8x8 with candidate C (the PE-1.2 point): the reference for the next row | 17664 | 14739 | 637003 | 539851 | 301 |  |  |
| matrix_subsystem_8x8_pe1_3 | the same with the extended interconnect (R3, bound 16) and the read-out engine (ordered, 16 words): the integrated L0 memory subsystem with both DMA directions | 18688 | 15322 | 665718 | 562934 | 311 |  |  |
<!-- /GEN -->

The response tracker and the reorder buffer are not modules of their own: the difference between the two engine rows of equal capacity is
what tags, valid bits and the reorder buffer's addressing cost over the lane stores.

## Findings

<!-- GEN:pe13_findings -->
- **Correctness.** 265 of 265 workload runs pass (reduced 219 of 219, target 26 of 26, held out 20 of 20); 13232968 L1 bytes compared with the functional reference, 0 wrong; 0 L0 words wrong; 0 contract-monitor violations. Unit bench 731 of 731 runs identical to the cycle model; protocol pair 100 of 100 pass with identical C++ and SV logs in 100.
- **Read policy and the matrix.** Relative to R0 on the same reduced-scale experiments, the mean matrix cycle count is 1.003 with R1, 0.9784 with R2 and 0.9788 with R3 at bound 16 (worst single experiment: 1.0466, 1.0321, 1.0321). Matrix-first policies help because a tile that waits for an operand word delays everything behind it, while a read-out that waits delays only its own stream.
- **Fairness.** Longest wait of a request for a bank in any reduced-scale run (matrix / vector / read-out, cycles): R0 1 / 9 / 1; R1 2 / 2 / 2; R2 0 / 16 / 32; R3 bound 16: 1 / 16 / 17. Only R1 and R3 have a proved bound; with R2 the workloads happened not to starve the read-out, and the screening's adversarial traffic does: 8 model points do not finish, all of them R2.
- **The bound of R3.** bound 4: matrix cycles 0.9882 of R0, longest read-out wait 5; bound 8: matrix cycles 0.9854 of R0, longest read-out wait 9; bound 16: matrix cycles 0.9788 of R0, longest read-out wait 17; bound 32: matrix cycles 0.9784 of R0, longest read-out wait 32. A small bound moves R3 towards round robin (the read-out is promoted often); from 16 on the matrix sees what it sees with static priority.
- **Ordered against tagged issue.** 13 of 14 reduced-scale experiments have the same total cycle count with either; mean total cycles relative to R0: ordered 0.9816, tagged 0.9824. Logic without payload at 64-byte words: ordered 98753 GE, tagged 159909 GE; control and metadata flip-flops 546 against 563. Strict stream order at the output means a word that arrives early waits in either organisation; the reorder buffer only moves where it waits.
- **Capacity of the response store.** Total cycles relative to R0, mean (worst): 8 words 1.0574 (1.39); 16 words 0.9816 (1.0281); 32 words 0.9799 (1.0281); 16 words and an egress FIFO of 16: 0.9818 (1.0298). The worst cases of the small store are the experiments with destination backpressure: the store is what keeps reading L0 while the destination is away.
- **Release of a result buffer.** Matrix cycles with release by completion against release by source release, candidate point: r16_b4_w3: 2611 against 2449 (tiles waited 721 against 542 cycles); r16_b8_w3: 1874 against 1874 (tiles waited 0 against 0 cycles); r8_fresh_post_b4: 548 against 548 (tiles waited 1 against 0 cycles).
- **Matrix first or read-out first is not a one-way question.** The levels of R3 are run-time inputs; with the same hardware, matrix cycles (matrix cycles waiting for L0; longest operand-read wait; cycles tiles waited for the read-out of the result buffer they reuse): r16_b4_w3: matrix first 2611 (189; 1; 721), matrix first with release by source 2449 (187; 1; 542), read-out first 2581 (236; 16; 0), read-out first with release by source 2581 (236; 16; 0); r16_b8_w3: matrix first 1874 (192; 0; 0), matrix first with release by source 1874 (192; 0; 0), read-out first 2101 (314; 8; 0), read-out first with release by source 2101 (314; 8; 0); r8_fresh_post_b4: matrix first 548 (44; 1; 1), matrix first with release by source 548 (44; 1; 0), read-out first 606 (125; 9; 0), read-out first with release by source 606 (125; 9; 0). Serving the read-out first makes the operand reader wait up to the bound, and can still finish the matrix sooner when tiles are waiting for a result buffer to be read out. Which level order is better depends on whether the store or the operand supply is the tile's critical dependency; this phase does not settle it.
- **Link widths.** Total cycles at 1, 2 and 4 words per cycle in both directions, candidate point: r16_b8_w3: 6275 / 3187 / 1890; r8_fresh_post_b4: 996 / 572 / 542. Narrowing only the egress link (into L0 at 4 words): r16_b8_w3: 2179 / 1898 / 1890; r8_fresh_post_b4: 580 / 548 / 542; only the ingress link: r16_b8_w3: 6251 / 3179 / 1890; r8_fresh_post_b4: 979 / 565 / 542.
- **L1 latency (model).** Total cycles at latencies of 1, 4, 8, 16, 32 cycles, candidate point: r16_b8_w3: 1890 / 1899 / 1911 / 1935 / 2237; r8_fresh_post_b4: 565 / 574 / 591 / 643 / 842.
- **Target scale (64x64, 64-byte words).** Mean matrix cycles relative to R0 on the four bases: R0 (existing policy), ordered 16: 1.0; R2 matrix first, ordered 16: 0.9712; R3 bound 16, ordered 16: 0.9719; R3 bound 16, tagged 16: 0.9719. Candidate point, `export_tiles`: t64_fresh_post2_b8: 3522 matrix cycles, 223.29 B/cycle into L0, 73.59 B/cycle out, longest read wait matrix / read-out 0 / 16; t64_split_post_b8: 4917 matrix cycles, 159.94 B/cycle into L0, 77.82 B/cycle out, longest read wait matrix / read-out 0 / 5; t64_b4_a: 5329 matrix cycles, 147.58 B/cycle into L0, 48.55 B/cycle out, longest read wait matrix / read-out 2 / 17; t64_b4_b: 7734 matrix cycles, 101.69 B/cycle into L0, 49.57 B/cycle out, longest read wait matrix / read-out 2 / 17.
- **Held-out workloads: the candidate is not better everywhere.** 20 of 20 runs pass. Candidate against R0, matrix cycles: mean 0.989; faster on 6 of 10 bases (best 0.8925), equal on 2, **slower on 2**: h64_split_post_b4 1.051 (9958 cycles against 9475); h16_resident_post_b4 1.1602 (8125 cycles against 7003). In both slower bases tiles wait for vector operations whose descriptors mark them as independent (not critical).
- **Diagnostic runs on the two slower held-out bases** (declared as diagnosis; nothing was chosen from them): h16_resident_post_b4, vector independent above read out: 7257 cycles; h16_resident_post_b4, all levels equal except matrix: 7257 cycles; h64_split_post_b4, vector independent above read out: 9958 cycles; h64_split_post_b4, all levels equal except matrix: 9958 cycles. Raising the independent vector level above the read-out recovers part of the difference on one base and nothing on the other. The rest is NOT explained by these runs. A likely cause, not verified: R0 lets the vector client go ahead of the matrix readers on every second contested grant, which no matrix-first order does, and in these bases the tiles wait for the vector client. R3 can only use a criticality hint that is set; these workloads do not set it for the operations their tiles wait for.
- **Timing risk (generic gate levels, not delays).** The read-out engine written in the form of `l0_dma` has a longest path of 110 NAND2 levels (bank grant to register: 102); `l0_dma` itself at the same size: 120. Restructured (the implementation): 62 levels, bank grant to register 47; logic without payload 101393 GE before and 98753 GE after. One bank's arbiter, request to select: R0 8, R1 11, R2 5, R3 51 levels (docs/19).
- **Formal.** 33 of 33 checks came out as expected: 24 with an inductive proof, 7 bounded only, 2 counterexamples shown on purpose. A against C by induction: established for 16_4, 16_4_w8, 32_4, 8_2. Seeded bugs: 10 of 10 refuted by a formal check, 9 detected by simulation (illegal response acceptance after reset: no simulation vehicle, formal only).
<!-- /GEN -->

## Recommendation for architecture review

Working candidate, as `config/pe13_candidate.yaml`; each item can be changed at review without touching the others:

| Item | Working value | Why | Alternative kept |
|---|---|---|---|
| Read arbitration | R3: matrix readers at the first level, critical vector operations second, the read-out third, independent vector operations last; bound 16 | the matrix keeps the performance of static priority, and every client has a proved bound on its wait at a bank | R2 if no bound is wanted (cheapest arbiter; the read-out and the vector client can then wait without limit); R1 where fairness matters more than matrix cycles |
| Read-out issue | ordered, four lanes | the cycle counts of tagged issue at lower logic cost; no tags | tagged issue if banks with different read latencies ever appear |
| Response store | 16 words (four per lane), no separate egress FIFO | 8 words cost cycles under destination backpressure; 32 words and an added FIFO changed the cycle counts very little in these workloads (the findings give the ratios) | 32 words if the destination proves burstier than the model |
| Release of a result buffer | by source release | not slower than release by completion in any run here, faster where tiles wait for a result buffer; legal: the region is free once its last read was granted | by completion (simpler for a scheduler that tracks one event per descriptor) |
| Ingress | candidate C, 16 words (docs/24) | PE-1.2, and the equivalence proof of this phase | A (reference), D |

The recommendation rests on reduced- and target-scale RTL simulation with a behavioural L1 and on generic synthesis. It is not a timing or
area result.

**Two reservations the review should weigh, both from the data above.**

- *The held-out workloads do not all agree.* On most of them the candidate is as fast as R0 or faster, on two it is slower (the findings
  give the numbers). In those two, tiles wait for vector operations that are not marked critical. Diagnostic runs explain part of the
  difference on one of them and none on the other; the cause is not established. R3 has what is needed to express another order - its
  levels are run-time inputs and it has a criticality bit per vector operation - but whether hints that describe the real dependencies
  would close the gap was not measured. Nothing was re-tuned on the held-out workloads.
- *R3's arbiter is the deepest* of the four by a wide margin (the findings give the gate levels). If the read path's timing does not close
  with it, R2 with a separate, slower starvation guard, or R1, are the candidates to return to; R3 is the write side's W3 arbiter, so the
  write path carries the same depth today.


## Unresolved risks

- **L1 is a model.** The response store and the bound were sized against modelled latencies and backpressure. A real L1 with other burst
  behaviour changes the capacity question first.
- **Timing is not addressed.** The cross-module read path (arbiter, grant, issue) is measured in generic gate levels only; R3's arbiter is
  the deepest. No statement about 1.5 GHz.
- **The matrix workloads with the read-out engine run in the C++ harness only.**
- **Order and completion are not proved for all states** (bounded harness; simulation). The reservation rule is.
- **Equivalence of A and C is proved for one-byte words**; wider words rest on a data-independence argument (docs/18).
- **One read-out descriptor at a time**, one per tile or per row. A scheduler that issues many small descriptors pays the start latency of
  each; no experiment here measures a different descriptor granularity at target scale.
- **The read levels are static per client**, except the vector client's criticality bit. The level order that is best depends on what a
  tile is waiting for (operands, a vector result, or the read-out of a result buffer): the level experiments and the held-out workloads
  show cases for each. A criticality hint for the read-out, and hints for vector operations that tiles wait for, were not explored.
- **`l0_dma` keeps its long issue path** (docs/19).

## Reproduction

`results/pe1_3/reproduce.sh` (`make pe1_3`); `make pe1_3-quick` is what CI runs. Raw data: `results/pe1_3/*.csv`,
`*_counters.json.gz` (every counter of every run), `traces/` (timelines and waveforms), `manifest.json` (lists, seeds, tools, hashes).

<!-- GEN:pe13_traces -->
| experiment (results/pe1_3/traces/) | shows | base | hardware | matrix cycles | total cycles | matrix cycles waiting for L0 | longest read wait matrix / read-out | issue waits for a slot | egress backpressure | tiles waiting for a read-out | load + compute + store cycles | FST |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| concurrent_ingress_and_egress | transfers into L0 and read-outs to L1 at the same time, with the matrix and the vector client (double-buffered GEMM: operands refilled per tile, two result buffers) | r8_fresh_post_b4 | R3 bound 16, ordered 16 | 548 | 565 | 44 | 1 / 17 | 0 | 0 | 1 | 247 | waveform.fst |
| matrix_starved_by_dma_reads | the read levels turned round (read-out first, matrix last): the operand reader waits for the banks the read-out uses | r16_b4_w3 | R3 bound 16, ordered 16 | 2581 | 2604 | 236 | 16 / 0 | 0 | 0 | 0 | 989 | - |
| recovery_with_the_candidate_policy | the same workload with the candidate levels (matrix first, read-out behind, bound 16) | r16_b4_w3 | R3 bound 16, ordered 16 | 2611 | 2634 | 189 | 1 / 16 | 0 | 0 | 721 | 1993 | - |
| credit_exhaustion_and_recovery | a response store of 8 words and a destination that takes words 3 of 11 cycles: issue stops for lack of free slots and resumes | r8_fresh_post_b4 | R3 bound 16, ordered 8 | 696 | 783 | 42 | 0 / 12 | 415 | 346 | 312 | 332 | waveform.fst |
| double_buffered_gemm_release_by_source | a result buffer is given back to the matrix when its last read was granted, before the data are committed in L1 | r8_fresh_post_b4 | R3 bound 16, ordered 16 | 548 | 565 | 44 | 1 / 17 | 0 | 0 | 0 | 247 | - |
| long_destination_stall | a destination stall of 400 cycles: the stream waits, tiles whose result buffer is not read out yet wait, nothing is lost | r16_b8_w3 | R3 bound 16, ordered 16 | 2312 | 2401 | 192 | 0 / 8 | 1566 | 1758 | 2496 | 1641 | - |
| tagged_issue_under_bank_conflicts | tagged issue with the reorder buffer on irregular tiles | r8_irregular_red_b4 | R3 bound 16, tagged 16 | 235 | 244 | 36 | 0 / 16 | 2 | 0 | 0 | 64 | - |
| target_64x64_concurrent | the candidate at target scale: 64x64, eight banks, 64-byte words, both directions | t64_fresh_post2_b8 | R3 bound 16, ordered 16 | 3522 | 3562 | 96 | 0 / 16 | 0 | 0 | 0 | 1960 | - |
<!-- /GEN -->
