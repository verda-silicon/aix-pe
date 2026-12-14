# 29. PE-1.4 plan: a parameterized L1 memory subsystem behind the bidirectional DMA

> Status: executed in PE-1.4. Results: docs/30 to docs/34, `results/pe1_4/`. Where the implementation differs from the plan below is
> listed in docs/34 ("Differences from the plan"). **The text below is the plan as written before any PE-1.4 implementation or
> experiment** (commit `b33d82a`); only this note was added. Nothing here freezes a microarchitecture, a capacity, a port
> organisation, an arbitration policy or a contract clause.

## 0. Where this plan comes from, and what it is not

The instruction that starts PE-1.4 (2026-12-13, kept outside the repository) asks to continue PE-1.4 "according to the previously
defined implementation plan, formal verification requirements, and acceptance criteria". **The record contains none of the three.**

| Record | What it says |
|---|---|
| aix-arch `research/pe-r0`, `decisions/ADR-R0-008-pe1_4-scope-boundaries.md` (status OPEN) | "No PE-1.4 plan exists"; an implementation plan "is written by the architecture owner after G2" |
| aix-arch `research/pe-r0`, `RESEARCH_STATUS.yaml` | G2 (PE-1.4 readiness) not approved; the Batch 3 independent review is pending; eight decision records PROPOSED or OPEN |
| `AIX_v2_pe_r0_review.md` section 1 | "There is no existing approved PE-1.4 implementation plan" |
| aix-pe `docs/12`, `docs/28` | PE-1.4 "not started" |

This document is therefore **the first PE-1.4 plan, written by the implementing session in this phase.** It is not a previously
approved plan and it does not claim that G2 was held. It is built from four sources and nothing else:

1. the nine requirements of the starting instruction (section 1);
2. the shape ADR-R0-008 recommends for a PE-1.4 proposal (S1 / S2: memory-architecture consolidation with every open item held as a
   parameter) and its table of what PE-1.4 may rely on, must treat as open and must not fix (section 3);
3. the proposed L1 / DMA contract clauses of PE-R0 Batch 3 (`reports/batch3/L1_DMA_CONTRACT_PROPOSED.md`, status PROPOSED), read as a
   list of what the present engines need from an L1;
4. the form of the PE-1.1 to PE-1.3 briefs (acceptance criteria, formal requirements, deliverables, checkpoints).

The acceptance criteria (section 10) and the formal requirements (section 8) are **proposed by this plan** in that form. If the owner
had other criteria in mind, the phase is to be judged against those and this section says so in advance.

PE-R0 stays as it is: no decision record is accepted, rejected or edited by PE-1.4, aix-arch is not modified, and errata E-38 and
ADR-R0-002 are untouched.

## 1. The nine requirements and where each is met

| # | Requirement (shortened) | Met by |
|---|---|---|
| 1 | L1 capacity, bank count, bank width, SRAM port organisation, DMA bandwidth, outstanding-transaction limits and buffer capacities parameterized | section 4: every one is a module parameter (and a runtime limit where the PE has one); criterion 4 tests a grid, not a point |
| 2 | no assumption specific to a B300-attached FFN accelerator, an HBM system or a multi-die topology | section 4: the subsystem is a memory server with N identical stream ports; no port knows what is behind it; criterion 5 is a text and parameter audit |
| 3 | the 64 x 64 BF16 engine is the validation target, not a product decision | section 6: target-scale runs use it; reduced scales run the same RTL; the L1 RTL takes no engine parameter except the word size of the link |
| 4 | small-M GEMM, M = 1, 2, 4, 8, 16, 32: memory traffic, operand reuse, DMA efficiency, matrix utilisation | section 6, set W-M |
| 5 | synthetic traffic for grouped expert GEMM, weight-resident FFN execution and attention-like access; proxies kept apart from hardware capabilities | section 6, set W-P; section 7 (labelling rule) |
| 6 | external L1 interface independent of the system interconnect | section 4: the system side is the same neutral stream port as the PE side; no NVLink, PCIe, RDMA, HBM or LPDDR adapter exists or is assumed |
| 7 | recommendations apart for high-throughput GEMM, small-batch inference, memory-intensive workloads | section 9 |
| 8 | MOE-A2 is not reopened | no product, cost or break-even statement is made; MOE-A and MOE-A2 are not inputs |
| 9 | no dedicated FFN engine, attention engine, quantization datapath or full NoC | section 2 (out of scope) |

## 2. Source and scope

| Item | Value |
|---|---|
| Repository, branch | `verda-silicon/aix-pe`, `main` |
| Starting commit | `23bb7d2e5b71578e06ee0361644e1a6efaf0b597` (PE-1.3 complete; CI run 48820235769 on `d84ce9f` green, 8 of 8 required jobs) |
| Baseline tag | `pe1_3-baseline` (exists, owner approved, annotated "experimental reproducibility baseline"; **not moved**). `pe0-baseline`, `pe1_1-baseline`, `pe1_2-baseline` unchanged |
| Authoritative documents | docs/14 to docs/19 (contract version 1), docs/23 to docs/28 (version 2, bidirectional DMA), `config/pe13_candidate.yaml` |
| Research inputs (not decisions) | aix-arch `research/pe-r0` at `b3b85b03`: ADR-R0-005, -006, -007, -008; `L1_DMA_CONTRACT_PROPOSED.md`; `L1_SIZING_FAULTS.md` |

**In scope.** An L1 memory subsystem as synthesizable RTL on the two DMA links of PE-1.3: banked storage behind a macro boundary, a
read channel and a write channel per port, a bank interconnect with arbitration, N identical ports (the PE on port 0); its
integration in the subsystem top behind a parameter whose default is the subsystem as it was; a monitor of the L1 side of the link;
unit and integrated verification, formal checks, generic synthesis; the workload sets of section 6; a recommendation per workload
class.

**Out of scope, and not started.** PE-1.5 and PE-2. A NoC or any interconnect adapter. The command processor and an RTL scheduler (the
issuer of descriptors and of L1 read requests stays the behavioural harness). A vector unit. A dedicated FFN engine, an attention
engine, a quantization datapath. An accumulator bank or long-K combiner (ADR-R0-001: must not fix). Any numerical threshold
(ADR-R0-002). Technology libraries, SRAM macro selection, timing closure, area or power in any process. Error recovery beyond what
section 5 lists. No recursive or automated optimisation: every experiment list is fixed in a manifest before it runs.

**Rules inherited.** Imported RTL and benches are not edited (provenance check). Historical results, configuration names and defaults
do not change; every new top-level parameter defaults to the subsystem as it was. Tables in documents are generated from result
files. Bounded and inductive formal results are reported apart. The behavioural L1 model of PE-1.3 stays, unchanged, as the reference
the earlier phases ran against.

## 3. What PE-1.4 relies on, holds open, and does not fix (after ADR-R0-008)

| Item | Treatment in PE-1.4 |
|---|---|
| Both baselines reproduce; CI passed on the head | relied on; re-checked by the regression step |
| L0 result-traffic envelope (up to 2 - 1/nb times PE-1.3's) | open: no L1 size or rate is derived from PE-1.3's traffic alone; buffers are parameters and are swept |
| Accumulator location, inter-block format; numerical thresholds; completion unit | not fixed: nothing in the L1 depends on them. The write channel acknowledges per request because the present read-out engine needs exactly that (clause E-3); the unit of completion towards a consumer stays the scheduler's |
| Row-maximum structure | no effect on memory |
| Read level order, wording of the wait bound; response store size, read bound | open parameters, as they are |
| L1 obligations | **stated**: section 5 lists each clause, the alternative the RTL implements and the check that observes it |
| Descriptor legality, job legality (proposed rules) | the L1 checks what it can see (zero length, range) and reports it; it accepts no rule as decided |

## 4. Architecture

```text
            port 0 (the PE: the two DMA links of docs/25)                port 1 .. NP-1 (system side: same port, nothing assumed behind it)
   read request   ingress stream   write request  egress stream  ack        read request ... (identical)
        |              ^                |              |           ^
   +----v--------------|-----+    +-----v--------------v-----------|--+
   |  l1_rd                  |    |  l1_wr                            |          one l1_rd and one l1_wr per port
   |  request queue (RQ)     |    |  request queue (WQ), receive FIFO |
   |  NLR read lanes         |    |  (WF words), NLW write lanes,     |
   |  reorder store (RB)     |    |  acknowledgment in request order  |
   +----|--------------^-----+    +-----|-----------------------------+
        | word requests | responses     | word writes (mask)
   +----v---------------|---------------v-----------------------------+
   |  l1_xbar: lanes -> banks; per bank an arbiter over the channels   |
   |  (the PE-1.3 bank arbiter, policies R0 to R3, instantiated)       |
   +----|------------|------------|------------|-----------------------+
     l1_bank      l1_bank      l1_bank   ...  (NB banks, DEPTH words of WB bytes, 1RW or 1R1W, read latency 1 or 2)
```

New files, all beside the existing RTL: `rtl/l1/l1_bank.v`, `l1_xbar.v`, `l1_rd.v`, `l1_wr.v`, `l1_top.v`; simulation-only
`rtl/interfaces/l1_link_monitor.sv`. `rtl/matrix_subsystem_top.sv` (new in this repository, not imported) gains the parameter `L1`
(default 0: no L1 RTL, every port and every result as before) and, with `L1 = 1`, an `l1_top` whose port 0 is wired to the two DMA
links.

Parameters (requirement 1). Names are those of `l1_top`; the top prefixes them with `L1`.

| Parameter | Meaning | Range built and tested | Runtime limit |
|---|---|---|---|
| `NB` | banks | 1, 2, 4, 8, 16 (a power of two) | - |
| `DEPTH` | words per bank; capacity = `NB * DEPTH * WB` bytes | 2 to 2^20 | - |
| `WB` | bytes per bank word (the bank width); equals the word of the link | 1, 8, 16, 32, 64 | - |
| `MASKG` | bytes per write-mask bit | 1, `WB` | - |
| `TP` | bank port organisation: 0 one read / write port (1RW), 1 one read and one write port (1R1W) | 0, 1 | - |
| `RLAT` | bank read latency in cycles | 1, 2 | - |
| `NP` | ports (port 0 is the PE) | 1, 2, 3 | - |
| `NI`, `NO` | link width of a port in words per cycle, towards the port and from it (DMA bandwidth) | 1, 2, 4, 8 | `cfg_iw`, `cfg_ew` per port |
| `NLR`, `NLW` | read lanes and write lanes of a channel (bank accesses it can make per cycle) | 1, 2, 4, 8 | - |
| `RQ`, `WQ` | read and write requests accepted and not finished (outstanding-transaction limits) | 1 to 16 | `cfg_rmax`, `cfg_wmax` per port |
| `RB` | reorder store of a read channel in words (response buffer) | `NLR` to 256 | - |
| `WF` | receive FIFO of a write channel in words | `NO` to 256 | - |
| `POL`, `BND` | per-bank arbitration over the channels: R0, R1 round robin, R2 static order, R3 levels with a wait bound | 0 to 3; bound 1 to 250 | levels per channel |

What is deliberately **not** a parameter in PE-1.4, and is recorded as open instead: rows wider than a link word (several link words
per bank row); true dual-port banks (2RW); a blocked instead of an interleaved address map; more than one clock.

Requirement 2 and 6: the L1 RTL has no parameter, port or constant that names a matrix dimension, a model, a link technology or a
die. A port is: a read request (byte address, words, valid bytes of the last word), a word stream with count / take flow control
(docs/15, CT1 to CT4), a write request (address, words, last bytes, identifier, epoch), a word stream, an acknowledgment. Port 0 is
that of docs/25 without change. What drives ports 1 and above is not specified; an adapter to any interconnect is not written.

## 5. The L1 side of the link contract: what the RTL implements

Under the (a) alternatives of the proposed contract the present engines need no change and every guarantee rests on the L1. PE-1.4
implements the L1 so that these obligations hold **by construction and by check**; this is an implementation of the proposal's (a)
alternatives for the purpose of having an L1 at all. It does not select them: the (b) alternatives (identifiers on the read stream, a
length echo, error answers) stay open and would change the PE side.

| Clause | Obligation on L1 | Implemented as | Observed by |
|---|---|---|---|
| O-1 (a) | read requests answered in acceptance order, words in address order, no gap, no foreign word | one request queue; a reorder store indexed by stream position | link monitor; formal (order, bounded); unit scoreboard |
| E-1 (a) | exactly the requested number of words, each once | as above | the same |
| O-3 (a), E-3 | one acknowledgment per write request, in acceptance order | acknowledgment from the head of the request queue only | link monitor; formal; scoreboard |
| T-1, T-2 | no acknowledgment before the last word is taken and committed | a per-request count of uncommitted words; "committed" = written to the bank, readable by a read request accepted in a later cycle | formal; scoreboard with the commit observation |
| C-2 | commit in stream order to consecutive word addresses, of the last word only the valid bytes | dispatch in stream order; within a bank the oldest word first; byte mask | final-image comparison; formal for one symbolic word |
| C-3 | a word is taken only if it can be held until commit | take is limited by the free places of the receive FIFO and by what accepted requests expect | formal (no overflow, inductive attempt) |
| C-4 | each side states its outstanding limit | `WQ` / `cfg_wmax`, `RQ` / `cfg_rmax` | formal |
| I-1, I-3 | identifier and epoch returned unchanged | stored with the request | scoreboard; formal |
| R-1 | on reset everything in flight is dropped; committed words stay | channel state reset; bank contents not reset | protocol scenario; formal reset check |
| T-3, T-4 | a latency bound, or none | **no number is promised.** The measured distributions are reported per configuration; a bound exists only under the stated arbiter assumptions | measurement |
| D-4, C-2 (illegal address) | open in the proposal | a request with zero words or leaving the capacity raises a sticky flag and is served with the address wrapped; reported, not decided | unit test |

## 6. Experiments

Staged; no Cartesian product; each stage's list is written to `results/pe1_4/manifest.json` before it runs. Identical stimuli and
seeds for every candidate of a comparison.

| Stage | Vehicle | What varies | Planned upper bound |
|---|---|---|---|
| S0 unit | `l1_top` alone in a C++ bench with a transaction scoreboard (independent byte model of the memory) | every parameter of section 4 on a declared grid; seeds; link back-pressure patterns | 400 runs, every check passing |
| S1 L1 design space | the same bench with the traffic families below on port 0 and optional system traffic on port 1 | one factor or one pair at a time around a centre point | 1,500 points |
| S2 integrated, reduced scale | the C++ workload harness at 8 x 8 and 16 x 16, the PE-1.3 candidate with `L1 = 1` | (i) the PE-1.3 bases with the RTL L1 in place of the behavioural model; (ii) sets W-M and W-P; at most 8 L1 hardware points | 400 runs |
| S3 integrated, target scale | 64 x 64 BF16, `config/pe14_candidate.yaml` | sets W-M and W-P; at most 4 L1 hardware points on a subset | 60 runs |
| Held out | seeds not used above, run once on the points recommended and on the centre | - | 40 runs |

**Set W-M, small-M GEMM** (requirement 4). FULL tiles of M x K x N on the generator of the earlier phases (unchanged, through
`legacy/`), with M = 1, 2, 4, 8, 16, 32 and, as the reference, M = R. At the target: K = 128, N = 64. Two residency cases each:
every operand new per tile, and the K x N operand resident. Reduced scale uses the M values that fit the array. Reported per
workload: L1 words read and written per tile and per useful multiply-accumulate; operand words delivered against operand words the
engine consumed (reuse); DMA words per cycle against the link width, descriptor count and words per descriptor (DMA efficiency);
useful multiply-accumulates per array cell and cycle (matrix utilisation).

**Set W-P, workload proxies** (requirement 5). Three access patterns, each defined by its memory traffic only:

| Proxy | Pattern |
|---|---|
| grouped expert GEMM | several K x N operand blocks; tiles select them in groups; a block that is not in L0 is fetched from L1; small M; results exported per tile |
| weight-resident FFN | the K x N operand loaded once and resident; a new M x K operand per tile from L1; results exported per tile |
| attention-like | the M x K operand resident; a new K x N operand per tile from L1 (long sequential reads), results exported, and on the system port long reads with short appended writes |

Each proxy exists twice: as tile workloads in the integrated harness (real operands through the matrix engine) and as request
streams in the L1 bench (S1), where the gaps between requests are parameters, not measurements.

Measurements at the L1: words per cycle per channel; request-to-first-word and last-word-to-acknowledgment latency (minimum, mean,
maximum); wait cycles by cause (arbitration, own-lane bank conflict, store or FIFO full, link not taking, no request header);
maximum occupancy of every buffer against its capacity; bank read / write activity.

## 7. Labelling rule for proxies (requirement 5)

A proxy is a traffic pattern. Every table, file name and sentence that reports a proxy result carries the word "proxy" and the
evidence class of section 11. No document of this phase states that the PE implements expert routing, an FFN, attention, a softmax,
a key-value cache or any model operation: the hardware that exists is the matrix engine, the L0 subsystem, the two DMA engines and
the L1 of this phase. Each proxy definition lists what a real workload of that name would need and this repository does not have.

## 8. Formal verification requirements (proposed by this plan)

Tools as before: Yosys, yosys-smtbmc, z3. Each check states its depth, whether it is bounded or inductive, and its assumptions.

| Id | Module | Property | Kind sought |
|---|---|---|---|
| F1 | `l1_rd` | stored + in flight never exceeds `RB`; a response always finds its place (no drop) | inductive, bounded as fallback |
| F2 | `l1_rd` | for a symbolic stream position: the word offered there is the response of the read issued for the address `base + position` of its request; positions leave in order, each once | bounded |
| F3 | `l1_rd`, `l1_wr` | accepted and unfinished requests never exceed the limits | inductive |
| F4 | `l1_wr` | the FIFO never overflows; no word is taken that no accepted request expects | inductive, bounded as fallback |
| F5 | `l1_wr` | an acknowledgment is given only when every word of the oldest request is committed; one per request; identifier and epoch are the request's | bounded, and the counting invariant by induction |
| F6 | `l1_wr` | for a symbolic word of a request: it is written to `address + index`, with the full mask or, if last, the valid bytes | bounded |
| F7 | `l1_xbar` | per bank and cycle at most one access (1RW) or one read and one write (1R1W); a grant goes to a lane that asks for that bank; the response of a grant returns after `RLAT` cycles with its tag | bounded and inductive |
| F8 | arbiter | bounded waiting at the client counts the L1 uses (R1: clients - 1; R3: bound + clients - 1), under the PE-1.3 assumptions; the R0 and R2 counterexamples restated | inductive |
| F9 | `l1_top` (small) | a word committed by an acknowledged write request is what a later read request returns for that address (symbolic address and data, no write to it in between) | bounded |
| F10 | link monitor on `l1_top` | the obligations O-1 (a), E-1 (a), O-3 (a), E-3, T-1 hold on port 0 for symbolic legal traffic | bounded |
| F11 | reset | after a reset no response, word or acknowledgment of the time before it appears | bounded |
| F12 | seeded bugs | at least ten mutations, one per obligation of section 5, each detected by a named check (formal or bench) | - |

No global deadlock-freedom claim and no liveness proof is planned; forward progress is argued from F1 and F4 (the banks are never
back-pressured) and observed in simulation. If an inductive proof cannot be established the document says for which property and
why, and the bounded result is reported as bounded.

## 9. Recommendations to be produced

Three separate recommendations (requirement 7), each with the measured basis, the points that speak against it, and what stays open:
**high-throughput GEMM** (long descriptors, full tiles, link-limited); **small-batch inference** (small M, short descriptors,
latency of a request rather than the rate); **memory-intensive workloads** (traffic that exceeds L0 residency: the proxies, the
system port in use). Each names L1 parameters, not a product. A common default is proposed only if the three do not contradict each
other on a parameter; where they do, the contradiction is the result.

## 10. Acceptance criteria (proposed by this plan)

PE-1.4 is complete only when:

1. The PE-1.3 baseline is preserved: the tag is not moved; no historical result, configuration or imported file changes; the PE-0
   to PE-1.3 regression and formal sets re-run with the recorded results.
2. This plan is committed before any PE-1.4 RTL or experiment.
3. The L1 subsystem exists as synthesizable RTL: banks, both channels, the interconnect, N ports.
4. Every item of requirement 1 is a parameter, and a declared grid over all of them builds and passes the unit bench.
5. No assumption specific to one product, memory technology, interconnect or topology is in the RTL or its interface (audit of
   parameters, ports and comments, recorded).
6. The 64 x 64 BF16 engine is used as the validation target only: the L1 RTL does not depend on it, and reduced scales run the same RTL.
7. The L1 obligations of section 5 are stated, implemented and each observed by a named check.
8. Unit verification: every S0 run passes the scoreboard (data, order, exactly once, acknowledgment timing, final image).
9. Integrated verification: the PE-1.3 workloads pass with the RTL L1 in place of the behavioural model (L0 and L1 images equal to
   the functional reference, no contract violation); the difference in cycles from the behavioural model is reported, not hidden.
10. C++ and SystemVerilog benches give identical logs on the protocol scenarios with the RTL L1.
11. The small-M set (M = 1, 2, 4, 8, 16, 32) is run at target scale with the four measures of section 6.
12. The three proxies are run in both vehicles and are labelled as proxies everywhere.
13. The formal requirements F1 to F12 are executed; bounded and inductive results are reported apart; every limitation is written down.
14. Generic synthesis and path-depth reports exist for every new module and for the L1 at practical sizes; no technology statement.
15. The system port is exercised (two-port runs) and its independence from any interconnect is documented.
16. Three recommendations are given apart (section 9), with the evidence against each.
17. Raw data, manifests and reproduction commands are committed; tables in documents are generated.
18. No scope expansion: no FFN engine, attention engine, quantization datapath or NoC; MOE-A2 not reopened; PE-1.5 not started.
19. The required CI jobs pass on the implementation commit and the result is recorded.
20. Nothing is frozen: every recommendation is marked for architecture review.

An unmet criterion is an open item and the phase is then not reported as passed.

## 11. Evidence classes

RTL-SIMULATED (Verilator, the RTL of this repository); FORMAL-BOUNDED and FORMAL-INDUCTIVE (with depth and assumptions);
SYNTHESIZED-GENERIC (Yosys gates, no technology); MODEL (the behavioural L1 model of PE-1.3, where a comparison uses it); PROXY (a
traffic pattern standing for a workload class). A number carries the weakest class of its inputs. Reduced scale and target scale
are stated per table.

## 12. Deliverables

This plan; the L1 architecture and interface document; the statement of L1 obligations with a versioned specification file
(contract versions 1 and 2 stay valid); the RTL of section 4; the link monitor; the unit bench and scoreboard; harness and
protocol-pair extensions; `config/pe14_candidate.yaml` (separately named; no historical default changes); workload generators for
W-M and W-P; `formal/pe1_4.py`, `synth/pe1_4.py`, `tools/pe1_4.py` (`make pe1_4`, `make pe1_4-quick`); raw results and generated
reports under `results/pe1_4/`; the design-space document with the three recommendations; the acceptance document; a CI job.

## 13. Checkpoints

1. This plan (commit).
2. L1 RTL, unit bench, S0 (commit).
3. Top integration, harness, link monitor, protocol pair, PE-1.3 workloads on the RTL L1 (commit).
4. Workload sets, S1 to S3 and held out, formal, synthesis, regression, reports and documents (commit, push, CI).
5. The CI result of the implementation commit recorded (commit, push). **Stop for architecture review. PE-1.5 is not started.**
