# 37. PE-1.4 closure plan

> Status: PLAN, **approved for implementation by the architecture owner on 2026-12-14 with modifications** (docs/38, which governs
> where it differs: the semantics of D3, the thresholds of D7, the conditions of D8, the execution order with O before E). The text
> below is the plan as submitted. Progress: the closure log at the end. Original status line: not approved and not started. Nothing in this document is implemented. It is written for the architecture owner's
> approval after the review of commit `8e431be` (docs/35) and the reconciliation of the acceptance scope (docs/36). No RTL, test,
> experiment, synthesis job or formal run is made under this plan before that approval. PE-1.5 and PE-2 are not started and are not
> part of it.

## 1. What the plan is for

To bring PE-1.4 from "valuable engineering progress, not accepted" to a state that can be judged against the **original** forty
acceptance criteria (`AIX_v2_pe_1p4.md`, section 18), without replacing or weakening any of them.

The work is in three groups that are kept apart, as the review requires. docs/36 names closure phases by them: C0 the decisions of
section 3; C1 the packages M1 to M3; C2 the packages M4 and M5; C3 the packages E1 to E7; OPT the packages O1 and O2.

| Group | Content | May it be dropped? |
|---|---|---|
| **M: mandatory correctness and interface work** | things without which the subsystem is incomplete or unsafe as hardware: the DMA-IN source controller, transaction and reset safety, ordering and error contracts, the verification those need, the CI record | no |
| **E: evidence the original criteria require** | measurements, models, reports and artifacts that add no function: physical bandwidth, capacity, calibration, target-scale completion, cost reports, Pareto, final report | only by a waiver the owner grants (docs/36 section 7) |
| **O: optional performance optimisation** | cheaper channel stores, a shorter critical path | yes. Nothing in M or E depends on them, with one ordering note in section 6 |

## 2. What is preserved, whatever is approved

1. Every RTL file, result file, baseline, tag, proof and reproduction file of `8e431be`. Closure results go to a new directory
   (`results/pe1_4_closure/` proposed); `results/pe1_4/` is not rewritten.
2. The 186 historical cases and the verification suites of PE-1.1 to PE-1.3, re-run at every checkpoint.
3. Imported files are not edited (provenance check). Where an imported engine has to behave differently, a new file beside it is
   written and the old one stays selectable.
4. Every new top-level parameter defaults to the subsystem as it is at `8e431be`, so that every PE-1.4 result stays reproducible
   beside the closure results. The harness-issued read request stays available as the reference path for comparison.
5. The existing L1 channels are the **golden reference** for any alternative organisation (package O1).
6. No assertion is weakened, no failing workload removed, no ordering requirement relaxed, no comparison method changed to obtain a
   pass. A timeout or UNKNOWN is never reported as PASS.
7. Every experiment list is written to a manifest before it runs. Bounded and inductive results are reported apart.
8. Nothing is frozen: capacity, bank count, port organisation, link widths, arbitration policy and contract alternatives stay
   parameters and proposals.

## 3. C0: decisions asked of the architecture owner

No package starts before the decisions it names. Each has this review's recommendation; none is taken.

| # | Decision | Options | Recommendation of this review | Blocks |
|---|---|---|---|---|
| **D1** | The acceptance basis | (a) the original forty criteria govern, the twenty of docs/29 remain as the record of the addendum; (b) another combination | (a). docs/36 is written that way | everything |
| **D2** | The reset contract: which resets exist and what protects a surviving side | (a) a per-port **quiescence / flush handshake** on the L1 ("nothing of this port is in flight"), the epoch kept as a second check; (b) a bounded transaction lifetime; (c) an epoch or generation on every stream, widened | (a). (b) needs a latency bound the L1 does not have (none under R0 / R2, none with a stalled consumer). (c) alone is what section 3.1 of the plan calls insufficient | M2, and M1's reset handling |
| **D3** | Commit order of a write request | (a) keep per-bank order and state it as the contract: no visibility before the acknowledgment, contents after a reset inside a request undefined for that request's range, **visibility guaranteed per descriptor**; (b) enforce stream order in the RTL | none adopted. (a) is sufficient for the completion contract as docs/25 states it and forecloses partial visibility and progress reporting; (b) costs a cross-bank dependency in the deepest path and head-of-line blocking (docs/35 section 3). The review asks the owner whether any consumer will ever be released before descriptor completion | M3 |
| **D4** | Illegal requests and the error contract | (a) refusal at acceptance with no memory access and an explicit terminal outcome, validation duplicated in the engines so that port 0 never sends an illegal request; (b) execution-time error answers on the links; (c) both | (a) as the minimum; it needs an error indication per port and therefore a new contract version. The present "flag and serve with a wrapped address" ends either way | M3 |
| **D5** | Partial final words in DMA-IN | (a) the last L0 word is written whole, bytes beyond the transfer zero (what the present datapath can do: `l0_dma` writes whole words); (b) destination bytes outside the transfer are preserved (section 13.4 of the plan), which needs a masked write in the DMA-IN write engine: a new engine file, since `l0_dma.v` is imported | owner's choice; (b) is what the plan's wording asks | M1 |
| **D6** | Region ownership in the closure | (a) a per-port address window checked at acceptance (enough to replace the tooling's half-capacity rule and to contain a port); (b) full region ownership with release events now; (c) nothing until PE-1.5 | (a) in the closure, (b) in PE-1.5: section 21 of the plan lists "memory-region ownership" as PE-1.5 work | M3, E2 |
| **D7** | Thresholds for the optional work | what "without materially reducing sustained throughput" and "worth adopting" mean in numbers | proposed: an alternative is adoptable if it passes every functional and formal check of the reference, costs at most 1 % total cycles on every workload of the comparison set and at most 2 % on any L1-bench family, and saves at least 25 % of the block's logic or 20 % of its depth. The numbers are the owner's | O1, O2 |
| **D8** | The waivers W1 to W4 of docs/36, and whether the cycle model (stage B) is required | grant, refuse or change each | W1 to W4 as proposed; the cycle model required | E2, E3, E6 |

## 4. Group M: mandatory correctness and interface work

### M1. DMA-IN source controller (AC-08, AC-11; parts of AC-10, AC-15, AC-16, AC-23, AC-24)

**Objective.** The complete hardware path of section 6 of the plan: L1 request generation, L1 bank access, read response tracking,
ingress transfer, candidate C ingress, L0 write, destination completion. The harness submits descriptors and nothing else.

**To be built** (new files; `l0_dma.v`, the ingress buffer and the L1 read channel are kept as they are unless D5 (b) is chosen):

| Function | Content |
|---|---|
| Descriptor port | the whole direction-0 record of contract version 2: L0 region (base, words, bank group), L1 byte address, valid bytes of the last word, identifier; ready / valid with a refusal in the cycle of acceptance, as `l0_dma_out` has |
| Validation | zero length, alignment, the run leaves L0 or the bank group, the run leaves the L1 capacity or the port's window (D6), an identifier equal to an outstanding one |
| Source address generation | the L1 read request (address, words, last-word bytes) derived from the descriptor in RTL |
| Issue | the read request and the destination descriptor leave as **one transaction**: neither without the other. Two issue disciplines behind a parameter, compared as the plan asks: one descriptor at a time; pipelined up to the smaller of the two engines' outstanding limits |
| Request tracking | per outstanding transaction: identifier, words still owed by the L1, words not yet committed to L0. A transfer whose two sides disagree is detected instead of shifting the stream |
| Reservation | no read request is issued that the ingress side cannot absorb under its count / take rules; the accounting of section 13.3 of the plan over the whole path (reorder store, link, ingress buffer, write lanes) as one invariant |
| Ordered delivery | relied on from the L1 (proved there); descriptors complete in order, no out-of-order completion |
| Destination commit and completion | completion only after the last L0 grant of that descriptor, with identifier and epoch, on a channel with back-pressure |
| Reset and errors | under the contract of M2 and M3: exactly one terminal outcome per accepted descriptor |

**Not in M1.** A scheduler or command processor: which descriptor is eligible and when stays behavioural. No new payload copy
between the L1 and the ingress buffer.

**Verification and evidence.**

| Item | Content |
|---|---|
| Unit | the controller with a memory model on both sides against a cycle reference; boundary tests of section 3.3 (maximum outstanding, maximum length, pointer wraparound) |
| Integrated | the PE-1.3 and PE-1.4 workloads with the harness issuing descriptors only; L0 and L1 images against the functional reference. Every PE-1.4 integrated result is run again on the closed path and **reported beside** the harness-issued one, not in place of it |
| Protocol pair | C++ and SystemVerilog logs identical on the scenarios, new ones for refusal, length disagreement and reset |
| Formal (section 13.4) | source and destination address progression, no lost / duplicated / reordered word, length, no write outside the region, no completion before the last commit, one terminal outcome; a symbolic watched word through the whole path; bounded and inductive reported apart |
| Seeded bugs | categories 10 and 11 of the plan on this logic, and one per new function above |
| Synthesis | the controller alone and integrated; its path groups |

**Risk if not done:** high. **Depends on:** D2, D4, D5.

### M2. Transaction and reset safety (AC-13; parts of AC-12, AC-22, AC-23, AC-24)

**Objective.** A stale transaction can never be taken for a new one after a reset or an identifier reuse, under a documented
contract that does not rest on the behavioural environment.

**To be defined first, as a document** (a contract version; the choice is D2):

1. The reset domains: the PE, the L1, one L1 port. What each reset drops, what it must not disturb, what survives (committed
   memory contents do).
2. The owner of the epoch in hardware and when it advances.
3. The nine cases of section 3.1 of the plan, each with its rule: in-flight L0 read responses, in-flight L1 requests and responses,
   commit acknowledgments, identifier reuse, epoch wraparound, duplicate and stale responses, reset while both directions are
   active, reset while the destination is back-pressured, preservation of committed contents.
4. The terminal outcomes of a transaction: completed, refused, aborted by a reset.

**To be built** (under option (a) of D2; other options change this list):

| Function | Content |
|---|---|
| Per-port flush in the L1 | a request / done handshake: the port stops accepting, queued requests are dropped, bank reads in flight return and are discarded, the reorder store and the receive FIFO are emptied, the uncommitted words of a write request are dropped and nothing of them is acknowledged; `done` when nothing of the port is in flight. Other ports are not disturbed |
| PE side | after its reset the PE's DMA controllers hold the flush until `done` and issue nothing before; the epoch advances in hardware |
| L1 reset with a live client | the client is told and terminates its outstanding transactions as aborted |
| Identity | identifier uniqueness among outstanding transactions enforced where they are issued (M1 and `l0_dma_out`'s successor or wrapper), both directions |

**Verification and evidence** (section 13.6 of the plan): reset with requests outstanding, with responses pending, with writes
awaiting commit, under prolonged back-pressure, repeated resets, identifier reuse, epoch wraparound, delayed stale responses,
duplicate acknowledgments, reinitialised reservations. **With the RTL L1 on the surviving side**, which no run or proof has today.
The counterexample the plan asks for: wraparound shown to fail when the quiescence assumption is removed. Seeded-bug categories 14
and 15. The property "live transaction identity uniqueness" of AC-22 by induction.

**Risk if not done:** high. **Depends on:** D2.

### M3. Ordering, validation, errors, port containment (AC-12, AC-14; parts of AC-23)

**Objective.** One written, versioned contract for ordering, errors and responsibility, implemented and tested, in which an illegal
request cannot touch memory it was not given and cannot leave anything waiting.

| Part | Content | Decision |
|---|---|---|
| Responsibility table | for each of the eight cases of section 3.2 of the plan (alignment, address overflow, capacity boundary, zero length, illegal L0 region, partial final word, duplicate outstanding identifier, refusal against execution-time error): what the issuer must do, what the engine checks, what the L1 checks | D4 |
| L1 behaviour | a request that is not legal is refused at acceptance: no bank access, no wrap, an explicit outcome the client receives. The sticky flag stays as a diagnostic | D4 |
| Commit order | the option of D3 written into the contract, with the unit of visibility (per word, per descriptor or per dependency token; the plan asks that this be stated) and no implied atomicity. If (b): the RTL change and its throughput and depth cost measured against the reference | D3 |
| Same-address semantics | read against write in one cycle (1R1W returns the old word; nobody may depend on it), write against write between ports: stated and tested | - |
| Cross-port order | the rule stated: grant order only; a client that needs more waits for an acknowledgment it is told about. Whether anything in hardware carries that information is recorded as PE-1.5 work | - |
| Port containment | a per-port address window (base, limit) checked at acceptance, replacing the tooling's half-capacity rule | D6 |
| Credits | the reservation and credit semantics of each resource written down (section 4 of the plan), so that "premature credit return" has a definition and a test |  - |

**Verification:** directed tests per case; link monitor checks for refusal; formal: no bank access for a refused request, one outcome
per accepted request; section 13.7 of the plan on the stated ordering contract. **Risk if not done:** high. **Depends on:** D3,
D4, D6.

### M4. Verification completion (AC-24, AC-25; parts of AC-03, AC-15, AC-17, AC-22, AC-23, AC-26)

No new function; it completes what the original plan requires of verification.

| Item | Content |
|---|---|
| Seeded bugs | the eighteen categories of section 13.11, each with its detecting test and formal check: the six not covered and the four partly covered (docs/36 section 4), on the logic as it is after M1 to M3. RTL mutations kept apart from removed environment assumptions |
| Cover properties | the reachability list of section 13.10 (full queues, simultaneous activity, maximum outstanding, exhaustion and recovery, bank conflicts, aging, wraparound, partial writes, reset with outstanding transactions, legal completion after a reset). None exists today |
| Formal groups not yet touched | 13.1: decode and row address, no out-of-range access, injectivity of the address map; 13.2: conservation per client with the accounting boundaries stated; 13.5: DMA-OUT through the L1 as one path; 13.8 at the L1's client counts for every policy that is kept; 13.9: the resource-dependency graph, circular waits, bounded liveness under stated assumptions, adversarial simulation |
| Reviews the plan asks for | section 3.3: fixed-width counters and arithmetic of the DMA engines (named: the per-lane outstanding counter of the ordered DMA-OUT), widths derived or configurations refused at elaboration, boundary tests. Section 3.4: source release against read capture at every read latency. Section 7: "a blocked DMA-OUT cannot make an unrelated DMA-IN lose data"; whether the response store suffices under contention |
| Property report | for every property the eleven items of section 13.10 (identifier, module and line, configuration, assumptions, engine, depths, runtime, result, coverage, limitations) |
| Earlier phases | their full formal sets once on the closure commit |
| Harness | a SystemVerilog harness of the stand-alone L1 beside the C++ unit bench, if the owner reads section 12 of the plan as requiring one (the protocol pair on the integrated top exists and passes) |
| Tooling defect to repair | the formal driver stops every solver on the machine when one check times out (`pkill` in `formal/pe1_3.py`), so that a check running beside it ends UNKNOWN. It happened in this phase and was caught by re-running the check alone. The driver must end only its own solver |

**Risk if not done:** medium (high for the parts that cover M1 and M2). **Depends on:** M1 to M3.

### M5. CI and tool-version record (AC-38; part of AC-03)

| Step | Content |
|---|---|
| 1 | Run `49230766232` was refused for account billing before any job started. It is recorded as **not executed**: not a failure, not a pass. No `ci_status.json` is written from it |
| 2 | When billing is resolved: run the required jobs on the commit to be judged (re-run of the refused run for `8e431be`; a new run for every later commit) |
| 3 | Record the actual run id, commit, job conclusions with `tools/ci_status.py --out results/pe1_4` (and the closure directory for closure commits). A skipped manual job is reported as skipped. No result is inferred from an earlier commit |
| 4 | Run the Verilator 5.020 container set again when Docker is available and record it; until then the existing record is labelled as of `015cbb5` |
| 5 | If a required job fails for a functional reason: diagnose and fix before anything else |

**Depends on:** the account; nothing technical. It can be done at any time and does not wait for C0.

## 5. Group E: evidence the original criteria require

No new function. Each package states its manifest before it runs.

### E1. Physical DMA bandwidth (AC-28; section 9 of the plan)

The comparison the review asks for, prepared here and **not filled**. A word is 64 bytes at the target.

| Configuration (DMA-IN / DMA-OUT, bytes per cycle) | Built as | Performance, target scale | Performance, reduced scale | Synthesis: read-out engine, L1 write channel, L1 read channel and ingress (for the last row), `l1_top`, integrated subsystem | Same rate as a **throttle** of the 256 / 256 hardware, for contrast |
|---|---|---|---|---|---|
| 256 / 256 | `INGNI = 4, DONO = 4` | exists (PE-1.4) | exists | exists for the channels and `l1_top` | - |
| 256 / 128 | `INGNI = 4, DONO = 2` | to run | to run | to run | exists at 8 x 8 on the behavioural model only (PE-1.3: 1.004 and 1.011 times the cycles); to run on the RTL L1 |
| 256 / 64 | `INGNI = 4, DONO = 1` | to run | to run | to run | exists at 8 x 8 on the behavioural model only (1.153 and 1.070); to run on the RTL L1 |
| 128 / 128 | `INGNI = 2, DONO = 2` | to run | to run | to run | exists at the target as a throttle (PE-1.4: 1.336 at M = 64 fresh, 1.029 at M = 4 fresh) |

Measures per cell: total cycles and matrix utilisation; DMA-OUT words per cycle; completion-after-commit and tile-wait-for-read-out
as distributions with their maxima (the tail latency section 9 asks about); egress back-pressure cycles; maximum occupancy of the
response store, the receive FIFO and the egress side; GE with and without payload; NAND2 depth by path group. The four bandwidths of
section 4 of the plan (physical, accepted, committed, sustained) reported as four numbers.

Workloads: GEMM-heavy, result-heavy, synthetic vector-heavy, external traffic contention, and the small-M set. No width is selected
from the PE-1.3 GEMM workloads alone.

Open sub-question to settle in the manifest: with a narrower link the number of L1 write lanes can stay at four or follow the link;
both are built. **Depends on:** M1 (the path measured should be the closed one); the organisation of the stores if O1 is approved
(section 6).

### E2. Capacity and working set (AC-27, AC-30)

| Step | Content |
|---|---|
| 1 | Define the live working set: bytes that must be in L1 at one time, from release events (an operand block after its last fetch completed; a result region after its consumer took it). Instrument the harness to report it over time beside the address footprint |
| 2 | Replace the tooling's half-capacity rule by the port window of M3; report every existing PE-1.4 workload again as footprint and as working set |
| 3 | Capacity-sensitive workloads of section 11 of the plan: capacity pressure, working sets larger than L1 with refill traffic, tile residency and reuse. Stage A (analytical) and stage B (cycle model) first, then RTL with the **whole** capacity represented in simulation |
| 4 | 512 KiB, 1 MiB, 2 MiB; the three capacity questions of section 17 answered from workloads that distinguish them. No benefit of a larger L1 is claimed from workloads that fit everywhere |
| 5 | Buffer reuse: shown not to violate ordering by tying every release to a completion with identity (docs/35 section 7.3); the forbidden shortcut "a prefix is already valid" is a seeded bug |

**No capacity is frozen.** **Depends on:** M1 (completion with identity), M3 (window), E3 (models).

### E3. Analytical and cycle models, calibration (AC-33; sections 8 and 15 of the plan)

Stage A: bandwidth and feasibility bounds per configuration. Stage B: a cycle model of the L1 and of the DMA-IN controller, used for
screening before RTL runs. Calibration against RTL on identical workloads: exact agreement at stated observation boundaries if the
model is cycle-exact, otherwise mean and maximum error per workload and the systematic sources. Held-out workloads are not used to
calibrate. A model that is inaccurate for a traffic pattern is not used alone to select anything. **Depends on:** M1.

### E4. Workloads and target-scale completion (AC-10, AC-18, AC-31, AC-32; sections 10, 11, 16)

The workload classes of section 11 that were not run (docs/36 section 6); at least 20 held-out target-scale workloads, defined
before the candidates are compared; the reference and at least two competitive candidates (one 1RW, one 1R1W) at 64 x 64 on the
closed path with physical widths and concurrent external traffic; the fourth arbitration policy (urgent bit plus round robin)
against R3 in fairness, depth, area proxy and performance; the two PE-1.3 held-out regressions `h64_split_post_b4` and
`h16_resident_post_b4` with the RTL L1. Every timeout classified; no failing workload left out of a summary. **Depends on:** M1 to
M3.

### E5. Cost reports (AC-34, AC-35; section 14)

Path attribution on the netlists that are too large for the present analysis (`l1_top` at 64-byte words, the integrated subsystem),
with the path list of section 14.3 (start and end points, input-to-register, register-to-output, cross-module dependencies, fan-out);
the storage and area accounting of 14.2 with the per-PE, per-die (64 PEs) and system (eight dies) projections labelled as
projections; the macro feasibility report of 14.4 per shortlisted organisation, with every assumption that needs a compiler or
foundry document named. No area, timing or power in a technology is claimed.

### E6. Pareto comparison, recommendations, artifacts (AC-29, AC-36, AC-37; section 17)

The Pareto comparison over the axes of section 17; the three recommendations in the plan's form (high-performance, balanced,
area-oriented) **beside** the three by workload class that the addendum asked for and docs/33 gives; the eleven explicit questions of
section 17 answered one by one, each with its evidence or "not answerable from this record"; a separately named working-candidate
configuration (no existing file overwritten); the missing artifacts (`acceptance.json`, raw traces, the representative timeline and
waveform of waiver W4).

### E7. Final acceptance report and PE-1.5 plan (AC-39, AC-40)

The acceptance report against the forty criteria, with the phase status under the plan's rules and, for every unresolved item, the
seven fields the plan requires. The PE-1.5 experiment plan (section 21 of the plan: eleven subjects) **only when the owner asks for
it**; the present instruction is not to begin PE-1.5.

## 6. Group O: optional performance optimisation

Neither package changes a contract. Both keep the present RTL as the default and as the golden reference; an alternative is a
parameter value, selected by nobody until the owner does.

### O1. Organisation of the channel stores (docs/35 section 4)

| Alternative | For | Note |
|---|---|---|
| Lane-banked circular storage with ordered issue (a store per lane, written in order, no tags) | read channel | the organisation PE-1.3 proved and measured on the read-out engine; conditions: one read latency for all banks, link width at most the lanes |
| Lane-local receive stores (stream word n in the store of lane n mod NLW) | write channel | reuses candidate C's structure; needs the request barrier for order per address across requests, whose cost at request boundaries is the thing to measure |
| Registered lane staging with a two-place lane | both | for depth rather than area; adds a word of registers per lane |
| Bank-local response queues | read channel | evaluated on paper only unless the owner asks: more queues than lanes, tied to the interleaved map |

Method: (1) each alternative behind a parameter; (2) **functional equivalence to the reference** on the level the contract defines:
for the same requests the same word stream, the same acknowledgments and the same final memory, by the unit scoreboard on the whole
S0 grid and by a bounded equivalence check of the two channels side by side; cycle counts may differ and are reported; (3) the
inductive invariants F1 and F4 proved again in the new form; (4) the sixteen existing seeded bugs and the new categories on the
alternative; (5) synthesis at the sizes of `results/pe1_4/synthesis.csv`; (6) the S1 families and the reduced-scale hardware points
for rate, with attention to short descriptors and small M, where the request barrier acts. Adoption by the thresholds of D7.

**Ordering note.** E1 compares physical widths of the stores and links. If O1 is approved, E1 is run on both organisations or after
O1's result is known; otherwise E1's cost column describes an organisation that may not be kept.

### O2. Critical path (docs/35 section 5)

| Candidate | Target |
|---|---|
| Precomputed lane addresses and masks in the write channel | the choice PE-1.3 measured on the read-out engine (110 against 62 levels) |
| Lane-local stores (shared with O1) | removes the run-of-free-lanes chain and the store rotation from the grant path |
| Registered staging | removes the store read from the grant path |
| Registered grant: the arbiter decides for the next cycle | separates the arbiter from the channel; the wait bounds move by one cycle and are proved again |
| R3 with registered "has waited the bound" flags, or two-stage arbitration | the depth of R3 at four and six channels (75 and 123 levels today) |

Method: depth by path group before and after; sustained rate on the S1 families and the integrated stages; any added stage entered
in the models of E3 and in the reservation accounting (section 14.3 of the plan). Depth is reported as generic NAND2 levels, a
structural proxy; the plan's target of 1.5 GHz is not claimed met or missed from it.

## 7. Order, dependencies, checkpoints

```text
C0 decisions D1 .. D8
 |
 +--> contract documents of M2 and M3 (reset domains, identity, errors, ordering)      review point 1: contracts, before any RTL
        |
        +--> M1 DMA-IN controller  --+
        +--> M2 flush / identity   --+--> M4 verification completion                    review point 2: mandatory work complete
        +--> M3 refusal / window   --+
                                     |
                                     +--> E3 models --> E1, E2, E4 --> E5 --> E6 --> E7  review point 3: evidence and final report
M5 CI record: as soon as the account allows, independent of the rest
O1, O2: only if approved; after review point 2; before or beside E1 (ordering note above)
```

Each arrow ends in a commit with its results, the historical regression and the applicable formal sets, as section 22 of the plan
requires. The closure stops at every review point for the owner. It ends with the final report of E7 and stops there; PE-1.5 does
not begin.

| Package | Relative size | New RTL | Risk if skipped |
|---|---|---|---|
| M1 | large | yes | high |
| M2 | large (contract, L1 flush, both engines' side) | yes | high |
| M3 | medium | yes (refusal, window, error indication) | high |
| M4 | large | no | medium to high |
| M5 | small | no | medium |
| E1 | medium | no (parameters exist) | medium |
| E2 | medium to large | harness only | medium |
| E3 | medium | models only | medium |
| E4 | medium | one arbiter policy | medium |
| E5, E6, E7 | medium | no | low to medium |
| O1 | medium to large | yes, behind a parameter | none |
| O2 | medium | yes, behind a parameter | none |

## 8. Not in the closure

- PE-1.5 and PE-2, in any part.
- **The small-M finding** is preserved as a major architecture finding (docs/35 section 8) and its four subjects are recorded as P0
  research topics **for PE-2**: flexible matrix partitioning, concurrent independent small GEMMs, GEMV efficiency, multiple expert
  contexts. No matrix change is designed or implemented in the PE-1.4 closure, and `rtl/matrix/` is not touched.
- A NoC, a command processor or an RTL scheduler, a vector unit, an FFN or attention engine, a quantization datapath.
- The MOE-A2 product study, and any product, cost or technology statement.
- Full region ownership with release events in hardware (proposed for PE-1.5 under D6).
- Any change to aix-arch.

## 9. State at the time of writing

Committed and pushed: the implementation `8e431be` (unchanged), and these three review documents. Not done: everything in sections
4 to 6. Waiting for: the decisions of section 3 and the approval of this plan; the account's billing for M5.

## 10. Closure log

| Step (docs/38 section 11) | State | Commit / evidence |
|---|---|---|
| 1 decisions and scope amendments recorded | done | docs/38 |
| 2 initial checkpoint preserved | done | tag `pe1_4-initial` on `8e431be` |
| 3 contracts | done (specification; implemented clause by clause below) | docs/39, `spec/l1_port_v2.yaml`, `spec/memory_contract_v3.yaml` |
| 4 M1, M2, M3: RTL | **in progress.** Written and integrated behind parameters whose defaults are the subsystem of `pe1_4-initial`: `rtl/l1/l1_guard.v` and the flush input of both channels (`L1CV = 2`); `rtl/dma/l0_dma_in.v`, `rtl/dma/l0_dma_out_guard.v`, `rtl/dma/dma_link.v` (`DMAC = 1`); configurations `config/pe14c_dev.yaml`, `config/pe14c_candidate.yaml` | this commit |
| 4 M1, M2, M3: first evidence | L1 alone, version 2: 84 of 84 point-seeds and 12 of 12 directed tests (`results/pe1_4_closure/l1_unit_v2.json`): legal traffic event for event as version 1; 1,980 illegal requests refused, none served; 325 flushes within RLAT + 1 cycles with the other ports running, every cancelled word old or new and whole; 168 L1 resets. Version 1 unchanged: 400 of 400 and 20 of 20 identical to the record of `pe1_4-initial`. Closed path, first integrated workloads pass (table below). | `tools/l1_unit_v2.py` |
| 4 M1, M2, M3: protocol evidence on the closed path | 90 of 90 runs (5 hardware points, 18 scenarios) pass the reference checker `model/reference/v3_contract.py`, and the C++ bench `sim/cpp/v3_sim.cpp` and the SystemVerilog bench `sim/sv/protocol/tb_v3.sv` give byte-identical logs in all 90 (`results/pe1_4_closure/protocol/`): 110 illegal descriptors refused with their codes; partial last words of every length into nonzero memory in both directions; 55 resets of the PE alone with the L1 running, 45 of the L1 alone with the PE running, 5 of both; six PE resets in a row with the same identifiers (the 2-bit epoch wraps); 192 ABORTED and 1,728 OK outcomes; 40 link aborts. **Not yet shown:** formal properties of the new logic, the seeded bugs, cover properties, target-scale runs on the closed path | `tools/pe1_4c_protocol.py` |
| Defects found by the closure's own tests and corrected before any result was recorded | (1) the flush handshake deadlocked when an L1 reset outlasted the client's request (the port waited for a request the client had already dropped): docs/39 clause FL-5 and `l1_guard.v` corrected. (2) A descriptor offered in the cycle of a link abort was accepted and neither stored nor reported: `t_ready` / `g_ready` are now low in that cycle. Both were found by the protocol scenarios, the second only on one of five hardware points | `results/pe1_4_closure/protocol/protocol.json` |
| 5 M4 | **evidence produced; the final pass on the final commit is owed.** Seeded bugs: 18 of 18 required categories, 26 mutations, each detected in simulation and formally (`results/pe1_4_closure/seeded_bugs.json`). Formal, closure (`formal/pe1_4c.py`): the guard, the DMA-IN controller and the read-out guard have inductive invariants with covers; the link is safe by induction (k = 2) and makes progress within RLAT + 5 cycles (bounded); DMA-IN end to end with a symbolic L1 word, source release of the read-out engine and the L1 round trips with flushes and resets hold bounded; the counterexample "flush without quiescence" is found. One check (single-port banks, read latency 2, depth raised to 16 for an unreached cover) was still running when this checkpoint was written and is NOT counted. Formal, PE-1.4 set on the changed channels: 30 of 31 as planned, `top_roundtrip_1rw_latency_2` timed out under machine load: NOT ESTABLISHED in that run. Stand-alone SystemVerilog harness of the L1: 30 of 30 point-seeds, 120 runs, logs identical to the C++ bench. Epoch wraparound without quiescence demonstrated on the open path, absent on the closed one. Reviews: parameter safety (two elaboration refusals added to PE-1.3 engines' users, no behaviour changed), source release, forward progress (docs/42). Closed-path runs of the PE-1.4 experiment lists: 221 of 221 pass, 0.972 to 1.034 times the original cycles (`workloads.csv`) | docs/41 (generated), docs/42; this commit |
| 6 O1 / O2 | **done, bounded; nothing adopted.** Two EXPERIMENTAL alternatives behind `L1ORG` (default 0 = reference): a lane-banked read store (`rtl/l1/l1_rd_lb.v`) and lane-local write stores (`rtl/l1/l1_wr_ll.v`). Read alternative: cycle-identical to the reference in every run (188 unit, 882 S1, 206 workloads), invariant inductive, 59 % less channel logic (15 to 22 % of a two-port L1), depth unchanged. Write alternative: 64 % less channel logic, the L1's longest path 14 to 24 % shorter, workloads within 0.983 to 1.014, but up to 5.5 % lower sustained rate on single-port banks (threshold 2 %) and no inductive counting invariant: a Pareto alternative, not a replacement. Direction (5) of D7 (lightweight arbitration) not reached | docs/43 (generated); `results/pe1_4_closure/org.json`, `org_s1*.csv`, `workloads_org*.csv`, `synthesis.csv` |
| 7 Group E | **started.** Workloads of the closure defined (`tools/pe1_4c_wl.py`: 22 held-out at 64 x 64, 14 of the classes PE-1.4 did not run); every experiment list written to `results/pe1_4_closure/e_manifest.json` before any stage ran. E1 at reduced scale: 124 of 124 runs (`e_e1r.csv`); nothing concluded from it yet. E2, E3, E5, E6, E7 not started | `tools/pe1_4c_dse.py` |
| 8 final acceptance, CI | not started. CI: every push since `8e431be` was refused for account billing within seconds (no job ran): no result exists. Docker is not available on this machine: the Verilator 5.020 container is not revalidated | - |

### First integrated runs on the closed path (reduced scale, centre L1; RTL-SIMULATED; total cycles)

"Original": the path of `pe1_4-initial` (the harness issues the L1 read request; `l0_dma.v` writes). "Closed": `DMAC = 1`, `L1CV = 2`:
the harness submits descriptors only. Every run passes the L0 and L1 image checks, the monitors and the outcome checks. These are the
first runs, not the closure's experiment set; they are reported beside the original results and replace none.

| Workload | Original | Closed, one descriptor at a time (`DIOQ = 1`) | Closed, pipelined (`DIOQ = 2`) | `DIOQ = 4` |
|---|---|---|---|---|
| `r8_fresh_post_b4`, export per tile | 576 | 711 | 579 | 579 |
| `r16_b8_w3`, export per tile | 1,894 | 2,412 | 1,897 | 1,897 |
| `r8_irregular_red_b4`, export per tile | 262 | 311 | 268 | 268 |
| `r16_m4_fresh` (small M) | 824 | 832 | 827 | 827 |
| `r16_m16_resident` (small M) | 872 | 880 | 875 | 875 |

Reading (plan section 6: single-descriptor execution against pipelined request generation): with one descriptor at a time the next
read request waits for the last L0 commit of the one before, which costs 19 to 27 % on the workloads whose transfers follow each
other and under 1 % on the small-M ones. With two descriptors issued the closed path is 3 to 6 cycles behind the original, of which
3 are the flush handshake that opens the port after the reset. More than two changes nothing here.

