# 191. PE-2 memory ownership: contract assessment of multiple reusable arenas (documentation only)

> Status: **CONTRACT-DESIGN ASSESSMENT FOR THE JOINT REVIEW** (owner, docs/187 item 6). Multiple reusable arenas (OA-2 of docs/184) are examined as the next contract-design alternative; whole-band sealing (OA-1) is RETAINED as the baseline; fine-grained suballocation (OA-3) is not pursued. **Nothing was run. Every number is DERIVED by arithmetic on committed parameters under assumptions stated beside it, as a lower bound or a count; none is a simulated, modelled or measured result, and none says that an architecture schedule fits.** L1 capacity (512 KiB, 8,192 words) and the region table (8 entries) are not increased; the generation width (4 bits) is not changed; the approved ownership contract (docs/60 revision 5) is not modified; no manager port is selected (alternatives MP-1 to MP-4: docs/190 section 1). No PE-2 RTL exists. AR-1 stays OPEN.
>
> This document REFINES docs/184 section 3.2 and corrects one of its counts (section 3.3 below).

## 1. Fixed facts (docs/167, docs/184 section 1, docs/128 section 6, docs/101 section 10.4)

| fact | value |
|---|---|
| one K-block of a FULL product at 64 x 64, K-block k = 128 | A slice 256 words, B slice 256 words: 512 words (32,768 B) |
| result tile | 256 words; reference set (Architecture B) 2 words |
| system-side endpoint into the L1 | 4 words (256 B) per cycle: a 512-word block takes at least 128 cycles to refill |
| L1-to-L0 DMA-IN | 4 words per cycle: at least 128 cycles per block |
| L0-to-engine feeder | one load port, 128 beats per block (64 A + 64 B) |
| array interval of a non-final block | k = 128 cycles. **The load path has no slack against the array even at its lower bound** (docs/128 section 6) |
| long product | K = 32,768: 256 K-blocks |
| sequencing (PROPOSED, docs/112 section 3) | in order; at most TWO commands of a partition past IDLE (one in OFFER / RUN / DRAIN, the next in PREP) |
| a region | readable only after its SEAL; released whole; its range reusable only when FREE |

## 2. Four lifetimes that the ring keeps apart

The owner's three, plus the L1's own, which is the one entries and bytes are counted in (arch:92 section 7).

| lifetime | begins | ends | owned by | in a ring it is |
|---|---|---|---|---|
| **logical allocation** (the data of one block's operand slices is needed in the L1) | its words are refilled | the block is LOADED into its operand contexts (later only if a reclaimed context must load again) | plan (declared), runtime (enforced) | the shortest; about one refill plus one DMA-IN |
| **command authorization** (the PE may issue for the region on behalf of a command) | the command naming it is accepted | that command's retirement (AUTH-4) | PE | longer than the data need: until the block has left the array (`blk_done`) and its completion is issued. The PE's authorization OF AN ARENA is the union over the commands naming it |
| **region-entry lifetime** (the entry and its whole range are held) | ACQUIRE accepted, before any data | FREE: RELEASE, then no request outstanding and no port flushing | the manager port | the longest: it adds the fill before the first read and the retirement after the last |
| **transaction** (the product) | FIRST admitted | the product's retirement (docs/183 PA-P5) | runtime; PT in the PE | spans many arena generations |

Containment required by the contract: data need within the PE's authorization of the arena, within the region-entry lifetime. **A product's completion cannot wait for its arenas to be FREE** (retirement is conditional and can be unbounded, DP-3, DP-5), and **admission accounting cannot stop counting an entry at the product's completion** (the range is not reusable until FREE). So an entry has a state the accounting must know between the two: RELEASED-NOT-FREE, charged to no product and available to none. docs/183 PA-U1 and PA-U6 say the two lifetimes differ; this accounting state is the consequence and is a proposed addition (RA-6 below).

## 3. FULL mode, one long product: the proposed mapping

### 3.1 The arena

| | proposal for review |
|---|---|
| content | the A slices AND the B slices of **n consecutive K-blocks** of the product, as disjoint word ranges of one region: 512 n words |
| writer class | the system-side port (all of it is refilled); never mixed with PE-written data |
| seal | once, after all 512 n words are written |
| readers | the PE port (DMA-IN) |
| release | once, after the last command naming a range of it has retired |
| destination | a separate region, PE-written (docs/184 section 5) |
| reference set | 2 words, either inside the product's FIRST arena or in its own entry (docs/190 section 3) |

### 3.2 Arena states that exist at once in steady state

Let the running block be block i, in an arena X.

| arena | state | why it must exist at that moment |
|---|---|---|
| X (holds block i and possibly later ones) | SEALED, authorized, being read for the blocks after i | the running block's command has not retired (AUTH-4); the next blocks are loaded from it |
| X+1 | WRITING (being refilled), or SEALED and waiting | a region is unreadable until sealed, and refilling 512 n words takes at least 128 n cycles: it must be under way while X is consumed or the stream stops at every arena boundary |
| X-1 | RETIRING (released, not yet FREE) | its range is not reusable before FREE; an arena cannot be reused in the cycle it is released |
| one more | FREE | margin: the entry the next ACQUIRE will name while X-1 is still RETIRING |

**Ring size r: 3 at least, 4 with one arena of margin** for a retirement that is not prompt. No count below assumes reuse before FREE.

### 3.3 Why n = 1 is not enough at the load path's rate (correction of docs/184)

docs/184 section 3.2 derived "ring 3 to 4" for one arena per K-block from the sequencer's two commands past IDLE. That count is right for CORRECTNESS with one block prepared at a time; it is not a count for the rate the load path can sustain, and docs/184 did not say so.

| step for one block, one arena per block | lower bound |
|---|---|
| refill 512 words into the arena, then SEAL | 128 cycles |
| DMA-IN 512 words from the sealed arena to the L0 | 128 cycles (cannot start before the seal: PM-3) |
| feeder load into the contexts | 128 beats (may overlap the DMA-IN; not assumed either way) |
| **serial preparation of one block** | **at least 256 cycles**, against an array interval of 128 |

So with n = 1 and preparation started only for the one command in PREP, the stream is bounded by about one block per 256 cycles, half the load path's own lower-bound rate. To reach the load path's rate the refill of the block after next must be under way while the next block is being read: three blocks' regions are then active ahead of or at the running block, and either

| way | what it needs | where it conflicts |
|---|---|---|
| (a) one arena per block, refill started two blocks ahead | ring: refilling, being read, authorized by the running block, RETIRING = **4 at least, 5 with margin** | the sequencer's two commands past IDLE (docs/112 section 3): the third command would have to issue system operations before PREP, which docs/183 PA-A3 does not allow. Or the refill is upstream's (MP-2) |
| (b) **n >= 2 blocks per arena** | ring 3 at least, 4 with margin (section 3.2): the next arena refills (128 n cycles) while this one is consumed (at least 128 n cycles): matched at the lower bound, with the same zero slack the load path already has | commands of several blocks name ranges of ONE arena: needs shared readers (docs/190 MC-2). The arena's acquisition cannot belong to one EXECUTE's `fetch` (section 5, gap G-1). Start-up: the first block waits for 128 n cycles of refill |
| (c) accept the lower rate | ring 3 to 4, n = 1 | throughput; not quantified beyond the bound above |

**Proposed for review: (b) with n = 2 as the starting point.** n = 2 or 4 are the arena sizes of the recorded PE-1.5 stream plans (docs/64; docs/67 section 8), which is the only RTL-simulated precedent, for tile workloads and not for products.

### 3.4 Entry and byte accounting, FULL, one long product, n = 2, r = 4

| class | object | entries | L1 words | other storage | held from .. to |
|---|---|---|---|---|---|
| **operands** | ring of 4 arenas of 2 blocks (A and B slices together) | **4** (3 in use or retiring + 1 free in steady state) | 4 x 1,024 = 4,096 reserved ranges (3,072 if the free arena's range is not reserved while FREE: a FREE entry has no range) | L0: the block being transferred and the block being loaded, up to 2 x 512 words of the 4,096; operand contexts: 2 per buffer, DEDICATED | region-entry lifetime per arena generation: ACQUIRE .. FREE |
| **metadata** (Architecture B) | reference set | 0 (riding in the first arena) or **1** (own region; can be released after it is consumed, then RETIRING .. FREE) | 2 | reference registers and running maxima 512 B, DEDICATED, FIRST .. product retirement | delivery region: ACQUIRE .. FREE; registers: docs/183 PA-R14 |
| **output** | destination of the product | **1** | 256 | result FIFO 1,024 B DEDICATED; result tile 256 words in the L0 from commit to read-out | ACQUIRE before the first block .. FREE after seal, optional drain, release. **Held for the whole product although written only at its end: this is the finishing reserve** (arch:82 RP-3) and must not be acquired late |
| **staging** | none in the L1 (no cut-through; staged data IS the arena content) | 0 | 0 | DMA ingress 1,024 B, read-out response store 1,024 B, L1 channel stores 4,096 B, DEDICATED | per transfer |
| **outstanding transactions** | per arena generation: 1 ACQUIRE, 1 refill operation (or one per slice), 1 SEAL, DMA-IN read requests for 2 n slices, 1 RELEASE, QUERY until FREE. Per product: read-outs and 1 SEAL of the destination | 0 | 0 | against the candidate's limits: external 2 in flight / 4 credits; DMA-IN 4 accepted, 2 issued; L1 4 read + 4 write requests per port; endpoint control queue 4 | issue .. response accounted. They are what keeps an arena RETIRING |
| accumulators, product record, command table | - | 0 | 0 | DEDICATED | product lifetime |
| **total** | | **5 or 6 of 8** | 4,354 (4,096 + 256 + 2) of 8,192 | | margin: 2 or 3 entries, 3,838 words |

General form, for the review to vary: entries = r + 1 (+ 1 for an own reference region); words = 512 n r + 256 + 2 <= 8,192, hence **n r <= 15**. Examples: (n, r) = (2, 4): 4,354 words; (4, 3): 6,402; (4, 4) does not fit; (1, 5): 2,818. Entries bind for small n, bytes for large n.

**Generation behaviour of this mapping:** a K = 32,768 product has 256 / n arena generations; with r entries each entry sees 256 / (n r) of them: 32 for (2, 4), 21 or 22 for (4, 3). Both exceed the detector's range of 16: **wraparound inside one product remains the normal case**, and section 6 applies in full.

## 4. Conditions under which A and B slices can share an arena (validated against the contract text)

| # | condition | holds for a streamed long product? | fails when |
|---|---|---|---|
| S-1 one writer port (docs/60 PM-2) | both slices are refilled through the system-side port | yes | one operand is a result this PE wrote (port 0) and the other is refilled: different writer ports, never one region (arch:92 CR-5) |
| S-2 one seal (PM-3, AQ-2) | nothing in the arena is needed before all of it is written | yes: a block's `start` needs BOTH its contexts loaded, so neither slice of a block is useful before the other; for n > 1 the first block waits for the later ones (start-up only) | one operand is available long before the other and could be loaded ahead (then sharing delays it) |
| S-3 one release (AQ-4) | all of it stops being needed together | yes: each block has its own A slice and its own B slice, both dead when the block's command retires; the arena dies with its last block | an operand reused across jobs (a B block used by several tiles; `SAME`; a resident handle): its lifetime exceeds the other's, and sharing pins the whole arena for the longer one |
| S-4 ranges disjoint and inside the entry (AUTH-2, AUTH-3) | A range and B range are disjoint sub-ranges, each bound-checked overflow-safely | yes by construction of the plan | - |
| S-5 the commands may name them (docs/190 section 2) | one EXECUTE names both ranges of one entry (legal even under MC-1); for n > 1, several EXECUTEs name ranges of one sealed arena | **only under MC-2 or MC-3** for n > 1 | under MC-1 (exclusive) n > 1 forces each block to wait for the previous block's retirement |
| S-6 the acquisition is expressible (section 5, G-1) | the arena is acquired once for all slices | **not with docs/115 as written** | two `fetch` = 1 descriptors naming one entry are two ACQUIREs: the second is refused INUSE |
| S-7 same partition, or lockstep | both slices belong to one partition's stream | yes in FULL | SPLIT: the two halves' A slices and a shared B may share only in the lockstep of RES-4; two unrelated products never share an arena (different release times) |
| S-8 identity | sharing an arena says nothing about tensor identity | - | never a ground for reference pairing (docs/183 PA-R13) |

Conclusion: **A and B of the same K-blocks of one streamed product can share an arena under S-1 to S-4, which hold by the nature of a stream, provided S-5 and S-6 are resolved at the command level.** Sharing is NOT available for a reused or resident operand, for a PE-produced operand, or across unrelated products. Without sharing the ring doubles (entries 2 r + 1 or more: 7 to 10), which the eight-entry table does not carry for r >= 4.

## 5. Gaps this mapping exposes in the proposed command interface (docs/115; nothing is edited)

| # | gap | alternatives (none selected) |
|---|---|---|
| G-1 | an arena shared by A and B, or by several blocks, cannot be acquired by an EXECUTE's `fetch` = 1 source (one ACQUIRE, one REFILL, one SEAL per descriptor) | (a) arenas are prepared upstream and EXECUTEs name `fetch` = 0 ranges with the arena's generation (manager alternative MP-2); (b) an arena-level operation in the PE's command interface (acquire, refill, seal a region; later EXECUTEs name ranges of it; release when no accepted command names it), under MP-1 or MP-3; (c) keep `fetch` per descriptor and give up sharing |
| G-2 | refill-ahead beyond the command in PREP | follows from G-1: under (a) the depth is upstream's; under (b) the arena operation is its own command and is not bound by the two-commands-past-IDLE rule of EXECUTEs |
| G-3 | who observes FREE and names the next entry | under MP-2 upstream; under MP-1 / MP-3 the PE, by QUERY |
| G-4 | RELEASED-NOT-FREE as an accounting state (section 2) | RA-6 |

## 6. Reuse must not alias: the complete list of paths, and what each rests on

Requirement (owner): storage and identity reuse cannot alias any live stale command, reference or response. **Context invalidation (docs/183 PA-C4; docs/190 section 4) closes one path of eleven. It is not a proof of generation-wraparound safety.** The table lists every path found by reading; "rests on" says whether hardware, a proposed PE clause, or an assumption on someone else carries it.

| # | stale thing | how reuse could alias it | excluded by | kind | standing |
|---|---|---|---|---|---|
| AL-1 | a data REQUEST of the old generation still in flight | it commits into, or reads from, the reused range | retirement: the entry is not FREE while any request of it is outstanding (docs/60 AQ-5, TK-4) | L1 hardware, independent of tokens | property B4 / OI-6: part of OB-3, compositional proof proposed, MANUAL REVIEW PENDING |
| AL-2 | a TOKEN of the old generation held by the PE | presented after the entry has wrapped to the same generation value: accepted | the PE holds a token only inside a command authorization and drops it at retirement, flush and reset (docs/183 PA-U8) | proposed PE clause (V) | no RTL; Stage 7 / 8 |
| AL-3 | a TOKEN of the old generation held by anyone else (the issuer, another PE behind the system-side port) | as AL-2 | TK-2 | **environmental assumption**; the detector covers 16 releases of the entry and no L1 reset | **UNVERIFIED** (arch:92 IG-3) |
| AL-4 | CONTENT in an operand context loaded from the old generation | matched by identity (entry, generation, range) to a new command | docs/183 PA-C4 (alternatives CI-1 to CI-3, docs/190 section 4) | proposed PE clause (V) | no RTL. Under MP-2 CI-1 additionally needs AL-5's guarantee |
| AL-5 | an accepted, not yet executed COMMAND whose descriptor names (entry, generation) | the region is released and re-acquired until the generation value recurs before the command runs: its reads are accepted and return other data, undetected | a region is not released while an accepted command names it (AUTH-8: "RELEASE is issued only when no accepted command names the entry") | PE clause if the PE decides the release (MP-1, MP-3); **issuer guarantee if upstream does (MP-2)** | no RTL; under MP-2 UNVERIFIED |
| AL-6 | a RESPONSE, completion or data word of a retired command | matched by tag to a new outstanding item | retirement only after every outstanding item is accounted for (docs/183 PA-O5), so nothing of a retired command remains; tags unique among outstanding items (S-G1); AUTH-6 | proposed PE clauses | no RTL; the alignment of the PE's and the endpoint's accounts is OB-8, NOT ESTABLISHED |
| AL-7 | the same across a PE RESET | the tag space restarts; a pre-reset response carries a tag just reissued | the flush handshake leaves nothing of port 0 in flight before it issues again (docs/60 FL-3, FL-6) for the L1 side; `x_flush` for the external side (EXT-E); or a tag epoch | L1 hardware for its side; endpoint guarantee; or a new mechanism | L1 side under OB-2 / OB-3's standing; external side OB-8; the choice is open (docs/190 section 5) |
| AL-8 | a REFERENCE set made for another written state | paired with the operand's current state; if it still bounds the data the product is VALID and indistinguishable | inside the PE: references are written once per product and never reused across products (docs/183 PA-R2, PA-R14). The pairing itself: IO-G | PE clause for the registers; **nothing for the pairing** | **IO-G OPEN: no mechanism, no proof, no RTL.** An arena generation identifies a refill, not a tensor state, and cannot carry this |
| AL-9 | an L0 slot's old content | read by a job after the slot was rewritten, or the reverse | a slot is overwritten only after the last accepted job reading it has finished (S-G6, X-6) | proposed PE clause | no RTL |
| AL-10 | a QUERY answer (FREE) that is no longer true | two deciders acquire the same entry or overlapping ranges | the L1 refuses the second ACQUIRE (INUSE, OVERLAP): safe, but a refusal is a fault of an accepted command if the PE decided. Prevented by one decider per entry | L1 hardware for safety; plan or issuer for the absence of faults | - |
| AL-11 | anything, across an L1 RESET | generations restart at zero: every old token equals a current one | every holder drops its tokens at the reset (TK-2, RS-8); "no detection is claimed across an L1 reset" | **environmental assumption** | UNVERIFIED |

**Standing of generation-wraparound safety under a ring: NOT ESTABLISHED.** Hardware carries AL-1 and the L1 side of AL-7 (under a review that is pending). AL-2, AL-4, AL-6, AL-9 are proposed PE clauses with no RTL. AL-3, AL-5 under MP-2, AL-8 and AL-11 rest on assumptions about parties the PE cannot check, and AL-8 has no mechanism at all. A ring makes wraparound routine (section 3.4), so each of these is exercised in normal operation, not in a corner. This is why IO-G stays a gate before Stage 7 and why no generation width is proposed: a wider generation enlarges the detector of AL-3 and AL-5 and does nothing for AL-8.

## 7. SPLIT, two products: admission and resource constraints

**Two individually legal products need not be admitted together.** Whether the second is admitted while the first is live is an admission decision over shared resources; legality of each command (docs/183 PA-A1) does not imply it. Entries are not the PE's to count (PA-A8): the entry part of the decision is the system-level admission protocol's, in entries and ranges from ACQUIRE to FREE; the PE-local part is the list below.

### 7.1 What two streams share, and the constraint each imposes

| shared resource | per stream, section 3 mapping | two unrelated streams | constraint |
|---|---|---|---|
| **region entries (8)** | ring r + destination 1 (+ reference region) | 2 r + 2: **8 at r = 3 with no free arena, no reference region, no resident handle; 10 at r = 4** | binding. Disjoint entry sets per product, each sufficient for its product to FINISH (its ring and its destination), fixed at admission: then neither product waits for an entry the other holds and no circular wait arises from entries (arch:82 RP-1, RP-3) |
| L1 words (8,192) | 512 n r + 258 with FULL-size blocks as an upper bound for a half | 2 (512 n r) + 2 x 258 <= 8,192 gives n r <= 7: (n, r) = (2, 3) fits, 6,660 words; (1, 4) fits; (2, 4) does not | binding together with entries: at r = 3, n is at most 2. A half's blocks are smaller than a FULL block (the exact SPLIT slice sizes were not derived for this document), so this is an upper bound on the need |
| operand contexts | A contexts are per half; B0 and B1 separate for unrelated products | no sharing | none beyond RES-8 |
| the load port (one) | 128 beats per FULL block | time-shared by the two streams | each stream's rate is at most its share of one port. The per-stream figures of section 3.3 do not hold for two streams at once |
| external operations and credits | candidate 2 in flight / 4 credits | one pool for both streams | MODEL-ONLY evidence (docs/120): under 2 / 4 at latency 128 the SPLIT arrangements lose 67 to 75 %; 4 / 8 is the PROPOSED starting profile, not validated. A refill of one stream can hold the credits the other needs: the reserve rule of the endpoint (`CRM`) matters |
| control operations | 3 per arena generation plus QUERY | doubled, through one control channel and one endpoint control queue (4) | cost in cycles unknown |
| result path, converter bank (one in the candidate) | used at finalization only | rows of two finalizing products alternate (`CARB`) | delay only (docs/183 PA-I4) |
| mode | - | SPLIT must be the mode; it changes only when nothing is live (RES-7) | a second product needing SPLIT while a FULL product is live waits behind it, holding nothing but its table entry |

### 7.2 Admission alternatives for the second product (none selected)

| alternative | rule | entries | consequence |
|---|---|---|---|
| **SA-1 serialize** | at most one long product per PE (`one_product_per_pe`, the existing fallback) | 5 to 6 | SPLIT is unused for long products; always expressible; throughput of two short halves forgone |
| **SA-2 halves of one product sharing B** | the second partition is admitted only as the other half of the same logical product (RES-4 lockstep) | one ring for both halves' A slices and the shared B: r + 2 destinations = 5 to 6 | the only two-partition case with margin; the two halves are not independent (a stall of one stalls the shared B) |
| **SA-3 symmetric, minimum rings** | two unrelated products, each r = 3, n <= 2, entry sets disjoint and fixed at admission | 8 of 8 | zero margin: no free arena, so every arena boundary of each stream waits for a FREE; no resident handle; references must ride. Requires a prompt-retirement guarantee from every reader port that nobody has (DP-3; OB-8). **Legal at the L1; not robust** |
| **SA-4 asymmetric** | the first product keeps its ring (r = 4); the second is admitted with what remains: ring 2 + destination | 5 + 3 = 8, or 5 + 2 with a ring of 1 | the second stream runs without overlap of refill and consumption (it waits for FREE at every arena): slower by an amount not quantified. Entry sets disjoint, so no circular wait |
| **SA-5 conditional** | the second product is admitted only when the system-level admission can reserve a full set (r + 1) for it; otherwise it is not admitted (it waits upstream, holding nothing in the PE) | first product's 5 to 6, then the second's when free | the general form of SA-1: the second product never holds a partition while waiting for entries, which is what arch:82 RP-5 asks. With 8 entries and r = 4 the condition is never true while a long product is live |

**PE-side requirement common to SA-2 to SA-5 (proposed, RA-7):** a FIRST is not accepted into a partition in order to wait there for L1 entries. Once accepted, a product holds its partition and its accumulator context without bound (RES-9); if what it waits for can only be freed by the other product's progress through a shared resource, that is the hold-and-wait arch:82 RP-5 excludes. The PE cannot see entries, so the rule is expressed as an issuer guarantee with a PE-visible consequence: every region a FIRST names for its ring and its destination is already reserved for that product by the admitting party; an ACQUIRE refused INUSE or OVERLAP for an accepted command is a FAULT (docs/183 PA-O3), never a wait.

## 8. Proposed clauses for the joint review (additions to docs/183; nothing is in force)

| id | class | clause |
|---|---|---|
| RA-1 | V + G | an arena is one region holding the operand slices of consecutive blocks of ONE product (or of the two halves of one product in lockstep), written through one port, sealed once, released once. The PE reads a slice only inside a command authorization naming its range |
| RA-2 | V | no slice is read before the arena's seal and none after the PE's last authorization of the arena has ended; the PE never treats an arena as reusable before it has been observed FREE by whoever names the next ACQUIRE |
| RA-3 | G | the plan fixes n, r and the entry set of a product before its FIRST; the ring includes at least one arena's worth of entries in RELEASED-NOT-FREE at all times (r >= 3); no count assumes reuse at RELEASE |
| RA-4 | V | A and B slices share an arena only under S-1 to S-7 of section 4; a reused, resident or PE-produced operand is never placed in a stream arena |
| RA-5 | V + G | nothing that names an arena generation outlives the PE's authorization of that arena: tokens (AL-2), context identities (AL-4), queued descriptors (AL-5), outstanding items (AL-6). The parts the PE cannot enforce (AL-3, AL-5 under upstream release, AL-11) are named issuer guarantees with owners |
| RA-6 | V | accounting distinguishes, per entry: held by an authorization; RELEASED-NOT-FREE (charged to no product, available to none); FREE. A product's completion does not wait for FREE; nothing is admitted against an entry that is not FREE |
| RA-7 | V + G | no FIRST is accepted to wait for L1 entries (section 7.2) |
| RA-8 | - | reference identity is NOT provided by arenas (AL-8); IO-G unchanged |
| RA-9 | - | the baseline remains whole-band sealing (docs/184 OA-1) for everything with one natural fill and one release: resident read-only operands, reference sets with their own region, destinations, products short enough to be one unit (K <= 1,920 at 512 KiB with both operands inline) |

## 9. What this assessment does not establish

- That the mapping of section 3 works in RTL or in a model: it is arithmetic on proposed text. No rate, latency or throughput is claimed beyond the stated lower bounds; service latency of the external side is not included anywhere (the analytical latency-hiding figures of docs/107, 53 KiB at latency 128 and 118 KiB at 512, would add about two and four blocks of refill-ahead and are not folded in).
- That eight entries suffice or do not suffice for any architecture schedule; AR-1 is OPEN. SPLIT slice sizes were not derived.
- Generation-wraparound safety (section 6): NOT ESTABLISHED.
- A manager port, a choice among MC-1 to MC-4, CI-1 to CI-4, SA-1 to SA-5, or the gaps G-1 to G-4.
- Anything about attention operands, a key-value cache, partial results or shard reduction.
- Any change of capacity, table size, generation width, the approved ownership contract or RTL.
