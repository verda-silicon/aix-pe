# 42. PE-1.4 closure: parameter safety, source release, forward progress (reviews of package M4)

> Status: REVIEW of the closure (docs/37, package M4), covering three things the original plan asks for by analysis and not only by
> test: section 3.3 (parameter safety), section 3.4 (source release semantics) and section 13.9 (cross-module forward progress).
> Evidence labels as in docs/35: READ (the RTL, with file and line), PROVED (a formal check, with its kind), MEASURED (a result file),
> ANALYSIS (reasoning; not a result). Nothing here freezes anything.

## 1. Parameter safety (plan section 3.3)

Every counter and every piece of modular arithmetic of the DMA engines and of the L1 that could run over was read against the largest
value its parameters allow. "Refused" means: a build with the unsupported value fails at elaboration, and `tools/gen_params.py`
refuses the configuration file.

| Module | Counter or arithmetic | Width | Largest value it must hold | Verdict | Action in the closure |
|---|---|---|---|---|---|
| `l0_dma_out` (PE-1.3) | `fl[l]`: reads granted on a lane whose word has not arrived (ordered issue) - **the counter the plan names** | 3 bits, fixed | the L0 read latency: one grant per lane and cycle, each answered after the latency | safe for the legal latencies 1, 2, 4; **not derived from a parameter**: the engine has no latency parameter | the top refuses `DMAO` with `L0RLAT > 7` (`rtl/matrix_subsystem_top.sv`) |
| `l0_dma_out` | `hd = sent - ce[cr]`, whose sign decides "all words of the oldest descriptor have left"; positions modulo 2^SW, SW = LW + 4 | 20 bits | the words of the **later** started descriptors that have left while the oldest waits for its acknowledgment: up to (CQ - 1) descriptors of 65,535 words | **FINDING.** Right only while (CQ - 1) * 65,535 < 2^19, that is CQ at most 9. The schema allowed `DOCQ` up to 16. With more than 9 started descriptors of nearly full length and a slow acknowledgment the sign flips, the acknowledgment is ignored and the descriptor never completes. No configuration of the record uses `DOCQ` above 4, and with the RTL L1 the oldest acknowledgment cannot be that late | `l0_dma_out` and `gen_params` now refuse `CQ > 9`. No behaviour of a legal configuration changes |
| `l0_dma_out` | queue and table pointers `qr, qw, cr, cwp`, counts `qc, cc` | from `DQ`, `CQ` | their parameters | derived | none |
| `l0_dma_out` | `sc[l]`, `ac`, reorder pointers | from `DP`, `ORW` | their parameters | derived; proved (PE-1.3 invariants) | none |
| `l0_dma` (imported) | `left`, `qc`, lane index `kof` | `LW`, from `DQ`, 32 | 65,535 words; `DQ` | derived | none (the file is not edited) |
| `l0_ingress_lanes` (PE-1.2) | per-lane counts and indices | from `QW`, `NL` | their parameters | derived; proved (PE-1.2 / PE-1.3 lane invariants) | none |
| `l1_wr` (PE-1.4) | `exw`: words the accepted write requests still expect | 21 bits, fixed | `WQ` requests of 65,535 words | **FINDING.** Holds 32 such requests; the module accepted `WQ` up to 128. The schema limits `L1WQ` to 16, so no legal configuration was affected | `l1_wr` now refuses `WQ > 32` |
| `l1_wr` | `wc`, `q_rem`, `d_off`, FIFO pointers | 8; 17; 16; from `WF` | `WQ`; 65,535; 65,535 | derived or sufficient; proved (`wr_invariant`, inductive) | none |
| `l1_rd` (PE-1.4) | stream positions `c_s, hs, l_seq` modulo 4 RB | TGW + 2 | differences up to RB | sufficient; proved (`rd_invariant`, inductive: the position of a request relative to the oldest word, kept as a number by the proof, agrees with the modular one) | none |
| `l1_rd` | `l_w` (17 bits), `rc` (8 bits) | | 65,535 + lanes; `RQ` at most 128 | sufficient; refused beyond; proved | none |
| `l1_guard` (closure) | drain counter `dr` (2 bits); identifier table; epoch | | `RLAT` at most 2 (refused beyond); `WQ`; wraps by design | derived; proved (`guard_invariant`, inductive). The epoch wraps and is meant to (docs/39 section 2.2) | none |
| `l0_dma_in` (closure) | table pointers and counts; `o_owed` (24 bits); `left`; `kof` | | `DQ` descriptors of 65,535 words | `o_owed` holds 256; the module refuses `DQ > 64`. Proved (`dma_in_invariant`, inductive, including the conservation of `o_owed`) | written so |
| `l0_dma_out_guard` (closure) | table pointers and counts | from `NT` | `DODQ + DOCQ` | derived; proved (`dma_out_guard_invariant`, inductive) | written so |
| `dma_link` (closure) | `o_aborts` | 8 bits | - | saturates at 255 (observation only) | written so |
| request and descriptor fields | `words` (16 bits), L1 byte address (32 bits) | | 65,535 words; 4 GiB | the range check is in 33 bits on the whole address (clause VA-4); PROVED in the guard's invariant, and a run whose end does not fit in 32 bits is in the unit, protocol and formal sets | - |

Boundary tests added (MEASURED, `results/pe1_4_closure/`): read and write requests of 65,535 words on an L1 of 65,536 words
(`requests_of_65535_words`); sixteen requests outstanding in both directions (`sixteen_requests_outstanding_in_both_directions`); one
descriptor of each direction over the whole L0 (`the_whole_l0_in_one_descriptor`); tables full with the outcomes not taken
(`outcomes_under_back_pressure`); pointer wraparound in every run longer than a queue. The two findings above are in parameter ranges
no test reached: they were found by reading, which is what the plan's section asks for.

## 2. Source release (plan section 3.4)

The five events stay distinct, as the plan requires, and the closed path reports them on different signals:

| Event | Signal | When |
|---|---|---|
| L0 source release | `osr_valid`, `osr_id` | the cycle of the descriptor's last L0 read grant |
| link transfer | `eg_take` | a word leaves on the egress link |
| L1 destination commit | the bank write (observed as `cm` in the protocol log) | a write lane is granted by its L1 bank |
| descriptor completion | `od_done`; outcome `oc_*` with status OK | the acknowledgment of the last commit reaches the engine |
| consumer dependency release | the issuer's, on the outcome | never before completion (docs/39 clause OR-4) |

**Is release at the last read grant compatible with what the memory captures?** READ `rtl/memory/l0_bank.v:21-24` and
`rtl/memory/l0_banked_rx.v:126-136`: a granted read is registered from the array at the clock edge of its grant
(`if (re) q1 <= mem[a]`); a read latency of 2 or 4 is one or three more register stages behind that. A write of the same word that is
granted in any later cycle cannot change what was registered. So in this repository's memory the word is captured **at the grant, at
every read latency**, and "the region may be written from the next cycle on" (rule MO6) is right. The same holds for the L1 bank
(`rtl/l1/l1_bank.v`).

| Check | Result |
|---|---|
| PROVED, bounded (new: `dma_out_source_release_ordered`, `_tagged`; PE-1.3 had no property on the release) | the source is released only in a cycle with a read grant, exactly when the grants since the descriptor started reach its length, once, with its identifier |
| MEASURED, every protocol run of the closed path | the reference checker requires every `osr` in the cycle of the descriptor's last `ord`, and completion after it |
| Seeded bug 13 (`dma_out_source_released_before_the_last_grant`) | detected in simulation (scenario `regions_of_one_bank`, where lanes wait for their bank) and formally |
| The harness of the workloads | reports any L0 write into a region between a descriptor's acceptance and its release ("written while a read-out descriptor reads it"); zero in every run |

**What does not follow.** A compiled macro whose array is read in a later pipeline stage than the request (a registered address,
for instance) would capture the word one or more cycles after the grant, and a write granted in between would be read. The release
would then have to be delayed by that many cycles. Nothing in this repository says which kind the target macro is; this is one of the
questions of the macro feasibility report (docs/37, E5). The release is one line of `l0_dma_out` and a parameter would do; none was
added, because no evidence asks for it yet.

## 3. Forward progress across the modules (plan section 13.9)

### 3.1 The resource-dependency graph

An arrow reads "waits for". Every resource is listed with the event that frees it (docs/39 section 4.3).

```text
 direction 0 (into L0)                                             direction 1 (out of L0)
 DMA-IN table entry  --> the issuer takes the outcome              guard table entry --> the issuer takes the outcome
 DMA-IN issue slot   --> last L0 write grant of the descriptor     engine CQ slot    --> the acknowledgment of the last commit
 L0 write grant      --> the L0 write arbiter (levels and a bound) L1 write lane     --> the L1 bank arbiter
 write lane          --> a word in the ingress buffer              receive FIFO place--> a write lane
 ingress buffer word --> the read stream of L1 port 0              egress word       --> a place in the receive FIFO and an accepted request
 read stream word    --> its response in the reorder store         response store    --> the egress link taking words
 reorder store place --> the stream being taken (the ingress       L0 read lane      --> the L0 read arbiter (R1 or R3: a bound)
                         buffer having room)                       L0 read grant     --> a reserved slot of the response store
 L1 read lane        --> the L1 bank arbiter
 L1 read request     --> a place in RQ: the last word of an older request being taken
```

Shared between the two directions, and with other clients:

| Shared resource | Who shares it | How it is granted | Can one holder block another for ever? |
|---|---|---|---|
| an L1 bank | the read and the write channel of every port | 1R1W: reads among reads, writes among writes; 1RW: all channels together. Policy R0 to R3 | **R1, R3: no** - a waiting channel is granted within clients - 1 or bound + clients - 1 cycles (PROVED, inductive, at 2, 4 and 6 channels), because the bank serves somebody whenever somebody asks and a lane holds its request. **R0, R2: yes** for some channels: the expected counterexamples of docs/32 |
| an L0 bank, read side | the matrix readers, the vector client, the read-out engine | the L0 read arbiter (PE-1.3) | R1, R3: no (PROVED there); R0, R2: yes for some |
| an L0 bank, write side | the result writer, DMA-IN, the vector client, the external writer | the L0 write arbiter with levels and a bound | no, under its bound (phase 5.2.4e.1, PE-1.1) |
| the L1's response pipeline | nobody waits on it | a response always has its reserved place | no (PROVED: `rd_invariant`) |

### 3.2 Circular waits

ANALYSIS, from the graph and the RTL.

1. **Inside the L1 there is no cycle.** A bank is never back-pressured: a read is asked only with a place reserved, a write lane
   waits only for the arbiter. A channel holds a bank for one cycle. So the only waits inside the L1 are for the arbiter (bounded under
   R1 and R3) and for the client (the stream being taken, words being offered).
2. **A client that stops does not hold a bank.** A read channel whose consumer takes nothing stops asking when its reorder store is
   full of untaken words (the window rule); a write channel whose producer offers nothing has empty lanes. Either way it asks for no
   bank. MEASURED: the unit test `consumer_stalls_500_cycles`, and the protocol scenarios with the outcomes not taken. So **a blocked
   external endpoint cannot prevent DMA-IN or DMA-OUT progress through the L1's resources**; it can only take its share of the bank
   grants while it is active, and that share is bounded under R1 and R3. Under R2 on single-port banks a continuous external read
   stream is before the PE's writes in the fixed order: the PE's writes can starve. That is the policy, documented as a
   counterexample, not a defect of the implementation.
3. **Direction 0 and direction 1 share no hardware resource except bank arbitration.** Their tables, queues, stores and lanes are
   separate. With 1R1W banks at both levels they do not even meet in an arbiter (L1: reads against reads, writes against writes; L0:
   DMA-IN writes, DMA-OUT reads).
4. **A blocked DMA-OUT can hold up DMA-IN only through the schedule.** If the egress stream stops (the L1 port closed, or the PE's
   write channel starved under an unfair policy), the read-out engine stops asking for L0 reads when its response store is full, its
   descriptor's source is not released, and a tile whose result rows lie in that region is held by the issuer; the operand slot that
   tile occupies is then not offered for a new transfer. No DMA-IN hardware resource is held: a descriptor for another region would go
   through. Whether this closes into a cycle depends on how the issuer assigns L0 regions, which is the schedule's (the harness
   reports a tile that waits for a read-out; `tile_wait_for_read_out_cycles` in the result files).
5. **The outcome channels.** A table that is full of finished descriptors whose outcomes the issuer does not take accepts no new
   descriptor; the descriptors already issued finish. MEASURED: `outcomes_under_back_pressure`, `pe_reset_while_outcomes_are_not_taken`.
   An issuer that never takes outcomes stops its own direction and nothing else.
6. **The flush handshake** completes without any service from the client, the other ports or the arbiters: PROVED, bounded
   (`link_progress_*`: RLAT + 5 cycles after the last reset or link error), and its safety by induction (`link_safety_*`).

### 3.3 What is assumed, and what is not claimed

| Assumption | Where it is used |
|---|---|
| the bank arbitration policy is R1 or R3 | every "bounded" statement above about bank grants |
| the client of a read stream eventually takes offered words; the client of a write stream eventually offers the words of its accepted requests | progress of that client's own requests only |
| the issuer eventually takes outcomes | progress of that direction only |
| resets are synchronous to the clock (docs/39 clause RS-0) | the handshake proofs |
| the schedule does not make a read-out wait for a tile that waits for that read-out | everything at the level of tiles |

**Not claimed:** global deadlock freedom; a latency bound for a descriptor (an arbitration bound is a bound for one bank access, not
for a transfer; docs/39 section 9); progress when the external endpoint is permanently blocked **and** the policy is R0 or R2; any
liveness proof beyond the bounded progress of the handshake and the inductive wait bounds of the arbiters. Forward progress of the
channels is argued from two proved facts (a response always has a place; a word is taken only if it can be held) and is observed in
every simulation, including the adversarial ones named above. No ranking-function proof was attempted.
