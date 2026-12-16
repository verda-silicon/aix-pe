**Structural cause of the error at 256 cycles: SERIALIZATION in the frozen model.** `model/cycle/sched.py` starts the external request latency of an
operation only when that operation is the oldest not yet issued of its direction (`_agent`: the `ready` stamp is set at the head of the list), so the
latencies of consecutive operations of a direction follow one another: at most one operation per `latency` cycles and direction, whatever the outstanding
limit. The RTL agent has its in-flight operations' requests outstanding together: their latencies overlap. The four candidate causes, separately:

| candidate cause | finding |
|---|---|
| credit limits | **no**: the RTL waits 0 cycles for a credit in every run at 256 cycles, at 4, 8 and 16 credits |
| in-flight limit and queueing in the RTL | **the RTL's own loss at 256 cycles is this**: with 2 in flight per direction the runs take 15 % to 70 % longer than at latency 0; with 4 in flight +1.3 % and +2.0 %; 8 in flight and deeper queues change nothing further (within 10 cycles) |
| serialization | **the model's error is this**: the model is 55 % to 75 % too slow at 2 in flight and 98 % to 160 % too slow at 4 and 8, where the RTL has recovered and the model has not moved (its outstanding limit never binds behind the serialized latency) |
| insufficient latency hiding (issue relative to need) | **second order**: with the serialization removed and nothing else changed, the diagnostic variant is within 1.2 % on all 12 runs at 256 cycles |

- **The frozen model is unchanged and its validated domain is unchanged:** external request latency up to 64 cycles. At 256 cycles it is OUT of its domain
  and no model-only statement is made there.
- **The diagnostic variant is not adopted and nothing was fitted to these runs.** It was written from reading the model's code and the harness's service
  model, then run once on the 4 stage-e runs and the 8 runs of XF8. It meets the 10 % criterion on all 12 and leaves the 12 in-domain runs where they were.
  Adopting it (as a new, separately validated model version, with the frozen one kept) is a decision for the owner; its domain would still have to be
  established on runs that played no part in writing it, which these 12 did not, but 12 runs on 4 workloads are a small base.
