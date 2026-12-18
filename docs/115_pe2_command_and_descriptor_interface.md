# 115. PE-2 P4: command and descriptor interface (PE2-IF-CMD)

> Status: P4 SPECIFICATION, PROPOSED. Fields and lifecycle semantics; NOT an encoding, not an instruction decoder, not the global command processor
> (owner, docs/111 item 7). Field sizes are given as parameters. Builds on docs/109 (semantic classes, lowering), which stays valid except where this
> document is more exact. The accumulation fields are CONDITIONAL on docs/116.

## 1. Channels

| channel | direction | handshake | content |
|---|---|---|---|
| CMD | into the PE | valid / ready; a command is ACCEPTED or REFUSED in the cycle of the handshake's answer (`cmd_ok`, `cmd_code`) | one command descriptor |
| CPL | out of the PE | valid / ready; never dropped, never reordered against the completion order rule of section 5 | one completion record per accepted command |
| STATUS | out, level | none | table occupancy, live product per partition, sticky error summary |

The PE holds at most NCMD accepted, uncompleted commands (the command table); CMD is not ready when the table is full. Parameters: NCMD (proposal: 8),
IDW (command identifier bits, >= log2 NCMD + 1), PIDW (product identifier), ND (local dependencies per command, proposal: 2), NRES (resident operand
handles, proposal: 4).

## 2. Common header (every command)

| field | meaning |
|---|---|
| `kind` | CONFIGURE, PREPARE, RELEASE, EXECUTE, CONTROL |
| `cmd_id` | chosen by the issuer; unique among the accepted, uncompleted commands (a duplicate is refused) |
| `dep[ND]`, `dep_valid[ND]` | local dependencies: `cmd_id`s of commands of THIS PE that must have completed with DONE first. A dependency that is not in the table is taken as completed (the issuer may only name commands it has not yet seen complete, or completed ones). A dependency that completes otherwise than DONE aborts the dependent command |

## 3. Command kinds and their fields

**CONFIGURE** (accepted only when the command table is otherwise empty and no product is live):

| field | meaning |
|---|---|
| `mode` | FULL or SPLIT default for following executions |
| `l1_window` | the PE port's L1 window (base, limit), as the valid-configuration rule of docs/60 requires |
| `xop_w_lim`, `xop_r_lim`, `xcr_lim` | runtime limits of outstanding external operations per direction and of credits; each at most its static capacity (docs/112 section 8); a larger value is refused |
| `k_product_lim` | optional runtime limit of the product length, at most KPRODUCT_MAX |

**PREPARE** (operand residency that outlives one execution) / **RELEASE**:

| field | meaning |
|---|---|
| `handle` | resident handle 0 .. NRES-1 the operand will be known by |
| `role` | A (rows x k), B (k x columns), or REFERENCES (the product references of docs/113) |
| `src` | a SOURCE descriptor (section 3a) |
| `shape` | rows, k (A); k, columns (B); m, n (REFERENCES) |
| `place` | L0 (kept in an L0 slot, loaded into an operand context when used) or CONTEXT (kept loaded in an operand context: that context is then not available for turnover) |
| RELEASE: `handle` | the handle is free again when no accepted command names it; RELEASE completes then |

**EXECUTE** (one tile job or one K-block):

| field | meaning | required when |
|---|---|---|
| `part` | partition (0 in FULL; 0 or 1 in SPLIT) and the mode this job needs | always |
| `m`, `k`, `n` | shape of this job; k <= KMAX | always |
| `kpos` | SINGLE, FIRST, CONT, LAST | always |
| `prod_id` | identity of the logical product | kpos != SINGLE |
| `blk_idx` | index of this K-block in the product, 0 for FIRST, increasing by one | kpos != SINGLE |
| `k_total` | the product's inner dimension K (sum of its blocks' k) | FIRST |
| `a_src`, `b_src` | each: INLINE source (a SOURCE descriptor, section 3a) to be transferred for this job, or RESIDENT handle, or SAME (the operand context the previous job of this partition used: operand residency without a handle) | always |
| `ref_src` | the product references: a SOURCE descriptor of two words (row references, column references) or a REFERENCES handle | FIRST; optional for SINGLE; forbidden otherwise |
| `dst` | destination of the result: a DESTINATION descriptor (section 3a); the PE's issuer acquires it before the first block starts and the PE port is its writer | SINGLE, FIRST |
| `seal` | at completion of the product: SEAL the destination region, or leave it open (more results follow into it) | SINGLE, FIRST |
| `fmt` | result format: binary32 (the only one PE-2 has) | SINGLE, FIRST |

**3a. SOURCE and DESTINATION descriptors** (used by PREPARE and EXECUTE). The L1 placement (which region entry, which range) is decided upstream (the
residency plan is not the PE's); the PE issues the operations that realize it (PE2-R-OWN).

| field | meaning |
|---|---|
| `l1_entry`, `l1_lo`, `l1_words` | the L1 region entry and word range the data occupies (source) or will occupy (destination); inside the configured window |
| `gen` | SOURCE with `fetch` = 0: the generation (token) the data was sealed under, by whoever wrote it; the PE reads with that token and a stale one is refused by the L1. With `fetch` = 1 and for a DESTINATION: not given; the PE's ACQUIRE returns the generation |
| `fetch` | SOURCE only. 1: the data is not in the L1: the PE's system-operation issuer ACQUIREs the entry, issues a REFILL from `ext`, SEALs, then reads; 0: the region is already sealed under `gen` (a previous result of this PE, or data placed by an earlier command) |
| `ext` | external address or handle and length, passed uninterpreted to the external service (present when `fetch`, and for a DESTINATION with `export`) |
| `export` | DESTINATION only. After the seal a DRAIN of the region to `ext` is issued; the command completes when the drain is answered |
| `release` | the entry is RELEASEd after the last accepted command that names it has completed (SOURCE), or after the drain (DESTINATION with `export`) |

**CONTROL**:

| `op` | fields | meaning |
|---|---|---|
| ABANDON | `prod_id` | discard the live product (docs/114 section 5); its uncompleted blocks complete ABORTED; its destination is not sealed |
| FLUSH | - | abort every accepted command and the live products; completes after all of them have completed; reset-equivalent for PE-local state, with completions |
| SYNC | - | completes when every command accepted before it has completed (a barrier for the issuer) |

## 4. Acceptance: refusal codes (a refused command has no effect and no completion)

`TABLE_FULL` is expressed by not-ready, never by refusal. Refusals: DUP_ID; BAD_SHAPE (m, k, n out of the built range, k > KMAX); BAD_MODE (partition
1 in FULL, or a mode change while a product is live); K_PRODUCT (k_total above the limit); PRODUCT_ORDER (CONT or LAST without an accepted live product
of that `prod_id` in that partition; `blk_idx` not the successor; FIRST or SINGLE while a product is accepted and unfinished in the partition; the
blocks' k would exceed `k_total`, or LAST leaves it unreached); NO_REFERENCES (FIRST of a multi-block product without `ref_src`); BAD_HANDLE (unknown,
wrong role or shape, being released); WINDOW (a source or destination outside the configured L1 window); NOT_IDLE (CONFIGURE while busy); LIMIT
(a runtime limit above the static capacity). Token and ownership errors are NOT acceptance errors: they are found when the L1 refuses the request and
are reported in the completion (the PE does not mirror the region table).

## 5. Lifecycle and completion

```
EXECUTE:  ACCEPTED -> WAIT_DEP -> PREP (contexts reserved; operand and reference transfers issued and finished)
                   -> ISSUED (the engine accepted `start`) -> RUNNING
                   -> non-final block:  BLOCK_DONE                                        -> COMPLETE(DONE)
                   -> SINGLE / LAST:    DRAINING -> COMMITTED (rows written to the L0)
                                        -> READ_OUT (DMA-OUT into the L1) -> [SEAL]       -> COMPLETE(DONE)
          any state -> ABORTING (outstanding transfers accounted for)                     -> COMPLETE(ABORTED | ERROR)
```

**Completion record:** `cmd_id`; `status` DONE, ABORTED (cause: ABANDON, FLUSH, DEPENDENCY, PRODUCT_ERROR), ERROR (code:
L1_REFUSED with the L1's code, TOKEN_STALE, METADATA_INVALID, EXTERNAL_ABORT); `prod_id`; flags: REFERENCE_INEXACT (LAST only), special values seen
(LAST / SINGLE; from the engine's flags, informational); result length (LAST / SINGLE).

**Rules.**
- L-1 Exactly one completion per accepted command; none for a refused one.
- L-2 Commands of one partition are executed in acceptance order (in-order tile sequencing, docs/111 item 8); their completions appear in that order.
  Completions of different partitions and of PREPARE / RELEASE / CONTROL are ordered only by dependencies.
- L-3 A non-final block completes DONE when its last term has left the array (`blk_done`): its operands are then released; DONE of a non-final block
  says nothing about the product's result.
- L-4 The product's result exists only with LAST's DONE: destination written, and sealed if `seal`. No reader is admitted to it earlier (docs/60).
- L-5 A product in error or abandoned: every accepted block of it completes (ERROR for the block that found the error, ABORTED for the others); the
  destination is left unsealed and is its manager's to release; no partial result is defined.
- L-6 **Waiting and pause / resume of the same product:** nothing bounds the time between the completion of one block and the acceptance of the next;
  the product stays live, the partition stays occupied, and only blocks of that product (or ABANDON / FLUSH) are accepted for that partition.
- L-7 **Reset:** PE-local state is cleared without completions; the issuer learns of it from the reset itself (as for the L1, docs/39). After reset the
  command table is empty and no product is live.
- L-8 Synchronization across PEs is not in this interface: the global processor releases a command to the PE when its cross-PE conditions hold, and
  uses completions as its events (docs/109 section 4).

## 6. The sequencer's guarantees as a descriptor issuer

The sequencer issues: engine starts and operand-buffer loads; DMA-IN descriptors (L1 to L0); writeback slots; DMA-OUT (read-out) descriptors (L0 to
L1); ownership operations it is entitled to (SEAL of a destination it writes). **All of the following are PROPOSED design obligations of an RTL that
does not exist. None is proved, checked or simulated.** Column "relation to established results" says what already exists on the other side.

| id | guarantee (proposed) | serves | relation to established results |
|---|---|---|---|
| S-G1 | a transfer descriptor is issued at most once and with an identifier that no outstanding descriptor of that engine carries | C1, C2 | the read-out guard's invariant ASSUMES this of its environment (assumption M-engine, docs/88): today satisfied by the harness, bounded evidence only |
| S-G2 | a descriptor is issued only inside the configured window, for a region and token the command named; a read-out only for a destination the PE holds as writer | PE2-R-04 | the L1 refuses violations (docs/60 properties PROVED for the L1 side: the refusal is safe; that the PE never provokes it is new) |
| S-G3 | the number of outstanding descriptors per engine never exceeds that engine's queue; the sequencer does not rely on refusal | C1, PE2-R-06 | none |
| S-G4 | read-out descriptors are issued in the order in which their rows are committed to the L0, and DMA-IN descriptors in the order their tiles are executed; the sequencer never depends on reordering by an engine | **C1** (stream order and completion order) | C1 itself is BOUNDED evidence (depth 16); S-G4 is the issuer's half of what an inductive C1 needs |
| S-G5 | a completion is consumed only for a descriptor that is outstanding, exactly once; the sequencer's table of outstanding descriptors and the engine's agree (same set, same order) | **C2** (assumption A3), **C3** | A3 is guaranteed only bounded; the table is the state C1's proposed invariant is written over |
| S-G6 | a read-out is issued only after its rows are committed to the L0; an L0 slot is overwritten only after the last accepted job reading it has finished; a destination is sealed only after its last read-out completed | **C3**, PE2-R-04 | the L1 write channel's commit properties are inductive (stage a); the L0 half is new |
| S-G7 | the engine is offered only starts it will accept in the product order: FIRST / SINGLE only with no live product in the partition, CONT / LAST only for the live one, references written before FIRST, `ksum` within the limit | ENG-V3, ENG-V7 | none |
| S-G8 | on ABANDON, FLUSH or an error every outstanding descriptor and every accepted command is accounted for exactly once before anything new is issued for the affected partition | PE2-R-02, PE2-R-08 | the same kind of obligation as OB-8 (NOT ESTABLISHED) |
| S-G9 | no operand context is loaded while a job that reads it is in flight (`a_use` / `b_use`), and no job is started before its contexts are completely loaded | PE2-R-03 | the engine reports use; the harness respects it today |

C1 to C3 stay open obligations with their confirmed deadline (before integrated RTL implementation). S-G1, S-G3, S-G4, S-G5 are the issuer-side
statements they need; writing them here does not change the status of C1 to C3.

## AMENDMENT by the owner's decision docs/203 item 1 (2026-12-17): system-operation authority. It governs over the text above where they differ; the text above is preserved as written

> PROPOSED text, as the whole document is: nothing here is an approved contract, and no RTL exists or is modified. The owner approved system-side allocation and release authority; REFILL and DRAIN are system-side operations as well; **the PE does not own an independent system-operation issuer.** The PE may REPORT demand, readiness, consumption completion and local retirement. Clause text: docs/204; interface: docs/197 as revised by docs/204; quiescence and binding requirements: docs/205.

| above | superseded by |
|---|---|
| section 3, EXECUTE, field `dst`: "the PE's issuer acquires it before the first block starts" | the SYSTEM MANAGER acquires the destination, with the PE port as its writer, before the command is issued; the descriptor carries the region reference (entry, generation). The PE port remains its writer and performs the authorized SEAL |
| section 3a, field `gen`: "With `fetch` = 1 and for a DESTINATION: not given; the PE's ACQUIRE returns the generation" | the generation is ALWAYS given, for sources and destinations (docs/197 section 3.1) |
| section 3a, field `fetch` ("the PE's system-operation issuer ACQUIREs the entry, issues a REFILL from `ext`, SEALs, then reads") and field `ext` | REMOVED from the PE's descriptors. ACQUIRE, REFILL and the SEAL of a system-written region are system-side operations performed before the command is issued; a source is sealed when the command names it |
| section 3a, field `export` ("a DRAIN of the region to `ext` is issued") | REMOVED. DRAIN is a system-side operation after the PE's completion |
| section 3a, field `release` ("the entry is RELEASEd after the last accepted command that names it has completed") | REMOVED. RELEASE is the system manager's decision and depends on region quiescence (docs/205), not on a descriptor flag |
| section 3, CONFIGURE: `xop_w_lim`, `xop_r_lim`, `xcr_lim` | no PE meaning: they configure the system-side endpoint |
| section 3, PREPARE / RELEASE of a handle | the handle's RELEASE is a PE command about the HANDLE; it is not the L1 RELEASE of the region |
| section 4: "Token and ownership errors are NOT acceptance errors: they are found when the L1 refuses the request and are reported in the completion" | REVISED by docs/203 item 3: **a command naming an unsealed or otherwise inadmissible region must not be successfully accepted** (docs/204 PA-U14). What can be established at acceptance refuses the command; what changes only after acceptance is a post-acceptance FAULT. The PE still does not mirror the region table; how admissibility is established at acceptance is not fixed (docs/204 section 3) |
| section 5, lifecycle: "PREP (contexts reserved; operand and reference transfers issued and finished)" | PREP is the DMA-IN from sealed regions and the context loads; no external transfer is issued by the PE |
| section 5, L-5: the destination "is left unsealed and is its manager's to release" | the manager is the system manager; its RELEASE follows region quiescence |
| section 6, "ownership operations it is entitled to (SEAL of a destination it writes)" | unchanged: this is the PE-side authorized SEAL, and the only region-control operation the PE issues |
| new, PE reports (not encodings) | DEMAND (what a command would need: regions, ranges, roles); READINESS (the PE can accept work); CONSUMPTION COMPLETION (a named range has been captured into PE-local state and will not be read again by that command); LOCAL RETIREMENT (the completion: nothing of the command remains in the PE). None is a region-control operation; whether each is a separate indication or carried in existing channels is not fixed |
