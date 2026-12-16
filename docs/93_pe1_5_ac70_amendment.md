# 93. PE-1.5 AC-70: the exact final contract amendment, PROPOSED for approval

> Status: **PROPOSED TEXT, NOT APPLIED.** The owner approved the replacement IN PRINCIPLE (docs/90 item 3) and asked for the exact text. Until the text
> below is approved, AC-70 stays PARTIALLY SATISFIED and no contract document is changed. On approval the disposition is **SATISFIED UNDER AMENDED
> CONTRACT**; it is NOT satisfaction of the original criterion, and the original failed result stays on the record as it is. No solver was run for this
> document.

## 1. The original requirement and its failed threshold (unchanged, preserved)

- **AC-70** (docs/53): "Fairness of external traffic is measured under a hinted PE port and under a saturating external port, and compared with the proved
  bounds."
- **Threshold T6b** of the stage-f experiment (docs/77, set before the runs): "under round robin the largest single wait of any lane request is at most
  NC - 1 = 3 grants of its bank (the proved bound; a larger value is a FAILURE of the bound's assumptions and is reported as a finding)".
- **Result** (docs/78, XF6, single-port banks, two ports: NC = 4): **NOT MET.** Largest wait of one lane request: **4 cycles, a WRITE lane of the system
  port**; the PE's lanes 2 cycles; the largest wait of a CHANNEL at a bank 3. Owner: AC-70 PARTIALLY SATISFIED (docs/80, docs/85, docs/90).
- What was wrong with T6b, established in stage f.3: it applied the CHANNEL bound (PE-1.4: a channel that asks for a bank is granted within NC - 1 grants
  of that bank) to a LANE. For a write lane that is false: `lane_wait_write_*` reach a wait of NC cycles by a cover (table in section 5). The failed
  result is therefore a correct measurement against a wrong threshold; it is not reinterpreted as a pass.

## 2. Definitions

| term | definition |
|---|---|
| bank arbiter, its clients | per bank one arbiter (`rtl/memory/l0_rarb.v`, policy round robin, `L1POL = 1`). Client p is the READ channel of port p, client NP + p its WRITE channel (docs/30). With 1R1W banks (`L1TP = 1`) reads are arbitrated among the read channels and writes among the write channels; with single-port banks (`L1TP = 0`) all channels share the one access |
| **NC** | the number of clients of the arbiter that serves the lane's bank and direction: **NC = NP with 1R1W banks, NC = 2 NP with single-port banks** (NP = `L1NP`, the ports of the L1) |
| **NLW** | the write lanes of one write channel (`L1NLW`). NLR: the read lanes of one read channel (`L1NLR`). NB: the banks (`L1NB`) |
| lane request | a READ lane request: lane j of a read channel asserts its request for one word address (the lane's next word of the request on the lanes; the word is inside the reorder window; the port is not being flushed). A WRITE lane request: a write lane holds one word for one word address. A lane request names exactly one bank (address mod NB) and one word, and stays asserted for that word until it is granted or the port is flushed |
| eligible | a lane request is eligible for arbitration in every cycle in which it is asserted. Nothing else is required of it or of any other client |
| waiting cycle | a cycle in which the lane request is asserted and not granted. The WAIT of a lane request is the number of its waiting cycles; they are consecutive |
| granted | the bank is accessed for that lane in that cycle (a read: the word returns after the read latency; a write: the word is committed) |

## 3. The amendment: exact text

**(a) Threshold of AC-70's experiment** (docs/77 T6b; the criterion's own text in docs/53 is NOT changed):

> OLD: "under round robin the largest single wait of any lane request is at most NC - 1 = 3 grants of its bank".
>
> NEW: "under round robin (`L1POL = 1`) the wait of a READ lane request is at most NC - 1 cycles, provided NLR divides NB, and the wait of a WRITE lane
> request is at most NLW x NC - 1 cycles; NC, NLW, lane request and wait as defined in docs/93 section 2. A larger value is a failure and is reported as
> a finding."

**(b) Port contract, docs/39 section 9 ("What this contract does not give")**:

> OLD: "A latency bound for a request (L1-LAT, unchanged: only the arbiter's local wait bounds under their assumptions)."
>
> NEW: "A latency bound for a request (L1-LAT, unchanged). What exists are local ARBITRATION bounds under round robin, each for ONE LANE REQUEST and not
> for a request or an operation: a read lane request waits at most NC - 1 cycles (if NLR divides NB: then two lanes of one read channel never ask for the
> same bank); a write lane request waits at most NLW x NC - 1 cycles (inside a write channel the oldest word for a bank is written first, so a lane can
> stand behind at most NLW - 1 older words of its own channel, each served within the channel bound). NC is the number of channels at the bank's arbiter
> (NP with 1R1W banks, 2 NP with single-port banks). Both hold with nothing assumed of any client. They bound ARBITRATION SERVICE of one word; they do not
> bound the completion of a request, which also depends on its length, the receive FIFO, the read latency and the client's own supply and taking of
> words."

**(c) L1 description, docs/30 section "Arbitration"**, appended:

> "Under round robin, the bound per CHANNEL at a bank is NC - 1 grants (PE-1.4). Per LANE REQUEST it is NC - 1 cycles for a read lane (NLR dividing NB)
> and NLW x NC - 1 cycles for a write lane (docs/93)."

## 4. Arbitration service is not operation completion

The amended bounds say when ONE WORD of one lane gets its bank. They do not say when a request is acknowledged or a read delivered. For that, stage f.3
has CONDITIONAL lemmas on the channels (docs/87 group `l1svc`): with every lane request granted within G cycles, an offered and expected write word is
taken within G + 1 cycles, a write request that has all its words is acknowledged within (G + 2) WF + G + 1 cycles, and the next word of an outstanding
read is in the store within G + latency + 2 cycles. Joining them to the lane bounds and to the agent is the open obligation OB-8 (docs/92). The amendment
claims none of that.

## 5. Supporting inductive records

`formal/pe1_5d/lane_wait_fv.sv`: the real interconnect with its round-robin arbiters and the real channel of the port under test; every other lane, the
requests, the stream, the flush and the reset free; one symbolic lane; nothing assumed of any client. Asserted: reads `wait + (places from the bank's
pointer) <= NC - 1` and "two lanes of one read channel never ask for the same bank"; writes `wait + NC x (older lanes of the channel at the same bank) +
(places from the bank's pointer) <= NLW x NC - 1`. Records: `results/pe1_5f3/formal/lane.json`, files of commit `c12a9a0`.

| check | class | bound; induction | parameters | cover: read "wait = NC - 1" / write "wait = NC" | s |
|---|---|---|---|---|---|
| `lane_wait_write_1r1w` | INDUCTIVE | 10; k = 1 PASS | {"RD": 0} | reached at step 9 | 319 |
| `lane_wait_write_1rw` | INDUCTIVE | 10; k = 1 PASS | {"TP": 0, "RD": 0} | reached at step 9 | 422 |
| `lane_wait_write_1r1w_4_lanes` | INDUCTIVE | 10; k = 1 PASS | {"NLW": 4, "RD": 0} | reached at step 9 | 557 |
| `lane_wait_read_1r1w` | INDUCTIVE | 10; k = 1 PASS | {"RD": 1} | reached at step 5 | 90 |
| `lane_wait_read_1rw` | INDUCTIVE | 10; k = 1 PASS | {"TP": 0, "RD": 1} | reached at step 7 | 111 |
| `lane_wait_read_1rw_latency_2` | INDUCTIVE | 10; k = 1 PASS | {"TP": 0, "RLAT": 2, "RD": 1} | reached at step 7 | 133 |

**Limits of the proof, part of the amendment's scope:** reduced sizes (2 banks, 2 ports, 2 read lanes, 2 or 4 write lanes; read latency 1, and 2 in one
read check); the formulas are NOT checked at the candidate's sizes (8 banks, 4 lanes). The write bound NLW x NC - 1 is not shown tight (its cover was not
reached within 12 cycles and tightness is not claimed); the read bound is reached. Round robin only: under static levels (`L1POL = 4` with levels) a low
port can wait without bound (docs/78). The channel bound of PE-1.4 is cited, not rerun; the lane checks contain the same arbiter and do not rest on it.

**Experiment (unchanged data, read against the amended threshold):** XF6 / XF6B of stage f (docs/78), single-port banks, NP = 2 (NC = 4, NLW = 4):
amended thresholds 3 (read lanes) and 15 (write lanes); measured: PE read and write lanes 2, system read lanes within 3, system write lane 4; channel
wait at most 3. For the candidate's banks (1R1W, NC = 2) the bounds are 1 and 7 cycles.

## 6. Upstream dependency on the original threshold

Searched: docs/30, docs/39, docs/60, docs/73; `model/cycle/sched.py`, `sched_e.py`, `sched_v2.py`, `model/cycle/dmao_model.py`; `rtl/sys/sys_agent.v`;
`rtl/dma/*.v`. **No clause, model or RTL uses a per-lane wait bound, of three cycles or any other.** The DMA engines and the agent hold a request until it
is served and have no timeout; the scheduling models take measured or modelled service, not a lane bound; docs/39 section 9 states that the contract gives
no request latency bound. T6b was the pass condition of one experiment. **Consequence for upstream clients:** none for correctness. A client that sizes
a buffer or a watchdog by the worst arbitration wait of one word must use NLW x NC - 1 for a write lane (7 cycles for the candidate, 15 with single-port
banks), not NC - 1.

## 7. What approval would change, and what it would not

| | |
|---|---|
| changed on approval | the three texts of section 3; AC-70's disposition to SATISFIED UNDER AMENDED CONTRACT |
| not changed | the text of AC-70 in docs/53; the record that T6b as originally written was NOT MET (docs/78); the bounded sizes of the proof; OB-8; every other criterion |
| corrections of docs/84 section 9 that stand regardless | its citation "docs/39 DP-3" was wrong (the clause is docs/39 section 9; DP-3 is a retirement clause of docs/60); its read-lane figure `NL x NC - 1` is withdrawn (NC - 1) |
