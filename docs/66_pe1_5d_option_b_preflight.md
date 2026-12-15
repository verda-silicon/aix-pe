# 66. PE-1.5d step D1: Option B preflight and interface analysis

> Status: ANALYSIS of the RTL of the tag `pe1_4-closure` (unchanged at the time of writing), made before any stage-d RTL change, as docs/65
> section 2 requires. It reads the files named; it runs nothing. **Result: the gate is passed. Option B is feasible without a new interface, without a
> change of the L0-facing protocol and without a new resource-dependency cycle; the no-side-effect DENIED can be given. One engine needs a variant
> (the read-out engine); the other needs a status code.** The cost of the engine variant is to be measured in step D4.

## 1. Files read

`rtl/dma/l0_dma_in.v` (DMA-IN source controller and write engine), `rtl/dma/l0_dma_out.v` (read-out engine, PE-1.3), `rtl/dma/l0_dma_out_guard.v`,
`rtl/dma/dma_link.v`, `rtl/l1/l1_guard.v`, `rtl/l1/l1_top.v`, `rtl/l1/l1_rd.v`, `rtl/l1/l1_wr.v` (interfaces), `rtl/matrix_subsystem_top.sv` (the wiring
of port 0). One descriptor of either direction becomes exactly one L1 request: `l0_dma_in.v` presents `rq_*` once per table entry (`issue`); `l0_dma_out.v`
presents `h_*` once per started descriptor (`hv`).

## 2. The seven boundaries, direction 0 (DMA-IN: L1 to L0)

| boundary | what the RTL does today | under Option B |
|---|---|---|
| 1 descriptor admission | `t_valid && t_ready`: checked in that cycle (ZERO, ALIGN, LAST, RANGE against the window, DUPID, REGION); refused with a code, or stored in a table of DQ entries in acceptance order | unchanged; the token is stored with the record |
| 2 L1 request acceptance or refusal | `rq_valid` for the oldest queued entry while fewer than OQ are issued; the L1 port guard answers in the same cycle (`rq_ready`, `rq_err`). On `rq_err` the entry gets status 2 (REFUSED-LATE), `lk_err` is raised, the link aborts | **the request carries the token; the guard's ownership refusal (codes OWNER, STATE, TOKEN, BOUNDS) gives the entry the status DENIED and raises NO link error.** A refusal with a code of docs/39 stays a protocol error |
| 3 source-read issuance and data capture | the source is the L1: its read channel issues bank reads only for an ACCEPTED request, and sends exactly that request's words | unchanged: no L1 read before authorization |
| 4 source release | none in this direction: the L1 source is not released by a transfer | - |
| 5 destination commit | words are taken from the ingress buffer only for the entry being written (`act`), which is always an issued and not refused entry; a refused entry is skipped (`skip`) without `act` | unchanged: `skip` already finishes one entry without touching the others; it is used for DENIED |
| 6 terminal outcome | `c_*`, one per accepted descriptor, in acceptance order: OK at the last L0 grant, ABORTED at a link abort, REFUSED-LATE | plus DENIED (status 3); the 2-bit status field has the room |
| 7 reset and flush | a link abort (`lkab`) ends every unfinished entry ABORTED, withdraws ungranted lanes, keeps what was granted (OR-5); a PE reset clears the controller and port 0 is flushed by the handshake | unchanged. An L1 reset with the PE surviving: `fl_done` seen in RUN, link abort, every descriptor ABORTED, the table (the token-bearing request source) emptied |

**Finding for direction 0: no side effect precedes authorization today.** The words that reach the L0 are the words of an accepted L1 request. The
change is a classification of the refusal code and one more status. No speculative work exists.

## 3. The seven boundaries, direction 1 (DMA-OUT: L0 to L1)

| boundary | what the RTL does today | consequence |
|---|---|---|
| 1 descriptor admission | the guard checks (the engine's checks, plus ALIGN, RANGE, LAST granule, DUPID) and hands the descriptor to the engine's queue of DQ entries | unchanged; the token and the seal flag are stored |
| 2 L1 request | **at `start` the engine does three things in ONE cycle: it presents the L1 write request (`hv`), it enters the descriptor into its table of started descriptors (`ci`, `ce`, `spos`), and it begins the source reads (`act`).** `h_ready` is not waited for. A refusal (`p0_wq_err`) is a link error today: the whole engine is cleared by the link's local reset | the request is not an authorization boundary today |
| 3 source-read issuance and capture | read lanes are issued from `start` on; granted reads return into the response store; the words appear on the egress stream (`e_count`) | the L1 takes stream words only for an accepted request (docs/31 C-3), so no word reaches the L1 before acceptance; but the engine has read and stored them |
| 4 source release | **`sr_valid` = the last read of the descriptor was granted (`done_iss`). It does not depend on `h_ready`.** | **today the source of a descriptor CAN be released before its L1 request is accepted**, whenever the L1's write channel is at its outstanding limit for longer than the reads take. Under a refusal that would be a side effect before authorization |
| 5 destination commit | the L1's write channel, for accepted requests only | no commit before authorization |
| 6 terminal outcome | completion `d_valid` when the acknowledgment of the oldest started descriptor arrives and its words have left; the guard reports OK or ABORTED in order | no path for a single refused descriptor: only the link abort |
| 7 reset and flush | PE reset or link abort: the engine is cleared by `lrst_n`; responses in flight are not taken (RS2); the guard ends the unfinished ABORTED | unchanged |

**Finding for direction 1: today's engine does not meet DA-2.** Two things precede the acceptance of the L1 request: source reads with capture
(internal, speculative), and possibly SOURCE RELEASE (externally visible: the schedule may overwrite the L0 region). And the engine has no way to drop
one descriptor.

## 4. How Option B is met (no new interface, no change towards the L0)

**The request runs one descriptor ahead of the reads.** A variant of the engine (`rtl/dma/l0_dma_out_b.v`, a copy of `l0_dma_out.v` with this change;
the original stays byte-identical and selected by default) separates two stages that are one today:

1. REQUEST stage: takes the oldest queued descriptor and presents its L1 write request with the token. When the L1 accepts it, the descriptor is
   AUTHORIZED and moves to a one-entry slot. When the L1 refuses it for ownership, the descriptor is dropped here: it has read nothing, stored
   nothing, released nothing, and holds no entry in the table of started descriptors. The guard is told (`x_valid`, `x_id`) and reports DENIED in order.
2. READ stage: starts the source reads of the authorized descriptor when the one before it has issued its last read (as today), enters it into the
   table of started descriptors then, and releases the source when its last read is granted (as today: after capture is guaranteed by the reservation
   of the response store, not after the destination's completion).

| requirement of docs/65 section 2 | how it is met |
|---|---|
| no externally visible data or ownership side effect before authorization | nothing is read, captured or released before the request is accepted: there is NO speculative work, so nothing has to be discardable |
| early source release preserved | unchanged in the read stage: released when the last read is granted, which is after authorization and independent of the destination's completion |
| the pipeline not serialized unnecessarily | the request of descriptor n + 1 is presented while descriptor n is being read, so in the steady state it is accepted before the read stage is free: no cycle is added. Where the L1 holds a write request back (its outstanding limit), the reads of that descriptor now wait for the acceptance; today they run ahead into the response store. That is the cost, and it is measured in D4 |
| no material change of the L0-facing protocol | the read lanes, their grants, the response store and its reservation are untouched |
| no new resource-dependency cycle | new dependency: the reads of descriptor n depend on the acceptance of its L1 write request, which depends on an outstanding slot of the L1 write channel, which is freed by the acknowledgment of an EARLIER request, which depends on the words of that earlier descriptor, which the engine reads and sends without depending on descriptor n. The graph gains an edge and no cycle. The slot the request stage holds (one descriptor) is held while waiting for the L1, as `hv` is held today |
| the no-side-effect DENIED | a denied descriptor never leaves the request stage |

**The link controller** is not changed in function: the controllers raise `lk_err` only for a refusal with a code of docs/39; an ownership refusal
is not a link error.

**The L1 side** needs no lease table: an accepted request is counted per region by the ownership logic from the events the port guard and the
channels already have (acceptance; for a write, the acknowledgment; for a read, the last word taken, which the ownership logic counts from the
port's own take signal). A port's flush clears its counts when the flush is done.

## 5. Risks carried into the implementation

| risk | where it is handled |
|---|---|
| the engine variant is a new file: the formal results of PE-1.3 and of the closure for `l0_dma_out.v` do not carry over to it | the engine's checks are run on the variant; FD15, FD16 and the new seeded bugs (source release before authorization; DENIED after a commit) |
| the read stage and the request stage share the descriptor queue: an ordering bug would misassociate a request and its words | the stream-order invariant of the engine, checked on the variant |
| the cost where the L1's outstanding limit binds (one outstanding write request; many short descriptors) | measured in D4 on the closure's window-exhaustion and rows workloads, enabled against disabled |
| the variant is used only with ownership on; with it off the original engine is instantiated, so the historical records are reproduced | XD3 |

No conflict was found that requires a stop.
