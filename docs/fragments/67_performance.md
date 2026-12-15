**Separation of the overheads** (docs/65 section 8), from the tables above:

| component | what was measured | result |
|---|---|---|
| validated configuration | `cfgv` against `off`, same plan | 0 cycles in all 6 workloads. The configuration is sent while the ports are still held after the reset |
| authorization latency (Option B) | `own` against `own_byp`; the counter "read-out waits for authorization with the engine idle" | 1 cycle per run at most between the two engine variants; the counter is 0 in every run: with the L1 accepting write requests at once, the request one descriptor ahead costs nothing in a busy pipeline and one cycle when a descriptor finds the engine idle |
| region control | the counters of 8.3 | 3 to 4 control operations per arena generation (ACQUIRE, SEAL or the seal by completion, RELEASE, and one ACQUIRE that is refused because the entry is still retiring). The control channel was never busy |
| retirement delay | "RETIRING cycles per generation" | 1 cycle: the cycle between an accepted RELEASE and the entry being FREE with nothing outstanding. The harness's manager asks for the entry again at once and is refused once (INUSE): one wasted operation and one cycle per reuse |
| waits caused by ownership | the four wait counters | a refill waits about 2 cycles for its arena's ACQUIRE; a drain waits 1 to 2 cycles for the seal; transfers and read-outs almost never wait. These are waits of the system side, mostly hidden behind the external interface |
| total, ownership on against off | 8.1 | **+0.02 % to +0.03 %** (4 to 8 cycles of 9,500 to 51,000) at 8 and 16 entries; **+0.41 % mean, +1.19 % worst** at 2 and 4 entries on the steady interface (one workload, `kx64_result_heavy`: with ONE result arena the read-out of the next generation waits for the release and re-acquisition of the only result entry: 165 cycles of 13,900); +0.30 % mean on the two short held-out workloads (4 cycles of 945 and 2,376) |
| arena planning against static block-level scheduling | 8.2, mechanisms off | **+0.33 %** on the steady interface; **+8.60 % mean, +24.2 % worst** on the gated interface. This is the cost of whole-arena lifetimes (a drain waits for the last read-out of its arena; a result arena is reused only when all of it is drained), not of the hardware: it is there with the mechanisms off, and docs/64 predicted it from the model (about +7.5 % at 8 entries on the gated interface) |
| source-buffer holding time | scenario `denied_is_isolated`, formal O1, D4 | unchanged for an authorized descriptor: the source is released at the last read grant, as in PE-1.3; a denied descriptor never holds a source |
| bank and link contention | the L1 statistics of the runs | not changed by the mechanism: the same requests in the same order; the differences in total cycles are the 4 to 8 cycles above |

**Against the engineering target of 2 % mean degradation.** The MECHANISM meets it with a wide margin in every group (worst group mean +0.41 %). The mechanism TOGETHER
WITH the arena plans it requires meets it on the steady interface (+0.36 % against static scheduling) and does not on the gated interface (+8.62 %), where the loss is
the arena plan's. Nothing was done to the reference schedule to hide this: static block-level scheduling is the reference in 8.2, unchanged from stage c, and it is
exactly the schedule that hardware ownership at arena granularity cannot protect (it needs one region per block). The trade-off is therefore open and is the owner's:
protection at arena granularity with this scheduling cost on a gated interface; or a finer mechanism (the sealed-up-to mark of docs/64, which was not built here); or
arena plans tuned for the gated interface (more read-outs per result arena was tried in docs/64 and did not recover it).

**Limits of these numbers.** One capacity (512 KiB), six workloads in the main part, two external interfaces, one seed; 64 x 64 only; the system side is the
harness's agent, which issues a control operation the cycle it wants one and never competes for the control channel with a second manager. The model's agreement
with the RTL on arena plans (0.06 % mean, 0.68 % largest) is for the mechanisms off.
