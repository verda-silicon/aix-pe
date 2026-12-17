**Reading the analytical results.**
- *Compute throughput.* One job of m x k x n occupies the array for k + n - 1 cycles: with k = 2 n the mapping efficiency is about 0.67 at every size
  (0.50 at 128 x 128, where KMAX = 128 caps k at n). This is a limit of the tile shape, not of memory.
- *L1 and external bandwidth.* On the organisation each scale has (words as wide as the array, four words per cycle on every link) the stream class needs
  two thirds of the DMA-IN and of the external supply and one third of the DMA-OUT supply at every size from 8 to 64: bandwidth scales with the array
  because the word does. The result-heavy class is the one that loads DMA-OUT. No class is bandwidth-bound at steady service; single-port banks and gating
  remove that margin (records: one gated run is external-bandwidth-bound).
- *Storage.* An L1 of 1024 words per bank holds 1024 / s stream tiles of operands at size s: 128 at 8 x 8, 16 at 64 x 64, 8 at 128 x 128. The same L1
  depth is therefore relatively far larger at reduced scale, one more reason reduced-scale results do not transfer; the capacity-bound
  reduced-scale instances were made by reducing the L1 to 6, 12.5 and 25 percent of that (64, 128, 256 words per bank).
- *Operand reuse* enters through the traffic counts (a resident operand is neither transferred nor loaded again): the weight class needs no B traffic.
- *Bandwidth-delay product and latency hiding.* To ride out an external request latency L at compute-bound consumption the PE must have L x (external
  bytes per cycle) under way: at 64 x 64, 32 KiB for L = 128 and 128 KiB for L = 512, i.e. at least 2 and 4 operations in flight with as many credits, and 53
  to 118 KiB resident ahead of use. These are necessary conditions; the cycle model needs about twice the in-flight count to recover the latency-0 time (section 5).
- *Context and outstanding-request requirements.* Two operand contexts are what load - compute overlap needs; the L1's outstanding-request limit is
  not a binding requirement at these rates (one outstanding request sustains the stream).
- *Accumulator storage and traffic.* Engine-resident accumulation adds no storage and no traffic and saves n - 1 cycles per non-final block; an
  accumulator-precision spill stores 8 bytes per element (32 KiB for a 64 x 64 tile) and moves twice that per block boundary inside the PE; conversion
  per block multiplies the exported result bytes by the number of blocks unless the partials are combined inside the PE.
- *Applicability.* The class forms are for trends: FULL mode, one partition, one tile shape. 128 x 128 is exploratory and assumes words and links
  that no configuration has.
