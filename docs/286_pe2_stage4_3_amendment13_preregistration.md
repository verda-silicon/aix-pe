# 286. PE-2 Stage 4.3: Amendment 13 (M-5 head lemma lines `m5_first`, `m5_first_k`) and the targeted M-5 ladders: preregistration

> Status: **PREREGISTRATION, committed and pushed before any execution under it** (owner, docs/285 sections 2 and 3). Branch `pe2/stage4.3` from `44dc539`. Candidate E2 `pe2/stage4/rtl/mx_stream_p.v` at `b1e0f11`, unchanged. Nothing of Stage 4.2 is rewritten: docs/283 and docs/284, including the permission-control refusal of docs/284 section 8, stay as recorded. The refused combined command is not retried. This document, its code and its non-author review (section 10) are committed first. Execution is a separate later step (section 9).

## 1. What this amendment is, and what it is not

- **It is:**
  - two ASSERTED lines added to the head group `S42_M5H` of `formal/pe2_s42/s42_props.vh`:
    - `m5_first` restates the second conjunct of the established `gh_first_noslot`;
    - `m5_first_k` (added after review R-8, finding 10) is an additional conjunct that no established property implies. It is established independently, by being ASSERTED and proved in the same base case and step, never assumed (section 4);
  - a new head ladder `s42_m5h3`;
  - the chain/cell ladder `s42_m5c`, re-preregistered to need `s42_m5h3`.
- **It is not:**
  - a change of E2, of any established group or of any other line;
  - an assumption, an expansion of MA-4, or a transfer into MA-4.
- **History of the second conjunct.** The draft of docs/284 section 8 stated "a staged FIRST implies no product slot and its accepted K is its own block length". The first version of this preregistration withdrew the K part, as not implied by any established property. Review R-8 (section 10, finding 10) showed that without it, the `s42_m5h2` counterexample-to-induction survives with `pslv = 0`. So the step would very probably fail again. docs/285 section 2 permits additional conjuncts that are established independently and not assumed. The K part is therefore restored as its own asserted line, `m5_first_k`. This change was made before any execution under this release, after the review and on its finding. It is not a reformulation after a failed check of this release.

## 2. The previously established property

| item | value |
|---|---|
| name | `gh_first_noslot` (Stage 4.1 amendment 9, docs/276 section 13; non-author static review R-5, docs/276) |
| file and line | `formal/pe2_s4/engp_props.vh` line 240, group `S4_GH`; with `wire [1:0] pp = ppos[2*s4p +: 2];` (line 32) |
| exact text | `assert (!(pv[s4p] && pp == P_FIRST) || (!g_pq && !pslv[s4p]));`, in `always @(posedge clk) if (rst_n)`, for each partition `s4p` in 0..1 |
| ghost read | `g_pq`, which is `pslv[s4p]` of the previous cycle (`always @(posedge clk) g_pq <= pslv[s4p]`) |
| established by | `s41_gh4`: base and step at 4x4k4, 16x16k128 and 64x64k128, with cover and control at 4x4k4 (table below); applicability to E2 is recorded in docs/279 section 2 ("added assertions") |

| check | ledger n | class | cost (s) | model sha256 (prefix) |
|---|---|---|---|---|
| `s41_gh4_base_4x4k4` (depth 10) | 723 | PASS | 3.0 | `51ab4446…` |
| `s41_gh4_ind_4x4k4` (depth 2) | 725 | PASS | 0.4 | `51ab4446…` |
| `s41_gh4_cover_4x4k4` (depth 26) | 727 | PASS | 9.0 | `51ab4446…` |
| `s41_gh4_canary_4x4k4` (control) | 729 | EXPECTED_NEGATIVE (only the canary line) | 4.0 | control model |
| `s41_gh4_base_16x16k128` / `_ind_` | 732 / 734 | PASS / PASS | 0.6 / 1.2 | per manifest |
| `s41_gh4_base_64x64k128` / `_ind_` | 737 / 739 | PASS / PASS | 3.5 / 7.0 | per manifest (cut `conflict`, see section 3) |

## 3. Correspondence between the established property and its use in the head group

| aspect | `s41_gh4` (where established) | `s42_m5h3` (where used) | correspondence |
|---|---|---|---|
| **candidate** | sha256 of `mx_stream_p.v` = `aced694c132cbb3a…`, in the manifests of all three `s41_gh4_ind_*` | the same `aced694c…` in the `s42_m5h2` 4x4 manifests and in the `s42_dr_ind_*` manifests of the same `g42` builder, and in the working tree now (git blob `5c97d2fc`, unchanged since `b1e0f11`) | identical file. The `s41_gh4` checks ran 2026-12-18 23:47 to 23:50, after `b1e0f11` (19:41) |
| **shared property file** | `formal/pe2_s4/engp_props.vh` | the same file, included with `S4_ANY` | identical sha256 in both manifests (not among the differing sources) |
| **size and configuration** | config hash 4e3c3c4ad3d4d163 (4x4k4); cb8784db64cc7f38 (16x16k128); 506e7deaab1d0b3a (64x64k128); labels CANDIDATE-REDUCED as recorded | 4x4k4: the same hash in the `s42_m5h2` checks. 16x16k128 and 64x64k128: `s42_m5h2` never ran there; the same hashes are recorded for the same `g42` builder by `s42_dr_ind_16x16k128` and `s42_dr_ind_64x64k128` (configuration-provenance records, `tools/cprov.py`) | equal at each size: NCB = 1, CARB = 1, NAW = 1, W56/S24 reduced as recorded |
| **reset** | define `PD_RST_FREE`; environment assumptions `ENV` (reset assumption `a_reset`) and the established lifecycle list assumed (`e2_lc2` at the size is a prerequisite) | the same define, the same `ENV`, the same lifecycle prerequisite (`e2_lc2_base_<s>`, `e2_lc2_ind_<s>` in `needs`) | the same reset model, and the same assumed set (67 assumptions in both 4x4 models, `elaborated` field) |
| **antecedent** | `pv[s4p] && pp == P_FIRST` with `pp = ppos[2*s4p +: 2]` | `pv[s42p] && ppos[2*s42p +: 2] == P_FIRST` | the same engine signals (`pv`, `ppos`, `pslv` are E2 registers, read by name in both included files); `P_FIRST = 2'd1` is E2's localparam (line 189), not redefined; `s4p` and `s42p` both range over partitions 0 and 1 |
| **evaluation** | clocked immediate assertion under `if (rst_n)` | the same form: `` `S42_M5HL `` in `always @(posedge clk) if (rst_n)` | the same sampling, including erratum E-7 (read one solver step later, in both) |
| **consequent** | `!g_pq && !pslv[s4p]` | `!pslv[s42p]` | `m5_first` drops the conjunct `!g_pq`: section 4 |
| **abstraction** | at 64x64 the `s41_gh4` model carries the cut `conflict` (the row-conflict stall is a free input, abstraction AB-1, route T-b): an over-approximation, so the invariant holds on E2 | **the same cut at 64x64** (`S4.CUTS["64x64k128"]`; only `m8` is exempt); none at 4x4 and 16x16 | the same route. The 64x64 head and chain/cell results are **T-b** results (sound by over-approximation). The uncut evidence is at 16x16 (docs/265 section 1: M-5 term count by T-b at a symbolic cell index) |

**Correspondence is supporting context, not a premise.** `m5_first` is ASSERTED in `s42_m5h3`, so its soundness does not depend on the correspondence above. If it were false on a reachable run, the base case would fail; if it is not inductive relative to the group, the step fails. The correspondence is the reason to expect it to hold. Its truth in the head group is established only by the new checks.

## 4. The added lines

```
`S42_M5HL (!(pv[s42p] && ppos[2*s42p +: 2] == P_FIRST) || !pslv[s42p]);                  // [m5_first]
`S42_M5HL (!(pv[s42p] && ppos[2*s42p +: 2] == P_FIRST) || {1'b0, pka[s42p]} == pk17);    // [m5_first_k]
```

**`m5_first_k` (the additional conjunct).**
- What it says: a staged FIRST's accepted K equals its own block length.
- Why it is expected on E2: accepting a FIRST sets `pka <= k` and `pk <= k` (`mx_stream_p.v` lines 270 to 272 and 276 to 277), and no later acceptance happens while the FIRST is staged.
- It is NOT implied by `s41_gh4` or by any other established property. The K group `e2_k` is not included in `g42` models.
- **Established independently:** it is asserted in the head group and holds only if `s42_m5h3` base and step pass with it. It is assumed only in the `s42_m5c` role after that, at the same size.
- **No correspondence argument is used for it.**

**`m5_first`:**

- **Logical relation.** `gh_first_noslot` is `A → (¬g_pq ∧ ¬pslv)`, and `m5_first` is `A → ¬pslv`. So `gh_first_noslot` implies `m5_first`: it is a weakening, by dropping one conjunct. This is checked exhaustively over the Boolean inputs in `tests/unit/test_pe2_s43_amendment13.py::test_gh_first_noslot_implies_m5_first`.
- **Additional conjuncts of `m5_first`:** none. The `g_pq` ghost is not introduced into the head group. The only additional conjunct of the amendment is `m5_first_k`, above.
- **Role.** It is ASSERTED in every `S42_M5H` model, which are the `s42_m5h3` checks.
  - It becomes an assumption only in the `S42_M5H_A` role. That is the `s42_m5c` models, each of which needs `s42_m5h3` base and step established at its own size (`needs`). This is the assume-guarantee composition already preregistered for the head group in docs/283 section 2.2. It is not new.
- **No disputed assertion is replaced.** `m5_acct`, the line that failed in `s42_m5h2_ind_4x4k4`, stays asserted and textually unchanged. So does every other line of the group. The test `test_m5_first_lines_are_two_asserted_head_lines_and_the_only_change` checks this against `44dc539`: exactly the two added lines, none removed, both inside the `S42_M5H_ON` group.
- **Group size.** The head group now has 17 asserted lines per partition (`gcount("m5h")` = 2 x 17). Line numbers after line 103 of `s42_props.vh` shift by two. Ledger entries of Stage 4.2 cite the old numbering. The file at `44dc539` is the reference for them.

## 5. Relationship to the two failed head-lemma formulations

| formulation | failure (recorded, preserved) | trace (diagnostic, never evidence) | what was added afterwards |
|---|---|---|---|
| `s42_m5h` (docs/283 r3, review R-7) | `s42_m5h_ind_4x4k4` DUT_FAILURE on `m5_hgm_cm` (old line 102); base PASS at depth 10; cover PASS; control found | `s42_m5h_ind_4x4k4__trace`: partition 0 IDLE while recording a squashed product slot; a FIRST accepted from there | amendment 11: `m5_idle_noslot`, which restates `gh_idle_noslot` of `s41_gh4` (ladder `s42_m5h2`) |
| `s42_m5h2` (amendment 11) | `s42_m5h2_ind_4x4k4` DUT_FAILURE on `m5_acct` (line 94); base PASS at depth 10; cover PASS; control found | `s42_m5h2_ind_4x4k4__trace` (`results/pe2_s4/traces/s42_m5h2_ind_4x4k4__trace.vcd`). In step 0, partition 1 has `pv[1] = 1`, `ppos[3:2] = 01` (P_FIRST), `pslv[1] = 1`, `lvf = 1`, `launch_ok[1] = 1`, `pka[1] = 11`. The launch sets `g_lk` to `pk[1] = 1`. In step 1, `g_lk = 1` ≠ `pka[1] = 11` with `lvf ∧ pslv[1]`, so `m5_acct` fails | **amendment 13: `m5_first`** (restates the second conjunct of `gh_first_noslot`) **and `m5_first_k`** (independently asserted; review R-8) (ladder `s42_m5h3`) |

The step-0 state of the second trace violates `m5_first`: a FIRST is staged beside a recorded product slot. Review R-8 showed that the same state with `pslv[1] = 0` is still a counterexample-to-induction under `m5_first` alone. The launch sets `g_lk <= pk` and `pslv <= 1`, so after the step `lvf ∧ pslv` holds with `g_lk = 1 ≠ pka = 11`. `m5_first_k` excludes both variants, because the step-0 state has a staged FIRST with `pk[1] = 1 ≠ pka[1] = 11`. It does not guarantee that the step now passes, because other unreachable counterexamples-to-induction may exist. The lifecycle list does not exclude this state. `p_live_first_xor_slot` constrains only an un-squashed (owned) slot.

**Pattern disclosure.** This is the third formulation of the head lemma. Each change after a failure restates one line already established at three sizes on E2 by `s41_gh4`. docs/285 authorizes exactly this amendment and no other. If `s42_m5h3` fails (or times out) in any check, there is no fourth formulation without a further decision (section 8).

## 6. Models and checks (the only execution release)

| check | model | mode, depth | limit (s) | needs |
|---|---|---|---|---|
| `s42_m5h3_base_4x4k4` | `g42:m5h:4x4k4` | bmc 10 | 20 | `e2_lc2` at 4x4k4 |
| `s42_m5h3_ind_4x4k4` | same | induction 2 | 20 | the base + `e2_lc2` |
| `s42_m5h3_cover_4x4k4` | same | cover 26 | 30 | `e2_lc2` |
| `s42_m5h3_canary_4x4k4` (control) | `g42:m5h_canary:4x4k4` | bmc 20, expect NEGATIVE on `p_canary` only | 20 | `e2_lc2` |
| `s42_m5h3_base_16x16k128` / `_ind_` | `g42:m5h:16x16k128` | bmc 4 / induction 2 | 30 / 30 | `s42_m5h3_ind_4x4k4` (base) / the base; `e2_lc2` at the size |
| `s42_m5h3_base_64x64k128` / `_ind_` | `g42:m5h:64x64k128` | bmc 4 / induction 2 | 40 / 80 | `s42_m5h3_ind_16x16k128` (base) / the base; `e2_lc2` |
| **head subtotal** | | | **270** | |
| `s42_m5c_base_4x4k4` / `_ind_` | `g42:m5c:4x4k4` | bmc 10 / induction 2 | 30 / 30 | `s42_m5h3_base_4x4k4` + `s42_m5h3_ind_4x4k4` (+ the base for the step); `e2_lc2` |
| `s42_m5c_cover_4x4k4` | same | cover 26 | 40 | `s42_m5h3` at 4x4k4; `e2_lc2` |
| `s42_m5c_canary_4x4k4` (control) | `g42:m5c_canary:4x4k4` | bmc 26, expect NEGATIVE on `p_canary` only | 30 | `s42_m5h3` at 4x4k4; `e2_lc2` |
| `s42_m5c_base_16x16k128` / `_ind_` | `g42:m5c:16x16k128` | bmc 4 / induction 2 | 60 / 60 | `s42_m5c_ind_4x4k4` (base) / the base; `s42_m5h3` at 16x16k128; `e2_lc2` |
| `s42_m5c_base_64x64k128` / `_ind_` | `g42:m5c:64x64k128` | bmc 4 / induction 2 | 100 / 245 | `s42_m5c_ind_16x16k128` (base) / the base; `s42_m5h3` at 64x64k128; `e2_lc2` |
| **chain/cell subtotal** | | | **595** | |
| **total** | | | **865** (max per check 245 ≤ 300); with the 5 s timeout-overrun margin, ≤ 870 | |

The `s42_m5c` group is unchanged from docs/283 section 2.2, apart from assuming the 17-line head group. **Domain of every result below:** E2 on the control abstraction (`formal/pe2_pd/stubs.sv`, cell control by `cell_ctl.vh`, control-equivalent to the pinned `mx_cell`); at 64x64 under the `conflict` cut (T-b). Reachability covers are at 4x4 only (existing pattern); vacuity at 16x16 and 64x64 is not checked by a cover. **What it proves, mapped to the required result (docs/285 section 3):**

| required element | where proved | domain and limits |
|---|---|---|
| product association | head: a term's index is `g_off + hk + 1`, relative to its own job's launched K (`m5_end`, `m5_hl0`, `m5_acct`); a CONT / LAST block continues its product's index. Chain: the rows ghost `s42_gm` travels with each token (`m5_vm`, `m5_ch_v`), and a job not covering the row is filtered out | term index and job identity only. Equality of the accumulated VALUE with the product's terms is M-4, which stays open |
| initialization | a first term has index 1 (`m5_vf`, `m5_q_f`); the cell's count since `first` is defined on the cell's own `first` (`m5_n`) | per cell, symbolic (i, j) |
| term count | count = index of the last accumulated term (`m5_n`); bounds `m5_cb`, `m5_qb` ≤ 32,768 | per cell |
| stale / duplicate exclusion | consecutive positions differ by exactly one for a valid non-first token and are equal across a bubble (`m5_ch_v`, `m5_ch_b`, `m5_q_v`, `m5_q_b`). No index repeats (duplicate) or is skipped. `mode_flush` resets the ghosts with the chain | at the term-index level. Exclusion of an aborted product's run-out terms from the next product's VALUE is not claimed (M-4) |
| composition with the approved W56 bound | `m5_terms`: `en && v_in && !first → count < 32768`, which is premise B-4 (`a_terms`) of the established cell bound `cb_base__r2` / `cb_ind__r2` (Stage 4, docs/272 and docs/273) | the bound \|acc\| ≤ 2^55 − 511 × 2^39 then holds at every cell, by composition, only at the sizes where `s42_m5c` base and step pass |

**Not claimed (docs/285 section 3):** that accumulated K equals accepted K at finalization. That needs the drain-timing premise: a row drains only after its last term has passed every cell of the row. The premise is not established. It belongs with M-4.

## 7. Exact ledger allocation

| quantity | value (s) | source |
|---|---|---|
| MA-4 approved (docs/282) | 940 | `APPROVED["MA-4"]` |
| MA-4 used before Stage 4.2 (the Stage 4 cell-bound checks `cb_base`, `cb_cover`, `cb_canary`, `cb_base__r2`, `cb_ind__r2`) | 81.7 | `USED_AT_PREREG["MA-4"]` |
| MA-4 ledger total = 81.7 + 940 | 1,021.7 | `ALLOC["MA-4"]["total"]` |
| MA-4 used in Stage 4.2: 11.1 + 0.4 + 9.5 + 11.3 + 0.4 (s42_m5h, trace) + 9.7 + 0.6 + 9.0 + 8.9 + 0.6 (s42_m5h2, trace) | 61.5 | ledger n 801 to 840 |
| MA-4 used in all (`Batch.used("MA-4")`) | 143.2 | ledger |
| **MA-4 remaining balance** | **878.5** | 1,021.7 − 143.2 |
| **requested (section 6)** | **865 in limits + 5 margin = 870** | `S43_MA4_CAP` = 870, `S43_MARGIN` = 5 |
| balance after, worst case | 8.5 | not released for anything |
| cumulative ceiling | 10,393 (unchanged) | docs/282 |
| cumulative used before this release | 3,443.7 | docs/284 |
| cumulative used, worst case after | 4,313.7 (≤ 870 s more) | |

**Run guard** (`tools/pe2_s42_formal.py`, `run`). Before starting any MA-4 check, the runner computes the remaining balance from the ledger. It stops, reporting, without starting anything if:
- the balance is below the limits of the checks still to start plus the 5 s margin (a timeout's recorded cost is its wall time, which can slightly exceed its limit);
- the limits requested exceed 865 s;
- the Stage 4.3 cost already recorded plus the pending limits exceed 870 s (exact aggregate; review R-8b);
- any MA-4 check outside the Stage 4.3 release is pending.

The plan assertion keeps MA-4 at ≤ 940 approved (61.5 recorded + 865 limits = 926.5).

**Ledger note:** the `s42_m5c` names are reused. Their earlier `not_run` lines (n 809 to 812, 830 to 837) belong to Stage 4.2 (prerequisite `s42_m5h` / `s42_m5h2` not established). The new attempts carry `stage` 4.3 and `needs` on `s42_m5h3` in their manifests. `Batch.started()` counts attempts only.

## 8. Stop rules

These follow `tools/pe2_exec.py` policy 2, scoped per obligation:
- **Prerequisites before dependents.** `S4.dep_order`. A check whose prerequisite is not PASS is recorded NOT_RUN (PREREQUISITE).
- **A failure or timeout of a head check** stops every dependent: the larger-size head rungs, and every `s42_m5c` check at that size and above. An `s42_m5c` check at a smaller size whose own prerequisites passed is not stopped by it, because it does not depend on the larger-size head.
- **VACUOUS, INFRA_FAILURE or NEGATIVE_CONTROL_FAILED** stops the batch.
- **Each check runs once.** No automatic retry, no larger limit and no transfer.
- **After any failed check of this release**, no strengthening or reformulation without a further owner decision. A diagnostic trace of a failed step is also not run, because it is not preregistered here.

## 9. Execution procedure

1. This preregistration, the code change and the non-author review are committed and pushed (no execution).
2. The remaining MA-4 balance is verified (section 7; the runner prints it again).
3. One command, `python3 tools/pe2_s42_formal.py run MA-4`, runs the release in dependency order. Nothing is edited or committed in the same command.
4. If the session's controls refuse the execution, nothing else is tried. The blocked state is submitted.
5. The ledger is committed after the batch. The results are reported in the Stage 4.3 submission.

## 10. Non-author review R-8 (record)

An independent reviewer, who did not write this preregistration, read it statically. Nothing was built or run except the pure-Python unit tests. It reviewed the first version of this document and code.

| # | finding | verdict | disposition |
|---|---|---|---|
| 1 | `m5_first` is a pure weakening of `gh_first_noslot`. Both property files are pasted into the same copy of E2, so `pv`, `ppos`, `pslv` and `P_FIRST` are the same signals | OK | — |
| 2 | "`s42_m5h3` uses no cut" is wrong: the 64x64 models carry the `conflict` cut (T-b). The 16x16 and 64x64 hashes cannot be evidenced from `s42_m5h2`, which never ran there | non-blocking defect | corrected in section 3: T-b disclosed; hashes cited from `s42_dr_ind_*` |
| 3 | assert/assume roles, counts and `needs` | OK | — |
| 4 | the trace shows the claimed step-0 state; `m5_first` excludes it | OK | — |
| 5 | only the added line changed; line numbers shift (disclosed). Note: the regenerated plan also lists the two `__trace` entries (the committed plan at `44dc539` was stale) | OK / note | recorded |
| 6 | ledger arithmetic and run guard correct. Notes: `s42_m5c` name reuse; the 81.7 s are the Stage 4 `cb_*` checks; a timeout's cost can exceed its limit | OK / notes | section 7 corrected; ledger note added; 5 s overrun margin (limit of `s42_m5c_ind_64x64k128` 250 → 245) |
| 7 | stop rules are implemented by `needs` and policy 2 | OK | — |
| 8 | the mapping to the required result does not overclaim. Note: the domain includes the cell control abstraction and, at 64x64, the cut | OK / note | domain line added in section 6 |
| 9 | E-7 symmetric; base depths adequate; covers at 4x4 only | note | disclosed in section 6 |
| **10** | **BLOCKING.** The `s42_m5h2` counterexample-to-induction survives under `m5_first` with `pslv[1] = 0`: staged FIRST, LIVE, no slot, `pk = 1`, `pka = 11`, launching. No line relates a staged FIRST's `pk` to `pka` (the K group is not in `g42` models). docs/285 section 2 permits an additional conjunct if it is established independently and not assumed | blocking | **resolved:** `m5_first_k` added as an asserted line (sections 1, 4, 5) |

**Confirmation round (R-8b), on the revised version, before execution: no blocking defect.**
- `m5_first_k` is well-typed and in scope.
- It holds on every reachable state of E2: nothing is accepted while a block is staged (`ready` requires `!pv`); `pka` is written only at reset and at acceptance; and every way out of staging clears `pv`. It is inductive on its own.
- With `m5_first`, it excludes both variants of the `s42_m5h2` counterexample. The reviewer's static check of the FIRST launch step found no other counterexample on `m5_acct`, `m5_hgm_cm` or `m5_first`. The interactions of all 17 lines were not traced, so the step is not guaranteed.
- Findings 2, 6 and 8 are correctly dispositioned. The plan equals `plan42()`, and the tests pass.
- Non-blocking note: the guard bounded spent + pending at 873.5 s, not exactly 870. **Applied:** the guard now also requires the Stage 4.3 recorded cost plus the pending limits to be ≤ 870 s.
