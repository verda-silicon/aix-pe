# 26. L0 read arbitration with three read clients

`rtl/memory/l0_rarb.v` (one instance per bank), inside `rtl/memory/l0_banked_rx.v`. Experimental: four candidate policies, none frozen.
The write arbitration (W3, `l0_warb`) is untouched. Rules RA1 to RA3 of `spec/memory_contract_v2.yaml` (docs/25).

## Why a second interconnect file

`rtl/memory/l0_banked.v` is imported from aix-arch and is not edited (provenance check). `l0_banked_rx.v` is a copy of it whose write side,
bank types and flags are the same text, and whose read side differs in four points: the read / read choice per bank is an instance of
`l0_rarb`; a third read client with its own lane count (the read-out engine, after the matrix readers and the vector client); read latencies
of 1, 2 and 4 cycles; a tag width of its own. The top selects it with `L0RX = 1`; the default is the imported file, and every historical
configuration builds exactly what it built before.

That the copy is a faithful one is measured, not asserted: on the two-client workloads of PE-1.2, policy R0 against `L0RARB = 0` and policy
R2 against `L0RARB = 1`, every counter and every raw output file of the C++ harness is compared.

<!-- GEN:pe13_rx -->
| base | imported interconnect | extended interconnect | cycles (imported) | cycles (extended) | counters compared | different | raw files compared | different | identical |
|---|---|---|---|---|---|---|---|---|---|
| r8_fresh_post_b4 | L0RARB 0 | R0 | 517 | 517 | 331 | 0 | 8 | 0 | True |
| r8_fresh_post_b4 | L0RARB 1 | R2 | 525 | 525 | 331 | 0 | 8 | 0 | True |
| r8_split_post2_b4 | L0RARB 0 | R0 | 523 | 523 | 331 | 0 | 8 | 0 | True |
| r8_split_post2_b4 | L0RARB 1 | R2 | 584 | 584 | 331 | 0 | 8 | 0 | True |
| r8_irregular_red_b4 | L0RARB 0 | R0 | 243 | 243 | 331 | 0 | 8 | 0 | True |
| r8_irregular_red_b4 | L0RARB 1 | R2 | 235 | 235 | 331 | 0 | 8 | 0 | True |
| r8_chain_b4 | L0RARB 0 | R0 | 655 | 655 | 331 | 0 | 8 | 0 | True |
| r8_chain_b4 | L0RARB 1 | R2 | 655 | 655 | 331 | 0 | 8 | 0 | True |
| r16_b8_w3 | L0RARB 0 | R0 | 1874 | 1874 | 355 | 0 | 8 | 0 | True |
| r16_b8_w3 | L0RARB 1 | R2 | 1874 | 1874 | 355 | 0 | 8 | 0 | True |
| r16_b4_w3 | L0RARB 0 | R0 | 2500 | 2500 | 320 | 0 | 8 | 0 | True |
| r16_b4_w3 | L0RARB 1 | R2 | 2500 | 2500 | 320 | 0 | 8 | 0 | True |
<!-- /GEN -->

## Policies

Per bank and cycle one read is granted (RA2): to a request of the client the policy selects, to that client's lowest asking lane. A client
*asks* a bank when one of its lanes holds a request for a word of that bank; a lane keeps its request and its address until it is granted (RA1).

| Policy | Rule per bank | State per bank |
|---|---|---|
| R0 | the existing policy with a third client: the lowest client first, or the highest first while a pointer bit is set; the bit flips after every grant another client also asked for | 1 bit |
| R1 | round robin: the client after the one granted last is first | a client index |
| R2 | static priority: matrix readers, then the vector client, then the read-out | none |
| R3 | runtime priority levels (`cfg_rpm` matrix, `cfg_rpgc` / `cfg_rpgi` critical / independent vector operation, `cfg_rpd` read-out; 0 first) with a bound: a client that has asked for `L0RBND` cycles goes before every level, the oldest first. This is `l0_warb`, the write arbiter, instantiated unchanged | an age per client |

The criticality hint of a vector operation (one bit per operation, as for the write side) selects between the two vector levels while the
operation is in progress.

## What can be said about waiting

Under two assumptions, stated in the module and in the formal check: **the bank reads in every cycle in which somebody asks** (a 1R1W bank
that accepts every cycle), and **a request persists until it is granted**. Then:

| Policy | Bound on the wait of a request for a bank | Status |
|---|---|---|
| R1 | clients - 1 cycles | proved by induction (below) |
| R3 | `L0RBND` + clients - 1 cycles, whatever the levels are in any cycle | proved by induction |
| R2 | matrix readers: 0. Vector client and read-out: **none** | the first proved; for the others a counterexample is shown |
| R0, two clients (the subsystem before PE-1.3) | 1 cycle | proved by induction |
| R0, three clients | **the middle client (the vector client) has none**: the first and the last can alternate for ever. For the first and the last client no bound was proved or refuted here | a counterexample is shown for the middle client |

<!-- GEN:pe13_formal_rarb -->
| check | what is checked (reduced size) | bounded | depth | induction | seconds (bounded / induction) |  |
|---|---|---|---|---|---|---|
| rarb_safety_R0 | R0, 3 clients, bank free to refuse: at most one client selected, only one that asks, somebody whenever somebody asks | PASS | 20 | PASS (k = 1) | 0.1 / 0.1 | as expected |
| rarb_safety_R1 | R1: the same safety | PASS | 20 | PASS (k = 1) | 0.1 / 0.1 | as expected |
| rarb_safety_R2 | R2: the same safety | PASS | 20 | PASS (k = 1) | 0.1 / 0.0 | as expected |
| rarb_safety_R3 | R3 (bound 4): the same safety | PASS | 20 | PASS (k = 1) | 0.3 / 0.1 | as expected |
| rarb_wait_R1 | R1, 3 clients: no client waits more than NC - 1 = 2 cycles (the bank reads whenever somebody asks; requests persist) | PASS | 24 | PASS (k = 1) | 0.4 / 0.1 | as expected |
| rarb_wait_R1_4 | R1, 4 clients: no client waits more than 3 cycles | PASS | 24 | PASS (k = 1) | 0.5 / 0.1 | as expected |
| rarb_wait_R3_b4 | R3, 3 clients, bound 4: no client waits more than BND + NC - 1 = 6 cycles, whatever the levels are in any cycle | PASS | 30 | PASS (k = 9) | 0.7 / 0.1 | as expected |
| rarb_wait_R3_b16 | R3, 3 clients, the candidate's bound 16: no client waits more than 18 cycles | PASS | 40 | PASS (k = 21) | 2.2 / 0.1 | as expected |
| rarb_wait_R3_b16_4 | R3, 4 clients (two matrix readers, vector client, read-out), bound 16: no client waits more than 19 cycles | PASS | 40 | PASS (k = 22) | 4.9 / 0.1 | as expected |
| rarb_wait_R2_matrix | R2: the first client (the matrix readers) never waits | PASS | 24 | PASS (k = 1) | 0.1 / 0.0 | as expected |
| rarb_wait_R0_two_clients | R0 with two clients (the subsystem before PE-1.3): no client waits more than one cycle | PASS | 24 | PASS (k = 1) | 0.1 / 0.0 | as expected |
| rarb_nobound_R2_others | FINDING: R2 gives the vector client and the read-out no bound: a counterexample in which one of them waits more than 40 cycles | FAIL | 46 | - | 1.0 / - | as expected |
| rarb_nobound_R0_middle | FINDING: R0 with three clients gives the middle client (the vector client) no bound: a counterexample in which it waits more than 40 cycles while the first and the last alternate | FAIL | 46 | - | 1.5 / - | as expected |
<!-- /GEN -->

These are statements about **one bank's arbiter under its assumptions**. They say nothing about a client that is not asking because *its*
producer is stalled, nothing about a single-port bank or one that does not accept every cycle, and nothing about the system: **no global
deadlock freedom is claimed.** The possible dependency cycles of docs/15 gain these, with the condition under which each cannot close
(an obligation of the schedule or of the configuration, not enforced by hardware):

| Cycle | Why it could stall | Condition for forward progress |
|---|---|---|
| Read-out <- bank grants <- read arbitration <- matrix readers / vector client | under R2, or R0 for the middle client, a lower client can wait for ever at a busy bank | R1 or R3 (a bound exists), or traffic that leaves the bank free |
| Matrix operand read <- bank grants <- read arbitration <- read-out | under R1 the matrix loses a share of every contested bank | R3 with the matrix at the first level: the read-out is served ahead of it only when it has waited the bound |
| Tile start <- result buffer released <- read-out complete <- L1 commit <- destination | a tile that reuses a result buffer waits for the read-out of that buffer | release by source release instead of by completion; a destination that eventually commits |
| Read-out issue <- free slot <- egress stream <- destination | a destination that stops taking words stops the issue when the response store is full; no read is outstanding without a slot (RS1), so nothing is lost | the destination eventually takes words |
| L1 acknowledgment <- commit <- words <- read-out | a descriptor whose acknowledgment never comes is never complete, and `DOCQ` started descriptors block the next start | the destination acknowledges every request it accepted |

## Four kinds of waiting, counted apart

| Kind | Where | Counter of the C++ harness (`BD` lines) |
|---|---|---|
| Arbitration wait | a lane asks, the bank read is granted to another client | `dma_out_arbitration_wait_lane_cycles`; per client `read_<client>_wait_bank_cycles`, `read_<client>_wait_max`, histogram `read_<client>_wait_hist_*` |
| Bank conflict within the client | two lanes of the read-out name one bank; one waits for the other | `dma_out_own_bank_conflict_lane_cycles` |
| Credit wait | a word of the descriptor in progress has a free lane and no free slot of the response store | `dma_out_credit_wait_cycles` |
| Downstream backpressure | words are presented on the egress stream and not taken; by reason: destination unavailable, receive FIFO full, no write request accepted | `egress_backpressure_cycles`, `egress_stall_*` |

Head-of-line cycles (the response store holds words, none can be presented because the next word in stream order has not arrived) are
counted too (`egress_head_of_line_cycles`): they are a consequence of strict stream order (RS3), which this phase does not relax.

## Measured

Screening with the cycle model (synthetic traffic of the two other clients; `matrix_two_banks` is the adversarial family in which both ask
two banks in every cycle):

<!-- GEN:pe13_screen_policy -->
| traffic of the other clients (model) | policy | finished | read-out words / cycle | matrix rate / rate without read-out | longest wait: matrix | vector | read-out | issue waits for a slot (cycles) |
|---|---|---|---|---|---|---|---|---|
| no_other_reader | R0 | 2 of 2 | 2.383 |  | 0 | 0 | 0 | 0 |
| matrix_light | R0 | 2 of 2 | 2.3 | 0.963 | 1 | 0 | 1 | 0 |
| matrix_heavy | R0 | 2 of 2 | 2.096 | 0.858 | 1 | 0 | 1 | 0 |
| matrix_and_vector | R0 | 2 of 2 | 2.096 | 0.892 | 1 | 3 | 1 | 0 |
| matrix_two_banks | R0 | 2 of 2 | 2.383 | 0.844 | 1 | 15 | 0 | 0 |
| no_other_reader | R1 | 2 of 2 | 2.383 |  | 0 | 0 | 0 | 0 |
| matrix_light | R1 | 2 of 2 | 2.199 | 1.007 | 0 | 0 | 1 | 0 |
| matrix_heavy | R1 | 2 of 2 | 1.801 | 0.955 | 1 | 0 | 1 | 0 |
| matrix_and_vector | R1 | 2 of 2 | 1.972 | 1.063 | 1 | 1 | 2 | 0 |
| matrix_two_banks | R1 | 2 of 2 | 1.968 | 0.721 | 1 | 1 | 1 | 0 |
| no_other_reader | R2 | 2 of 2 | 2.383 |  | 0 | 0 | 0 | 0 |
| matrix_light | R2 | 2 of 2 | 2.199 | 1.007 | 0 | 0 | 1 | 0 |
| matrix_heavy | R2 | 2 of 2 | 1.791 | 0.992 | 0 | 0 | 1 | 0 |
| matrix_and_vector | R2 | 2 of 2 | 1.73 | 0.996 | 0 | 1 | 2 | 0 |
| matrix_two_banks | R2 | 0 of 2 |  | 1.0 | 0 | 1 | 59997 | 0 |
| no_other_reader | R3 bound 4 | 2 of 2 | 2.383 |  | 0 | 0 | 0 | 0 |
| matrix_light | R3 bound 4 | 2 of 2 | 2.199 | 1.007 | 0 | 0 | 1 | 0 |
| matrix_heavy | R3 bound 4 | 2 of 2 | 1.791 | 0.992 | 0 | 0 | 1 | 0 |
| matrix_and_vector | R3 bound 4 | 2 of 2 | 1.73 | 0.996 | 0 | 1 | 2 | 0 |
| matrix_two_banks | R3 bound 4 | 2 of 2 | 1.02 | 0.923 | 1 | 2 | 4 | 0 |
| no_other_reader | R3 bound 8 | 2 of 2 | 2.383 |  | 0 | 0 | 0 | 0 |
| matrix_light | R3 bound 8 | 2 of 2 | 2.199 | 1.007 | 0 | 0 | 1 | 0 |
| matrix_heavy | R3 bound 8 | 2 of 2 | 1.791 | 0.992 | 0 | 0 | 1 | 0 |
| matrix_and_vector | R3 bound 8 | 2 of 2 | 1.73 | 0.996 | 0 | 1 | 2 | 0 |
| matrix_two_banks | R3 bound 8 | 2 of 2 | 0.643 | 0.95 | 1 | 2 | 8 | 0 |
| no_other_reader | R3 bound 16 | 2 of 2 | 2.383 |  | 0 | 0 | 0 | 0 |
| matrix_light | R3 bound 16 | 2 of 2 | 2.199 | 1.007 | 0 | 0 | 1 | 0 |
| matrix_heavy | R3 bound 16 | 2 of 2 | 1.791 | 0.992 | 0 | 0 | 1 | 0 |
| matrix_and_vector | R3 bound 16 | 2 of 2 | 1.73 | 0.996 | 0 | 1 | 2 | 0 |
| matrix_two_banks | R3 bound 16 | 2 of 2 | 0.37 | 0.971 | 1 | 2 | 16 | 0 |
| no_other_reader | R3 bound 32 | 2 of 2 | 2.383 |  | 0 | 0 | 0 | 0 |
| matrix_light | R3 bound 32 | 2 of 2 | 2.199 | 1.007 | 0 | 0 | 1 | 0 |
| matrix_heavy | R3 bound 32 | 2 of 2 | 1.791 | 0.992 | 0 | 0 | 1 | 0 |
| matrix_and_vector | R3 bound 32 | 2 of 2 | 1.73 | 0.996 | 0 | 1 | 2 | 0 |
| matrix_two_banks | R3 bound 32 | 2 of 2 | 0.2 | 0.984 | 1 | 2 | 32 | 0 |
<!-- /GEN -->

Reduced-scale RTL, full workloads, every hardware point on the same experiments; the reference is R0:

<!-- GEN:pe13_reduced_hw -->
| hardware point | runs | pass | runs compared | matrix cycles / reference (mean) | worst | total cycles / reference (mean) | worst | matrix cycles waiting for L0 (sum) | longest read wait: matrix | vector | read-out | issue waits for a slot (cycles, sum) | stored + reserved (max) | read-out bytes per busy cycle (mean) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R0 (existing policy), ordered 16 | 14 | 14 | 14 | 1.0 | 1.0 | 1.0 | 1.0 | 2503 | 1 | 9 | 1 | 2132 | 16 | 15.62 |
| R1 round robin, ordered 16 | 14 | 14 | 14 | 1.003 | 1.0466 | 1.0044 | 1.0467 | 2717 | 2 | 2 | 2 | 2058 | 16 | 14.06 |
| R2 matrix first, ordered 16 | 14 | 14 | 14 | 0.9784 | 1.0321 | 0.9836 | 1.0281 | 1246 | 0 | 16 | 32 | 2091 | 16 | 11.84 |
| R3 bound 4, ordered 16 | 14 | 14 | 14 | 0.9882 | 1.0366 | 0.989 | 1.0362 | 1816 | 2 | 4 | 5 | 2071 | 16 | 12.45 |
| R3 bound 8, ordered 16 | 14 | 14 | 14 | 0.9854 | 1.0372 | 0.9872 | 1.0331 | 1592 | 2 | 8 | 9 | 2072 | 16 | 12.28 |
| R3 bound 16, ordered 16 | 65 | 65 | 14 | 0.9788 | 1.0321 | 0.9816 | 1.0281 | 1351 | 1 | 16 | 17 | 2074 | 16 | 11.99 |
| R3 bound 32, ordered 16 | 14 | 14 | 14 | 0.9784 | 1.0321 | 0.9813 | 1.0281 | 1246 | 0 | 18 | 32 | 2091 | 16 | 11.95 |
| R3 bound 16, tagged 16 | 14 | 14 | 14 | 0.9796 | 1.0321 | 0.9824 | 1.033 | 1353 | 1 | 16 | 17 | 2172 | 16 | 11.71 |
| R3 bound 16, tagged 8 + FIFO 8 | 14 | 14 | 14 | 1.0119 | 1.2303 | 1.0208 | 1.2342 | 1338 | 1 | 16 | 17 | 4503 | 8 | 9.72 |
| R3 bound 16, ordered 8 | 14 | 14 | 14 | 1.0451 | 1.3658 | 1.0574 | 1.39 | 1347 | 1 | 16 | 17 | 5937 | 8 | 9.45 |
| R3 bound 16, ordered 32 | 14 | 14 | 14 | 0.9777 | 1.0321 | 0.9799 | 1.0281 | 1349 | 1 | 16 | 17 | 1677 | 32 | 12.03 |
| R3 bound 16, ordered 16 + FIFO 16 | 14 | 14 | 14 | 0.9783 | 1.0321 | 0.9818 | 1.0298 | 1341 | 1 | 16 | 17 | 1688 | 16 | 11.71 |
<!-- /GEN -->

Target-scale RTL:

<!-- GEN:pe13_target_hw -->
| hardware point | runs | pass | runs compared | matrix cycles / reference (mean) | worst | total cycles / reference (mean) | worst | matrix cycles waiting for L0 (sum) | longest read wait: matrix | vector | read-out | issue waits for a slot (cycles, sum) | stored + reserved (max) | read-out bytes per busy cycle (mean) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R0 (existing policy), ordered 16 | 4 | 4 | 4 | 1.0 | 1.0 | 1.0 | 1.0 | 783 | 1 | 114 | 1 | 0 | 12 | 170.14 |
| R2 matrix first, ordered 16 | 4 | 4 | 4 | 0.9712 | 0.9935 | 0.976 | 0.9936 | 336 | 0 | 128 | 256 | 0 | 12 | 81.81 |
| R3 bound 16, ordered 16 | 14 | 14 | 4 | 0.9719 | 0.9948 | 0.9767 | 0.9948 | 490 | 2 | 16 | 17 | 0 | 12 | 81.9 |
| R3 bound 16, tagged 16 | 4 | 4 | 4 | 0.9719 | 0.9948 | 0.9767 | 0.9948 | 490 | 2 | 16 | 17 | 0 | 12 | 81.9 |
<!-- /GEN -->

Cost of one bank's arbiter (generic gates):

<!-- GEN:pe13_synth_arbiter -->
| job | what | payload bits | control and metadata flip-flops | GE with payload as flip-flops | GE without payload | longest path (NAND2 levels) | register to register | longest paths between port groups |
|---|---|---|---|---|---|---|---|---|
| rarb_R0_c3 | read arbiter of one bank, policy R0, 3 clients | 0 | 1 | 27 | 27 | 8 | 1 | request -> select: 8; registers -> select: 8; request -> registers: 6 |
| rarb_R0_c4 | read arbiter of one bank, policy R0, 4 clients | 0 | 1 | 40 | 40 | 10 | 10 | request -> registers: 10; registers -> registers: 10; registers -> select: 6 |
| rarb_R1_c3 | read arbiter of one bank, policy R1, 3 clients | 0 | 2 | 61 | 61 | 20 | 20 | registers -> registers: 20; request -> registers: 17; registers -> select: 14 |
| rarb_R1_c4 | read arbiter of one bank, policy R1, 4 clients | 0 | 2 | 100 | 100 | 22 | 22 | registers -> registers: 22; request -> registers: 21; registers -> select: 16 |
| rarb_R2_c3 | read arbiter of one bank, policy R2, 3 clients | 0 | 0 | 6 | 6 | 5 |  | request -> select: 5 |
| rarb_R2_c4 | read arbiter of one bank, policy R2, 4 clients | 0 | 0 | 10 | 10 | 5 |  | request -> select: 5 |
| rarb_R3_c3 | read arbiter of one bank, policy R3, 3 clients, bound 16 | 0 | 24 | 587 | 587 | 59 | 59 | registers -> registers: 59; request -> registers: 58; level -> registers: 53 |
| rarb_R3_c4 | read arbiter of one bank, policy R3, 4 clients, bound 16 | 0 | 32 | 825 | 825 | 75 | 75 | registers -> registers: 75; request -> registers: 74; registers -> select: 70 |
<!-- /GEN -->

Interpretation and the recommendation are in docs/27.
