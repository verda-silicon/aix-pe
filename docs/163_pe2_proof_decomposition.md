# 163. PE-2 proof decomposition: engine job-length invariant, control abstraction, Stage 1 control invariants, composition (preregistration, then results)

> Status: sections 1 to 7 are the PREREGISTRATION, committed BEFORE any solver check or structural check of this activity is executed (elaboration without a solver was used to debug the harnesses; no property was evaluated). Section 8 (results) is added afterwards. Authorization: docs/161 item 2. Budget, new and independent: **7,200 solver-seconds, at most 1,800 s per check.** No RTL simulation, no synthesis, no functional RTL change. The monolithic whole-engine miters of Stage 2 and the timed-out Stage 1 checks are NOT run again. Every failed or inconclusive attempt is preserved in `results/pe2_pd/ledger.jsonl`. The exact matrix is `results/pe2_pd/plan.json` (`python3 tools/pe2_pd.py list`).

## 1. Proof boundaries: what is in each model

| model | contents | used by |
|---|---|---|
| REAL cell | the pinned `rtl/matrix/mx_cell.v`, unmodified | CELLCTL (and the accepted Stage 2 cell proofs) |
| CONTROL ABSTRACTION | the pinned `rtl/matrix/mx_stream.v`, UNMODIFIED, with `mx_cell` and `win2f32` REPLACED by `formal/pe2_pd/stubs.sv`: the cell keeps its valid and first pipeline registers (a transcription of two lines of the pinned cell) and every data output of cell and converter is a free value in every cycle | S1 bounded checks; IDN; ABS |
| INSTRUMENTED ABSTRACTION | the same, the engine being a GENERATED COPY of the pinned file with exactly one inserted line, `` `include "formal/pe2_pd/mx_stream_inst.vh" `` before `endmodule` (original and copy sha256 in `plan.json` and in every manifest). The included file holds ghost registers, assertions and covers only; it drives no engine signal (checked: INST) | JL; S1 induction |
| environment | `formal/pe2_pd/pd_top.sv`: the assumptions of the Stage 1 harness (E-1 to E-5 of docs/132): job shapes inside the contract at acceptance, in particular **1 <= k <= KMAX** (`a_shape0`, `a_shape1`); registered `out_ready`; operand write ports tied off; reset in the first cycle (`a_reset`), or free afterwards (`PD_RST_FREE`) | JL, S1 induction |

**Soundness of the abstraction (argument, by construction).** Every behaviour of the real engine is a behaviour of the abstraction: the free values can take whatever the real cell and converter produce, and the kept registers are the real ones (CELLCTL checks the transcription). Hence a SAFETY property over signals that exist in both, proved on the abstraction, holds on the real engine. The converse is not needed for soundness; ABS checks it structurally anyway (no free value reaches a control output or a property), which means the abstraction loses nothing for these properties and a counterexample on it would be a counterexample of the real control.

**What the abstraction cannot say.** Anything about data: accumulator values, results, exponent maxima, the converter. Control preservation is not arithmetic or functional equivalence.

## 2. Structural checks (Yosys elaboration and selection; no solver; cost 0; each once)

| check | statement | sizes |
|---|---|---|
| ABS `abs_exact_*` | in the abstraction, the fan-out cone of every free value contains no control or status output (engine with only those outputs connected), and, in the instrumented model with every property block enabled, no assertion, assumption or cover | 4 x 4 KMAX 4; 8 x 8 KMAX 128 |
| IDN `idn_*` | CONTROL PRESERVATION BY IDENTITY: the engine with only its control and status outputs connected, cells and converter abstracted, elaborated (`proc; flatten; opt_clean -purge`) at W = 48 and at W = 56, is THE SAME NETLIST (RTLIL text equal after removing source-location attributes), and no free value remains in it | 4 x 4 KMAX 4; 8 x 8, 16 x 16 and **64 x 64 with KMAX 128** |
| INST `inst_noninterference_4x4k4` | the instrumented copy and the pinned file give the same control-only netlist once the property cells are deleted: the instrumentation drives nothing | 4 x 4 KMAX 4 |

IDN is the replacement proposed in docs/152 (D-3) for the two-engine miter: if the control logic at the two widths is one and the same netlist with the same inputs and no free value, the control and status outputs are equal in every cycle for every input sequence, at that elaborated size, with no bound and no solver. Its scope is exactly the listed outputs: `ready, busy, done, mode, out_valid, out_row, out_last, out_tag, out1_row, out1_last, out1_tag, a_use, b_use`. If the two texts differ, IDN is NOT ESTABLISHED at that size (no fallback is run under this preregistration; a semantic comparison would be proposed).

## 3. Solver checks (all with z3 through the existing flow; property counts declared and audited against the elaborated design)

| group | checks | statement | method, limit |
|---|---|---|---|
| CELLCTL | `cellctl_base`, `cellctl_ind`, `cellctl_cover`, `cellctl_canary` | the valid and first registers of the abstraction's cell equal those of the REAL `mx_cell` at W = 48 and at W = 56, at all times, reset free after the first cycle | bounded 6; induction k = 2 (AM-1); 120 s each |
| JL | `jl_base_<s>`, `jl_ind_<s>`, `jl_ind_rst_<s>` for s = 4x4k4, **4x4k128**, 8x8k128; `jl_cover_4x4k4`, `jl_canary_4x4k4` | **ENGINE JOB-LENGTH INVARIANT: at EVERY cell of the array, in every cycle, a non-first term is accepted only when fewer than KMAX terms have been accepted since the last `first`** (the assumption `a_terms` of the cell proofs, with NMAX = KMAX, stated on the cell's actual `en`, `v_in`, `first_in`). Auxiliary invariants proved with it: per row, the count at column 0 equals the element index presented; the element index is below KMAX; a cell's count equals its right neighbour's after the element registered between them; a non-first element at a row has its predecessor of the same job in the next row of the same enable domain; head and staging bounds | bounded 8 from reset; induction k = 2 with reset in the first cycle, and with reset free; 600 to 1,800 s |
| S1-bounded | `s1abs_bmc_d20`, `s1abs_rst_bmc_d16`, `s1abs_cover_d20`, `s1abs_canary` | the sixteen interface assertions of Stage 1, the UNMODIFIED Stage 1 harness `formal/pe2_s1/mxs_fv.sv` and the UNMODIFIED engine source, at the ORIGINAL preregistered depths (20 from reset; 16 with reset free) that timed out on the full model, now on the control abstraction, 4 x 4 KMAX 4 | bounded; 1,800 s each; cover 900 s; canary 600 s |
| S1-induction | `s1inv_base_a1`, `s1inv_ind_a1`, `s1inv_ind_rst_a1`; `s1inv_cover`, `s1inv_canary` | the sixteen assertions restated inside the instrumented engine on a copy of the harness's ghost, TOGETHER WITH ten invariants per partition (job count against staging and slots; ghost pointers; slot order; ghost queue entries against the slots' and the staged job's shape and tag; drain pointer; shapes; head against the newest slot's countdown; partition 1 idle in FULL), proved by induction | bounded 10; induction k = 2, reset first-cycle and free; 600 s each |

Sizes: 4 x 4 with KMAX = 4 is the Stage 1 size. JL is additionally run with the product's KMAX = 128 at 4 x 4 and at 8 x 8, because the invariant is about K and an induction does not depend on the bound being small.

## 4. Assumptions (each with its standing)

| assumption | content | standing |
|---|---|---|
| `a_shape0`, `a_shape1` | a job is presented with 1 <= m <= R (R / 2 in SPLIT), **1 <= k <= KMAX**, 1 <= n <= C | **ENVIRONMENT. By reading of the pinned source the engine does NOT check `k` at acceptance** (`k0`, `k1` are stored as given). JL can therefore at best show: IF every accepted job has k <= KMAX, THEN no cell receives more than KMAX terms per job. Enforcement of k <= KMAX belongs to whatever issues `start` (the command acceptance of docs/128, not implemented) and stays an open integration obligation whatever JL shows |
| `a_reset` | reset in the first cycle; variants with reset free afterwards are run for JL and S1 | harness |
| operand write ports tied off | E-5 of docs/132 | irrelevant to the abstraction (the buffers reach only free-valued modules), kept for identity with Stage 1 |
| registered `out_ready` | the engine's stated interface requirement | harness |

## 5. Iteration rule for the invariant sets, fixed now

An induction that fails does so on a concrete state that names a missing or wrong invariant. For S1-induction up to SIX attempts are preregistered (`_a1` to `_a6`: base, induction, induction with free reset), for JL the first set only. Attempt i + 1 is run only if attempt i did not establish the induction; each attempt uses the invariant file as committed at that moment (the file's sha256 is in the attempt's manifest; a changed invariant file is committed before the attempt runs); every attempt, with its failing assertions, stays in the ledger. A failed attempt is not an unfavourable result about the engine by itself (the bounded checks from reset decide that); six failed attempts are reported as "induction NOT ESTABLISHED". If JL's first set fails, JL is reported NOT ESTABLISHED and a corrected set is proposed, not run. A bounded check from reset that FAILS (a counterexample from reset) is a finding about the pinned engine or about the property: stop that group and report.

## 6. Budget and contingency

| | seconds |
|---|---|
| reserved by the first attempts of all groups (sum of limits; actual cost is charged) | as printed by `list`; the ledger refuses a check whose limit would exceed what is left of 7,200 s |
| contingency | whatever remains after the first attempts, usable ONLY for attempts 2 to 6 of S1-induction as preregistered here |
| longest single check | 1,800 s |
| development | none with a solver: harness debugging used elaboration only |

Order of execution (owner's priorities): CELLCTL, ABS, INST; JL; IDN; S1-bounded; S1-induction.

## 7. What each outcome would and would not mean; obligations NOT addressed by a check

| item of docs/161 | what this activity does |
|---|---|
| engine enforcement of the 128-term job assumption | JL, conditional on `a_shape` (section 4). The assumption `a_terms` of the accepted cell proofs would then be DISCHARGED AGAINST THE ENGINE'S CONTROL at the sizes checked, and REPLACED by the environment assumption k <= KMAX at acceptance, which remains open |
| soundness of the control abstraction | argument of section 1; CELLCTL, ABS, INST |
| Stage 1 control invariants | S1-bounded at the original depths on the abstraction; S1-induction for an unbounded result. Either way the result is "on the control abstraction at 4 x 4, KMAX = 4", by the soundness argument valid for the pinned engine's control at that size; the original Stage 1 records (TIMEOUT) are unchanged |
| cell and converter composition | NOT a check here. Written argument (section 8, with the status of every premise): IDN (control equal) + JL (cells' environment) + accepted cell proofs (sign extension) + `conv_equiv` (converter, differential). **One premise has no machine-checked evidence and none is produced here: the read-out selection between cells and converter in context** (proposed: a combinational check with the registers cut; not preregistered, not run) |
| array connectivity and scale applicability | IDN at four sizes including 64 x 64; JL at three; S1 at one. A statement is made only for the sizes checked. No parametric proof |
| interface and transaction-level equivalence | derived, if IDN holds: equal `ready`, `done`, `out_valid`, `out_row`, `out_last`, `out_tag` in every cycle means the same jobs are accepted, the same rows are offered in the same cycles with the same tags, and the same jobs complete, at both widths. Equality of the result DATA of a transaction is the composition above and stays conditional |

Nothing here is arithmetic or functional equivalence of the engine, correctness of the baseline, or evidence about Architecture B. Whole-engine equivalence is not claimed whatever the outcomes.

## 7a. Amendment PD-A1, recorded before any further check (sections 1 to 7 above are unchanged)

**What the first checks gave (all preserved in the ledger; none is run again).** `cellctl_base`, `cellctl_ind`, `cellctl_cover` ESTABLISHED, `cellctl_canary` found. `jl_base_4x4k4` ESTABLISHED (bounded, from reset: the job-length property and every auxiliary invariant hold for 8 cycles). **`jl_ind_4x4k4` NOT ESTABLISHED** (the step fails on nine property groups at once). **`abs_exact_4x4k4`, `inst_noninterference_4x4k4`, `idn_4x4k4` NOT ESTABLISHED.**

**Diagnosis (from the models and the saved netlists; no further run).**

| failed check | cause | kind |
|---|---|---|
| `jl_ind_4x4k4` | the instrumentation guarded its properties with a flag register of its own (`pd_init`); the environment's reset assumption uses a different flag in `pd_top`. In an induction step the two are unrelated free state bits: with `pd_init` = 1 the properties are switched off in the cycles the step assumes, so nothing is assumed. Every property failing together, 0.2 s after a bounded check that holds, is that signature. NOT a counterexample from reset and not a statement about the engine | harness defect |
| `idn_4x4k4`, `inst_noninterference_4x4k4` | the preregistered comparison was equality of RTLIL TEXT. The text contains the tool's running object counter (`autoidx 23121` against `23130`) and a table of generated names whose numbers depend on objects that were created and later removed (the W-dependent logic; the ghost logic). Both netlists have 643 cells. Text equality is the wrong test for "the same netlist" | method defect (section 2 said that no fallback would be run under the original preregistration: this amendment is that proposal, recorded before execution) |
| `abs_exact_4x4k4` | the checker required at least one free-valued cell in the control-only model, but the elaboration removes them all there (nothing they drive survives), and it selected property cells by a type name (`$assert`) that this Yosys version does not use before lowering (`$check`): 0 found, sanity conditions failed | checker defect |

**Corrections, fixed now.**

1. *Properties guarded by `rst_n` alone* (`formal/pe2_pd/mx_stream_inst.vh`): in a cycle outside reset the registers hold their reset values or a state reached from them, so the invariants must hold there; no flag register is involved. The statements themselves are unchanged. For the S1 block the "previous cycle was outside reset" flag becomes a register of `rst_n`.
2. *JL attempts.* The original preregistration allowed one invariant set for JL. Because the first attempt failed on a harness defect and says nothing about the invariant set, attempts 2 to 5 are added under the SAME rule as S1 (section 5): names `jl2_*` to `jl5_*`, attempt i + 1 only if attempt i does not establish the induction, the invariant file committed before each attempt, every attempt preserved. All three sizes, base, induction with first-cycle reset and with free reset; cover and canary at 4 x 4 KMAX 4. From attempt 2 on the index widths follow the engine's own convention (log2 + 1: the Stage 1 configuration); attempt 1 at 4 x 4 KMAX 4 ran with widths of 2 bits, which is recorded in its manifest.
3. *Structural comparison by signature, not by text* (`tools/pe2_pd_struct.py`, unit tests `tests/unit/test_pe2_pd_struct.py`, seven tests on constructed netlists run before this record: the same logic with other generated names and in another order is identical; a difference in the logic of a control output, in next-state logic behind an unchanged output, in a parameter, in a width, a missing state element, and a free value inside the cone are each detected; logic outside the cone is ignored; a missing port or an unnamed state element is a reported problem). The signature of a net bit is defined recursively over the netlist graph (constant; primary input by name; state-element output by its public name; combinational cell output = hash of type, parameters and input signatures); the closure of the control outputs follows every state element met, through all of its inputs, until closed. New checks, each once: `idn2_4x4k4`, `idn2_8x8k128`, `idn2_16x16k128`, `idn2_64x64k128` (closures of the control and status outputs at W = 48 and W = 56 identical, no free value inside, more than 20 state bits, all thirteen outputs present); `abs2_4x4k4`, `abs2_8x8k128` (no free value in the closure of the control outputs, nor in the closure of the inputs of every property cell of the instrumented model; free-valued cells do exist in the model; more than 50 property cells found); `inst2_4x4k4` (the closure of the control outputs is identical with and without the instrumentation). A reported problem of the comparison (unnamed state, a memory inside the cone, two drivers) makes the check NOT ESTABLISHED.
4. *Contingency.* The solver budget is unchanged (7,200 s; 1.8 s used so far). Structural checks cost no solver time.

The un-run first-attempt JL checks at KMAX = 128 (`jl_*_4x4k128`, `jl_*_8x8k128`) and the un-run original structural checks at the larger sizes are NOT executed: their method is the one found defective.

## 7b. Amendment PD-A2, recorded before any further structural check (sections above unchanged)

**Results since PD-A1 (preserved).** `jl2_base_4x4k4` ESTABLISHED (1.2 s); **`jl2_ind_4x4k4` ESTABLISHED (0.6 s)**: with the guard corrected, the invariant set of the first attempt is inductive as written. **`idn2_4x4k4` ESTABLISHED**: the closures of the thirteen control and status outputs at W = 48 and W = 56 are identical (219 state bits, 569 combinational cells, no free value). **`abs2_4x4k4` and `inst2_4x4k4` NOT ESTABLISHED**, again for reasons of the check and not of the design:

| failed check | what the record shows | cause |
|---|---|---|
| `abs2_4x4k4` | free values in the closure of the control outputs: 0; in the closure of all 104 property cells: 0. Failed conditions: "free-valued cells exist in the model" (0 counted) and two reported naming problems | the count was taken AFTER cleaning, which removes every free-valued cell because nothing they drive survives; and the helper registers the front end creates for `$past` and for property sampling have no public name, which the comparison reports as a problem although it matters only when two designs are matched by state names |
| `inst2_4x4k4` | 219 state bits and 569 cells on both sides; differences only in the NAMES of state elements and of the outputs' signatures | the recipe cleaned the two designs differently (unused public names purged on one side only), so the same register carried a different smallest public alias. The instrumented side's signature equals the control-only signature of `abs2`, elaborated the same way |

**Corrections, fixed now; one execution each.** `inst3_4x4k4`: both designs elaborated identically (`proc; flatten`, property cells deleted, `opt_clean -purge`), then the closures of the control outputs compared as before. `abs3_4x4k4`, `abs3_8x8k128`: free-valued cells counted BEFORE cleaning in both models (must be more than 0); no free value in the closure of the control outputs nor in the closure of the inputs of the property cells; the two naming remarks about unnamed helper registers are not failure conditions for this single-design reachability statement, every other reported problem still is. `idn2` is unchanged and continues at the other sizes. No further variant of these two checks will be run whatever the outcome.
