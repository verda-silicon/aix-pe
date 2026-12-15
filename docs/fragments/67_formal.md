**How to read this section.** A row is one check in one REDUCED configuration, which its text names. INDUCTIVE means bounded model checking from reset and a k-induction
step both pass, with every input of the module free and only the environment assumptions its text names. BOUNDED means the claim holds for the first cycles from
reset of that configuration and no further. COVERED and the "covers reached" column say that the situations a property is about do occur inside the bound: a property
whose situation is never reached proves nothing, so an unreached cover makes the row "not as planned". A TIMEOUT is an unresolved obligation: such a check is not run
again, and it is listed with what it leaves open.

**The proof structure, and what is NOT claimed.**

| layer | checks | class | assumes |
|---|---|---|---|
| the region table alone | `own_table_*` | INDUCTIVE | E-a a request is accepted only if the table permits it and its port is open (the front's wiring); E-b at most RQ / WQ requests outstanding per port; E-c a flush is done only on a port that is not open |
| configuration validity alone, and with the port guard | `cfg_*` | INDUCTIVE (the miter with traffic: BOUNDED) | nothing |
| the PE's controllers, each alone | `guard_b_*`, `engine_b_*`, `dma_in_own_*` | INDUCTIVE | the engine completes only what it was given (PE-1.3, CP5); a lane is granted only when it asks |
| the compositions | `path_cfg_*`, `own_path_*`, `own_l1_*` | BOUNDED | nothing about the configuration, the tokens or the control operations |

**No inductive composition is inferred from these.** The assumptions E-a to E-c of the table are discharged only as far as the bounded compositions show them (E-a and
E-c are wiring and the guard's invariant G4 of the closure; E-b is checked as B5 and by a sticky flag in every simulation). The DMA-OUT engine's order guarantees
remain bounded, as at stage a (obligation C1 of docs/56, stage f).

**The two expected counterexamples (docs/65 section 4)** are obligations that were asked to be preserved, not defects:

1. `own_token_wraparound`: with the token-lifetime duty TK-2 removed, a token is accepted again after 2^GW frees of its entry.
2. `own_token_across_l1_reset`: with the reset-invalidation part of TK-2 removed, a token kept across an L1 reset is accepted again when its entry is acquired
   (generations restart at zero, clause RS-4).

Outstanding traffic and reset overlap are not assumed away in any check: requests, ends, flushes, control operations and (where the row says so) resets are free in
every cycle, and T7 is exactly the statement that holds without any assumption on tokens: while a request of an old generation is outstanding, its entry is not FREE
and keeps its range.

**Solver time in the ledger that belongs to no recorded result.** One recorded pass was started with a selector that matched checks of three groups by name prefix
and was stopped by hand after 5 minutes, before it wrote a result; its invocations (the table checks, which finished, and three path checks, which were interrupted
and so have no entry) are in the ledger as recorded-run time. The driver now selects a group exactly (`--group`). An interrupted invocation is not a timeout and
nothing was learnt from it.
