# 22. PE-1.2: DMA ingress organisation DSE

Scope, method and acceptance framework: docs/21. This document says what was built, how it was compared, what was found and what is
recommended **for architecture review**. Nothing is selected or frozen, and PE-1.3 is not started. Every table below is generated from
`results/pe1_2/` (`make docs`); the same tables, with more detail, are in `results/pe1_2/analysis.md` and `results/pe1_2/report.html`.

Evidence classes: ANALYTICAL / model, RTL-SIMULATED, SYNTHESIZED (generic gates: no library, no memory macro, no wires), FORMALLY-VERIFIED
(bounded unless "induction" is said). Gate equivalents are not an area and NAND2 levels are not delays.

## Baseline and what changed

Baseline: annotated tag `pe1_1-baseline` (the accepted PE-1.1 commit). `python3 tools/pe1_2.py baseline` checks on every run that no file
under `results/pe0`, `results/pe1_1` or `results/aix_arch` differs from the tag and that no imported file differs from its provenance hash.

| Changed | What |
|---|---|
| `rtl/dma/l0_ingress_lanes.v` (new) | organisations C and D |
| `rtl/dma/l0_ingress_framed.v` (new) | organisations B and E |
| `rtl/dma/l0_ingress_sel.v` (new) | wiring only: one instance of the organisation named by a parameter; no logic, no register, nothing added to any path |
| `rtl/matrix_subsystem_top.sv` | parameter `INGORG` (default 0); the buffer is instantiated through the selector. With 0 that is `l0_ingress` itself |
| `rtl/dma/l0_ingress.v`, the DMA engine, the arbiters, the banks, the matrix engine, every other RTL file | **unchanged** |
| `sim/cpp/pe_sim.cpp` | measurements of the buffer (`INGS` lines), sender `lkmode=4` (gated, offers held), `lkcred` (credits a sender may count on) |
| `formal/contracts/ingress_contract.sv` | parameter `ORG`; for the framed organisations the room may be below `slots - level`; one assertion added for all (the oldest word is always presented) |

No interface adapter was needed: every organisation has the ports of `l0_ingress`. The SV bench `tb_mxs.sv` (imported, unchanged)
instantiates `l0_ingress` by name; for another organisation it is given a generated module of that name that contains only the
organisation (`tools/pe_run.py ingress_overlay`).

## The organisations as built

All five have the same ports, obey CT1 to CT3 on the input, present words in stream order and let the DMA take the first `take`.
**None reorders words or lets a word pass a blocked head.**

| | Organisation | How a word finds its place | What it pays |
|---|---|---|---|
| A | generalized FIFO (`l0_ingress`, the reference) | one array; a beat is written at the write pointer, the output reads at the read pointer | four writes and four reads of one array per cycle, each at a rotating position |
| B | fixed-lane FIFO | frames of 4 slots; word k of a beat always goes to slot k of a new frame | a beat of fewer than 4 words leaves slots empty (padding); room is counted in free frames; the output shows the head frame and the next only (head-of-line blocking) |
| C | banked circular buffer | 4 lanes; word n of the stream goes to lane n mod 4; each lane is a small circular memory | a lane pointer pair per lane; same behaviour as A |
| D | per-lane skid buffers | the same 4 lanes, each a shift register whose head is always entry 0 | the payload shifts; same behaviour as A |
| E | limited lane rotation | frames of 2 slots; word k goes to slot k mod 2 of one or two frames | as B, with half the frame: padding only with one-word beats |

Two points where the built organisations differ from the sketches of docs/21, both because of the review's requirement of strict order:

- **C** was sketched as "a word's ingress bank matches its destination bank, so a bank conflict stalls only its own bank". Letting the
  other banks continue would let later words pass a blocked head. C as built keeps the stream order across its lanes; what remains of
  the idea is the storage organisation (each lane takes one write and one read per cycle).
- **D** was sketched as "one or two registers per lane, no shared queue". That is D's *native minimal* configuration (8 slots); the same
  RTL with deeper lanes gives the other capacities.

Because C and D keep the order and compute their room exactly as A does (`slots - level`), **they are the same machine as A seen from
outside**: at equal slots their acceptance and presentation are identical cycle for cycle. That is a result, not an assumption: it is
checked by the models, by the unit bench, and in every system run (below). They can differ from A only in hardware.

## Method

1. **Reference models** (`model/reference/ingress_models.py`): cycle-exact models of the five organisations.
2. **Unit bench** (`tools/ingress_unit.py`): the RTL of each organisation against its model, trace for trace, with every word checked
   against its position in the stream; six geometries, up to twelve sender / reader schedules each.
3. **Analytical screening** (`tools/ingress_dse.py screen`): the models alone under synthetic sender and reader schedules.
4. **Reduced-scale RTL**: the whole subsystem at 8x8 and 16x16 (four and eight banks), six base workloads, every organisation, five
   capacity points, three link widths, four contract-legal senders.
5. **Selection for the target scale**: the reference and the two strongest. C and D were taken: they are the only candidates that lose
   nothing against A in any run, and they cost the least logic. B and E lose cycles at equal slots and cost more logic than C and D at
   every size (tables below); they were not taken further.
6. **Target-scale RTL**: 64x64, 64-byte words, four and eight banks, 64 / 128 / 256 B/cycle, three senders.
7. **Synthesis** (`synth/ingress.py`): each organisation alone in the generic flow of PE-0, with the longest path between groups of
   ports MEASURED on the mapped netlist (the paths of a buffer continue in different neighbours).
8. **Formal**, **protocol scenarios**, **C++ / SV differential**, **historical regression**.

**Equal stimulus.** A point is a base workload from the unchanged aix-arch generator in which only `INGORG`, `INGQ`, `INGNI` and the
sender options are changed (and, where the base is named "as W3", the wait bound). Word sequence, sender availability schedule, seeds,
vector and result traffic are identical for every organisation. Each organisation's own backpressure decides when it accepts; nothing
forces equal acceptance cycles.

**Contract-legal senders only.** Steady; gated with offers held until taken (`lkmode=4`, new); credits. The historical abstract link and
the historical gated sender that withdraws offers appear only in the reproduction tables.

**Capacity.** Slots are not capacity for B and E: with one-word beats a frame holds one word. Each organisation is therefore compared
(a) at equal slots (8, 16, 32), (b) in the configuration that *guarantees* 16 words whatever the beat sizes (A, C, D: 16 slots; E: 32;
B: 64), with the larger array charged in storage and logic, and (c) in its native minimal configuration (A, C: 4 slots = one beat; D: a
register and a skid entry per lane = 8; B: two frames = 8; E: four frames = 8). A credit sender is given only the guaranteed words as
credits.

## Contract-legal baseline (requirement 1)

The reference organisation, RTL unchanged. Every historical run with a physical link reproduces its record with its own sender. The
runs whose sender withdrew untaken offers were repeated with the offers held; these, with the steady and credit runs, are the baseline
for architecture comparison. The historical gated-sender cycle counts stay in the repository for reproduction only.

<!-- GEN:pe12_legal -->
| suite | historical sender | runs | reproduce their record | runs with contract violations (historical) | violations (historical) | legal sender | violations (legal) | final-memory mismatches (legal) | runs whose cycles differ | cycles historical (sum) | cycles legal (sum) | cycles in which an offer was held |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pe_point | steady | 2 | 2 | 0 | 0 | unchanged (already legal) | 0 | 0 | 0 | 8439 | 8439 | 0 |
| regress | credits | 14 | 14 | 0 | 0 | unchanged (already legal) | 0 | 0 | 0 | 8615 | 8615 | 0 |
| regress | gated, withdraws offers (CT4 violation) | 8 | 8 | 8 | 293 | gated, offers held | 0 | 0 | 8 | 9749 | 7911 | 256 |
| regress | steady | 10 | 10 | 0 | 0 | unchanged (already legal) | 0 | 0 | 0 | 4775 | 4775 | 0 |
| validate | credits | 7 | 7 | 0 | 0 | unchanged (already legal) | 0 | 0 | 0 | 36250 | 36250 | 0 |
| validate | gated, withdraws offers (CT4 violation) | 9 | 9 | 7 | 820 | gated, offers held | 0 | 0 | 5 | 72439 | 63931 | 4929 |
| validate | steady | 26 | 26 | 0 | 0 | unchanged (already legal) | 0 | 0 | 0 | 82507 | 82507 | 0 |
<!-- /GEN -->

A sender that holds its offers is never slower here than the one that withdrew them: the withdrawn words had to be offered again in a
later window.

<!-- GEN:pe12_legal_runs -->
| suite | run | scale | banks | slots | width (words) | recorded cycles | historical cycles | historical violations | legal cycles | difference | held-offer cycles |
|---|---|---|---|---|---|---|---|---|---|---|---|
| regress | reg1_fresh__l2_w3_red | 8 | 4 | 4 | 4 | 1850 | 1850 | 56 | 1534 | -316 | 41 |
| regress | reg1_weight__l2_w3_red | 8 | 4 | 4 | 4 | 1110 | 1110 | 33 | 914 | -196 | 27 |
| regress | reg1_act__l2_w3_red | 8 | 4 | 4 | 4 | 782 | 782 | 23 | 626 | -156 | 26 |
| regress | reg1_n5__l2_w3_red | 8 | 4 | 4 | 4 | 1491 | 1491 | 45 | 1203 | -288 | 36 |
| regress | reg1_split__l2_w3_red | 8 | 4 | 4 | 4 | 1970 | 1970 | 60 | 1589 | -381 | 48 |
| regress | reg1_split_weight__l2_w3_red | 8 | 4 | 4 | 4 | 809 | 809 | 24 | 651 | -158 | 27 |
| regress | reg1_irregular__l2_w3_red | 8 | 4 | 4 | 4 | 802 | 802 | 24 | 651 | -151 | 26 |
| regress | reg1_special__l2_w3_red | 8 | 4 | 4 | 4 | 935 | 935 | 28 | 743 | -192 | 25 |
| validate | r_99d860396f | 16 | 8 | 4 | 4 | 12394 | 12394 | 192 | 10998 | -1396 | 170 |
| validate | r_68bc62421e | 16 | 8 | 256 | 4 | 6250 | 6250 | 0 | 6250 | 0 | 0 |
| validate | r_ef8bba46ca | 16 | 8 | 4 | 16 | 12394 | 12394 | 192 | 8298 | -4096 | 896 |
| validate | r_11cd8a1e8f | 16 | 8 | 192 | 16 | 2349 | 2349 | 33 | 2349 | 0 | 201 |
| validate | r_6b6cdc10de | 16 | 4 | 4 | 8 | 12404 | 12404 | 192 | 9979 | -2425 | 458 |
| validate | r_9d10dc0d23 | 16 | 4 | 256 | 4 | 6889 | 6889 | 75 | 6889 | 0 | 1994 |
| validate | r_540488648b | 16 | 8 | 16 | 2 | 4250 | 4250 | 0 | 4250 | 0 | 0 |
| validate | r_a8cecb6e5a | 64 | 4 | 16 | 4 | 7847 | 7847 | 22 | 7835 | -12 | 584 |
| validate | r_531b602ced | 64 | 4 | 64 | 16 | 7662 | 7662 | 114 | 7083 | -579 | 626 |
<!-- /GEN -->

## Results

### Pareto comparison

Cycles are relative to the reference with 16 slots under the same workload, width and sender. Logic and paths at the target word size.

<!-- GEN:pe12_pareto -->
| configuration | organisation | slots | payload bits | RTL = model | protocol scenarios | contract violations (all runs) | bounded check | induction | seeded bugs | cycles / reference, reduced (mean) | worst | cycles / reference, target (mean) | worst | logic GE without payload | control flip-flops | longest path | register -> reader data | dominated by | on the front |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| guarantees 16 words (1 KiB) | A generalized FIFO (reference) | 16 | 8192 | 70 of 70 | 32 of 32 | 0 | PASS to depth 14 | order / data: not established | 4 of 4 | 1 | 1 | 1 | 1 | 147771 | 13 | 38 | 14 | C | no |
| guarantees 16 words (1 KiB) | B fixed-lane FIFO | 64 | 32768 | 70 of 70 | 32 of 32 | 0 | PASS to depth 12 | order / data: not established | 2 of 2 | 1.032 | 1.407 | not run |  | 547636 | 71 | 48 | 48 | A C D E | no |
| guarantees 16 words (1 KiB) | C banked circular buffer | 16 | 8192 | 70 of 70 | 32 of 32 | 0 | PASS to depth 14 | order / data: not established; control invariants: established | 4 of 4 | 1 | 1 | 1 | 1 | 51044 | 25 | 37 | 16 | - | yes |
| guarantees 16 words (1 KiB) | D per-lane skid buffers | 16 | 8192 | 70 of 70 | 32 of 32 | 0 | PASS to depth 14 | order / data: not established; control invariants: established | 4 of 4 | 1 | 1 | 1 | 1 | 57357 | 21 | 40 | 15 | C | no |
| guarantees 16 words (1 KiB) | E limited lane rotation | 32 | 16384 | 60 of 60 | 32 of 32 | 0 | PASS to depth 12 | order / data: not established | 2 of 2 | 0.994 | 1.025 | not run |  | 275450 | 53 | 48 | 38 | - | yes |
| nominal 16 slots | B fixed-lane FIFO | 16 | 8192 | 70 of 70 | 32 of 32 | 0 | PASS to depth 12 | order / data: not established | 2 of 2 | 1.142 | 2.158 | not run |  | 134057 | 27 | 38 | 36 | - | yes |
| nominal 16 slots | E limited lane rotation | 16 | 8192 | 60 of 60 | 32 of 32 | 0 | PASS to depth 12 | order / data: not established | 2 of 2 | 1.017 | 1.21 | not run |  | 135164 | 33 | 43 | 35 | - | yes |
| native minimal | A generalized FIFO (reference) | 4 | 2048 | 70 of 70 | 32 of 32 | 0 | PASS to depth 14 | order / data: not established | 4 of 4 | 1.253 | 2.158 | 1.326 | 1.986 | 34056 | 7 | 32 | 7 | - | yes |
| native minimal | B fixed-lane FIFO | 8 | 4096 | 70 of 70 | 32 of 32 | 0 | PASS to depth 12 | order / data: not established | 2 of 2 | 1.463 | 4.031 | not run |  | 66508 | 17 | 31 | 30 | - | yes |
| native minimal | C banked circular buffer | 4 | 2048 | 70 of 70 | 32 of 32 | 0 | PASS to depth 14 | order / data: not established; control invariants: established | 4 of 4 | 1.253 | 2.158 | 1.326 | 1.986 | 38531 | 7 | 32 | 15 | A | no |
| native minimal | D per-lane skid buffers | 8 | 4096 | 70 of 70 | 32 of 32 | 0 | PASS to depth 14 | order / data: not established; control invariants: established | 4 of 4 | 1.034 | 1.21 | 1.016 | 1.123 | 44872 | 16 | 34 | 16 | - | yes |
| native minimal | E limited lane rotation | 8 | 4096 | 60 of 60 | 32 of 32 | 0 | PASS to depth 12 | order / data: not established | 2 of 2 | 1.147 | 2.158 | not run |  | 65379 | 21 | 39 | 30 | D | no |
<!-- /GEN -->

How to read the dominance columns: they compare organisations *within one configuration kind* on mean cycles, worst cycles, logic,
payload bits and longest path. An organisation with a larger array can escape dominance only because a larger buffer absorbs more: E
needs 32 slots to guarantee 16 words, and 32 slots perform slightly better than 16 in every organisation (the reduced-scale table shows
A, C and D with 32 slots too). Correctness columns are not part of the dominance: every organisation passed every correctness check
that was run, with the formal bounds stated per row.

### Reduced-scale RTL

<!-- GEN:pe12_reduced -->
| organisation | slots | capacity class | guaranteed words | runs | cycles / reference (mean) | worst | best | latency through buffer, mean (cycles) | latency max | occupancy mean (words) | occupancy max | head-of-line cycles (sum) | padding mean (words) | link backpressure cycles (sum) | write bank conflict cycles (sum) | contract violations |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A generalized FIFO (reference) | 4 | native_minimal | 4 | 72 | 1.253 | 2.158 | 1 | 1.687 | 59 | 0.98 | 4 | 0 | 0 | 15471 | 34436 | 0 |
| A generalized FIFO (reference) | 8 | nominal_8 | 8 | 72 | 1.034 | 1.21 | 1 | 2.692 | 63 | 1.76 | 8 | 0 | 0 | 5879 | 34777 | 0 |
| A generalized FIFO (reference) | 16 | nominal_16 | 16 | 72 | 1 | 1 | 1 | 4.839 | 65 | 3.265 | 16 | 0 | 0 | 3730 | 33441 | 0 |
| A generalized FIFO (reference) | 32 | nominal_32 | 32 | 72 | 0.99 | 1 | 0.837 | 8.074 | 131 | 5.805 | 32 | 0 | 0 | 2327 | 32884 | 0 |
| B fixed-lane FIFO | 8 | nominal_8, native_minimal | 2 | 72 | 1.463 | 4.031 | 0.994 | 1.868 | 63 | 1.158 | 8 | 6011 | 0.895 | 8547 | 32653 | 0 |
| B fixed-lane FIFO | 16 | nominal_16 | 4 | 72 | 1.142 | 2.158 | 0.994 | 3.691 | 65 | 2.625 | 16 | 41517 | 1.958 | 6036 | 33804 | 0 |
| B fixed-lane FIFO | 32 | nominal_32 | 8 | 72 | 1.036 | 1.333 | 0.837 | 6.753 | 131 | 5.298 | 32 | 57584 | 4.49 | 4599 | 33345 | 0 |
| B fixed-lane FIFO | 64 | guaranteed_16 | 16 | 72 | 1.032 | 1.407 | 0.837 | 11.524 | 263 | 10.11 | 64 | 64477 | 9.398 | 3960 | 32491 | 0 |
| C banked circular buffer | 4 | native_minimal | 4 | 72 | 1.253 | 2.158 | 1 | 1.687 | 59 | 0.98 | 4 | 0 | 0 | 15471 | 34436 | 0 |
| C banked circular buffer | 8 | nominal_8 | 8 | 72 | 1.034 | 1.21 | 1 | 2.692 | 63 | 1.76 | 8 | 0 | 0 | 5879 | 34777 | 0 |
| C banked circular buffer | 16 | nominal_16 | 16 | 72 | 1 | 1 | 1 | 4.839 | 65 | 3.265 | 16 | 0 | 0 | 3730 | 33441 | 0 |
| C banked circular buffer | 32 | nominal_32 | 32 | 72 | 0.99 | 1 | 0.837 | 8.074 | 131 | 5.805 | 32 | 0 | 0 | 2327 | 32884 | 0 |
| D per-lane skid buffers | 8 | nominal_8, native_minimal | 8 | 72 | 1.034 | 1.21 | 1 | 2.692 | 63 | 1.76 | 8 | 0 | 0 | 5879 | 34777 | 0 |
| D per-lane skid buffers | 16 | nominal_16 | 16 | 72 | 1 | 1 | 1 | 4.839 | 65 | 3.265 | 16 | 0 | 0 | 3730 | 33441 | 0 |
| D per-lane skid buffers | 32 | nominal_32 | 32 | 72 | 0.99 | 1 | 0.837 | 8.074 | 131 | 5.805 | 32 | 0 | 0 | 2327 | 32884 | 0 |
| E limited lane rotation | 8 | nominal_8, native_minimal | 4 | 72 | 1.147 | 2.158 | 1 | 2.275 | 63 | 1.441 | 8 | 1988 | 0.245 | 6122 | 33908 | 0 |
| E limited lane rotation | 16 | nominal_16 | 8 | 72 | 1.017 | 1.21 | 1 | 4.026 | 65 | 2.77 | 16 | 2520 | 0.311 | 4114 | 34270 | 0 |
| E limited lane rotation | 32 | nominal_32, guaranteed_16 | 16 | 72 | 0.994 | 1.025 | 0.837 | 6.719 | 131 | 4.905 | 32 | 3356 | 0.422 | 2393 | 32829 | 0 |
<!-- /GEN -->

### Target-scale RTL (64x64, 64-byte words)

<!-- GEN:pe12_target -->
| organisation | slots | capacity class | guaranteed words | runs | cycles / reference (mean) | worst | best | latency through buffer, mean (cycles) | latency max | occupancy mean (words) | occupancy max | head-of-line cycles (sum) | padding mean (words) | link backpressure cycles (sum) | write bank conflict cycles (sum) | contract violations |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A generalized FIFO (reference) | 4 | native_minimal | 4 | 36 | 1.326 | 1.986 | 1 | 1.19 | 16 | 1.125 | 4 | 0 | 0 | 33736 | 133743 | 0 |
| A generalized FIFO (reference) | 16 | nominal_16 | 16 | 36 | 1 | 1 | 1 | 2.234 | 89 | 3.335 | 16 | 0 | 0 | 11942 | 151760 | 0 |
| C banked circular buffer | 4 | native_minimal | 4 | 36 | 1.326 | 1.986 | 1 | 1.19 | 16 | 1.125 | 4 | 0 | 0 | 33736 | 133743 | 0 |
| C banked circular buffer | 16 | nominal_16 | 16 | 36 | 1 | 1 | 1 | 2.234 | 89 | 3.335 | 16 | 0 | 0 | 11942 | 151760 | 0 |
| D per-lane skid buffers | 8 | nominal_8, native_minimal | 8 | 36 | 1.016 | 1.123 | 1 | 1.467 | 85 | 1.894 | 8 | 0 | 0 | 14751 | 145462 | 0 |
| D per-lane skid buffers | 16 | nominal_16 | 16 | 36 | 1 | 1 | 1 | 2.234 | 89 | 3.335 | 16 | 0 | 0 | 11942 | 151760 | 0 |
<!-- /GEN -->

<!-- GEN:pe12_target_width -->
| organisation | slots | banks | link B/cycle at the target word size | sender | runs | execution cycles (sum) | DMA words / cycle (mean) | latency through buffer (cycles) | occupancy (words) | head-of-line cycles | link backpressure cycles | write bank conflict cycles | DMA lane wait cycles |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A generalized FIFO (reference) | 16 | 4 | 64 | credit_burst | 2 | 27088 | 0.907 | 2.74 | 2.487 | 0 | 0 | 14917 | 14786 |
| A generalized FIFO (reference) | 16 | 4 | 64 | gated_8_of_32 | 2 | 99028 | 0.248 | 1.141 | 0.283 | 0 | 0 | 6312 | 6266 |
| A generalized FIFO (reference) | 16 | 4 | 64 | steady | 2 | 26918 | 0.913 | 2.78 | 2.539 | 0 | 1618 | 14917 | 14786 |
| A generalized FIFO (reference) | 16 | 4 | 128 | credit_burst | 2 | 15666 | 1.569 | 2.992 | 4.693 | 0 | 0 | 17508 | 17254 |
| A generalized FIFO (reference) | 16 | 4 | 128 | gated_8_of_32 | 2 | 49947 | 0.492 | 1.747 | 0.859 | 0 | 238 | 7380 | 7288 |
| A generalized FIFO (reference) | 16 | 4 | 128 | steady | 2 | 15600 | 1.575 | 3.172 | 4.994 | 0 | 2584 | 17980 | 17666 |
| A generalized FIFO (reference) | 16 | 4 | 256 | credit_burst | 2 | 14363 | 1.711 | 3.928 | 6.714 | 0 | 0 | 18792 | 18288 |
| A generalized FIFO (reference) | 16 | 4 | 256 | gated_8_of_32 | 2 | 26520 | 0.927 | 2.586 | 2.393 | 0 | 1246 | 9708 | 9464 |
| A generalized FIFO (reference) | 16 | 4 | 256 | steady | 2 | 11880 | 2.09 | 6.091 | 12.6 | 0 | 4771 | 18076 | 12652 |
| A generalized FIFO (reference) | 16 | 8 | 64 | credit_burst | 2 | 25304 | 0.971 | 1.005 | 0.976 | 0 | 0 | 2457 | 2457 |
| A generalized FIFO (reference) | 16 | 8 | 64 | gated_8_of_32 | 2 | 99028 | 0.248 | 1.005 | 0.249 | 0 | 0 | 616 | 616 |
| A generalized FIFO (reference) | 16 | 8 | 64 | steady | 2 | 25304 | 0.971 | 1.005 | 0.976 | 0 | 0 | 2457 | 2457 |
| A generalized FIFO (reference) | 16 | 8 | 128 | credit_burst | 2 | 13022 | 1.887 | 1.011 | 1.908 | 0 | 0 | 4688 | 4688 |
| A generalized FIFO (reference) | 16 | 8 | 128 | gated_8_of_32 | 2 | 49876 | 0.493 | 1.009 | 0.497 | 0 | 0 | 864 | 864 |
| A generalized FIFO (reference) | 16 | 8 | 128 | steady | 2 | 13016 | 1.888 | 1.011 | 1.909 | 0 | 0 | 4688 | 4688 |
| A generalized FIFO (reference) | 16 | 8 | 256 | credit_burst | 2 | 13020 | 1.888 | 1.715 | 3.23 | 0 | 0 | 4660 | 4660 |
| A generalized FIFO (reference) | 16 | 8 | 256 | gated_8_of_32 | 2 | 25304 | 0.971 | 1.33 | 1.291 | 0 | 0 | 1836 | 1836 |
| A generalized FIFO (reference) | 16 | 8 | 256 | steady | 2 | 8439 | 2.994 | 3.952 | 11.433 | 0 | 1485 | 3904 | 3208 |
| C banked circular buffer | 16 | 4 | 64 | credit_burst | 2 | 27088 | 0.907 | 2.74 | 2.487 | 0 | 0 | 14917 | 14786 |
| C banked circular buffer | 16 | 4 | 64 | gated_8_of_32 | 2 | 99028 | 0.248 | 1.141 | 0.283 | 0 | 0 | 6312 | 6266 |
| C banked circular buffer | 16 | 4 | 64 | steady | 2 | 26918 | 0.913 | 2.78 | 2.539 | 0 | 1618 | 14917 | 14786 |
| C banked circular buffer | 16 | 4 | 128 | credit_burst | 2 | 15666 | 1.569 | 2.992 | 4.693 | 0 | 0 | 17508 | 17254 |
| C banked circular buffer | 16 | 4 | 128 | gated_8_of_32 | 2 | 49947 | 0.492 | 1.747 | 0.859 | 0 | 238 | 7380 | 7288 |
| C banked circular buffer | 16 | 4 | 128 | steady | 2 | 15600 | 1.575 | 3.172 | 4.994 | 0 | 2584 | 17980 | 17666 |
| C banked circular buffer | 16 | 4 | 256 | credit_burst | 2 | 14363 | 1.711 | 3.928 | 6.714 | 0 | 0 | 18792 | 18288 |
| C banked circular buffer | 16 | 4 | 256 | gated_8_of_32 | 2 | 26520 | 0.927 | 2.586 | 2.393 | 0 | 1246 | 9708 | 9464 |
| C banked circular buffer | 16 | 4 | 256 | steady | 2 | 11880 | 2.09 | 6.091 | 12.6 | 0 | 4771 | 18076 | 12652 |
| C banked circular buffer | 16 | 8 | 64 | credit_burst | 2 | 25304 | 0.971 | 1.005 | 0.976 | 0 | 0 | 2457 | 2457 |
| C banked circular buffer | 16 | 8 | 64 | gated_8_of_32 | 2 | 99028 | 0.248 | 1.005 | 0.249 | 0 | 0 | 616 | 616 |
| C banked circular buffer | 16 | 8 | 64 | steady | 2 | 25304 | 0.971 | 1.005 | 0.976 | 0 | 0 | 2457 | 2457 |
| C banked circular buffer | 16 | 8 | 128 | credit_burst | 2 | 13022 | 1.887 | 1.011 | 1.908 | 0 | 0 | 4688 | 4688 |
| C banked circular buffer | 16 | 8 | 128 | gated_8_of_32 | 2 | 49876 | 0.493 | 1.009 | 0.497 | 0 | 0 | 864 | 864 |
| C banked circular buffer | 16 | 8 | 128 | steady | 2 | 13016 | 1.888 | 1.011 | 1.909 | 0 | 0 | 4688 | 4688 |
| C banked circular buffer | 16 | 8 | 256 | credit_burst | 2 | 13020 | 1.888 | 1.715 | 3.23 | 0 | 0 | 4660 | 4660 |
| C banked circular buffer | 16 | 8 | 256 | gated_8_of_32 | 2 | 25304 | 0.971 | 1.33 | 1.291 | 0 | 0 | 1836 | 1836 |
| C banked circular buffer | 16 | 8 | 256 | steady | 2 | 8439 | 2.994 | 3.952 | 11.433 | 0 | 1485 | 3904 | 3208 |
| D per-lane skid buffers | 16 | 4 | 64 | credit_burst | 2 | 27088 | 0.907 | 2.74 | 2.487 | 0 | 0 | 14917 | 14786 |
| D per-lane skid buffers | 16 | 4 | 64 | gated_8_of_32 | 2 | 99028 | 0.248 | 1.141 | 0.283 | 0 | 0 | 6312 | 6266 |
| D per-lane skid buffers | 16 | 4 | 64 | steady | 2 | 26918 | 0.913 | 2.78 | 2.539 | 0 | 1618 | 14917 | 14786 |
| D per-lane skid buffers | 16 | 4 | 128 | credit_burst | 2 | 15666 | 1.569 | 2.992 | 4.693 | 0 | 0 | 17508 | 17254 |
| D per-lane skid buffers | 16 | 4 | 128 | gated_8_of_32 | 2 | 49947 | 0.492 | 1.747 | 0.859 | 0 | 238 | 7380 | 7288 |
| D per-lane skid buffers | 16 | 4 | 128 | steady | 2 | 15600 | 1.575 | 3.172 | 4.994 | 0 | 2584 | 17980 | 17666 |
| D per-lane skid buffers | 16 | 4 | 256 | credit_burst | 2 | 14363 | 1.711 | 3.928 | 6.714 | 0 | 0 | 18792 | 18288 |
| D per-lane skid buffers | 16 | 4 | 256 | gated_8_of_32 | 2 | 26520 | 0.927 | 2.586 | 2.393 | 0 | 1246 | 9708 | 9464 |
| D per-lane skid buffers | 16 | 4 | 256 | steady | 2 | 11880 | 2.09 | 6.091 | 12.6 | 0 | 4771 | 18076 | 12652 |
| D per-lane skid buffers | 16 | 8 | 64 | credit_burst | 2 | 25304 | 0.971 | 1.005 | 0.976 | 0 | 0 | 2457 | 2457 |
| D per-lane skid buffers | 16 | 8 | 64 | gated_8_of_32 | 2 | 99028 | 0.248 | 1.005 | 0.249 | 0 | 0 | 616 | 616 |
| D per-lane skid buffers | 16 | 8 | 64 | steady | 2 | 25304 | 0.971 | 1.005 | 0.976 | 0 | 0 | 2457 | 2457 |
| D per-lane skid buffers | 16 | 8 | 128 | credit_burst | 2 | 13022 | 1.887 | 1.011 | 1.908 | 0 | 0 | 4688 | 4688 |
| D per-lane skid buffers | 16 | 8 | 128 | gated_8_of_32 | 2 | 49876 | 0.493 | 1.009 | 0.497 | 0 | 0 | 864 | 864 |
| D per-lane skid buffers | 16 | 8 | 128 | steady | 2 | 13016 | 1.888 | 1.011 | 1.909 | 0 | 0 | 4688 | 4688 |
| D per-lane skid buffers | 16 | 8 | 256 | credit_burst | 2 | 13020 | 1.888 | 1.715 | 3.23 | 0 | 0 | 4660 | 4660 |
| D per-lane skid buffers | 16 | 8 | 256 | gated_8_of_32 | 2 | 25304 | 0.971 | 1.33 | 1.291 | 0 | 0 | 1836 | 1836 |
| D per-lane skid buffers | 16 | 8 | 256 | steady | 2 | 8439 | 2.994 | 3.952 | 11.433 | 0 | 1485 | 3904 | 3208 |
<!-- /GEN -->

### Synthesis and measured path depths, target word size

<!-- GEN:pe12_synth64 -->
| organisation | slots | capacity class | payload storage (bits) | logic GE without payload (ge_high) | control flip-flops | longest path (NAND2 levels) | register -> reader data | reader take -> register | link offer -> link take | link offer -> register | link data -> register | register -> register | reader take -> link take | payload organisation |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A generalized FIFO (reference) | 4 | native_minimal | 2048 | 34056 | 7 | 32 | 7 | 12 | 18 | 32 | 6 | 29 | no path | one array, 4 writes and 4 reads per cycle at rotating positions: registers, or a 4W4R memory |
| A generalized FIFO (reference) | 16 | nominal_16 | 8192 | 147771 | 13 | 38 | 14 | 16 | 20 | 38 | 6 | 35 | no path | one array, 4 writes and 4 reads per cycle at rotating positions: registers, or a 4W4R memory |
| B fixed-lane FIFO | 8 | native_minimal, nominal_8 | 4096 | 66508 | 17 | 31 | 30 | 19 | 12 | 28 | 0 | 31 | no path | 4 slot columns; a column takes 1 write and up to 2 reads per cycle: 1W2R memories possible |
| B fixed-lane FIFO | 16 | nominal_16 | 8192 | 134057 | 27 | 38 | 36 | 22 | 12 | 31 | 0 | 38 | no path | 4 slot columns; a column takes 1 write and up to 2 reads per cycle: 1W2R memories possible |
| B fixed-lane FIFO | 64 | guaranteed_16 | 32768 | 547636 | 71 | 48 | 48 | 26 | 11 | 34 | 0 | 48 | no path | 4 slot columns; a column takes 1 write and up to 2 reads per cycle: 1W2R memories possible |
| C banked circular buffer | 4 | native_minimal | 2048 | 38531 | 7 | 32 | 15 | 12 | 18 | 32 | 4 | 29 | no path | 4 lanes; a lane takes 1 write and 1 read per cycle: 1W1R memories possible |
| C banked circular buffer | 16 | nominal_16 | 8192 | 51044 | 25 | 37 | 16 | 15 | 20 | 37 | 4 | 34 | no path | 4 lanes; a lane takes 1 write and 1 read per cycle: 1W1R memories possible |
| D per-lane skid buffers | 8 | native_minimal, nominal_8 | 4096 | 44872 | 16 | 34 | 16 | 21 | 18 | 34 | 6 | 30 | no path | 4 lanes of shift registers: registers only |
| D per-lane skid buffers | 16 | nominal_16 | 8192 | 57357 | 21 | 40 | 15 | 22 | 20 | 40 | 6 | 37 | no path | 4 lanes of shift registers: registers only |
| E limited lane rotation | 8 | native_minimal, nominal_8 | 4096 | 65379 | 21 | 39 | 30 | 27 | 17 | 39 | 2 | 39 | no path | 2 slot columns of frames; a column takes up to 2 writes and 2 reads per cycle: registers, or 2W2R memories |
| E limited lane rotation | 16 | nominal_16 | 8192 | 135164 | 33 | 43 | 35 | 29 | 18 | 40 | 2 | 43 | no path | 2 slot columns of frames; a column takes up to 2 writes and 2 reads per cycle: registers, or 2W2R memories |
| E limited lane rotation | 32 | guaranteed_16, nominal_32 | 16384 | 275450 | 53 | 48 | 38 | 33 | 18 | 42 | 2 | 48 | no path | 2 slot columns of frames; a column takes up to 2 writes and 2 reads per cycle: registers, or 2W2R memories |
<!-- /GEN -->

### Formal: bounded and inductive, apart

<!-- GEN:pe12_formal -->
| check | organisation and reduced size | bounded model check | depth | induction (k) | seconds (bounded / induction) |
|---|---|---|---|---|---|
| ingress_buffer | A l0_ingress (generalized FIFO, the reference): never accepts more than offered, than the physical width or th | PASS | 14 | NOT ESTABLISHED (8) | 587.1 / 0.2 |
| ingress_org_B | B l0_ingress_framed, frames of NI slots (QW 8, NI 2, NO 2): never accepts more than offered, than the physical | PASS | 12 | NOT ESTABLISHED (8) | 973.2 / 0.8 |
| ingress_org_C | C l0_ingress_lanes, circular lanes (QW 4, NI 2, NO 2): never accepts more than offered, than the physical widt | PASS | 14 | NOT ESTABLISHED (8) | 391.6 / 0.3 |
| ingress_org_D | D l0_ingress_lanes, shift-register lanes (QW 4, NI 2, NO 2): never accepts more than offered, than the physica | PASS | 14 | NOT ESTABLISHED (8) | 478.9 / 0.1 |
| ingress_org_E | E l0_ingress_framed, frames of NI / 2 slots (QW 4, NI 2, NO 2): never accepts more than offered, than the phys | PASS | 12 | NOT ESTABLISHED (8) | 1538.4 / 0.9 |
| ingress_lanes_inv_C | C control state, 16 slots in 4 lanes, 4 words in and out: level never above the slots; lane pointers differ by | PASS | 10 | PASS (1) | 2.6 / 0.5 |
| ingress_lanes_inv_D | D control state, 16 slots in 4 lanes, 4 words in and out: level never above the slots; lane pointers differ by | PASS | 10 | PASS (1) | 1.6 / 0.3 |
| ingress_lanes_inv_D_native | D control state, native minimal buffer (8 slots: a register and a skid entry per lane): level never above the  | PASS | 10 | PASS (1) | 0.7 / 0.1 |
<!-- /GEN -->

<!-- GEN:pe12_bugs -->
| check | seeded bug | detected by the bounded check |
|---|---|---|
| ingress_buffer | acceptance exceeding the physical interface width | yes |
| ingress_buffer | a full buffer accepts (data loss under backpressure) | yes |
| ingress_buffer | a word is skipped when the buffer is read while full (reordering / loss) | yes |
| ingress_buffer | environment rule removed: the reader takes more words than are presented (underflow) | yes |
| ingress_org_C | C: the output lanes are presented in the wrong order (reordering) | yes |
| ingress_org_C | C: one lane does not advance when read (duplication) | yes |
| ingress_org_D | D: a lane does not shift when its head is taken (duplication / loss) | yes |
| ingress_org_D | D: a full buffer accepts (overflow) | yes |
| ingress_org_B | B: a frame is dropped when only part of it was taken (loss) | yes |
| ingress_org_B | B: room counted in words although a beat needs a whole frame (overflow of the frame store) | yes |
| ingress_org_E | E: the words of the second presented frame are read from the head frame (duplicated data) | yes |
| ingress_org_E | E: the count of the second frame of a beat is not recorded (loss / stuck words) | yes |
| ingress_lanes_inv_C | C invariants: one lane's read index does not advance | yes |
| ingress_lanes_inv_C | C invariants: the read lane advances by the presented count instead of the take | yes |
| ingress_lanes_inv_D | D invariants: one lane's count is not decremented when its head is taken | yes |
| ingress_lanes_inv_D_native | D invariants, native buffer: accepts without room | yes |
<!-- /GEN -->

What each kind of result means here:

- **Bounded** (`ingress_buffer`, `ingress_org_*`): from reset, within the stated depth, on a reduced-size instance, no input sequence
  breaks CT1 to CT3, conservation, "the oldest word is presented", or the order / loss / duplication of a watched word. Induction was
  attempted with the same harness and is **not established** for any organisation, as in PE-1.1: the harness has no invariant tying its
  watched word to the module's state.
- **Inductive** (`ingress_lanes_inv_*`): the control-state invariants written inside `l0_ingress_lanes.v` hold in **every reachable
  state** of a 16-slot (and the native 8-slot D) instance with 4 words in and out: the level never exceeds the slots, the lane pointers
  differ by the level, every lane holds exactly its share, nothing is accepted beyond the room, nothing is presented that is not held.
  They say nothing about the data order, which stays bounded.
- A and the framed organisations have no inductive result of any kind.
- One seeded bug of E was first written as a mutation that, with the one-slot frames of the checked size, reads the same entry as the
  original (an equivalent mutant); the bounded check did not flag it, correctly. It was replaced by a mutation that duplicates data,
  which is detected. The property was not changed. The first form is kept as a comment in `formal/contracts.py`.

### Differential, protocol, regression

<!-- GEN:pe12_differential -->
| base | organisation | points | identical (every counter and output file) | senders | widths (words) |
|---|---|---|---|---|---|
| r16_b8_w3 | A generalized FIFO (reference) | 6 | 6 | credit_burst steady | 1 2 4 |
| r16_b8_w3 | B fixed-lane FIFO | 3 | 3 | steady | 1 2 4 |
| r16_b8_w3 | C banked circular buffer | 6 | 6 | credit_burst steady | 1 2 4 |
| r16_b8_w3 | D per-lane skid buffers | 6 | 6 | credit_burst steady | 1 2 4 |
| r16_b8_w3 | E limited lane rotation | 3 | 3 | steady | 1 2 4 |
| r8_fresh_post_b4 | A generalized FIFO (reference) | 6 | 6 | credit_burst steady | 1 2 4 |
| r8_fresh_post_b4 | B fixed-lane FIFO | 3 | 3 | steady | 1 2 4 |
| r8_fresh_post_b4 | C banked circular buffer | 6 | 6 | credit_burst steady | 1 2 4 |
| r8_fresh_post_b4 | D per-lane skid buffers | 6 | 6 | credit_burst steady | 1 2 4 |
| r8_fresh_post_b4 | E limited lane rotation | 3 | 3 | steady | 1 2 4 |
| r8_split_post2_b4 | A generalized FIFO (reference) | 6 | 6 | credit_burst steady | 1 2 4 |
| r8_split_post2_b4 | B fixed-lane FIFO | 3 | 3 | steady | 1 2 4 |
| r8_split_post2_b4 | C banked circular buffer | 6 | 6 | credit_burst steady | 1 2 4 |
| r8_split_post2_b4 | D per-lane skid buffers | 6 | 6 | credit_burst steady | 1 2 4 |
| r8_split_post2_b4 | E limited lane rotation | 3 | 3 | steady | 1 2 4 |
| t64_fresh_post2_b8 | A generalized FIFO (reference) | 4 | 4 | credit_burst steady | 1 4 |
| t64_fresh_post2_b8 | B fixed-lane FIFO | 2 | 2 | steady | 1 4 |
| t64_fresh_post2_b8 | C banked circular buffer | 4 | 4 | credit_burst steady | 1 4 |
| t64_fresh_post2_b8 | D per-lane skid buffers | 4 | 4 | credit_burst steady | 1 4 |
| t64_fresh_post2_b8 | E limited lane rotation | 2 | 2 | steady | 1 4 |
<!-- /GEN -->

The SV bench of the subsystem is imported and unchanged: it has the steady sender and the credit sender with as many credits as slots.
The differential therefore covers the steady sender for all five organisations and the credit sender for A, C and D. The gated sender
with held offers and the reduced credits for B and E exist only in the C++ harness. Held offers are exercised in both benches by the
protocol scenarios, whose stimulus files state the offer of every cycle:

<!-- GEN:pe12_protocol -->
| organisation | banks | scenarios | pass | C++ and SV logs identical | stimulus identical to PE-1.1 | logs identical to the PE-1.1 record | scenarios with head-of-line cycles |
|---|---|---|---|---|---|---|---|
| A generalized FIFO (reference) | 4 | 16 | 16 | 16 | 16 | 16 | 0 |
| A generalized FIFO (reference) | 8 | 16 | 16 | 16 | 16 | 16 | 0 |
| B fixed-lane FIFO | 4 | 16 | 16 | 16 | 16 | 9 | 7 |
| B fixed-lane FIFO | 8 | 16 | 16 | 16 | 16 | 9 | 7 |
| C banked circular buffer | 4 | 16 | 16 | 16 | 16 | 16 | 0 |
| C banked circular buffer | 8 | 16 | 16 | 16 | 16 | 16 | 0 |
| D per-lane skid buffers | 4 | 16 | 16 | 16 | 16 | 16 | 0 |
| D per-lane skid buffers | 8 | 16 | 16 | 16 | 16 | 16 | 0 |
| E limited lane rotation | 4 | 16 | 16 | 16 | 16 | 13 | 3 |
| E limited lane rotation | 8 | 16 | 16 | 16 | 16 | 13 | 3 |
<!-- /GEN -->

<!-- GEN:pe12_regression -->
| suite | runs | cycles as PE-0 | identical to PE-1.1 | harnesses identical | final-memory mismatches | monitor violations (historical gated sender only) | unexplained |
|---|---|---|---|---|---|---|---|
| baseline | 6 | 6 | 6 | 6 | 0 | 0 | 0 |
| regress | 90 | 90 | 90 | 90 | 0 | 293 | 0 |
| validate | 88 | 88 | 88 | 88 | 0 | 820 | 0 |
| pe_point | 2 | 2 | 2 | 2 | 0 | 0 | 0 |
<!-- /GEN -->

### Trace experiments

<!-- GEN:pe12_traces -->
| experiment (results/pe1_2/traces/) | base | organisation | slots | width (words) | sender | cycles | FST waveform |
|---|---|---|---|---|---|---|---|
| r8_A_reference_fifo_w2_steady | r8_fresh_post_b4 | A generalized FIFO (reference) | 16 | 2 | steady | 541 | waveform.fst |
| r8_C_banked_circular_w2_steady | r8_fresh_post_b4 | C banked circular buffer | 16 | 2 | steady | 541 | waveform.fst |
| r8_D_per_lane_skid_w2_steady | r8_fresh_post_b4 | D per-lane skid buffers | 16 | 2 | steady | 541 | waveform.fst |
| r8_B_fixed_lane_w2_steady_head_of_line | r8_fresh_post_b4 | B fixed-lane FIFO | 16 | 2 | steady | 624 | waveform.fst |
| r8_E_limited_rotation_w1_steady | r8_fresh_post_b4 | E limited lane rotation | 16 | 1 | steady | 963 | - |
| r8_A_gated_sender_offers_held | r8_irregular_red_b4 | A generalized FIFO (reference) | 16 | 4 | gated_8_of_32 | 417 | waveform.fst |
| r8_C_credit_sender | r8_split_post2_b4 | C banked circular buffer | 16 | 2 | credit_burst | 548 | - |
| t64_A_reference_fifo_b8_w4_steady | t64_fresh_post2_b8 | A generalized FIFO (reference) | 16 | 4 | steady | 3522 | - |
| t64_C_banked_circular_b8_w4_steady | t64_fresh_post2_b8 | C banked circular buffer | 16 | 4 | steady | 3522 | - |
| t64_D_per_lane_skid_b4_w1_gated | t64_b4_a | D per-lane skid buffers | 16 | 1 | gated_8_of_32 | 49482 | - |
<!-- /GEN -->

## Findings

- **C and D are behaviourally identical to the reference.** At equal slots every RTL run of C and D, at both scales, has the cycle count of A; the unit traces and the models agree. Execution cycles, DMA throughput, latency through the buffer, occupancy, link backpressure and bank conflicts are the same numbers in the three rows of every table.
- **C costs about a third of the reference's logic at the same depth.** The reference writes and reads one array at four rotating positions each; C and D give every lane one write and one read. The synthesis table has the gate equivalents without payload storage, the control flip-flops and the measured paths.
- **The longest path of the reference is not its multiplexers.** docs/21 expected the rotating multiplexers to be the reference's depth. Measured, the longest path of A, C and D is the same one: from the link's offer through the acceptance arithmetic to the level and pointer registers. The read side (registers to the data presented to the DMA) is less than half of it in all three. Changing the organisation does not shorten the longest path; a shorter one would need a change in how the acceptance is computed, which is outside this phase.
- **No organisation has a combinational path from the reader's take to the link's take.** The room is computed before the take in all five, so the bank arbiters' grant path does not continue into the link.
- **B and E are not cheaper and are slower.** A frame saves the write rotation and pays with per-frame metadata, a read path through two frames that is more than twice as deep as the reference's, padding and head-of-line blocking. To guarantee 16 words they need two to four times the storage. They lose cycles at equal slots in the reduced-scale runs and were not taken to the target scale.
- **Capacity matters more than organisation.** Between 16 slots and the one-beat buffer the cycle count changes far more than between any two organisations at equal slots; D's native 8-slot buffer is close to 16 slots at the target scale (target table). This is a statement about the workloads and senders run here.
- **Holding offers is not slower than withdrawing them.** The contract-legal gated sender needs no more cycles than the historical one in any run.

**Recommendation for architecture review (not a selection): organisation C, banked circular buffer, at 16 slots.** It is the only organisation on the Pareto front among those that guarantee 16 words without a larger array: identical cycles to the reference in every run at both scales, the least logic, the reference's depth, a payload that is four one-write one-read memories rather than a four-write four-read array, and the only organisation family with an inductive result (control state). D is the alternative if the review prefers registers only or wants to consider the 8-slot native buffer; it costs slightly more logic and a deeper take-to-register path. The reference A remains correct and is the fallback at no risk.

Questions the review should decide before anything is frozen: whether 16 slots is the capacity to keep (the 8-slot results are in the tables); whether the acceptance arithmetic should be restructured for timing in a later phase, since no organisation changes it; and whether the bank-matched idea of docs/21 (independent progress per bank) is worth a contract revision, which this phase was told not to make.

## Unresolved risks

| Risk | Status |
|---|---|
| Timing against 1.5 GHz | not addressed: NAND2 levels of generic gates only, each organisation alone. The buffer's paths were not re-measured inside the integrated subsystem per organisation; the composition with the DMA and the arbiters is by the port-group depths |
| Memory mapping of C's lanes | the claim "four 1W1R memories" is structural (one write and one read per lane and cycle); no memory macro, no technology. At 4 entries per lane a real implementation may prefer registers anyway |
| Order and data properties | bounded only, on reduced-size instances (depth and size per row of the formal table); the framed organisations to a smaller depth because of solver time |
| Inductive invariants | control state of C and D only, at 16 and 8 slots with one-bit words; not the data, not A, B, E |
| SV differential | the gated held-offer sender and reduced credits are C++-harness only (the SV subsystem bench is imported and unchanged) |
| Workload coverage at the target scale | four base workloads (two with eight banks, two with four), three senders, three widths; B and E were not run at 64x64 |
| Latency measurement | counted by the C++ harness from acceptance to the DMA's take (strict FIFO), not by the RTL |
| Lane count | C and D need a power-of-two lane count at least as large as the port widths (4 here); other widths are not built |
| D's shifting payload | every taken word moves its lane's entries: switching activity that generic synthesis does not see |
| CI | the 64x64 runs and the full formal depths are not run on CI (reduced-scale points, depth 8 and the inductive checks are) |

## Reproduction

`make pe1_2` (long) or `results/pe1_2/reproduce.sh` step by step; `make pe1_2-quick` is what CI runs. Manifest with tool versions, the
bases, senders, commands and the SHA-256 of every result file: `results/pe1_2/manifest.json`.
