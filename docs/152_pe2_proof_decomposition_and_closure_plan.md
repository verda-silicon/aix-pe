# 152. PE-2: proof-decomposition and closure plan for the open Stage 1 formal obligation and the Stage 2 equivalence obligations

> Status: PLAN (docs/149 item 3). Nothing in it is authorized to run; no check was run for it. It replaces "raise the timeout" by compositional steps, each small enough to be expected to close, each with its own soundness argument, cover and canary. Expectations about solver time are expectations. The existing records stay as they are: Stage 1 `f1_bmc`, `f4_reset_bmc`, `f6_induction` TIMEOUT; Stage 2 `miter_bmc_d12`, `miter_cover_d12`, `miter_rst_bmc_d10` TIMEOUT; none is rerun.

## 1. What is open

| id | obligation | present evidence | why the monolithic attempt failed |
|---|---|---|---|
| S1-F | the 16 interface assertions of the engine (`formal/pe2_s1/mxs_fv.sv`: one-hot output, queue bounds, tag and last consistency, busy, quiet, ready, done, mode, reset) hold at all times | bounded only: 12 cycles from reset, 10 with free reset, at R = C = 4, KMAX = 4; 20 / 16 cycles TIMEOUT; plain induction k = 8 TIMEOUT | the whole engine is in the model: 16 cells with multipliers and accumulators, the converter, the operand buffers as arbitrary memories. The properties concern control only, but the solver carries the datapath through every unrolled cycle; plain induction starts from arbitrary, unreachable control states |
| S2-E | the engine at W = 56 behaves as the engine at W = 48 for single jobs of K <= 128 (control outputs equal in every cycle; result data equal) | 52 of 52 simulations identical; converter differential equivalence (docs/151); cell equivalence by induction at the contingency depth under `a_terms` (docs/150); control cone structurally identical and free of accumulator state at three sizes (docs/153). Monolithic miter: TIMEOUT three times | two whole engines in one model |

## 2. The lever both have in common

docs/153 shows that the control outputs depend on a small part of the engine: at 4 x 4, 544 of about 3,500 cells before mapping; 417 of 123,573 flip-flops at 8 x 8; 627 of 258,331 at 16 x 16; and on no accumulator, read-out or result signal. Every assertion of S1-F is a property of control outputs and of ghost state driven by them. So the datapath can be removed from the model of S1-F, and for S2-E the control part of the two engines is the same logic.

## 3. Decomposition

### Part A: Stage 1 interface assertions (S1-F)

| step | statement | method | soundness | expected cost |
|---|---|---|---|---|
| A-1 control abstraction | the 16 assertions hold on the engine with every accumulator register, converter output and operand-buffer read value replaced by a free input (cut points) | Yosys `cutpoint` on the named data signals, then the existing harness unchanged | a cut point can take every value the real signal can and more: an OVER-approximation. A safety property proved on it holds on the engine. docs/153 shows the cut signals are outside the control cone, so the abstraction should also not create spurious counterexamples; if one appears it is examined, not hidden | the model shrinks to the control cone and its ghost logic; bounded depth 20 / 16 expected in minutes |
| A-2 invariants | auxiliary invariants that make the assertions inductive: queue pointer and count consistency per partition (`cnt`, `rp`, write pointer, the per-entry tag and row count), relation of `busy` to the counts, the row-chain stage valid bits against the job in flight, mode-change preconditions | written as assertions in the harness, proved together with the 16 | they are proved, not assumed. Each is also covered by a canary (a deliberately weakened copy must fail) | the engineering effort of the plan: finding the invariants. Each failed induction step yields a concrete unreachable state that names the missing invariant |
| A-3 unbounded proof | base case from reset (depth >= 2) plus induction step at k = 2 on the abstraction of A-1 with the invariants of A-2 | acceptance method AM-1 of docs/150, if accepted | as docs/150; assumptions E-1 to E-5 of docs/132 listed with each result | seconds to minutes per attempt once the invariants are right |
| A-4 free reset | the same with `rst_n` free after the first cycle | the reset-free variant of the harness on the abstraction | `g_reset` (first cycle out of any reset) is part of the inductive set | as A-3 |
| A-5 size | A-1 to A-4 at R = C = 4, KMAX = 4 (the Stage 1 size), then at 8 x 8 with KMAX = 8 and at a non-square size | the same scripts, other parameters | each is a statement about one elaborated size. A parametric proof for all sizes is NOT proposed; the claim is "at the sizes checked", with the product size 64 x 64, KMAX = 128 attempted last and reported whatever happens | grows with the row chain; unknown at 64 x 64 |
| A-6 what stays outside | numerical properties; operand loading and residency; the engine under a sequencer other than the bench's (E-4) | not part of S1-F | | |

Closure of S1-F would be: A-3 and A-4 ESTABLISHED at the Stage 1 size, covers reached, canaries found, with the abstraction's cut list and the cone evidence on record. That is an UNBOUNDED result where the present one is bounded, obtained on a smaller model; it would be reported as "interface assertions established by induction on the control abstraction at the stated sizes", not as "the engine is verified".

### Part D: Stage 2 equivalence (S2-E)

| step | statement | method | status today |
|---|---|---|---|
| D-1 converter | W = 56 on sign-extended values equals W = 48, whole 48-bit domain | combinational proof | ESTABLISHED (differential; docs/151) |
| D-2 cell | the 56-bit cell is the sign extension of the 48-bit cell, register for register, for jobs of at most 128 terms | induction | ESTABLISHED at the contingency depth k = 2, conditional on `a_terms` (docs/150) |
| D-2a the cell's environment | in the engine, no cell receives more than KMAX terms between two `first` (the assumption `a_terms`), for every accepted job | an assertion on the cell-enable, valid and first signals of the row chain, proved on the control abstraction of A-1 with the invariants of A-2 (these signals are control: they are in the cone lists of docs/153) | **OPEN.** Without it D-2 is conditional |
| D-3 control equality | the control outputs, and the cell-side control signals (enable, valid, first, read-out selection), are equal in every cycle at the two widths | NOT a two-engine miter. Step 1 (structural): extract the control cone of each width as a module of its own (the logic of the selection of docs/153 part S) and compare the two with Yosys's structural equivalence (`equiv_make`, `equiv_struct` / `equiv_simple`): the cones are expected to be the same netlist up to names, so this is a syntactic match, seconds. Step 2 (semantic, only if step 1 leaves cells unmatched): `equiv_induct` on the two extracted cones, a model of about a thousand cells instead of two engines | **OPEN.** docs/153 gives equal support and equal cell-type counts, which is evidence, not equality of function |
| D-4 read-out wiring | the selection between cells and converter is the same multiplexing at both widths, extended by eight bit positions that carry the sign extension when the selected accumulators do | combinational equivalence of the read-out path alone: the W = 56 selection on sign-extended accumulator values equals the sign extension of the W = 48 selection, for all selections | **OPEN.** Small; no state |
| D-5 composition | D-3 gives equal control in every cycle; with D-2a and D-2, every cell's accumulator at W = 56 is the sign extension of its W = 48 counterpart in every cycle; with D-4 the converter inputs are sign extensions; with D-1 the result words are equal. Hence equal outputs, data and control, in every cycle, for every job with K <= 128 after an initial reset | a written argument whose every premise is a machine-checked result with its assumptions listed; the composition itself is not machine-checked | the argument exists (docs/139 section 3); three premises are open |
| D-6 cross-checks (existing) | the 52 identical simulations; the bounded two-cycle miter | | on record |

Closure of S2-E would be: D-2a, D-3, D-4 ESTABLISHED, D-2 accepted under AM-1, and D-5 written out with the assumption list. It would be reported as "equivalence of the W = 56 engine to the W = 48 engine for single jobs, by composition, at the stated sizes", conditional on the same environment assumptions as S1-F, and still NOT as correctness of either engine: **differential equivalence does not establish the baseline; S1-F does not either (it is about the interface, not numerics).**

## 4. Order, dependencies, stops

1. A-1 (abstraction, bounded): cheapest, and tells at once whether the lever works. If the bounded checks on the abstraction do not close at 20 / 16 cycles in minutes, the plan is wrong and stops there.
2. D-3 step 1 and D-4: independent of everything else, small.
3. A-2, A-3: the invariant work; D-2a reuses the same invariants.
4. A-4, A-5; D-5 written.

A counterexample on the abstraction that involves a cut point would mean a control output does depend on a datapath value, contradicting docs/153: stop and report. A counterexample to an interface assertion on the abstraction that does not involve a cut point is a finding about the pinned engine: stop and report; nothing is fixed under this plan.

## 5. Budget proposal (NOT granted; for the owner's decision)

| item | proposal |
|---|---|
| solver time | 2 solver-hours in total, at most 600 s per check. The plan's premise is that every step is small; a step that needs more than 600 s has failed the premise and is reported instead of extended |
| development checks | counted inside the 2 hours, each recorded |
| simulation, synthesis | none |
| Yosys structural commands (`cutpoint`, `equiv_struct`, selection) | not solver runs; each recorded with its script |
| preregistration | property lists, cut lists, depths, covers and canaries fixed in a preregistration document before the first check; timeouts never rerun |
| sizes | 4 x 4 KMAX 4 mandatory; 8 x 8 KMAX 8 and one non-square size; 64 x 64 KMAX 128 attempted once, reported whatever the outcome |

## 6. Limits of the plan

It proves properties of ONE module, the pinned `mx_stream`, in isolation, under environment assumptions E-1 to E-5 (docs/132) that a later integration must discharge. It does not address numerical correctness of the baseline (simulation only), AE-1 (the full-range converter), any Architecture B behaviour, or any size not listed. Finding the invariants of A-2 may take several iterations; each failed attempt is a recorded check against the budget.
