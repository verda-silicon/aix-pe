# 50. PE-1.4: the architecture owner's decision on the closure, and the decisions that prepare PE-1.5

> Status: RECORD of the architecture owner's review of 2026-12-15 ("PE-1.4 Final Architecture Review and PE-1.5 Preparation", kept outside the
> repository like the other briefs). It records decisions; it is not evidence, and it changes no result. The evidence is docs/41 to docs/48 at
> commit `e58aee8`. Where this record and docs/47, docs/48 or the first version of docs/49 differ, this record governs.
> **Later record: the owner approved the PE-1.5 plan and acceptance matrix with amendments on 2026-12-15 (docs/54); only stage a is authorized.**

## 1. The decision

**The PE-1.4 closure at commit `e58aee8` is accepted as CONDITIONAL PASS.**

The classification acknowledges that the correctness blockers found by the review of `8e431be` are closed and that the implementation and
verification evidence is substantial. It does NOT establish:

- full acceptance of all forty criteria of the original plan (`AIX_v2_pe_1p4.md`);
- feasibility in any technology (no cell library, no memory compiler and no timing flow was used);
- production readiness.

| | count | criteria |
|---|---|---|
| fully satisfied | 35 | all others |
| partially satisfied | 4 | AC-23, AC-25, AC-27, AC-34 |
| not satisfied | 1 | AC-38 |
| required seeded-bug categories covered | 18 of 18 | docs/48 section 5 |
| owner-approved scope amendments | 4 | SA-1 to SA-4: explicit amendments, NOT implemented functionality (docs/38 section 9, docs/48 section 4) |

Further:

- **AC-08, AC-11, AC-13 and AC-14 are accepted as closed** on the evidence reported in docs/48 (the DMA-IN source controller in RTL; no behavioural
  payload injection or per-request scheduling on the closed path; reset and identity handling against stale-response aliasing; refusal of illegal
  descriptors and addresses at acceptance without memory side effects).
- **The status of AC-23, AC-25, AC-27, AC-34 and AC-38 is preserved exactly as reported** (section 2). A conditional pass of the phase does not turn a
  partially satisfied criterion into a satisfied one, and no document of this repository may say so.
- **Everything historical is preserved**: the baselines of PE-0 to PE-1.3, the initial PE-1.4 results (`results/pe1_4/`, tag `pe1_4-initial` on
  `8e431be`) and the closure results (`results/pe1_4_closure/`). Later phases report beside them and do not rewrite them.
- **Named checkpoint**: the annotated tag `pe1_4-closure` on `e58aee8`. It marks the accepted closure; it freezes no architecture parameter.

## 2. The open criteria, carried as they are

| criterion | status (unchanged) | what is missing (docs/48 section 3) | where it is carried |
|---|---|---|---|
| AC-23 end-to-end formal checks | partially satisfied | (a) the DMA-OUT path is checked in pieces, not as one composed argument; (b) the round trip with single-port banks and read latency 2 is bounded to depth 13 while a checked read delivers from cycle 14, and the check to depth 16 is NOT ESTABLISHED (TIMEOUT at 3,600 s); (c) decode injectivity rests on a bounded check with a symbolic watched address and two refuted mutations, not on a lemma | PE-1.5a (section 5) |
| AC-25 formal reachability | partially satisfied | three of twelve targets have no cover: simultaneous DMA-IN and DMA-OUT, aging-based arbitration, exhaustion of the L1 read reservation window | PE-1.5a |
| AC-27 L1 organisation evaluated | partially satisfied | read latency 4 and a 32-byte bank word were not built and are not covered by an amendment | read latency 4: PE-1.5f. The 32-byte bank word: not assigned by this review; it stays open and is listed in docs/53 as a question for the owner |
| AC-34 integrated synthesis and critical paths | partially satisfied | no path attribution for the L1 at 64-byte words or for the integrated subsystem; no start and end flip-flops or fan-out; integrated synthesis at 8 x 8 only | PE-1.5f (structural, technology-independent part); a timing statement stays blocked without a library |
| AC-38 CI on the final implementation commit | **not satisfied** | no CI result exists: every run was refused by account billing before a job started; Docker is not available, so the Verilator 5.020 container was not revalidated | section 7 |

**A reading that must not be made.** The depth-13 result of `top2_roundtrip_1rw_latency_2` is a bounded result for the first thirteen cycles. It is
not a proof of the checked delivery, which first occurs at cycle 14. TIMEOUT and NOT ESTABLISHED are results of their own; neither is a PASS.

## 3. Configuration decisions

1. **The reference implementation stays the sole default** (`L1ORG = 0`).
2. **The lane-local write channel (`L1ORG = 2`, and with it `L1ORG = 3`) is not adopted.** Its sustained-throughput regression on single-port banks
   (up to 5.5 %) exceeds the 2 % threshold of decision D7. It stays in the repository as an experimental Pareto alternative and a negative result.
3. **The lane-banked read channel (`L1ORG = 1`) is retained only as an unmerged candidate**, pending a separate architecture decision. It is not
   switched on before or during PE-1.5 (section 4, Q2).
4. **Nothing is frozen**: L1 capacity; L1 bank count or port organisation; SRAM latency; physical DMA bandwidth; buffer capacities; product
   architecture.
5. **Validated working configurations** are only those the existing evidence supports. For PE-1.5 these are the configurations of the closed path
   that the closure ran (`config/pe14c_dev.yaml`, `config/pe14c_candidate.yaml` and the points of `results/pe1_4_closure/e_manifest.json`), with read
   latency 1 or 2, bank words up to 64 bytes and the interleaved map. A value outside that set is an experiment, not a working configuration.

### 3.1 The alternative channel organisations against the reference (summary of docs/43, for the separate decision on `L1ORG = 1`)

All numbers are those of docs/43 (`results/pe1_4_closure/org.json`, `org_s1*.csv`, `workloads*.csv`, `synthesis.csv`) at `e58aee8`. Logic is generic
gate equivalents without payload storage; depth is a count of NAND2 levels. Neither is an area, a frequency or a power figure.

| | reference `L1ORG = 0` | `L1ORG = 1` lane-banked read store | `L1ORG = 2` lane-local write stores | `L1ORG = 3` both |
|---|---|---|---|---|
| functional (simulated) | the record | 882 of 882 S1 runs, 206 of 206 workloads, 188 of 188 unit runs; **cycle-identical to the reference in all 1,276 runs** | 882 of 882 S1 runs, 206 of 206 workloads pass | 882 of 882, 206 of 206; unit bench 84 of 84, 14 of 14 directed |
| sustained words per cycle against the reference (S1, 882 points) | 1 | 1.000 to 1.000 | 0.945 to 1.180, geometric mean 1.002; **8 of 882 points more than 2 % slower, all on single-port banks** | as `L1ORG = 2` |
| workload cycles against the reference | 1 | 1.000 to 1.000 | 0.983 to 1.014, geometric mean 0.999 | as `L1ORG = 2` |
| logic of the changed channel (centre size, 64-byte words) | read 204,603 GE; write 218,575 GE | read 84,114 GE (**-58.9 %**) | write 79,403 GE (**-63.7 %**) | both |
| depth of the changed channel | read 67; write 97 | read 73 (+9.0 %) | write 102 (+5.2 %) | both |
| logic of a two-port L1, 1R1W / 1RW banks | 1,201,813 / 1,242,270 GE | -15.2 % / -21.9 % | -27.6 % / -29.7 % | -50.7 % / -52.0 % |
| depth of a two-port L1, 1R1W / 1RW banks | 138 / 148 | 136 / 151 (-1.4 % / +2.0 %) | 114 / 113 (-17.4 % / -23.6 %) | 115 / 118 (-16.7 % / -20.3 %) |
| control and metadata flip-flops (two ports) | 6,233 | 6,207 | 7,937 | 7,911 |
| formal: local invariant | inductive (PE-1.4 set) | **inductive** (`org_rd_invariant`, also at latency 2) | inductive for no-overflow and take limits only; **the reference's counting invariant is NOT shown** | as the two |
| formal: stream / contract | bounded | bounded (`org_rd_stream`, with resets, two-byte words) | bounded through `l1_top` only | round trips bounded to 13 (1R1W, covers 10 of 10), 13 (1RW, latency 2), 12 (resets) |
| seeded bugs in the alternative files | n/a | part of 11 of 11 detected | part of 11 of 11 detected | 11 of 11 |
| exists for | every configuration | lanes a power of two, store a multiple of the lanes, link words <= lanes | additionally port contract version 2 | both conditions |
| D7 thresholds | n/a | functional, throughput, workloads: met. Reduction: met on the channel, not met on the whole L1 by itself | throughput: **NOT MET**. Others met | throughput: **NOT MET** |
| **decision of this review** | **default** | **unmerged candidate; separate decision pending** | **not adopted; kept as a Pareto alternative** | **not adopted** |

Open before any decision on `L1ORG = 1` (from docs/43 section 6): its seeded bugs and stream checks would have to join the mandatory lists; and the
basis of the D7 reduction threshold (the changed block or the whole L1) is the owner's reading. Limits of the comparison: equal total buffering was
not measured for the write alternative (it holds one lane set of words less at an equal FIFO parameter), and the paths that remain longest with
`L1ORG = 3` at 64-byte words are not attributed.

## 4. The owner's answers to the five questions of docs/49 section 8 (first version)

| # | question | answer |
|---|---|---|
| Q1 | scope | **The staged structure PE-1.5a to PE-1.5f** (docs/49, revised). Technology-independent architecture work is not blocked by unavailable foundry libraries or SRAM compiler data (the former work packages 9 and 11) |
| Q2 | default channel organisation | **The reference implementation stays the sole default.** No switch to `L1ORG = 1` before PE-1.5, so that PE-1.5 does not carry two active channel organisations |
| Q3 | system-side stand-in | **Allowed**: the parameterized system-side agent of PE-1.5e may use an explicit request / response and flow-control protocol instead of an open-loop traffic pattern only. No real NoC and no routing fabric |
| Q4 | planner | **The imported historical planner and all historical results stay unchanged and read-only.** The capacity-aware planner is a new, separate component beside it |
| Q5 | acceptance form | **Numbered acceptance criteria starting at AC-41 are proposed for the owner's approval before PE-1.5 implementation begins** (docs/53) |

## 5. Formal verification carried into PE-1.5a

No further broad closure of PE-1.4 is launched. A BOUNDED formal follow-up is prepared as PE-1.5a (work package 0 of docs/49). It addresses:

1. the DMA-OUT engine, the transaction guard, the L1 write channel and the destination completion as a composed path;
2. the unresolved round-trip property with single-port banks and read latency 2;
3. an address-map injectivity lemma;
4. the three missing reachability targets: simultaneous DMA-IN and DMA-OUT, aging-based arbitration, exhaustion of the L1 read reservation window.

Method, in the owner's order of preference: compositional assume-guarantee reasoning, symbolic watched words, control / data abstraction and smaller
justified formal configurations, before a larger depth or a longer solver budget. The assumptions and guarantees at every module boundary are checked
for compatibility. TIMEOUT and NOT ESTABLISHED stay distinct from PASS. **No global deadlock-freedom claim is authorized.**

## 6. Scope of PE-1.5 and its boundaries

The stages PE-1.5a to PE-1.5f are defined in docs/49 (revised). Boundaries set by the owner:

- The matrix engine is not modified.
- Not implemented: PE-2; changes to persistent-K arithmetic; a complete command processor; a real vector unit; a NoC.
- Small-M matrix utilisation stays a P0 research topic of PE-2. PE-1.5 does not address it and is not judged by matrix utilisation alone.
- Timing and macro feasibility: registered descriptor validation and registered memory-interface boundaries are investigated where appropriate, with
  their cost in cycles and credits. No technology-specific frequency, area, power or SRAM feasibility is claimed without the libraries and compiler
  data. Technology-dependent packages may stay explicitly blocked; they are not prerequisites of the technology-independent experiments.

## 7. CI and reproducibility

- **AC-38 remains open.**
- Once account billing is resolved: one actual CI run tied to the PE-1.4 closure implementation commit (`e58aee8`, tag `pe1_4-closure`), recorded
  with run identifier, commit and the conclusion of every job.
- The Verilator 5.020 container is revalidated when Docker is available.
- A CI pass is not inferred from the local checks that run the same gates. A refusal for billing is not a functional test failure and not a result.

## 8. Deliverables of this review

| deliverable | where |
|---|---|
| this decision record, with the alternative-channel table and the answers to the five questions | docs/50 |
| the revised, staged PE-1.5 implementation plan | docs/49 (revision 2; the first version is in the history at `e58aee8`) |
| the proposed experiment manifest | docs/51, `spec/pe1_5/experiment_manifest_proposed.yaml` |
| the verification and formal-proof matrix | docs/52 |
| the proposed numbered acceptance matrix, AC-41 onward | docs/53 |

**After these are committed and pushed the work stops.** No PE-1.5 RTL, model, planner or experiment is started, and nothing of PE-2, until the owner
has reviewed and approved the acceptance matrix.
