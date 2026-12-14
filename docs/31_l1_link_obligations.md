# 31. The L1 side of the link: obligations, as implemented (PE-1.4)

> Status: a statement of what `rtl/l1/` implements and how each point is observed. **Not a frozen contract.** Machine-readable:
> `spec/l1_port.yaml` (version 1). The memory contract versions 1 and 2 (docs/15, docs/25, `spec/memory_contract*.yaml`) are unchanged
> and remain what the PE side implements.

## Why this document exists

The PE-1.3 engines rely on their L1 for things they cannot check: read data in request order with exactly the requested words, one
acknowledgment per write request, in order, not before the data is committed. PE-R0 wrote these down as proposed contract clauses with
two alternatives each (aix-arch `research/pe-r0`, `reports/batch3/L1_DMA_CONTRACT_PROPOSED.md`, status PROPOSED): (a) the L1
guarantees the property and the PE is unchanged; (b) the links gain identifiers, markers or error answers and the PE checks.

PE-1.4 needed an L1 that the unchanged engines can run against, so it implements the (a) alternatives and states them as obligations
on the L1, each with a named check. **That is an implementation, not a selection**: the (b) alternatives stay open, would change both
sides, and no decision record of PE-R0 is accepted or rejected here.

## Obligations and how they are met

<!-- GEN:pe14_obligations -->
| id | proposed clause (PE-R0) | obligation on the L1 | how the RTL meets it | observed by |
|---|---|---|---|---|
| L1-ORD | O-1 (a) | read requests are answered in the order they were accepted, each with its words in address order, with no gap and no foreign word between requests | one request queue per port; a reorder store indexed by stream position, drained in position order | unit scoreboard; formal rd_stream; seeded bugs rd_window_ignored, xbar_response_tag_stage |
| L1-CNT | E-1 (a) | for every accepted read request exactly the requested number of words is delivered, each once | as L1-ORD; a taken place is emptied | link monitor check 0; unit scoreboard; formal rd_stream; seeded bugs rd_one_word_too_many, rd_taken_word_stays |
| L1-ZERO | O-1 (a) (data) | of a last word only the valid bytes are sent; the bytes behind them are zero | masked when the response enters the store | unit scoreboard; formal rd_stream_two_byte_words; seeded bug rd_last_word_bytes |
| L1-ACK | O-3 (a), E-3, I-1, I-3 | every accepted write request is acknowledged exactly once, in acceptance order, with the identifier and the epoch it carried | the acknowledgment comes from the oldest request of the queue only | link monitor check 3; unit scoreboard; formal wr_contract; seeded bug wr_ack_wrong_identifier |
| L1-COMMIT | T-1, T-2 | a write request is acknowledged only after its last word was taken and every word of it is written to its bank; from the cycle of the acknowledgment on, a read request returns the words | a count of unwritten words per request (inductive invariant); the acknowledgment is one cycle after the last bank write | link monitor check 4; unit scoreboard (bank contents at the acknowledgment); formal wr_invariant, wr_contract, top_roundtrip; seeded bug wr_ack_one_word_early |
| L1-ADDR | C-2 | the words of a write request are written to consecutive word addresses from the request's address, a last word under its valid bytes only; two words of one port for one address are written in stream order **Difference from the proposal:** the proposed clause says `in stream order`. The RTL keeps stream order per bank, not over all banks: two words of one request for different banks can be written in either order. Before the acknowledgment nothing is promised about a request's words, so no acknowledged request can show the difference | words go to the lanes in stream order; within a bank the channel's oldest word first | final-image comparison; formal wr_contract, xbar_grants (A3); seeded bugs wr_address_of_word, wr_partial_word_mask, xbar_write_order |
| L1-TAKE | C-3 | a word of the write stream is taken only if it was offered, if an accepted request expects it and if it can be held until it is written | the take is limited by the free places of the receive FIFO and by the words the accepted requests still expect (inductive invariant) | link monitor check 2; formal wr_invariant; seeded bugs wr_fifo_overflow, wr_take_without_request |
| L1-LIMIT | C-4 | each direction of a port states its limit of outstanding requests (the build's and the runtime one) and accepts nothing at the limit | ready is low at min(RQ, cfg_rmax) / min(WQ, cfg_wmax) | link monitor checks 1, 5, 7; formal rd_invariant, wr_invariant, rd_stream; seeded bugs rd_runtime_limit_ignored, wr_runtime_limit_ignored |
| L1-RESET | R-1 | a reset drops every request, word and acknowledgment in flight; what was written to a bank stays; nothing of the time before a reset appears after it | channel state and the interconnect's response registers are reset; the bank contents are not | link monitor check 6; directed reset tests; formal rd_stream_latency_2_resets, wr_contract_resets, top_roundtrip_resets; seeded bug rd_stale_after_reset |
| L1-MEM | MO1, MO2 (contract version 1) | a bank makes at most one read and one write per cycle (1R1W) or one access (1RW); a read returns the word as the granted writes of earlier cycles left it | one arbiter per bank (two for 1R1W); the bank is a macro boundary | formal xbar_grants, xbar_data; seeded bug xbar_single_port_two_accesses |

Open (not decided; what the RTL does today):

| id | proposed clause | subject | today |
|---|---|---|---|
| L1-LAT | T-3, T-4 | no latency bound is promised. Under the arbiter's assumptions (the bank is used whenever somebody asks; a request persists) a lane waits at most clients - 1 cycles with R1 and bound + clients - 1 with R3; R0 and R2 give no bound to every client | the measured distributions per configuration are in results/pe1_4/screening.csv |
| L1-ILL | D-4, C-2 (illegal address) | a request with no words, with an address that is not a multiple of the word size, or that leaves the capacity | it raises a sticky flag per port (st_illegal) and is served with the address wrapped (a read with no words is ignored; a write with no words is acknowledged in its turn). No error answer exists |
| L1-PORTS | - | ordering between ports | the order of the bank grants. A client that needs a read after another port's write waits for that write's acknowledgment |
| L1-ID | I-2, O-1 (b), E-1 (b) | an identifier, a length echo or a last-word marker on the read stream | none: the read stream carries words only (the (a) alternatives) |
| L1-ERR | D-3 | integrity of the data on the links or in the banks | none |
<!-- /GEN -->

## The monitor

`rtl/interfaces/l1_link_monitor.sv` (simulation and formal only) watches one port from outside and checks what the link alone shows:

| Check | Obligation | Violation |
|---|---|---|
| 0 | L1-CNT | the read stream offers more words than the accepted read requests still owe |
| 1 | L1-LIMIT | more read requests outstanding than the stated limit |
| 2 | L1-TAKE | a word taken that was not offered, or that no accepted write request expects |
| 3 | L1-ACK | an acknowledgment with nothing outstanding, or with another identifier or epoch than the oldest request's |
| 4 | L1-COMMIT (the part a link shows) | an acknowledgment before the last word of the oldest request was taken |
| 5 | L1-LIMIT | more write requests outstanding than the stated limit |
| 6 | L1-RESET | a ready, an offered word, a taken word or an acknowledgment during a reset |
| 7 | L1-LIMIT | a request accepted at the limit |

It is on port 0 in every simulation build of the top with the L1 RTL (reported as `PROTO3`, part of pass / fail), on every port in the
unit bench, and under FORMAL its checks are assertions (docs/32). Data and order of the read stream, and "committed means readable",
are not visible on the link alone: the benches and the formal harnesses check them against a memory they know.

## What a client must do

Hold its read data consumer and its write data producer to the count / take rules; issue only legal requests (the L1 flags the
others, it does not refuse them); give every write request an identifier that it can tell from those still outstanding; take every
acknowledgment in its cycle; and order its own conflicting requests: a read of words it is writing waits for the acknowledgment.
Between ports the same holds through whatever tells one client that the other's write was acknowledged; the L1 gives no cross-port
order of its own.

## Open

The open items of the table above; and from the proposal, unchanged by PE-1.4: a latency bound or a watchdog (T-3, T-4, R-2);
recovery other than reset (R-2 to R-4); the conflict of release by source with re-issue after a reset (R-3); the form of a violation
report (D-2); who owns the epoch (I-3). The L1 RTL takes no position on any of them.
