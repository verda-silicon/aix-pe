# 197. PE-2: PROPOSED command-interface amendment for shared authorization (fields and semantics; no encoding)

> Status: **PROPOSED AMENDMENT OF docs/115 section 3a, FOR JOINT REVIEW; DOCUMENTATION ONLY** (owner, docs/194 item 3). docs/115 is not edited. It gives fields and their meaning, as docs/115 does: **no descriptor encoding, field width, packing or ordering is fixed, and no hardware mechanism by which the PE tracks which regions are in use (a count, a set, a table search) is selected.** It follows the selected direction of docs/194 item 2 (system-side ACQUIRE, RELEASE, QUERY; PE-side authorized SEAL) and is written for reading K-2 (a) of docs/195 (the system manager also issues the data operations into regions it allocates); what changes under reading (b) is section 6. Clauses: docs/196. Nothing was run; no RTL exists.

## 1. The problem in docs/115 as written

| docs/115 section 3a | why it cannot express shared authorization |
|---|---|
| a SOURCE with `fetch` = 1: "the PE's system-operation issuer ACQUIREs the entry, issues a REFILL from `ext`, SEALs, then reads" | one ACQUIRE per descriptor. Two descriptors naming one entry (the A and B slices of a block; the slices of two blocks in one arena; a reference set riding with an operand) are two ACQUIREs: the second is refused INUSE (docs/191 section 5, G-1) |
| `release`: "the entry is RELEASEd after the last accepted command that names it has completed" | a release decision taken by the PE from one descriptor's flag; with several descriptors the flags can disagree, and the decision is now the system manager's |
| a DESTINATION: generation "not given; the PE's ACQUIRE returns the generation" | the PE no longer acquires |
| `export`: a DRAIN issued by the PE after the seal | a system-side data operation (docs/195 K-2) |

## 2. Principle

**Allocation is not part of a command.** A region exists, with its entry, range, generation, writer and readers, because the system manager acquired it. A command REFERENCES regions; each reference is a descriptor that is complete and checkable on its own. Any number of descriptors, in one command or in several, may reference one region (docs/196 PA-U4 r1).

## 3. The descriptors (replacing docs/115 section 3a in the proposal)

**3.1 REGION REFERENCE** (the authorization identity; part of every source, reference and destination descriptor)

| field | meaning |
|---|---|
| `entry` | the L1 region entry the manager acquired |
| `gen` | the generation the manager's ACQUIRE returned. ALWAYS given, for sources and for destinations. The PE presents it as its token and never derives one |

**3.2 SOURCE descriptor** (an operand slice or a reference set to be read)

| field | meaning |
|---|---|
| region reference | 3.1 |
| `lo`, `words` | the word range of THIS object inside the region; non-empty |
| `role` | A, B or REFERENCES: what the command takes the words to be. Checked against the command's use of the descriptor |

Removed against docs/115: `fetch`, `ext`, `release`. A source is always already sealed when the command is issued (SH-7).

**3.3 DESTINATION descriptor** (where the result goes)

| field | meaning |
|---|---|
| region reference | 3.1; the region is WRITING with the PE port as its writer |
| `lo`, `words` | the range this command's result occupies; disjoint from the range of every other unretired command writing the same region |
| `seal` | this command, at its successful completion, seals the region (the PE-side authorized SEAL). At most one unretired command per region carries it, the last in acceptance order (docs/196 PA-U4 r1 (b)). Without it the region is left open: more results follow, or the manager disposes of it |

Removed against docs/115: `export`, `release`, `ext`. Export of a sealed destination and its release are the system manager's, on the completion.

**3.4 Operand source of an EXECUTE** (unchanged in kind): a SOURCE descriptor (INLINE), a RESIDENT handle, or SAME. `ref_src`: a SOURCE descriptor with role REFERENCES, or a REFERENCES handle.

**3.5 PREPARE / RELEASE of a resident handle:** PREPARE takes a SOURCE descriptor as above. The handle's RELEASE is a PE command about the HANDLE (the PE forgets the binding, and a context pinned by it becomes reclaimable); it is not the L1 RELEASE of the region, which is the manager's and follows the handle's completion.

## 4. Semantics (proposed requirements on the interface)

| id | requirement |
|---|---|
| SH-1 | a descriptor names a region by (entry, generation) and an object by (range, role). The first is the AUTHORIZATION identity, the second with its product position is the LOGICAL identity (docs/196 PA-U11). Neither is derived from the other |
| SH-2 | every descriptor is validated independently at acceptance: range inside the configured window and overflow-safe; role admissible for the field it sits in; extent consistent with the command's shape (the A slice with m and k, the B slice with k and n, the reference set with m and n, the destination with m and n); no contradiction with another descriptor of the same command or with the product record. A failure REFUSES the command (BAD_SHAPE, WINDOW or a consistency code; codes not fixed) |
| SH-3 | bounds INSIDE THE REGION (the range lies inside the entry's `[lo, hi)`) and the generation are checked by the L1 on every request (docs/60 PM-1); the PE does not mirror the region table. A refusal there is a FAULT of the command (docs/196 PA-O3 r1) |
| SH-4 | two descriptors with the same region reference need not agree in anything else. Two descriptors naming the same ENTRY with DIFFERENT generations are never active together: the newer command waits until the older has retired (AUTH-8) |
| SH-5 | readers: any number of unretired commands may hold SOURCE descriptors into one region, with any ranges. Writers: DESTINATION descriptors of unretired commands into one region have pairwise disjoint ranges, checked at acceptance against every unretired writer of that region; an overlap REFUSES the newer command |
| SH-6 | the PE's authorization of a region lasts while any accepted, unretired command holds a descriptor into it. **The completion of a command ends its own descriptors only.** No PE action at a completion releases, seals (unless that command carries `seal`), invalidates for others, or reports the region as unused |
| SH-7 | **readiness is the issuer's guarantee:** a command is issued only when every SOURCE region it references is SEALED and every DESTINATION region it references is WRITING with the PE port as writer. The PE does not wait for a region to become ready: a request refused for state is a FAULT. (A wait would let an accepted product hold a partition for a resource the PE cannot see: docs/196 PA-A12) |
| SH-8 | **the completion is the retirement report** (docs/196 PA-O5 r1): when it is issued, nothing of that command remains outstanding on any region, its tokens are dropped, and no source-dependent context depends on it alone. The system manager may release a region when the completions of ALL commands referencing it have been seen and it will issue no further command referencing that generation |
| SH-9 | a descriptor's region reference is used only inside its command's authorization and is never retained by the PE beyond it, except as the identity of a source-dependent context while another accepted command continuously keeps the region authorized (docs/196 PA-C4 r1) |
| SH-10 | nothing in this interface lets the PE cause an ACQUIRE, a RELEASE or a QUERY |

## 5. What the amendment gives, by case

| case | expressed as |
|---|---|
| A and B slices of one block in one arena | one EXECUTE; `a_src` and `b_src` are two SOURCE descriptors with one region reference and disjoint ranges |
| two blocks per arena (the baseline of docs/196 section 6) | two EXECUTEs; four SOURCE descriptors with one region reference; the arena is authorized until the later EXECUTE retires |
| the reference set riding in the first arena | FIRST's `ref_src` is a SOURCE descriptor (role REFERENCES) with the first arena's region reference |
| several results in one destination | DESTINATION descriptors with one region reference and disjoint ranges; `seal` on the last |
| a resident operand | PREPARE with a SOURCE descriptor into a region the manager keeps sealed; later EXECUTEs name the handle |
| an operand the PE produced earlier | a SOURCE descriptor into the earlier destination's region, after its seal; it never shares a region with refilled data (different writer port) |
| a reused operand | `SAME`, or the same SOURCE descriptor again while its region is kept; no sharing with a block-local slice is required or assumed |

## 6. What changes under reading K-2 (b) (the PE may request data operations into regions the manager allocated)

Only this: a SOURCE descriptor could carry an optional request to refill its range from an external address before use, and a DESTINATION an optional request to drain it after the seal. The region reference, the manager's ACQUIRE and RELEASE, and SH-1 to SH-10 would be unchanged, except SH-7 (a source region would then be WRITING when the command is issued, and the SEAL of a system-written region would still be a system-side operation that must be ordered after the PE-requested refill). That coupling is why the proposal is written for (a).

## 7. Removed or moved, and where it goes

| docs/115 item | disposition in the proposal |
|---|---|
| `fetch`, `ext` | removed from the PE's descriptors; the refill is a system-side operation into the region before the command is issued |
| `release` | removed; the release decision is the system manager's (docs/196 PA-U3 r1 (d)) |
| `export` | removed; the drain is a system-side operation after the completion |
| completion codes `L1_REFUSED`, `TOKEN_STALE` | kept in meaning (a FAULT with the L1's code); names not fixed |
| CONFIGURE fields `xop_w_lim`, `xop_r_lim`, `xcr_lim` | no PE meaning under reading (a); they belong to the system-side endpoint's configuration |
| refusal code `WINDOW` | kept (SH-2) |
| the lifecycle of docs/115 section 5 | PREP no longer includes "operand and reference transfers issued" from the external side: it is DMA-IN from sealed regions and the context loads |

## 8. Not fixed, not established

Encodings, widths, the number of descriptors per command, how a region reference is packed, refusal and completion code names; how the PE determines that a region is still referenced; whether an explicit region-quiescent indication is added beside the completion (docs/195 K-7); reading K-2. No verification of any of SH-1 to SH-10 exists: they bind at Stage 7 (the sequencer names regions) and Stage 8 (docs/185 section 2, docs/192 section 4).
