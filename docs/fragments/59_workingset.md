**What the two tables say.**

1. **A footprint is not a working set.** `kx64_stream`, the largest workload of the closure's capacity set, moves 3,072 KiB through the L1 and
   would need 4,608 KiB with unique addresses; its live working set is 48 KiB: the operands of one tile and its result. The four workloads of set K
   have live working sets of 18 KiB to 48 KiB. For them the L1 is a staging buffer whatever its size, which is why the closure found capacity to matter
   only across gaps of the external interface (docs/44).
2. **The revisit workloads have live working sets of 104 KiB to 1,412 KiB, and their shape decides what a capacity can do.**
   LAYERED (every weight block in turn, pass after pass): after the first pass every block is waiting for its next use, so the live working set is the
   whole set of distinct weights (`rv_iii_layered_g72_m4`: 1,154 KiB live, 1,152 KiB of distinct weights). A cache smaller than the set holds nothing
   useful at the moment it is needed.
   GROUPED (visits drawn with a skew): blocks that are used rarely are live only briefly, so the peak live set is far below the distinct weights
   (`rv_iii_grouped_g84_m4`: 434 KiB live, 944 KiB of distinct weights). A cache well below the distinct set already holds most of what is used again.
3. **What is in the L1 under static scheduling is mostly not what will be used again.** At 512 KiB the rings hold 187 KiB to 346 KiB of useful words on
   average and 26 KiB to 153 KiB of dead ones (still there, every reader done, not yet overwritten); and every visit fetches its block from outside
   again (`rvh_i_layered_g10_m4`: 680 KiB fetched for 160 KiB of distinct weights). The reuse-aware policy fetches what it does not hold: 200 KiB for the
   same workload, with the L1 less than half occupied; where the set does not fit, its L1 is full (largest useful occupation 495 KiB to 510 KiB of 512)
   and how much it saves depends on the shape (point 2).
4. **Storage that is reserved and not yet filled, and blocks in flight, are small at the peak**: at most 32 KiB reserved and 48 KiB in flight at the
   moment of the largest useful occupation. Results waiting for their drain: at most 2 KiB at that moment with an eager drain on a steady interface
   (on an interface that is unavailable for long this is the quantity that grows: section 5).
5. **The double-buffering requirement is 18 KiB to 48 KiB** (two results and the largest operand block): negligible against any capacity considered.
6. **At the interface of 256 bytes per cycle none of this changes the cycles**: static and reuse-aware runs of all 18 revisit workloads are equal to
   the cycle at 512 KiB. The matrix is the limit; what changes is the traffic. Where it changes the cycles is in sections 4 to 6.
7. **Blocks placed in the L1 at one time: up to 189 operand blocks and up to 128 results** at 512 KiB. This is the demand for regions at block
   granularity that docs/61 section 2 uses.
