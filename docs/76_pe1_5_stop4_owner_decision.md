# 76. PE-1.5 review stop 4: the architecture owner's decision on stage e; authorization of stage f

> Status: RECORD of the architecture owner's instruction "PE-1.5 Stage e Review and Stage f Authorization" (kept outside the repository like the other briefs).
> It records decisions; it is not evidence. **No overall PASS, no freeze, no PE-2.** The next stop is the architecture-owner review after stage f.

## 1. Acceptance criteria

| item | decision |
|---|---|
| AC-67 to AC-72 | the dispositions proposed in docs/75 section 1.2 are CONDITIONALLY ACCEPTED, subject to the evidence and the exact criteria of docs/53 |
| AC-67 | the negative result is a valid experimental outcome, provided the criterion asks for an evaluation and not for an improvement. (docs/53: "is evaluated against static levels, including hints that are wrong on purpose; wrong hints do not break any safety property": an evaluation) |
| AC-70 | stays PARTIALLY SATISFIED |
| every NOT ESTABLISHED result | not upgraded |
| AC-38, AC-81 | NO CI RESULT |

## 2. Configuration

`L1OWNRC = 1`, `L1OWNPR = 0` is the provisional experimental baseline of stage f. The combinational implementation stays the default and the reference. The
production default is not changed and nothing is frozen.

## 3. Urgency and credits

Urgency-based arbitration is NOT adopted; `L1URG = 0`. The experimental hint is to be removed from the candidate implementation if that can be done cleanly,
with its implementation history, evidence and reproducibility preserved. SHARED credits are the reference policy; SHARED WITH A RESERVE stays an experimental
candidate; no final credit policy is selected or frozen before a representative external service exists.

## 4. Registered-boundary experiment

The re-scoping of docs/75 section 3.1 is approved: the port guard's checks and the ownership table's check together, the complete
request-to-decision-to-commit boundary. Before implementing, to be documented: pipeline boundaries and transaction metadata; ownership-state changes between
permission evaluation and commit; SEAL ordering relative to pending writes; backpressure, denial, retry and reset semantics; the conditions under which a
previously evaluated permission remains valid. To be verified explicitly: no stale permission, no unauthorized write, no duplicate commit, no lost request, no
ordering violation. To be compared against BOTH the combinational reference and the provisional registered-control baseline. Logic depth, flip-flops, area
proxies, latency, sustained throughput and backpressure behaviour are reported separately; a reduction in logic levels is not physical timing closure.

## 5. Required additional experiments

Both optional experiments of docs/75 are now REQUIRED: (1) system-port saturation sufficient to evaluate AC-70; (2) workload-level DENIED and retry through
the agent, with contention and backpressure. Hypotheses, configurations, acceptance thresholds and run lists are recorded before execution. If one cannot be
constructed within the legal protocol and the current architecture, the blocker is reported; the criterion is not weakened.

## 6. Formal verification

Compositional proofs of the agent's forward progress have priority. Unconditional safety is kept apart from conditional liveness; environmental fairness and
service assumptions are documented. The missing covers of the bound-16 check are investigated; no tight bound of 8 is claimed without evidence. The affected
registered-mode proof groups are run again on the actual stage-f candidate RTL, each result tied to its exact source revision. The three stage-d two-port
timeouts stay explicit closure obligations; targeted decomposition is attempted where practical. A retrospective disclosure is added for the four unledgered
development solver runs; unavailable records are not reconstructed or presented as contemporaneous evidence.

## 7. Performance model

No refit solely to improve the aggregate error. The structural cause of the errors at an external latency of 256 cycles is investigated, distinguishing credit
limits, queueing, serialization and insufficient latency hiding. The validated domain stays explicit; in-domain and out-of-domain errors are reported apart.

## 8. Authorization and budget

| item | budget |
|---|---|
| registered-boundary formal | 8 solver-hours |
| agent forward-progress formal | 6 solver-hours |
| candidate RTL regression | 6 solver-hours |
| contingency | 4 solver-hours; its use and justification are recorded |
| total formal | 24 solver-hours; stop and ask before exceeding |
| workload runs | at most 60 additional |
| one solver check | at most 3,600 s |

A separate stage-f ledger is used.

## 9. Stop condition

At the end of stage f: commit and push implementation, results, ledger and a review document containing the contract and AC status matrix, the exact RTL
revisions covered by formal results, timing and performance trade-offs, outstanding proof obligations, model validity limits, CI and Docker status, a
recommended final configuration with its rationale, and the remaining blockers to PE-1.5 closure. Then stop. No PASS, no freeze of PE-1.5, no PE-2, no silent
change of an acceptance criterion.

## 10. How this record is read for scope (an interpretation by the implementer, flagged for the owner)

The budget has formal lines for the registered boundary, the agent's progress, the candidate regression and contingency only, and 60 workload runs. The other
rows that docs/53 assigns to stage f (AC-73 integrated validation and final DSE, AC-74 read latency 4, AC-76 path attribution at subsystem scale, AC-78 the
`L1ORG = 1` comparison, AC-79 all seeded-bug classes on final files) have no budget line here. They are therefore NOT started under this authorization, apart
from what the authorized work produces for them (AC-75: the registered boundary; AC-79: the seeded bugs of the regression), and are listed as remaining
blockers to PE-1.5 closure in the stage-f review. If the owner meant them to be included, that is a decision to make at the next stop.
