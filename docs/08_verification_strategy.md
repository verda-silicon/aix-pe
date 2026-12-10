# 08. Verification strategy

## What checks what

```text
 numerics.py (bit-accurate reference) ----> expected rows of every tile ---+
                                                                           v
 workload ---> SV bench  (tb_mxs.sv)  --+--> identical outputs? <--+   every row checked at the engine output,
          \--> C++ harness (pe_sim)  ---+                          |   at the FIFO output and as written to L0;
                     |                                             |   final memory against the expected image
                     +--> cycles, tile completions == cycle model -+
                     +--> == the cycles aix-arch recorded
 seeded RTL bugs ---> both harnesses must fail          l0_warb, sem_engine ---> formal (BMC, k-induction)
```

| Layer of evidence | What | Command |
|---|---|---|
| Provenance | imported files unmodified | `make provenance` |
| RTL lint | both tops, every configuration, with and without probes | `make lint` |
| Unit tests | configuration and generated definitions, workload format and round trip, reference model on every committed tile, counter catalog | `make unit` |
| Differential tests | C++ harness = SV bench in every output; RTL = cycle model; final memory = functional reference; determinism; refused inputs; seeded bugs fail in both | `make integration` |
| Reduced-scale regression | 90 runs at 8x8, both harnesses, against the recorded cycles | `make regress` |
| Earlier suites | phase-4 benches and mutants; the regressions and seeded bugs of phases 5.1 to 5.2.4e.1, through the unchanged harness | `python3 tools/reproduce.py legacy` |
| Baseline reproduction | baseline, validation suite (target scale, held out), both harnesses | `make reproduce` |
| Formal | write arbiter (BMC + induction), semaphore engine (BMC) | `make formal`, `make formal-full` |

## Self-checking in the harnesses (simulation assertions)

Both harnesses check, every cycle: every result row at the engine output and again at the FIFO output (value, tile tag, row order,
last flag); accumulator row ownership against the engine's ownership bits; rows drained only when final; exactly m x k x n useful
products per tile; no operand written into a context a tile still reads; B rows only into their bank; beats delivered in the order
requested; every result word written once, at the right address, with the right data and mask; every DMA word written once with the
transfer's data; every vector word read once and written once with the function of what was read, and the operation's checksum; no
word read and written in the same cycle by any two clients; no grant without a request; the write arbiter's reported age against the
requests; the ingress buffer never over its capacity or the link width. At the end: every bank word against the expected image, every
descriptor answered, every transfer and operation done, every tile committed.

These are simulation assertions: they hold for the runs that were simulated, not for all inputs.

## Formal checks

<!-- GEN:formal_table -->
| check | bounded model checking | inductive proof | against the aix-arch record |
|---|---|---|---|
| l0_warb NWC=3 WBND=4 AGW=4 | BMC PASS to depth 40 | induction PASS (k = 9) | same |
| l0_warb NWC=4 WBND=8 AGW=5 | BMC PASS to depth 40 | induction PASS (k = 14) | same |
| l0_warb NWC=4 WBND=16 AGW=8 | BMC PASS to depth 40 | induction PASS (k = 22) | same |
| l0_warb NWC=3 WBND=0 AGW=4 | BMC PASS to depth 40 | induction PASS (k = 5) | same |
| l0_warb NWC=2 WBND=1 AGW=3 | BMC PASS to depth 40 | induction PASS (k = 5) | same |
| l0_warb NWC=4 WBND=1 AGW=4 | BMC PASS to depth 40 | induction PASS (k = 7) | same |
| l0_warb NWC=3 WBND=4 AGW=4, the bank may not write (no bound claimed) | BMC PASS to depth 40 | induction PASS (k = 9) | same |
| l0_warb NWC=2 WBND=1 AGW=3, the bank may not write (no bound claimed) | BMC PASS to depth 40 | induction PASS (k = 5) | same |
| seeded bug: the age of a client is not cleared by its grant (age counter never reset) (must FAIL) | BMC FAIL to depth 40 | - | same |
| seeded bug: the age counter wraps instead of saturating (overflow); checked without the assumption that the bank always writes (must FAIL) | BMC FAIL to depth 40 | - | same |
| seeded bug: among the clients that have waited the bound the first one found wins, not the oldest (must FAIL) | BMC FAIL to depth 40 | - | same |
| seeded bug: a client that has waited the bound is not promoted (starvation by a higher level) (must FAIL) | BMC FAIL to depth 40 | - | same |
| seeded bug: client 0 is selected whenever it asks, beside the winner (must FAIL) | BMC FAIL to depth 40 | - | same |
| sem_engine (design) | BMC PASS to depth 12 | - (no induction) | same verdict; aix-arch reached depth 12 |
| sem_engine banked | BMC PASS to depth 12 | - (no induction) | same verdict; aix-arch reached depth 12 |
| sem_engine no combining | BMC PASS to depth 12 | - (no induction) | same verdict; aix-arch reached depth 12 |
| seeded bug: duplicate consumption (must FAIL) | BMC FAIL to depth 6 | - (no induction) | same verdict; aix-arch reached depth 6 |
| seeded bug: post / decrement collision (must FAIL) | BMC FAIL to depth 6 | - (no induction) | same verdict; aix-arch reached depth 6 |

Tools: Yosys 0.71+post (git sha1 5628c13240f670b97aaaca3d47940c4afb8ff572, Release, AppleClang clang++ 21.0.0.21000401); Z3 version 5.5.0 - 64 bit.
Write arbiter assumptions: the bank writes in every cycle in which a client asks (a 1R1W bank that accepts every cycle); a client that asks keeps asking until it is granted; priority levels are unconstrained and may change every cycle.
Semaphore engine: Pre and Post counts <= 2, Post count nonzero; parameters {'N': 2, 'IDW': 1, 'W': 8, 'Q': 2, 'U': 2, 'P': 2, 'PW': 2, 'PI': 1, 'COMBINE': 1, 'BANKED': 0}; bounded only.
<!-- /GEN -->

## What is established how

<!-- GEN:property_table -->
| property | module | how it is established | status | limit / assumptions |
|---|---|---|---|---|
| write arbiter: at most one client selected, and one that asks; somebody is selected whenever somebody asks | l0_warb | BMC depth 40 + k-induction | FORMALLY-VERIFIED | - |
| write arbiter: an age grows by one per waited cycle, does not wrap, is cleared by a grant | l0_warb | BMC depth 40 + k-induction | FORMALLY-VERIFIED | - |
| write arbiter: with a wait bound WBND no client waits more than WBND + NWC - 1 cycles | l0_warb | BMC depth 40 + k-induction | FORMALLY-VERIFIED | the bank writes in every cycle in which a client asks; a client that asks keeps asking; priority levels unconstrained; a local bound of one bank's arbiter. Not a bound for a bank that is busy, not a liveness statement for the memory system or the PE |
| semaphore engine: dependency conservation, no premature issue, no underflow, one update per counter per cycle, post FIFO bound | sem_engine | BMC only (bounded; no induction) | FORMALLY-VERIFIED to the depth reached | 2 semaphores, 2 queues, Pre and Post counts <= 2, Post count nonzero; bounded: holds for every input sequence up to the depth from reset, under the restriction |
| operand context ownership: no write into a context a tile still reads; accumulator row ownership | mx_stream / mx_feed | simulation assertions of both harnesses, every cycle of every run | RTL-SIMULATED | - |
| result FIFO and writeback: row order, no row lost or duplicated, every committed row in L0 (final memory comparison) | drain_fwd / l0_wback | simulation assertions and end-of-run checks | RTL-SIMULATED | - |
| no L0 word read and written in the same cycle; no grant without a request; every DMA / vector word written once with the right data | l0_banked and clients | simulation assertions | RTL-SIMULATED | - |
| ready / valid stability of the subsystem's interfaces | all | none | NOT VERIFIED | no property written yet; the harness holds its own valid signals by construction |
| read arbitration of l0_banked (alternating / bounded priority): fairness and bound | l0_banked | none (simulation only: the bound is observed in the regression) | NOT VERIFIED formally | - |
| deadlock freedom or liveness of the subsystem or of a PE | - | none | NOT VERIFIED | not claimed. Evidence of forward progress is per run: every workload of the suites completes (RTL-SIMULATED) |
<!-- /GEN -->

**No deadlock freedom and no liveness of the PE or of the memory system is claimed.** The inductive proof is local to one bank's
write arbiter under its stated assumptions (in particular: the bank writes in every cycle in which a client asks - which is not true
of a bank that is busy). Forward progress of the subsystem is evidence per run: every workload of the suites completes.

## Seeded bugs

- Through the unchanged aix-arch harness (SV bench): the mutation suites of phase 4 and of phases 5.1 to 5.2.4e.1
  (`python3 tools/reproduce.py legacy`: steps `mutants`, `p523_mutants`, `p524a_mutants`, `p524d_mutants`, `p524e_mutants`, `phase4`).
- In both harnesses on the same faulty RTL: three of the phase-5.2.4e.1 bugs
  (`tests/integration/test_differential.py::test_seeded_rtl_bugs_fail_in_both_harnesses`), and a corrupted expectation in the workload.
- In the formal flow: five seeded bugs of the arbiter and two of the semaphore engine must fail.

A known item carried over from aix-arch: one seeded bug of phase 5.2.4e is unobservable with aligned operands and is recorded there
as "silent"; the pushed phase-5.2.4e files of aix-arch still say five of five (the erratum is in its phase-5.2.4e.1 record,
`results/aix_arch/phase5_2_4e_1/earlier_phases.json`). Nothing in this repository depends on it.
