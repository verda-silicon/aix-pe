# 328. PE-2 Stage 4.11 preregistration: KL-1 and KL-2 by a structural-first composition

> Status: **PREREGISTRATION** (owner, docs/327 sections 2 to 4). Committed before any Stage 4.11 elaboration or solver run, after the non-author review R-20 (section 9).
> - Runner `tools/pe2_s411_formal.py`; plan `results/pe2_s4/plan_formal_s411.json`; test `tests/unit/test_pe2_s411_plan.py`; observer `formal/pe2_p1/kl_bnd.sv` (new).
> - `formal/pe2_p1/kl_top.sv`, E2 `b1e0f11` and the intermediate `pe2/stage4.7/dk/mx_stream_pk.v` are unchanged.
> - The monolithic KL-1 / KL-2 checks are **not** repeated.
> - Later documents: docs/329 the structural correspondence map and results; docs/330 the KL-4 premise-transfer assessment; docs/331 the KL-3 preregistration, only if KL-3 is released; docs/332 the submission.

## 1. The exact delta, at source level

**Source** (`tests/unit/test_pe2_s47_dk_candidate.py`, unchanged): the intermediate is E2 with:
- the header and the module name;
- a wire `shp_ok`;
- an elaboration-time parameter check (a generate block that instantiates an undefined module outside the domain; no logic);
- `shp_ok[p] &&` conjoined into `pos_ok[p]`.

**Fan-out premises** (code lines, comments removed; `tests/unit/test_pe2_s411_plan.py`, in **both** engines):

| signal | its only readers |
|---|---|
| `start` | `assign acc = start & ready & cfg_ok;`, `assign st_refused = start & ready & ~cfg_ok;` (lines 236-237 of E2) |
| `cfg_ok` | the same two lines |
| `pos_ok` | `assign cfg_ok = ~abort & pos_ok;` |
| `shp_ok` (intermediate) | the two `pos_ok` assignments |

So the start presentation, the configuration legality (`cfg_s`, `pos_ok`, `cfg_ok`) and the shape legality (`shp_ok`) reach the rest of either engine **only through `acc` and `st_refused`**. `st_refused` is an output that nothing inside reads.

These are text facts. Section 2.1 checks the same structure on the elaborated netlists, where it counts.

## 2. The construction

### 2.1 STRUCT: the elaborated-structure correspondence, cut at `acc` (`st:e2pk:<size>`)

**Elaboration:**
- One yosys run elaborates E2 and the intermediate, **each alone with the engine as top**: the size's parameters, PART = 1, and the control-abstraction stubs.
- Each gets the same passes, in the order of the solver models' construction: `proc; flatten; opt_clean; memory_collect; memory_map; opt_clean` (R-20 finding 2). No other optimization runs, so that both netlists keep the shape of their identical text.
- Provenance is checked per engine: PART = 1 and even R, read back for **both** modules (R-20 finding 9).

**Comparison:** exact **hash-consing** in Python over the two JSON netlists, with one interning table shared by both.

- **Leaves:**
  - input-port bits, by (port, index);
  - register outputs, by (public name, index);
  - constants;
  - **the cut:** the two bits of `acc`, by their **position** in `acc` (R-20 finding 1, blocking, fixed).
- **Free, undriven and x / z bits:** the outputs of free cells (`$anyseq`, `$anyconst`, …), undriven bits and `x` / `z` constants are leaves **unique to their design** (and, for constants, to their position). So they never match (R-20 finding 4 (d)).
- **Cell types are allow-listed** (word-level combinational cells, the flip-flop types, the free cells, and `$scopeinfo` only if it has no outputs). Any other type, a cell without port directions, a bit with more than one driver, or a combinational loop is a **finding** (R-20 finding 4).
- **A node:** (cell type, all parameters, output port, bit, the ordered ids of all input bits). Equal ids mean an identical structure over identical leaves. There is no hashing collision, because keys are interned exactly.
- **Register correspondence:** every flip-flop bit is taken by the **naming rule of the solver models' pairing** (`S49.pair_registers`: public wires all of whose bits are flip-flop outputs; the first sorted such name per bit). A bit without one is a finding. Its key is:
  - the type;
  - the parameters, with `ARST_VALUE`, `SRST_VALUE` and `INIT` taken per bit and the rest whole;
  - the per-bit D input;
  - the whole clock, reset and enable inputs.

  Required: identical register sets in both engines, equal keys for every register bit, and no memory left after `memory_map`. Memories therefore appear as named registers and are covered.
- **Output correspondence:** every bit of every output port is classified:
  - **MATCHED:** equal ids;
  - **BOUNDARY:** `st_refused`;
  - **EXCLUDED:** `out_data`, `out1_data`;
  - **UNMATCHED:** anything else.
- **Flags propagated per node:**
  - **START:** the cone reads the input `start`;
  - **FREE:** the cone reads a free cell;
  - **WRITE:** the cone reads an operand write port; recorded for docs/330 only.

**PASS iff all of the following hold:**
- no finding;
- **the D-K′ delta is seen behind the cut:** the inputs of `acc`'s driver cells and the `st_refused` cones differ between the engines (R-20 finding 5);
- no UNMATCHED register or output bit;
- **no START** in any register key or MATCHED output of **either** engine;
- no FREE in any compared cone.

**Theorem S (what a PASS establishes):**
- **For every valuation** of the register outputs (shared by name), of the inputs and of the cut value c ∈ {0, 1}²:
  - every register bit's next-state input, together with its clock, reset and enable connections, is the same function of (s, i, c) in E2 and in the intermediate;
  - so is every compared output other than `st_refused`;
  - none of them reads `start` (given c).
- **Proof:** by induction over the cone DAG. Identical deterministic cells over identical input ids compute identical values.
- **What is not assumed:** the cut is **not** assumed equal between the engines; it is a free variable on both sides, so S makes no claim about acceptance. **No state is assumed reachable:** register outputs are unconstrained leaves, so S holds from every state.
- **The solver models: a TRUSTED-TOOL PREMISE, stated (R-20 finding 2):**
  - The solver models are a separate elaboration of the same sources with the same parameters, inside `kl_top.sv`. S is proved on the engine-alone elaboration.
  - Carrying S over rests on yosys's `proc`, `flatten`, `opt_clean`, `memory_*`, `async2sync`, `chformal` and `dffunmap` being semantics-preserving, which every Stage 3 and 4 result already relies on.
  - **Checked rather than trusted:** each boundary model records a finding (INFRA) unless:
    - its paired registers, with the `u0.` / `u1.` prefix removed, equal the structural register list of the same size;
    - its engine parameters equal the structural model's;
    - no engine register carries an `init` value (R-20 finding 11).
  - So every register that `u_state` compares is one that S covers, under the same name.

**What S does not use:** any yosys equivalence pass (`equiv_*`). Its verdict is the comparator's own exact report, written to `report.json` and summarized in the ledger, with:
- the per-bit classification;
- the full register list;
- the per-type cell counts;
- the netlists' sha256. The netlists themselves are kept gzipped (R-20 finding 7).

### 2.2 BOUND: the boundary lemmas (two-copy `kl_top.sv`, observer `kl_bnd.sv`, bmc depth 2)

**The model:**
- **Two copies:** `kl_top.sv` unchanged (shared inputs, tied writes, the registered `out_ready`).
- **Equal state in cycle 0:** every register bit of the copies is paired by name (`a_seq`, as Stage 4.9).
- **Assertions:** asserted **in cycle 0 only** (read at solver step 1, erratum E-7; depth 2 checks steps 0 and 1).

| lemma | model | statement |
|---|---|---|
| **B1** (KL-1) | `b:kl1:<size>`: u0 = E2, u1 = intermediate, the same starts, NA-K assumed (`a_shape0` / `a_shape1`) | `b_acc`: `u0.acc == u1.acc`; `b_ref`: `st_refused_a == st_refused_b` |
| **B2** (KL-2) | `b:kl2:<size>`: u0 = u1 = intermediate, u1 sees `start & lg`, no shape assumption | `b_acc`: `u0.acc == u1.acc`; `b_ref`: `(st_refused_a & lg) == (st_refused_b & lg)`; `b_uref`: `(~(start & ready_a & ~lg) \| st_refused_a) == 2'b11`, the original `u_ref` statement |

- These are the **only solver obligations**. Their cones are the admission logic only: `acc`, `st_refused` and the `ready` / `pos_ok` inputs.
- **KL-0 is not a premise of B1 and B2:** they are proved directly. KL-0 (established) is the reason they are expected to hold.

## 3. Composition: the original statements

**Correspondence of the environment:**
- `kl_top.sv` drives both copies' write ports with constants and `out_ready` from one shared register. Its other inputs are shared.
- S holds for **all** input values, so it holds in particular for these.
- The shared `out_ready` register and the observer's `init` are single registers outside the engines and need no pairing.

**KL-1 (docs/318: from any equal state pair of `P1_KL1`, NA-K, `u_state` and `u_out` in cycles 0 and 1, `u_ref`):**
- Let σ be an equal pair state in cycle t, and i the inputs, with NA-K.
- **Boundary:** by **B1**, `acc` of E2 equals `acc` of the intermediate (call it c), and `st_refused` is equal.
- **Everything else:** by **S**:
  - every compared output except `st_refused` is H_o(σ, i, c) in both, so `u_out` holds in cycle t;
  - every register's next-state, clock, reset and enable connections are H_r(σ, i, c) in both, so the states are equal in t + 1 and `u_state` holds.
- **Both cycles:** t = 0 is any equal pair. t = 1 is an equal pair by the previous step, and NA-K holds in every cycle, so the same argument gives cycle 1.
  - B is checked at depth 2, so in cycle 0 only; the original depth-3 check covered cycles 0 and 1. Cycle 1 follows because B quantifies over **every** equal pair. That is valid because no engine or stub register has an initial value (checked) and `out_ready` is free (R-20 finding 11).
- **`u_ref`:** under NA-K, `start[p]` ⇒ `lg[p]` (`lg` is NA-K's text; test), so `start & ready_a & ~lg = 0` and `u_ref` holds.
- **Excluded:** `out_data` and `out1_data`, as in the original statement.

**KL-2 (docs/318: `P1_KL2`, from any equal state pair, no shape assumption, `u_state`, `u_out` with `st_refused` under `lg`, `u_ref`):**
- The copies are the same netlist (the intermediate). Their inputs are identical except `start` (u1: `start & lg`).
- **Boundary:** by **B2**, `acc` is equal in the two copies (c), `(st_refused & lg)` is equal, and the illegal start is refused (`u_ref`).
- **Everything else:** by **S**, start-freedom part, applied to the intermediate: every register's next state and every compared output other than `st_refused` is H(σ, i without `start`, c). This is the same function in both copies and does not read `start`. So `u_out` holds in t and `u_state` in t + 1.
- **Both cycles:** cycle 1 follows as for KL-1.
- **Every path of start, acceptance, configuration and shape legality is accounted for:**
  - they enter only through `acc`, which is cut and equal by B2, and through `st_refused`, the permitted refusal indication, compared under `lg` and refused by B2;
  - a path elsewhere would be a START flag (from `start`) or an UNMATCHED cone (from `shp_ok` / `pos_ok`, which differ between E2 and the intermediate). Either fails S.

**Not used:** equal acceptance, equal next states or the frame property is never assumed; each premise above is S, B1, B2 or an input assumption of the original statement.

## 4. Controls

| control | model | must | acceptance (derived from every observable consequence) |
|---|---|---|---|
| **`s410_kl2c_4x4k4`** (established, retained) | the original harness | — | discriminates the original KL-2 harness (docs/325) |
| **C-S** `s411_cs_4x4k4` | `st:e2mut:4x4k4`: E2 against a **verification-only mutant** of the intermediate in `build/`, with two replacements, each occurring once:<br>• `dr[p] + 1'b1` → `dr[p] + 2'd2`, a next-state delta;<br>• `done[p] <= 1'b1` → `done[p] <= !start[p]`, a start leak | FAIL | **all of these:**<br>• the unmatched register bits are all `dr[*]` or `done[*]`, with at least one of each;<br>• no unmatched output;<br>• a start leak in the mutant only, on `done[*]` only;<br>• no finding and no free cell in a compared cone.<br>**Why exactly these:** each mutation changes only its register's D cone, and every other cone reads those registers' outputs, which are leaves |
| **C-B1** `s411_cb1_4x4k4` | `b:kl1mut:4x4k4`: E2 against a verification-only mutant whose `shp_ok` refuses `k0 = KMAX` (`(k0 <= KMAX)` → `(k0 < KMAX)` inside `shp_ok` only), NA-K assumed | FAIL | failed ⊆ {`b_acc`, `b_ref`} and non-empty. A legal start with `k0 = KMAX` at a ready partition 0 with `pos_ok` true is accepted by E2 and refused by the mutant, so both `acc` and `st_refused` differ |
| **C-B2** `s411_cb2_4x4k4` | `b:kl2c:4x4k4`: E2 in both copies, u1 sees `start & lg` | FAIL | failed ⊆ {`b_acc`, `b_ref`, `b_uref`} and non-empty, **and** the trace attribution of docs/323 section 2.2 item 4: u0 accepts an illegal start that u1 does not, in a step before the last |

## 5. Plan, limits, dependencies, release

**Elaboration counting:**
- `st:*` is **one** yosys run that elaborates the pair, so it counts as one model elaboration.
- `b:*` is one elaboration each.
- **The owner is asked to acknowledge this counting unit** (R-20 finding 10). S411-4 uses exactly 6 of 6, so a build failure there leaves no slack.
- Each counted model is elaborated at most once (`results/pe2_s4/p1d_elaborations.jsonl`; failed attempts and builds with findings count).

| allocation (ceiling) | check | model | mode | limit (s) | needs |
|---|---|---|---|---|---|
| **S411-4** (180 s, 6 elaborations) | `s411_cs_4x4k4` | `st:e2mut:4x4k4` | structural | 0 | — |
| | `s411_st_4x4k4` | `st:e2pk:4x4k4` | structural | 0 | C-S |
| | `s411_cb1_4x4k4` | `b:kl1mut:4x4k4` | bmc 2 | 20 | `s411_st_4x4k4` (its register list) |
| | `s411_cb2_4x4k4` | `b:kl2c:4x4k4` | bmc 2 | 20 | `s411_st_4x4k4` |
| | `s411_b1_4x4k4` | `b:kl1:4x4k4` | bmc 2 | 30 | C-B1, `s411_st_4x4k4` |
| | `s411_b2_4x4k4` | `b:kl2:4x4k4` | bmc 2 | 30 | C-B2, `s411_st_4x4k4` |
| **S411-16** (240 s, 6 elaborations) | `s411_st_16x16k128`, `s411_b1_16x16k128`, `s411_b2_16x16k128` | `st:e2pk` / `b:kl1` / `b:kl2` | structural / bmc 2 / bmc 2 | 0 / 100 / 100 | every 4x4 check |
| **S411-64** (480 s, 6 elaborations) | `s411_st_64x64k128`, `s411_b1_64x64k128`, `s411_b2_64x64k128` | as above | as above | 0 / **170** / **170** | every 4x4 and 16x16 check |

**Totals:** 100 / 200 / 340 solver-seconds against 180 / 240 / 480, and 6 / 3 / 3 elaborations against 6 / 6 / 6.

**Justifications and accounting:**
- **The 170 s at 64x64:** the B models are two-copy 64x64 models. Their elaboration took 694.6 s of wall time for the Stage 4.9 lint of the same configurations, and the solver's model load is part of the check's time. The check itself is one step over the admission cone.
- **Structural checks** take no solver seconds; their wall time is in the ledger (`wall`) and the elaboration ledger.
- **The unallocated margin** (80, 40 and 140 s) is **not usable** for a retry or an added check, except by a preregistered local decomposition under section 6.

**Release:**
- Each size is its own batch.
- 16x16 starts only if every 4x4 check has its required class; 64x64 only if every 4x4 and 16x16 check has. The runner checks this against the ledger.
- No unchanged-model retry, no limit change, no transfer.

## 6. Classification and failure handling

| outcome | class | handling |
|---|---|---|
| a structural check reports a free, undriven or x / z bit in a compared cone | INFRA_FAILURE (a harness or abstraction outcome; R-20 finding 6) | the batch stops |
| a structural check reports UNMATCHED cones, a START leak, or no delta seen behind the cut | DUT_FAILURE | **not established at that size, not a verdict on the design;** its dependents are NOT_RUN. The unmatched cones are classified in docs/329 first. A local decomposition of those cones only, as an addendum preregistered and reviewed before it runs, may use what is left of that size's allocation. **No full-engine miter** |
| a structural finding (register sets differ, an unnamed register bit, a memory left, a malformed cut, a cell outside the allow-list, a multiple driver, a loop), a boundary model's register, parameter or `init` mismatch with the structural model, or any build failure | INFRA_FAILURE | the batch stops. A Python failure after a successful yosys run leaves the netlists in `build/`; **a re-analysis of them needs the owner's acceptance** (R-20 finding 8) |
| B1 or B2 TIMEOUT or DUT_FAILURE | final | dependents NOT_RUN |
| a control not found, or found on anything outside its set | NEGATIVE_CONTROL_FAILED or INFRA | the batch stops |

## 7. What is established at a size if all its checks pass

- **KL-1 and KL-2, the original statements of docs/318**, at that size: by section 3, from S, B1 and B2 with the controls.
- **Scope:**
  - B1 and B2 are in `kl_top.sv`'s tied-write environment. S itself holds for every input, live writes included.
  - Whether that carries the lifecycle list and `S42_DR` to the intermediate under live writes **is not claimed here**; it is assessed in docs/330.

## 8. KL-3 (docs/327 section 5)

- **Condition:** only if KL-1 and KL-2 are established at 4x4, 16x16 and 64x64.
- **Then:** KL-3's harness from the inert draft, its preregistration docs/331 and review **R-19** are committed before any KL-3 elaboration, within 430 s and 13 elaborations.
- **KL-4 is not released.**

## 9. Non-author review R-20 (before any elaboration or run)

A non-author reviewer read the construction, the code, the observer and the tests. It ran only `plan` and the unit tests: no yosys, no solver, and no netlist existed.

| # | finding | disposition |
|---|---|---|
| 1 | **BLOCKING:** the cut leaf was indexed by the sorted bit id, not by the position in `acc` | **fixed** (position); toy test with the bits in reverse order |
| 2 | **BLOCKING:** the registers and semantics of the structural netlist were not tied to the solver models (different pass order, a different naming rule, "identical cells are transformed identically" not true) | **fixed:**<br>• same pass order;<br>• the `pair_registers` naming rule;<br>• every boundary model is checked against the structural register list and parameters of its size (INFRA otherwise), and each needs that size's structural check;<br>• the trusted-tool premise is stated in section 2.1 |
| 3 | the `acc` write-port observation was constant false (the cut leaves hide the cone) | **fixed:** computed over the inputs of `acc`'s driver cells |
| 4 | no cell allow-list, multiple drivers hidden, a loop would hang, x / z shared | **fixed:**<br>• an allow-list;<br>• multiple drivers and loops are findings;<br>• x / z are design-unique |
| 5 | the controls did not exercise the output classification or the cut | **fixed:** PASS (and the control) now require the D-K′ delta to be seen behind the cut. The output classification is covered by a unit test (an unmatched output) |
| 6 | a free bit in a compared cone was classified as DUT | **fixed:** INFRA (section 6) |
| 7 | the audit trail was deleted | **fixed:** netlists kept gzipped with sha256; full register list and cell counts in the report |
| 8 | a Python failure at 64x64 is unrecoverable | stated: a re-analysis of retained netlists needs the owner's acceptance |
| 9 | PART was checked for the intermediate only | **fixed:** for both modules |
| 10 | the elaboration unit is an interpretation | the owner is asked to acknowledge it (section 5) |
| 11 | the timing and the arbitrary-state premise were unstated | stated in section 3; `init` checked |
| 12 | unit-test gaps | toys added: cut order, a per-bit `ARST_VALUE` on a 2-bit `$adff`, an unmatched output, a memory or unknown cell, a multiple driver |
