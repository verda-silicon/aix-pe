# 162. AM-1 disposition and the register of accepted formal evidence (PE-2 Stage 2)

> Status: RECORD of the owner's decision (docs/161 item 1) and its application. **The historical dispositions are not rewritten:** H2-3 stays NOT MET; `cell_induction` and `bound56_induction` at the preregistered k = 1 stay NOT ESTABLISHED; the Stage 2 record of `control_cone` stays NOT ESTABLISHED; the three miters stay TIMEOUT. Nothing in docs/139, docs/145, docs/146 or `results/pe2_s2/` is edited. This register is a separate, later layer: what the owner has ACCEPTED, under which method and assumptions.

## 1. AM-1 (approved by the owner as an acceptance-method amendment)

For properties written in clocked blocks in this repository's Yosys flow, an unbounded safety property is accepted as ESTABLISHED BY INDUCTION when all of the following are on record: (a) a bounded check from the reset state of depth at least k, ESTABLISHED; (b) an induction step at depth k >= 2, ESTABLISHED, on the byte-identical model; (c) every assertion of the harness included in the step; (d) at least one cover reached and one canary found under the same assumptions; (e) every assumption listed with its justification or carried as an open obligation. Depth k = 1 is not used for clocked properties in this flow (properties are sampled one cycle late). Text: docs/150 section 4. AM-1 applies prospectively and to the two results below; it changes no earlier criterion.

## 2. Accepted evidence

| statement | accepted as | evidence | assumptions (carried with the result) |
|---|---|---|---|
| **cell equivalence:** `mx_cell` at W = 56 is, register for register, the sign extension of `mx_cell` at W = 48 (accumulator; special flags; pipeline registers), and the 48-bit accumulator stays within n x 65,025 x 2^24 | **ESTABLISHED under its stated assumptions** (owner; AM-1) | `cell_base` (6 cycles), `cell_induction_k2` (k = 2), `cell_cover` (3 covers), `cell_canary`; audit docs/150 | `a_reset`: reset in the first cycle only. **`a_terms`: at most 128 terms between two `first`**: RETAINED AS AN OPEN ENGINE-LEVEL OBLIGATION (owner). Its standing after the proof-decomposition activity is in docs/163 section 8; it is not removed from this line by anything in this register |
| **one-cell capacity:** one `mx_cell` at W = 56 keeps its accumulator within n x 65,025 x 2^24 for up to 32,768 terms | **ESTABLISHED under its stated assumptions** (owner; AM-1) | `bound56_base`, `bound56_induction_k2`, covers, canary; audit docs/150 | `a_reset`; `a_terms` with 32,768 (a candidate product length, not an approved contract). ONE cell: no continuation logic exists, so this is not a statement about a product across K-blocks |
| **control cone (Stage 2.1):** no accumulator state and no data-named signal in the fan-in of any control output; the same control state and inputs at W = 48 and W = 56 | **ACCEPTED at the demonstrated scales**: 4 x 4 (KMAX 4), 8 x 8 and 16 x 16 (KMAX 128) | docs/153 (one execution on saved artifacts) | structural; same support, not same function. Not generalized to full scale or to functional equivalence without a justified composition argument (owner) |
| converter (`conv_equiv`) | unchanged: DIFFERENTIAL equivalence over the W = 48 domain, sign-extended inputs only (docs/151) | Stage 2 | none; AE-1 not discharged |

## 3. Not accepted, not claimed (unchanged)

| item | standing |
|---|---|
| H2-3 of Stage 2 | **NOT MET** (historical; preserved) |
| `cell_induction`, `bound56_induction` at k = 1 | **NOT ESTABLISHED** (historical; preserved) |
| `control_cone` as run in Stage 2 | **NOT ESTABLISHED** (failed checking-tool evidence; preserved) |
| whole-engine formal equivalence W = 56 against W = 48 | **NOT ESTABLISHED**; the monolithic miters are not rerun |
| cell-to-engine composition | **not claimed unconditionally.** The conditional argument and the status of each premise: docs/163 section 8 |
| Stage 1 formal obligation (interface assertions) | NOT ESTABLISHED as preregistered in Stage 1; results of the decomposition on the control abstraction: docs/163 section 8 |
| AE-1, AE-5 product-level part | open (Stage 5; stage 4) |
