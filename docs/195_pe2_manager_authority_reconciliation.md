# 195. PE-2: region management authority, reconciliation of the selected direction; reset cleanup, quiescence and recovery

> Status: **RECONCILIATION FOR THE JOINT REVIEW; DOCUMENTATION ONLY** (owner, docs/194 item 2). The owner selected system-side allocation and release authority as the PREFERRED CONTRACT DIRECTION. This document reconciles that direction with the four alternatives of docs/190 section 1, names the conflicts that remain, and defines the reset responsibilities. **No management port is added, no RTL is modified, and the approved ownership contract (docs/60 revision 5) is not changed.** Nothing was run. Statements about existing RTL are by reading of committed sources. Clause text follows in docs/196; the command interface in docs/197.

## 1. The selected direction, restated as five parties

| party | owns | does not own |
|---|---|---|
| **system manager** (whoever drives the system-side port's control channel: upstream software through the system-side endpoint) | allocation (ACQUIRE: entry, range, writer, readers); the release DECISION (RELEASE); observation of retirement (QUERY); cleanup coordination after faults and resets; the plan of entries and ranges (docs/198, docs/196 section 6) | anything inside the PE; the PE's reads and writes |
| **issuer** (whoever presents commands to the PE; may be the same software as the system manager, but the roles are distinct) | legal commands; descriptors that name regions the manager has allocated, with their tokens; issuing a command only when its regions are ready (docs/197) | allocation itself |
| **PE controller** | local consumption (reads of named ranges; writes of its destination); **the authorized SEAL of a destination it writes** (seal flag on its last read-out, docs/60 AQ-3; or SEAL on port 0); operand-context lifetime; local retirement and its REPORT (the completion record) | ACQUIRE, RELEASE, QUERY; choosing an entry or a range; knowing whether an entry is FREE |
| **L1 ownership controller** (`rtl/l1/l1_own.v`, unchanged) | legal state transitions (FREE, WRITING, SEALED, RETIRING); the check of every request once at acceptance (token, bounds, window, port, state); retirement: FREE only when no request of the region is outstanding and no port that had one is flushing | whether a logical consumer that has not yet issued a request still needs the region; token lifetime in holders (TK-2) |
| **transaction endpoint** (the system-side endpoint that executes data operations: the stand-in agent today) | authorization before external effect; one response per accepted operation; credit and operation conservation (EXT-E) | which operations are issued |

This is the port authority partition of every recorded PE-1.5 run: by reading, port 1 issues ACQUIRE, RELEASE and QUERY; port 0's control channel carries only SEAL from the read-out guard (docs/190 section 0).

## 2. Reconciliation against the four alternatives of docs/190

| alternative | relation to the selected direction | what follows |
|---|---|---|
| **MP-2** system port manages; upstream decides | **this is the selected direction.** Manager port 1; the PE requests no ACQUIRE and no RELEASE | adopted as the basis of docs/196 and docs/197 |
| MP-1 system port manages; the PE's issuer decides | same manager port, DIFFERENT deciding party. Not selected: "the system manager owns allocation, release decisions and cleanup coordination" | the PE-decided flow of docs/115 section 3a (`fetch`, `release`; an ACQUIRE per descriptor) is superseded in the proposal (section 3, conflict K-1) |
| MP-3 PE port manages | excluded: it needs the managing right on port 0 and control operations the PE port does not issue today; and a PE reset would retire the PE's regions (docs/60 RS-3), which the owner excludes ("PE reset must not implicitly release L1 regions") | none |
| MP-4 writer port manages | excluded for the same reasons as MP-3 for destinations | none |

Aspects of docs/190 section 1.2, for the selected direction (MP-2 column there, unchanged): smallest PE authority; tokens travel from the manager to the PE in descriptors; the PE orders only its own reads, writes and seal; no PE traffic on the control arbiter beyond SEAL; regions survive a PE reset and the party that must clean up is the party that allocated; the least new PE logic and the environment every recorded scenario and formal environment already has.

## 3. Remaining conflicts and gaps (each is for the joint review; none is resolved here)

| # | subject | conflict or gap | material? | proposed handling |
|---|---|---|---|---|
| **K-1** | the proposed PE-2 documents give the PE a system-operation issuer | docs/128 section 4: "The PE issues system-side operations (ACQUIRE, REFILL, SEAL, DRAIN, RELEASE)"; docs/115 section 3a (`fetch`, `ext`, `release`, `export`); docs/112 (module SOI); docs/128 section 5 column EXT-P; docs/129 stage 8 scope ("SOI ... under the PE's own issuer"). Under the selected direction the PE issues none of ACQUIRE and RELEASE | **MATERIAL** (scope of proposed text, of two modules and of Stage 8) | docs/196 section 2 and docs/197 state the revised clauses and descriptors. docs/112, 115, 128, 129 are NOT edited. Stage 8's scope statement must be rewritten when its contract is prepared; its entry gates do not move |
| **K-2** | who issues the DATA operations REFILL and DRAIN | the owner's partition names ACQUIRE, RELEASE, QUERY (system) and SEAL (PE). REFILL (data into a region the system port writes) and DRAIN (export of a sealed destination) are not named | **MATERIAL, OPEN** | two readings: (a) both are the system manager's, with the allocation they serve: then the PE has NO system-operation issuer at all, latency hiding and prefetch are entirely upstream's, and `xop_*_lim` / `xcr_lim` leave CONFIGURE; (b) the PE may REQUEST a refill into, or a drain of, a region the manager allocated: allocation and release stay system-side, but the PE keeps an issuer, the response alignment of OB-8 stays on the PE's side, and a PE-requested refill of a region the manager may release needs an ordering rule. docs/196 and docs/197 are written for (a), which follows the selected direction with the fewest couplings; (b) is listed as the alternative |
| **K-3** | "a RELEASE decision must not bypass outstanding-consumer or transaction-retirement requirements" | the L1 cannot enforce the whole of it and the approved contract says so: RELEASE is "never refused for outstanding work" (AQ-4). What the L1 enforces: accepted requests keep their permission and complete (PM-6); the range is not reusable while any request is outstanding (AQ-5). What it cannot see: a consumer that has not yet issued its request (a command accepted, not yet in PREP; a context that may load again) | **MATERIAL GAP, not a conflict with the approved contract** | the requirement is the SYSTEM MANAGER's obligation (docs/196 PA-U3 r1 (d)): RELEASE only after the PE has reported the retirement of every command naming the region. If the manager breaks it: a later PE request is refused (STATE or TOKEN) and the command FAULTS, with no data corruption, as long as the generation has not recurred; after a recurrence the read is accepted and returns other data (aliasing path AL-5, docs/199). No hardware closes that; no RTL change is proposed |
| K-4 | the DESTINATION's token | docs/115: for a DESTINATION the generation is "not given; the PE's ACQUIRE returns the generation". Under the selected direction the manager acquires the destination with the PE port as writer, and the descriptor must carry the token | consequential | docs/197 |
| K-5 | SEAL of a refilled source | its writer is the system-side port, so its SEAL is a system-side operation (docs/60 AQ-2). "Authorized PE-side SEAL" therefore applies to PE-written regions only | none (consistent) | stated in docs/196 PA-U3 r1 (b) |
| K-6 | readiness of a named region | the PE does not mirror the region table and cannot wait for a region to be sealed; a read of a WRITING region is refused STATE (PM-3), which is a fault | gap | issuer guarantee: a command is issued only when every source it names is SEALED and every destination it names is WRITING with the PE port as writer (docs/197 SH-7). A violation faults; it does not wait |
| K-7 | the local retirement REPORT | the manager's release decision needs to know that the PE holds nothing of the region: no outstanding request, no token, no source-dependent context. The existing completion record reports the command | gap | the completion of a command is issued only when all of that holds for the command (docs/196 PA-O5 r1). A region named by several commands is released only after the completions of all of them: the manager's bookkeeping, since the manager's side issued them. No new report is proposed; whether an explicit "region quiescent" indication is wanted is a review question |
| K-8 | QUERY "by any port" (docs/60 AQ-6) against "system-side QUERY" | the approved contract permits a PE-side QUERY; the direction does not use one | none | the PE issues no QUERY (it never names an entry for ACQUIRE) |
| K-9 | OB-8 | defined on the agent and the L1 (docs/92), independent of who gives the agent its operations | none; **not narrowed** | OB-8 stays NOT ESTABLISHED and the entry gate of Stage 7. Under reading K-2 (a) the PE-side producer / consumer pair "SOI against the endpoint" does not exist; the obligation on the agent and the L1 is unchanged |
| K-10 | `aix-arch` docs/88 section 2 lists "authorization (regions, generations)" under PE command admission | consistent: the PE checks what a descriptor shows; allocation was never the PE's there | none | - |

**Material conflicts remaining: K-1 (proposed text to be revised), K-2 (an open sub-decision), K-3 (a requirement no hardware enforces).**

## 4. Reset cleanup, quiescence and recovery

Fixed by the approved contract (docs/60): a PE reset makes port 0 flush (RS-5); for a region port 0 only reads, nothing changes (RS-1); for a region port 0 writes and does not manage, "the region stays WRITING ... it cannot be sealed by completion (ABORTED). The manager releases it" (RS-2); the flush of a port cancels its outstanding reads, and its outstanding counts become zero when the flush is done (FL-2, FL-3); a port goes through the flush handshake before it issues again and drops its tokens (FL-6, TK-2). **A PE reset therefore releases no region and, by itself, tells nobody that the PE's outstanding requests have ended: that is known only when port 0's flush is done.**

### 4.1 PE reset

| step | PE controller | L1 ownership controller | system manager | issuer | transaction endpoint |
|---|---|---|---|---|---|
| 1 the reset | clears all PE-local state without completions: command table, product records, accumulators, references, contexts, descriptor tables, every token | - | - | learns of it "from the reset itself" (docs/115 L-7): every accepted, uncompleted command is void and will produce no completion | nothing of the PE's is addressed to it (reading K-2 (a)) |
| 2 **quiescence of the PE port** | port 0 goes through the flush handshake; issues nothing before it is done | cancels port 0's outstanding reads; lets port 0's accepted writes end as OR-5 says; port 0's outstanding counts are zero when its flush is done (at most RLAT + 1 cycles, FL-3) | **must not treat the reset as retirement:** until port 0's flush is done, requests of the PE may still be outstanding on regions it names | issues no command | - |
| 3 **cleanup decision** | none | - | from ITS OWN records (it allocated every region and its side issued every command): per region a void command named: (a) a SEALED source: may be kept for re-use by new commands, or released; (b) **a destination left WRITING: must be RELEASED. It can never be sealed** (only its writer could, and the writer has forgotten it), so nothing of it can become readable; (c) regions named only by commands that had completed before the reset: unaffected | - | data operations of the manager into affected regions are the manager's to abort or let finish |
| 4 release and retirement | - | RELEASE moves a region to RETIRING at once; FREE when no request is outstanding and no port is flushing | observes FREE by QUERY before it reuses an entry or a range. **RELEASE accepted is not retirement complete** (AQ-6) | - | - |
| 5 **recovery** | accepts commands again only after its flush handshake; holds no token, no context content, no product | - | re-allocates what it released; hands out tokens of the CURRENT generations only | re-issues work as NEW commands with new descriptors; never re-presents a pre-reset descriptor (its token may be dead) | - |

| question | answer |
|---|---|
| can a pre-reset response reach the post-reset PE and be taken for a new one (aliasing path AL-7)? | under reading K-2 (a) the PE has no system-side operation outstanding, so there is no external response to confuse. What remains is the L1 port: the flush handshake guarantees nothing of port 0 can still commit or return before it issues again (FL-3, FL-5, FL-6). Under reading K-2 (b) the endpoint's `x_flush` and the alignment of OB-8 would be needed as well |
| orphaned entries | none by construction: the party that cleans up is the party that allocated and still has its records. If the manager itself loses state, section 4.3 |
| what the PE must NOT do | seal anything after reset; issue for a pre-reset token; assume any region is FREE, SEALED or still its own |
| what the manager must NOT do | release-and-reacquire an entry before step 2 is complete, on the assumption that the reset emptied the PE |

### 4.2 Fault or abort of a command, FLUSH, partition-local abort (no reset)

| | |
|---|---|
| PE controller | retires the command (docs/196 PA-O5 r1): accounts for every outstanding request, drops its tokens, invalidates its source-dependent contexts, THEN issues the completion (ERROR or ABORTED with cause). Partition-local (RES-6). FLUSH: the same for every accepted command, then FLUSH completes |
| system manager | on the completion: a SEALED source may be kept or released; **an unsealed destination of a failed or abandoned product is released** (docs/115 L-5: "its manager's to release": the manager is now named). Not before the completion |
| L1 controller | as section 4.1 step 4 |
| issuer | treats every outcome other than DONE as no result; owns any retry as new commands |

### 4.3 Flush or reset of the system-side port; L1 reset

| event | approved-contract effect | responsibilities |
|---|---|---|
| flush or reset of port 1 (the manager port) | **every WRITING or SEALED region it manages becomes RETIRING** (RS-3), also for a flush made only to change port 1's window; requests of the PE already accepted complete; new PE requests are refused (STATE) | PE: every command naming such a region FAULTS at its next request (L1 refusal) and retires; it does not wait. Manager: tells the issuer; treats every token of those regions as dead in every holder (docs/60 section 18, software's duties); waits for FREE; re-allocates. Issuer: issues nothing naming the old tokens. **A manager flush is thus a fault of all PE work in progress; it is the system's to avoid** |
| L1 reset | every channel cleared, every entry FREE, every generation zero; every port sees `fl_done` (RS-4, RS-8); "no detection is claimed across an L1 reset" | PE: its link controller aborts every outstanding descriptor (RS-8); every accepted command ends ABORTED or the PE is reset with the L1; all tokens dropped. Manager and issuer: every token everywhere is dead; nothing pre-reset is re-presented (aliasing path AL-11) |

## 5. What this document does not do

It does not approve a contract, select reading K-2 (a) or (b), edit docs/112, 115, 128 or 129, change the stage plan's gates, add a port or a right, or modify RTL. It does not establish that the manager's obligations (K-3, K-6, K-7) can be met by any particular runtime: they are class G guarantees with an owner and an open verification (docs/199).
