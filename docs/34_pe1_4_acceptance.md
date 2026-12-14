# 34. PE-1.4 acceptance

> Generated tables from `results/pe1_4/summary.json`. **Nothing is frozen**: no L1 capacity, bank count, port organisation, buffer
> size, arbitration policy or contract clause is selected by this phase. PE-1.5 and PE-2 are not started. The phase stops here for
> architecture review.

## What the criteria are

The instruction that started PE-1.4 referred to a previously defined implementation plan, formal requirements and acceptance
criteria. None existed in the record (docs/29 section 0 lists where that is stated). The twenty criteria below were proposed by
docs/29 in this phase, before any implementation, from the instruction's nine requirements, the scope PE-R0 recommended and the form
of the earlier briefs. If the owner had other criteria in mind, this table does not answer them, and that is an open item for the
review, not a pass.

<!-- GEN:pe14_acceptance -->
| # | criterion | evidence | status |
|---|---|---|---|
| 1 | The PE-1.3 baseline is preserved | tag pe1_3-baseline = 23bb7d2e5b71, not moved; historical result files changed: 0; imported files identical: True; historical configurations changed: 0; 186 of 186 historical runs identical to the PE-1.3 record; earlier phases again: reproduce_suites ok, pe1_2_unit ok, pe1_2_reduced_ci ok, pe1_2_protocol ok, pe1_3_quick ok, pe1_3_unit ok, formal_pe1_1_quick ok, formal_pe1_2_quick ok, formal_pe1_3_ci ok, formal_pe0_quick ok, pe1_1_protocol_tests ok, pe1_1_protocol_scenarios ok, differential_tests ok | met |
| 2 | The plan is committed before any PE-1.4 RTL or experiment | docs/29 added in b33d82aa, rtl/l1 added in add267b8 | met |
| 3 | The L1 subsystem exists as synthesizable RTL: banks, both channels, the interconnect, N ports | rtl/l1/ (five modules); 6 synthesis jobs of l1_top, 2 of the integrated subsystem; unit grid with 1, 2 and 3 ports | met |
| 4 | Every item of requirement 1 is a parameter, and a declared grid over all of them builds and passes the unit bench | values built and run: NB [1, 2, 4, 8, 16]; DEPTH [16, 32, 64, 128, 256, 512, 1024]; WB [1, 8, 16, 32, 64]; MASKG [1, 8, 64]; TP [0, 1]; RLAT [1, 2]; NP [1, 2, 3]; NI [1, 2, 4, 8]; NO [1, 2, 4, 8]; NLR [1, 2, 4, 8]; NLW [1, 2, 4, 8]; RQ [1, 2, 4, 8, 16]; WQ [1, 2, 4, 8, 16]; RB [2, 4, 8, 16, 64, 256]; WF [2, 4, 8, 16, 64, 256]; POL [0, 1, 2, 3]; BND [4, 16]; 400 of 400 grid runs pass | met |
| 5 | No assumption specific to one product, memory technology, interconnect or topology in the RTL or its interface | audit (results/pe1_4/audit.json): product words in code 0, in comments 1 (the sentence that says there are none); the traffic source of port 1 is a labelled behavioural model outside the RTL file list | met |
| 6 | The 64 x 64 BF16 engine is the validation target only: the L1 RTL does not depend on it, reduced scales run the same RTL | engine parameters named by the L1 RTL: 0; from the PE it takes ['NI', 'NO', 'WB'] (the word size and the two link widths); arrays run: ['16x16', '64x64', '8x8'] | met |
| 7 | The L1 obligations are stated, implemented and each observed by a named check | docs/31, spec/l1_port.yaml; 16 mutations, one per obligation: 16 detected by the bench, 16 of 16 by their formal check; link monitor violations in the integrated runs: 0 | met |
| 8 | Unit verification: every S0 run passes the scoreboard | 400 of 400 grid runs on 50 hardware points; 20 of 20 directed tests | met |
| 9 | Integrated verification: the PE-1.3 workloads pass with the RTL L1; the difference in cycles from the model is reported | 19 pairs on 8 bases, every RTL run with L0 and L1 images equal to the reference; total cycles against the model: -0.8 % to +4.8 %. One planned run could not be derived (t4_t64_split_post_b8_pe1_3_base_export_tiles_c): its workload does not fit the lower half of the centre L1; the same comparison was added on an L1 of twice the depth and passes (docs/34) | met |
| 10 | C++ and SystemVerilog benches give identical logs on the protocol scenarios with the RTL L1 | 100 of 100 runs identical (5 hardware points, 20 scenarios); 100 pass the reference checker | met |
| 11 | The small-M set (M = 1, 2, 4, 8, 16, 32) is run at target scale with the four measures | 64 x 64, centre: M and residency cases run and passing: [(1, False), (1, True), (2, False), (2, True), (4, False), (4, True), (8, False), (8, True), (16, False), (16, True), (32, False), (32, True), (64, False), (64, True)]; measures in results/pe1_4/target.csv | met |
| 12 | The three proxies are run in both vehicles and are labelled as proxies everywhere | L1 bench: 3 proxy families, 195 points pass; harness: 3 proxies, 57 of 57 runs pass; every such row carries the word | met |
| 13 | The formal requirements F1 to F12 are executed; bounded and inductive results are reported apart; every limitation is written down | 31 of 31 checks as planned: 19 inductive, 10 bounded, 2 counterexamples (expected); not as planned: none; seeded bugs refuted by formal 16 of 16; docs/32 | met |
| 14 | Generic synthesis and path-depth reports exist for every new module and for the L1 at practical sizes | 52 synthesis jobs, 0 failed; results/pe1_4/synthesis.csv | met |
| 15 | The system port is exercised (two-port runs) and its independence from any interconnect is documented | L1 bench: 224 of 224 points with traffic on port 1 pass; unit grid with 2 and 3 ports; harness: 28 runs with the traffic source on port 1, 106516 words read and compared, errors 0; docs/30 | met |
| 16 | Three recommendations are given apart, with the evidence against each | docs/33: high-throughput GEMM, small-batch inference, memory-intensive workloads | met |
| 17 | Raw data, manifests and reproduction commands are committed; tables in documents are generated | results/pe1_4/: manifest.json, unit.json, seeded_bugs.json, protocol/, screening.csv, reduced.csv, target.csv, target_added.csv, heldout.csv, *_counters.json.gz, formal/, synthesis/, regression.csv, audit.json, reproduce.sh | met |
| 18 | No scope expansion: no FFN engine, attention engine, quantization datapath or NoC; MOE-A2 not reopened; PE-1.5 not started | RTL files added since the tag: ['rtl/interfaces/l1_link_monitor.sv', 'rtl/l1/l1_bank.v', 'rtl/l1/l1_rd.v', 'rtl/l1/l1_top.v', 'rtl/l1/l1_wr.v', 'rtl/l1/l1_xbar.v']; no document or file of a later phase | met |
| 19 | The required CI jobs pass on the implementation commit and the result is recorded | not recorded yet: results/pe1_4/ci_status.json is written after the push | **NOT met** |
| 20 | Nothing is frozen: every recommendation is marked for architecture review | docs/33 and docs/34 say so; config/pe14_candidate.yaml is headed NOT a frozen design | met |
<!-- /GEN -->

## The nine requirements of the instruction

| # | Requirement | Where it is met |
|---|---|---|
| 1 | L1 capacity, bank count, bank width, port organisation, DMA bandwidth, outstanding limits, buffer capacities parameterized | docs/30 (parameter table); criterion 4 |
| 2 | no assumption specific to a B300-attached FFN accelerator, an HBM system or a multi-die topology | docs/30; audit in docs/32; criterion 5 |
| 3 | the 64 x 64 BF16 engine as validation target, not a product decision | docs/30 (the L1 takes the word size and two link widths from the PE, nothing else); criterion 6 |
| 4 | small-M GEMM, M = 1, 2, 4, 8, 16, 32 | docs/33, "Small-M GEMM"; criterion 11 |
| 5 | synthetic traffic for grouped expert GEMM, weight-resident FFN, attention-like access, kept apart from hardware capabilities | docs/33, "Workload proxies"; criterion 12 |
| 6 | external L1 interface independent of the system interconnect | docs/30 ("The port"); criterion 15 |
| 7 | recommendations apart for three workload classes | docs/33, "Recommendations"; criterion 16 |
| 8 | MOE-A2 not reopened | no product, cost or break-even statement anywhere in docs/29 to docs/34 |
| 9 | no FFN engine, attention engine, quantization datapath or full NoC | criterion 18 |

## Differences from the plan (docs/29)

1. **One planned target run could not be derived**, and stays in `results/pe1_4/target.csv` as it came out: the PE-1.3 base
   `t64_split_post_b8` needs more L1 than the lower half of the centre's capacity (the upper half is kept for the second port). The
   rule was not changed after the result. Four runs were added and are marked as added after the first results
   (`results/pe1_4/target_added.csv`, not in the manifest): the two PE-1.3 target bases, model against RTL, on an L1 of twice the
   depth. They pass. The capacity of the candidate configuration is therefore too small for that workload with a second port's
   region reserved; it is an assumption, and docs/33 says so.
2. **Directed unit tests beside the 400 grid runs** (illegal requests, resets in flight, same-address writes under contention,
   long requests, a stalled consumer). They are listed in the manifest; the plan's bound of 400 is the grid's.
3. **Commit order (clause C-2).** The plan said "dispatch in stream order; within a bank the oldest word first". That is what was
   built, and it is weaker than the proposed clause's "in stream order": words for different banks can be written in either order.
   docs/31 states the difference; the protocol checker matches commits by address for the RTL L1.
4. **Formal F1 and F5 went further than "bounded as fallback"**: both channel invariants are inductive. F2, F6 and F9 are bounded,
   as planned. The four-lane read-channel proof runs with a two-word link and a four-word store (the eight-word store did not finish
   in its time budget and was not waited for); the four-lane write-channel proof is in the table as it came out.
5. **The unit bench gained one statistic after the manifest was written** (the cycle in which a port's last request completes), so
   that traffic on port 1 does not count into the PE-side measure of stage S1. Stimuli and pass / fail are unaffected; S0, the seeded
   bugs and S1 were run again with it.
6. **Operand reuse was first computed wrongly** (operand words per block instead of per tile use); the measure was corrected and the
   integrated stages run again. No list changed.
7. **Synthesis**: path depths by port group are measured for netlists up to a size bound (the analysis walks the netlist in Python);
   above it only the overall depth is reported. The 64-word stores were synthesized at 8-byte words only.
8. **No Python cycle model of the L1 was written.** The design space (S1) was run on the RTL itself in the unit bench, which is
   fast enough; the reference is the bench's transaction scoreboard, not a second timing model.
9. **Two labels of stage S1 are imprecise in the manifest and in `screening.csv`.** The eight arbitration points appear under four
   labels (each once for 1R1W and once for 1RW banks; the column `TP` tells them apart), and the label "R2 static, PE first" names
   an order that is not PE first: R2 serves every read channel before every write channel. The generated tables add the port
   organisation and the correct description; the files are as they were written.
10. **No waveform or timeline artifacts** were produced for this phase (none were planned in docs/29); the unit bench has an event
   log option (`log=1`).

## Open items for the review

1. The acceptance criteria themselves (above).
2. Whether the (a) alternatives of the proposed L1 / DMA clauses are the ones to keep; the commit-order difference; the open items of
   docs/31 (latency bound, illegal requests, cross-port order, error answers).
3. The L1 capacity: an assumption. Workload footprints in `results/pe1_4/*.csv`; one PE-1.3 base does not fit half of 2 MiB.
4. The three recommendations of docs/33 and the parameters on which they disagree.
5. Timing: the write channel's refill path and the stores' multiplexers (docs/33); no technology result exists.
6. PE-R0: G2 was not held and its Batch 3 review is pending; PE-1.4 used its reports as research inputs and changed none of them.
7. What stays behavioural: the issuer of descriptors and L1 read requests; whatever drives a second port.

## Reproduction

`make pe1_4` (long) or `results/pe1_4/reproduce.sh`; `make pe1_4-quick` is what CI runs. `tools/report.py` regenerates the tables of
docs/30 to docs/34.
