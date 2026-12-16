**Conservation** (AC-69): proved by induction on the agent with every input free (section 6, `agent_*`: the credits held equal the external requests granted
whose words have not all moved, per direction; never more than `CR`; none during an abort), in the three modes, and the three seeded bugs against it are refuted
(a credit not returned at an abort; taken at the wrong event; the limit ignored). The unit bench checks the same in every cycle against its own count (rule P4),
across authorization, DENIED and REFUSED, completion, ABORTED, an L1 reset, a FLUSH and backpressure of every interface.

**What the runs show.**

- **A fixed split wastes credits when the traffic is one-sided or bursty.** With 2 credits, FIXED (1 + 1) costs +33 % on the symmetric workload, +2.9 % on the
  IN-heavy and +30 % on the OUT-heavy one against SHARED, which loses nothing: at any time one direction wants both credits. With 3 credits and 4 in flight,
  FIXED (1 refill + 2 drains) costs +33 %, +3.0 % and +0.7 %.
- **The reserve is free where it was measured, and at 2 credits it is not a mode of its own.** With 2 credits SHARED WITH A RESERVE is the same split as FIXED
  and has the same cost. With 3 credits it equals SHARED on two traffic shapes and is 60 cycles (0.14 %) slower on the IN-heavy one, while guaranteeing
  that neither direction can be kept from a credit by the other.
- **4 credits with 2 in flight per direction never bind** (waiting for a credit: 0 cycles in every mode): the in-flight limit is the tighter resource. XE3 as
  listed could therefore not separate the modes at 4 credits; that is why XE3B was added, recorded before its runs.
- **Starvation:** none seen. With SHARED credits the largest refill latency is 711 cycles against a mean of 649 (2 credits, symmetric): both directions keep
  moving. SHARED has no bound on how long one direction can hold every credit, other than the other parties' progress (docs/73 section 2.3); the RESERVE gives
  that bound structurally. No proof of a waiting bound for a credit was attempted (it needs the external service's bound, which is an assumption).
- **Levels of fairness.** Per request, the L1's bank-wait cycles per accepted request stay below one cycle for both ports in every mode: the credit mode moves
  WHEN the system port asks, not how the L1 serves it. Per operation, the mode decides: FIXED trebles the refill latency on the symmetric workload. A request
  the L1 refused would be counted as DENIED, apart from waiting; there were none.

**No credit mode is adopted.** SHARED WITH A RESERVE at 3 or more credits is the candidate the evidence favours (the cost of SHARED, the guarantee of FIXED);
the choice depends on the real external service's limits, which do not exist yet.
