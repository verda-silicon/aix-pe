# 68. PE-1.5 stage d: acceptance matrix, unresolved-risk register, updated stage-e integration plan

Hand-written. Evidence and numbers: docs/67 (generated from `results/pe1_5d/`). Authorization: docs/65. **This is review stop 3: stage d is executed and nothing after
it has started.** The statuses below are what the EVIDENCE supports; whether a criterion is satisfied is the owner's decision. No PASS of PE-1.5 is declared, nothing is
frozen, and the product configuration is not chosen.

## 1. Acceptance matrix, stage d (criteria of docs/53)

| criterion | text (short) | evidence (docs/67) | what the evidence supports | what it does not |
|---|---|---|---|---|
| AC-60 | versioned ownership contract approved before the RTL | docs/60 revision 3 and its YAML, committed at step D1 (`2249d48`) before any RTL | APPROVED by the owner (docs/65); recorded consistently in both forms | one open point of the contract was found by the implementation (the writer index of ACQUIRE) and two trade-offs (CT-3; a manager's flush): section 2 |
| AC-61 | implemented in parameterized RTL, tested against a reference checker written from the contract, in two harnesses on the shared RTL | section 1 (parameters `L1CFGV`, `L1OWN`, `L1OWNR`, `L1OWNGW`, `DOBYP`); section 3 (240 of 240 unit runs agree with the checker in every cycle); section 4 (24 protocol runs, C++ and SystemVerilog logs identical, every expectation met) | the criterion's three parts each have their evidence | the reference checker is applied cycle by cycle at the table; on the full top the two harnesses are checked against expectations written from the contract per scenario, not against the checker |
| AC-62 | a dependent consumer cannot access an incomplete destination: refused at acceptance, no memory side effect, enforced in hardware, formally checked | T4 of the table (INDUCTIVE); B2 at the bank accesses of the two-port L1 (BOUNDED to 12 cycles; the three checks at bounds 16 and 18 are TIMEOUT, unresolved); scenarios `arena_lifecycle`, `result_arena_seal_by_completion`; seeded bug "read state term dropped" detected in both | enforced in hardware; the permission is inductive at the table; "no bank access" is shown in the bounded composition and in simulation | the composition with the L1's channels is bounded to 12 cycles in a reduced configuration, not inductive; its longer checks timed out |
| AC-63 | ownership safety proved: one writer per region; no access accepted after release; a reused region or token cannot alias its earlier use (inductive) | T1, T3, T4, T6, T7, T8 of the table: INDUCTIVE with every input free, five configurations and with the L1's reset | one writer; nothing accepted for RETIRING or FREE; no reuse of a range while a request of the old generation is outstanding, independent of tokens; a stale token refused within 2^GW - 1 frees | **token aliasing beyond that is NOT excluded by hardware and is not claimed**: two EXPECTED COUNTEREXAMPLES are kept (wraparound; across an L1 reset). It is the holder's duty TK-2. The inductive proof assumes the environment E-a to E-c of the table; E-b is shown only BOUNDED |
| AC-64 | reset recovery by the contract for a reset of the PE, of the L1 and of a single port with regions held | `own_table_l1_reset` (INDUCTIVE), `own_path_resets`, `path_cfg_resets` (BOUNDED, with covers); scenarios `pe_reset_with_regions`, `l1_reset_while_the_pe_survives`, `manager_flush_with_the_pe_writing` in both benches | committed words stay; the surviving side continues; an L1 reset empties the table and the configuration and the link aborts; a manager's flush retires its regions without disturbing the PE's outstanding write | "no stale token is honoured" holds for tokens of other generations; a token of generation zero kept across an L1 reset IS honoured again (expected alias, clause TK-2): the criterion's sentence is met only together with the holder's duty |
| AC-65 | every seeded-bug class detected in simulation and formally | simulation: 13 of 13 (section 4); formal: every seeded bug refuted from reset (section 5) | all seven classes of the manifest and the ten added in docs/63 have at least one seeded bug detected both ways | "stale token after reset" as a class changed meaning with contract revision 3 (generations ARE cleared by the L1 reset): it is represented by the expected counterexample and by the seeded bug "configuration survives the L1 reset" |
| AC-66 | the cost reported: added cycles on target and held-out workloads, logic, control state, depth | section 7 (25 synthesis jobs), section 8 (100 RTL runs: 4 of the revisit set, 2 of set K, 2 held-out) | reported, with the overheads separated | 2 held-out workloads only (the run budget); generic-mapping depth, no timing closure |
| AC-57 | planner | unchanged | **PARTIALLY SATISFIED** (owner, docs/63); not touched by this stage. No new L0 planner was written | - |
| AC-38, AC-81 | CI | none | **NO CI RESULT** (account billing); no Verilator 5.020 container run (no Docker). Not satisfied, not failed | - |
| AC-67 to AC-82 | stages e, f, final | not started, not authorized | - | - |

Obligation rows FD1 to FD21 and where each is (docs/67 section 5): FD1 to FD6, FD9, FD12 to FD14, FD19, FD20: group `own` (inductive) and `ownl1` (bounded, at the banks); FD7: `ownl1` covers and
scenario `arena_lifecycle`; FD8, FD17, FD21: group `cfg`; FD10, FD15, FD16, FD18: `guardb`, `engb`, `dmain` (inductive, each module alone) and `ownpath` (bounded composition); FD11: `dma_in_own_off_invariant` and XD3;
C4 / FF8: group `pathcfg`. VD1: section 3; VD2: section 4; VD3: section 6.

## 2. Unresolved-risk register

| # | risk | state after stage d | who or what resolves it |
|---|---|---|---|
| R1 | depth of the acceptance path with the permission check (53 to 69 NAND2 levels; to registers 63 to 100) | MEASURED, open. The largest structural cost of the mechanism | stage f: the registered check (XF4); a real timing flow |
| R2 | the path from a write request into a SEAL's answer (clause CT-3), about 90 levels | MEASURED, open; found by the synthesis, not anticipated in docs/61 | owner: keep CT-3 and register the answer, or change CT-3 |
| R3 | arena-granularity scheduling loss on a gated external interface (+8.6 % mean, +24 % worst against static block-level scheduling) | MEASURED on RTL, agrees with docs/64; open. Not caused by the hardware mechanism | owner: accept, a finer mechanism, or better plans; stage f measures more interfaces |
| R4 | every composition is BOUNDED and in a reduced configuration; no inductive composition. **Three checks of the table with the two-port L1 TIMED OUT at bounds 16 and 18**; the same properties are bounded to 12 | open; the timeouts are unresolved obligations | stage f (obligations C1 to C7 of docs/56) |
| R5 | assumption E-b of the table's proof (at most RQ + 2 read requests not yet counted as ended) is argued, bounded-checked and flagged in simulation, not inductive | open | an inductive invariant with the read channel: stage f |
| R6 | token aliasing beyond TK-3 and across an L1 reset is left to the holder | by contract; two expected counterexamples kept | a wider generation, or an epoch of the L1 in the token, if the owner wants hardware to cover it. Width 4 is experimental |
| R7 | ACQUIRE accepts a writer index that names no port | found; harmless; open point of the contract | owner |
| R8 | a manager cannot change its window without losing its regions (RS-3 with CF-6) | found in a scenario; by contract | owner, if the use case exists |
| R9 | one manager, one system port, a harness agent that never contends for the control channel | the control arbiter is exercised by the unit bench (1, 2, 4 ports) and formally, not by a workload | stage e (XE5, XE6) |
| R10 | performance measured at one capacity, 8 workloads, two interfaces, 64 x 64 | as budgeted | stage f |
| R11 | the table's state per entry is 66 flip-flops, above the 54 estimated | MEASURED; the difference is the per-port order of outstanding requests | a cheaper exactness mechanism, if the table grows |
| R12 | DP-5: a reader that never consumes and never flushes holds an entry for ever | stated in the contract, not resolved | stage e (XE6) or software |
| R13 | no CI evidence | NO CI RESULT | billing |
| R14 | F-1 is closed within bounded composed evidence and with `L1CFGV = 1` only; the default keeps the tag's behaviour | by design | the owner's choice of the default when a configuration is frozen |

## 3. Updated stage-e integration plan (nothing here is authorized; it updates docs/61 section 6 with what stage d built)

Stage d adds three things stage e has to integrate with, and none of them is a scheduler:

| what stage d built | consequence for stage e | experiment or obligation it touches |
|---|---|---|
| **A control channel per port with ONE operation per cycle in the whole L1, round robin** | this is a new arbitration point. Its waiting bound is NP - 1 cycles by construction; it needs its place in XE2 (a bound per arbiter) and its conservation in XE6. A priority among control operations (RELEASE before ACQUIRE) is software's today (the harness does it); if stage e wants it in hardware it is a policy of this arbiter and must keep CT-2 | XE2 (FE1 to FE3), XE6 |
| **Outstanding counts per entry and port: reference counts across ports** | retirement, and with it the reuse of an entry and of a range, depends on EVERY port's outstanding requests on it. Dependency-aware urgency (XE1) gets a new, hardware-visible dependency: a RETIRING entry is waiting for exactly the requests the counts name. An urgent bit derived from "an entry is retiring behind this request" is the natural hint and is measurable; a wrong hint cannot break safety because the table never consults urgency | XE1, FE5 |
| **Authorization at the L1 request (Option B)** | a descriptor waits for its L1 request before it reads. With shared credits (XE3) a request that waits for a credit now also delays the reads of its descriptor, where before the reads ran ahead into the response store. The credit conservation invariant must hold across DENIED (a refused request consumes no credit: shown here for slots and counts, to be shown for credits) | XE3, FE4 |
| **DENIED as an outcome** | fairness measurements (XE4) must count a denied descriptor as answered, not as starved; the system-side agent (XE5) needs the retry rule of RF-2 (retry after the completion it depends on), and its request latency now also delays ACQUIRE, SEAL and RELEASE | XE4, XE5 |
| **Validated configuration** | a port does not open without a valid update: the agent's reset and reopen sequences (XE5) include it; an L1 reset empties it | XE5 |

Order proposed for stage e, if authorized: (1) the system-side agent with an explicit request and response protocol INCLUDING the control channel (XE5), because every
other experiment of the stage runs through it and stage d used the harness's ideal agent; (2) the dependency graph with ownership and the system port (XE6), on paper
and as bounded checks, before any policy is built; (3) urgency (XE1) and the bounds (XE2); (4) credits (XE3) and fairness (XE4). Static scheduling stays the performance
reference. The registered permission check (R1) is a stage-f experiment; if the owner wants it before stage e builds on the acceptance path, that is a change of order to decide at this stop.

## 4. What is asked of the owner at this stop

1. Accept or reject the stage-d checkpoint, and the status of AC-61 to AC-66 against the evidence and its limits in section 1.
2. R2: keep clause CT-3 as it is, or change it.
3. R3: the direction for the gated-interface loss of arena plans.
4. R7, R8: the two open points of the contract.
5. Whether the registered permission check (R1) moves ahead of stage e.
6. Authorization, or not, of stage e.
