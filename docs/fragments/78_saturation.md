**Thresholds, as written before the runs:**

| threshold | result |
|---|---|
| T6a: the lanes of port 1 ask in at least 80 % of the cycles of the saturating runs | **met**: 100 % in every saturating run. (On `kx64_stream` the plan's own traffic already keeps port 1 asking in 97 % of the cycles; the scratch traffic adds 9 % to its grants. On `rv_iii` the plan asks in 37 % and the scratch traffic raises the port's grants 3.8-fold) |
| T6b: under round robin the largest wait of one LANE request is at most 3 cycles | **NOT MET as written**: 4 cycles for a write lane of the system port, in both workloads. The PE's lanes: 2 cycles. The threshold was written at the wrong level and is not changed: inside the selected channel the L1 serves the lanes in the channel's own order (`rtl/l1/l1_xbar.v`), so a lane can wait for a lane of its own port in addition to the arbiter |
| T6b at the CHANNEL level (XF6B, added and recorded before its runs): under round robin a channel waits at most 3 cycles at a bank (NC - 1 with 4 channels on single-port banks) | **met**: largest 3 (system port, `kx64_stream`), 2 otherwise. The proved bound of PE-1.4 is reached and not exceeded |
| T6c: every content check | **met**: 12 of 12 runs |

**What the runs show.**

- **Round robin protects both ports.** Under a saturating system port the PE's run grows by +1.3 % (`kx64_stream`) and +0.02 % (`rv_iii`); the PE's channel
  never waits more than 2 cycles. Part of the +1.3 % is not the L1 at all: the scratch traffic shares the agent's queues and the external link with the plan's
  refills.
- **Static levels with the system port first starve the PE in practice:** its channel waits up to 338 cycles at one bank, its bank-wait per L1 request (a request of many words) rises from
  34 to 341 cycles (`kx64_stream`) and from 0 to 102 (`rv_iii`), and the run takes 3.2 times and 1.5 times as long, while the scratch traffic moves 45 times
  (`kx64_stream`) and twice (`rv_iii`) as many words as under round robin. This is the starvation counterexample of R4 (PE-1.4) as a measurement: a channel that is not urgent has no bound.
- **Static levels with the PE first** cost the PE's L1 requests nothing; the run is +2.2 % against plan-only on `kx64_stream` (the plan's refills arrive later; the system
  port's lanes wait up to 233 cycles) and unchanged on `rv_iii`.

**AC-70, proposed: SATISFIED for what it asks** (fairness measured under a saturating external port and compared with the proved bounds), with the first
half ("under a hinted PE port") covered by stage e (XE1) and by the static-level runs here, since no urgency mechanism is adopted. T6b's failure as written
is a failure of the threshold's wording, kept on the record; whether that leaves AC-70 partial is the owner's call.
