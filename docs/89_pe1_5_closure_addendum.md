# 89. PE-1.5 closure addendum to docs/84 (stage f.3)

> Status: ADDENDUM for the architecture owner's final review. Hand-written; evidence: docs/87 (results, generated), docs/82 (proof-obligation matrix,
> generated), docs/88 (the candidate's assumption matrix, generated), docs/86 (plan, findings by reading, seven additions, each recorded before its
> execution). Decisions: docs/85. **No PASS is declared. Nothing is frozen. No production default is changed. No acceptance criterion is modified. PE-2 is
> not started.** docs/84 is unchanged; where this addendum corrects it, it says so.
>
> ERRATUM (added with docs/95, the only change to this document since its review): in section 6 the Docker command names `ci/Dockerfile`, which does not
> exist, and the CI row a `requirements.txt`, which does not exist. The correct commands and environment are in docs/95 section 10.

## 1. What stage f.3 was and what it found

One stage for safety and progress closure. It changed no design logic (section 5). It produced, beside its results, **three findings about stage f.2's own
evidence**, each found by audit and reported here before anything else:

| finding | what it means | where |
|---|---|---|
| the flush assumption added to `rtl/l1/l1_rd.v` in stage f.2 EXCLUDED a legal behaviour | at read latency 3 and 4 a port may open in the third or fourth cycle after a reset; the assumption forbade it. The stage-f.2 checks that ran under it at latency 4 covered less than their text said. Corrected; proved of the guard; asserted in the joint harnesses; the candidate's checks run again | docs/86 section 4; docs/87 section 2 |
| five stage-f.2 records were VACUOUS | `guard_invariant_*` (latency 1 to 4) were run without the guard's formal block: no assertion. The guard was NOT established at latency 3 and 4 in stage f.2, and OB-10's status was not supported there. Run correctly in this stage: inductive. A vacuity audit of every recorded check of stages d to f.3 found no other | docs/86 addition 1; docs/87 section 3 |
| docs/84 section 9 was wrong in two places | it cited "docs/39 DP-3" (DP-3 is a clause of docs/60 about retirement; docs/39 section 9 is the right place and gives NO request latency bound) and it derived a READ lane bound `NL x NC - 1` without the lane-to-bank analysis; the checked result is different (section 4) | section 4 |

The stage's own mistakes, also on the record (docs/86 additions 2 to 7): a development run killed by mistake; two ledger lines written to a closed stage's
ledger and moved back; development covers set too deep; one harness edited while its group was running (one check ended in an ERROR and was run again);
a seeded bug that is benign in the harness it was first run in; one cover run stopped unfinished; one recorded file hash corrected by hand, with a note in
the record (the driver hashes a file when a check ends, and the harness had been edited meanwhile).

## 2. OB-3 (read-side ownership safety): disposition

**PROPOSED: ESTABLISHED BY COMPOSITION, with three written steps. The monolithic two-port induction TIMED OUT.** Precisely:

- **Machine-checked, each by induction for unbounded time** (reduced configurations): the joint invariant of the read channel, the front's read-end
  tracker and the table's watched read, with B2r (a lane that asks while the watched request is on the lanes asks inside its range, and the table still
  holds it), for one real port at read latency 1, 2 and 4, with the L1's reset in any cycle, with two words per cycle, and in a wider configuration (two lanes, two
  words per cycle, a store of four: `rdown_1_port_wide`, 2,385 s of induction); and for one real port beside an
  ABSTRACT second port at a two-port table, in both roles, at latency 4, with the L1's reset, with combinational control. In these harnesses the table's
  environment assumptions E-a to E-d (E-b was the open assumption of stages d to f.2) and the read channel's flush statement are ASSERTED. With S3
  (interconnect), S2 (read channel) and T4, T7 (table) this is the chain of docs/82 OB-3.
- **Written, not solver results:** (1) the chain itself; (2) the generalization from the table's symbolic watched request to every request; (3) the
  induction over time that joins the ports (each port's three statements at a cycle depend on its own modules and on the table's state, hence on earlier
  cycles).
- **Not achieved:** `rdown_2_ports`, the same invariant with two REAL ports in one induction: TIMEOUT at 3,600 s (kept; not run again). The four other
  monolithic two-port checks of the plan were NOT RUN (docs/86 addition 7). A cover run that would have shown lemma JR's old statement false
  (`rdown_cover_lag`) was stopped unfinished to keep the budget line; that the statement is false stays a reading.
- **Design findings: none.** S2c of stage f.2 failed on unreachable states; JR was a wrong statement. No reachable violation was found by any bounded or
  inductive run; four seeded bugs of the new invariant are refuted from reset.
- **Limits:** reduced sizes; data alignment at latency 4 rests on the interconnect's A4 and on simulation (the whole-L1 round trip exists at latency 2
  only: C5, open).

Whether three written steps over inductive lemmas are "an adequately justified compositional proof" in the sense of docs/85 item 2 is the owner's
judgement; the implementer's view is in section 8.

## 3. OB-8 (composed end-to-end forward progress): disposition

**NOT ESTABLISHED as an end-to-end result (docs/85 item 3 requires a machine-checked composition). Its three layers ARE machine-checked:**

| layer | result (inductive) | assumed |
|---|---|---|
| agent, NONZERO delays | the oldest refill in flight answered within (D + 2)(NM + 8) + D + 1 cycles, the oldest drain within (D + 2)(NM + 7) + D + 1, for a per-interface service bound D (checked: 1, 2, 4) | X-req(D), S-take(D), L-ack(D), W-move(D), R-move(D); port open; no FLUSH operation; lengths 1 to NM |
| L1 service | a write word taken within G + 1; an acknowledgment within (G + 2) WF + G + 1; the next read word within G + latency + 2 (checked: G = 1, 3, 7; latency 1, 2, 4) | a lane granted within G; no zero-word request (the guard's G1); the memory's response |
| lane grant under round robin | a write lane within NLW x NC - 1 cycles, a read lane within NC - 1 | NOTHING (real interconnect, real channel, everything else free) |

**The exact remaining gap:** (a) no single model joins the layers: that the lane layer's wait counter is the service layer's, and the service layer's
bounds are the agent's per-interface D, is established by reading; (b) the join needs the alignment of the agent's and the write channel's word accounts
(the agent offers a word only while the L1 expects it), which is not proved; (c) the external stream and software are bounded by assumption and must hold
an offer until served. Not covered at all: operations behind the oldest in their queue (position times the bound, written); the request handshake of a new
operation; control operations (their own lemmas); binding credits. Exclusions that stay, from the contract: FLUSH and L1 reset (they abort); the external
side; a client that never SEALs or RELEASEs. **Unconditional safety, conditional liveness, finite bounded progress and tightness are kept apart in docs/82
OB-8; tightness is claimed nowhere and the contract requires none.** What prevents closing the gap is model size, not budget: an induction over the agent,
the front, a guard, two channels and the interconnect together is far beyond the two-port joint harness that already timed out.

## 4. AC-70: the final amendment PROPOSAL (not approved; AC-70 stays PARTIALLY SATISFIED)

| item | |
|---|---|
| original requirement | AC-70 (docs/53): "Fairness of external traffic is measured under a hinted PE port and under a saturating external port, and compared with the proved bounds" |
| original failed threshold | T6b (docs/77): "under round robin the largest single wait of any lane request is at most NC - 1 = 3 grants of its bank". **NOT MET: 4 cycles** for a write lane of the system port (docs/78, XF6). Preserved as it is |
| proposed replacement | "Under round robin a READ lane request waits at most NC - 1 cycles and a WRITE lane request at most NLW x NC - 1 cycles, NC being the channels at the bank's arbiter and NLW the write lanes of the channel; for read lanes this needs NLR to divide NB (then two lanes of one read channel never ask for the same bank)." And in docs/39 section 9, which today says that only "the arbiter's local wait bounds under their assumptions" exist: those two bounds named, as bounds of ONE LANE REQUEST, not of a request |
| architectural justification | fairness BETWEEN ports is a property of the arbitration between channels (NC - 1 grants per channel at a bank, PE-1.4). Inside a write channel the oldest word must be written first (two words of one channel for one address are committed in stream order), so a write lane can stand behind at most NLW - 1 older words of its own channel at its bank, each of which the channel bound serves: NLW x NC - 1. That wait is caused by the channel's OWN earlier words; another port can add at most NC - 1 per word. A read channel's lanes hit different banks, so its lane bound is the channel bound |
| does channel-level service imply finite service of every legal request? | YES, machine-checked per layer: the lane bounds above (nothing assumed), and with them the channel service lemmas V1 to V3 (section 3): a write request with all its words is acknowledged, and an outstanding read's next word is delivered, within finite bounds. End-to-end through the agent it is the open OB-8 |
| supporting evidence | proof: `lane_wait_write_*`, `lane_wait_read_*` (inductive; docs/87 group `lane`), with a cover that a write lane DOES wait longer than NC - 1 (so T6b as written is false for writes, not merely unmeasured); `l1svc_*`. Experiment: XF6 and XF6B of stage f (docs/78): channel wait at most 3, lane wait 4 for a system write lane, 2 for the PE's lanes: inside the proposed bounds (3 and 15 for 4 channels and 4 lanes) |
| does a scheduler or interface contract depend on the three-cycle lane bound? | NO, by a search of docs/30, 39, 60, 73, the three scheduling models (`model/cycle/sched.py`, `sched_e.py`, `sched_v2.py`), the agent and the DMA engines: no clause and no code uses a per-lane wait bound; the engines and the agent hold a request until it is served, without a timeout; docs/39 section 9 gives no request latency bound. T6b was a threshold of one experiment |
| consequences for upstream clients | none for correctness. For sizing: a client that budgets for the worst lane wait must use NLW x NC - 1 for writes (7 cycles with 1R1W banks and two ports, 15 with single-port banks; not 1 or 3) and NC - 1 for reads. The bounds are per lane request; a request's latency also depends on its length, the FIFO and the client's own word supply (section 3) |

**Corrections of docs/84 section 9:** the clause is docs/39 section 9, not "DP-3"; the read-lane figure `NL x NC - 1` is withdrawn (NC - 1, under the
divisibility condition); the write-lane figure `NL x NC - 1` stands and is now proved.

## 5. RTL corrections and regression

**No RTL correction: no reachable design defect was found.** Six RTL files gained formal statements or formal-only observation ports; outside
`ifdef FORMAL...` every RTL file is byte-identical to stage f.2's final commit (a unit test checks it), so stage f.2's simulation evidence applies unchanged
and no workload run was needed (0 of 24). The mechanisms-off comparison was repeated on the final RTL all the same: 1,200 of 1,200 records of
stage b identical. Candidate regression on the stage's final files: docs/87 section 2 (every stage-f.2 check that reads a changed
file and that the candidate needs; exceptions listed in docs/86 addition 3 with their reasons). The five timed-out checks of stages d and e were not run.

**Proof assumptions and exact revisions.** Every `assume` of every formal block and harness the candidate's obligations read: docs/88 (66 statements in 29 files, 20 entries,
each with provenance, justification and discharge; the newly introduced ones are M-flush (corrected), M-nonzero, M-absport, S-grant-wr, S-agent-delay,
H-lane). Per lemma, the hash of every file it read: docs/82.

| what | revision |
|---|---|
| owner decision and plan with the findings by reading, before any change | `25c7543` |
| additions 1 to 8 of the plan, each before the runs it concerns (addition 8: while its one run was in progress) | `72012f5` (1), `1f8d392` (2), `d56ad97` (3), `465c2ef` (4), `0b8a93b` (5), `775cead` (6), `168bf01` (7), `4fa05a0` (8) |
| the RTL (formal statements only) and the harnesses of every recorded result; results, matrices, this addendum | `c12a9a0`; docs/87 section 2 compares every record's file hashes with the files of this commit and names the five rows that differ (four seeded bugs and the timeout, on the harness before addition 4) |
| stage f.2 (the design logic of this stage is byte-identical to it) | `945b0d3` |

## 6. Remaining blockers and deferred items (none waived)

| item | state |
|---|---|
| AC-38, AC-81 (CI) | **NO CI RESULT.** Every job is refused before it starts (account billing; docs/84 section 8). Reproduction: `gh workflow run ci.yml --ref main` after the billing issue is resolved; requirements: the repository's workflow, Ubuntu runner, Verilator 5.x, Yosys 0.4x or later with yosys-smtbmc and z3, Python 3.11 with `requirements.txt`. No local result is offered in its place |
| Docker | client installed, daemon not running, not started (not requested). `docker build -t aix-pe-ci -f ci/Dockerfile .` then `docker run --rm -v "$PWD":/w -w /w aix-pe-ci make pe1_5d-reports` |
| AC-76 (64 x 64 full-top path attribution) | NOT reopened (docs/85 item 8). Open: the generic flow did not complete in 45 minutes; proxies only, no timing |
| AC-73 (reduced-scale workload coverage) | NOT reopened. Open: no reduced-scale residency workload exists; the criterion stays PARTIALLY SATISFIED |
| AC-70 | PARTIALLY SATISFIED; section 4 is a proposal |
| OB-8 | NOT ESTABLISHED end to end (section 3) |
| C1 to C3, C5 (remainder), C6, C7 of docs/61; the top level without a formal check | open, as in docs/84 section 10 |
| the five timeouts of stages d and e; `rdown_2_ports` of this stage | TIMEOUT records, preserved |

## 7. Recommended final candidate and model version

Candidate (unchanged, docs/85 item 6): `L1CFGV = 1`, `L1OWN = 1`, `L1OWNRC = 1`, `L1OWNPR = 0`, `L1OWNRB = 0`, round-robin bank arbitration,
`SARSRR = 1`, shared credits; `L1ORG = 0`; read latency 1 selected, 2 and 4 verified supported configurations. Model: **V2**
(`model/cycle/sched_v2.py`), approved by the owner as the recommended PE-1.5 model version; not refitted, not extended, not frozen here; V1 unchanged. The
external-latency and credit-capacity cliffs of docs/83 are recorded as INPUTS TO FUTURE SYSTEM-LEVEL MODELLING, not as PE-1.5 tasks. Production defaults
are unchanged: every one of these switches still defaults to the reference.

## 8. Recommendation: CONDITIONAL CLOSURE, not unconditional; no further stage proposed

- **Unconditional closure: no.** OB-8 is not established end to end; AC-38 and AC-81 have no CI result; AC-70, AC-73, AC-76 are partial.
- **What changed since docs/84:** the one item docs/84 called "worth closing first", the read half of the bank-level ownership proof, now rests on
  inductive lemmas in every step and has no open assumption (E-b is asserted); two defects of stage f.2's evidence were found and repaired; the lane-level
  fairness question has a proved answer; progress has machine-checked layers down to the arbiter.
- **Why not continued blocking:** what remains is of two kinds. External: CI billing. Structural: a machine-checked end-to-end progress bound and a
  monolithic multi-port induction need models that the available flow does not close within the time limit (the two-port joint harness timed out), and the
  contract gives no latency bound that would require them (docs/39 section 9); more budget of the same kind would not change this. Neither is a known
  defect.
- **The conditions the implementer would attach** (each an open obligation, none a waiver): a qualifying CI result (AC-38, AC-81); the owner's decision
  on the AC-70 amendment; OB-8 carried as "layers established, composition written"; OB-3 accepted as a compositional proof with three written steps and a
  timed-out monolithic alternative, OR, if the owner does not accept that, OB-3 carried open in exactly that form; AC-73 and AC-76 carried with their
  stated limits; the C obligations of docs/61.
- **If the owner requires OB-3 without written steps or OB-8 end to end before any closure:** that is continued blocking, and what precisely prevents it is
  in sections 2 and 3: model size against the per-check time limit, not a known failure.

Stopped for the final review.
