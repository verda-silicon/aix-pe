# 333. PE-2 Stage 4.12 preregistration: S411-R (corrected loader, re-analysis of the retained control, the remaining KL-1 / KL-2 checks) and the Route A observations

> Status: **PREREGISTRATION** (owner, docs/332 sections 2 and 3). Committed before any Stage 4.12 analysis, elaboration or solver run, after the non-author delta review R-21 (section 8).
> - Runner `tools/pe2_s412_formal.py` (imports `tools/pe2_s411_formal.py` unchanged; patches nothing); plan `results/pe2_s4/plan_formal_s412.json`; test `tests/unit/test_pe2_s412_plan.py`; fixture `tests/fixtures/pe2_s412/retained_header_format.json`.
> - **The construction of docs/328 is unchanged:** theorem S (cut at `acc`), the boundary lemmas B1 / B2, the composition (docs/328 section 3), the controls and their acceptance criteria, the limits and the release rule.
> - E2 `b1e0f11`, the intermediate `pe2/stage4.7/dk/mx_stream_pk.v`, `formal/pe2_p1/kl_top.sv` and `formal/pe2_p1/kl_bnd.sv` are unchanged.
> - Later documents: docs/334 results and the structural correspondence map; docs/335 the KL-4 premise-transfer evidence (theorem T); docs/336 the submission.

## 1. The loader correction (docs/332 section 2)

`load_top(path, name, src, form, read-back)` returns the engine module only when **every** check holds; otherwise it returns nothing and a finding (the check is INFRA):

| check | requirement |
|---|---|
| JSON | readable, with a non-empty `modules` object |
| uniqueness | **exactly one** module in the flattened netlist |
| key | `form = renamed` (every new elaboration): the plain name. `form = paramod` (the retained Stage 4.11 files): `$paramod$<40 hex digits>\<name>` |
| identity | attribute `hdlname` equals the engine name; attribute `top` is 1; attribute `src` names the expected source file |
| shape | `ports`, `cells`, `netnames` are objects; every port has a direction and a bit list; every cell has a type and connections |
| read-back tie | the read-back JSON (written after `proc`, before `flatten`, in the same yosys run) has **exactly one** top module, whose `hdlname` is the engine. For `paramod` it has the **same key** as the flattened module (the key's hash encodes the parameter set); for `renamed` it is the plain or `$paramod$…` form of the same engine |
| parameter tie | the flattened module's `parameter_default_values` equal the read-back top's (R-21 finding 7) |

**Then, unchanged from docs/328:** parameters read back from the read-back JSON (PART = 1, even R, the candidate record of `S49.provenance`), register coverage (every flip-flop bit has a public register name; identical register lists), the cut `acc` as a 2-bit internally driven net, by position.

**New structural elaborations:** `rename -top <engine>` immediately after `flatten`. A renaming changes no cell, so the docs/328 pass order is otherwise unchanged.

**Regression fixture:** the header of the retained netlists (creator, module keys, module attributes, `parameter_default_values`), extracted after their sha256 was verified, and **nothing else**: no port, cell or net of the retained netlists was read. The tests put toy bodies under the real header and check:
- the docs/329 lookup fails on it and the corrected one succeeds;
- the loader **refuses** two modules, another engine's key, the wrong form, a wrong `hdlname`, a missing `top`, a wrong source, a missing cell table, a non-JSON file, an empty module table, the other engine's read-back, and a read-back with two tops.

## 2. The re-analysis of the retained control (`s412_csr_4x4k4`)

- **Before:** the sha256 of `a.json`, `b.json`, `a_rb.json`, `b_rb.json` and `struct.ys` must equal docs/329 section 2 (otherwise INFRA, nothing analysed). The preflight of the 4x4 batch checks the same.
- **The mutant source:** `build/pe2_s4/formal411/src/mut_ns/mx_stream_pk.v` must equal the docs/328 mutation of the unchanged intermediate, computed without writing anything.
- **The analysis:** provenance from the retained read-backs; `load_top(…, paramod, …)` on both netlists; the docs/328 comparator (cut `acc`) through `compare2`, which agrees with `S411.compare` on every Stage 4.11 toy (test).
- **After:** the hashes are checked again; a change is a finding. The report is written to `build/pe2_s4/formal411/models/s412_csr_4x4k4/report.json`, **outside** the retained directory (R-21 finding 9).
- **No elaboration:** the elaboration ledger records `analysis` / `analysis_end` events with `counted = 0`, not a `begin`.
- **Classification: every original criterion** of docs/328 section 4, through the unchanged `S411.struct_control_ok`:
  - the unmatched register bits are all `dr[*]` or `done[*]`, with at least one of each;
  - no unmatched output;
  - a start leak in the mutant only, on `done[*]` only;
  - no finding and no free cell in a compared cone;
  - the D-K′ delta seen behind the cut (acc's driver inputs and `st_refused` differ).

  Detected exactly → EXPECTED_NEGATIVE. Not detected (S would pass) → NEGATIVE_CONTROL_FAILED. Anything else → INFRA. Either of the last two stops the batch.

## 3. Plan, limits, dependencies, release

The Stage 4.11 allocations continue. Elaborations are counted in `results/pe2_s4/p1d_elaborations.jsonl`; the failed `st:e2mut:4x4k4` stays counted (1 of 6 at 4x4).

| allocation (ceiling) | order | check | model | mode | limit (s) | needs | elaborations |
|---|---|---|---|---|---|---|---|
| **S411-4** (180 s; 5 elaborations left) | 1 | `s412_csr_4x4k4` | `st:e2mut:4x4k4` (retained) | re-analysis | 0 | — | 0 |
| | 2 | `s412_st_4x4k4` | `st:e2pk:4x4k4` | structural | 0 | C-S | 1 (two engines) |
| | 3 | `s412_cb1_4x4k4` | `b:kl1mut:4x4k4` | bmc 2 | 20 | st | 1 |
| | 4 | `s412_cb2_4x4k4` | `b:kl2c:4x4k4` | bmc 2 | 20 | st | 1 |
| | 5 | `s412_b1_4x4k4` | `b:kl1:4x4k4` | bmc 2 | 30 | C-B1, st | 1 |
| | 6 | `s412_b2_4x4k4` | `b:kl2:4x4k4` | bmc 2 | 30 | C-B2, st | 1 |
| **S411-16** (240 s, 6) | | `s412_st_16x16k128`, `s412_b1_…`, `s412_b2_…` | `st:e2pk` / `b:kl1` / `b:kl2` | structural / bmc 2 / bmc 2 | 0 / 100 / 100 | every 4x4 check | 3 |
| **S411-64** (480 s, 6) | | `s412_st_64x64k128`, `s412_b1_…`, `s412_b2_…` | as above | as above | 0 / 170 / 170 | every 4x4 and 16x16 check | 3 |

- **Models, modes, depths, limits, expectations and traces** are those of docs/328 (test against the Stage 4.11 plan). Only the names (`s412_*`) and the re-analysis are new.
- **Totals:** 100 / 200 / 340 solver-seconds; 5 / 3 / 3 elaborations (4x4 uses all 5 remaining: no slack).
- **Release:** a size runs only when every check of every smaller size has its required class (runner and preflight). The margins are not retry allowances. No retry, no limit change, no transfer, no full-engine miter.
- **Wall time:** each structural elaboration records its yosys wall time and its comparison wall time, and both engines, in the elaboration ledger.

## 4. Route A: the observations and the preregistered conditions (docs/332 section 3)

### 4.1 Added to every `s412_st_*` report (the same netlists, no extra elaboration or solver time)

These observations **do not change** the docs/328 classification of the structural check. Each is computed after the docs/328 fields and guarded: an exception in an observation is recorded as `observation_error` and fails the T-condition that needs it. It never makes the check INFRA (R-21 finding 6).

| # | observation | for |
|---|---|---|
| O-1 | the **support** (leaf set: input ports, register names, cuts, constants, free leaves) of `acc`'s driver inputs and of `st_refused`, in each engine | T-2: the complete admission cones |
| O-2 | whether those cones read an operand write port (`wa_*`, `wb_*`) | T-2: live writes |
| O-3 | **the comparison repeated with cuts {`acc`, `g`}:** register and output correspondence, start leaks and free cones, with `g` a free leaf by name | T-5 |
| O-4 | whether the admission cones read `g` (in the O-3 comparison) | T-5: the grant cut leaves the boundary lemmas' cones unchanged |
| O-5 | `g`'s own cone (cut {`acc`}): matched, START-free, FREE-free | T-5 (the lifecycle list without the grant cut) |
| O-6 | **every engine net read by the transferred lines**, under both cut sets: matched, START, FREE, WRITE, reads `acc`, reads `g`. A name resolves to the net itself or, for an unpacked array after `memory_map` (`cm`, `cn`, `dr`, `sel`, `scd`, `sm`, `pm`, `pn`), to **every** `name[<int>]` element, the same list in both netlists (R-21 finding 1) | T-3 |
| O-7 | the `init` attributes of each netlist, and the flip-flop census (types, bits, and the control connections named by input port, any other bit as `internal`; the control cones are in S's register keys) (R-21 finding 4) | T-6 |

**The transferred lines** are every `` `S4_L `` line of `formal/pe2_s4/engp_props.vh` (31: the lifecycle list) and every `` `S42_DRL `` line of `formal/pe2_s42/s42_props.vh` (14: `S42_DR`). Their engine-side reads are computed from the text, transitively through the props-local definitions (`st`, `ps`, `l0`, `cause`, …) and the non-blocking assignments to props-local registers. They are **39 engine nets** (in the plan file) plus 13 engine constants:
- the constants' declarations are identical text in both engines (test);
- `acc` is one of the 39: it is the cut, equal by T-2.

### 4.2 Theorem T and its conditions

**Statement (docs/330):**
- Take any run of the intermediate in its live-write lemma environment (`fc_top_lwk.sv`: `a_reset`, L-1a, shapes free), with `g` driven or `g` a free cut.
- Take E2 in `fc_top_lw.sv`, from the same initial state, under the same inputs and the same `g` sequence, with `start` replaced by `start & lg`.
- **Then** the register states are equal in every cycle, and every net read by the transferred lines is equal in every cycle. The harness registers outside the engines (`out_ready`, `init`, the props' `s4_live`) and the `anyconst` ghosts (`s4_ir`, `s4_ic`) are chosen equal in the two runs: they are identical text driven by identical inputs (R-21 finding 10).
- **So** every transferred line established on E2 (the lifecycle list: `s45_lcw_*`; the list and `S42_DR` with `g` cut: `s46_drc_*`) holds in every reachable state of the intermediate in that environment.

**Proof outline (induction on cycles):**
- **Cycle t, equal state σ.** Let i be the intermediate's input and m(i) its masking.
- **Equal acceptance.** B2 gives acc_pk(σ, i) = acc_pk(σ, m(i)); m(i) satisfies NA-K; B1 gives acc_pk(σ, m(i)) = acc_E2(σ, m(i)). B1 / B2 hold for live writes and for a cut `g` **only by T-2 and T-5**.
- **Equal next state and reads.** By S, every register's next-state, clock, reset and enable cone is H(σ, inputs, acc) in both engines and does not read `start` given `acc`. m changes only `start`, so the next states are equal. The same holds for every observed net (T-3).

| condition | established by (preregistered) | if not met |
|---|---|---|
| **T-0** the E2 premises | `s45_lcw_base_4x4k4`, `s45_lcw_ind_4x4k4`, `s46_drc_base_4x4k4`, `s46_drc_ind_4x4k4` PASS in the ledger (R-21 finding 10) | STOP |
| **T-1** S | `s412_st_4x4k4` PASS (docs/328 criteria) | **STOP:** KL-1 / KL-2 fail too; no fallback runs |
| **T-2** acceptance under live writes | `s412_b1_4x4k4` and `s412_b2_4x4k4` PASS; and, in both comparisons (cut {`acc`} and {`acc`, `g`}), two separately recorded parts (R-21 finding 2):<br>• **the write part:** O-2 is false and the supports O-1 of `acc` and `st_refused` contain no write port;<br>• **the clean part:** those supports contain no free leaf and no `cut:g`.<br>B1 / B2 quantify over every value of every leaf of those cones (equal state pair, free inputs, no `init`); the cones contain no write port, so their verdicts hold for every write value. This is a cone argument on the recorded supports, **not** an inference from the tied-write results | **Route B** only if the write part alone fails (the clean part, B1 / B2 and T-3 to T-6 hold); a failed clean part is **STOP** (neither fallback addresses it) |
| **T-3** property reads | every one of the 39 names is found in both netlists. Under both cut sets it is matched, START-free and FREE-free, or it is the cut `acc`. No transferred line or props-local definition it reads names `start`, `st_refused`, `out_data` or `out1_data` (test).<br>Equality of `out_data` / `out1_data` is **not** inferred and **not** used: no transferred line reads them | **Route C** |
| **T-4** environments | text, checked by the runner's `env_text_ok()` inside the route decision (R-21 finding 3), and by the test:<br>• `fc_top_lwk.sv` is **exactly** `fc_top_lw.sv` with its header comment and engine macro added, the engine replaced by the macro, and `a_shape0` / `a_shape1` removed;<br>• those assumptions are kl_top's `lg` text, so the masked starts satisfy them;<br>• no other assumption of the environment or of the four property files the premise models include (`engp_props.vh`, `s42_props.vh`, `s45_props.vh`, `s46_props.vh`) reads `start` or `st_refused` | Route C |
| **T-5** the grant cut | O-3 has no finding, no unmatched register or output, no START leak and no FREE cone; O-4 is false for `acc` and `st_refused` (introducing the cut leaves B1 / B2's cones unchanged); O-5 holds for `g`'s own cone.<br>The transferred lines read `g` only through observed nets, which T-3 checks under the {`acc`, `g`} cut | **Route C** |
| **T-6** reset and initial states | O-7: no `init` attribute in either netlist; equal flip-flop census. S's register keys include the reset values and the reset / enable connections (docs/328) | Route C |

**The route decision** (`python3 tools/pe2_s412_formal.py transfer` → `route_decide`, unit-tested branch by branch; it builds and runs nothing; **at 4x4 only**, the larger sizes being observations):

| conditions | route |
|---|---|
| T-1, T-0 or B1 / B2 not met | **STOP** |
| everything met | **A** |
| T-3, T-4, T-5 or T-6 not met | **C** |
| only T-2's write part not met (its clean part met) | **B** |
| T-2's clean part not met | **STOP** |

A fallback (B or C) needs its own reviewed preregistration within docs/332's ceiling. Only one is selected. If it fails, the round stops; the other is not run.

**Scope:**
- Route A is evaluated at **4x4**, where both E2 premises are established (`s45_lcw_*`, `s46_drc_*`).
- At 16x16 and 64x64 the observations are recorded, but the transfer is **not** claimed there:
  - `S42_DR` has E2 evidence at 4x4 only;
  - E2's 64x64 lifecycle evidence (`s46_lcw_*_64x64k128`) uses the further cut point `conflict`, which this comparison does not model;
  - 16x16 lifecycle evidence (`s46_lcw_*_16x16k128`, no cut point) could carry the list alone. That would be a later, separately reviewed statement.
- The independent review of T-1 to T-6 is recorded in docs/335 **before** any claim of established premises.
- **Established premises are not KL-4.**

## 5. Classification and failure handling

As docs/328 section 6, with two additions:
- **Loader:** a loader finding is INFRA; the batch stops.
- **Re-analysis:** a hash mismatch, a mutant-source mismatch or a change during the analysis is INFRA, and nothing is classified.

## 6. What a full set of PASS results would establish

- **KL-1 and KL-2 (the original docs/318 statements)** at each size where every check has its class, by docs/328 section 3.
- **KL-4's premises** on the intermediate at 4x4 (the lifecycle list and `S42_DR`, live writes, no NA-K, `g` cut), by theorem T, **only** after section 4's conditions and the independent review. **This is not KL-4.**

## 7. Not done by this preregistration

- No analysis, elaboration or solver run.
- No KL-3 or KL-4 artifact.
- No fallback preregistration: written only if section 4 selects one.

## 8. Non-author delta review R-21 (before any analysis or run)

A non-author reviewer read docs/332, docs/328, docs/330, the runner, the tests and the fixture. It ran only `plan` and the unit tests: no yosys, no solver, and no retained netlist body was read.

| # | finding | disposition |
|---|---|---|
| 1 | **BLOCKING:** the 8 unpacked arrays among the observed names (`cm`, `cn`, `dr`, `sel`, `scd`, `sm`, `pm`, `pn`) appear only as `name[i]` after `memory_map`, so T-3 would fail and choose Route C wrongly | **fixed:** element resolution (O-6); toy test |
| 2 | **BLOCKING:** Route B was taken for any T-2 failure with B1 / B2 passed, including a free leaf in an admission cone | **fixed:** T-2 split into a write part and a clean part; B only for the write part; table test |
| 3 | **BLOCKING:** T-4 was hard-coded true in the decision | **fixed:** `env_text_ok()` in the runner, used by the decision and by the test |
| 4 | the flip-flop census named control bits by an arbitrary alias | **fixed:** by input port, otherwise `internal` |
| 5 | the text extractor does not read the enclosing guards and the conditions of ghost registers | **test** pins the guards to {`rst_n`, `s4_live`} and that no transferred line reads a props-local register other than `s4_live` |
| 6 | an exception in an observation would make a passing S INFRA | **fixed:** guarded, `observation_error` |
| 7 | renamed form: the parameters were not tied to the flattened module | **fixed:** `parameter_default_values` equal to the read-back top's; test |
| 8 | `compare2` reported a malformed `acc` twice, and its `nodes` / `xz` included the observations | **fixed;** parity test with a 1-bit `acc` |
| 9 | the re-analysis report was written into the retained directory | **fixed:** its own directory |
| 10 | the decision was computed at every size; the E2 premises were not checked; the harness registers' equality was unstated | **fixed:** 4x4 only, T-0, stated in 4.2 |
| 11 | T-4's text test was incomplete (no exact diff, two property files not scanned) | **fixed:** exact diff, four files |
| 12 | no tests of the decision table, the tamper check or array names | **added** |

**Confirmed correct by the reviewer:**
- the accounting (5 / 3 / 3 against 5 / 6 / 6, the failed elaboration counted; 100 / 200 / 340 s), the docs/328 limits, the dependency order and the release rule;
- the runner patches nothing;
- the retained hashes match docs/329;
- `rename -top` keeps the module attributes (the flow already used by `S411.build_bound`);
- the comparator's key layouts, flag values and cut keys;
- the re-analysis criteria are exactly `S411.struct_control_ok`.

**Follow-up (the same reviewer, after the fixes):**
- Blocking findings 1, 2 and 3 are resolved, and no new blocking defect was found.
- **Non-blocking remark, kept as conservative:** `env_text_ok` scans every assumption of `s45_props.vh` and `s46_props.vh`, whatever its define. A future unrelated assumption reading `start` would therefore send the decision to C, never to A.
