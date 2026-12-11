# 18. Protocol verification

What checks the contract of docs/15 to 17, and what each kind of evidence is worth.

```text
 spec/memory_contract.yaml, spec/dma_descriptor.yaml
        |                         |                               |                                  |
 reference (Python)        RTL monitors (rtl/interfaces)     formal harnesses (formal/contracts)   address / descriptor functions
 memory_contract.py        rv / ct / completion              around UNCHANGED l0_dma, l0_ingress   Python = C++ = SystemVerilog
        |                         |                               |
 checks transaction logs   bound in the simulation top:      BMC (+ attempted induction),
 of both protocol benches  every run of pe_sim, both          seeded bugs must fail
 (C++ = SV, same stimulus) protocol benches; seeded bugs
```

## 1. Contract monitors on the RTL (simulation)

Three monitors, written once and used in simulation and in formal: `rv_monitor` (RV2, RV3; request / grant lanes too),
`ct_monitor` (CT1 to CT4), `completion_monitor` (CP1 to CP4). They are bound into `matrix_subsystem_top` under
`PE_PROTOCOL_MONITORS` on eighteen channels and reported by `pe_sim` and by both protocol benches. **They are simulation-only: they
are in no synthesis job and add no hardware, latency or area.** No adapter was added to any existing interface.

Over the whole regression (every run of the four suites, C++ harness):

<!-- GEN:pe11_regression -->
| suite | runs | cycles equal to PE-0 (both harnesses) | C++ = SV in every output | final memory mismatches | transfers seen by the contract monitors | monitor violations | runs where the only violation is the historical gated sender (CT4) | unexplained differences |
|---|---|---|---|---|---|---|---|---|
| baseline | 6 | 6 of 6 | 6 of 6 | 0 | 389,136 | 0 | 0 | 0 |
| regress | 90 | 90 of 90 | 90 of 90 | 0 | 390,163 | 293 | 8 | 0 |
| validate | 88 | 88 of 88 | 88 of 88 | 0 | 4,124,647 | 820 | 7 | 0 |
| pe_point | 2 | 2 of 2 | 2 of 2 | 0 | 202,008 | 0 | 0 | 0 |

Per run: `results/pe1_1/regression.csv` (before = `results/pe0/reproduction/*.csv` at the tag; the stimulus is unchanged). Evidence: RTL-SIMULATED.
<!-- /GEN -->

Reading: every RTL-produced channel (operand beats, result rows, FIFO to writer, write and read lanes of every client, the DMA source
stream, the ingress consumer side, DMA completion) is clean in every run. The only violations are on the **producer side of the link**
in runs with the historical gated sender of the harness, which withdraws untaken words when its window closes (docs/15): a behavioural
model, not RTL. That the monitors can fire is shown by seeded RTL bugs (`tests/protocol/test_ready_valid.py`: an ingress that accepts
beyond its width, a DMA lane that withdraws its request, a completion before the last commit).

## 2. Protocol scenarios in two benches

`tools/protocol.py` generates one stimulus file per scenario (explicit SplitMix64 state; SHA-256 recorded); `sim/cpp/proto_sim.cpp` and
`sim/sv/protocol/tb_proto.sv` replay it on `matrix_subsystem_top` with the engine idle and write the same transaction log; the logs
must be identical; `memory_contract.check_log` checks acceptance, commit, completion, ordering, final memory, link width, dependency
release, collisions and the monitors. Compared per scenario: accepted transactions, committed transactions, completion events and the
final memory contents.

<!-- GEN:pe11_protocol -->
| scenario | what | `proto` | `proto_b8` | descriptors completed / accepted | DMA words committed | most link words in a cycle | same-address collisions | resets | monitor violations | stimulus SHA-256 (4 banks) |
|---|---|---|---|---|---|---|---|---|---|---|
| `continuous_transfer` | one descriptor, the link offers its full width every cycle | PASS, logs identical | PASS, logs identical | 1 of 1 | 48 | 4 | 0 | 0 | 0 | `e0cf9048a32f` |
| `single_beat_transfers` | eight descriptors of one word each, a word offered every third cycle | PASS, logs identical | PASS, logs identical | 8 of 8 | 8 | 1 | 0 | 0 | 0 | `92aa16c02108` |
| `multi_beat_partial_final_beat` | 37 words on a link of 4 words per cycle: nine full beats and a final beat of one word | PASS, logs identical | PASS, logs identical | 1 of 1 | 37 | 4 | 0 | 0 | 0 | `6000bbbe4133` |
| `width_limited_link` | the same transfer on a link limited to one and to two words per cycle (cfg_pw below the port width) | PASS, logs identical | PASS, logs identical | 1 of 1 | 40 | 2 | 0 | 0 | 0 | `568588a107d4` |
| `randomized_backpressure` | random offers of 0 to 4 words; the external writer writes into the same banks, the vector client reads and writes: the DMA's lanes wait for grants | PASS, logs identical | PASS, logs identical | 2 of 2 | 64 | 4 | 0 | 0 | 0 | `367e4eba34d4` |
| `long_stall` | the link offers nothing for 200 cycles in the middle of a transfer | PASS, logs identical | PASS, logs identical | 1 of 1 | 40 | 4 | 0 | 0 | 0 | `4b3861b17b39` |
| `back_to_back_descriptors` | six descriptors offered at once: the descriptor channel is backpressured by the DMA's queue and each offer is held | PASS, logs identical | PASS, logs identical | 6 of 6 | 72 | 4 | 0 | 0 | 0 | `63bc255cd484` |
| `address_boundaries` | a transfer that ends on the last word of L0, and regions of one bank and of half the banks | PASS, logs identical | PASS, logs identical | 3 of 3 | 36 | 4 | 0 | 0 | 0 | `d1cb6e7add8c` |
| `same_bank_conflicts` | the DMA, the external writer and the vector client all write into bank 1; one write per bank and cycle | PASS, logs identical | PASS, logs identical | 1 of 1 | 24 | 4 | 0 | 0 | 0 | `ebf4d25acff7` |
| `concurrent_refill_and_vector_traffic` | refill of one region while the vector client reads another and writes a third | PASS, logs identical | PASS, logs identical | 2 of 2 | 64 | 2 | 0 | 0 | 0 | `2e39166ffc41` |
| `dependent_consumer_release` | a vector operation that depends on a refill: it is offered only after the descriptor completed, reads the region from the next cycle on and gets the new data (read after write, MO2, MO5) | PASS, logs identical | PASS, logs identical | 2 of 2 | 40 | 2 | 0 | 0 | 0 | `ec1e65b65f4f` |
| `same_address_hazard` (negative test) | NOT A LEGAL SCHEDULE: the external writer rewrites words the vector client is reading at the same time. The contract leaves the data read undefined; the checker must report the collisions | PASS, logs identical | PASS, logs identical | 1 of 1 | 32 | 4 | 3 | 0 | 0 | `decff1273b4c` |
| `completion_ordering` | descriptors of 1, 20, 2 and 9 words: completions in acceptance order, each with its last commit | PASS, logs identical | PASS, logs identical | 4 of 4 | 32 | 4 | 0 | 0 | 0 | `439c14b2160e` |
| `reset_during_idle` | a reset with nothing in flight, then a transfer | PASS, logs identical | PASS, logs identical | 1 of 1 | 24 | 4 | 0 | 1 | 0 | `b44fc5e51d9d` |
| `reset_during_active_transfer` | a reset in the middle of a transfer: the descriptor is lost without completion, committed words stay; the transfer is issued again and completes | PASS, logs identical | PASS, logs identical | 2 of 4 | 78 | 4 | 0 | 1 | 0 | `771f05dc464d` |
| `sender_exceeds_width` (negative test) | NOT A LEGAL SENDER: it offers four words per cycle on a link configured for two. The ingress must accept two and lose nothing; the checker must report the sender | PASS, logs identical | PASS, logs identical | 1 of 1 | 40 | 2 | 0 | 0 | 0 | `f4edfd1cfa38` |

Hardware points: `proto`: 4 banks x 8 B x 64, link port 4 words, ingress 16 words, write bound 4; `proto_b8`: 8 banks x 8 B x 32, link port 4 words, ingress 16 words, write bound 4. Columns after the verdicts are those of the four-bank run. Evidence: RTL-SIMULATED in both benches; checked by the functional reference.
<!-- /GEN -->

Coverage of the required cases: continuous, single-beat and multi-beat transfers, a partial final beat, randomized backpressure, a
long stall, back-to-back descriptors, address boundaries, same-bank conflicts, a same-address hazard (negative), concurrent refill
with other traffic, reset during idle and during an active transfer, completion ordering, dependent consumer release. Illegal
alignment is rejected by the reference (`check_transfer`) and has no hardware test: the hardware has no way to express it.
**Concurrent refill and result writeback** needs tiles and is exercised by the workload harness instead: every run of the suites with
a DMA has both, with the monitors on.

That the checker sees what it claims: `tests/protocol/test_completion.py` tampers with real logs (a dropped commit, an early
completion, a duplicated commit, changed data, a wrong read value, an over-wide beat) and requires the matching rule to be reported.

## 3. Formal

<!-- GEN:pe11_formal -->
| check | module | property | bounded model checking | k-induction |
|---|---|---|---|---|
| dma_write_side (new) | `rtl/dma/l0_dma.v` | l0_dma: write lanes hold word, address and data until granted (RV2, RV3); the source stream is never over-taken (CT1, CT2); completion exactly with the last commit, in order (CP1 to CP4) | PASS to depth 14 | NOT ESTABLISHED (k = 8) |
| ingress_buffer (new) | `rtl/dma/l0_ingress.v` | l0_ingress: never accepts more than offered, than the physical width or than its room (CT1 to CT3); no overflow or underflow; conservation; order, no loss, no duplication of a watched word | PASS to depth 14 | NOT ESTABLISHED (k = 8) |
| write_arbiter (PE-0, re-run) | `rtl/memory/l0_warb.v` | l0_warb NWC=3 WBND=4 AGW=4 | PASS to depth 40 | PASS (k = 9) |
| write_arbiter (PE-0, re-run) | `rtl/memory/l0_warb.v` | l0_warb NWC=4 WBND=8 AGW=5 | PASS to depth 40 | PASS (k = 14) |
| write_arbiter (PE-0, re-run) | `rtl/memory/l0_warb.v` | l0_warb NWC=4 WBND=16 AGW=8 | PASS to depth 40 | PASS (k = 22) |
| write_arbiter (PE-0, re-run) | `rtl/memory/l0_warb.v` | l0_warb NWC=3 WBND=0 AGW=4 | PASS to depth 40 | PASS (k = 5) |
| write_arbiter (PE-0, re-run) | `rtl/memory/l0_warb.v` | l0_warb NWC=2 WBND=1 AGW=3 | PASS to depth 40 | PASS (k = 5) |
| write_arbiter (PE-0, re-run) | `rtl/memory/l0_warb.v` | l0_warb NWC=4 WBND=1 AGW=4 | PASS to depth 40 | PASS (k = 7) |
| write_arbiter (PE-0, re-run) | `rtl/memory/l0_warb.v` | l0_warb NWC=3 WBND=4 AGW=4, the bank may not write (no bound claimed) | PASS to depth 40 | PASS (k = 9) |
| write_arbiter (PE-0, re-run) | `rtl/memory/l0_warb.v` | l0_warb NWC=2 WBND=1 AGW=3, the bank may not write (no bound claimed) | PASS to depth 40 | PASS (k = 5) |
| semaphore_engine (PE-0, re-run) | `rtl/control/sem_engine.v` | sem_engine (design) | PASS to depth 12 | not attempted |
| semaphore_engine (PE-0, re-run) | `rtl/control/sem_engine.v` | sem_engine banked | PASS to depth 12 | not attempted |
| semaphore_engine (PE-0, re-run) | `rtl/control/sem_engine.v` | sem_engine no combining | PASS to depth 12 | not attempted |

Seeded bugs (each must make its check fail):

| check | seeded bug | detected |
|---|---|---|
| dma_write_side | completion when the last word has entered a lane register, before it is committed | yes |
| dma_write_side | a write lane withdraws its request without a grant | yes |
| dma_write_side | the data of a waiting write lane changes | yes |
| dma_write_side | the DMA takes words beyond the end of its descriptor | yes |
| ingress_buffer | acceptance exceeding the physical interface width | yes |
| ingress_buffer | a full buffer accepts (data loss under backpressure) | yes |
| ingress_buffer | a word is skipped when the buffer is read while full (reordering / loss) | yes |
| ingress_buffer | environment rule removed: the reader takes more words than are presented (underflow) | yes |
| write_arbiter | seeded bug: the age of a client is not cleared by its grant (age counter never reset) (must FAIL) | yes |
| write_arbiter | seeded bug: the age counter wraps instead of saturating (overflow); checked without the assumption that the bank always writes (must FAIL) | yes |
| write_arbiter | seeded bug: among the clients that have waited the bound the first one found wins, not the oldest (must FAIL) | yes |
| write_arbiter | seeded bug: a client that has waited the bound is not promoted (starvation by a higher level) (must FAIL) | yes |
| write_arbiter | seeded bug: client 0 is selected whenever it asks, beside the winner (must FAIL) | yes |
| semaphore_engine | seeded bug: duplicate consumption (must FAIL) | yes |
| semaphore_engine | seeded bug: post / decrement collision (must FAIL) | yes |

Not verified formally:

- induction for the DMA write side and the ingress buffer (the harnesses carry no invariants over internal state)
- result writer l0_wback, L0 readers, the vector client and the banked interconnect: simulation monitors only
- no premature dependency release: the releasing logic is behavioural (harness); checked in simulation, not formally
- ready / valid of the descriptor channels under a held offer inside the full subsystem (formal on l0_dma alone; simulation in the protocol benches)
- deadlock freedom or liveness of the memory subsystem or the PE

Tools: Yosys 0.71+post (git sha1 5628c13240f670b97aaaca3d47940c4afb8ff572, Release, AppleClang clang++ 21.0.0.21000401); Z3 version 5.5.0 - 64 bit.
<!-- /GEN -->

What the classes mean here:

| Class | What it is in this repository |
|---|---|
| Bounded model checking | no violation in any input sequence up to the depth from reset, for the reduced-size module under the harness's assumptions |
| Inductive proof | holds in every reachable state. Established for the write arbiter (PE-0). **Not established for the two new harnesses**: a k-induction step starts from an arbitrary state, and these harnesses have no invariants tying the monitors' state to the module's internal state (the RTL is unchanged and Yosys has no hierarchical references to state them). The failing step is not a counterexample from reset |
| Simulation assertions | the monitors and the harness checks, in the runs that were simulated |
| Environmental assumptions | per harness, in its header: reset first; a descriptor names at least one word; the identity address space (DMA); a bank grants only a lane that asks; the reader takes no more than is presented; the sender obeys CT4 |
| Not verified | listed above |

Priorities of the brief against evidence: (1) payload stability - formal for DMA lanes, simulation elsewhere; (2) no acceptance
without a handshake - formal for the ingress (count conservation) and by construction of the monitors; (3) no duplication, (4) no
loss, (5) no overflow / underflow, (6) ordering - formal for the ingress buffer (watched word, conservation), simulation for the rest;
(7) completion only after the destination commit - formal for `l0_dma`; (8) no premature dependency release - simulation only (the
releasing logic is behavioural); (9) bounded arbitration waiting under explicit eligibility - the PE-0 proof of `l0_warb`, re-run.

No property was weakened and no reference changed to make a check pass. Two changes were made for tractability and are assumptions,
stated in the harness: reduced sizes, and the identity address space in the DMA harness (the region mapping is a multiplication).

## 4. Cross-version and cross-bench limits

- The protocol benches and the workload harness give identical results under Verilator 5.020 (CI) and 5.054; the phase-4 `tb_fwd`
  does not, for the reason found in docs/20; its deterministic successor does.
- Formal results are for Yosys 0.71 / z3 on the developer machine and for the OSS CAD Suite in CI (quick depth).
- The reset scenarios exist only at the protocol level; the workload harness has no mid-run reset.

## PE-1.3: verification of the bidirectional DMA and of the read arbitration

Four kinds of evidence, kept apart: **inductive proofs** (hold in every reachable state of the reduced-size module under the stated
assumptions), **bounded proofs** (no violation from reset up to a depth), **simulation** (RTL against models, references and monitors), and
**analytical assumptions** (stated, not checked by a tool).

### Simulation

| Vehicle | What is compared | Result table |
|---|---|---|
| Unit bench `sim/top/dmao_unit_top.sv` (engine, interconnect, banks; synthetic traffic and L1 model) | the per-cycle trace of the RTL (requests and grants of every read lane, egress count and take, events, occupancy, reservations) against the cycle model `model/cycle/dmao_model.py`; the L1 image against the functional reference | below |
| Protocol pair `sim/cpp/bidir_sim.cpp`, `sim/sv/protocol/tb_bidir.sv` on the subsystem top with the L1 model | the two logs byte for byte; the log against contract version 2 (`model/reference/bidir_contract.py`): acceptance and refusal, L1 write requests, order and data of the egress stream, commits, completion exactly once on the right acknowledgment and never before the last commit, source release, reservation, final L0 and L1 images, monitors | below |
| Workload harness `sim/cpp/pe_sim.cpp` (C++ only for the new parts) | its own checks every cycle (completion after commit, order, source regions not written, no dropped response, no ignored acknowledgment, expected L1 image); the final L0 and L1 images against `model/reference/pe_ref.py` and `model/reference/bidir_ref.py`; the RTL monitors | docs/27 |
| Interconnect equivalence | every counter and raw file of the workload harness with `l0_banked_rx` against the imported `l0_banked` | docs/26 |

<!-- GEN:pe13_unit -->
| issue | policy | hardware points | runs | trace identical to the cycle model | L1 image = functional reference | all descriptors complete |
|---|---|---|---|---|---|---|
| ordered | R0 | 3 | 51 | 51 | 51 | 51 |
| ordered | R1 | 5 | 85 | 85 | 85 | 85 |
| ordered | R2 | 3 | 51 | 51 | 51 | 51 |
| ordered | R3 | 9 | 153 | 153 | 153 | 153 |
| tagged | R0 | 3 | 51 | 51 | 51 | 51 |
| tagged | R1 | 6 | 102 | 102 | 102 | 102 |
| tagged | R2 | 3 | 51 | 51 | 51 | 51 |
| tagged | R3 | 11 | 187 | 187 | 187 | 187 |
<!-- /GEN -->

<!-- GEN:pe13_protocol -->
| hardware point | scenarios | pass (reference checker) | C++ and SV logs identical | words into L0 | words out of L0 | completions in / out | refused descriptors | ignored acknowledgments (declared scenario) | monitor violations in legal scenarios |
|---|---|---|---|---|---|---|---|---|---|
| ordered_r3 | 20 | 20 | 20 | 793 | 1203 | 38 / 58 | 5 | 2 | 0 |
| tagged_r3_fifo8 | 20 | 20 | 20 | 793 | 1203 | 38 / 58 | 5 | 2 | 0 |
| ordered_r1_lat2 | 20 | 20 | 20 | 793 | 1203 | 38 / 57 | 5 | 2 | 0 |
| tagged_r0_b8 | 20 | 20 | 20 | 785 | 1193 | 38 / 58 | 5 | 2 | 0 |
| ordered_r2_lat4_2lanes | 20 | 20 | 20 | 793 | 1141 | 38 / 56 | 5 | 1 | 0 |
<!-- /GEN -->

<!-- GEN:pe13_scenarios -->
| scenario | what | cycles (development point) | legal |
|---|---|---|---|
| dma_in_only | three transfers from L1 into L0 | 34 | yes |
| dma_out_only | three read-out descriptors of static L0 regions | 48 | yes |
| concurrent_in_and_out | transfers into L0 and read-out of other regions at the same time | 37 | yes |
| short_and_long | descriptors of 1, 2, 37, 3, 1 and 20 words back to back in both directions | 40 | yes |
| partial_final_word | read-out lengths that end inside a word (1, 3 and all but one valid bytes) and final beats that are not full | 26 | yes |
| producer_consumer_chain | L1 to L0 to L1: each read-out waits for the completion of the transfer that fills its region (MO5) | 44 | yes |
| bank_conflicts | ADVERSARIAL: the read-out reads one bank only, the operand reader, the vector client, the DMA and the external writer use the same banks | 98 | yes |
| matrix_and_vector_readers | read-out while the operand reader and the vector client read: three read clients at every bank | 123 | yes |
| everything_at_once | both DMA directions, operand reader beats, vector reads, external writes | 94 | yes |
| destination_backpressure | the destination takes words in 3 of every 11 cycles and stalls for 300 cycles | 386 | yes |
| destination_random | seeded random destination availability and a receive FIFO of 5 words that commits one word per cycle after 9 cycles | 221 | yes |
| slow_l1 | L1 latencies of 32 cycles in both directions and one outstanding request each way | 414 | yes |
| narrow_links | one word per cycle in each direction | 56 | yes |
| shared_link | one link of two words per cycle shared by the two directions | 95 | yes |
| ingress_credits_and_bursts | L1 sends against credits that return after 6 cycles, in windows of 5 of every 17 cycles | 98 | yes |
| refused_descriptors | read-out descriptors with no words, an illegal region, a run that leaves L0, too many valid bytes: refused, nothing moved, no completion; the legal ones between them complete | 25 | yes |
| queue_backpressure | ten descriptors per direction offered at once: the descriptor queues and the limit of started descriptors hold them | 84 | yes |
| reset_during_transfers | a reset in the middle of both transfers: nothing completes, nothing in flight survives; both are issued again and complete (L1 flushes with the PE: the contract) | 80 | yes |
| reset_stale_acknowledgment | NOT A LEGAL L1: it keeps committing and acknowledging across the reset of the PE. The acknowledgment of the old epoch must be ignored; the descriptors issued again complete on their own acknowledgments | 136 | no: the checker must report it |
| write_into_read_out_region | NOT A LEGAL SCHEDULE: the external writer rewrites words a read-out descriptor is reading. The checker must report it; the data moved are not checked | 40 | no: the checker must report it |
<!-- /GEN -->

The new RTL monitors (`pm2` outputs of the top, simulation only): ready / valid on the read-out descriptor channel, on the L1 write request
and on the read-out's read lanes; count / take on the egress stream (consumer and producer rules); `out_completion_monitor` (CP1 to CP4 for
direction 1). Two scenarios are declared illegal and exist to show that a violation is reported: an L1 that acknowledges across a reset, and
a write into a region that is being read out.

What the SV side does not cover: matrix workloads with the read-out engine. The SV subsystem bench is imported and is not edited; the
workload harness's new parts exist in C++ only. The protocol pair drives the same top, including operand-reader beats, the vector client,
both DMA directions and resets, with the matrix engine idle.

### Formal: equivalence of the ingress organisations A and C

<!-- GEN:pe13_formal_miter -->
| check | what is checked (reduced size) | bounded | depth | induction | seconds (bounded / induction) |  |
|---|---|---|---|---|---|---|
| miter_bounded_8_2 | BOUNDED. A and C, 8 words, port of 2 words in and out, resets in any cycle: accepted count, presented count, free space, level and every presented word equal in every cycle up to the depth | PASS | 8 | - | 38.7 / - | as expected |
| miter_bounded_16_4 | BOUNDED. A and C at the candidate's shape (16 words, four lanes, port of 4 words in and out; one-byte words), resets in any cycle: the same comparison | PASS | 6 | - | 125.0 / - | as expected |
| miter_lemma_8_2 | INDUCTIVE, part 1 of 2. A and C, 8 words, port of 2, 1-byte words: control comparison, A's pointer invariants, C's lane invariants and the queue mapping of an arbitrary slot | PASS | 3 | PASS (k = 1) | 0.1 / 3.5 | as expected |
| miter_outputs_8_2 | INDUCTIVE, part 2 of 2. A and C, 8 words, port of 2, 1-byte words: every presented word equal, from the mapping of the entries that can be presented (part 1 proves it for every slot) - a statement about one state | PASS | 3 | PASS (k = 1) | 0.1 / 1.0 | as expected |
| miter_lemma_16_4 | INDUCTIVE, part 1 of 2. A and C, 16 words, port of 4, 1-byte words (the candidate's shape): control comparison, A's pointer invariants, C's lane invariants and the queue mapping of an arbitrary slot | PASS | 3 | PASS (k = 1) | 0.2 / 96.4 | as expected |
| miter_outputs_16_4 | INDUCTIVE, part 2 of 2. A and C, 16 words, port of 4, 1-byte words (the candidate's shape): every presented word equal, from the mapping of the entries that can be presented (part 1 proves it for every slot) - a statement about one state | PASS | 3 | PASS (k = 1) | 0.3 / 12.7 | as expected |
| miter_lemma_16_4_w8 | INDUCTIVE, part 1 of 2. A and C, 16 words, port of 4, 8-byte words: control comparison, A's pointer invariants, C's lane invariants and the queue mapping of an arbitrary slot | PASS | 3 | PASS (k = 1) | 2.1 / 393.5 | as expected |
| miter_outputs_16_4_w8 | INDUCTIVE, part 2 of 2. A and C, 16 words, port of 4, 8-byte words: every presented word equal, from the mapping of the entries that can be presented (part 1 proves it for every slot) - a statement about one state | PASS | 3 | PASS (k = 1) | 2.6 / 463.9 | as expected |
| miter_lemma_32_4 | INDUCTIVE, part 1 of 2. A and C, 32 words, port of 4, 1-byte words: control comparison, A's pointer invariants, C's lane invariants and the queue mapping of an arbitrary slot | PASS | 3 | PASS (k = 1) | 0.3 / 366.9 | as expected |
| miter_outputs_32_4 | INDUCTIVE, part 2 of 2. A and C, 32 words, port of 4, 1-byte words: every presented word equal, from the mapping of the entries that can be presented (part 1 proves it for every slot) - a statement about one state | PASS | 3 | PASS (k = 1) | 0.5 / 41.8 | as expected |
<!-- /GEN -->

- **Bounded** checks compare everything directly, with resets in any cycle. Their depth is small: without a relation between the two
  memories the solver's time grows about tenfold per two cycles.
- The **inductive** proof is compositional. Part 1 proves, by induction, the control comparison together with the invariants of both
  organisations and the queue mapping for one arbitrary, constant slot of A's array (a word is written once into its slot in either
  organisation and never moves, so the statement for one slot is inductive, and it holds for every slot because the slot is arbitrary).
  Part 2 proves that the presented words are equal in any state in which the mapping holds for every slot. Together: equal accepted counts,
  presented counts, free space, level and presented words in every reachable state. Reset behaviour is covered by the base case (both start
  empty) and by the bounded checks with resets in any cycle; the inductive runs have one reset at the start.
- **What is established and what is not** is in the table: a size whose two parts both say `PASS` under induction is proved for that
  size; `TIMEOUT` or `UNKNOWN` means the solver did not finish within its budget, not that a difference was found. The organisations never
  inspect the data, so the result for one-byte words carries to wider words by a data-independence argument, which is **analytical**: no
  tool checked it here. The remaining risk is a width-dependent indexing defect; the PE-1.2 unit bench (64-byte words among its
  geometries) and every RTL comparison of PE-1.2 and PE-1.3 found none.
- A's state is read through a copy of `l0_ingress.v` with three observation outputs, made by `formal/pe1_3.py`, which checks that the copy
  differs from the imported file by nothing else.

### Formal: read-out engine

<!-- GEN:pe13_formal_dmao -->
| check | what is checked (reduced size) | bounded | depth | induction | seconds (bounded / induction) |  |
|---|---|---|---|---|---|---|
| dmao_invariants_ordered | ordered issue (2 lanes of 2 words): per lane stored + reserved <= capacity, indices agree with counts (no overflow, no underflow), queue counters in range, no completion without a started descriptor; responses arbitrary | PASS | 14 | PASS (k = 1) | 0.5 / 0.1 | as expected |
| dmao_invariants_ordered_4x4 | ordered issue at the candidate's shape (4 lanes of 4 words): the same invariants | PASS | 10 | PASS (k = 1) | 0.6 / 0.3 | as expected |
| dmao_invariants_tagged | tagged issue (reorder buffer of 4): allocated <= capacity, valid and in-flight slots inside the allocated window and disjoint, a slot reserved for one word, every request and word in flight holds a slot; responses arbitrary | PASS | 14 | PASS (k = 1) | 3.1 / 0.4 | as expected |
| dmao_invariants_tagged_8 | tagged issue, 4 lanes, reorder buffer of 8: the same invariants | PASS | 8 | PASS (k = 1) | 8.0 / 96.8 | as expected |
| dmao_invariants_ordered_fifo | ordered issue with candidate C as egress FIFO (4 words): the engine's invariants and the FIFO's lane invariants together | PASS | 12 | PASS (k = 1) | 1.8 / 0.2 | as expected |
| dmao_contract_ordered | BOUNDED. ordered issue: order and data of the egress stream, refusal, L1 write request, completion on arbitrary acknowledgments, stale responses, resets in any cycle. Depth 10 covers the whole life of short descriptors (acceptance to completion in 7 cycles) | PASS | 10 | - | 57.0 / - | as expected |
| dmao_contract_tagged | tagged issue: the same contract | PASS | 10 | - | 77.9 / - | as expected |
| dmao_contract_ordered_lat2 | ordered issue, read latency 2: the same contract | PASS | 10 | - | 27.4 / - | as expected |
| dmao_contract_tagged_fifo | tagged issue with an egress FIFO of 2 words: the same contract | PASS | 10 | - | 31.5 / - | as expected |
| dmao_contract_ordered_deep | ordered issue, legal descriptors only, no reset after the first: the same contract two cycles deeper (the solver time grows steeply with the depth; reported as it comes out) | PASS | 12 | - | 889.7 / - | as expected |
<!-- /GEN -->

- The **invariants** are stated inside the module (`ifdef FORMAL_DMAO`) and are proved by induction with **nothing assumed about the
  responses**: any lane may carry a response with any tag in any cycle. They are the reservation rule RS1 (stored + reserved never above
  the capacity, per lane or for the reorder buffer), the agreement of indices and counts (no overflow, no underflow), and the consistency of
  the valid, in-flight and requested slots.
- The **contract harness** (`formal/pe1_3/dmao_contract.sv`) is bounded. Its environment is free: any descriptor, any grant pattern, a
  response pipeline that is not reset, any link consumption, any acknowledgment in any cycle, resets in any cycle. It checks order and data
  of the egress stream, refusal, the L1 write request and, through `out_completion_monitor`, completion. Its depth covers the whole life of
  short descriptors; order across longer sequences is covered by simulation, not by this proof.
- **Not proved by induction:** order and data of the stream, and completion. A proof would need the relation between the harness's
  reference stream and the contents of the response store; it was not attempted.

### Formal: read arbiter

The table is in docs/26. Safety (one client, one that asks) is inductive for every policy; the bounds on waiting are inductive for R1 and R3
(and for R0 with two clients, R2's first client); the absence of a bound for R2's lower clients and for R0's middle client is shown by
counterexamples. All of it under the two assumptions of docs/26, for one bank.

### Seeded bugs

Each of the ten classes is a mutation of the RTL that a named formal check must refute **and** that the simulation must detect (the unit
bench: the RTL's trace then differs from the cycle model's, or the L1 image from the functional reference, or the run does not finish).

<!-- GEN:pe13_bugs -->
| bug class | mutation | formal checks (bounded / induction) | refuted by formal | detected by simulation (unit bench against the cycle model and the functional reference) |
|---|---|---|---|---|
| early completion | a descriptor completes when its last word has left on the link, without the acknowledgment of the commit | dmao_contract_ordered: FAIL | yes | yes |
| duplicate completion | the completed descriptor is not removed: the next acknowledgment with its identifier completes it again | dmao_contract_ordered: FAIL | yes | yes |
| missing response reservation | ordered issue: a read is requested without a free slot in its lane store | dmao_invariants_ordered: FAIL; dmao_contract_ordered: FAIL | yes | yes |
| response tag corruption | tagged issue: the tag sent with a read request is not the reserved slot | dmao_invariants_tagged: PASS / PASS; dmao_contract_tagged: FAIL | yes | yes |
| response reordering | ordered issue: the lane stores are read out in the wrong lane order | dmao_contract_ordered: FAIL | yes | yes |
| dropped responses | ordered issue: a response of lane 1 is counted and its word is not stored | dmao_contract_ordered: FAIL | yes | yes |
| illegal response acceptance after reset | a response is taken although nothing is in flight on its lane (a response that survived a reset) | dmao_invariants_ordered: FAIL; dmao_contract_ordered: PASS | yes | not applicable: needs a response that survives a reset: the unit bench resets the memory with the engine; shown in the formal harness, whose response pipeline is not reset |
| credit overflow | tagged issue: one slot more than the reorder buffer has is allocated | dmao_invariants_tagged: FAIL; dmao_contract_tagged: FAIL | yes | yes |
| arbitration starvation | R3: a client that has waited the bound is not promoted | rarb_wait_R3_b4: FAIL | yes | yes |
| incorrect destination address | the L1 write request carries another address than the descriptor's | dmao_contract_ordered: FAIL | yes | yes |
<!-- /GEN -->

### Limits

- Reduced sizes in every formal check; nothing here is a proof about the memory subsystem or the PE.
- The formal results are for Yosys 0.71 / z3 on the developer machine; CI runs the arbiter group, the engine invariants and the smallest
  equivalence proof with the OSS CAD Suite.
- No global deadlock-freedom statement (docs/26).
