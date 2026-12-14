# 39. L1 port contract version 2 and DMA contract version 3: reset, identity, validation, errors, ordering

> Status: CONTRACT of the PE-1.4 closure, written before its RTL (docs/38 section 11, step 3). It implements the owner's decisions D2
> to D6. Machine-readable: `spec/l1_port_v2.yaml`, `spec/memory_contract_v3.yaml`. **Versions are additive**: L1 port version 1
> (docs/31) and memory contract versions 1 and 2 (docs/15, docs/25) stay valid and stay selectable (`CV = 1`, `DMAC = 0`, the
> defaults), so every earlier result is reproducible. Nothing here freezes a capacity, an organisation, a width or a policy.
> A clause is implemented only when docs/36 says so with evidence; until then this document is a specification.

## 1. Terms

| Term | Meaning |
|---|---|
| port | one L1 port: a read channel and a write channel (docs/30). Port 0 is the PE's |
| client | whatever drives a port. For port 0: the PE's DMA controllers |
| transaction | one accepted read request or one accepted write request of a port; on the PE side, one accepted descriptor |
| committed | a word is written to its L1 bank (direction 1) or its L0 bank (direction 0) |
| open / closed | state of a port: only an open port accepts requests and moves data |
| flush | the handshake by which a port is brought to "nothing of this port is in flight" |

## 2. Reset domains (D2)

Three things can be reset or flushed independently. All are synchronous to the one clock: a reset is asserted and released at a
clock edge (reset synchronizers are outside this repository; this is an interface assumption, clause RS-0, and is modelled as such
in every bench and proof).

| Event | What it clears | What it must not disturb |
|---|---|---|
| **PE reset** (`rst_n` of the subsystem) | every engine and controller of the PE; the PE's side of port 0 | the L1's banks; the other ports; committed words anywhere |
| **L1 reset** (`l1_rst_n`) | every channel of every port, the interconnect's response pipeline and arbiters, every port's state | the banks' contents (never reset); the PE's matrix engine, L0 and schedule state |
| **Port flush** (`fl_req` / `fl_done` of one port) | that port's two channels: queued requests, the request on the lanes, the reorder store, the receive FIFO, write lanes not yet granted, pending acknowledgments | every other port, the banks, the arbiters' fairness state |

### 2.1 Port states and the flush handshake

```text
                 fl_req = 1                      nothing in flight                 fl_req = 0
      OPEN  ------------------->  FLUSHING  ----------------------->  CLOSED  ------------------->  OPEN
   fl_done = 0                   fl_done = 0     (at most RLAT + 1 cycles)   fl_done = 1         epoch + 1, window latched
                                                                              ^
      L1 reset --> HELD (fl_done = 1; one cycle) -----------------------------+
```

| Clause | Rule |
|---|---|
| FL-1 | A port accepts requests, offers read words, takes write words and acknowledges only while OPEN. In every other state `rq_ready = wq_ready = 0`, `ig_count = 0`, `eg_take = 0`, `k_valid = 0` |
| FL-2 | On `fl_req` an OPEN port enters FLUSHING in the next cycle. It drops its queued requests and the request on its lanes, asks for no further bank access, discards every response of a read granted before, empties the reorder store and the receive FIFO, and withdraws every write lane that is not granted. A write lane granted in a cycle is committed in that cycle and stays committed (clause OR-5) |
| FL-3 | The port is CLOSED, and `fl_done = 1`, when no response of this port can still return: at most RLAT + 1 cycles after `fl_req` was sampled. **This bound is unconditional**: it needs no service from the client, the other ports or the arbiters, because the memory never back-pressures a response and a cancelled lane waits for nobody. That is the forward-progress statement of the flush (verified as a bounded response property, docs/36) |
| FL-4 | A CLOSED port opens in the cycle after it samples `fl_req = 0`. At that transition its epoch is incremented (modulo 2^EPW) and its address window is latched from the configuration inputs |
| FL-5 | During an L1 reset, and for at least two cycles after it (HELD, then CLOSED), every port shows `fl_done = 1`. A client therefore cannot miss an L1 reset: it samples `fl_done = 1` without having asked for it, and must then treat everything it had outstanding as cancelled (section 2.4). The port opens as any CLOSED port does, when it samples `fl_req = 0`. (First version of this clause: the port waited in HELD for `fl_req = 1`. That deadlocks against a client that raised and dropped `fl_req` while the L1 was still in reset; the protocol scenarios of the closure found it, and the clause and the RTL were corrected before any result was recorded) |
| FL-6 | The client holds `fl_req = 1` from the first cycle of its own reset. It issues no request and offers no word until it has seen `fl_done = 1`, dropped `fl_req`, and seen `fl_done = 0`. (D2: no new transaction before the flush has completed) |
| FL-7 | While a client is in reset its inputs to the L1 are zero except `fl_req = 1`. The L1 needs nothing else from it: no response has to be consumed and no acknowledgment taken for the flush to complete (D2: recovery does not depend on the resetting client) |
| FL-8 | A flush of one port changes nothing that another port can observe except bank grants becoming available earlier |
| FL-9 | The window of a port (clause VA-3) is sampled only at FL-4. Reconfiguration therefore happens only on a quiescent port |

### 2.2 Why a stale transaction cannot be taken for a new one

After FL-3 nothing that the port accepted before the flush exists anywhere in the L1: not in a queue, not on a lane, not in the
response pipeline, not in a store. After FL-6 the client has no state of the time before either (it was reset, or it aborted: section
2.4). So no old response, word or acknowledgment can reach the client after the port opens, **whatever the identifiers and whatever
the epoch**. Identifier reuse and epoch wraparound are safe for that reason and not because of any width.

The epoch is a second, independent check: it is owned by the L1 port (the surviving side of a PE reset), presented as `p_epoch`, and

| Clause | Rule |
|---|---|
| EP-1 | a write request whose `wq_epoch` differs from `p_epoch` is refused (clause VA-2, code EPOCH) |
| EP-2 | an acknowledgment carries the epoch of its request; the PE completes nothing on an acknowledgment of another epoch (EP1 of contract version 2, unchanged) |
| EP-3 | the PE takes its epoch from `p_epoch` in hardware; no configuration input and no software owns it |

With the flush in place EP-1 and EP-2 can never fire in a legal system. They are kept as detectors; the seeded bugs that break the
flush are the ones they must catch, and the proof obligation "wraparound is unsafe without the quiescence assumption" (plan section
13.6) is discharged by a counterexample with the flush removed.

### 2.3 Identity

| Clause | Rule |
|---|---|
| ID-1 | Every descriptor of both directions carries an identifier (IDW bits, 8 here). Direction 0 gains one (it had none) |
| ID-2 | The identifiers of the outstanding descriptors of one direction are distinct. The DMA controller refuses a descriptor whose identifier equals an outstanding one (code DUPID). "Outstanding": accepted and its terminal outcome not yet delivered |
| ID-3 | The L1 refuses a write request whose identifier equals that of a write request of the same port that is accepted and not acknowledged (code DUPID) |
| ID-4 | The read stream carries no identifier (alternative (a), unchanged). Its association with read requests is by order and count; it is safe across resets by FL-3 and FL-6, not by identity |

### 2.4 The PE when the L1 is reset (a surviving PE)

The PE's link controller sees `fl_done = 1` on port 0 while it is running. It then, in one cycle (**link abort**):

| Clause | Rule |
|---|---|
| AB-1 | gives every outstanding descriptor of both directions the terminal outcome ABORTED (section 3) |
| AB-2 | clears the DMA-IN controller and write engine, the ingress buffer, the read-out engine and its guard. Write lanes of DMA-IN that are not granted are withdrawn; L0 words already committed stay (OR-5). L0 read responses still in flight for the read-out engine are not taken (RS2 of contract version 2) |
| AB-3 | performs the handshake of FL-6 and only then issues again |
| AB-4 | does not disturb the matrix engine, L0 contents, the result path or the schedule state. What the issuer does with an ABORTED descriptor (issue it again, or not) is the issuer's |

A refusal by the L1 of a request the PE's own controllers passed (`rq_err` or `wq_err` on port 0) means the two sides disagree about
the contract; it is treated as a link error: sticky `lk_err`, and a link abort. No descriptor is left waiting.

## 3. Terminal outcomes (D2, D4)

Every **accepted** descriptor ends in exactly one outcome, delivered on the outcome channel of its direction (`valid / ready`,
identifier, status), in acceptance order.

| Status | Meaning | Memory effect |
|---|---|---|
| OK | completed: every destination write is committed (CP1) | all of it |
| ABORTED | cancelled by a link abort (the L1 was reset, or a link error) | the words committed before the abort stay; the others keep their old contents (OR-5, OR-6) |
| REFUSED-LATE | the L1 refused the request although the controller had passed the descriptor (link error) | none |

A descriptor that is **refused at acceptance** (`*_err` in the cycle of `valid && ready`, with a code) is not accepted: it has no
outcome on the outcome channel, moves nothing and reserves nothing. Its refusal is its explicit outcome.

**When the issuer itself is reset** (a PE reset): the issuer has no record of its descriptors and expects no outcome. The
transactions it had in the L1 are cancelled by the flush and are accounted for on the surviving side: the port counts the read
requests and the write requests it cancels (`fl_cancel_rd`, `fl_cancel_wr`, observation). The conservation relation of every port is

`accepted = completed + live + cancelled by a flush`, and at a refusal nothing is accepted.

## 4. Validation and refusal (D4, D6)

### 4.1 Who checks what

| Case (plan section 3.2) | Issuer (scheduler; behavioural here) | DMA controller (PE) | L1 port |
|---|---|---|---|
| L1 alignment | must not send | refuses, code ALIGN | refuses, code ALIGN |
| Address overflow, capacity boundary, window | must not send | refuses, code RANGE (it holds a copy of its port's window) | refuses, code RANGE |
| Zero length | must not send | refuses, code ZERO | refuses, code ZERO |
| Illegal L0 bank region, run leaves L0 | must not send | refuses, code REGION | - (the L1 does not see L0) |
| Partial final word: more valid bytes than a word; not a multiple of the mask granule | must not send | refuses, code LAST | refuses, code LAST |
| Duplicate outstanding identifier | must not send | refuses, code DUPID (ID-2) | refuses a write request, code DUPID (ID-3) |
| Wrong epoch | - | cannot occur (EP-3) | refuses a write request, code EPOCH |
| Refusal against execution-time error | - | every check above is at acceptance | every check above is at acceptance |

The issuer's obligations remain; the hardware no longer relies on them for memory safety.

### 4.2 Rules

| Clause | Rule |
|---|---|
| VA-1 | A request (L1) or descriptor (DMA) is checked in the cycle it is offered. If it is not legal, `*_err` is high with `valid && ready`, with a code, and the request is **refused**: it enters no queue, causes no bank access, changes no address, modifies no memory, reserves nothing, is never acknowledged or completed, and no word of the stream is expected for it |
| VA-2 | Codes: 1 ZERO, 2 ALIGN, 3 LAST, 4 RANGE, 5 DUPID, 6 EPOCH, 7 REGION. If several apply the lowest is reported |
| VA-3 | Window of a port: word addresses `[w_lo, w_hi)`, latched at FL-4 from `cfg_wlo`, `cfg_whi`. If `cfg_whi` exceeds the capacity it is latched as the capacity; if `cfg_wlo >= cfg_whi` the window is empty and every request is refused. Windows of different ports may overlap; nothing is implied about ownership (D6) |
| VA-4 | Range arithmetic is overflow-safe: the first word address is the full 32-bit byte address shifted, the end is that plus the 16-bit word count in 33 bits, and both are compared with the window **before** any truncation to the address width. No address is ever wrapped |
| VA-5 | A refused write request has no words. The client does not offer words for it. (A client that does finds them not taken while no accepted request expects them: clause C-3 of version 1) |
| VA-6 | A refusal is counted per port and per code (observation) and sets the sticky flag `st_illegal`, which stays as a diagnostic |
| VA-7 | The PE's controllers validate with the same rules and the same window, so port 0 never receives an illegal request from them; if it does, section 2.4 applies |
| VA-8 | Not in scope: execution-time errors that are not properties of a request (data integrity on the links or in the banks, a failing memory). They are not detected (docs/31, L1-ERR, unchanged) |

### 4.3 Credits and reservations

Every resource that an accepted request or descriptor occupies has one event that takes it and one that returns it. "Premature credit
return" means the return before its event; a refusal takes none (clause VA-1).

| Resource | Capacity | Taken | Returned |
|---|---|---|---|
| read request of an L1 port | `RQ`, runtime `cfg_rmax` | the request is accepted | its last word is taken from the read stream |
| place in the reorder store of a read channel | `RB` | the bank grants the word's read | the word is taken from the stream |
| write request of an L1 port | `WQ`, runtime `cfg_wmax` | the request is accepted | its acknowledgment |
| place in the receive FIFO of a write channel | `WF` | a word is taken from the write stream | the word goes to a write lane |
| identifier entry of a port guard | `WQ` | a write request is accepted | its acknowledgment |
| table entry of the DMA-IN controller | `DIDQ` | the descriptor is accepted | its outcome is taken |
| issue slot of the DMA-IN controller | `DIOQ` | its L1 read request is accepted | its last L0 word is granted |
| table entry of the read-out guard | `DODQ + DOCQ` | the descriptor is accepted | its outcome is taken |

A flush returns every resource of its port at once (clause FL-2); a link abort returns the issue slots, and the table entries when
the ABORTED outcomes are taken.

## 5. Ordering and visibility (D3)

| Clause | Rule |
|---|---|
| OR-1 | The words of a write request are committed to consecutive word addresses from its address. Words for **different banks may be committed in any order**; no global stream-order commit exists |
| OR-2 | Within one bank, the words of one port are committed in stream order. Two writes of one port to one address therefore take effect in the order they were sent |
| OR-3 | **Physical visibility is per word**: from the cycle after a word's bank write, any read of that address granted by the bank returns it, on any port. Nothing makes a committed word invisible before the acknowledgment |
| OR-4 | **Permission is per descriptor**: descriptor completion (direction 1: the acknowledgment; direction 0: the last L0 commit) guarantees that all required destination writes are committed. A dependent consumer is released by completion and by nothing earlier in this phase (CP1, MO5) |
| OR-5 | A descriptor is not an atomic memory transaction. A reset or a flush during it preserves every committed word and cancels every uncommitted one. Each word of its range then holds either its old or its new contents, whole (a partial last word: its old bytes outside the valid bytes, and inside them either all old or all new) |
| OR-6 | The destination range of an interrupted descriptor is **not undefined**. It is unspecified only in **which** of its words were committed; nothing outside the range is touched |
| OR-7 | A consumer must not read an incomplete destination in violation of the ownership and dependency contract (MO5, MO6). The hardware does not prevent it; OR-3 says what it would see |
| OR-8 | Between ports there is no order beyond the order of the bank grants (L1-PORTS, unchanged). Same address, same cycle: a 1R1W bank returns the old word to the read; two writes cannot be granted to one bank in one cycle |
| OR-9 | Read requests of a port are answered in acceptance order, each with exactly its words in address order (L1-ORD, L1-CNT, unchanged) |

Partial dependency release, progress tokens and sub-descriptor completion are not part of this contract.

## 6. Partial final words (D5)

| Clause | Rule |
|---|---|
| PW-1 | A descriptor of either direction names the valid bytes of its last word (`last`, 0 = all), a multiple of the mask granule |
| PW-2 | Direction 1 (unchanged): the L1 writes the last word under its valid bytes only |
| PW-3 | Direction 0: the L1 sends the last word with the bytes beyond the valid ones zero (L1-ZERO); **the DMA-IN write engine writes it to L0 under the byte mask of the valid bytes, so the L0 bytes outside the transfer keep their contents** |
| PW-4 | With the engines of contract versions 1 and 2 (`DMAC = 0`) direction 0 writes whole words, as before |

## 7. The DMA-IN transaction (direction 0) in version 3

One descriptor record, one port, one controller (`rtl/dma/l0_dma_in.v`; docs/40 when built):

```text
 descriptor --> validate --> queue --> L1 read request (address, words, last) --> [L1 read channel: reservation, ordered delivery]
 (it_*, id)     refuse ^                 issued only while the link is up              |
                                                                                        v
 outcome <-- last L0 commit <-- write lanes (mask on the last word) <-- ingress buffer (candidate C) <-- ingress link
 (id, status)
```

| Clause | Rule |
|---|---|
| IN-1 | The source address, the read request and the destination writes all derive from the one accepted record. The harness submits descriptors and nothing else |
| IN-2 | Read requests are issued in descriptor order; at most `OQ` descriptors are issued and not completed (`OQ = 1`: one descriptor at a time; larger: pipelined request generation), and never more than the L1 accepts |
| IN-3 | The words of the stream are assigned to the issued descriptors in order, by count; a descriptor completes in the cycle of its last L0 grant, never earlier, and completions are in descriptor order |
| IN-4 | Storage between the L1 read issue and the L0 commit is accounted for as one invariant: words issued and not committed = words in the L1 (owed) + words on the link and in the ingress buffer + words on write lanes, each bounded by its capacity |
| IN-5 | No write outside the descriptor's L0 region; bytes of the last word outside the valid bytes preserved (PW-3) |

## 8. Compatibility

| | Version 1 / 2 path | Version 3 path |
|---|---|---|
| Selected by | `L1CV = 1`, `DMAC = 0` (defaults) | `L1CV = 2`, `DMAC = 1` |
| L1 read request of port 0 | driven by the harness (`l1q_*`) | driven by `l0_dma_in` |
| DMA-IN write engine | `l0_dma.v` (imported, untouched) | `l0_dma_in.v` |
| Illegal request at the L1 | flagged and served with the address wrapped | refused |
| Resets | one | PE and L1 apart; port flush |
| Epoch | `cfg_epoch` input | `p_epoch` of the port |

The version 1 / 2 path is kept only so that the results of PE-1.3 and of `8e431be` stay reproducible. It is the path the owner
classified FAIL; it is not a supported configuration of the closed subsystem.

## 9. What this contract does not give

A latency bound for a request (L1-LAT, unchanged: only the arbiter's local wait bounds under their assumptions). Any order between
ports. Region ownership, release events or dependency enforcement (PE-1.5). Detection of data errors. Protection against a client
that violates FL-6 or the count / take rules: the link monitor reports it in simulation.
