**Reading of sections 4 and 5 (MODEL; the RTL runs of section 6 confirm the points marked RTL).**

1. **With an external interface of 256 bytes per cycle that is always available, no policy and no capacity changes the cycles** (every cell of the
   first table is 1.000 to 1.002; at 128 bytes per cycle, in the sensitivity runs of section 7, the same holds for `static` and `lru`): the matrix is
   the limit. Policies then differ only in traffic: the reuse-aware ones fetch 37 % to 72 % of what static scheduling fetches (the bracketed numbers).
2. **At 64 bytes per cycle the external interface is the limit for most of these workloads, and reuse-aware residency buys cycles in proportion to the
   fetches it avoids.** GROUPED workloads gain at every capacity, already at 512 KiB (RTL: 28 %, 32 % and 38 % fewer cycles on the three grouped
   workloads of classes ii and iii). LAYERED workloads gain nothing until the L1 holds the whole set of distinct weights, and then gain at once: class
   ii at 1 MiB (RTL: 22 % fewer cycles on one of its two layered workloads), class iii only at 2 MiB (RTL: 17 % and 20 %). Below that size
   least-recently-used eviction never has the block it needs: every block is evicted before its next use (the re-fetch counts of section 6). Where the
   external interface is not the limit there is no gain in cycles at any capacity although the fetches drop (RTL: `rvh_i_grouped_g16_m8` and
   `rvh_ii_layered_g48_m4`, both with two tiles per visit: equal cycles under both policies at all three capacities).
3. **A larger L1 has a measured benefit under exactly these conditions: the external interface limits the run, the workload uses data again, and the
   distinct data used again exceeds the smaller L1 and fits the larger one.** Under static scheduling there is none in any run of this stage: the
   three capacities give the same cycles for every workload and interface of xc23 (section 5, the `static` rows are 1.0000 throughout).
4. **Fitting the result region to the minimum is harmful on an interface that is unavailable for long, and this was found by the RTL, not predicted in
   advance.** On the interface that is available half of every 4,096 cycles the committed reuse-aware policies are 33 % to 44 % SLOWER than static
   scheduling on the class means, at every capacity, although they fetch less (RTL: +46 % on both workloads run), and so is `fit`, which has no reuse
   at all. What these policies share against `static` is a result region of two read-outs instead of a quarter of the L1. During the 2,048 cycles without the interface nothing can be drained; with two
   read-outs of room the third result has no destination, its read-out waits, the tile whose result region it would free waits, and the matrix stops
   until the interface returns. The list added after these results (section 5a, MODEL only) keeps the quarter: `lru_quarter` is within 0.1 % of `static` on
   that interface and keeps the gains of point 2 wherever the operand region left is still large enough (it loses the class iii layered gain at
   2 MiB on one workload, where a quarter for results leaves less than the weight set). So the result region is the buffer that bridges gaps of the
   interface, the operand region is the cache, and **how the L1 is divided between them is a scheduling parameter that should follow the longest gap
   of the interface, not a fixed fraction and not the minimum.** A rule that sizes it from the gap was not run; it is a proposal for stage f.
5. **The eviction rule that knows the future is a bound on FETCHES, not on cycles.** `belady` fetches least in every run and is sometimes slower than
   static scheduling (for example 61,289 against 59,113 cycles on `rv_iii_layered_g72_m4` at the model-only 256 KiB, 64 bytes per cycle): it evicts the
   block that was used most recently, so the refill that replaces it waits for the transfer that is still reading that block and cannot run ahead.
   It is reported as a traffic reference and not as a performance bound; it is not an implementable scheduler in either sense.
6. **First-in-first-out and least-recently-used eviction** differ by at most 2 % on these workloads (section 4); neither is selected.
7. **Refill-ahead depth on top of reuse** (`lru_demand`, `lru_double`, `lru_ahead4`; `static_double`) repeats the result of stage b: depth 1 and 2 cost
   cycles wherever the external interface is slow, gated or has a request latency (`static_double`: +8 % to +17 % at 64 bytes per cycle, +52 % to +63 %
   on the gated interface); depth 4 equals unlimited on the steady interfaces and is up to 8 % slower on the gated one.
