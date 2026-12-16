# 84. PE-1.5: consolidated closure review (review stop 6, after stage f.2)

Hand-written. Evidence: docs/83 (stage f.2 results, generated), docs/82 (proof-obligation matrix, generated), and the reports of the earlier stages
(docs/55, 58, 59, 67, 71, 74, 78). Decisions this answers: docs/80; plan: docs/81.
**No PASS is declared. PE-1.5 is not frozen. Production defaults are unchanged. PE-2 is not started. No acceptance criterion of docs/53 was changed.**
Statuses are the owner's where a decision record set them and PROPOSALS otherwise, marked.

## 1. Complete acceptance matrix (docs/53: AC-41 to AC-82)

| criteria | subject | status | set by / evidence |
|---|---|---|---|
| AC-41 to AC-47 | plan, matrix, baselines, provenance | approved with amendments | owner, docs/54 |
| AC-48 to AC-50 | stage a: formal carry-over | ACCEPTED WITH OPEN OBLIGATIONS | owner, docs/56; docs/55 |
| AC-51 to AC-56, AC-58, AC-59 | stages b, c: modelling framework, capacity and residency | accepted with open obligations | owner, docs/63; docs/58, docs/59 |
| AC-57 | planner | **PARTIALLY SATISFIED** | owner, docs/63; unchanged since |
| AC-60, AC-61, AC-65 | ownership contract, RTL against the reference checker, seeded bugs | SATISFIED | owner, docs/69 |
| AC-62 | a consumer cannot access an incomplete destination, enforced and formally checked | **PARTIALLY SATISFIED** (owner, docs/69). PROPOSED: unchanged. The WRITE half at the banks is now established by composition (docs/82 OB-2); the READ half is not (OB-3) | docs/82 |
| AC-63 | ownership safety proved, inductive | **PARTIALLY SATISFIED** (owner, docs/69). PROPOSED: unchanged, for the same reason | docs/82 |
| AC-64 | reset recovery | SATISFIED within the approved reset-recovery and token-lifetime contract | owner, docs/69 |
| AC-66 | cost reported | SATISFIED within the approved scope | owner, docs/69 |
| AC-67 | urgency evaluated, wrong hints safe | SATISFIED as an evaluation, negative result; the hint removed | owner, docs/76 |
| AC-68 | waiting bound per arbiter | SATISFIED | owner, docs/76 |
| AC-69 | shared credits, conservation inductive | SATISFIED | owner, docs/76 |
| AC-70 | fairness under a saturating external port against the proved bounds | **PARTIALLY SATISFIED** | owner, docs/80: the lane-level threshold was not met and is not replaced. Section 9 proposes a contract amendment |
| AC-71 | the agent: parameterized, explicit protocol, a stand-in | SATISFIED | owner, docs/76; `SARSRR = 1` adopted into the candidate (docs/80) |
| AC-72 | resource dependencies documented; no global claim | SATISFIED | owner, docs/76; a machine-checked progress bound for the agent now exists beside the analysis (docs/82 OB-8) |
| AC-73 | mechanisms validated together at reduced scale and at 64 x 64, content checks on every run | PROPOSED: **PARTIALLY SATISFIED**. 64 x 64: 59 runs, all pass. Reduced scale: scenarios and unit benches only; no reduced-scale workload exists for the candidate (a blocker, section 10) | docs/83 section 1 |
| AC-74 | read latency 4 in the bank and the response pipeline; unit grid, scenarios, formal set; latency 1 and 2 cycle-identical | PROPOSED: **SATISFIED**, with one limit: the stage-a whole-L1 round-trip invariant was not taken to latency 4 | docs/83 section 2 |
| AC-75 | registered descriptor validation and registered memory-interface boundaries, overhead quantified | PARTIALLY SATISFIED | owner, docs/80 |
| AC-76 | cost and structural timing risks with module-level path attribution at L1 (64-byte words) and subsystem scale, start and end flip-flops, fan-out | PROPOSED: **PARTIALLY SATISFIED**: done for the L1 at 64-byte words and the integrated subsystem at 8 x 8; the 64 x 64 integrated top did not complete the generic flow | docs/83 section 4 |
| AC-77 | no technology-specific claim | holds: every structural figure is labelled a proxy; no frequency, area or power anywhere | all reports |
| AC-78 | `L1ORG = 1` compared under matched conditions; not adopted | PROPOSED: **SATISFIED** | docs/83 section 3 |
| AC-79 | all seeded-bug categories detected on the final files | PARTIALLY SATISFIED (owner, docs/80). The classes of stages d, d.1, e, f are refuted again on the candidate; the eighteen of PE-1.4 and those of stage a were not rerun on the files that read latency 4 changed | docs/83 section 6 |
| AC-80 | manifests before runs; raw results; hashes; a final reproduction pass | PROPOSED: **PARTIALLY SATISFIED**: every list, threshold and budget of stages d.1 to f.2 was committed before its runs, every record carries file hashes; a single final pass that reproduces EVERY record of PE-1.5 on the final files was not made (the regression of section 6 covers the formal groups and the mechanisms-off records) | commit order; docs/83 |
| AC-81, AC-38 | CI | **NO CI RESULT** | section 8 |
| AC-82 | final engineering report with every unresolved risk and assumption | PROPOSED: this document and docs/82 are offered as that report; the owner decides whether they are sufficient | this document |

## 2. Candidate configuration and rationale

| parameter | candidate (docs/80) | default in the RTL (unchanged) | rationale, with where the evidence is |
|---|---|---|---|
| `L1CFGV` | 1 | 0 | closes finding F-1; 0 cycles (docs/67) |
| `L1OWN`, Option B, 8 entries, generation width 4 | 1 | 0 | the approved contract; +0.02 % (docs/67) |
| `L1OWNRC` | 1 | 0 | removes the write-request-to-SEAL-answer path; 59 flip-flops, about 4 cycles per run (docs/71) |
| `L1OWNPR` | 0 | 0 | no gain in the longest path group (docs/71) |
| `L1OWNRB` | 0 | 0 | negative result accepted (docs/78, docs/80); RTL retained behind its parameter |
| bank arbitration | round robin (`L1POL = 1`) | as configured | bounded for both ports, measured at its bound; static levels starve the low port (docs/78) |
| agent response stage `SARSRR` | 1 | 0 | the fixed order permits starvation; round robin is proved bounded, 0 cycles (docs/78) |
| credits | shared, 4; 2 in flight per direction | - | reference policy (docs/76). Sizing rule from this stage: in flight per direction x 2 <= credits, and more in flight for external latencies above 64 cycles (docs/83 section 1) |
| `L1ORG` | 0 | 0 | the reference; `L1ORG = 1` is cycle-identical and cheaper in generic logic but is not adopted (docs/54, docs/83) |
| `L1RLAT` | 1 | 1 | latency 2 costs nothing measurable; latency 4 costs +0.1 % to +0.9 % on 1R1W banks, more on single-port banks and gated interfaces (docs/83) |

## 3. Integrated validation and DSE (AC-73)

docs/83 section 1. 59 of 59 runs pass every content check. The candidate's neighbourhood is flat in read latency, in-flight limit, credits and bank type
(0.0 % to 0.9 %); the one cliff is the external request latency, as an INTERACTION with the in-flight limit and the credits (+70 % at 256 cycles with 2 in
flight; +18 % to +24 % with 4 in flight and the candidate's 4 credits, which then bind; +128 % to +143 % with 2 credits). Read latency 4 on single-port banks
is super-additive on the symmetric workload (+8.3 %). The DSE selects nothing.

## 4. Read latency 4 (AC-74)

docs/83 section 2. RTL: two more read stages in `l1_bank.v`; the guard's and the interconnect's parameter checks; the read channels' formal memory model.
Latency 1 and 2 unchanged: 84 of 84 historical unit points identical, 1,200 of 1,200 mechanisms-off records identical. Latency 3 and 4: 48 unit point-seeds,
the ownership scenarios in both benches at three latency-4 points, 21 workload runs, the guard, interconnect and read-channel lemmas INDUCTIVE at latency 4,
the two-port composition BOUNDED. Not done: the whole-L1 round-trip invariant of stage a at latency 4 (the open remainder of obligation C5).

## 5. `L1ORG = 1` (AC-78)

docs/83 section 3. Cycle-identical to `L1ORG = 0` in 18 of 18 matched pairs (latency 1, 2, 4; both bank types; steady, gated; external latency 256); the
same storage; 24 % fewer two-input functions for the L1 at 64-byte words; the same longest-path proxy. Not adopted.

## 6. Subsystem critical-path attribution (AC-76)

docs/83 section 4. Longest path of the L1 at 64-byte words: 98 levels, the write request into the write channel's expected-words counter. Longest path of the
integrated subsystem at 8 x 8: 213 levels, from the L0 readers into the matrix engine; the memory hierarchy's own boundaries reach 113 (agent to L1 write
channel) and 107 (DMA-OUT to L1 write channel); ownership first appears at 75. All structural proxies. The 64 x 64 integrated top did not complete.

## 7. Model V1 against V2

docs/83 section 5. V1 (`model/cycle/sched.py`, frozen, H2 results untouched): valid for external request latencies up to 64 cycles; out of its domain above
(it serializes the request latency per direction). V2 (`model/cycle/sched_v2.py`, `v2-proposed`): overlaps up to the in-flight limit and models the credit
pool; differences and assumptions in docs/81 section 5 and in the module. Holdout (32 configurations never run before, pre-registered): **V2 within 10 % on
32 of 32 (mean 1.4 %, worst 8.5 %); V1 above 10 % on 21.** V2's weakest class is binding credits, as named in advance. Nothing was fitted. **V2 is not
adopted and not frozen.** Recommendation: adopt V2 as the model of record for the system-side agent WITH its stated domain, keeping V1 for the H2 comparison;
that is the owner's decision.

## 8. CI and Docker

- **CI: NO CI RESULT (AC-38, AC-81).** Every job of every run is refused before it starts. Exact blocker, as GitHub reports it on run 49732399468 (commit
  `ae2210c`) and on every run of this stage: "The job was not started because recent account payments have failed or your spending limit needs to be
  increased. Please check the 'Billing & plans' section in your settings". Nothing in this repository is CI evidence. When billing is restored:
  `gh run rerun <run id>` or a push to `main` triggers workflow `ci` (`.github/workflows/ci.yml`); `python3 tools/ci_status.py` records the result.
- **Docker: not performed.** The Docker client is installed on this machine (28.4.0) and the daemon is not running ("Cannot connect to the Docker daemon at
  unix:///Users/.../.docker/run/docker.sock"); it was not started by this work. No container validation is claimed. To reproduce independently in the
  container of the CI: `docker build -f tools/docker/verilator-5.020.Dockerfile -t aix-pe-ci .` then
  `docker run --rm -v "$PWD":/w -w /w aix-pe-ci make pe1_5d-reports` and the targets of section 11.
- Local tools of every record: Verilator 5.054, Yosys 0.71 with z3, Python 3.11 (the versions are in the result files).

## 9. AC-70 and channel-level fairness: evaluation and a PROPOSED contract amendment (docs/80 item 1)

**The failure stays on the record:** threshold T6b of docs/77 ("under round robin the largest wait of one LANE request is at most 3 cycles") was NOT MET
(4 cycles, a write lane of the system port; docs/78 section 2). It is not replaced. AC-70 stays PARTIALLY SATISFIED.

**Is a channel-level bound sufficient for the architectural contract?** What the contract's users need from the bank arbiters is (a) that no port can be
starved by another, and (b) a bound on how long an accepted request can be delayed by OTHER ports. Both are properties of the arbitration BETWEEN channels:
the arbiter's clients are the ports' read and write channels (docs/30, `rtl/l1/l1_xbar.v`), and its proved bound (NC - 1 grants) is per channel at a bank.
Inside a channel, the order in which its own lanes are served is the channel's own business and cannot be caused by another port: writes are served oldest
word first; reads lowest lane first, which is bounded by the read window (a lane that is passed over holds back the stream until the store fills and the
lower lanes stop). A LANE's wait is therefore bounded by the channel bound times the lanes of its own channel that can be ahead of it at the same bank:
at most NL x NC - 1 cycles under round robin (15 for 4 lanes and 4 channels on single-port banks; 7 on 1R1W banks). The measured 4 cycles are inside it.
So: channel-level fairness IS the inter-port guarantee the architecture needs; a lane-level figure is a derived, weaker number and should be stated as such.

**Proposed amendment (for review; nothing is changed by this proposal).** In the L1 port contract (docs/39, progress clause DP-3) and in AC-70's reading:

> "Fairness between ports is guaranteed per CHANNEL (a port's read direction or write direction) at each bank: under round robin a channel that asks for a
> bank is granted within NC - 1 grants of that bank, NC being the number of channels sharing the bank's arbiter. Within a channel, lanes are served in the
> channel's own order (writes: oldest word first; reads: lowest lane first, within the read window). A single lane request therefore waits at most
> NL x NC - 1 cycles, NL being the lanes of its channel. No tighter per-lane bound is claimed."

Status of the two numbers in that text: NC - 1 per channel is PROVED (PE-1.4) and measured at its bound (stage f, XF6B); NL x NC - 1 per lane is DERIVED by
the argument above and is NOT machine-checked. If the owner approves the amendment, AC-70 could be re-read against it; until then it is partial.

## 10. Failed thresholds, deviations and outstanding blockers (all stages)

**Thresholds not met, kept as they were written:**

| threshold | where | result |
|---|---|---|
| T6b: a lane request waits at most 3 cycles under round robin | docs/77, stage f | 4 cycles; NOT MET; AC-70 partial |
| the registered boundary shortens the port's longest path group by at least 15 levels | docs/77, stage f | 9 levels; the boundary is not proposed |
| every seeded bug of the boundary detected in simulation | docs/77, stage f | 2 of 4 then; 3 of 4 now with the changing client; the fourth is harmless while the equality holds and is refuted formally |

**Formal results that are NOT ESTABLISHED (none upgraded):**

| obligation | state |
|---|---|
| the three two-port checks of stage d (bounds 16 and 18) | TIMEOUT records preserved, not rerun. Their write properties (B1, B3) are now established by composition (docs/82 OB-2, OB-1); their read properties (B2, B4) are not (OB-3): two lemmas, S2c and JR, are not inductive without a joint invariant of the read channel and the front's tracker |
| assumption E-b of the table (`RQF = RQ + 2`) | not discharged: it is lemma JR |
| the agent's bounded progress at 30 cycles (stage e) | TIMEOUT records preserved, not rerun. Superseded in content by the inductive potential bound for the oldest refill and drain (OB-8), under zero-delay service assumptions that INCLUDE the L1's service of the agent's requests (an assumption about another design block, not proved of the L1 and not composed with it: status ESTABLISHED-CONDITIONAL, not an end-to-end bound through the L1); for operations further back, for control operations, with service delays, binding credits, flushes: not machine-checked |
| the decomposition attempt of stage f (the L1 alone by plain induction) | NOT ESTABLISHED; superseded by the lemma route of this stage for writes |
| C1 to C3, C5 (remainder), C6, C7 of docs/61 | open: DMA-OUT order inductive; the round trip at latency 4; parameter sensitivity; partial words in composed paths |
| the top level `matrix_subsystem_top.sv` | no formal check; simulation, lint, record equivalence |

**Deviations of this stage from docs/81, each stated where it occurs:** no reduced-scale workload run (not constructible); the round-trip invariant not
taken to latency 4; the 64 x 64 top not synthesized; the read lemma S2 restated without its counting part (attempted separately); the first recorded runs
of the safety and latency-4 groups had an incomplete flush invariant in the read channel's formal block at latency 2 and 4 (two and two checks NOT
ESTABLISHED), kept as `*_first_run_incomplete_flush_invariant.json` beside the rerun (all four INDUCTIVE in the rerun, after assertions were added to the formal block only); one check added to the plan before it was run (docs/81 section 6, addition 1: `reg_table_rc_l1_reset`, the table in the candidate's mode with the L1's reset, INDUCTIVE), because the obligation matrix showed that the reset case had been proved for the other two modes only; the proof-obligation matrix is docs/82 and the results are docs/83.

**One change that touches the record of an earlier stage, stated here because it is one.** The formal closure added statements to the formal blocks of
`rtl/l1/l1_rd.v` and `rtl/l1/l1_wr.v`, among them one new module assumption in the read channel (a flush lasts at least the read latency; discharged by the
guard's G4; listed in docs/82 OB-2 and OB-3). Stage a's assumption matrix (`formal/pe1_5a/ag_matrix.yaml`, docs/55) claims that every assumption of those
files is listed, and it was reviewed on the files of the tag `pe1_4-closure`. It was NOT extended: `tools/pe1_5a_ag.py` now reads a file of the tag at the
tag, so that stage a's record stays what was reviewed (`results/pe1_5a/` is byte-identical). The side effect is ONE line of docs/55, the content hash of that
tool in its reproducibility table. If the owner prefers the other reading (the matrix is a living list and gets a fourth module entry), that is a small
change, to be made on instruction. Also: `rtl/l1/l1_xbar.v` differs from the tag in one line (the legal range of `RLAT`, 1 to 4); stage e's test that pinned
it to the tag now pins it to stage e's commit and that one line.

**Blockers to closure:**

1. CI (AC-38, AC-81): billing. Outside this repository.
2. AC-62 / AC-63 in full, and the composed progress bound: the read half of the bank-level ownership proof (OB-3) and assumption E-b. Either the joint invariant is written, or the owner
   accepts bounded evidence for reads with the inductive table. The progress bound is machine-checked for the agent under an ASSUMED zero-delay L1 service
   (OB-8, ESTABLISHED-CONDITIONAL); a bound composed with the L1's own progress is NOT ESTABLISHED (blocker: no progress lemma of the L1's port with ownership
   exists to compose with; the budget was not the limit).
3. AC-73's reduced-scale half with workloads: no reduced-scale residency workloads exist; needs a planner decision (AC-57 is partial for the same family
   of reasons).
4. AC-76 at 64 x 64: the generic flow does not complete on this machine in 45 minutes; needs more time, a hierarchical flow, or a technology flow.
5. AC-70: the owner's decision on the proposed amendment.
6. AC-79, AC-80: the PE-1.4 and stage-a seeded bugs and a single reproduction pass on the final files.
7. Known limits that closure would accept or remove: the arena-granularity loss on a gated interface; one capacity, 64 x 64, a small workload set; no
   external service, NoC or memory controller; proxies instead of timing; the agent is a stand-in.

## 11. Exact source revisions and reproducibility

| what | revision |
|---|---|
| plan and decisions of this stage | `5896cb1` (before any execution) |
| read latency 3 and 4 in the L1; run lists and thresholds | `ae2210c` (before the workload runs: XG1 to XG4 ran on this RTL) |
| formal blocks added after the workload runs (no functional change: 1,200 mechanisms-off records identical afterwards) | `df804e4`, `f670a70` |
| the candidate RTL of every recorded formal result of this stage | `f670a70` (no RTL file changed after it; `b712ffb` adds the one check of addition 1); each record carries the hash of every file it read; `results/pe1_5f2/formal/revisions.json` and docs/83 section 6 state whether those are the files of the stage's final commit |
| the results, the obligation matrix and this review | `3bb5a3a` (the generated reports compare the records with the files of this commit); the commit after it only pins the report tool to it |
| stage f, e, d.1, d records | their own final commits `95d27bb`, `d9e4d31`, `d15e203`, `df7ac65` |

Reproduction: docs/83 section 7 (this stage), docs/78 section 7, docs/74 section 8, docs/71 section 6, docs/67. `make pe1_5d-reports` checks that every
generated report equals its results. Workload runs: 130 listed, 0 development, 0 contingency, of 180. Formal: the ledger by line in docs/83 section 6.

## 12. Recommended freeze configuration (a recommendation; nothing is frozen by it)

The candidate of section 2, unchanged: `L1CFGV = 1`, `L1OWN = 1` (Option B, 8 entries, generation width 4), `L1OWNRC = 1`, `L1OWNPR = 0`, `L1OWNRB = 0`,
round-robin bank arbitration, `L1ORG = 0`, `L1RLAT = 1` (2 and 4 supported), the agent as a stand-in with `SARSRR = 1` and shared credits sized
"in flight per direction x 2 <= credits". To be decided WITH the freeze, not by it: whether `L1ORG = 1` replaces the reference (equal cycles, less logic);
whether model V2 becomes the model of record; the amendment of section 9.

## 13. Is PE-1.5 ready for closure? (an explicit recommendation, as asked)

**Not for an unconditional closure. Ready for a closure decision of the same kind as PE-1.4's (conditional, with named open obligations), if the owner
accepts the items below as conditions rather than as prerequisites.**

- What is solid: the ownership mechanism and its contract; the candidate at 64 x 64 on every workload tried, with content checks; write safety at the banks
  for unbounded time by composition; conservation and a machine-checked progress bound for the agent; read latency 4; the `L1ORG` comparison; a model whose
  domain is stated and, in V2, validated on holdout; every negative result kept (urgency, registered boundary, registered permission check, static levels).
- What an unconditional PASS would need and does not have: a CI result; the read half of the bank-level ownership proof (or its explicit acceptance as
  bounded); reduced-scale workloads; the 64 x 64 path attribution; the remaining C obligations; AC-57, AC-62, AC-63, AC-70, AC-73, AC-75, AC-76, AC-79,
  AC-80 in full instead of partially.
- Recommendation: the owner decides between (a) a CONDITIONAL closure with blockers 1 to 6 of section 10 as carried obligations, as was done for PE-1.4, or
  (b) one more bounded stage for blockers 2 and 6 (which are work, not external dependencies) before closing. The implementer's view: (a) is justified by
  the evidence for everything except blocker 2, which touches a safety property and is the one item worth closing first; (b) limited to blocker 2 is the
  conservative path.
