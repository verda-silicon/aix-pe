# 61. PE-1.5d: proposed hardware mechanisms and their verification obligations; budgets; the formal carry-over plan of stage f (revision 2)

> Status: **PROPOSAL, revision 2, for the contract-delta review** (docs/63). Revision 1 is in the history at `3c01dcb`; section 0 lists what
> changed. Nothing here is implemented or verified, and no ownership RTL is written before the review. It belongs to the amended ownership contract
> (docs/60 revision 2) and uses the measurements of stage c (docs/59) and of the arena feasibility study (docs/64). Cost figures are ESTIMATES from the state a clause
> needs (flip-flop counts by arithmetic, comparators by count); they are not synthesis results and say nothing about area, frequency or power.

## 0. What changed against revision 1 (docs/63)

| instruction | change here |
|---|---|
| Q3, 6.4 | M2 and M5: the state RETIRING; RELEASE retires and cancels nothing; the range stays protected until no old request can commit; the dependencies the counts create are stated (docs/60 section 13) |
| Q6, section 7 | arenas as the granularity; the table sizes are judged by docs/64 (section 2 below) |
| Q7 | M1 is built in stage d; FD8 and the C4 / FF8 checks run with it (sections 4 and 5) |
| 6.1 | new M6: descriptor authorization, with the conflict to decide (docs/60 section 7.4) |
| 6.2 | M4: no seal while another authorized writer is outstanding; the outcome says whether it sealed; SEALED is not initialized; new M7: one control operation per cycle and the same-cycle rules |
| 6.3 | M2: generations are zero after power-on and after an L1 reset; what the generation check does not prevent is stated |
| section 10 | ten further verification obligations FD12 to FD21 with seeded bugs; a proposed stage-d budget (section 4) |
| sections 8, 9 | the amendments to the stage-f and stage-e manifests with proposed budgets (section 6) |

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

So the proposal is **enforcement only**: seven mechanisms (five of revision 1, amended, and two that the owner's corrections need), all on the acceptance path or beside it, none of which schedules, waits or queues.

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

**After the arena feasibility study (docs/64; MODEL, exploratory).** With arenas instead of blocks: 8 table entries keep static scheduling, the
performance reference, within the 2 % target on all three interfaces when software sizes the arenas (4 entries on steady interfaces); 2 entries do
not. Reuse-aware residency is limited materially: 16 entries keep it near the target only at 512 KiB on steady interfaces; at 1 MiB and 2 MiB it
loses 7 % and 16 %, and 29 % to 34 % on the gated interface at every capacity. A sealed-up-to mark per arena would recover part of that at one address
register per entry, but changes the contract and is not adopted. Proposed working configuration for stage d: 8 entries, arenas used for staging;
reuse-aware residency under ownership left open (docs/64 section 6).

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
| hardware state | R entries of: `lo`, `hi` (2 x (AW + 1) bits), state (2 bits: FREE, WRITING, SEALED, RETIRING), generation (G), manager, writer (2 x log2 NP), reader mask (NP). An entry is an ARENA: a range for several blocks with one lifetime (docs/64) |
| interface and semantics | the region control channel `rc_*` per port: ACQUIRE, SEAL, RELEASE, QUERY, answered in the cycle of acceptance (docs/60 section 5). ACQUIRE compares the new range with every WRITING, SEALED and RETIRING entry (OVERLAP). RELEASE moves the entry to RETIRING at once; it becomes FREE by itself when M5 says nothing of it is outstanding |
| software responsibilities | choose ranges and entries (the planner already has both: a plan's operations are ranges with lifetimes); acquire before the first write; release after the last reader; keep the tokens |
| cost (estimate) | per entry `2 * (AW + 1) + 2 + G + 2 * log2 NP + NP` flip-flops: 42 at AW = 15, G = 4, NP = 2. R = 16: about 670 flip-flops. The overlap check is 2 x R comparators of AW + 1 bits on the CONTROL channel only; it may take more than one cycle without touching a request path (a variant for stage f) |
| safety invariants | OI-1 (WRITING, SEALED and RETIRING ranges pairwise disjoint, inside CAP), OI-4 (FREE and RETIRING accept nothing), OI-6 (no reuse of a range while a request of its old generation is outstanding) |
| dependencies and progress | entries are a resource of software: INUSE is a refusal, nothing waits in hardware (DP-4) |
| reset, flush, reuse | L1 reset and power-on: every entry FREE, every generation ZERO: no register with an unspecified value (RS-4, RS-7). Manager flush or reset: its WRITING and SEALED entries become RETIRING (RS-3). An entry is reusable when it is FREE. The generation check detects a stale token only within `2^G` releases and not across an L1 reset (TK-3): the property that matters, no old request in a reused range, is OI-6 and does not depend on tokens |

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
| interface and semantics | the descriptor carries a seal flag. At its completion OK (the acknowledgment: CP1) the region is sealed if and only if that completion leaves it with no outstanding write request (another authorized writer descriptor may still be writing an arena); the outcome carries the token and a `sealed` bit. ABORTED or DENIED seals nothing (AQ-3). SEALED means the accepted writes are committed, NOT that every word of the arena was initialized: that is software's (CC-1). The system side seals its own refills with SEAL, refused BUSY while a write is outstanding (AQ-2) |
| software responsibilities | give the consumer the token only as part of the outcome OK; treat a region whose writer was aborted as lost (release, acquire again) |
| cost (estimate) | (log2 R + G + 1) bits per place of the read-out guard's table (9 bits at R = 16, G = 4; four places today); one control operation issued by the link controller at completion, which must be accepted before the outcome is delivered: an order between two events of one module, no new handshake between modules |
| safety invariants | OI-5 (SEALED implies every accepted write of the generation committed, and none accepted afterwards); OI-11 (a seal and an accepted write of the same region never coincide); with OI-3, no read by a dependent consumer before the seal |
| dependencies and progress | the seal waits for the acknowledgment the descriptor's completion waits for anyway: no new dependency. Progress of the acknowledgment: assumption P1 of DP-3 (the arbiters' wait bounds under their assumptions) |
| reset, flush, reuse | PE reset or link abort before completion: no seal; the region stays WRITING until its manager releases it (RS-2). Identifier reuse is safe as today (ID-2); the token of a new descriptor is a new generation |

### M5. Outstanding counts and retirement

| | |
|---|---|
| problem it solves | a range released and reused while a transfer still reads it (rule C3), without any cancellation machinery |
| hardware state | per entry and port: outstanding read requests and outstanding write requests (2 x log2(limit + 1) bits; 6 bits at limits of 4) |
| interface and semantics | incremented at acceptance, decremented at the request's end (last word sent; acknowledgment), cleared for a port by that port's flush. SEAL is refused BUSY unless the write counts are zero. A RETIRING entry becomes FREE, generation incremented, in the first cycle in which all its counts are zero and no port that had a request on it is still flushing. Nothing is ever cancelled by a release or by a manager reset (AQ-4, AQ-5) |
| software responsibilities | release when it wants no further access; acquire the range again only after the entry is FREE (ACQUIRE is refused INUSE or OVERLAP until then; QUERY shows the state) |
| cost (estimate) | `2 * NP * log2(limit + 1)` flip-flops per entry: 12 at NP = 2, limits 4. R = 16: about 190. Increment and decrement on events the channels already have |
| safety invariants | OI-6 (FREE only when nothing of the old generation can still commit or read), OI-7 (conservation: accepted = completed + live + cancelled by a flush, per entry and port, as the ports' own relation in docs/39), OI-10 (an accepted request is never refused later) |
| dependencies and progress | **the counts are reference counts and create dependencies between ports**: the end of a retirement, and so the reuse of an entry and of a range, depends on the outstanding requests of every port on it (docs/60 DP-1). No hardware holds a resource while it waits (DP-2). A retirement ends in finite time under P1 to P3; its outstanding work is finite and cannot grow because a RETIRING region admits nothing (DP-3). A reader that never consumes and never flushes holds an entry for ever (DP-5): stated, not resolved |
| reset, flush, reuse | a port's flush clears its counts for every entry when the flush is DONE (FL-3), not when it starts: a write of that port that was granted can still commit until then. L1 reset clears all |

### M6. Descriptor authorization (docs/63 section 6.1)

| | |
|---|---|
| problem it solves | a descriptor must not be DENIED after any part of it has had an effect; a valid descriptor must not meet an ownership failure in the middle |
| hardware state | none of its own under alternative B: the descriptor's ONE L1 request is the lease, and M5's counts hold the region for it. (Alternative A: a lease per outstanding descriptor and port in the L1, and a new authorization handshake on the link) |
| interface and semantics | one descriptor, one L1 request with the whole L1 range and the token, checked once at acceptance (DA-1). No side effect before that acceptance (DA-2): the DMA-IN controller writes nothing and the read-out engine releases no L0 source before its request is accepted. After acceptance nothing can refuse it (PM-6). Outcomes: DENIED only before authorization; OK; ABORTED; PROTOCOL ERROR for a fault (docs/60 section 7.2) |
| software responsibilities | treat DENIED as "nothing happened, issue it again after the dependency"; treat ABORTED as "some words may be committed" |
| cost (estimate) | B: no state; an ordering constraint in the read-out engine. Where the L1 accepts a write request at once nothing changes; where write requests queue at the outstanding limit the read-out cannot run ahead of acceptance: up to the engine's source latency per descriptor. Not measured; XD4 measures it. A: (log2 R + G + range) bits per outstanding descriptor and a combinational path across the link |
| safety invariants | OI-10 |
| dependencies and progress | B adds none: a descriptor that waits unauthorized in the PE's queue holds what it holds today. A adds a lease the L1 holds until the descriptor's outcome: one more reference count per region |
| reset, flush, reuse | a reset or flush after authorization ends the descriptor ABORTED, committed words stay; its request is cancelled by FL-2 and its count cleared at FL-3; a retirement waits for exactly that |
| decided | **B (docs/65).** The preflight (docs/66) found that today's read-out engine presents its request, starts its reads and can release its source without waiting for acceptance; the variant `rtl/dma/l0_dma_out_b.v` issues the request one descriptor ahead of the reads. No change towards the L0, no new dependency cycle |

### M7. Control arbitration and same-cycle rules (docs/63 section 6.2)

| | |
|---|---|
| problem it solves | two control operations, or a control operation and a request, on the same entry or on overlapping ranges in one cycle |
| hardware state | a round-robin pointer over the ports' control channels (log2 NP bits) |
| interface and semantics | at most ONE control operation is accepted per cycle in the whole L1 (CT-2). Every check reads the table at the start of the cycle (CT-1). A request never loses to a control operation of the same cycle: a SEAL that coincides with an accepted write of its region is refused BUSY; a RELEASE is accepted and the request counts as outstanding (CT-3, CT-6) |
| software responsibilities | none beyond retrying BUSY |
| cost (estimate) | one arbiter of NP inputs; one comparison "a write of this entry is accepted in this cycle" per port into the SEAL response |
| safety invariants | OI-11; OI-1 (an ACQUIRE is always checked against a table no other ACQUIRE changes in that cycle) |
| dependencies and progress | a control operation waits at most NP - 1 cycles for the arbiter |
| reset, flush, reuse | the pointer is reset with the L1 |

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
| FD4 | retirement and reuse (revised by docs/65 section 3; the RELEASE BUSY of revision 1 does not exist): after an accepted RELEASE no request and no SEAL is accepted for the region; it stays RETIRING, its range protected, while any request of it is outstanding; it becomes FREE with a new generation only then; nothing of the old generation commits or reads after the range is acquired again (AQ-4, AQ-5, AQ-8, CT-7; OI-4, OI-6) | invariant with the outstanding counts and a watched old request; covers of release-then-reacquire | INDUCTIVE, COVERED | use after release: the entry made FREE at the RELEASE while a request is outstanding |
| FD5 | tokens: a stale generation is refused within the range of TK-3; at wraparound WITHOUT TK-2 a counterexample exists | invariant; an expected counterexample with the holder's duty removed | INDUCTIVE; EXPECTED COUNTEREXAMPLE | token reuse alias: the generation not incremented at release |
| FD6 | resets: RS-1 to RS-6, each with a cover of the event while regions are held; committed words stay; the surviving side continues | invariant per reset domain; covers | INDUCTIVE, COVERED | stale token after reset: generations cleared by the L1 reset |
| FD7 | visibility is not permission (VP-1, VP-2): a committed word of a WRITING region is read by its writer and refused to a reader | directed tests in both harnesses | pass | - |
| FD8 (new) | configuration: OI-8; an invalid update changes nothing (CF-3); a port without a valid configuration does not open (CF-5) | invariant of the configuration registers. The same check as FF8 of stage f; whichever stage builds M1 runs it | INDUCTIVE | activation before the check; clipping instead of an error |
| FD9 (new) | conservation of the outstanding counts across a flush of each port (OI-7) | invariant | INDUCTIVE | a count not cleared by its port's flush |
| FD10 (new) | DENIED ends one descriptor only: no link error, no other descriptor's outcome changed (RF-3) | composed with the link controller; bounded | BOUNDED with covers | completion for the wrong descriptor |
| FD11 (new) | the mechanism off (`OWN = 0`, `CFGV = 0`): the outputs are those of the tag (OI-9) | equivalence by parameter; the closure's records reproduced (XD3) | records identical | - |
| VD1 to VD3 | as docs/52: a reference checker written from docs/60 and its YAML, two harnesses, the mechanism off | simulation | all pass | all seven classes of XD5, in simulation and formally |

**Added by the owner at review stop 2 (docs/63 section 10), each a formal obligation AND a directed test in both harnesses, each with a seeded bug:**

| row | obligation | property (clauses, invariant) | method | target result | seeded bug |
|---|---|---|---|---|---|
| FD12 | manager reset with another port's accepted write outstanding | the region is RETIRING until that write is acknowledged; its words commit into the retiring range and nowhere else; then FREE (RS-3, AQ-5; OI-6) | invariant with a watched write of the other port; cover of the whole sequence | INDUCTIVE, COVERED | FREE at the manager's flush (the behaviour of revision 1) |
| FD13 | reacquisition of an overlapping range during retirement | ACQUIRE of any range that overlaps a RETIRING entry is refused OVERLAP; of the entry itself INUSE (RG-2; OI-1) | invariant; cover of the refusal and of the later acceptance | INDUCTIVE, COVERED | RETIRING left out of the overlap check |
| FD14 | old-generation commit after attempted region reuse | no word is committed into, and none is read from, a range by a request accepted before the range's current generation (OI-6, TK-4), with arbitrary tokens | a watched word address and a watched request; the token inputs free | INDUCTIVE | the generation incremented at RELEASE instead of at FREE, with the entry made FREE at once |
| FD15 | descriptor authorization and ownership-state transitions | a descriptor has no side effect before its request is accepted (DA-2); after acceptance no transition of the region refuses, redirects or truncates it (PM-6; OI-10) | composed with the PE's controllers and the link controller; assume-guarantee against the L1's request invariants | INDUCTIVE on the L1 side; the composition BOUNDED unless the engine-side guarantees of C1 are inductive (no inductive composition is claimed from bounded components) | a source released before the request is accepted |
| FD16 | mid-descriptor refusal and partial commit | no descriptor ends DENIED after any of its words has committed; an authorized descriptor ends OK, ABORTED or PROTOCOL ERROR only | invariant over the outcome and a watched committed word | INDUCTIVE on the L1 side; BOUNDED composed | DENIED delivered for a refusal of a second request of one descriptor (a model with the 1 : 1 rule broken) |
| FD17 | disabled-window boundary conditions | the six boundary cases of docs/60 section 3; an open disabled port accepts nothing (CF-2, CF-5) | invariant; one cover per case | INDUCTIVE, COVERED | `<` in place of `<=` at the upper bound; the empty window at `CAP + 1` accepted |
| FD18 | seal-on-completion with another writer descriptor outstanding | the region is not sealed; the outcome says so; it seals at the last completion (AQ-3; OI-5) | invariant with two outstanding writer descriptors; covers of both orders | INDUCTIVE, COVERED | seal at the first completion that carries the flag |
| FD19 | concurrent control and data acceptance | CT-1 to CT-6: one control operation per cycle; a SEAL never coincides with an accepted write of its region; a request accepted in the cycle of a RELEASE or of a manager flush is counted (OI-11, OI-7) | invariant; covers of each coincidence | INDUCTIVE, COVERED | a SEAL accepted in the cycle of a write acceptance; two ACQUIREs in one cycle |
| FD20 | retirement and flush accounting | the counts are cleared at the END of a port's flush; an entry is FREE only when all counts are zero and no port that had one is flushing; conservation across every flush and reset (OI-6, OI-7) | invariant per reset domain | INDUCTIVE | counts cleared at the start of the flush |
| FD21 | an invalid configuration preserves unrelated active transactions | an invalid update on one port changes no state of any port and no outcome of any outstanding transaction (CF-3, CF-7) | invariant: equality of the whole state with and without the update, apart from the response | INDUCTIVE | an invalid update that closes its port |

**Refined at the contract-delta approval (docs/65 section 9): directed tests and seeded bugs for** a completion attempting to seal a RETIRING region
(FD18, AQ-8); a RELEASE accepted in the cycle of a new authorized request (FD19, CT-3); the final outstanding-count decrement in the cycle of a
control operation (FD19, FD20, CT-7); source release before successful authorization (FD15); DENIED after any committed effect (FD16); an L1 reset
while a token-bearing PE survives (FD6, RS-8, with the expected counterexample of FD5 across the reset); reuse of a range while old requests can
still complete (FD4, FD14); an invalid configuration affecting unrelated transactions (FD21). The budgets of this section are approved (docs/65):
3,600 s per check, 24 h of formal wall clock for the stage, the simulation and synthesis lists below.

FD8 runs with mechanism M1 in stage d (docs/63 Q7), together with the C4 / FF8 checks of section 5: the stage-a path checks without assumption E1.

**No inductive composition is claimed from bounded component evidence**: where a row composes with the DMA-OUT engine, whose order guarantees
are bounded until C1 of section 5 is done, its target is BOUNDED and is reported so.

**Verification budget of stage d (approved, docs/65 section 9).**

| item | proposal |
|---|---|
| formal, per solver check | 3,600 s, as in stage a; a timeout is an unresolved obligation; no restart to get round it |
| formal, stage total | 24 h of wall-clock execution, as stage a had (it used 2.4 h for 142 checks). Planned: FD1 to FD21 at table sizes 2 and 4, ports 1 and 2, generation width 2 (reduced configurations, each named as such), about 21 x 4 checks, their covers, about 25 seeded-bug checks, and the stage-a path checks again without E1: about 150 checks |
| unit bench XD1 | regions 2, 4, 8, 16 x ports 1, 2, 4 x 20 seeds against the reference checker written from the YAML: 240 runs |
| protocol scenarios XD2 | the scenarios of the manifest plus one per row FD12 to FD21, in both harnesses |
| mechanism off XD3 | the closure's records reproduced (`OWN = 0`, `CFGV = 0`) |
| cost XD4 | generic synthesis of the guard with the table at 2, 4, 8, 16 entries and 1, 2, 4 ports: 12 jobs; the acceptance-path depth; the cycles alternative B costs the read-out |
| RTL workload runs | at most 300 at the reduced scale and 100 at 64 x 64, with plans whose arenas come from docs/64 |

What stays outside: global deadlock freedom; confidentiality (VP-3); initialization of sealed regions (CC-1); stale tokens beyond TK-3.

## 5. Updated formal carry-over plan of stage f (obligations C1 to C7 of docs/56 section 2)

The stage-a results are historical and are not changed. Order of preference of methods, as the owner set it: staged parameter expansion,
watched-address reasoning, data abstraction, compositional proofs; brute-force depth last. Every result is reported per configuration, with
"proved (inductive)", "bounded" and "covered by simulation only" apart (FF11).

| # | obligation | what stage a left | plan | first step and stages | done when | depends on |
|---|---|---|---|---|---|---|
| C1 | DMA-OUT stream order and completion order, inductive (FF5) | bounded from reset to depth 16 (14 with resets); the engine's order was only checked bounded in PE-1.3 | an invariant of `l0_dma_out.v` with its guard in the style of the L1 read channel's: a table of the outstanding descriptors with, per place, words issued and acknowledged, and "the stream offers the words of the oldest place that has words left". The L0 side abstracted to an arbitrary responder that keeps the order of its requests | (1) one outstanding descriptor, length up to 3 words; (2) two and four outstanding; (3) length symbolic up to the address width; each step a result of its own | INDUCTIVE at the largest step reached; the steps not reached NAMED | nothing |
| C2 | assumption A3 discharged soundly (FF6) | A3 (completion order) guaranteed only BOUNDED, so the guard's invariant is inductive only relative to it | A3 becomes the guarantee of C1's invariant. The pairing table's entry changes its class; the boundary assertion in the composed harness stays | after C1 step (2) | the matrix has no bounded guarantee among its module assumptions | C1 |
| C3 | composed DMA-OUT safety from compatible inductive guarantees (FF7) | X1 to X3, D1 to D5 bounded | assume-guarantee over engine (C1), guard (inductive relative to A3: now discharged), link controller, L1 write channel (inductive, stage a). A watched word address; payload reduced to the watched word and a tag | compose two modules at a time, engine with guard first | INDUCTIVE for the composition, or BOUNDED with the module whose guarantee stayed bounded named | C1, C2 |
| C4 | finding F-1 resolved and verified; E1 discharged (FF8) | E1 an environmental assumption of every composed check | needs the RTL of mechanism M1 (configuration clauses CF-1 to CF-9), decided for stage d and not authorized to be written yet. Then: OI-8 as an invariant of the configuration registers; the composed checks of stage a run again with E1 removed and OI-8 asserted in its place | (1) the register alone; (2) the port guard with it; (3) the stage-a path checks without E1 | OI-8 INDUCTIVE; the path checks at their stage-a class without E1; the two seeded bugs refuted | M1, which is built in stage d (docs/63 Q7): FD8 and these checks run with it there; FF8 of stage f repeats them on the final files |
| C5 | response-pipeline and round-trip invariants at read latency 4 (FF1 to FF4) | proved at latency 1 and 2 | the invariants of stage a are already written over `RLAT`; latency 4 needs the bank's two extra stages (AC-74, RTL of stage f) and the reservation window sized for it | (1) the pipeline invariant P1 to P5 at latency 4; (2) the read half; (3) the full round trip | INDUCTIVE (pipeline, read half); the round trip INDUCTIVE or the first invariant that fails named | read latency 4 in `l1_bank.v` (stage f) |
| C6 | parameter sensitivity of the round-trip invariants (FF9) | one small configuration: 2 banks of 2 one-byte words, 2 lanes, 2 outstanding, requests of at most 3 words | one parameter raised at a time from that point: banks 2, 4, 8; bank depth 2, 4, 16; lanes 2, 4; outstanding 2, 4; request length 3, 8; word width 1, 2, 8 bytes. The size bounds that made induction tractable in stage a are parameters of the harness | a grid of single-parameter steps, each with the 3,600 s budget; no step is repeated after a timeout | a table: per point INDUCTIVE, or TIMEOUT / NOT ESTABLISHED, named. No claim beyond the points proved | nothing |
| C7 | partial words and byte masks in the composed paths (FF10) | whole words only | the watched WORD becomes a watched BYTE with a symbolic mask granule: a partial last word commits exactly its valid bytes (PW-2) and the read returns the bytes beyond them as zero (L1-ZERO); in the DMA-IN direction the L0 bytes outside the transfer are preserved (PW-3) | (1) the L1 write channel and bank; (2) the round trip; (3) the composed DMA-OUT path | INDUCTIVE per step or the class reached, named | C3 for step (3) |

- Budgets (proposal, for the owner): 3,600 s per solver check as in stage a; a stage total to be set with stage f's authorization. A timeout is
  an unresolved obligation; a check is not restarted to get round its budget.
- No global deadlock-freedom claim. A progress statement, if any is made, names its service and backpressure assumptions (P1 to P3 of docs/60).
- The coverage statement FF11 is the table of section 5 with results in place of plans.

## 6. Amendments to the manifests of stages e and f (docs/63 sections 8 and 9; approved as FUTURE experiments, nothing is authorized to run)

| id | experiment | proposed budget (recorded before execution; for the owner) |
|---|---|---|
| XF9 | result-region sizing rule: the region is sized from cumulative result production minus cumulative drain service, with the largest gap of the external interface, the existing backlog, production rate and burstiness, the recovery drain bandwidth, and alignment and allocation overhead. The model-only remedy of docs/59 section 5a validated on RTL; reuse and result-region capacity varied separately | model: every revisit workload and set K; RTL: at most 120 runs at 64 x 64 |
| XF10 | the system-side L1 write-channel width as a parameter of its own, apart from the DMA-OUT link width; the legacy behaviour when off; the shortlisted asymmetric physical widths under matched workloads and budgets; performance, generic logic, storage, structural timing. A run-time throttle is not counted as a narrower implementation | at most 8 synthesis jobs and 100 RTL runs |
| XF11 | RTL confirmation of model-only points: 256 KiB (exploratory); `lru_quarter` and the result-region remedy; set K at 512 KiB, 1 MiB, 2 MiB; the arena candidates of docs/64; large-result and gated-interface workloads included; the existing population kept | at most 430 RTL runs at 64 x 64 |
| XF1 to XF8 | preserved: read latency 4; the formal carry-over C1 to C7; `L1ORG = 1` as a labelled comparison point; physical bandwidth comparisons; integrated synthesis; historical regressions; final acceptance reporting. Added to XF5: the shared configuration interface validated by a synthesis experiment (AC-52c) | as approved |
| XE5 (stage e) | the parameterized system-side agent stays required. Priority for RTL validation: external request latency, shared bidirectional bandwidth, external availability, feedback and backpressure, queue and credit conservation: the parameters the model has and the harness lacks (docs/58 limit L6) | as approved (at most 600 reduced and 150 at 64 x 64 for the stage) |
| XE1 (stage e) | dynamic priority is evaluated against the existing reference and adopted only on evidence; a negative result is acceptable; a mandatory mechanism that is not implemented stays open or gets an owner-approved scope amendment | - |
