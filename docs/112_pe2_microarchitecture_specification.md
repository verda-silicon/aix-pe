# 112. PE-2 P4: microarchitecture specification of the integrated streaming matrix PE

> Status: **P4 SPECIFICATION, PROPOSED, FOR THE P4 REVIEW.** No RTL of PE-2 exists; nothing was implemented, simulated, proved or synthesized for this
> document; no new model run was made (owner, docs/111). The accumulation parts are **CONDITIONAL** on the architecture-level decision requested in
> docs/116 and their numerical contract is not frozen. Evidence classes used below: **RTL-CORRELATED** (the existing pinned subsystem, or the cycle
> model's reference mode at 8 x 8, 16 x 16, 64 x 64), **MODEL-ONLY** (anything about the sequencer, context counts, K-block accumulation),
> **DERIVED** (closed forms or reading of RTL), **PROPOSED** (a design statement with no evidence). **The sequencer and the accumulation mechanism are not
> RTL validated.** Companion documents: docs/113 (numerics, metadata), docs/114 (engine), docs/115 (commands), docs/116 (decision request), docs/117
> (submission). Requirement ids PE2-R-* and interface ids PE2-IF-* are those of docs/100.

## 1. Integrated top and module boundaries

```text
 PE2-IF-CMD: CMD / CPL / STATUS                                  PE2-IF-OUT is internal in the baseline (results leave through the L1)
        |
 +------v------------------------------------------------------------------------------------------------------+
 | pe2_top                                                                                                     |
 |  CQ   command table, acceptance, dependencies, completion                                    NEW            |
 |  SEQ  tile sequencer (in order per partition)   <-> PT  product tracker                      NEW            |
 |  OCM  operand-context manager                                                                NEW            |
 |  TI   transfer issuer (DMA-IN, writeback slots, DMA-OUT descriptors)                         NEW            |
 |  SOI  system-operation issuer (ACQUIRE / SEAL / RELEASE, REFILL / DRAIN)                     NEW            |
 |  ENG-R  matrix engine with the refinements of docs/114, and its feeder                       REFINED (spec) |
 |  L0, DMA-IN, DMA-OUT with guard, result FIFO, writeback                                      EXISTING       |
 |  L1 subsystem: ports, guards, channels, interconnect, configuration, ownership (PE-1.5)      EXISTING       |
 |  XSE  external-service endpoint on the L1's system port                                      BOUNDARY       |
 +--------------------------------------------------------------------------------^----------------------------+
                                                                                  | PE2-IF-EXT
```

| module | owns | does not own |
|---|---|---|
| **CQ** | the command table (NCMD entries: descriptor, state, dependencies), refusal at acceptance, exactly-one completion | any decision about order beyond acceptance order and dependencies |
| **SEQ** | per partition: which accepted EXECUTE is next (always the oldest), when its engine `start` is offered, the engine's mode | tiling, K partition, placement (all in the command) |
| **PT** | per partition one product record: identity, next block index, running K, state, destination, error | accumulator state (in the engine) |
| **OCM** | the operand contexts of the engine (state, content identity, reservation) and the resident handles | the engine's `a_use` / `b_use` (reported by the engine; OCM obeys them) |
| **TI** | the tables of outstanding DMA-IN and DMA-OUT descriptors and their identifiers; L0 slot use | the DMA engines' internal order (they keep it; TI matches it: S-G4, S-G5) |
| **SOI** | the operations toward the system side and their outstanding table; the generations it was returned | the region table (in the L1), credits (in XSE) |
| **XSE** | in-flight and credit limits toward the external side, response buffering | a production design: the ONLY implementation is the stand-in agent `rtl/sys/sys_agent.v`, a verification component (docs/100); PE-2 specifies the contract and the parameters, not a new endpoint |

Existing blocks are used at the PE-1.5 pin with the candidate configuration (PE2-R-11); the harness's roles (issuing starts, loads, descriptors,
operations) are what CQ, SEQ, PT, OCM, TI and SOI replace. No behavioural component remains inside `pe2_top` (PE2-R-01).

## 2. Command and descriptor interfaces

docs/115: channels, the four command kinds with their fields, refusal codes, lifecycle, completion record, rules L-1 to L-8, and the descriptor-issuer
guarantees S-G1 to S-G9 (PROPOSED; C1 to C3 remain open).

## 3. Tile sequencer and product tracker

**SEQ, per partition** (two instances; in FULL only partition 0 is offered work):

```
IDLE --oldest EXECUTE of the partition has its dependencies--> PREP
PREP: ask OCM for the A and B contexts (reuse or reserve + load); for FIRST: ask TI / SOI for the references and the destination ACQUIRE
PREP --contexts LOADED, references written (FIRST), PT allows the block--> OFFER
OFFER: engine `start` with shape, contexts, tag = table index, kpos (, ref_valid) --`ready`--> RUN
RUN --`blk_done` (FIRST, CONT)--> DONE_BLOCK --> completion, IDLE
RUN --rows on the result stream ... `done` (SINGLE, LAST)--> DRAIN: TI commits rows to the L0 and issues the read-out; SOI seals (and drains if `export`)
DRAIN --last read-out completed, seal answered--> completion, IDLE
any --abort of the command--> ABORT: wait until TI and SOI have accounted for everything outstanding of this command (S-G8) --> completion
```

**Overlap (PE2-R-05).** The states above are per COMMAND, not per partition: SEQ keeps up to TWO commands of a partition past IDLE at once, the one in
OFFER / RUN / DRAIN and the next one in PREP, so that the next tile's operands are loaded into the other contexts while the current one computes and the
previous result drains (the engine's load - compute - drain overlap, which the harness schedules today). No command overtakes an older one of its
partition (**in-order sequencing; no lookahead, no out-of-order issue**: owner, docs/111 item 8). The model found no gain from lookahead on the
workloads tried (MODEL-ONLY, docs/107).

**PT, per partition:** NONE -(FIRST accepted)-> OPEN(prod_id, k_total, next = 1, ksum = k) -(CONT accepted: next + 1, ksum + k)*-> -(LAST accepted)->
CLOSING -(LAST completed DONE)-> NONE; from OPEN or CLOSING on error or ABANDON -> FAILED (remaining accepted blocks complete ABORTED; `prod_abort` to
the engine once; destination left unsealed) -> NONE. PT is the acceptance-time view (it refuses PRODUCT_ORDER, K_PRODUCT); the engine's product state
machine (docs/114) is the execution-time view; their agreement is invariant X-5.

## 4. Operand-context manager

**Two kinds of context, kept apart (owner).**

| | OPERAND context | ACCUMULATOR context |
|---|---|---|
| what | one loaded operand block in an engine buffer: A rows (per half in SPLIT), B0, B1; **two per buffer** | the accumulator rows of a partition with the product's references |
| count | 2 per buffer (the existing engine, `NC = 2`): SELECTED baseline | **one per partition** (one live product; no switching between unfinished products) |
| lifetime | one K-block or tile, or longer when resident | one logical product, from FIRST's launch to the last row's drain or the abort |
| owner | OCM | PT (acceptance) and the engine (execution) |
| evidence | two contexts necessary and sufficient **within the evaluated workloads and service envelope** (MODEL-ONLY for counts other than two; docs/107 S1, S6): not a universal statement | none: no RTL, model-only timing |

**Operand-context states.** FREE -> RESERVED(command) -> LOADING (TI's DMA-IN, feeder writes; the engine computes the block maxima) -> LOADED(identity)
-> IN_USE (named by an accepted `start`; the engine reports it in `a_use` / `b_use`) -> RETAINED(identity) or FREE.

| aspect | rule |
|---|---|
| allocation | for the oldest command in PREP: an operand named SAME or a handle or an INLINE source whose identity equals a LOADED / RETAINED / IN_USE context's is bound to that context (REUSE, no load); otherwise the FREE context of that buffer is RESERVED; if none is FREE, a RETAINED one that no accepted command names is taken; if none, PREP waits. A context pinned by PREPARE with `place` = CONTEXT is never taken |
| identity | (L1 entry, generation, range) of an INLINE source, or the handle: equality of identity is the only ground for reuse (PE2-R-03) |
| readiness | LOADED when the last feeder write of the block is done; only then may `start` be offered (S-G9) |
| ownership | exactly one command holds a RESERVED / LOADING context; a LOADED context may be bound by several consecutive commands of the partition (reuse) |
| consumption | IN_USE from the engine's acceptance of a `start` naming it until the engine no longer reports it in use |
| release | when not in use and no accepted command is bound to it: RETAINED (content kept, reusable, reclaimable) |
| reuse after reclaim | a reclaimed context loses its identity at RESERVED; a later command naming the old identity loads again |
| with two contexts | one is IN_USE by the computing block while the other is LOADING for the next: the turnover that K-block streams and stream tiles need. A resident operand pinned in a context leaves that buffer with ONE turning context, i.e. without load - compute overlap for that buffer |

## 5. Persistent accumulator lifecycle (CONDITIONAL)

Initialization, continuation, finalization and drain: `kpos` on EXECUTE (docs/115) and on the engine's `start` (docs/114). Waiting between blocks,
backpressure, pause / resume of the SAME product: the product stays live, accumulators hold, the partition accepts nothing else (L-6). Abort and reset:
docs/114 section 5, docs/115 L-5, L-7. Not provided: preemption, switching between unfinished products, spill / reload (owner). Numerical contract,
representation and metadata: docs/113. Blocking and occupancy of long products: docs/113 section 7 (a K = 32768 product holds its partition for at
least about 33,000 cycles at 64 x 64, DERIVED; 49,000 at the modelled rate, a PROJECTION).

## 6. Engine interface refinements

docs/114 (specification only; the existing engine is not modified; single-job compatibility requirement ENG-C1; obligations ENG-V1 to ENG-V9).

## 7. L1 and external-service interfaces

**PE2-IF-L1: unchanged.** The PE is a client of the L1 port contract (docs/39 version 2) and the ownership contract (docs/60 revision 5) through the
existing DMA engines and guards. No text is changed; AC-70's amendment is not applied; nothing here relies on the lane-level bounds.

**PE2-IF-EXT: the architectural external-service contract (PROPOSED; first statement).** Boundary: the external side of XSE. Derived from the
interface and proof assumptions of the stand-in agent (docs/73, docs/92), generalized only in its parameters.

| part | contract |
|---|---|
| request | the PE side asks with (direction, words, transaction tag); a request is asked only for an operation the L1 has ALREADY authorized (authorization before external effect: an operation the L1 refuses asks nothing outside) |
| data | one stream in and one out, count / take, **in request order per direction**; whole words; the PE side takes or supplies data only for the oldest request of the direction |
| credits | the right to have one external request outstanding; taken at the request's acceptance, returned when its last word has moved |
| obligations of the external side | X-req: a request held valid is eventually accepted (bounded: within D_req cycles); X-data: after acceptance the data of the oldest request is eventually offered / taken (bounded: first word within L_ext, then at least one word every G_ext cycles); persistence: an offered word is held until taken; no data without a request; request order kept |
| what the PE side guarantees | at most `xcr_lim` requests outstanding; a request is held until accepted; data taken / supplied at the rate the L1 port allows (subject to the L1's own progress: OB-8, NOT ESTABLISHED); on flush, `x_flush`, after which the external side holds nothing for this PE |
| reset / abort | L1 reset or FLUSH: every operation in flight is answered ABORTED, credits return, `x_flush` |
| NOT in the contract | routing, addressing, memory technology, multi-PE arbitration; any bound on L_ext is a deployment parameter, not a guarantee of PE-2 |

Bounded service is stated as an ASSUMPTION about the outside; conditional end-to-end progress (PE2-R-12) is not relied on before OB-8 is discharged.

## 8. Queue and credit configuration

**Static capacities (hardware parameters) and bounded runtime limits (CONFIGURE).** No dynamic resizing.

| parameter | meaning | static candidates | runtime limit |
|---|---|---|---|
| XOPW, XOPR | data operations in flight per direction (L1 request accepted, response not yet delivered) | 2, 4, 8 | `xop_w_lim`, `xop_r_lim` in 1 .. capacity |
| XCR | credits (external requests outstanding), one shared pool | 4, 8, 16 | `xcr_lim` in 1 .. capacity |
| XOPQ | operations queued per class before in flight | 4 (existing) | - |
| XRSQ | responses buffered toward SOI | at least 4 (existing); see below | - |
| NDI, NDO | outstanding DMA-IN / DMA-OUT descriptors (TI tables = the engines' queues) | the existing engines' depths | - |
| L1 outstanding requests per port | read / write | 4 / 4 (existing; no sensitivity in the model at 2, 4, 8) | - |

**Profiles (specification candidates; NOT validated production defaults).**

| profile | XOPW / XOPR | XCR | evidence | intended latency range (PROJECTION) |
|---|---|---|---|---|
| P-COMPAT | 2 / 2 | 4 | the PE-1.5 candidate: RTL runs at 8 x 8 to 64 x 64; holdout at request latency 0 and 64 with 4 credits (latency 256 only with 8 credits); RTL-CORRELATED in the reference mode | up to about 100 cycles without loss; a cliff beyond (PE-1.5 record) |
| P-MEDIUM | 4 / 4 | 8 | four RTL runs of P3 (two at 16 x 16, two at 64 x 64), all DEVELOPMENT data, none in the holdout: not independently validated; otherwise MODEL-ONLY | latency 128 recovered to the latency-0 time in the model |
| P-HIGH | 8 / 8 | 16 | MODEL-ONLY entirely (no RTL run with 8 in flight; `sys_agent` is parameterized but unexercised there) | within 3 % of latency 0 at latency 512 in the model |

**Credits against operations: no fixed ratio is assumed.** In the stand-in agent's protocol a data operation makes exactly ONE external request and a
credit is held from that request's acceptance to its last word; an operation is in flight from the L1's acceptance to its response. Hence credits held
<= operations in flight <= XOPW + XOPR, and **a shared pool of XOPW + XOPR credits never binds; fewer credits are a deliberate throttle of the external
side** (the model's results agree: with 8 + 8 in flight, 16 credits is the non-binding point; with 4 + 4, 8; docs/107 S3). The 2 : 1 of the profiles
is that identity for equal limits in the two directions, nothing more. A different external protocol (credits per burst or per word, several requests
per operation) would give a different relation; XCR and XOP stay independent parameters.

**Transaction identity.** Operation tag (wide enough to be unique among everything queued and in flight) chosen by SOI, unique among its outstanding operations,
returned in the response; external request tag = the operation's; DMA descriptor identifiers chosen by TI (S-G1); `cmd_id` and the table index link
them to commands. Responses are one per accepted operation (PROVED for the stand-in agent: its safety properties A1 to A5; not for a future endpoint).

**Response buffering.** Responses can complete out of operation-acceptance order across classes; XRSQ must hold the responses that complete while
SOI is back-pressured. Sufficient without stalling the endpoint: XRSQ >= XOPW + XOPR (every in-flight operation's response has a place); the existing
4 with 2 + 2 in flight meets it; P-MEDIUM needs 8, P-HIGH 16. Smaller is legal (the endpoint stalls completions; `SARSRR` round robin exists for that).

**Conservation invariants (to hold at every cycle; stated here, PROVED only where marked).**

| id | invariant | status |
|---|---|---|
| Q-1 | credits held = external requests accepted - data phases completed, per direction; sum <= `xcr_lim` <= XCR | PROVED for the stand-in agent (docs/73); a requirement on any endpoint |
| Q-2 | operations in flight = L1 requests accepted - responses delivered, per direction; <= limit | PROVED for the stand-in agent |
| Q-3 | exactly one response per accepted operation, also under flush | PROVED for the stand-in agent |
| Q-4 | SOI's outstanding table = operations accepted by XSE and not yet answered (same set) | PROPOSED (new) |
| Q-5 | words requested of the L1 by an operation = words the external side is asked for = words moved at its completion | the agent / L1 half is **OB-8: NOT ESTABLISHED** (docs/92) |

**Physical capacity cost (storage counts only; no area or timing).** Per additional in-flight operation: one operation record in XSE (address, words,
token, tag, counters: on the order of 100 bits), one response slot, one entry in SOI's table. Per credit: nothing beyond the counter's width. The real
cost of a higher profile is the data it keeps under way: the bandwidth-delay product must be resident ahead of use, in the L1 (docs/107: 53 to 118 KiB at
64 x 64 for latency 128 to 512, a tenth to a quarter of a 512 KiB L1), and the external side must buffer or pace XCR outstanding requests.

## 9. Backpressure, completion, abort, reset

| event | behaviour |
|---|---|
| CPL not ready | completions wait in the command table (the entry stays occupied); when the table is full CMD is not ready; nothing inside is dropped or reordered |
| result stream / result FIFO full | the engine's drain stalls (`out_ready`), then `conflict` stalls the partition before an owned row would be overwritten (existing); a non-final block is unaffected (it does not drain) |
| L0 writeback, DMA-OUT, L1 write channel, external drain back-pressured | each stalls its predecessor by ready / count-take; TI issues no descriptor beyond the engines' queues (S-G3) |
| operands late (L1 read, external latency, credits) | PREP waits; the engine idles; a live product holds its accumulators (docs/113 section 7: at zero bandwidth margin) |
| L1 refuses or denies a request | the command completes ERROR (L1_REFUSED / TOKEN_STALE) after TI and SOI have accounted for its other outstanding items; no retry by the PE (RF-2: retry is the issuer's, as a new command) |
| METADATA_INVALID, `ksum` overflow | docs/113 section 5; the product FAILED |
| ABANDON | PT FAILED; `prod_abort`; rows of the product already in the result FIFO or the L0 are dropped by TI (never read out); completions per L-5 |
| FLUSH | every command aborted; SOI issues the L1 port flush operation; XSE answers its in-flight operations ABORTED and raises `x_flush`; FLUSH completes last |
| reset | everything PE-local cleared, no completions (L-7); the L1's reset semantics unchanged (docs/39, docs/60) |
| completion | exactly once per accepted command (L-1), in acceptance order per partition (L-2) |

## 10. Cross-component correctness invariants (PE2-R-08; stated before implementation; **all PROPOSED, none proved**)

| id | components | invariant |
|---|---|---|
| X-1 | CQ, all | every table entry is in exactly one lifecycle state; an entry leaves only by its completion's handshake; accepted - completed = occupied entries |
| X-2 | SEQ, engine | starts accepted by the engine - (`done` + `blk_done` + aborted) = commands in RUN, per partition; tags of rows on the result stream belong to a command in RUN / DRAIN |
| X-3 | OCM, engine | a context the engine reports in use is IN_USE in OCM and is not being written; a context named by a `start` is LOADED with the identity the command names |
| X-4 | TI, DMA engines | TI's outstanding tables equal the engines' queues as sequences (identifier, order); every completion matches the oldest outstanding descriptor of its stream (the issuer half of C1, C2) |
| X-5 | PT, engine | PT has an OPEN / CLOSING product in a partition exactly when the engine's product state is LIVE / FINAL there or the product's FIRST has not yet been launched; `ksum` agree after each launch |
| X-6 | TI, L0, engine | rows read out were committed; rows of an abandoned product are never read out; an L0 slot is not overwritten while a bound command can still read it |
| X-7 | SOI, L1 ownership | SOI seals a destination only after its last read-out completed; reads an operand only under a generation it was returned or was given; releases only what no accepted command names (PE2-R-04) |
| X-8 | SOI, XSE | Q-4 |
| X-9 | XSE, L1 | Q-5 = **OB-8** (the W-ALIGN / R-ALIGN invariants of docs/92): inherited, NOT ESTABLISHED, a mandatory integration entry gate |
| X-10 | all | abort accounting: after ABANDON / FLUSH, when the affected commands have completed, no descriptor, operation, context reservation, owned accumulator row or credit attributable to them remains (S-G8, ENG-V8) |

X-4 with S-G1, S-G4, S-G5 is where C1 to C3 attach; X-9 is OB-8; X-2, X-5, X-10 with ENG-V3, ENG-V7 are the new instances. None of these replaces
OB-2 / OB-3 (same-cycle independence and the composed read ownership), which stay mandatory safety review gates on the L1 side.

## 11. Parameter and scale definitions

| | 8 x 8 | 16 x 16 | 32 x 32 | 64 x 64 | 128 x 128 |
|---|---|---|---|---|---|
| role | REQUIRED reduced-scale implementation and regression configuration | REQUIRED, the same | modelling target; RTL validation optional and **not authorized now** | **PRIMARY** | exploratory, analytical only |
| array R x C | 8 x 8 | 16 x 16 | 32 x 32 | 64 x 64 | 128 x 128 |
| L1 word (bytes) = BF16 elements x 2 per word | 8 | 16 | 32 | 64 | 128 (no such configuration exists) |
| links: words per cycle | 4 | 4 | 4 | 4 | assumed 4 |
| KMAX | 128 | 128 | 128 | 128 | 128 (the schema's maximum: k cannot be 2 n) |
| L1 banks x words per bank (reference) | 8 x 1024 (reduced to 64 ... 256 for capacity-bound instances) | the same | the same | 8 x 1024 | - |
| references per product (bytes) | 16 | 32 | 64 | 128 | 256 |
| accumulator W / S; KPRODUCT_MAX (proposal) | 56 / 24; 32768 at every scale | | | | |
| cycle model, reference mode | holdout met (RTL-CORRELATED) | holdout met | **NOT VALIDATED** (two development runs) | holdout met; weakest class: gated interface, with wrong stall attribution on some runs | not modelled against RTL |

**Scales are different designs.** The word width, hence bytes per cycle and tiles per L1, changes with the array: an L1 of 1024 words per bank holds
128 stream tiles of operands at 8 x 8 and 16 at 64 x 64; the same KMAX is 16 array widths at 8 x 8 and 2 at 64 x 64. **Reduced-scale evidence is
evidence about the reduced-scale configuration; it is not generalized to 64 x 64.** The reduced scales are required because the implementation must be
parameterized and regressed there (and formal work is feasible only there), not because they predict the primary target.

Other parameters introduced by P4: NCMD, IDW, PIDW, ND, NRES (docs/115); W, KPW (docs/114); XOPW, XOPR, XCR, XRSQ (section 8). PE-1.5's candidate
configuration is the starting configuration of everything existing; no production default is changed.

## 12. Storage and bandwidth requirements (64 x 64; counts DERIVED from the parameters; no area)

| item | storage | note |
|---|---|---|
| operand buffers (A, B0, B1; 2 contexts; KMAX 128; 19-bit prepared entries) | 3 x 2 x 64 x 128 x 19 = 933,888 bits | existing |
| accumulators | 4,096 x 56 = 229,376 bits (32,768 more than today) | refinement |
| product references and running maxima, both partitions | 2 x 2 x 128 x 8 = 4,096 bits | new |
| command table | NCMD x one EXECUTE descriptor (a few hundred bits each) | new |
| L1 | 8 x 1024 x 64 B = 512 KiB | existing |
| prefetch resident ahead of use for latency hiding | 53 ... 118 KiB of the L1 for latency 128 ... 512 | analytical (docs/107) |

| traffic | requirement | note |
|---|---|---|
| stream tiles (64 x 128 x 64, interval 191) | 172 B / cycle operands, 86 B / cycle results: 0.67 / 0.34 of the 256 B / cycle links | analytical, bounds hold on all 80 RTL records |
| K-blocks of a resident product (interval 128) | 256 B / cycle operands: **1.00 of the link**; results negligible (one tile per product) | DERIVED; zero margin (docs/113 section 7) |
| references | 2 words per product | DERIVED |
| in flight for latency L | L x 256 B: 32 KiB at 128, 128 KiB at 512 | analytical; necessary, not sufficient (the model needs about twice the in-flight count) |

## 13. Implementation complexity and physical-feasibility risks (qualitative; no physical claim)

| risk | where | why it is a risk | gate |
|---|---|---|---|
| R-1 new control of the size of the existing harness logic | CQ, SEQ, PT, OCM, TI, SOI | six interacting tables; ten cross-component invariants, none proved; the PE-1.5 experience is that such accounting alignments (OB-8) are the hard part | X-invariants before RTL (PE2-R-08) |
| R-2 engine feed path | D3, D5 of docs/114 | reference multiplexers and comparators on the operand-buffer-to-cell path, whose full-scale timing is unattributed | AC-76 |
| R-3 wider accumulator and converter | D8, D9 | 8 more bits in 4,096 adders and in the leading-one search | AC-76 |
| R-4 zero bandwidth margin of long products | section 12 | any latency, gating or single-port banks directly lengthens the product and its head-of-line blocking | a decision on link width or on accepting the occupancy |
| R-5 the numerical contract is not upstream's | docs/116 | everything conditional on it would be rework if direction A is chosen | the architecture-level decision |
| R-6 metadata does not exist upstream | docs/113 section 5 | without producers of exact references the mechanism cannot run multi-block products at all | AD-6 |
| R-7 formal scalability | all | every inductive PE-1.5 result is at reduced size; PE-2 adds state | the proof architecture of docs/94, docs/99 |
| R-8 the model does not cover the new mechanisms on RTL | docs/107 | all sequencer and accumulation timing is MODEL-ONLY; the gated-interface class is the model's weakest | P5 planning must re-validate |
| R-9 unexercised endpoint capacities | section 8 | P-MEDIUM / P-HIGH have little or no RTL exercise, and no endpoint other than the stand-in exists | OB-8, and RTL runs when authorized |

## 14. Architecture discrepancies and inherited obligations

docs/117 sections 4 and 5; register docs/101 section 6; decision request docs/116.

## AMENDMENT by the owner's decision docs/203 item 1 (2026-12-17): system-operation authority. It governs over the text above where they differ; the text above is preserved as written

> PROPOSED text, as the whole document is: nothing here is an approved contract, and no RTL exists or is modified. The owner approved system-side allocation and release authority; REFILL and DRAIN are system-side operations as well; **the PE does not own an independent system-operation issuer.** The PE may REPORT demand, readiness, consumption completion and local retirement. Clause text: docs/204; interface: docs/197 as revised by docs/204; quiescence and binding requirements: docs/205.

| above | superseded by |
|---|---|
| section 1, module SOI (system-operation issuer) and its table | **removed from the PE.** The modules of the PE top are CQ, SEQ, PT, OCM, TI with the engine, L0, DMA engines and the L1 port client. What SOI did is the system manager's, outside the PE top's control logic. The L1 subsystem and the system-side port remain in the integrated top; the operations on the system-side port come from outside the PE's controllers |
| section 3, SEQ, PREP: "for FIRST: ask TI / SOI for the references and the destination ACQUIRE" | PREP asks TI for the DMA-IN of the reference range and the operand ranges from SEALED regions the command names; no ACQUIRE |
| section 3, SEQ, DRAIN: "SOI seals (and drains if `export`)" | the PE-side authorized SEAL is carried by the last read-out (seal by completion) or issued on the PE port; no drain is issued by the PE |
| section 3, SEQ, ABORT: "wait until TI and SOI have accounted for everything outstanding of this command (S-G8)" | wait until TI has accounted for everything outstanding of this command; then the completion, which is the local-retirement report |
| section 4, identity of an INLINE source and "equality of identity is the only ground for reuse" | restricted as docs/196 PA-C4 r1: captured content has its own lifetime; source-dependent content is invalidated when the PE's authorization of the region ends |
| section 7, PE2-IF-EXT, rows "request", "credits", "what the PE side guarantees", "reset / abort" | "the PE side" in that table is the SYSTEM-SIDE ENDPOINT (XSE) under the system manager's operations. The PE's controllers neither ask requests nor hold credits |
| section 8, queue and credit configuration for external operations (XOPW, XOPR, XCR; profiles 2 / 4, 4 / 8, 8 / 16) | capacities of the system-side endpoint; not sized or configured by the PE's CONFIGURE command |
| section 9, backpressure, completion, abort, reset | completion = local retirement only; region quiescence, release and reuse are the system manager's (docs/205) |
| section 10, invariants X-7 to X-9, Q-4 | as in the amendment of docs/128 |
| section 12, storage of issuer tables: "(CQ, PT, OCM, TI, SOI)" | (CQ, PT, OCM, TI) |
| section 9, FLUSH: "SOI issues the L1 port flush operation; XSE answers its in-flight operations ABORTED and raises `x_flush`" | a PE FLUSH flushes the PE's OWN L1 port (its clients' outstanding requests) and aborts every accepted command, each with its completion. It flushes nothing on the system-side port and releases no region; operations in flight on the system side are the system manager's to complete or abort (docs/205 RQ-7) |
