# 199. PE-2: responsibility matrix for the eleven aliasing paths (generation and identity reuse)

> Status: **RESPONSIBILITY MATRIX FOR THE JOINT REVIEW; DOCUMENTATION ONLY** (owner, docs/194 item 7). The eleven paths are those of docs/191 section 6, unchanged in number and content. It is written under the selected authority direction (docs/194 item 2; docs/195) and the revised clauses of docs/196. **Requirement that governs every row: identity and storage reuse must not alias a live stale command, reference or response. Generation-wraparound safety remains NOT ESTABLISHED. No generation width is fixed and no wraparound mechanism is selected.** Nothing was run; no PE-2 RTL exists; "verification obligation" names what would have to be shown and by when, not something shown. Deadlines are the confirmed ones (docs/101, docs/129 section 4, docs/192); none is moved.

## 1. Parties

| party | short | what it is |
|---|---|---|
| issuer | ISS | presents commands and descriptors to the PE |
| system manager | MGR | drives the system-side port's control channel: ACQUIRE, RELEASE, QUERY; allocation plan; cleanup |
| L1 ownership controller | L1C | `rtl/l1/l1_own.v` and the L1 front end, unchanged; approved contract docs/60 |
| PE controller | PEC | command table, sequencer, context manager, the PE's L1 port clients (no RTL yet for the first three) |
| transaction endpoint | TEP | the system-side endpoint executing data operations and holding their accounts (the stand-in agent today) |

"Producer guarantee" is what the party that CREATES the possibly stale thing must ensure; "consumer enforcement" is what the party that would ACT on it checks by itself.

## 2. The matrix

### AL-1 A data request of an old generation still in flight commits into, or reads from, a reused range

| | |
|---|---|
| producer guarantee | none needed: whoever issued the request (PEC, TEP) need do nothing |
| consumer enforcement | **L1C, hardware:** an entry is FREE, and its range reusable, only when no request of it is outstanding on any port and no port that had one is still flushing (docs/60 AQ-5, TK-4, OI-6). Independent of tokens and of the generation width |
| authorization and logical lifetimes | region-entry lifetime ends at FREE, never at RELEASE; an accepted request keeps its permission until it ends (PM-6) |
| transaction retirement condition | the entry's retirement IS the condition |
| reset and fault implications | PE reset: port 0's flush cancels its reads; counts zero when the flush is done (FL-3). L1 reset: every channel cleared before any entry is FREE (RS-4, RS-8) |
| responsible owner | L1C (PE repository) |
| verification obligation and deadline | property B4 / OI-6, part of **OB-3: compositional proof proposed, MANUAL REVIEW PENDING**; with OB-2. **Before Stage 7** (confirmed) |

### AL-2 A token of an old generation held by the PE is presented after the generation value has recurred

| | |
|---|---|
| producer guarantee | MGR hands the PE, through ISS, only tokens of current generations (docs/195 section 4.1 step 5) |
| consumer enforcement | **PEC:** a token exists in the PE only inside a command's descriptor and that command's authorization; it is dropped at the command's retirement, at flush and at reset; no token is kept in a context, a handle or a queue beyond that (docs/196 PA-O5 r1, RA-5 r1; docs/183 PA-U8; docs/197 SH-9). L1C refuses a dead token only inside the detector's range |
| authorization and logical lifetimes | token lifetime within the command authorization, within the region-entry lifetime |
| transaction retirement condition | the command's completion is issued only after its tokens are dropped |
| reset and fault implications | reset drops every token; fault and abort drop the command's |
| responsible owner | PEC |
| verification obligation and deadline | an invariant over the command table: every token held is covered by an accepted, unretired command. **Stage 7 acceptance** (the sequencer names regions); regressed at Stage 8 |

### AL-3 A token of an old generation held by anyone else (the issuer, the manager's own queues, another PE behind the system-side port) is presented after the value has recurred

| | |
|---|---|
| producer guarantee | **MGR and every holder:** TK-2: a holder does not present a token after it has caused or learnt of the end of the region; every port drops its tokens at its flush handshake. MGR tells its grantees (docs/60 TK-2: "how is outside the hardware") |
| consumer enforcement | L1C: the generation check, a detector within 16 releases of the entry and no L1 reset (TK-3); the port check (TK-6): a port that is neither writer nor reader is refused whatever it presents. **Nothing beyond that range** |
| authorization and logical lifetimes | a holder's copy of a token must not outlive the region-entry lifetime; nothing enforces it |
| transaction retirement condition | MGR must not reuse an entry while any holder may still present its old token: a condition on the system's own bookkeeping |
| reset and fault implications | a manager flush or an L1 reset kills every token of the affected regions in every holder; across an L1 reset no detection is claimed |
| responsible owner | MGR; the architecture owner for other PEs and the runtime (`aix-arch` docs/92 IG-3) |
| verification obligation and deadline | **UNVERIFIED environmental assumption.** Required: an owned and verified upstream discipline, or an enforceable lifetime mechanism. Part of **IO-G: before Stage 7 integration** (confirmed). JOINT |

### AL-4 Content in an operand context, loaded from an old generation, is matched by identity to a new command

| | |
|---|---|
| producer guarantee | none upstream once AL-5 holds; under the selected direction the PE's knowledge that a region was continuously authorized rests on MGR not releasing it meanwhile (AL-5) |
| consumer enforcement | **PEC:** a source-dependent context is invalidated when the PE's authorization of its source region ends; binding by identity only while the authorization has been continuously held; captured content bound to accepted commands has its own lifetime and is never re-matched by identity (docs/196 PA-C4 r1) |
| authorization and logical lifetimes | captured content: until the last bound command's use ends. Source-dependent content: within the PE's authorization of the region |
| transaction retirement condition | the invalidation is part of the retirement of the last command naming the region |
| reset and fault implications | reset clears every context; abort releases or anonymizes the contexts of the aborted command (docs/183 PA-C5) |
| responsible owner | PEC |
| verification obligation and deadline | invariant: no context is bound by identity unless a chain of accepted commands kept the region authorized since its load. **Stage 7 acceptance.** **Not sufficient for wraparound safety** (docs/196 PA-C8) |

### AL-5 An accepted, not yet executed command names (entry, generation); the region is released and re-acquired until the value recurs before the command reads

| | |
|---|---|
| producer guarantee | **MGR:** RELEASE of a region only after the PE has reported the retirement of every command naming it, and no further command naming that generation will be issued (docs/196 PA-U3 r1 (d); docs/197 SH-8). **ISS:** never re-presents a descriptor of a released generation |
| consumer enforcement | L1C: a request under a released generation is refused (STATE while RETIRING; TOKEN after FREE) **until the value recurs**, then accepted. PEC: none possible: it does not see the region table. A refusal is a FAULT of the command |
| authorization and logical lifetimes | the descriptor's lifetime (its command's) must lie inside the region-entry lifetime: MGR's obligation |
| transaction retirement condition | MGR's release decision waits for the completions of all commands naming the region |
| reset and fault implications | after a PE reset the pre-reset commands are void and issue nothing, so they cannot read; MGR must still not treat the reset as retirement before the port's flush is done (docs/195 section 4.1) |
| responsible owner | MGR (release); ISS (descriptors) |
| verification obligation and deadline | **UNVERIFIED; no hardware enforces it** (docs/195 K-3). Required: a verified manager discipline (an invariant of the manager's own table: no RELEASE while a command naming the region is outstanding). **Before Stage 7**, with IO-G; the PE-side half (the completion really is the retirement report) is **Stage 7 acceptance**. JOINT |

### AL-6 A response, completion or data word of a retired command is matched to a new outstanding item

| | |
|---|---|
| producer guarantee | TEP and L1C: exactly one response per accepted operation or request, to the port that issued it |
| consumer enforcement | **PEC:** a command retires only after every item it issued is accounted for, so nothing of a retired command remains to arrive; identifiers are unique among outstanding items (S-G1); an item that matches nothing live has no effect (AUTH-6) |
| authorization and logical lifetimes | every issued item's lifetime lies inside its command's |
| transaction retirement condition | docs/196 PA-O5 r1 |
| reset and fault implications | abort: outstanding items are waited for or cancelled by the port's flush, then accounted (S-G8). Reset: AL-7 |
| responsible owner | PEC; L1C for the port's channels; TEP for system-side operations (none are the PE's under reading K-2 (a) of docs/195) |
| verification obligation and deadline | S-G1, S-G5, S-G8, X-10, exactly-one completion: **Stage 7 acceptance.** The read-out side rests on C1 to C3 (**before Stage 7**, relative to the issuer guarantees). The alignment of the endpoint's and the L1's accounts is **OB-8: NOT ESTABLISHED, entry gate of Stage 7** |

### AL-7 The same across a PE reset: the identifier space restarts and a pre-reset response carries an identifier just reissued

| | |
|---|---|
| producer guarantee | L1C: after the flush handshake nothing of the port can still commit or return (docs/60 FL-3, FL-5). TEP: `x_flush`: the external side drops what it held (EXT-E), relevant only if the PE has system-side operations (reading K-2 (b)) |
| consumer enforcement | **PEC:** issues nothing before its port's flush handshake is done (FL-6); accepts no command before that |
| authorization and logical lifetimes | every pre-reset item's lifetime ends, at the latest, at the completion of the flush handshake |
| transaction retirement condition | reset is not retirement: quiescence is established by the handshake, not by the reset (docs/196 PA-O6 r1; docs/195 section 4.1 step 2) |
| reset and fault implications | this path is the reset case |
| responsible owner | PEC and L1C; TEP under reading (b) |
| verification obligation and deadline | for the L1 port: the flush properties of the approved L1 (existing PE-1.5 evidence under OB-2 / OB-3's standing), re-established for the PE-2 top: **Stage 8 acceptance.** For the external side: OB-8, **before Stage 7.** Whether an identifier epoch is wanted in addition is open (docs/190 section 5) |

### AL-8 A reference set made for another written state is paired with the operand's current state

| | |
|---|---|
| producer guarantee | **the producer and ISS:** a reference vector is valid for exactly one written state of the elements it bounds; the command names references of the same tensor state as its operands (`aix-arch` docs/61 MD-6, MD-13, section 10; IS-2). **No producer, format, transport or identity mechanism exists in any repository** |
| consumer enforcement | **PEC and the engine:** validity is enforced at every block (the launch check), so a stale set that does NOT bound the data faults the product (docs/183 PA-R4, PA-R10). A stale set that still bounds the data gives a VALID product the PE cannot distinguish (docs/183 PA-R8 (b)). Inside the PE the captured set is written once and never reused across products (docs/196 PA-R14 r1) |
| authorization and logical lifetimes | captured set: product-wide. Delivery region: block-local when riding in an arena. Neither lifetime carries identity; an arena generation identifies a refill, not a tensor state |
| transaction retirement condition | the product's retirement discards the captured set |
| reset and fault implications | reset and abort discard it; a late invalidation discards the whole product |
| responsible owner | the architecture owner (identity mechanism; producer contract); ISS for the binding; PEC for validity |
| verification obligation and deadline | **IO-G: OPEN; no mechanism, no proof, no RTL.** "A proof or an enforceable lifetime mechanism that no reference vector is paired with a written state other than the one it was made for" **before Stage 7 integration** (confirmed); the producer contract **before integrated Architecture B implementation** (confirmed). PE side (validity, write-once, lifetime): ENG-V5, ENG-V6 at **Stage 3**; AE-12 at Stages 3 and 7. JOINT |

### AL-9 An L0 slot's old content is read after the slot was rewritten, or a slot is rewritten under a reader

| | |
|---|---|
| producer guarantee | none upstream: the L0 is PE-local |
| consumer enforcement | **PEC:** a slot is overwritten only after the last accepted job reading it has finished; a read-out only after the rows are committed (S-G6, X-6); DMA-IN identifiers unique among outstanding (S-G1) |
| authorization and logical lifetimes | L0 slot lifetime: DMA-IN issue to the end of the last reader; inside the command's lifetime |
| transaction retirement condition | slots are released in the command's retirement |
| reset and fault implications | reset clears the tables; abort accounts for outstanding transfers first (S-G8) |
| responsible owner | PEC |
| verification obligation and deadline | S-G6, X-6: **Stage 7 acceptance** |

### AL-10 A QUERY answer (FREE) is acted on after it has stopped being true

| | |
|---|---|
| producer guarantee | **MGR:** one decider per entry: the party that observed FREE is the only one that may acquire that entry; entry sets are reserved per product (docs/196 PA-A11) |
| consumer enforcement | L1C: a second ACQUIRE is refused INUSE or OVERLAP with no side effect (AQ-1, RF-1): safe. The PE is not involved: it issues neither QUERY nor ACQUIRE |
| authorization and logical lifetimes | a QUERY answer has no lifetime of its own; only the ACQUIRE's acceptance reserves |
| transaction retirement condition | none |
| reset and fault implications | a refused ACQUIRE is the manager's to retry or re-plan; never a PE fault under the selected direction |
| responsible owner | MGR |
| verification obligation and deadline | L1C side: existing table properties under OB-2 / OB-3's standing, **before Stage 7.** MGR side: outside the PE; an obligation of the system-level admission protocol (`aix-arch` docs/82, docs/92 IG-8). JOINT |

### AL-11 Anything, across an L1 reset: generations restart at zero and every old token equals a current one

| | |
|---|---|
| producer guarantee | **every holder on every port** drops its tokens when it sees the reset (`fl_done` without having asked; TK-2, RS-8); MGR and ISS re-present nothing from before the reset |
| consumer enforcement | L1C: every channel is cleared, so nothing old is in flight (AL-1 holds across it); **no detection of an old token is claimed across an L1 reset** (RS-4, TK-3). PEC: its link controller aborts every outstanding descriptor and the PE drops every token (RS-8) |
| authorization and logical lifetimes | every token's lifetime ends at the L1 reset |
| transaction retirement condition | every command in progress ends ABORTED, or the PE is reset with the L1 |
| reset and fault implications | this path is the reset case; a warm restart that resets the L1 is the worst case for aliasing |
| responsible owner | MGR and ISS (and the architecture owner for other PEs); PEC for its own tokens |
| verification obligation and deadline | PE side: tokens dropped and descriptors aborted on `fl_done`: **Stage 7 / Stage 8 acceptance.** Holder side: **UNVERIFIED environmental assumption**; with IO-G, **before Stage 7.** JOINT |

## 3. By party: what each must guarantee

| party | guarantees it owes | paths | status |
|---|---|---|---|
| **L1 ownership controller** | no reuse of a range while a request is outstanding; token, bounds, port and state checked at acceptance; refusals without side effect; flush leaves nothing in flight | AL-1, AL-7 (L1 side), AL-10 (safety), the detector in AL-2, AL-3, AL-5 | approved contract, implemented; verification QUALIFIED: OB-2 established-composed qualified, OB-3 review pending |
| **PE controller** | tokens only inside an authorization; completion only after everything is accounted for and dropped; source-dependent contexts invalidated; captured state with its own lifetime; nothing issued before the flush handshake; L0 slot discipline | AL-2, AL-4, AL-6, AL-7, AL-9, the PE side of AL-8 and AL-11 | proposed clauses; **no RTL**; Stages 3, 7, 8 |
| **system manager** | release only after every naming command's completion and never on a reset alone; reuse only after observed FREE; one decider per entry; reserved entry sets; current tokens only; cleanup after faults and resets | AL-3, AL-5, AL-10, AL-11 | **no design, no verification.** Outside this repository |
| **issuer** | descriptors only for live generations and ready regions; references bound to the operand state; nothing pre-reset re-presented | AL-3, AL-5, AL-8, AL-11 | **no design, no verification** |
| **transaction endpoint** | one response per operation; nothing delivered after its flush | AL-6, AL-7 | PROVED for the stand-in only (docs/128 section 5); OB-8 NOT ESTABLISHED |
| **producer / architecture** | reference identity and its lifetime | AL-8 | **nothing exists; IO-G open** |

## 4. Standing

| | |
|---|---|
| carried by hardware that exists | AL-1; the L1 side of AL-7 and AL-10. Under a composition review that is pending |
| carried by proposed PE clauses, no RTL | AL-2, AL-4, AL-6, AL-9; the PE sides of AL-7, AL-8, AL-11 |
| carried only by guarantees of parties outside the PE, unverified | AL-3, AL-5, AL-10 (absence of refusals), AL-11 |
| carried by nothing | the pairing in AL-8 |
| **generation-wraparound safety** | **NOT ESTABLISHED.** A reusable-arena ring makes wraparound routine (32 generations per entry in one K = 32,768 product at the baseline, against a detector range of 16), so every row above is exercised in normal operation |
| what a wider generation would change | the range of the detector in AL-2, AL-3, AL-5. Nothing in AL-8, AL-11. No width is proposed |
| what must not be concluded | that context invalidation (AL-4), or any single row, establishes safety; that an unverified guarantee is a property |
