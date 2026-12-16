# 86. PE-1.5 stage f.3: analysis and plan, recorded before execution (docs/85)

> Status: PLAN and PRE-REGISTRATION, written before any RTL, formal-block or harness change of this stage and before any solver run. Sections 1 and 2 are
> ANALYSIS BY READING (no solver was run for them); every claim in them that a check is planned for is marked with the check. Nothing is frozen; no PASS.

## 1. OB-3: where a read is authorized (the linearization point under docs/60, unchanged)

A read request of port p is authorized in **the cycle of its acceptance handshake** at the front (`rtl/l1/l1_front.v`, `rd_acc`): in that cycle, with the
candidate's `PR = 0`, the table (`rtl/l1/l1_own.v`) evaluates the presented token, entry and word range against the entry's state OF THAT CYCLE (permitted:
SEALED with p a reader, or WRITING with p the writer; generation equal; the whole range inside the entry), and in the same cycle (a) the guard passes the
request to the read channel and (b) the table appends the entry to p's list of outstanding reads and raises its count. From that cycle to the request's END
the entry cannot become FREE and keeps generation and range (table invariant T7, inductive since stage d; a RELEASE makes it RETIRING, and RETIRING ends
only when every count is zero). The END is not an event of the channel: it is produced by the front's read-end tracker, which counts the words the client
takes and ends the oldest request when the count reaches its last word, one end per cycle. A port flush ends all of p's reads at `fl_done`.

So a read is safe if **every bank read of a request lies between its acceptance and its end as the tracker sees it**. The table half (acceptance to end) is
proved. What OB-3 lacks is the channel half: that the read channel asks a bank only for a word of a request the tracker has not ended yet.

## 2. The two lemmas that were not inductive: what failed

| lemma (stage f.2) | finding by reading | kind |
|---|---|---|
| S2c: while a lane asks, the channel's own count `rc` is not zero | `rc` is the queue, the request on the lanes while its last word is not issued, and the LAST-WORD flags (`sl`) of the store. No invariant says WHICH place carries a last-word flag. An induction state may therefore hold a request whose last word is issued, with no flag anywhere and `rc = 0`, while another lane still asks. With words taken in stream order this is unreachable: the last word cannot leave before an earlier word that is not even issued | UNREACHABLE-STATE induction failure. No reachable failure is known. Planned: an invariant on the positions of the last-word flags (section 3, JC) |
| JR: the tracker's count is at most 2 above the channel's, at most `RQ + 2` | the STATEMENT is wrong in general: with `NI` words taken per cycle, up to `min(NI, RQ)` requests of one word end in one cycle in the channel while the tracker ends one per cycle, so the difference can reach `min(NI, RQ)` (4 in the full configuration; 1 in the harness, where the statement happened to hold to its bound). What the table's assumption E-b needs is only that the tracker's count never exceeds its capacity `RQF = RQ + 2`. By reading, the stronger `count <= RQ` holds: the count grows only in a cycle with an acceptance and no end; no end means the oldest tracked request is not completely taken, so no tracked request is, so the tracker's count equals the channel's, which is below `RQ` at an acceptance | a WRONG LEMMA, not a design failure; and not inductive for the same reason as S2c (no joint invariant). Planned: `en <= RQ` (section 3) and a COVER that the difference exceeds 2 in a configuration with `NI >= 3` |

Whether these readings are right is decided by the checks of section 3, not by this table. If a planned invariant fails with a REACHABLE counterexample
(checked by replaying it from reset), that is a design finding: it is documented, and only the minimum correction is made; an architectural or contract
change stops the stage.

## 3. OB-3: the planned proof (budget line: 8 solver-hours)

**Formal-only observation ports** (new define `FORMAL_RDJ`; no design logic): the read channel's queue, request on the lanes, stream-position difference and
last-word flags by window position; the tracker's list, positions and events; the table's watched read. **One new harness** `formal/pe1_5d/rdown_fv.sv`:
the front with the table and, per port, the guard, the read channel and the write channel as `rtl/l1/l1_top.v` wires them (the harness of JW), grants,
responses, clients, tokens, control operations, flushes and word taking free; variants with the L1's reset in any cycle.

Invariants asserted in the harness, per port, with every module's own invariant as part of the induction:

| id | invariant |
|---|---|
| TA to TF | the tracker alone, with one ghost number (words accepted minus words taken): its list is ordered, consecutive end positions differ by a legal request length, the last one is the accepted position, the modular comparison it uses never wraps; so it ends its oldest request exactly when that request's last word has been taken |
| JA | (port open) accepted minus taken = the channel's own account: its position difference, the request on the lanes, the queued lengths |
| JB | the last entries of the tracker's list ARE the channel's live requests (the one on the lanes, then the queue), in order, with equal lengths |
| JC | a store place carries a last-word flag exactly if a tracked request ends at that stream position (this is what S2c lacked) |
| JD | tracker count = channel count + requests ended in the channel and not yet in the tracker; **tracker count <= RQ**; the overflow flag is never set; **E-b of the table is asserted, not assumed** (`!(rd_acc && count == RQF)`) |
| JE | every acceptance of the channel is an acceptance of the table and conversely (no read enters the channel uncounted) |
| W1 to W5 | the WATCHED read (the table's symbolic request of T7, any port, any entry, picked at any acceptance): its word range lies inside the entry's range as watched; its place in the channel (queue index, or on the lanes) is known and holds exactly its address and length; **while it is in the queue or on the lanes the table still holds it** |
| **B2r** | **a read lane of the watched port that asks while the watched request is on the lanes asks for an address inside the watched request's range, and the table holds the request (so, by T7: the entry is not FREE, has the generation and the range of the acceptance)** |

**The chain for "no unauthorized read" (B2) and "no reuse under an old request" (B4):** a bank read happens only for a lane that asks (S3, inductive, with
its read-latency variants) -> that lane's address is inside the request on the lanes (S2, inductive) -> B2r -> T7 and T4 of the table (inductive). The one
step that is an argument and not a solver result is the generalization from the watched request to every request (the pick is free and does not act on the
design; JE says every request on the lanes was accepted at the front, so it could have been the picked one). It is the same step T7 has rested on since
stage d; it is stated in the obligation matrix as such.

**Planned checks** (names fixed here; class planned INDUCTIVE at k = 1 unless said; 3,600 s each; a check that is not inductive is reported NOT ESTABLISHED,
its counterexample is replayed from reset by a bounded check to tell unreachable from reachable, and it is strengthened at most by ADDING invariants, never
by an assumption on a client):

| check | configuration |
|---|---|
| `rdown_1_port` | 1 port, read latency 1, registered control (the candidate's mode) |
| `rdown_2_ports` | 2 ports |
| `rdown_2_ports_latency_2`, `rdown_2_ports_latency_4` | read latency 2 and 4 |
| `rdown_2_ports_l1_reset` | the L1's reset in any cycle |
| `rdown_2_ports_combinational_control` | `RC = 0` (the historical reference of the candidate) |
| `rdown_1_port_wide` | 2 lanes, 2 words per cycle, a store of 4 (several requests can end in one cycle) |
| `rdown_cover_lag` (bounded, COVER) | the tracker more than 2 requests behind the channel (configuration with `NI = 3`), showing lemma JR's statement was wrong |
| `bug_rdown_*` (EXPECTED COUNTEREXAMPLE, bounded) | seeded bugs, each in a copy: the tracker ends a request one word early; an end without the last word; the channel issues a lane word beyond its request; the table's read count not raised at an acceptance |
| `s2_*` of stage f.2 | again, on the changed formal block of the read channel (section 4) |

**Covered by this plan, item by item of docs/85:** read authorization and ownership transitions (section 1; T4, T6, T7); pending reads across state changes
(W5 with the table's transitions free: SEAL, RELEASE, a manager that closes, retirement, in both ports); address, permission and identity alignment (W2 to
W4, B2r; identity is order: the tracker's and the table's lists and the channel's queue are the same sequence, JB); SEAL and RELEASE (free in the harness;
the seeded bugs of stage d for them are in the regression); backpressure (grants, responses' data and word taking are free); reset (the L1 reset variant;
flush free); read latency 1, 2, 4. **Data alignment** (the word delivered is the word of the address asked) is NOT part of this harness (the memory is
abstracted): it rests on A4 of the interconnect (inductive at latency 1 to 4, stage f.2) and on the round-trip invariant of stage a, which exists for
latency 2 only; that limit (obligation C5) is restated, not closed.

## 4. Audit of the formal assumption added to `rtl/l1/l1_rd.v` in stage f.2: A FINDING, by reading

The statement: `if (f_flq && !flush) assume (f_flc >= FRLAT)`: a flush that ends has lasted at least the read latency.

- **Provenance.** Contract clauses FL-2, FL-3 (docs/39): the guard holds the flush until no response of a read granted before it can return. Upstream
  guarantee: G4 of `rtl/l1/l1_guard.v` ("a flush lasts RLAT cycles"), inductive at latency 1 to 4.
- **FINDING: as written it excludes legal behaviour at read latency 3 and 4.** After a reset the guard is HELD for one cycle and CLOSED for at least one,
  and may then open: the port can open after TWO cycles of `flush`, whatever the read latency. That is legal (nothing was granted before a reset, so
  nothing can return). The assumption counts those two cycles as a flush of length 2 and, with `FRLAT` 3 or 4, forbids the opening. **Every stage-f.2 check
  that had this block on together with a real guard at latency 4 was therefore run WITHOUT the traces in which the port opens in the third or fourth cycle
  after a reset**: `align_writes_2_ports_latency_4`, `rlat4_own_l1_candidate_{1r1w, 1rw, l1_reset}_bound_12`, `org_own_l1_candidate_1r1w_latency_4_bound_12`.
  At latency 1 and 2 nothing is excluded (the two cycles suffice). The module-alone checks `s2_*_latency_4` state the assumption as their environment's
  and are restricted in the same way. No wrong RESULT is known; the COVERAGE of those records is narrower than their text says. They are preserved as
  they are and marked in the addendum.
- **Planned correction (formal block only; no design logic).** The assumption becomes what the contract gives: when a flush ends, either it lasted at least
  the read latency, or it has been high without interruption since the reset. With it the block asserts that the memory's stages are empty while `flush`
  has been high since the reset.
- **Planned discharge, with the SAME monitor.** New check `guard_flush_length_latency_{1,2,3,4}`: `rtl/l1/l1_guard.v` alone, every input free, with the
  read channel's monitor copied into the harness (the counter of consecutive flush cycles and the since-reset flag): the corrected statement is ASSERTED
  of the guard's `flush` output, inductive. No circle: the guard's check assumes nothing of the read channel. In the composed harnesses of this stage the
  statement is additionally asserted beside the assumption (`rdown_*`), so a mismatch of the two monitors would fail.
- **Rerun** (candidate regression line): the five latency-4 checks named above and the `s2_*` checks, on the corrected block. Their stage-f.2 records stay.
- **The current candidate assumption matrix** (docs/85 item 7): a machine-readable list `spec/pe1_5/candidate_assumptions.yaml` of EVERY `assume` of the
  RTL and harness files the candidate's obligations read, each with kind, provenance (stage and commit), justification and discharging check; a tool
  refuses a file whose `assume` statements are not all listed and a module assumption whose discharging check is not recorded INDUCTIVE (or labels it
  BOUNDED). Stage a's historical matrix is not touched.

## 5. OB-8: composed forward progress with nonzero-delay L1 service (6 solver-hours)

What exists: the agent's bound for its oldest refill and drain by a potential function, with every service in the cycle it is asked (stage f.2).

Planned, in this order; each step is a machine check or the obligation stays open at that step:

1. **Agent, bounded service.** The zero-delay assumptions are replaced by BOUNDED ones: a ghost counts the consecutive cycles in which the oldest refill
   (drain) makes no progress; assumed: that count never exceeds a parameter `D` (the environment, of which the L1 is one part, serves the step the oldest
   operation waits for within `D` cycles). Asserted, by induction: the potential never rises in a cycle without service and falls in a cycle with it, so
   `age + (D + 1) * potential + (D - stall) <= (D + 1) * B + D`: a finite bound, linear in `D`. Checks `progress_delay_d{1,2,4}`. NOT claimed: tightness.
2. **What "service" is, per interface** (so that step 1's assumption is a conjunction of named guarantees, not the conclusion): external request taken;
   external data word; L1 request answered (accepted OR refused: a refusal is an answer; one cycle of hold for a SEAL's linearization is inside the bound);
   L1 data word taken or offered; L1 acknowledgment; response taken by software. The assumption of step 1 is derived, in the agent's block, from one
   bounded-stall assumption PER INTERFACE where the solver can show it (asserted); where it cannot, the gap is reported.
3. **The L1's service guarantee**, proved of the L1's modules, not assumed: (a) `rtl/l1/l1_wr.v` alone: with every lane request granted within `G` cycles,
   a word offered is taken and the acknowledgment of the oldest request follows its last word within a bound; (b) `rtl/l1/l1_rd.v` alone: with grants
   within `G` and the memory's latency, the next stream word is offered within a bound while a request is outstanding; (c) the request handshake:
   ready depends on registered state (the outstanding limit); with (a), (b) it returns within a bound; (d) `G`: the bank arbiter's channel bound (PE-1.4,
   cited) and the lane analysis of section 6. Checks `l1svc_wr_*`, `l1svc_rd_*` (inductive potentials, reduced sizes, request lengths bounded by a
   harness parameter).
4. **Composition**: step 3's bounds instantiate step 2's per-interface assumptions; the dependency order is agent <- L1 channel <- arbiter, and the L1
   lemmas assume of the agent only what the agent's SAFETY invariants (A1 to A5, unconditional) give, so there is no circle. If the instantiation is
   written and not machine-checked, OB-8 is reported as that: lemmas machine-checked, composition written; the status then stays NOT ESTABLISHED as
   docs/85 item 3 requires, with the exact gap.

Exclusions that stay, each from the contract: no FLUSH operation and no L1 reset during the operation (docs/73 P-exclusions); the external service and the
software are bounded by assumption (they are outside the PE); credits sized so that they cannot bind (proved for `CR >= FW + FR` shared); another port
that never releases a bank is excluded by round robin, a manager that never SEALs or RELEASEs is the client's liveness, not the L1's (docs/60 progress
clauses). The four notions are kept apart in the result: unconditional safety; conditional liveness; finite bounded progress under bounded service;
tightness (not claimed).

## 6. AC-70: lane-level service from channel-level fairness (2 solver-hours)

- **By reading, to be checked:** inside a granted read channel the LOWEST lane that asks for the bank is served; inside a write channel the lane of the
  oldest word. Lane j of a read channel reads the words j, j + NLR, ...; with interleaved banks a lane's successive words fall on banks
  `(base + j + NLR k) mod NB`. Whether two lanes of one channel can meet at a bank, and how often a lower lane can pass a higher one, depends on `NLR`
  and `NB`; the read window (a lane is at most the store's size ahead of the oldest word not taken) bounds it. The figure `NL x NC - 1` of docs/84
  section 9 was DERIVED WITHOUT this analysis and is withdrawn until it is checked.
- **Planned checks:** `lane_wait_read_*`, `lane_wait_write_*`: the interconnect with its round-robin arbiters and, for the port under test, the real read
  (write) channel; other channels free; a symbolic lane; a counter of the cycles its request waits; ASSERTED: the counter stays below a bound B computed
  from `NC`, the lanes and the window. Attempted by induction; if only bounded, reported as BOUNDED and the amendment says so. A COVER of the largest wait
  reached.
- **Dependency audit by reading:** every scheduler, model and interface contract (docs/30, 39, 60, 73; `model/cycle/*.py`; the agent; the DMA engines) is
  searched for a use of a three-cycle lane bound.
- **Deliverable:** the final amendment proposal in the addendum, with the six items of docs/85 item 4. AC-70 stays PARTIALLY SATISFIED.

## 7. Regression, runs, budgets

| line | budget | planned use |
|---|---|---|
| OB-3 | 8 h | section 3 |
| OB-8 | 6 h | section 5 |
| AC-70 | 2 h | section 6 |
| candidate regression | 2 h | section 4's reruns; every group of stage f.2 that reads a file whose content changes in this stage and that the candidate needs, on the final files. If the 2 h do not cover it, the uncovered groups are named and their stage-f.2 records are stated to be on OTHER file contents |
| contingency | 2 h | documented before use |

Per check at most 3,600 s. Ledger: `results/pe1_5f3/formal/ledger.jsonl`, development runs marked. A check that times out is not run again.

**Workload runs (at most 24):** none is planned: the planned changes are formal statements and observation ports under `ifdef`, which simulation does
not compile. If a design correction becomes necessary, the directed runs for it are listed in an addition to this section BEFORE they are run. The
mechanisms-off comparison (1,200 records of stage b; not a workload run of this budget, as in stage f.2) is repeated on the final RTL.

Not done in this stage (docs/85 items 5, 6, 8): no model change; no change of the candidate; no reduced-scale workloads; no 64 x 64 synthesis; no CI claim.

## 8. Additions, each recorded before its execution

**Addition 1 (2026-12-16): a vacuity audit, and a SECOND FINDING about stage f.2's records.** The first development run of `guard_flush_length_*` passed in
0.3 s with no cover. Cause: the formal driver passes a check's `defines` to harness files only; a file under `rtl/` gets a define only through
`rtl_defines` (deliberately, so that a module's formal block is never on by accident). The check had named the guard's define in `defines`. **The same
mistake is in stage f.2's `guard_invariant_*` checks**: their five records (`guard_invariant_latency_1_wq3`, `_latency_2`, `_latency_3`, `_latency_4`,
`_latency_4_wq3`; classed INDUCTIVE, 0.1 s each) were run on a model WITHOUT the guard's formal block, i.e. with no assertion. They prove nothing. What this
does to stage f.2's statements: G1 to G5 of the guard at read latency 3 and 4 were NOT established in stage f.2 (OB-10 listed them as lemmas and its status
ESTABLISHED was not supported for the guard); at latency 1 and 2 the PE-1.4 closure records (another driver, `formal/pe1_4c.py`) are not affected, but the
stage-f.2 "regression" of them on the candidate's files was empty. The f.2 records are preserved and marked.
New tool, no solver: `tools/pe1_5f3_vacuity.py <stage>` rebuilds the model of every recorded check from the current files and counts its assertions,
assumptions and covers (`results/pe1_5f3/vacuity_<stage>.json`). Run on stage f.2 before this addition was written: 156 recorded checks, 101 built (the
55 seeded-bug checks are mutated copies of audited checks), **5 without any assertion: exactly the five above**. It is run on stages d, d.1, e and f as
well, and on this stage's records at its end; a unit test refuses a stage-f.3 record without an assertion.
Planned: the five checks with the corrected declaration (`guard_invariant_*`, candidate regression line), in addition to `guard_flush_length_*`.

**Addition 2 (2026-12-16), recorded before the runs it adds.** State of the development runs when it was written (all in the ledger, marked development):
`rdown_1_port` INDUCTIVE at the first complete run (after one correction of the HARNESS's own ghost counter, which wrapped: an unreachable state, not a
design matter); `lane_wait_*` all six INDUCTIVE at the first run; `progress_delay_d1` not inductive at first, for a reason that is a real effect of delays
(while a refill waits for the external service, a drain can become able to go and pass it once: the potential's alternation term must be the alternation
bit, not "a drain can go now"), inductive after that correction of the potential.
- **`rdown_1_port_wide`: its development induction ran 2,551 s and was then killed BY THE IMPLEMENTER'S MISTAKE (a process-kill aimed at over-deep cover
  runs). No result.** It stays planned and is run ONCE in the recorded pass; with that running time a TIMEOUT at 3,600 s is possible and would be reported
  as such. Because of that risk four smaller checks are ADDED (same harness and invariants): `rdown_1_port_2_words` (two words per cycle on the narrow
  channel: several requests can end in one cycle), `rdown_1_port_latency_2`, `rdown_1_port_latency_4`, `rdown_1_port_l1_reset`. The two-port checks of
  section 3 stay as planned.
- **Ledger mishap:** two development runs were started without the stage's output directory and were first appended to the ledger of stage d.1. The two
  lines were moved to this stage's ledger with a note and the stage-d.1 ledger was restored from the repository (byte-identical).
- **AC-70 line:** the development covers of the lane checks were set far deeper (24 cycles) than their targets need and used 1.17 of the line's 2 hours
  before they were stopped. Cover bound of the recorded runs: 12. If the recorded lane checks would exceed the line, the remainder is taken from
  contingency and reported.
- **OB-8 step 3, the names and statements of the L1 service lemmas** (formal blocks `FORMAL_WR_SVC`, `FORMAL_RD_SVC`; group `l1svc`): `l1svc_wr_*`: V1 an
  offered, expected stream word is taken within G + 1 cycles; V2 the oldest request, once it has all its words, is acknowledged within
  (G + 2) WF + G + 1 cycles. `l1svc_rd_*`: V3 while a request is outstanding the oldest word not taken is in the store within G + latency + 2 cycles.
  Assumed in each: a lane that asks is granted within G cycles (the lane checks give G). Agent: `progress_delay_d{1,2,4}`, `progress_delay_d2_3_in_flight_6_credits`.
- **Seeded bugs of section 3:** `bug_rdown_tracker_ends_one_word_early`, `bug_rdown_end_without_the_last_word`, `bug_rdown_lane_word_beyond_the_request`,
  `bug_rdown_read_count_not_raised`.

**Addition 3 (2026-12-16), recorded before the recorded pass.** State: every new lemma of the stage is inductive in development (`rdown_1_port`; `guard_flush_length_*`;
`lane_wait_*`; `l1svc_rd_*` at the first run; `l1svc_wr_*` after two corrections of the LEMMA: its stall statement was misplaced by one cycle, and this
module alone gives a zero-word request a turn in which a full FIFO does not move, so the lemma now ASSUMES of the guard that no zero-word request reaches the
channel (G1 of the guard; listed in docs/88); `progress_delay_d1` after the correction of addition 2). No design logic was changed by any of this.
- **The recorded pass** runs on the files as they are now: groups `gfl`, `rdown`, `lane`, `l1svc`, `progd` and the seeded bugs `bug_rdown_*`.
- **OB-3 two-port checks and the stop rule.** Used on the OB-3 line so far: 1.13 h (0.71 h of it the aborted run of addition 2). The one-port checks and
  `rdown_2_ports` are run first. The remaining two-port variants and `rdown_1_port_wide` are then started ONLY while the line (8 h) still covers
  3,600 s for each check started; a check that is not started for that reason is reported NOT RUN (budget), not as a result.
- **Candidate regression: the selection rule.** Every check recorded in stage f.2 that reads a file whose content changed in stage f.3 (`rtl/l1/l1_rd.v`,
  `l1_wr.v`, `l1_own.v`, `l1_front.v`, `l1_guard.v`, `rtl/sys/sys_agent.v`: formal statements and observation ports only), EXCEPT: L1ORG = 1 is not the candidate: `org_own_l1_candidate_1r1w_bound_12`, `org_own_l1_candidate_1rw_latency_2_bound_12`, `org_own_l1_candidate_1r1w_latency_4_bound_12`; zero-delay potential, superseded by progress_delay_*: `progress_potential_3_words`, `progress_potential_6_words`, `progress_potential_3_in_flight_6_credits`; L1OWNPR = 1 is not the candidate: `reg_table_pr_r2_p2`, `reg_table_pr_r2_p3_gw1`, `reg_table_pr_r4_p2`, `reg_table_pr_rc_r2_p2`, `reg_table_pr_rc_r2_p3_gw1`, `reg_table_pr_rc_r4_p2`, `reg_table_pr_rc_l1_reset`, `reg_own_path_pr_rc`, `reg_own_path_pr_rc_resets`, `reg_own_l1_pr_rc_1r1w_bound_12`, `reg_own_l1_pr_rc_l1_reset_bound_12`; subsumed: JW is asserted in rdown_*: `align_writes_2_ports_latency_4`, `align_writes_2_ports`, `align_writes_1_port`, `align_writes_2_ports_latency_2`, `align_writes_2_ports_combinational_control`, `align_reads_attempt`; attempt superseded by rdown_*: `s2c_request_on_the_lanes_is_counted_k1`, `s2c_request_on_the_lanes_is_counted_k3`;
  and the five timed-out checks of stages d and e, which are never run again. 102 checks, 2.71 h by their stage-f.2 times. The stage-f.2 records of the
  excepted checks are on OTHER file contents than the stage's final files and are stated so in docs/87.
- **Contingency (2 h), use documented here before execution:** the regression exceeds its 2 h line by about 0.7 h. The composed DMA-OUT path groups `pathcfg`
  and `ownpath` (0.86 h in stage f.2) are run ON CONTINGENCY (`results/pe1_5f3/contingency.json`). No other contingency use is planned.
- **Vacuity audit** of the records of stages d, d.1, e, f and of this stage's records at its end (no solver).

**Addition 4 (2026-12-16), recorded before the reruns it describes.** From the first recorded pass, while it was still running:
- **`rdown_1_port_latency_2` and `rdown_1_port_latency_4`: NOT ESTABLISHED (bmc PASS to 10; induction fails).** Cause: in this harness the read channel's
  flush statement is ASSERTED, and at latency 2 and more its induction needs the link between the channel's flush monitor and the guard's state (in which
  flush cycle the guard is). The harness had no such link; at latency 1 the statement is trivially inductive, which is why development (latency 1) did
  not show it. An unreachable-state induction failure: the statement itself is proved of the guard (`guard_flush_length_*`, inductive). **Correction: the
  harness only.** Three invariants are added to `formal/pe1_5d/rdown_fv.sv`, over the guard's state and countdown and the channel's monitor, read through
  the driver's probe mechanism (no RTL file is touched, so the regression that is running stays valid). Every `rdown_*` check is then run again on the
  changed harness; the whole first record of the group is kept as `rdown_first_run_no_flush_link.json`. The stop rule of addition 3 applies to the reruns.
- **`bug_rdown_lane_word_beyond_the_request`: NOT DETECTED within its 10 cycles.** By reading: after a reset the port opens, a region is acquired and a read
  is accepted and issued completely only around cycle 10, so the bug (one word beyond the request) cannot show in 10. The record is kept. ADDED:
  `bug_rdown_lane_word_beyond_the_request_bound_14`, the same mutation searched to 14 cycles. If that one does not detect it either, the bug is reported
  as not detected in bounded search (the lane lemma S2, which states the property, is inductive on the unmutated file).

**Addition 5 (2026-12-16), recorded before its run.** `bug_rdown_lane_word_beyond_the_request_bound_14`: NOT DETECTED to 14 cycles either. By reading the
mutation again: with ONE lane (the narrow harness) a request leaves the lanes in the very cycle its last word is granted, so the mutated comparison never
makes the lane ask again: the mutation is BENIGN in that configuration, and the two records say correctly that nothing is reachable there. It needs two
lanes (a lane that has finished while the other has not). Both records are kept. ADDED: `bug_s2_lane_word_beyond_the_request`, the same mutation against
the lane lemma S2 in its two-lane harness (`s2_read_lane_ownership_latency_1`), bound 10.

**Addition 6 (2026-12-16), recorded before the runs it adds.** State: on the corrected harness `rdown_1_port`, `rdown_1_port_latency_2` and
`rdown_1_port_latency_4` are INDUCTIVE as planned; the first recorded `rdown_2_ports` (old harness) has been in its induction for more than 40 minutes
and may end in a TIMEOUT. The OB-3 line (8 h) cannot hold five two-port inductions of up to an hour each after the reruns that addition 4 made
necessary. ADDED, to establish the multi-port case at a cost near the one-port checks: a second harness `formal/pe1_5d/rdown_abs_fv.sv`, generated from
`rdown_fv.sv`: the table and the front are those of TWO ports; ONE port is real (its guard and channels, every invariant of the harness); what the other
port's guard and channels give the front and the table is FREE within three assumed statements (ready only while open; a flush done only while not open;
never more outstanding requests than the table has places for), each of which the same harness ASSERTS of the real port. Checks: `rdown_abs_port_0`,
`rdown_abs_port_1`, `rdown_abs_port_0_latency_4`, `rdown_abs_port_0_l1_reset`, `rdown_abs_port_0_combinational_control`. What this gives and does not:
the real port's read-side ownership beside ANY other port that keeps the three statements, in both roles; that all ports keep them together is an
induction over time (each statement at a cycle depends on that port's own modules and on the table's state, i.e. on earlier cycles), WRITTEN, not a
solver result. Order of the remaining OB-3 runs under the stop rule of addition 3: the abstract-port checks; then `rdown_2_ports` on the final harness
(only if its first run terminated); then, while the line still covers 3,600 s each, the other planned two-port checks and `rdown_1_port_wide`. A check
not started is reported NOT RUN (budget).

**Addition 7 (2026-12-16), recorded before the runs it changes.** `rdown_2_ports` (first recorded run, the harness before addition 4): bmc PASS to 10,
**induction TIMEOUT at 3,600 s**. It is a timeout record and is not run again (standing rule), also not on the corrected harness. Consequences for the
remaining plan: the four other monolithic two-port checks (`rdown_2_ports_latency_2`, `_latency_4`, `_l1_reset`, `_combinational_control`) have the same
model or a larger one; starting them would spend up to an hour of the line each with a timeout as the expected outcome. **They are NOT started and are
reported NOT RUN**, each with this reason; this is a change of the plan of section 3 and of addition 6, made here before any of them ran. The multi-port
case rests on the abstract-port checks of addition 6 (so far `rdown_abs_port_0`, `_port_1`, `_port_0_latency_4`, `_port_0_combinational_control`:
INDUCTIVE at their first runs) with their written time-induction step, and on the bounded two-port compositions (`own_l1_*_bound_12`,
`rlat4_own_l1_candidate_*_bound_12`). `rdown_1_port_wide` is run once as planned (its development run was aborted without a result).

**Addition 8 (2026-12-16, 07:46).** State of the OB-3 line: 5.43 h recorded, two checks still running: `rdown_cover_lag` (its bounded search to 14 cycles
in the configuration with three words per cycle had run 37 minutes without ending) and `rdown_1_port_wide` (25 minutes). In the worst case both together
would have passed the line's 8 hours. **`rdown_cover_lag` was STOPPED by the implementer at that point** (its own process, by its id; 2,204 s, recorded in the
ledger as UNKNOWN and in the group's record as it ended): it is a COVER that would only have shown, by a run, that lemma JR's statement of stage f.2 ("at most
2 above") is false; that statement is not used anywhere, and what replaces it (the tracker's count never exceeds RQ) is proved. Consequence, stated in the
results: that JR's statement is false remains a finding BY READING (docs/86 section 2), not a solver result. `rdown_1_port_wide` continues, once, as planned.
**Contingency:** should the completion of `rdown_1_port_wide` take the OB-3 line beyond 8 hours, the excess is taken from the contingency line (0.77 h of
its 2 h are unused); this is written while that check is running and before its result is known, not before its start, and is reported as such.
