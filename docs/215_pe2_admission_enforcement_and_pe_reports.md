# 215. PE-2: admission enforcement and PE reports (clauses for the direction selected by the owner)

> Status: **PROPOSED CLAUSE TEXT implementing a SELECTED DIRECTION; DOCUMENTATION ONLY** (owner, docs/210 item 4). The owner selected **combined local validation and upstream guarantees** as the contract direction for admission (AD-3 of docs/204 section 3; AD-1 alone and AD-2 alone are no longer candidates) and required semantic PE reports with identity association. This document gives the clauses. They REVISE, in docs/204: PA-U14 (its enforcement point is no longer open as a direction), PA-U15 (four reports become eight) and the closing paragraph of section 3. docs/204 is not edited. **No report encoding, status code, field width, signal or hardware port is fixed or added; no RTL is modified; the approved PE-1.5 contracts (docs/39, docs/60) are unchanged.** Whether a given piece of local state can be had without a new port is an implementation question for the integrated stages and is recorded as open (section 6). Nothing was run for this document.

## 1. Admission: what must be established before successful acceptance

| id | class | clause |
|---|---|---|
| **AV-1** | direction (owner) | admission rests on BOTH: conditions the PE can decide locally are decided by the PE before it accepts; conditions it cannot decide are guarantees of the issuer and the system manager. Neither replaces the other |
| **AV-2** | V | **every locally decidable condition is established before successful acceptance:** IDENTITY (the entry and the generation the command names exist as named), BOUNDS (every range inside its region and inside the window), PERMISSIONS (the PE port is a reader of each source, the writer of each destination; the role the descriptor claims is one the region gives), READINESS (a source is SEALED under the named generation; a destination is WRITING under it), RESOURCES (the PE-local resources the command needs at acceptance under resource-constrained admission, docs/196 PA-A10 to PA-A12), and the internal consistency of the command (docs/205 section 6). A command for which any of them is not established is REFUSED at acceptance: no effect, no state, no completion (docs/204 PA-U14, PA-U16) |
| **AV-3** | V | **what a local decision may rest on.** (a) AUTHORITATIVE LOCAL STATE: state held where the PE decides, kept true by a defined update path whose every change is ordered against acceptance (AV-7), and known to be synchronized (AV-9). (b) VALIDATED READINESS EVIDENCE: evidence presented with or before the command that the PE checks against something authoritative and that is bound to the identity it speaks for (AV-10). Not sufficient: an unchecked field of the command; a remembered observation with no update path; the absence of a refusal so far |
| **AV-4** | V + G | **an issuer attestation alone does not establish a locally checkable condition.** Presenting a command is not evidence that its regions are sealed, permitted or in bounds. The attestation of the issuer and system manager carries exactly what is NOT locally decidable (AV-5, right column) |
| **AV-5** | partition | see the table of section 2 |
| **AV-6** | V | a condition the PE established at acceptance and that later ceases to hold is a FAULT after acceptance, never a retroactive refusal and never silent continuation (docs/204 PA-U16). A condition that was locally decidable at acceptance is never deferred to become a fault |

## 2. Partition of every admission condition (AV-5)

| condition | locally decidable by the PE? | established by | if it does not hold |
|---|---|---|---|
| command form, roles, extents, product record consistency | yes, from the command and PE-local records | PE, at acceptance | refusal |
| range inside the window; inside the named region | yes, given the region's extent | PE, from authoritative local state or validated evidence | refusal |
| entry and generation exist as named | yes | the same | refusal |
| permission of the PE port and role | yes | the same | refusal |
| readiness: source SEALED, destination WRITING under the named generation | yes | the same | refusal |
| PE-local resources of resource-constrained admission | yes | PE-local state | not accepted (backpressure or refusal as docs/196 PA-A10 to PA-A12 define; never accepted in order to wait, docs/204 PA-U17) |
| the region will not be RELEASED, flushed or reused while the command can still use it | **no** | **system manager: docs/205 RQ-5** | fault after acceptance while the generation value differs; **undetectable once the value recurs** (docs/205 RQ-8) |
| the region's CONTENT is the operand state the product is meant to consume; the reference set belongs to it | **no** (docs/205 ROB-7) | producer, issuer, system manager: ROB-1 to ROB-3; docs/217 | not detectable by the PE beyond the visible contradictions of docs/217 |
| no other writer or data operation disturbs the region during use | **no** | system manager; L1 permissions for what the L1 sees | L1 refusal where the L1 sees it; otherwise not detectable |
| the generation value named is not a recurrence of an earlier allocation's value | **no** | system manager: identity reuse rule (docs/216 section 2) | not detectable |

The left block is PE-enforced and verifiable at Stage 7 against a model of the local state. The right block is normative for the upstream parties and subject to integrated verification (Stage 8). **The inadmissible-region part of PA-U14 thereby becomes a PE-enforced property for the first six rows and stays an upstream guarantee for the last four.**

## 3. Races between admission validation, authorization lifetime and RELEASE

| id | race | requirement | closed by | residual |
|---|---|---|---|---|
| **AV-7** | **validation against acceptance** (the state observed is no longer the state when the command is accepted) | the observation the decision rests on and the acceptance are ONE ordered event with respect to every change of that region's state as the PE sees it: a change is either before the decision (and is seen) or after acceptance (AV-8). No decision is taken on an observation that a change in transit can overtake | the update path of AV-3 (a) is ordered against the acceptance decision; or the evidence of AV-3 (b) is re-checked in the acceptance step itself | a change the PE's local state is never told about: excluded only by RQ-5 |
| **AV-8** | **authorization lifetime** (admissible at acceptance; consumed many cycles and blocks later) | the authorization must hold from acceptance to the command's local-context retirement. The PE does not assume it: every L1 request is checked by the L1 at its own acceptance under the named generation (docs/60), and captured content no longer depends on the region (docs/196 PA-C4 r1) | L1 per-request check (detects a change within the generation's lifetime); capture | between two requests a release AND recurrence of the value: not detectable; RQ-5 and the reuse rule |
| **AV-9** | **RELEASE concurrent with acceptance** | the outcome is exactly one of: the RELEASE is ordered first and the command is REFUSED; or the command is accepted first and the RELEASE is a violation of RQ-5 by the system manager, which the PE turns into a FAULT at its next request. Never: accepted, used and completed successfully across a release | AV-7 for the first; AV-8 for the second | as AV-8 |
| **AV-10** | **replayed or stale readiness evidence** | evidence is bound to the allocation instance it was made for (entry, generation, and whatever else the identity association of section 5 requires); evidence for an earlier allocation of the same entry is not accepted for a later one | identity association | recurrence of the same identity value: the reuse rule |
| **AV-11** | **local state after a PE reset or flush** | after a PE reset, and until local state has been re-established by its defined path, NO locally decidable condition counts as established and nothing is accepted on the old state. The PE does not carry readiness across its own reset | PE controller; the re-establishment path is part of AV-3 (a) | none locally; the system manager must not assume acceptance resumes with old state |
| **AV-12** | **seal completing while a command naming the region is presented** | a source not yet SEALED at the decision is not ready: refused (PA-U14, PA-U17). The issuer presents the command after the seal is visible where the PE decides; "visible" is defined by the update path, not by the issuer's belief | AV-7 | an issuer that presents early is refused; no harm |

What these clauses do not claim: that the races of the right-hand column are closed. They are named, assigned (docs/216, docs/217) and remain OPEN aliasing paths (docs/206: AL-1 to AL-11 unchanged).

## 4. PE reports (replaces docs/204 PA-U15)

| id | class | clause |
|---|---|---|
| **PR-1** | V | the PE reports and only reports. A report changes no region state, is not a request for an operation and is not an authorization. The eight reports below are SEMANTIC: which of them exist as separate indications, which ride on the completion record, and their form are not fixed |
| **PR-2** | V | every report is TRUE when issued for exactly the scope it names, and claims nothing wider. In particular no report of the PE is region quiescence (docs/205 RQ-2 to RQ-4) |
| **PR-3** | V | identity association: section 5 |

| report | meaning | scope it names | what the receiver may conclude | what it must NOT conclude |
|---|---|---|---|---|
| **DEMAND** | the regions, ranges and roles work would need; or that named work cannot proceed for want of a named resource | a command or a prospective command; the resource | that the need exists | that anything was accepted, allocated or is owed |
| **READINESS** | the PE can accept work in a partition now | partition | that presenting a legal, admissible command there will not be held for a PE-local reason at that moment | that the next command will be accepted (admission is decided per command); that any region is ready |
| **CONSUMPTION COMPLETION** | a named range has been captured into PE-local state and will not be read again under the named command | command, region instance, range | that THIS command will issue no further read of that range | that the range may be released (other commands, other ports, the transaction: RQ-5); that the product is complete |
| **OUTPUT READINESS** | a destination the PE wrote is complete and valid: its product's last read-out is done and, where the command asked for it, it has been sealed | command, product, destination region instance | that the destination's content is final for that product and, if sealed, readable under the L1's rules | that consumers exist or have finished; that the product's sources may be released |
| **LOCAL-CONTEXT RETIREMENT** | nothing of the named command remains in the PE in a form that depends on its regions (docs/205 section 1). The completion record is this report for the command | command; implicitly every region instance it named | condition (a) of region quiescence for this command | conditions (b) to (e); anything about other commands |
| **SCOPED PORT-FLUSH COMPLETION** | after a PE reset or flush: nothing of the PE port is outstanding at the L1 for the named scope | the PE port, and the reset or flush instance (epoch) it belongs to | that the void commands of that epoch hold nothing at the L1 any more: the NECESSARY step before condition (a) is taken for them (RQ-4) | **global region quiescence; anything about other ports; that the regions' contents are intact or released** |
| **FAULT** | an accepted command, or the PE, has detected a violation after acceptance: what was detected, on what | command, product, region instance where one is concerned | that the named work ended without a valid result and exposes none (NUM-V); which guarantee appears broken | that cleanup is done; that the region is released; that other products are affected unless named |
| **ABORT** | named work was ended by request or by a failed dependency | command or product; the cause | that it will produce nothing further | that its regions are quiescent; that it failed for a fault of its own |

A refusal at acceptance is not among the reports: a refused command has no state and no completion (PA-O1). How a refusal is told from backpressure on the command channel is the interface's matter and is not fixed here.

## 5. Identity association (PR-3)

| id | requirement |
|---|---|
| **PR-3a** | a report that concerns a command names that command's identity as the issuer gave it; one that concerns a product names the product identity |
| **PR-3b** | a report that concerns a region names the ALLOCATION INSTANCE, not the entry alone: at least the entry and the generation the command named. A receiver must not apply a report to an allocation whose instance differs |
| **PR-3c** | reports carry, or are otherwise unambiguously attributable to, the PE's reset or flush EPOCH: a report issued for pre-reset work is void and distinguishable from post-reset reports; no pre-reset report is produced after the reset for work the reset voided (RQ-3) |
| **PR-3d** | the association must be sufficient for the system manager to refuse a stale report: a report whose (command, allocation instance, epoch) does not match an outstanding interest it has recorded is ignored and counted, never applied to the entry's current allocation |
| **PR-3e** | **limit, stated:** with a finite generation the pair (entry, generation value) recurs. PR-3b prevents misapplication only while the manager's reuse rule (docs/216 section 2, S-ID) keeps a value from recurring while any report for the earlier instance can still arrive. The association is necessary; it is not sufficient by itself |
| not fixed | widths, the form of any identity, whether the epoch is a field or a protocol phase, whether command identity alone suffices where the manager can map it to instances |

## 6. Open after this document

| | |
|---|---|
| the update path of AV-3 (a), or the evidence of AV-3 (b) | which of the two, and how the PE comes by authoritative region state. The existing PE port issues only SEAL; the approved L1 contract lets any port QUERY (docs/60 AQ-6). Whether a read-only observation suffices, and whether it needs anything beyond the existing port, is for the integrated stages. **No port is added by this document** |
| acceptance latency | a decision that needs an observation takes at least as long as the observation; not-ready meanwhile is backpressure, not waiting inside the PE (PA-U17) |
| verification | AV-2, AV-6, AV-7, AV-9 (first outcome), AV-11, PR-1 to PR-3: Stage 7, against a model of the local state and of the L1. The right block of section 2, AV-8's and AV-9's residuals, PR-3e: integrated verification, Stage 8; OPEN |
| standing of docs/204 texts | PA-U14: requirement stands; enforcement = AV-1 to AV-6. PA-U15: replaced by PR-1 to PR-3 and the table of section 4. PA-U16 to PA-U18: stand. AD-1 to AD-3: the direction is AD-3 by the owner's selection |
