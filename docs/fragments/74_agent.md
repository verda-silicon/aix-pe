- **The agent costs 12 to 26 cycles per run against the harness's ideal agent** (+0.1 % to +0.2 %): the queue, the authorization before the external request and
  the response each take a cycle per operation, and operations overlap.
- **External request latency** of 16 and 64 cycles costs +0.1 % to +0.7 %: requests are outstanding in parallel (2 in flight per direction) and are issued as soon
  as the L1 has authorized them, ahead of need. At **256 cycles the run time grows by 15 % to 70 %**: two requests in flight per direction no longer cover the
  latency, and the PE waits for operands. That is the in-flight limit `SAFW` / `SAFR` binding, not the credits (the credit rows are flat: with 2 in flight per
  direction, 2 credits or more never bind at latency 0, and 1 credit costs 1 to 3 cycles).
- **One link for both directions** at 256 bytes per cycle costs nothing on three workloads and +1.3 % on the symmetric one; at 64 bytes per cycle the link is the
  bottleneck whether shared or split (+2 % to +290 %), and sharing it costs `kx64_stream` 47 % more than the split link, `rv_iii` 6 %, the others nothing.
- **Service gaps** (half of every 4,096 cycles): +7 % to +78 %, as in stage d (the same plans; no residency slack is planned in).
- **DENIED: 0 in every workload run.** The harness's software holds an operation until the control operation it depends on has been answered, so it never
  provokes a denial. Denial AND retry through the agent are exercised in the unit bench only (the table above: operations given again after DENIED or REFUSED,
  and how they end); denial at the system level is in the protocol scenarios of stage d, which use the ideal agent. A workload-level software that issues early
  and retries was not built.
- **Bounded progress under cooperation** is the last row group of the agent's formal table (section 6): a measured bound from reset for 30 cycles, not a liveness
  proof.
