# 343. PE-2 historical structural-evidence audit: transfers of structural identity and undefined values (S413-5)

> Status: **AUDIT, documentation only** (owner, docs/340 section 7). No elaboration, solver run, simulation, synthesis or reproof.
> - **The basis:**
>   - the semantics of docs/338 (yosys 0.71 `5628c132`; literal x is 0 in SMT, but `opt_expr` / `wreduce` exploit x before the encoding);
>   - the code of the runners;
>   - read-only counts over the retained netlists (host script `xcount.py` in the session scratch space; every retained JSON's creator is `Yosys 0.71+post (git sha1 5628c132…)`).
> - **The inventory** was gathered by a read-only agent and checked against the code by the author. **The classification is the author's** and has been reviewed by R-24 (section 6).
> - **Not reclassified:** solver results that were proved on their own model. **Not preserved:** a transfer, merely because it was accepted.

## 1. The common mechanism

**The comparator:**
- `tools/pe2_fc_struct.py` (and `pe2_pd_struct.py`) hash a constant bit as `("c", bit)`, so **a literal x matches a literal x in the same position**.
- A state element's signature covers D, clock, reset and parameters. `same()` compares roots and the whole state closure, so the claim is **identity of the 4-valued expression graph**.

**The structural netlists** are proc-level: `read; chparam; hierarchy; proc; flatten; opt_clean [-purge]`. The only rewriting is proc's own `opt_expr -keepdc`, with every engine input free (`ctl_top_*` harnesses).

**The carried solver models** differ in two ways:
- they are prep-level (`vinfra.elaborate`: `prep` with `opt_expr -keepdc`, `opt -noff -keepdc` and `wreduce -keepdc`; then flatten, cut points, `opt_clean -purge`, `async2sync`, `chformal -lower`, `dffunmap`, `write_smt2`);
- they have another top (the `fc_top*` / `pd_top` harnesses, writes tied to 0).

In the per-module `prep` flow the harness constants are not visible to the optimiser (flatten comes after prep). In the post-flatten variant (product machines, corr models) they are.

**The consequence (docs/338 section 4):**
- a structural identity with shared x gives equality of the **4-valued** functions;
- a solver model, a refinement, honours that only where the compared cones are **defined**;
- so every transfer below that carries a solver result **depends on definedness of the compared cones in the states the carried proof quantifies over** (or on identical final-model refinements). Neither has been established.

**Support-only claims are not affected,** made precise (R-24 A-4):
- the optimising passes never make a cell depend on a leaf outside its original cone:
  - `opt_expr` replaces a cell by a constant, by one of its inputs, or by new cells over a subset of its inputs;
  - `opt_merge` merges identical cells;
  - `opt_muxtree` and `opt_reduce` remove or regroup inputs;
  - `wreduce` drops bits;
  - `memory_dff` / `memory_collect` restructure memory ports over the same signals;
- so for a **transitive state-closure** support claim made on the **less**-refined netlist ("depends on no leaf outside L"), the claim carries over to the more-refined solver model;
- the opposite direction (a support claim on a synthesised netlist, item 1 part N) is not covered by this argument.

## 2. The items

| # | evidence (records; acceptance) | compared netlists; pipeline | claim | x in compared cones (retained) | carried solver results; downstream | class |
|---|---|---|---|---|---|---|
| 1 | Stage 2.1 `control_cone` S1-S5, N1-N7 (docs/153 section 6; docs/162 under docs/161, "same support, not same function") | pinned `mx_stream` W48 / W56; `pe2_s2.py:202` proc-level text; part N synthesised `abc -g NAND` netlists | **support and names only** | part N files: 1,196 / 2,392 x per side (textual); part S: no JSON | **none carried**; docs/152 D-3 a proposal only | **UNAFFECTED: nothing is carried.** Part N's synthesised netlists run the other way (synthesis may drop x-masked dependencies), which matters only if something were carried (R-24 A-4) |
| 2 | `idn2_*` 4 sizes (docs/163; docs/170 "within its demonstrated structural scope") | ctl_top + pinned engine + stubs, W48 / W56; proc; flatten; `opt_clean -purge` | **function** identity of the 13 control outputs' closure | 280 / 411 / 462 / 564 per side | docs/163 P1 and the whole-engine composition | **CONDITIONAL:** the structural statement holds as a 4-valued identity; any use carrying a solver result across the widths needs **definedness of the closure** |
| 2b | `abs3_{4x4k4,8x8k128}` (docs/163) | ctl_top vs pd_top + instrumented engine; proc-level | **support only** (no free value in the closures) | 280 / 411; 664 / 883 | docs/163 ABS; docs/176; S1-F | **UNAFFECTED:** a "no leaf outside L" claim (section 1) |
| 2c | `inst3_4x4k4` (docs/163) | ctl_top, plain vs instrumented; proc-level | **function** identity | 280 / 280 | carries `s1inv` / `jl*` to the plain engine; docs/176; **S1-F** (docs/182 section 2) | **CONDITIONAL** (definedness of the control closure in the states of `s1inv` / `jl*`) |
| 3 | `ref_*`, `idnc_*` 4 sizes, TW = 8 (docs/171; docs/175 "concrete-to-abstract control refinement") | ctl_top_c, real cells vs stubs; proc-level | **function** identity | 284 / 415 / 466 / 568 on all sides | carries `s1c_*`, `jlc_*` (fc_top models, prep-level) to the concrete engine; P1 of docs/171 | **CONDITIONAL** (definedness). Note: `b_idnc` (`pe2_cc.py:117`) checks `free_unnamed` on the W48 side only (R-24 A-7) |
| 3b | `xc2_*` 4 sizes (docs/171) | `mx_stream` + stubs_leaf, W48 / W56; `opt_clean` | **function** identity of interconnect and read-out, plus support conditions | 4,278 / 30,033 / 36,892 / 83,298 | P4 | **CONDITIONAL** for the identity part; the support conditions UNAFFECTED |
| 3c, 6 | `ghost_4x4k4`, `xc_4x4k4`, `abs2` / `inst2` / `idn`, `f1_struct_4x4k4` | — | NOT ESTABLISHED | — | none | **UNAFFECTED:** nothing accepted or carried |
| 4 | `env_*` 5 configs, both reset variants (docs/176; S1-F closed in docs/182 section 2) | H (`mxs_fv` + pinned engine + stubs) vs T (pd_top / fc_top + instrumented); proc; flatten (no `opt_clean`) | **function** identity of 29 input nets, 13 outputs, 3 assumption cells and the state closure | in the cones 280 / 284 / 415 / 466 / 568 | carries `s1inv_*` / `s1c_*` into the `fwd_*` corr models (post-flatten prep); **S1-F** | **CONDITIONAL** (definedness) |
| 4b, 4d | `samp_*`; `jd_part_*` (docs/176) | **in-model:** computed on the solver-side model itself | TRG / parameters; support partition | — | S1-F; 64x64 job length | **UNAFFECTED:** no transfer (and 4d is support only) |
| 4c | `refd_4x4k4` (docs/176) | the ref recipe at default parameters; proc-level | **function** | 280 | S1-F concrete step at defaults | **CONDITIONAL** (definedness) |
| 5 | `idnc10_*`, `ref10_*`, `xc210_*` 3 sizes, TW = 10 (docs/212 / 214; docs/220 item 2) | as items 3 / 3b at TW = 10 | **function** | 286 / 468 / 570; 4,280 / 36,894 / 83,300 | `s1c10_*`, `fwd10_*`; P1, P4 | **CONDITIONAL** (definedness) |
| 5b | `twi_*` 3 sizes, TW = 10 vs TW = 8 (docs/214; docs/220 item 2) | **solver front end:** `prep -top fc_top`; flatten; `opt_clean -purge` (both sides) | **function** identity of the full property cone | 264 / 444 / 544 | TW = 8 `jlc_*` / `jd_*` results **transferred** to TW = 10 | **CONDITIONAL**, a narrower premise: the compared netlists are the solver models before `async2sync` / `chformal -lower` / `dffunmap` / `write_smt2`, so the premise is that **those passes treat the two identical netlists identically**. That is the A1-type argument (docs/341), not definedness, and has not been shown for those three passes. For the `jd_*` side the premise also covers `jd_model`'s RTLIL group edit, `read_rtlil` and `opt_clean -purge` before `async2sync` (`pe2_fr.py:197-211`; R-24 A-5) |
| 7 | Stage 3 allocation C: `c_ref_neg` (control found), `c_ref_*`, `c_xc_*` 3 sizes, `c_inst_jl_{4x4k4,64x64k128}` (docs/241; docs/243 item 1 "refined-engine abstraction correspondence", "concrete-engine A-8 closure"; docs/249; docs/250) | ENG-R `mx_stream_r.v`, ctl_top_rf (inputs free), real vs stubs; proc; flatten; `opt_clean -purge` (`xc`: `opt_clean`) | **function** identity (docs/238 section 3: every register's next state and reset); `c_xc` adds support conditions | ref / refneg / inst 1,906 / 6,918 / 22,360; xc 5,630 / 41,494 / 100,888 | the property models (prep-level, cut points), `jd_base_r`, F-1; **A-8 links 5, 6, 7, 10; the A-8 concrete-engine closure (docs/241 section 3, docs/243)** | **CONDITIONAL** (definedness); the `c_xc` support conditions UNAFFECTED |
| 8 | Stage 4 MA-9 / M-12: `e2_st_*`, `e2_st_inst_*__r2` (docs/272, 273, 277; M-12 MET in docs/278); the pre-correction `st_*` netlists were overwritten | ENG-P, ctl_top_p, 26 roots; as item 7 | **function** identity (+ xc support) | ref / inst 1,978 / 6,998 / 22,448; xc 5,730 / 42,262 / 112,944 | the group models; pm1 / pm2 / rel (post-flatten prep); **M-12**; docs/280 "local arithmetic correspondence"; P11 | **CONDITIONAL** (definedness); the xc support conditions UNAFFECTED. `st_*`: **NOT ASSESSED** (netlists overwritten) |
| 8b | `s42_st_inst42_*` 3 sizes, `s42_m5_inst_16x16k128` (docs/283, 284) | the inst42 copy (`chformal -remove; opt_clean -purge`) vs plain | **function** | 1,978 / 6,998 / 22,448 | the g42 group models; M-12 (docs/284); P11 | **CONDITIONAL** (definedness) |
| 9 | four Stage 4 smoke comparisons (docs/273; not counted, docs/274 item 2); `build/pe2_fc/probe/{x,g}.json` | — | — | — | none accepted | **NOT ASSESSED:** no record links them to accepted evidence |
| 10 | Stage 4.11 / 4.12 structural checks | — | not established | — | none | covered by docs/334 and docs/338 |
| **L** | **lemma reuse across differently built models, with no structural bridge** (R-24 A-1). Examples:<br>• Stage 4.4 M-11 ctl / arr (`pe2_s44_m11.py:43`, models with `memory_map` and `prep` after flatten, lines 47, 80);<br>• Stage 4.6 drc / xk0 assumed into the m11o models (`pe2_s46_formal.py:166-204`);<br>• prospectively, Route C into KL-4 | a lemma proved on a `vinfra` single-copy model (per-module `prep`), assumed in a model built by another flow | the **same source lines** asserted in one model, assumed in another | as the lemma models (the same engines) | M-11 component results (accepted, conditional); RF-2 | **CONDITIONAL:** the lemma's truth in the consuming model needs **definedness of the cones the lemma lines read, or identical refinement**. The same holds, more weakly, for lemma reuse within the `vinfra` flow under different defines: the same pass sequence, differing only in property cells. That case is **NOT ASSESSED** |

## 3. What the classes mean for accepted criteria

**No item is UNAFFECTED by a definedness argument:** every function-identity transfer above has literal x in its compared cones (in the purged netlists, all x is in the closure). Each CONDITIONAL item's exact unestablished premise is:

> **D(item):** in every state and input the carried solver proof quantifies over, every bit of the compared closure evaluates to a defined value (no x under 4-valued evaluation), or the two solver models refine every x identically.

**Two levels** (R-24 A-6): the class in the item table applies to the **item**; the AT RISK below applies to the **reliance column**, the accepted conclusions drawn from the items.

The CONDITIONAL items are not AT RISK in themselves: the structural statement they make is true as a 4-valued identity. **The accepted conclusions drawn from them are AT RISK** until D is established or corrective evidence exists:

| accepted conclusion | rests on | status after this audit |
|---|---|---|
| S1-F CLOSED by composition (docs/182 section 2; docs/180 item 1) | items 2c, 4, 4c (and 3 for the candidate) | **AT RISK** (D for those items) |
| candidate-parameter TW = 10 equivalence confirmed (docs/220 item 2) | items 5, 5b | **AT RISK** (D for item 5; the pass premise for 5b) |
| W48 / W56 control equivalence (docs/170, docs/175) | items 2, 3 | **AT RISK** (D) |
| Stage 3 refined-engine abstraction correspondence; the **A-8 concrete-engine closure** (docs/243 item 1; docs/249 VL scope) | item 7 | **AT RISK** (D) |
| **M-12 MET** (docs/278) and the Stage 4 "local arithmetic correspondence" (docs/280) | items 8, 8b | **AT RISK** (D) |
| the M-11 component results that assume lemmas (Stage 4.4 ctl / arr) | item L | **AT RISK** (the item L premise) |

**Unchanged by this audit:**
- every solver result proved on its own model (Stage 3 / 4 groups, KL-0, the B-type checks), **as statements about the model it was proved on**;
- the support-only items.

**Corrective evidence** (not authorized; options only):
- an A1-type comparison of the two **final** solver-side netlists where both sides have a solver model;
- a definedness proof of the compared closures (a solver obligation);
- a structural check of proc-level netlists in which no literal x remains in the closure. That is impossible here: x is present.

## 4. Dependencies of the Stage 4.14 units

- **A1 (docs/341) and Route C (docs/342):** **no item above is a premise of their own proofs.** Route C's **use** in KL-4 carries the item L premise (docs/342 section 1); KL-4 is not released.
  - A1 compares the proof models themselves (P-1 to P-8).
  - Route C is a direct solver proof on the intermediate's own model.
  - Neither stops.
- **Scope limit:** both are statements about the control-abstraction models. Any statement about the **concrete** engine would rest on items 3, 7 and 8, now AT RISK, and is **not made**.
- **M-12 is therefore no longer shown as MET without condition** in the submission's matrix (docs/345).

## 4a. Revisions (R-24 A-2)

| item | record (first commit) | engine source | yosys |
|---|---|---|---|
| 1 | docs/153 `dc58fb1` | pinned PE-1.5 `mx_stream` (tag `pe1_5-conditional-closure` = `be36f63`) | 0.71 `5628c132` (all retained creators) |
| 2, 2b, 2c | docs/163 `a0e91f5` | pinned `be36f63` | as above |
| 3, 3b | docs/171 `b6ebd56` | pinned `be36f63` | as above |
| 4, 4b-4d | docs/176 `e991533`; S1-F docs/182 `45d0d81` | pinned `be36f63` | as above |
| 5, 5b | docs/214 `4070ba0` | pinned `be36f63` | as above |
| 7 | docs/241 `9ae9549` | ENG-R `pe2/stage3/rtl/mx_stream_r.v` (last change `899ae92`) | as above |
| 8, 8b | docs/273 `22ef617`, docs/277 `8808da4`, docs/284 `7d9f8bc` | E2 `pe2/stage4/rtl/mx_stream_p.v` `b1e0f11` | as above |

- The retained netlists are taken to be those of the recorded runs by their timestamps against the ledgers (Stage 3 C and Stage 4 `e2_st_*`). That is an inference, not a hash record. The pre-E2 `st_*` were overwritten.
- **Implicit x** (R-24 A-3):
  - `$shiftx` cells are present (fc ref 4x4: 6; s3f ref 4x4: 29; s4 ref 4x4: 36);
  - x on `$memrd` CLK / EN of asynchronous read ports;
  - out-of-range shifts, division by zero and `wreduce`-created x are **NOT ASSESSED**.

  No class changes, because every item already has literal x. Corrective option 3 of section 3 must also exclude implicit x.

## 5. NOT ASSESSED

- item 8's pre-correction `st_*` netlists (overwritten);
- item 9 (unrecorded);
- the exact traversal parity of `pe2_pd_struct.py` (the counts used `pe2_fc_struct`'s; in purged netlists the closure is the whole netlist, so the counts are unaffected);
- the reachability of the x arms (needs a solver).

## 6. Non-author review R-24 (audit part)

The R-24 audit findings and their dispositions:

| # | finding | disposition |
|---|---|---|
| A-1 | **BLOCKING:** the class "lemma reuse across differently built models" was missing | **added** (item L; sections 3, 4) |
| A-2 | **BLOCKING:** the per-item revisions were missing | **added** (section 4a) |
| A-3 | implicit x not assessed | **added** (section 4a) |
| A-4 | the support argument was imprecise; item 1 part N runs the other way | **fixed** (section 1, item 1) |
| A-5 | item 5b's `jd_*` side has more passes | **fixed** |
| A-6 | the two-level scheme needed stating; a forward reference | **fixed** |
| A-7 | `b_idnc` checks `free_unnamed` on one side | **recorded** (item 3) |

**Confirmed by the reviewer:**
- the sampled facts: constant hashing, the pipelines, the docs/162 quote, the S1-F reliance;
- seven x counts, re-measured;
- every creator is `5628c132`;
- the classification respects both owner rules.

**Follow-up (the same reviewer, after the fixes):** every blocking finding is resolved (C-1, C-2, C-3, A-1, A-2), and no new blocking defect was found. Checked against E2's retained build records: `lwc` 79 / 7 / 8, `drcv` 28 / 62 / 6, the controls' elaborated names, and that `S45_LW` / `S45_CANARY` activate nothing else under these defines.

**Residuals (non-blocking):**
- there is no margin in the 140 s;
- `c_lw_lb` has not been reached on the intermediate before, so a VACUOUS stop on the cover is possible but not expected.
