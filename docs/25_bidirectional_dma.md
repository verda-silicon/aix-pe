# 25. Bidirectional DMA: architecture, interface and contract version 2

Machine-readable: `spec/memory_contract_v2.yaml`, `spec/dma_descriptor_v2.yaml` (version 2; the version-1 files are unchanged and are what
a configuration without the read-out engine implements). Executable: `model/reference/dma_descriptor_v2.py` (record),
`model/reference/bidir_contract.py` (log checker), `model/reference/bidir_ref.py` (functional reference of the L1 image),
`model/cycle/dmao_model.py` (cycle model), `rtl/interfaces/out_completion_monitor.sv` (monitor). Experimental: nothing here is frozen.

## Structure

```text
                         PE: matrix / L0 subsystem (rtl/matrix_subsystem_top.sv)                              L1 (NOT RTL: sim/models/l1_model.sv)
 DMA scheduler --dt_*--> l0_dma <--- candidate C ingress <------------------- ingress link (count / take) <---- words of a read request
 (behavioural)             | write lanes (W3, unchanged)
                           v
                        banked L0, NB banks, 1R1W        read lanes per client; one read per bank and cycle, policy R0 .. R3 (docs/26)
                           ^
               --ot_*--> l0_dma_out: descriptor queue -> lane registers -> read lanes -> response store -> [C egress FIFO] -> egress link --> receive FIFO -> commit
                           |  L1 write request (address, words, valid bytes of the last word, identifier, epoch) ------------------------> outstanding limit
                           +<- commit acknowledgment (identifier, epoch) <------------------------------------------------------------------ after the last commit
               <-od_done-- completion (identifier), in descriptor order          <-osr-- source released (identifier)
```

The two directions are independent engines: `l0_dma` (into L0; imported, unchanged) and `l0_dma_out` (out of L0; new). They share the clock
and the banks, nothing else. One descriptor is in progress per direction; `DMADQ` and `DODQ` descriptors can be queued (parameters), and up to
`DOCQ` read-out descriptors can be started and not yet complete (their words are in the stream or waiting for their commit).

## The interface questions, resolved

| Question | Version 2 |
|---|---|
| Direction, memory spaces | `transfer_direction` 0 (into L0) and 1 (out of L0) are legal. The direction selects the engine and therefore the descriptor port (`dt_*`, unchanged, or `ot_*`). Source of direction 0: the link stream (version 1) or L1; destination of direction 1: L1 |
| L0 and L1 addresses | L0: a logical word of a bank region, as in version 1. L1: a byte address that is a multiple of the L0 word size. The two address fields of the record are named by the memory they address (`l0_address`, `l1_address`): their roles swap with the direction, their bits do not move |
| Region semantics | the L0 region (`region_glg`, `region_g0`: `2^glg` consecutive banks from bank `g0`) is the destination of direction 0 and the source of direction 1, with one mapping (docs/15). L1 is addressed linearly |
| Length, alignment | whole L0 words plus `last_word_bytes`, the valid bytes of the last word (0 = all). Both addresses are word aligned; an unaligned transfer is not legal and is not split by hardware |
| Partial final word | direction 1: L1 commits only the valid bytes of the last word. Direction 0: the last word is written whole into L0; the bytes beyond the length are zero (version 1 wrote padded block images; unchanged) |
| Identity | `descriptor_id` (8 bits) is carried in RTL for direction 1: engine, L1 write request, commit acknowledgment, completion, source release. Direction 0 keeps version 1 (no identifier; completions in order) |
| Completion order | in acceptance order within a direction (CP3 per direction), independent across directions: two completion channels (`dm_done`; `od_done` with `od_id`) |
| Dependency release | by completion only (MO5), in both directions. Direction 1 additionally reports **source released** when the last read of the descriptor was granted: the L0 region may be overwritten from the next cycle on. It releases nothing that waits for the data in L1 |
| Errors | a read-out descriptor with no words, an illegal region, a run that leaves L0, or more valid bytes than a word has is **refused in the cycle it is accepted** (`ot_err`): not queued, nothing moved, no completion. An acknowledgment that names another descriptor, another epoch, or comes before all words have left is ignored and counted. Direction 0 still has no error signal (version 1 limitation, kept: `l0_dma` is unchanged) |
| Reset | nothing in flight survives: queues, lane registers, response store, egress FIFO and the list of started descriptors are emptied; accepted descriptors are lost without completion; committed words stay. Responses still in the memory's pipeline, and acknowledgments of the old epoch, are not taken (below) |

The plan (docs/23) foresaw an error completion in order for illegal descriptors. The implementation refuses them at acceptance instead: an
error completion would have to wait behind the completions before it, and an acknowledgment arriving in the cycle the error leaves the queue
could not be taken. Refusal keeps the completion channel one-to-one with accepted descriptors.

## Descriptor record, version 2

<!-- GEN:pe13_descriptor -->
| field | bits | status | RTL port (direction 0 | 1) | meaning |
|---|---|---|---|---|
| `version` | 3:0 | harness | - | 2 (1: a version-1 descriptor, direction 0) |
| `transfer_direction` | 5:4 | rtl | - | 0 into L0 (rtl/dma/l0_dma.v, descriptor port dt_*); 1 out of L0 (rtl/dma/l0_dma_out.v, descriptor port ot_*); 2 L0 to L0 reserved. The direction selects the engine: the scheduler offers the descriptor on that engine's port |
| `source_memory_space` | 7:6 | harness | - | direction 0: 0 link stream (version 1: words arrive in order, no address) or 1 L1 (the L1 byte address is used); direction 1: 0 L0 |
| `destination_memory_space` | 9:8 | harness | - | direction 0: 0 L0; direction 1: 1 L1 |
| `priority_or_criticality` | 11:10 | harness | - | arbitration level of the transfer's words: write level cfg_pdm (direction 0), read level cfg_rpd (direction 1); one level per engine, not per descriptor |
| `region_glg` | 15:12 | rtl | `t_glg | ot_glg` | log2 of the banks of the L0 region |
| `region_g0` | 23:16 | rtl | `t_g0 | ot_g0` | first bank of the L0 region |
| `transfer_length` | 39:24 | rtl | `t_words | ot_words` | L0 words; at least 1. With last_word_bytes the length in bytes is (transfer_length - 1) * L0WB + last_word_bytes |
| `l0_address` | 63:40 | rtl | `t_base | ot_base` | first logical word of the L0 region: the destination (direction 0; version 1 `destination_address`) or the source (direction 1) |
| `l1_address` | 95:64 | rtl | `(L1 read request) | ot_l1` | L1 byte address, a multiple of L0WB: the source (direction 0 with source_memory_space 1; version 1 `source_address`, unused there) or the destination (direction 1). Direction 0: the scheduler gives it to L1 with the read request; the write engine does not see it |
| `descriptor_id` | 103:96 | rtl | `- | ot_id` | direction 1: carried by the engine, the L1 write request, the commit acknowledgment, the completion and the source release. Direction 0: harness only (the write engine completes in order, without an identifier) |
| `dependency_id` | 111:104 | harness | - | what must be complete before the descriptor is offered: a tile, a transfer or a vector operation (255 = none) |
| `completion_id` | 119:112 | harness | - | what the completion releases |
| `last_word_bytes` | 127:120 | rtl | `- | ot_last` | valid bytes of the last word, 0 = all (version 1: reserved, 0). Direction 1: L1 commits only these bytes of the last word. Direction 0: the last word is written whole into L0; bytes beyond the length are zero |

Events of a read-out descriptor (direction 1), in order:

| event | observable as | status |
|---|---|---|
| `descriptor_acceptance` | ot_valid && ot_ready && !ot_err | rtl |
| `descriptor_refusal` | ot_valid && ot_ready && ot_err: no words, an illegal region, a run that leaves L0, more valid bytes than a word has. Not queued; no other event follows | rtl |
| `l1_write_request` | oh_valid && oh_ready: address, words, valid bytes of the last word, identifier, epoch | rtl |
| `l0_read_grant` | oq_valid[lane] && oq_grant[lane], one per word; a slot of the response store was reserved before the request | rtl |
| `source_release` | osr_valid with osr_id, in the cycle of the descriptor's last read grant: the L0 region may be written from the next cycle on | rtl |
| `l0_response_arrival` | os_valid[lane], L0RLAT cycles after the grant; the word enters the response store | rtl |
| `egress_acceptance` | the word is presented on the egress stream in stream order (directly from the response store, or through the egress FIFO) | rtl |
| `link_transfer` | eg_take words taken by the destination | rtl |
| `destination_commit` | the word is written in L1 (behavioural model: cfg_wlat cycles after the link transfer) | behavioral |
| `descriptor_completion` | od_done with od_id, in the cycle in which the acknowledgment of the last commit arrives (ok_valid, same identifier, current epoch) and all words have left | rtl |
| `dependency_release` | the scheduler lets what waits for the data in L1, or for the L0 region, proceed | behavioral |
<!-- /GEN -->

**Compatibility.** Every bit of version 1 keeps its position and, for direction 0, its meaning. A version-1 record unpacks under version 2 to
a direction-0 descriptor with the same port values (`tests/protocol/test_bidir.py`). The descriptor ports of `l0_dma` are unchanged; no
historical encoding, default or completion behaviour changes. The record is packed and unpacked in Python only (the benches take port values;
the protocol stimuli are generated through the record); the three-language layout check of version 1 was not repeated for version 2.

## Rules added by version 2

<!-- GEN:pe13_rules -->
| rule | statement (version 2) |
|---|---|
| CP1 (direction 1) | a read-out descriptor completes in the cycle in which the acknowledgment of its last destination commit arrives: never before that commit, never without the acknowledgment, never later. (Direction 0 keeps version 1: completion in the cycle of the last commit into L0.) |
| CP2 (direction 1) | no word leaves on the egress stream that no accepted descriptor names |
| CP3 (direction both) | descriptors complete in the order they were accepted WITHIN a direction; the two directions complete independently of each other |
| CP4 (direction 1) | outstanding read-out descriptors are bounded: DODQ queued, DOCQ started and not complete |
| CP5 (direction 1) | an acknowledgment that does not name the oldest incomplete descriptor, carries another epoch, or arrives before all words of that descriptor have left, completes nothing |
| RS1 | a read is requested only for a word that holds a reserved slot of the response store: stored + reserved <= capacity at all times |
| RS2 | a response nobody is waiting for (nothing in flight on its lane, or a slot that is not in flight) is dropped and changes nothing |
| RS3 | the egress stream carries the words of the descriptors in descriptor order and word order, whatever the order of the read grants and responses |
| EP1 | the L1 write request and its acknowledgment carry the epoch of the link; the epoch changes at every reset of the PE; an acknowledgment of another epoch is ignored |
| MO6 | a region is not written between the acceptance of a read-out descriptor that names it and that descriptor's source release (the schedule's obligation, as MO1 and MO5) |
| RA1 | a read request is eligible at a bank when its lane holds it and the address lies in that bank; a lane keeps its request and address until granted (RV2, RV3) |
| RA2 | per bank and cycle at most one read is granted, to an eligible request of the client the policy selects, to that client's lowest asking lane |
| RA3 | bounded waiting holds per policy only at a bank that reads in every cycle in which somebody asks: R1 clients - 1 cycles; R3 bound + clients - 1 cycles; R2 and R0 (three clients) give no bound to the lower clients |
<!-- /GEN -->

## Channels added by version 2

<!-- GEN:pe13_channels -->
| channel | class | status | producer | consumer | signals | rules | outstanding | reset |
|---|---|---|---|---|---|---|---|---|
| `dma_readout_descriptor` | ready_valid | rtl | DMA scheduler (behavioral) | l0_dma_out | ot_valid, ot_ready, ot_err, ot_base, ot_words, ot_last, ot_glg, ot_g0, ot_l1, ot_id | RV2, RV3 | DODQ queued + DOCQ started | queue emptied; accepted descriptors are lost without completion |
| `l1_write_request` | ready_valid | rtl | l0_dma_out | L1 (behavioural model) | oh_valid, oh_ready, oh_addr, oh_words, oh_last, oh_id, oh_epoch | RV2, RV3, EP1 | the destination's limit (model: cfg_wmax) | dropped |
| `dma_egress` | count_take | rtl | l0_dma_out | L1 (behavioural model) | eg_count, eg_data, eg_take | CT1, CT2, CT4, RS3 | response store + egress FIFO words | buffered words are lost |
| `l1_commit_acknowledgment` | pulse | rtl | L1 (behavioural model) | l0_dma_out | ok_valid, ok_id, ok_epoch | CP1, CP5, EP1 | - | an acknowledgment of the old epoch is ignored |
| `dma_readout_completion` | pulse | rtl | l0_dma_out | DMA scheduler (behavioral) | od_done, od_id | CP1, CP2, CP3, CP4 | - | none for descriptors lost in a reset |
| `dma_readout_source_release` | pulse | rtl | l0_dma_out | DMA scheduler (behavioral) | osr_valid, osr_id | MO6 | - | - |
| `l0_read_lane_readout` | request_grant | rtl | l0_dma_out | l0_banked_rx | oq_valid[lane], oq_grant[lane], oq_addr, oq_tag; os_valid[lane], os_tag, os_data | RV2, RV3, RS1, RS2, RA1, RA2 | the response store | requests and responses in flight are dropped |
| `l1_read_request` | ready_valid | behavioral | DMA scheduler (behavioral) | L1 (behavioural model) | address, words | RV2, RV3 | the source's limit (model: cfg_rmax) | dropped |
| `dma_link` | count_take | rtl | L1 (behavioural model) or the version-1 senders | candidate C ingress | ig_count, ig_take, ig_data, cfg_pw, ig_free | CT1, CT2, CT3, CT4 | INGQ words | as version 1 |
<!-- /GEN -->

## The read-out engine

`rtl/dma/l0_dma_out.v`. A read is requested only for a word that already holds a slot of the response store (RS1), so the memory is never
backpressured and a response always has a place. Two issue organisations, both built and measured; neither assumes that responses of
different lanes return in stream order.

| | Ordered issue (`DOISS = 0`) | Tagged issue (`DOISS = 1`) |
|---|---|---|
| Lane of stream word n | n mod lanes | any free lane |
| Response store | one circular store per lane (`DORW / DONL` words each), read round robin: candidate C's lane structure with a write per lane | a reorder buffer of `DORW` words with a valid bit per slot, drained from its head |
| Response identification | the lane: a lane's responses return in the order of its grants (all banks have one latency, as `l0_banked` states). No tag | a tag: the slot reserved for the word at issue |
| Reservation | per lane: stored + in flight + requested <= lane depth | allocated slots (valid, in flight, requested) <= buffer size |
| A bank that does not grant | stalls its word's lane; the other lanes go on for one round | stalls its word's lane only, until the reorder buffer is full |
| Unsolicited response (RS2) | a response on a lane with nothing in flight is dropped | a response whose slot is not in flight is dropped |

`DOEGQ > 0` puts candidate C (`rtl/dma/l0_ingress_lanes.v`, unchanged) between the response store and the link as an ordered egress FIFO;
with `DOEGQ = 0` the head of the response store is the egress stream. The egress stream is a count / take link with the rules of the ingress
link (CT1, CT2 for the consumer, CT4 for the engine: a word presented and not taken is presented again, first and unchanged).

**Assumption stated, not hidden.** Ordered issue relies on equal read latency of all banks (per-lane response order). That is a property of
`l0_banked` / `l0_banked_rx` and of any single-latency SRAM; it would not hold for banks with different latencies, where tagged issue would be
needed. Both organisations drop unsolicited responses, so neither can be corrupted by a response it did not ask for.

## Destination commit and completion (CP1 in version 2)

| Direction | A word is committed when | The descriptor completes |
|---|---|---|
| 0, into L0 (version 1, unchanged) | its write lane is granted by its bank | in the cycle of the last commit |
| 1, out of L0 | L1 has written it (the model: `cfg_wlat` cycles after the link transfer) | in the cycle in which the **acknowledgment** of the last commit reaches the engine |

Acceptance of a word into the egress FIFO, onto the link, or into L1's receive FIFO is **not** commit. The engine completes a descriptor only
on an acknowledgment that names it, carries the current epoch, and arrives when all its words have left (CP5). Completion is therefore later
than the last commit by the acknowledgment latency of the destination (the model: `cfg_klat` cycles, at least one). CP1 is not weakened: a
consumer released by completion can rely on the data being in L1. The latency is measured in every run (`completion_after_commit`,
`results/pe1_3/*.csv`).

## Reset, epochs and stale traffic

- The PE's reset empties the engine. The response valid bits of the interconnect are reset with it; the engine also takes no response it has
  nothing in flight for (RS2), so a memory whose read pipeline is not reset cannot corrupt it. The formal harness models exactly that
  (a response pipeline that is never reset) and seeded bug "illegal response acceptance after reset" is refuted there.
- The L1 link carries an **epoch** (2 bits, `cfg_epoch`, owned by whoever resets the PE and changed at every reset). The L1 write request
  carries it, the acknowledgment returns it, and an acknowledgment of another epoch completes nothing (EP1). Protocol scenario
  `reset_stale_acknowledgment` runs an L1 model that keeps committing and acknowledging across the reset (not a legal L1): the stale
  acknowledgments are ignored and counted, and the descriptors issued again complete on their own acknowledgments.
- Words L1 had taken before the reset may still be committed by such an L1; L1's contents after a reset in the middle of a read-out are a
  mixture, as L0's are for direction 0 (docs/15). The issuer starts again from descriptor boundaries.

## Behavioural L1 model

`sim/models/l1_model.sv`: **a model, not hardware**, and labelled so in the file, in every result table and here. One file used by the C++
harness and the SystemVerilog benches (it sits in the top under `PE_L1_MODEL`, simulation only, inactive unless `l1_on`), so that its
decisions cannot differ between them. Everything is a function of its configuration inputs, explicit generator state and what the PE did.

| Property | In the model |
|---|---|
| Storage | byte addressed, 16 MiB, backdoor for preload and dump |
| Read side (source of direction 0) | read request (address, words); words available `rlat` cycles after acceptance, in request order; link width `iw`; outstanding requests `rmax` |
| Write side (destination of direction 1) | write request (address, words, valid bytes, identifier, epoch); link width `ew`; receive FIFO `wfifo` words (physical capacity, apart from the outstanding-request limit `wmax`); commit `wlat` cycles after the transfer, `cw` words per cycle; acknowledgment `klat` cycles after the last commit |
| Availability | per direction: a window (`on` of `per` cycles) and a seeded throttle; write side also one long stall. An ingress offer is held until taken (CT4) |
| Credits | read side optionally sends only against credits that return `clat` cycles after the DMA took the word |
| Bandwidth | independent per direction, or one link shared by both (one direction per cycle, alternating, work conserving; a held ingress offer keeps the link) |
| Reset | flushes with the PE (the contract), or - declared illegal, for the stale-acknowledgment test - keeps its write side running |

The harness separates three capacities: the response store and egress FIFO in the PE (RTL), the receive FIFO of L1 (model), and the number
of outstanding write requests (model). The model obeys RV1 to RV3 on its request channels and CT1 to CT4 on the links; the RTL monitors
check it in every run.

## Checked how

| Statement | Evidence (details: docs/18, docs/28) |
|---|---|
| RS1, RS2: reservation, no overflow or underflow | INDUCTIVE for both organisations at reduced size with nothing assumed about the responses; RTL-SIMULATED: stored + reserved never above capacity in any run |
| RS3, CP1 to CP5: order, data, completion | BOUNDED formal harness; reference checker on every protocol log; harness checks in every workload run; cycle model identical to RTL in the unit bench |
| EP1, reset | protocol scenarios `reset_during_transfers`, `reset_stale_acknowledgment` in both benches; formal harness with resets in any cycle (bounded) |
| MO6 | checked by the harness in every run ("written while a read-out descriptor reads it"); scenario `write_into_read_out_region` shows the checker reports a violation |
| Complete L0 and L1 images | against the functional references `model/reference/pe_ref.py` and `model/reference/bidir_ref.py` in every workload run; against the reference of `bidir_contract.py` in every protocol run |
