# 341. PE-2 Stage 4.14 A1 preregistration: KL-1 and KL-2 by structural correspondence on the proof models themselves

> Status: **PREREGISTRATION** (owner, docs/340 sections 2 to 4). Committed before any A1 elaboration, after non-author review R-23 (section 8).
> - **Files:** runner `tools/pe2_s414_a1.py` (imports `S411`, `S412`, `S49`, `S410` unchanged; patches nothing); plan `results/pe2_s4/plan_formal_s414a1.json`; test `tests/unit/test_pe2_s414_a1.py`.
> - **Unchanged:** `formal/pe2_p1/kl_top.sv`, `formal/pe2_p1/kl_bnd.sv`, E2 `b1e0f11`, the intermediate, the B-model flow of docs/328 (`S411.build_bound`'s two yosys scripts, test).
> - **Replaced:** the engine-alone theorem S of docs/328 section 2.1. The retained-control re-analysis is unused and superseded.

## 1. The construction

**The models.** Every model is a two-copy model in `kl_top.sv` with the observer `kl_bnd.sv`, built by the docs/328 B-model flow:

```
base:  read; chparam; hierarchy; proc; write_json rb; setattr keep; flatten; opt_clean; memory_collect; memory_map; opt_clean; rename -top kl_top; write_rtlil; write_json base
model: read_rtlil patched (observer inserted); read kl_bnd; hierarchy; prep -top kl_top; flatten; opt_clean; async2sync; chformal -lower; dffunmap; tee select ×3;
       write_json final.json      <- ADDED, immediately before
       write_smt2 -wires model.smt2
```

| model | u0 | u1 | define | use |
|---|---|---|---|---|
| `a1:cs:<s>` | E2 | the docs/328 verification-only mutant (`dr + 2'd2`, `done <= !start`) | `P1_KL1` | control C-S (structural) |
| `a1:kl1mut:<s>` | E2 | the docs/328 admission mutant | `P1_KL1` | control C-B1 (solver) |
| `a1:kl2c:<s>` | E2 | E2, sees `start & lg` | `P1_KL2C` | control C-B2 (solver, trace attribution) |
| `a1:kl1:<s>` | E2 | intermediate | `P1_KL1` | **S1:** theorem S on the KL-1 proof model; **B1** on the same model |
| `a1:kl2:<s>` | intermediate | intermediate, sees `start & lg` | `P1_KL2` | **S2:** the start-free identity on the KL-2 proof model; **B2** on the same model |

**The comparator** (`compare_final`) works on `final.json`: the one module `kl_top`, both copies flattened into it.

- **Leaves:**
  - kl_top input bits, shared by the copies;
  - the paired public register bits of the observer's equal-state assumption `a_seq`: `u0.X[i]` and `u1.X[i]` are one leaf `R(X, i)`;
  - kl_top's **own** public registers, shared: wires none of whose bits is a paired engine register bit (`top_registers`). kl_top's output wires such as `done_a` alias engine registers and are not top registers. A top key replacing a paired key is a finding (R-23 B-1);
  - the cut `u0.acc[i]` / `u1.acc[i]`, one leaf per **position** i;
  - constants 0 and 1, and **literal x and z as two further shared tokens, distinct from each other and from 0**;
  - **unique to their bit (FREE):** free cells (`$anyseq`, …, `$initstate`), undriven bits, and the output of any flip-flop not owned by a paired register.
- **Keys:**
  - **per paired register bit:** its next-value key, the owner chain of section 2 (P-6): the reset multiplexer if any (select id, reset constant, side), then the flip-flop (type, per-bit parameters, clock, D cone);
  - **per compared output pair:** the ids of kl_top's kept `<o>_a` / `<o>_b` wires. There are 28 pairs: `out_data` and `o1d` (out1_data) are **EXCLUDED**, `st_refused` is the **BOUNDARY**, and the rest are compared.
- **Flags:** START (the cone reads kl_top's `start`) and FREE.

**What each comparison establishes** (on that model, every state and every input; inputs are tied as kl_top ties them):

| check | PASS iff | establishes |
|---|---|---|
| **S1** (`a1:kl1`) | no finding; every paired register key and every compared output equal; no START, no FREE in any key or compared output; the delta seen (acc's driver inputs and `st_refused` differ) | **theorem S on the KL-1 proof model:** E2's and the intermediate's next values and compared outputs are the same function of (public state, inputs, `acc`), not reading `start` beside `acc` |
| **S2** (`a1:kl2`) | the same | **the start-free identity:** the intermediate's next values and compared outputs do not depend on `start` except through `acc` (u1 sees `start & lg`). **Not E2 against the intermediate** |

## 2. The soundness gate (docs/340 section 2): premises P-1 to P-8

| # | premise | how it is established |
|---|---|---|
| **P-1** | the final JSON and the SMT model come from the same design | **Same run:** the same yosys run writes both, in consecutive commands (script text, test). `write_json` does not modify the design (`json.cc`: no `Pass::call`; R-22).<br>**Checked per model (`json_smt_tie`, fail closed), mirroring `smt2.cc` lines 965-1005:**<br>• the creator string equals the model's version line;<br>• the input ports are the model's inputs;<br>• every model register is a JSON netname of that width holding a flip-flop output, and every flip-flop output bit lies on a model register;<br>• the assertion and assumption counts are equal |
| **P-2** | no intervening transformation | only `write_smt2` follows `write_json` (P-1) |
| **P-3** | the SMT writer's own passes | `write_smt2` runs `bmuxmap` and `demuxmap` (`smt2.cc:1776-1777`). Their cells (`$bmux`, `$demux`) are **outside the allow-list**: a finding (INFRA). The allow-list is the word-level combinational cells, `$dff`, `$ff`, `$anyinit`, the free cells, `$initstate`, and the sinks `$assert`, `$assume`, `$cover`, `$check`, `$live`, `$fair`, `$print`, `$scopeinfo` (no outputs). Anything else is a finding |
| **P-4** | x and z by the exact final-model semantics | `write_smt2` encodes every constant bit that is not 1, x and z included, as 0 (docs/338 section 2). Literal x (z) in identical positions therefore has identical meaning. They are kept as **distinct tokens** (x ≠ z ≠ 0), so a match is never claimed across kinds: conservative |
| **P-5** | no false correlation | free cells, undriven bits and unowned flip-flop outputs are leaves unique to their bit. A compared cone reading one is FREE, and **FREE in a compared cone is INFRA** (docs/328 section 6). Copy-local `$anyseq` of the stubs is allowed only in the excluded outputs |
| **P-6** | the arbitrary-equal-state obligation | **The obligation:** `a_seq` equates the paired public register names (`S49.pair_registers` on the base netlist: the docs/318 state inventory).<br>**In the final design** (`async2sync.cc:244-268`), a register with an asynchronous reset is a reset multiplexer `arst ? value : q` in front of a flip-flop whose output `q` is internal and has no init value. With `opt -noff` no enable is extracted, so the flip-flop's D reads the public net.<br>**Required (`Final._ownership`, fail closed):**<br>• every paired public bit is either a flip-flop output itself, or the output of one `$mux` with one data input a flip-flop output and the other a constant;<br>• that internal output has **no other reader**;<br>• a flip-flop owned by different register names is a finding.<br>**Then** the public value is the whole observable state: the internal q is read only behind the multiplexer. Equality of the public values at t, of the inputs at t and of the shared reset input at t + 1 implies equality at t + 1. B's `a_seq` constrains only the public values, so B holds for every internal q.<br>**The reset select** must be a function of kl_top inputs only (`_inputs_only`), else a finding (R-23 N-1). The key reads the select at t + 1 and the D cone at t: after async2sync and dffunmap, public(t + 1) = sel(t + 1) ? q(t + 1) : value, with q(t + 1) a function of the inputs and public values at t.<br>**The original inventory** (R-23 B-3), against the base netlist's flip-flop bits:<br>• two different base flip-flops of one copy collapsing into one final bit is a finding;<br>• a collapse across the copies is allowed only for the same name, and is recorded;<br>• no paired register net and no owned flip-flop output may carry `init`.<br>**Aliases:** a bit with several paired names (for example `prow0` = `dr[0]`) is **one** entry, reported with its whole alias group (R-23 B-2).<br>**Unowned flip-flops:** an engine flip-flop owned by no paired register is a finding (R-23 N-2). The others (`u_obs.init`, async2sync's assertion-trigger flip-flops) are listed, and are FREE where read |
| **P-7** | everything accounted for | **The inventory (`obs_correspondence`):** the observer's `u_obs.sa` / `u_obs.sb` inputs in the final design are exactly the bits of the paired names, in order. This replaces the Stage 4.11 structural-report check.<br>**Every paired bit has a key,** every one of the 28 output pairs is classified, the cut is 2 bits per copy, internally driven, by position, and the assertion and assumption lists are the expected ones (as docs/328) |
| **P-8** | no circularity | The hypotheses of S's function statement are equal public state, equal inputs and **equal cut at t** (R-23 N-1).<br>**S assumes nothing:** acceptance is a free leaf, equal in both copies only as a hypothesis of the function statement.<br>**B is a separate solver proof on the same model file:** acceptance and `st_refused` in cycle 0 of every public-equal pair.<br>**The composition** (docs/328 section 3, unchanged) uses S, B and the input assumptions only. Equal next state, equal outputs and equal acceptance are never assumed |

**Composition on the proof model** (KL-1; KL-2 likewise with S2 and B2):
- **Cycle 0:** take a public-equal pair at cycle 0. B1 gives equal `acc` and `st_refused`. S1 gives equal compared outputs, `u_out`.
- **Cycle 1:** the next public state is equal (S1 + P-6), `u_state`. The cycle-1 pair is again public-equal, so B1 applies again (B quantifies over every public-equal pair), and S1 gives `u_out` at cycle 1.
- `u_ref` as docs/328 section 3.
- **Scope:** kl_top's environment (tied writes); `out_data` / `out1_data` not compared. **This is not engine equivalence.**

## 3. Controls

| control | must | exact acceptance (after final-model optimization) |
|---|---|---|
| **C-S** `s414_cs_4x4k4` (`a1:cs`) | detect exactly the two injected changes | **all of these, judged per alias group of a register bit** (R-23 B-2: `prow0` aliases `dr[0]`):<br>• every unmatched group has a `dr[*]` or `done[*]` name, and at least one group of each;<br>• no unmatched output;<br>• a START leak in u1 only, on `done[*]` only;<br>• no finding, no FREE;<br>• the delta seen.<br>**Why this is the effect after optimization:** each mutation changes only its register's D cone, and every other cone reads those registers through their public leaves, which optimization cannot see through (registers are not crossed). Anything else is INFRA, and the lane stops |
| **C-B1** `s414_cb1_4x4k4` | FAIL | failed ⊆ {`b_acc`, `b_ref`}, non-empty (docs/328) |
| **C-B2** `s414_cb2_4x4k4` | FAIL | failed ⊆ {`b_acc`, `b_ref`, `b_uref`} and the docs/323 trace attribution (docs/328) |

**Host-only controls** (`tests/unit/test_pe2_s414_a1.py`, through `compare_final`, `s_ok`, `cs_ok`, `obs_correspondence`, `json_smt_tie`) on fixtures shaped like the final design: async2sync reset multiplexers, internal outputs, a direct memory word, the observer's `sa` / `sb`, the kept output pairs.

| case | expected |
|---|---|
| identical copies | matched, but **no delta:** not a PASS |
| an injected next-state delta; a start leak | unmatched; leak in u1 |
| x in one copy only; x in identical positions (matched, not FREE); x against 0, x against z, z against 1; x in different positions | as stated |
| `$anyseq`, an undriven bit, an unowned flip-flop read | FREE, never matched |
| nested `$pmux` / `$mux` with x defaults, and swapped `$pmux` cases | matched; swapped unmatched |
| a register merged across the copies; an alias leaving a flip-flop unowned | merged recorded; unowned counted |
| the cut in reverse order | unmatched |
| `$bmux`; an unknown cell; an internal output with a second reader; a non-reset multiplexer; a driverless register; an observer name missing | findings |
| the observer's bits reversed, or missing | findings |
| `cs_ok` | exact (done missing, an extra mismatch, an extra leak, no leak, an unmatched output, no delta: each fails) |
| JSON-SMT tie | positive; another version, a missing register, wrong counts: findings |
| the script order and the unchanged B flow | test |

## 4. Plan, order, release (allocations S411-4 / -16 / -64; 4x4 has 5 of 6 elaborations left)

| size | order and checks | models (elaborations) | solver limits |
|---|---|---|---|
| 4x4 | 1 `s414_cs` (structural, 0 s); 2 `s414_cb1` (20); 3 `s414_cb2` (20); 4 `s414_s1` (structural, 0); 5 `s414_b1` (30, same model as `s414_s1`); 6 `s414_s2` (0); 7 `s414_b2` (30, same model as `s414_s2`) | `a1:cs`, `a1:kl1mut`, `a1:kl2c`, `a1:kl1`, `a1:kl2` = **5** | 100 of 180 s |
| 16x16 | `s414_s1`, `s414_b1` (100), `s414_s2`, `s414_b2` (100); every 4x4 check first | `a1:kl1`, `a1:kl2` = 2 of 6 | 200 of 240 s |
| 64x64 | as 16x16 (170 / 170); every 4x4 and 16x16 check first | 2 of 6 | 340 of 480 s |

**Dependencies:**
- the controls and the S checks need C-S;
- `b1` needs C-B1 and `b2` needs C-B2 (the same models as `s1` / `s2`, built once);
- 16x16 needs every 4x4 check with its class; 64x64 needs every smaller-size check.

**Limits** are those of docs/328 (test). The structural checks use no solver time; their wall time is recorded.

**Rules:** no retry, no repeated elaboration, no limit change, no full-engine miter. **Any INFRA, NEGATIVE_CONTROL_FAILED, a DUT failure of S or a TIMEOUT stops the A1 lane** (docs/340 section 4).

**Retained per model:** `final.json.gz`, `base.json.gz`, `rb.json.gz`, `patched.il.gz`, `base.il.gz`, `model.smt2`, `base.ys`, `model.ys`, `pairs.json` (the inventory), and `report.json` (with every key result and the hashes).

## 5. Classification

As docs/328 section 6. A finding of the model, of `json_smt_tie`, of `obs_correspondence` or of the comparator is INFRA.

**Gating** (R-23 N-4):
- a structural (`final`) check is gated on the model's and the comparator's findings;
- a solver check (C-B1, C-B2, B1, B2) is gated on its **model's** findings (the build, `json_smt_tie`, `obs_correspondence`), not on comparator findings of structure it does not use.

**Commit order** (R-23 N-5): the A1 and Route C files are committed together, because the preflight refuses an uncommitted `formal/` file.

## 6. Independence from the historical audit

A1's premises are P-1 to P-8 on its own models. **No audited structural transfer (docs/343) is a premise.** KL-1 and KL-2 are statements about the two-copy models on the control abstraction, as in docs/318. Carrying them to the concrete engine would rely on the audited abstraction correspondences and is **not claimed**.

## 7. Not done by this preregistration

- No elaboration or solver run.
- No KL-3 or KL-4.
- No live-write extension.

## 8. Non-author review R-23

The reviewer read docs/340, docs/338, this record, the runner, the tests, the yosys source (async2sync, dffunmap, opt_merge, smt2, flatten, memory_map) and the retained formal49 / formal411 artifacts. It ran only `plan`, the unit test and read-only host scripts.

| # | finding | disposition |
|---|---|---|
| B-1 | **BLOCKING:** `top_regs` took kl_top's output wires that alias engine registers (`done_a`, `cfg_state_a`, …) and re-keyed them per copy: every cone reading them would mismatch | **fixed:** `top_registers` excludes paired bits; a top key replacing a paired key is a finding; test |
| B-2 | **BLOCKING:** in-copy aliases (`prow0` = `dr[0]`) made C-S report names outside `dr` / `done` | **fixed:** one entry per register bit with its alias group; `cs_ok` by group; test through `compare_final` |
| B-3 | **BLOCKING:** an in-copy merge by `opt_merge` would pass silently; P-6 not shown against the original inventory | **fixed:** the base-inventory check (collapse findings, init); test |
| N-1 | the reset select must read inputs only; the cut at t a hypothesis | **fixed;** test (and the side-A orientation) |
| N-2 | unowned flip-flops counted, not validated | **fixed:** an unowned engine flip-flop is a finding |
| N-3 | the fail-closed paths confirmed | — |
| N-4 | solver controls gated on comparator findings | **fixed** (section 5) |
| N-5 | commit order | stated (section 5) |
| N-6 | test gaps | **added:** collapse, top registers, reset select, side A, alias through the entry point |
| N-7 | the cycle-1 composition and the 28 pairs are sound; no register D cone reaches a stub `$anyseq` | — |
| N-8 | plan and accounting match docs/340 | — |

**The unreviewed final corrections of docs/338 (R-22), reviewed here:**

| # | finding | disposition |
|---|---|---|
| D-1 | the taint figures are correct (90 + 16 flip-flops; 1,896 x bits = half the Stage 4.12 count of 3,792). Minor: the line numbers are E2's | noted; docs/338 is not edited (an earlier record) |
| D-2 | A3's `proc -noopt; setundef -zero; opt_expr -keepdc` is correct. Addition: `proc -noopt` still runs `proc_rom`, and undefined ROM or memory init words can turn into logic or FF init after `setundef` | recorded here as an addition to A3; A3 is not selected |

**Follow-up (the same reviewer, after the fixes):**
- B-1, B-2 and B-3 are resolved, with no new blocking defect.
- The new checks do not trip on the formal49 structures: async2sync's trigger flip-flops and `u_obs.init` are neither engine-named nor paired, and the active-low reset select is `rst_n` itself.
- **Non-blocking, and taken:**
  - **N-a:** a bit shared by the copies must carry the same alias set in both copies. This replaces the per-entry rule, which could give a false INFRA on an aliased cross-copy merge. Test added.
  - **N-b:** `cs_ok` also rejects a START leak on an output.
  - **N-c:** `b1` / `b2` need `s1` / `s2` in the plan, so B runs only on a model whose inventory check passed.
- **Not re-reviewed:** these last three changes.
