# 184. PE-2 memory ownership: local feasibility of the three ownership alternatives (assessment, documentation only)

> Status: **ASSESSMENT FOR THE JOINT CONTRACT REVIEW** (owner, docs/180 item 7). Written from committed `aix-pe` content and from `aix-arch` read only at the pinned commit `b8954259d87acd74c7bde61538b438d237998406` (`docs/92` including its section 10, `docs/82`, `docs/88`, `docs/61`; `git show`, nothing written there). **Nothing was run: no simulation, model run, solver or synthesis. Every count below is DERIVED by arithmetic on committed parameters under an assumption that is stated next to it; none is a measured, modelled or simulated result, and none is a statement that any architecture schedule fits.** No region-table expansion, L1 capacity change, generation-width change or new RTL mechanism is proposed. Ownership safety is not weakened and no instantaneous reuse is assumed anywhere. No alternative is selected: obligation AR-1 stays OPEN and region mapping stays a major architecture feasibility blocker (arch:92 section 10). Architecture A normative; B56/S24 the design direction; no PE-2 RTL exists.

## 1. Fixed facts used (all from docs/167; classes as there)

| fact | value | class |
|---|---|---|
| L1 | 8 banks x 1,024 words x 64 B = 512 KiB = 8,192 words; implementation-correlated candidate. Architecture target 1 MiB (16,384 words) reported separately; neither replaces the other | RTL-CONFIG; CF-10 |
| region table | 8 entries (`L1OWNR`); generation 4 bits (`L1OWNGW`); working values, unchanged | RTL-CONFIG |
| ownership contract | docs/60 revision 5, APPROVED, implemented behind `L1OWN`; verification QUALIFIED (OB-2 established-composed, qualified; OB-3 review pending). A region: one word range, one manager port, ONE writer port, reader ports; readable only after SEAL; released WHOLE; reusable only when FREE (after RELEASE, no request outstanding, no port flushing). No incremental visibility, no partial release | CONTRACT, APPROVED |
| L1 ports | 2: port 0 the PE, port 1 the system side | RTL-CONFIG |
| operand contexts | 2 per buffer (A, B0, B1): six, 19,456 B each, DEDICATED | RTL-CONFIG |
| objects at 64 x 64 | A block of one K-block (64 x 128 BF16) 256 words; B block 256 words; both 512 words; result tile (64 x 64 binary32) 256 words; reference set (Architecture B) 2 words | DERIVED |
| link | 4 words per cycle (256 B per cycle) on the PE-side interfaces | RTL-CONFIG; CF-11 |
| sequencing (PROPOSED) | in order; at most two commands of a partition past IDLE (one running, the next in PREP); NCMD = 8 proposed | docs/112 section 3 |
| long product | K = 32,768 = 256 K-blocks of 128; its A operand alone is 65,536 words = 4 MiB | DERIVED |

**An authorization entry is not a logical allocation.** One entry holds any number of objects that share a writer port, a visibility (seal) time and a release time (arch:92 IG-1). Objects that differ in any of the three need different entries or cannot be expressed. Every entry count below is a count of such GROUPS under the grouping stated in its row, not a count of objects; a logical-allocation count bounds it neither from above nor from below.

## 2. Storage classes, accounted separately

Only the L1 is under the region table. Nothing in the other rows consumes an authorization entry, and none of them may be used to hold what the ownership contract requires the L1 to hold.

| class | size at 64 x 64 | owner | held from .. to | authorization entry? | what an ownership alternative changes |
|---|---|---|---|---|---|
| **L1** (operand, reference and destination regions) | 8,192 words | the manager port per region (upstream decides entry and range; docs/183 PA-U3 for who acquires) | ACQUIRE .. FREE, the whole range, RETIRING included; not arrival .. last read | **yes: one per region** | everything in sections 3 to 5 |
| **L0** (PE-local, word-addressable, not under the region table) | 4,096 words = 256 KiB = 8 K-blocks of operands | TI (PROPOSED); in recorded runs the imported planner | operands: DMA-IN descriptor issued .. feeder has loaded the context and the last accepted job reading the slot has finished (S-G6); result tile: rows committed .. read-out completed | no | nothing directly; a longer L1 fill-then-seal unit does not need more L0, since the L0 is filled per block from a sealed region in every alternative |
| **operand contexts** (DEDICATED) | 6 x 19,456 B = 116,736 B | OCM (PROPOSED) | RESERVED .. released (docs/183 PA-C1 to PA-C5) | no | identity of a context under reuse of arenas: docs/183 PA-C4 |
| **accumulator state** (DEDICATED) | 24,576 B at W = 48 (production default); 28,672 B at W = 56 (direction) | the engine; under B also PT | single job: first term .. row drain. Under B: FIRST's launch .. last row's drain, or abort. Never spilled into L0 or L1 (docs/128 section 1) | no | nothing: a product is never suspended into memory in any alternative |
| **metadata** (Architecture B) | reference registers and running maxima 512 B, DEDICATED; delivery: 2 L1 words per product | producer and issuer deliver; the PE consumes | registers: write before FIRST .. retirement or reset. L1 delivery region: as its descriptor says | the delivery region: yes, unless it shares an operand's region (docs/183 PA-U5) | whether the reference source needs its own entry |
| **outputs** | result FIFO 1,024 B (DEDICATED); result tile in the L0 256 words; destination region in the L1 256 words per tile | engine; TI; the destination's manager | FIFO: drain .. writeback. L0: commit .. read-out complete. L1: ACQUIRE before the first block .. FREE after seal, optional drain and release | the L1 part: yes, in its own writer class (PE port), never shared with refilled data | how many results share one destination region (`seal` on the last only) |
| **staging buffers** (DEDICATED link stores) | DMA ingress 1,024 B; read-out response store 1,024 B; L1 channel stores 4,096 B | hardware | per transfer | no | none. There is NO separate staging allocation in the L1: staged data is the content of an acquired region and readable only after its seal (arch:92 CR-8) |
| **outstanding transactions** | candidate limits: L1 requests 4 read + 4 write per port; DMA-IN 4 accepted, 2 issued; read-out 4 started; external 2 + 2 in flight, 4 credits (profile 2 / 4; 4 / 8 is the PROPOSED starting profile, not validated) | TI, SOI, the L1 channels | issue .. response accounted | no. But they are what keeps a region RETIRING: FREE needs none outstanding | the number of control operations per unit of data and how long an entry stays RETIRING |
| command table, product records, issuer tables | NCMD entries; sizes NOT SPECIFIED | CQ, PT, TI, SOI (PROPOSED) | acceptance .. retirement | no | none |

## 3. The three alternatives against the approved contract

Names as preserved in arch:92 section 10. "Local" means: seen from one PE, with the PE-2 command organisation as proposed (docs/112, docs/115, docs/128, docs/183); it does not mean a system schedule.

### 3.1 OA-1: whole-band sealing and release

A unit is filled completely through one port, sealed once, read any number of times, released whole.

| question | finding | basis |
|---|---|---|
| inside the approved contract? | **YES, as it stands.** It is the contract's native shape | docs/60 AQ-2, PM-3, AQ-4 |
| what fits one unit, in bytes | a unit must fit the L1 with everything else that is live. For a product whose A and B operands are both delivered inline, with one destination and one reference set: 512 n + 256 + 2 <= 8,192 words gives **n <= 15 K-blocks, K <= 1,920** at 512 KiB; n <= 31, K <= 3,968 at the 1 MiB architecture target. **A product of K = 32,768 cannot be one fill-seal-release unit at either capacity** (its operands are 131,072 words) | DERIVED |
| a long product under OA-1 alone | needs a sequence of bands. A new band's range may not overlap a range that is WRITING, SEALED or RETIRING, so the next band cannot be acquired over the current one: two alternating band regions are needed, each at most half of the operand space. That is OA-2 with large arenas | docs/60 RG-2; DERIVED |
| entries per live product | operand region(s) 1 (A and B grouped: same port, same seal, same release) or 2; reference set 0 (inside the operand region) or 1; destination 1 (PE writer class). **2 to 4.** SPLIT with a product in each half: 4 to 8. Resident handles are further entries (NRES, proposal 4), one per separately released resident region | DERIVED under the stated grouping |
| operand contexts | the two contexts of a buffer turn over the K-blocks of the sealed band; no entry is acquired or released per block; a context's identity (entry, generation, range) is stable for the whole region lifetime, so reuse by identity is safe inside the authorization (docs/183 PA-C4) | docs/112 section 4 |
| generation behaviour | one generation per band. A reference set delivered in or beside the band region lives under the same generation as the operand it bounds, so the L1's detector covers the pairing as far as a 4-bit detector can (within 16 releases, no L1 reset). It is still not identity (IO-G) | docs/60 TK-3, TK-7 |
| start-up | nothing of the band is readable before the seal: the first K-block waits for the whole band. At 4 words per cycle a 15-block band of both operands is 7,680 words = 1,920 cycles of link time before the first read, as a lower bound on the wait (service and latency not included) | PM-3; DERIVED lower bound |
| retirement | one RELEASE per band; RETIRING until no request is outstanding. Rare, so its latency matters little; the bytes stay reserved until FREE | AQ-4, AQ-5 |
| what it suits locally | resident read-only operands (a stated target of the contract, docs/60 section 16); reference sets; destinations holding one or several results; short products | - |
| what it does not give | load - compute overlap across a band boundary; on-demand copies; per-block release; any product longer than the unit | arch:92 section 4 |

### 3.2 OA-2: multiple reusable arenas with independent lifetimes

A small set of regions, each filled, sealed, read and released on its own and reused in turn. This is the shape of the recorded PE-1.5 stream plans (arenas of the blocks of 1, 2 or 4 consecutive tiles; RTL-SIMULATED with 8 entries as 6 operand + 2 result, docs/67 section 8; MODEL in docs/64). Those plans are for `aix-pe`'s own tile workloads; no long product and no Architecture B run exists.

| question | finding | basis |
|---|---|---|
| inside the approved contract? | **YES, as it stands**, as one region per separately released unit | arch:92 section 10 |
| minimum ring per operand stream, one arena per K-block | the sequencer keeps two commands of a partition past IDLE: the running block (its region stays authorized until the command retires, AUTH-4, although the data is already in a context) and the next block in PREP (its region being filled, sealed and read). A released arena is not reusable until FREE. So the ring needs: 1 authorized by the running block + 1 for the block in PREP + at least 1 RETIRING = **3 at least; 4 gives one arena of margin for retirement that is not prompt.** Fewer than 3 is expressible only by waiting for FREE before each ACQUIRE, that is by giving up the overlap of load and compute | DERIVED from docs/112 section 3, AUTH-4, AQ-5; **an assumption of this count: A and B of one block are grouped in one arena** (same port, sealed and released together). Ungrouped, the ring doubles |
| entries, FULL, one long product | ring 3 to 4 (grouped) + destination 1 + reference set 0 to 1 (it is consumed before FIRST and can be released early, or ride in the first arena) = **4 to 6 of 8**. Ungrouped A and B: 6 to 8 + 1 + 0 to 1 = **7 to 10: at or over the table** | DERIVED |
| entries, SPLIT, two unrelated long products | 2 x 3 (grouped, no margin) + 2 destinations = **8 of 8 with no spare entry, no margin for slow retirement, no resident handle, and the reference sets riding in operand arenas.** With margin or ungrouped it does not fit 8 | DERIVED |
| entries, SPLIT, halves sharing B | the two A streams and the shared B stream advance in lockstep (RES-4); grouped per block in one arena: ring 3 to 4 + 2 destinations = **5 to 6** | DERIVED |
| bytes | FULL, ring of 4 arenas of 512 words + destination 256 + references 2 = 2,306 words (144 KiB) of 8,192. **Locally the binding resource of OA-2 is the ENTRY, not the byte**; of OA-1 it is the byte | DERIVED |
| alignment with the two operand contexts | natural but not exact. An arena's DATA is needed until its block is LOADED into a context (or until a reclaimed context must load again); its AUTHORIZATION lasts until the command retires; its ENTRY lasts until FREE. Aligning the arena lifetime with the context lifetime would need the authorization to end at LOADED, which AUTH-4 does not allow and which would remove the source of a re-load. The count above therefore keeps the three lifetimes apart | docs/183 PA-U1; docs/167 WS-1 |
| control operations | three per arena generation (ACQUIRE, SEAL, RELEASE) plus the QUERY that observes FREE, per K-block, on the system-operation path whose limits are 2 in flight / 4 credits in the candidate. **Their cost in cycles is not known:** the arena study does not model control-operation cycles or retirement (docs/64 section 1) | OPEN |
| retirement | FREE only when no request of the arena is outstanding and no port is flushing. If the PE releases an arena only after its own DMA-IN of it has been accounted for, nothing of the PE's is outstanding at RELEASE; the time to FREE is then the L1's and is CONDITIONAL (DP-3), unbounded if any reader never consumes and never flushes (DP-5). No bound in cycles exists. The ring size must be chosen for the worst accepted retirement, not for the typical one | docs/60 DP-3, DP-5; OB-8 open |
| generation behaviour | **wraparound inside one product is the normal case:** a ring of r entries gives each entry 256 / r generations in a K = 32,768 product (64 for r = 4; 85 or 86 for r = 3) against a detector range of 16. Data-access safety does not rest on the width (retirement and TK-2). But: (a) an arena generation identifies one REFILL, not a tensor state, so it cannot bind a product-wide reference set (docs/183 PA-R13; IO-G stays open); (b) a context identity of the form (entry, generation, range) recurs with different data, which docs/183 PA-C4 (b) excludes by construction | docs/167 section 6 answer 3; DERIVED |
| who manages the arenas | two variants. **PE-managed** (`fetch` = 1: the PE acquires in PREP): refill-ahead is at most the one block in PREP; the PE owes RELEASE and observes FREE. **System-managed** (`fetch` = 0: the system side acquires, refills, seals; the PE only reads): refill-ahead depth is upstream's; this is what the recorded PE-1.5 scenarios do; the PE never sees FREE and the ring discipline is entirely the issuer's guarantee. The choice is docs/183 PA-U3, for the joint review | docs/67 section 4; docs/115 3a |
| what it suits locally | streams: long products, K-block after K-block; staging rings | - |
| what it does not give | readable-at-once data; on-demand single copies beyond a few single-copy arenas; anything that needs more groups live at once than entries | arch:92 section 4 |

### 3.3 OA-3: fine-grained suballocation ownership and retirement

Objects inside a region become readable and are retired individually.

| question | finding | basis |
|---|---|---|
| inside the approved contract? | **NO.** Incremental visibility ("sealed-up-to") is "NOT part of this contract and is not implemented"; "No larger per-block table and no sub-region scoreboard is approved"; release is of the whole region | docs/60 section 16, AQ-4 |
| what it would need in the PE | a change of the L1 ownership RTL (`rtl/l1/l1_own.v`, `l1_front.v`): per-object or per-watermark state inside an entry; a permission check that depends on that state at request acceptance; partial release with retirement tracked per sub-range against outstanding requests; a token that names the sub-object or a rule that makes one unnecessary | by reading of the contract; no design exists |
| what it would need in verification | the write-safety and read-safety arguments (OB-2, OB-3) restated per object. Today they are QUALIFIED and REVIEW PENDING for the whole-region contract, with the monolithic two-port induction timed out (docs/91); the parameter sensitivity of the round-trip invariants (C6) is not done. A finer contract starts from less than that | docs/101 |
| local feasibility under this authorization | **NOT FEASIBLE: no new RTL mechanism is authorized and none is proposed.** Not assessed further. Its narrowest form (one "sealed-up-to" watermark per WRITING region, no partial release) would give cut-through reads only; it would not give per-object release, and it is equally outside the contract | owner, docs/180 item 7 |
| what it would relieve | entries (objects with different visibility or release times could share one), the fill-then-seal start-up of OA-1, the per-block control operations of OA-2 | arch:92 section 10 |
| safety | the approved contract's safety rests on ONE writer per region and on no reader before the seal. OA-3 gives up the second inside a region. Nothing here shows that can be done safely | - |

## 4. Comparison

| | OA-1 whole band | OA-2 reusable arenas | OA-3 fine-grained |
|---|---|---|---|
| approved contract | compatible | compatible | **outside** |
| new RTL mechanism in the L1 | none | none | required (not authorized) |
| binding local resource | L1 bytes | L1 entries | - |
| long product (K = 32,768) | not expressible as one unit at 512 KiB or 1 MiB | expressible; 4 to 6 entries in FULL under grouping | - |
| two unrelated long products (SPLIT) | not expressible | 8 of 8, no margin | - |
| control operations | 3 per band | 3 per arena generation, per K-block; cost in cycles unknown | - |
| reuse before retirement assumed | no | no: a RETIRING slot is in every ring count | - |
| generation | one per band; detector meaningful for the band | wraps inside a product; not usable for reference identity | - |
| start-up | whole band before the first read | one arena | cut-through (if it existed) |
| safety obligations it leans on | OB-2, OB-3 (review pending), TK-2 upstream | the same, plus retirement progress (DP-3, OB-8) and IO-G | all of them, restated per object |
| evidence in `aix-pe` | sealed-region reads and resident regions: contract text; no resident-weight RTL plan recorded | stream arenas RTL-SIMULATED for PE-1.5 tile workloads (6 + 2 entries); MODEL for others; nothing for products or B | none |

## 5. Mapping to the two operand contexts and the eight entries

A PE-local reading that respects the approved contract uses OA-1 and OA-2 together, each for what it suits. It is offered to the joint review as the shape to examine first, not as a selection.

| object | alternative | entries (grouping assumed) | writer class | context relation |
|---|---|---|---|---|
| a resident, read-only operand (PREPARE with a handle) | OA-1 | 1 per separately released resident region | system port | loaded into a context per block or pinned there; a pinned context leaves its buffer one turning context (docs/112 section 4) |
| the operand stream of a long product | OA-2, A and B of a block grouped | 3 to 4 | system port | one arena feeds one context load of A and one of B |
| the reference set of a product | OA-1, inside a region with the same seal and release time (the first operand arena, or the resident operand's region), or its own entry | 0 to 1 | system port | none: consumed into the reference registers before FIRST |
| the destination | OA-1 (one or several results, sealed once) | 1 per live destination | **PE port; never shared with refilled data** | none |
| partial results | none: a product is never suspended into memory | 0 | - | accumulator context only |

| PE-local case | entries used of 8 | margin |
|---|---|---|
| FULL: one long product, both operands streamed | 4 to 6 | 2 to 4 |
| FULL: one product with one operand resident (OA-1) and the other streamed (ring of 3 arenas of one operand's blocks). **Only where the resident operand fits:** 256 n + 768 + 256 <= 8,192 words gives n <= 28 blocks, K <= 3,584 at 512 KiB; not a K = 32,768 product | 1 + 3 to 4 + 1 = 5 to 6, reference set riding | 2 to 3 |
| SPLIT: halves of one product sharing B | 5 to 6 | 2 to 3 |
| SPLIT: two unrelated long products | 8 | **0** |
| any of the above with ungrouped A and B arenas, or with resident handles beyond one | reaches or exceeds 8 | none |

Consequences, each a point for the joint review and none a decision:

1. **Grouping is a requirement, not an optimization.** The counts hold only if A and B of a block arrive through one port into one arena with one seal and one release. That is an issuer guarantee (arch:92 IG-1) and needs docs/183 PA-U4 (a) so that the two reads of one arena are legal as concurrently named ranges.
2. **SPLIT with two unrelated long streams has no local margin** under the eight-entry table. The local options that change nothing in hardware are: restrict that case to halves sharing B; make one operand of each product resident where it fits the L1 (it does not for a long product); or use the existing fallback `one_product_per_pe`. Which is acceptable is a schedule question the PE cannot answer.
3. **The PE's own use leaves 0 to 4 entries** for anything the system level wants to keep in this L1 (copies, partials, prefetch arenas). The system-level admission protocol must count entries and ranges from ACQUIRE to FREE (docs/183 PA-A8); the PE does not.
4. **The ring size is set by retirement, for which no bound exists** (OB-8, DP-3). A count that assumes prompt retirement is an assumption on every reader port, to be named in the issuer guarantees (arch:92 IG-6).
5. **Reference identity cannot use arena generations** (IO-G). Under OA-2 the binding of a reference set to its operand is descriptor-carried or it does not exist (arch:61 section 11, alternative D); the unobservable stale case of docs/183 PA-R8 (b) is then excluded only by the issuer.
6. **OA-3 is not needed for any PE-local case above** and is not proposed. Whether a system schedule needs it is AR-1's question.

## 6. What this assessment does not establish

- That any architecture schedule (feed-forward band, attention, key-value cache, shard reduction) fits eight entries or 512 KiB, or does not. No mapping from system allocations to regions is constructed. Eight entries are concluded neither sufficient nor insufficient (arch:92 section 10 item 3 stands).
- Any timing: no cycle figure for control operations, retirement or start-up beyond the stated arithmetic lower bound.
- That the ring counts survive simulation: they are derived from proposed text about RTL that does not exist.
- A selection among OA-1, OA-2, OA-3; a manager port; a generation width; an L1 capacity.
- Anything about attention operands or a key-value cache, which neither repository covers (docs/167 WS-12).
- Closure or narrowing of AR-1, IO-G, IO-S, OB-2, OB-3, OB-8, residency progress or ordered-reduction progress.

> **Dated pointer, 2026-12-17 (appended; nothing above is changed).** Refined by docs/191. The ring count "3 to 4" of section 3.2 for one arena per K-block is a count for correctness with one block prepared at a time; it is not sufficient for the load path's rate (docs/191 section 3.3). Whole-band sealing is retained as the baseline; fine-grained suballocation is not pursued (owner, docs/187 item 6).
