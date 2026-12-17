# 100. PE-2 Architecture Brief (P0)

> Status: **PLANNING DOCUMENT, P0. Submitted at Gate A.** It defines PE-2 as the owner defined it (docs/99), states requirements and interfaces at the
> level of a brief, pins the sources, and lists what is open. It selects no architecture (that is Gate B), specifies no microarchitecture (P4) and
> authorizes nothing. No RTL exists for anything PE-2 adds, and none is written. Statements about the EXISTING design are by reading of the pinned sources
> and of recorded results; no run was made for this document. Requirement identifiers `PE2-R-*` and interface identifiers `PE2-IF-*` are introduced here.

## 1. Definition

**PE-2 is an integrated streaming matrix PE**: the existing matrix compute engine and the PE-1.5 L1 subsystem, integrated under an RTL **tile sequencer**
and **operand-context manager**, in ONE self-contained integrated PE top. It is not a complete accelerator subsystem and not a multi-PE implementation.

What "integrated" replaces. Today everything that decides WHAT runs WHEN is outside the RTL (docs/02): the tile sequence and the bookkeeping of the
engine's operand contexts, the DMA transfer schedule in both directions, the region-control operations of the ownership contract, and the residency plan
are produced by a Python planner and driven cycle by cycle by the C++ harness. PE-2 moves the PE-LOCAL part of those decisions into RTL and leaves the
global part outside, behind defined interfaces.

```text
   future, NOT in PE-2: global command processor, global tiling / K-blocking scheduler, compiler
                         |  PE2-IF-CMD: commands in, completions out
   +---------------------v---------------------------------------------------------------+
   |  PE-2 integrated PE top                                                             |
   |   command acceptance / completion                                                   |
   |   TILE SEQUENCER  <->  OPERAND-CONTEXT MANAGER      (NEW; no RTL exists)            |
   |        |  tile issue, contexts          |  transfers, region control                |
   |   matrix engine (mx_stream, feeder)   DMA in / out, L0   (EXISTING RTL, PE-1.5 pin) |
   |        |  accumulator rows                 |                                        |
   |   result path, PE2-IF-OUT handoff     L1: ports, guards, channels, interconnect,    |
   |                                        configuration, region ownership (EXISTING)   |
   +----------------------------------------------^--------------------------------------+
                                                  |  PE2-IF-EXT: external-service contract
   NOT in PE-2: NoC, HBM controller, UCIe, other PEs.  Verification: the stand-in agent.
```

## 2. Scope

**Eventual implementation scope (owner, docs/99 item 1); nothing of it is authorized yet:**

| id | item | what exists today | what PE-2 adds |
|---|---|---|---|
| PE2-R-SEQ | tile sequencer | the engine's job interface (`start`, shapes, contexts, tags, `ready` / `busy` / `done`, `a_use` / `b_use`); driven by the harness | RTL that issues tiles from accepted commands |
| PE2-R-OCM | operand-context manager | two contexts per operand buffer in `mx_stream` with ownership bits; their manager is behavioural | RTL that assigns, loads, reuses and releases contexts |
| PE2-R-INT | compute and L1 integration | `matrix_subsystem_top` with the L1 behind DMA in and out; two tops not merged | one top; the PE-local schedule of transfers between L1, L0 and the engine |
| PE2-R-CMD | command acceptance and completion | none for the streaming engine (the phase-4 `pe_top` has queues and a semaphore engine for the OLD engine) | a command interface with acceptance, refusal and exactly-one completion per command |
| PE2-R-OWN | operand lifetime and ownership management | the L1 region table and its contract (docs/60), driven by the harness and the agent | the PE-local issuer of ACQUIRE / SEAL / RELEASE and of tokens, tied to operand lifetime |
| PE2-R-SCH | local execution scheduling | the planner's schedule, replayed | PE-local decisions within what a command allows |
| PE2-R-OVL | compute / data-movement overlap | load - compute - drain overlap in the engine (NC = 2); DMA concurrent with compute, scheduled by the harness | the same overlap under RTL control |
| PE2-R-FLOW | backpressure and flow control | per-interface ready / valid and count / take; credits in the stand-in agent | end-to-end flow control with stated invariants |
| PE2-R-KACC | PE-local accumulation across K-blocks where required | **none**: a job's accumulator rows are drained at its end; one job has `k <= KMAX` | to be defined: section 5 (an open architecture question) |

**Excluded from implementation (owner, docs/99 item 2); PE-2 defines the interface and the requirement toward each:**

| excluded component | interface PE-2 defines toward it | what PE-2 requires or assumes of it |
|---|---|---|
| global command processor | PE2-IF-CMD | issues commands the PE can accept or refuse; takes completions; tolerates backpressure |
| global tiling and K-blocking scheduler | PE2-IF-CMD (the content of a command) | decides the decomposition into tiles and K-blocks; the PE executes K-blocks and accumulates locally (PE2-R-KACC) |
| general-purpose epilogue engine | PE2-IF-OUT | receives results under the output / accumulator handoff contract; PE-2 contains only the existing fixed result path |
| vector unit | an L0 client port and PE2-IF-OUT | traffic requirements only (the existing synthetic client is a traffic generator) |
| NoC, HBM controller, UCIe subsystem | PE2-IF-EXT | bounded service as the external-service contract states it |
| multi-PE scheduling | PE2-IF-CMD, PE2-IF-EXT | nothing inside the PE depends on other PEs |
| compiler | PE2-IF-CMD (command format), the planner's legality rules | produces commands that are legal under the contracts |
| full technology implementation flow | none | PE-2 may plan synthesis feasibility and technology-independent proxies; no claim of frequency, area or power |

## 3. Requirements at brief level

Each is a requirement on the eventual PE-2; thresholds and acceptance criteria are proposed in P5, not here.

| id | requirement |
|---|---|
| PE2-R-01 | one top contains the sequencer, the operand-context manager, the engine, L0, DMA in and out and the L1 subsystem; no behavioural component is needed inside it to run a workload |
| PE2-R-02 | every accepted command completes exactly once, or is aborted with a completion that says so; a refused command has no effect |
| PE2-R-03 | the sequencer issues a tile only when its operand contexts hold the operands the command names, and reuses a context without reload exactly when the command or the manager's state says the operand is resident |
| PE2-R-04 | every access of the PE to the L1 follows the ownership contract (docs/60, unchanged): the PE-local issuer acquires, seals and releases regions so that no dependent read precedes the seal and no region is reused under an outstanding request |
| PE2-R-05 | compute, operand loading, result drain and DMA transfers overlap wherever the contracts allow; no stage waits for another by construction |
| PE2-R-06 | backpressure from any interface (engine drain, L0, L1, external service, command completion) stalls without loss, duplication or reordering; credits and outstanding-operation counts are conserved |
| PE2-R-07 | K-block execution: a command may name a product whose inner dimension exceeds one job's `KMAX`; the PE executes its K-blocks and delivers the accumulated result under PE2-IF-OUT (semantics: section 5) |
| PE2-R-08 | the cross-component accounting invariants (docs/92 for agent and L1; the analogous ones for sequencer and DMA, DMA and L1, sequencer and engine) are stated before implementation and are part of the implementation contract |
| PE2-R-09 | reset, port flush and abort of the whole PE are defined: what is cleared, what survives, what the outside is told |
| PE2-R-10 | the PE is parameterized for the scale targets of section 6; no value is frozen by this brief |
| PE2-R-11 | PE-1.5's candidate configuration is the starting configuration of the L1 subsystem (`spec/pe1_5/candidate_configuration.yaml`); `SARSRR = 1` and shared credits are the reference of the stand-in agent; production defaults of the existing RTL are not changed |
| PE2-R-12 | conditional end-to-end progress is stated with its assumptions; it is not relied on before OB-8 is discharged |

## 4. Interfaces

| id | interface | state | content to be specified (P4) | constraints already known |
|---|---|---|---|---|
| PE2-IF-CMD | command acceptance and completion, toward a future global command processor | NEW; nothing exists for the streaming engine | command classes (matrix product with its tiling and K-blocks, operand placement, result destination, flush); acceptance, refusal codes, completion and abort; identifiers; ordering and dependency rules visible at the boundary | versioned; the PE never depends on a command it has not accepted; one completion per command |
| PE2-IF-EXT | **the architectural external-service contract** | NEW as a contract; today only the stand-in agent's pins exist | requests, data streams, responses; bounded-service and persistence obligations of the external side; what the PE guarantees in return; reset and abort | independent of the stand-in agent's internals (below) |
| PE2-IF-L1 | the L1 port contract and the ownership contract | EXISTING, unchanged: docs/39 (version 2), docs/60 (revision 5) | nothing new; PE-2 is a client | no text is changed; AC-70's amendment is not applied; the lane-level arbitration bounds are not a contract statement yet |
| PE2-IF-ENG | the engine's job and operand interface | EXISTING RTL ports (`rtl/matrix/mx_stream.v`; aix-arch docs/50) | none unless PE2-R-KACC requires a change (section 5) | initiation interval `k + n - 1`; a context may be reloaded while a job that read it still drains |
| PE2-IF-OUT | output and accumulator handoff | PARTLY EXISTING (the fixed result path: converter, result FIFO, writeback into L0, DMA-OUT into the L1) | what is handed over (converted rows or accumulator-domain partial sums), when, in which format, who owns the destination, how K-block partial results are combined; the boundary to a future epilogue engine | no general-purpose epilogue engine in PE-2 |
| PE2-IF-L0C | L0 client port for a future vector unit | EXISTING as a traffic port | traffic and priority requirements only | - |

**The system side: three things kept apart (owner, docs/99 item 3).**

| | what it is | status |
|---|---|---|
| the architectural external-service contract (PE2-IF-EXT) | a specification: what the PE may ask of the outside and what service it may assume, with bounds and persistence | to be written in P4; inputs: the assumptions the stand-in agent's proofs name (X-req, S-take, the external halves of the data moves; docs/92) and the bounded-service form of stage f.3 |
| the stand-in agent used for RTL verification | `rtl/sys/sys_agent.v`, `SARSRR = 1`, shared credits: a VERIFICATION COMPONENT on an L1 port | retained unchanged; not a production system agent; none is developed in PE-2 |
| the configurable external-service model used for performance analysis | a model component (latency, in-flight limit, credits, link width, gating) | exists in Model V2 for the L1 subsystem within V2's domain; its PE-2 form is specified in docs/102 |

OB-8 (the agent / L1 accounting alignment) is NOT ESTABLISHED and is a mandatory integration entry gate (docs/101).

## 5. PE-local K-block execution and the output / accumulator handoff: an OPEN architecture question

Facts, by reading the pinned sources: one engine job has `k <= KMAX` (schema: up to 128); a row of accumulators is owned by a job from its first product
until the row has been drained; at the drain the row passes the converter into the result format; there is no accumulator preload and no second
accumulator bank; operands carry block exponents whose maxima are snapshotted per job. **So today a product with an inner dimension above `KMAX` cannot
be accumulated inside the engine, and the result path hands over converted rows only.** The pinned architecture documents define the engine (aix-arch
docs/50) and the numerical semantics (docs/42) but **define no PE-local accumulation across K-blocks and no accumulator handoff**; persistent K-blocking
was explicitly left out of the last architecture phase. This is reported in section 8 as a GAP requiring review, not as something this brief resolves.

Candidate contracts to be compared in P2 to P4 (none is selected here; each names what it would cost to find out):

| candidate | idea | consequence to be evaluated |
|---|---|---|
| KA-0 | no accumulation: every product fits one job (`k <= KMAX`); larger K is refused at PE2-IF-CMD | the limit of today's engine; whether the workloads of docs/103 need more decides whether PE2-R-07 is "required" at all |
| KA-1 | accumulator-domain carry: consecutive K-block jobs of one output tile keep the accumulator rows, drained once at the end | a change of the engine's ownership and drain control and of block-exponent alignment between K-blocks: a DESIGN CHANGE of existing RTL, whose limitation, required changes and cost must be documented before it is proposed |
| KA-2 | result-domain accumulation: each K-block is drained and converted; partial results are added downstream (in the result path or by read-modify-write in L0) | a new function in the result path (not a general epilogue); numerical result differs from KA-1 (one conversion per K-block); L0 traffic rises |
| KA-3 | handoff: partial results leave the PE under PE2-IF-OUT and are combined outside | the PE stays as it is; "PE-local accumulation" is then NOT provided: allowed only if the owner accepts it as the reading of "where required" |

Whatever is selected, PE2-IF-OUT must state: the unit handed over, its numeric format and rounding points, the completion event, destination ownership
under docs/60, and behaviour under backpressure and abort.

## 6. Scale targets and what the existing parameterization supports

Targets (owner, provisional): 64 x 64 primary; 8 x 8 required reduced-scale integration and verification; 16 x 16 required scalable regression;
32 x 32 analytical and cycle model, RTL optional; 128 x 128 exploratory analytical only.

Assessment BY READING and from EXISTING RECORDS (no run was made; to be confirmed by the baseline reproduction proposed at Gate A, docs/103):

| scale | matrix engine + L0 (existing RTL) | with the L1 subsystem, ownership and the agent | workloads and planner | known limitation |
|---|---|---|---|---|
| 8 x 8 | the RTL default; the unit and protocol benches and the SV reference flow run here | elaborates and synthesizes in the candidate configuration (`subsystem_8x8`, stage f.2); lint clean | **no residency workload for the candidate exists at this scale**: every base of the arena planner is 64 x 64 (the AC-73 limitation) | workload construction, not RTL, by what is known; 8-byte words here against 64-byte words at 64 x 64 |
| 16 x 16 | simulated: 288 matrix runs in stage b | not run | matrix workloads exist; none with the L1 residency plan | as above |
| 32 x 32 | a few workload definitions exist (`s32_*`) | not run | as above | not a regression scale today |
| 64 x 64 | every candidate result of PE-1.5 | 59 integrated validation runs of the candidate, all passing | eight bases in four shapes | the 64 x 64 top did not complete the generic synthesis flow (AC-76) |
| 128 x 128 | **outside the configuration schema** (`R`, `C` at most 64) and never elaborated | - | - | analytical only; an RTL statement would need a schema and width review first |

Reduced-scale performance or formal evidence is NOT taken to hold at 64 x 64: every result states its scale, and the model's domain is stated per scale.
If a reduced-scale configuration turns out to need a design change, its limitation, the required change and its cost are documented before any
implementation is proposed (owner, docs/99 item 6).

## 7. Architecture source revisions (pinned)

| source | revision | used for |
|---|---|---|
| `aix-arch`, branch `main` (READ-ONLY; not modified; the repository's current checkout is another research branch and is not a source) | `279919eb` (2026-12-11) | requirements: docs/31 (performance contract), 33 (partitionable matrix engine), 35 (memory hierarchy), 38 (decision register), 41 and 42 (engine RTL, numerical semantics), 43 (forwarding), 44 (semaphore engine), 46 (integrated PE plan), 50 to 59 (streaming engine, operand delivery, banked L0, write path, DMA residency, result FIFO, vector traffic, concurrent L0 clients, critical-path arbitration) |
| `aix-pe`, PE-1.5 conditional closure | tag `pe1_5-conditional-closure` (`be36f63`); design logic of the candidate `ae2210c`, byte-identical since | the existing RTL, harnesses, planner, models, records; contracts docs/39 (L1 port, version 2) and docs/60 (ownership, revision 5) |
| the candidate configuration | `spec/pe1_5/candidate_configuration.yaml` at that tag | the starting configuration of the L1 subsystem |
| models | V1 `model/cycle/sched.py`, V2 `model/cycle/sched_v2.py`, the analytical models `model/analytical/*.py`, at that tag | references; unchanged |
| the owner's briefs | the PE brief (roadmap, provisional); docs/99 | definition and scope |

## 8. Architecture discrepancies and gaps requiring review

None of these is resolved here. `aix-arch` is not modified.

> ERRATA (added at Gate B; docs/106 section 1): AD-2 below is WRONG in saying the multi-K-block result "is not stated": aix-arch docs/42 states that
> blocks are combined in binary32. It is a DISCREPANCY with the owner's PE-2 requirement, not a gap (docs/110 section 6). And section 6's statement that
> no reduced-scale base exists is wrong: bases at 8 x 8 and 16 x 16 existed; what did not exist was any reduced-scale RUN of the candidate.

| id | finding | kind | needed |
|---|---|---|---|
| AD-1 | **PE-local accumulation across K-blocks is in PE-2's scope (docs/99) and is defined nowhere in the pinned architecture**: no accumulator handoff, no K-block semantics; the last architecture phase excluded K-blocking; the engine drains every job | GAP between the PE-2 definition and the upper-level architecture | the owner's direction on section 5 (which candidates are admissible; whether KA-0 or KA-3 can satisfy "where required"), or an architecture-level statement of the semantics |
| AD-2 | the numerical semantics (aix-arch docs/42) are stated per job; what the result of a multi-K-block product must be (bit-exact to a single long job, or to a defined blockwise sum) is not stated | GAP | a numerical requirement for K-block accumulation before KA-1 and KA-2 can be compared |
| AD-3 | the command interface: the architecture has a semaphore engine and instruction queues validated with the phase-4 engine (aix-arch docs/44, 46); nothing defines the command set of a streaming PE or its completion semantics | GAP | whether PE2-IF-CMD is to be derived from the phase-4 instruction model or defined afresh |
| AD-4 | external service: the architecture documents describe a NoC and memory hierarchy at system level (docs/06, 35); the only executable definition of what the PE may assume of the outside is the stand-in agent's set of proof assumptions | GAP | review of PE2-IF-EXT when it is drafted (P4) against the system-level documents |
| AD-5 | the roadmap of the PE brief places the command processor, queues and dependency management (PE-7) and operand-context optimization with persistent K-blocking (PE-3) in LATER phases; docs/99 puts command acceptance and completion and PE-local K-block accumulation into PE-2 | the owner's newer decision supersedes a provisional roadmap; recorded so that the roadmap document (docs/12) is not read as the scope | none; docs/12 is marked accordingly at Gate A |

## 9. Open questions for Gate A (collected in docs/104)

1. Section 5: which K-block candidates are admissible, and the numerical requirement (AD-1, AD-2).
2. PE2-IF-CMD: derive from the phase-4 instruction model or define afresh (AD-3); the command classes that are in scope.
3. Whether a 128 x 128 analytical point may assume widths beyond the present schema.
4. The inherited obligations whose deadlines are unconfirmed (docs/101 section 3).
5. The simulation plan and budget (docs/103).
