# 81. PE-1.5 stage f.2: plan, recorded before execution (docs/80)

Hand-written and committed BEFORE any RTL of the stage, any run and any solver check. Exact run lists: `results/pe1_5f2/run_manifest.json` (written by
`tools/pe1_5f2.py manifest`, committed before the first run of each list). Formal ledger: `results/pe1_5f2/formal/ledger.jsonl`, by budget line. Acceptance
criteria of docs/53 are unchanged; thresholds below are either the contract's own (quoted) or pass conditions of these experiments, set now.

**Candidate** (docs/80 item 2), in every experiment unless a factor is varied: `L1CFGV = 1`, `L1OWN = 1` (8 entries, generation width 4, Option B),
`L1OWNRC = 1`, `L1OWNPR = 0`, `L1OWNRB = 0`, `L1POL = 1` (round robin), the RTL agent `SYSA = 1` with `SARSRR = 1`, `SACRM = 1` (shared), 4 credits, 2 in
flight per direction; `L1ORG = 0`; `L1RLAT = 1`; 1R1W banks; 64 x 64, 512 KiB, the arena plans of stage d; external interface 256 bytes per cycle.
Defaults in the RTL do not change.

**Counting rules.** Workload runs (the 180): every run of the C++ harness on a workload, listed or development. NOT counted as workload runs, and reported
separately as before (stages d to f): the mechanisms-off equivalence pass (1,200 short records of stage b, a regression of existing records), the protocol
scenario suites and the unit benches. If the owner wants those counted, that is a decision for the stop; they are recorded either way.

## 1. AC-74: read latency 4 (budget: 24 runs, 6 solver-hours)

Criterion (docs/53): "Read latency 4 is supported in `l1_bank.v` and the response pipeline and verified by the unit grid, the protocol scenarios and the formal
set at that latency; latency 1 and 2 are cycle-identical to their records."

**RTL, as planned:** `l1_bank.v` a read pipeline of `RLAT` stages (1 to 4); `l1_guard.v` the flush counter widened (a flush lasts `RLAT` cycles) and its
parameter check; `l1_xbar.v` its parameter check (its response pipeline is already written over `RLAT`); the formal memory assumptions of `l1_rd.v` and
`l1_rd_lb.v` (blocks `FRLAT`) written over the latency. Nothing else in the channels depends on the latency (the read channel reserves by counting what is in
flight). These are the first changes to files of the L1 since the tag; every one must leave latency 1 and 2 as they were.

| to verify (docs/80 item 5) | how |
|---|---|
| latency 1 and 2 cycle-identical to their records | the mechanisms-off pass against the 1,200 records of stage b (which include latency 2); XG2 rows at latency 1 against their recorded cycles |
| data alignment | the L1 unit grid of PE-1.4 at latency 4 (`tools` of the closure, content checks); the round-trip formal check at latency 4; every workload run's independent L1 and drain content checks |
| request and response ordering | the read channel's F1 properties with the memory model at latency 4 (formal); the response order monitors of the benches |
| backpressure | unit grid with slow word taking; the reservation invariant of the read channel at latency 4 |
| reset behaviour | the guard's flush invariant at latency 4 (a flush lasts exactly 4 cycles; nothing returns after it); protocol scenarios with resets at latency 4 in both benches |
| ownership interactions | the 15 ownership scenarios at a latency-4 point of the candidate modes; the bounded composition of the table with the two-port L1 at latency 4; workload runs of the candidate |

XG2 runs (candidate through the agent unless said): latency 4 on 6 workloads, steady (6); gated on 3 (3); single-port banks at latency 4 on 3 (3); latency 2
on 3 (3); the harness's ideal agent at latency 4 on 4 workloads (4, against the XR4 rows); 2 held-out (2): **21 of 24**.
Formal (line "read latency 4"): guard invariants; read-channel F1 at `FRLAT = 4`; the stage-a round trip at latency 4 if its harness generalizes (obligation
C5: if it does not, reported as open); the table with the two-port L1 at latency 4, bound 12; seeded bugs (pipeline one stage short; flush one cycle short).

## 2. AC-73: integrated validation and bounded DSE (80 runs)

Criterion: "The shortlisted mechanisms are validated together at reduced scale and at the 64 x 64 validation target, with independent content checks of L0
and L1 on every run."

- **64 x 64 validation (XG1-A):** the candidate on the 6 workloads of stage d, steady and gated (12), and the 2 held-out workloads (2): 14 runs. Pass: every
  content check of the L0 and the L1, every drained byte, no protocol violation, in every run.
- **Reduced scale (XG1-R):** the candidate needs arena plans with regions, and stage c built flat workloads at 64 x 64 only. Planned: the protocol scenario
  suite at the candidate point of the reduced (development) configuration in both benches (not counted as workload runs), and an ATTEMPT to build arena
  workloads for the reduced configuration with the existing planner (up to 10 runs). If the planner cannot produce them without a new planner (which is not
  authorized), that is reported as a blocker for the "reduced scale" half of AC-73 with workloads; the criterion is not reworded.
- **Bounded DSE (XG1-D), interactions first, no product sweep.** Factors and levels: read latency 1, 2, 4; in flight per direction 2, 4; credits 2, 4, 8;
  banks and arbitration: 1R1W round robin, single-port round robin, single-port with the PE first; external request latency 0, 64, 256. Design: (i) one
  factor at a time around the candidate on 3 workloads (`kx64_stream`, `rv_iii_layered_g72_m4`, `kx64_result_heavy`): 9 non-centre levels x 3 = 27; (ii)
  nine chosen interactions on 2 workloads (18): latency 4 x external 256; latency 4 x single-port; latency 4 x 4 in flight; external 256 x 4 in flight;
  external 256 x 2 credits; external 256 x 4 in flight x 2 credits; single-port x external 256; single-port x 2 credits; the corner (latency 4, single-port,
  external 256, 4 in flight). 45 runs. Reported: total cycles, matrix wait, bank waits, agent latencies and credit waits; main effects and the interactions
  as differences from additivity. No selection is made by the DSE: it tests whether the candidate's neighbourhood hides a cliff.
- XG1 in all: 14 + 45 = 59 listed, up to 10 for the reduced-scale attempt: at most 69 of 80.

## 3. AC-78: `L1ORG = 1` (24 runs, 4 solver-hours)

Criterion: "`L1ORG = 1` is included as a labelled comparison candidate against `L1ORG = 0` under matched hardware-resource budgets, workloads, bandwidth,
capacity and operating conditions, with performance, storage, generic logic cost, structural timing and verification evidence; it is not adopted as the
default, and `L1ORG = 2` and `3` remain unadopted."

Controlled comparison: the candidate with `L1ORG = 1` and everything else equal, against the `L1ORG = 0` rows of XG1 and XG2 (the same workloads, plans,
interface, capacity). XG3 runs with `L1ORG = 1`: 6 workloads steady (6), 3 gated (3), single-port banks on 3 (3), latency 2 and 4 on 2 workloads (4), external
latency 256 on 2 (2): **18 of 24**. Reported separately: correctness (content checks; the protocol scenarios at an `L1ORG = 1` point), latency and throughput
(cycles, read-store occupancy, bank and window waits), storage (flip-flops of the read store and the reorder logic), logic (both proxies), critical-path
proxies by path group. Formal: the organisation's own checks of PE-1.4 on the candidate files; the bounded two-port composition with `L1ORG = 1`.
`L1ORG = 1` is not adopted whatever the result.

## 4. AC-76: path attribution (synthesis only; no run budget)

Criterion: "Generic logic cost and structural timing risks are reported with a module-level path attribution that scales to the L1 at 64-byte words and to the
integrated subsystem, including start and end flip-flops and fan-out."

Planned: the depth-oriented proxy (and the area-oriented one beside it) on (a) the L1 at 64-byte words in the candidate organisation, hierarchy KEPT so that
every path is attributed to the modules it crosses, with the start and end flip-flops of the longest paths by module and the fan-out of the nets on them;
(b) the integrated subsystem `matrix_subsystem_top` in the candidate configuration at the largest scale the generic flow completes (the 64 x 64 top if it
does; otherwise the largest reduced configuration, stated), with paths classified by the subsystem boundaries they cross (matrix engine, L0, DMA, L1 front,
L1, agent). Proxies are labelled as proxies; no physical timing exists and none is claimed (AC-77). If the flow cannot complete the integrated top, the
blocker and the largest completed scope are reported.

## 5. Model V2 (32 holdout runs)

**Version:** `model/cycle/sched_v2.py`, version string `v2-proposed`; `model/cycle/sched.py` (V1, frozen) and its H2 results are not touched.

**Difference, mathematically.** Let operations of one direction be o_1, o_2, ... in plan order, d_i the cycle the dependencies of o_i hold, L the external
request latency, F the in-flight limit of the direction, e_i the cycle o_i ends. V1: o_i's latency starts when o_i is the oldest not yet issued and a slot is
free: issue_i = max(d_i, issue_{i-1}, slot_i) + L, so consecutive latencies add: at most one operation per L cycles. V2: start_i = max(d_i, start_{i-1},
the cycle fewer than F of o_1..o_{i-1} are unfinished), issue_i = start_i + L: up to F latencies overlap, order kept. With L = 0 or F = 1 the two coincide.
**Credits (new in V2):** SHARED: an operation may start only while fewer than `CR` operations of BOTH directions are between start and end; FIXED: `CR / 2`
and the rest per direction; RESERVE: as SHARED with one credit kept for the direction that holds none. In V1 the limits are per direction only.

**Assumptions of V2, stated:** an operation holds its in-flight place and its credit from start to its last word (the RTL takes the credit at the external
grant, after the L1's authorization: V2 holds it earlier, by the authorization time, a few cycles); the agent's operation queues are not modelled beyond the
in-flight limit (an operation waits with the software); the response queue and software's response taking are not modelled (no backpressure from responses);
control operations take no time; the external service serves requests of a direction in order at the link's width; arbitration at the banks as in V1.
Implementation: a subclass of V1's scheduler overriding the agent step only; V1's constants; the one agent constant of stage e (`AGENT_ISSUE = 2`) kept;
**nothing is fitted in this stage.**

**Validation matrix (holdout: none of these configurations has been run before; pre-registered here, exact list in the manifest).** 32 runs: external latency
32, 128, 512 (none of 0, 16, 64, 256) x in flight 2, 4 x credits binding (2) or free (8) on `kx64_stream`, `rv_iii_layered_g72_m4` (IN-heavy),
`kx64_result_heavy` (OUT-heavy), `rv_ii_layered_g36_m4` (not used in stage e or f for the model), in a fraction chosen so that every level of every factor
appears with every workload at least once (24 runs); plus contention: one shared link at latency 128 (4 runs) and single-port banks at latency 128 (4 runs).

**Thresholds, set now.** The contract's criterion (AC-53): at most 10 % per run. V2 is PROPOSED as valid for a configuration class only if every run of the
class is within 10 %. Reported: aggregate mean absolute error, per-configuration errors, the worst case, for V1 and V2 on the same runs; in-domain and
out-of-domain apart. Expected weak points, named in advance: binding credits (the early credit hold), single-port contention (V1's bank term was never
validated there). A class that fails stays outside V2's domain; V2 is not refitted to pull it in.

## 6. Formal closure (36 solver-hours)

**The proof-obligation matrix** is a deliverable (`docs/82`, generated from a machine-readable list `spec/pe1_5/proof_obligations.yaml` and the result
files): requirement, candidate configuration, RTL revision (file hashes of the record), property, assumptions, method, result, limitation.

| line | budget | plan |
|---|---|---|
| candidate safety closure | 8 h | compositional discharge of the two-port bank-access properties B1, B2 (the three stage-d timeouts): **(S1)** the write channel of ONE port alone (`l1_wr.v`, `l1_wr_ll.v`), interconnect grants free: a lane asks for a word address only if an accepted, unacknowledged request of the channel covers it; **(S2)** the same for the read channel (`l1_rd.v`); **(S3)** the interconnect grants a bank access only to a lane that asks (arbiter safety, PE-1.4) so a bank access for port p is a lane request of port p's channel; **(S4)** the front and table: every request the guard accepts is authorized on the state of its cycle and counted (T4, T2), and an entry does not leave WRITING / RETIRING / SEALED-with-readers while a counted request is outstanding; **(S5)** the ends the front reports to the table are not earlier than the channel's (assumption E-b, the read-end tracker). B1 / B2 then follow by a composition written out step by step, each step a proved lemma or a named interface assumption. Each lemma is attempted by induction with a strengthening invariant; one that cannot be made inductive stays NOT ESTABLISHED and the composition is reported incomplete at that step |
| composed forward progress | 8 h | a machine-checked bound for the agent, by induction, not by depth: a potential function (an upper bound, computed from the agent's state, on the cycles until the oldest refill, the oldest drain and the control operation at the head are answered) that is shown to decrease in every cycle under the named service assumptions; the bound for the oldest operation follows as an inductive invariant, for unbounded time. Assumptions explicit: request legality (L-zero; lengths up to a stated maximum), external service (X-req, X-data), the L1's interface (L-req, L-data, L-ack, L-ctl, L-flush), software consumption (S-take), and that credits cannot bind in the candidate sizing (proved, not assumed, if it holds). First with zero service delays; delays as parameters if budget remains. If the potential cannot be made inductive, the obligation stays NOT ESTABLISHED |
| read latency 4 | 6 h | section 1 |
| `L1ORG` | 4 h | section 3 |
| integrated regression | 6 h | every group that reads a file changed in this stage and that the CANDIDATE needs, on the final files: the table, registered control, validated configuration, guard and engine variant B, DMA-IN, the DMA-OUT paths, the two-port compositions at bound 12, the control arbiter, the agent's safety and lemmas, the seeded bugs of those. Disabled configurations (`L1OWNPR`, `L1OWNRB`, the removed hint) are not repeated |
| contingency | 4 h | use documented before execution |

The five timed-out checks are not run. Their records stay as they are; a compositional discharge, where achieved, is recorded as a NEW result beside them.

**Addition 1 (recorded before execution, 2026-12-16; integrated regression line, no contingency).** While the obligation matrix was assembled, obligation OB-4 (SEAL and pending-write ordering) named a check that does not exist: the table's invariants with the L1's reset in any cycle were proved in stage d for the combinational mode (`own_table_l1_reset`) and in stage d.1 for `PR = 1, RC = 1` (`reg_table_pr_rc_l1_reset`), never for the candidate's mode `RC = 1, PR = 0`. One check is added: `reg_table_rc_l1_reset` (group `regrst`; the harness, properties and reduced sizes of `reg_table_pr_rc_l1_reset` with `PR = 0`), planned INDUCTIVE at k = 1, bound 12, 3,600 s. If it is not inductive it is reported NOT ESTABLISHED and OB-4 states the gap; nothing is tuned and it is not run twice.

## 7. Smaller items

- **AC-70 and channel-level fairness (docs/80 item 1):** an analysis of whether the architectural contract needs a bound per lane or per channel, and, if
  justified, a PROPOSED amendment text for review. The lane-level threshold failure of stage f stays on the record whatever is proposed.
- **The two boundary seeded bugs not detected in simulation (item 3):** the port contract (docs/39) is checked for a request-stability rule. If it requires
  stability: an assertion in the protocol monitors and negative tests. If it does not: a client that changes its request while it is offered is added to
  both benches as a directed scenario, at the boundary's point (where the seeded bug must then be detected) and at the candidate's.
- **CI and Docker (item 8):** the blocker and the exact reproduction commands are documented in the closure review; no local result is presented as CI.

## 8. Traceability

| criterion | experiments | formal |
|---|---|---|
| AC-73 | XG1 | integrated regression |
| AC-74 | XG2, unit grid, scenarios | read latency 4 |
| AC-76 | synthesis with hierarchy | - |
| AC-78 | XG3 | `L1ORG` |
| AC-53 (model domain) | XG4 | - |
| AC-62, AC-63 | - | candidate safety closure (S1 to S5) |
| AC-72 | - | composed forward progress |
| AC-79 | seeded bugs on the final files | regression |
