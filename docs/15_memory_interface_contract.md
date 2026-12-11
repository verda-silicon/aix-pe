# 15. Memory interface contract

Machine-readable: `spec/memory_contract.yaml` (version 1). Executable: `model/reference/memory_contract.py` (reference),
`sim/include/memory_contract.hpp` (C++), `rtl/interfaces/mem_contract_pkg.sv` (SystemVerilog), monitors `rtl/interfaces/*_monitor.sv`.
`status` says what an item is: **rtl** (implemented by RTL here and checked against it), **behavioral** (harness only), **spec**
(defined, implemented nowhere).

## Addressing

**L0 is word addressed.** No RTL interface carries a byte address. A word has `L0WB` bytes; the L0 address space has
`L0NB * L0DEPTH` words and `ceil(log2(L0NB * L0DEPTH))` address bits.

```text
bank and index of word w        interleaved (L0MAP = 0):  bank = w mod L0NB     index = w div L0NB
                                blocked     (L0MAP = 1):  bank = w div L0DEPTH  index = w mod L0DEPTH
word of logical word u in a region of 2^glg consecutive banks starting at bank g0
                                w = (u >> glg) * L0NB + g0 + (u mod 2^glg)       legal: glg <= log2(L0NB), g0 + 2^glg <= L0NB
byte address a (compiler, reference model only)
                                word = a div L0WB     byte offset = a mod L0WB   mask bit = offset div L0MASKG
write mask                      L0WB / L0MASKG bits; bit i covers bytes i*L0MASKG .. (i+1)*L0MASKG - 1
```

These hold for four and for eight banks (and any power of two); `tests/protocol/test_address_mapping.py` checks them for both, at the
reduced and at the target geometry, in Python, C++ and SystemVerilog on the same vectors, and the protocol scenario
`address_boundaries` checks the RTL's own mapping against them.

- **Alignment.** Every transfer starts on a word boundary. Operand beats and result rows start on a word boundary: the *beat-aligned
  layout* is written by the compiler (aix-arch `l0c.py`), which also gives the reader, per beat, the words to read and a byte shift
  within the beat (`operand_schedule` of a workload). The hardware has no shifter on any write path.
- **Unaligned accesses are rejected by the contract.** They are not supported directly and not split by hardware. The compiler emits
  aligned transfers; `memory_contract.check_transfer` raises for anything else. A partial *last* word is legal and is written with a
  byte mask (MO4).
- **Overflow and illegal addresses.** The RTL takes an address modulo `2^address bits` and raises no error. An address at or beyond
  `L0NB * L0DEPTH`, a region that does not fit its banks, a misaligned transfer and overlapping live regions are the issuer's fault;
  the reference model and the simulation checks reject them. **There is no error signal on any memory interface today** (a
  limitation; an error response is something the L1 channels will need).
- **L1 and external address spaces** are byte addressed and specification only: transfers between L1 and L0 start at a multiple of
  `L0WB` bytes in both spaces; the external (NUMA) space is `{node, local address}` and is named by a descriptor only through its
  memory-space fields. No width is fixed.

## Rules

<!-- GEN:pe11_rules -->
| rule | statement |
|---|---|
| RV1 | a transfer happens in a cycle in which valid and ready are both high at the clock edge, and only then |
| RV2 | valid, once high, stays high until the transfer |
| RV3 | the payload is stable from the cycle valid rises until the transfer |
| RV4 | ready may depend on registered state only; where it depends combinationally on the same channel's valid, the channel is listed with comb_ready: true |
| CT1 | take <= count |
| CT2 | take <= the physical width of the link in words per cycle |
| CT3 | take <= the room of the consumer |
| CT4 | a word offered and not taken is offered again in the next cycle, first and unchanged |
| CP1 | a descriptor completes in the cycle in which its last word is committed to the destination memory: never earlier, never later |
| CP2 | no word is committed without an outstanding descriptor |
| CP3 | descriptors complete in the order they were accepted |
| CP4 | outstanding descriptors are bounded by the queue depth plus one |
| MO1 | a word is not read in the cycle in which it is written (same address, any two clients); what a bank returns in that case is not part of the contract |
| MO2 | a read granted in the cycle after a write was committed, or later, returns the written data |
| MO3 | two writes to one address are applied in the order of their grants; one bank grants at most one write per cycle |
| MO4 | a partial write (byte mask) changes the masked bytes only |
| MO5 | a consumer of a region may be released only by the completion of the producer of that region (DMA completion, tile commit) |
<!-- /GEN -->

A transaction is accepted only when `valid` and `ready` are both high at the sampling edge (RV1). While `valid` is high and `ready`
is low the producer keeps `valid` and the payload unchanged (RV2, RV3); the only exception is reset (below). There is no cancellation.

## Channels

<!-- GEN:pe11_channels -->
| channel | class | status | producer | consumer | signals / payload | rules | outstanding | reset / note |
|---|---|---|---|---|---|---|---|---|
| `dma_descriptor` | ready_valid | rtl | DMA scheduler (behavioral) | l0_dma | `dt_valid`, `dt_ready`, `dt_base`, `dt_words`, `dt_glg`, `dt_g0` | RV2, RV3 | 2 queued + 1 in progress | queue emptied; accepted descriptors are lost without completion |
| `dma_link` | count_take | rtl | refill link (behavioral) | l0_ingress | `ig_count`, `ig_take`, `ig_data`, `cfg_pw`, `ig_free` | CT1, CT2, CT3, CT4 | INGQ words | buffer emptied; buffered words are lost |
| `dma_source_stream` | count_take | rtl | l0_ingress | l0_dma | `dq_count`, `ds_take`, `dq_data` | CT1, CT2 | - | see dma_link |
| `l0_write_lane` | request_grant | rtl | l0_wback | l0_dma | l0_vsyn | external writer | l0_banked | `wr_valid[lane]`, `wr_ready[lane]`, `wr_addr`, `wr_data`, `wr_mask` | RV2, RV3 | one word per lane | lane registers cleared; an ungranted word is not written |
| `l0_read_lane` | request_grant | rtl | l0_reader | l0_vsyn | l0_banked | `rq_valid[lane]`, `rq_grant[lane]`, `rq_addr`, `rq_tag` | RV2, RV3 | L0RB assembly slots per reader | requests and responses in flight are dropped |
| `operand_beat` | ready_valid | rtl | l0_reader | mx_feed | `ld_valid`, `ld_ready`, `ld_kind`, `ld_buf`, `ld_ctx`, `ld_first`, `ld_idx`, `ld_seg`, `ld_cnt`, `ld_rows`, `ld_data` | RV2, RV3 | - | dropped |
| `result_row` | ready_valid | rtl | mx_stream | drain_fwd | `out_valid[p]`, `out_ready[p]`, `out_row`, `out_last`, `out_tag`, `out_data` | RV2, RV3 | - | dropped |
| `result_to_writer` | ready_valid | rtl | drain_fwd | l0_wback | `l0_valid`, `wk_ready`, `o_part`, `o_last`, `o_row`, `o_data` | RV2, RV3 | - | dropped |
| `result_destination` | ready_valid | rtl | tile sequencer (behavioral) | l0_wback | `wd_valid[p]`, `wd_ready[p]`, `wd_base`, `wd_stride`, `wd_nbytes` | RV2, RV3 | 4 per partition | queues emptied |
| `vector_descriptor` | ready_valid | rtl | vector operation list (behavioral) | l0_vsyn (synthetic client) | `gt_valid`, `gt_ready`, `gt_op`, `gt_base`, `gt_words`, `gt_glg`, `gt_g0`, `gt_crit` | RV2, RV3 | 2 queued | queue emptied |
| `dma_completion` | pulse | rtl | l0_dma | DMA scheduler (behavioral) | `dm_done` | CP1, CP2, CP3, CP4 | - | one cycle; no backpressure, no identifier: completions are in descriptor order (CP3) |
| `tile_commit` | pulse | rtl | l0_wback | tile sequencer (behavioral) | `wk_cvalid`, `wk_cpart` |  | - | the last word of a tile's last result row was granted: the tile's architectural completion |
| `l1_request` | ready_valid | spec | DMA read side (future) | L1 (future) | address, length_words, direction, id |  | - | specified only: no RTL. Must obey RV1 to RV3; responses in request order unless an id is carried |
| `l1_response` | ready_valid | spec | L1 (future) | DMA (future) | id, data, last |  | - | specified only |
| `dma_egress` | count_take | spec | DMA read-out of L0 (future) | L1 / link (future) |  |  | - | L0-to-L1 writeback: the mirror of dma_link; no RTL |
<!-- /GEN -->

Three interface classes occur: **ready / valid** (one item per cycle), **request / grant** lanes into the banks (ready / valid with a
combinational grant), and **count / take** links (several words per cycle: the producer offers `count` words in order, the consumer
takes the first `take`). A count / take link is ready / valid per word; CT4 is its RV2 / RV3.

### Combinational dependencies, and where a registered boundary may be needed

- **Write and read lanes:** the grant depends combinationally on the requests of the same cycle (arbitration per bank). The request
  must therefore come from registers (it does: lane registers in `l0_dma`, the row register in `l0_wback`). A registered slice or skid
  buffer between requests and arbiters is the first candidate pipeline boundary of the L0 interconnect (docs/19).
- **DMA source stream:** `take` depends combinationally on the grants of the same cycle (a granted lane takes a new word at once).
  This path runs from the banks' arbiters through the DMA into the ingress read pointer; it is the reason for the count / take form.
- **Result FIFO to writer, engine to FIFO:** `ready` comes from registered state (`out_ready` must: it reaches the cell enables).
- No channel has `valid` depending on its own `ready`. No ready / valid loop exists in the monitored channels.

The contract does not mandate a FIFO implementation anywhere: `l0_ingress` may be replaced by any structure that obeys CT1 to CT4
on its input, presents words in order on its output, and reports its room. That is the freedom PE-1.2 uses (docs/21).

## Physical DMA link

**Width is not bandwidth.** The width is the most words the ingress accepts in one cycle (`cfg_pw`, at most the port width `INGNI`;
64 / 128 / 256 B/cycle at 64-byte words are 1 / 2 / 4 words). The sustained rate is what the sender produces on average.

| Property | Contract |
|---|---|
| Maximum accepted per cycle | `min(count, cfg_pw, room)` words (CT1 to CT3) |
| Beat | the words accepted in one cycle; 0 to `cfg_pw` words; a transfer whose length is not a multiple of the width ends with a partial beat |
| Availability, bursts | the sender's business; a burst upstream is buffered upstream, the link still carries at most its width per cycle |
| Backpressure | words not taken stay offered, first and unchanged (CT4); the sender may add words behind them |
| Outstanding | at most `INGQ` words in the buffer; with credits, at most the credits outstanding |
| Response latency | credits return a configurable number of cycles after the DMA takes a word (sender model L3) |

Sender models (`physical_link` in the specification): steady, gated and credit-based senders are legal. Two historical models are
**not** legal links and are kept for historical reproduction only:

- the abstract credit link of phase 5.2.4e (`INGQ = 0`): no buffer RTL, bursts up to the credit cap in one cycle - a 256 B/cycle link
  that takes 1,024 bytes in a cycle;
- the gated sender of the phase-5.2.4e.1 harness (run option `lkmode = 2`): it withdraws words it offered when its window closes.
  **PE-1.1 found this with the contract monitors** (docs/18): CT4 violations on the producer side in the gated-link runs of the
  regression. No data is lost (the words are offered again, in order) and no RTL misbehaves; the sender model is simply not one a
  hardware link could be. The cycle counts of those runs are historical results and are not changed.

The production-oriented sender is `memory_contract.PhysicalLink` with the driver rule of the protocol benches (an offer is held until
taken); the simulator refuses nothing silently: an over-wide sender is reported by the reference checker (scenario
`sender_exceeds_width`: the RTL accepts its width and loses nothing).

## Reset

Asynchronous assertion, synchronous release. **Nothing in flight survives a reset:**

1. every queue, lane register and buffer is emptied;
2. the contents of the L0 banks are **not** reset: committed words keep their value, a word of an in-flight write that was not
   granted is not written;
3. a descriptor that was accepted and not complete is lost and produces **no completion**; its region holds a mixture of old and new
   words;
4. the issuer starts again from descriptor boundaries, the link sender with the first word of the first re-issued descriptor;
5. `valid` inputs are low while `rst_n` is low.

Scenarios `reset_during_idle` and `reset_during_active_transfer` exercise this on the RTL in both protocol benches. The full workload
harness does not reset mid-run (the bench it ports cannot with result writeback).

## Arbitration and forward progress

The W3 candidate is preserved as it is (`L0WARB = 4`, `L0WBND` nonzero; aix-arch docs/59):

| Item | Contract |
|---|---|
| Request eligibility | a write lane that holds a word and names a bank it is wired to. A word that cannot legally be written (illegal address, a lane not wired to the bank with `WFIX`) is **not** an eligible request and is outside every bound |
| Criticality hint | one bit per vector operation, from its descriptor; raises the operation's writes from the independent to the critical level while it is in progress |
| Priority levels | two bits per client, runtime (`cfg_prw`, `cfg_pdm`, `cfg_pgc`, `cfg_pgi`): W3 = result writer 0, critical vector 1, DMA 2, independent vector 3; the external writer is last |
| Age-based escalation | a client that has asked a bank for `L0WBND` cycles is served before every level; among such clients the oldest |
| Grant acceptance | a grant is taken in the cycle it is given: the lane's word is committed at that clock edge (no grant is ever refused) |
| Bounded wait | with a bound, no eligible request waits more than `L0WBND + clients - 1` cycles **at a bank that writes in every cycle in which somebody asks** |

**Arbitration waiting is not downstream backpressure.** The bound is a statement about one bank's arbiter under its assumption
(FORMALLY-VERIFIED for `l0_warb`, docs/18). It says nothing about a client that is not asking because *its* producer is stalled (a DMA
with an empty ingress buffer, a writer with no row), and nothing about read arbitration (which has a bounded variant, simulated only).

**No global deadlock freedom is claimed.** Possible dependency cycles, and the condition under which each cannot close:

| Cycle | Why it could stall | Condition for forward progress (today: an obligation of the schedule, not enforced by hardware) |
|---|---|---|
| Result writeback <- bank grants <- write arbitration <- DMA / vector writes | a full result FIFO stops the engine | the result writer is at the highest level or is escalated by the bound; W0 to W3 all satisfy it |
| DMA refill <- region free <- tile accepted <- operands resident <- DMA refill | a refill waits for the tile that frees its region, the tile waits for a refill | the schedule never makes a tile's operand the transfer that waits for that tile (the compiler's residency plan is acyclic) |
| Operand context release <- tile drained <- result FIFO <- writeback | a context is released when its tile's last row left the accumulator | as the first row |
| Vector result consumption <- vector operation done <- write lanes <- arbitration | a tile that needs a vector result waits for the operation | the operation is critical (hint) or reaches the bound |
| DMA ingress <- DMA lanes <- bank grants | the buffer fills while the DMA waits for grants | the DMA is escalated by the bound; the link is backpressured meanwhile (no loss) |
| Future L1 response queues <- DMA <- ... | a response that cannot be delivered blocks the request path | to be specified with L1: responses must always be accepted or be bounded by outstanding-request credits |

Evidence of forward progress today is per run: every workload of the suites completes (RTL-SIMULATED).

## Version 2 (PE-1.3)

Version 2 of this contract adds the second DMA direction and the read arbitration with three clients: `spec/memory_contract_v2.yaml`,
docs/25 (channels `dma_readout_descriptor`, `l1_write_request`, `dma_egress`, `l1_commit_acknowledgment`, `dma_readout_completion`,
`dma_readout_source_release`; rules RS1 to RS3, EP1, MO6, CP1 to CP5 for direction 1) and docs/26 (rules RA1 to RA3). Every rule and
channel above keeps its text: version 1 is what a configuration without the read-out engine implements, and the three channels listed
above with status `spec` (`l1_request`, `l1_response`, `dma_egress`) are the version-1 placeholders of what version 2 defines. The last
row of the dependency-cycle table ("future L1 response queues") is answered for the read-out direction by rule RS1: a read is requested
only for a word that holds a reserved slot, so a response can always be delivered.
