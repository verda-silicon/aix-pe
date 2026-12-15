# 61. PE-1.5d: proposed hardware mechanisms and their verification obligations; the updated formal carry-over plan of stage f

> Status: **PROPOSAL for review stop 2** (docs/56 sections 6 and 8, deliverables 11 and 13). Nothing here is implemented or verified. It belongs
> to the proposed ownership contract (docs/60) and uses the measurements of stage c (docs/59). Cost figures are ESTIMATES from the state a clause
> needs (flip-flop counts by arithmetic, comparators by count); they are not synthesis results and say nothing about area, frequency or power.

## 1. From the results of stage c to mechanisms

Stage c made and checked 2,980 plans of eleven scheduling policies (nine committed before the runs, two added after the first results): every one of them is a list of refills and drains with
dependencies that the system side honours (docs/59). Two findings decide what hardware is worth proposing.

1. **Scheduling needs no new hardware.** Placement, residency, eviction, re-fetch, refill-ahead (prefetch, double buffering) and drain order were
   all expressed as static plans and executed by the RTL of `pe1_4-closure` unchanged: 72 RTL runs of stage c on the revisit workloads at 512 KiB to 2 MiB and 892 RTL runs of stage b with plans of the refill-ahead and drain policies, all with correct L0 and L1 contents.
   A hardware scheduler would duplicate what software does with full knowledge of the workload, and the measured differences between policies
   (docs/59 section 4) are differences of plans, not of hardware.
2. **Nothing in the hardware notices an illegal plan.** The independent checker of stage c has eight rules; each seeded violation of a rule was
   found by the checker and by nothing else (tests/unit/test_pe1_5bc.py). On the hardware the same violations are silent: wrong data in the L0 or
   the L1, found only by a content check after the run.

| rule of the checker (docs/59 section 2) | what goes wrong on the hardware today | the refusal the contract gives (docs/60) |
|---|---|---|
| C2: a transfer reads a range before its refill wrote it, or another refill's range | the DMA-IN reads whatever the banks hold | a read of a WRITING region by a reader port: STATE (PM-3); of another region: BOUNDS or TOKEN |
| C3: a refill overwrites a block a transfer still reads | old and new words mix in the L0 | a write to a SEALED region: STATE (PM-4); the release that must come first: BUSY while a read is outstanding (AQ-4) |
| C4: a drain before its read-out is complete | the system side takes old words | a read of a WRITING region: STATE; the seal comes with the descriptor's completion (AQ-3) |
| C5: a read-out or refill reuses a result's range before its drain | the result is lost | a write without ACQUIRE: OWNER; the ACQUIRE of an overlapping range: OVERLAP (RG-2) |
| C1: a range outside the capacity | refused today by the port guard (RANGE) for requests; a WINDOW beyond the capacity is finding F-1 | CF-2, CF-3: the configuration is rejected |
| C6: a re-fetch without a cause; C7: circular dependencies; C8: the L0 plan | not safety violations of the L1 (waste, a plan that cannot complete, the imported planner's level) | none: these stay with software and its checker |

So the proposal is **enforcement only**: five mechanisms, all on the acceptance path or beside it, none of which schedules, waits or queues.

## 2. Measured demand (stage c)

How many regions would a plan need at one time if every block were a region of its own? From the plans of stage c (the revisit workloads, three
capacities; `operand_regions_max` and `result_regions_max` in `results/pe1_5c/xc23.csv` and `xc6.csv`: blocks the plan has placed in the L1 at one
time, whether or not each is still needed):

| L1 | policy | operand blocks placed at one time (median / largest over the runs) | results placed at one time (median / largest) |
|---|---|---|---|
| 512 KiB | static rings | 45 / 64 | 64 / 128 |
| 512 KiB | reuse-aware (lru), result region fitted | 69 / 189 | 3 / 4 |
| 512 KiB | reuse-aware (lru), result region a quarter | 58 / 129 | 64 / 128 |
| 1 MiB | static rings | 91 / 127 | 120 / 250 |
| 1 MiB | reuse-aware (lru), result region fitted | 137 / 258 | 3 / 4 |
| 2 MiB | static rings | 171 / 256 | 124 / 250 |
| 2 MiB | reuse-aware (lru), result region fitted | 162 / 309 | 3 / 4 |

What this says for the table size:

- **One region per block is not a design point**: 45 to 309 operand regions and up to 250 result regions, against the 2 to 16 entries of the manifest's
  XD1. A table of hundreds of entries with an overlap check over all of them is the cost the "not proposed" list of section 3 refers to.
- **For a STAGING use a small table is enough.** A refill-ahead depth of four blocks loses nothing on a steady interface; on a gated one it costs about
  1 % in stage b (docs/58 section 6) and up to 8 % on the long workloads of stage c (docs/59 section 4, `lru_ahead4` against `lru`), and an eager drain holds two to four results. A plan that bounds itself that way has at most about four
  blocks refilled and not yet read, the blocks being read, and a few results: 8 to 16 regions. The price is the one just named.
- **For a CACHE use (reuse-aware residency with a hundred or more resident blocks) a small table means ARENAS**: a region that holds several blocks
  which are acquired, sealed and released together. Safety per region is the same. What changes is the eviction granularity: an arena is evicted
  whole. The cost of that in fetches and cycles was NOT measured in stage c (the planner evicts single blocks); it is an open item for stage d or f
  (section 4, and the question to the owner in docs/60 section 12, item 6).
- The result side needs few regions under a fitted result region and many under a quarter; stage c showed that the larger result region is what
  bridges gaps of the external interface (docs/59 section 5). A ring of results is one arena with a moving boundary, which the write-once region of
  docs/60 does not express; results would be several regions, each a batch of read-outs drained together. This interaction is also open.

## 3. The mechanisms

For each: the scheduling problem it solves; the hardware state; interface and transaction semantics; software responsibilities; expected
implementation cost (ESTIMATE); safety invariants (docs/60 section "invariants"); resource dependencies and progress assumptions; consequences
of reset, flush and token reuse. `AW` is the width of an L1 word address (15 bits at 2 MiB of 64-byte words), `NP` the number of L1 ports, `R`
the number of table entries, `G` the generation width.

### M1. Validated configuration register (finding F-1)

| | |
|---|---|
| problem it solves | a window beyond the capacity is accepted by the PE's controllers and refused late by the L1 (docs/55, F-1), aborting every outstanding descriptor. Also: three modules each with their own idea of window and capacity |
| hardware state | per port: a PENDING configuration (2 x (AW + 1) bits, the managing right, a "has one" bit) beside the ACTIVE window the port already latches. No new state in the PE's controllers: their window inputs become the active window registers of port 0 |
| interface and semantics | `cfg_valid`, `cfg_wlo`, `cfg_whi`, `cfg_manage` -> `cfg_ok` / `cfg_err` in the same cycle. Valid: `0 <= lo < hi <= CAP` or `lo = hi` (disabled). Invalid: rejected, nothing changes. Activation only at FL-4 (clauses CF-1 to CF-9) |
| software responsibilities | send a valid update before opening a port; treat `cfg_err` as its own error; flush a port to change its window (as today, FL-9) |
| cost (estimate) | about `2 * (AW + 1) + 2` flip-flops per port (34 at AW = 15); two comparators of AW + 1 bits on the configuration path (not on a request path); the port cannot open without a configuration: one more term in the open condition |
| safety invariants | OI-8: the active window of an OPEN port is valid; the controllers and the guard read the same registers. It replaces the environmental assumption E1 of stage a |
| dependencies and progress | none added: an update is answered at once and never waits. A port with no valid configuration stays closed: a statement about that port only |
| reset, flush, reuse | PE reset and port flush: the pending configuration survives (it belongs to the L1 side, like the epoch). L1 reset: pending and active configurations are cleared; every port needs a valid update before it opens again |

### M2. Region table with disjoint ranges

| | |
|---|---|
| problem it solves | a refill or a read-out that reuses a range somebody still needs (rules C3, C5): the hardware has no notion of a range that is in use |
| hardware state | R entries of: `lo`, `hi` (2 x (AW + 1) bits), state (2), generation (G), manager, writer (2 x log2 NP), reader mask (NP) |
| interface and semantics | the region control channel `rc_*` per port: ACQUIRE, SEAL, RELEASE, QUERY, answered in the cycle of acceptance (docs/60 section 5). ACQUIRE compares the new range with every entry that is not FREE (OVERLAP) |
| software responsibilities | choose ranges and entries (the planner already has both: a plan's operations are ranges with lifetimes); acquire before the first write; release after the last reader; keep the tokens |
| cost (estimate) | per entry `2 * (AW + 1) + 2 + G + 2 * log2 NP + NP` flip-flops: 42 at AW = 15, G = 4, NP = 2. R = 16: about 670 flip-flops. The overlap check is 2 x R comparators of AW + 1 bits on the CONTROL channel only; it may take more than one cycle without touching a request path (a variant for stage f) |
| safety invariants | OI-1 (pairwise disjoint, inside CAP), OI-4 (FREE accepts nothing; generations only move forward) |
| dependencies and progress | entries are a resource of software: INUSE is a refusal, nothing waits in hardware (DP-4) |
| reset, flush, reuse | L1 reset: every entry FREE, every generation changed (RS-4). Manager flush: its entries FREE, generations incremented (RS-3). An entry is reusable for another range at once (TK-5) |

### M3. Permission check on the request path

| | |
|---|---|
| problem it solves | an access by the wrong port, in the wrong state, with a stale token or outside the region (rules C2, C3, C4): refused at acceptance instead of executed |
| hardware state | none of its own: it reads the table entry the request's token names |
| interface and semantics | every read request, write request and descriptor carries a token (log2 R + G bits). The port guard looks the entry up BY INDEX (no associative search on the request path) and checks generation, state and port (PM-2, PM-3), and that the request's range is inside the region and inside the active window. Refusal codes OWNER, STATE, TOKEN, BOUNDS; for a PE descriptor the outcome DENIED (RF-3), which ends that descriptor only |
| software responsibilities | present the right token; retry a dependent access after the completion it depends on (RF-2); never rely on a refusal for flow control |
| cost (estimate) | per request channel: an R-to-1 multiplexer of an entry (about 42 bits), two comparators of AW + 1 bits (the window check has two already), one comparator of G bits. Per port two channels. It is ON the acceptance path: its depth is the structural risk of this proposal, and a registered variant (the request checked one cycle before it can be accepted) is listed for stage f beside registered descriptor validation (XF4) |
| safety invariants | OI-2 (one writer), OI-3 (readers only of sealed regions), OI-4 (nothing accepted with an old generation) |
| dependencies and progress | none: the check never lowers `ready` (RF-4) and holds nothing (DP-1) |
| reset, flush, reuse | nothing of its own to reset. After any reset a stale token meets a FREE entry or another generation: STATE or TOKEN |

### M4. Seal by completion (the dependency token)

| | |
|---|---|
| problem it solves | "a consumer must not access an incomplete destination" is a duty of the issuer today (decision D3, clause OR-7): the hardware does not know when a destination is complete (rules C2 and C4 for results) |
| hardware state | per outstanding read-out descriptor: the token and the seal flag, beside the identifier the guard's table already holds (log2 R + G + 1 bits per table place) |
| interface and semantics | the descriptor carries a seal flag. At its completion OK (the acknowledgment: CP1) the link controller seals the region on port 0's control channel, then delivers the outcome with the token. ABORTED or DENIED seals nothing (AQ-3). The system side seals its own refills with SEAL, refused BUSY while a write is outstanding (AQ-2) |
| software responsibilities | give the consumer the token only as part of the outcome OK; treat a region whose writer was aborted as lost (release, acquire again) |
| cost (estimate) | (log2 R + G + 1) bits per place of the read-out guard's table (9 bits at R = 16, G = 4; four places today); one control operation issued by the link controller at completion, which must be accepted before the outcome is delivered: an order between two events of one module, no new handshake between modules |
| safety invariants | OI-5 (SEALED implies every accepted write committed); with OI-3, no read of an incomplete destination by a dependent consumer |
| dependencies and progress | the seal waits for the acknowledgment the descriptor's completion waits for anyway: no new dependency. Progress of the acknowledgment: assumption P1 of DP-3 (the arbiters' wait bounds under their assumptions) |
| reset, flush, reuse | PE reset or link abort before completion: no seal; the region stays WRITING until its manager releases it (RS-2). Identifier reuse is safe as today (ID-2); the token of a new descriptor is a new generation |

### M5. Outstanding counts and quiescent release

| | |
|---|---|
| problem it solves | a range released and reused while a transfer still reads it (rule C3), without any cancellation machinery |
| hardware state | per entry and port: outstanding read requests and outstanding write requests (2 x log2(limit + 1) bits; 6 bits at limits of 4) |
| interface and semantics | incremented at acceptance, decremented at the request's end (last word sent; acknowledgment), cleared for a port by that port's flush. RELEASE is refused BUSY unless all are zero; SEAL unless the write counts are zero. Nothing is ever cancelled by a release (AQ-5) |
| software responsibilities | release after the outcomes of the descriptors that read the region; repeat a RELEASE that was BUSY |
| cost (estimate) | `2 * NP * log2(limit + 1)` flip-flops per entry: 12 at NP = 2, limits 4. R = 16: about 190. Increment and decrement on events the channels already have |
| safety invariants | OI-6, OI-7 (conservation: accepted = completed + live + cancelled by a flush, per entry and port, as the ports' own relation in docs/39) |
| dependencies and progress | RELEASE depends on the end of the region's requests: visible to software, refused and repeatable (DP-2). Under P1 to P3 a repeated RELEASE succeeds |
| reset, flush, reuse | a port's flush clears its counts for every entry (the transactions are cancelled by FL-2). L1 reset clears all |

**Together (estimate):** at R = 16, AW = 15, G = 4, NP = 2: about 670 (M2) + 190 (M5) + 70 (M1) + 40 (M4) flip-flops, under a thousand, against
the 6,233 control and metadata flip-flops of the two-port reference L1 subsystem and the 81 of one port guard today (docs/46 section 1,
SYNTHESIZED records of the closure). At R = 4 about a quarter of that. These are counts by arithmetic, not synthesis results.
The acceptance-path depth of M3 is the open structural question; XD4 measures it.

### Not proposed, and why

| candidate | why not |
|---|---|
| a hardware scheduler (refill-ahead engine, drain engine, eviction in hardware) | stage c shows software plans do it on the existing hardware with correct contents; the hardware lacks the knowledge of the future that the best policies use; it would have to be verified for progress, which no result of this project supports |
| hardware waiting for a dependent consumer (a request held until its region is sealed) | it holds a request slot on a condition another client controls: a new edge in the resource-dependency graph and a candidate deadlock (docs/60 Q4). Refusal with software retry is equivalent in function |
| a table sized for one region per block | the measured demand (section 2) is far above any table worth building; arenas give the same safety per lifetime class |
| per-word valid or owner bits | storage proportional to the L1's depth for a property the region table gives per range |
| dynamic priority or credit sharing | stage e, not authorized; nothing in stage c depends on it |

## 4. Verification obligations of stage d (proposal; replaces nothing in docs/52 until approved)

The rows FD1 to FD7 of docs/52 section 5 stand. The table maps them to the clauses and invariants of docs/60 and adds what the contract
needs beyond them. Budgets are proposed as in stage a (3,600 s per solver check; a stage total for the owner to set).

| row | property (clauses, invariant) | method | target result | seeded bug (class of docs/51 XD5) |
|---|---|---|---|---|
| FD1 | one writer per region and per word (PM-2, RG-2; OI-1, OI-2) | invariant of the table and the two guards; a watched word address | INDUCTIVE | double ownership: ACQUIRE without the overlap check |
| FD2 | a dependent consumer's read of a WRITING region is refused with no bank access, slot or credit (PM-3, RF-1; OI-3) | invariant; cover of the refusal and of the later acceptance | INDUCTIVE, COVERED | permission escalation: the state term dropped from the read check |
| FD3 | SEALED implies every accepted write committed (AQ-2, AQ-3; OI-5), composed with the L1 write channel's inductive invariants of stage a | assume-guarantee: the seal's guard against the channel's "acknowledged implies committed" | INDUCTIVE on both sides | release before completion: seal while a write is outstanding |
| FD4 | nothing accepted after release (AQ-4, AQ-5; OI-4, OI-6) | invariant with the outstanding counts | INDUCTIVE | use after release: RELEASE without the BUSY check |
| FD5 | tokens: a stale generation is refused within the range of TK-3; at wraparound WITHOUT TK-2 a counterexample exists | invariant; an expected counterexample with the holder's duty removed | INDUCTIVE; EXPECTED COUNTEREXAMPLE | token reuse alias: the generation not incremented at release |
| FD6 | resets: RS-1 to RS-6, each with a cover of the event while regions are held; committed words stay; the surviving side continues | invariant per reset domain; covers | INDUCTIVE, COVERED | stale token after reset: generations cleared by the L1 reset |
| FD7 | visibility is not permission (VP-1, VP-2): a committed word of a WRITING region is read by its writer and refused to a reader | directed tests in both harnesses | pass | - |
| FD8 (new) | configuration: OI-8; an invalid update changes nothing (CF-3); a port without a valid configuration does not open (CF-5) | invariant of the configuration registers. The same check as FF8 of stage f; whichever stage builds M1 runs it | INDUCTIVE | activation before the check; clipping instead of an error |
| FD9 (new) | conservation of the outstanding counts across a flush of each port (OI-7) | invariant | INDUCTIVE | a count not cleared by its port's flush |
| FD10 (new) | DENIED ends one descriptor only: no link error, no other descriptor's outcome changed (RF-3) | composed with the link controller; bounded | BOUNDED with covers | completion for the wrong descriptor |
| FD11 (new) | the mechanism off (`OWN = 0`, `CFGV = 0`): the outputs are those of the tag (OI-9) | equivalence by parameter; the closure's records reproduced (XD3) | records identical | - |
| VD1 to VD3 | as docs/52: a reference checker written from docs/60 and its YAML, two harnesses, the mechanism off | simulation | all pass | all seven classes of XD5, in simulation and formally |

What stays outside: global deadlock freedom; the arena granularity software chooses; confidentiality (VP-3).

## 5. Updated formal carry-over plan of stage f (obligations C1 to C7 of docs/56 section 2)

The stage-a results are historical and are not changed. Order of preference of methods, as the owner set it: staged parameter expansion,
watched-address reasoning, data abstraction, compositional proofs; brute-force depth last. Every result is reported per configuration, with
"proved (inductive)", "bounded" and "covered by simulation only" apart (FF11).

| # | obligation | what stage a left | plan | first step and stages | done when | depends on |
|---|---|---|---|---|---|---|
| C1 | DMA-OUT stream order and completion order, inductive (FF5) | bounded from reset to depth 16 (14 with resets); the engine's order was only checked bounded in PE-1.3 | an invariant of `l0_dma_out.v` with its guard in the style of the L1 read channel's: a table of the outstanding descriptors with, per place, words issued and acknowledged, and "the stream offers the words of the oldest place that has words left". The L0 side abstracted to an arbitrary responder that keeps the order of its requests | (1) one outstanding descriptor, length up to 3 words; (2) two and four outstanding; (3) length symbolic up to the address width; each step a result of its own | INDUCTIVE at the largest step reached; the steps not reached NAMED | nothing |
| C2 | assumption A3 discharged soundly (FF6) | A3 (completion order) guaranteed only BOUNDED, so the guard's invariant is inductive only relative to it | A3 becomes the guarantee of C1's invariant. The pairing table's entry changes its class; the boundary assertion in the composed harness stays | after C1 step (2) | the matrix has no bounded guarantee among its module assumptions | C1 |
| C3 | composed DMA-OUT safety from compatible inductive guarantees (FF7) | X1 to X3, D1 to D5 bounded | assume-guarantee over engine (C1), guard (inductive relative to A3: now discharged), link controller, L1 write channel (inductive, stage a). A watched word address; payload reduced to the watched word and a tag | compose two modules at a time, engine with guard first | INDUCTIVE for the composition, or BOUNDED with the module whose guarantee stayed bounded named | C1, C2 |
| C4 | finding F-1 resolved and verified; E1 discharged (FF8) | E1 an environmental assumption of every composed check | needs the RTL of mechanism M1 (configuration clauses CF-1 to CF-9), which is NOT authorized yet. Then: OI-8 as an invariant of the configuration registers; the composed checks of stage a run again with E1 removed and OI-8 asserted in its place | (1) the register alone; (2) the port guard with it; (3) the stage-a path checks without E1 | OI-8 INDUCTIVE; the path checks at their stage-a class without E1; the two seeded bugs refuted | the owner's approval of CF-1 to CF-9 and of where M1 is built (stage d or f) |
| C5 | response-pipeline and round-trip invariants at read latency 4 (FF1 to FF4) | proved at latency 1 and 2 | the invariants of stage a are already written over `RLAT`; latency 4 needs the bank's two extra stages (AC-74, RTL of stage f) and the reservation window sized for it | (1) the pipeline invariant P1 to P5 at latency 4; (2) the read half; (3) the full round trip | INDUCTIVE (pipeline, read half); the round trip INDUCTIVE or the first invariant that fails named | read latency 4 in `l1_bank.v` (stage f) |
| C6 | parameter sensitivity of the round-trip invariants (FF9) | one small configuration: 2 banks of 2 one-byte words, 2 lanes, 2 outstanding, requests of at most 3 words | one parameter raised at a time from that point: banks 2, 4, 8; bank depth 2, 4, 16; lanes 2, 4; outstanding 2, 4; request length 3, 8; word width 1, 2, 8 bytes. The size bounds that made induction tractable in stage a are parameters of the harness | a grid of single-parameter steps, each with the 3,600 s budget; no step is repeated after a timeout | a table: per point INDUCTIVE, or TIMEOUT / NOT ESTABLISHED, named. No claim beyond the points proved | nothing |
| C7 | partial words and byte masks in the composed paths (FF10) | whole words only | the watched WORD becomes a watched BYTE with a symbolic mask granule: a partial last word commits exactly its valid bytes (PW-2) and the read returns the bytes beyond them as zero (L1-ZERO); in the DMA-IN direction the L0 bytes outside the transfer are preserved (PW-3) | (1) the L1 write channel and bank; (2) the round trip; (3) the composed DMA-OUT path | INDUCTIVE per step or the class reached, named | C3 for step (3) |

- Budgets (proposal, for the owner): 3,600 s per solver check as in stage a; a stage total to be set with stage f's authorization. A timeout is
  an unresolved obligation; a check is not restarted to get round its budget.
- No global deadlock-freedom claim. A progress statement, if any is made, names its service and backpressure assumptions (P1 to P3 of docs/60).
- The coverage statement FF11 is the table of section 5 with results in place of plans.
