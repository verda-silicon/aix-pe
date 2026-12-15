# 60. PE-1.5d: memory-region ownership contract, version 1 (PROPOSED for the architecture owner's review at stop 2)

> Status: **PROPOSED. Not approved. No RTL implements any clause of it, and none is written before the owner's approval** (docs/54 Q6, docs/56
> section 6). Specification work only. The machine-readable form is `spec/pe1_5/ownership_contract_v1_proposed.yaml`. It extends memory contract
> version 3 (docs/39), which stays valid; clause names of docs/39 (FL-, VA-, EP-, ID-, AB-, OR-, PW-, IN-) are used with their meaning there. It
> incorporates the owner's decision on finding F-1 (docs/56 section 3) as the configuration clauses CF-1 to CF-9. The mechanisms it needs, their
> cost estimates and their verification obligations are in docs/61, with the measurements of stage c that justify them. Questions the owner is asked
> to decide are in section 12.

## 1. What the contract is for, and what it is not

Stage c showed that scheduling the L1 (placement, residency, eviction, re-fetch, refill-ahead, drain order) is done by SOFTWARE as a static plan with
dependencies, on the hardware that exists (docs/59). It also showed what the hardware does not do: it executes an illegal plan without noticing. The
independent checker of stage c names the ways a plan can be wrong (docs/59 section 2: a transfer that reads a range before its refill has written
it, a refill that overwrites a block a transfer still reads, a drain before its read-out is complete, a write into a result that is not drained).
Every one of them is an ACCESS THAT THE HARDWARE COULD REFUSE if it knew who may read or write a range, and from when to when. That is the whole
purpose of this contract: **enforcement of who may access a region and when; no scheduling.**

| the contract gives | the contract does not give |
|---|---|
| a refusal, at acceptance and without side effects, of every access without permission | any decision about placement, eviction, refill-ahead, drain order or priority: those stay software (docs/59) |
| a hardware notion of "the destination is complete" that a dependent consumer's permission follows | invisibility of memory: a committed word is physically readable (OR-3); the contract controls PERMISSION, not visibility |
| defined behaviour of regions and tokens under every reset and flush | atomic descriptors, partial or sub-descriptor completion, progress tokens (as docs/39 section 5) |
| a configuration that is valid before it is active (finding F-1) | global deadlock freedom; a latency bound; data-error detection |

## 2. Terms

| term | meaning |
|---|---|
| capacity | `CAP = L1NB * L1DEPTH` words. One constant of the instance; the only definition of the physical capacity that any module uses (CF-9) |
| address domain | word addresses of the L1 (a word is `L0WB` bytes). A byte address on a descriptor is a word address times `L0WB` |
| region | an entry of the L1's region table: a half-open word range `[lo, hi)`, a state, a generation, a manager port, a writer port, a set of reader ports |
| region identifier | the index of the entry. **Two identifiers say nothing about the ranges: disjointness is checked on the ranges (RG-2), never inferred from identifiers** |
| token | (region identifier, generation). What a request presents to name the region it accesses |
| manager | the port that acquired the region. Only it releases it |
| writer / readers | the one port that may write the region while it is WRITING / the ports that may read it while it is SEALED |
| outstanding | a read request accepted and not completely sent; a write request accepted and not acknowledged (as docs/39) |

## 3. Configuration validity (finding F-1: REJECT INVALID CONFIGURATION)

These clauses replace the second sentence of VA-3 ("if `cfg_whi` exceeds the capacity it is latched as the capacity"). They are selected by a
parameter of their own, so that they can be adopted with or without the ownership mechanism.

| clause | rule | F-1 requirement |
|---|---|---|
| CF-1 | A window configuration reaches a port only as an UPDATE: `cfg_valid` with `cfg_wlo`, `cfg_whi` (and, with ownership, `cfg_manage`), answered in the cycle it is sampled by `cfg_ok` or by `cfg_err` with the code CONFIG | F1-2 |
| CF-2 | An update is VALID if `0 <= cfg_wlo < cfg_whi <= CAP` (a nonempty window inside the capacity), or if `cfg_wlo = cfg_whi` (the DISABLED window: section 12, Q1). Everything else is invalid: `cfg_wlo > cfg_whi`, `cfg_whi > CAP` | - |
| CF-3 | An invalid update is REJECTED: `cfg_err`, and **nothing changes**: not the pending configuration, not the active window, not any transaction of any port. It is not clipped, rounded or corrected | F1-1, F1-3, F1-5 |
| CF-4 | A valid update replaces the port's PENDING configuration, whole (lower bound, upper bound and rights together: atomic). It does not touch the ACTIVE window | F1-6 |
| CF-5 | The active window changes only at FL-4 (CLOSED to OPEN), from the pending configuration. A port that has never received a valid update has no pending configuration and **cannot open** (section 12, Q2). Hence: the active window of an OPEN port is always a valid one | F1-1, F1-4 |
| CF-6 | A rejected update leaves the previous valid pending configuration in place: the next opening uses it | F1-7 |
| CF-7 | Outstanding transactions are never affected by an update: activation needs a closed port (FL-9), and a closed port has none (FL-3). A transaction is checked against the window that was active when it was accepted | F1-6 |
| CF-8 | The PE's DMA-IN controller and read-out guard take the window from the ACTIVE window registers of port 0 (`p_wlo`, `p_whi`, as they take the epoch: EP-3) and the capacity from CAP. They have no configuration input of their own. The ownership logic uses the same registers | F1-8 |
| CF-9 | The L1 port guard checks every request against the active window and CAP independently of what any controller checked before it. A request it refuses although the PE's controllers passed it is a PROTOCOL ERROR (REFUSED-LATE, link error, link abort: docs/39 section 2.4): fault containment for a hardware or integration fault, not the handling of a wrong configuration, which CF-3 has already refused | F1-9, F1-10 |

**The counterexample of F-1 under these clauses.** Capacity 4 words; an update with the window `[1, 6)`. CF-2: `6 > CAP`, invalid. CF-3: `cfg_err`,
nothing changes. The port opens with its previous valid window or not at all (CF-5). No descriptor to word 4 can be accepted by the controllers,
because their window is the active one (CF-8), which lies inside the capacity. The environmental assumption E1 of the stage-a checks
(`cfg_whi <= capacity`) becomes the invariant OI-8, a proof obligation of the configuration register (docs/61, FF8), instead of an assumption.

## 4. Regions

| clause | rule |
|---|---|
| RG-1 | The L1 has a table of `OWNR` entries. An entry is FREE, WRITING or SEALED. A FREE entry has no range and gives no permission |
| RG-2 | **Disjointness is a property of ranges.** An entry becomes WRITING only if its range overlaps the range of no entry that is not FREE (code OVERLAP otherwise). Invariant OI-1: the ranges of the entries that are not FREE are pairwise disjoint |
| RG-3 | A range satisfies `0 <= lo < hi <= CAP`. With CF-8 a region need not lie inside the window of the port that manages it; a REQUEST must lie inside both the port's active window and the region (PM-1) |
| RG-4 | The words of the L1 that lie in no region that is not FREE belong to nobody: with `OWN = 1` no request to them is accepted (code OWNER) |
| RG-5 | An entry has a generation of `OWNGW` bits, incremented at every transition to FREE and once at every L1 reset (RS-4). The generation of a FREE entry is that of its NEXT use |

## 5. Acquisition, sealing and release

A port has a region control channel (`rc_*`: valid / ready, the response in the cycle of acceptance, like a request's refusal in VA-1).

| clause | operation | rule |
|---|---|---|
| AQ-1 | ACQUIRE(entry, lo, hi, writer, readers) | by a port with the managing right (CF-1). FREE to WRITING. Refused: INUSE (the entry is not FREE), OVERLAP (RG-2), RANGE (RG-3), OWNER (no managing right). Returns the generation: the token is (entry, generation) |
| AQ-2 | SEAL(token) | by the writer port. WRITING to SEALED. Refused: OWNER, STATE, TOKEN, and BUSY while a write request of the region is outstanding. So SEALED means: every word the writer was accepted to write is committed (OI-5) |
| AQ-3 | seal by completion | A read-out descriptor may carry a seal flag. When it ends OK (its acknowledgment: CP1 of docs/39), the PE's link controller seals the region before the outcome is delivered. **This is the association of descriptor completion with the dependency token: the outcome OK of that descriptor, with its token, is the consumer's permission.** An outcome ABORTED or DENIED seals nothing |
| AQ-4 | RELEASE(token) | by the manager port. To FREE; the generation is incremented. Refused: OWNER, TOKEN, and BUSY while any request of the region is outstanding on any port |
| AQ-5 | outstanding transactions during release | A RELEASE never cancels a transaction: it is refused until they have ended (BUSY) and may be repeated. Nothing is accepted for a region after its release (OI-4), and nothing that was accepted before it is still in flight (OI-6) |
| AQ-6 | QUERY(entry) | by any port: returns state and generation, changes nothing. For a manager that has lost its record (after its own reset) |

## 6. Permissions

| clause | rule |
|---|---|
| PM-1 | Every read request, write request and descriptor carries a token. It is accepted only if the entry's generation equals the token's (TOKEN otherwise), its word range lies inside the region (BOUNDS) and inside the port's active window (RANGE), and PM-2 or PM-3 allows it |
| PM-2 | WRITE: only the writer port, only while WRITING (codes OWNER, STATE). **One writer per region; with RG-2, one writer per word** |
| PM-3 | READ: a reader port while SEALED; the writer port while WRITING (it sees what OR-3 says). Any other read is refused: a reader port on a WRITING region gets STATE. **That is the dependent consumer of an incomplete destination: refused at acceptance, no bank access, no slot, no credit** |
| PM-4 | A region is written once per generation: no write is accepted for a SEALED region. To write it again it is released and acquired again (a new generation) |
| PM-5 | Read and write ownership are compatible as follows: writer only (WRITING); any number of reader ports and no writer (SEALED). There is no state with a writer and another port's reader |

## 7. Tokens: lifetime, generation, reuse, wraparound

| clause | rule |
|---|---|
| TK-1 | A token is valid from the ACQUIRE that returned it to the transition of its entry to FREE |
| TK-2 | A holder must not present a token after it has caused or learnt of the release of its region. A manager tells its grantees; how is outside the hardware (it is the command processor's or the planner's duty; section 10) |
| TK-3 | The generation check (PM-1) is a DETECTOR of a holder that breaks TK-2: a request with the token of an earlier generation is refused with TOKEN as long as fewer than `2^OWNGW` releases of that entry lie between the token and the request |
| TK-4 | Wraparound: after exactly `2^OWNGW` (or a multiple) releases of an entry an old token equals the current one. **Safety against that does not rest on the width**: it rests on TK-2 and on AQ-5 (nothing of an old generation is in flight after a release), as the safety of the epoch rests on the flush and not on its width (docs/39 section 2.2). The proof obligation says so: without TK-2 a counterexample at wraparound must exist (docs/61, FD5) |
| TK-5 | Reuse of an entry for another range is allowed at once after its release. An old token then names another range: PM-1's BOUNDS check applies to the new range, and the generation differs (TK-3) |
| TK-6 | A token is not a capability that can be forged safely or delegated by hardware: the port is part of every check (PM-2, PM-3). A port that is neither writer nor reader is refused whatever token it presents |

## 8. Resets, flush and recovery

The three events of docs/39 section 2, with what each does to regions.

| clause | event | regions | tokens | memory |
|---|---|---|---|---|
| RS-1 | flush or reset of a READER port | unchanged. The port's outstanding reads are cancelled by FL-2; its outstanding counts become zero (OI-7) | still valid: the port may read again after it reopens | unchanged |
| RS-2 | flush or reset of the WRITER port that is not the manager | the region stays WRITING. Its cancelled writes leave the range as OR-5 says. It cannot be sealed by completion (the descriptor is ABORTED). The manager decides: RELEASE and acquire again | the writer's token is still valid; a writer that was reset has lost it and can QUERY, or the manager releases | committed words stay |
| RS-3 | flush or reset of the MANAGER port | every region it manages becomes FREE, its generation incremented, **unconditionally**. Requests of other ports that were accepted before complete (they had permission when accepted; AQ-5 does not apply because nobody asked for a release); no new one is accepted | every token of those regions is stale: TOKEN or STATE | committed words stay |
| RS-4 | L1 reset | every entry FREE, and every entry's generation CHANGES: it is incremented once per reset, in registers the L1 reset does not clear (their value after power-up is arbitrary, which is harmless: a generation is only compared for equality with a token issued after it). So a token of before the reset does not match after it, within TK-3's range | every port sees `fl_done` (FL-5) and must drop its tokens (TK-2); a stale one is refused | the banks keep their contents (docs/39) |
| RS-5 | PE reset | port 0 flushes (FL-6): RS-1, RS-2 or RS-3 according to what port 0 is for each region | as there | L0 as docs/39 |
| RS-6 | recovery | after any of these a port goes through FL-6 before it issues again, as today. A manager re-acquires what it needs. No region survives its manager; no permission survives its region |

## 9. Physical visibility and permission (kept apart)

| clause | rule |
|---|---|
| VP-1 | Visibility is unchanged: from the cycle after a word's bank write, any read of that address that a bank grants returns it (OR-3). The contract does not make memory invisible |
| VP-2 | Permission decides whether a read is ACCEPTED. A committed word of a WRITING region is readable by its writer (PM-3) and refused to every other port |
| VP-3 | After a release the words stay in the banks. The next owner of the range can read them if it reads before it writes. The contract gives no confidentiality; if a product needs one, that is a new requirement |

## 10. Refusal, retry and backpressure; software and hardware

| clause | rule |
|---|---|
| RF-1 | Every refusal of this contract is at acceptance, in the cycle of `valid && ready`, with a code, and has no side effect: no queue entry, no bank access, no credit, no slot, no change of a region (as VA-1) |
| RF-2 | A refused request or operation may be offered again at any time. The hardware holds nothing for it and promises nothing about when it would succeed |
| RF-3 | A descriptor that the PE's controllers accept and whose request the L1 port guard refuses for ownership (codes OWNER, STATE, TOKEN, BOUNDS) ends with the outcome DENIED: that descriptor only, nothing moved, no link error, no other descriptor touched. (A refusal with a code of docs/39 stays a protocol error: CF-9) |
| RF-4 | Backpressure is unchanged: a port that is OPEN accepts or refuses in the cycle a request is offered if it has a slot; with no slot `ready` is low. An ownership check never lowers `ready` |

**Who does what.**

| software (the planner, the issuer; later a command processor) | hardware (this contract) |
|---|---|
| decides ranges, order, residency, eviction, refill-ahead, drain order (docs/59) | knows ranges, states, ports and generations; nothing about why |
| acquires before it has anything written, seals or lets completion seal, releases after the last reader | refuses what the states do not allow |
| retries a refused dependent access after it has learnt of the completion it depends on | never retries, never queues a refused access |
| tells grantees their tokens and when they end (TK-2) | detects a stale token within the generation's range (TK-3) |
| re-acquires after a reset of the manager | frees the manager's regions (RS-3) |

## 11. Cross-module resource dependencies and progress assumptions

| clause | rule |
|---|---|
| DP-1 | The ownership logic owns no resource that another module waits for: a check is combinational on the acceptance path, and a refusal returns at once (RF-1). It adds NO edge "X waits for Y" to the resource-dependency graph of docs/42 between hardware modules |
| DP-2 | It adds dependencies between TRANSACTIONS, all of them visible to software: SEAL waits for the writer's acknowledgments (BUSY); RELEASE waits for the region's requests to end (BUSY); a dependent consumer's success waits for the seal. A plan whose dependencies are circular does not complete; that is a property of the plan, detected before execution by the checker of stage c (rule C7, docs/59), not by the hardware |
| DP-3 | Progress assumptions, stated and not proved: (P1) the writer's acknowledgments arrive (the L1's write channel is served: the arbiters' wait bounds of docs/41 under their assumptions); (P2) a reader's stream is consumed (its client takes words); (P3) software retries. Under P1 to P3 a SEAL and a RELEASE that are repeated eventually succeed. **This is a conditional local statement, not deadlock freedom** |
| DP-4 | Table entries are a resource of software: an ACQUIRE that finds no FREE entry is refused (INUSE); nothing waits in hardware for an entry |

## 12. Questions for the owner

1. **The empty window.** Proposed: `cfg_wlo = cfg_whi` is a VALID configuration meaning "disabled": the port opens and refuses every request with
   RANGE. `cfg_wlo > cfg_whi` and `cfg_whi > CAP` are invalid. The alternative makes the empty window invalid too and disables a port only by not
   opening it.
2. **A port that has never had a valid configuration.** Proposed: it cannot open (CF-5). The alternative opens it with the disabled window.
3. **The manager's reset.** Proposed: its regions are freed at once (RS-3). The alternative keeps them until another port adopts them, at the cost
   of an ADOPT operation and a rule for who may adopt; it would let results that the PE wrote survive a reset of a managing PE.
4. **Refusal or waiting** for a dependent consumer whose region is not sealed. Proposed: refusal (RF-1, PM-3). Waiting would hold a request slot and
   add an edge to the resource-dependency graph (DP-1 would no longer hold).
5. **Write once per generation** (PM-4). In-place update of a sealed region would need a second kind of token and a quiescence rule for readers.
6. **Sizes to build first.** Proposed: the values of the manifest's XD1 (regions 2, 4, 8, 16; ports 1, 2, 4), generation width 4. docs/61 section 2
   gives the number of regions the plans of stage c would need at block granularity, which is far above 16 for an L1 used as a cache: with a small
   table a region is an ARENA (a range that holds several blocks with one lifetime), not a block. Is that the intended granularity?
7. **Adoption of the configuration clauses.** CF-1 to CF-9 change clause VA-3 of an approved contract. Proposed: under a parameter of their own
   (default: the behaviour of record), verified in stage f (FF8), and made the default only by a later decision.

## 13. Compatibility

With the mechanism off (`OWN = 0`) and the configuration clauses off (`CFGV = 0`) the subsystem is that of the tag `pe1_4-closure`, output for
output (OI-9; the records of the closure are reproduced: XD3). The token fields of requests and descriptors are then ignored. Memory contract
version 3 is unchanged except for VA-3 when `CFGV = 1`.

## 14. What this proposal has not done

No RTL, no reference checker, no proof, no simulation of any clause. The invariants OI-1 to OI-9 are obligations (docs/61 section 4), not results.
The cost figures of docs/61 are estimates from the state the clauses need, labelled as estimates.
