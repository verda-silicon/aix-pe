- **Validated here for the first time on RTL** (docs/58 section 5 had them as unvalidated parameters): external request latency up to 64 cycles, one link for
  both directions, a narrower link, credit limits that do not bind, and the SHARED mode. Errors of a few tenths of a percent.
- **Outside the validated domain, by the 10 % criterion:** external request latency 256 cycles (the model is 55 % to 75 % too slow). The model issues a refill's
  external request when its plan dependencies hold; the RTL agent's software gives operations to the agent's queue ahead of that, so that long latencies overlap
  with the wait. The model was NOT refitted to this; no model-only statement is made for latencies above 64 cycles.
- **Within the criterion but visibly off:** the gated interface (up to -8.6 %, as in stage d on these plans), and credit limits that bind for one direction
  (FIXED and the RESERVE at 2 credits: +5 % to +7 %): the extension gives each direction a constant limit, which is exact for FIXED, an optimistic bound for
  SHARED, and at 2 credits with the reserve the same constant as FIXED. The RTL's refills overlap their authorization with the wait for a credit, which the
  model does not have.
- **Not modelled:** the latency of control operations (two cycles each; part of the base error), the registered permission check (not in the provisional
  configuration), arbitration policies and hints (XE1 runs on single-port banks, where the model's bank-conflict term was not validated: no model row is given
  for XE1).
- The frozen H2 results are untouched: `model/cycle/sched.py` is unchanged and the extension is a separate module with one constant, fitted on one run.
