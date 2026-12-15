**Open points for the owner** (none is resolved by this stage; each is a decision or a later stage):

| # | finding | where it shows | options |
|---|---|---|---|
| 1 | **The acceptance path is 16 to 22 NAND2 levels deeper with the table** (53 to 69 at 8 entries; request to registers 63 to 100) | section 7 | the registered permission check of docs/61 (stage f, XF4); or accept and measure in a real flow |
| 2 | **Clause CT-3 creates a path from a write request to a SEAL's answer** (about 90 levels) | section 7 | answer SEAL a cycle later; or change CT-3 so that a SEAL beside an accepted write is decided on registered state. A contract change: the owner's |
| 3 | **Arena plans lose 8.6 % (mean) to static scheduling on the gated interface**, with the mechanisms on or off | section 8.2; docs/64 | accept; a finer mechanism (sealed-up-to, not built); better arena plans. The 2 % target is met by the mechanism, not by mechanism plus arena plan on this interface |
| 4 | **An ACQUIRE does not check the writer index.** With a port count that is not a power of two the index can name no port; the region is then written by nobody and is released like any other. Harmless; the contract is silent | found by `own_table_r2_p1` and `own_table_r2_p3_gw1` in development; the assertion was narrowed, the RTL not changed | add a refusal (which code?) to AQ-1, or state that it is software's |
| 5 | **A manager's flush retires all its regions**, also when the flush is only to change the manager's window | scenario `invalid_configuration_and_boundaries` | by the contract (RS-3). If a manager must be able to change its window and keep its regions, the contract needs a clause |
| 6 | **Retirement costs a refused ACQUIRE per reuse** when the manager asks at once | section 8.3 | software: QUERY first, or ask a cycle later; or an ACQUIRE that may wait (rejected in docs/60: nothing waits in hardware) |
| 7 | **The bound on outstanding read requests in the front** (`RQF = RQ + 2`) is argued in the RTL comment and checked BOUNDED (B5), with a sticky flag that stayed clear in every simulation. It is an ASSUMPTION of the table's inductive proof (E-b), not proved inductively against the read channel | section 5 | an inductive proof with the read channel's counting invariant: stage f |
| 7a | **Three formal checks timed out** (the table with the two-port L1 at bounds 16 and 18): unresolved. The same properties hold to a bound of 12 (checks recorded before they ran) | section 5 | stage f: a decomposition (the read and write channels' counting invariants as lemmas) rather than a longer bound |
| 8 | **Two harness-level corrections** during the stage: the completion monitors (count from authorization under ownership) and a directed test that could not see its bug | section 4 | done; recorded because both were verification gaps, not RTL defects |
| 9 | **No RTL defect of the mechanism was found by the verification after the first full build.** That is a statement about what was run, not a proof of absence: every composition is bounded and reduced | sections 4, 5 | - |

**What stays outside this stage, as the contract says:** global deadlock freedom; confidentiality (VP-3: a committed word of a WRITING region is physically there); the
initialization of a sealed region (CC-1: SEALED means the accepted writes are committed, not that every word was written); stale tokens beyond TK-3; a reader that never
consumes and never flushes holds an entry for ever (DP-5).
