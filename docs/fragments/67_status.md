**Status of this report.** Stage d is executed: steps D1 (docs/65, docs/66, the contract and the reference checker, committed before any RTL), D2 (validated
configuration), D3 (the ownership mechanism) and D4 (integration and verification). **Stopped here for the architecture-owner review.** Not started: stage e,
stage f, PE-2. Nothing is selected or frozen: not the table size, not the generation width, not a capacity, a bank organisation or a bandwidth. No PASS of PE-1.5
is declared. PE-1.4 stays CONDITIONAL PASS; AC-57 stays PARTIALLY SATISFIED.

What the evidence is, by class, and what it is not:

| class | what has it | what it does not say |
|---|---|---|
| INDUCTIVE | the region table alone with every input free; configuration validity alone and with the port guard; the read-out guard and engine variants B and the DMA-IN controller, each alone | nothing about a COMPOSITION: no inductive composition is claimed anywhere in this report |
| BOUNDED | the compositions: the DMA-OUT path with validated configuration; the DMA-OUT path under ownership; the table with the two-port L1 down to the bank accesses (to 12 cycles only: its three checks at bounds 16 and 18 are TIMEOUT, unresolved); the invalid-update miter with traffic | nothing beyond the bound and the reduced configuration of each check, which its row names |
| EXPECTED COUNTEREXAMPLE | the two stale-token aliases (generation wraparound; across an L1 reset) with the holder's duty removed; every seeded bug | - |
| RTL-SIMULATED | the unit bench against the reference checker; the protocol scenarios in two benches; 1,200 mechanism-off runs; 100 workload runs at 64 x 64 | 64 x 64 is a validation target, not a product configuration |
| SYNTHESIZED | generic NAND2 mapping: flip-flops, logic, depth | no timing closure, no clock frequency, no area in a technology |
| MODEL | the arena study of docs/64 stays model-only evidence; section 8.4 compares the model with the RTL on the 35 arena plans that ran here, no more |
| NO CI RESULT | AC-38 and AC-81: no CI run exists (account billing); no container run with Verilator 5.020 exists (no Docker). Everything here ran locally with Verilator 5.054, Yosys 0.71 and z3 | neither a pass nor a failure |
