# 23. PE-1.3 experiment plan: bidirectional DMA and L0 read arbitration

> Status: executed in PE-1.3. Results: docs/24 to docs/28, `results/pe1_3/`. Where the implementation differs from the plan below is listed in
> docs/28 ("differences from the plan"). The text below is the plan as written before any implementation. Nothing here freezes a
> microarchitecture, an arbitration policy or a buffer capacity.

## Source

| Item | Value |
|---|---|
| Repository, branch | `verda-silicon/aix-pe`, `main` |
| Starting commit | `f5c925f90a55b2917434f6d7b28d44fff5641666` (PE-1.2 complete; CI run 48737092771 green) |
| Baseline tag | `pe1_2-baseline` (created for this phase; `pe0-baseline` and `pe1_1-baseline` are unchanged) |
| Authoritative documents | docs/14 to docs/19, docs/21, docs/22, `results/pe1_2/analysis.md` |
| Brief | `AIX_v2_pe_1p3.md` (kept outside the repository) |

## Scope

In scope: an L0-to-L1 DMA read-out engine in RTL, an extended L0 read interconnect with four arbitration policies, the integration of
both DMA directions, a behavioural L1 memory model, the design-space exploration of the new parts, and their verification.

Out of scope, and not started: a physical L1 subsystem, a NoC, the command processor, a programmable vector unit, PE-1.4, PE-2. No
recursive or automated optimisation: every experiment list below is fixed before it is run.

Rules inherited from the earlier phases: imported RTL and benches are not edited (provenance check); historical results, configuration
names and defaults are not changed; the tables of the documents are generated from result files; bounded and inductive formal results
are reported apart.

## PE-1.3a: ingress architecture closure

- A decision record (docs/24) recommends candidate C (banked circular) as the working production candidate, A as the golden reference,
  D as the alternative. A separately named configuration `config/pe13_candidate.yaml`: 64 x 64 BF16, eight banks of 512 words of 64
  bytes (256 KiB), C with four lanes of four words (1 KiB), a link port of four words with a runtime width of one, two or four words
  (64 / 128 / 256 B/cycle), W3. No historical default changes.
- Validation of lane counts, port widths, capacities and pointer widths: in `tools/gen_params.py` for every configuration, and at
  elaboration inside the lane modules (a generate block that fails the build), so that an illegal instance cannot be built by a path
  that does not go through the configuration files.
- A sequential equivalence miter of A against C at equal capacity (`formal/equiv/ingress_miter.sv`): the same symbolic legal input and
  the same symbolic consumption into both; compared every cycle: accepted words, presented words, free space, level, the presented
  data, and the state after reset. Bounded check first; then an inductive attempt with the lane invariants of PE-1.2 and an abstract
  queue mapping (entry k of A's array at `rp + k` equals entry `(rl + k) mod NL` lane, depth index of C). If induction fails, the
  document says for which property and why.
- C's storage stays register based with an asynchronous read; nothing is claimed about synchronous SRAM macros.

## PE-1.3b: DMA read-out engine

One new module, `rtl/dma/l0_dma_out.v`, a read client of the L0 interconnect:

```text
 descriptor --> queue --> lane registers --> L0 read lanes --> response store --> [egress FIFO, candidate C] --> egress link --> L1
 (L0 region,            (a slot is reserved   (grant per bank)   (in stream order      (optional)               (count / take)
  L1 address, id)        for every request)                       at its output)
        +--> L1 write request (address, bytes, id)                 L1 commit acknowledgment (id) --> completion (id), in order
```

Two issue organisations behind the same ports (parameter, both built and measured):

| | Ordered issue (O) | Tagged issue (T) |
|---|---|---|
| Lane of stream word n | fixed: n mod lanes | any free lane |
| Response identification | the lane; a lane's responses return in the order of its grants (equal bank latency, as `l0_banked` documents) | a tag: the slot of the reorder buffer reserved at issue |
| Response store | one circular lane store per read lane (candidate C's lanes with a per-lane write), read round robin | a reorder buffer with a valid bit per slot, drained in order |
| Reservation | per lane: stored + reserved <= lane depth | reserved slots (allocated, not yet valid) + valid slots <= buffer size |
| What a blocked bank stalls | the word's lane; the lanes behind it for one round | the word's lane only, until the reorder buffer is full |

Neither assumes that responses of different lanes return in stream order. A read is requested only for a word that holds a reserved
slot, so a response always has a place; the engine never backpressures the memory. Responses the engine did not ask for (a lane with
nothing in flight, a tag that is not reserved) are dropped and counted, which is also the defence against responses that survive a
reset. Candidate C, unmodified, is evaluated as the ordered egress FIFO behind either store; the store, the tags and the lane registers
are charged separately in synthesis.

## PE-1.3c: L0 read arbitration

`l0_banked` is imported and is not edited. A new interconnect `rtl/memory/l0_banked_rx.v` keeps its write side verbatim and replaces
the read / read choice per bank by an instance of a new `rtl/memory/l0_rarb.v`; it also carries a third read client with its own lane
count and read latencies of 1, 2 and 4 cycles. The top selects it with a new optional parameter (default: the unchanged `l0_banked`).

| Policy | Rule per bank |
|---|---|
| R0 | the existing policy with a third client: a pointer bit reverses the client order after a contended grant |
| R1 | round robin over the clients |
| R2 | static priority: matrix readers, vector client, DMA read-out |
| R3 | runtime priority levels (matrix, critical vector, DMA read-out, independent vector) with a bound: a client that has waited for `L0RBND` cycles is served first, the oldest first (the rule of `l0_warb`, which is reused) |

Checks: R0 and R2 on the new interconnect must be cycle-identical to `l0_banked` with `L0RARB` 0 and 1 on the historical two-client
workloads (this validates the copy). Formal: one-hot grant to a requester only; bounded waiting under the stated assumptions (the bank
reads in every cycle in which somebody asks; a request persists until granted), for each policy, bounded and inductive apart. A policy
for which the bound does not hold gets its counterexample reported, not hidden. No global deadlock-freedom claim.

Wait classes, counted apart per client and cycle: arbitration wait (asked, another client was granted), bank conflict within the client
(two of its lanes named one bank), credit wait (a word could not be issued for lack of a reserved slot), downstream backpressure (words
presented to the link and not taken).

## PE-1.3d: bidirectional integration and contract version 2

Interface questions and the starting answers (final text: docs/25, `spec/*.yaml` version 2; version 1 stays valid and is what a
configuration without the read-out engine implements):

| Question | Answer to be implemented |
|---|---|
| Direction, memory spaces | version 2 makes `transfer_direction` 0 (into L0) and 1 (out of L0) legal; the direction selects the engine's descriptor port (`dt_*` unchanged for 0, `ot_*` new for 1). Spaces: link / L1 as source for 0, L1 as destination for 1 |
| Addresses | L0: logical word in a bank region (as version 1). L1: byte address, a multiple of the L0 word size |
| Regions | source region of a read-out: `ot_base`, `ot_glg`, `ot_g0`, with the same mapping as a destination region |
| Length, alignment | whole L0 words plus the number of valid bytes of the last word (0 = all). Start addresses are word aligned in both spaces |
| Partial final word | out of L0: the L1 model commits the valid bytes only. Into L0: the last word is written whole, padded with zero (as version 1) |
| Identity | `descriptor_id` (8 bits) is carried by the read-out engine, the L1 write request, the commit acknowledgment and the completion |
| Completion order | in order within a direction (CP3 per direction), independent across directions; two completion channels |
| Dependency release | by completion only (MO5). A read-out additionally reports `source released` when its last read was granted: from the next cycle on its L0 region may be overwritten; nothing may be released towards consumers of the destination by it |
| Errors | a read-out descriptor with zero length or an illegal region completes in order with an error flag and moves no data; an acknowledgment that does not match the oldest uncommitted descriptor is ignored and counted. The unchanged ingress engine still has no error signal (limitation, kept) |
| Reset | everything in flight is dropped; the L0 response valid bits are reset with the interconnect; an epoch number travels with the L1 write request and its acknowledgment, and an acknowledgment of another epoch is ignored |

Events of a read-out descriptor, each observable and logged apart: acceptance, read grants, response arrivals, egress acceptance, link
transfer, destination commit (in the L1 model), completion (the acknowledgment of the last commit reached the engine), dependency
release. Completion is therefore later than the last commit by the acknowledgment latency; CP1 is restated for version 2 as "never
before the last destination commit, and exactly when its acknowledgment arrives"; the latency is measured and reported.

## Behavioural L1 model

`sim/models/l1_model.sv`, one behavioural SystemVerilog module used by both harnesses (so its decisions cannot differ between them),
labelled as a model in the file, in the documents and in every result table. Byte-addressed storage with a backdoor; a read channel
(request with address and length; words after a latency; link width; burst windows with held offers; credits with a return latency;
outstanding-request limit); a write channel (write request; words taken at the link width under deterministic or seeded backpressure;
a bounded receive FIFO apart from the outstanding-request limit; commit after a latency; acknowledgment); independent or shared
bandwidth of the two directions. All of it runtime configuration, explicit generator state, no simulator random function.

## PE-1.3e: experiments

Staged; no Cartesian product. Each stage's list is written to `results/pe1_3/manifest.json` before it runs.

| Stage | Vehicle | What varies | Size (planned upper bound) |
|---|---|---|---|
| S0 unit | `l0_dma_out` + interconnect + L1 model against a cycle model in Python | issue organisation, lanes, capacities, latencies, policies, seeds | 400 runs, RTL = model required |
| S1 screening | the validated cycle model with synthetic matrix and vector read traffic | policy R0 to R3, aging 4 / 8 / 16 / 32, read latency 1 / 2 / 4, read-out width 1 / 2 / 4 words, response capacity 4 to 64 words, egress FIFO 0 / 8 / 16 / 32 / 64 words, L1 latency 1 to 32, issue O / T, shared / independent bandwidth | one factor or one pair at a time around a centre point; at most 3,000 points |
| S2 reduced RTL | full workloads at 8 x 8 and 16 x 16 in the C++ harness, four and eight banks | the candidates that survive S1 (at most 12 hardware points) on the fifteen workload classes | at most 600 runs |
| S3 target RTL | 64 x 64, 64-byte words, the production-candidate configuration | at most four hardware points on a subset of the workload classes | at most 60 runs |
| Held out | workloads generated from seeds not used in S1 to S3, run once on the recommended point and on the reference policy | - | at most 40 runs |

Identical workload data, seeds, availability schedules and downstream service for every candidate of a comparison; each candidate's
own backpressure decides its acceptance timeline (as in PE-1.2).

Workload classes (the brief's fifteen): DMA-in only; DMA-out only; both; matrix + in; matrix + out; matrix + both; matrix + vector +
both; result export after tile commit; double-buffered GEMM with load / compute / store overlap; adversarial bank conflicts; short and
long descriptors; partial final beats and words; sustained destination backpressure; reset during transfers; dependency chains.

Measurements: the brief's list (section 10) as counters of the C++ harness and of the L1 model, raw CSV, JSON summaries, Perfetto
timelines and FST waveforms for six named situations.

## Synthesis

Generic synthesis (Yosys, no technology) of each new module, of C + DMA-in, of the bidirectional DMA and of the L0 subsystem at
practical sizes; payload bits apart from control bits; GE with and without payload storage; multiplexer costs; longest paths by port
group, across module boundaries; scaling with lanes and capacities. A registered boundary is evaluated only where a measured depth
suggests one, and then with its cycle and storage cost. No statement about N4 area, frequency or power.

## Verification

Both harness families are extended: the C++ workload harness (matrix workloads; the imported SV subsystem bench cannot be edited, which
is stated wherever a result depends on it) and a new protocol-level pair, C++ and SystemVerilog, that replays the same stimulus on the
same top including the L1 model and must give identical logs. A reference checker in Python applies contract version 2 to the logs and
compares complete L0 and L1 images with an independent functional reference. Formal: reservation and occupancy invariants (inductive
attempt), order and exactly-once completion (bounded), arbiter properties, the A / C miter. Ten seeded bug classes of the brief, each
detected by a named check. Historical PE-0, PE-1.1 and PE-1.2 suites re-run unchanged.

## Acceptance criteria

The seventeen criteria of the brief (section 13), evaluated one by one in `results/pe1_3/summary.json`; an unmet criterion is an open
item and the phase is then not reported as passed.

## Checkpoints

1. This plan, the decision record, the candidate configuration (commit).
2. RTL of the read-out engine, the arbiter and the interconnect; cycle model; unit bench RTL = model (commit).
3. L1 model, top integration, harness and workloads; protocol pair (commit).
4. Experiments S1 to S3, formal, synthesis, regression, report and documents (commit, push, CI).
5. The CI result of the implementation commit recorded (commit, push). Stop.
