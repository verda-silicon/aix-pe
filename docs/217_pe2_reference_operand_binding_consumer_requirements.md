# 217. PE-2: Reference–Operand Binding: three obligations and the PE-consumer side of the contract

> Status: **PROPOSED REQUIREMENT TEXT; DOCUMENTATION ONLY** (owner, docs/210 item 6). It refines docs/205 Part II (ROB-1 to ROB-8), which stands: the two meanings kept apart there (BINDING, BOUND) become THREE distinct obligations, and the PE-consumer side is specified item by item. **No universal exact-reference policy, no operand rescanning and no cryptographic identity mechanism is required or assumed. No metadata encoding, identity-field width or generation width is fixed. No RTL is modified.** Upstream guarantees are coordinated through PINNED architecture evidence: `aix-arch` `docs/61-tensor-reference-metadata-contract.md` as read at revision `b8954259` (a working producer specification, marked non-normative there; clauses MD-6, MD-7, MD-12, MD-13, MD-15, sections 10, 11 and 13). `aix-arch` was read with `git show` at that revision only and was not modified; its head has moved since and was not re-read. Nothing was run.

## 1. Three distinct obligations

| | obligation | statement | kind | who can establish it |
|---|---|---|---|---|
| **MV** | **mathematical validity** | every reference is at least the true maximum of what it bounds, in the data the job actually loads | a relation between numbers | **the PE, completely, per block, at the launch check** (docs/205 ROB-4). Also owed by the producer, so that a valid set is not refused |
| **AV-R** | **association validity** | the reference set is THE set produced for the operand the product consumes: same tensor, same written state (version), same axis, covering the product's rows, columns and K range, by its recorded rule | a relation between two objects' identities | the producer and issuer; **the PE only as far as identity is made visible to it** (section 3) |
| **LV** | **lifetime validity** | from acceptance until the product retires, the association does not cease to hold: the operand state consumed is not rewritten, released or reused; the reference set in use does not change; nothing bound to an earlier allocation is taken for a later one | a relation over time | the system manager for the regions (docs/205 RQ-5, docs/216); **the PE for its captured state** (section 4) |

They are independent. MV can hold for a set that fails AV-R (a valid bound made for other data: the product is numerically valid and is not the product the record predicts). AV-R can hold at acceptance and LV fail later (the operand region is refilled under a live product). MV and LV can hold with AV-R false from the start. **No one of them is evidence for another, in the contract, in any report and in verification.** (docs/205 used BINDING for AV-R and LV together; from here on they are separate.)

## 2. The items the owner listed, by obligation and by party

| item | what must be true | PE consumer | upstream (pinned evidence) | open |
|---|---|---|---|---|
| **operand identity** | the operands the commands name and the reference set name the same tensor | compares every identity value the approved contract places in the command for operands and reference set, between them and with the product record; refusal on a visible contradiction (RC-A1) | producer and issuer: MD-6 (a vector is identified by tensor, generation, axis, index range, K range, rule); MD-7 (bound to the tensor, not to a product or tile) | **`aix-arch` defines neither a tensor identity nor a generation (docs/61 MD-6, open point O-1). Whether any identity value is carried in the command is the architecture's decision (section 11 there: descriptor-carried, region generation, or registry)** |
| **version** | the set was made for the written state consumed | compares a version or state value if one is carried (RC-A1); otherwise nothing is visible | MD-12 (created with the generation it describes), MD-13 (immutable; any write makes a new generation and kills the old vector), section 10 (staleness impossible or detectable) | the mechanism. **A region generation is a detector of some mismatches, not the version:** under the arena baseline one product-wide set faces many arena generations (docs/206 AL-8) |
| **shape** | the set has exactly m row and n column references for the product's (m, n) | reference descriptor extent equals m + n (acceptance); the reference configuration is complete for exactly (m, n), per index (docs/218 section 4); a START with another (m, n) is not launched (RC-S1) | producer: index ranges of MD-6 | none on the PE side |
| **reference coverage** | the set bounds the data over the K range the product consumes, for every row and column of every block | MV at every block's launch check for that block's data (RC-M1); the same set for every block; a block is never launched under a set that was not checked against it | producer: K range of MD-6; MD-15 for appended tensors (a kept maximum stays valid, with slack) | coverage of K ranges the product does not load is not checked and not needed; a set covering MORE than the product is acceptable (slack), one covering less is an MV failure when the uncovered data is larger |
| **captured state** | what the PE captured stays what it is | written once per product, immutable from commit to retirement, discarded at retirement, never reused for another product, never revalidated or altered by a later event at the delivery region (RC-L1, RC-L2) | none needed for the captured copy itself | none on the PE side |
| **arena reuse** | an arena refilled for a later block is not taken for the earlier one, and the product's set is still the right one for the later block | every L1 read is checked by the L1 under the named generation; a block's commands name their own arena instance; the product record ties block index to the product, not to an arena (RC-L3). The PE does not infer association from an arena generation | system manager: operand regions of blocks not yet consumed stay stable; an arena's identity is not reused while a command naming the old identity can still run (docs/205 ROB-3; docs/216 S-ID) | **OPEN: AL-8.** One reference set, many arena generations: nothing visible to the PE ties a refill to the tensor state the set was made for |
| **late invalidation** | if the association or the operand state is found invalid after acceptance, the product must not complete as valid | on an invalidation it is told of, or a contradiction it detects, before the product retires: the product FAULTS, exposes no result (NUM-V), and reports FAULT with the product identity (RC-L4). After retirement the PE holds nothing and does nothing | architecture: docs/61 section 13 (product invalidation, late violation detection, completion status, retry responsibility) | **who can invalidate, by what indication, and until when, is not defined.** An invalidation after the PE's retirement is the upstream parties' to handle (retry responsibility, docs/61 13.5) |

## 3. PE-consumer clauses

| id | obligation | class | clause |
|---|---|---|---|
| **RC-M1** | MV | V | before a block is launched, every row and column reference the block uses is compared with the block's maxima of the data actually loaded; a reference below its maximum means the block is NOT launched and the product faults. No substitution, saturation or repair (docs/205 ROB-4; ENG-V5) |
| **RC-M2** | MV | V | MV is checked on the data loaded, by the comparison the load already performs. **The PE does not rescan operands and does not read operand data it would not otherwise read in order to validate references** |
| **RC-A1** | AV-R | V | everything the approved contract makes VISIBLE about association is validated and nothing visible is ignored: presence of a set for a product that needs one; the reference descriptor's role, extent and admissibility (docs/215); equality of every identity or version value carried for operands and for the set; consistency for a shared operand (both partitions' column references from the one named source). A contradiction is a refusal at acceptance, or a fault where the value is only at hand later |
| **RC-A2** | AV-R | record | **the PE cannot establish association beyond RC-A1.** If no identity value is carried, RC-A1 reduces to structural consistency and association is entirely an upstream guarantee (docs/205 ROB-7). The PE never reports association as validated beyond what it compared |
| **RC-A3** | AV-R | V | the PE draws NO association conclusion from MV passing, from a region generation matching, or from readiness of the delivery region. None of them is the binding |
| **RC-S1** | shape | V | exactly (m, n) references, per index, committed, for the partition and mode (docs/218 section 4, RC-1, RC-2) |
| **RC-L1** | LV | V | captured reference state is immutable from commit to the product's retirement and protected against every write, clear and reconfiguration for that time (docs/218 RC-3) |
| **RC-L2** | LV | V | captured state is bound to one product: discarded at retirement, abort, fault and reset; never carried to another product, also when the next product's set would be identical |
| **RC-L3** | LV | V | every block of a product is tied to the product by the product record (identity, block index, declared total, destination), which is the same on every block; operand reads are issued only under the instance the block's command names; an L1 refusal is a fault |
| **RC-L4** | LV | V | an invalidation received, or a contradiction detected, before retirement ends the product as FAULT with no result exposed; the PE never completes a product as valid after having been told its operand or reference state is invalid |
| **RC-L5** | LV | record | **what the PE cannot see:** a rewrite or reuse of an operand region between two of its reads that the L1 does not refuse (a recurrence of the identity value, docs/216 S-ID); a reference set whose tensor state was superseded before delivery. These are carried by the system manager and the issuer alone |
| **RC-X1** | all | V | the PE requires no exactness: a constructed, coarsened or kept reference with slack satisfies all three obligations if it bounds the data (MV) and was produced for that operand state by its recorded rule (AV-R). Slack is a numerical-quality matter (docs/183 PA-Q1 to PA-Q4), never a validity or binding condition |
| **RC-X2** | all | V | no cryptographic or content-derived identity is computed, carried or checked by the PE. Identity, where carried, is a value the upstream parties assign and the PE compares for equality |

## 4. Upstream guarantees the consumer side depends on (unchanged owners; docs/205 ROB-1 to ROB-3)

| guarantee | owner | pinned basis | standing |
|---|---|---|---|
| a reference set is produced for exactly one written state, by a recorded rule, immutable, dead on any write to what it bounds | reference producer | docs/61 MD-12, MD-13, section 10 at `b8954259` | working specification, non-normative; **no producer exists** |
| the commands of one product name sets and operand sources of the same tensor state, covering the product; the same set for every block; never a superseded set | issuer | docs/61 MD-6, MD-7, section 11 alternative D | **no issuer exists; mechanism not selected** |
| operand state under a live product, and delivered reference data until captured, are not rewritten, released or reused; a reference region and its operand regions were filled from the same state | system manager | docs/205 RQ-5, ROB-3; docs/216 | **OPEN; integrated verification** |
| tensor identity and generation defined at architecture level | architecture owner | docs/61 MD-6, open point O-1 | **undefined in `aix-arch` at the pinned revision** |

## 5. Verification and standing

| | |
|---|---|
| Stage 3 (isolated engine) | RC-M1, RC-M2, RC-S1, RC-L1, RC-L2 for one job |
| Stage 4 | RC-M1 and RC-L1 to RC-L3 across the blocks of a product |
| Stage 7 | RC-A1, RC-A3, RC-L4 against a command-level model |
| integrated (Stage 8, with producer and system manager) | the guarantees of section 4; AL-8 |
| consumer side | specified; no RTL |
| upstream | **OPEN. The producer contract remains a confirmed gate before integrated Architecture B implementation, and IO-G before Stage 7** (docs/205 ROB-8) |
| not frozen | metadata encodings, identity and version fields and their widths, the binding mechanism, the invalidation indication, any slack policy |
