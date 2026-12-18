# 216. PE-2: safe RELEASE enforcement: comparison of Q1, Q2 and Q3 (documentation only)

> Status: **DESIGN COMPARISON, DOCUMENTATION ONLY** (owner, docs/210 item 5). Nothing is selected, implemented or frozen. **No PE-1.5 RTL or contract is modified (docs/39 and docs/60 revision 5 stand as approved); the region table is not expanded; no generation width is chosen or frozen; no hardware port or encoding is fixed.** PE-port flush completion is not treated as global region quiescence anywhere below. **Every aliasing path of docs/206 (AL-1 to AL-11) remains OPEN; generation-wraparound safety remains NOT ESTABLISHED.** Q1 is retained as the minimum candidate mechanism; Q2 is assessed first and in most detail, as instructed. Terms as in docs/205 (command completion, local-context retirement, transaction retirement, region quiescence; RQ-1 to RQ-10) and docs/215 (reports, identity association). Nothing was run.

## 1. The three candidates

| | mechanism | where the enforcement lives |
|---|---|---|
| **Q1** | verified system-manager protocol enforcement: the system manager obeys RQ-5 by design; that it does is established by integrated verification | nowhere at run time: correctness of the manager's design |
| **Q2** | manager-side release interlock: inside the system manager, the path that issues RELEASE (and the path that reissues an identity) is structurally gated by recorded retirement evidence | the system manager, as a separable, small, verifiable part |
| **Q3** | L1-side release enforcement: the L1 ownership controller itself defers or refuses a RELEASE while holders exist | the L1: a change of the approved contract (AQ-4: "RELEASE ... never refused") and of PE-1.5 RTL |

## 2. Two different safety properties

| | **S-STORE: safe storage release** | **S-ID: safe finite-generation identity reuse** |
|---|---|---|
| statement | when a region generation is released, no party still reads or writes its storage as that region, no data operation on it is outstanding, and no transaction still needs its content | when an identity VALUE (entry, generation value) is issued again, no reference to the earlier allocation with that value exists anywhere it could still be acted on |
| what can violate it | a present holder: an accepted command, a queued request, a REFILL or DRAIN in flight, another port's consumer, a transaction that will retry | ANY surviving reference, however old: a descriptor in a queue, a planned command, a report in transit, a recorded binding of a reference set, a retry record |
| time scale | the lifetime of the uses of one allocation | the time to recurrence: with the existing 4-bit generation, the sixteenth later release of the same entry |
| what the existing L1 gives | an accepted request keeps its permission until it ends; a RETIRING range is not reused while a request is outstanding or a port is flushing (docs/205 RQ-6). Not: holders that have not yet issued a request; transactions | a stale request is refused while the value differs (a DETECTOR within 16 releases, docs/60 TK-2, TK-3). Nothing once the value recurs |
| why they are distinct | a mechanism can wait for every present holder and still reissue a value that an old, idle reference carries; and a mechanism with an identity that never recurs still must not free storage under a present holder. **Each candidate is assessed against both** | |

## 3. Retirement evidence required for one region generation (whatever the mechanism)

| quiescence condition (docs/205 section 1) | evidence | from | identity it must carry |
|---|---|---|---|
| (a) every PE command naming it has reached local-context retirement | the LOCAL-CONTEXT RETIREMENT report of each such command (its completion); after a PE reset or flush, for the void commands: SCOPED PORT-FLUSH COMPLETION for that epoch **and** the manager's own record of which commands were void. Flush completion alone is not (a) for commands issued after it, and is never (b) to (e) | PE | command, allocation instance, epoch (docs/215 PR-3) |
| (b) no command naming it is issued, queued or planned | the manager's own issue record and plan | system manager | allocation instance |
| (c) no system-side data operation outstanding | completion of each REFILL and DRAIN, response received | endpoint, manager | allocation instance, operation |
| (d) no other port has a request outstanding or a consumer yet to ask | the other ports' retirement; the L1's own outstanding-request state covers only requests already issued | other ports, L1 | port, allocation instance |
| (e) every transaction needing the content has retired or given it up | transaction retirement (product retired; band or unit closed; no retry pending) | PE for its product; manager and endpoint above | product or transaction |
| for S-ID, additionally | no recorded reference to (entry, value) survives: issue records, bindings of reference sets (docs/217), retry records, reports still expected | manager | the identity value |

## 4. Q2: manager-side release interlock (conceptual assessment, prioritized)

| aspect | assessment |
|---|---|
| idea | the manager keeps, per live allocation instance, an INTEREST record: one entry for each outstanding interest of section 3. An interest is registered BEFORE the reference that creates it leaves the manager (a command is issued naming the region; a data operation is started; a consumer on another port is told of it; a transaction is admitted that needs it). It is removed only by the matching evidence with matching identity. **The RELEASE issue path is gated by "interest record empty"; the allocation path that would reissue an identity value is gated by "no surviving reference to that value" (S-ID).** The interlock is the gate and the record, not the policy that decides when to release |
| what it adds over Q1 | Q1 asks that the whole manager be correct. Q2 confines the safety argument to a small part with a simple invariant; the rest of the manager (scheduling, policy, recovery sequencing) can then be wrong only in liveness or efficiency, not in safety, provided registration is complete |
| S-STORE | holds if (i) every interest is registered before its reference leaves, and (ii) removal happens only on matching evidence. (i) is the hard part: an interest the manager does not know of (a consumer told by another party; a descriptor retained by an issuer outside the manager) is not covered. The contract must therefore make the manager the only source of region references (docs/204 PA-U3 r2 (e) is the basis) |
| S-ID | needs its own rule: an identity value is not reissued while any reference with that value is recorded unretired. With a finite generation this can BLOCK allocation of an entry (liveness), never alias it. The 4-bit generation is neither widened nor frozen by this; the rule works with whatever width exists and its cost depends on the width |
| stale and lost evidence | a STALE report (earlier instance, earlier epoch) must be rejected by identity (docs/215 PR-3d); applying it would remove a live interest: the one way a correct interlock is made unsafe from outside. A LOST report leaves an interest forever: a leak, safe, and a liveness obligation (a recovery path that ends with a scoped flush and an epoch change, never with "assume retired") |
| reset recovery | PE reset: every interest of the PE's pre-reset commands stays registered. It is removed only after SCOPED PORT-FLUSH COMPLETION for that epoch (nothing of the PE port outstanding at the L1) AND the epoch has advanced so that no pre-reset report can be applied later; that discharges condition (a) for those commands and nothing else. Destinations left WRITING are released by the manager under the same gate (docs/205 RQ-7). Manager reset: the interest record is lost; safety then requires a conservative restart: nothing is released or reissued until every port has been flushed and every outstanding reference is known void, or the record is rebuilt from an authoritative source. **A manager that restarts with an empty record and resumes releasing is unsafe; this case is the most important obligation of Q2** |
| enforcement responsibility | system manager (owner of the interlock and of registration completeness). PE: truthful reports with identity (docs/215), nothing more. L1: unchanged |
| verification obligations | (V-Q2-1) gate invariant: RELEASE issued for an instance implies its interest record is empty: local to the interlock, inductive. (V-Q2-2) registration completeness: no reference to an instance exists outside the manager without a registered interest: a property of every issue path. (V-Q2-3) removal soundness: removal only on evidence with matching command, instance and epoch; stale evidence ignored. (V-Q2-4) S-ID gate. (V-Q2-5) reset: after PE reset and after manager reset no release or reissue precedes the required flush and epoch evidence. (V-Q2-6) liveness under lost evidence: recovery terminates. V-Q2-1, -3, -4 are checkable on the interlock alone; V-Q2-2, -5, -6 need the manager and the PE together (Stage 8) |
| changes to approved artifacts | none to PE-1.5 RTL or contracts; none to the L1 table; none to the generation. It is new system-manager design, outside the PE, which does not exist yet |
| limits | it enforces only what is registered; it cannot see content needs the manager is not told of (condition (e) for a transaction defined elsewhere); it does not detect a violation by a party that bypasses the manager; it protects nothing if the manager is not the sole source of references |
| standing | CONCEPT. Not a design, not a requirement, not selected |

## 5. Comparison

| | Q1 verified protocol | Q2 manager-side interlock | Q3 L1-side enforcement |
|---|---|---|---|
| S-STORE | by proof of the whole manager | by a local invariant plus registration completeness | for holders the L1 can count: requests issued (already today) and declared holds; not for planned commands or transactions unless they also declare holds |
| S-ID | by proof of the manager's reuse policy | by the reissue gate | not addressed by deferring RELEASE; would need a second mechanism (non-recurring identity or the same reissue gate) |
| evidence used | all of section 3, interpreted by the manager's design | all of section 3, as explicit interest records | L1-visible holds only |
| run-time protection if the manager errs | none; silent aliasing once a value recurs | the gate holds if registration was complete | protects against early RELEASE for declared holders |
| reset recovery | must be proved for the manager as built | explicit obligations V-Q2-5; manager reset is the critical case | the L1 holds its counts across a PE reset; needs a defined way to drop holds of a reset port (the flush handshake), which reintroduces "flush is not quiescence" at the L1 |
| enforcement responsibility | system manager | system manager (interlock part) | L1 ownership controller |
| verification | integrated, of a design that does not exist; RQ-9 | interlock alone for the gate; integrated for completeness and reset | L1-local for the refusal; integrated for hold declaration completeness |
| change to approved PE-1.5 contract or RTL | none | none | **yes: AQ-4 reversed or qualified; new per-entry hold state (an enlargement of what the region table holds); new RTL in the L1.** Not compatible with the present constraints (no PE-1.5 change, no table expansion) without an owner decision to reopen docs/60 |
| new failure modes | none added | leaks from lost evidence (liveness); manager-reset handling | a RELEASE that can now be refused or stalled: a new liveness and deadlock surface inside an approved, verified controller; every recorded L1 proof that relies on "never refused" must be revisited |
| cost | verification only | modest manager state per live instance; one gate | L1 state and logic; re-verification of PE-1.5 properties |
| what it leaves open | everything until proved | registration completeness; S-ID blocking; manager reset | S-ID; undeclared holders; PE-1.5 reopening |

## 6. Reading (not a decision)

| | |
|---|---|
| minimum | **Q1** remains the minimum candidate: RQ-5 is normative for the system manager whatever else is chosen, and RQ-9 (integrated verification) is unchanged |
| Q2 | conceptually the smallest addition that turns the safety part of RQ-5 into a local, checkable invariant without touching an approved contract. Its value depends on one architectural commitment: the manager is the only source of region references. Its critical case is the manager's own reset |
| Q3 | not assessable as an incremental measure: it reopens the approved L1 contract and its evidence, does not address S-ID, and does not cover planned commands or transactions. It would be considered only if Q1 and Q2 are found insufficient (the decision rule of docs/205 RQ-10) |
| unchanged | RQ-1 to RQ-10; the record that the existing L1 does not enforce the complete safe-RELEASE condition; the statement that generation checks alone do not prevent stale-reference aliasing; all eleven aliasing paths OPEN |
| decisions this prepares, none taken | whether Q2 becomes a requirement on the system manager; the S-ID reuse rule and its interaction with whatever generation width exists; whether "sole source of region references" is made a contract clause |
