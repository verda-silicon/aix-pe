# 205. PE-2: region quiescence and RELEASE safety; Reference–Operand Binding (mandatory requirements, proposed text)

> Status: **MANDATORY CONTRACT REQUIREMENTS BY THE OWNER'S DECISION (docs/203 items 2 and 4); PROPOSED TEXT FOR CLAUSE REVIEW; DOCUMENTATION ONLY.** The owner approved explicit region-quiescence semantics and added a Reference–Operand Binding requirement, both mandatory. This document gives their text. **No dedicated hardware signal, status encoding, identity-field width or metadata encoding is fixed; no generation width is selected; no RTL is modified; the approved L1 ownership contract (docs/60 revision 5) is unchanged.** Nothing here claims that generation checks prevent stale-reference aliasing, and nothing here is established by verification: every requirement carries its owner and its obligation. Parties as in docs/195 section 1. Nothing was run.

## Part I. Region quiescence and RELEASE safety

### 1. Four different things

| term | definition | who knows it | what it does NOT imply |
|---|---|---|---|
| **command completion** | the PE issues the one completion record of an accepted command (DONE, ERROR or ABORTED) | the PE; the issuer on receipt | that the regions the command named are unused: other accepted commands may name them, and commands not yet issued may be planned to |
| **local-context retirement** | nothing that came from a region under a given command remains in PE-local state in a form that depends on the region: no outstanding request, no token, no queued descriptor, no L0 transfer in flight, no source-dependent operand context (docs/196 PA-C4 r1). Captured content bound to a running or accepted job is not such a dependence | the PE | that the product is finished (a captured operand may still be in use; the accumulators hold the product); that other commands have retired |
| **transaction retirement** | the logical unit the region served has ended: the product has retired (docs/183 PA-P5), or, above the PE, the band, the reduction or the unit the system admitted | the PE for its product; the system manager and the transaction endpoint for anything wider | that every port is idle on the region |
| **region quiescence** | for one region generation: (a) every PE command that names it has reached local-context retirement; (b) no command that names it is issued, queued toward the PE or planned; (c) no data operation of the system side on it is outstanding (no REFILL or DRAIN in flight, no response pending); (d) no other reader or writer port has a request on it outstanding or a consumer that has not yet asked; (e) every transaction for which the region's content is still needed, including for a retry or a re-load, has retired or has given the content up | **only the system manager can know all of it**: (a) from the PE's reports, (b) and (e) from its own plan, (c) from the endpoint, (d) from the other ports | nothing further: it is the condition for RELEASE and for reuse of identity |

Order, for one region generation: command completions (one per command) -> local-context retirement of the last naming command -> transaction retirement where the content is tied to a transaction -> region quiescence -> RELEASE -> retirement at the L1 (RETIRING) -> FREE observed -> the entry, the range and, later, the same generation VALUE may be used again.

### 2. Requirements

| id | class | requirement | owner |
|---|---|---|---|
| **RQ-1** | V | the four terms of section 1 are distinct in the contract, in every report and in verification. No party treats one as another | all |
| **RQ-2** | V | **the PE's completion is a truthful local-retirement report for that command** (docs/196 PA-O5 r1): when it is issued, condition (a) holds for that command and every region it named. The PE reports nothing stronger: it does not report region quiescence, which it cannot know | PE controller |
| **RQ-3** | V + G | **a PE reset is not region quiescence, and establishes no retirement.** After a PE reset the pre-reset commands produce no completion; the system manager must not count them as retired until RQ-4's condition and its own bookkeeping say so | PE controller (issues nothing for pre-reset state); system manager |
| **RQ-4** | V + G | **completion of the PE port's flush handshake is not region quiescence.** It establishes exactly: nothing of the PE port is outstanding at the L1 any more. It says nothing about conditions (b) to (e), and nothing about other ports. It is NECESSARY, after a PE reset or flush, before condition (a) can be taken as holding for the void commands | system manager |
| **RQ-5** | **G, NORMATIVE** (owner: system manager) | **RELEASE of a region generation, and any reuse of its entry, its range or its identity (entry, generation value), is issued only when the region is quiescent (section 1 (a) to (e)) and, for reuse, only after the entry has been observed FREE.** A RELEASE decision does not bypass an outstanding consumer or an unretired transaction. Abort is not a means of reaching quiescence for healthy work | system manager |
| **RQ-6** | record | **the existing L1 does not enforce the complete safe-RELEASE condition.** It enforces: an accepted request keeps its permission until it ends (PM-6); a RETIRING range is not reused while any request is outstanding or a port is flushing (AQ-5). It does NOT enforce (b), (e), or the part of (d) that concerns consumers who have not yet issued a request: "RELEASE ... never refused for outstanding work" (AQ-4) is the approved behaviour. A RELEASE issued too early is accepted by the L1 | L1 ownership controller (as approved; unchanged) |
| **RQ-7** | G | after a PE reset, FLUSH or fault, cleanup is the system manager's: it decides per region (keep a sealed source; release a destination left WRITING, which can never be sealed), from its own records, and applies RQ-5 before each RELEASE (docs/195 section 4) | system manager |
| **RQ-8** | V | what the PE does when RQ-5 is broken: a request under a released generation is refused by the L1 and the command FAULTS after acceptance (docs/204 PA-U16); the PE never retries and never treats the region as its own. **This protection ends when the generation value recurs:** the same request is then accepted against other data. Generation checks alone therefore do not prevent stale aliasing, and no clause relies on them for that | PE controller; L1 ownership controller |
| **RQ-9** | verification | **RQ-5 is subject to INTEGRATED verification** at the PE / system-manager boundary (Stage 8: the system-manager model and the PE top; docs/129 amendment). Until it is established it is an OPEN obligation, and every statement that depends on safe release or safe reuse is conditional on it | verification; system manager's owner |
| **RQ-10** | decision rule | **if RQ-5 cannot be established for the system manager that is actually built,** the obligation stays OPEN and the review must decide whether additional ENFORCEMENT is necessary. Candidates, none proposed now, each a change of an approved contract or new RTL: (i) the L1 refusing RELEASE while a holder has declared an interest (a hold count per region); (ii) an explicit quiescence acknowledgement from the PE without which the manager's RELEASE is not issued (a protocol rule, checkable at the boundary); (iii) identity that cannot recur within the lifetime of any holder (a wider or non-wrapping generation, or an epoch), which bounds the damage of a violation and does not prevent it | joint |

### 3. What is and is not claimed

| | |
|---|---|
| claimed | the four terms are defined; the PE's obligations (RQ-2, RQ-3 first half, RQ-8) are local and verifiable at Stage 7 |
| NOT claimed | that any system manager satisfies RQ-5; that the L1 makes an unsafe RELEASE impossible; that a generation check prevents stale-reference aliasing; that region quiescence is observable by the PE; any bound on the time from quiescence to FREE (docs/60 DP-3, DP-5) |
| form | no dedicated signal or encoding is fixed for any report or acknowledgement |

## Part II. Reference–Operand Binding (ROB)

### 4. The requirement

> **A reference set must correspond to the actual operand state consumed by the accepted product.**

"Correspond" has two separate meanings, which the contract keeps apart:

| | meaning | kind | checked by |
|---|---|---|---|
| **BINDING (identity and lifetime)** | the reference set was produced FOR the written state of the operand elements the product actually consumes: same tensor, same written state, the rows and columns and the K range the product covers; and that state does not change while the product is live | validity of the PAIRING. Mandatory | partly visible to the PE (section 6); otherwise an upstream guarantee |
| **BOUND (mathematical validity)** | every reference is at least the true maximum of what it bounds in the data delivered | mandatory numerical validity (docs/183 PA-R4) | **the PE, completely, per block** (the launch check) |
| quality | how close a valid reference is to the true maximum (slack); whether references are exact or constructed | numerical-QUALITY objective (docs/183 PA-Q1 to PA-Q4); never a binding or validity condition | reported; decided by the architecture |

The two mandatory meanings are independent. A reference set can satisfy BOUND for data it was not made for: the product is then numerically valid and not the product the record predicts (docs/183 PA-R8 (b)). **BINDING exists to exclude that case; BOUND cannot.** No universal exact-reference policy is required: a constructed or coarsened reference with slack satisfies ROB as long as it was produced for that operand state by its recorded rule.

### 5. Guarantees and enforcement, by party

| id | party | guarantee owed (G) or enforcement performed (V) |
|---|---|---|
| **ROB-1** | reference producer | (G) a reference set is produced for exactly one written state of the elements it bounds, by a recorded rule, and is immutable; a write to those elements makes it dead; it is delivered with enough identity for the issuer to bind it (the architecture's mechanism; `aix-arch` docs/61 MD-6, MD-12, MD-13, section 10) |
| **ROB-2** | issuer | (G) the commands of one product name reference sets and operand sources that belong to the same tensor state and cover the product's rows, columns and K range; the same set for every block; the same binding for both halves of a product that share an operand (IO-S). It never names a set whose state has been superseded |
| **ROB-3** | system manager | (G) the operand state a live product consumes, and the delivered reference data until it has been captured, are not rewritten, released or reused under the product: the operand regions of blocks not yet consumed stay stable, by RQ-5; a region's identity is not reused while a command naming the old identity can still run. The manager also owns that a reference region and the operand regions it is bound to were filled from the same state |
| **ROB-4** | PE consumer | (V) BOUND at every block, before launch, for every row and column of the block (ENG-V5); an invalid product never completes successfully and exposes nothing (NUM-V) |
| **ROB-5** | PE consumer | (V) the captured reference set is written once per product, is stable for the product, is discarded at its retirement and is never reused for another product; it is PE-local state and no later event at its delivery region revalidates or changes it (docs/196 PA-R14 r1) |
| **ROB-6** | PE consumer | (V) **what the PE validates of the BINDING: everything the command and PE-local state make visible, and nothing is ignored** (section 6). A visible contradiction is a refusal at acceptance or a fault after it |
| **ROB-7** | all | (record) **what the PE cannot validate:** that a reference set which passes ROB-4 and ROB-6 was really made for the operand state delivered. That part of BINDING is carried by ROB-1 to ROB-3 alone |
| **ROB-8** | verification | ROB-4, ROB-5: Stage 3 (one job) and Stage 4 (across blocks). ROB-6: Stage 7. **ROB-1 to ROB-3: INTEGRATED verification with the producer and the system manager; the producer contract is a confirmed gate before integrated Architecture B implementation, and IO-G before Stage 7.** Until then the BINDING is an OPEN obligation |

### 6. The visible information the PE must validate (what, not how; no field or width is fixed)

| visible item | validated when | failure |
|---|---|---|
| a reference set is present for a multi-block product | acceptance of FIRST | refusal |
| the reference source descriptor: role, extent equal to the product's m + n references, range inside window and region, admissible region (docs/204 PA-U14) | acceptance | refusal |
| the product identity, block index, declared total and destination are the same on every block of the product | acceptance of each block | refusal |
| every binding or identity value the approved contract places in the command for the operands and for the reference set agrees between them and with the product record (for example a tensor-state value carried by both; a region reference where the reference set rides in an operand region) | acceptance; and at consumption where the value is only then at hand | refusal, or fault |
| the L1's answer to each read: token, state, bounds | at each request | fault |
| legal reference values, and completeness of the set for the job's rows and columns | at the reference-configuration boundary (docs/207) | invalid metadata: the product is not launched |
| BOUND | at each block's launch check | fault of the product |
| consistency for a shared operand: both partitions' column references come from the one named source | at acceptance of the sharing commands | refusal |

**Whether the contract places an explicit binding value in the command (so that the fourth row has something to compare) is the architecture's decision** (`aix-arch` docs/61 section 11: descriptor-carried binding, region generation as a detection layer, or a registry). ROB-6 requires only that whatever is placed there is compared. A region generation, where it is used, is a DETECTOR of some mismatches inside its range and is never the binding: under the arena baseline an arena generation identifies one refill, and one product-wide reference set faces many arena generations (docs/199 AL-8).

### 7. Standing

| | |
|---|---|
| requirement | MANDATORY (owner) |
| PE-side enforcement (ROB-4, ROB-5, ROB-6) | specified; no RTL; Stages 3, 4, 7 |
| upstream guarantees (ROB-1, ROB-2, ROB-3) | **no producer, issuer or system manager exists; no mechanism is selected; OPEN** |
| aliasing path AL-8 (docs/206) | OPEN until ROB-1 to ROB-3 are established and verified |
| not frozen | identity-field widths, metadata encodings, the generation width, the binding mechanism, any slack policy |
