1. **The agent is a stand-in.** Its software and its external service are simulation models. No production NoC, HBM controller or external memory controller
   exists or is claimed; the latencies, link widths, gaps and credit limits are parameters with no source in a real component.
2. **No global deadlock-freedom claim.** docs/73 lists the cycles of the dependency graph, with the rule that breaks each or the statement that it is not broken
   (a reader that never takes its words; software that stops taking responses; a plan whose order is cyclic).
3. **Bounded and inductive evidence are kept apart.** Inductive: the agent's conservation properties (alone, inputs free), the control arbiter's bound and the
   table (alone). Bounded: every composition, the free-hint check. **Two new timeouts**: the agent's progress checks at bound 30 are NOT ESTABLISHED (a bound-16 check holds,
   with covers missing). The three two-port checks that timed out in stage d remain NOT ESTABLISHED and were not run.
4. **Denial and retry at workload level were not exercised through the agent** (0 DENIED in 115 workload runs); only in the unit bench.
5. **In-flight limits bound the agent before credits do** at the default sizes; credits were made to bind by an external request latency of 64 cycles.
6. **XE1 ran on single-port banks**, the only place where the bank arbiter decides between ports; the scheduling model has no validated row for those runs.
7. **The scheduling model is outside its validated domain** at an external request latency of 256 cycles, and is visibly off (within 10 %) under the gated
   interface and under binding fixed credits.
8. **The proofs of the refinement (docs/71) are on the files before the hint output was added.** On the files of stage e the table alone was proved again
   (group `own` of stage d and the control-arbiter checks, section 6) and the two-port composition was checked again with free levels; the registered-mode
   table checks, the guard, the engine, the DMA-IN controller and the DMA-OUT path groups of docs/71 were not repeated (their files, the front apart, did not
   change; the front gained one output). The mechanisms-off records, lint, the unit suite and the 115 workload runs are on the files of stage e.
9. **Structural figures are a mapper's levels, not timing** (docs/71 section 2).
10. **AC-38 and AC-81: NO CI RESULT** (billing). No Docker-container validation was performed.
