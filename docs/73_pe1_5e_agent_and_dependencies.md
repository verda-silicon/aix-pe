# 73. PE-1.5 stage e: the system-side agent (architecture and protocol) and the resource-dependency graph

Hand-written; the numbers are in docs/74 (generated). Plan: docs/72. The graph of section 2 was written before the policy experiments of E3 and E4 ran.

## 1. The system-side agent `rtl/sys/sys_agent.v`

**What it is and is not.** Synthesizable RTL between software and L1 port 1, with an external request and data interface. A STAND-IN: not a NoC, not a routing
fabric, not a command processor, not an HBM or external memory controller. It does not know any plan and makes no scheduling decision: it executes the operations
it is given, each class in the order given, and answers each one. Parameterized: queue depths `OPQ`, `RSQ`; in-flight limits `FW`, `FR`; credits `CR` and their
mode `CRM`; the widths of the port it serves. Top parameter `SYSA` (default 0: the subsystem without it).

**Simulation-only parts, kept apart from it:** the SOFTWARE that issues operations (the workload harness: the plan's refills and drains when their plan dependencies
hold, the region manager, the retry of an ACQUIRE that finds its entry still retiring) and the EXTERNAL SERVICE MODEL (request latency, availability pattern, link
width, one link for both directions or one each). They are C++ in `sim/cpp/pe_sim.cpp` and Python in `tools/agent_unit.py`. Nothing of them is hardware and no claim
about a real external memory or interconnect follows from them.

### 1.1 Interfaces

| interface | signals | handshake |
|---|---|---|
| operations | `o_valid / o_ready`, kind, L1 byte address, words, token, tag; for control: range, writer, readers | ready / valid; an operation is taken into the queue of its class |
| responses | `r_valid / r_ready`, tag, status (OK, ABORTED, REFUSED, DENIED), code, and for control operations the state and generation the control channel answered | ready / valid; exactly one per operation taken |
| L1 port | read and write request with token, the two word streams, the acknowledgment, the control channel with its answer (`rc_rvalid`), the configuration update, the flush handshake | docs/39, docs/60 |
| external request | `x_valid / x_ready`, direction, words, tag; `x_flush` | ready / valid; a request holds one credit |
| external data | in: `xi_count / xi_take`; out: `xo_count / xo_take` | count / take, in request order per direction |

Operation kinds: REFILL, DRAIN (data); ACQUIRE, SEAL, RELEASE, QUERY (the control channel); FLUSH (the port's flush handshake); CONFIGURE (a configuration update
of the port: window and managing right).

### 1.2 Rules (each is checked: docs/74)

| rule | statement |
|---|---|
| P1 one response | every operation taken gets exactly one response with its tag; none comes without an operation |
| P2 status | DENIED / REFUSED: the L1 refused the operation's request (ownership code / a code of docs/39). OK: all its words moved (a refill: and the L1 acknowledged). ABORTED: it was in flight at a flush or an L1 reset. A control operation: the control channel's answer |
| P3 authorization before external effect | a data operation's L1 request is issued first; its external request only after the L1 accepted. A refused operation has asked nothing of the external side |
| P4 credits | a credit is taken when the external request is accepted and returned when the operation's last word has moved. Held credits = external requests outstanding, at most `CR`. A refused operation holds none. An abort returns all |
| P5 data | a refill's words are the external service's words for that request, in order; a drain's are the L1's |
| P6 order | within a class the L1 requests and the responses are in the order the operations were given. Between classes nothing is ordered: what must wait for what is software's |
| P7 limits | at most `FW` refills and `FR` drains in flight |
| P8 abort | a FLUSH operation, or the L1's reset seen on the port (its flush done without a request of the agent, docs/39 FL-5): every operation in flight is answered (ABORTED, or OK if it had completed, an acknowledgment of the port's last open cycle included), credits returned, the external side told to drop what it holds (`x_flush`), the flush handshake done. A control operation whose answer was awaited is answered ABORTED and is NOT issued again |
| P9 no retry, no reordering | a DENIED or REFUSED operation is answered and forgotten. Retrying is software's (docs/60 RF-2) |

Credit modes (`CRM`): FIXED (`CR / 2` for refills, the rest for drains); SHARED (one pool); SHARED WITH A RESERVE (one pool, the last free credit kept for the
direction that holds none).

### 1.3 Sequences

| sequence | steps |
|---|---|
| power-on or after an L1 reset | CONFIGURE (the port cannot open without a valid configuration, docs/60 CF-5) -> the port opens -> ACQUIRE ... |
| refill | REFILL -> L1 write request with the token (authorization) -> external request (a credit) -> words external -> L1 -> acknowledgment -> OK |
| drain | DRAIN -> L1 read request with the token -> external request (a credit) -> words L1 -> external -> last word -> OK |
| denial and retry | REFILL / DRAIN -> the L1 refuses for ownership -> DENIED, nothing asked of the external side -> software issues it again after the dependency (a SEAL, an ACQUIRE) is answered |
| changing the window | FLUSH -> every operation in flight answered -> CONFIGURE -> the port opens. The port is the manager: its regions retire (docs/60 RS-3) and are acquired again |

## 2. Resource-dependency graph (step E2; written before E3 and E4)

A node is something that can be HELD; an edge A -> B reads "a holder of A can be waiting for B". ARCHITECTURAL: there with any policy. POLICY: added by a
particular choice (named). No global deadlock-freedom claim is made: for each cycle of the graph the rule that breaks it is given, or it is said to be unbroken.

### 2.1 Nodes

| id | resource | holder | released when |
|---|---|---|---|
| Q | a place in an operation queue of the agent | an operation taken and not yet at the L1 | its L1 request is answered (data) or its answer comes (control) |
| S | a place in the response queue | a response | software takes it |
| Fw, Fr | an in-flight place (refill, drain) | an authorized data operation | its response is formed |
| W, Rd | an outstanding slot of the L1 write / read channel of port 1 | an accepted request | acknowledgment / last word taken (or the port's flush) |
| W0, R0 | the same for port 0 (the PE) | a descriptor's request | the same |
| C | a credit | an external request | the operation's last word has moved (or an abort) |
| X | the external service's attention (its latency and availability) | an external request | served |
| L | words of the external link in a cycle (one link, or one per direction) | a moving operation | per cycle |
| B | a bank grant of the L1 | a channel's lane | per cycle, by the bank arbiter |
| E | a table entry (an arena generation), with its outstanding COUNTS per port | the manager, from ACQUIRE | FREE: after RELEASE (or the manager's flush) AND every count zero |
| K | the control channel (one operation per cycle in the whole L1) | the operation being linearized | one cycle |
| D | a place of the PE's descriptor tables (DMA-IN, read-out guard and engine, the authorized slot) | a descriptor | its outcome is taken |
| L0s | an L0 source region being read out / an L0 destination being written | a descriptor | source release / completion |

### 2.2 Edges

| edge | why | kind |
|---|---|---|
| Q -> Fw / Fr | a data operation at the head waits for an in-flight place | architectural |
| Q -> W / Rd | it waits for the L1 to accept its request (an outstanding slot) | architectural |
| Fw -> C, Fr -> C | an authorized operation waits for a credit | architectural; WHICH direction gets a free credit is POLICY (`CRM`) |
| C -> X -> L | a granted request waits for the external service, then moves at the link's rate | architectural (the external side is assumed, section 2.4) |
| W -> C (through Fw) | **the L1 write slot of a refill is held from its authorization while it waits for a credit and for the external service** | architectural, and NEW with "authorization before external effect": the price of a DENIED without external side effects |
| Rd -> C (through Fr) | the same for a drain; its words wait in the L1's reorder store | architectural |
| W -> B, Rd -> B | lanes wait for bank grants | architectural; the ORDER among ports is POLICY (`L1POL`, levels, hints) |
| Fw / Fr -> S | a finished operation waits for a place in the response queue | architectural |
| S -> software | software must take responses | assumed (section 2.4) |
| E(count of port p) -> W, Rd, W0, R0 of that port | a RETIRING entry waits for every outstanding request on it to end | architectural (docs/60 DP-1): reference counts ACROSS PORTS |
| ACQUIRE of an entry or range -> E | software waits for a retirement (ACQUIRE is refused meanwhile; nothing waits in hardware) | architectural; software's |
| software's next operation -> an earlier response | plan dependencies: a transfer after its arena's SEAL, a refill after the RELEASE of the generation before | POLICY of the plan (arena granularity) |
| K -> K | a control operation waits at most NP - 1 cycles for the control arbiter | architectural; bounded (FE1) |
| D -> W0 / R0 (Option B) | a descriptor's reads wait for its L1 request's acceptance | architectural since stage d |
| D -> L0s; W0 -> D | the PE's existing dependencies (docs/40, docs/66) | architectural, unchanged |

### 2.3 Cycles of the graph

| cycle | rule that breaks it, or the statement that it is not broken |
|---|---|
| W -> C -> (credit held by a drain) Fr -> S -> software -> ... -> W | a credit is returned when the holder's last word moves, which needs the external link and, for a drain, nothing of a refill. Broken as long as the external service serves every granted request (assumption X1) and software takes responses (S1). With SHARED credits both directions can hold all credits; each of them completes without the other. **With FIXED and with the RESERVE no direction can be kept from a credit by the other** |
| E(retiring) -> Rd of port 1 -> C -> X | a retirement waits for a drain that waits for the external service: finite under X1. Under a service gap the entry, and the range, stay unusable for as long as the gap: a performance dependency, **not broken by any rule**; measured in docs/74 (retirement latency under the gated interface) |
| E -> W0 (a read-out of the PE) -> D -> L0s -> the matrix engine -> ... | a retirement waits for the PE's outstanding write, which completes without anything of the retiring entry (docs/66). Broken |
| Fw -> S -> (software waits for an EARLIER response before taking this one) | not broken by hardware: software that stops taking responses stops the agent (S1). Stated, not resolved |
| Q(control) behind a FLUSH: an abort answers everything in flight and needs S for every answer | the sweep forms one response per cycle and stalls while the response queue is full; it finishes when software takes responses (S1). Broken under S1 |
| software: REFILL of generation n+1 waits for RELEASE(n) waits for transfers of the PE that wait for ... the refill of n | the plan's own order (legality rules C2 to C5 of docs/59): acyclic by the planner's construction and checked by the legality checker for every plan run here. A plan that violates it deadlocks in software; the hardware neither detects nor breaks it |
| DP-5: a reader that never takes its words and never flushes holds E, Rd and (through the agent) C for ever | **unbroken**, as docs/60 states. An agent-side timeout would be a policy; none is built |

### 2.4 Assumptions of every progress statement

| id | assumption | where it is needed |
|---|---|---|
| X1 | the external service eventually accepts every request offered and eventually moves every word of every request it accepted | every completion of a data operation |
| S1 | software eventually takes every response | every response; the end of an abort |
| P1 to P3 | the L1's own progress assumptions (docs/60 DP-3: the bank arbiters' bounds under their assumptions; a client that takes its words) | acknowledgments and read words |
| M1 | the manager's port stays open (a control operation of a port that closes is cancelled) | control answers |

**Checked** (docs/74): conservation of credits and of operations by induction on the agent with every input free; the control arbiter's waiting bound by induction;
bounded progress of the agent under X1, S1 and a cooperative port was ATTEMPTED and is NOT ESTABLISHED at the planned bound (two timeouts; a shorter bound
holds: docs/74 sections 1 and 6); the unit bench's end condition (every operation answered once the three parties cooperate). **Not claimed:** freedom from deadlock of the composed system.
