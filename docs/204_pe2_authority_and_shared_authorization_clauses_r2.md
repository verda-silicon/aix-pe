# 204. PE-2: authority and shared-authorization clauses, revision 2 (after the owner's decisions of docs/203)

> Status: **PROPOSED CLAUSE TEXT implementing APPROVED DIRECTIONS; DOCUMENTATION ONLY** (owner, docs/203 items 1 and 3). The owner APPROVED system-side allocation and release authority, with REFILL and DRAIN as system-side operations, and APPROVED the shared-authorization semantic direction of docs/196 and docs/197 subject to the readiness clarification. This document states the clauses in the form those decisions give them. They replace the r1 texts of docs/196 that are listed in section 5; docs/196 and docs/197 are not edited. **The clause TEXT is still for clause-level review; no encoding, status code, signal, field width or reference-counting mechanism is fixed; no functional RTL is modified or implied beyond the stage plan; the approved PE-1.5 contracts (docs/39, docs/60) are unchanged.** The amendments of docs/115, docs/128, docs/112 and docs/129 that the owner ordered are appended to those documents. Region quiescence and Reference–Operand Binding: docs/205. Nothing was run for this document.

## 1. System-operation authority (APPROVED direction; docs/195 K-2 is thereby decided)

| id | class | clause |
|---|---|---|
| **PA-U3 r2** | V + G | **(a) System-side operations.** ACQUIRE, REFILL, the SEAL of a system-written region, DRAIN, RELEASE and QUERY are issued on the system-side port by the SYSTEM MANAGER. **(b) The PE owns no independent system-operation issuer:** no module of the PE decides, requests or issues any of them; the PE holds no managing right, no external credit and no table of system-side operations; it chooses no entry and no range and never infers that an entry is FREE. **(c) PE-side authorized SEAL.** The PE seals only a destination it writes, only when an accepted command carries the seal request, only after the last read-out of the product is complete and the product is valid. It is the only region-control operation the PE issues. **(d) What the PE owns:** local consumption (its reads and writes inside the ranges accepted commands name), operand-context lifetime, local retirement and its report. **(e) What the system manager owns:** allocation, the data operations that fill and export regions, release decisions, cleanup coordination, and the guarantee of docs/205 RQ-5. **(f) What the L1 ownership controller enforces:** legal state transitions; every request checked once at acceptance; no reuse of a range while a request of it is outstanding. It does not enforce the complete safe-RELEASE condition (docs/205 RQ-6) |
| **PA-U15** new | V | **PE reports.** The PE may report, and only report: DEMAND (the regions, ranges and roles a command would need, or that it cannot proceed for want of a named resource); READINESS (it can accept work in a partition); CONSUMPTION COMPLETION (a named range has been captured into PE-local state and will not be read again under that command); LOCAL RETIREMENT (the completion: nothing of the command remains in the PE). A report changes no region state and is not a request for an operation. Which reports exist as separate indications, and their form, are not fixed |
| PA-A4 r1, PA-A8 r1, PA-O3 r1, PA-O5 r1, PA-U6 r1 | - | **stand as in docs/196**, now without the qualification "under reading K-2 (a)": that reading is the approved one |
| PA-O6 r2 | V + G | as PA-O6 r1 (docs/196), with: **neither a PE reset nor the completion of the PE port's flush handshake is region quiescence** (docs/205 RQ-3, RQ-4). Port-flush completion establishes only that the PE port has nothing in flight at the L1 |

## 2. Shared authorization (APPROVED semantic direction)

| id | class | clause |
|---|---|---|
| PA-U4 r1, PA-U11, PA-U12, PA-U13, PA-U5 r1 | - | **stand as in docs/196:** several commands and descriptors may reference one authorization region; authorization identity (entry, generation, port, role) is separate from logical descriptor identity (range, operand role, product position); every descriptor is validated independently for bounds, permissions, identity, generation and consistency; the completion of one command releases nothing. A and B slices share a region only when permissions, readiness and lifetimes are compatible; never required for a resident, reused or PE-produced operand |
| docs/197 SH-1 to SH-6, SH-8 to SH-10 | - | stand as proposed |
| docs/197 **SH-7** | - | **REPLACED by PA-U14** (section 3): readiness is not only a guarantee whose violation faults after acceptance |

## 3. Readiness and admissibility at acceptance (the owner's clarification, docs/203 item 3)

| id | class | clause |
|---|---|---|
| **PA-U14** new | V + G | **a command that names an unsealed or otherwise inadmissible region must not be successfully accepted.** Inadmissible: a SOURCE region that is not SEALED under the named generation with the PE port among its readers; a DESTINATION region that is not WRITING under the named generation with the PE port as its writer; a region reference whose entry or generation does not exist as named; a range outside the region or the window; a role the region's permissions do not give. The outcome is an ACCEPTANCE-TIME REFUSAL: no effect, no state, no completion (docs/183 PA-O1) |
| **PA-U16** new | V | **four outcomes, kept apart.** (1) REFUSAL at acceptance: the command or what it names is illegal or inadmissible AS IT STANDS when presented. (2) FAULT after acceptance: something that was admissible at acceptance stops being so, or a violation only detectable later is found (a region released or retired under an accepted command; invalid metadata; a late K inconsistency). (3) ABORT: ended by request or failed dependency. (4) NORMAL RETIREMENT. A condition that was decidable at acceptance is never left to become a fault; a fault is never reported as a refusal |
| **PA-U17** new | V | **no acceptance in order to wait for readiness.** A command is not accepted so that it may wait inside the PE for a region to become sealed, acquired or free, or for any resource whose availability nobody has guaranteed. This restates docs/196 PA-A12 for regions |
| **PA-U18** new | V | **legitimate execution backpressure is preserved.** An accepted, legal command whose regions are admissible may wait for: its dependencies; its turn in the partition's order; an operand context; an L0 slot or a DMA queue place; the engine; the mode; its product's next block; the result path. These waits are PE-local or product-ordering waits with named release conditions; they are neither refusals nor faults, and not-ready on the command channel remains backpressure |

**How admissibility is established at acceptance is NOT fixed; the alternatives, for clause review:**

| | mechanism | what it needs | what it leaves |
|---|---|---|---|
| AD-1 local check | the PE observes the state and generation of each named entry at acceptance (the approved L1 contract lets any port QUERY, docs/60 AQ-6; a QUERY changes nothing and is not an allocation or release) | a PE-side read of region state, which no existing RTL has (port 0 issues only SEAL today); an acceptance decision that takes more than the handshake cycle unless the state is already at hand | between that observation and use the region can only change by a manager RELEASE or flush: a post-acceptance FAULT, excluded by docs/205 RQ-5 |
| AD-2 attested by the issuer | the command is presented only with regions the system manager has made admissible; the PE checks what the descriptor shows (form, window, ranges, roles, consistency) | nothing new in the PE. **The inadmissible-region part of PA-U14 is then a normative guarantee of the issuer and system manager, subject to integrated verification, and is not a PE-enforced property** | if the guarantee is broken, the first L1 request is refused and the command faults after acceptance: the requirement was violated by the issuer, and the PE's behaviour stays safe |
| AD-3 both | AD-2 as the rule, AD-1 as a check | as AD-1 | the strongest; costs as AD-1 |

Under the approved authority partition "QUERY is system-side" as an AUTHORITY statement (who observes retirement in order to reuse); whether a read-only state observation by the PE at acceptance (AD-1) is compatible with it is put to the review. **Until a mechanism is chosen, PA-U14 is recorded as: MANDATORY requirement; enforcement point OPEN; under AD-2 it is an integrated-verification obligation, not a PE property.**

## 4. Unchanged by this revision

docs/196 PA-C4 r1, PA-C8, PA-R14 r1 (captured against source-dependent content; reference lifetimes); PA-A10 to PA-A12 (resource-constrained admission: retained by docs/203 item 5); RA-1 r1 to RA-9 r1 (the two-block, four-arena FULL baseline: retained, with its zero bandwidth margin and its unvalidated 512-cycle lead-time budget; no sustainable peak utilization and no measured latency tolerance is claimed). Every clause of docs/183 that docs/196 left standing.

## 5. Standing of clause texts

| clause | text in force as PROPOSAL |
|---|---|
| PA-U3 | r2 (this document); r1 (docs/196) and the original (docs/183) superseded |
| PA-O6 | r2 (this document) |
| docs/197 SH-7 | replaced by PA-U14, PA-U16, PA-U17, PA-U18 |
| new | PA-U14 to PA-U18 |
| open sub-decisions | the admissibility mechanism (AD-1 to AD-3); the form of the PE reports (PA-U15) |
| decided | docs/195 K-2: REFILL and DRAIN are system-side. docs/195 K-1: the proposed texts are amended (appended to docs/115, 128, 112, 129) |
