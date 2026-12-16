# 72. PE-1.5 stage e: plan recorded before execution. The system-side agent, resource dependencies, arbitration and urgency, shared credits

Authorization: docs/69 section 6. Order: docs/68 section 3 (the agent first). Scope and caps: the manifest's stage e (RTL runs: at most 150 at 64 x 64; no
reduced-scale set exists in PE-1.5, so the reduced-scale cap of 600 is not used). Results: `results/pe1_5e/`. The concrete run lists are written by
`tools/pe1_5e.py manifest` and committed before their runs. Nothing here selects or freezes anything; static scheduling stays the performance reference; no
hardware scheduler; a negative result is acceptable and is reported.

**Interface configuration under which stage e runs:** the PROVISIONAL integration configuration that the refinement PE-1.5d.1 selects on its evidence (docs/71;
by the rule stated in docs/70 section 2). It is named in the stage-e run manifest. It is not the product default.

## 1. E1: the system-side agent (XE5; AC-71; FE6)

What it is: synthesizable RTL (`rtl/sys/sys_agent.v`) between a SOFTWARE-FACING operation and response interface and L1 port 1 with its region control channel,
with an EXTERNAL request and data interface on its other side. It is a stand-in: not a NoC, not a routing fabric, not a command processor, not an HBM or external
memory controller. **It does not know the plan**: it executes the operations it is given, in the order given, and reports each one's outcome.

| side | interface | flow control |
|---|---|---|
| software (the harness plays it) | operations: REFILL (external source -> L1 range, token), DRAIN (L1 range, token -> external sink), ACQUIRE, SEAL, RELEASE, QUERY, CONFIGURE, FLUSH; ready / valid, a queue of `OPQ` | a response per operation, in order, ready / valid, a queue of `RSQ`: OK, DENIED (ownership), REFUSED (a code of docs/39), ABORTED (flush or reset) with the code, state and generation of a control operation |
| L1 port 1 | the port of docs/39 with tokens (docs/60) and the control channel in the selected timing | the L1's |
| external | a request channel (direction, words, tag), a data stream in and a data stream out (count / take) | CREDITS: at most `CR` external requests outstanding; three allocation modes (section 4) |

Authorization before external effect (the rule of Option B applied to the system side): a REFILL's L1 write request and a DRAIN's L1 read request are issued
FIRST; the external request is issued only when the L1 accepted. A DENIED operation has asked nothing of the external side and holds no credit.

Simulation-only, and kept apart from the RTL: the EXTERNAL SERVICE MODEL in the C++ harness (request latency, availability pattern, link width, one budget shared
by both directions or one per direction) and the software that issues the operations (the plan's operations, with the retry rule RF-2 after a DENIED).

Experiments (four workloads: `rv_i_layered_g8_m8`, `rv_iii_layered_g72_m4`, `kx64_stream`, `kx64_result_heavy`; 8-entry stream-arena plan; 512 KiB; one factor
at a time around the base point: latency 0, 4 credits shared, 256 bytes per cycle steady, split link):

| factor | levels | runs |
|---|---|---|
| reference: the harness's ideal agent (stage d) on the same plan and hardware | 1 | 4 |
| base point with the RTL agent | 1 | 4 |
| external request latency (cycles) | 16, 64, 256 | 12 |
| credit limit | 1, 2, 8 | 12 |
| shared bidirectional link (one budget for both directions) at 256 and at 64 bytes per cycle; split at 64 | 3 | 12 |
| external availability: half of every 4,096 cycles | 1 | 4 |
| total | | **48** |

Directed protocol scenarios of the agent (both benches where the bench exists; otherwise the C++ bench and the unit bench): denial and software retry; response
backpressure; a flush with operations in every state; reset and reopen with a new configuration; control-operation latency behind queued data operations.

## 2. E2: resource dependencies (XE6; AC-72; VE2)

The graph is written BEFORE the policies of E3 and E4 are run (docs/73 section 2): nodes are the resources that can be held (queue places, credits, outstanding
slots, table entries, the control channel, link words, bank grants), edges are "holds A while waiting for B". For every cycle of the graph: the rule that breaks it,
or the statement that it is unbroken. Architectural dependencies are kept apart from those a policy adds. Checked: conservation of every counted resource
(inductive where the module is small enough, else bounded), and the bounded progress scenarios listed there, each with its environmental assumptions. **No global
deadlock-freedom claim.**

## 3. E3: arbitration and urgency (XE1, XE2; AC-67, AC-68; FE1 to FE3, FE5)

References: round robin (`L1POL = 1`) and the approved static levels (`L1POL = 4` with fixed levels). Candidate: RETIREMENT-AWARE URGENCY: a port's L1
channels are urgent while an entry is RETIRING with a request of that port outstanding on it (the table knows exactly this; docs/68 section 3). A hint only changes
the level input of the bank arbiter: it is never read by the table, the guard or a controller, so it cannot change authorization, ownership or correctness; that is
also CHECKED (FE5: the bounded composition of the table with the two-port L1 with the arbiter's level inputs FREE in every cycle, which covers every hint).

| policy (`L1URG`) | what | runs (4 workloads x steady and gated interface) |
|---|---|---|
| round robin | reference | 8 |
| static levels | reference | 8 |
| retirement-aware urgency | candidate | 8 |
| inverted hints (urgent exactly when it should not be) | wrong on purpose | 8 |
| random hints | wrong on purpose | 8 |
| total | | **40** |

Reported: total cycles, matrix wait, the L1's wait counters per port, retirement latency (RETIRING cycles per generation), reuse delays (ACQUIRE retries and
latency), control-channel contention, starvation (a port that is never served while it asks), generic cost and depth of the hint logic. The control arbiter's
waiting bound (NP - 1 cycles for a port that keeps its operation offered and stays open): FE1, by induction. Adoption needs a demonstrated benefit.

## 4. E4: shared credits and fairness (XE3, XE4; AC-69, AC-70; FE4; VE1)

The credit is the right to have one external request outstanding. Modes: FIXED (`CR / 2` per direction), SHARED (one pool of `CR`), SHARED WITH A RESERVED
MINIMUM (one credit per direction reserved, the rest shared). A credit is taken when the external request is issued (after the L1's acceptance: section 1) and
returned when the operation's last word has moved; DENIED takes none; ABORTED, flush and reset return all.

| factor | levels | runs |
|---|---|---|
| mode | fixed, shared, shared with reserve | |
| traffic | symmetric (`kx64_stream`), IN-heavy (`rv_iii_layered_g72_m4`), OUT-heavy (`kx64_result_heavy`) | |
| credits `CR` | 2, 4 | 3 x 3 x 2 = **18** |

Conservation (FE4): free + held by refills + held by drains = `CR` in every cycle, across authorization, DENIED, completion, ABORTED, reset, flush and
backpressure: by induction on the agent. Fairness is measured at three levels that are NOT interchangeable: per REQUEST (L1 bank-wait cycles per accepted request,
per port), per PORT (share of bank grants; share of link words), per DESCRIPTOR or operation (cycles from issue to outcome, by direction). A request that was
REFUSED is counted apart from one that stays eligible and is not served.

## 5. Modelling (docs/69 section 7)

The frozen scheduling model (`model/cycle/sched.py`, unchanged; H2 results preserved) already takes the external request latency, a shared link and the
outstanding limits as parameters; they were never validated on RTL (docs/58 section 5). Stage e validates them against the runs of sections 1 and 4. What the model
does not have (the credit modes; control-operation latency; the registered interface's latency) goes into an EXTENSION module beside it
(`model/cycle/sched_e.py`), which is given the plan and the configuration and no RTL scheduling decision or trace. Agreement is reported by workload family and
interface configuration; a configuration where the error exceeds the approved criterion (docs/53 AC-53: 10 % per run) is outside the validity domain and no
model-only ranking is made there.

## 6. Budgets, caps, traceability

| item | budget |
|---|---|
| RTL workload runs at 64 x 64 | 48 + 40 + 18 = 106 listed, cap 150 |
| formal, per solver check | 3,600 s; a timeout is unresolved and not run again |
| formal, stage total | 24 h of wall clock (docs/69). Planned: FE1 (control arbiter bound), FE4 and FE6 (the agent: credits, queues, responses, flush), FE5 (free hints), bounded progress scenarios of E2, seeded bugs: about 30 checks. Ledger: `results/pe1_5e/formal/ledger.jsonl` |
| synthesis | at most 12 jobs: the agent in its credit modes and queue depths; the hint logic |
| unit bench of the agent | random operations against a reference model written from section 1, 3 credit modes x 20 seeds |

| criterion | experiment | check |
|---|---|---|
| AC-67 | XE1 (section 3) | FE5 |
| AC-68 | XE2 | FE1 (control arbiter); the bank arbiters' bounds are those of the closure and of stage a (cited, not re-proved); FE2, FE3 for any policy added |
| AC-69 | XE3 (section 4) | FE4 |
| AC-70 | XE4 (section 4): measured with the counters the L1's observation has (sums per port, not per-request maxima: a limit stated here before the runs) | VE1 |
| AC-71 | XE5 (section 1) | FE6 |
| AC-72 | XE6 (section 2) | VE2 |
