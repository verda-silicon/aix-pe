# 79. PE-1.5 stage f: review document (review stop 5)

Hand-written. Evidence: docs/78 (generated from `results/pe1_5f/`), docs/71, docs/73, docs/74. Decisions this answers: docs/76; plan: docs/77.
**No PASS is declared. PE-1.5 is not frozen. PE-2 is not started. No acceptance criterion of docs/53 was changed.** Statuses below are the owner's where docs/76
or docs/69 set them and PROPOSALS otherwise, marked.

## 1. Contract and acceptance status matrix

### 1.1 Contract (docs/60, `spec/pe1_5/ownership_contract_v1_proposed.yaml`)

| revision | content | state |
|---|---|---|
| 3 | ownership contract version 1: Option B, asynchronous retirement, generations, the arena table | APPROVED (docs/65) |
| 4 | writer index (AQ-1); RS-3 retained; registered permission check (RP-1 to RP-5); registered control operations (RC-1 to RC-7) | by the owner's decisions of docs/69; both registered interfaces experimental behind parameters |
| 5 (this stage) | the registered request boundary (RB-1 to RB-11), recorded before its RTL (`243460c` before `bb1b375`) | EXPERIMENTAL, behind `L1OWNRB = 0`; **not proposed for adoption** (section 3) |

### 1.2 Acceptance criteria (docs/53)

| criterion | status | set by | what stage f adds |
|---|---|---|---|
| AC-41 to AC-59 (stages a, b, c) | as decided at stops 1 and 2; AC-57 PARTIALLY SATISFIED | owner (docs/56, docs/63) | nothing; untouched |
| AC-60, AC-61, AC-65 | SATISFIED | owner (docs/69) | the seeded bugs and the unit and protocol evidence repeated on the candidate RTL |
| AC-62, AC-63 | PARTIALLY SATISFIED | owner (docs/69) | unchanged: compositions bounded; the three timeouts NOT ESTABLISHED; the decomposition attempt NOT ESTABLISHED |
| AC-64 | SATISFIED within the approved reset-recovery and token-lifetime contract | owner (docs/69) | unchanged |
| AC-66 | SATISFIED within the approved experiment scope | owner (docs/69) | - |
| AC-67 | SATISFIED as an evaluation with a negative result | owner (docs/76), conditional | the hint is removed from the RTL; its evidence is reproducible at commit `d9e4d31` |
| AC-68 | SATISFIED | owner (docs/76), conditional | the channel-level bound (NC - 1 = 3) is reached and not exceeded in measurement (XF6B) |
| AC-69 | SATISFIED | owner (docs/76), conditional | conservation re-proved on the candidate agent; SHARED is the reference policy, the RESERVE a candidate, none frozen |
| AC-70 | PARTIALLY SATISFIED | owner (docs/76) | **the missing half is now measured** (XF6, XF6B: a saturating system port; fairness per request, port and channel; comparison with the proved bound). PROPOSED: SATISFIED. One pre-registered threshold (T6b, lane level) is NOT MET as written; whether that keeps the criterion partial is the owner's decision |
| AC-71 | SATISFIED | owner (docs/76), conditional | denial and retry through the agent at workload level (XF7, every threshold met); a starvation defect of the response stage found and fixed behind `SARSRR` |
| AC-72 | SATISFIED | owner (docs/76), conditional | local progress lemmas proved; the composed progress remains a paper argument; the bounded progress checks at 30 cycles remain NOT ESTABLISHED |
| AC-73 integrated validation and final DSE | NOT STARTED | - | not budgeted by docs/76 (its section 10) |
| AC-74 read latency 4 | NOT STARTED | - | not budgeted. Mandatory by docs/54 |
| AC-75 registered descriptor validation and registered memory-interface boundaries, with overhead in cycles and credits | PROPOSED: PARTIALLY SATISFIED | - | the request-validation half is investigated end to end (three variants: registered check, registered control, registered boundary), with overhead in cycles; registered boundaries INSIDE the L1's memory interface were not built; no credit overhead exists (none of the variants holds a credit) |
| AC-76 cost and structural timing with module-level path attribution at L1 and subsystem scale | NOT STARTED at subsystem scale | - | path-group attribution exists for the port's acceptance logic and the agent only |
| AC-77 no technology claim | holds so far | - | no frequency, area or power is claimed anywhere |
| AC-78 `L1ORG = 1` comparison | NOT STARTED | - | not budgeted |
| AC-79 all seeded-bug categories on the final files | PROPOSED: PARTIALLY SATISFIED | - | the classes of stages d, d.1, e and f are refuted on the candidate RTL (formal: 48 of stages d and d.1, 7 of stage e, 5 of the boundary; simulation: 17 of 17, and 2 of the 4 of the boundary); the eighteen of PE-1.4 and those of stage a were not rerun in this stage |
| AC-80 manifests before runs; raw results, hashes, reproduction | holds for stages d.1, e, f | - | every list and budget committed before its runs; additional lists (XF6B, XF9) recorded with reasons before theirs. The four unledgered development runs are disclosed (`results/pe1_5d1/formal/UNLEDGERED_DEVELOPMENT_RUNS.md`) |
| AC-81, AC-38 | **NO CI RESULT** | owner | section 6 |
| AC-82 final engineering report | NOT STARTED | - | this document is a stage review, not the final report |

## 2. Exact RTL revisions covered by formal results

Every formal record carries the content hash of each file it read; `results/pe1_5f/formal/revisions.json` and docs/78 section 6 state for each group whether
those files equal the files of the reporting commit.

| what | files | commit at which the recorded runs were made | still the candidate's files |
|---|---|---|---|
| the boundary (`rb`, `rbbugs`) and the regression of `reg`, `own`, `cfg`, `guardb`, `engb`, `dmain`, `pathcfg`, `ownpath`, `bugs`, `ctl`, `hint`, `ownl1` | `rtl/l1/*`, `rtl/dma/*`, the harnesses of `formal/pe1_5d/` | `bb1b375` (those files are unchanged since) | yes (docs/78 section 6, last column) |
| the agent: `prog`, `agent`, `ebugs` | `rtl/sys/sys_agent.v` | `31ce805` | yes |
| the decomposition attempt `decomp` | `rtl/l1/*` (L1 alone) | after `31ce805`; the L1's files are those of `bb1b375` | yes |
| NOT covered by any formal check | `rtl/matrix_subsystem_top.sv` (wiring, parameters, simulation-only monitors), the matrix engine, the L0 | - | lint, the mechanisms-off records (1,200 of 1,200 identical) and the workload runs |
| historical, not rerun | the three two-port checks at bounds 16 and 18 (stage d, TIMEOUT); the two progress checks at bound 30 (stage e, TIMEOUT) | `df7ac65`, `d9e4d31` | NOT ESTABLISHED, on earlier files |

Workload runs: XF4 on `bb1b375`'s RTL with the monitors of `48a5a91`; XF6, XF6B, XF7, XF8 on the agent of stage e (fixed response order); XF9 on the
candidate agent with `SARSRR = 1` (identical cycles on the four workloads).

## 3. Timing and performance trade-offs

Structural proxies only; no figure here is timing (docs/78 section 1; docs/71 section 2).

| configuration | longest path group of the port's acceptance logic (levels, depth-oriented proxy) | client's request -> registers | SEAL's answer depends on a write request | flip-flops, 2 ports, 8 entries | cycles per new request | total cycles against the combinational reference |
|---|---|---|---|---|---|---|
| mechanisms off (the tag) | 43 | 43 | - | 159 | 0 | (reference of stage b) |
| ownership, combinational (the default and reference) | 74 | 74 | yes (68 levels) | 1,176 | 0 | 0 |
| + registered control (`L1OWNRC = 1`), the provisional baseline | 64 | 64 | **no** | 1,235 | 0 | +0.02 % |
| registered control + registered permission check (`L1OWNPR = 1`) | 59 (docs/71) | 59 | no | 1,471 | 1 (identical requests 0) | +0.04 % |
| registered control + registered request boundary (`L1OWNRB = 1`) | 55 | **23** | no | 1,459 | 1; one answer per two cycles | +0.04 % |

- Registered control is the one step that removes a path outright and costs almost nothing.
- The boundary gives the cleanest interface (the client's request reaches only a register and an equality) and the smallest longest path, but the gain over
  the baseline is 9 levels for 224 flip-flops and halved request throughput, and the floor is the L1 guard itself (43 levels with everything off).
- The remaining depth is inside `rtl/l1/l1_guard.v` and the channels' acceptance accounting. Going below it means pipelining the guard with a stored decision,
  a change to the L1's port contract that was neither authorized nor attempted.
- Performance: every variant costs a handful of cycles per run; the workloads issue one L1 request per descriptor and never approach a request-rate limit.
- System level: an in-flight limit of 2 per direction at the agent costs 15 % to 70 % at an external latency of 256 cycles and nothing measurable up to 64;
  4 in flight removes it. Credits never bound at the sizes tried unless made to (stage e).

## 4. Outstanding proof obligations

| # | obligation | state | route |
|---|---|---|---|
| O1 | the three two-port checks of stage d (`own_l1_1r1w`, `own_l1_1rw_latency_2`, `own_l1_l1_reset` at bounds 16 and 18) | TIMEOUT, NOT ESTABLISHED; not rerun. The same properties: BOUNDED to 12 on the candidate RTL, also with the boundary and with free arbitration levels | not a longer budget (3.8 of 24 solver-hours were used; the limit is the per-check 3,600 s and the owner's rule) |
| O2 | AC-62 / AC-63 at the banks without a bound | decomposition: piece (i) exists; piece (ii), the L1's two-port access-ownership invariant, attempted by plain induction: NOT ESTABLISHED; piece (iii), assumption E-b / `RQF = RQ + 2`, open | the two-port generalization of stage a's strengthening invariant; then E-b from the read channel |
| O3 | the agent's bounded progress at 30 cycles | TIMEOUT (stage e), not rerun. Local lemmas inductive; bound 16 holds with no stall above 6 | a machine-checked composition of the lemmas (a ranking over the oldest operation's stage), or accept the paper composition |
| O4 | the wiring assumptions E-d, E-e of the registered table modes | exercised in bounded compositions, not proved as properties of the front | small combinational proofs on the front; only needed if `L1OWNPR` is ever used |
| O5 | C1 to C7 of docs/61 (DMA-OUT order inductive, A3, composed DMA-OUT safety, latency 4, parameter sensitivity, partial words) | unchanged; C4 done in stage d | the unbudgeted part of stage f |
| O6 | the top level | no formal check; simulation, lint and equivalence of records with the mechanisms off | AC-73 |

## 5. Model validity limits

| domain | frozen model with the stage-e extension | basis |
|---|---|---|
| external request latency 0 to 64 cycles; split or shared link; link 64 or 256 bytes per cycle; credits that do not bind; SHARED credits | VALID: errors of a few tenths of a percent (largest 0.2 % on the 12 runs repeated here) | docs/74 section 4; docs/78 section 5 |
| gated external interface | within the 10 % criterion, visibly off (to -8.6 %) | docs/74 |
| FIXED or RESERVE credits that bind for one direction | within the criterion, +5 % to +7 % | docs/74 |
| **external request latency 256 cycles** | **OUT: 55 % to 160 % too slow.** Cause: the model serializes the request latency per direction | docs/78 section 5 |
| single-port banks under two-port contention; arbitration policies; saturation | NOT VALIDATED; no model row is given | - |
| the blind-test domain of stage b | unchanged (0.298 % mean, 32.7 % largest blind error; docs/58 section 5) | H2 results untouched |

No refit was made. The diagnostic variant with overlapped latencies (within 1.2 % on the 12 out-of-domain runs) is not the model of record.

## 6. CI and Docker

**AC-38 and AC-81: NO CI RESULT.** Every CI run remains refused for account billing; no run was started in this stage. **No Docker-container validation was
performed** (no Docker on this machine); nothing in this repository claims one. All evidence is from the local tools recorded in the result files (Verilator
5.054, Yosys 0.71 with z3, Python 3.11).

## 7. Recommended final configuration and rationale (a recommendation; nothing is frozen)

| parameter | recommended | rationale |
|---|---|---|
| `L1CFGV` | 1 | closes finding F-1 (a window beyond the capacity); 0 cycles |
| `L1OWN`, Option B, 8 entries, generation width 4 | 1 | the approved contract; +0.02 % |
| `L1OWNRC` | **1** | removes the write-request-to-SEAL-answer path and 10 levels of the longest path group for 59 flip-flops and about 4 cycles per run; verified on the candidate |
| `L1OWNPR` | 0 | no gain in the longest path group; superseded in concept by the boundary |
| `L1OWNRB` | **0** | by the condition written before measuring (9 levels where 15 were required); keep the RTL behind its parameter as the starting point if the L1 guard is ever pipelined, because its interface property (request -> register only) is what such a pipeline needs |
| bank arbitration | round robin | bounded for both ports and measured at its bound; static levels starve whichever port is low; no urgency mechanism |
| system-side agent (stand-in) | `SARSRR = 1` | the fixed response order can starve a finished operation; round robin is proved bounded and costs 0 cycles |
| credits | SHARED as the reference; the RESERVE a candidate | owner (docs/76); no final policy before a representative external service exists |
| in flight per direction at the agent | 2 is enough up to a latency of 64 cycles; 4 if longer latencies are expected | XF8 |
| defaults in the RTL | UNCHANGED: every parameter above defaults to the tag's or the reference's behaviour | docs/76 section 2 |

The production default is not changed by this recommendation; adopting it is a freeze decision, which is not asked for here.

## 8. Remaining blockers to PE-1.5 closure

1. **The stage-f rows of docs/53 that docs/76 did not budget:** AC-73 (integrated validation of the shortlisted mechanisms at reduced scale and at 64 x 64,
   and the final DSE), AC-74 (read latency 4 in RTL with its unit grid, scenarios and formal set: mandatory), AC-76 (path attribution at L1 and subsystem
   scale), AC-78 (the `L1ORG = 1` comparison), AC-79 (the PE-1.4 and stage-a seeded bugs on the final files), AC-80's final reproduction pass, AC-82 (the final
   engineering report). The implementer read docs/76 as not authorizing them (docs/76 section 10); if they were meant to be included, they need a budget.
2. **Proof obligations O1 to O6** (section 4): at least a decision on which of them closure requires. As they stand, AC-62 and AC-63 remain partial.
3. **CI:** AC-38 and AC-81 cannot be satisfied while billing blocks every run.
4. **Owner decisions pending from this stop:** AC-70 (satisfied, or partial because of T6b as written); AC-75 and AC-79 (proposed partial); the response-stage
   fix (`SARSRR`) as part of the candidate; whether the diagnostic model variant is to become a validated model version; whether the registered boundary's RTL
   stays in the tree.
5. **Known limits that closure would have to accept or remove:** the arena-granularity loss on a gated interface (R3); one capacity, 64 x 64 and a small
   workload set; no external service, NoC or memory controller exists; structural proxies instead of timing.

## 9. What was removed, added or disclosed in this stage

- Removed: the urgency hint (`o_urg`, `L1URG`) from `rtl/l1/l1_own.v`, `rtl/l1/l1_front.v` and the top. Its implementation and the XE1 runs reproduce at
  commit `d9e4d31`; `tools/pe1_5e.py run XE1` says so on a tree without the hint.
- Added behind default-off parameters: `L1OWNRB` (the boundary), `SARSRR` (round-robin responses). Simulation only: lane-level and channel-level wait
  monitors in the top; the software models for saturation, early drains with retry and slow response taking in the harness.
- Disclosed: the four unledgered development solver runs of the writer-index correction (`results/pe1_5d1/formal/UNLEDGERED_DEVELOPMENT_RUNS.md`), written
  after the fact and labelled so.
- Deviations from docs/77, each stated where it occurs: T6b not met as written (docs/78 section 2); two boundary seeded bugs not detectable in simulation
  (section 1); two additional run lists (XF6B, XF9) and three development runs, all inside the cap of 60; the progress lemmas restated after the starvation
  finding (G5 for the round-robin stage; the fixed order kept as an expected counterexample); assumption L-zero added to G1.
