**Outcome in one paragraph.** Both registered interfaces were built behind parameters (`L1OWNPR`, `L1OWNRC`; default 0: the combinational reference of stage d,
unchanged in behaviour), verified against the unchanged reference checker and in both benches, and measured. **Registered control operations do what they were
tried for**: the path from a write request into a SEAL's answer no longer exists, a control answer comes from registers, and the cost is 59 flip-flops and four
cycles per workload run. **The registered permission check does not**: with it the table's check leaves the acceptance path, but what remains in that path, the port
guard's own range arithmetic, is nearly as deep, so the port's acceptance depth changes little, for about 240 more flip-flops and a cycle on every new request. By
the rule written down before the measurements (docs/70 section 2) **the provisional integration configuration for stage e is `L1OWNRC = 1`, `L1OWNPR = 0`**. It
is not the product default and nothing is frozen. No material interface change towards the L0, no new dependency cycle and no unresolved safety problem was met,
so the refinement did not stop.

Evidence classes as in docs/67: INDUCTIVE for the table alone in every mode; BOUNDED for the compositions; RTL-SIMULATED; SYNTHESIZED as a structural proxy only
(section 2 explains why two proxies are shown and how far either can be trusted); NO CI RESULT.
