# 30. L1 memory subsystem: architecture and interface (PE-1.4)

> Status: EXPERIMENTAL. The L1 exists as RTL in this repository from PE-1.4 on. **No capacity, bank count, port organisation, buffer size
> or arbitration policy is frozen**; every one is a parameter, and docs/33 gives separate recommendations for review. Evidence classes
> as in docs/29 section 11. Plan: docs/29. Obligations of the L1 towards its clients: docs/31. Verification: docs/32.

## What it is

A memory server: banked storage behind a macro boundary, and N identical ports. A port is a read channel (a read request in, a word
stream out) and a write channel (a write request and a word stream in, an acknowledgment out). Port 0 carries the two DMA links of the
PE (docs/25) without any change to the PE side: the scheduler's read request and the ingress link; the read-out engine's L1 write
request, the egress link and the commit acknowledgment.

```text
            port 0 (the PE: the two DMA links of docs/25)                port 1 .. NP-1 (the same port; nothing assumed behind it)
   read request   read stream     write request  write stream   ack         read request ... (identical)
        |              ^                |              |           ^
   +----v--------------|-----+    +-----v--------------v-----------|--+
   |  l1_rd                  |    |  l1_wr                            |          one l1_rd and one l1_wr per port
   |  request queue (RQ)     |    |  request queue (WQ), receive FIFO |
   |  NLR read lanes         |    |  (WF words), NLW write lanes,     |
   |  reorder store (RB)     |    |  acknowledgment in request order  |
   +----|--------------^-----+    +-----|-----------------------------+
        | word requests | responses     | word writes (mask)
   +----v---------------|---------------v-----------------------------+
   |  l1_xbar: lanes -> banks; per bank an arbiter over the channels   |
   +----|------------|------------|------------|-----------------------+
     l1_bank      l1_bank      l1_bank   ...  (NB banks of DEPTH words of WB bytes; 1RW or 1R1W; read latency 1 or 2)
```

| File | What |
|---|---|
| `rtl/l1/l1_bank.v` | one bank behind the interface a compiled macro would have (so that a macro can replace the file); contents are not reset |
| `rtl/l1/l1_xbar.v` | lanes to banks: word address w is bank w mod NB, row w / NB; one arbiter per bank (two for 1R1W: reads, writes); responses return after the read latency with the tag of the grant |
| `rtl/l1/l1_rd.v` | read channel |
| `rtl/l1/l1_wr.v` | write channel |
| `rtl/l1/l1_top.v` | the N ports, the interconnect, the range check |
| `rtl/memory/l0_rarb.v` | the bank arbiter of PE-1.3 (R0 to R3), instantiated unchanged per L1 bank |
| `rtl/interfaces/l1_link_monitor.sv` | simulation and formal only: the L1 side of a port (docs/31) |
| `sim/models/l1_sys_traffic.sv` | simulation only, behavioural, a PROXY: a traffic source for port 1 (docs/32) |

## The port

<!-- GEN:pe14_channels -->
| channel | class | direction | signals (per port) | rules of contract version 1 | meaning |
|---|---|---|---|---|---|
| `read_request` | ready_valid | client -> L1 | `rq_valid, rq_ready, rq_addr[31:0], rq_words[15:0], rq_last` | RV1, RV4 | byte address (a multiple of the word size), words, valid bytes of the last word (0 = all). Ready depends on registered state only. The L1 does not need valid to persist |
| `read_stream` | count_take | L1 -> client | `ig_count, ig_data, ig_take` | CT1, CT2, CT4 | at most min(NI, cfg_iw) words per cycle; the L1 is the producer: a word offered and not taken is offered again, first and unchanged |
| `write_request` | ready_valid | client -> L1 | `wq_valid, wq_ready, wq_addr[31:0], wq_words[15:0], wq_last, wq_id[7:0], wq_epoch[1:0]` | RV1, RV4 | byte address, words, valid bytes of the last word, identifier, epoch |
| `write_stream` | count_take | client -> L1 | `eg_count, eg_data, eg_take` | CT1, CT2 | the L1 is the consumer: it takes at most min(NO, cfg_ew) words per cycle, never more than offered |
| `acknowledgment` | pulse | L1 -> client | `k_valid, k_id[7:0], k_epoch[1:0]` | - | one cycle per write request; no back-pressure: the client takes it in its cycle |
<!-- /GEN -->

The rules named are those of contract version 1 (docs/15): ready / valid (RV) and count / take (CT). A port is the same on every
index. What is behind port 1 and above is not specified: no adapter to an interconnect exists in this repository, and the L1 RTL has
no parameter, signal or constant that names NVLink, PCIe, RDMA, a memory technology, a die or a matrix dimension (audit: docs/32).
Whoever drives a port has to meet the client side of these five channels and nothing else.

## Parameters

<!-- GEN:pe14_parameters -->
| parameter of `l1_top` | parameter of the subsystem top | meaning | runtime limit |
|---|---|---|---|
| `NB` | `L1NB` | banks, a power of two | - |
| `DEPTH` | `L1DEPTH` | words per bank, a power of two; capacity = NB * DEPTH * WB bytes | - |
| `WB` | `L0WB (the word of the link)` | bytes per bank word (the bank width) | - |
| `MASKG` | `L1MASKG` | bytes per write-mask bit | - |
| `TP` | `L1TP` | bank port organisation: 0 one read / write port (1RW), 1 one read and one write port (1R1W) | - |
| `RLAT` | `L1RLAT` | bank read latency in cycles (1 or 2) | - |
| `NP` | `L1NP` | ports (port 0: the PE's two DMA links) | - |
| `NI, NO` | `INGNI, DONO` | link width of a port in words per cycle, from the L1 and to it (DMA bandwidth) | `cfg_iw, cfg_ew per port` |
| `NLR, NLW` | `L1NLR, L1NLW` | read lanes and write lanes of a channel: bank accesses it can make per cycle | - |
| `RQ, WQ` | `L1RQ, L1WQ` | read requests accepted and not sent completely; write requests accepted and not acknowledged (outstanding-transaction limits) | `cfg_rmax, cfg_wmax per port` |
| `RB` | `L1RB` | reorder store of a read channel in words (response buffer), a power of two | - |
| `WF` | `L1WF` | receive FIFO of a write channel in words, a power of two | - |
| `POL, BND` | `L1POL, L1BND` | per-bank arbitration over the channels: R0, R1 round robin, R2 static order, R3 levels with a wait bound | `cfg_pri: a level per channel` |
<!-- /GEN -->

Elaboration refuses illegal combinations (a generate block that fails the build), and `tools/gen_params.py` refuses them for a
configuration file: NB, DEPTH, RB, WF and NLW powers of two; RB at least the read lanes and the link width and at least 2; WF at least
the write lanes and the link width; MASKG a divisor of WB. In the subsystem top the L1 takes three values from the PE and no other:
the word size `L0WB` and the two link widths `INGNI` and `DONO`.

Deliberately not parameters in PE-1.4, recorded as open: bank rows wider than a link word; true dual-port banks; a blocked address
map; a second clock; cross-port ordering.

## Read channel

One request at a time is on the NLR read lanes; lane j reads the words j, j + NLR, ... of the request. Every word has a position in
the stream of the port. Its place in the reorder store is that position modulo RB, and a lane asks for a word only while the position
is less than RB ahead of the oldest word not yet taken. So a response always finds its place free, the memory is never
back-pressured, and words may return in any order across lanes; the store is drained in position order, at most the link width per
cycle. Of a last word only the valid bytes are stored, the rest zero. Requests wait in a queue of RQ entries; "outstanding" counts a
request from its acceptance until its last word is taken.

Two consequences, both measured in docs/33: a request costs at least one cycle of its own (the lanes take the next request in the
cycle after the last grant of the one before, or in the same cycle if it is already queued), and a place is held from the grant until
the word is taken, so a store smaller than about (read latency + 2) link widths throttles the stream.

## Write channel

Words are taken from the stream into a receive FIFO of WF words, never more than offered, than the free places, or than the accepted
requests still expect (a request accepted in a cycle counts from the next one). From the FIFO the words of one request at a time go
to the NLW write lanes in stream order; a lane holds its word until its bank grants the write, and is refilled in the cycle of the
grant. A request's count of unwritten words reaches zero when its last word is granted; the acknowledgment of the oldest request is
given in the following cycle, with the identifier and epoch of the request. From that cycle on a read request returns the data.

Words of one channel for one bank are written oldest first (the interconnect scans the lanes from the channel's pointer), so two
writes of a port to one address keep their stream order. Words for different banks can be written in either order: see the
difference from the proposed clause in docs/31.

## Arbitration

Client p of a bank's arbiter is the read channel of port p; client NP + p its write channel. With 1R1W banks reads compete with reads
and writes with writes; with 1RW banks all 2 NP channels compete for the one access. Policy and bound are parameters; the levels of
R3 are runtime inputs per channel.

## In the subsystem top

`rtl/matrix_subsystem_top.sv` has the parameter `L1` (default 0: no L1 RTL, the two DMA links are ports, every earlier result
unchanged) and the `L1*` parameters above. With `L1 = 1` an `l1_top` is instantiated, port 0 wired to the links, the scheduler's read
request arriving on `l1q_*` (the issuer of read requests is still the behavioural harness: no RTL scheduler exists), and the other
ports leaving the module as `xs_*`. In a simulation build the RTL L1 takes the place of the behavioural model of PE-1.3 behind the
same simulation ports (backdoor, commit observation), so the same harness and the same protocol benches run both.

Configurations: `config/pe14_dev.yaml` (reduced scale) and `config/pe14_candidate.yaml` (the PE-1.3 candidate with an L1 of eight 1R1W
banks of 4,096 words of 64 bytes, two ports). The capacity is an assumption sized to hold the workloads of the phase; it is not
derived from a product.

## What is not here

A NoC or any interconnect adapter; an RTL scheduler or command processor; error answers and recovery (docs/31, open items); memory
macros, a technology, timing closure. No FFN engine, attention engine or quantization datapath.
