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

**Three TIMEOUTS: the table composed with the two-port L1 at its full bounds.** `own_l1_1r1w` and `own_l1_1rw_latency_2` (bound 18) and `own_l1_l1_reset` (bound 16)
each used their 3,600 s without an answer (the ledger shows 3,757 s for two of them: the driver's kill at 3,600 s took that long to take effect on a loaded machine; no answer came in the extra time and none would have been used). They are UNRESOLVED and were not run again (`own_l1_l1_reset` timed out in its first, development run and enters the
record from the ledger). While the first of them was still running, three checks of the same harness and properties with a bound of 12 cycles were added to the
check list, labelled, and committed before any of them ran (`3251cfa`); they are BOUNDED with every cover reached inside 14 cycles (a word committed into a WRITING
region, a reader reading a SEALED region, the writer reading its own WRITING region, a reader refused STATE, a write and a read into a RETIRING region, a retirement
completing). So what stands for B1 to B5 at the bank accesses is: **bounded to 12 cycles in the reduced two-port configuration; not established beyond**. The four seeded
bugs of this harness are refuted within that bound. Rows FD1 to FD3, FD7, FD12 and FD14 therefore rest, at the banks, on this shorter claim, on the simulations, and
on the inductive table; a longer bound or an inductive composition is stage-f work (obligation C-class, docs/56).

**Solver time in the ledger that belongs to no recorded result.** One recorded pass was started with a selector that matched checks of three groups by name prefix
and was stopped by hand after 5 minutes, before it wrote a result; its invocations (the table checks, which finished, and three path checks, which were interrupted
and so have no entry) are in the ledger as recorded-run time. The driver now selects a group exactly (`--group`). An interrupted invocation is not a timeout and
nothing was learnt from it.
