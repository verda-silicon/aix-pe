# 102. PE-2 model specification (P1): analytical model and cycle-model abstraction proposal

> Status: **SPECIFICATION AND PROPOSAL, P1. Submitted at Gate A. No model code is written and nothing is run**: model development is P2 (analytical)
> and P3 (cycle level), both after Gate A. Three modelling levels (owner, docs/99 item 4): (1) analytical and roofline; (2) transaction / cycle-level
> performance model; (3) eventual integrated RTL correlation. PE-1.5 Model V2 is the validated SUBSYSTEM reference within its domain; V1, V2 and the
> analytical models of PE-1.5 and all their evidence are preserved unchanged. **V2 does not model PE-2**: it is given the planner's schedule as an input
> and makes no sequencing decision.

## 1. What exists and what it covers

| model | file (pinned at `pe1_5-conditional-closure`) | covers | does NOT cover |
|---|---|---|---|
| analytical: traffic, bounds, roofline (PE-1.5 stage b) | `model/analytical/traffic.py`, `memory_bounds.py`, `roofline.py` | per workload and hardware point: traffic across every memory boundary; lower bounds from the array, DMA-IN, DMA-OUT, L1 banks, the external interface, capacity; a hierarchical roofline (theoretical peak, mapping bound, bandwidth roofs) | sequencing decisions; latency hiding as a limit of its own; K-blocks; commands |
| cycle model V1 | `model/cycle/sched.py` (frozen), with `sched_e.py` | matrix, L0, DMA, L1, an external side with serialized latency; GIVEN the plan | as V2, and wrong at long external latency |
| **cycle model V2** | `model/cycle/sched_v2.py` | V1 with overlapping external latency and a credit pool. Validated on 32 independent holdout runs (mean absolute error 1.38 %, worst 8.5 %). Domain: 64 x 64; external latency 0 to 512; 2 or 4 in flight; 2 to 8 shared credits; a split or shared link at 256 bytes per cycle; 1R1W or single-port banks under round robin; four workload shapes | a gated external interface; read latency as a factor; reduced scale; any decision the planner makes; K-blocks; commands |

## 2. Level 1: the analytical and roofline model (to be developed in P2)

A new, separately versioned model (proposed name `pe2-a0`, in a new directory; the PE-1.5 analytical files are imported or cited, not edited).
For a workload and a hardware point it returns a LOWER BOUND of the cycles and names the BINDING limit. **Five limits are kept apart** (owner):

| limit | what bounds the run | quantities it is computed from | relation to existing code |
|---|---|---|---|
| **A-C compute** | the array: the tiles of a partition are injected at least `k + n - 1` cycles apart (the engine's initiation interval with operands available and an unblocked drain); the last tile drains `m` rows; SPLIT runs two partitions. Mapping loss (small `m` leaves rows idle) is reported separately from the bound | the tile list: `m, k, n` per tile, mode, partitions; for K-blocks the number of jobs per product and, per K-block candidate (docs/100 section 5), the extra drain or carry | the "matrix" lower bound and the mapping bound of PE-1.5, extended by K-blocks |
| **A-L L1 bandwidth** | every operand word passes DMA-IN and every result word DMA-OUT: words / min(link width, lanes, banks) per direction; with single-port banks both directions and the refills share the bank accesses; under round robin a channel's share with NC clients | traffic per boundary (from the workload and the residency plan or policy); `L1NB`, `L1NLR`, `L1NLW`, `L1TP`, `INGNI`, `DONO`, word size `L0WB` | the "dma_in", "dma_out", "l1_banks" bounds of PE-1.5; the arbitration share is new and uses only the CHANNEL bound that is established (the lane bounds of AC-70 are not used as proved at full size) |
| **A-X external bandwidth** | every refilled or drained word passes the external service: bytes / external bytes per cycle, with the duty of a gated interface | external traffic; link width; gating | the "external" bound of PE-1.5 |
| **A-S storage capacity** | what must be resident at once must fit: operand contexts (NC per buffer), the result FIFO (`F` rows), L0 (`L0NB x L0DEPTH x L0WB` bytes), L1 (`L1NB x L1DEPTH x L0WB` bytes), the region table (`L1OWNR` entries), the read and write windows; a working set that does not fit forces re-fetch traffic, which feeds A-L and A-X | working-set size over time from the tile and residency structure; the capacities | the "capacity" bound of PE-1.5 (through the plan's dependencies); here stated for a POLICY CLASS instead of one plan |
| **A-H latency hiding** | overlap is possible only as far ahead as state allows: (a) engine: the next tile's operands load while the current computes only if a free context exists (NC) and the load time does not exceed the compute time, else the difference is a stall; (b) L0 / L1: a transfer can start early only if its destination is free and owned; (c) external: a request must be issued at least (latency + transfer time) before first use, at most min(in-flight limit, credits) requests are outstanding, and prefetch depth is limited by free capacity. The bound adds the un-hidable part | per tile: load, compute and drain times; per refill: latency, size, lookahead window in cycles of compute; in-flight limit, credits, capacity | NEW as a separate limit. Its external part is what V2's overlap models at cycle level; its engine part is the engine's documented overlap rule |

Outputs: per workload, scale and configuration: each of the five bounds; the binding one; useful MACs per cycle against the theoretical peak and the
mapping bound; sensitivities (the derivative of the bound with respect to each capacity and bandwidth parameter, by finite difference). The two cliffs of
PE-1.5 (external latency against the in-flight limit; credits) must appear as changes of the binding limit: that is a CHECK of the analytical model
against existing evidence, not a fit.

Scales: 8, 16, 32, 64 and, exploratory, 128. For 128 the model takes capacities and widths as free numbers beyond the present configuration schema and
labels every such result EXPLORATORY, NO RTL CONFIGURATION EXISTS.

Evidence class of everything from this level: ANALYTICAL (a bound). It is never reported as an estimate of cycles.

## 3. Level 2: the transaction / cycle-level model: ABSTRACTION PROPOSAL (to be developed in P3)

A new, separately versioned model (proposed name `pe2-m0`, in a new directory). **Cycle-stepped, transaction-granular:** time advances in cycles;
the objects are commands, products, K-blocks, tiles (engine jobs), operand contexts, transfers, L1 requests and words, bank grants, credits and
responses. It does not model signals, the feeder's beat packing beyond its rate, or data values.

The nine things it must represent explicitly (owner), with the proposed abstraction and what each is anchored to:

| # | represented | proposed abstraction | anchored to |
|---|---|---|---|
| 1 | **tile sequencing** | an explicit SEQUENCER component with a pluggable POLICY: `replay` (issue the tiles in the order and at the earliest times a given plan allows: the existing planner's schedule), and candidate policies for Gate B (lookahead of one tile; lookahead of n; with and without residency awareness). The policy sees only what an RTL sequencer could see: command contents, context state, readiness, completions | `replay`: existing RTL results (the harness replays the plan). Every other policy: MODEL ONLY until PE-2 RTL exists |
| 2 | **operand-context lifetime** | per operand buffer NC contexts with states free / loading / loaded / in use by a job / reusable (resident); the engine's rule that a context may be reloaded while a job that read it still drains | the engine's documented behaviour (`rtl/matrix/mx_stream.v` header; aix-arch docs/50) |
| 3 | **compute pipeline occupancy** | per partition up to two jobs in flight (one computing, one draining or crossing); launch `k + n - 1` enabled cycles after the previous job's first product; accumulator-row ownership until drained; stall on conflict | the same; V2's matrix component where it already does this |
| 4 | **L1 bank conflicts** | per bank and direction one access per cycle (one in all with single-port banks); round robin over the channels; lanes of a channel mapped to banks by address | V2's L1 component within its domain. Lane-level waits are modelled, not taken from the unproved-at-full-size bounds |
| 5 | **outstanding requests** | per channel the outstanding limits (`L1RQ`, `L1WQ`), the reorder window and the receive FIFO as counters; per port the region table's counts | V2's L1 component; the ownership contract (docs/60) for when a request is refused or held |
| 6 | **credits and backpressure** | the external-service component (item below) with in-flight limits and a credit pool; ready / valid backpressure as "a transfer of n words takes place only if both sides can" on every interface; the response queue | V2's credit pool and overlap |
| 7 | **operand refill and output drain** | transfers external -> L1 (refill), L1 -> L0 (DMA-IN), L0 -> contexts (feeder), accumulator rows -> result FIFO -> L0 (writeback), L0 -> L1 (DMA-OUT), L1 -> external (drain); each with its rate, its window and its ownership precondition | V2 for the L1 and external side; the feeder's and result path's rates from the existing analytical traffic model |
| 8 | **partial-sum accumulation** | a product of several K-blocks as a sequence of jobs with a VARIANT per candidate of docs/100 section 5: KA-0 (refused above KMAX), KA-1 (rows stay owned across the product's K-blocks, one drain), KA-2 (drain per K-block and a downstream add with its traffic), KA-3 (partial results leave the PE) | NOTHING existing: no RTL and no workload has K-blocks. MODEL ONLY; its assumptions are listed per variant |
| 9 | **compute / data-movement overlap** | emerges from 1 to 8: nothing is serialized by construction; the model reports, per cause, the cycles in which the array waits (operands not loaded, context not free, drain blocked, transfer waiting for a bank, for a credit, for the external side, for ownership) | the stall attribution is defined so that its causes map one to one onto the five analytical limits |

**The external side: a CONFIGURABLE EXTERNAL-SERVICE MODEL**, a component of this model, distinct from the architectural contract (PE2-IF-EXT, P4) and
from the stand-in agent (a verification component): parameters request latency, in-flight limit per direction, credits and their mode, link width and
sharing, gating duty. Its reference point is the PE-1.5 candidate's (`SARSRR = 1`, shared credits, 4 credits, 2 in flight per direction).

**Relation to V2.** In `replay` policy at 64 x 64 inside V2's domain the new model must agree with V2 (model-to-model consistency) and with the same RTL
records. Outside that domain (reduced scales; policies other than `replay`; K-blocks; a gated interface) V2 says nothing and is not cited.

**Outputs:** cycles; per-cause stall attribution; occupancy of every store over time; the same traffic counts as the analytical model, so that level 1
and level 2 are comparable workload by workload (level 2 must never be below the level-1 bound: a built-in check).

**Not modelled, by proposal:** data values and numerics (AD-2 of docs/100 is a requirement question, not a performance one); the internal timing of the
converter beyond its rate; resets and aborts as performance events; the vector client.

## 4. Level 3: integrated RTL correlation (after implementation; planned at Gate C)

When PE-2 RTL exists: the cycle model's `replay`-free predictions are compared with RTL per workload class and scale, with thresholds proposed at Gate C
and recorded before the runs. Until then every prediction that depends on a sequencer policy or a K-block variant is labelled MODEL ONLY.

## 5. Evidence classes of the models

| class | meaning | may be cited as |
|---|---|---|
| ANALYTICAL | a closed-form bound | a limit, never an estimate |
| MODEL, validated in domain D | the cycle model in a configuration class in which it met its pre-registered thresholds on independent holdout data | an estimate inside D only |
| MODEL ONLY | a prediction for which no RTL can exist yet (sequencer policies, K-block variants) or outside every validated domain | a hypothesis for Gate B, with that label |
| RTL-CORRELATED | level 3 | after PE-2 RTL exists |

Bounded DSE at P3 (not authorized yet) compares architecture options by MODEL and MODEL ONLY results; Gate B's selection must say which class each
deciding number has.

## 6. Open points for Gate A

1. Is the cycle-stepped, transaction-granular abstraction accepted, with V2's L1 and external components reused (imported unchanged) inside their domain?
2. Are the four K-block variants the set to model (docs/100 section 5, AD-1)?
3. The sequencer policies to compare at Gate B beyond `replay`.
4. Whether model code lives in a new directory of this repository (proposed) with its own version identifiers.
