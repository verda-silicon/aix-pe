# 16. DMA descriptor, transaction and completion

Machine-readable: `spec/dma_descriptor.yaml` (version 1); packed and unpacked identically by `model/reference/memory_contract.py`,
`sim/include/memory_contract.hpp` and `rtl/interfaces/mem_contract_pkg.sv` (`dma_descriptor_t`).

**This is not an ISA encoding.** It is the transaction record between the DMA scheduler and the DMA engine. The macro-instruction and
semaphore concepts of aix-arch are untouched: in their terms a descriptor is what an `LD` macro-instruction's data movement becomes,
`dependency_id` is its Pre and `completion_id` its Post. No new architectural encoding is introduced.

## Fields

<!-- GEN:pe11_descriptor -->
<!-- /GEN -->

Evaluation of the fields the brief lists:

| Field | Needed? | In version 1 |
|---|---|---|
| `descriptor_id` | yes, as soon as completions can overtake each other or errors are reported per descriptor | carried by the harness; the RTL needs none because completions are in order (CP3) |
| `source_address`, `source_memory_space` | yes for L1 and external sources | reserved; the only source with RTL is the link's word stream, which has no address |
| `destination_address`, `transfer_length` | yes | RTL ports `t_base`, `t_words` (logical word, words) |
| `transfer_direction`, `destination_memory_space` | yes for L0-to-L1 writeback | reserved; only "into L0" is legal |
| `dependency_id`, `completion_id` | yes: what makes the destination region free, what the completion releases | harness bookkeeping today (`after_tile`, the operand block); the semaphore engine is where they belong in RTL (PE-7) |
| `priority_or_criticality` | yes: W3 levels | one level for the whole DMA today (`cfg_pdm`), not per descriptor |
| region (`region_glg`, `region_g0`) | yes: bank-aware layouts | RTL ports `t_glg`, `t_g0` |

Not in version 1, and not implemented: two-dimensional transfers, source and destination strides, multicast, scatter / gather, format
conversion. None is required by the validated workload format (every transfer is a run of whole words into one region). The reserved
bits and the version field are where they would go.

## One descriptor, seven separate events

A descriptor is **not complete when its last beat has entered the ingress buffer.** The events are distinct and ordered:

```text
            descriptor            beat              data              destination        descriptor       architectural      dependency
            acceptance            acceptance        delivery          write commit       completion       visibility         release
cycle        a                    b1 .. bn          d1 .. dn          c1 .. cn           cn               cn + 1             >= cn + 1
             dt_valid&dt_ready    ig_take > 0       ds_take > 0       wr_valid&wr_ready  dm_done          a read granted     the scheduler lets the
             (queue of 2)         (link -> buffer)  (buffer -> lane)  (lane -> bank)     (pulse)          from here on       dependent tile load
                                                                                                          returns the data
 where        l0_dma               l0_ingress        l0_dma            l0_banked          l0_dma           l0_bank            harness (behavioral)
```

- **Transaction issuance** (the DMA makes the descriptor the one in progress) is internal to `l0_dma`; descriptors are executed in
  acceptance order, one at a time.
- **Completion** is the cycle in which the last word is **granted by its bank** (CP1): `done_now = act && left == 0 && no lane holds
  an ungranted word`. It is never earlier - the formal check finds the seeded bug that completes when the last word has merely entered
  a lane register - and never later.
- **Architectural visibility** is the next cycle: a read of any word of the region granted from then on returns the new data (MO2).
- **The event that releases a dependent operation is descriptor completion** - never beat acceptance, never data delivery. In the
  harness the scheduler marks the block resident on `dm_done`; in the protocol benches a dependent vector operation is offered only
  after the completion it names (scenario `dependent_consumer_release`, rule MO5 checked by the reference).
- **Result side:** the corresponding events for a tile are row acceptance by the writer, word commits, and **tile commit**
  (`wk_cvalid`, the last word of the last row granted): that pulse, not the drain of the last accumulator row, is the tile's completion.

## Completion interface today and later

Today completion is a one-cycle pulse without identifier and without backpressure (`dm_done`); it is sufficient because completions
are in descriptor order and the consumer is always ready. A completion channel with `completion_id` and ready / valid is specified
for the phase that connects the semaphore engine (PE-7); the contract already requires what it will need: CP1 to CP4.

## Checked how

| Statement | Evidence |
|---|---|
| CP1 to CP4 on `l0_dma` | FORMALLY-VERIFIED to a bound (docs/18); simulation monitor in every run (0 violations); reference checker on the protocol logs |
| completion only after commit, seeded bug detected | formal and simulation (`tests/protocol/test_ready_valid.py`) |
| release by completion | RTL-SIMULATED: harness check "tile reads an operand block that is not in L0" in every run; protocol scenario with the reference rule MO5 |
| descriptor layout identical in three languages | `tests/protocol/test_address_mapping.py` |
