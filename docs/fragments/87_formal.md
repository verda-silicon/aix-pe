### OB-3, read-side ownership: what was established and how

**Linearization point** (docs/86 section 1): the acceptance handshake of the read request at the front, on the table's state of that cycle; the end is
produced by the front's read-end tracker when it has counted the request's last word taken, or by the port's flush.

**The two lemmas of stage f.2 that were not inductive** (docs/86 section 2, confirmed by the runs): S2c failed on UNREACHABLE states (nothing said which
store place carries a last-word flag; invariant JC now does); JR's statement ("at most two above") is wrong BY READING for three or more
words per cycle; the run that would have shown it by a cover (`rdown_cover_lag`) was stopped unfinished to keep the budget line (docs/86 addition 8), so
this stays a reading, not a solver result. What the table's assumption needed of JR, that the tracker's count never exceeds its capacity, is PROVED in the
stronger form "count <= RQ" (JD), and the tracker is shown RQ requests behind the channel by a reached cover where two words per cycle allow it. No reachable failure of the design was found by any run of the stage.

**The chain** (docs/82 OB-3 lists every lemma with the hash of every file it read): a bank read only for a lane that asks (S3) -> the lane asks inside the
request on the lanes (S2) -> while the watched request is on the lanes the table still holds it, and the lane asks inside its range (B2r, with the joint
invariant TA to JE) -> the table keeps the entry's generation and range while the request is outstanding, across SEAL, RELEASE, a closing manager and
retirement (T4, T7, in the same induction). In the joint harness the table's four environment assumptions are ASSERTED and the read channel's flush statement
is ASSERTED; clients, tokens, control operations, flushes, word taking, grants and response data are free.

**Three steps are written, not solver results:** the chain itself; the generalization from the table's symbolic watched request to every request; and, for
more than one port, the induction over time that joins the per-port results. For the last one the stage tried the direct way first: **the induction of the
harness with two real ports (`rdown_2_ports`) TIMED OUT at 3,600 s.** It is kept as a timeout and not run again; the four other monolithic two-port checks
of the plan were not started (docs/86 addition 7: same model or larger). In their place: one REAL port beside an ABSTRACT port at a two-port table, in both
roles and at latency 4, with the L1's reset and with combinational control (`rdown_abs_*`). The abstract port is free within three statements, each asserted
of the real port in the same harness.

**Coverage against docs/85 item 2:** authorization and ownership transitions, pending reads across state changes, SEAL and RELEASE: the table's transitions
are free in every `rdown` check and T7 is part of the induction. Address, permission and transaction identity: W2 to W4 and JB (identity is ORDER: the
table's list, the tracker's list and the channel's queue are one sequence). Backpressure: grants, word taking and response data free. Reset: the L1 reset
variants; flush free everywhere. Read latency 1, 2, 4: one real port alone at 1, 2, 4; beside an abstract port at 1 and 4. **Data alignment is NOT in this
harness** (the memory is abstracted): A4 of the interconnect is inductive at latency 1 to 4; the whole-L1 round trip of stage a exists at latency 2 only
(obligation C5, open, restated).

**First recorded runs that were not as planned, all kept** (docs/86 additions 4, 5): the first record of group `rdown` (latency 2 and 4 NOT ESTABLISHED:
the harness lacked the link between the guard's flush state and the channel's monitor; corrected in the harness only); one seeded bug that is benign with
one lane (two records NOT DETECTED, correctly; detected in the two-lane harness of S2).

### The flush assumption of `rtl/l1/l1_rd.v`: audit result

As written in stage f.2 it EXCLUDED the legal opening of a port in the third or fourth cycle after a reset at read latency 3 and 4 (docs/86 section 4).
Corrected to "at least the read latency, OR high since the reset"; proved of the guard with the same monitor (`guard_flush_length_*`, latency 1 to 4; the
cover of the early opening is reached at latency 3 and 4); asserted, not assumed, in the joint harnesses. The stage-f.2 records that ran under the
over-constraining form (`align_writes_2_ports_latency_4`, `rlat4_own_l1_candidate_*_bound_12`, `org_own_l1_candidate_1r1w_latency_4_bound_12`,
`s2_read_lane_ownership_latency_4`) are preserved; the candidate's ones were run again on the corrected block (group `rlat4` above), the `L1ORG = 1` one
was not (not the candidate).

### OB-8, composed progress: three machine-checked layers and a written composition

| layer | statement (each INDUCTIVE, a potential that falls in every cycle) | assumes |
|---|---|---|
| lane grant | under round robin a WRITE lane request waits at most NLW x NC - 1 cycles, a READ lane request at most NC - 1 (`lane_wait_*`) | nothing: the real interconnect and the real channel, everything else free |
| L1 channel service | V1: an offered, expected write word is taken within G + 1 cycles. V2: a write request that has all its words is acknowledged within (G + 2) WF + G + 1. V3: the next word of an outstanding read is in the store within G + latency + 2 (`l1svc_*`) | L-grant(G); no zero-word request (the guard's G1); the memory's response |
| agent | the oldest refill in flight is answered within (D + 2)(NM + 8) + D + 1 cycles, the oldest drain within (D + 2)(NM + 7) + D + 1 (`progress_delay_*`) | every interface serves within D cycles of being asked: X-req, S-take, L-ack, W-move, R-move; port open, no FLUSH operation, lengths 1 to NM |

**The composition, written:** G from the first layer instantiates the second; the second gives L-ack (D = (G + 2) WF + G + 1), the L1's half of W-move
(G + 1) and of R-move (G + latency + 2) of the third. The dependency order is agent <- channel <- arbiter; no layer assumes the conclusion of a layer above
it, and the lane layer assumes nothing, so there is no circle. **What keeps OB-8 NOT ESTABLISHED:** (a) the layers are joined by reading that their wait
counters are the same quantity, not by one model; (b) the join needs that the agent offers a refill's word only while the L1's write channel expects it (the
two word accounts agree), which is not proved; (c) the external stream and software are bounded by assumption and must hold their offer until served for
the two halves of a move to meet. For scale only (the formulas EVALUATED at the candidate's sizes, 4 lanes, 2 ports, 1R1W banks, a 16-word receive FIFO,
latency 1; the lemmas were checked at G = 1, 3, 7 and D = 1, 2, 4, not at these values): G = 7 for writes and 1 for reads; a write word taken within 8
cycles; an acknowledgment within 152; a read word within 4; with D = 152 and NM = 64 the agent's bound is 11,241 cycles. Conservative by construction;
no tightness is claimed, and the contract asks for none (docs/39 section 9 gives no request latency bound).

**The four notions kept apart:** unconditional SAFETY (OB-1 to OB-6, OB-9, OB-10: no service assumption anywhere); conditional LIVENESS and FINITE BOUNDED
PROGRESS under bounded service (the table above, layer by layer); TIGHTNESS (not claimed). **Explicit exclusions, from the contract:** a FLUSH operation or
an L1 reset aborts operations (an answer, not bounded service); the external service and software are outside the PE; credits are sized so that they cannot
bind (proved for `CR >= FW + FR`, shared); a manager that never SEALs or RELEASEs is the client's liveness (docs/60 DP-3, DP-4).

**Rows of section 2 that are NOT on the stage's final files, and why that does not change what they say.** `rdown_2_ports` (the timeout) and four seeded-bug
rows of group `bugs` ran on the joint harness as it was before addition 4. The correction only ADDED three assertions and their probes to the harness: a
counterexample found before it is still one (the three detected bugs), and a timeout is a non-result either way. For `rdown_2_ports` the driver had
recorded the hash of the EDITED harness (it hashes a file when the check ends); that field was corrected by hand to the content the check read, and the
row says so. No other row of the stage differs from the final files.
