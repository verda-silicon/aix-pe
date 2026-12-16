**Holdout result: V2 meets the pre-registered criterion in every class; V1 does not.** On the 32 holdout runs V2 is within 10 % on all 32 (mean 1.4 %, worst
8.5 %); V1 is above 10 % on 21 (mean 36 %, worst 244 %).

- **Per class.** Free credits (8): V2 within 1.4 % at every latency, including 512 cycles. Binding credits (2): V2 from -0.2 % to +8.5 %, its weakest class,
  as named in advance in docs/81: V2 holds a credit from an operation's start, the RTL only from the external grant, so V2 is pessimistic when credits bind.
  One shared link and single-port banks at latency 128: V2 within 1.8 %.
- **V1 on the same runs** fails wherever the latency exceeds what one operation's data time covers (128 and 512 cycles) and is within 10 % only at 32
  cycles and in a few binding-credit rows where its two errors cancel (serialized latency against per-direction credits).
- **Not holdout, shown for completeness:** the integrated DSE rows (the same workloads and levels as earlier development runs).
- **What is NOT claimed for V2:** validity under a gated external interface (V1's statement of stage d stands: within 10 %, visibly off), read latency as a
  factor (the plans' hardware is taken as given), R4 levels, saturation, more than two ports. Its domain, proposed: external request latency 0 to 512 cycles,
  2 or 4 in flight per direction, 2 to 8 credits SHARED, split or shared link at 256 bytes per cycle, 1R1W or single-port banks under round robin, on the four
  workload shapes tried.
- **V2 is not adopted and not frozen.** Nothing was fitted to the holdout or to anything else in this stage; V1 and its H2 results are untouched.
