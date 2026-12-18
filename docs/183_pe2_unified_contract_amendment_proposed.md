# 183. PE-2: PROPOSED unified contract amendment (for the joint contract review)

> Status: **PROPOSED; DOCUMENTATION ONLY** (owner, docs/180 item 6). It is a proposal for the joint contract review and is in force nowhere. **`docs/128`, `docs/115`, `docs/125`, `docs/114`, `docs/112` and `docs/60` are NOT edited;** until the amendment is approved they stand as written, and where this text differs from them the difference is listed in section 13. Every clause is a statement about RTL that does not exist; none is proved, simulated or synthesized; no admission logic, no engine change and no encoding is created by it. Architecture A remains normative and W = 48 the production default. B56/S24 is the selected PE-2 DESIGN DIRECTION (docs/180 item 5), B64/S32 a numerical reserve: a clause marked **[B]** describes that direction and applies only if Architecture B is adopted; a clause without the mark applies under either architecture. Stage 3 is not authorized. Nothing was run for this document.
>
> Sources read: `aix-pe` docs/112, 114, 115, 122, 125, 126, 128, 151, 167, 172, 177, 178 and the register docs/101; `aix-arch` at the pinned commit `b8954259d87acd74c7bde61538b438d237998406` (read only, `git show`): docs/61 revision 2 (working producer specification), docs/65 section 9, docs/82, docs/88, docs/92, docs/95, docs/96. Clause names of `aix-arch` are cited as "arch:NN id".

## 0. Conventions

**Three classes of clause, never mixed.**

| class | meaning | a violation |
|---|---|---|
| **V** validity and arithmetic safety, MANDATORY, hardware-enforced by the PE | what the PE itself guarantees whatever its environment does | never yields a successful completion or an observable result |
| **G** guarantee owed TO the PE by a named party (issuer, producer, manager, architecture) | what the PE may assume; each needs an owner and a verification on that owner's side | where the PE can observe the violation, class V applies; where it cannot, the clause says so and names the residual risk |
| **Q** numerical-quality objective | accuracy targets (slack, window, coverage). Reported, never a validity condition in the PE unless the approved architecture contract makes one normative | the product completes with the report; it is never presented as meeting the stricter target |

"Refuse", "fault", "abort", "reset" and "retire" have the meanings of section 6 only. "Issuer" is whoever presents commands to the PE; "manager" is the L1 port that acquired a region (docs/60). Clause identifiers are new (prefix `PA-`); existing identifiers (AUTH-n, RES-n, L-n, S-Gn, X-n, NUM-V, ENG-Vn, IOK-n) keep their meaning and are cited, not renumbered.

**Not frozen by this amendment (owner):** any metadata format beyond what docs/125 already uses as a working assumption; any hardware status or refusal encoding, field width or signal; the generation width (`L1OWNGW` = 4 stays a working value); the identity mechanism for reference metadata; any numerical-quality threshold (slack limit, V-8 ceiling); KPRODUCT_MAX as a number; NCMD, NRES, ND; where comparators sit and in which cycle they are evaluated.

## 1. K extents: engine job and product (incorporates IO-K, docs/177)

| id | class | clause |
|---|---|---|
| PA-K1 | V | **IOK-1 to IOK-9 of docs/177 are incorporated as written and are MANDATORY.** An illegal K extent never produces a successful result. Nothing below weakens them |
| PA-K2 | V | **KMAX** is a build parameter of the engine: the largest `k` of ONE engine job (one tile job or one K-block); 128 in the candidate; its reasons are the operand-buffer depth and the per-block term bound the cell proofs use. Every `start` has 1 <= k <= KMAX; k = 0 is illegal. The engine itself compares nothing with KMAX (docs/163), so this is the duty of admission and of everything between admission and `start` (IOK-2, IOK-6) |
| PA-K3 | V [B] | **KPRODUCT_MAX** is the largest inner dimension K of ONE logical product accumulated in one accumulator context. Its reason is different: no accumulator overflow by construction, `log2(KPRODUCT_MAX) + 16 + S <= W - 1` (docs/125 section 2). It is a function of (W, S) and is a candidate value (32,768 at W = 56, S = 24) until B is decided. Under Architecture A there is no product-wide accumulation and only PA-K2 applies inside the PE |
| PA-K4 | V | KMAX and KPRODUCT_MAX are never substituted for each other: a check against one is not evidence for the other; the two limits, and an optional runtime `k_product_lim` <= KPRODUCT_MAX, are distinct quantities in the contract, in the capability the issuer reads, and in verification |
| PA-K5 | V [B] | the running sum of the accepted blocks' `k` of a product is maintained in PE-local state from FIRST; a block is admitted only if `sum + k <= limit` evaluated overflow-safely (IOK-4); the engine's own `ksum` check before launch (docs/114 D4) is a second, independent barrier and not a replacement |
| PA-K6 | V [B] | LAST closes the product only if the sum then equals the declared `k_total`; a LAST that would leave it unreached or exceeded is refused where the command reveals it and is otherwise a fault of the product (IOK-8) |
| PA-K9 | V | the same holds for the WHOLE shape of a job, not only `k`: 1 <= m <= R (R / 2 in SPLIT and for partition 1) and 1 <= n <= C at `start`, checked at admission on the whole field and unchanged up to `start`. The engine proofs assume exactly this shape contract (`a_shape0`, `a_shape1`), which is wider than "k <= KMAX" (independent review, docs/181 section 3, F-5) |
| PA-K7 | G | the issuer never constructs a job or a product outside these limits, and the `k` of a command equals the extent of the operand ranges its descriptors name (IOK-5). Owner: issuer. The PE's checks do not depend on it |
| PA-K8 | G | a reduction longer than KPRODUCT_MAX, or split across PEs, is not a PE product: it is combined above the PE by the architecture's rule (arch:65; CF-9 open). The PE neither performs nor assumes that combination |

## 2. Product lifecycle: initialization, continuation, finalization, retirement

One accumulator context per partition; at most one live product per partition; non-preemptive (docs/128 section 3, RES-1; docs/112 section 4).

| id | class | clause |
|---|---|---|
| PA-P1 initialization | V | a product is initialized by exactly one accepted FIRST (or SINGLE) in a partition with no live product. Initialization means: the product record is written (identity, declared total, destination, running sum = k); the rows' accumulators and sticky special-value flags start from zero at the first term of the FIRST block; **[B]** the reference registers hold the product's reference set, written while no product was live. Nothing of an earlier product (accumulator, flag, reference, running maximum, ownership bit, pending row) is observable by or mixed into the new one |
| PA-P2 continuation | V [B] | a CONT or LAST block is accepted only for the live product of its partition, with that product's identity, the successor block index, the same declared total and destination. It continues the SAME accumulators without clearing them, under the SAME references. No drain and no result row is produced by a non-final block; its completion (DONE at `blk_done`, L-3) says nothing about the product's result |
| PA-P3 hold | V [B] | between blocks, under stall and under backpressure the accumulators, flags, references and the product record do not change; nothing bounds the wait (L-6); the partition accepts only blocks of that product, ABANDON or FLUSH |
| PA-P4 finalization | V | finalization is the conversion of the product's rows (once per product), their commit, read-out into the destination and, if requested, the seal. It begins only after every check that can invalidate the product has completed (PA-R9). Exactly one drain per product (ENG-V7). The result exists only with the final command's DONE (L-4) |
| PA-P5 retirement | V | every product ends in exactly one of: normal retirement after finalization; retirement after fault; retirement after abort; reset. In each, everything the product held is released exactly once (section 6): accumulator rows and their ownership, reference registers and running maxima, the product record, operand contexts reserved for it, descriptors and operations outstanding for it, command-table entries, the command authorization of every region its commands named. A partition accepts a new FIRST or SINGLE only after the previous product's retirement is complete |
| PA-P6 single job | V | a SINGLE job is a product of one block that is initialized and finalized by the same command; with no references it is a block of Architecture A (aix-arch docs/42, Amendment 1 included) and is cycle- and bit-identical to the existing engine (ENG-C1; a verification obligation, not yet evidence for a refined engine) |
| PA-P7 invariance | V [B] | for fixed valid references the result does not depend on block sizes, boundaries, stalls or waits (docs/125 section 1; ENG-V4) |
| PA-P8 not provided | - | preemption, switching between unfinished products, spill or reload of accumulators, a third operand context (docs/128 section 1): unchanged exclusions |

## 3. Reference metadata: consumption, validity, identity, generation, lifetime [B]

The PE is a CONSUMER. No producer, format or transport exists in any repository (arch:61 status); the producer contract is the architecture's and is a confirmed gate before integrated Architecture B implementation (docs/101 section 9).

### 3.1 Consumption and validity (class V)

| id | class | clause |
|---|---|---|
| PA-R1 consumption | V | a multi-block product consumes one reference set: one reference per output row (bounding that row of A over the product's whole K range) and one per output column (bounding that column of B). The set is in the PE's reference registers BEFORE the first block is launched and is used for every block and for the conversion. A SINGLE job may omit references (then its own block maxima are used, as today) |
| PA-R2 write-once | V | the reference registers of a partition are written only while no product is live there and are stable from FIRST's launch to the product's retirement (ENG-V6). The PE never adjusts, recomputes or substitutes a reference |
| PA-R3 legal values | V | a reference is legal only inside the value range the approved metadata contract defines (working assumption: 1 .. 254, arch:61 MD-1). A set with an illegal value, the wrong length for the product's m and n, or the wrong axis, is INVALID metadata. The range and the representation are the architecture's and are not frozen here |
| PA-R4 no underestimate enters a cell | V | before each block is launched, the block's row and column maxima (as the engine computes them while loading) are compared with the references; if any maximum exceeds its reference the block is NOT launched and the product is invalidated (docs/114 D5, ENG-V5). No deficit is ever saturated or wrapped for an accepted block (AE-2) |
| PA-R5 completeness of the check | V | PA-R4 covers every row i < m and column j < n of every block of the product, including the last, and is evaluated on the values actually loaded into the operand context the block will use |

### 3.2 Missing, invalid and stale references

| id | class | case | detected | outcome |
|---|---|---|---|---|
| PA-R6 missing | V | a multi-block product without a reference set | at acceptance of FIRST where the command reveals it | REFUSED; no effect (CF-2, PR-2). If the set was named but cannot be obtained after acceptance (its source is refused by the L1, the transfer is aborted): FAULT of the product before any block is launched |
| PA-R7 invalid | V | illegal value, length or axis (PA-R3); underestimate (PA-R4) | illegal format: when the set is consumed, before FIRST's launch. Underestimate: at the offending block's launch check, possibly after earlier blocks were accumulated | FAULT of the product (PA-R9, section 6); a named semantic outcome per case (CF-3, PR-4; names as arch:61 section 13.1 are working names, encodings not frozen) |
| PA-R8 stale | V for what the PE can observe; G for the rest | a reference set that describes another written state of the operand than the one delivered | (a) observable: the L1 refuses a read under a dead token (TOKEN) inside the generation detector's range; an identity field of the command contradicts the product record. (b) not observable: a stale set that still bounds the delivered data | (a) FAULT of the product. (b) **the product is VALID and completes with the defined result for those references** (arch:61 MD-11): numerically sound, not the result the kernel's record predicts. The PE cannot detect (b). It is excluded only by the guarantee PA-R11 |

### 3.3 Late invalidation; no successful invalid result (class V)

| id | class | clause |
|---|---|---|
| PA-R9 | V | **NUM-V (docs/125) is incorporated as MANDATORY.** Every check that can invalidate a product completes BEFORE any result of it can be observed: each block's launch check precedes that block's accumulation; the last block's checks precede the conversion of the product's first row; the destination is written only by rows converted after that point and is sealed only after the last of them is committed |
| PA-R10 | V | **an invalid product never completes successfully.** Its final command does not return DONE; its destination is not sealed, so no reader is admitted (docs/60 PM-3); nothing of it is exported; accumulators and references are discarded; every other accepted block of it completes non-successfully (L-5). The PE completes no best-effort value, does not re-execute under Architecture A, does not retry (arch:61 13.3, 13.5). Invalidation is of the whole product and is partition-local (section 8) |

### 3.4 Identity, generation, lifetime

| id | class | clause |
|---|---|---|
| PA-R11 identity | G | a reference set is bound to the operand elements it bounds: same tensor, same written state, same row or column range, K range covering the product's (arch:61 MD-6, section 10). **Owner: the issuer and the producer, by the mechanism the architecture selects (arch:61 section 11, open point O-1). The PE does not infer identity** (AUTH-5) |
| PA-R12 what the PE compares | V | whatever identity the approved contract puts into the command and into PE-local state is compared at acceptance and at consumption (product identity across blocks; the descriptor of the reference source; the generation of an L1-resident reference region, checked by the L1 like any read). A contradiction the PE can see is never ignored: refusal at acceptance or fault after it |
| PA-R13 generation is not identity | V, with a G residue | **equality of an L1 generation value does not establish that a reference set and an operand describe the same written state** (IO-G). The 4-bit generation is a bounded detector of dead tokens (within 16 releases of one entry, no L1 reset), not an identity (docs/60 TK-3, TK-7). No clause of this amendment relies on generation equality for reference identity. Under a per-block arena ring (docs/184 OA-2) an operand arena's generation identifies one REFILL, not a tensor state, and wraps inside one long product; it cannot bind a product-wide reference set at all. A proof or an enforceable lifetime mechanism for "no reference set is paired with a written state other than the one it was made for" remains REQUIRED before Stage 7 (IO-G), and no width is selected here |
| PA-R14 lifetime in the PE | V | reference registers: from their write before FIRST to the product's retirement or reset; never reused across products (arch:61 MD-14). Running maxima: the same. The command authorization of a reference source region: section 7 |
| PA-R15 stability of consumed operands | G | the operand elements a live product has not yet consumed are not rewritten while it is live; a write would end the set's validity under the product (arch:61 section 10, MEM-2). Owner: the producer's schedule and the memory ownership rule. The L1 enforces the part it can: a SEALED region accepts no write (PM-4) |
| PA-R16 shared B operand | V + G | column references are per partition (RES-3). When two halves share one B operand, both partitions' column reference sets for that operand are the same set (V: the PE writes both from the one named source when the command says the operand is shared; G, IO-S: the issuer names one identity). CF-7 stays open for the architecture's rule |

### 3.5 Numerical-quality objectives (class Q; kept apart from 3.1 to 3.4)

| id | class | clause |
|---|---|---|
| PA-Q1 | Q | reference SLACK (a valid reference above the true maximum) is a quality matter, not a validity matter. The PE reports it at finalization, row slack and column slack distinguishable (PR-5), and completes the product. It never presents the result as meeting a tighter target than the delivered references give |
| PA-Q2 | Q | whether any slack limit is NORMATIVE (a product above it must not complete successfully) is the architecture's decision (CF-1, PR-1; arch:61 section 7 and V-8). Until decided the `slack_max` field of docs/115 remains a placeholder; this amendment defines no threshold and no default abort on slack |
| PA-Q3 | Q | the window (S = 24 in the direction; S = 32 in the reserve), the truncation behaviour and the accuracy on real tensors (docs/157, docs/164: Q-b failed at 4 of 16 sites with two bits of total slack) are quality properties. None is a validity condition, and no clause of class V depends on them |
| PA-Q4 | Q | coverage not evaluated stays UNSUPPORTED COVERAGE: K above 12,288 on real tensors (AE-9), long-context attention (AE-10), constructed bounds (AE-11) |

## 4. Operand-context ownership and lifetime

Two contexts per operand buffer (A per half, B0, B1): capacity UNCHANGED (RES-8; docs/128 section 1 excludes a third).

| id | class | clause |
|---|---|---|
| PA-C1 states | V | a context is FREE, RESERVED(command), LOADING, LOADED(identity), IN_USE or RETAINED(identity) (docs/112 section 4). Exactly one accepted command holds a RESERVED or LOADING context; every reservation is attributed to one command of one partition (RES-8) |
| PA-C2 load before use | V | `start` is offered only when the contexts it names are completely LOADED (S-G9); no context is loaded or reclaimed while a job that reads it is in flight (`a_use` / `b_use`) |
| PA-C3 lifetime | V | IN_USE from the engine's acceptance of a `start` naming it until the engine no longer reports it in use; then RETAINED (content kept, reclaimable) unless an accepted command is bound to it or a PREPARE pins it |
| PA-C4 identity of a context | V | a context is reused without a load only on equality of identity, and **an identity is valid only while the thing it names is still the same written state**: (a) for a resident handle, until its RELEASE is accepted; (b) for an INLINE source, only while a command authorization of that region under that generation has been continuously held by the PE since the load (section 7). When the last such authorization ends, a RETAINED context loaded from that region LOSES its identity (it becomes anonymous: reclaimable, never matched). (c) SAME names the context the previous job of the partition used and needs no identity comparison. **Reason (by reading; no RTL exists):** docs/112 gives the identity of an INLINE source as (L1 entry, generation, range). With a 4-bit generation and arenas reused in a ring, the same triple recurs with different data after 16 releases of the entry, which a per-block ring reaches inside one long product (docs/167 section 6 answer 3). Without (b), identity equality could bind a command to stale context content |
| PA-C5 abort | V | on abort of a command or product, the contexts RESERVED or LOADING for it are released when the transfers into them have been accounted for (S-G8); an IN_USE context is released when the engine's flush has ended its use. A partition-local abort touches no context attributed to the other partition; a shared B context stays with the surviving half until it has consumed it (RES-4, RES-6) |
| PA-C6 not the L1 | - | operand contexts are DEDICATED engine storage. They are not L1 regions, hold no authorization entry and are not counted as L1 or L0 residency (docs/167 WS-1; docs/184) |
| PA-C7 evidence scope | - | "two contexts necessary and sufficient" is MODEL-ONLY within the evaluated workloads and service envelope; it is not a requirement that two suffice for any schedule |

## 5. Local admission, resource reservation, backpressure

Partition of responsibility: arch:88 section 2 as corrected by arch:92 CR-6, CR-7, CR-9 (approved in principle there). The PE establishes LOCAL legality and LOCAL room; it does not establish distributed progress and does not allocate L1 entries.

| id | class | clause |
|---|---|---|
| PA-A1 what admission decides | V | at the CMD handshake a command is ACCEPTED or REFUSED from the command itself and PE-local state only: field legality (shape, K extents of section 1, mode, partition); product order and identity (section 2); presence of references where required (PA-R6); handle legality; window and overflow-safe bounds of every named range (AUTH-2, AUTH-3); runtime limits against static capacities. A refused command has no effect whatsoever (section 6) |
| PA-A2 not-ready is backpressure | V | a full command table is expressed by not-ready on CMD, never by a refusal and never by a fault. Not-ready makes no statement about the command's legality and holds nothing on the command's behalf |
| PA-A3 waiting after acceptance | V | an accepted command may WAIT: for dependencies, for an operand context, for its mode, for a region named by an older accepted command (section 7), for its product's turn. Waiting is neither refusal nor fault. **While it waits it holds exactly what the clause that made it wait allows it to hold, and the contract states it:** a command waiting in WAIT_DEP holds its table entry and the command authorization of its regions, no operand context, no descriptor, no credit; a command in PREP holds additionally the contexts RESERVED for it and the operations issued for it |
| PA-A4 reservation before effect | V | nothing with an external effect is issued for a command before the PE-local resources that effect needs are reserved for that command: a DMA-IN descriptor only with its L0 slot and its engine queue place; a load only into a RESERVED context; a system-side operation only within the configured outstanding and credit limits; a read-out only for rows committed to the L0 (S-G3, S-G6). The PE does not rely on a downstream refusal to bound what it issues |
| PA-A5 no hold-and-wait the PE can avoid | V | the PE does not reserve an execution resource (a partition's engine slot) for a command while that command waits without bound for a memory resource the PE itself could have obtained first. Named exception, stated to the issuer, not solved in the PE: a live product holds its partition and its accumulator context while it waits for its next block (RES-9, L-6); only the issuer's next block, ABANDON or FLUSH ends that wait |
| PA-A6 conservation | V | every descriptor, operation, credit, context reservation and table entry is attributed to exactly one accepted command and is returned exactly once, in every outcome (X-10, S-G8, Q-4) |
| PA-A7 capability | G / open | the issuer learns the limits admission enforces (KMAX, KPRODUCT_MAX, table size, static capacities) by a capability mechanism that is NOT defined here |
| PA-A8 entries are not the PE's | - | the PE has no entry-aware admission rule and does not mirror the region table. Availability of L1 entries and reserved ranges, at this PE and at every PE a unit touches, is evaluated by the system-level admission protocol, in entries and in ranges reserved from ACQUIRE to FREE as well as in bytes (arch:92 section 7; arch:82 RP-2, RP-3). An ACQUIRE the L1 refuses for an accepted command is a FAULT of that command (PA-O3), not an admission outcome |
| PA-A9 progress | - | no unconditional progress claim. Conditional progress with its assumptions (PE2-R-12); end-to-end progress and the word-account alignment are OB-8, NOT ESTABLISHED, entry gate of Stage 7. Abort is never a means of progress for healthy work (arch:65 X-19) |

## 6. Outcomes: refusal, fault, abort, reset, normal retirement

Five outcomes of a command, none expressed as another (IOK-7, generalized from K extents to every cause). Encodings are not frozen.

| id | outcome | when | effect | completion record | what is released, and when |
|---|---|---|---|---|---|
| PA-O1 | **REFUSAL** | the command is not accepted (section 5) | none: no PE state changes, no table entry, no reservation, no operation, no authorization | none (the refusal is the handshake's answer) | nothing was held |
| PA-O2 | **NORMAL COMPLETION** | the command did what it asked | for a final command: result written, sealed if requested | DONE | everything the command held, after its last outstanding item is accounted for |
| PA-O3 | **FAULT** | an accepted command ends invalid by a violation the PE detected after acceptance: invalid or underestimated metadata (section 3), a K-extent inconsistency known only later (PA-K6), an L1 refusal of a request the command needed (STATE, TOKEN, BOUNDS, or a refused ACQUIRE), an external abort of its operation | no result visible; destination not sealed; for a product: PA-R10 | ERROR with the cause, on the command that found it; the product's other accepted blocks complete ABORTED with cause PRODUCT_ERROR | as PA-O5 |
| PA-O4 | **ABORT** | an accepted command is ended by request or by a failed dependency: ABANDON, FLUSH, a dependency that did not complete DONE | as fault: no result, no seal | ABORTED with the cause | as PA-O5 |
| PA-O5 | **RETIREMENT** | required in EVERY outcome after acceptance; it is the release, not an outcome class of its own | - | the completion is issued only when retirement of the command is complete | exactly once, without any new allocation: operand contexts; L0 slots; outstanding descriptors and operations (each accounted for, not assumed gone); credits; the product's accumulator rows, references and record (at the product's retirement); the command authorization of its regions (AUTH-4, AUTH-7); the table entry. **Nothing is treated as reusable before its outstanding items are accounted for.** Retirement is partition-local (section 8) |
| PA-O6 | **RESET** | `rst_n` of the PE | PE-local state is cleared without completions (L-7); all command authorizations are void and nothing is issued for a pre-reset command (AUTH-7); a live product is gone without output | none; the issuer learns of it from the reset itself | **PE-local storage only.** Reset does NOT make L1 regions FREE by itself: what happens to regions is the L1 contract's (a manager's reset retires the regions it manages, docs/60 AQ-7, RS-3; generations restart only at an L1 reset, RS-4). Items of pre-reset commands still outstanding elsewhere (a system-side operation, a response in flight) are accounted to nothing live and have no effect (AUTH-6) |

| id | class | clause |
|---|---|---|
| PA-O7 | V | exactly one completion per accepted command, none for a refused one (L-1); a fault is not reported as a refusal, an abort not as a fault, a wait not as either |
| PA-O8 | V | an illegal condition the command itself reveals is REFUSED at acceptance; one that can only be known after acceptance is a FAULT; neither degrades into a successful completion (IOK-8, generalized) |
| PA-O9 | V | the retirement time of a command after its terminal cause is bounded by the PE-local items it has outstanding ONLY under the service assumptions on the L1 and the external side (DP-3; OB-8 open). The contract states the bound as conditional and does not claim an unconditional one (arch:82 RP-7 holds only under those assumptions, arch:92 section 4) |
| PA-O10 | G | the issuer treats every outcome other than DONE as no result, owns any retry, and never substitutes a different architecture's execution without the architecture's rule (CF-8 open; arch:61 IS-4) |

## 7. Region authorization and generation-safe reuse

AUTH-1 to AUTH-8 (docs/128 section 4) are KEPT as mandatory. The clauses below complete them and close the three points of reading that docs/167 and arch:92 section 9 record as unresolved. The L1 contract docs/60 revision 5 (APPROVED, implemented, verification qualified: OB-2, OB-3) is not changed: no incremental visibility, no partial release, no table expansion, no capacity change.

| id | class | clause |
|---|---|---|
| PA-U1 two lifetimes | V | the PE's **command authorization** of a region (acceptance to the command's retirement, AUTH-4) and the L1's **region-entry lifetime** (ACQUIRE to FREE, RETIRING included, owned by the manager port) are different things and are never merged. A command authorization lies inside a region-entry lifetime. Bytes and the entry are held from ACQUIRE to FREE, not from arrival to last read (docs/167 WS-9) |
| PA-U2 identity | V | a region is identified to the PE by (entry, generation) given in the descriptor or returned by the PE's own ACQUIRE for that command; the PE never infers one (AUTH-5) and never treats generation equality as more than the L1's detector (PA-R13) |
| PA-U3 **manager port (PROPOSED resolution of open reading 1)** | V | every region a command names has exactly one manager, determinable at acceptance from the descriptor: **(a)** a SOURCE with `fetch` = 0 was acquired and sealed by another party; the PE is a reader only and never releases it. **(b)** a SOURCE with `fetch` = 1 and a DESTINATION are acquired by the PE's own system-operation issuer for that command: the PE port is their manager and owes their RELEASE in every outcome in which the descriptor or the outcome requires it (after the last accepted command naming the entry has retired; after the drain for an exported destination; on fault or abort of the acquiring command if nothing else names the entry). An unsealed destination of a failed product is therefore released by the PE as its manager, unless the approved text assigns it elsewhere (docs/115 L-5 says "its manager's to release" without naming the manager). **Consequence to be accepted with this resolution:** a flush or reset of the PE port retires every region the PE manages (AQ-7), including a resident source it fetched. The alternative (the system-side port manages every region, the PE never acquires) is consistent with the PE-1.5 scenarios (docs/67) and would move ACQUIRE and RELEASE out of docs/115 3a. **The choice is for the joint review; the amendment requires only that it be made and that the release duty be stated for every outcome** |
| PA-U4 **several commands, one entry (PROPOSED resolution of open reading 2: AUTH-8 against AUTH-2)** | V | concurrently accepted commands may name ranges of ONE entry only in two cases: **(a) readers of one sealed generation:** all name the same (entry, generation) as a `fetch` = 0 source; ranges may differ or overlap; each range is bound-checked on its own (AUTH-2). **(b) writers into one open destination:** all are results written by the PE port into one WRITING region the PE acquired, with pairwise DISJOINT ranges, at most one of them requesting the seal, and that one last in acceptance order (the existing `seal` = "leave open, more results follow" case). In every other combination (a reader and a writer of one entry; a `fetch` = 1 naming an entry another accepted command names; a different generation of the same entry) the newer command WAITS until the older ones naming the entry have retired (AUTH-8). "Agree on identity" in AUTH-8 means equality of (entry, generation), not of range |
| PA-U5 **reference source and operand in one entry (PROPOSED resolution of open reading 3)** | V + G | a reference source MAY lie in the same region as an operand, as a disjoint range, when both were written through the same port and become readable and are released together (the L1's three conditions, arch:92 IG-1); it is then covered by PA-U4 (a). It is never REQUIRED to. Whether it is done is the issuer's plan |
| PA-U6 reuse only after retirement | V | the PE issues nothing for a region after the last command authorization of it has ended, and names an entry for a new ACQUIRE only after it has observed the entry FREE (QUERY), never on the assumption that RELEASE makes it free. **No clause assumes instantaneous reuse:** RELEASE starts RETIRING; FREE needs no outstanding request and no flushing port; its duration is conditional (DP-3) and unbounded if a reader never consumes and never flushes (DP-5) |
| PA-U7 stale transactions | V | a response, completion or data word for a retired command or an earlier generation is accounted to nothing live and has no effect (AUTH-6); tags are unique among outstanding items (S-G1) |
| PA-U8 generation-safe reuse | V + G | data-access safety under reuse rests on retirement (hardware: no request of an old generation is in flight when a range is reused, TK-4) and on TK-2 (holders do not present dead tokens). **V: the PE is itself a token holder and satisfies TK-2 by construction:** a token is held only inside a command authorization and is discarded at the command's retirement and at reset; a RETAINED context keeps no token (PA-C4). **G: TK-2 for every other holder** (the issuer, other PEs behind the system-side port) is an environmental assumption that must be owned and verified upstream (arch:92 IG-3). The generation width is not selected here |
| PA-U9 last line | V | the L1's own window, ownership and generation checks stay in force and do not replace any clause above; an L1 refusal of a request of an accepted command is a FAULT (PA-O3), never retried by the PE |
| PA-U10 sealed means committed, not initialized | G | SEALED says every accepted write is committed, not that every word was written (CC-1, CC-2). That every word a reader will read was written is the writer's and manager's guarantee (arch:92 IG-7); for a destination the PE writes, it is the PE's: a destination is sealed only after the last read-out of the product completed (S-G6) and only for a product that is valid (PA-R10) |

## 8. Partition-local independence and shared-resource accounting

RES-1 to RES-9 (docs/128 section 3) are KEPT as mandatory.

| id | class | clause |
|---|---|---|
| PA-I1 non-interference | V | no action in one partition (a job, a product, a refusal, a wait, a fault, an abort, a retirement) changes an accumulator, sticky flag, reference, running maximum, ownership bit, product record, pending row, output row or completion of the other (RES-2, RES-3, RES-6; ENG-V9; AE-13). Stated as a two-run property: the other partition's observable behaviour is the same whatever this partition does, up to the timing effects PA-I4 lists |
| PA-I2 partition-local flush | V | abort and fault act on ONE partition: only its valid chain, ownership bits, product record, reference registers, reserved operand contexts and outstanding descriptors are cleared or accounted. **This is a NEW engine requirement:** the existing `mode_flush` clears the whole row chain and is not evidence for it (docs/129 section 4). Not implemented; first binding at Stage 4 (one partition) and Stage 6 (both) |
| PA-I3 shared resources, accounted | V | one pool each of: L1 capacity and entries (not the PE's to allocate), DMA-IN and DMA-OUT queues, external credits and outstanding operations, the command table, the result path and (in the candidate) one converter bank. Every unit of each is attributed to exactly one command, hence one partition, so that an abort returns exactly that partition's share (RES-8, X-10). A B context is attributed to one partition or, for halves sharing B (RES-4), to both until both have consumed it |
| PA-I4 what sharing may do | V | sharing may DELAY the other partition (arbitration of the load port, the result path, the converter bank, credits); it never changes its results, never drops or duplicates its rows, never holds the result path for a partition with no final row. The delay is not bounded by this contract except where an inherited bound applies (AC-70: lane bounds proved at reduced sizes only, amendment not applied) |
| PA-I5 mode | V | FULL / SPLIT changes only when no command is staged or in flight and no product is live in any partition (RES-7) |
| PA-I6 fallback | - | `one_product_per_pe` remains the configuration fallback if the isolation argument of Stage 6 fails (docs/129) |

## 9. Full-range W = 56 converter requirements [B]

Stage 2 established DIFFERENTIAL equality of the W = 56 and W = 48 converters on sign-extended 48-bit inputs only: 2^48 of the 2^56 inputs (docs/151). It says nothing about the values only a multi-block product can produce, and nothing about correctness against a specification at either width.

| id | class | clause |
|---|---|---|
| PA-V1 domain | V | the converter gives the specified result for EVERY accumulator value a legal product can produce: every two's-complement value of W = 56 bits with magnitude up to KPRODUCT_MAX x 65,025 x 2^S (below 2^55), and, as a robustness requirement on the port, a defined result for every 56-bit value including -2^55 |
| PA-V2 scale | V | for every legal reference pair, hence every `ebase` a legal product can present, and for all special-flag combinations |
| PA-V3 specification | V | the result is the binary32 value nearest to `accumulator x 2^(ea + eb - 268 - S)`, ties to even, with gradual underflow and overflow to infinity, stated against an INDEPENDENT arithmetic specification (leading-one position, exact shifted value, rounding as an inequality on the exact value), not against another instance of the same source text. A differential proof between widths is not evidence for PA-V3 |
| PA-V4 zero and sign | V | an accumulator of exactly zero gives +0; a non-zero accumulator whose magnitude rounds to zero gives a zero of the accumulator's sign. For a product of one block under Architecture A this is aix-arch docs/42 Amendment 1 (Z-1 to Z-3, approved at `b8954259`). **[B]** What sign a product-wide accumulation returns for an underflowed non-zero sum is the same rule by construction of one conversion per product; whether the architecture wants it is part of B's adoption (AE-15, CF-9) |
| PA-V5 special values | V | sticky over the whole product: NaN, infinity x 0 and opposite infinities give the canonical quiet NaN; otherwise the infinity of the right sign; the flags decide, not the window (docs/125 section 1) |
| PA-V6 once per product | V [B] | one conversion per output element per product, after PA-R9; the `ebase` used is formed from the product's references, not from any block's maxima |
| PA-V7 single-job compatibility | V | at S = 24 the W = 56 converter on a single job gives the W = 48 result bit for bit (established differentially, docs/151; the engine-level statement is ENG-C1 / AE-4: conditional compositional equivalence, docs/182) |
| PA-V8 verification | - | **AE-1: OPEN, NOT STARTED.** Assigned by the owner to Stage 5 as a separate obligation with a separately reviewed plan and budget. PA-V1 to PA-V6 are its content. Not discharged by any Stage 2 result |
| PA-V9 reserve | - | W = 64 / S = 32 would change every cell's alignment (S is a literal in `mx_cell`) and the converter's scale; none of PA-V1 to PA-V7 is claimed for it; not implemented, not studied further |

## 10. Verification obligation per clause group (binding stages: docs/185)

| clauses | obligation | binds at (docs/129 staging, unchanged) |
|---|---|---|
| PA-K1 to PA-K6 | IOK-9 (a) to (d): exhaustive refusal over the field; `start` implies an admitted command with unchanged shape; overflow-safe comparisons at the extremes; outcomes distinguishable. `ksum` in the engine: ENG-V2 | engine part Stage 4; admission Stage 7. Until then every engine proof ASSUMES a legal shape |
| PA-P1 to PA-P7 | ENG-V3, ENG-V4, ENG-V7, ENG-V8; X-5 (agreement of the acceptance-time and execution-time product views) | Stages 4, 5; X-5 Stage 7 |
| PA-R1 to PA-R10 | ENG-V5, ENG-V6; AE-2, AE-3 (= NUM-V); the residual directed cases of AE-14 (wrong-length reference vector; ABORTED report) against model pe2-n2.0 | Stages 3, 4; end to end Stage 9 |
| PA-R11 to PA-R16 | AE-12; IO-G; IO-S; the producer contract | Stage 3 (consumer side, references as harness inputs); producer contract and IO-G before Stage 7 |
| PA-C1 to PA-C5 | S-G9; X-invariants of the context manager; PA-C4 (b) as an invariant: no reuse by identity after the authorization ended | Stage 7 |
| PA-A1 to PA-A6, PA-O1 to PA-O9 | S-G1 to S-G8; X-1 to X-6, X-10; Q-4; L-1 to L-7; exactly-one completion; five outcomes distinguishable | Stage 7; system side Stage 8 |
| PA-U1 to PA-U10 | AUTH-1 to AUTH-8; X-7 to X-9; OB-2, OB-3 (review) and OB-8 as ENTRY gates | Stage 8 acceptance; OB-2, OB-3, OB-8, C1 to C3 before Stage 7 |
| PA-I1 to PA-I5 | ENG-V9; RES-2, RES-3, RES-6, RES-7; AE-13 | Stages 4, 6 |
| PA-V1 to PA-V7 | AE-1 (independent specification, whole legal domain) | Stage 5, separate plan and budget |
| PA-Q1 to PA-Q4 | none in the PE beyond correct REPORTING of slack | Stage 4 (report); architecture for the targets |

## 11. What must be resolved JOINTLY with the architecture owner

| # | subject | clauses that depend on it | open item |
|---|---|---|---|
| J-1 | normative adoption of Architecture B (or its refusal); KPRODUCT_MAX | every [B] clause | arch D17 gates; G-2 NOT MET there |
| J-2 | reference metadata: value range and representation, vector length and axis conventions, transport | PA-R1, PA-R3, PA-R6, PA-R7 | arch:61 (working, non-normative); producer contract (gate before integrated B) |
| J-3 | identity mechanism and stale-reference prevention | PA-R8, PA-R11 to PA-R13, PA-C4, PA-U8 | IO-G; arch:61 O-1; arch:92 IG-3, IG-4; CF-5, PR-6 |
| J-4 | slack policy: quality target against normative limit; V-8 ceiling; report format | PA-Q1, PA-Q2 | CF-1, CF-4; PR-1, PR-5 |
| J-5 | outcome vocabulary and detection points; mapping to ISA-level meaning | PA-O1 to PA-O8, PA-R6, PA-R7 | CF-2, CF-3; PR-3, PR-4; arch G-6 (ISA half unwritten) |
| J-6 | shared-operand metadata consistency | PA-R16 | CF-7, IO-S; PR-7, PR-8 |
| J-7 | fallback after invalidation; combination above the product; zero sign above one block | PA-O10, PA-K8, PA-V4 | CF-8, CF-9, AE-15 |
| J-8 | memory ownership: which alternative; manager port; several commands per entry; entry and range admission above the PE | PA-U3, PA-U4, PA-U5, PA-A8 | AR-1; arch:92 sections 9, 10; docs/184 |
| J-9 | L1 capacity and delivery-rate profiles | none changed here | CF-10, CF-11 (reported separately, neither replaces the other) |
| J-10 | issuer guarantees with owners and verification | every class G clause | arch:92 IG-1 to IG-8; arch:88 section 2.1 |
| J-11 | reduction endpoint and cross-PE semantics | PA-K8 | arch:65 section 9 |

PE-local, not joint (owner of `aix-pe` decides): the engine refinement set (docs/114), partition-local flush, the context manager's rules, NCMD / NRES / ND, comparator placement, stage contracts and budgets.

## 12. Relation to recorded conflicts and proposals (none resolved by this document; each is answered from the PE side as a proposal)

| recorded item | answered by |
|---|---|
| IO-K (docs/177) | PA-K1 to PA-K7 |
| CF-1 / PR-1 slack | PA-Q1, PA-Q2 |
| CF-2 / PR-2, PR-3 missing references; post-acceptance violations | PA-R6, PA-R7, PA-O3 |
| CF-3 / PR-4 explicit outcomes for out-of-range references and excessive K | PA-R7, PA-K1, PA-O8 |
| CF-4 / PR-5 row and column slack distinguishable | PA-Q1 |
| CF-5 / PR-6 generation; IO-G | PA-R13, PA-C4, PA-U8 (requirement stated; mechanism and width NOT selected; IO-G stays OPEN) |
| CF-7 / PR-7, PR-8; IO-S | PA-R16 |
| CF-8, CF-9 | not answered: architecture questions (J-7) |
| CF-10, CF-11 | not answered: parameter conflicts, unchanged |
| AE-1 | PA-V1 to PA-V8 (requirement text; verification NOT STARTED) |
| AE-2, AE-3, AE-12, AE-13 | PA-R4, PA-R9 / PA-R10, PA-R11 to PA-R14, PA-I1 / PA-I2 (requirement text; verification NOT STARTED) |
| arch:92 section 9 items 1 to 3 | PA-U4, PA-U3, PA-U5 (proposed resolutions) |
| arch:92 CR-6, CR-7 | PA-O3, PA-A3, PA-U1 |

## 13. Differences from the existing proposed texts (which stay unedited until approval)

| existing text | this amendment |
|---|---|
| docs/115 section 4: refusal code BAD_SHAPE covers k > KMAX; K_PRODUCT covers `k_total` | kept in meaning; made MANDATORY, overflow-safe and exhaustive (PA-K1); KMAX and KPRODUCT_MAX never substituted (PA-K4) |
| docs/125 section 4.4, row "slack above the configured limit": invalidation | already amended by the owner (docs/131 item 6); here slack is class Q with no default abort (PA-Q1, PA-Q2) |
| docs/115 completion codes METADATA_INVALID, REFERENCE_SLACK; docs/128 section 2 | names are working names; the outcome CLASSES are fixed (section 6), the encodings and the vocabulary are not (J-5) |
| docs/112 section 4: identity of an INLINE source = (entry, generation, range), "equality of identity is the only ground for reuse" | restricted by PA-C4 (b): identity valid only while the authorization has been continuously held |
| docs/128 AUTH-8 against AUTH-2 | reconciled by PA-U4 |
| docs/115 L-5: an unsealed destination "is its manager's to release" | the manager is named (PA-U3, for decision) |
| docs/115 L-7 / docs/128 AUTH-7: reset | completed by PA-O6: reset frees PE-local storage only; regions follow the L1 contract |
| docs/114 `mode_flush` | partition-local flush is a new engine requirement (PA-I2), as the owner recorded in docs/129 section 4 |
| docs/125 section 3 converter | PA-V1 to PA-V8 state the full-range requirement and its independent specification |
| docs/122 section 3: "upstream holds the managing right it configures for the PE port" | consistent with PA-U3 (b); the alternative is listed |

## 14. What this document does not do

It does not amend any contract in force or proposed; adopt Architecture B; authorize or start Stage 3; fix an encoding, a field width, a generation width, a metadata format or a quality threshold; add a region-table entry or L1 capacity; propose a new RTL mechanism beyond those the approved staging already lists (docs/114, partition-local flush, admission); close IO-K, IO-G, IO-S, AE-1, AE-2, AE-3, AE-12, AE-13, AR-1, OB-2, OB-3, OB-8, AC-70 or any other obligation; or change any production default.

> **Dated pointer, 2026-12-17 (appended; nothing above is changed).** The owner accepted this document as the PROPOSED amendment for joint clause-level review, not as an approved contract (docs/187 item 5). Clause PA-U3 (b) conflates the L1 manager PORT with the party that DECIDES the operations and its stated consequence holds for one alternative only: corrected in docs/190 section 0, with the alternatives MP-1 to MP-4. Alternatives and consequences for PA-U3, PA-U4, PA-U5, PA-C4 and PA-O6: docs/190. Arena clauses RA-1 to RA-9: docs/191 section 8.
