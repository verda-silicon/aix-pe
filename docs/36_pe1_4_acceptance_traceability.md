# 36. PE-1.4 acceptance traceability: the original plan against what exists

> Status: REVIEW DOCUMENT of the closure stage. It maps the acceptance criteria of the **original** PE-1.4 plan to the implementation
> and the evidence of commit `8e431be`. **It replaces nothing and weakens nothing**: the original criteria are quoted as written, a
> criterion is "fully satisfied" only where the committed record shows it, and a waiver is a proposal that has no effect until the
> architecture owner approves it. PE-1.4 is not accepted. PE-1.5 and PE-2 are not started. Gaps in detail: docs/35. Plan: docs/37.

## 1. The two sets of criteria

| | Original plan | Criteria of docs/29 |
|---|---|---|
| Document | `AIX_v2_pe_1p4.md`, "AIX-PE - Phase PE-1.4: Synthesizable L1 Memory Subsystem and DMA Integration", 22 sections, kept outside the repository like the briefs of the earlier phases. SHA-256 `0e4cc980f1080534bdd307eeae7df92239936e695ae4b323c2b17a9abb46a0a6` | section 10 of docs/29, written inside the phase |
| Criteria | AC-01 to AC-40 in six groups; 18 required seeded-bug categories (section 13.11); phase status rules PASS / CONDITIONAL PASS / FAIL | 20 |
| Source | the architecture owner | derived mainly from the nine requirements of the Product Architecture Independence addendum |
| Reached the implementing session | **during the closure stage, after `8e431be`**, on request | before any implementation |

docs/29 section 0 says "the record contains none of the three" (plan, formal requirements, acceptance criteria). That was true of the
repositories and of the files the session had; it was not true of what the owner had defined. The phase therefore ran against a
substitute. docs/29 said so and docs/34 listed "the acceptance criteria themselves" as its first open item, but **"19 of 20 met" in
docs/34 is a statement about the substitute and establishes nothing about the original plan.** The original governs. The twenty
remain valid as the record of what the addendum asked for; section 5 maps them onto the forty.

## 2. Vocabulary

| Status | Meaning here |
|---|---|
| **fully satisfied** | the criterion as written is met by committed evidence at `8e431be` |
| **partially satisfied** | part of the criterion is met by committed evidence; the part that is not is named |
| **not implemented** | what the criterion asks for does not exist, or exists in a form that does not meet it |
| **proposed waiver** | this review proposes not to meet the criterion as written in the PE-1.4 closure, with the reason and what replaces it. **No effect without owner approval** |

| Risk | Meaning |
|---|---|
| **high** | data can be corrupted or a transaction lost or stuck in a situation the contract does not exclude; or the gap blocks adopting the configuration |
| **medium** | a decision of the phase rests on evidence that is missing or indirect; no known wrong behaviour |
| **low** | a document, artifact or re-run is missing; no decision rests on it |

Closure phases are those of docs/37: **C0** owner decisions; **C1** mandatory correctness and interface work (packages M1 to M3);
**C2** mandatory verification completion (M4, M5); **C3** evidence the original criteria require (E1 to E7); **OPT** optional
performance optimisation (O1, O2); **PE-1.5** proposed for deferral, only where the original plan itself assigns the subject there.

## 3. The forty criteria

### A. Baseline and reproducibility

| Criterion (as written) | Existing implementation | Existing verification evidence | Status | Remaining engineering work | Risk | Closure |
|---|---|---|---|---|---|---|
| **AC-01** The accepted PE-1.3 baseline is identified, recorded, and preserved | tag `pe1_3-baseline` = `23bb7d2e5b71`, existing and not moved; `results/pe1_4/baseline.json` | docs/34 criterion 1; `tools/pe1_4.py baseline` | **fully satisfied** | none | low | - |
| **AC-02** All 186 historical regression cases remain reproducible with their original configurations and expected results | `L1 = 0` is the default of the top; no historical configuration or result file changed | `results/pe1_4/regression.csv`: 186 of 186 identical to the PE-0 and PE-1.3 records, both harnesses, monitors on (re-run after the last RTL change) | **fully satisfied** | none | low | - |
| **AC-03** Historical PE-1.1, PE-1.2, and PE-1.3 verification suites remain reproducible | their tools, unchanged | `results/pe1_4/earlier_phases.json`: unit benches, protocol tests and scenarios against their records, differential tests, the PE-1.3 quick set; the formal sets **at the depth CI runs them** | **partially satisfied** | run the full formal sets of PE-1.1 to PE-1.3 once on the closure commit and record them (the modules they prove are unchanged; only `rtl/matrix_subsystem_top.sv` changed) | low | C2 (M4) |
| **AC-04** Previously established Candidate A/C inductive equivalence and applicable formal properties remain valid | `rtl/dma/l0_ingress*.v` unchanged (provenance check: 177 imported files identical) | `earlier_phases.json`: `miter_lemma_8_2`, `miter_outputs_8_2` (the two inductive parts) pass again | **fully satisfied** | none | low | - |

### B. RTL implementation

| Criterion | Existing implementation | Existing verification evidence | Status | Remaining engineering work | Risk | Closure |
|---|---|---|---|---|---|---|
| **AC-05** A synthesizable banked L1 controller is implemented | `rtl/l1/l1_top.v, l1_rd.v, l1_wr.v, l1_xbar.v, l1_bank.v`: address decode (interleaved map only), request queues, per-bank arbitration, read tracking and response routing, write commit tracking, byte write enables | 400 of 400 unit grid runs, 20 directed tests, 52 synthesis jobs | **fully satisfied** as a controller. Of the list in section 5 of the plan, **error reporting** is a sticky flag only and **credit management** exists only as take limits: see AC-12, AC-14, AC-15 | under those criteria | medium | C1 |
| **AC-06** Both 1RW and 1R1W SRAM interface organizations are implemented and verified, or any rejected organization is supported by an explicit engineering justification | parameter `TP` | unit grid on both; formal `xbar_grants_1r1w`, `xbar_grants_1rw_latency_2` (inductive); target-scale runs on both | **fully satisfied** | none | low | - |
| **AC-07** The L1 SRAM macro-replacement boundary is documented and executable in simulation | `rtl/l1/l1_bank.v`: one file is the generic synthesizable wrapper and the simulation memory; registered read, latency 1 or 2, mask, one address input for 1RW; same-cycle read of a written word returns the old word and no client may depend on it | every simulation; docs/30 | **fully satisfied** for the criterion. Section 5 of the plan also asks for a wrapper and a simulation implementation as separate things, and section 14.4 for a macro feasibility report: see AC-35 | separate the wrapper from the simulation memory when the feasibility report is written | low | C3 (E5) |
| **AC-08** The complete DMA-IN source-side request controller is implemented in RTL | **none.** The harness generates the source address and the L1 read request and pairs it with the destination descriptor (docs/35 section 1; `sim/cpp/pe_sim.cpp:1167-1178`) | - | **not implemented** | docs/37 M1: the controller, its tests, its formal checks, its synthesis | **high** | C1 (M1) |
| **AC-09** The DMA-OUT destination path is connected to actual L1 write commit logic | `l0_dma_out` (ordered issue, 16 words, no egress FIFO) on `l1_wr`; the acknowledgment follows the bank write | formal `wr_invariant` (inductive), `wr_contract`, `top_roundtrip` (bounded); link monitor check 4; seeded bug `wr_ack_one_word_early` | **fully satisfied** | none | low | - |
| **AC-10** Concurrent DMA-IN, DMA-OUT, external reads, and external writes are demonstrated | port 1 driven by the behavioural source `sim/models/l1_sys_traffic.sv` (reads and appended writes) while the PE's two links run | 28 harness runs with it, 106,516 external words read and compared, 0 errors; 224 L1-bench points | **partially satisfied**: the four directions run together on the RTL L1, but the DMA-IN direction is driven per request by the harness (AC-08), and external traffic is one synthetic pattern | repeat on the path with the DMA-IN controller | medium | C1 (M1), C3 (E4) |
| **AC-11** The new integrated RTL path does not depend on behavioral payload injection or behavioral per-request DMA scheduling | payload: comes from the L1 banks (loaded through the simulation backdoor before the run), not injected on the link. **Per-request scheduling: behavioural** (`l1q_*` driven by the harness) | - | **not implemented** (the second half; the first half holds) | docs/37 M1 | **high** | C1 (M1) |

### C. Interface and correctness

| Criterion | Existing implementation | Existing verification evidence | Status | Remaining engineering work | Risk | Closure |
|---|---|---|---|---|---|---|
| **AC-12** Versioned L1 interface, descriptor, ordering, error, and reset contracts are documented and tested | `spec/l1_port.yaml` version 1, docs/30, docs/31 (headed "not a frozen contract"); descriptor version 2 (PE-1.3); ordering: per-bank commit order, stated as a difference from the proposed clause; **error contract: none**; reset contract: common reset only | link monitor (8 checks), unit scoreboard, protocol pair 100 of 100 | **partially satisfied**: interface and descriptor yes; ordering documented but weaker than the clause it implements and not decided; error and reset contracts missing | docs/37 M2, M3 (decisions D2 to D4 first) | **high** | C0, C1 |
| **AC-13** Reset and transaction identity handling prevent stale-response aliasing, including identifier reuse and epoch wraparound under the documented contract | 2-bit epoch on DMA-OUT, owned by nobody in hardware (`cfg_epoch`, held at 0 by the workload harness); no identity in direction 0 or on the read stream; one reset for the PE and every L1 port; identifier uniqueness is the harness's | proofs and scenarios under the **common** reset only; the scenario `reset_stale_acknowledgment` was changed for the RTL L1 because the case cannot arise there. Nothing on identifier reuse or wraparound. Section 3.1 of the plan ("increasing the epoch width alone is not sufficient"; a drain / quiescence handshake or a bounded lifetime) was not carried out | **not implemented** | docs/37 M2: reset domains, identity in both directions, a flush / quiescence handshake or its alternative, the wraparound counterexample of section 13.6 | **high** | C0 (D2), C1 (M2) |
| **AC-14** Illegal descriptors and invalid addresses are handled according to the documented responsibility and error contract | DMA-OUT refuses an illegal descriptor at acceptance (`t_err`). DMA-IN (`l0_dma`) checks nothing. The L1 raises a sticky flag and **serves the request with the address wrapped**, so a request that leaves the capacity reads or overwrites other words; a write of no words is acknowledged | directed unit tests show exactly that behaviour | **not implemented**: there is no responsibility split and no error contract, and the present behaviour contradicts section 3.2 of the plan ("must not silently corrupt memory") | docs/37 M3: responsibility table, refusal at acceptance, no memory access for a refused request, a terminal outcome for every accepted one; duplicate outstanding identifiers | **high** | C0 (D4), C1 (M3) |
| **AC-15** Response and acknowledgment reservation mechanisms prevent resource overflow | read: a word is requested only with a place reserved; write: a word is taken only with a FIFO place and an expecting request; the bank is never back-pressured; the acknowledgment is a pulse its receiver always takes | formal `rd_invariant`, `wr_invariant` (inductive, every input free); seeded bugs `rd_window_ignored`, `wr_fifo_overflow`, `wr_take_without_request` | **partially satisfied**: established for the two L1 channels. The accounting of section 13.3 over the whole DMA-IN path (L1 read issue to L0 commit) and over DMA-OUT to the outstanding commits is not written as one invariant, and the parameter-safety review of section 3.3 (fixed-width counters of the DMA engines) was not done | M1 (path accounting), M4 (section 3.3 review and boundary tests) | medium | C1, C2 |
| **AC-16** Destination completion is generated only after all required destination writes have committed | direction 1: completion on the acknowledgment, the acknowledgment after the last bank write. Direction 0: `dm_done` in the cycle of the last L0 grant | direction 1: as AC-09, and CP5 of PE-1.3 (bounded). Direction 0: CP1 of PE-1.1 (bounded), seeded bug "completion when the last word has entered a lane register" | **fully satisfied** for the engines that exist. Completion in direction 0 has no identifier (AC-13) and the controller that should produce it does not exist (AC-08) | prove again on the controller | medium | C1 (M1) |
| **AC-17** Source release is consistent with actual source data-capture semantics | `sr_valid` in the cycle of the last L0 read grant; region writable from the next cycle (rule MO6, PE-1.3) | PE-1.3 scenarios and harness check "written while a read-out descriptor reads it" | **partially satisfied**: the PE-1.3 evidence stands; the review section 3.4 of the plan asks for (release against the read-capture and collision semantics of the actual memory, at every read latency) was not made in PE-1.4 | the review; a seeded bug for premature release (section 13.11, item 13) | medium | C2 (M4) |
| **AC-18** All required legal workloads pass independent L0 and L1 memory-content verification | every workload run compares both images byte for byte with the functional reference | 165 reduced, 51 target, 4 added, 12 held-out runs pass; one planned target run could not be derived (footprint against the half-capacity rule) and is reported | **partially satisfied**: every workload that was run passes; of the workload list of section 11, several were not built (below, section 6) | the missing workload classes | medium | C3 (E4) |
| **AC-19** No unexplained protocol violations, lost transactions, duplicate transactions, or incorrect memory bytes remain | - | 0 monitor violations in every legal run; 0 image mismatches; the one planned run not derived is explained | **fully satisfied** for the runs made | none beyond AC-18 | low | - |

### D. Verification

| Criterion | Existing implementation | Existing verification evidence | Status | Remaining engineering work | Risk | Closure |
|---|---|---|---|---|---|---|
| **AC-20** C++ and SystemVerilog protocol differential tests pass | the protocol pair of PE-1.3 on the top with the RTL L1 | 100 of 100 runs with identical logs (5 hardware points, 20 scenarios), all pass the reference checker | **fully satisfied**. The stand-alone L1 bench exists in C++ only; the one RTL is exercised through two harnesses, which is not two implementations | a SystemVerilog harness for the stand-alone L1 if the owner wants section 12 read that way | low | C2 (M4) |
| **AC-21** Integrated workload tests pass, with explicit reporting of which harnesses were exercised | - | the PE-1.4 workloads ran in the C++ harness (`pe_sim`) only; both harnesses ran the 186 historical cases with `L1 = 0`. docs/29 and docs/33 name the C++ harness | **fully satisfied** (reported as it is; no SystemVerilog workload run with the RTL L1 exists) | none required by the criterion | low | - |
| **AC-22** Mandatory local safety properties are established by inductive proof or an equivalent exhaustive method: SRAM port legality; queue occupancy bounds; credit conservation; response reservation safety; live transaction identity uniqueness; local arbitration safety | - | port legality: `xbar_grants*` inductive. Queue bounds, the counting relation of the write channel (its form of credit conservation) and reservation safety: `rd_invariant`, `wr_invariant` inductive. Arbitration safety: `arb_safety_4_R0..R3` inductive. **Live transaction identity uniqueness: no property, and no hardware that could have one** | **partially satisfied**: five of six | identity uniqueness, with M2 | **high** (it is the missing one of AC-13) | C1 (M2), C2 |
| **AC-23** End-to-end ordering, memory visibility, reset safety, and data integrity are formally checked, with bounded and inductive results reported separately | - | L1 alone: `top_roundtrip*` (bounded: write then read returns the data; with resets), `rd_stream*`, `wr_contract*` (bounded). Reported apart from the inductive results (docs/32). **Not end to end**: no check spans DMA-IN (section 13.4) or DMA-OUT through the L1 (13.5) as one path; reset safety only under the common reset (13.6); visibility per word / descriptor / token (13.7) not defined | **partially satisfied** | sections 13.4 to 13.7 on the closed path | **high** for 13.6, medium otherwise | C1, C2 (M4) |
| **AC-24** All required seeded bugs are detected | 16 mutations of the L1 RTL; 34 of the earlier phases | every one of the 16 detected in simulation and by its formal check. **Against the 18 required categories: section 4** | **partially satisfied**: 8 categories covered, 4 partly, 6 not | section 4 | medium | C2 (M4) |
| **AC-25** Formal coverage demonstrates that critical full, empty, concurrent, stalled, wraparound, and reset states are reachable | **no cover property exists** in `formal/pe1_4/` | the seeded bugs show the assertions are not vacuous for 16 situations; that is not the reachability evidence asked for | **not implemented** | the cover list of section 13.10 | medium | C2 (M4) |
| **AC-26** Arbitration fairness bounds and forward-progress assumptions are documented. Expected starvation counterexamples for intentionally unfair policies are distinguished from implementation failures | policies R0 to R3 | bounds proved by induction at the L1's client counts (`arb_wait_*`); the R0 and R2 counterexamples recorded as expected (`arb_nobound_*`); docs/32 "What the formal results do not say" states that no liveness is proved | **partially satisfied**: the bounds and the counterexamples yes; the resource-dependency graph and the cross-module progress analysis of section 13.9, and the lightweight urgent-bit policy of section 10, no | section 13.9; the fourth policy | medium | C2 (M4), C3 |

### E. Architecture exploration

| Criterion | Existing implementation | Existing verification evidence | Status | Remaining engineering work | Risk | Closure |
|---|---|---|---|---|---|---|
| **AC-27** L1 capacity, banking, word width, port organization, and latency are quantitatively evaluated | all are parameters | banks 1 to 16, both port organisations, latency 1 and 2: S1 (910 points), reduced and target stages. **Capacity: not varied** (2 MiB everywhere; 4 MiB in four added runs to make one workload fit). Word width: unit grid only. Latency 4 and 8, blocked and XOR maps, 128-byte bank words: not built | **partially satisfied** | capacity as a variable (with AC-30); the open parameter values, or a waiver for those that are not meaningful (section 7) | medium | C3 (E2) |
| **AC-28** Symmetric and asymmetric physical DMA datapath configurations are compared using both performance and synthesis evidence | `INGNI`, `DONO`, `NI`, `NO` are parameters and build | performance: **runtime throttles only**, both links together at the target (PE-1.4), asymmetric only at 8 x 8 on the behavioural model (PE-1.3). Synthesis: **no narrow datapath synthesized** (docs/35 section 6) | **not implemented** | docs/37 E1: 256/256, 256/128, 256/64 and 128/128 as built hardware, simulated and synthesized, throttles beside them | medium | C3 (E1) |
| **AC-29** Buffer capacity and outstanding-window sensitivity are evaluated under realistic L1 contention and latency | `RB`, `WF`, `RQ`, `WQ` | S1: stores and FIFOs of 4 to 64 words, 1 to 8 outstanding requests, with and without a busy second port, both latencies; reduced-scale hardware points (docs/33 findings 7 to 9) | **fully satisfied** for the L1's buffers. The ingress and response buffers of the PE were not swept again (the question "are the existing 1 KiB buffers sufficient" of section 17 is answered only by their occupancy) | answer the section 17 question explicitly | low | C3 (E6) |
| **AC-30** Capacity-sensitive workloads distinguish the behavior of different L1 capacities | - | **none.** Every workload fits or was made to fit; capacity was argued from address footprint under a tooling reservation (docs/35 section 7). The plan forbids claiming a benefit of capacity from workloads that fit, and no such claim was made | **not implemented** | docs/37 E2: live working set, capacity-pressure and larger-than-L1 workloads at 512 KiB, 1 MiB, 2 MiB | medium | C3 (E2) |
| **AC-31** Target-scale 64x64 validation is completed for the reference and shortlisted candidates | - | 51 target runs on the centre (1R1W), 1RW, 4 banks, 2 lanes; behavioural model beside the RTL | **partially satisfied**: without the DMA-IN controller, without physical asymmetric widths, without capacity candidates, and with one planned run of a split-mode base not derived on the centre | repeat on the closed path with the shortlisted candidates | medium | C3 (E4) |
| **AC-32** Independent held-out workloads are evaluated without using them to tune candidate selection | seeds not used elsewhere, run once | 12 of 12 pass (6 at 64 x 64, 6 at 16 x 16) | **partially satisfied**: the plan requires at least 20 at target scale | 14 more at target scale, defined before the closure experiments | low | C3 (E4) |
| **AC-33** Analytical and cycle-model predictions are calibrated against RTL results | **no analytical model and no cycle model of the L1 was written** (docs/34 difference 8); the design space was run on the RTL | - | **not implemented** | docs/37 E3: stage A and stage B of section 8, calibration of section 15 with held-out data kept apart; or a waiver for the cycle model, which the owner would have to grant | medium | C3 (E3) |

### F. Hardware cost and engineering closure

| Criterion | Existing implementation | Existing verification evidence | Status | Remaining engineering work | Risk | Closure |
|---|---|---|---|---|---|---|
| **AC-34** Integrated synthesis results and cross-module critical-path reports are available | - | 52 synthesis jobs; `l1_top` in six configurations; the integrated subsystem at 8 x 8 with and without the L1. Path depths **by port group** only for netlists below a size bound: for `l1_top` at 64-byte words and for the integrated subsystem only the overall depth | **partially satisfied** | path attribution on the large netlists; the path list of section 14.3 (start and end points, input-to-register, register-to-output, cross-module) | medium | C3 (E5) |
| **AC-35** SRAM payload capacity, macro requirements, payload buffers, metadata, and control logic costs are reported separately | - | payload in registers, payload behind the macro boundary, control and metadata flip-flops, GE with and without payload: separate columns of `results/pe1_4/synthesis.csv`. **No macro feasibility report** (section 14.4); no per-PE, per-die or system projection (section 14.2) | **partially satisfied** | the feasibility report; the projections | medium | C3 (E5) |
| **AC-36** A quantitative Pareto recommendation and a separately named working-candidate configuration are produced | `config/pe14_candidate.yaml`, `config/pe14_dev.yaml` | three recommendations **by workload class** (the addendum's form) in docs/33. No Pareto table over the axes of section 17, not the three forms the plan asks for (high-performance, balanced, area-oriented), and the eleven explicit questions of section 17 are not answered one by one | **partially satisfied** | the Pareto comparison and the explicit answers, after E1 to E5 | medium | C3 (E6) |
| **AC-37** Raw results, experiment manifests, tool versions, configuration hashes, workload hashes, and reproduction commands are committed | `results/pe1_4/` | manifest, raw CSV and counters, workload hashes, `reproduce.sh`, `baseline.json`. Not there: `acceptance.json` under that name (the content is `summary.json`), raw transaction and event traces, Perfetto timelines, FST waveforms (docs/34 difference 10) | **partially satisfied** | the missing artifacts for representative runs | low | C3 (E6) |
| **AC-38** All required CI jobs pass on the final implementation commit | CI jobs for PE-1.4 exist in the workflow | run `49230766232` on `8e431be` **did not execute**: every job was refused for account billing before it started. Not a failure, not a pass, recorded as neither | **not implemented** (no result exists) | docs/37 M5: run the jobs when billing is resolved; record run id, commit, job conclusions; the Verilator 5.020 container again | medium | C2 (M5) |
| **AC-39** The final engineering report identifies all unresolved correctness, performance, timing, macro feasibility, and integration risks | docs/34 "Open items" | docs/34 named seven items in one line each and understated three of them; docs/35 states the gaps found by the review | **partially satisfied**: the risks known today are in docs/35; the final report of the phase is owed after the closure | the final acceptance report against these forty criteria | low | C3 (E7) |
| **AC-40** The PE-1.5 experiment plan is prepared, but PE-1.5 implementation has not started | - | PE-1.5 is not started. **No PE-1.5 plan was prepared** | **not implemented** (second half holds) | the plan, at the end of the closure and only on the owner's word; the closure review forbids beginning PE-1.5, which this review reads as including its plan until asked | low | C3 (E7) |

### Count

| Status | Criteria | Number |
|---|---|---|
| fully satisfied | AC-01, 02, 04, 05, 06, 07, 09, 16, 19, 20, 21, 29 | 12 |
| partially satisfied | AC-03, 10, 12, 15, 17, 18, 22, 23, 24, 26, 27, 31, 32, 34, 35, 36, 37, 39 | 18 |
| not implemented | AC-08, 11, 13, 14, 25, 28, 30, 33, 38, 40 | 10 |
| proposed waiver | none of the forty. The waivers proposed are for parameter values and artifacts inside partially satisfied criteria (section 7) | 0 |

### Phase status under the rules of the original plan

The plan allows PASS, CONDITIONAL PASS or FAIL. **PASS is excluded**: 28 mandatory criteria are not fully satisfied. Between the
other two the plan's test is whether there is "known demonstrated functional corruption", "unsafe reset behavior" or a "demonstrated
resource-overflow condition":

- no legal workload, scenario or proof of the record shows corrupted data, a lost transaction, an early completion or an overflow;
- an **illegal** request that leaves the capacity is served with a wrapped address and overwrites words it was not given. That is
  demonstrated (the directed unit tests show it) and was implemented on purpose as "reported, not decided". Whether it counts as
  functional corruption in the sense of the status rules is the owner's reading; section 3.2 of the plan says an illegal descriptor
  "must not silently corrupt memory";
- reset safety outside the common reset is not demonstrated either way: nothing shows a failure and nothing shows safety.

**Owner's classification (2026-12-14, docs/38): FAIL - Correctness Closure Required**, because an illegal request can access and
modify memory outside its permitted range. The closure is approved; the matrix above is the state at `8e431be` and is maintained
through the closure (section 9).

This review did not assign the status. Its recommendation is that PE-1.4 be treated as **not accepted, closure required**, and that
not even a conditional pass be recorded before AC-08, AC-11, AC-13 and AC-14 are closed, because all four are correctness or
interface criteria and the plan's own rule is "do not downgrade a known correctness failure into a performance limitation".

## 4. The eighteen required seeded-bug categories (section 13.11 of the plan)

"Covered" means a committed mutation of that kind exists and is detected by a named test and a named formal check. Mutations of the
earlier phases count where the mutated module is unchanged and on the PE-1.4 path; their detection was re-run at CI depth by the
regression step.

| # | Required category | Existing mutation | Detected by | Status | Remaining work |
|---|---|---|---|---|---|
| 1 | Two operations granted to a 1RW bank in the same cycle | `xbar_single_port_two_accesses` | unit bench point TP0; `xbar_grants_1rw_latency_2` | **covered** | - |
| 2 | Incorrect bank address decoding | none in the interconnect's decode. `wr_address_of_word` corrupts the channel's word address, not the bank / row split | - | **not covered** | a mutation of the bank select or the row address in `l1_xbar` |
| 3 | Incorrect byte write mask | `wr_partial_word_mask` | unit bench; `wr_contract` | **covered** | - |
| 4 | Lost read response | none that drops a response. `rd_window_ignored` overwrites a place, which loses a word by another cause | - | **partly** | a mutation that drops a valid response |
| 5 | Duplicate read response | `rd_taken_word_stays` | unit bench; `rd_invariant` | **covered** | - |
| 6 | Response routed to the wrong client | `xbar_response_tag_stage` gives a response the wrong tag inside one port; nothing routes a response to another port or lane | unit bench point RLAT2 | **partly** | a mutation of the lane / port routing with two ports |
| 7 | Missing response reservation | `rd_window_ignored` | unit bench point RB4; `rd_invariant` | **covered** | - |
| 8 | Premature credit return | none: the L1 has no credit counter as such. `wr_fifo_overflow` (a word taken without a place) is the nearest | - | **not covered** | define the credit of each resource in the contract (M3), then mutate its return |
| 9 | Outstanding counter overflow | `rd_runtime_limit_ignored`, `wr_runtime_limit_ignored` exceed the runtime limit; no mutation overflows a counter at its physical width | directed test; `rd_stream`, `wr_contract` | **partly** | a mutation at the build limit; with it the boundary tests of section 3.3 |
| 10 | DMA-IN destination address corruption | none on `l0_dma`'s address. PE-1.1 mutates its lanes ("withdraws its request", "data of a waiting lane changes", "takes words beyond the end of its descriptor") | PE-1.1 formal set | **not covered** | a mutation of the L0 address progression of DMA-IN, on the path with the controller |
| 11 | DMA-IN early completion | PE-1.1: "completion when the last word has entered a lane register, before it is committed" | PE-1.1 formal set (re-run) | **covered** for `l0_dma`; to be repeated on the controller's completion | with M1 |
| 12 | DMA-OUT acknowledgment before L1 write commit | `wr_ack_one_word_early` | unit bench; `wr_invariant` | **covered** | - |
| 13 | Premature source release | none (PE-1.3 has ten mutations of the read-out engine; none releases the source early) | - | **not covered** | with the review of AC-17 |
| 14 | Stale response accepted after reset | `rd_stale_after_reset` (L1, common reset); PE-1.3 "a response is taken although nothing is in flight on its lane" | directed test; `rd_stream_latency_2_resets`; PE-1.3 formal set | **covered** under the common reset; **not** for a reset of one side | with M2 |
| 15 | Transaction ID aliasing | none. `wr_ack_wrong_identifier` returns a wrong identifier; PE-1.3 "the completed descriptor is not removed" lets an identifier complete twice. Neither makes two live transactions share one | - | **not covered** | with M2 (there is no hardware to mutate yet) |
| 16 | Incorrect aging counter behavior | PE-1.3: "R3: a client that has waited the bound is not promoted" | PE-1.3 formal set (re-run); the same arbiter file serves the L1 | **covered** for the arbiter; not seeded at the L1's client counts | repeat at 4 and 6 channels |
| 17 | Starvation caused by a broken fairness policy | none as a mutation. The R0 and R2 counterexamples show starvation of policies that are unfair by design, which the plan asks to keep apart from this | - | **not covered** | a mutation of R1's pointer update, detected by `arb_wait_*` |
| 18 | Violation of a required memory-ordering dependency | `xbar_write_order` (two words of one channel for one address written out of order) | directed test; `xbar_grants_1r1w` | **covered** for same-address order inside the L1; the dependency rules MO5 / MO6 are checked by the harness and a protocol scenario, not seeded | one mutation of a release before completion |

Covered: 1, 3, 5, 7, 11, 12, 16, 18 (eight). Partly: 4, 6, 9, 14, and 11 and 16 need repeating on new logic. Not covered: 2, 8, 10,
13, 15, 17. The sixteen PE-1.4 mutations are one or more per obligation of docs/31; they were chosen from that list, not from this
one, which is why they overlap it only in part. The plan also asks that RTL mutations be kept apart from removed environment
assumptions; the earlier phases have two of the latter ("environment rule removed"), PE-1.4 none.

## 5. The twenty criteria of docs/29 against the forty

So that nothing of docs/34 is lost or counted twice. "Narrower" means the docs/29 criterion asks less than the original one it
corresponds to.

| docs/29 | docs/34 status | Corresponds to | Relation |
|---|---|---|---|
| 1 baseline preserved | met | AC-01 to AC-04 | same |
| 2 plan committed before implementation | met | - | not in the original (the original is the plan) |
| 3 L1 as synthesizable RTL | met | AC-05, AC-06 | same |
| 4 every item of requirement 1 a parameter, grid passes | met | AC-27 (in part) | narrower: built and passing is not "quantitatively evaluated" |
| 5 no product-specific assumption | met | - | addendum only |
| 6 the 64 x 64 engine as validation target only | met | - | addendum only |
| 7 L1 obligations stated, implemented, each observed | met | AC-12, AC-24 | narrower: no error or reset contract; 16 mutations by obligation, not the 18 categories |
| 8 unit verification | met | AC-18, AC-19 (in part) | same for the L1 alone |
| 9 PE-1.3 workloads pass on the RTL L1 | met | AC-18, AC-31 | narrower: with the behavioural request issuer |
| 10 C++ and SV logs identical | met | AC-20 | same |
| 11 small-M set at target scale | met | - | addendum only; kept as a major finding (docs/35 section 8) |
| 12 three proxies, labelled | met | section 11 of the plan ("label them explicitly") | addendum |
| 13 formal F1 to F12 executed | met | AC-22, AC-23, AC-25, AC-26 | narrower: F1 to F12 are a subset of sections 13.1 to 13.10; no covers; no end-to-end path; no identity |
| 14 generic synthesis and path depths | met | AC-34, AC-35 | narrower |
| 15 system port exercised | met | AC-10 | narrower |
| 16 three recommendations apart | met | AC-36 | different form (by workload class instead of performance / balanced / area) |
| 17 raw data and reproduction committed | met | AC-37 | narrower |
| 18 no scope expansion | met | section 1 of the plan | same |
| 19 CI passes and is recorded | **not met** | AC-38 | same |
| 20 nothing frozen | met | section 17 of the plan | same |

No original criterion corresponds to docs/29 for: AC-08, AC-11, AC-13, AC-14, AC-15 (path accounting), AC-17, AC-25, AC-28, AC-30,
AC-32 (the count), AC-33, AC-40. docs/29 placed the DMA-IN controller explicitly out of scope ("the issuer of descriptors and of L1
read requests stays the behavioural harness"), the opposite of section 6 of the plan.

## 6. Scope of the plan beyond the numbered criteria

| Section of the plan | Asked | State at `8e431be` | Closure |
|---|---|---|---|
| 3.1 Reset and transaction identity | an explicit reset contract; a drain / quiescence handshake or a bounded lifetime; epoch width alone not sufficient | not done | M2 |
| 3.2 Address and descriptor validation | responsibility of issuer, engine and L1 for eight cases | not done; the L1 flags and serves | M3 |
| 3.3 Parameter safety | review fixed-width counters of the DMA engines (named: the ordered DMA-OUT per-lane outstanding counter); derive or reject at elaboration; boundary tests | not done. The L1 modules reject illegal parameter combinations at elaboration; the PE-1.3 engines were not reviewed | M4 |
| 3.4 Source release semantics | verify release against read capture | not done (AC-17) | M4 |
| 4 Interface contract | fourteen definitions, among them credit and reservation semantics, error and reset behaviour, same-address collision, the four bandwidths (physical, accepted, committed, sustained) | most defined in docs/30, docs/31; error, reset, credits and the four bandwidths not | M3, E1 |
| 6 DMA-IN controller | eleven supported functions; single-descriptor against pipelined request generation | not done | M1 |
| 7 DMA-OUT integration | six verifications, among them "a blocked DMA-OUT cannot cause an unrelated DMA-IN transaction to lose data" and "is the response store sufficient under realistic contention" | integration done; the two named ones not shown explicitly | M4 |
| 8 Design space | stage A analytical, stage B cycle model, then RTL; twelve parameters with listed values | stages A and B skipped; RTL stages done on a different parameter list | E2, E3 |
| 9 Asymmetric bandwidth | four configurations; physical against throttle; synthesis of the datapaths; GEMM-heavy, result-heavy, vector-heavy and external traffic | not done as asked | E1 |
| 10 Banking and arbitration | four policies including urgent-bit plus round robin; fairness by client class; the two PE-1.3 held-out regressions `h64_split_post_b4`, `h16_resident_post_b4` with a realistic L1 | three policies plus R0; the fourth policy and the two regressions not investigated | E4 |
| 11 Workloads | twenty classes | run: resident, fresh, reused weights, full tiles, small and large descriptors, partial final words (unit), simultaneous IN / OUT, external reads and writes, reset with outstanding transactions (protocol), small M and proxies. **Not run**: double-buffered execution, matrix-vector dependency chains, result-heavy and vector-heavy sets as such, long destination backpressure on the RTL L1 as a workload, window exhaustion as a workload, capacity pressure, working sets larger than L1, adversarial starvation at workload level | E4 |
| 13.9 Forward progress | a resource-dependency graph; bounded liveness; adversarial simulation | not done | M4 |
| 14.2 Projections | per PE, per die (64 PEs), system (eight dies), labelled as projections | not done | E5 |
| 14.4 Macro feasibility report | ten items per shortlisted organisation | not done | E5 |
| 15 Calibration | model against RTL, error statistics | not done (no model) | E3 |
| 16 Target scale | two competitive candidates beside the reference; 20 held-out workloads; capacities represented | partly | E4 |
| 17 Pareto and eleven questions | - | not in that form | E6 |
| 19 Separate commands | fifteen entry points | `make pe1_4` and its steps exist for those that were built | with each package |
| 20 Deliverable names | nine documents, among them a DMA source controller document, a synthesis and timing document, a PE-1.5 plan | docs/29 to docs/34 exist under other titles; the three named do not | with each package |
| 21 PE-1.5 readiness | eleven subjects of remaining work | not written | E7 |

## 7. Waivers proposed for the owner's decision

Each is a proposal. None is in effect, and none concerns a correctness or interface criterion.

| # | Subject (plan section) | Proposal | Reason | What replaces it |
|---|---|---|---|---|
| W1 | Bank word width 32 and 128 bytes (section 8) | waive 128; keep 32 as an L1-bench point only | the bank word equals the link word and the L0 word (64 bytes at the target); a 128-byte bank row needs rows wider than a link word, which docs/30 lists as not built and which changes both channels | stated as open, with the cost of building it |
| W2 | Read latency 4 and 8 (section 8) | waive 8; decide on 4 after the macro feasibility report says whether any candidate organisation needs it | `l1_bank` and the response path are written for 1 and 2; nothing in the record points to a macro of latency 8 | latency as a parameter of the lane-local organisation if O1 is taken up |
| W3 | Blocked and XOR bank maps (section 8, 13.1) | defer both to PE-1.5 | the interleaved map is the only one for which the per-bank write order argument of docs/35 section 4 holds as written; another map is new correctness work, not a sweep | the injectivity proof for the interleaved map, which is missing too and stays in M4 |
| W4 | Perfetto timelines and FST waveforms (section 20) | one representative run of each kind instead of a set | artifacts, no decision rests on them | named runs in E6 |
| W5 | Cycle model, stage B (section 8, AC-33) | **not proposed.** Listed here because docs/34 treated it as dispensable. This review does not recommend waiving it: the original plan makes it the instrument for capacity and bandwidth screening, and AC-33 has no content without it | - | E3 |

## 7a. Owner-approved scope amendments (2026-12-14)

Recorded in docs/38 section 9 as SA-1 to SA-4: 128-byte bank words, eight-cycle read latency, blocked and XOR bank maps, and
exhaustive waveform and timeline generation are **deferred by the owner**. They are unimplemented and unevaluated and are not counted
as satisfied in any row. W2's read latency 4 and W1's 32-byte words were not amended and remain required. The cycle model (W5) is
not waived.

## 8. What the owner is asked to decide

Listed once in docs/37 (decisions D1 to D8). Until then every row above stands as written, and no status in docs/34 is to be read as
an acceptance.

Decided on 2026-12-14: docs/38.

## 9. Closure progress against the matrix

Updated at every closure checkpoint. A row changes status only with committed evidence.

| Checkpoint | Criteria whose status changed | Evidence |
|---|---|---|
| `8e431be` (initial, tag `pe1_4-initial`) | the matrix of section 3 | as cited there |
| closure checkpoint 1 (contracts, RTL of M1 to M3 integrated, first evidence) | **none yet.** AC-08, AC-11, AC-12, AC-13, AC-14 have an implementation and first simulation evidence (docs/37 closure log); none is moved to "fully satisfied" before the reset scenarios on the integrated path, the formal properties and the seeded bugs of M4 exist | docs/37 section 10; `results/pe1_4_closure/l1_unit_v2.json` |
| closure checkpoint 2 (closed path integrated; protocol evidence in two benches) | **still none moved to "fully satisfied"**: AC-08, AC-11, AC-13, AC-14 now have RTL, unit evidence and 90 protocol runs with single-side resets and illegal descriptors (docs/37 closure log); they wait for M4 (formal properties, the eighteen seeded-bug categories, covers) and for target-scale runs on the closed path | `results/pe1_4_closure/protocol/protocol.json`, `results/pe1_4_closure/l1_unit_v2.json` |
| closure checkpoint 3 (M4 evidence; bounded optimisation investigation; Group E started) | **none moved to "fully satisfied" yet, by rule:** the evidence for AC-08, AC-11, AC-12, AC-13, AC-14, AC-17, AC-23, AC-24 and AC-25 now exists (18 of 18 seeded-bug categories; inductive invariants of the guard and the DMA-IN controller; end-to-end and reset checks bounded; protocol runs in two benches; docs/41, docs/42), but it was produced while files still changed, one formal check of the PE-1.4 set timed out under load and one closure check was still running. The criteria move when the final pass on the final commit confirms them. AC-38 unchanged: no CI result exists | docs/41, docs/42, docs/43; `results/pe1_4_closure/` |

<!-- closure-final-status: begin (tools/pe1_4c_acceptance.py) -->

## 10. Status at the end of the closure

Written by `tools/pe1_4c_acceptance.py` from the final pass; the evidence, the unresolved items with their seven fields and the recommended phase status are in docs/48.
Section 3 above stays the state at `8e431be`.

| criterion | at `8e431be` | at the end of the closure |
|---|---|---|
| AC-01 | fully satisfied | fully satisfied |
| AC-02 | fully satisfied | fully satisfied |
| AC-03 | partially satisfied | fully satisfied |
| AC-04 | fully satisfied | fully satisfied |
| AC-05 | fully satisfied | fully satisfied |
| AC-06 | fully satisfied | fully satisfied |
| AC-07 | fully satisfied | fully satisfied |
| AC-08 | not implemented | fully satisfied |
| AC-09 | fully satisfied | fully satisfied |
| AC-10 | partially satisfied | fully satisfied |
| AC-11 | not implemented | fully satisfied |
| AC-12 | partially satisfied | fully satisfied |
| AC-13 | not implemented | fully satisfied |
| AC-14 | not implemented | fully satisfied |
| AC-15 | partially satisfied | fully satisfied |
| AC-16 | fully satisfied | fully satisfied |
| AC-17 | partially satisfied | fully satisfied |
| AC-18 | partially satisfied | fully satisfied |
| AC-19 | fully satisfied | fully satisfied |
| AC-20 | fully satisfied | fully satisfied |
| AC-21 | fully satisfied | fully satisfied |
| AC-22 | partially satisfied | fully satisfied |
| AC-23 | partially satisfied | partially satisfied |
| AC-24 | partially satisfied | fully satisfied |
| AC-25 | not implemented | partially satisfied |
| AC-26 | partially satisfied | fully satisfied |
| AC-27 | partially satisfied | partially satisfied |
| AC-28 | not implemented | fully satisfied |
| AC-29 | fully satisfied | fully satisfied |
| AC-30 | not implemented | fully satisfied |
| AC-31 | partially satisfied | fully satisfied |
| AC-32 | partially satisfied | fully satisfied |
| AC-33 | not implemented | fully satisfied |
| AC-34 | partially satisfied | partially satisfied |
| AC-35 | partially satisfied | fully satisfied |
| AC-36 | partially satisfied | fully satisfied |
| AC-37 | partially satisfied | fully satisfied |
| AC-38 | not implemented | not satisfied |
| AC-39 | partially satisfied | fully satisfied |
| AC-40 | not implemented | fully satisfied |

Count: 35 fully satisfied, 4 partially satisfied, 1 not satisfied (at `8e431be`: 12, 18, 10). Seeded-bug categories: 18 of 18 (at `8e431be`: 8).

<!-- closure-final-status: end -->

## 11. The architecture owner's decision (2026-12-15)

The closure at `e58aee8` (tag `pe1_4-closure`) is accepted by the architecture owner as **CONDITIONAL PASS** (docs/50). The states of section 10 are
unchanged by the decision: AC-08, AC-11, AC-13 and AC-14 are accepted as closed; AC-23, AC-25, AC-27 and AC-34 stay partially satisfied and AC-38
stays not satisfied; SA-1 to SA-4 stay explicit scope amendments. The open items are carried as docs/50 section 2 says. This matrix is not
maintained further; PE-1.5 has its own (docs/53, proposed).

Addition of 2026-12-15 (docs/54): the owner approved scope amendment **SA-5**, deferring 32-byte L1 bank words beyond PE-1.5. It is recorded apart
from implemented functionality and does not change AC-27, which stays partially satisfied (read latency 4 is carried to PE-1.5f).

Addition of 2026-12-15 (docs/56, review stop 1 of PE-1.5): the owner accepted PE-1.5a with open obligations. For the carried criteria of this matrix
that means: **AC-23 and AC-25 keep their PE-1.4 states** (partially satisfied); the stage-a evidence (docs/55) established the round trip with
single-port banks at latency 2 by induction for a small configuration, the address-map lemma and the three covers, and left the inductive order
proof of the DMA-OUT engine, the discharge of assumption A3 and finding F-1 to stage f of PE-1.5. PE-1.4 remains CONDITIONAL PASS.

Addition of 2026-12-15 (docs/63, review stop 2 of PE-1.5): the owner accepted PE-1.5b and PE-1.5c with open obligations and approved the direction of
the ownership contract conditionally. Nothing in this matrix changes: **PE-1.4 remains CONDITIONAL PASS**; AC-23, AC-25, AC-27 and AC-34 stay
partially satisfied; **AC-38 stays not satisfied (NO CI RESULT)**. The traceability of PE-1.5 is docs/53 section 7.
