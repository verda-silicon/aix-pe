# 40. The closed DMA path: DMA-IN source controller, read-out guard, link controller (PE-1.4 closure)

> Status: EXPERIMENTAL, part of the PE-1.4 closure (docs/37 package M1, with the PE side of M2 and M3). Contract: docs/39. Selected by
> `DMAC = 1` with `L1CV = 2`; the defaults leave the subsystem as it was at the tag `pe1_4-initial`. Nothing here selects an
> organisation, a width or a size. What is verified, and how far, is in docs/36 and in the closure log of docs/37; this document
> describes the hardware. (The original plan names this deliverable `docs/32_dma_source_controller.md`; that number was taken.)

## What was behavioural and is now hardware

| Step of a transfer into L0 | `pe1_4-initial` | Closed path |
|---|---|---|
| Source address of the L1 read request | harness (`sim/cpp/pe_sim.cpp`) | `rtl/dma/l0_dma_in.v`, from the descriptor |
| The L1 read request (address, words, valid bytes of the last word) | harness, on the top's `l1q_*` | `l0_dma_in`, on port 0 of the L1 |
| Pairing of request and destination descriptor | harness | one record, one table entry: neither exists without the other |
| Which words belong to which descriptor | harness, by counting | the table: descriptors are issued, written and reported in order |
| Identifier of a direction-0 descriptor | none | 8 bits, checked for duplicates among the outstanding ones |
| Refusal of an illegal direction-0 descriptor | none | at acceptance, with a code |
| Completion | pulse `dm_done`, no identifier | outcome channel (ready / valid, identifier, status); `dm_done` kept as the event |
| Partial last word | whole word written | written under the byte mask of the valid bytes |
| A reset of the L1 alone, a reset of the PE alone | not possible (one reset) | link controller and port flush |

The harness now submits descriptors and takes outcomes. What it still decides is which descriptor is eligible and when: that is the
scheduler, and stays behavioural (docs/39 section 4.1, "issuer").

## Blocks

```text
 it_* (descriptor, whole) --> l0_dma_in ---- rq_* -----------------------> L1 port 0, read channel (l1_guard, l1_rd)
 ic_* (outcome)   <---------     |  ^                                              |
                                 |  +---- s_* <-- l0_ingress_sel (candidate C) <-- ingress link
                                 +------ w_* --> L0 write interconnect (byte mask on the last word)

 ot_* (descriptor) --> l0_dma_out_guard --> l0_dma_out (PE-1.3, unchanged) -- h_*, e_* --> L1 port 0, write channel (l1_guard, l1_wr)
 oc_* (outcome)   <---------  ^  completion                      ^ acknowledgment (k_*)

 dma_link: fl_req / fl_done with the port's guard; link_up to both controllers; abort; the local reset of the read-out engine and the ingress buffer
```

| File | What | New state (centre) |
|---|---|---|
| `rtl/dma/l0_dma_in.v` | validation; a table of `DIDQ` descriptors with three regions (finished, issued, queued); the read request of the next queued descriptor; the write lanes of `l0_dma.v` with a mask; outcomes | the table; the lanes as before plus a mask per lane |
| `rtl/dma/l0_dma_out_guard.v` | validation of a read-out descriptor including its L1 destination; the identifiers outstanding; outcomes. The engine behind it is not edited | a table of `DODQ + DOCQ` identifiers |
| `rtl/dma/dma_link.v` | three states (request, release, run); `abort` when the L1 was reset or refused a request a controller had passed | a few flip-flops |
| `rtl/l1/l1_guard.v` | the L1 side: port state, epoch, window, validation (docs/39 sections 2 and 4) | per port: state, epoch, window, the outstanding write identifiers |

## Issue disciplines (plan section 6)

`DIOQ` is the number of descriptors that may be issued to the L1 and not yet written completely.

| `DIOQ` | Behaviour |
|---|---|
| 1 | one descriptor at a time: the read request of the next one is issued when the last word of the one before is granted by its L0 bank |
| 2 and more | pipelined request generation: the next read request is issued while the words of the one before are still arriving; the L1's request queue and reorder store do the rest. Completion and outcomes stay in descriptor order |

First measurement (reduced scale, RTL-SIMULATED; docs/37 closure log): one at a time costs 19 to 27 % of the total cycles on workloads
whose transfers follow each other; two issued are within 6 cycles of the original path, three of which are the flush handshake after
the reset; four change nothing further. `config/pe14c_*.yaml` use 2.

## What a descriptor goes through

1. **Offered** on `it_*`. In that cycle: zero length, L1 alignment, valid bytes of the last word, the L1 run against the port's window
   (33-bit arithmetic on the whole address), a duplicate identifier, the L0 region. If any fails: `it_err` with the lowest code,
   nothing stored (docs/39 clause VA-1).
2. **Accepted** into the table (`DIDQ` entries from acceptance until the outcome is taken).
3. **Issued**: its L1 read request leaves when it is the next queued one, the link is up, and fewer than `DIOQ` are issued.
4. **Written**: the words of the stream are taken into free write lanes, with the L0 address of each word and, for the last word, the
   mask of its valid bytes; a lane holds its word until its bank grants it.
5. **Finished**: in the cycle its last lane is granted (`dm_done`; CP1). Status OK.
6. **Reported** on `ic_*` in acceptance order, when the issuer takes it.

A link abort at any point after 2 ends the descriptor ABORTED unless its last word is granted in that very cycle; lanes not granted
are withdrawn; the words already written stay (docs/39 clauses OR-5, OR-6).

## The link

| Event | What the PE side does |
|---|---|
| PE reset | `fl_req` is high from the reset; the port is flushed by the L1 without anything from the PE; when `fl_done` rises the request is dropped; when it falls the link is up |
| `fl_done` seen while the link is up | the L1 was reset: `abort` in that cycle; the read-out engine and the ingress buffer are reset in the next; the handshake again |
| The L1 refuses a request a controller passed | the two sides disagree about the contract: sticky `lk_error`, an abort in the next cycle |

A defect of the first version of this handshake was found by the protocol scenarios before any result was recorded: the port waited,
after an L1 reset, for the client's request, and a client that had raised and dropped its request while the L1 was still in reset
then waited for ever. The port now leaves that state by itself (docs/39, clause FL-5).

## What is still behavioural or missing here

- The issuer of descriptors (eligibility, residency, order).
- The drivers of L1 ports 1 and above (`sim/models/l1_sys_traffic.sv`, a proxy, with the shim `sim/models/l1_client_open.sv`).
- The epoch on the read stream: there is none; the read stream is safe across resets by the flush (docs/39 section 2.2).
- A descriptor longer than 65,535 words; more than one clock; resets that are not synchronous to the clock (docs/39 clause RS-0).
