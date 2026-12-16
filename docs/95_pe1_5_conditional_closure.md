# 95. PE-1.5 — CONDITIONAL ARCHITECTURAL CLOSURE; VERIFICATION OBLIGATIONS OPEN

> Status: the FINAL PE-1.5 CONDITIONAL CLOSURE DOCUMENT, prepared on the architecture owner's instruction (docs/90). **Authorized status: PE-1.5 —
> CONDITIONAL ARCHITECTURAL CLOSURE; VERIFICATION OBLIGATIONS OPEN.** This is NOT an unconditional verification closure, NOT an overall PASS, and NOT an
> authorization to start PE-2. Production defaults are unchanged. No contract amendment is applied. The pin of section 3 is for reproducibility; it is not
> a verification freeze. No formal run, workload experiment, DSE, synthesis exploration or design change was made for this package.
>
> Annexes, part of the package: docs/91 (the OB-3 composition, for independent review), docs/92 (the OB-8 missing invariant), docs/93 (the AC-70 amendment
> text), docs/94 (verification-infrastructure improvements for PE-2), docs/82 (proof-obligation matrix, generated), docs/88 (candidate assumption matrix,
> generated), `spec/pe1_5/candidate_configuration.yaml`. Earlier reviews: docs/84 (closure review), docs/89 (addendum). Decisions: docs/90.

## 1. Consolidated acceptance-criterion matrix (docs/53: AC-41 to AC-82; AC-38 of PE-1.4)

No criterion text is changed. "Owner" names the decision record. Nothing below is upgraded by this document.

| criteria | subject | status | set by / evidence |
|---|---|---|---|
| AC-41 to AC-47 | plan, matrix, baselines, provenance | approved with amendments | owner, docs/54 |
| AC-48 to AC-50 | stage a: formal carry-over | ACCEPTED WITH OPEN OBLIGATIONS | owner, docs/56 |
| AC-51 to AC-56, AC-58, AC-59 | modelling framework, capacity and residency | accepted with open obligations | owner, docs/63 |
| AC-57 | planner | **PARTIALLY SATISFIED** | owner, docs/63; carried (section 9) |
| AC-60, AC-61, AC-65 | ownership contract, RTL against the reference checker, seeded bugs | SATISFIED | owner, docs/69 |
| AC-62 | a consumer cannot access an incomplete destination, enforced and formally checked | **PARTIALLY SATISFIED** (owner, docs/69). Write half: accepted (docs/85). Read half: OB-3, **COMPOSITIONAL PROOF PROPOSED — MANUAL REVIEW PENDING** (docs/90) | docs/82, docs/91 |
| AC-63 | ownership safety proved, inductive | **PARTIALLY SATISFIED** (owner, docs/69); pending the same review | docs/82, docs/91 |
| AC-64 | reset recovery | SATISFIED within the approved reset-recovery and token-lifetime contract | owner, docs/69 |
| AC-66 | cost reported | SATISFIED within the approved scope | owner, docs/69 |
| AC-67 | urgency evaluated | SATISFIED as an evaluation, negative result; the hint removed | owner, docs/76 |
| AC-68, AC-69, AC-71, AC-72 | waiting bound per arbiter; shared credits; the agent; resource dependencies | SATISFIED | owner, docs/76 |
| AC-70 | fairness under a saturating external port against the proved bounds | **PARTIALLY SATISFIED.** The original lane threshold was NOT MET and stays so. Amendment approved IN PRINCIPLE; exact text PENDING APPROVAL (docs/93). On approval: SATISFIED UNDER AMENDED CONTRACT, not satisfaction of the original criterion | owner, docs/80, 85, 90 |
| AC-73 | mechanisms validated together at reduced scale and at 64 x 64 | **PARTIALLY SATISFIED**: 64 x 64 accepted (docs/85); reduced-scale workload coverage OPEN | owner, docs/85, 90 |
| AC-74 | read latency 4 | accepted as a verified supported configuration; default latency unchanged (owner, docs/85). Limits: the whole-L1 round trip not taken to latency 4 (C5); its guard lemmas were proved only in stage f.3 (section 8) | docs/83, docs/87 |
| AC-75 | registered validation and boundaries, overhead quantified | PARTIALLY SATISFIED | owner, docs/80 |
| AC-76 | cost and structural timing risks with path attribution at L1 and subsystem scale | **PARTIALLY SATISFIED**: L1 at 64-byte words and the subsystem at 8 x 8 done; the 64 x 64 top OPEN | owner, docs/85, 90 |
| AC-77 | no technology-specific claim | holds | all reports |
| AC-78 | `L1ORG = 1` compared under matched conditions | comparison accepted; `L1ORG = 1` NOT adopted | owner, docs/85 |
| AC-79 | all seeded-bug categories detected on the final files | PARTIALLY SATISFIED | owner, docs/80; carried |
| AC-80 | manifests before runs; raw results; hashes; a final reproduction pass | PROPOSED partially satisfied in docs/84; not separately decided; carried as OPEN (no single final reproduction pass of every record) | docs/84 |
| AC-81, AC-38 | CI | **NO CI RESULT** | owner, docs/85, 90 |
| AC-82 | final engineering report with every unresolved risk and assumption | this document with its annexes is offered as that report | owner to decide |

## 2. Final proof-obligation matrix (generated in full, with every lemma's record and file hashes: docs/82)

| id | requirement | status |
|---|---|---|
| OB-1 | Ownership and permission safety (docs/60 OI-1 to OI-7) | **ESTABLISHED** |
| OB-2 | No unauthorized write (docs/60 OI-2, property B1) | **ESTABLISHED-COMPOSED** |
| OB-3 | No unauthorized read (docs/60 OI-3, property B2), and no reuse of a range under an old request (OI-6, B4) | **COMPOSITIONAL PROOF PROPOSED — MANUAL REVIEW PENDING** |
| OB-4 | SEAL and pending-write ordering (docs/60 CT-3, RC-4) | **ESTABLISHED** |
| OB-5 | No lost or duplicate operation | **ESTABLISHED** |
| OB-6 | Credit and operation conservation of the system-side agent (docs/73 P1, P4) | **ESTABLISHED** |
| OB-7 | Arbitration fairness | **ESTABLISHED** |
| OB-8 | Conditional end-to-end forward progress of an operation through the agent and the L1 (docs/73 section 2.4; docs/85 item  | **NOT ESTABLISHED** |
| OB-9 | Validated configuration (docs/60 CF-1 to CF-9; finding F-1) | **ESTABLISHED** |
| OB-10 | Read latency 4 (AC-74) | **ESTABLISHED** |

Open formal obligations outside this list, unchanged since docs/84: C1 to C3, C5 (remainder), C6, C7 of docs/61; no formal check of the top level
`rtl/matrix_subsystem_top.sv`.

**The six timeout records, preserved; none was run again:**

| check | stage, record | disposition |
|---|---|---|
| `own_l1_1r1w`, `own_l1_1rw_latency_2`, `own_l1_l1_reset` (bounds 16 and 18) | d, `results/pe1_5d/formal/ledger.jsonl` | TIMEOUT. Their content at bound 12 is recorded BOUNDED (`own_l1_*_bound_12`); their write properties B1, B3 are OB-2 (accepted); their read properties B2, B4 are OB-3 (review pending) |
| `agent_progress_within_7`, `agent_progress_within_8` (bound 30) | e, `results/pe1_5e/formal/` | TIMEOUT. The bound-16 form is recorded BOUNDED with unreached covers; the agent's bound is inductive under zero-delay (f.2) and bounded-delay (f.3) service assumptions; end to end: OB-8, NOT ESTABLISHED |
| `rdown_2_ports` | f.3, `results/pe1_5f3/formal/partial_rdown_rdown_2_ports.json` | TIMEOUT of the induction (bmc PASS to 10). The two-port case rests on the compositional argument of docs/91, review pending. No monolithic two-port proof is claimed |

## 3. Candidate configuration, exact revisions, the pin

**Recommended candidate (owner, docs/90 item 5), unchanged:** `L1CFGV = 1`, `L1OWN = 1`, `L1OWNRC = 1`, `L1OWNPR = 0`, `L1OWNRB = 0`, round-robin bank
arbitration (`L1POL = 1`), `SARSRR = 1`, shared credits (`SACRM = 1`); read latency `L1RLAT = 1` (2 and 4 verified supported); `L1ORG = 0`.

**The complete configuration** (`spec/pe1_5/candidate_configuration.yaml`): the hardware section of the recorded 64 x 64 candidate run
`XG1__rv_i_layered_g8_m8__candidate__steady`, which the simulation executable is built from and checks against.

| group | parameters as the recorded run sets them |
|---|---|
| matrix engine and schedule | `R=64` `C=64` `KMAX=128` `F=4` `NC=2` `NP=1` `BW=128` `PF=2` `BWR=2` `TOPO=0` `DENSE=0` `NCB=1` `CARB=1` `GVU=0` |
| L0 | `L0NB=8` `L0WB=64` `L0DEPTH=512` `L0RLAT=1` `L0TP=1` `L0MAP=0` `L0RB=6` `L0ARB=0` `L0ACC=1` `L0FIX=0` `L0MASKG=1` `L0RDW=0` `L0RARB=0` `L0RBND=8` `L0WBND=16` `L0WARB=4` `L0WFIX=0` `L0RX=1` `L0RPOL=3` |
| DMA in / out and ingress | `DMA=1` `INGQ=16` `INGNI=4` `INGORG=2` `DMAO=1` `DOISS=0` `DONL=4` `DORW=16` `DOEGQ=0` `DONO=4` `DMAC=1` `DIDQ=4` `DIOQ=2` |
| L1 | `L1=1` `L1NB=8` `L1DEPTH=1024` `L1MASKG=1` `L1TP=1` `L1RLAT=1` `L1NP=2` `L1NLR=4` `L1NLW=4` `L1RQ=4` `L1WQ=4` `L1RB=16` `L1WF=16` `L1POL=1` `L1BND=16` `L1CV=2` `L1CFGV=1` `L1OWN=1` `L1OWNR=8` `L1OWNRC=1` `L1OWNPR=0` `L1OWNRB=0` `L1ORG=0` |
| system-side agent (a stand-in) | `SYSA=1` `SARSRR=1` `SACRM=1` `SACR=4` `SAFW=2` `SAFR=2` |
| not named by the run: at the default of `rtl/matrix_subsystem_top.sv` | `RW=4` `CW=4` `KW=5` `FW=3` `TW=10` `DMADQ=2` `DODQ=2` `DOCQ=4` `L1OWNGW=4` `SAOPQ=4` `SARSQ=4` `DOBYP=0` `RSW=8` |

Of these, 30 differ from the RTL's defaults (the workload scale and the switched-on mechanisms): `R`, `C`, `KMAX`, `BW`, `PF`, `BWR`, `L0NB`, `L0WB`, `L0DEPTH`, `CARB`, `DMA`, `INGQ`, `INGNI`, `L0WBND`, `L0WARB`, `INGORG`, `L0RX`, `L0RPOL`, `DMAO`, `L1`, `L1DEPTH`, `L1NP`, `L1CV`, `DMAC`, `DIOQ`, `L1CFGV`, `L1OWN`, `L1OWNRC`, `SYSA`, `SARSRR`. **Production
defaults are unchanged:** every candidate switch (`L1CFGV`, `L1OWN`, `L1OWNRC`, `SYSA`, `SARSRR`, ...) still defaults to the reference in the RTL and in
`config/schema.yaml`. The agent (`SYSA = 1`) is a stand-in for the system side, with `SACR = 4`, `SAFW = SAFR = 2` in the candidate's runs.

**Exact revisions.**

| what | revision |
|---|---|
| design logic of the candidate (RTL outside `ifdef FORMAL...`) | `ae2210c` (stage f.2: read latency 3 and 4); byte-identical in `945b0d3` and in every later commit (unit test) |
| stage f.2 results (workloads, model validation, path attribution, formal) | `3bb5a3a`, pinned `945b0d3` |
| stage f.3 results (formal only: formal statements, harnesses, records, docs/82, 87, 88) | `c12a9a0`, pinned `8f3f0ef` |
| earlier stages | f `95d27bb`, e `d9e4d31`, d.1 `d15e203`, d `df7ac65`; PE-1.4 closure tag `pe1_4-closure` (`e58aee8`) |
| this closure package (documents only; the obligation list's statuses as the owner set them) | the commit that carries this document, tagged `pe1_5-conditional-closure` |

**The pin.** The git tag `pe1_5-conditional-closure` names the commit of this package: the reviewed candidate RTL, every evidence record and every
document as reviewed. It is a reproducibility pin. It is not a freeze of the design, of the model or of the verification state, and the tag's message says
so.

## 4. Model V2: validation and applicability limits

**Model V2 (`model/cycle/sched_v2.py`, `VERSION = "v2-proposed"`) is the recommended performance-model baseline (owner, docs/85, docs/90). V1
(`model/cycle/sched.py`, unchanged since `df7ac65`, with the stage-e extension `sched_e.py`) is preserved for historical reproducibility; its H2 results
are untouched.** V2 is not refitted, not extended and not formally frozen.

| | V1 | V2 |
|---|---|---|
| independent holdout, 32 runs (configurations not run when V2 was written; criterion pre-registered in docs/81) | mean absolute error 35.88 %, worst 243.8 %, above 10 %: 21 | **mean 1.38 %, worst 8.5 %, above 10 %: 0** |
| integrated DSE rows, 34 runs (NOT holdout) | mean 17.04 %, worst 128.0 %, above 10 %: 9 | mean 0.80 %, worst 8.0 %, above 10 %: 0 |

- **What V2 changes:** the external request latency of operations in flight overlaps up to the in-flight limit (V1 serialized it), and a credit pool.
- **Applicability (the domain it was validated in):** external request latency 0 to 512 cycles; 2 or 4 operations in flight per direction; 2 to 8 SHARED
  credits; a split or shared link at 256 bytes per cycle; 1R1W or single-port banks under round robin; the four workload shapes tried; 64 x 64.
- **Weakest class:** binding credits (2): -0.2 % to +8.5 % (V2 holds a credit from an operation's start, the RTL from the external grant).
- **NOT claimed:** a gated external interface (V1's stage-d statement stands: within 10 %, visibly off); read latency as a factor; R4 levels;
  saturation; more than two ports; reduced scale; vector-dependent workloads beyond those of the stage-b domain statement.
- **Inputs to future system-level modelling, not PE-1.5 tasks (owner, docs/85):** the performance cliffs of the candidate's neighbourhood: external
  request latency 256 alone costs +68 to +70 % cycles; with 2 credits +128 to +143 %; with 4 in flight and 4 credits +18 to +24 % (docs/83 section 1).

## 5. OB-3: the three composition steps (full presentation with every lemma and record: docs/91)

Status: **COMPOSITIONAL PROOF PROPOSED — MANUAL REVIEW PENDING.** Machine-checked [MC] and manual [MAN] parts:

- **[MC] lemmas, each inductive:** S3 / A4 (interconnect: a bank read only for a lane that asks; responses), S2 (read channel: a lane asks inside the
  request on the lanes), GF (guard: flush length), T (table: T4 permission at acceptance, T6 transitions, T7 an outstanding watched read keeps its entry
  not FREE with generation and range), and J(r): the joint invariant of one real port's read channel, read-end tracker and the table with **B2r** (a lane
  that asks while the watched read is on the lanes asks inside its range and the table still holds it), proved for one port alone (latency 1, 2, 4, reset,
  wider sizes) and for one real port beside an ABSTRACT second port, in both roles.
- **Step P [MAN], the ports.** The abstract port is free within four statements; every behaviour of a real port that keeps them is a behaviour of the
  abstract port; a real port keeps them (two are assertions of J(r), two are derived from one assertion and three RTL assignments). Both roles compose by
  induction over time without circular assumption because each port's statements at a cycle are functions of registers and of its own client inputs, never
  of the other port's same-cycle interface signals.
- **Step G [MAN], the generalization.** The table's watched read is picked by an oracle that exists only in formal blocks and does not act on the design.
  For any cycle in which a lane asks, a pick exists (by counting acceptances against the tracker's and the queue's counts) for which B2r applies.
- **Step C [MAN], the chain.** bank read -> lane asks (S3) -> inside the range of an accepted read the table still holds (S2, steps P and G, B2r) -> the
  entry is not FREE and has the generation and range of the acceptance (T7) -> roles (T2, T4, T6) -> B2 and B4.
- **Not claimed:** a monolithic two-port proof (`rdown_2_ports` timed out). **Points for the reviewer:** docs/91 section 9.

## 6. OB-8: the precise missing invariant (full statement: docs/92)

Status: **NOT ESTABLISHED. Mandatory PE-2 integration entry gate.** Machine-checked, each on its own side: the agent's bound with per-interface service
delays D; the L1 channels' service bounds under lane grants within G; the lane-grant bounds under round robin; the agent's unconditional conservation.
**Missing: the alignment of the agent's and the L1's accounting**, for `p_open && !ab`:

- **W-ALIGN.** `l1_wr.wc = wc_all - wc_ak` (outstanding write requests = refills in flight not acknowledged), in the same order with equal lengths and
  identifiers; `l1_wr.exw = w_rem + lengths of the refills whose data phase has not started` (words the L1 expects = words the agent has still to move),
  hence "offered implies expected" and "all words moved iff the L1's oldest request has all its words"; an acknowledgment is the agent's oldest
  not-acknowledged refill's.
- **R-ALIGN.** `l1_rd.rc = rc_all - rc_dt`; the channel's requests are the agent's drains with data not complete, in order; the stream words not taken
  are the agent's words still to take.
- With the flush / abort window treated separately (the L1 empties at the start of a flush, the agent at its abort sweep), credits as the agent's own
  account (`crw = wc_xr - wc_dt`, proved) and retirement only after the L1 has finished with an operation.

Where the composition is incomplete: wherever a statement about the agent's stage of an operation must become a statement about the L1's stage of the
same operation (docs/92 section 3). The invariant is a statement to be proved; it has not been checked by any run.

## 7. AC-70: the final proposed amendment (definitions, eligibility, evidence, dependency audit: docs/93)

Status: **PARTIALLY SATISFIED; exact text pending approval; NOT applied.** The original threshold (a lane request waits at most NC - 1 = 3) was NOT MET
(4 cycles, a write lane) and that result stands. The text, verbatim from docs/93 section 3:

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

On approval: **SATISFIED UNDER AMENDED CONTRACT.**

## 8. Historical evidence corrections and reproducibility notes

**Corrections accepted by the owner (docs/90 item 4). The original records are preserved; their replacements are named.**

| what was wrong | original records (preserved, unchanged) | replacement |
|---|---|---|
| the flush assumption added to `rtl/l1/l1_rd.v` in stage f.2 excluded the legal opening of a port in the third or fourth cycle after a reset at read latency 3 and 4 | stage f.2: `s2_read_lane_ownership_latency_4`, `align_writes_2_ports_latency_4`, `rlat4_own_l1_candidate_{1r1w, 1rw, l1_reset}_bound_12`, `org_own_l1_candidate_1r1w_latency_4_bound_12` (`results/pe1_5f2/formal/`) | the corrected statement (M-flush in docs/88), proved of the guard: `guard_flush_length_latency_{1..4}`; rerun on it: `s2_read_lane_ownership_latency_4`, `rlat4_own_l1_candidate_*_bound_12` (`results/pe1_5f3/formal/`); JW at latency 4 inside `rdown_1_port_latency_4`, `rdown_abs_port_0_latency_4`. The `L1ORG = 1` check was NOT rerun (not the candidate) |
| five records were VACUOUS: run without the guard's formal block (no assertion) | stage f.2: `guard_invariant_latency_1_wq3`, `_latency_2`, `_latency_3`, `_latency_4`, `_latency_4_wq3` | the same five names in `results/pe1_5f3/formal/` (`regression.json`, `partial_rlat4_rlat4.json`): INDUCTIVE, with the block; audit `results/pe1_5f3/vacuity_*.json` |
| docs/84 section 9: wrong citation ("docs/39 DP-3") and an unchecked read-lane bound | docs/84, unchanged | docs/89 section 4; docs/93 |
| docs/89 section 6: the Docker command named a file that does not exist (`ci/Dockerfile`) and a `requirements.txt` that does not exist | docs/89, unchanged except for one marked erratum line | section 10 of this document |

**Stage-f.3 deviations, all preserved in docs/86 (additions 2 to 8) and docs/87:** a development run killed by mistake (2,551 s, no result); two ledger
lines written to the closed ledger of stage d.1 and moved (that ledger restored byte-identical); a harness edited while its group ran (one check ended in
an ERROR and was run again; the first record of the group kept); first recorded runs NOT ESTABLISHED at latency 2 and 4 for a missing harness link (kept);
a seeded bug benign in its first harness (two NOT DETECTED records kept); a cover run stopped unfinished to keep a budget line (so that lemma JR's old
statement is false is a reading, not a solver result); one recorded file hash corrected by hand with a note in the record; four planned two-port checks
NOT RUN after the timeout; five record rows on the harness before its correction, named in docs/87.

**Reproducibility notes.** Every stage's plan, thresholds, run lists and budgets were committed before its runs (docs/49 section 4). Every formal record
carries the hash of each file read; docs/83 and docs/87 compare them with their stage's pinned commit. `make pe1_5d-reports` checks that every generated
document (docs/67, 71, 74, 78, 82, 83, 87, 88) equals its records. Local tools of every record: Verilator 5.054, Yosys 0.71 with yosys-smtbmc and z3,
Python 3.11. Not done: one final pass reproducing EVERY PE-1.5 record on the final files (AC-80, carried).

## 9. Remaining obligations (none satisfied, none waived) and PE-2 entry gates

> RECONCILIATION (added after the package review, the only change to this document since the tag `pe1_5-conditional-closure`): the owner's review
> (docs/96) replaces the PROPOSED milestones of the table below by the gates of docs/96 section 2 and adds OB-2 to the review of the composition.

Roles: OWNER = the architecture owner; REVIEWER = an independent reviewer named by the owner; VERIF = the implementer of verification; INFRA = whoever
administers the repository account. **The milestone of OB-8 is the owner's (docs/90); every other milestone below is PROPOSED here for the owner's
confirmation.**

| obligation | scope | risk while open | required closure evidence | role | latest milestone |
|---|---|---|---|---|---|
| **OB-3** read-side ownership | the three written steps of docs/91 over inductive lemmas; two ports, reduced sizes | if a written step is wrong, "no unauthorized read" holds only as far as the single-port lemmas and the bounded two-port compositions (12 cycles) go | an independent review of docs/91 (its section 9 lists what to test), accepted by the owner; then the status may become ESTABLISHED BY COMPOSITION — machine-checked lemmas with manually reviewed composition. Or a counter-argument, and then a corrected proof | REVIEWER, OWNER | **PE-2 entry gate** (proposed): before PE-2 is authorized |
| **OB-8** end-to-end progress | the alignment invariant W-ALIGN / R-ALIGN of docs/92 and the join of the three layers | a hang or a lost acknowledgment at integration would not be excluded by proof (no safety property depends on it) | the invariant inductive in a model with the agent, the front, the guard and the channels, or an accepted reviewed composition; the end-to-end bound stated with external assumptions only | VERIF, OWNER | **MANDATORY PE-2 INTEGRATION ENTRY GATE (owner):** before end-to-end progress is relied on in an integrated PE-2 implementation |
| **AC-70** | the exact amendment text of docs/93 | upstream clients might size for a lane wait of NC - 1 that does not hold for write lanes | the owner's approval of the text (then applied to docs/30, 39, 77; disposition SATISFIED UNDER AMENDED CONTRACT), or its rejection | OWNER | PE-2 entry gate (proposed) |
| **AC-73** | reduced-scale workload coverage of the integrated candidate | interactions that appear only at other scales are untested by workloads (unit grids and protocol scenarios cover the mechanisms at small sizes) | reduced-scale residency workloads (a planner decision: none can be built from the 64 x 64 bases) run with content checks on the candidate | VERIF, OWNER (planner scope) | before the first PE-2 integrated validation (proposed) |
| **AC-76** | path attribution of the integrated 64 x 64 top | the longest structural paths at full scale are known only from the 8 x 8 top and the L1 alone; proxies, no timing | a completed flow on the 64 x 64 top (more time, a hierarchical flow, or a technology flow) with start and end flip-flops and fan-out | VERIF | before any PE-2 timing or physical-design decision (proposed) |
| **AC-38, AC-81** | CI | every result of PE-1.5 is local; none was reproduced by the CI | a completed run of workflow `ci` on the pinned commit or a later one, recorded by `tools/ci_status.py` | INFRA (billing), VERIF | PE-2 entry gate (proposed): PE-2 changes should not start without a working CI |
| **Docker validation** | the container of the CI's simulator version | cross-version behaviour (Verilator 5.020 against 5.054) unverified | the commands of section 10 run to completion, recorded | VERIF | with the CI result (proposed) |
| AC-57, AC-75, AC-79, AC-80 | planner; registered boundaries; seeded bugs of PE-1.4 and stage a on the final files; a single final reproduction pass | as stated in docs/84 section 10 | as stated there | VERIF, OWNER | before an unconditional verification closure of PE-1.5 (proposed) |
| C1 to C3, C5, C6, C7 (docs/61); top level without a formal check | DMA-OUT completion order inductive; the round trip at latency 4; parameter sensitivity; partial words | bounded evidence only for those properties | the inductive proofs, or the owner's acceptance of bounded evidence per item | VERIF, OWNER | before an unconditional verification closure (proposed) |

**PE-2 entry gates, collected:** OB-8 (mandatory, owner); and, proposed: the OB-3 review, the AC-70 text decision, a CI result. PE-2 is not started and
is not authorized by this document. Verification-infrastructure improvements to plan for PE-2: docs/94.

## 10. CI and Docker reproduction instructions

**CI (AC-38, AC-81): NO CI RESULT.** Every job of every run is refused before it starts; GitHub's annotation: "The job was not started because recent
account payments have failed or your spending limit needs to be increased. Please check the 'Billing & plans' section in your settings" (first recorded
on run 49732399468). Nothing in the repository is CI evidence and no local result is offered in its place. When billing is restored:

```
gh workflow run ci.yml --ref main            # or: gh run rerun <run id>; a push to main also triggers workflow "ci" (.github/workflows/ci.yml)
gh run watch                                 # jobs on ubuntu-24.04: lint-unit, protocol, cpp-build, integration, regress, synth-formal, pe1_2, pe1_3, pe1_4, pe1_4c (target-scale on request)
python3 tools/ci_status.py                   # records the result in the repository
```

Environment the workflow sets up, exactly: `ubuntu-24.04`; `apt-get install verilator cmake g++ zlib1g-dev` (Verilator 5.020 on that image);
`pip install numpy pyyaml pytest`; for the synthesis and formal job Yosys with yosys-smtbmc and z3. Targets it runs include `make provenance`,
`make lint`, `make unit`, `make docs` with a check that no generated document changes.

**Docker: NOT PERFORMED** (client 28.4.0 installed; the daemon is not running and was not started). The container reproduces the CI's simulator version:

```
docker build -t aix-pe-verilator-5.020 -f tools/docker/verilator-5.020.Dockerfile tools/docker
docker run --rm -v "$PWD":/w -w /w aix-pe-verilator-5.020 make lint unit
docker run --rm -v "$PWD":/w -w /w aix-pe-verilator-5.020 make pe1_5d-reports      # compares the generated documents with the records; runs no solver
```

**Local reproduction of the pinned state:** `git checkout pe1_5-conditional-closure`; `python3 -m pytest tests/unit -q`; `make pe1_5d-reports`; the
per-stage commands are in docs/83 section 7 and docs/87 section 5.

## 11. What this document does not do

It declares no PASS. It freezes nothing. It changes no production default, no acceptance criterion and no contract text. It applies no amendment. It
upgrades no obligation: OB-3 is pending review, OB-8 is not established, AC-70 is partially satisfied, AC-73 and AC-76 are partial, AC-38 and AC-81 have
no CI result, Docker validation is outstanding. It does not start PE-2.
