# 77. PE-1.5 stage f: plan, recorded before execution (docs/76)

Hand-written and committed BEFORE any RTL of the stage, any run and any solver check. Scope: docs/76 (and its section 10 for what is NOT started). The exact
run lists are `results/pe1_5f/run_manifest.json`, written by `tools/pe1_5f.py manifest` and committed before the first run of each list. Formal ledger:
`results/pe1_5f/formal/ledger.jsonl`, with a budget LINE per check. Provisional baseline: `L1CFGV = 1`, `L1OWN = 1`, `L1OWNRC = 1`, `L1OWNPR = 0`, Option B.
Acceptance criteria of docs/53 are not changed by anything here; thresholds below are the pass conditions of THESE experiments.

## 1. F1: the registered request boundary (XF4; AC-75)

Contract: docs/60 section 19, clauses RB-1 to RB-11 (revision 5), recorded with this plan. Parameter `L1OWNRB` (front: `RB`), default 0.

**Implementation, as planned:** in `rtl/l1/l1_front.v` one slot per port and direction (address, length, token, a valid bit). The guard of `rtl/l1/l1_top.v`
(file unchanged) and the table get the SLOT's address, length and token; `ready` to the client requires the slot to equal the presented request. The table is
used in its combinational mode (`PR = 0`): its file does not change for this, and its proofs stand. No change towards the L0: the PE's controllers see a
`ready` that comes a cycle later.

| verify (docs/76 section 4) | how |
|---|---|
| no stale permission | structural (RB-3: none stored) and FB1: in a commit cycle the slot equals the presented request, and the decision signals are those of that cycle (INDUCTIVE on the front with the guard and the clients free); FB3 at the banks (bounded) |
| no unauthorized write | FB3: the composition of the table with the two-port L1 with `RB = 1` (the bank-access properties B1 to B3 of stage d), bound 12, in the three configurations of stage d; FB4: the DMA-OUT path under ownership with `RB = 1` |
| no duplicate commit, no lost request | FB1: client handshake == guard handshake == table event, in the same cycle (INDUCTIVE); FB2: after a handshake the slot is invalid for a cycle; protocol scenarios in both benches |
| no ordering violation | one slot per port and direction (structural); the scenarios' logs identical between C++ and SystemVerilog; the workload runs' content checks |
| SEAL ordering relative to pending writes | scenario `seal_in_the_cycle_a_write_would_be_accepted` at the point `rc + rb`; FB3 with `RCM = 1` |
| backpressure, denial, retry, reset | the 15 protocol scenarios of stage d and d.1 at two new points (`rb`, `rc + rb`); the unit bench is the table's and is not affected |
| seeded bugs | commit without the equality (a changed request commits with the old address); slot not invalidated after a handshake; the guard given the client's address and the table the slot's (split decision); the hold of RB-6 removed; the slot's token not registered. Each refuted formally from reset and detected in simulation |

**Comparison** (reported separately, never as one figure): against the combinational reference AND the baseline `rc`: logic depth by path group (both
structural proxies), flip-flops, logic (area proxies), request latency, sustained request throughput (scenario `request_and_control_rates`), backpressure
behaviour, total cycles (XF4 runs below). **Pre-stated reading:** the boundary is worth proposing only if the longest path group of the port's acceptance logic
falls by at least 15 levels in the depth-oriented proxy against the baseline AND no new path group is longer than the baseline's longest, AND the mean
total-cycle cost is below 1 %. A depth figure is not timing; no timing closure is claimed whatever the result.

XF4 runs: the list of XR4 parts A and H (6 workloads x steady and gated, 2 held-out) in mode `rc + rb` against the recorded rows of `rc` and of the
reference: **14 runs**.

## 2. F2: system-port saturation (XF6; AC-70)

**Hypothesis H6:** under round robin at the banks, a saturating system port slows the PE by a bounded factor and cannot starve it; under static levels the
low-level port has no bound (PE-1.4: R4's starvation counterexample), and the PE with the system port first is starved in practice.

**Construction (legal protocol):** a SCRATCH region acquired by the manager for port 1 as writer and reader, outside the plan's arenas (the L1 is given the
capacity for it). While the workload runs, the software issues refills and drains on the scratch region through the agent WITHOUT GAPS (always the in-flight
limit outstanding, 4 per direction, 8 credits, a fast external service), in addition to the plan's operations. Single-port banks, where the bank arbiter
decides between the ports. If the scratch traffic cannot be made to keep port 1's lanes requesting in at least 80 % of the cycles, the experiment has not
saturated the port and is reported as NOT CONSTRUCTED, not as a pass.

| factor | levels | runs |
|---|---|---|
| workload | `kx64_stream`, `rv_iii_layered_g72_m4` | |
| system traffic | plan only (reference); plan + saturating scratch | |
| bank policy | round robin; R4, the PE first; R4, the system port first | 2 x (1 + 3) = **8**; the reference is run under round robin only |

Measured: total cycles; per port the bank-wait cycles per request and the LARGEST wait of a single lane request (a new harness monitor on the lanes'
request and grant observation pins); share of bank grants; system words moved; the PE's matrix wait.

**Thresholds (pass conditions of the experiment, set now):** T6a saturation reached (above); T6b under round robin the largest single wait of any lane
request is at most NC - 1 = 3 grants of its bank (the proved bound; a larger value is a FAILURE of the bound's assumptions and is reported as a finding);
T6c every content check passes in all 8 runs. The slowdown of the PE is REPORTED, with no threshold. AC-70 is proposed satisfied only if T6a to T6c hold;
otherwise it stays partial and the reason is given.

## 3. F3: workload-level DENIED and retry through the agent (XF7; AC-71, R22)

**Hypothesis H7:** a software that issues drains EARLY (as soon as it holds the region's token and its plan order allows, without waiting for the region to be
SEALED) is DENIED (STATE) by the L1 through the agent, retries, and the run ends with the same data; no denied operation has any external effect; early issue
buys little or nothing because the drain cannot start before the seal anyway.

**Construction:** harness option `sa_eager` (the software's model, simulation only): a drain is given to the agent without waiting for the SEAL of its region;
on DENIED it is given again after `sa_backoff` cycles. Refills cannot be issued early: before the ACQUIRE is answered the software has no token (that half
is NOT constructible legally and is stated so). Contention: single-port banks. Backpressure: a response queue of 2 and a software that takes a response only
every fourth cycle (`sa_rslow`).

| factor | levels | runs |
|---|---|---|
| workload | `kx64_result_heavy`, `kx64_stream` | |
| software | patient (reference); eager with backoff 0, 16, 64 | |
| conditions | 1R1W banks, responses taken at once; single-port banks with slow responses | 2 x 4 x 2 = **16** |

**Thresholds:** T7a at least one DENIED in every eager run (else NOT CONSTRUCTED); T7b every run passes every content check and every drained byte;
T7c external requests issued == data operations that ended OK (a denied operation asked nothing of the external side); T7d every denied operation is
eventually OK. Cycles against the patient software are REPORTED.

## 4. F4: the model at long external latency (docs/76 section 7)

No refit. Investigation of the 55 % to 75 % error at 256 cycles, separating four candidate causes by experiments that isolate each:

| cause | how it is isolated |
|---|---|
| credit limit | RTL and model with credits that cannot bind (8 credits) |
| in-flight limit / queueing | RTL and model with 4 and 8 in flight per direction |
| serialization (requests of a direction served one after the other) | inspection of the model's external-request semantics against the harness's service model; the model run with the latency applied per request in parallel, as a DIAGNOSTIC variant that is not adopted |
| insufficient latency hiding (when a request is issued relative to need) | the RTL's own statistics (cycles from the software giving an operation to the external request; operand wait), against the model's issue rule |

RTL runs: 2 workloads x {4 in flight + 8 credits; 8 in flight + 16 credits; the same two with operation queues of 8} at latency 256: **8 runs**. Model
errors are reported in-domain and out-of-domain apart; the validated domain of docs/74 is not widened unless a configuration meets the 10 % criterion on runs
that were not used to change anything.

Runs in all: 14 + 8 + 16 + 8 = **46 of the 60 allowed**. Any further run is listed in the manifest with its reason before it executes.

## 5. F5: formal

| line (docs/76) | budget | planned content |
|---|---|---|
| registered boundary | 8 h | FB1, FB2 (front, inductive); FB3 (three bounded compositions, about 15 to 30 minutes each by the stage-d figures); FB4; the seeded bugs |
| agent forward progress | 6 h | see below |
| candidate regression | 6 h | every group of docs/71 and docs/74 on the candidate RTL of stage f, as recorded runs: `reg`, `own`, `cfg`, `guardb`, `engb`, `dmain`, `pathcfg`, `ownpath`, `ownl1` (bound 12), `bugs`, `agent`, `ctl`, `ebugs`. Each record names the git commit and the file hashes it ran on (`results/pe1_5f/formal/revisions.json`) |
| contingency | 4 h | used only with a recorded justification. First candidate use: the decomposition of the three stage-d timeouts |

A check that times out (3,600 s) is unresolved and is not run again. The two progress checks at bound 30 and the three two-port checks of stage d are NOT run.

**Agent forward progress, compositional.** Unconditional SAFETY (already inductive, inputs free: conservation A1 to A5) is kept apart from CONDITIONAL
progress. Progress is decomposed into local lemmas, each inductive (k = 1) under named assumptions, and a written composition:

| lemma | statement | assumptions it needs |
|---|---|---|
| G1 authorization | an operation at the head of a data queue with an in-flight place is presented to the L1 in that cycle | the port is open; no abort |
| G2 external request | an authorized operation without its external request is offered in the cycle a credit is free for its direction; of two directions that can go, each is offered at the latest in the second cycle | none (the alternation is the agent's) |
| G3 data | while a refill (drain) is in its data phase, at least one word moves per cycle | X-data: the external side offers (takes) a word; L-data: the L1 takes (offers) a word |
| G4 acknowledgment | a refill whose words have moved is acknowledged within `KA` cycles | L-ack: the L1 acknowledges within `KA` cycles |
| G5 response | a finished operation, a refusal or a control answer enters the response queue in the cycle it has room; with several waiting, in the fixed order control, refusals, refill, drain, so each within 4 cycles of room | S-take for room |
| G6 control | a control operation at the head is offered at once and answered when the L1 answers | L-ctl: accepted within NP - 1 cycles (FE1), answered 2 cycles later |
| G7 abort | the sweep answers one operation per cycle with room and ends when the L1 completes the flush | L-flush, S-take |

Environmental assumptions, named: **X-req** (the external service accepts a request within a bound), **X-data**, **L-data**, **L-ack**, **L-ctl**,
**L-flush**, **S-take** (software takes a response within a bound). The composition gives a bound for the OLDEST operation of each class as a sum of the
lemmas' bounds; it is a paper argument over proved lemmas and is labelled so. A single composed inductive bound is attempted only if budget remains.

**The bound-16 check's missing covers** are investigated by (a) naming each unreached cover and showing by a separate reachability check without the
cooperation assumptions that it is reachable in the same depth (so the assumptions, not the design, exclude it), and (b) covers `stall == k` for k = 1 to 8 to
find the largest stall actually reachable within the bound. No tightness is claimed beyond what (b) shows.

**The three stage-d timeouts** stay closure obligations. Decomposition attempted (contingency): (i) the front and table with the L1 abstracted to its
interface (inductive: every request the L1 is given is authorized on the state of its cycle); (ii) what stage a proved inductively for the L1 alone about bank
accesses belonging to accepted requests; (iii) the gap between them (assumption E-b and the interface assumptions) stated exactly. If (ii) does not exist in
the needed form, that is reported and the obligations stay open.

## 6. F6: removal of the urgency hint

`o_urg`, the top's `L1URG` logic and the parameter are removed from the candidate RTL. Preserved: the implementation at commit `d9e4d31` (and its history),
`results/pe1_5e/xe1.csv`, the manifest, docs/74 section 3; `tools/pe1_5e.py run XE1` refuses to run on a tree without the hint and names the commit to check
out. The mechanisms-off check and lint are repeated after the removal.

## 7. Traceability

| item | experiment / check | criterion |
|---|---|---|
| registered boundary | XF4, FB1 to FB4 | AC-75 (the validation half; registered MEMORY-interface boundaries of AC-75 are not built) |
| saturation | XF6 | AC-70 |
| denial and retry | XF7 | AC-71 (its open half), R22 |
| agent progress | G1 to G7 | AC-72 (evidence beside the analysis), R4a |
| regression on the candidate | all groups | AC-79 (for the classes of stages a, d, e that these groups hold) |
| model | F4 | AC-53's domain statement |
| not started (docs/76 section 10) | - | AC-73, AC-74, AC-76 (subsystem scale), AC-78 |
