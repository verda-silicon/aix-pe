# 49. PE-1.5 experiment plan: the integrated memory hierarchy (PLAN ONLY)

> Status: a PLAN, prepared at the end of the PE-1.4 closure because criterion AC-40 of the original plan asks for it. **PE-1.5 is not started and is not
> authorised by this document.** Nothing in it is implemented; no RTL, model, test or experiment of PE-1.5 exists in this repository. It proposes; the
> architecture owner decides scope, order and acceptance criteria, and may replace it. It names no product, no die, no interconnect topology and no
> technology as given: where it depends on one, it says so (section 6). PE-2 (the matrix engine) is not part of it.

## 1. Why PE-1.5 exists

PE-1.4 and its closure built the pieces of the PE's memory hierarchy and verified each at its own boundary: the banked L0 with its clients, the DMA-IN
source controller, the read-out path, the L1 with its port contract, and a system-side port. What they did not do is treat the hierarchy as ONE
scheduled resource. The schedule of every experiment so far is given from outside (a static list of transfers and read-outs with dependencies that a
generator or a harness computed), the system side is a behavioural agent, and nobody in hardware owns a region of memory. PE-1.5 is the phase in which
those three things are engineered, measured and verified.

The closure's records are the starting evidence:

| What the closure found | Where | What it means for PE-1.5 |
|---|---|---|
| The L1 is a staging store: every operand block passes it once on the way to the L0, every result once on the way out; reuse happens in the L0 | docs/44 section 2 | capacity questions are scheduling questions: how far ahead to refill, when to drain |
| A capacity changes a run only if the external interface is unavailable for long stretches while its average rate is sufficient | docs/44 section 2 | the benefit of a larger L1 depends on the system side's behaviour, which is not known |
| A narrower DMA-OUT link costs little except on result-heavy tiles; a narrower DMA-IN link costs where operands are fresh and large | docs/44 section 1 | bandwidth should be allocated per direction and possibly per phase of a workload, not fixed by the widest case |
| Overlap of transfers with computation hides most of a longer transfer (a run sits near the lower analytical bound) | docs/45 section 4 | the schedule, not the link, decides most of the cost; the present schedule is not optimised |
| With small M the array is idle most of the time whatever the memory does | docs/33, docs/35 | a PE-2 topic; PE-1.5 must not be judged by matrix utilisation alone |
| No starvation was seen at workload level; the bounds are formal properties of the arbiters only | docs/44 section 5, docs/41 | bounded waiting across modules is not shown; no deadlock freedom is proved |
| Regions are protected by per-port windows that are static while a port is open | docs/39 | ownership (who may read or write a region, and when it is released) does not exist |

## 2. Objectives

1. One scheduler-visible model of the hierarchy: L0 residency, L1 staging, both DMA directions, the system port, with explicit ownership and release.
2. A measured answer to "what should be in the L1, and when": refill-ahead depth, drain policy, tile residency, under capacity limits.
3. End-to-end overlap of load, compute and store, with the dependency that makes each transfer wait stated and checked.
4. Bandwidth and credit allocation across the two directions and the system port, as a mechanism with a proof of what it guarantees.
5. A cross-module argument about deadlock and bounded waiting that is stronger than "not seen".
6. A memory-macro feasibility statement that rests on compiler data, when such data exists.

## 3. Not in PE-1.5 (proposed)

- The matrix engine, its feed, small-M behaviour and any quantisation or attention datapath (PE-2 and later).
- A NoC, a routing scheme or a command processor: PE-1.5 defines what it NEEDS from them (section 6) and uses stand-ins that are labelled as such.
- A vector unit. The synthetic vector client stays a traffic source.
- Technology timing, area or power closure. Structural proxies continue; anything stronger waits for libraries and macros.
- Freezing a capacity, a bank organisation, a link width or a product configuration.

## 4. Entry conditions

- PE-1.4 accepted by the architecture owner (the closure ends with an acceptance report; it does not accept itself).
- The open items of docs/48 that the owner marks as blocking are closed or explicitly carried.
- CI in a state in which a result of the final PE-1.4 commit exists (at the time of writing none does: every run was refused for account billing).
- The owner's decisions on the questions of section 8.

## 5. Work packages

Each package states its question, the experiments, the evidence class it can reach, and what would end it. The order is a proposal.

### WP1. Integrated L0 / L1 memory scheduling

- **Question.** Given a tile sequence and the capacities of L0 and L1, in what order and when should operand blocks be refilled into the L1, moved to the L0,
  and results moved out and drained, so that the matrix waits least?
- **Today.** A static plan made before the run; rings with first-in-first-out reuse (closure, package E2); no feedback from the run to the plan.
- **Experiments.** (a) A scheduler MODEL first (the cycle model of docs/45 extended by an explicit plan; held-out workloads kept apart); (b) policies: refill-ahead
  depth 1, 2, N blocks; drain eager, lazy, batched; (c) RTL validation of the two or three policies the model separates, at 64 x 64 with the whole L1.
- **Evidence.** MODEL for screening, RTL-SIMULATED for the shortlist. **Ends when** the policies are ranked on the held-out set or shown to be indistinguishable.

### WP2. End-to-end load / compute / store overlap

- **Question.** How much of each transfer can run while the matrix computes, and which dependency stops the rest?
- **Experiments.** A per-tile timeline with the binding dependency of every wait named (the trace-driven model already extracts it); the same workload with each
  dependency class relaxed in turn in the MODEL (an upper bound on what a better schedule could gain); RTL confirmation of the largest gain.
- **Ends when** the waits of the target workloads are attributed to named dependencies and the removable part is measured.

### WP3. External refill and export scheduling

- **Question.** What does the system side have to deliver (rate, burstiness, latency) for a given L1, and what does the PE have to tell it?
- **Today.** A behavioural agent with a fixed width and an on / off pattern; it knows the plan.
- **Experiments.** Interface patterns as parameters (rate, burst length, latency of a request for data); the agent without knowledge of the plan (it reacts to
  requests or to a watermark); the cost of each in cycles and in L1 occupancy. **Depends on** section 6 (what a NoC and a command processor would really do).

### WP4. Capacity-aware tile residency

- **Question.** With a limited L0 and L1, which blocks should stay where, and when is it right to transfer a block twice?
- **Today.** The imported planner refuses to transfer a block twice; residency is decided before the run.
- **Experiments.** A planner (software, not hardware) that may evict and re-fetch; workloads with revisits (grouped and layered weights) whose working set
  exceeds the L0 and, separately, the L1; 512 KiB, 1 MiB, 2 MiB again, this time with a schedule that can use the capacity as a cache.
- **Note.** This is where a benefit of a larger L1 could appear that the closure could not show; it is also where it could be shown absent.

### WP5. Memory-region ownership

- **Question.** Who may read or write a region, from when to when, and what enforces it?
- **Today.** A static window per port (docs/39 clauses PW-1 to PW-4); release is a rule of the harness.
- **Experiments.** An ownership table or a capability carried by a descriptor; acquire and release as protocol events tied to completions with identity;
  seeded bugs: use after release, release before completion, double ownership; formal: a region has at most one writer; a reader never sees an incomplete
  destination (the rule of decision D3 made a hardware check instead of an issuer's duty).

### WP6. Dependency-aware priority hints

- **Question.** Does a hint that a transfer is on the matrix's dependency path buy cycles, and at what cost in fairness?
- **Today.** Levels per port and channel, set by configuration; policies R1, R3, R4 (the last with an urgent bit that nothing sets dynamically).
- **Experiments.** The urgent bit driven by the scheduler; hints that are wrong on purpose; fairness of the second port with a hinted first port; the bound that
  remains provable. **Not** a dependency-aware command scheduler in hardware unless the hint alone is shown insufficient.

### WP7. Cross-module deadlock analysis

- **Question.** Can the composed subsystem stop for ever, and is every wait bounded under stated assumptions?
- **Today.** A resource-dependency graph and local bounded-progress proofs (docs/42); no global proof.
- **Experiments.** The graph with ownership (WP5) and the system port added; an abstraction of each module to its credits and waits, small enough for an
  inductive or k-inductive proof of the composition; adversarial simulation where the proof does not reach. Bounded results reported as bounded.

### WP8. Shared bandwidth and credit allocation

- **Question.** How should link words, bank accesses and outstanding-request slots be shared among DMA-IN, DMA-OUT and the system port?
- **Today.** Fixed widths per direction, runtime limits per port, an arbiter per bank.
- **Experiments.** Asymmetric and time-varying allocations (the closure's physical widths as end points); a credit mechanism across ports with a proved invariant
  (no slot double-counted, none lost over a flush or a reset of one side); the read-out path under a starved egress.

### WP9. SRAM macro feasibility

- **Question.** Which logical organisations survive contact with a memory compiler?
- **Experiments.** The feasibility table of docs/46 section 4 filled with compiler data: available ports, widths, depths, enables, latency, collision behaviour;
  the wrapper each needs; the latency the L1 must then be verified at (4 and 8 cycles are not built). **Blocked** until compiler data exists; until then the
  package only maintains the list of assumptions.

### WP10. Technology-specific timing risks

- **Experiments.** The paths of docs/46 section 3 in a real flow when a library exists; before that, registered-boundary variants of the two longest structures
  (the request path through the guard into the channels and the grant to write-channel refill, for which alternative channels exist, docs/43; the DMA-IN controller's validation path) with their cost in cycles and in credits measured.

### WP11. Area and power estimation

- Only when libraries and macros are available. Until then the storage and generic-gate accounting of docs/46 section 2 is the whole statement.

## 6. What PE-1.5 would assume about things that do not exist yet

| Assumption of PE-1.4 that is carried | Depends on | Stand-in to use | What must be confirmed later |
|---|---|---|---|
| The system port is a request / stream client of the L1 port contract | NoC, command processor | a behavioural agent, labelled | that the real client can meet the contract's flush and quiescence rules |
| An external interface has a width and an availability pattern | NoC | parameters (rate, burst, latency) | the real distribution; whether it is correlated across PEs |
| Descriptors arrive in order, with dependencies already resolved | command processor | the harness's schedule | who resolves dependencies and with what latency |
| The vector client's traffic is a set of synthetic operations | vector unit | `rtl/l0/l0_vsyn.v` | the real access pattern and its criticality |
| One PE's L1 is private apart from the system port | product architecture | one PE, two ports | sharing among PEs, if any; a different port count |
| Read latency 1 or 2, byte write enables, read-old on a 1R1W collision | SRAM compiler | `rtl/l1/l1_bank.v` | docs/46 section 4, item by item |

## 7. Verification approach (proposed)

- Contracts first: every new mechanism (ownership, credits across ports, scheduling events) gets clauses in a versioned contract before RTL.
- A reference checker written from the contract, two harnesses on the shared RTL for the protocol, seeded bugs per clause class, formal with inductive and bounded
  results kept apart: the method of the closure (docs/39, docs/41), unchanged.
- Models are screening tools, calibrated on a named set and validated on a held-out one; no selection rests on a model alone.
- Historical baselines (PE-0 to PE-1.4 and the closure) stay byte-identical where their configurations are unchanged.

## 8. Decisions the architecture owner is asked for before PE-1.5 starts

1. Scope: all eleven subjects, or a first subset (the closure's evidence makes WP1, WP2, WP4 and WP5 the ones on which the others rest).
2. Whether the alternative read channel (`L1ORG = 1`, docs/43) becomes the default before PE-1.5, so that PE-1.5 does not carry two channel organisations.
3. Whether the system-side stand-in may be given a request protocol of its own (WP3), or must stay a traffic pattern until the NoC is defined.
4. Whether re-fetching a block (WP4) may change the imported planner, or needs a planner of this repository beside it.
5. The acceptance form: numbered criteria written by the owner before the work starts (the lesson of PE-1.4: a substitute list written by the implementer
   is not the plan).

## 9. What this plan does not claim

It does not claim that any of the packages will show a benefit. Several are expected to end with "no measurable difference" (the closure's capacity result is of
that kind for steady interfaces), and a negative result with its evidence is a valid end of a package.
