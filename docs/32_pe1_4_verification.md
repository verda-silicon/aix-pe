# 32. PE-1.4 verification: unit bench, protocol pair, formal checks, seeded bugs

> Every table below is generated from `results/pe1_4/`. Evidence classes: RTL-SIMULATED (Verilator), FORMAL-BOUNDED and
> FORMAL-INDUCTIVE (yosys-smtbmc with z3, on reduced-size instances), MODEL where the behavioural L1 model of PE-1.3 is the reference.
> A bounded result is a result up to its depth; it is never reported as a proof.

## Counts

<!-- GEN:pe14_counts -->
| stage | planned upper bound | in the manifest | run | pass |
|---|---|---|---|---|
| S0 unit grid | 400 | 400 | 400 | 400 |
| S0 directed (beside the grid) | - | 20 | 20 | 20 |
| S1 L1 design space | 1500 | 910 | 910 | 910 |
| S2 integrated, reduced scale | 400 | 165 | 165 | 165 |
| S3 integrated, target scale | 60 | 52 | 52 | 51 |
| S3 added after the first results | - | not in the manifest | 4 | 4 |
| held out | 40 | 12 | 12 | 12 |
<!-- /GEN -->

## Unit bench (stage S0)

`sim/top/l1_unit_top.sv` under `sim/cpp/l1_sim.cpp`; driver `tools/l1_unit.py`. The bench holds its own byte model of the memory.
A program is a list of read and write requests of every port, with the dependencies that make its result independent of timing: a
read waits for every earlier write of its words; a write waits for every earlier read of its words and for every earlier write of
them on another port; two writes of one port are ordered by the stream. Checked in every run: every offered read word (data, order,
count); every acknowledgment (order, identifier, epoch, not before the last word was taken, and the bank contents of the request's
words in the cycle of the acknowledgment); one link monitor and two count / take monitors per port; every limit and capacity; the
complete final image against the bench's model and, a second time, against a reference computed in Python from the program alone.

The grid takes every parameter of docs/30 through its range:

<!-- GEN:pe14_unit_values -->
| parameter | values built and run in the unit grid |
|---|---|
| NB | 1, 2, 4, 8, 16 |
| DEPTH | 16, 32, 64, 128, 256, 512, 1024 |
| WB | 1, 8, 16, 32, 64 |
| MASKG | 1, 8, 64 |
| TP | 0, 1 |
| RLAT | 1, 2 |
| NP | 1, 2, 3 |
| NI | 1, 2, 4, 8 |
| NO | 1, 2, 4, 8 |
| NLR | 1, 2, 4, 8 |
| NLW | 1, 2, 4, 8 |
| RQ | 1, 2, 4, 8, 16 |
| WQ | 1, 2, 4, 8, 16 |
| RB | 2, 4, 8, 16, 64, 256 |
| WF | 2, 4, 8, 16, 64, 256 |
| POL | 0, 1, 2, 3 |
| BND | 4, 16 |
<!-- /GEN -->

<!-- GEN:pe14_unit_grid -->
| point | banks x words x bytes | ports | 1R1W | read latency | link in / out | lanes rd / wr | requests rd / wr | store / FIFO | policy | runs | pass | words read | words written |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| centre | 4 x 64 x 8 | 1 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| NB1 | 1 x 256 x 8 | 1 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| NB2 | 2 x 128 x 8 | 1 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| NB8 | 8 x 32 x 8 | 1 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| NB16 | 16 x 16 x 8 | 1 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| WB1 | 4 x 64 x 1 | 1 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5488 | 4999 |
| WB16 | 4 x 64 x 16 | 1 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| WB32 | 4 x 64 x 32 | 1 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| WB64 | 4 x 64 x 64 | 1 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| WB8_MASKG8 | 4 x 64 x 8 (mask per 8 B) | 1 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| WB64_MASKG64 | 4 x 64 x 64 (mask per 64 B) | 1 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| TP0 | 4 x 64 x 8 | 1 | no (1RW) | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| TP0_RLAT2 | 4 x 64 x 8 | 1 | no (1RW) | 2 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| RLAT2 | 4 x 64 x 8 | 1 | yes | 2 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| NI1_NO1 | 4 x 64 x 8 | 1 | yes | 1 | 1 / 1 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| NI2_NO2 | 4 x 64 x 8 | 1 | yes | 1 | 2 / 2 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| NI8_NO8 | 4 x 64 x 8 | 1 | yes | 1 | 8 / 8 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| NLR1 | 4 x 64 x 8 | 1 | yes | 1 | 4 / 4 | 1 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 4284 | 3722 |
| NLR2 | 4 x 64 x 8 | 1 | yes | 1 | 4 / 4 | 2 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 4548 | 3980 |
| NLR8 | 4 x 64 x 8 | 1 | yes | 1 | 4 / 4 | 8 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 6168 | 5744 |
| NLW1 | 4 x 64 x 8 | 1 | yes | 1 | 4 / 4 | 4 / 1 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| NLW2 | 4 x 64 x 8 | 1 | yes | 1 | 4 / 4 | 4 / 2 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| NLW8 | 4 x 64 x 8 | 1 | yes | 1 | 4 / 4 | 4 / 8 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| RQ1_WQ1 | 4 x 64 x 8 | 1 | yes | 1 | 4 / 4 | 4 / 4 | 1 / 1 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| RQ2_WQ2 | 4 x 64 x 8 | 1 | yes | 1 | 4 / 4 | 4 / 4 | 2 / 2 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| RQ8_WQ8 | 4 x 64 x 8 | 1 | yes | 1 | 4 / 4 | 4 / 4 | 8 / 8 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| RQ16_WQ16 | 4 x 64 x 8 | 1 | yes | 1 | 4 / 4 | 4 / 4 | 16 / 16 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| RB4 | 4 x 64 x 8 | 1 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 4 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| RB8 | 4 x 64 x 8 | 1 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 8 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| RB64 | 4 x 64 x 8 | 1 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 64 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| RB256 | 4 x 64 x 8 | 1 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 256 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| WF4 | 4 x 64 x 8 | 1 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 4 | R1 | 8 | 8 | 5112 | 4568 |
| WF8 | 4 x 64 x 8 | 1 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 8 | R1 | 8 | 8 | 5112 | 4568 |
| WF64 | 4 x 64 x 8 | 1 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 64 | R1 | 8 | 8 | 5112 | 4568 |
| WF256 | 4 x 64 x 8 | 1 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 256 | R1 | 8 | 8 | 5112 | 4568 |
| NP2_POL0 | 4 x 64 x 8 | 2 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R0 | 8 | 8 | 5112 | 4568 |
| NP2_POL1 | 4 x 64 x 8 | 2 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| NP2_POL2 | 4 x 64 x 8 | 2 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R2 | 8 | 8 | 5112 | 4568 |
| NP2_POL3 | 4 x 64 x 8 | 2 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R3 bound 16 | 8 | 8 | 5112 | 4568 |
| NP2_TP0_POL1 | 4 x 64 x 8 | 2 | no (1RW) | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| NP2_TP0_POL3_BND4 | 4 x 64 x 8 | 2 | no (1RW) | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R3 bound 4 | 8 | 8 | 5112 | 4568 |
| NP3_TP0_POL1 | 4 x 64 x 8 | 3 | no (1RW) | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| NP3_POL3 | 4 x 64 x 8 | 3 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R3 bound 16 | 8 | 8 | 5112 | 4568 |
| NP2_TP0_RLAT2_NB2 | 2 x 128 x 8 | 2 | no (1RW) | 2 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| small_NB2_lanes4 | 2 x 128 x 8 | 1 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| NB1_TP0_lanes4 | 1 x 256 x 8 | 1 | no (1RW) | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5112 | 4568 |
| NLR8_NLW8_NB4 | 4 x 64 x 8 | 1 | yes | 1 | 8 / 8 | 8 / 8 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 6168 | 5744 |
| min | 1 x 64 x 8 | 1 | yes | 1 | 1 / 1 | 1 / 1 | 1 / 1 | 2 / 2 | R1 | 8 | 8 | 940 | 907 |
| deep | 8 x 1024 x 8 | 1 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5508 | 4868 |
| target_like | 8 x 512 x 64 | 1 | yes | 1 | 4 / 4 | 4 / 4 | 4 / 4 | 16 / 16 | R1 | 8 | 8 | 5508 | 4868 |
<!-- /GEN -->

Eight seeded programs per point (mixed, read-only and write-only; short and long requests; partial last words; overlapping regions;
runtime limits and widths below the build's; consumers and producers that stall by window and at random).

Directed tests, beside the grid:

<!-- GEN:pe14_unit_directed -->
| directed test | ports | 1R1W | requests | cycles | resets | illegal flag (seen / expected) | final image = reference | passed |
|---|---|---|---|---|---|---|---|---|
| illegal_zero_words_and_range | 1 | yes | 7 | 19 | 0 | [1] / [1] | yes | yes |
| illegal_misaligned_address | 1 | yes | 2 | 12 | 0 | [1] / [1] | yes | yes |
| legal_twin_of_the_illegal_program | 1 | yes | 3 | 14 | 0 | [0] / [0] | yes | yes |
| same_address_writes_under_contention_1rw | 2 | no | 271 | 695 | 0 | [0, 0] / [0, 0] | yes | yes |
| same_address_writes_under_contention_1rw_2banks | 2 | no | 271 | 1175 | 0 | [0, 0] / [0, 0] | yes | yes |
| same_address_writes_under_contention_1r1w | 2 | yes | 271 | 368 | 0 | [0, 0] / [0, 0] | yes | yes |
| same_address_writes_under_contention_1rw_static | 2 | no | 271 | 694 | 0 | [0, 0] / [0, 0] | yes | yes |
| same_address_writes_under_contention_1rw_3ports | 3 | no | 271 | 695 | 0 | [0, 0, 0] / [0, 0, 0] | yes | yes |
| reset_in_flight_early_1r1w | 1 | yes | 50 | 231 | 1 | [0] / not checked | not applicable (a reset drops unfinished writes) | yes |
| reset_in_flight_early_1rw_2ports_lat2 | 2 | no | 50 | 1816 | 1 | [0, 0] / not checked | not applicable (a reset drops unfinished writes) | yes |
| reset_in_flight_mid_1r1w | 1 | yes | 50 | 684 | 1 | [0] / not checked | not applicable (a reset drops unfinished writes) | yes |
| reset_in_flight_mid_1rw_2ports_lat2 | 2 | no | 50 | 846 | 1 | [0, 0] / not checked | not applicable (a reset drops unfinished writes) | yes |
| reset_in_flight_late_1r1w | 1 | yes | 50 | 189 | 1 | [0] / not checked | not applicable (a reset drops unfinished writes) | yes |
| reset_in_flight_late_1rw_2ports_lat2 | 2 | no | 50 | 247 | 1 | [0, 0] / not checked | not applicable (a reset drops unfinished writes) | yes |
| reset_in_flight_twice_1r1w | 1 | yes | 50 | 336 | 2 | [0] / not checked | not applicable (a reset drops unfinished writes) | yes |
| reset_in_flight_twice_1rw_2ports_lat2 | 2 | no | 50 | 455 | 2 | [0, 0] / not checked | not applicable (a reset drops unfinished writes) | yes |
| consumer_stalls_500_cycles | 1 | yes | 40 | 3783 | 0 | [0] / [0] | yes | yes |
| long_requests | 1 | yes | 4 | 6011 | 0 | [0] / [0] | yes | yes |
| one_request_outstanding | 2 | yes | 60 | 455 | 0 | [0, 0] / [0, 0] | yes | yes |
| narrow_runtime_width | 1 | yes | 60 | 367 | 0 | [0] / [0] | yes | yes |
<!-- /GEN -->

The reset tests check that the run recovers and that nothing of the time before a reset appears after it; the writes a reset cut are
not predictable from the program, so their final image is read back and not compared.

## Protocol pair on the RTL L1

The twenty protocol scenarios of PE-1.3 (`tools/bidir.py`: unchanged stimuli, the C++ driver and the SystemVerilog bench, the reference
checker of contract version 2) on hardware points with `L1 = 1` (`tools/pe1_4_protocol.py`). The two logs must be identical byte for
byte. Two things differ from PE-1.3 and are stated here: the checker matches L1 commits by address and byte count (the RTL writes a
request's words oldest first per bank, not in one order over all banks: docs/31); and the scenario `reset_stale_acknowledgment`
expects no ignored acknowledgment, because it needs an L1 that keeps acknowledging across a reset of the PE, which the RTL L1, a
legal L1, does not do. The PE-1.3 logs with the behavioural model are unchanged (checked against the PE-1.3 record by its own step).

<!-- GEN:pe14_protocol -->
| hardware point | L1 banks | 1R1W | read latency | ports | lanes | store / FIFO | requests | policy | scenarios | pass | C++ log = SV log | words into L0 | words out of L0 | resets | monitor violations (legal scenarios) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| l1_8_banks_1r1w | 8 | yes | 1 | 1 | 4 | 16 / 16 | 4 | R1 | 20 | 20 | 20 | 793 | 1203 | 2 | 0 |
| l1_4_banks_1rw_latency_2 | 4 | no | 2 | 1 | 4 | 16 / 16 | 4 | R1 | 20 | 20 | 20 | 793 | 1203 | 2 | 0 |
| l1_2_banks_1rw_two_ports_r3 | 2 | no | 1 | 2 | 4 | 16 / 16 | 4 | R3 | 20 | 20 | 20 | 793 | 1171 | 2 | 0 |
| l1_16_banks_narrow_buffers_tagged_read_out | 16 | yes | 1 | 1 | 4 | 4 / 4 | 2 | R1 | 20 | 20 | 20 | 793 | 1187 | 2 | 0 |
| l1_2_lanes | 8 | yes | 1 | 1 | 2 | 8 / 8 | 4 | R1 | 20 | 20 | 20 | 793 | 1191 | 2 | 0 |
<!-- /GEN -->

## Formal checks

`formal/pe1_4.py`, harnesses in `formal/pe1_4/`. Sizes are reduced (two to four lanes, stores of four words, two requests, one- or
two-byte words, two to four banks); an inductive result holds for every reachable state of that instance under the assumptions the
harness states, and says nothing about another size.

**Interconnect** (F7). Grant rules and response timing by induction with every lane request free; the data of a response for a
symbolic word bounded (the harness's copy of the word is not tied to the bank in an arbitrary state).

<!-- GEN:pe14_formal_xbar -->
_no data: the step has not been run_
<!-- /GEN -->

**Read channel** (F1 to F3, F11). The reservation invariant is stated inside `l1_rd.v` and proved with every input free. It assumes of
the memory only what the interconnect is shown to do above: a granted read returns after the read latency with its tag. The stream's
data and order are checked against a reference model over a symbolic memory, bounded.

<!-- GEN:pe14_formal_rd -->
_no data: the step has not been run_
<!-- /GEN -->

**Write channel** (F3 to F6, F11). The counting invariant is stated inside `l1_wr.v` and proved with every input free: from it, an
acknowledgment is given only when every word of the request was granted its bank write. Address, mask and stream order are checked
on a symbolic word of the bank together with the link monitor, bounded.

<!-- GEN:pe14_formal_wr -->
_no data: the step has not been run_
<!-- /GEN -->

**Bank arbiter at the L1's client counts** (F8). The module is PE-1.3's, unchanged; the client counts are the L1's (two, four and six
channels). The waiting bounds hold under two assumptions: the bank is used in every cycle in which somebody asks, and a request
persists until granted. R0 and R2 give no bound to every client: shown by counterexample, as in PE-1.3.

<!-- GEN:pe14_formal_arb -->
_no data: the step has not been run_
<!-- /GEN -->

**The subsystem, small** (F9 to F11). `l1_top` with one port: the link monitor's checks as assertions, and a write followed by a read
of a symbolic word.

<!-- GEN:pe14_formal_top -->
_no data: the step has not been run_
<!-- /GEN -->

### What the formal results do not say

- No liveness and no global deadlock freedom. Forward progress rests on two proved facts (a response always has a place; the FIFO
  takes only what it can hold) and is observed in simulation, not proved.
- The read stream's data and order (F2), the write address and mask (F6) and the round trip (F9) are bounded.
- The inductive invariants are proved at the sizes of the table. The argument does not depend on the size, but no parameterized
  proof exists.
- The read channel's invariant assumes the response timing of the interconnect; the composition of the two inductive results is by
  this assume / guarantee pair, not by one proof of `l1_top`.
- With the R3 arbiter in a formal run, the arbiter's own formal block assumes that a request persists until granted; the channels
  do that, and the R1 runs do not need it.

## Seeded bugs

Sixteen mutations of the L1 RTL (`tools/pe1_4_bugs.py`), one or more per obligation of docs/31. Each must be detected in simulation
(the unit bench at named points, or a directed test) while the original passes the same stimulus, and each must make its named
formal check fail from reset.

<!-- GEN:pe14_bugs -->
| mutation | what it does | obligation | detected in simulation by | first message | formal check that fails on it | bounded result (step) |
|---|---|---|---|---|---|---|
| rd_window_ignored | a read is issued although its place in the reorder store is not free | O-1 (a), F1 | unit bench, point RB4, seed 12 | cycle 9: read op 0 word 4 differs from the expected data | - | - |
| rd_one_word_too_many | a read request is answered with one word more than asked | E-1 (a) | unit bench, point centre, seed 12 | cycle 5 port 0: a word is offered that no read request owes | - | - |
| rd_taken_word_stays | a word taken on the stream stays valid in the store (duplicate) | E-1 (a), E-2 | unit bench, point centre, seed 12 | cycle 11 port 0: 19 words stored or in flight in the reorder store | - | - |
| rd_last_word_bytes | one byte too many of a partial last word is sent | O-1 (a) (data) | unit bench, point centre, seed 12 | cycle 45: read op 6 word 7 differs from the expected data | - | - |
| rd_runtime_limit_ignored | the runtime limit of outstanding read requests is ignored | C-4 | directed test one_request_outstanding | cycle 4 port 0: 2 read requests outstanding | - | - |
| rd_stale_after_reset | words stored before a reset are offered after it | R-1 | directed test reset_in_flight_mid_1r1w | cycle 64 port 0: a word is offered that no read request owes | - | - |
| wr_ack_one_word_early | a write request is acknowledged while one word is not yet in the bank | T-1, T-2 | unit bench, point centre, seed 12 | cycle 136: write op 23 acknowledged, word 5 is not in the bank | - | - |
| wr_ack_wrong_identifier | the acknowledgment carries the identifier of another request | I-1, O-3 (a) | unit bench, point centre, seed 12 | cycle 10: the acknowledgment of write op 1 carries another identifier or epoch | - | - |
| wr_fifo_overflow | words are taken although the receive FIFO has no place | C-3 | unit bench, point WF4, seed 13 | cycle 51 port 0: 5 words in the receive FIFO | - | - |
| wr_take_without_request | words are taken that no accepted request expects | C-3, O-2 | unit bench, point NP2_POL1, seed 14 | port 1: link monitor check 2 violated 12 times | - | - |
| wr_partial_word_mask | a partial last word is written whole | C-2 | unit bench, point centre, seed 12 | cycle 116: read op 14 word 75 differs from the expected data | - | - |
| wr_address_of_word | the words of one cycle are written to one address | C-2 | unit bench, point centre, seed 12 | cycle 12: write op 5 acknowledged, word 0 is not in the bank | - | - |
| wr_runtime_limit_ignored | the runtime limit of outstanding write requests is ignored | C-4 | directed test one_request_outstanding | cycle 9 port 1: 2 write requests outstanding | - | - |
| xbar_write_order | two words of one channel for one bank are written lowest lane first instead of oldest first | C-2 (stream order) | directed test same_address_writes_under_contention_1rw | cycle 376: write op 224 acknowledged, word 0 is not in the bank | - | - |
| xbar_single_port_two_accesses | a single-port bank is read and written in one cycle | MO, F7 | unit bench, point TP0, seed 12 | cycle 10: read op 2 word 0 differs from the expected data | - | - |
| xbar_response_tag_stage | with read latency 2 a response carries the tag of the following grant | O-1 (a) | unit bench, point RLAT2, seed 12 | cycle 6: read op 0 word 0 differs from the expected data | - | - |
<!-- /GEN -->

## Audit of the L1 RTL (acceptance criteria 5 and 6)

A text and interface audit (`tools/pe1_4.py audit`): product, interconnect and memory-technology words in the five RTL files, apart
for code and comments; matrix-engine parameter names; what the top gives the L1.

<!-- GEN:pe14_audit -->
| file | module | parameters | instantiates | product or technology words in code | in comments | matrix-engine parameters named |
|---|---|---|---|---|---|---|
| rtl/l1/l1_top.v | l1_top | NB, DEPTH, WB, MASKG, TP, RLAT, NP, NI, NO, NLR, NLW, RQ, WQ, RB, WF, POL, BND, AW, TGW, IW, OW, LBW, MKW, FWW, FPW, SBW | l1_rd, l1_wr, l1_xbar | 0 | line 7: "//   dimension, a model, an interconnect or a die." | 0 |
| rtl/l1/l1_rd.v | l1_rd | WB, NI, NLR, RQ, RB, AW, TGW, IW, LBW, SQ, QPW, SBW | - | 0 | none | 0 |
| rtl/l1/l1_wr.v | l1_wr | WB, NO, NLW, WQ, WF, AW, MASKG, OW, LBW, MKW, FWW, QPW, FPW, SBW | - | 0 | none | 0 |
| rtl/l1/l1_xbar.v | l1_xbar | NB, WB, DEPTH, MASKG, TP, RLAT, NP, NLR, NLW, TGW, POL, BND, AW, TR, TW, MKW, BWD, DW, FWW, NCA | l0_rarb, l1_bank | 0 | none | 0 |
| rtl/l1/l1_bank.v | l1_bank | DEPTH, AW, WB, MASKG, RLAT, TP | - | 0 | none | 0 |
<!-- /GEN -->

## Regression of the earlier phases

The historical suites on the default subsystem (`L1 = 0`), both harnesses, against the PE-1.3 record; then the experiments and formal
sets of PE-0 to PE-1.3 with their own tools and committed records. Nothing is written into their result directories.

<!-- GEN:pe14_regression -->
_no data: the step has not been run_
<!-- /GEN -->

<!-- GEN:pe14_earlier -->
_no data: the step has not been run_
<!-- /GEN -->
