# 35. PE-1.4 architecture review: engineering gaps (closure stage)

> Status: REVIEW DOCUMENT, written after the architecture review of commit `8e431be`. **PE-1.4 is not accepted as a phase.** The
> implementation is kept as it is: no RTL, result, baseline, proof or reproduction file is changed by this document or by docs/36 and
> docs/37. Nothing here is implemented, selected or frozen; every proposal waits for the architecture owner. PE-1.5 and PE-2 are not
> started. The acceptance scope is reconciled in docs/36; the work that follows from this review is planned in docs/37.

## How to read this document

Every statement carries one of four evidence labels:

| Label | Meaning |
|---|---|
| READ | found by reading the RTL or the harness of commit `8e431be`; file and line are given |
| MEASURED | a number of a committed result file of PE-1.2, PE-1.3 or PE-1.4; the file is named |
| PROVED | a formal check of the committed record, with its kind (inductive or bounded) |
| ANALYSIS | reasoning of this review; **not built, not simulated, not synthesized**. An estimate under this label is a count of multiplexer inputs or of cycles, never a result |

No experiment, synthesis job or formal run was made for this review. Where the review asks for a comparison that the record does not
hold, the document says which cells exist and which do not, and docs/37 plans the missing ones.

Package names (M1 to M5 mandatory, E1 to E7 evidence, O1 and O2 optional) and decisions (D1 to D8) are those of docs/37.

## 0. What the review changes in the reading of PE-1.4

1. docs/34 reports "19 of 20 criteria met". Those twenty criteria were proposed by docs/29 inside the phase, mainly from the
   Product Architecture Independence addendum. They are **not** the acceptance criteria of the original PE-1.4 plan
   (`AIX_v2_pe_1p4.md`: a broader scope, 40 criteria, 18 required seeded-bug categories), which reached the implementing session only
   during this closure stage. Meeting the twenty does not establish compliance with the original plan. Against the forty: 12 fully
   satisfied, 18 partially, 10 not implemented (docs/36).
2. Three of the gaps below (sections 1 to 3) concern correctness and the interface. They were listed in docs/34 as open items 2 and 7
   in one line each. That understated them: the phase verified the L1 as a memory server and left the transaction around it - who
   issues the read requests, who owns identity and epochs, what a reset of one side means - to the behavioural environment.
3. The CI criterion is open for a reason that is not a test result (section 9).

## 1. P0: the DMA-IN source controller

### 1.1 What direction 0 (L1 to L0) consists of today

| Step of a transfer into L0 | Where it is done at `8e431be` | Evidence |
|---|---|---|
| The descriptor (version 2 record: L0 region, length, L1 byte address) | formed by the harness; the RTL sees two unrelated parts of it | READ docs/25 descriptor table: the field `l1_address` in direction 0 is "(L1 read request)": "the scheduler gives it to L1 with the read request; the write engine does not see it" |
| Destination part to the write engine | harness drives `dt_valid, dt_base, dt_words, dt_glg, dt_g0` | READ `sim/cpp/pe_sim.cpp:1178`, `rtl/matrix_subsystem_top.sv:96` |
| **Source address generation of the request** | **behavioural**: `rq_addr = o_l1src + o.off * L0WB` | READ `sim/cpp/pe_sim.cpp:1169` |
| **The L1 read request itself** (address, words, valid bytes of the last word) | **behavioural**: the harness drives `l1q_valid, l1q_addr, l1q_words, l1q_last` into the top, which wires them to port 0 of the L1 | READ `rtl/matrix_subsystem_top.sv:136` and `:286`; `sim/cpp/pe_sim.cpp:226` |
| **Pairing of the two** (a descriptor and its read request are issued together, only when both sides are ready) | **behavioural**: `if (elig && t->dt_ready && !dt_prev && (!o_l1on \|\| t->l1_rq_ready))` | READ `sim/cpp/pe_sim.cpp:1167` |
| **Request tracking** (which read request belongs to which descriptor; how many words are owed) | **nowhere in RTL**. The two sides agree by count and order only: the write engine takes `t_words` words from whatever the stream delivers | READ `rtl/dma/l0_dma.v` (no identifier, no source field); the harness keeps `dob[]`, `dcur`, `dpush` |
| Word addresses inside a request | RTL: `l1_rd` lane j reads the words j, j + NLR, ... from `c_base + l_w[j]` | READ `rtl/l1/l1_rd.v:45-55` |
| Reservation of a place for every word that is read | RTL: a lane asks only while its stream position is less than RB ahead of the oldest word not taken | READ `rtl/l1/l1_rd.v:49-51`; PROVED `rd_invariant` (inductive) |
| Ordered delivery on the link | RTL: reorder store drained in position order | READ `rtl/l1/l1_rd.v:68-76`; PROVED `rd_stream` (bounded) |
| Link to ingress buffer, buffer to write lanes | RTL: `l0_ingress_sel` (candidate C), `l0_dma` | PE-1.2, PE-1.3 record |
| Destination commit | RTL: a write lane granted by its L0 bank | READ `rtl/dma/l0_dma.v`; PROVED CP1 to CP4 (PE-1.1, bounded) |
| Completion | RTL pulse `dm_done` **without identifier, without epoch, without back-pressure**; the harness attributes it to `dob[dcur]` by counting | READ docs/16 "Completion interface today and later"; `sim/cpp/pe_sim.cpp:891` |
| Refusal of an illegal descriptor | **none in direction 0**: `l0_dma` has no error output (direction 1 has `t_err`) | READ `rtl/dma/l0_dma.v:12-22` against `rtl/dma/l0_dma_out.v:43` |
| Eligibility (the region is free, the tile that needs it) and residency bookkeeping | behavioural, and that is the scheduler's part | READ `sim/cpp/pe_sim.cpp:1164-1176` |

So the answer to "which parts of L1 read request generation remain behavioural" is precise: **the word-level memory requests are
RTL; everything that turns one descriptor into one L1 read request is not.** The harness computes the source address, issues the
request, pairs it with the destination descriptor, and is the only place that knows which words belong to which descriptor. Direction
1 (L0 to L1) has no such gap: `l0_dma_out` takes the whole descriptor, issues the L1 write request itself (`h_*`), carries an
identifier and the epoch, refuses illegal descriptors and completes with an identifier.

### 1.2 Consequences

| # | Consequence | Class |
|---|---|---|
| 1 | No synthesizable path from a descriptor to an L1 read request exists. PE-1.4 cannot be called a complete DMA-IN path as hardware | READ |
| 2 | A read request and its descriptor that disagree in length are not detected by any RTL. The stream is cut by count, so every later transfer is shifted by the difference, silently | ANALYSIS from the two interfaces; no test seeds such a disagreement because one piece of harness code issues both |
| 3 | The timing of read requests in every integrated result of PE-1.3 and PE-1.4 is the harness's (issue in the cycle both are ready, one request per descriptor). docs/33 "Open" says an RTL issuer "could change request timing"; it also changes what the L1's request queue and reorder store see | READ docs/33 |
| 4 | Direction 0 has no transaction identity at all, so none of the reset and stale-traffic rules of direction 1 exist for it (section 2) | READ |
| 5 | The 16 seeded bugs of PE-1.4 are all mutations of `rtl/l1/`. None seeds an error in request generation, because that code is not RTL | READ `tools/pe1_4_bugs.py` |

### 1.3 What the controller has to do (the plan is docs/37, work package M1)

A synthesizable block between the descriptor port and the two existing engines: it accepts a complete direction-0 descriptor, checks
it and refuses an illegal one, generates the source address, issues the L1 read request and the destination descriptor as one
transaction, tracks the words owed by the L1 per transaction, relies on the L1's reservation and ordered delivery (which exist and are
proved), observes the destination commit and reports completion with the identifier and the epoch. The harness then submits
descriptors and nothing else. This is section 6 of the original plan, which also asks that one-descriptor-at-a-time issue be
compared with pipelined request generation. No part of it is written.

## 2. P0: transaction and reset safety

### 2.1 Guarantee by guarantee: hardware or environment

| Subject | What exists in hardware | What rests on the behavioural environment | Evidence |
|---|---|---|---|
| Descriptor identity, direction 1 | 8-bit identifier per descriptor, carried on the L1 write request, stored by `l1_wr` with the request and returned on the acknowledgment; `l0_dma_out` completes only on an acknowledgment that names its **oldest** incomplete descriptor | uniqueness of the identifier among outstanding descriptors: the harness numbers them (`ot_id = e.id & 255`). Neither engine nor L1 checks it | READ `rtl/dma/l0_dma_out.v:146`, `rtl/l1/l1_wr.v:90`, `sim/cpp/pe_sim.cpp:606`; docs/31 "What a client must do" |
| Descriptor identity, direction 0 | **none** | everything (section 1) | READ |
| Identity on the read stream | **none**: the stream carries words only (alternative (a) of the proposed clauses O-1 and E-1) | that the consumer and the L1 agree on request boundaries by count | READ docs/31 L1-ID |
| Epoch | 2 bits. `l0_dma_out` puts `cfg_epoch` on every write request and ignores an acknowledgment of another epoch (`o_kerr`); the L1 stores and returns it and does not interpret it | **who owns the epoch and when it changes**: `cfg_epoch` is a top-level input; the workload harness holds it at 0 for every run; only the protocol benches change it. No RTL increments it at a reset | READ `rtl/dma/l0_dma_out.v:142,146`, `sim/cpp/pe_sim.cpp:1560`; docs/25 "owned by whoever resets the PE"; docs/31 "who owns the epoch (I-3)" open |
| Epoch wraparound | none: four values, compared for equality | that no acknowledgment survives four changes of the epoch. With an L1 latency that has no bound (docs/31 L1-LAT) this is not derivable from anything in the record | ANALYSIS |
| Stale acknowledgment after a reset | `l0_dma_out` ignores it if the epoch differs, and in any case if it does not name the oldest incomplete descriptor or the descriptor's words have not all left. PROVED for the engine with a non-reset response pipeline (PE-1.3, bounded). **With the RTL L1 the case cannot occur**: one `rst_n` resets the PE and the L1 together and `l1_wr` drops every request in flight | the protocol scenario `reset_stale_acknowledgment` needs an L1 that survives the PE's reset. On the RTL L1 its expectation was changed to "no stale acknowledgment exists" (docs/32). **So no run and no proof has the RTL L1 on one side of a reset and the PE on the other** | READ `rtl/matrix_subsystem_top.sv:209`, `tools/pe1_4_protocol.py:35`; PROVED `wr_contract_resets`, `top_roundtrip_resets` (bounded, common reset) |
| Stale read data after a reset | common reset: `l1_rd` clears its valid bits and the interconnect's response valid bits are reset; nothing of the time before appears (PROVED `rd_stream_latency_2_resets`, bounded; seeded bug `rd_stale_after_reset`) | if the PE were reset alone, the L1 would go on sending the words of the old read requests, and the ingress link has no identifier and no epoch to tell them from new ones. Nothing in hardware protects direction 0 in that case | READ; ANALYSIS |
| Duplicate acknowledgment | L1: one acknowledgment per request, from the head of the queue (PROVED `wr_contract`, bounded; counting invariant inductive). Engine: a second acknowledgment of a completed descriptor is ignored **unless** the next descriptor carries the same identifier and has sent all its words | identifier uniqueness again; and for any future L1 or adapter on the link, that it does not repeat one | READ `rtl/dma/l0_dma_out.v:146-148`; ANALYSIS for the exception |
| Reset contract | one asynchronous `rst_n` for everything. L1: channel state and response valid bits reset, bank contents kept (L1-RESET). After a reset in the middle of a write request the bank holds some of its words (not a prefix: section 3) | the issuer "starts again from descriptor boundaries" (docs/25): which descriptors to issue again is the harness's knowledge. The L1 offers no per-port reset, no flush and no report of what was dropped | READ `rtl/l1/l1_top.v`, docs/25, docs/31 |
| A reset of one L1 port | **not possible**: `l1_top` has one reset for all ports | - | READ `rtl/l1/l1_top.v:19` |

### 2.2 The finding

The reset contract that was verified is: **everything is reset together.** Under it the L1 is safe and the proofs hold. But the
subsystem was built with N ports precisely so that something else can use the L1 while the PE works (docs/30), and that client cannot
be assumed to share the PE's reset. The moment the PE is reset alone:

- direction 1 is protected only by a 2-bit epoch that no hardware owns or advances;
- direction 0 is not protected at all (no identity, no epoch, no flush);
- the L1 has no way to drop one port's traffic.

Conversely, resetting the L1 to recover the PE destroys the other ports' requests in flight. Neither case was simulated or proved
with the RTL L1. This is a contract gap, not a defect of the modules as specified in docs/31, and it needs an owner decision before
any RTL: docs/37, M2.

### 2.3 Closure, in outline (docs/37, M2)

1. State the reset domains (PE, L1, each port) and what each reset must and must not disturb.
2. Give every transaction of both directions an identity and an owner for the epoch in hardware.
3. Provide a per-port stop / flush in the L1 with a defined end ("nothing of this port is in flight"), or an epoch on the read
   stream. The two are alternatives; the choice changes the link and is the owner's.
4. Size the epoch from a stated bound, or replace wraparound by the flush handshake (no acknowledgment can be older than a flush).
5. Verify with the RTL L1 on the surviving side of a reset: scenarios, seeded bugs and formal checks that do not exist today.

## 3. P0: memory ordering

### 3.1 Stream-order commit against per-bank commit order

| | Proposed clause C-2 (PE-R0, PROPOSED) | What `rtl/l1/` does |
|---|---|---|
| Rule | the words of a write request are committed in stream order | words go to the write lanes in stream order; a lane writes when its bank grants; **within one bank** a channel's oldest word is written first; words for different banks are written in either order |
| Final image of one port's requests | stream order | **the same**: two words of one port for one address are in one bank and keep their order (PROVED `xbar_grants`, property A3, inductive at the sizes of docs/32; seeded bug `xbar_write_order`; final-image comparison in every run) |
| State of the memory between the first and the last commit of a request | a prefix of the request | **an arbitrary subset** of the request's words |
| At the acknowledgment | all words | all words (PROVED `wr_invariant`, inductive; `wr_contract`, bounded) |

READ `rtl/l1/l1_wr.v:98-109`, `rtl/l1/l1_xbar.v:61-69`; docs/31 L1-ADDR states the difference; docs/34 difference 3.

### 3.2 Is the weaker order compatible with the required visibility and completion contract?

| Requirement | Compatible? | Why |
|---|---|---|
| CP1 in version 2: a descriptor completes only on the acknowledgment of its last commit, and a consumer released by completion finds the data in L1 (docs/25) | **yes** | the acknowledgment is not earlier under either order |
| MO rules: a reader waits for the completion that covers what it reads (docs/17) | **yes** | nothing is promised before completion under either order |
| A reader that does not wait (another port, or the same port's own read channel, which is independent of its write channel) | **differs** | it can see a later word of a request new and an earlier one old. Under stream-order commit it would see a prefix. Neither is promised today, and "L1-PORTS: no cross-port order" already tells clients to wait |
| A reset in the middle of a write request | **differs** | the bank then holds a subset that is not a prefix. docs/25 already calls the contents after such a reset "a mixture" and has the issuer start again from the descriptor boundary; that recovery rewrites the whole descriptor and is indifferent to which subset was written |
| Any future rule that reports partial progress: an error answer "n words committed", a resumable transfer, a byte count on an aborted request | **not compatible** | a count describes the committed set only if the set is a prefix |
| Any future consumer released by word or by row before the descriptor completes | **not compatible** | same reason |

So: with the completion contract exactly as docs/25 and docs/17 state it, the weaker order is sufficient. It forecloses partial
visibility, partial completion and progress reporting. Whether the product needs any of those is not something this repository can
decide. **The weaker contract is not adopted by this review.** The RTL implements it, docs/31 says so, and the choice is laid before
the owner in docs/37 (decision D3) with the cost of the alternative: enforcing stream order means that a word may be written only when
every older word of the channel is written or is being written in the same cycle. That puts a dependency across banks into the grant
path, which is already the deepest path of the L1 (section 5), and blocks the channel behind one contended bank (ANALYSIS; not built).

### 3.3 Illegal requests, error responses, cross-port ordering, region ownership

| Subject | Today | Evidence | Gap |
|---|---|---|---|
| Illegal request (no words; address not a multiple of the word; valid bytes not a multiple of the mask granule; leaves the capacity) | a sticky flag per port (`st_illegal`); **the request is served anyway**: a read of no words is ignored, a write of no words is acknowledged in its turn, an address beyond the capacity wraps and reads or overwrites other words | READ `rtl/l1/l1_rd.v:90`, `rtl/l1/l1_wr.v:92`, `rtl/l1/l1_top.v:57-61`; directed unit tests (docs/32) | A flagged request that wraps **corrupts memory it was never given**. The flag does not say which request. No refusal, no containment. Asymmetric with `l0_dma_out`, which refuses an illegal descriptor in the cycle of its acceptance |
| Error responses | none on any channel | docs/31 L1-ERR, L1-ILL | a client cannot learn that its request was illegal except by a sticky bit outside the transaction |
| Cross-port ordering | the order of the bank grants; nothing else | READ `rtl/l1/l1_top.v:11-12`; docs/31 L1-PORTS | sufficient only if clients never touch each other's words without an acknowledgment passed between them. Nothing passes it: there is no path by which port 0 learns of a write acknowledged on port 1 |
| Memory-region ownership | **none in hardware.** Every port can read and write every word. The split "lower half for the PE, upper half for the second port" is a rule of the experiment tools | READ `tools/pe1_4_dse.py:54` and `:140` | no protection between ports; no way to state or check who may write where; the capacity question of section 7 hangs on the same missing concept |

These four were listed as open in docs/31 and are open still. They are mandatory interface work, not optimisation: docs/37, M3.

## 4. P1: logic cost of the read reorder store and the write receive FIFO

### 4.1 Where the cost is

MEASURED (`results/pe1_4/synthesis.csv`, generic gates, 64-byte words, payload bits not counted):

| Block | 4 words | 8 words | 16 words (centre) | 32 words |
|---|---|---|---|---|
| read channel, 4 lanes, link of 4 words | 53,337 GE | 100,717 | 210,255 | 415,121 |
| write channel, 4 lanes, link of 4 words | 53,115 GE | 106,260 | 221,429 | 401,035 |

The logic doubles with the store, at about 13,000 GE per word of 512 bits beyond the payload flip-flops. That is the signature of
multiplexers, and reading the RTL shows which:

| Store | Write side | Read side | Evidence |
|---|---|---|---|
| reorder store of `l1_rd` (RB places, indexed by stream position modulo RB) | each of the NLR responses can go to **any** place (the tag): every place has an NLR-to-1 selection of 512 bits | each of the NI link positions can come from **any** place (`hs + i`): NI selections of RB-to-1, 512 bits each | READ `rtl/l1/l1_rd.v:105-110`, `:71-74` |
| receive FIFO of `l1_wr` (WF places, one circular buffer) | each of the NO link words can go to any place (`ft + k`) | each of the NLW lanes can take any place (`fh + pos`, `pos` depending on the lane pointer `dl` and on how many lanes are free) | READ `rtl/l1/l1_wr.v:95`, `:99-103` |

At the centre both sides of both stores are 4 x 16 x 512 = 32,768 selected bits (ANALYSIS: a count of multiplexer inputs).

### 4.2 The record already holds the cheaper organisation twice

MEASURED, same flow, same sizes (4 lanes, 16 words, 64-byte words):

| Block | Organisation | GE without payload | File |
|---|---|---|---|
| ingress buffer A (PE-1.2) | one generalized FIFO | 147,771 | `results/pe1_2/ingress_synthesis.csv` |
| ingress buffer C (PE-1.2, working candidate since docs/24) | lane-banked: stream word n in lane n mod N, a circular store per lane | **51,044** | the same |
| read-out engine, tagged issue (PE-1.3, `ISS = 1`) | a reorder buffer addressed by tag | 159,909 | `results/pe1_3/synthesis.csv` |
| read-out engine, ordered issue (PE-1.3, `ISS = 0`) | stream word n on lane n mod N, the lane's own circular store, no tags | **98,753** | the same |
| L1 read channel (PE-1.4) | reorder store addressed by tag | 210,255 | `results/pe1_4/synthesis.csv` |
| L1 write channel (PE-1.4) | one circular FIFO | 221,429 | the same |

The two L1 channels were written in the organisation that PE-1.2 and PE-1.3 had each measured as the expensive one. That was not
noticed in the phase; docs/33 reports the cost as a property of the stores.

### 4.3 The five ideas, against the L1's actual ordering requirements

What the L1 read channel must keep (docs/31): requests answered in acceptance order, words in address order, no gap, exactly the
requested words, last word masked; lanes of a channel wait for different banks, so **responses return out of stream order across
lanes**; the memory is never back-pressured.

| Idea | Feasible for the L1? | Why (ANALYSIS unless marked) | Conditions that must be kept |
|---|---|---|---|
| **Lane-banked circular storage** (read) | **yes** | In `l1_rd` lane j already reads the words j, j + NLR, ... of the request (READ `:9`, invariant asserted at `:167`), so the stream positions of one lane are all congruent modulo NLR. One request is on the lanes at a time (READ `:61`), so all grants of one cycle belong to one request and go to NLR different residues. With one read latency for all banks, a lane's responses return in the order of its grants. Hence each residue class is written at most once per cycle and **in stream order**: it can be a plain circular store with a write pointer. The tag disappears. The write side falls from NLR-to-1 per place to one NLR-to-1 rotation per lane store (the residue of a lane changes per request by the request's start position); the read side from RB-to-1 to (RB / NLR)-to-1 plus a rotation | one read latency for every bank (true: `RLAT` is one parameter; a mixed-latency memory would break it); NI at most NLR, or the stores are read more than once per cycle; RB a multiple of NLR. The window rule becomes a per-lane occupancy rule and the inductive invariant F1 has to be proved again in that form |
| **Ordered issue with lane-local response storage** | **yes; it is the same organisation seen from the issue side** | PE-1.3's `ISS = 0` is exactly this and is proved and measured there. The difference in the L1: its lanes are granted by per-bank arbiters with other ports competing, so a lane can be overtaken for many cycles; that changes nothing in the per-lane order | as above. The request boundary: the next request starts only when all words of the one before are granted (already so) |
| **Bank-local response queues** (a queue at every bank's output, per port) | possible, **not recommended** | Stream order within a request is address order, and addresses are interleaved over the banks, so the channel would pull from the banks round robin from the request's first bank. But the storage becomes NB x NP queues instead of NLR per port (16 against 4 at the centre), each needing depth for the worst case; it ties the channel to the interleaved address map (a blocked map is listed as open in docs/30); and requests of different ports must be kept apart in every bank | interleaved map; a queue per bank and port |
| **Registered lane staging** | **yes**, for timing rather than area | A register between the store and the lane (write side: FIFO head to a staging register to the lane) takes the store's read multiplexer out of the grant path. To keep one word per lane and cycle the lane needs two places (a skid), else the rate halves under back-to-back grants | cost: NLW (or NLR) more words of registers; a cycle of latency per word; rate to be measured |
| **Reduced shared-store multiplexing** (write) | **yes, with one ordering condition to re-establish** | `l1_wr` already sends stream word n to lane n mod NLW (READ `:9-10`). The receive FIFO can therefore be NLW lane stores: the NO link words are rotated into them, and each lane takes the head of its own store when its bank grants. The run-of-free-lanes logic (`kd`) and the rotation by `dl` leave the grant path | **Order per address.** Within one request two words for the same bank are in the same lane whenever NB is at least NLW (both powers of two): they then stay in order by themselves. Across requests they can be in different lanes, and today's rule "oldest first within a bank from one pointer" no longer applies, because lanes advance independently. A request barrier (a lane offers a word of a request only when every older request is fully written) restores it at a cost at request boundaries, which is where small-M traffic lives (finding 9 of docs/33). NB smaller than NLW needs the present organisation or a refusal at elaboration |

Reuse of candidate C: the lane-banked store of `rtl/dma/l0_ingress_lanes.v` is the same structure for an in-order producer. It can
serve the write channel's receive side almost as it is. It **cannot** serve the read channel unchanged: candidate C assumes its
producer delivers in stream order, and the L1's responses are in order only per lane. The read channel needs the per-lane variant
(as `l0_dma_out` with `ISS = 0`), with the L1's own conditions above.

No number is claimed for the L1 from these ideas. The PE-1.2 and PE-1.3 ratios (0.35 and 0.62) are for other blocks and say only
that the effect is large in this flow. Plan and acceptance for the alternatives, with the existing channels as the golden reference:
docs/37, O1.

## 5. P1: critical path

MEASURED (`results/pe1_4/synthesis.csv`; generic NAND2 levels, register to register; no technology, so no timing statement):

| Block | Levels |
|---|---|
| write channel alone | 104 (8-byte and 64-byte words); 102 to 117 over the variants |
| read channel alone | 63 to 69 |
| interconnect, 2 ports, 8 banks: 1R1W R1 / 1RW R1 / 1RW R3 | 42 / 55 / 109 |
| `l1_top`, 2 ports: 1R1W R1 / 1RW R1 / 1RW R3 | 112 / 138 / 188 |
| one bank's arbiter, 2 / 4 / 6 channels: R1 | 4 / 22 / 30 |
| the same: R3 (bound 16) | 25 / 75 / 123 |
| PE-1.3 read-out engine, ordered issue: addresses precomputed (`ASEL = 1`) / computed after the selection as `l0_dma` does | 62 / 110 (`results/pe1_3/synthesis.csv`) |

### 5.1 The write channel's grant-to-refill path

READ `rtl/l1/l1_wr.v`, in the order the signals depend on each other:

1. `lw_grant` (from the interconnect, combinational from the lane registers through the bank's arbiter);
2. `l_free = ~l_v | lw_grant` (`:66`);
3. `kd`: the longest run of free lanes from `dl`, bounded by the FIFO level and by the words left of the request - a chain over the
   lanes (`:70-76`);
4. per lane `pos < kd`, then the FIFO read `fd[fh + pos]`, a WF-to-1 selection of the whole word (`:100-103`);
5. the lane's address `qa[de] + d_off + pos` and its mask, computed in the same cycle (`:102-105`);
6. in parallel, `q_rem` of every request decremented by the grants (`:113-117`), `d_end`, the request pointer.

Inside `l1_top` this follows the arbiter in the same cycle, which is why the whole L1 is deeper than any of its parts.

Restructuring candidates (ANALYSIS; none built):

| Candidate | What it removes from the path | Effect on sustained throughput | Note |
|---|---|---|---|
| Lane-local stores (section 4.3, last row) | steps 3 and 4 become "this lane was granted and its own store is not empty", and a (WF / NLW)-to-1 selection | none expected: a granted lane still refills in the cycle of its grant | the same change as the area proposal; the ordering condition of 4.3 applies |
| Precomputed lane addresses | step 5: the address and mask of a lane's next word are registered one word ahead | none | PE-1.3 measured exactly this choice on the read-out engine: 110 levels against 62 |
| Registered staging with a two-place lane | steps 3 to 5 leave the grant path entirely | none if the lane has two places; half the rate per lane with one | costs NLW words of registers |
| Registered grant (the arbiter decides for the next cycle) | separates the arbiter from the channel | none while requests persist, which they do (a lane holds its request until granted); the wait bounds of F8 move by one cycle and must be proved again | touches `l0_rarb` / `l0_warb`, which are PE-1.3 files instantiated unchanged: a new arbiter wrapper, not an edit |

### 5.2 The depth of R3

READ `rtl/memory/l0_rarb.v:42-46`: R3 is `l0_warb` instantiated unchanged: priority levels, and a client that has waited BND cycles
goes before every level, the oldest first. Its selection therefore compares the ages of all channels with the bound and with each
other and then the levels, in one cycle; depth grows almost linearly with the channels (25 / 75 / 123).

| Candidate | Effect on depth | Effect on the guarantee |
|---|---|---|
| Keep 1R1W banks when more than one port is busy | two channels per arbiter instead of four: the 25-level case | none. It is also where docs/33 found the policy invisible in throughput |
| Register the "has waited BND cycles" flag per channel and the oldest-first order among flagged channels | the age comparisons leave the selection path; the selection becomes a priority encode over registered flags and levels | the bound becomes BND + clients (one more cycle); F8 to be proved again at the L1's client counts |
| R1 on single-port banks, R3 only where a level is needed | 22 levels at four channels | R1's bound is clients - 1; it does not protect the PE against a busy second port (finding 12 of docs/33: 1.49 against 1.10) |
| Two-stage arbitration (per port, then between ports) | splits one wide selection into two narrow ones | changes the policy; a new proof |

What "without materially reducing sustained throughput" has to mean is a number to be agreed (docs/37, decision D7 proposes thresholds
for the owner to set). Nothing is restructured in this review.

## 6. P1: physical bandwidth - width against throttle

Two different things were called "link width" in the results:

| | Physical width | Runtime throttle |
|---|---|---|
| What it is | the parameters `INGNI` (DMA-IN, towards the PE) and `DONO` (DMA-OUT), and with them the L1's `NI`, `NO`: the number of word lanes that exist | `cfg_iw`, `cfg_ew` (L1), `cfg_pw` (ingress): the words used per cycle on a link built for more |
| What it changes | wires, the link's multiplexers, the stores' ports, the minimum store sizes (RB at least NI, WF at least NO) | the rate only. Area, depth and buffer sizes stay those of the wide link |
| What a result with it shows | cost and rate | **an upper bound on the performance of the narrow link, and nothing about its cost** |

A word is 64 bytes at the target; 256 / 128 / 64 bytes per cycle are 4 / 2 / 1 words per cycle.

### 6.1 What the record holds for 256/256, 256/128 and 256/64 (DMA-IN / DMA-OUT)

| Evidence | 256 / 256 | 256 / 128 | 256 / 64 | Kind |
|---|---|---|---|---|
| Target scale (64 x 64), PE-1.4, RTL L1 | 47 of the 52 rows of `results/pe1_4/target.csv` (the four throttle rows below and the one run that could not be derived apart) | **not run** | **not run** | - |
| Target scale, both links narrowed together (`link_width_2`, `link_width_1`): 128/128 and 64/64, not the asked configurations | M = 64 fresh: 1.336 and 2.521 times the cycles; M = 4 fresh: 1.029 and 1.45 | - | - | MEASURED, **runtime throttle** (`opts lkpw, l1iw, l1ew`, `tools/pe1_4_dse.py:96-97`) |
| Reduced scale (8 x 8), PE-1.3, behavioural L1 model: `r16_b8_w3` | 1,890 cycles | 1,898 (1.004) | 2,179 (1.153) | MEASURED, **runtime throttle**, `results/pe1_3/reduced.csv`, rows `width_in4_out2`, `width_in4_out1` |
| the same: `r8_fresh_post_b4` | 542 | 548 (1.011) | 580 (1.070) | the same |
| Mean DMA-OUT rate at the target with the wide link | at most 1.149 words per cycle (`t64_fresh_post2_b8`), 1.138 at M = 64, 0.02 at M = 1, against 4 available | - | - | MEASURED, `results/pe1_4/target.csv`, column `dma_out_words_per_cycle` |
| L1 write channel built for a 2-word or 1-word link (`NO` = 2, 1) at 4 lanes | - | **not synthesized** | **not synthesized** | - |
| Read-out engine built with `DONO` = 2, 1 | - | **not synthesized** | **not synthesized** | - |
| Unit bench of the L1 with `NO` = 1, 2 | built and passing (grid of docs/34 criterion 4) | built and passing | built and passing | MEASURED (function only) |

### 6.2 What can and cannot be said

- The mean result traffic is a quarter to a third of the wide link even on the heaviest target workload, and far less at small M.
  Together with the two reduced-scale throttle runs this makes it **plausible** that 128 bytes per cycle outward costs little and that
  64 costs measurably (7 % and 15 % on those two workloads). It is a plausibility argument from runtime throttles on a behavioural
  L1 at 8 x 8, not a comparison of the three configurations.
- Nothing in the record gives the **cost** side: no narrow DMA-OUT datapath was synthesized, so the saving that would pay for the
  lost rate is unknown. A throttle run cannot provide it.
- A narrower physical link also moves the minimum of the receive FIFO and, in the lane-local organisation of section 4, the number
  of lane stores that are written per cycle; the comparison has to be made on the organisation that is kept.

The comparison as asked - the three configurations as built hardware, with rate, buffer occupancy, area and depth side by side, and
the throttle runs beside them for contrast - is planned as docs/37, E1, together with 128 / 128, the fourth
configuration of section 9 of the original plan. Its table is prepared there with every cell named; it is not filled by this review.

## 7. P1: capacity and working set

### 7.1 Footprint is not working set

The number PE-1.4 used for capacity is the **total address footprint**: every L1 byte a workload ever reads or writes
(`footprint(w)`, `tools/pe1_4_dse.py:140`; the column `l1_reference_bytes`). The harness places operand images and results at
addresses that are never reused within a run. MEASURED (`results/pe1_4/target.csv`):

| Workload (64 x 64) | Footprint |
|---|---|
| small-M, M = 1 to 64 | 3,072 to 196,608 bytes |
| proxies | 12,288 to 16,384 |
| `t64_fresh_post2_b8` (PE-1.3 base) | 262,144 |
| `t64_split_post_b8` (PE-1.3 base) | 1,179,648: does not fit half of 2 MiB |

The **live working set** is what must be in L1 at one time: the operand blocks not yet fetched, and the results written and not yet
consumed by whoever takes them. For a workload whose results are exported per tile and whose operands are fetched once, it is a
fraction of the footprint. **The record does not contain it**: no result file has the live bytes over time, and the harness has no
notion of a consumer that frees L1 space. The one planned run that failed did so on footprint (docs/34, difference 1); whether it
would fit as a working set is unknown.

### 7.2 The static half-capacity reservation

READ `tools/pe1_4_dse.py:136-140`: the lower half of the L1 is the PE's, the upper half the second port's, whether or not the second
port is used and however little it uses (its traffic source touches at most 4,096 words). It is a rule of the experiment tools, chosen
so that the two could not collide without any ownership in hardware (section 3.3). It halves the usable capacity of every run,
including the 45 target runs without traffic on port 1, and it is the direct cause of the one planned run that could not be derived.
It was reported (docs/34), not hidden, but it is a tooling assumption presented beside hardware results and should not be read as a
property of the L1.

### 7.3 Can ownership and reuse reduce the requirement without violating ordering?

ANALYSIS; nothing was run.

| Mechanism | What it needs | Ordering condition |
|---|---|---|
| Regions with an owner (a base, a length and a port, stated at run time) instead of a fixed half | the region concept of section 3.3; a check at request acceptance | none on its own: it only replaces the tooling rule by a stated one |
| Reuse of a result buffer after export | a release event for the L1 region: the consumer has taken the data | the next write to the region must not be accepted before the release, and the release not before the read that takes the data has delivered its last word. This is rule MO5 / MO6 (docs/17) one level up; today there is no such event because nothing consumes results from L1 |
| Reuse of an operand buffer after its last fetch | the last DMA-IN of the block has completed | the write that refills the region must come after that completion (CP1 in direction 0), which the DMA-IN controller of section 1 would report with an identifier |
| Any reuse at all, with per-bank commit order (section 3) | - | a region may be handed to a new owner only after the acknowledgment of the last write and the delivery of the last read of the old one; "a prefix is already valid" must never be used as a release condition |

So reuse is compatible with the ordering rules **if release is tied to completion events with identity**, which is exactly what
sections 1 and 2 find missing in direction 0. The capacity question therefore depends on M1 to M3 of docs/37 and is planned after
them (E2). **No L1 capacity is frozen**, and `config/pe14_candidate.yaml` (2 MiB) remains an assumption.

## 8. The small-M finding

Preserved as a major architecture finding of PE-1.4; none of its numbers is changed. MEASURED (`results/pe1_4/target.csv`; docs/33
findings 1 to 4; 64 x 64 BF16, twelve tiles of M x 128 x 64, RTL L1):

| M | Matrix utilisation | Total cycles | L1 bytes per 1,000 useful MAC, fresh / K x N resident | Ingress link utilisation, fresh / resident |
|---|---|---|---|---|
| 1 | 0.0098 | 2,448 | 2,062.5 / 229.17 | 0.3186 / 0.031 |
| 4 | 0.039 | 2,460 | 562.5 / 104.17 | 0.3317 / 0.0455 |
| 16 | 0.153 | 2,508 | 187.5 / 72.92 | 0.3828 / 0.1021 |
| 32 | 0.299 | 2,572 | 125.0 / 67.71 | 0.4479 / 0.1742 |
| 64 | 0.569 | 2,700 | 93.75 / 65.1 | 0.5689 / 0.3081 |

The array does 1 / 58 of its full-tile work at M = 1 in 0.91 of the time. No memory parameter changes that: the time of a tile is set
by K and by per-tile overhead, and the rows that M does not use are idle. Residency of the K x N operand cuts the traffic by a factor
of nine at M = 1 and leaves the utilisation where it was.

Recorded as **P0 research topics for PE-2** (to be investigated there; none is started, designed or implemented in the PE-1.4
closure, and nothing in `rtl/matrix/` is touched):

| Topic | Question for PE-2 |
|---|---|
| Flexible matrix partitioning | can the 64 rows be divided into independent sub-arrays at run time, so that a tile of M rows occupies M rows of hardware and the rest does other work? |
| Concurrent independent small GEMMs | can several small-M tiles with different operands run at once in one array, and what does that ask of operand delivery, the L0 banks and result writeback? |
| GEMV efficiency | M = 1 is a matrix-vector product: what organisation gives it a utilisation that is not 1 %? |
| Multiple expert contexts | several K x N operand blocks resident at once and selected per tile (the grouped-expert proxy shows the traffic pattern; no hardware capability exists) |

The memory-side inputs PE-2 will need from this phase are in `results/pe1_4/target.csv` and `reduced.csv` (traffic per tile, operand
reuse, descriptor lengths). The proxies remain proxies: no statement about an implemented expert, feed-forward or attention
capability follows from them.

## 9. CI and tool-version status

| Item | Status |
|---|---|
| GitHub Actions run `49230766232` on `8e431be` | **did not execute.** Every job was refused before it started, with the account message that recent payments had failed or the spending limit must be raised. It is neither a functional failure nor a pass, and it is recorded as neither: `results/pe1_4/ci_status.json` does not exist |
| Criterion 19 of docs/34 | open, for that reason alone |
| What was run locally instead (not a substitute) | the full `make pe1_4` steps, the regression of the earlier phases (186 historical runs identical; the CI-equivalent checks of PE-1.1 to PE-1.3), `tests/unit` |
| Verilator 5.020 container (the CI version) | `results/pe1_4/verilator_5_020.json` says verified; it was committed with `015cbb5`, the commit of the last RTL and tool change, and only results and documents changed after it. It was **not** run again at `8e431be`, because Docker was not running. To be run again when Docker is available |

Closure: docs/37, M5. Nothing is recorded until the jobs have actually run.

## 10. Summary of the gaps

| # | Gap | Priority | Kind | Section | Closure (docs/37) |
|---|---|---|---|---|---|
| 1 | The acceptance criteria used are not the original ones | - | scope | 0, docs/36 | C0 (decision D1) |
| 2 | No synthesizable DMA-IN descriptor-to-request path | P0 | correctness / interface | 1 | M1 |
| 3 | Transaction identity, epoch ownership and wraparound, resets other than the common one | P0 | correctness / interface | 2 | M2 (decision D2) |
| 4 | Commit order weaker than the proposed clause; not adopted, not decided | P0 | contract | 3.1, 3.2 | M3 (decision D3) |
| 5 | Illegal requests are served, with wrapped addresses; no error answer; no cross-port order; no region ownership | P0 | interface | 3.3 | M3 (decisions D4, D6) |
| 6 | The channels' stores are in the expensive organisation | P1 | cost | 4 | O1 |
| 7 | Write-channel refill path; R3 depth | P1 | timing risk | 5 | O2 |
| 8 | Width and throttle were not kept apart; no 256/128 or 256/64 hardware result | P1 | evidence | 6 | E1 |
| 9 | Capacity argued from footprint under a tooling reservation | P1 | evidence | 7 | E2 |
| 10 | Small-M utilisation | P0 for PE-2 | architecture finding | 8 | recorded; not PE-1.4 work |
| 11 | CI did not run; container not revalidated | - | process | 9 | M5 |
| 12 | Verification asked by the original plan and not done: 10 of the 18 seeded-bug categories not or only partly covered, no cover properties, no end-to-end formal path, no forward-progress analysis | - | verification | docs/36 sections 3 and 4 | M4 |
| 13 | Evidence asked by the original plan and not produced: analytical and cycle models with calibration, capacity-sensitive workloads, 20 held-out target workloads, macro feasibility report, Pareto comparison, PE-1.5 plan | - | evidence | docs/36 sections 3 and 6 | E2 to E7 |
