# 60. PE-1.5d: memory-region ownership contract, version 1, REVISION 5 (section 19: the registered request boundary, docs/76; revision 3 approved in docs/65; revision 4 by the owner's decisions of docs/69: section 18)

> Status: **APPROVED.** The architecture owner approved the contract at the contract-delta review (docs/65) on the condition that the final
> amendments of that review are recorded consistently here and in the machine-readable form `spec/pe1_5/ownership_contract_v1_proposed.yaml`
> (revision 3). They are: section 17 lists them. The file keeps its name so that references hold; revision 1 is in the history at `3c01dcb`,
> revision 2 at `cf856b3`. The contract extends memory contract version 3 (docs/39), whose clause names (FL-, VA-, EP-, ID-, AB-, OR-, PW-, IN-)
> keep their meaning. Mechanisms and verification obligations: docs/61. The Option B preflight: docs/66. The arena feasibility study (MODEL
> only): docs/64. **Approved is not implemented or verified: at this revision no RTL implements a clause; the stage-d reports say what does.**

## 1. What the contract is for, and what it is not

Software schedules; hardware protects (docs/63 section 4). Stage c showed that placement, residency, eviction, re-fetch, refill-ahead and drain
order are done by software as static plans on the existing hardware, and that the hardware executes an illegal plan without noticing (docs/59).
The contract makes the hardware refuse an access that the plan's ownership does not allow.

| the contract gives | the contract does not give |
|---|---|
| a refusal, before any side effect, of every access without permission | any decision about placement, eviction, refill-ahead, drain order or priority |
| a hardware notion of "the writer has finished" that a dependent consumer's permission follows | invisibility of memory: a committed word is physically readable (OR-3); the contract controls PERMISSION |
| defined behaviour of regions and tokens under every reset and flush, including a region whose manager is reset | atomic descriptors, rollback, partial or sub-descriptor completion, progress tokens |
| a configuration that is valid before it is active (finding F-1) | a guarantee that a sealed region is fully initialized (CC-1); confidentiality (VP-3) |
| | global deadlock freedom; a latency bound; data-error detection; protection against stale tokens beyond the stated lifetime assumptions (TK-3) |

## 2. Terms

| term | meaning |
|---|---|
| capacity | `CAP = L1NB * L1DEPTH` words: one constant of the instance, the only definition of the physical capacity that any module uses (CF-8) |
| address domain | word addresses of the L1, `[0, CAP)`. A byte address on a descriptor is a word address times `L0WB` |
| region, ARENA | an entry of the L1's region table: a half-open word range `[lo, hi)`, a state, a generation, a manager port, a writer port, a set of reader ports. **The primary candidate granularity is the arena: a range that holds several blocks that are acquired, sealed and released together** (docs/63 Q6, docs/64). The contract is the same for any granularity; a table of hundreds of per-block entries is not proposed |
| region identifier | the index of the entry. **Two identifiers say nothing about the ranges: disjointness is a property of ranges (RG-2)** |
| token | (region identifier, generation) |
| manager / writer / readers | the port that acquired the region and alone releases it / the one port that may write it while WRITING / the ports that may read it while SEALED |
| request | one read request or one write request of an L1 port (docs/39). **A PE descriptor of either direction becomes exactly one L1 request** (IN-1; the read-out guard), which is what makes descriptor-level authorization possible (section 7) |
| outstanding | a read request accepted and not completely sent; a write request accepted and not acknowledged |
| authorized | of a descriptor: its one L1 request has been accepted by the L1 port guard (section 7) |

## 3. Configuration validity (finding F-1; mechanism M1, built in stage d; parameter `CFGV`)

With `CFGV = 0` the behaviour is that of record (clause VA-3: the window clipped to the capacity). With `CFGV = 1`:

| clause | rule |
|---|---|
| CF-1 | A window configuration reaches a port only as an UPDATE: `cfg_valid` with `cfg_wlo`, `cfg_whi` (and, with ownership, `cfg_manage`), answered in the cycle it is sampled by `cfg_ok` or by `cfg_err` with the code CONFIG |
| CF-2 (r2) | An update is VALID if and only if **`0 <= cfg_wlo <= cfg_whi <= CAP`**. `cfg_wlo = cfg_whi` is the EMPTY window: valid, and it means the port is DISABLED. An empty window outside the address domain (`cfg_wlo = cfg_whi > CAP`) is invalid, as is `cfg_wlo > cfg_whi` and `cfg_whi > CAP` |
| CF-3 | An invalid update is REJECTED: `cfg_err`, and nothing changes: not the pending configuration, not the active window, not any transaction of any port. It is not clipped, rounded or corrected |
| CF-4 | A valid update replaces the port's PENDING configuration, whole (bounds and rights together). It does not touch the ACTIVE window |
| CF-5 (r2) | The active window changes only at FL-4 (CLOSED to OPEN), from the pending configuration. **A port that has no accepted valid configuration cannot open.** A port that opens with the empty window is OPEN and DISABLED: it accepts no memory request (every one is refused with RANGE) and no region-control operation that needs the managing right |
| CF-6 | A rejected update leaves the previous pending AND the previous active configuration in place |
| CF-7 | Outstanding transactions are never affected by an update: activation needs a closed port (FL-9), and a closed port has none (FL-3). An invalid update on one port changes nothing on any other port |
| CF-8 | The PE's DMA-IN controller and read-out guard take the window from the ACTIVE window registers of port 0 and the capacity from CAP; they have no configuration input of their own. The ownership logic uses the same registers. **One definition of the physical capacity** |
| CF-9 | The L1 port guard checks every request against the active window and CAP independently of what any controller checked before it: the independent final protection boundary. A request it refuses with a code of docs/39 although the PE's controllers passed it is a PROTOCOL ERROR (section 8) |

Boundary cases of the window (obligation FD17): `[0, 0)`, `[CAP, CAP)` valid and disabled; `[0, CAP)` valid and whole; `[CAP, CAP + 1)`,
`[CAP + 1, CAP + 1)`, `[1, 0)` invalid. The counterexample of F-1 (capacity 4, window `[1, 6)`): rejected by CF-2; the environmental assumption E1
of the stage-a checks becomes the invariant OI-8.

## 4. Regions

| clause | rule |
|---|---|
| RG-1 (r2) | The L1 has a table of `OWNR` entries. An entry is FREE, WRITING, SEALED or **RETIRING**. Only a FREE entry has no range |
| RG-2 (r2) | **Disjointness is a property of ranges, and it includes retiring regions.** An entry becomes WRITING only if its range overlaps the range of no entry that is WRITING, SEALED or RETIRING (code OVERLAP). Invariant OI-1 |
| RG-3 | A range satisfies `0 <= lo < hi <= CAP`. A REQUEST must lie inside both the port's active window and the region |
| RG-4 | With `OWN = 1` no request to words that lie in no WRITING or SEALED region is accepted |
| RG-5 (r2) | An entry has a generation of `OWNGW` bits. It is incremented at every transition to FREE and is **reset to zero, with every entry FREE, by the L1 reset: a deterministic value after power-on and after every warm reset** (RS-4). The generation of a FREE entry is that of its next use |

## 5. Acquisition, sealing, release and retirement

A port has a region control channel (`rc_*`), answered in the cycle of acceptance.

| clause | operation | rule |
|---|---|---|
| AQ-1 | ACQUIRE(entry, lo, hi, writer, readers) | by a port with the managing right. FREE to WRITING. **(r4) `0 <= writer < NP`: an ACQUIRE that names a writer that is no port is refused OWNER** (the named owner cannot own; it is checked with the managing right and has its place in the order of codes), allocates nothing, changes no state, advances no generation and returns no valid token. Refused: RANGE (RG-3), OWNER (no managing right, or the writer is no port), OVERLAP (RG-2), INUSE (the entry is not FREE: WRITING, SEALED or RETIRING); the first that applies in this order. Returns the generation |
| AQ-2 (r2) | SEAL(token) | by the writer port. WRITING to SEALED. Refused: OWNER, STATE, TOKEN, and BUSY while a write request of the region is outstanding. **Several legal writes are permitted while WRITING; none after SEALED under that generation; rewriting needs a new generation** |
| AQ-3 (r2) | seal by completion | A read-out descriptor may carry a seal flag. When it ends OK, the region is sealed **if and only if that completion leaves the region with no outstanding write request**; the outcome reports whether it sealed (`sealed`). If another authorized writer descriptor of the region is still outstanding, nothing is sealed and software seals explicitly or flags the last descriptor. An outcome ABORTED or DENIED seals nothing |
| AQ-4 (r2) | RELEASE(token) | by the manager port. **WRITING or SEALED to RETIRING, at once; never refused for outstanding work.** From that cycle no new request and no SEAL is accepted for the region (STATE) |
| AQ-5 (r2) | retirement | A RETIRING region keeps its range (RG-2), accepts nothing, and cancels nothing: the requests accepted before complete as accepted (or are cancelled by their own port's flush, FL-2). **It becomes FREE, with the generation incremented, in the first cycle in which no request of the region is outstanding on any port and no port that had one is still flushing** (FL-3: nothing of that port can still commit or return). Only then can the range be acquired again |
| AQ-6 (r3) | QUERY(entry) | by any port: state and generation; changes nothing. **It is how a manager tells RELEASE ACCEPTED (the entry is RETIRING: permission revoked, the range not yet reusable) from RETIREMENT COMPLETE (the entry is FREE, the range reusable).** There is no other completion signal |
| AQ-8 (r3) | a seal never revives | A SEAL, or a completion with a seal flag, on a RETIRING or FREE entry is refused (STATE) and changes nothing: a RETIRING region never returns to SEALED |
| AQ-7 (r2) | no adoption | A region does not survive its manager (RS-3); there is no ADOPT and no ownership that persists across a manager reset in this version |

## 6. Permissions

| clause | rule |
|---|---|
| PM-1 | Every request carries a token. It is accepted only if the entry's generation equals the token's (TOKEN), its WHOLE word range lies inside the region (BOUNDS) and inside the port's active window (RANGE), and PM-2 or PM-3 allows it. The check is on the whole range, once, at acceptance |
| PM-2 | WRITE: only the writer port, only while WRITING (OWNER, STATE). One writer per region; with RG-2, one writer per word |
| PM-3 | READ: a reader port while SEALED; the writer port while WRITING. Any other read is refused. A reader port on a WRITING region gets STATE: the dependent consumer of an incomplete destination, refused before any side effect (Q4) |
| PM-4 (r2) | A region is sealed once per generation (AQ-2). No write is accepted for a SEALED or RETIRING region |
| PM-5 | States and who may access: WRITING: the writer (read and write). SEALED: the readers (read). RETIRING, FREE: nobody. There is no state with a writer and another port's reader |
| PM-6 (r2) | **An accepted request keeps its permission until it ends.** No later change of the region can refuse, redirect or truncate it: SEAL is refused while a write is outstanding (AQ-2), RELEASE retires and does not cancel (AQ-4, AQ-5), a region is not reused while a request of its old generation is outstanding (AQ-5). There is no ownership check after acceptance |

## 7. Descriptors: authorization, outcomes, completion

### 7.1 Authorization

| clause | rule |
|---|---|
| DA-1 | A PE descriptor becomes exactly one L1 request with the descriptor's whole L1 range and the descriptor's token. **A descriptor is AUTHORIZED when the L1 port guard accepts that request**: the whole range, the port, the state and the generation are checked in that one cycle (PM-1) |
| DA-2 | **No side effect before authorization.** Before its request is accepted a descriptor has moved no word, committed no word, released no source region and consumed no credit or slot that survives a refusal. (For the read-out engine this constrains WHEN it may release its L0 source: section 7.4) |
| DA-3 | From authorization to its terminal outcome the descriptor holds its permission (PM-6): the outstanding request is the lease. Release, seal and reuse of the region are held off by it as AQ-2 and AQ-5 say. No ownership check can fail during the ordinary execution of an authorized descriptor |
| DA-4 | Descriptor ADMISSION (the PE controller takes the record into its queue after the checks of docs/39: ZERO, ALIGN, LAST, RANGE against the window, DUPID) is distinct from AUTHORIZATION (DA-1). A descriptor refused at admission has no outcome on the outcome channel, as in docs/39 |

### 7.2 Outcomes

| outcome | meaning | memory effect |
|---|---|---|
| DENIED | the L1 port guard refused the descriptor's request for ownership (OWNER, STATE, TOKEN, BOUNDS). **Refused before side effects** (DA-2): that descriptor only; no link error; no other descriptor touched | none |
| OK | completed according to the descriptor contract: every destination write committed (CP1) | all of it |
| ABORTED | an ACCEPTED (authorized) operation terminated by a reset, a flush or a link abort | the words committed before stay; the others keep their old contents (OR-5, OR-6). No rollback |
| PROTOCOL ERROR | defensive containment of an internal or integration fault: the two sides of the PE's link disagree about the contract (a refusal with a code of docs/39 of a request the controllers passed; an acknowledgment nobody expects; an ownership refusal AFTER authorization, which PM-6 excludes) | sticky `lk_err` and a link abort: every outstanding descriptor ABORTED (docs/39 section 2.4, where this status is named REFUSED-LATE). Not an operating mechanism |

A descriptor is never reported DENIED if any part of it has committed: DENIED exists only before authorization, and nothing commits before
authorization (DA-2). After authorization the only outcomes are OK, ABORTED and, for a fault, PROTOCOL ERROR.

### 7.3 Seal and completion: three different things

| | what it is | who establishes it |
|---|---|---|
| completion of all accepted writes | no write request of the region is outstanding | hardware: the outstanding counts (OI-5, OI-7); the condition of SEAL |
| completion of all authorized descriptors | every descriptor that was authorized to write the region has its outcome | hardware for the authorized ones (they are the outstanding requests). A descriptor that is ADMITTED and not yet authorized is not known to the L1: after a seal it will be DENIED (before side effects) |
| initialization of all data a consumer may read | every word of the region that a reader will read was written in this generation | **software only** (CC-1) |

| clause | rule |
|---|---|
| CC-1 | **SEALED does not mean initialized.** The hardware does not track which words of a region were written. A sealed region may contain words of earlier generations or of power-on. The manager and the writer are responsible for having written every word a reader is told to read, and for sealing only then |
| CC-2 | SEALED means exactly: every write request that was accepted for this generation is committed, and no further write of this generation will be accepted (OI-5, PM-4) |

### 7.4 Where a descriptor is authorized: DECIDED, Option B (docs/65 section 2; preflight docs/66)

DA-2 needs the read-out engine not to release its L0 source before its L1 write request is accepted. Whether today's engine can release a source
before that is to be confirmed in the RTL review that opens stage d (the scheduling model fits the RTL best with a source that is read ahead of the
L1's acceptance, docs/57 section 3; the source RELEASE is the side effect that matters). Two ways to satisfy DA-1 to DA-3:

| | A: authorization at the PE's admission | B: authorization at the L1 request (proposed) |
|---|---|---|
| mechanism | a new authorization handshake on the PE's link: at admission the controller presents (token, range, direction) to the L1 port and admits only if granted; the L1 holds a lease per descriptor until its outcome | no new interface: the descriptor's one L1 request is the authorization (DA-1). The engines are ordered so that nothing with a side effect precedes it: the read-out engine does not release a source, and the DMA-IN controller writes nothing, before the request is accepted |
| interface change | **material**: a new same-cycle channel across the link and a lease table in the L1; a combinational path controller to table to controller | none at the link; the token rides on the existing request and descriptor records |
| DENIED | at admission, as a refusal code: no outcome record | on the outcome channel, after admission and before authorization: no side effect (DA-2) |
| cost (estimate) | lease state per outstanding descriptor per port; the path is the structural risk | none where the L1 accepts a write request at once; where write requests queue at the outstanding limit the read-out can no longer run ahead of acceptance: up to the engine's source latency per descriptor. To be measured (XD4) |
| risk | a second place that holds ownership state, to be kept consistent with the table | a descriptor waits in the PE's queue unauthorized; software learns of a denial later than at admission |

**Decided: B** (the owner, docs/65), conditional on the preflight, which is done (docs/66): today's read-out engine presents its L1 request, starts
its source reads and can release its source without waiting for the acceptance, so it does not meet DA-2; a variant in which the REQUEST runs one
descriptor ahead of the READS does, with no new interface, no change towards the L0 and no new dependency cycle. Nothing is read, captured or
released before authorization, so there is no speculative work to discard. Source release stays early: when the last read of an authorized
descriptor is granted, not at the destination's completion. The DMA-IN direction needs only a status (DENIED) for an ownership refusal of its
request. If the implementation meets a conflict the preflight did not see, the work stops and reports it; Option A is not switched to silently.

## 8. Error classes (kept apart)

| class | what | signalled | effect |
|---|---|---|---|
| configuration error | an invalid update (CF-3) | `cfg_err`, code CONFIG | none; nothing aborted |
| descriptor refusal | a descriptor or request that is not legal in itself (docs/39 codes 1 to 7), at admission | `*_err` with the code | none; no outcome record |
| ownership violation | codes OWNER, STATE, TOKEN, BOUNDS on a request; OWNER, STATE, TOKEN, OVERLAP, INUSE, BUSY on a control operation | refusal at acceptance; for a PE descriptor the outcome DENIED | none |
| protocol error | section 7.2 | sticky `lk_err` | link abort |
| link abort | the outcome ABORTED of every outstanding descriptor of the PE | outcome channel | committed words stay |

## 9. Tokens: lifetime, generation, reuse, wraparound

| clause | rule |
|---|---|
| TK-1 | A token is valid from the ACQUIRE that returned it until its entry leaves WRITING / SEALED (a RELEASE, a manager flush or reset, an L1 reset) |
| TK-2 | **Lifetime assumption on every holder:** a holder does not present a token after it has caused or learnt of the end of TK-1, and every port drops all its tokens when it goes through the flush handshake (FL-5, FL-6). A manager tells its grantees; how is outside the hardware |
| TK-3 (r2) | **What the generation check is and is not.** It refuses a token of an earlier generation as long as fewer than `2^OWNGW` releases of that entry lie between the token and the request AND no L1 reset lies between them. It is a detector for a holder that breaks TK-2 inside that range. **It does not prevent arbitrary stale-token aliasing:** after `2^OWNGW` releases, or across an L1 reset (generations restart at zero, RG-5), an old token can equal a current one. Safety against that rests on TK-2 and on retirement (AQ-5), not on the width; the proof obligations say so (FD5: with TK-2 removed a counterexample exists at wraparound and across an L1 reset) |
| TK-4 | Independently of tokens, nothing of an old generation is in flight when a range is reused (AQ-5): an old REQUEST cannot commit into a new region whatever the tokens are. This is the property that a generation increment alone would not give |
| TK-5 | Reuse of an entry for another range is allowed once it is FREE. PM-1's BOUNDS check applies to the new range |
| TK-6 | The port is part of every check: a port that is neither writer nor reader is refused whatever token it presents |
| TK-7 (r2) | `OWNGW = 4` is a starting experiment parameter, not a product parameter |
| TK-8 (r3) | **Two kinds of statement are kept apart.** ENVIRONMENTAL ASSUMPTIONS on token holders: TK-2 (lifetime; discard at the flush handshake and after an L1 reset). HARDWARE-ENFORCED GUARANTEES that do not depend on any token: retirement (AQ-5, OI-6), outstanding-transaction conservation (OI-7), one writer (OI-2). Two expected counterexamples are kept as obligations (FD5): stale-token aliasing after generation wraparound with TK-2 removed, and across an L1 reset with the reset-invalidation part of TK-2 removed |

## 10. Resets, flush and recovery

| clause | event | regions | memory |
|---|---|---|---|
| RS-1 | flush or reset of a READER port | unchanged. Its outstanding reads are cancelled (FL-2); its outstanding counts become zero when its flush is done (FL-3) | unchanged |
| RS-2 | flush or reset of the WRITER port that is not the manager | the region stays WRITING; cancelled writes leave the range as OR-5 says; it cannot be sealed by completion (ABORTED). The manager releases it | committed words stay |
| RS-3 (r2) | flush or reset of the MANAGER port | **every WRITING or SEALED region it manages becomes RETIRING** (AQ-4, AQ-5): permission for new accesses revoked at once; the range stays protected against overlapping acquisition; the outstanding requests of OTHER ports complete as accepted; the manager's own are cancelled by its flush; FREE, with the generation incremented, when no request is outstanding and the flushes are done | committed words stay; words that a completing old write still commits go into the retiring range, which nobody else owns |
| RS-4 (r2) | L1 reset | every channel of every port is cleared (docs/39): nothing is in flight. Every entry FREE; **every generation zero** (deterministic). Every port sees `fl_done` (FL-5) and must drop its tokens (TK-2). A token of before the reset can match after it (TK-3): no detection is claimed across an L1 reset | the banks keep their contents |
| RS-5 | PE reset | port 0 flushes (FL-6): RS-1, RS-2 or RS-3 according to what port 0 is for each region | L0 as docs/39 |
| RS-6 | recovery | after any of these a port goes through FL-6 before it issues again. A manager re-acquires what it needs after its regions have retired (ACQUIRE is refused INUSE or OVERLAP until then). No region survives its manager; no permission survives its region |
| RS-8 (r3) | **recovery contract after an L1 reset while the PE or another port survives** | (a) the L1 reset clears every channel: no old transaction of any port can commit or return afterwards (docs/39 FL-5: the ports are HELD, then CLOSED). (b) Every surviving client sees `fl_done` without having asked (FL-5); the PE's link controller aborts in that cycle: every outstanding descriptor of both directions ends ABORTED and the DMA-IN table, the read-out queue and the engines are cleared (AB-1, AB-2): the token-bearing request sources are invalidated. (c) A port resumes only after the handshake FL-6 AND, with `CFGV = 1`, a new valid configuration update: the L1 reset cleared the pending configuration, so the port cannot open before it (CF-5). (d) Every entry is FREE and every generation zero: software discards every token (TK-2) and acquires again. (e) Not hardware-enforced: that software discards its tokens. A token kept across the reset can match a new region (TK-3); the expected counterexample of FD5 shows it | the banks keep their contents |
| RS-7 (r2) | power-on | as the L1 reset: every entry FREE, every generation zero, no pending or active configuration. No register of the mechanism has an unspecified value after reset |

## 11. Concurrency: what happens in one cycle

| clause | rule |
|---|---|
| CT-1 | Every check of a cycle reads the table as it is at the START of the cycle |
| CT-2 | **At most one region-control operation is accepted per cycle in the whole L1** (an arbiter over the ports' control channels, round robin; a port waits at most `NP - 1` cycles). Two ACQUIREs can therefore never be checked against the same state |
| CT-3 | A control operation and a request for the SAME entry in the same cycle: **the request is checked against the state at the start of the cycle and the control operation is refused BUSY** (SEAL with a write of the region accepted in that cycle; RELEASE is never refused: the request accepted in that cycle counts as outstanding and the region retires after it). A request never loses to a control operation of the same cycle |
| CT-4 | Requests of several ports for one region in the same cycle are independent: each is checked against the state at the start of the cycle (several readers of a SEALED region; the one writer of a WRITING region) |
| CT-5 | A seal by completion (AQ-3) is a control operation of port 0 and goes through CT-2; the descriptor's outcome is delivered after it |
| CT-6 | A manager flush and a request for one of its regions in the same cycle: the request is accepted (it was legal at the start of the cycle) and counts as outstanding for the retirement that begins in the next cycle |
| CT-7 (r3) | **Precedence on one entry in one cycle.** Checks read the start-of-cycle state (CT-1). The events of the cycle are then applied together: request acceptances (count + 1), request ends (count - 1), a port's flush completing (that port's counts to zero), at most one control operation (CT-2), a manager flush or reset. The next state is: (1) L1 reset: FREE, generation zero; else (2) a manager flush or reset, or an accepted RELEASE: RETIRING (from WRITING or SEALED); else (3) an accepted SEAL: SEALED; else (4) a RETIRING entry whose counts were ALL ZERO AT THE START of the cycle and for which no port that had a request is flushing: FREE, generation + 1; else unchanged. A manager flush wins over a SEAL of the same cycle. A SEAL is checked against the start-of-cycle write count: the final decrement of the same cycle does not make it succeed (BUSY; it succeeds in the next cycle). A RETIRING entry cannot accept a request, so its counts never rise; the cycle after the last decrement it is FREE |

## 12. Visibility, refusal, software and hardware

| clause | rule |
|---|---|
| VP-1 | Visibility is unchanged: from the cycle after a word's bank write, any read of that address that a bank grants returns it (OR-3) |
| VP-2 | Permission decides whether a read is ACCEPTED. A committed word of a WRITING region is readable by its writer and refused to every other port |
| VP-3 | After a release the words stay in the banks; the next owner can read them. No confidentiality |
| RF-1 | Every refusal is at acceptance, in the cycle of `valid && ready`, with a code, and has no side effect: no queue entry, no bank access, no credit, no slot, no change of a region. **No request slot, credit or memory resource is held while a region is not yet sealed** |
| RF-2 | A refused request or operation may be offered again at any time. Software retries a dependent access after it has learnt of the completion it depends on |
| RF-3 (r2) | replaced by section 7.2: DENIED is the outcome of a descriptor whose request was refused for ownership BEFORE authorization and before any side effect |
| RF-4 | An ownership check never lowers `ready` |

| software | hardware |
|---|---|
| decides ranges, arenas, order, residency, eviction, refill-ahead, drain order | knows ranges, states, ports, generations and outstanding counts |
| acquires before the first write; writes every word a reader will read (CC-1); seals or flags the last writer descriptor; releases after the last reader | refuses what the states do not allow; retires what is released |
| retries refused accesses and BUSY seals; re-acquires after a manager reset once the regions have retired | never retries, never queues a refused access |
| keeps tokens inside their lifetime (TK-2) | detects a stale token inside the range of TK-3 |

## 13. Resource dependencies and progress (re-evaluated for retirement and authorization)

Revision 1 said the mechanism adds no dependency between hardware modules. That is too strong and is withdrawn.

| clause | statement |
|---|---|
| DP-1 (r2) | **State the mechanism adds:** per entry and port an outstanding-read and an outstanding-write count (reference counts), the state RETIRING, one control arbiter. **Dependencies it adds:** (a) SEAL depends on the writer's outstanding writes; (b) the end of a retirement depends on the outstanding requests of EVERY port on that region, and so on those ports' clients and on the bank arbiters; (c) the reuse of a RANGE or of a table ENTRY depends on the end of its retirement; (d) a control operation depends on the control arbiter (at most `NP - 1` cycles) |
| DP-2 (r2) | **No hold-and-wait in hardware:** no hardware module holds a resource of the ownership mechanism while it waits for another one. Every wait of DP-1 is a refusal (BUSY, INUSE, OVERLAP, STATE) that software sees and retries, or a state (RETIRING) that ends without any action. A request that is outstanding holds its channel resources as today; ownership adds nothing to what it holds |
| DP-3 (r2) | **Conditional progress of a retirement.** A RETIRING region becomes FREE after a finite time IF (P1) each outstanding write of it is acknowledged (the write channel is served: the arbiters' wait bounds of docs/41 under their assumptions), (P2) each outstanding read of it is consumed by its client or cancelled by that client's flush, (P3) a port that is flushing completes its flush (FL-3: unconditional, at most RLAT + 1 cycles). The outstanding work is FINITE and cannot grow: a RETIRING region admits no new request (AQ-4). So no newly admitted work can prevent a retirement |
| DP-4 (r2) | **Conditional progress of a SEAL.** A repeated SEAL succeeds IF P1 holds for the region's outstanding writes AND the writer admits no further write request for the region. The writer is the one port that both writes and seals; nothing another port does can keep a SEAL busy |
| DP-5 (r2) | **What can be held up, and by whom.** A reader whose client never consumes its stream (P2 fails) and never flushes keeps a region RETIRING and its entry and range unavailable for ever. The remedy is that port's flush or an L1 reset. This is a dependency between ports that the mechanism creates and does not resolve |
| DP-6 | Table entries are a resource of software: ACQUIRE with no FREE entry is refused; nothing waits in hardware |
| DP-7 | A plan whose dependencies are circular does not complete: a property of the plan, found by the checker of stage c (rule C7) before execution. **No global deadlock-freedom claim is made; DP-3 and DP-4 are conditional local statements** |

## 16. What whole-arena ownership does not give; a future research candidate (docs/65 sections 5 and 6)

The mechanism targets streaming and staging arenas, ping-pong operand buffers, result staging and resident read-only weight regions. **It is not
claimed to support arbitrary fine-grained reuse-aware caching efficiently**: the arena study (docs/64, MODEL only) found losses of 7 % to 34 % for
arena-level caching beyond 512 KiB and on the gated interface, and those negative results stand. The block-level planner stays as the performance
reference and the reuse-aware software models keep their results; they need not reach the same performance under this RTL.

INCREMENTAL VISIBILITY ("sealed-up-to": a region partly readable while it is still written) is NOT part of this contract and is not implemented in
PE-1.5d. It is a labelled candidate for future research. docs/64 section 6 described its hardware as one address register and one comparator per
entry; **that understated it, and the description is withdrawn.** A contract for it would have to settle at least: bank commits that are out of order
(words of one request are committed per bank in any order: OR-1), so a "prefix" is not what is committed first; holes in the published prefix;
partial-word writes at the boundary; immutability of what has been published; reset and flush in the middle of a publication; noncontiguous
placement and eviction; and the dependency and progress semantics of a reader that waits on a moving boundary. No larger per-block table and no
sub-region scoreboard is approved.

## 18. Revision 4 (docs/69): the writer index, the manager's flush, and the timing of registered interfaces

### 18.1 Decisions

| clause | revision 4 |
|---|---|
| AQ-1 | the writer index is checked (above). Found by the formal checks of stage d at port counts that are not powers of two (docs/67 section 9, finding 4) |
| RS-3 | RETAINED as it is. A manager's flush retires every region it manages, also a flush made only to change the manager's window (CF-6 allows a window to change only on a flushed port). No ownership persists across a manager's flush or reset. **Software's duties after it:** (1) treat every token of a region of that manager as dead, in every port that holds one; (2) wait for the retirements (QUERY shows RETIRING, then FREE with the next generation); requests of other ports that were accepted complete as accepted; (3) send the new configuration if the window changes, open the port; (4) ACQUIRE again and distribute the new tokens; content that is still needed is written again: a retired region's words are physically there but nobody may read them. A manager that must keep regions across a window change should not hold the window it wants to change: the remedy today is a second manager port |
| CT-3 | RETAINED: a SEAL never succeeds while an accepted writer can still modify the region. Section 18.2 defines how an implementation may REGISTER its interfaces without changing that |

### 18.2 Registered interfaces (parameters `OWNPR`, `OWNRC`; both 0: the combinational reference of revision 3, which stays the reference)

The clauses of revision 3 describe one cycle in which a request or a control operation is presented, checked against the state at the start of that cycle, and
answered. A registered implementation moves the CHECK, or the ANSWER, across a clock edge. The rule for both variants is the same: **every request and every control
operation still takes effect in exactly one cycle, its LINEARIZATION cycle, and in that cycle it is checked against the state at the start of the cycle, as CT-1
says.** What is registered is prepared earlier or reported later; nothing is decided on old state.

**RP: registered permission check (`OWNPR = 1`).**

| | |
|---|---|
| RP-1 authorization boundary | unchanged: a request is authorized in the cycle the port guard accepts it (DA-1). That cycle is its linearization cycle |
| RP-2 verdict | the permission of the request a port presents (token, port, whole range) is computed in one cycle and held in a register with the fields it was computed for. A request can be accepted, or refused for ownership, only in a cycle in which a VALID verdict for exactly the presented fields exists; in every other cycle the port's `ready` for that request is low (this replaces RF-4 for this variant: the check lowers `ready` for the cycles it needs, at least one for a new request; it never holds a request for a reason other than its own pending check or RC-4) |
| RP-3 no time-of-check to time-of-use | a verdict is INVALIDATED at any clock edge at which the state of the entry it names changes (ACQUIRE, SEAL, RELEASE, a manager that is not open, the transition to FREE with its generation). So a verdict that is valid in a cycle is the verdict the combinational check would give on the state at the start of that cycle: a request that passed an earlier check is not accepted for a region that was released, retired, acquired again or sealed since, and one that failed is not refused on state that no longer holds. The comparison of the presented fields with the verdict's fields is made in the acceptance cycle, in hardware: no client behaviour is relied on |
| RP-4 no reservation | a pending verdict is not a lease: it counts nowhere, holds no entry, delays no retirement and needs no cancellation. A flush, a reset or a withdrawn request leaves nothing behind. (A reservation at check time was considered and not adopted: it would move the authorization boundary ahead of the L1's acceptance, against DA-1, and would need a cancellation path for every request that is checked and never accepted: a lease table by another name) |
| RP-5 cost in time | a new request waits at least one cycle for its verdict; a request identical to the last one checked, with the entry unchanged, does not. Sustained: one new request every two cycles per port and direction |

**RC: registered control operations (`OWNRC = 1`).**

| | |
|---|---|
| RC-1 acceptance | `rc_valid` / `rc_ready` as before: at most one operation per cycle in the whole L1 (CT-2), round robin over the open ports. Acceptance says only that the operation was taken |
| RC-2 linearization | the cycle AFTER its acceptance. There the operation is checked against the state at the start of that cycle and takes effect, exactly as a combinational operation presented in that cycle would (CT-1, CT-7), with the one difference of RC-4. Operations are linearized in the order of their acceptance, one per cycle |
| RC-3 pending state | one operation, for one cycle: accepted and not yet linearized. If its port is not open in its linearization cycle it is CANCELLED: no effect, no response (it belongs to a port whose every pending thing is cancelled by its flush, FL-2). The L1's reset cancels it |
| RC-4 a write while a SEAL is pending | in the linearization cycle of a SEAL, a write request for the SAME entry is not accepted: its port's `ready` is low for that one cycle (the request is neither refused nor lost; it is checked in the next cycle against the state the SEAL left). The SEAL then succeeds exactly if no write of the region is outstanding at the start of that cycle; a write accepted in any earlier cycle is outstanding and makes it BUSY. **CT-3's safety is unchanged: a SEAL never succeeds while an accepted writer can still modify the region.** What changes is who wins a tie: in the reference a write presented with a SEAL is accepted and the SEAL is BUSY; here the SEAL is decided first and the write meets a SEALED region (STATE). Both are linearizations the contract allows; software that issues a SEAL while it still issues writes of the region gets one or the other |
| RC-5 response | one per linearized operation, `rc_rvalid` for exactly one cycle, two cycles after the acceptance, from registers: error, code, state, generation. **There is no response backpressure**: the client takes it in that cycle (it knows the cycle: two after its acceptance). A port may have two operations in flight; their responses come in the order of acceptance. With `OWNRC = 0`, `rc_rvalid` is the acceptance itself |
| RC-6 concurrency | RELEASE, a manager's flush or reset, a writer's completion and the final count decrement in the linearization cycle of an operation: CT-7 as written, applied to that cycle. A RELEASE and a request accepted in its linearization cycle: both happen, the request is counted (CT-3) |
| RC-7 conservation | operations accepted = responses delivered + operations cancelled by RC-3. No operation is linearized twice or without having been accepted |

The seal by completion of the read-out guard (CT-5) is a control operation of port 0 and follows RC-1 to RC-7 when `OWNRC = 1`: the descriptor's outcome is delivered after the response.

## 19. Revision 5 (docs/76): the registered request boundary (parameter `OWNRB`; 0: unchanged). Recorded BEFORE its RTL

The complete request-to-decision-to-commit boundary of a port, registered: the port guard's checks (docs/39) and the table's permission check are both
evaluated from a REGISTERED copy of the request. Experimental, behind a parameter that defaults to 0; with 0 every clause of revisions 3 and 4 is unchanged.
`OWNRB = 1` is not combined with `OWNPR = 1` (the registered verdict of 18.2 is then superfluous: see RB-3).

| clause | statement |
|---|---|
| RB-1 pipeline boundary | per port and direction ONE request register (the slot) between the client and the port's guard. In every cycle it takes the request the client presents: `slot_valid(t+1) = valid(t) and not handshake(t)`; `slot(t+1) = {byte address, length, token}(t)`. Nothing else is stored: no verdict, no permission, no count |
| RB-2 transaction metadata | registered: byte address, length in words, token (entry, generation). NOT registered, taken from the client in the commit cycle as before: the write identifier and epoch (they are not operands of a range or permission check). The request is identified by its content: there is no tag |
| RB-3 decision and commit in ONE cycle | a request can be answered (accepted or refused: the handshake, `ready` with `err` and code as in docs/39 and section 12) only in a cycle in which the slot is valid and equal to the request the client presents in that cycle. In that cycle the guard's checks and the table's check are evaluated from the slot against the state at the START OF THAT CYCLE, and that cycle is the commit: the authorization boundary DA-1 is unchanged. **No permission is carried from one cycle to another, so there is nothing that can go stale**: an ownership-state change (RELEASE, SEAL, a manager's flush or reset, retirement, reuse, a generation change) in any earlier cycle, the one before the commit included, is seen by the decision |
| RB-4 when a previously evaluated permission remains valid | never: none is kept. What is kept is the REQUEST, and it is used only while the client still presents the identical request (RB-3). A client that changes or withdraws its request before the handshake loses nothing and commits nothing: the slot follows it one cycle later |
| RB-5 latency and throughput | a request is answered at the earliest ONE cycle after it is first presented. After a handshake the slot is empty for one cycle: back-to-back requests of one port and direction, identical or not, are answered at most every SECOND cycle. Words, acknowledgments and the control channel are not delayed |
| RB-6 SEAL ordering (with `OWNRC = 1`) | unchanged from RC-4: a write whose slot names the entry of a SEAL in that SEAL's linearization cycle is held for that cycle (`ready` low) and is decided in the next, where it is refused STATE. A write that committed in an earlier cycle is outstanding and makes the SEAL BUSY (CT-3). With `OWNRC = 0`: CT-3 as in revision 3, on the slot |
| RB-7 backpressure | `ready` to the client is the guard's ready AND the condition of RB-3 (AND not held, RB-6). While the guard is not ready (its queue full, the port not open, a flush in progress) the request waits in front of the boundary, with the client, as before: the slot is not a queue place |
| RB-8 denial and retry | a refusal is a handshake with `err`: the request is finished, enters no queue, takes no slot of the channel, causes no bank access and no count (RF-1). A retry is a new request (RF-2) and passes the boundary again: one cycle |
| RB-9 reset and flush | the slot has no meaning of its own: after a reset of the L1, a flush of the port or its reopening, a stale slot content can only be used if the client presents the identical request, and then the decision is made on the state of that cycle (RB-3). The slot is cleared by reset; it need not be cleared by a flush |
| RB-10 exactly one commit, in order | the handshake seen by the client and the handshake seen by the guard and the table are the same event in the same cycle, with the same address, length and token. So: no duplicate commit, no lost request, and the order of a port's requests per direction is the client's (one slot per port and direction) |
| RB-11 new dependency | `ready` to the client depends combinationally on the client's request (the equality of RB-3), as with `OWNPR` (RP-5): a client must not make its `valid` depend combinationally on that `ready` |

## 17. Changes against revision 2 (`cf856b3`), by the owner's contract-delta approval (docs/65)

| docs/65 | change |
|---|---|
| section 2 | section 7.4: Option B decided, with the preflight's finding and the request-ahead ordering |
| section 3 | AQ-6: QUERY tells RELEASE accepted from retirement complete; AQ-8: a seal never revives a RETIRING region; CT-7: the precedence of RELEASE, manager reset, writer completion, SEAL and the final count decrement. No clause of this revision refuses a RELEASE for outstanding work (BUSY is a SEAL code only) |
| section 4 | RS-8: the recovery contract after an L1 reset with a surviving PE or port; TK-8: environmental assumptions apart from hardware guarantees; the two expected counterexamples |
| sections 5, 6 | section 16: what whole-arena ownership does not give; sealed-up-to as a future candidate, with the correction of docs/64's description |
| section 7 | section 3 unchanged in substance: M1 under `CFGV`, built in stage d |

## 14. Changes against revision 1 (`3c01dcb`), by instruction of docs/63

| docs/63 | change |
|---|---|
| Q1 | CF-2: the empty window `lo = hi` is valid only inside `[0, CAP]`; `0 <= lo <= hi <= CAP`. CF-5: an open disabled port accepts nothing |
| Q2 | CF-5, CF-6: no opening without an accepted valid configuration; a rejected update keeps pending and active configurations |
| Q3 | the state RETIRING (RG-1, RG-2, AQ-4, AQ-5, RS-3); disjointness includes retiring regions; no ADOPT (AQ-7). RELEASE now retires and is never refused BUSY: one mechanism for a release and for a manager reset, and no new work can be admitted against it (DP-3) |
| Q4 | RF-1, PM-3: refusal, nothing held |
| Q5 | AQ-2, PM-4: several writes while WRITING, none after SEALED, rewriting needs a new generation |
| Q6 | arenas as the primary granularity (section 2); `OWNGW = 4` an experiment parameter (TK-7); docs/64 |
| Q7 | section 3 under `CFGV`, built in stage d (docs/61 M1) |
| 6.1 | section 7.1, 7.2, 7.4: authorization, PM-6, the four outcomes, the conflict to decide |
| 6.2 | section 7.3 (CC-1, CC-2); AQ-3 (no seal while another authorized writer is outstanding; the outcome says whether it sealed); section 11 (CT-1 to CT-6) |
| 6.3 | TK-2, TK-3, TK-4; RG-5, RS-4, RS-7: generations deterministic (zero) after power-on and after an L1 reset; no detection claimed across an L1 reset or beyond the generation's range |
| 6.4 | section 13 rewritten (DP-1 to DP-7) |

## 15. Compatibility, and what this revision has not done

With `OWN = 0` and `CFGV = 0` the subsystem is that of the tag `pe1_4-closure`, output for output (OI-9); the token fields are ignored. Memory
contract version 3 is unchanged except VA-3 when `CFGV = 1`.

At revision 3 (step D1 of stage d): an executable reference checker written from the YAML form exists (`model/reference/own_contract.py`); no RTL,
no proof and no simulation of a clause exists yet. The invariants are obligations (docs/61 section 4). The cost figures of docs/61 are estimates
until XD4 has measured them. The arena study (docs/64) is a model study without RTL.
