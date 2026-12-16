**Outcome in one paragraph.** Stage f did what docs/76 authorized, inside its budgets (formal: 3.8 of 24 solver-hours, no timeout; workload runs: 57 of
60). **The registered request boundary is built, verified and NOT proposed:** it takes the client's request off the port's long path (64 to 23 levels) but
moves the work behind its register, and the port's longest path group falls by 9 levels where 15 had been set as the condition. **AC-70's missing half is
measured:** under a saturating system port round robin keeps the PE within the proved bound (a channel waits at most 3 cycles) at +1.3 % run time, and static
priority for the system port starves the PE (3.2 times the run time); one threshold, written at the wrong level, is NOT MET as written and is kept so.
**Denial and retry work at workload level** through the agent, with contention and backpressure; issuing early buys nothing. **The progress lemmas found a
real defect of the stage-e agent**, starvation of a finished operation's response by its fixed response order, fixed behind a parameter with a proved bound
of 4 cycles, and an unchecked zero-length case that the L1's guard covers. **The model's error at long latency is serialization** of the request latency in
the frozen model; a diagnostic variant confirms it within 1.2 % and is not adopted. The urgency hint is removed from the RTL. **Still open:** the three
two-port timeouts of stage d (a decomposition attempt is NOT ESTABLISHED), the two progress timeouts of stage e, every composition bounded, no CI result, and
the stage-f rows of docs/53 that this authorization did not budget (docs/79 section 8).
