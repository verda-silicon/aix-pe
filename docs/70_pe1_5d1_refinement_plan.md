# 70. PE-1.5d.1: timing-oriented interface refinement. Design, experiment list, verification obligations, budgets (recorded before execution)

Authorization: docs/69 section 4. Contract: docs/60 section 18.2 (clauses RP-1 to RP-5, RC-1 to RC-7), recorded with this document before any RTL of the
refinement. Results go to `results/pe1_5d1/`; nothing of `results/pe1_5d/` is rewritten. This is not more ownership function: the same table, the same clauses,
two interfaces registered. The combinational implementation (`OWNPR = 0`, `OWNRC = 0`) stays the reference and the default.

## 1. The two paths (docs/67 section 7) and what is tried

| path | measured at the reference | why it is long | variant |
|---|---|---|---|
| R1 request -> channel valid and registers (53 -> 69; 63 -> 100 NAND2 levels) | the end-address addition, the entry multiplexer, the range and generation comparisons, THEN the port guard's own checks, in series | `OWNPR = 1`: the verdict is computed into a register; in the acceptance cycle only a comparison of the presented fields with the registered ones stands in front of the guard |
| R2 write request -> answer of a SEAL (about 90) | clause CT-3 as built: the SEAL's answer waits for the whole permission check of a write of the same cycle | `OWNRC = 1`: a control operation is linearized in the cycle after its acceptance and answered from registers; in that cycle a write of the sealed entry is held, so nothing of a request feeds a control answer |

Considered and not built: (a) a RESERVATION at check time (the request counted as outstanding when its check succeeds): it moves the authorization boundary ahead of
the L1's acceptance (against DA-1) and needs a cancellation path for every checked-and-never-accepted request, which is a lease table by another name (RP-4); (b) a
SEAL answer that is merely delayed with the writes of the waiting cycle unaccounted for: excluded by the owner (docs/69 section 4.2) and by RC-4; (c) registering the
port guard's own checks (docs/39): outside this refinement (it is XF4 of stage f) and reported as the remaining term of the path.

Top parameters: `L1OWNPR`, `L1OWNRC` (default 0). The control channel gains one signal for both modes, `rc_rvalid` (with `OWNRC = 0` it is the acceptance), and
the clients of the control channel (the read-out guard variant B, the harnesses) are written against it. Towards the L0 nothing changes. A client's `ready` is taken
from the front (with both parameters 0 it is the guard's, unchanged).

## 2. Experiments (XR1 to XR5), listed before execution

| id | what | list | cap |
|---|---|---|---|
| XR1 | unit bench against the reference checker, the four mode combinations: the checker is the contract's (unchanged); the bench feeds it every request in the cycles in which the RTL has a valid verdict and every control operation in its linearization cycle, and compares code, table and responses cycle by cycle | regions 2, 8; ports 1, 2, 3, 4; 10 seeds; modes 00, 10, 01, 11: 320 runs | 320 |
| XR2 | the protocol scenarios of stage d in both benches at the mode combinations 10, 01, 11, plus directed scenarios for the obligations of section 3 | 12 + new scenarios x 2 hardware points x 3 modes | - |
| XR3 | synthesis: the acceptance logic of two ports (`synth/tops/l1_port_own.v`) and the table alone, modes 00, 10, 01, 11 at 8 entries; table sizes 2, 4, 16 and ports 1, 4 for modes 00 and 11; the read-out guard variant B in both control modes. Depth per path group: request -> answer, request -> registers, request -> control answer, control -> answer, registers -> registers | 4 + 4 (table) + 6 + 4 + 2 = 20 jobs | 24 |
| XR4 | RTL workload runs, 64 x 64, 512 KiB: the six workloads of XD6 part A, the 8-entry stream-arena plan, steady and gated interface, modes 10, 01, 11 (mode 00 is XD6 itself, already run): 36 runs; `kx64_result_heavy` and `rv_i_layered_g8_m8` at 2 entries, steady, mode 11 (the configuration with the largest ownership cost in XD6): 2 runs; a SHORT-DESCRIPTOR workload (the two held-out workloads of part H, 6 arena generations) modes 10, 01, 11: 6 runs | 44 runs | 50 at 64 x 64 |
| XR5 | request-level measurements on the protocol bench: authorization latency (cycles from first presentation to acceptance), sustained request throughput of port 1 (back-to-back distinct requests, back-to-back identical requests), control-operation latency (acceptance to response) | 1 scenario, 4 modes, 2 hardware points | - |

Metrics: docs/69 section 4.3. Selection rule (stated before the results): a registered variant is proposed as the PROVISIONAL integration configuration only if it
shortens the longest affected path group of the port by a meaningful amount (not one isolated path), creates no longer path elsewhere, passes every obligation of
section 3, and costs less than the 2 % engineering target in mean total cycles; otherwise the combinational reference stays. Nothing selected is frozen.

## 3. Verification obligations of the refinement (FR rows)

| row | obligation (docs/69 section 4.4) | clause | method | target |
|---|---|---|---|---|
| FR1 | a permission check that succeeded, then a RELEASE before final admission: the request is not accepted on the old verdict | RP-3 | invariant of the table: a valid verdict equals the combinational check on the current state; a watched request | INDUCTIVE; a seeded bug (no invalidation) |
| FR2 | the same with a manager flush or reset in between | RP-3, RS-3 | the same invariant; cover | INDUCTIVE, COVERED |
| FR3 | region reuse while a request is pending (released, retired, acquired again with another range or writer between check and admission) | RP-3, OI-6 | the same invariant; T7 of stage d kept | INDUCTIVE, COVERED |
| FR4 | a generation change during a pending request | RP-3, TK-3 | the same invariant; cover of the transition to FREE with a verdict pending | INDUCTIVE, COVERED |
| FR5 | a pending request cancelled by its port's flush leaves nothing: no count, no held entry | RP-4 | T2 (exact counts) holds with `OWNPR = 1`; nothing counts a verdict | INDUCTIVE |
| FR6 | conservation: every accepted request is counted once and ends once; every accepted control operation is linearized once and answered once or cancelled | OI-7, RC-7 | T2; a counting invariant of the control stage | INDUCTIVE |
| FR7 | SEAL pending while new writes arrive: no write of the entry is accepted in the SEAL's linearization cycle; the SEAL succeeds only with no write outstanding | RC-4, CT-3, OI-5, OI-11 | T3, T5 with `OWNRC = 1`; cover of a held write that is then refused STATE | INDUCTIVE, COVERED; seeded bug (the hold removed) |
| FR8 | concurrent SEAL, RELEASE and writer completion in one linearization cycle | RC-6, CT-7 | T6 with `OWNRC = 1`; covers | INDUCTIVE, COVERED |
| FR9 | response: exactly one per linearized operation, two cycles after acceptance, to the port that issued it; none for a cancelled one; no backpressure exists to violate | RC-5 | invariant with a watched operation; the guard variant B waits for it | INDUCTIVE; seeded bug (response to the wrong port) |
| FR10 | the invalid writer index | AQ-1 r4 | T1 at 1 and 3 ports; unit bench at 3 ports; seeded bug | INDUCTIVE (done at the correction) |
| FR11 | the presented fields are compared with the verdict's: a client that changes its request while it is offered gets no acceptance on the other request's verdict | RP-2, RP-3 | T4 on the PRESENTED fields with `OWNPR = 1`; seeded bug (the comparison removed) | INDUCTIVE |
| FR12 | composed: the DMA-OUT path under ownership and the table with the two-port L1 (bound 12) at mode 11 | DA-1, DA-2 | the bounded harnesses of stage d with the parameters | BOUNDED |
| FR13 | the modes off: the default build is the stage-d default build | - | XD3 again (1,200 runs) and the unit suite | identical records |

The three timeout records of stage d are kept as they are (`results/pe1_5d/formal/ownl1.json`); no check of this refinement restarts them.

## 4. Budgets

| item | budget |
|---|---|
| formal, per solver check | 3,600 s; a timeout is unresolved and is not run again |
| formal, refinement total | 12 h of wall clock (docs/69). Planned: the table in 4 modes x 3 configurations, the guard variant B in 2 control modes, the two bounded compositions at mode 11 (the path: 2 checks; the two-port L1 at bound 12: 2 checks), about 14 seeded bugs: about 35 checks. Ledger: `results/pe1_5d1/formal/ledger.jsonl` |
| simulation | XR1 320 unit runs; XR4 at most 50 RTL workload runs at 64 x 64; XD3 again |
| synthesis | at most 24 jobs |

Stop rule: a material interface change towards the L0, an unresolved safety problem or a new resource-dependency cycle stops the refinement and is reported.
