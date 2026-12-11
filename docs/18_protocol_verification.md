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
