# 212. PE-2 full-candidate formal campaign: sufficiency review and PREREGISTRATION

> Status: **PREREGISTRATION, committed BEFORE the first check** (owner: docs/203 item 8, docs/210 item 3). The release condition, successful provenance acceptance, is met (docs/211 section 4). Nothing of this campaign has been executed at the time of this commit: no model of it has been built, no check name started. The plan as data: `results/pe2_cc/plan.json`, written by `python3 tools/pe2_cc.py list` without elaborating anything. The runner is `tools/pe2_cc.py`; it was rehearsed on a toy design only (`tests/unit/test_cprov.py`, tests `test_rehearsal_campaign_*`).

## 1. Sufficiency review of the proof matrix against the COMPLETE candidate configuration (docs/210 item 3)

The question: do newly discovered parameter differences make the matrix of docs/188 section 4 (13 structural and eight solver checks, built for the tag width) insufficient for the complete applicable candidate configuration?

| applicable engine parameter | candidate | historical formal configuration (docs/171, docs/176) | covered how |
|---|---|---|---|
| R, C, KMAX, RW, CW, KW | 64, 64, 128, 7, 7, 8 | the same at 64 x 64; declared reduced sizes 4 x 4 (KMAX 4) and 16 x 16 | unchanged |
| **TW** | **10** | **8** | **the purpose of the matrix: every tag-dependent premise is re-established at 10 (TWP-1), tag independence of the job-length model is checked (TWP-2)** |
| CARB | 1 | 1 | equal. (CARB 0 is the SIMULATION bench's value, docs/208: a difference of the other body of evidence, not of the formal one) |
| NBW | 2 | 2 | equal (the same remark) |
| NC, NCB | 2, 1 | 2, 1 | equal |
| AW, NAW, SW | 128, 1, 1 | module defaults: 128, 1, 1 at KMAX 128; AW 4 at the reduced KMAX 4 | equal at 16 x 16 and 64 x 64; a declared difference of the 4 x 4 size |
| W, S, PART | 48, 24, 1 | W 48 against W 56 is what is compared; S 24; PART 1 | unchanged |
| `mx_cell` W, S; `win2f32` W | 48, 24; 48 | the module-level proofs P3, P5 and the cell-control correspondence at W 48 and 56, S 24: no tag width, no CARB, no NBW in these modules | transferred as they stand (docs/188 section 3) |
| `mx_feed` (17 parameters) | - | not part of the isolated engine | **not applicable; nothing claimed** |

| finding | |
|---|---|
| differences between the historical formal configuration and the candidate, over all seventeen engine parameters | **TW only** (docs/211 section 5: read-back of the replayed recipe; the recorded checks themselves are PRE-CP) |
| the newly discovered differences CARB 0 and NBW 1 | belong to the simulation bench. They do not enter any premise of the compositional equivalence, which uses no simulation result |
| **conclusion** | **the existing matrix is SUFFICIENT for the complete applicable candidate configuration of the isolated engine, PROVIDED every model of the campaign is shown, from its own elaboration, to be at the candidate's value of every parameter except the declared ones.** That proviso is enforced per check (section 3). No missing obligation was found; the campaign is not stopped at this point |
| what the matrix does not do, as before | it does not rerun the cell, converter, cell-control and job-length solver results; it does not make the composition one machine-checked theorem; it does not discharge IO-K; it says nothing about AE-1, Architecture B persistent accumulation, simulation coverage, W 64 / S 32, or any size other than the three |

## 2. Exact configuration

| | |
|---|---|
| candidate file | `spec/pe1_5/candidate_configuration.yaml`, sha256 `305a637633c13249658ed14c2a2b12fed7113220db7e7f89af11f0564ddc2c28` |
| parameter map | `tools/cprov_parameter_map.yaml`, version pmap-1.1, sha256 `e04f1eb62c9faedd0e03b09e2b04d9be1fecd221d6291976e794cd9bb37d9a13` |
| tool | `tools/cprov.py` cprov-1.2; `tools/pe2_cc.py`. A run with another candidate file or map is refused before anything starts |
| engine parameters passed at 64 x 64 | R 64, C 64, KMAX 128, RW 7, CW 7, KW 8, NC 2, NCB 1, CARB 1, NBW 2, TW 10: every value through the map, none typed in the runner (checked by a test) |
| declared differences | reduced size 4 x 4, KMAX 4 (R, C, KMAX, RW, CW, KW, AW) and 16 x 16 (R, C, RW, CW); W = 56 on the B56 side of a comparison; TW = 8 on the comparison side of `twi_*` and of the negative control |
| sources | the pinned engine `build/pin_pe1_5/rtl/matrix/` (tag `pe1_5-conditional-closure`), unmodified, or its instrumented copy (one inserted include line); the recorded harnesses `formal/pe2_fc/`, `formal/pe2_pd/`, `formal/pe2_s1/`, `formal/pe2_fr/`, unchanged |
| tools | Yosys 0.71, yosys-smtbmc, z3 (versions in every manifest) |

## 3. Provenance rule of every check (CP-1 to CP-8)

Every model is built by a Yosys script that writes the UNFLATTENED design as JSON between elaboration and `flatten`; the parameters of `mx_stream`, `mx_cell` and `win2f32` are read from it and compared with the candidate BEFORE the comparison or the solver starts. A configuration with an undeclared difference, an unmapped parameter, a parameterized module outside the list, or more than one engine variant in one model is **REFUSED** and not verified. The ledger line written before execution carries the configuration hash, the computed label, the read-back values per model and, for solver checks, the sha256 of the model file and its cache key. Results in documents are cited with that label and hash and are checked against the ledger by `doc_check()`.

## 4. The checks (21; none reuses a name of any earlier ledger)

Structural (13; Yosys elaboration and structural signatures, no solver, cost 0):

| check | sizes | recipe (recorded counterpart at TW 8) | acceptance |
|---|---|---|---|
| `idnc10_<size>` | 4x4k4, 16x16k128, 64x64k128 | control closure of the abstraction at W 48 and W 56 (`idnc_*`) | identical; more than 20 state elements; all 13 control outputs rooted; no unnamed free value |
| `ref10_<size>` | the same | control closure of the CONCRETE engine (real cell and converter) = the abstraction's at W 48; concrete W 48 = concrete W 56 (`ref_*`) | both identities; the same side conditions |
| `xc210_<size>` | the same | interconnect closure identical at W 48 and W 56; read-out bit-uniform and from the right cells; equal converter side inputs (`xc2_*`, amendment FC-A1) | all conditions of `xc2_*` |
| `twi_<size>` | the same | NEW: the job-length model of `jlc_*` / `jd_*` (PD_JL, reset free) built at the candidate's tag width and at 8. (a) The multiset of property-root signatures and the dictionary of state signatures behind them are equal; (b) no element of the tag path (`tag0`, `tag1`, `ptag`, `stag`, `out_tag`, `out1_tag`) is in the property cone of either; (c) the model has exactly 3RC + 2R + 4 assertions, 3 assumptions, 2 covers. At 4 x 4 also a positive control: the same detector on the S1 model, whose assertions read the tag path, must FIND it | (a), (b), (c), and at 4 x 4 the positive control. **If established at a size, `jlc_*` and `jd_*` transfer to the candidate tag width at that size without a solver run. If not, P2 is NOT transferred there** |
| `idnc10neg_4x4k4` | 4x4k4 | negative control: the candidate-side control closure against a side built at W 56 **and TW 8**. First the TW 8 side is presented undeclared: the provenance check must REFUSE it with TW as the only reason. Then, declared, the structural comparison must report a difference that involves a tag output | both: refusal and difference ("CANARY FOUND") |

Solver (8; at 64 x 64, KMAX 128 only; supporting, not premises of the equivalence):

| check | model | mode, depth | limit | expected properties (asserts, assumes, covers) | acceptance |
|---|---|---|---|---|---|
| `s1c10_base` | `fc_top`, PD_S1: the sixteen restated Stage 1 assertions and twenty invariants | bounded, 3 | 600 s | 36, 3, 3 | passes |
| `s1c10_ind` | the same model | induction, k = 2 | 900 s | 36, 3, 3 | passes |
| `s1c10_ind_rst` | the same with the reset free | induction, k = 2 | 900 s | 36, 3, 3 | passes |
| `s1c10_cover` | the model of `s1c10_base` | cover, depth 48 | 900 s | 36, 3, 3 | all three covers reached. Depth: the cover of a completed FULL-mode job with more than R / 2 = 32 rows was reached at step 6 at 4 x 4 (3 rows); 33 rows need about 36 steps |
| `fwd10_base` | the ORIGINAL Stage 1 harness with the instrumented copy; restated properties ASSUMED, the harness's sixteen proved (`fwd_*` of docs/176) | bounded, 3 | 600 s | 24, 39, 5 | passes |
| `fwd10_ind` | the same model | induction, k = 2 | 900 s | 24, 39, 5 | passes |
| `fwd10_ind_rst` | the same with the harness's reset free | induction, k = 2 | 900 s | 24, 39, 6 | passes |
| `fwd10_canary` | the same with the harness's deliberately false assertion | bounded, 12 | 600 s | 25, 39, 5 | the false assertion is FOUND (answers review A's finding F2 at the candidate size) |

| limits | value |
|---|---|
| structural checks | 13 |
| solver checks | 8 |
| solver time | 7,200 s in all (sum of the eight limits: 6,300 s); at most 900 s per check |
| RTL simulation, synthesis, functional RTL change | zero |
| repetition | a name is started once (also after a crash); a timed-out check is never run again; **no retry and no contingency campaign** |

## 5. Assumptions (unchanged from the recorded checks; provenance of each in the ledger)

| assumption | source |
|---|---|
| `a_reset` | harness: reset in the first cycle (reset-free variants: and again at any time) |
| `a_shape0`, `a_shape1` | ENVIRONMENT, not enforced by the engine: the job contract at acceptance, including 1 <= k <= KMAX. **IO-K: OPEN; assumed, not discharged** |
| registered `out_ready`; operand write ports tied off in `fc_top` and in the Stage 1 harness, free in `ctl_top_c` | harness |
| in `fwd10_*`: 36 properties of the instrumented copy converted to assumptions by the tool | listed per check; they are the properties `s1c10_*` proves in the other model |

## 6. Order, stop rule, known limitations stated in advance

| | |
|---|---|
| order | the negative control first; then 4 x 4 and 16 x 16 structural checks; then the eight solver checks; then the four 64 x 64 structural checks (tens of minutes of elaboration each) |
| stop rule | ERROR, AUDIT FAILED or REFUSED: CONFIGURATION is a defect of the infrastructure: **the campaign stops and no further name is started.** NOT ESTABLISHED, TIMEOUT or a vacuity outcome is a result: recorded, and the remaining independent checks are still run once each |
| limitation: free-reset base cases | `s1c10_ind_rst` and `fwd10_ind_rst` are induction steps whose base case in their own (reset-free) model is not among the eight checks; as in the recorded TW 8 results for S1C, the base under a free reset is an argument from the first-cycle-reset base, not a ledger record. Not hidden by the label "established" |
| limitation: runner | the comparison recipes are the recorded ones; the read-back, the tag-width check and the ledger flow are new code, rehearsed on a toy only. A defect there would show as ERROR and stop the campaign; the name would be spent |
| limitation: review | no independent human review and no second toolchain, as for every earlier formal result |

## 7. What each outcome would support

| outcome | statement it supports |
|---|---|
| all of `idnc10_*`, `ref10_*`, `xc210_*`, `twi_*` established and the negative control found | the conditional compositional equivalence statement of docs/188 section 2 at 4 x 4, 16 x 16 and 64 x 64 **at the candidate's isolated-engine parameters** (TW 10, CARB 1, NBW 2 and every other engine parameter as read back), with every other assumption and domain restriction unchanged: P1 and P4 re-established structurally; P2 transferred by `twi_*`; P3 and P5 module-level and unchanged |
| the same at some sizes only | the statement at those sizes only |
| a `twi_*` not established | P2 not transferred at that size; the statement not extended there; the remaining obligation is the job-length solver work at the candidate tag width, which is NOT part of this campaign |
| the solver checks | supporting only: the Stage 1 interface assertions and their correspondence at the candidate size and tag width. They are not premises of the equivalence |
| in no case | candidate SIMULATION coverage; Architecture B persistent-accumulation correctness; discharge of IO-K; full-range W 56 converter correctness (AE-1); whole-engine monolithic equivalence |
