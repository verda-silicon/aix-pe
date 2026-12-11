# 21. PE-1.2 experiment plan: DMA ingress organisation

> Status: executed in PE-1.2; results and the two points where the built candidates differ from the sketches below are in docs/22. The text below is the plan as written in PE-1.1.

PE-1.2 compares organisations of the DMA ingress buffer under the contract of docs/15. Nothing below is implemented, and no
organisation is selected here.

## What must stay fixed (the constraints PE-1.2 inherits)

| Constraint | Source |
|---|---|
| Input side: CT1 to CT3 (never more than offered, than the physical width, than the room); sender rule CT4 | `spec/memory_contract.yaml`, `ct_monitor` |
| Output side: words presented in stream order; the DMA takes the first `take` | same; FIFO order of the stream = order of the descriptors' words |
| No loss, no duplication, no reordering; a word accepted in cycle t may be presented in t + 1 at the earliest (as today) or later - **latency may change, order may not** | formal harness `ingress_contract.sv` |
| Reset empties the buffer; buffered words are lost | docs/15 |
| Descriptor completion only at the last destination commit (CP1); release by completion | docs/16 - the buffer must never signal anything that could be taken for completion |
| Downstream: one write per bank and cycle; the DMA's lane count and the arbitration are unchanged | docs/15 |
| No same-address read / write collision is introduced | docs/17 |
| RTL of every other module unchanged; `matrix_subsystem_top` interface unchanged (the candidate replaces `l0_ingress` behind the same ports, or behind an explicitly evaluated zero-latency adapter) | this plan |

Any candidate that needs a different externally observable transaction semantics is out of scope and goes back to review.

## Candidates

| Candidate | Idea | Expected strength | Expected weakness |
|---|---|---|---|
| A. Existing generalized FIFO (`l0_ingress`) | any number of words 0..NI in, 0..NO out, one circular array | reference; no lane imbalance | input and output each need a rotating multiplexer over all positions: the widest multiplexers of the buffer; storage as flip-flops |
| B. Fixed-lane FIFO | NI independent lane FIFOs; word i of a beat always enters lane i; output takes lanes in order | no input rotation; each lane is a plain FIFO (memory-friendly) | a partial beat leaves lanes uneven: needs a rule (pad, or a lane pointer); head-of-line blocking when the output wants lane k and it is empty |
| C. Banked circular buffer | storage split into banks by position modulo the bank count, matching L0's bank interleave | a word's ingress bank can match its destination bank: a bank conflict downstream stalls only its own bank | couples the buffer to the L0 bank count and to region mapping (glg / g0); wasted room when traffic is uneven across banks |
| D. Per-lane skid buffers | no shared queue: one or two registers per link lane directly in front of the DMA lanes | smallest; shortest paths | almost no burst absorption: the link is backpressured as soon as a bank conflict occurs; throughput depends on the sender |
| E. Limited lane rotation | a FIFO whose input rotates by a restricted set of offsets (e.g. 0 or NI / 2) | most of A's flexibility with narrower multiplexers | partial beats may leave holes or need padding cycles |

## Comparison methodology (all candidates, identically)

1. **Equal usable payload capacity** - the same number of words that can actually be held under the workload's beat pattern, not the
   same nominal array size (candidates that leave holes are given the array they need and are charged for it).
2. **Equal physical interface width** - 64, 128 and 256 B/cycle (1, 2, 4 words at the target word size); `cfg_pw` below the port width
   included.
3. **Identical accepted-transaction semantics and ordering guarantees** - every candidate must pass, unchanged: the formal harness
   `ingress_contract.sv` (bounded; with invariants for induction where the candidate's structure allows), `ct_monitor` in every
   simulation, and the eight seeded-bug expectations of `formal/contracts.py` re-seeded for the candidate.
4. **Identical workload stimulus** - the committed workloads and the regeneration of the suites from the same seeds (hashes in
   `results/pe1_1/baseline.json`), plus the protocol scenarios of `tools/protocol.py` (stimulus SHA-256 in
   `results/pe1_1/protocol/protocol.json`).
5. **Identical backpressure sequences** - the contract-legal senders only (steady, gated with held offers, credit); the two historical
   sender models are excluded from candidate comparison and used only to show the baseline still reproduces.
6. **Identical downstream bank constraints** - four and eight banks, W3 with the 16-cycle bound, the same result and vector traffic.
7. **One change at a time** - the candidate replaces the buffer and nothing else; the before / after table uses unchanged stimulus,
   and any cycle difference is attributed to the candidate.

## Measurements

| Quantity | How | Evidence class |
|---|---|---|
| Throughput and cycles | suites and committed workloads, both harnesses | RTL-SIMULATED |
| Latency through the buffer (beat acceptance to data delivery) | `transactions.jsonl.gz`: acceptance, delivery, commit, completion per descriptor | RTL-SIMULATED |
| Head-of-line blocking, lane imbalance | new counters per lane / bank (to be defined with the candidate, catalogued as in docs/07) | RTL-SIMULATED |
| Bank conflicts, arbitration waits | existing counters (`wwait_*`, per-bank conflict cycles) | RTL-SIMULATED |
| Multiplexer complexity, logic depth, path endpoints | `synth/critpath.py` on each candidate: widest multiplexers, measured depth, the path through grants -> DMA -> buffer read | SYNTHESIZED (generic) + ANALYTICAL composition |
| Storage organisation | payload bits (memory-mappable or not), control flip-flops, apart, as in the synthesis table | SYNTHESIZED (generic) |
| Contract conformance | formal harness, monitors, protocol scenarios | FORMALLY-VERIFIED (bounded) / RTL-SIMULATED |

## Bounds of the experiment

- Five candidates, three widths, two bank counts, one capacity point (the 1 KiB candidate) plus one sensitivity point each side:
  at most 5 x 3 x 2 x 3 = 90 hardware points at reduced scale; the two best and the reference at the target scale.
- No change to the DMA engine, the arbitration, the link contract or the descriptor in PE-1.2. If a candidate only pays off with a
  changed DMA (e.g. per-bank lanes), that is recorded as a finding and deferred.
- Stop rule: a candidate that fails the contract checks is dropped, not adapted by weakening a check.
- Deliverable: a comparison table with the measurements above per candidate, and a recommendation for review - not a selection.

## Expected trade-offs to test (hypotheses, not results)

- A's rotating multiplexers are its cost in depth and gates; B and E reduce them and pay with lane imbalance or padding on partial
  beats; whether partial beats are frequent enough to matter is a workload question the transaction files answer.
- C can remove cross-bank head-of-line blocking exactly where docs/19 shows the grant path; it is the only candidate whose benefit
  depends on the bank count, so it must be shown at four and at eight banks.
- D is the lower bound on area and depth and the upper bound on link backpressure; it calibrates how much buffering the 1 KiB
  candidate actually buys under contract-legal senders.

## Readiness

The repository is ready for this work in the sense that the interface the candidates must preserve is written down, executable and
checked on the current implementation; it is not a statement that any candidate will help.
