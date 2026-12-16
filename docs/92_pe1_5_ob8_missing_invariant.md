# 92. PE-1.5 OB-8: end-to-end forward progress. What is proved, and the missing cross-component invariant

> Status: **OB-8 NOT ESTABLISHED** (owner, docs/90 item 2). The missing piece is a SUBSTANTIVE cross-component proof obligation: the alignment of the
> agent's and the L1's word accounting. It is not a CI limit and not merely a solver-capacity limit. **It is a MANDATORY PE-2 INTEGRATION ENTRY GATE: it
> must be discharged before end-to-end progress is relied on in an integrated PE-2 implementation.** The conditional closure of PE-1.5 does not waive it.
> This document states the invariant precisely. It adds no evidence; no solver was run for it. The invariant below is a STATEMENT TO BE PROVED: it has not
> been checked by any run, bounded or inductive, and may need correction when it is.

## 1. The two sides and their accounts

The system-side agent (`rtl/sys/sys_agent.v`) drives one L1 port through the front, the guard and the two channels (`rtl/l1/l1_wr.v`, `l1_rd.v`).
A REFILL writes into the L1 (words come from the external stream); a DRAIN reads from it.

| quantity | agent (registers of `sys_agent.v`) | L1 (registers of `l1_wr.v` / `l1_rd.v`) |
|---|---|---|
| refills authorized (the L1 accepted the write request) and not answered | `wc_all` | - |
| ... of them with their external request granted | `wc_xr` | - |
| ... with all words moved into the L1 | `wc_dt` | - |
| ... acknowledged by the L1 | `wc_ak` | - |
| write requests accepted and not acknowledged | - | `wc` |
| words of the data-phase head still to move | `w_rem` | - |
| lengths of the refills in flight | `wn[]` (order: `w_rs` to `w_tl`) | `qn[]` (order: `qh` to `qt`) |
| words the accepted requests still expect from the stream | - | `exw` |
| words received and not yet on a lane; words on lanes; words not yet written per request | - | `fc`; `l_v`; `q_rem[]` |
| drains authorized and not answered; with external request; with all words taken | `rc_all`; `rc_xr`; `rc_dt` | - |
| read requests accepted whose last word is not taken | - | `rc` |
| words of the data-phase head drain still to take | `r_rem`, lengths `rn[]` | stream positions (`hs`, `c_s`), queue `qn[]`, the request on the lanes |
| credits held (external requests granted, data not complete) | `crw`, `crr` | none: the L1 has no credit state |
| identity of an operation | tag (`wt[]`, `rt[]`), sent as `wq_id`; epoch `p_epoch` echoed as `wq_epoch` | `qi[]`, `qe[]`; the guard's table of outstanding identifiers; acknowledgment `k_id`, `k_epoch` |

**Events, and that each is ONE handshake seen by both sides in the same cycle:**

| event | agent | L1 |
|---|---|---|
| write request accepted | `w_auth = wq_valid && wq_ready && !wq_err`: `wc_all + 1` | front `wr_acc`; guard passes; channel `acc`: `wc + 1`, `exw + wq_words`; table write count + 1 |
| write request refused (guard code or ownership code) | `w_fire && wq_err`: a refusal response is held; nothing in flight | nothing enters the channel or the table |
| a refill word moves | `xi_take` words: `w_rem - xi_take` (`xi_take = min(eg_take, eg_count)`) | `et = eg_take` words into the receive FIFO: `exw - et`, `fc + et` |
| a refill's last word moves | `w_last`: `wc_dt + 1`, a credit returned (`crw - 1`) | (no event of its own: `exw` reaches the next request's words) |
| acknowledgment | `w_ack = k_valid && (wc_ak != wc_dt)`: `wc_ak + 1` | `k_valid`: `wc - 1`; table write count - 1 |
| refill answered to software (retirement) | `w_resp`: `wc_all - 1` and the stage counts | none |
| read request accepted | `r_auth`: `rc_all + 1` | front `rd_acc`; channel `acc_q`: `rc + 1`; tracker and table read count + 1 |
| a drain word is taken | `ig_take` words: `r_rem - ig_take` (`ig_take = min(xo_take, xo_count)`) | `tk` words leave the store; `rc - 1` per last word; the tracker ends the request, table read count - 1 |
| drain answered | `r_resp`: `rc_all - 1` | none |
| external request granted | `x_fire`: `wc_xr + 1` or `rc_xr + 1`; a credit taken | none |

## 2. The missing invariant (W-ALIGN, R-ALIGN), to be proved

For the agent's port, in every cycle in which the port is open and the agent is not in its abort sweep (`p_open && !ab`):

**W-ALIGN (refills / writes)**

- W1 (operations). `l1_wr.wc = wc_all - wc_ak`: the L1's outstanding write requests are exactly the agent's refills in flight that are not acknowledged.
- W2 (order and identity). The i-th outstanding request of the channel (from `qh`) is the i-th not-acknowledged refill of the agent (from its
  acknowledgment pointer): equal length (`qn = wn`), identifier equal to the refill's tag (`qi = wt`), epoch the port's.
- W3 (words). `l1_wr.exw = w_rem + (sum of wn over the refills in flight whose data phase has not started)`, where `w_rem` is taken as 0 if no refill is
  in its data phase: the words the L1 still expects are exactly the words the agent has still to move. In particular:
  - W3a. `eg_count != 0` implies `exw != 0`: **the agent offers a word only while the L1 expects one** (the premise "expected" of the service lemma V1);
  - W3b. a refill has all its words moved (`wc_ak != wc_dt`) exactly if the channel's oldest request has received all its words (the premise of the
    service lemma V2, `v_cmp`).
- W4 (acknowledgment). `k_valid` implies `wc_ak != wc_dt`, and its `k_id` is the tag of the agent's oldest not-acknowledged refill: an acknowledgment is
  never dropped or attributed to another operation.

**R-ALIGN (drains / reads)**

- R1. `l1_rd.rc = rc_all - rc_dt`: the L1's reads whose last word is not taken are the agent's drains whose data phase is not complete.
- R2. The channel's live requests (on the lanes, then queued), and before them the requests whose words are in the store or in flight, are the agent's
  drains with data not complete, in order, with equal lengths.
- R3. The words of the L1's stream not yet taken that belong to accepted requests = `r_rem` + the lengths of the drains whose data phase has not started.
  In particular the word at the head of the stream belongs to the agent's data-phase-head drain (premise of the service lemma V3 as the agent uses it).

**Credits.** A credit is the agent's alone: taken at the external request's grant, returned at the last word of the data phase (`crw = wc_xr - wc_dt`,
`crr = rc_xr - rc_dt`: PROVED in the agent, A-safety). What is missing is its relation to the L1: nothing proved says that the words a refill's credit
stands for fit the L1's receive FIFO or are expected by it; with W3 the first is not needed (the FIFO back-pressures by `eg_take`) and the second follows.

**Reset, flush, backpressure.**

- Backpressure does not disturb the invariant: a word moves in a cycle only as one handshake, counted on both sides in that cycle (`xi_take = et`); if the
  L1 takes nothing (`eg_take = 0`: FIFO full) or the external side offers nothing, neither side counts.
- Port flush and L1 reset: the L1 empties its channels at the START of a flush; the agent learns of it at `fl_done` (an L1 reset it did not ask for:
  `l1rst`) or starts it itself (a FLUSH operation), and enters the abort sweep `ab`, in which it answers every operation in flight as aborted. Between the
  L1's flush and the agent's sweep the two accounts DIFFER (the L1's are zero, the agent's are not). The invariant must therefore be stated for
  `p_open && !ab` and needs a second, weaker statement for the window: the agent offers no request and moves no word once the port is not open (to be
  proved: `wq_valid`, `rq_valid` need `p_open`; `eg_count`, `xo_count` in that window), and the port does not open again before the sweep is done
  (`sweep_done` needs `fl_done`; the agent's `fl_req` holds the guard closed). Both sides then restart from zero.
- A request refused in the cycle of a SEAL's linearization or by an ownership code is an ANSWER, counted on neither side as in flight.

**Retirement.** `w_resp` / `r_resp` remove an operation from the agent's tables only after the L1 has finished with it (acknowledged; last word taken) or
during an abort. To be proved as part of W1 / R1: no operation is retired while the L1 still holds it, outside an abort.

## 3. What IS machine-checked, and exactly where the composition is incomplete

| layer | inductive result (docs/87: groups `progd`, `l1svc`, `lane`) | named assumptions |
|---|---|---|
| agent | the oldest refill in flight is answered within (D + 2)(NM + 8) + D + 1 cycles, the oldest drain within (D + 2)(NM + 7) + D + 1 (D = 1, 2, 4 checked) | X-req(D), S-take(D), L-ack(D), W-move(D), R-move(D); port open; no FLUSH operation; lengths 1 to NM; L-zero |
| L1 channels | V1 an offered, EXPECTED word is taken within G + 1 cycles; V2 a request that HAS ALL ITS WORDS is acknowledged within (G + 2) WF + G + 1; V3 the next word of an OUTSTANDING read is in the store within G + latency + 2 (G = 1, 3, 7 checked) | L-grant(G); no zero-word request; the memory's response |
| lane grants | a write lane request is granted within NLW x NC - 1 cycles, a read lane request within NC - 1 | none |
| agent safety (unconditional) | A1 to A5: credit and operation conservation, one response per operation | none |

| join | what it needs | state |
|---|---|---|
| lane -> L1 service: L-grant(G) | the wait counter of the lane harness is the wait counter of the service lemmas (both: consecutive cycles a lane asks without a grant) | identity BY READING; not one model |
| L1 service -> agent: W-move(D) from V1 | **W3a** (offered implies expected); and that the external stream holds its offer until served | **W3a NOT PROVED**; external persistence is an assumption about the external side |
| L1 service -> agent: L-ack(D) from V2 | **W3b** (the agent's "all words moved" is the channel's "has all its words"), **W1, W2, W4** (the acknowledgment is the agent's oldest refill's) | **NOT PROVED** |
| L1 service -> agent: R-move(D) from V3 | **R1 to R3**; that software / the external side takes offered words within its bound | **NOT PROVED**; the taking is an assumption about the external side |
| request handshake of a NEW operation | the channels' ready depends on their outstanding limits, i.e. on the same service; `wq_ready` / `rq_ready` bounded by V2 / V3 through W1 / R1 | **NOT PROVED**; not even stated as a lemma |
| operations behind the oldest; control operations | position in the queue times the bound; lemma G5 and the control arbiter's bound | written only |

So the composition is incomplete at exactly one kind of place: wherever a statement about the AGENT's stage of an operation must be turned into a
statement about the L1's stage of the same operation, or back. Each layer is proved on its own side of that line.

## 4. What discharging it would take (for the PE-2 entry gate; nothing of this is authorized now)

- A model containing the agent, the front, the guard and the two channels of one port (the interconnect abstracted by L-grant(G), the table abstracted
  or real), with W-ALIGN and R-ALIGN asserted as inductive invariants, the flush / abort window treated as in section 2. The agent's and the channels'
  own invariants (A1 to A5; F3 to F5 of the write channel; the reservation invariant of the read channel) are available as parts of that induction.
- With them in one model: the service lemmas' premises become assertions about the agent's signals, and the agent's bounded-service assumptions L-ack,
  W-move (L1 half), R-move (L1 half) become asserted consequences instead of assumptions.
- Closure evidence required: those invariants INDUCTIVE (or an accepted compositional equivalent, reviewed as docs/91 is to be); the end-to-end bound
  then stated with only external assumptions (X-req, S-take, the external halves of the moves, L-open, S-noflush, A-len) and the arbiter layer.
- Risk if it is relied on without this: a mismatch of the two accounts would not be a SAFETY failure of the L1 (ownership, write order and conservation
  are proved on each side without it) but could be a hang or a lost acknowledgment at integration: an operation that the agent waits for and the L1 does
  not hold, or the reverse. The integrated simulations of stages e to f.2 (59 runs at 64 x 64 for the candidate, every content check passing, every
  operation answered) show no such case; they are not a proof.
