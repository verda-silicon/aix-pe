# 128. PE-2: final PROPOSED implementation contract (for Gate C)

> Status: PROPOSED FOR GATE C. A contract for an implementation that is NOT authorized; every requirement is a statement about RTL that does not exist;
> none is proved, simulated or synthesized. Architecture B is the CONDITIONAL design assumption (docs/125; A normative until the decision of docs/126).
> This document binds together and, where the owner's decision (docs/124) requires, completes: docs/112 (microarchitecture), docs/114 (engine), docs/115
> (commands), docs/122 (residency, authorization, endpoint), docs/125 (numerics, references). Where they differ, this document governs.

## 1. Scope, baseline, exclusions

One integrated PE top (docs/112 section 1) at 64 x 64 (primary), 8 x 8 and 16 x 16 (required regression configurations); 32 x 32 a modelling target,
unvalidated; 128 x 128 analytical only. Baseline: PE-1.5 candidate configuration for everything existing; two operand contexts per buffer; in-order
sequencing; the current operand link (4 words per cycle); the existing single load port and feeder; profile 4 in flight / 8 credits as the starting
configuration. **Excluded from the baseline:** lookahead or out-of-order sequencing; a third operand context; accumulator spill / reload; product
preemption or switching; a wider link; a double-buffered L0, a wider feeder or any other new operand-delivery mechanism; dual numerical modes; a
production external-service endpoint; a global command processor or decoder; a general epilogue.

## 2. Requirement sets (all MANDATORY for the implementation; all open)

| set | content | source |
|---|---|---|
| PE2-R-01 .. 12 | top-level requirements | docs/100 |
| NUM-1 .. | the numerical semantics, parameters and the reference contract, incl. "an invalid product never completes successfully" | docs/125 |
| ENG-C1, ENG-V1 .. V9 | engine compatibility and verification obligations | docs/114 |
| CMD: fields, refusal codes, L-1 .. L-8; new field `slack_max` on FIRST / SINGLE (0, 1, report only) and completion codes METADATA_INVALID, REFERENCE_SLACK | command interface | docs/115, docs/125 section 4.4 |
| S-G1 .. S-G9 | descriptor-issuer guarantees | docs/115 section 6 |
| X-1 .. X-10, Q-1 .. Q-5 | cross-component and conservation invariants (X-9 / Q-5 = OB-8, NOT ESTABLISHED) | docs/112 |
| AUTH-1 .. AUTH-8 | region authorization (section 4) | this document |
| RES-1 .. RES-9 | product residency and partition isolation (section 3) | this document |
| EXT-P, EXT-E, EXT-U | PE guarantees, endpoint guarantees, upstream assumptions (section 5) | this document |

## 3. Product residency and partition isolation

SELECTED: at most one live logical product per independently operating partition (one in FULL; up to two in SPLIT). Configuration fallback
`one_product_per_pe` (CONFIGURE): a FIRST is refused while any product is live. Execution is non-preemptive.

| id | requirement |
|---|---|
| RES-1 identity | each partition has its own product record (identity, next block index, running K, state, destination, slack limit); a command is matched to the record of ITS partition only |
| RES-2 accumulator state | a product's accumulators are the rows of its partition; no job of the other partition writes or drains them (ENG-V9) |
| RES-3 reference metadata | row references are per row; **column references are per partition**, also when the B operand is shared; a write of one partition's references never changes the other's |
| RES-4 K-block progress | per partition. Coupling allowed in ONE case only: the two live products are the two halves of one logical product and share the B operand (`shared_b1`); then a B block is replaced only after BOTH have consumed it. Two unrelated live products use separate B buffers |
| RES-5 completion | per command, in acceptance order per partition; the two partitions' completions are unordered against each other |
| RES-6 abort and flush | `prod_abort` and every error act on ONE partition: only that partition's valid chain, ownership bits, product record, reference registers, reserved operand contexts and outstanding descriptors are cleared or accounted. **A partition-local abort changes no state of the other partition and no accumulator, reference or pending row of its product** (new engine requirement: per-partition flush; today's `mode_flush` clears the whole row chain). For halves that share B: the surviving half keeps its B context until it has consumed it |
| RES-7 mode transitions | the mode (FULL / SPLIT) changes only when no command is staged or in flight AND no product is live in any partition; a command needing the other mode waits (it is not refused) behind the live products; CONFIGURE needs the idle PE |
| RES-8 shared resources: isolation and accounting | operand contexts: capacity UNCHANGED (two per buffer); every reservation is attributed to one command of one partition; A contexts are per half; a B context is attributed to one partition or, under RES-4, to both. L1, DMA-IN / DMA-OUT, external credits, outstanding operations: one pool each; every descriptor, operation and credit is attributed to one command (hence one partition) in TI's and SOI's tables, so that an abort returns exactly that partition's share (X-10). Output: one result path and, in the candidate, one converter bank: rows of two finalizing products alternate (`CARB`), each row carries its product's tag; neither partition can hold the result path while it has no final row |
| RES-9 starvation statements | a live product pins the mode; a product waiting for its next block holds its partition without bound (only ABANDON frees it); these are stated to the issuer, not solved in the PE |

**SPLIT sensitivity to external concurrency (MODEL-ONLY, docs/120).** Two operand streams share one credit pool: under 2 / 4 at latency 128 the
SPLIT arrangements lose 67 to 75 % against 15 % in FULL; 4 / 8 hides latency 128; latency 512 needs 8 / 16. **The medium profile is a starting
configuration, not a claim of sufficiency for every workload or latency.**

## 4. Region authorization

The PE issues system-side operations (ACQUIRE, REFILL, SEAL, DRAIN, RELEASE) and L1 transfers ONLY inside regions that an accepted command explicitly
names (SOURCE / DESTINATION descriptors, docs/115 section 3a). Responsibilities of upstream, sequencer and external service: docs/122 section 3.

| id | requirement |
|---|---|
| AUTH-1 attribution | every operation and every transfer descriptor is attributable to exactly one accepted command and lies inside the entry and word range that command names |
| AUTH-2 address and length bounds | `l1_lo + l1_words` lies inside the named entry's range and inside the configured window; a transfer's offset and length lie inside `l1_words`; zero length is refused |
| AUTH-3 arithmetic overflow | every bound is computed in a width that cannot wrap (one bit more than the address width) and a range that would wrap the address space is refused at acceptance; no check is made on a truncated sum |
| AUTH-4 permission lifetime | the authorization of a region begins at the command's acceptance and ends at its completion (DONE, ERROR or ABORTED), or, for a resident handle, at the completion of its RELEASE; nothing is issued for the region before or after |
| AUTH-5 region identity | a region is identified by (entry, generation): the PE uses only a generation it was given in the descriptor or returned by its own ACQUIRE for that command; it never infers one |
| AUTH-6 stale transactions | a response, completion or data word that arrives for a command already completed, or for an earlier generation of an entry, is accounted to nothing live and has no effect (tags are unique among outstanding items, S-G1; the L1's generation check refuses stale reads) |
| AUTH-7 reset and abort | reset: all authorizations are void; nothing is issued for a pre-reset command. Abort: the command's authorization ends only when every outstanding item of it has been accounted for (S-G8, X-10); until then the region is not reused by the PE |
| AUTH-8 safe reuse | an entry named by a new command while an older command naming it is uncompleted is accepted only if the descriptors agree on identity (reuse of a sealed source); otherwise the new command waits. RELEASE is issued only when no accepted command names the entry |

The L1's own window, ownership and generation checks stay in force as the last line; they do not replace AUTH-1 to AUTH-8.

## 5. External service: who guarantees what (for the stand-in and for any replacement endpoint)

| | PE GUARANTEES (EXT-P; requirements of PE-2) | ENDPOINT GUARANTEES (EXT-E; required of whatever sits on the system port) | UPSTREAM / ENVIRONMENT ASSUMPTIONS (EXT-U; not guaranteed by PE-2 or the endpoint) |
|---|---|---|---|
| requests | issues an operation only under AUTH-1 .. 8; at most the configured operations queued and in flight; unique tags | authorization before external effect; at most `xcr_lim` external requests outstanding; one external request per data operation IF it uses the stand-in's credit meaning | a request held valid is accepted within a bound; addresses / handles are meaningful outside |
| data | takes and supplies words at the L1 port's rate | request order per direction; whole words; no data without a request | data of the oldest request is offered / taken within the latency and gap bounds; an offered word persists |
| accounting | SOI's table = operations accepted and unanswered (Q-4) | exactly one response per accepted operation; credit and operation conservation (Q-1 .. Q-3). **PROVED for the stand-in only; to be re-established for a replacement** | - |
| words | - | - | **the alignment of words between endpoint and L1 (Q-5 = OB-8) is NOT ESTABLISHED for any endpoint and is not assumed** |
| progress | none unconditional: conditional progress only, stated with its assumptions (PE2-R-12) | none proved | bounded service |
| flush / reset | issues the port flush; accounts every outstanding item once | answers every in-flight operation ABORTED, returns all credits, raises `x_flush` | the outside drops what it held |
| capacities | XOPW, XOPR and XCR are INDEPENDENT static capacities with bounded runtime limits; profiles 2 / 4, **4 / 8 (starting)**, 8 / 16; none a production default | honours the limits | latency within what the chosen profile hides |

The two-to-one credit relation holds for the stand-in's semantics only (docs/122 section 4).

## 6. Operand load path: documented limitation (existing evidence and static reading; no new study)

| fact | source |
|---|---|
| in the cycle model a resident long product runs at about 163 cycles per K-block; its largest wait class is `l0_load`; a link up to twice as wide changes the product by 0.4 % or less | docs/120 section 3 (MODEL-ONLY) |
| the candidate has ONE physical load port (`NP = 1`) of `BW = 128` elements (256 bytes) per beat; an A row of 128 elements is one beat; a B beat carries `PF = 2` rows of 64 | `rtl/matrix/mx_feed.v`, the candidate's parameters (static reading) |
| hence a 64 x 128 x 64 block needs at least 64 A beats + 64 B beats = 128 beats on that one port: equal to k = 128, the array's interval for a non-final block. **The load path has no slack against the array even at its lower bound** | static count |
| the remaining ~35 cycles per block (163 against 128) are the sequencing gaps between the loads of consecutive blocks; they were not decomposed (the model records the wait class, not its parts) | limitation: NOT attributed |
| the load time of single tiles is RTL-correlated in the model's reference mode; block after block under a resident product it is an untested assumption | docs/107, docs/120 |

Consequence for the contract: PE-2's baseline accepts this rate (KPRODUCT_MAX = 32768: about 42,000 cycles per product in the model). **Feeder
optimization (a second load port, wider beats, tighter load sequencing) is recorded as a POSSIBLE SUBSEQUENT PERFORMANCE-REFINEMENT MILESTONE; none of
it is in the baseline, and none may be added without separate approval.**

## 7. Compatibility and defaults

Single jobs of the refined engine are cycle- and bit-identical to the existing engine (ENG-C1: to be verified). Every existing PE-1.x workload file
runs unchanged through the integrated top by the lowering of docs/109. No production default of existing RTL is changed; new parameters default to
the behaviour of the existing subsystem (`kpos` = SINGLE, no references, `one_product_per_pe` irrelevant).

## AMENDMENT by the owner's decision docs/203 item 1 (2026-12-17): system-operation authority. It governs over the text above where they differ; the text above is preserved as written

> PROPOSED text, as the whole document is: nothing here is an approved contract, and no RTL exists or is modified. The owner approved system-side allocation and release authority; REFILL and DRAIN are system-side operations as well; **the PE does not own an independent system-operation issuer.** The PE may REPORT demand, readiness, consumption completion and local retirement. Clause text: docs/204; interface: docs/197 as revised by docs/204; quiescence and binding requirements: docs/205.

| above | superseded by |
|---|---|
| section 1: "a production external-service endpoint" among the exclusions; "profile 4 in flight / 8 credits as the starting configuration" | unchanged as an exclusion. The outstanding-operation and credit profile is a configuration of the SYSTEM-SIDE endpoint, not of a PE issuer |
| section 2, row CMD | fields as amended in docs/115 (above); refusal now also covers an inadmissible region (docs/204 PA-U14) |
| section 3, RES-8: "L1, DMA-IN / DMA-OUT, external credits, outstanding operations: one pool each; every descriptor, operation and credit is attributed to one command ... in TI's and SOI's tables" | DMA-IN and DMA-OUT descriptors stay attributed per command in TI's table. External operations and credits are the system-side endpoint's and are attributed by the SYSTEM MANAGER; the PE has no SOI table |
| section 4, first sentence: "The PE issues system-side operations (ACQUIRE, REFILL, SEAL, DRAIN, RELEASE) and L1 transfers ONLY inside regions that an accepted command explicitly names" | **the PE issues L1 transfers (reads of named source ranges, writes of its named destination range) and the authorized SEAL of a destination it writes, ONLY inside regions that an accepted command explicitly names. It issues no ACQUIRE, REFILL, DRAIN, RELEASE or QUERY** |
| AUTH-1 "every operation and every transfer descriptor" | every transfer descriptor and every PE-side SEAL |
| AUTH-4 "or, for a resident handle, at the completion of its RELEASE" | unchanged: this RELEASE is the handle's (a PE command), not the L1's |
| AUTH-5 "or returned by its own ACQUIRE for that command" | deleted: the PE uses only a generation given in the descriptor |
| AUTH-7 "until then the region is not reused by the PE" | the PE never reuses a region: reuse is the system manager's, after region quiescence and observed FREE (docs/205) |
| AUTH-8 "RELEASE is issued only when no accepted command names the entry" | restated as an obligation of the SYSTEM MANAGER (docs/205 RQ-5); the PE's part is that its completion is a truthful local-retirement report |
| section 5, column "PE GUARANTEES (EXT-P)", rows requests, data, accounting, flush, capacities | **the PE has no external-service interface of its own.** EXT-P reduces to: the PE's L1 port obeys the L1 port and ownership contracts; its completion is issued only at local retirement. The rows "requests", "accounting" (SOI's table, Q-4), "flush" (the port flush issued by the PE's issuer) and "capacities" (XOPW, XOPR, XCR) describe the system manager's side of the endpoint. Columns EXT-E and EXT-U are unchanged. Q-5 = OB-8 stays NOT ESTABLISHED and is not narrowed |
| section 2, rows X-1 .. X-10, Q-1 .. Q-5 | invariants that mention SOI (X-7 to X-9, Q-4) become obligations at the PE / system-manager boundary; their restatement is due with the Stage 8 contract. None is discharged or dropped |
