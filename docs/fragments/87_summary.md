**Outcome in one paragraph.** Stage f.3 was formal only: no design logic changed, no workload run was needed, both budgets were kept (section 1).
**OB-3:** the read side of bank-level ownership now rests on inductive lemmas in every step: a joint invariant of the read channel, the front's read-end
tracker and the table's watched read, proved for one real port at read latency 1, 2 and 4 and beside an abstract second port in both roles; the table's
environment assumptions, among them the long-open E-b, are asserted there instead of assumed. Three steps of the composition are written; **the monolithic
induction with two real ports timed out** and four further two-port checks were not started. **OB-8:** the agent's progress bound holds with nonzero
service delays, the L1's channels have service bounds under bounded lane grants, and the lane grants are bounded under round robin with nothing assumed:
three machine-checked layers. Their composition is written, so **OB-8 stays NOT ESTABLISHED end to end**. **AC-70:** a lane-level bound is proved (reads
NC - 1, writes NLW x NC - 1 cycles) and a write lane is shown to wait longer than NC - 1, so the original threshold is false for writes; AC-70 stays
PARTIALLY SATISFIED and the amendment is a proposal. **Three findings about stage f.2's own evidence:** its flush assumption excluded a legal behaviour at
read latency 3 and 4; five of its records (the guard's invariants) were vacuous; docs/84's fairness paragraph had a wrong citation and an unchecked read
bound. All three are corrected here and the affected stage-f.2 records are preserved and named. **Unfavourable or open:** the two-port timeout; OB-8;
four further two-port checks not run and one cover run stopped unfinished (section 2); no CI result; no Docker validation; AC-73 and AC-76 not reopened. Nothing is
frozen; no PASS is declared.
