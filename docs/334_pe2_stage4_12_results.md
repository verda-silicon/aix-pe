# 334. PE-2 Stage 4.12 results: the re-analysed control stopped the 4x4 batch (comparator x / z rule), and a proposal

> Status: **RESULTS of an executed, preregistered batch** (owner, docs/332; preregistration docs/333 at `292bf38`, review R-21 before any run); ledger `b30791a`.
> - E2 and the intermediate unchanged.
> - **Nothing of KL-1 or KL-2 was compared on the engine pair or proved.** The structural correspondence map (E2 against the intermediate) is not produced.
> - 16x16 and 64x64 were not started. KL-3 is not released.

## 1. What ran

| check | class | solver s | elaborations | detail |
|---|---|---|---|---|
| `s412_csr_4x4k4` (control C-S, re-analysis) | **INFRA_FAILURE** | 0.0 | 0 (an `analysis` event, `counted = 0`) | the corrected loader worked (section 2). The comparator's report was **not exactly the injected deltas**: 644 unmatched register bits, 32 unmatched output bits, 1,306 free cones (section 3) |
| `s412_st_4x4k4`, `s412_cb1_4x4k4`, `s412_cb2_4x4k4`, `s412_b1_4x4k4`, `s412_b2_4x4k4` | NOT_RUN (batch stopped, policy 2) | 0 | 0 | — |
| 16x16, 64x64 | not started (release rule) | 0 | 0 | — |

**Accounting:**
- **Solver time:** 0.0 of 180 s at 4x4; 240 s and 480 s untouched.
- **Elaborations at 4x4:** still 1 of 6 used (the Stage 4.11 failure); **5 remain**.
- **Wall time:** 0.5 s in all (comparison 0.1 s).
- **Cumulative solver time:** unchanged at 4,926.4 of 10,393 s.

## 2. The loader correction worked

- **Hashes:** all five retained files equal docs/329, checked before and after the analysis.
- **Mutant source:** equal to the docs/328 mutation.
- **Loading:** both netlists loaded by identity (paramod key, `hdlname`, `top`, source, read-back key and parameter tie), with **no loader finding**.
- **Provenance:** PART = 1, R even, candidate record, for both engines.
- **Registers:** 784 register bits, the same register list in both engines, no `init` attribute.
- **The delta:** seen behind the cut (acc's driver inputs and `st_refused` differ).
- **The control's two injected deltas** are among the reported ones: `dr[*]` and `done[*]` are unmatched, and the start leak is in the mutant only, on `done[0]`, `done[1]` only.
- **Report:** `results/pe2_s4/s412_csr_4x4k4_report.json`, sha256 `ce719fc792e19eb6352d960da96b9f7f60ba5170f6667582cd24458f3e6ec519`.

## 3. Why the control failed: the x / z rule of docs/328

**From the recorded report and a read-only diagnosis of the retained netlists; nothing re-run, nothing classified:**
- **How many:** each netlist has **1,896 x bits**, all of them inputs of `$mux` (1,698) and `$pmux` (198) cells.
- **Where they come from:** `proc`'s don't-care defaults of incomplete `case` / `if` assignments, at **mirrored source lines** in the two engines. The 13-line header offset maps every line: E2 528 ↔ intermediate 541, 562 ↔ 575, 158 ↔ 163, and so on.
- **The rule that failed:** docs/328 (review R-20 finding 4 (d)) made every x / z constant a leaf **unique to its design and position**, so that "they never match". Every cone that reads such a mux is therefore unmatched and FREE. That covers 46 register names and 32 output bits: the control-flow registers, `ea_max`, `rra`, `rrb`, and the output handshake.
- **Diagnostic recomputation** (a variant of the comparator, run on the retained netlists, **not** a check and not evidence):
  - with x treated as **one shared constant**, the unmatched registers are exactly `dr` and `done`;
  - there is no unmatched output and no free cone;
  - the start leak is in the mutant only, on `done[*]` only;
  - every docs/328 criterion of C-S holds.

  So the x / z rule alone causes the failure.
- **Consequence:** the positive check `s412_st_*` would fail the same way. docs/328 section 6 classes a free cone as INFRA, so S cannot pass at any size under the preregistered rule. **The stop cost no elaboration and no solver time.**
- **Classification:** INFRA (a harness rule), not a verdict on E2, the intermediate or the construction. The control did its job: it exposed the defect before any counted elaboration.
- **My error:** R-20 adopted the design-unique rule without a real netlist to check it against, and the unit toys had no x constants. The defect is mine (author), not the reviewer's.

## 4. Proposal (not authorized): S412-R2, an x / z rule tied to the solver semantics

1. **The rule:** an x / z constant bit is interned as the constant `x`, shared by both designs. A node then matches only if its x bits sit in structurally identical positions.
2. **Its soundness premise, to be stated and checked:**
   - S must be about the **same semantics as the solver models**.
   - Under the trusted-tool premise of docs/328 section 2.1, the solver models are `write_smt2` of the same passes. x bits must therefore receive the same fixed value at every position in both engines' solver models, as yosys's SMT-LIB2 back end is understood to do (x as 0).
   - To be confirmed **from the yosys 0.71 source text, not by a toy run** (toy runs are not authorized). Alternatively, from the already-written Stage 4.10 / 4.11 solver models, if any retained `model.smt2` shows the encoding of a `$mux` with an x input.
   - If the premise cannot be confirmed, the alternative is `setundef -zero` in the structural run. That would require the same pass in every solver model, a model change, so it is a less preferred option.
3. **Tests:** a toy with x inputs in identical positions (matched), in different positions (unmatched), and z (likewise).
4. **Re-analysis of the retained control** under a new name, with no elaboration, and then the remaining 4x4 checks: 5 elaborations, 100 of 180 s, docs/328 limits unchanged. 16x16 and 64x64 as preregistered.
5. **A non-author review** of the rule and of its soundness premise before any run.

## 5. Not done

- No new elaboration and no solver run.
- No positive structural comparison of E2 against the intermediate.
- No Route A evaluation: it needs `s412_st_4x4k4` (docs/335).
- No fallback, KL-3 or KL-4.
- No E2 or intermediate change.
