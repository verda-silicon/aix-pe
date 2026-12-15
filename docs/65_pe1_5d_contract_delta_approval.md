# 65. PE-1.5d: the architecture owner's contract-delta approval and the authorization of the stage-d RTL

> Status: RECORD of the architecture owner's instruction of 2026-12-16 ("PE-1.5d Contract-Delta Approval and RTL Implementation Authorization", kept
> outside the repository like the other briefs). It records decisions; it is not evidence. **Authorized: PE-1.5d RTL implementation, subject to the
> Option B preflight gate (docs/66). Not authorized: stage e, stage f, PE-2. No product configuration is frozen. No final PE-1.5 PASS is declared at
> this checkpoint.** The next stop is the architecture-owner review after stage d.

## 1. Checkpoint

`cf856b3` is accepted as the completed contract-delta review and arena feasibility study. The arena results are MODEL-ONLY evidence and are not
described as RTL-validated. All records of PE-1.4 and PE-1.5a/b/c, the frozen models, the blind-validation results and the manifests are preserved.
AC-57 remains PARTIALLY SATISFIED. **AC-60 is approved once the final amendments of this record are recorded consistently in the human-readable and
the machine-readable specification** (done with this commit: docs/60 revision 3 and its YAML form). PE-1.4 remains CONDITIONAL PASS. Nothing is
frozen: L1 capacity, bank organisation, physical bandwidth, ownership table size, product architecture.

## 2. Descriptor authorization: Option B, conditionally

One descriptor is one full-range L1 request; the acceptance of that request is the authorization; the accepted request's lifetime is the lease; no
separate handshake and no lease table unless the existing interface proves insufficient.

- **Preflight before any RTL change** (docs/66): the actual DMA-IN, DMA-OUT, link-controller and L1 request paths inspected and documented at seven
  points (descriptor admission; L1 request acceptance or refusal; source-read issuance and data capture; source release; destination commit; terminal
  outcome; reset and flush at each boundary). To establish: no externally visible data or ownership side effect before authorization.
- Speculative internal work before authorization must be safely discardable, must not release the source, and must leave no externally visible effect
  and no resource leak on refusal.
- The early source release of PE-1.3 is preserved where possible. Source release only after: successful authorization; safe capture of every source
  word the descriptor needs; the existing source-release contract. It need not wait for destination completion. The DMA-OUT pipeline is not
  serialized unnecessarily.
- **Stop and report with alternatives** if Option B needs a material change of the L0-facing protocol, introduces a new resource-dependency cycle, or
  cannot give the no-side-effect DENIED. No silent switch to Option A. The performance and structural cost of engine changes is measured.

## 3. RELEASE and retirement

Asynchronous retirement is approved: a valid RELEASE makes the region RETIRING without waiting. Two events are distinguished: RELEASE ACCEPTED (new
access permission revoked) and RETIREMENT COMPLETE (the region is FREE, its range reusable); QUERY exposes the difference; no new asynchronous
completion interface without separate approval. While RETIRING: no new request authorized; no overlapping acquisition; no SEAL succeeds; previously
authorized requests keep their permission until completion or safe cancellation; outstanding work stays accounted through flush and reset. FREE only
when no old request can still read or modify the range; the generation changes at the transition to FREE. A request accepted in the cycle of a
RELEASE is included in the retirement accounting. **A completion with a seal flag never returns a RETIRING region to SEALED.** The precedence of
RELEASE, manager reset, writer completion, SEAL and the final outstanding-count decrement is defined and verified. Stale BUSY-refusal language is
removed from docs/60, docs/61, the reference checker, the verification matrix and the seeded bugs; FD4 tests retirement and reuse, not the obsolete
RELEASE BUSY.

## 4. Generation and reset

Generations are zero after power-on and after an L1 reset; width 4 is an experimental working parameter. No arbitrary stale-token protection is
claimed from a finite generation field. A complete reset-recovery contract: old transactions completed or safely cancelled; no old request commits
after its region is reusable; old descriptor queues and token-bearing request sources invalidated; a port resumes valid access only after the
required recovery and configuration sequence; software discards the tokens an L1 reset invalidates. An L1 reset while the PE or another port
survives is covered explicitly. Expected counterexamples are kept for (1) aliasing after generation wraparound without the token-lifetime assumption
and (2) aliasing across an L1 reset without the reset-invalidation assumption. Environmental token-lifetime assumptions are kept apart from the
hardware-enforced retirement and transaction-safety guarantees. Outstanding traffic and reset overlap are not assumed away to simplify a proof.

## 5. Table and granularity

Arena-level ownership for the initial implementation: 8 entries the working configuration; 2, 4, 8, 16 the sensitivity sweep; the approved port-count
sweep; generation width 4 working, reduced widths for the formal wraparound experiments. The block-level planner stays as the performance reference.
The mechanism primarily targets streaming and staging arenas, ping-pong operand buffers, result staging, and resident read-only weight regions. It is
NOT claimed that whole-arena ownership supports arbitrary fine-grained reuse-aware caching efficiently; the negative arena-caching results, the
gated-interface regressions included, are preserved. To measure: table state and metadata; overlap-check cost; indexed permission-check cost;
outstanding counters; retirement logic; control arbitration; generic logic cost; structural timing paths; performance under representative static
and reuse-aware schedules. The final table size is not frozen.

## 6. Sealed-up-to and fine-grained caching

Not implemented in PE-1.5d; kept as a labelled future research candidate. No larger per-block table and no sub-region scoreboard at this stage. A
future sealed-up-to contract must address: out-of-order bank commits; holes in the published prefix; partial-word writes; immutability of published
data; reset and flush; noncontiguous placement and eviction; dependency and progress semantics. **It is not merely one more address register** (my
description in docs/64 section 6 understated it; corrected in docs/60 section 16). The reuse-aware software models and their results are preserved;
they need not reach the same performance under the initial ownership RTL.

## 7. Configuration validation and finding F-1

M1 in stage d; CFGV separately parameterized; invalid windows rejected before activation, without clipping and without changing unrelated state; one
physical-capacity definition; the independent L1 port guard kept; the valid and invalid empty-window boundary cases verified; FD8, FD17, FD21 and
the relevant C4 / FF8 obligations run; the stage-a environmental assumption E1 removed from the relevant composed checks by establishing the hardware
invariant; legacy behaviour preserved when the mechanisms are off.

## 8. Implementation sequence

| step | content |
|---|---|
| D1 | preflight and final contract update: the Option B inspection; the authorization boundary, source-release behaviour and resource-dependency analysis; the final amendments; the machine-readable specification and the independent reference checker; **the final contract and verification definitions committed before implementation experiments** |
| D2 | configuration validation: M1 / CFGV implemented and verified; finding F-1 closed within the demonstrated verification scope |
| D3 | the ownership mechanism: region table, permission checks, retirement, generation management, outstanding accounting, descriptor authorization, completion / seal behaviour, control arbitration; everything parameterized; no hardware scheduler |
| D4 | integration and verification: the approved stage-d experiments, synthesis comparisons, formal obligations, independent reference checks; the mechanism-disabled configuration against the historical baseline; the enabled configuration with legal and illegal ownership sequences; representative static-scheduling workloads with arena-level ownership, gated-interface workloads and the table-size sensitivity included; the ACTUAL region-control overhead reported, not assumed zero |

## 9. Verification and budgets

Approved: 3,600 s per formal solver check; 24 h total stage-d formal wall clock; FD1 to FD21; VD1 to VD3; the stage-d simulation and synthesis
budgets of docs/61. Reduced formal configurations where necessary, with exact parameter and proof-scope reporting. Directed tests and seeded bugs
added or refined for: a completion attempting to seal a RETIRING region; RELEASE accepted concurrently with a new authorized request; the final
outstanding-count decrement concurrent with control operations; source release before successful authorization; DENIED after any committed effect;
an L1 reset while a token-bearing PE survives; reuse of a range while old requests can still complete; an invalid configuration affecting unrelated
transactions. Both simulation harnesses where the approved matrix requires. No inductive composition inferred from bounded component evidence.
INDUCTIVE, BOUNDED, COVERED, EXPECTED COUNTEREXAMPLE and NOT ESTABLISHED reported apart. A timeout stays unresolved and is not restarted to get round
its budget. An additional experiment is labelled, justified and recorded before execution.

## 10. Performance and architecture assessment

Ownership enabled against disabled under matched configurations, separating: authorization latency; region-control overhead; arena-planning
overhead; DMA pipeline changes; source-buffer holding time; bank and link contention; retirement delays. 2 % mean degradation is an engineering
target, not a new mandatory criterion; worst-case regressions and the affected families are reported. A correctness / performance trade-off is not
hidden by changing the reference schedule. Static scheduling stays the performance reference. No complex hardware scheduling mechanism.

## 11. Stage f

The scope of manifest version 3 is approved in principle (result-region sizing and its RTL confirmation; a separate system-side L1 write-channel
width; 256 KiB RTL evidence; `lru_quarter`; set K at three capacities; arena-level scheduling confirmation; the formal carry-over and latency 4;
`L1ORG = 1` as a labelled comparison point). The proposed run caps are planning limits. The execution authorization of stage f and its total formal
budget are decided at the appropriate review. **No stage-f experiment is executed now.**

## 12. Deliverables and the stop

(1) the final approved ownership contract and machine-readable specification; (2) the Option B preflight and interface analysis; (3) the stage-d
implementation report; (4) the F-1 resolution and verification report; (5) independent reference-checker results; (6) ownership formal and
seeded-bug results; (7) enabled / disabled RTL comparisons; (8) region-table cost and structural-timing sensitivity; (9) arena-level performance
results; (10) the updated acceptance matrix and unresolved-risk register; (11) the updated stage-e integration plan; (12) reproduction commands and
manifests. Deviations and owner decisions recorded; historical results and imported files preserved. AC-38 and AC-81 stay without CI evidence while
billing prevents execution; no CI or Verilator 5.020 container result is fabricated. The completed stage-d work is committed and pushed, and the work
stops for the architecture-owner review after stage d.
