**Unconditional safety and conditional progress are kept apart.** Safety (A1 to A5: conservation of credits and operations, authorization before external
effect, queue bounds) is inductive with EVERY input free and assumes nothing; it was proved again on the candidate agent (group `agent`). Progress is
conditional; each statement names its assumptions.

**Two findings of the progress lemmas, both in the agent of stage e:**

1. **A finished operation's response could be starved.** The response stage served a fixed order: control answer, refusals, finished refill, finished drain.
   A software that keeps giving control operations and operations the L1 refuses keeps the first three sources busy, and a finished refill's or drain's
   response waits without bound although the response queue has room (`prog_fixed_order_starves_a_finished_operation`: more than 10 cycles, a counterexample
   from reset, kept as an expected counterexample). The operation's in-flight place and, for a drain, the region's outstanding count are held meanwhile. No
   workload or unit run had shown it: 0 cycles of difference in the four confirmation runs.
   **Fix, behind a parameter:** `SARSRR = 1`, round robin over the five response sources. Then a source that is ready is passed over in at most 4 cycles with
   room (G5: inductive; 3 is refuted, so 4 is tight). `SARSRR = 0`, the order of stage e, stays the default so that every earlier record reproduces.
2. **A zero-length operation.** The agent does not check an operation's length. If the L1 accepted a request of zero words, the operation's data phase would
   never end. The L1's guard refuses it (docs/39 code 1), so this cannot happen behind the L1 of this repository; the lemma G1 is proved under that named
   assumption (L-zero). A different L1, or a formal environment with a free L1, shows the hang at once.

**The lemmas** (group `prog`; each inductive, k = 1, with A1 to A5 and the pointer invariants as part of the induction):

| lemma | statement | assumptions |
|---|---|---|
| G1 | a data phase always has words to move (the remaining count is not zero); outside an abort the stage pointers equal the oldest entry plus the stage counts; every operation in flight has a length | L-zero |
| G2 | a direction whose external request could go and would be taken is not passed over twice running | none |
| G3 | in a data phase at least one word moves per cycle, so a data phase lasts at most its length in cycles | L-zero; X-data and L-data (the external side and the L1 each offer and take a word in every cycle) |
| G5 | a ready response source is passed over in at most 4 cycles with room (`SARSRR = 1`) | none |
| G7 | the abort sweep forms one response per cycle with room while anything is in flight or held, and authorizes nothing | none |
| by construction (definitions, not proved separately) | G1a an operation at the head of a data queue with an in-flight place is offered to the L1 at once; G6 a control operation at the head is offered at once | the port is open; no abort |

**Composition (a paper argument over the proved lemmas, labelled as such; NOT a proof of liveness of the composed system).** For the oldest refill, under
L-zero and the service assumptions with bounds: the L1 answers its request within `a` cycles (L-req), a credit is free (see below), the external service
takes the request within `x` cycles (X-req) and, with G2, at the latest in the second cycle it could; its `n` words move in `n` cycles (G3 under X-data,
L-data); the L1 acknowledges within `k` cycles (L-ack); its response is formed within 4 cycles of room (G5), and room comes within `s` cycles (S-take). Sum:
`a + x + 1 + n + k + 4 + s`. The same without `k` for a drain. **What the composition does NOT give:** (i) a bound for the wait for a credit under SHARED
credits: the other direction may hold every credit as long as its own operations take; with the RESERVE or FIXED the wait is bounded by one operation of the
own direction; (ii) anything about the L1's side beyond its interface assumptions; (iii) a machine-checked bound for the composition: the direct bounded
checks at 30 cycles timed out in stage e and were not run again.

**The bound-16 check and its covers** (docs/76 section 6). `agent_progress_within_8_bound_16` holds its assertion on the candidate agent and reaches 16 of 21
covers. The five unreached, named:

| cover | why it is not reached under the cooperation assumptions |
|---|---|
| a control operation answered ABORTED | needs an L1 reset while a control answer is awaited; the cooperative L1 does not reset. Reached within 30 cycles in the unconditional checks (`agent_*`, 13 of 13 covers) |
| a response waiting for a place in the response queue | the cooperative software takes every response at once. Reached in the unconditional checks |
| an L1 reset with operations in flight | as the first. Reached in the unconditional checks |
| a stall of 7 cycles; a stall of 8 cycles (the bound) | **not reachable within 16 cycles.** The covers `stall == k` (`prog_stall_reach_bound_14_*`): stalls of 1, 2, 3, 4, 5 and 6 cycles are reached (first in cycles 3 to 8); 7 and 8 are not, in either response stage |

So: within 16 cycles of reset no stall exceeds 6 cycles, and 6 is reached. **The bound of 8 is NOT tight on this evidence, and nothing is claimed beyond 16
cycles.** Whether 6 holds for ever is not established.
