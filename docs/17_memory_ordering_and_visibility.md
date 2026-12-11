# 17. Memory ordering and visibility

Rules MO1 to MO5 of `spec/memory_contract.yaml`; the reference `model/reference/memory_contract.py` applies them to transaction logs.

## What the memory does, per bank

A bank takes at most one read and one write per cycle (1R1W). A write granted in cycle *c* is in the bank from cycle *c + 1*. A read
granted in cycle *c* returns its word `L0RLAT` cycles later, with the contents the bank had in cycle *c*.

| Situation | Rule |
|---|---|
| Read after write (dependency) | MO2: a read granted in the cycle **after** the write was committed, or later, returns the written data |
| Write after read (hazard) | a write granted after a read was granted does not affect that read, whatever the read latency |
| Write after write | MO3: writes to one address apply in the order of their grants; a bank grants one write per cycle, so there is always an order |
| Partial writes | MO4: a masked write changes the masked byte groups only; a result row's words may be granted in different cycles, the row is in memory when the last is |
| Same bank, different addresses, same cycle | legal: one read and one write per bank and cycle; two writes or two reads to one bank are arbitrated into successive cycles |
| **Same address, read and write in the same cycle** | MO1: **not allowed.** What the bank returns is not part of the contract |

## Same-address collisions are excluded, not resolved

The behavioural bank returns the old word in a same-cycle collision (`RDW = 0`; it can be built to return the new one). **SRAM macros
differ here**, and a macro has not been chosen. The contract therefore does not rely on either behaviour: a legal schedule never reads
a word in the cycle in which it is written. There is no hazard-resolution logic in the RTL (no bypass, no stall): the obligation is on
whoever issues the accesses.

How it is kept and checked today:

- A region has one producer at a time and its consumers are released by the producer's completion (MO5), so reads start the cycle
  after the last commit at the earliest.
- Both harnesses count same-cycle same-address read / write pairs between any two clients in every cycle of every run
  (`same_cycle_read_write_hazards`, 0 in every run of the suites).
- The reference checker reports every collision in a protocol log; scenario `same_address_hazard` is an **illegal** schedule run on
  purpose: the collisions are reported, the data read in them is not checked. What the RTL returned there is an observation about
  `l0_bank`, not a property to build on.

An implementation that needs to allow such collisions later must add an explicit hazard-resolution requirement (write-first bypass
or a one-cycle hold) to this contract; today there is none.

## Lifetimes

| Object | Lives from | Until | Enforced by |
|---|---|---|---|
| Operand block in L0 (a DMA destination region) | descriptor completion + 1 cycle | the next descriptor into the region is accepted; that is only offered after the tile named by `dependency_id` was accepted (it has read the block) | harness scheduler (behavioral); checked: "DMA overwrites a block a tile is reading", "tile reads a block not in L0" |
| Operand context (in the engine's buffers) | the block's last beat written into the context | the tile's last use; the engine's `a_use` / `b_use` bits | RTL ownership bits; the manager is behavioural; checked every cycle: no write into a context in use |
| Result region | tile commit + 1 cycle | overwritten by a later tile with the same destination, or read by a dependent tile / vector operation | harness (dependencies `depA` / `depB`, `tile_needs`) |
| Word in the ingress buffer | beat acceptance | taken by the DMA; lost by reset | RTL; FORMAL: order, no loss, no duplication |

## Visibility events

- **DMA completion** (`dm_done`): all words of the descriptor are committed; readable from the next cycle.
- **Matrix result visibility** (`wk_cvalid`, tile commit): the last word of the tile's last row is committed; readable from the next
  cycle. A tile's *drain* (last accumulator row leaving the engine) is earlier and makes nothing visible.
- **Future semaphore signalling:** a Post that announces data in L0 must be issued at these events (completion, commit), not at
  acceptance or delivery. The phase-4 `pe_top` already Posts when the last row reaches its sink; the contract keeps that meaning.

## Examples: when may a consumer read?

```text
DMA refill, 2 words per cycle, 6 words                         cycle:  1    2    3    4    5    6    7    8
  descriptor accepted                                                  A
  beats accepted by the ingress buffer                                 2    2    2
  words taken by the DMA                                                    2    2    2
  words committed (granted by their banks)                                       2    2    2
  completion (dm_done)                                                                     ^
  first cycle in which a read of ANY word of the region may be granted                          R
  (a word committed in cycle 5 could physically be read in cycle 6; the contract releases the region as a whole, at completion)

Matrix result, tile of 2 rows of 2 words                       cycle:  1    2    3    4    5
  row 0 taken by the writer, its words requested                       r0
  words of row 0 granted (may be different cycles)                     w    w
  row 1 taken (same cycle as row 0's last grant), granted                   r1   w    w
  tile commit (wk_cvalid)                                                             ^
  a dependent tile's first read may be granted                                             R

NOT legal: reading word x in cycle 4 while a write to x is granted in cycle 4 (MO1)
```

The scenario `dependent_consumer_release` runs the first example on the RTL: the dependent operation is offered after `dm_done`, its
first read is granted after that, and every word it reads is the new data (checked against the model memory, MO2).

## Read-out of a region (PE-1.3, rule MO6)

A read-out descriptor reads its L0 region between its acceptance and its **source release** (the cycle of its last read grant). In that
interval the region must not be written (MO6): as with MO1, the hardware does not resolve the collision, the schedule excludes it. A region
is therefore offered for read-out only after its producer completed (MO5: tile commit, completion of the transfer that filled it, or of the
vector operation that rewrote it), and a tile whose result rows overlap it is held until the release. The C++ harness checks every write
grant against the regions being read ("written while a read-out descriptor reads it", zero in every legal run), and protocol scenario
`write_into_read_out_region` shows that the reference checker reports such a schedule. What waits for the data **in L1** is released by the
descriptor's completion, never by the source release (docs/25).
