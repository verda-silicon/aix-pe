**Reading Study B (hypotheses of docs/119).**
- **HB-1 confirmed:** 162.8 to 164.5 cycles per block (resident) and 191.3 to 193.1 (conversion per block) at every K: a long product is a steady
  stream. The Gate B extrapolation from K = 512 (192 per block: 49,067 cycles at K = 32768) was 16 % too high for the resident mechanism: directly
  modelled it is **42,300 cycles** (38,268 at K = 29568).
- **HB-2 REFUTED: the operand link is not the bottleneck.** The largest wait class of every resident run at the candidate link is `l0_load`: the
  transfer of a block's operands from the L0 into the engine's operand buffers. Widening the external link, the DMA links and the L1 lanes together to
  5, 6 and 8 words per cycle leaves cycles per block unchanged to four digits and shortens only the start-up (first injection 563, 512, 478, 435):
  42,300 to 42,140 cycles at K = 32768 (0.4 %). By the preregistered rule the current link HAS sufficient effective margin: it delivers a block's
  32 KiB in 128 cycles of a 163-cycle block (0.79 of its capacity), not the 1.00 that docs/113 derived from the array's interval alone. That derivation
  omitted the L0-to-engine load; it is corrected in docs/121. **No wider link is indicated by the model; the lever, if a shorter product is wanted, is
  the operand load path, which this study did not vary.**
- **HB-3 confirmed.** References delivered: +5 cycles at latency 0 and +133 at latency 128 (0.01 % and 0.3 % of a K = 32768 product; an upper bound,
  the delivery is modelled as not overlapped). Sidecar reduction in the PE: +132 and +260 (0.3 %, 0.6 %). **Operand pre-scan: +32,772 cycles (+77 %)
  at K = 32768 and +69 % at K = 4096**, with the operand traffic doubled: incompatible with streaming by the preregistered rule (more than 25 %).
- **HB-4 confirmed and sharpened.** 4 / 8 hides latency 128 (+0.3 %). The compatibility profile 2 / 4 already costs 22 % at latency 128 for a long
  product and 3.5x at 512; 4 / 8 costs 79 % at 512; 8 / 16 costs 1.2 % at 512.
- **HB-5 confirmed:** resident is 14.7 % faster than conversion per block at K = 32768 (13.4 % at 4096), less than the 33 % of the array's interval
  because the operand load, not the array, sets the pace in both.
- **HB-6 partly confirmed.** Read latency 4 in the L1 costs a long product 18 % (0.8 % on stream tiles at Gate B); single-port banks cost nothing at
  latency 0 and 0.2 % with read latency 4 at latency 128; an external link gated half of the time costs 57 %.
- **Occupancy:** the accumulator rows of the partition are held for the whole product: about 41,700 cycles at K = 32768 at the candidate settings
  (first injection at 563, completion at 42,300); utilisation 0.77.

**Limits.** MODEL-ONLY. The load path's timing is the cycle model's closed form for a tile's operand load, RTL-correlated for single jobs in the
reference mode; that it also holds block after block under a resident product is an assumption no RTL has tested. The L0's own arbitration is not
simulated. One product per run, 64 x 64 only, operands all new (no reuse), one tile shape.
