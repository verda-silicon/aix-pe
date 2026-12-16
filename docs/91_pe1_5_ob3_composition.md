# 91. PE-1.5 OB-3: the compositional read-side ownership proof, presented for independent review

> Status: **COMPOSITIONAL PROOF PROPOSED — MANUAL REVIEW PENDING** (owner, docs/90 item 1). This document is the self-contained presentation the review
> needs. It adds no evidence: no solver was run for it. Every statement below is marked **[MC]** (machine-checked: an assertion of a recorded check, class
> and record given) or **[MAN]** (manually derived: an argument over machine-checked statements and named lines of RTL, not a solver result).
> **It is NOT claimed that the two-port property was proved by one solver run**: the induction over the harness with two real ports (`rdown_2_ports`) timed
> out at 3,600 s and is a timeout record. If the review accepts the [MAN] steps, the disposition may become "ESTABLISHED BY COMPOSITION — machine-checked
> lemmas with manually reviewed composition"; until then it is pending.

## 1. The property

From the bounded two-port harness in which it was first stated (`formal/pe1_5d/own_l1_fv.sv`; docs/60 OI-3, OI-6):

- **B2.** A bank READ of a word `w` for port `p` happens only while an entry that is not FREE covers `w`; if that entry is WRITING, `p` is its writer;
  otherwise `p` is one of its readers or its writer.
- **B4.** An entry is acquired again only when it is FREE; hence, after a range is acquired again, no bank read of a port that the NEW generation does not
  name can touch it.

"A bank read of `w` for port `p`": in a cycle, the interconnect (`rtl/l1/l1_xbar.v`) reads bank `w mod NB` at row `w / NB` on behalf of a read lane of port
`p`. "Covers": `lo[e] <= w < hi[e]` in the region table (`rtl/l1/l1_own.v`). Scope: the candidate (`L1OWN = 1`, `L1CFGV = 1`, `L1OWNRC = 1`,
`L1OWNPR = 0`, `L1OWNRB = 0`), two ports, read latency 1, 2 or 4.

## 2. Components, interfaces, harnesses

| component | file | its part |
|---|---|---|
| interconnect and banks | `rtl/l1/l1_xbar.v`, `l1_bank.v`, arbiters | grants lane requests, reads the bank, returns the word after the read latency |
| read channel of a port | `rtl/l1/l1_rd.v` | queue of accepted requests; one request at a time on the lanes; reorder store; the stream |
| guard of a port | `rtl/l1/l1_guard.v` | legality of requests; open / flush / closed |
| front | `rtl/l1/l1_front.v` | per port: sends a request to the guard only if the table permits it; the READ-END TRACKER (counts words taken, ends the oldest read) |
| region table | `rtl/l1/l1_own.v` | entries (state, generation, range, manager, writer, readers); per port the list and count of outstanding reads and writes |

| harness | what is real in it | what is free in it |
|---|---|---|
| H-X `formal/pe1_5d/l1_xbar4_fv.sv` | interconnect, banks, arbiters | every lane request of every port, write pointers, reset |
| H-G `formal/pe1_4c/l1_guard_ind.sv` | one guard | every input, reset |
| H-R `formal/pe1_5d/l1_rd_s2_ind.sv` | one read channel | requests, takes, grants, response data, flush, limits, reset |
| H-T `formal/pe1_5d/own_ind.sv` | the table (2 or 3 ports) | every request, acceptance, end, control operation, opening, flush, reset |
| H-J `formal/pe1_5d/rdown_fv.sv`, one port | front, table, and the port's guard, read channel, write channel, wired as `rtl/l1/l1_top.v` | clients, tokens, control operations, flush requests, word taking, lane grants, response data, (variant) reset |
| H-A(r) `formal/pe1_5d/rdown_abs_fv.sv`, r = 0, 1 | front and table OF TWO PORTS; port r as in H-J | as H-J, and the WHOLE interface of the other port q's guard and channels to the front and table |

## 3. The machine-checked lemmas, with their quantification

Every lemma is of this form: **for every execution of the named harness from reset, for every value of every free input in every cycle that satisfies the
harness's stated assumptions, the assertion holds in every cycle.** "INDUCTIVE, k" means: bounded check from reset to the stated depth passes AND the
k-step induction passes, with the Yosys 0.71 / yosys-smtbmc / z3 flow of `formal/pe1_5d.py`. Each is for the REDUCED configuration of its harness
(section 8). The table's symbolic port `fp` and entry `fe` are constants chosen freely, so a lemma about them holds for every port and entry.

| id | statement [MC] | harness | assumes |
|---|---|---|---|
| S3 | a read grant goes only to a lane that asks; per bank at most one read; (A4) the response of a read grant comes exactly RLAT cycles later, on that lane, with the grant's tag, and no other response exists | H-X | no lane request during reset (M-chreset) |
| AMAP | the bank and row an access uses are `w mod NB` and `w / NB` of the granted lane's address | stage a, `amap_*` | none |
| GF | when a guard's `flush` ends, it lasted at least RLAT cycles or has been high without interruption since the reset | H-G | the guard's two statements about its write channel (M-wrq) |
| S2 | a read lane that asks belongs to the request on the lanes (`c_valid`) and its address is inside `[c_base, c_base + c_words)`; with the channel's reservation invariant | H-R | M-mem (responses as A4 says); M-flush (as GF says) |
| T | the table: T1 ranges of non-FREE entries disjoint and inside the capacity; T2 per entry and port the count is the number of that port's outstanding requests naming the entry; an outstanding read's port is a reader or the writer of its entry (line 331); T4 a read is permitted only with the entry's generation, the whole range inside the entry, and the entry SEALED with the port a reader or WRITING with the port its writer; T5 an accepted ACQUIRE finds its entry FREE and disjoint; T6 the transitions (FREE to WRITING only by ACQUIRE; never back to WRITING or SEALED from RETIRING; RETIRING to FREE only when every count is zero, generation + 1); **T7 while the WATCHED read of port fp for entry fe is outstanding, the entry is not FREE and keeps its generation and range** | H-T; and asserted again inside H-J and H-A | E-a to E-d of the table's environment (in H-T assumed; in H-J, H-A ASSERTED for the real port) |
| J(r) | in H-J or H-A(r), for the real port r: **TA-TF** the tracker ends its oldest request exactly when that request's last word was taken; **JA, JB** the tracker's last entries are the channel's live requests (on the lanes, then queued), in order, with equal lengths; **JC** last-word flags sit exactly at tracked ends; **JD** tracker count = channel count + ended-not-yet-tracked, and <= RQ; **JE** the channel accepts exactly what the table counts; **JW** table write count = channel write count while the port is open; **E-a to E-d ASSERTED**; the read channel's flush statement ASSERTED; **W1-W5** for the watched read: its range lies inside the entry's watched range, the table's place of it and the channel's agree, and while the port is open and fewer acceptances followed it than the channel holds requests the table still holds it; **B2r: if the port is open, a watched read was picked in this opening, exactly `q_c` acceptances followed it and a lane asks, then the lane's address is inside the watched request's range, the table holds the watched request, and that range is inside the entry's watched range** | H-J (one port); H-A(r) (two ports at the table, q abstract) | M-mem; the guard's M-wrq; in H-A(r) additionally P(q) (section 5) |

Records (class; bound and induction; seconds; file; parameters):

| check | class | bound; induction | s | record | parameters |
|---|---|---|---|---|---|
| `s3_interconnect_grants_1r1w_latency_1` | INDUCTIVE | 10; k = 3 PASS | 4 | `results/pe1_5f3/formal/partial_safety_safety.json` | {"TP": 1, "DATA": 0} |
| `s3_interconnect_grants_1rw_latency_2` | INDUCTIVE | 10; k = 4 PASS | 5 | `results/pe1_5f3/formal/partial_safety_safety.json` | {"TP": 0, "RLAT": 2, "DATA": 0} |
| `s3_interconnect_grants_1r1w_latency_4` | INDUCTIVE | 10; k = 6 PASS | 3 | `results/pe1_5f3/formal/partial_rlat4_rlat4.json` | {"TP": 1, "RLAT": 4, "DATA": 0} |
| `s3_interconnect_grants_1rw_latency_4` | INDUCTIVE | 10; k = 6 PASS | 4 | `results/pe1_5f3/formal/partial_rlat4_rlat4.json` | {"TP": 0, "RLAT": 4, "DATA": 0} |
| `s2_read_lane_ownership_latency_1` | INDUCTIVE | 10; k = 1 PASS | 110 | `results/pe1_5f3/formal/partial_safety_safety.json` | {} |
| `s2_read_lane_ownership_latency_2` | INDUCTIVE | 10; k = 1 PASS | 106 | `results/pe1_5f3/formal/partial_safety_safety.json` | {"FRLAT": 2} |
| `s2_read_lane_ownership_latency_4` | INDUCTIVE | 10; k = 1 PASS | 154 | `results/pe1_5f3/formal/partial_rlat4_rlat4.json` | {"FRLAT": 4} |
| `s2_read_lane_ownership_4_lanes` | INDUCTIVE | 6; k = 1 PASS | 519 | `results/pe1_5f3/formal/partial_safety_safety.json` | {"NLR": 4, "NI": 2, "RB": 4, "RQ": 2} |
| `guard_flush_length_latency_1` | INDUCTIVE | 12; k = 1 PASS | 1 | `results/pe1_5f3/formal/gfl.json` | {"RLAT": 1} |
| `guard_flush_length_latency_2` | INDUCTIVE | 12; k = 1 PASS | 1 | `results/pe1_5f3/formal/gfl.json` | {"RLAT": 2} |
| `guard_flush_length_latency_3` | INDUCTIVE | 12; k = 1 PASS | 1 | `results/pe1_5f3/formal/gfl.json` | {"RLAT": 3} |
| `guard_flush_length_latency_4` | INDUCTIVE | 12; k = 1 PASS | 1 | `results/pe1_5f3/formal/gfl.json` | {"RLAT": 4} |
| `guard_invariant_latency_1_wq3` | INDUCTIVE | 12; k = 1 PASS | 1 | `results/pe1_5f3/formal/regression.json` | {"RLAT": 1, "WQ": 3, "WB": 1, "AW": 2, "CAPW": 3} |
| `guard_invariant_latency_2` | INDUCTIVE | 12; k = 1 PASS | 0 | `results/pe1_5f3/formal/regression.json` | {} |
| `guard_invariant_latency_4` | INDUCTIVE | 12; k = 1 PASS | 0 | `results/pe1_5f3/formal/partial_rlat4_rlat4.json` | {"RLAT": 4} |
| `rdown_1_port` | INDUCTIVE | 10; k = 1 PASS | 475 | `results/pe1_5f3/formal/partial_rdown_rdown_1_port.json` | {"NP": 1} |
| `rdown_1_port_wide` | INDUCTIVE | 10; k = 1 PASS | 2431 | `results/pe1_5f3/formal/partial_rdown_rdown_1_port_wide.json` | {"NP": 1, "WIDE": 1} |
| `rdown_1_port_2_words` | INDUCTIVE | 10; k = 1 PASS | 742 | `results/pe1_5f3/formal/partial_rdown_rdown_1_port.json` | {"NP": 1, "NI": 2} |
| `rdown_1_port_latency_2` | INDUCTIVE | 10; k = 1 PASS | 558 | `results/pe1_5f3/formal/partial_rdown_rdown_1_port.json` | {"NP": 1, "RLAT": 2} |
| `rdown_1_port_latency_4` | INDUCTIVE | 10; k = 1 PASS | 692 | `results/pe1_5f3/formal/partial_rdown_rdown_1_port.json` | {"NP": 1, "RLAT": 4} |
| `rdown_1_port_l1_reset` | INDUCTIVE | 10; k = 1 PASS | 1175 | `results/pe1_5f3/formal/partial_rdown_rdown_1_port.json` | {"NP": 1, "RESETS": 1} |
| `rdown_abs_port_0` | INDUCTIVE | 10; k = 1 PASS | 437 | `results/pe1_5f3/formal/partial_rdown_rdown_abs_port_0.json` | {"REALP": 0} |
| `rdown_abs_port_1` | INDUCTIVE | 10; k = 1 PASS | 442 | `results/pe1_5f3/formal/partial_rdown_rdown_abs_port.json` | {"REALP": 1} |
| `rdown_abs_port_0_latency_4` | INDUCTIVE | 10; k = 1 PASS | 541 | `results/pe1_5f3/formal/partial_rdown_rdown_abs_port.json` | {"REALP": 0, "RLAT": 4} |
| `rdown_abs_port_0_l1_reset` | INDUCTIVE | 10; k = 1 PASS | 1582 | `results/pe1_5f3/formal/partial_rdown_rdown_abs_port.json` | {"REALP": 0, "RESETS": 1} |
| `rdown_abs_port_0_combinational_control` | INDUCTIVE | 10; k = 1 PASS | 567 | `results/pe1_5f3/formal/partial_rdown_rdown_abs_port.json` | {"REALP": 0, "RCM": 0} |
| `own_table_r2_p2` | INDUCTIVE | 12; k = 1 PASS | 19 | `results/pe1_5f3/formal/own.json` | {} |
| `own_table_r2_p3_gw1` | INDUCTIVE | 12; k = 1 PASS | 38 | `results/pe1_5f3/formal/own.json` | {"NP": 3, "GW": 1} |
| `own_table_l1_reset` | INDUCTIVE | 12; k = 1 PASS | 22 | `results/pe1_5f3/formal/own.json` | {"RESETS": 1} |
| `reg_table_rc_r2_p2` | INDUCTIVE | 12; k = 1 PASS | 20 | `results/pe1_5f3/formal/partial_reg_reg.json` | {"RC": 1} |
| `reg_table_rc_l1_reset` | INDUCTIVE | 12; k = 1 PASS | 28 | `results/pe1_5f3/formal/regrst.json` | {"RC": 1, "RESETS": 1} |
| `rdown_2_ports` | TIMEOUT | 10; k = 1 TIMEOUT | 3960 | `results/pe1_5f3/formal/partial_rdown_rdown_2_ports.json` | {} |

`rdown_2_ports` (two REAL ports in H-J) is listed for completeness: **TIMEOUT**; it supports nothing below. `amap_*`: `results/pe1_5a/pe1_5a.json`, on the
files of the tag `pe1_4-closure`; the interconnect differs from the tag in one line (the legal range of `RLAT`).

## 4. Assumptions and guarantees, component by component

| component | guarantees [MC] | assuming | discharged by |
|---|---|---|---|
| interconnect | S3, A4, AMAP | M-chreset | the channels' reset values [MAN: reset branches of `l1_rd.v`, `l1_wr.v`]; in the lane harness of stage f.3 the real channel is connected and nothing is assumed |
| guard | G1-G5, GF | M-wrq | the write channel's counting invariant (S1's induction) and JW in H-J |
| read channel | S2 | M-mem, M-flush | A4 of the interconnect; GF of the guard |
| table | T | E-a to E-d | asserted for the real port in H-J and H-A(r); for the other port: section 5 |
| front + table + one port | J(r) | M-mem, M-wrq; P(q) | as above; section 5 |

The dependency graph has no cycle among the single-port lemmas: the interconnect and the guard are proved with everything about the channels free; the read
channel assumes only what those two guarantee; J(r) contains the real read channel, guard and table of port r. The one mutual dependence is between the two
ports; it is section 5.

## 5. Step P [MAN]: from "one real port beside an abstract port" to two real ports

**5.1 The abstract port.** Everything the modules of port q (guard, read channel, write channel) give to the front and the table is this signal set A_q:
the guard's `rq_ready`, `wq_ready`, `rq_err`, `rq_code`, `wq_err`, `wq_code`, `o_open`, `fl_done`; the write channel's `k_valid`; the read channel's
`ig_count`. (By reading the port list of `rtl/l1/l1_front.v`: these are its only inputs from a port's modules; `ig_take` and the request fields are client
inputs.) In H-A(r) every signal of A_q is FREE in every cycle (the two error flags are computed as the guard computes them, from a free code), subject to
four assumed statements P(q):

| | statement at every cycle |
|---|---|
| P-a | `rq_ready_q` implies `open_q`; `wq_ready_q` implies `open_q` |
| P-b (reads) | not (`rd_acc_q` and the table's read count of q = its capacity RQF) |
| P-b (writes) | not (`wq_ready_q` and the table's write count of q >= WQ) |
| P-c | not (`fl_done_q` and `open_q`) |

**5.2 Every legal behaviour of a real port q is a behaviour of the abstract port.** [MAN] A real port's A_q signals are particular values of free
signals; so an execution of the two-real-port system S in which the real port q satisfies P(q) in every cycle up to t is, restricted to the front, the
table and port r, an execution of H-A(r) up to t. Nothing a real port can do is excluded except by P(q). So the question is only whether a real port
satisfies P.

**5.3 A real port satisfies P whenever the other port has, so far.** For the real port r in H-A(r):

| | why it holds for the real port | kind |
|---|---|---|
| P-c | it is E-c of the table, asserted for port r in H-A(r) | [MC] |
| P-b (reads) | it is E-b (reads) of the table, asserted for port r in H-A(r) (it follows from JD: tracker count <= RQ < RQF) | [MC] |
| P-a | `rtl/l1/l1_guard.v` lines 56 and 72: `rq_ready = rst_n && open && c_rq_ready`, `wq_ready = rst_n && open && c_wq_ready` | [MAN], one assignment each. (E-a, asserted, is the weaker consequence the table needs) |
| P-b (writes) | guard line 72: `wq_ready` implies `open` and the channel's ready; `rtl/l1/l1_wr.v` line 46: the channel's ready implies `wc < WQ`; JW [MC]: while open the table's write count equals `wc`; so the table's count is below WQ | [MAN] over one [MC] statement and two assignments. NOT asserted as such in H-A(r): a point for the reviewer |

**5.4 No circular assumption.** [MAN] Claim: in S, for every cycle t, P(0), P(1), J(0) and J(1) hold at t. Induction on t.

- *What a port's P at cycle t depends on.* Each statement of P(r) at cycle t is a function of (i) registers of port r's guard and channels, of the front's
  tracker and of the table, as they stand at t, and (ii) client inputs of port r at t. By reading: `rq_ready_r`, `wq_ready_r`, `open_r`, `fl_done_r` are
  functions of guard r's state and the channels' registered counts; `rd_acc_r` is `rq_valid_r` (client) and the guard's ready and legality verdict (guard
  r's state and the presented fields) and the table's verdict `rd_ok_r`, which is the function `chk_r` of the table's registers and the presented fields
  (`rtl/l1/l1_own.v` lines 68 to 76; `PR = 0`); the counts are registers. **None of them reads a signal of A_q of the same cycle.** Registers at t are
  determined by cycles before t.
- *Base.* In the reset cycle every ready is low (`rst_n` in the assignments), the guards are HELD (`fl_done` high, not open): P holds for both ports.
- *Step.* Assume P(0), P(1) hold at every cycle before t. Take the real execution up to t and, AT cycle t only, replace the values of A_q by values that
  satisfy P(q) (they exist in every state: all readies low, `fl_done` low). The result is an execution of H-A(r) that satisfies P(q) in every cycle up to
  t (before t by the induction hypothesis, at t by choice). Lemma J(r) [MC] gives P(r) at t in THAT execution (5.3). The registers at t are the real ones
  and P(r) at t does not read A_q at t: so P(r) holds at t in the REAL execution. The same with the roles exchanged gives P(q) at t.
- *Then* the real execution itself, up to t, is an execution of H-A(0) and of H-A(1) (5.2), so J(0) and J(1) [MC] hold in it at t, B2r included.

This is the standard circular assume-guarantee rule, sound here because each port's guarantee at a cycle does not depend on the other port's
same-cycle interface signals. What the reviewer should check in particular: the dependency reading in the first bullet (it is the whole content of the
step), and the two [MAN] rows of 5.3.

**5.5 What was run.** H-A(0) and H-A(1) at read latency 1 with registered control; H-A(0) also at latency 4, with the L1's reset in any cycle, and with
combinational control. NOT run: H-A(1) in those three variants; H-A at latency 2; more than two ports. The argument for them is the same; the solver
results are not there.

## 6. Step G [MAN]: from the table's WATCHED read to every bank read

J(r) speaks of one watched read: constants `fp` (port) and `fe` (entry), and an oracle bit `f_pickr`; the watched read is picked in a cycle a in which
`f_pickr` is high, port `fp` accepts a read naming `fe`, no watched read is held and the port's flush is not done.

1. **The oracle does not act on the design.** [MAN] `fp`, `fe`, `f_pickr` and every register they drive exist only inside `ifdef FORMAL...` blocks; the
   design outside those blocks is byte-identical with and without them (`tests/unit/test_pe1_5f3.py`). So every execution of the design is an execution
   under every choice of oracle.
2. **For a lane that asks, a suitable pick exists.** [MAN, counting] Let a read lane of port p ask in cycle t. By S2 [MC] a request is on the lanes
   (`c_valid`); by JB [MC] the tracker holds at least `q_c + 1` entries (`q_c`: the channel's queued requests at t). The tracker's count rises only at an
   acceptance and is cleared at `fl_done` (`rtl/l1/l1_front.v` lines 107 to 117), so at least `q_c + 1` reads were accepted in the present opening of
   the port. Let a be the cycle of the acceptance after which exactly `q_c` further acceptances occurred before t. Choose `fp = p`, `fe` = the entry that
   acceptance named, `f_pickr` high in cycle a only. The pick fires at a: no watched read is held (the oracle was silent before), and the flush is not
   done (the port is open at an acceptance: E-a, E-c [MC]).
3. **B2r applies.** [MC, instantiated] With that oracle, at t: the port has been open since a (a flush would have emptied the channel, and the request
   on the lanes at t would not exist: S2's `c_valid` and the flush reset of `l1_rd.v` lines 124 to 128 [MAN]); the harness's counter of acceptances after
   the pick equals `q_c`; a lane asks. B2r [MC] then states: the lane's address is inside `[h_lo, h_hi)`, the range of the read accepted at a; the table
   still holds that read (`gr_v`); and `gr_lo <= h_lo`, `h_hi <= gr_hi`.

So: **in every cycle in which a read lane of port p asks, its address lies inside the range of a read of port p that was accepted in the present
opening, that the table still counts as outstanding, for an entry whose watched range contains it.**

## 7. Step C [MAN]: the chain, and the derivation of B2 and B4

Let a bank read of word w for port p happen in cycle t in the two-port system S.

1. By S3 and AMAP [MC]: a read lane L of port p asks in t, is granted, and its address is w. (S's interconnect is an instance of H-X: its lane inputs are
   free there.)
2. By S2 [MC] (the real read channel is an instance of H-R; its two assumptions are A4 and GF, both [MC], both proved without assuming anything of the
   channel) a request is on the lanes; by sections 5 and 6: w lies in the range `[h_lo, h_hi)` of a read of p accepted at some a < t, which the table
   still holds for entry e, and `gr_lo <= h_lo`, `h_hi <= gr_hi`.
3. By T7 [MC], asserted in the same induction as B2r: while that read is outstanding, e is not FREE, `lo[e] = gr_lo`, `hi[e] = gr_hi`, and e has the
   generation of cycle a. **Hence a non-FREE entry e covers w at t: the first clause of B2.**
4. Roles. By T2 and line 331 of `l1_own.v` [MC]: p has an outstanding read on e, so p is a reader or the writer of e: **the "otherwise" clause of B2.**
   If e is WRITING at t: e has had one generation since a (step 3) and within a generation the only way into WRITING is ACQUIRE from FREE (T6 [MC]), so e
   was WRITING at a; by T4 [MC] a read of a WRITING entry is accepted only for its writer; the writer field changes only at ACQUIRE and at reset
   (`l1_own.v` lines 167 and 191 [MAN]): **p is the writer of e at t.**
5. **B4.** An accepted ACQUIRE finds its entry FREE (T5 [MC]; line 134). While any read accepted under an earlier generation is outstanding the entry is
   not FREE (T7), so it is not acquired again; when it is acquired again, no read of the old generation is outstanding, and by steps 1 to 4 a bank read
   of a word of its range at any later time is a read of a request accepted under the entry's current generation by a port that generation names. The
   ranges of non-FREE entries are disjoint (T1 [MC]), so no other entry can cover the word instead.

Bounded corroboration of B2 and B4 as whole properties, two real ports, the real interconnect, from reset: `own_l1_*_bound_12` and
`rlat4_own_l1_candidate_*_bound_12` (BOUNDED, 12 cycles; docs/87 section 2). They are bounded; they are not part of the proof.

## 8. Coverage

| aspect (docs/90 item 1) | how it is covered | limits |
|---|---|---|
| reset | the L1's reset free in every cycle: `rdown_1_port_l1_reset`, `rdown_abs_port_0_l1_reset`, H-X, H-G, H-R, `own_table_l1_reset`, `reg_table_rc_l1_reset`; a port flush is free in every J and S2 check; the corrected flush statement is asserted in J and proved of the guard (GF) | H-A(1) with reset not run |
| ownership transitions | ACQUIRE, SEAL, RELEASE of every port, a manager that closes, retirement: free inputs of the table in H-J, H-A and H-T; T6, T7 in the same induction as B2r | the table is that of 2 entries, 2 ports (3 ports in `own_table_r2_p3_gw1`) |
| outstanding reads across transitions | T7 (the entry of an outstanding read is not FREE, same generation and range) together with W5 (a read the channel still holds is outstanding in the table) and TA-TF (the tracker does not end a read before its last word is taken) | - |
| read latency | one real port: 1, 2, 4. Real beside abstract: 1 and 4. S3: 1, 2, 4. S2: 1, 2, 4. GF: 1 to 4 | abstract-port harness at latency 2 not run; latency 3 is not a supported configuration (`config/schema.yaml`: 1, 2, 4) |
| backpressure | lane grants, response data and the client's word taking are free; the tracker lags the channel by up to RQ requests (cover reached) | - |
| sizes | 2 requests per channel; 1 lane and a store of 2, and (`rdown_1_port_wide`) 2 lanes, 2 words per cycle, a store of 4; `s2_*_4_lanes`: 4 lanes; 2 entries | the candidate has 4 lanes, 4 requests, a store of 16, 8 entries, 8 banks: NOT checked at those sizes |
| NOT covered here | DATA: that the word delivered is the word of the address (A4 is inductive at latency 1 to 4; the whole-L1 round trip of stage a exists at latency 2 only: obligation C5). The top level `rtl/matrix_subsystem_top.sv` (no formal check). `L1OWNPR = 1`, `L1OWNRB = 1` (not the candidate) | |

## 9. Points the review should test

1. Section 5.4, first bullet: that no statement of P(r) reads a same-cycle signal of the other port's modules. It is a reading of combinational cones.
2. Section 5.3: P-a and P-b (writes) for a real port are derived, not asserted. A future run could assert them in H-A(r); none is authorized now.
3. Section 6, item 2: the counting that yields the pick (tracker count <= acceptances in this opening).
4. Section 7, step 4: "the writer field changes only at ACQUIRE and reset" is a reading of two assignment sites.
5. Section 5.5 and section 8: variants not run; reduced sizes.
6. The identification of S's components with harness instances (the harness wiring of H-J / H-A is a copy of `rtl/l1/l1_top.v`'s; not machine-compared).

## 10. Revisions and records

| what | where |
|---|---|
| RTL (formal statements), harnesses, check declarations of every record cited | commit `c12a9a0` (stage f.3 results); docs/87 section 2 compares every record's file hashes with that commit |
| records | `results/pe1_5f3/formal/` (files in section 3); ledger `results/pe1_5f3/formal/ledger.jsonl`; stage a: `results/pe1_5a/pe1_5a.json` |
| obligation matrix with per-lemma file hashes | docs/82, OB-3; source `spec/pe1_5/proof_obligations.yaml` |
| every assumption with provenance and discharge | docs/88 (M-mem, M-flush, M-wrq, M-own-env, M-absport, M-chreset) |
| the timeout | `results/pe1_5f3/formal/partial_rdown_rdown_2_ports.json` (`rdown_2_ports`: bmc PASS to 10, induction TIMEOUT at 3,600 s) |
| plan, additions, the first runs that were not as planned | docs/86 (additions 4 to 8), docs/87 |
