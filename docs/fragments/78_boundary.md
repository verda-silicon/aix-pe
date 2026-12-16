**Result against the reading written down before the measurement (docs/77 section 1): the boundary is NOT proposed.** It is correct and cheap in cycles, and it
does shorten the path from a client's request, but the longest path group of the port falls by 9 levels in the depth-oriented proxy, not by the 15 that were
set as the condition.

- **What the boundary does.** The path from a client's request into registers falls from 64 levels to 23 (proxy (b)), and into the answer from 57 to 16: a
  request now only has to reach the slot and the equality. **The work did not disappear, it moved behind the slot:** the guard's range arithmetic, the table's
  check, the acceptance and the accounting are evaluated from the slot in ONE cycle (clause RB-3: decision and commit in the same cycle, which is what makes a
  stale permission impossible by construction), so `registers -> registers` rises from 42 to 55 levels and `registers -> answer` from 35 to 48. The longest
  path group of the block: 64 (baseline) to 55.
- **Against both references, separately.** Combinational reference: longest group 74, request -> registers 74. Baseline (registered control): 64 and 64.
  Registered control + boundary: 55 and 23. Boundary with combinational control: longest 70, because the path into a SEAL's answer is back (registers ->
  control answer 64): the boundary does not replace registered control.
- **Flip-flops and logic (area proxies):** +224 flip-flops for two ports (four slots: a 32-bit address, a 16-bit length, a 7-bit token and a valid bit), 1,235 to 1,459; logic +9 % (b) and +13 % (a). The
  proxies disagree on the size of everything and agree on the direction; neither is an area.
- **Latency:** one cycle per request before it is answered (scenario `request_and_control_rates`, both benches).
- **Sustained throughput:** at most one answer every SECOND cycle per port and direction, for identical requests as well (the registered check of PE-1.5d.1
  kept one per cycle for identical requests). No workload came near it: one L1 request per descriptor.
- **Backpressure:** while the guard is not ready the request waits with the client, the slot keeps following it, and nothing is queued (RB-7). A write held by a
  SEAL's linearization is decided in the next cycle (RB-6), one cycle sooner than with the registered check of PE-1.5d.1.
- **Total cycles:** +3 to +4 cycles per run against the baseline (+0.018 % steady; +0.24 % on the two short held-out workloads); below the 1 % set as the
  condition.
- **Why not deeper.** The exploratory synthesis of the boundary with a registered table verdict behind it (two cycles per request; not implemented, not
  verified) shows no further gain (58 levels): what is left in the cycle is the guard's own arithmetic and the acceptance accounting of `rtl/l1/l1_guard.v` and
  the channels, which are the tag's (43 levels with every mechanism off). Shortening it means a pipelined guard INSIDE the L1 with a stored decision and its
  invalidation: a change of the L1 port's files and of the port contract, not of the front. That was not authorized and not attempted.
- **A logic-level reduction is not timing closure.** No frequency follows from any figure here. The one robust statement is structural: with the boundary the
  port's acceptance no longer depends combinationally on the client's request except through a 55-bit equality.

**Verification of the five properties named in docs/76 section 4:**

| property | evidence | class |
|---|---|---|
| no stale permission | none is stored (RB-3). FB1: the guard, the table and the client's handshake see a request only in a cycle in which the slot is valid and equal to the presented request, on the same fields | INDUCTIVE on the front (4 configurations), the guard's answers and the clients free |
| no unauthorized write | FB3: the bank-access properties B1 to B3 of stage d with the boundary and registered control, the guard given the slot | BOUNDED, 12 cycles, reduced configuration, three configurations and one with combinational control |
| no duplicate commit, no lost request | FB1: the client's handshake, the guard's handshake and the table's acceptance are one event; FB2: no handshake in two consecutive cycles | INDUCTIVE |
| no ordering violation | one slot per port and direction; 60 protocol runs identical in both benches; 14 workload runs with every content check | structural; RTL-SIMULATED |
| SEAL ordering, backpressure, denial, retry, reset | the 15 scenarios of stages d and d.1 at four points with the boundary | RTL-SIMULATED |

**A deviation from the plan, reported:** docs/77 said every seeded bug of the boundary would be refuted formally AND detected in simulation. Two of the four
simulated ones are not detected in simulation. `commit_without_the_equality` needs a client that changes its request while it is offered; the clients of both
benches hold theirs. `write_token_not_registered` (in the simulated form) is harmless while the equality holds, as predicted. All five formal seeded bugs,
these two classes included, are refuted from reset.
