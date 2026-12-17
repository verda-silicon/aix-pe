# 109. PE-2: PE-local command interface. Semantic classes and lowering (P3; for Gate B)

> Status: PROPOSAL FOR GATE B: SEMANTICS, not opcode encodings, not a decoder, not RTL. Source of architectural semantics: the phase-4 instruction model
> of the pinned architecture (aix-arch `main` `279919eb`: docs/10 ISA v2 proposal, docs/44 semaphore engine, docs/46 integrated PE), used as a source and
> not as a requirement to implement its decoder (owner, docs/105 item 2). The global command processor and the global scheduling policy are outside PE-2.

## 1. What the phase-4 model gives

Four in-order instruction queues per PE (matrix partition 0, matrix partition 1, load, store); 256-bit macro-instructions that wrap a work instruction
with a PRE condition (semaphores it waits for) and POSTS (semaphores it signals when done); a control processor that enqueues, sets and checks
semaphores and reads queue status; configuration tables (regions, epilogues); faults precise at macro-instruction granularity. A matrix instruction
completes "when the last row has reached its sink". Nothing in it knows operand contexts, the L1's ownership regions, K-block continuation or the
streaming engine's overlap.

## 2. Semantic classes of the PE-local interface (PE2-IF-CMD)

| class | what it means at the PE boundary | phase-4 counterpart | PE-local state it touches | proposed form |
|---|---|---|---|---|
| **configuration** | set what stays fixed over many commands: the L1 window of the PE's port, result format, arbitration levels, limits | the configuration tables; `cfg_*` pins today | the validated configuration of PE-1.5 (docs/60 CF clauses) | a SEPARATE command class: rare, takes effect only between executions (as the L1's valid-configuration rule already requires) |
| **operand preparation and residency** | make an operand available to the engine: where it is (an L1 region and token, or an L0 slot), whether it must be fetched, whether it stays resident after use and until when | the load queue | L1 ownership (read permission by token), DMA-IN transfers, L0 slots, operand contexts | FIELDS of the execution descriptor for the common case (the operands of this tile); a SEPARATE prepare / release command only for residency that outlives one execution (a weight used by many later commands) |
| **matrix execution** | compute one output tile or one K-block: shapes, mode and partition, the operands, the tag | the matrix instruction of a partition queue | sequencer, contexts, the engine | the EXECUTION DESCRIPTOR (the main command) |
| **accumulation continuation** | this execution is a K-block of a product: FIRST, CONTINUE or LAST; the product's identity; its reference exponents (docs/108) | none (phase 4 combines blocks in binary32 outside the engine) | accumulator rows held by the product; the spill store if one is used | FIELDS of the execution descriptor (position in the product, product identity); not a separate command: a continuation without its execution has no meaning |
| **finalization** | the product's last block: convert, drain, release the rows | implicit in the matrix instruction's completion | accumulator rows; the result path | the LAST position of the same field; an explicit ABANDON command for a product that will not be finished (releases the rows, completes as aborted) |
| **output drain** | where the result goes: the destination L1 region and token (the PE is its writer), the seal that publishes it, or a PE-local consumer | the store queue | the result FIFO, writeback, DMA-OUT, ownership (ACQUIRE by the destination's manager, write, SEAL) | FIELDS of the execution descriptor for the result of this product; the SEAL policy (at completion) as a field |
| **completion and status** | exactly one completion per accepted command: done, refused (with a code, no effect) or aborted; queue occupancy and error status readable | posts; `QSTAT`; faults | the command table | a COMPLETION RECORD per command on a response channel with backpressure; status as a separate read |
| **synchronization and ordering** | what may run before what: a command names the commands (or results) it depends on; commands of one partition are otherwise in order | PRE and POST semaphores | dependency state; the ownership table already orders readers after the seal | FIELDS (a small set of dependency references) for PE-local dependencies; cross-PE synchronization stays with the global command processor's semaphores and reaches the PE only as "this command is released" |

**Separate commands or descriptor fields (the evaluation asked for).** A field is right where the information has no meaning or lifetime apart from
one execution (operands of this tile, continuation position, result destination, local dependencies): it removes a class of ordering errors between
commands and lets the PE refuse an inconsistent execution as ONE unit. A separate command is right where the lifetime differs from one execution:
configuration, long-lived operand residency and its release, abandoning a product, flush. Proposed: **four command kinds** (CONFIGURE, PREPARE /
RELEASE, EXECUTE with the fields above, CONTROL for abandon and flush) and one completion record format.

## 3. Rules the interface must satisfy (requirements for P4, with their sources)

| rule | source |
|---|---|
| acceptance is a handshake; a refused command has no effect and is answered with a code | PE2-R-02; the L1 contract's refusal rule (docs/39, docs/60) |
| exactly one completion per accepted command, also under reset and abort (then ABORTED) | PE2-R-02, PE2-R-09; the agent's proved "one response per operation" as the model (docs/73) |
| the PE never needs a command it has not accepted to finish one it has | no hidden lookahead: PE2-IF-CMD |
| a product's K-blocks are executed in order in one partition; nothing else uses that partition's accumulator rows while the product is live in the engine | docs/108 section 4 |
| operands are named by region and token; a stale token is refused (the generation check) and the refusal is a completion | docs/60 token contract |
| the result's destination is acquired before the first block and sealed at completion; no reader is admitted earlier | docs/60 (dependent consumers) |
| backpressure of the completion channel stalls completions, never drops or reorders them | PE2-R-06 |

## 4. Lowering from upstream architectural operations to PE-local commands

Upstream = the global command processor, tiling / K-blocking scheduler and compiler, none of which PE-2 implements.

| upstream operation | lowered to |
|---|---|
| a matrix product C = A x B larger than one tile | per output tile and K-block one EXECUTE; the tiling and the K partition are the upstream scheduler's (docs/42: the tiling is part of the numerical contract) and arrive in the fields; with R-COMMON the product's reference exponents accompany its first block |
| phase-4 macro-instruction on a matrix queue with PRE and POSTS | EXECUTE with local dependency fields; a cross-PE PRE is resolved upstream before the command is released; a POST is the completion record, which the global processor turns into its semaphore update |
| phase-4 LOAD / STORE instructions | no separate PE-local command in the common case: the operand and destination fields of EXECUTE make the PE's own sequencer issue the DMA transfers and the ownership operations. PREPARE / RELEASE only for residency across executions |
| weight reuse across many products | PREPARE (resident) once, EXECUTEs that name the resident operand, RELEASE |
| region and epilogue tables | CONFIGURE; a general epilogue is outside PE-2: the result leaves under PE2-IF-OUT in binary32 |
| `QSTAT`, faults | the status read and the completion codes |
| flush, error recovery | CONTROL (flush, abandon); the reset semantics of docs/60 and docs/39 unchanged |

## 5. What the new sequencer must guarantee AS A DESCRIPTOR ISSUER (for C1 to C3, moved before integrated RTL implementation)

Today the harness issues the DMA-OUT (read-out) and DMA-IN descriptors; the read-out engine's guard ASSUMES of its engine that a completion is of a
descriptor it was given and has not completed (assumption M-engine; obligations C1 to C3 of docs/61). In PE-2 the sequencer is the issuer. It must
guarantee, as stated properties of its own:

1. a descriptor is issued at most once, with an identifier no outstanding descriptor of that engine has;
2. a descriptor is issued only for a destination region the PE holds as writer (read-out) or as permitted reader (transfer in), with the token of that
   generation, and only inside the PE's configured window;
3. the number of outstanding descriptors never exceeds the engine's queues (no reliance on the engine to refuse);
4. descriptors of one engine are issued in the order in which their results must appear in the stream (the engine keeps order; the issuer must not
   depend on reordering);
5. a read-out descriptor is issued only after the result it reads is committed to the L0, and a transfer that overwrites an L0 slot only after the last
   tile that reads the old content has been accepted;
6. on abort or flush every outstanding descriptor is accounted for exactly once (completed or aborted) before a new one is issued.

Properties 1 to 4 are what C1 to C3 need from the issuer to become inductive; 5 is the L0 analogue of the ownership contract; 6 is the accounting
alignment between sequencer and DMA engines (the same kind of obligation as OB-8, PE2-R-08).
