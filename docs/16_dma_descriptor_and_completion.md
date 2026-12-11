# 16. DMA descriptor, transaction and completion

Machine-readable: `spec/dma_descriptor.yaml` (version 1); packed and unpacked identically by `model/reference/memory_contract.py`,
`sim/include/memory_contract.hpp` and `rtl/interfaces/mem_contract_pkg.sv` (`dma_descriptor_t`).

**This is not an ISA encoding.** It is the transaction record between the DMA scheduler and the DMA engine. The macro-instruction and
semaphore concepts of aix-arch are untouched: in their terms a descriptor is what an `LD` macro-instruction's data movement becomes,
`dependency_id` is its Pre and `completion_id` its Post. No new architectural encoding is introduced.

## Fields

<!-- GEN:pe11_descriptor -->
| field | bits | status | RTL port | meaning |
|---|---|---|---|---|
| `version` | 3:0 | harness | - | 1 |
| `transfer_direction` | 5:4 | reserved | - | 0 into L0 (the only direction with RTL); 1 out of L0; 2 L0 to L0 |
| `source_memory_space` | 7:6 | reserved | - | 0 link stream (words arrive in order on the physical link); 1 L1; 2 external |
| `destination_memory_space` | 9:8 | reserved | - | 0 L0; 1 L1; 2 external |
| `priority_or_criticality` | 11:10 | harness | - | write-arbitration level of the transfer's words (cfg_pdm today: one level for the whole DMA, not per descriptor) |
| `region_glg` | 15:12 | rtl | `t_glg` | log2 of the banks of the destination region |
| `region_g0` | 23:16 | rtl | `t_g0` | first bank of the destination region |
| `transfer_length` | 39:24 | rtl | `t_words` | words (of L0WB bytes); at least 1 |
| `destination_address` | 63:40 | rtl | `t_base` | first logical word of the destination region (the RTL port has ceil(log2(L0 words)) bits) |
| `source_address` | 95:64 | reserved | - | byte address in the source space; unused with source_memory_space = 0 |
| `descriptor_id` | 103:96 | harness | - | position in the schedule; the RTL has no id: completions are in order |
| `dependency_id` | 111:104 | harness | - | the tile whose acceptance frees the destination region (after_tile); 255 = none |
| `completion_id` | 119:112 | harness | - | what the completion releases: the operand block the descriptor brings |
| `reserved` | 127:120 | reserved | - | 0 |

Events of one descriptor, in order:

| event | observable as | status |
|---|---|---|
| `descriptor_acceptance` | dt_valid && dt_ready | rtl |
| `transaction_issuance` | the DMA makes the descriptor the one in progress (l0_dma `start`, internal) | rtl |
| `beat_acceptance` | ig_take words accepted by the ingress buffer (dma_link) | rtl |
| `data_delivery` | ds_take words taken from the buffer into write-lane registers | rtl |
| `destination_write_commit` | wr_valid && wr_ready on a DMA write lane: the word is in its bank from the next cycle on | rtl |
| `descriptor_completion` | dm_done, in the cycle of the last commit (CP1) | rtl |
| `architectural_visibility` | the cycle after descriptor_completion: every word of the region returns the new data to a read granted from then on (MO2) | rtl |
| `dependency_release` | the scheduler marks the block resident and lets the dependent tile request beats; the next transfer into a region is handed over only when the tile named by dependency_id was accepted | behavioral |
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

## Version 2 (PE-1.3)

`spec/dma_descriptor_v2.yaml`, docs/25: the same 128 bits; `transfer_direction` 1 becomes legal, the two address fields are named by the
memory they address (`l0_address`, `l1_address`), eight reserved bits carry the valid bytes of the last word, and the identifier is carried
in RTL for direction 1. Completion of a read-out descriptor is the arrival of the acknowledgment of its last destination commit (CP1 for
direction 1); completion of direction 0 is unchanged. `tests/protocol/test_bidir.py` checks that a version-1 record means the same under
version 2.
