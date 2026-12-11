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
