# 24. Architecture decision: DMA ingress organisation (PE-1.3a)

> Status: a **working** decision for PE-1.3 and the phases that build on it. It is a recommendation for architecture review, not a freeze:
> the organisation, its capacity and its lane count can change at review without touching anything else (the buffer is selected by one
> parameter behind unchanged ports).

## Decision

| Role | Organisation | Where |
|---|---|---|
| Working production candidate | **C, banked circular buffer** (`rtl/dma/l0_ingress_lanes.v`, `STYLE = 0`) | `INGORG = 2` |
| Golden reference | A, generalized FIFO (`rtl/dma/l0_ingress.v`, imported, unchanged) | `INGORG = 0`, the default of every historical configuration |
| Alternative | D, per-lane skid buffers (`rtl/dma/l0_ingress_lanes.v`, `STYLE = 1`) | `INGORG = 3` |

Working configuration, as its own file `config/pe13_candidate.yaml` (no historical file or default is changed):

| Parameter | Value |
|---|---|
| Matrix engine | 64 x 64, BF16 |
| L0 | eight banks of 512 words of 64 bytes = 256 KiB |
| Ingress | C, four lanes of four words = 16 words = 1 KiB of payload |
| Link | port of four words; runtime width 1, 2 or 4 words = 64, 128, 256 B/cycle (`cfg_pw`) |
| Write arbitration | W3 with the 16-cycle bound (unchanged) |

## Grounds (from PE-1.2, `results/pe1_2/analysis.md`, docs/22)

- C is cycle-identical to A in every equal-capacity RTL comparison of PE-1.2 (reduced and target scale), so choosing it changes no
  performance result obtained with A.
- At 64-byte words and 16 slots C needs about a third of A's logic outside the payload at the same logic depth; among the configurations
  that guarantee 16 words it is on the Pareto front, and A and D are dominated by it.
- The longest path of A, C and D is the same acceptance arithmetic; the organisation does not decide timing risk.
- D costs slightly more than C at equal slots and shifts its payload; it stays the alternative because its lane heads need no read index.

## What PE-1.3 adds to the evidence

A sequential equivalence miter of A and C at equal capacity (`formal/pe1_3/ingress_miter.sv`): the same arbitrary legal offer, configured
width and consumption into both; compared in every cycle: accepted word count, presented word count, free space, level and every presented
word. Bounded and inductive results are apart; `PASS` under *induction* means the comparison holds in every reachable state for that size.

<!-- GEN:pe13_miter -->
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

How the inductive proof is built (a lemma about one arbitrary slot, then the presented words from the lemma), what its assumptions are (a
legal offer, a consumer that takes no more than is presented, one reset at the start; resets in any cycle are in the bounded checks), and
what is **not** established - sizes for which the solver did not finish, and words wider than those proved, which rest on a
data-independence argument that no tool checked - is in docs/18. Bounded equivalence is not presented as an unbounded proof anywhere.

## Limits of the decision

- **Storage.** C's lanes are register arrays with an asynchronous read. Four one-write one-read lanes are a structure a memory could
  implement; nothing here validates a synchronous SRAM macro (its read latency would change the buffer's timing contract: a word accepted
  in cycle t is presented in t + 1 today).
- **Lane count.** A power of two, at least the wider of the two ports; the modules now refuse anything else at elaboration and
  `tools/gen_params.py` refuses it in a configuration. PE-1.3 found and fixed a defect at exactly one lane (one-bit lane pointers wrapped
  wrongly); no configuration of PE-1.2 used one lane, and the PE-1.2 results are unchanged (340 of 340 unit runs still identical).
- **Capacity.** 16 words is the capacity the PE-1.2 comparison was made at, kept as the working value; PE-1.2 measured 8 words at about
  1.6% more cycles at target scale. The review may change it.
