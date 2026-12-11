# 07. Performance counters and profiling artifacts

## What a counter is here

**The RTL has no performance-counter registers.** Every counter is counted by the simulation harness, once per clock cycle, from
what it observes. The catalog `sim/profiling/counters.yaml` gives each counter a definition and one of four sources, which is the
distinction between "hardware" and "testbench-derived" in this phase:

| source | meaning |
|---|---|
| `rtl-signal` | an output of an RTL module, sampled at the clock edge; the harness adds only the sum |
| `rtl-handshake` | a valid / ready or request / grant pair of an RTL interface |
| `probe` | engine-internal signals reached through simulation-only probes (`PE_SIM_PROBES`); not part of the hardware interface |
| `harness` | the harness's own state: sequencer, DMA scheduler, link model, checker - the parts of the PE that are not RTL |

A cycle is counted at the rising edge that ends it; counting starts with the first edge after reset. `cycles` - the number every
comparison uses - is the cycle of the last tile commit (the last result row of the last tile accepted by L0). `sim_cycles` is when the
subsystem was idle.

The C++ harness and the SV bench count with the same definitions; their counters are compared one by one in every differential run.
`tools/experiment.py` refuses to write an artifact set if a counter has no catalog entry.

One quirk is kept deliberately: the cycle-wide `load_cycles` (and `load_*_cycles`, `flag_load_port_busy`) are 0 with the banked L0,
because the bench samples its cycle-wide load flag before it observes the beats of the cycle. The C++ harness reproduces this for
identity with the reference; the per-partition counters `load_cycles_p0 / p1` are exact. It is listed in docs/11.

## Catalog

<!-- GEN:counters_table -->
**Matrix**

| counter (pattern) | source | unit | definition |
|---|---|---|---|
| `cycles` | harness | cycles | cycle of the last tile commit (the last result row of the last tile accepted by L0): the run length every comparison uses |
| `tiles` | harness | tiles | tiles whose every result row was committed to L0 |
| `cls_p[01]_[A-Z_]+` | probe | cycles | cycles of the partition in each primary state; exactly one state per cycle: COMPUTE = at least one useful product, otherwise the reason there is none |
| `cls2_p[01]_[A-Z0-9_]+` | probe | cycles | the same classification with the waits split by cause (operand source, feeder write, L0 response, DMA) |
| `macs_p[01]` | probe | products | useful MAC operations: cell-cycles in which a product of a tile's m x k x n volume was accumulated (enabled cell, column < n) |
| `mac_cells_max` | probe | cells | most cells doing a useful product in one cycle |
| `compute_cycles(_p[01])?` | probe | cycles | cycles with at least one useful product |
| `frozen_cycles_p[01]|frozen_row_conflict_cycles_p[01]` | probe | cycles | cycles with products in flight and the partition's enable low (/ because of an accumulator row conflict) |

**Operand supply**

| counter (pattern) | source | unit | definition |
|---|---|---|---|
| `load_cycles_p[01]` | rtl-handshake | cycles | cycles in which a beat of the partition's operands was handed from an L0 reader to the feeder (ld_valid and ld_ready) |
| `load_compute(_drain)?_cycles_p[01]` | probe | cycles | load cycles that are also compute (and drain) cycles of the partition |
| `load_cycles|load_compute_cycles|load_drain_cycles|load_compute_drain_cycles|flag_load_port_busy` | harness | cycles | KNOWN TO BE 0 with the banked L0: the bench samples its cycle-wide load flag before it observes the beats of the cycle. Kept for identity with the SV bench; use the per-partition counters |
| `operand_ctx_(sum|max)` | harness | contexts | operand contexts claimed by the sequencer or in use by the engine (a_use / b_use): sum over cycles, maximum (of 4 A + 4 B) |
| `operand_ctx_(wait|empty)_cycles` | harness | cycles | cycles in which a tile waited for a free operand context / no context was occupied |
| `bytes_loaded|bytes_load_peak` | harness | bytes | operand payload requested from L0 (total, largest beat) |
| `bytes_reused` | harness | bytes | operand payload a tile found already in an operand context (not loaded again) |
| `req_(cycles|bytes)_p[01]_[AB]` | harness | cycles / bytes | cycles (and bytes) for which the partition had an operand beat to request |
| `acc_bytes_p[01]_[AB]|txn_p[01]_[AB]|transactions` | rtl-handshake | bytes / beats | operand payload and beats accepted by the feeder |
| `wait_port_cycles_p[01]|wait_gap_cycles_p[01]` | harness | cycles | cycles a pending beat waited for the shared load port / the configured gap |
| `wait_source_cycles_p[01]` | rtl-signal | cycles | cycles a beat could not be requested because every assembly slot of the L0 reader was taken (d_ready_nxt low) |
| `wait_feeder_cycles_p[01]|wait_landing_cycles_p[01]|port[01]_hold_cycles` | harness | cycles | waits of the ideal-source path of the SV bench; 0 with the banked L0 |
| `operand_starved_cycles_p[01]` | harness | cycles | cycles the partition had no useful product because operands were not there (any operand wait state) |
| `port[01]_(beats|physical_bytes|payload_bytes)` | rtl-handshake | beats / bytes | beats on a load port; bytes of the bus (2 x BW per beat) and of payload |
| `staging[01]_busy_cycles` | rtl-signal | cycles | cycles the feeder held staged B rows (b_pend) |
| `wait_l0_cycles_p[01]` | harness | cycles | cycles a tile with every beat requested waited for the last beats to come out of L0 |
| `a_buffer_writes|b_buffer_rows_written` | rtl-signal | segments / rows | operand buffer writes by the feeder (wa_valid / wb_valid) |

**Memory**

| counter (pattern) | source | unit | definition |
|---|---|---|---|
| `l0_bank[0-9]+_(reads|writes)` | rtl-signal | words | accesses of the bank (b_rd / b_wr: one word per cycle at most) |
| `l0_bank[0-9]+_conflict_cycles` | rtl-signal | cycles | cycles in which a read request for the bank was not granted (b_conf) |
| `l0_bank[0-9]+_ww_conflict_cycles` | rtl-signal | cycles | cycles in which a write request for the bank was not granted (b_wwc) |
| `l0_reader[01]_(stall_cycles|slots_sum|slots_max|descriptors)` | rtl-signal | cycles / slots / beats | L0 reader: stalled cycles, assembly slots in use, beat descriptors issued |
| `l0_write_(words|wait_cycles|bytes)|bg_payload_bytes` | rtl-handshake | words / cycles / bytes | external (background) write client: words granted, lane-cycles waited |
| `l0_image_mismatches` | harness | words | L0 words that differ at the end from the expected contents (preload + every accepted write); 0 in a passing run |
| `wwait_c[0-9]_(max|sum|h[0-8])` | rtl-handshake | cycles | wait of write client c at a bank from request to grant: maximum, sum, histogram with edges 0, 1, 2, 4, 8, 16, 32, 64, more |
| `dma_(transfers|words|physical_bytes|payload_bytes|words_taken|scheduled_transfers|initial_resident_bytes)` | rtl-handshake | transfers / words / bytes | DMA l0_dma: transfers completed, words written to L0, words taken from its source |
| `dma_(lane_wait|busy)_cycles` | rtl-handshake | cycles | DMA: lane-cycles a word waited for its bank grant; cycles with a transfer in progress |
| `dma_(link_limited|no_region)_cycles` | harness | cycles | cycles the link model offered fewer words than the DMA could take / the next transfer's region was not free yet |
| `resident_bytes_(sum|max)` | harness | bytes | operand blocks resident in L0 (sum over cycles, maximum) |
| `dma_ingress_millibytes_(max|sum)` | harness | bytes / 1000 | credit of the abstract link (INGQ = 0): what the link has ready, the occupancy of an ingress buffer that is not RTL |
| `link_words_(offered|accepted|sent)|link_backpressure_cycles` | rtl-handshake | words / cycles | physical link into l0_ingress: words offered and accepted, cycles with words refused |
| `ingress_(full|empty)_cycles|ingress_level_(sum|max|h[0-5])|dma_busy_ingress_empty_cycles` | rtl-signal | cycles / words | ingress buffer occupancy (l0_ingress level), up to the last commit: full, empty, sum, maximum, histogram (empty, <= 1/4, <= 1/2, <= 3/4, < full, full) |
| `link_credit_starved_cycles|upstream_production_stalled_cycles|upstream_queue_max` | harness | cycles / words | upstream side of the link model (credits, production queue); not RTL |
| `same_cycle_read_write_hazards` | rtl-handshake | count | a word read and written in the same cycle by any two clients; 0 in a passing run |

**Result pipeline**

| counter (pattern) | source | unit | definition |
|---|---|---|---|
| `drain_cycles(_p[01])?` | rtl-handshake | cycles | cycles in which the converter passed an accumulator row to the result FIFO (out_valid and out_ready) |
| `compute_drain_cycles(_p[01])?` | probe | cycles | cycles with both a useful product and a drained row |
| `next_tile_(load_)?compute_drain_cycles_p[01]` | probe | cycles | drain cycles in which another tile of the partition computes (and loads) |
| `writeback_cycles` | rtl-handshake | cycles | cycles in which the result FIFO handed a row to the result writer |
| `acc_rows_(sum|max)_p[01]` | probe | rows | accumulator rows holding products not yet drained: sum over cycles, maximum |
| `fifo_level_(sum|max)` | rtl-signal | rows | result FIFO occupancy (drain_fwd level): sum over cycles, maximum |
| `fifo_(full|empty)_cycles` | rtl-signal | cycles | cycles with the result FIFO full / empty |
| `bytes_acc_drained` | harness | bytes | accumulator state drained (6 bytes per element) |
| `bytes_result|bytes_result_peak` | harness | bytes | binary32 result bytes handed to the result writer (total, largest row) |
| `drain_valid_cycles|drain_fire_cycles` | rtl-handshake | cycles | cycles with a final accumulator row offered / accepted; the difference is the drain stall |
| `writeback_valid_cycles|sink_ready_cycles` | rtl-handshake | cycles | cycles the FIFO offered a row / the result writer could take one |
| `wbk_[a-z_]+|write_transactions` | rtl-handshake | rows / words / bytes / cycles | result writer l0_wback: rows committed, words and bytes written, lane-cycles waited, cycles busy / blocked / holding the FIFO |

**Synthetic vector traffic**

| counter (pattern) | source | unit | definition |
|---|---|---|---|
| `gvu_[a-z0-9_]+` | rtl-handshake | operations / words / cycles | synthetic vector-unit client l0_vsyn: operations done, words read and written, lane-cycles waited, latency from eligibility to done |

**Control**

| counter (pattern) | source | unit | definition |
|---|---|---|---|
| `sim_cycles` | harness | cycles | cycles simulated until the subsystem was idle (includes vector operations and drain after the last commit) |
| `resets` | harness | count | mid-run resets (always 0: not supported with result writeback) |
| `flag_(?!load_port_busy)[a-z0-9_]+` | probe | cycles | cycles with the named condition (several may hold in one cycle) |
| `wait_dependency_cycles_p[01]` | harness | cycles | cycles the next tile waited because an operand is a result that is not committed yet (dependency stall) |
| `wait_converter_slot_cycles_p[01]` | harness | cycles | cycles a SPLIT tile was held back by the contention-aware issue policy (+cvpol) |
| `wait_dma_cycles_p[01]` | harness | cycles | cycles the next tile waited for an operand block to arrive in L0 |
| `wait_gvu_cycles_p[01]` | harness | cycles | cycles the next tile waited for a vector operation it depends on |
<!-- /GEN -->

## Artifacts of an experiment

`python3 tools/experiment.py <name> <workload> [--waves]` (and `make profile` for the committed set):

```text
results/pe0/<experiment>/
├── config.yaml        the configuration file the simulator was built from
├── manifest.json      workload (id, SHA-256, source), configuration (SHA-256), commands, repository commit, tool versions, file hashes, pass / fail
├── summary.json       derived metrics by group: matrix, operand_supply, memory, result_pipeline, vector_traffic, control, host
├── counters.json      every counter with its value, group and source
├── tile_metrics.csv   one row per tile: load, accept, first / last product, drain, writeback, completion; latency, initiation interval, result visibility
├── events.jsonl.gz    one JSON object per event and per transaction (operand beat, L0 write, DMA transfer, vector operation)
├── perfetto.json      timeline (Chrome trace-event JSON; open in https://ui.perfetto.dev)
├── simulation.log     stdout of pe_sim
└── waveform.fst       only with --waves (a build with tracing; counters are asserted equal to the run without)
```

Derived metrics and what they are computed from (`sim/profiling/artifacts.py`):

| Group | Metrics |
|---|---|
| Matrix | total execution cycles; compute-active cycles; useful MAC operations; matrix utilization = useful MACs / (R x C x cycles); tile latency (accept to commit); initiation interval (accept to accept within a partition); per-partition compute cycles, MACs and utilization (FULL / SPLIT) |
| Operand supply | operand loading cycles; bytes loaded and reused; starved cycles; waits for a reader slot and for L0 responses (feeder stalls); operand-context occupancy (mean, max) and waits; load / compute and load / compute / drain overlap |
| Memory | L0 read / write bytes; per-bank reads, writes, utilization; read and write conflicts per bank; per-client write-arbitration waits (max, sum, histogram); DMA accepted bytes per cycle, lane waits, link-limited cycles; ingress occupancy (max, mean, full, empty) and link backpressure |
| Result pipeline | converter utilization and contention; result FIFO occupancy (mean, max, full); drain stalls; writeback row latency; result visibility (last row drained to tile committed); compute / drain overlap |
| Control | dependency stalls; waits for vector operations; injected stalls; mode switches; timeout / forward-progress diagnostic. Queue occupancy and semaphore waits: "not implemented" - the subsystem has neither |

## Perfetto tracks

One cycle is one microsecond on the time axis. A slice is something the simulation observed in those cycles; a gap is its absence.
Nothing is drawn that the simulation did not see.

| Track group | Tracks | From |
|---|---|---|
| DMA | engine busy; transfers (first word to done); words taken per cycle; link limited; ingress buffer words | `.cx`, `.dtx` |
| L0 memory | per bank: read, write, read request not granted, write request not granted | `.cx` bank bit masks |
| Operand supply | operand loading per partition, A and B block (first beat requested to last beat delivered) | events |
| Matrix engine | partition 0 / partition 1: state (compute, wait reasons), useful products per cycle, tile compute spans | `.cx`, events |
| Result pipeline | accumulator drain per partition; converter (which partition's row); converter contention; result FIFO rows and full; writeback (row held until committed) | `.cx`, events, `.wtx` |
| Synthetic vector traffic | client busy; operations (first grant to done); critical operation; longest write wait | `.cx`, `.gtx` |
| Control | sequencer state per partition; dependency stall per partition; operand not resident (waits for DMA) | `.cx` |

`tests/integration/test_profiling.py` checks the set on three workloads: files, tracks, and that the slices add up to the counters
(converter slices = `drain_cycles`, bank write slices = `l0_bank<b>_writes`, dependency slices = `wait_dependency_cycles`).

## Experiments kept in the repository

<!-- GEN:experiments_table -->
| experiment | result | cycles | recorded by aix-arch | tiles | useful MACs | matrix utilization | mean tile latency (cycles) | L0 read bytes | L0 write bytes | DMA bytes / cycle | result FIFO max rows |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `results/pe0/full_fresh_unary_w1/` | PASS | 517 | 517 | 14 | 14,336 | 0.43327 | 35.214 | 10,752 | 14,336 | 13.8646 | 1 |
| `results/pe0/split_independent_binary_w2/` | PASS | 715 | 715 | 20 | 10,240 | 0.22378 | 31 | 12,800 | 12,800 | 10.74126 | 1 |
| `results/pe0/split_shared_operand_w3/` | PASS | 310 | 310 | 20 | 9,600 | 0.48387 | 33.65 | 5,600 | 8,192 | 9.90968 | 1 |
| `results/pe0/full_resident_fill_w3/` | PASS | 395 | 395 | 16 | 14,336 | 0.56709 | 45.25 | 4,320 | 11,744 | 10.93671 | 4 |
| `results/pe0/full_resident_a_eight_banks_w2/` | PASS | 318 | 318 | 14 | 10,752 | 0.5283 | 37.357 | 4,416 | 7,296 | 9.25786 | 1 |
| `results/pe0/dependency_chain_w3/` | PASS | 612 | 612 | 10 | 5,120 | 0.13072 | 27 | 3,568 | 3,824 | 0.62745 | 1 |
| `results/pe0/dependency_chain_read_latency_2_link/` | PASS | 689 | 689 | 10 | 5,120 | 0.11611 | 27 | 4,720 | 4,976 | 2.22932 | 1 |
| `results/pe0/full_fresh_injected_stalls_w3/` | PASS | 550 | 550 | 14 | 14,336 | 0.40727 | 47.143 | 10,752 | 14,336 | 13.03273 | 2 |
| `results/pe0/full_fresh_width_limited_link_w2/` | PASS | 541 | 541 | 14 | 14,336 | 0.41405 | 35 | 10,752 | 14,336 | 13.24954 | 1 |
| `results/pe0/split_bursty_link_credits_w2/` | PASS | 1,148 | 1,148 | 20 | 10,240 | 0.13937 | 31 | 12,800 | 12,800 | 6.6899 | 1 |
| `results/pe0/irregular_tiles_gated_link_w3/` | PASS | 802 | 802 | 12 | 1,648 | 0.03211 | 18.667 | 5,296 | 4,184 | 3.83042 | 1 |
| `results/pe0/special_values_w2/` | PASS | 343 | 343 | 12 | 2,918 | 0.13293 | 22.083 | 6,504 | 8,472 | 10.54227 | 1 |
| `results/pe0/full_fresh_bursty_link_w0/` | PASS | 659 | 659 | 14 | 14,336 | 0.33991 | 35.857 | 7,168 | 15,872 | 10.87709 | 1 |
| `results/pe0/baseline_16x16_full_fresh_binary_d128/` | PASS | 4,385 | 4,385 | 48 | 393,216 | 0.35029 | 67 | 196,608 | 196,608 | 22.41824 | 1 |
| `results/pe0/baseline_16x16_full_fresh_binary_d256/` | PASS | 6,227 | 6,227 | 48 | 393,216 | 0.24667 | 67.333 | 196,608 | 196,608 | 15.78674 | 1 |

Evidence class: RTL-SIMULATED (C++ harness). Each directory holds config.yaml, manifest.json, summary.json, counters.json, tile_metrics.csv, events.jsonl.gz, perfetto.json and simulation.log.
<!-- /GEN -->

## PE-1.3: statistics of the bidirectional DMA (`BD` lines)

The C++ harness prints them when the extended interconnect or the L1 model is in use; they are not counters of the imported bench and are
kept apart from the `CNT` catalog above (`results/pe1_3/*_counters.json.gz` holds both per run). Source: the RTL's observation outputs and
the behavioural L1 model's, sampled every cycle.

| Group | Names | Meaning |
|---|---|---|
| Execution | `total_cycles`, `egress_first_cycle`, `egress_last_cycle` | the cycle of the last tile commit or read-out completion, whichever is later; `CNT cycles` keeps its historical meaning (last tile commit) |
| Read-out throughput | `egress_descriptors`, `egress_words`, `dma_out_busy_cycles`, `dma_out_read_grants` | words out of L0; cycles in which the engine holds a descriptor |
| Waiting, by kind | `dma_out_arbitration_wait_lane_cycles`, `dma_out_own_bank_conflict_lane_cycles`, `dma_out_credit_wait_cycles`, `egress_backpressure_cycles`, `egress_stall_destination_unavailable`, `egress_stall_receive_fifo_full`, `egress_stall_no_write_request`, `egress_head_of_line_cycles` | docs/26, "four kinds of waiting" |
| Read arbitration per client | `read_<matrix,vector,dma_out>_request_bank_cycles`, `_wait_bank_cycles`, `_grants`, `_wait_max`, `_wait_hist_0..6` | per bank and cycle: a client asked / asked and was not granted; the longest wait of a request; waits of 0, 1, 2-3, 4-7, 8-15, 16-31, 32+ cycles at the grant |
| Occupancy | `response_store_max` / `_sum`, `reserved_max` / `_sum`, `stored_plus_reserved_max`, `response_capacity`, `egress_fifo_max` / `_sum`, `l1_receive_fifo_max`, `l1_outstanding_write_requests_max` | words stored, slots reserved and not yet filled, their sum against the capacity |
| Latency | `commit_latency_sum` / `_words` / `_max`, `completion_after_commit_sum` / `_max`, `descriptor_latency_sum` / `_max`, `descriptor_eligible_wait_sum` | link transfer to commit in L1; last commit to completion; acceptance to completion; eligible to accepted |
| Overlap | `load_cycles`, `compute_cycles`, `store_cycles`, `load_compute_cycles`, `load_store_cycles`, `compute_store_cycles`, `load_compute_store_cycles` | cycles in which the DMA into L0, the matrix engine, the read-out are busy, alone and together |
| Scheduling | `tile_wait_read_out_p0/1`, `ingress_source_unavailable_cycles`, `ingress_credit_starved_cycles` | a tile waits for the read-out of its result buffer; the L1 source could not offer words |
| Checks | `dropped_responses`, `ignored_acknowledgments`, `source_written_while_read`, `refused_descriptors`, `l1_bytes_checked`, `l1_bytes_wrong` | zero in every legal run (the harness fails otherwise) |

Per-descriptor events (`egress_descriptors.csv`: eligible, accepted, first read grant, source released, first and last word on the link, last
commit, completion) and per-cycle signals (`bidir_cycles.csv.gz`) are written for the trace experiments, with a Perfetto timeline of the
read-out path (`perfetto_dma.json`).
